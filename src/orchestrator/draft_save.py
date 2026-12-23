"""Draft persistence helpers for orchestrator flows."""

from __future__ import annotations

from datetime import timedelta
import os

from src.editorial.publication import automatic_publication_policy
from src.editorial.scheduling import defer_to_engagement_window
from src.editorial.approval import (
    AUTOSHIP_ALLOWLIST,
    ApprovalPolicy,
    autoship_on_critic_pass_enabled,
    routine_airport_hold,
)
from src.editorial.newsworthiness import detect_impact_citation
from src.editorial.revisions import authorize_draft, review_is_current
from src.editorial.scoring import EditorialScore
from src.orchestrator.caps import CITY_COOLDOWN_DAYS
from src.orchestrator.common import (
    _parse_iso_utc,
    _utc_after_minutes_iso,
    _utc_now,
    _utc_now_iso,
)
from src.orchestrator.dedup import (
    _posted_city_within_days,
    _same_day_already_posted,
    _same_day_pending_collision,
)
from src.orchestrator.suppression import _record_save_rejection
from src.state_schema import BotState
from src.data.places import event_identity, legacy_publication_status
from src.data.fire_identity import legacy_history_reason


def _touch_draft(draft: dict) -> None:
    draft["updated_at"] = _utc_now_iso()


def can_draft_candidate(bot_state: BotState, candidate) -> tuple[bool, str]:
    """Pre-writer deterministic gate (Phase C): would ``save_draft`` reject this
    candidate regardless of the not-yet-written copy? If so the refill loop skips
    it BEFORE the writer runs ($0 LLM). ``save_draft`` keeps the same gates as
    defense in depth; this only mirrors the *certain* rejections.

    Safe because two-bot drafts never pass ``candidate_score`` to ``save_draft``,
    so the copy-elite cooldown bypass is dead — every rejection here is certain.
    Covers BOTH dedup layers (codex correction): durable posted-event dedup
    (``state.is_duplicate``) AND draft_save's event/city-date/cooldown gates.
    Returns ``(True, "")`` when drafting may proceed, else ``(False, reason)``
    where reason matches the suppression stage vocabulary.
    """
    from src import state as _state
    from src.data import nwps_observed_stage

    from src.editorial.observed_scope import story_hold
    bundle = getattr(candidate, "bundle", None)
    if story_hold(bundle or {
        "type": getattr(candidate, "legacy_type", "")
    }):
        return False, "editorial_scope"
    if getattr(candidate, "legacy_type", None) == nwps_observed_stage.KIND or nwps_observed_stage.is_stage_bundle(bundle):
        if (bundle is None or getattr(bundle, "signal_kind", None) != nwps_observed_stage.KIND
                or candidate.legacy_type != nwps_observed_stage.KIND or candidate.event_id != bundle.event_id):
            return False, "nwps_observed_stage_identity_changed"
        if stage_hold := (nwps_observed_stage.generation_hold(bundle, _utc_now())
                          or nwps_observed_stage.astor_operation_hold(bundle, bot_state)):
            return False, stage_hold

    event_id = getattr(candidate, "event_id", "") or ""
    fire_hold = legacy_history_reason(bot_state, event_id)
    if fire_hold:
        return False, fire_hold
    place_id = event_identity(event_id).get("place_id", "")
    history_status = legacy_publication_status(bot_state, event_id)
    if history_status == "duplicate":
        return False, "duplicate_posted"
    if history_status == "unresolved":
        return False, "legacy_publish_unresolved"
    if history_status == "unregistered":
        return False, "unregistered_place"
    drafts = bot_state.get("drafts", []) or []
    if event_id and any(d.get("event_id") == event_id for d in drafts):
        return False, "duplicate_draft"
    if event_id and _state.is_duplicate(bot_state, event_id):
        return False, "duplicate_posted"

    from src.editorial.format_spacing import candidate_format_hold
    if spacing := candidate_format_hold(bot_state, candidate, now=_utc_now()):
        return False, spacing

    city = getattr(candidate, "city", "") or ""
    tweet_date = getattr(candidate, "tweet_date", "") or ""
    score = getattr(candidate, "score", None)
    new_total = int(getattr(score, "total", 0) or 0)
    if city and tweet_date:
        if _same_day_already_posted(drafts, city, tweet_date, place_id=place_id):
            return False, "same_day_posted"
        collision = _same_day_pending_collision(drafts, city, tweet_date, place_id=place_id)
        if collision:
            _idx, other = collision
            other_total = int((other.get("score") or {}).get("total", 0) or 0)
            if new_total <= other_total:
                return False, "same_day_dedup"
            # Stronger than the pending same-day draft — save_draft will supersede
            # (pop) the weaker one; allow the attempt.
    if (
        city
        and not getattr(candidate, "cooldown_exempt", False)
        and _posted_city_within_days(drafts, city, CITY_COOLDOWN_DAYS, place_id=place_id)
    ):
        return False, "city_cooldown"
    return True, ""


def _critic_passed(review_context: dict | None) -> bool:
    """True only when the draft carries an explicit two-bot critic PASS.

    Fail-closed (Phase B / codex): no two-bot critic metadata (critic disabled, or
    a non-two-bot draft) ⇒ NOT a pass. A fact-check-only draft never auto-ships.
    """
    if not isinstance(review_context, dict):
        return False
    critic = review_context.get("two_bot", {})
    critic = critic.get("critic") if isinstance(critic, dict) else None
    if not isinstance(critic, dict):
        return False
    return critic.get("passed") is True and str(critic.get("verdict", "")).upper() == "PASS"


def _maybe_defer_auto_approve_at(auto_approve_at: str) -> str:
    if os.environ.get("THEHEAT_ENGAGEMENT_WINDOW_ENABLED", "0") != "1":
        return auto_approve_at
    parsed = _parse_iso_utc(auto_approve_at)
    if parsed is None:
        return auto_approve_at
    return defer_to_engagement_window(parsed).isoformat().replace("+00:00", "Z")


def save_draft(
    tweet_text: str,
    bot_state: BotState,
    tweet_type: str,
    event_id: str = "",
    score: EditorialScore | None = None,
    candidates: list[dict] | None = None,
    candidate_score: dict | None = None,
    review_context: dict | None = None,
    evaluator_metadata: dict | None = None,
    city: str = "",
    tweet_date: str = "",
    cooldown_exempt: bool = False,
) -> bool:
    """Save a generated tweet as a draft for review.

    When ``city`` and ``tweet_date`` are provided, two extra gates apply:

    * **Same (city, date) dedup.** Only the highest-scoring draft per city
      per day survives. A stronger signal arriving later supersedes a still-
      pending weaker draft; a weaker signal is dropped. If a draft for that
      (city, date) has already been posted, the new one is skipped.

    * **City cooldown.** If the city had a tweet posted within the last
      ``CITY_COOLDOWN_DAYS`` days, new drafts for that city are dropped
      unless ``cooldown_exempt=True`` (elite signals — all-time records,
      extreme anomalies, streaks, NOAA confirmations) OR the copy itself
      is exceptional (``candidate_score.total >= ELITE_COPY_SCORE``).

    These gates are scoped to city-based extreme-temperature signals; other
    event types (fires, disasters, CO2, sea ice, etc.) omit ``city`` and
    pass through unchanged.
    """
    from src.editorial.draft_admission import plan_draft_admission, resolve_admission_place_facts
    from src.editorial.policy import current_editorial_policy

    clock = _utc_now()
    from src.editorial import (
        arpae_reno_story, asuncion_river_story, cge_flood_story, eccc_area_story, eccc_pressure_story,
        gwis_wildfire_story, ina_river_story,
        jma_snow_story, mato_grosso_flood_story, nws_rain_story, nws_snow_story, spc_tornado_story, wis2_wind_story,
    )
    scoped_draft = {"type": tweet_type, "event_id": event_id, "text": tweet_text, "review_context": review_context}
    from src.data import nwps_observed_stage
    astor_eligible = False
    if nwps_observed_stage.review_only(scoped_draft):
        from src.two_bot.types import StoryBundle
        if tweet_type != nwps_observed_stage.KIND:
            return False
        try:
            bundle = StoryBundle(**(review_context or {})["two_bot"]["bundle"])
        except (KeyError, TypeError, ValueError):
            return False
        if (bundle.event_id != event_id or nwps_observed_stage.generation_hold(bundle, clock)
                or nwps_observed_stage.copy_hold(bundle, tweet_text)
                or nwps_observed_stage.astor_operation_hold(bundle, bot_state)):
            return False
        if bundle.event_id.startswith(nwps_observed_stage.ASTOR_EVENT_PREFIX):
            from src.media import astor_river_card

            if astor_river_card.has_recipe(scoped_draft) or nwps_observed_stage.astor_live_hold(bundle, _utc_now):
                return False
            try:
                chart = astor_river_card.prepare(bundle, tweet_text)
            except (TypeError, ValueError, OSError, OverflowError, RecursionError):
                return False
            review_context = {**(review_context or {}), astor_river_card.RECIPE: chart}
            astor_eligible = True
    for source_story in (arpae_reno_story, spc_tornado_story):
        if tweet_type == source_story.KIND and not source_story.scheduled_drafting_allowed(bot_state):
            return False
    for story in (ina_river_story, arpae_reno_story, asuncion_river_story, gwis_wildfire_story, eccc_area_story, cge_flood_story,
                  mato_grosso_flood_story, nws_rain_story, jma_snow_story, nws_snow_story, spc_tornado_story):
        if story.draft_hold(scoped_draft, now=_utc_now, live=True, prior_drafts=bot_state.get("drafts", [])):
            return False
    if eccc_pressure_story.draft_hold(scoped_draft, now=_utc_now, live=True):
        return False
    from src.editorial import jtwc_position_story
    if jtwc_position_story.draft_hold(scoped_draft, now=_utc_now, live=True,
                                           history=bot_state.get("cyclone_wind_history", {})):
        return False
    if wis2_wind_story.draft_hold(scoped_draft, now=_utc_now, live=True, bot_state=bot_state):
        return False
    from src.data import rainfall_observed
    rainfall_draft = {"type": tweet_type, "event_id": event_id, "text": tweet_text,
                      "review_context": review_context}
    if (rainfall_observed.current_draft_hold(rainfall_draft, live=True, now=_utc_now)
            or rainfall_observed.operation_hold(rainfall_draft, bot_state)):
        return False
    from src.data import awc_gust
    if tweet_type == awc_gust.KIND:
        bundle = (review_context or {}).get("two_bot", {}).get("bundle", {})
        if awc_gust.operation_hold(bundle, bot_state, now=_utc_now):
            return False
    from src.data.awc_observed import current_draft_hold as awc_draft_hold
    if awc_draft_hold({"type": tweet_type, "event_id": event_id, "text": tweet_text,
                       "review_context": review_context}, live=True, now=_utc_now):
        return False
    if tweet_type == "coastal_observed_report":
        from src.data import coastal_observed
        coastal_draft = {"type": tweet_type, "event_id": event_id,
                         "text": tweet_text, "review_context": review_context}
        if (coastal_observed.current_draft_hold(coastal_draft, live=True, now=_utc_now)
                or coastal_observed.legacy_station_day_hold(coastal_draft, bot_state)):
            return False
    if tweet_type == "monthly_climate_report":
        from src.data.c3s_monthly import current_draft_hold
        if current_draft_hold({"type": tweet_type, "review_context": review_context}, live=True, now=clock):
            return False
    if tweet_type == "river_flood":
        from src.two_bot.intern.nwps_forecast import current_nwps_forecast

        forecast_draft = {"type": tweet_type, "event_id": event_id,
                          "text": tweet_text, "review_context": review_context}
        if hold := current_nwps_forecast(forecast_draft, live=True, clock=_utc_now):
            print(f"[draft] Not saved: {hold}")
            return False
    if tweet_type == "official_warning":
        from src.editorial.official_warning import WarningHold
        from src.editorial.warning_runtime import guard_warning_story
        from src.two_bot.types import StoryBundle
        try:
            raw_bundle = (review_context or {}).get("two_bot", {}).get("bundle")
            guard_warning_story(StoryBundle(**raw_bundle), candidate=tweet_text)
        except (WarningHold, TypeError, ValueError, AttributeError):
            return False
    if tweet_type == "nhc_advisory":
        # Admission re-reads the fixed NHC products; a changed source admits nothing.
        from src.editorial.nhc_advisory_runtime import guard_advisory_story
        from src.editorial.official_warning import WarningHold
        from src.two_bot.types import StoryBundle
        try:
            raw_bundle = (review_context or {}).get("two_bot", {}).get("bundle")
            guard_advisory_story(StoryBundle(**raw_bundle), candidate=tweet_text, live=True)
        except (WarningHold, TypeError, ValueError, AttributeError):
            return False
    from src.editorial import nino12_monthly_story

    if hold := nino12_monthly_story.direct_draft_hold(
            {"type": tweet_type, "event_id": event_id, "text": tweet_text, "review_context": review_context},
            clock=_utc_now):
        _record_save_rejection(bot_state=bot_state, event_id=event_id, score=score,
                               kill_stage="nino12_save_source", kill_reason=hold, summary=None)
        return False
    air_quality_admission = None
    if tweet_type in ("air_quality_hazard", "dust_event"):
        from src.data import air_quality_current
        # Enabled kinds only: one re-read of the retained city/window. A changed
        # source invalidates the checked copy; it is never saved with old evidence.
        air_quality_admission = air_quality_current.admission_hold(
            tweet_type, (review_context or {}).get("two_bot", {}).get("bundle"), clock)
        if air_quality_admission == "air_quality_source_changed":
            print("[draft] Not saved: air-quality forecast changed after its checks")
            return False
    # Plan before changing the caller: in particular, a later cooldown rejection
    # cannot delete the stronger candidate's still-pending predecessor.
    # These three existing cycle-only objects are neither publication history nor
    # stored state. Preserve their original shared references when committing.
    planning_state = {k: v for k, v in bot_state.items() if k not in {"_triage_queue", "_funnel_sink", "_reganom_live_cache"}}
    publication_policy = automatic_publication_policy(bot_state)
    from src.media import ghcn_record_card

    if ghcn_record_card.has_recipe(scoped_draft):
        return False
    if (ghcn_record_card.enabled() and publication_policy["enabled"] and autoship_on_critic_pass_enabled()
            and _critic_passed(review_context) and ghcn_record_card.applies(scoped_draft)):
        try:
            recipe = ghcn_record_card.prepare(scoped_draft, now=_utc_now)
        except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError):
            _record_save_rejection(bot_state=bot_state, event_id=event_id, score=score,
                                   kill_stage="ghcn_graphic_prepare", kill_reason="ghcn_graphic_unavailable",
                                   summary=None)
            return False
        review_context = {**(review_context or {}), ghcn_record_card.RECIPE: recipe}
    from src.media import jtwc_position_card

    if jtwc_position_card.has_recipe(scoped_draft):
        return False  # Only this admission path may bind the source-owned recipe.
    if (tweet_type == jtwc_position_story.KIND and jtwc_position_card.enabled() and publication_policy["enabled"]
            and _critic_passed(review_context)):
        try:
            bundle = (review_context or {})["two_bot"]["bundle"]
            graphic = jtwc_position_card.prepare(bundle, tweet_text)
        except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError):
            _record_save_rejection(bot_state=bot_state, event_id=event_id, score=score,
                                   kill_stage="jtwc_graphic_prepare", kill_reason="jtwc_graphic_unavailable", summary=None)
            return False
        review_context = {**(review_context or {}), jtwc_position_card.RECIPE: graphic}
    if tweet_type in (eccc_area_story.KIND, eccc_pressure_story.KIND):
        from src.media import eccc_area_card, eccc_pressure_card

        pressure = tweet_type == eccc_pressure_story.KIND
        card = eccc_pressure_card if pressure else eccc_area_card
        if card.has_recipe({"review_context": review_context}):
            return False  # Only this admission path creates the automatic recipe.
        if card.enabled() and publication_policy["enabled"] and autoship_on_critic_pass_enabled():
            try:
                bundle = (review_context or {})["two_bot"]["bundle"]
                graphic = card.prepare(bundle, tweet_text)
            except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError):
                source = "eccc_pressure" if pressure else "eccc"
                _record_save_rejection(bot_state=bot_state, event_id=event_id, score=score,
                                       kill_stage=f"{source}_graphic_prepare", kill_reason=f"{source}_graphic_unavailable",
                                       summary=None)
                return False
            # This enters the existing evidence fingerprint before model review
            # binding and automatic approval are recorded. A recipe never
            # substitutes for those checks.
            review_context = {**(review_context or {}), card.RECIPE: graphic}
    if tweet_type == nws_rain_story.KIND:
        from src.media import nws_rain_card

        if nws_rain_card.has_recipe({"review_context": review_context}):
            return False
        try:
            bundle = (review_context or {})["two_bot"]["bundle"]
            graphic = nws_rain_card.prepare(bundle, tweet_text)
        except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError):
            _record_save_rejection(bot_state=bot_state, event_id=event_id, score=score,
                                   kill_stage="nws_rain_graphic_prepare", kill_reason="nws_rain_graphic_unavailable",
                                   summary=None)
            return False
        review_context = {**(review_context or {}), nws_rain_card.RECIPE: graphic}
    if tweet_type in {jma_snow_story.KIND, nws_snow_story.KIND}:
        from src.media import jma_snow_card, nws_snow_card

        snow_card = jma_snow_card if tweet_type == jma_snow_story.KIND else nws_snow_card
        source = "jma_snow" if snow_card is jma_snow_card else "nws_snow"
        if any(card.has_recipe({"review_context": review_context}) for card in (jma_snow_card, nws_snow_card)):
            return False
        try:
            bundle = (review_context or {})["two_bot"]["bundle"]
            graphic = snow_card.prepare(bundle, tweet_text)
        except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError):
            _record_save_rejection(bot_state=bot_state, event_id=event_id, score=score,
                                   kill_stage=f"{source}_graphic_prepare", kill_reason=f"{source}_graphic_unavailable",
                                   summary=None)
            return False
        review_context = {**(review_context or {}), snow_card.RECIPE: graphic}
    if tweet_type in {arpae_reno_story.KIND, asuncion_river_story.KIND, gwis_wildfire_story.KIND,
                      mato_grosso_flood_story.KIND, spc_tornado_story.KIND, wis2_wind_story.KIND}:
        from src.media import arpae_reno_card, asuncion_river_card, gwis_wildfire_card, mato_grosso_flood_card, spc_tornado_card, wis2_wind_card

        source, source_card = {
            spc_tornado_story.KIND: ("spc", spc_tornado_card),
            arpae_reno_story.KIND: ("reno", arpae_reno_card),
            asuncion_river_story.KIND: ("asuncion", asuncion_river_card),
            gwis_wildfire_story.KIND: ("gwis", gwis_wildfire_card),
            mato_grosso_flood_story.KIND: ("mato", mato_grosso_flood_card),
            wis2_wind_story.KIND: ("wis2", wis2_wind_card),
        }[tweet_type]

        if source_card.has_recipe({"review_context": review_context}):
            return False
        try:
            bundle = (review_context or {})["two_bot"]["bundle"]
            graphic = source_card.prepare(bundle, tweet_text)
        except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError):
            _record_save_rejection(bot_state=bot_state, event_id=event_id, score=score,
                                   kill_stage=f"{source}_graphic_prepare", kill_reason=f"{source}_graphic_unavailable",
                                   summary=None)
            return False
        review_context = {**(review_context or {}), source_card.RECIPE: graphic}
    imerg_graphic_hold = None
    if tweet_type == rainfall_observed.KIND:
        from src.media import imerg_grid_card

        if imerg_grid_card.has_recipe({"review_context": review_context}):
            return False
        bundle = (review_context or {}).get("two_bot", {}).get("bundle")
        if (publication_policy["enabled"] and imerg_grid_card.admission_enabled()
                and imerg_grid_card.contextual(bundle)):
            try:
                graphic = imerg_grid_card.prepare(bundle, tweet_text, now=clock)
            except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError):
                imerg_graphic_hold = "imerg_graphic_unavailable"
            else:
                review_context = {**(review_context or {}), imerg_grid_card.RECIPE: graphic}
    place_facts = resolve_admission_place_facts(planning_state, event_id)
    plan = plan_draft_admission(planning_state, text=tweet_text, tweet_type=tweet_type, place_facts=place_facts,
        event_id=event_id, draft_id=f"draft_{clock.strftime('%Y%m%d_%H%M%S')}_{len(bot_state.get('drafts', []))}",
        at=clock, editorial_policy=current_editorial_policy(), score=score.as_dict() if score else None,
        candidates=candidates, candidate_score=candidate_score, review_context=review_context,
        evaluator_metadata=evaluator_metadata, city=city, tweet_date=tweet_date, cooldown_exempt=cooldown_exempt)
    if plan.draft is None:
        for decision in plan.suppressions:
            _record_save_rejection(bot_state=bot_state, **decision)
        print(f"[draft] Not saved: {plan.reason}")
        return False
    draft = plan.draft
    policy = ApprovalPolicy(**draft["approval_policy"])
    citation = detect_impact_citation(tweet_text, review_context)
    history_status = legacy_publication_status(bot_state, event_id)

    # The hard automatic TEXT cap applies to both arming paths below. A longer
    # complete draft is saved for ordinary manual review, never shortened.
    from src.editorial.automatic_text import automatic_text_hold
    text_hold = automatic_text_hold(tweet_text)
    source_hold = air_quality_admission or imerg_graphic_hold
    if tweet_type == nwps_observed_stage.KIND and not astor_eligible:
        source_hold = "nwps_observed_stage_review_only"
    if source_hold is None and publication_policy["enabled"] and autoship_on_critic_pass_enabled():
        from src.data.ghcn_publication import automatic_calendar_hold
        source_hold = automatic_calendar_hold(draft, now=clock, minimum_delay=timedelta(minutes=90))
    if source_hold is None and tweet_type in ("air_quality_hazard", "dust_event"):
        from src.data import air_quality_current
        if air_quality_current.auto_text_enabled(tweet_type):
            source_hold = air_quality_current.auto_text_hold(draft, planning_state, clock, live=False)
    if source_hold is None and tweet_type in ("official_warning", "nhc_advisory", "severe_weather"):
        from src.editorial import warning_automatic
        if warning_automatic.auto_text_enabled(tweet_type):
            # Admission already re-read the family's current source; these are the
            # text-only, qualified-copy and episode/update rules for automatic text.
            source_hold = warning_automatic.auto_text_hold(draft, planning_state, clock)
    if text_hold is not None:
        draft["automatic_text_hold"] = text_hold  # Save-time record; send recomputes from the text.
    elif source_hold is not None:
        draft["automatic_source_hold"] = source_hold  # Manual review stays available.
    elif (
        publication_policy["enabled"]
        and not citation.forced
        and history_status != "ambiguous"
        and autoship_on_critic_pass_enabled()
        and (tweet_type in AUTOSHIP_ALLOWLIST or astor_eligible)
        and not routine_airport_hold(tweet_type)
    ):
        # Phase B: when the flag is ON, this branch governs ALL auto-shipping for the
        # HARD allowlist types — including the armed_auto-policy (strong) variants, so
        # they no longer bare-post around the critic/freshness/idempotency guards.
        # A real critic PASS arms the guarded autoship path (approval_mode="auto" + a
        # delayed auto_approve_at — process_due_drafts needs BOTH — plus the marker
        # that scopes the posting-time guards). Anything else stays MANUAL
        # (fail-closed): a disabled/absent critic verdict never auto-ships.
        if _critic_passed(review_context) and review_is_current(draft):
            delay = policy.recommended_delay_minutes or 30
            from src.data.ghcn_publication import CALENDAR_TYPES, calendar_timing_hold
            requested_at = _utc_now_iso() if tweet_type in CALENDAR_TYPES or tweet_type == awc_gust.KIND else None
            due_at = _maybe_defer_auto_approve_at(_utc_after_minutes_iso(delay))
            timing_hold = (calendar_timing_hold(draft, now=_utc_now, publish_at=due_at)
                           if tweet_type in CALENDAR_TYPES else None)
            if timing_hold:
                draft["automatic_source_hold"] = timing_hold
            else:
                draft["auto_approve_at"] = due_at
                draft["auto_approve_requested_at"] = requested_at or _utc_now_iso()
                draft["approval_mode"] = "auto"
                draft["autoship_on_critic_pass"] = True
                authorize_draft(draft, "auto", publication_epoch=publication_policy["epoch"])
                if tweet_type == awc_gust.KIND:
                    # The approval's own clock is bound to the decision. Mutable
                    # scheduling fields cannot shorten its minimum review time.
                    authorized = _parse_iso_utc(draft["approval_binding"]["authorized_at"])
                    if authorized is None:
                        raise ValueError("Gust approval requires an aware authorization clock")
                    minimum_due = authorized + timedelta(minutes=delay)
                    due = _parse_iso_utc(draft["auto_approve_at"])
                    if due is None or due < minimum_due:
                        draft["auto_approve_at"] = _maybe_defer_auto_approve_at(minimum_due.isoformat().replace("+00:00", "Z"))
    elif (
        publication_policy["enabled"]
        and policy.mode == "armed_auto"
        and policy.recommended_delay_minutes
        and review_is_current(draft)
        and (draft.get("review_binding") or {}).get("kind") == "model"
    ):
        # Policy-only automation needs the same current review as critic autoship.
        draft["auto_approve_at"] = _maybe_defer_auto_approve_at(
            _utc_after_minutes_iso(policy.recommended_delay_minutes)
        )
        draft["auto_approve_requested_at"] = _utc_now_iso()
        draft["approval_mode"] = "policy_auto"
        authorize_draft(draft, "auto", publication_epoch=publication_policy["epoch"])

    if tweet_type == "official_warning":
        try:
            guard_warning_story(StoryBundle(**raw_bundle), candidate=tweet_text)
        except (WarningHold, TypeError, ValueError, AttributeError):
            return False
    if tweet_type == "nhc_advisory":
        try:
            guard_advisory_story(StoryBundle(**raw_bundle), candidate=tweet_text)
        except (WarningHold, TypeError, ValueError, AttributeError):
            return False
    bot_state["drafts"] = plan.state["drafts"]
    for decision in plan.suppressions:
        _record_save_rejection(bot_state=bot_state, **decision)
    # Retention belongs at state persistence, after cycle selection. Pruning
    # here could drop protected history and shift the cycle's starting index.
    print(f"[draft] Saved id={draft.get('id')} type={tweet_type}; text retained privately")
    return True


__all__ = [
    "_touch_draft",
    "can_draft_candidate",
    "save_draft",
]
