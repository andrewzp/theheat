"""Draft persistence helpers for orchestrator flows."""

from __future__ import annotations

from datetime import timedelta
import os

from src.editorial.publication import automatic_publication_policy
from src.editorial.scheduling import automatic_review_time, defer_to_engagement_window
from src.editorial.approval import (
    AUTOSHIP_ALLOWLIST,
    ApprovalPolicy,
    autoship_on_critic_pass_enabled,
    routine_airport_hold,
)
from src.editorial.newsworthiness import detect_impact_citation
from src.editorial.revisions import (
    authorize_draft, has_pending_delivery_evidence, review_is_current,
)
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
    _same_day_pending_matches, observed_report_delivery_held,
)
from src.orchestrator.suppression import _current_suppression_ctx, _record_downstream_suppression, _record_save_rejection
from src.state_schema import BotState
from src.data.places import event_identity, legacy_publication_status
from src.data.fire_identity import legacy_history_reason


def _touch_draft(draft: dict) -> None:
    draft["updated_at"] = _utc_now_iso()


def can_draft_candidate(bot_state: BotState, candidate, *, after_pending_cleanup: bool = False) -> tuple[bool, str]:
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
        if stage_hold := nwps_observed_stage.generation_hold(bundle, _utc_now()):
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
    if observed_report_delivery_held(bot_state, getattr(candidate, "legacy_type", ""), event_id):
        return False, "publication_history"

    from src.data import coastal_observed, rainfall_observed, regional_observations
    if hold := regional_observations.bundle_time_hold(
        bundle, now=_utc_now(), expected_event_id=event_id, expected_kind=getattr(candidate, "legacy_type", ""),
        required=getattr(candidate, "source", None) == "regional_observed",
    ):
        return False, hold
    if getattr(bundle, "signal_kind", None) == coastal_observed.KIND:
        if hold := coastal_observed.legacy_station_day_hold(bundle, bot_state):
            return False, hold
    if getattr(bundle, "signal_kind", None) == rainfall_observed.KIND:
        if hold := rainfall_observed.legacy_point_day_hold(bundle, bot_state):
            return False, hold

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
        collisions = list(_same_day_pending_matches(drafts, city, tweet_date, place_id=place_id))
        if any(has_pending_delivery_evidence(other, bot_state) for _, other in collisions):
            return False, "pending_delivery_unresolved"
        if collisions and after_pending_cleanup:
            from src.orchestrator.triage import projected_pending_cleanup

            projected = projected_pending_cleanup(bot_state, now=_utc_now())
            collisions = list(_same_day_pending_matches(projected, city, tweet_date, place_id=place_id))
        if collisions:
            _, other = collisions[0]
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


def _record_source_save_hold(
    bot_state: BotState, event_id: str, score: EditorialScore | None, *, source: str, stage: str, reason: str,
) -> None:
    ctx = _current_suppression_ctx()
    if ctx is not None and ctx["bot_state"] is bot_state and ctx.get("run_id"):
        _record_downstream_suppression(
            bot_state=bot_state, source=source, run_id=ctx["run_id"], event_id=event_id,
            score=score, kill_stage=stage, kill_reason=reason, summary=None,
        )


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
    if observed_report_delivery_held(bot_state, tweet_type, event_id):
        return False
    from src.data import nws_completed_rainfall, nwps_observed_stage, rainfall_observed
    rainfall_draft = {"type": tweet_type, "event_id": event_id, "text": tweet_text,
                      "review_context": review_context}
    if nwps_observed_stage.review_only(rainfall_draft):
        from src.two_bot.types import StoryBundle
        if tweet_type != nwps_observed_stage.KIND:
            return False
        try:
            bundle = StoryBundle(**(review_context or {})["two_bot"]["bundle"])
        except (KeyError, TypeError, ValueError):
            return False
        if (bundle.event_id != event_id or nwps_observed_stage.generation_hold(bundle, clock)
                or nwps_observed_stage.copy_hold(bundle, tweet_text)):
            return False
    if nws_completed_rainfall.is_draft(rainfall_draft):
        from src.editorial.automatic_text import automatic_text_hold as source_text_hold

        if nws_completed_rainfall.operation_hold(event_id, bot_state) or source_text_hold(tweet_text):
            return False
        if hold := (nws_completed_rainfall.draft_hold(rainfall_draft, clock=_utc_now, live=True, pending_delay=True)
                    or nws_completed_rainfall.operation_hold(event_id, bot_state)):
            print(f"[draft] Not saved: {hold}")
            return False
    if rainfall_hold := rainfall_observed.current_draft_hold(
        rainfall_draft, live=True, now=_utc_now,
        minimum_delay=timedelta(minutes=rainfall_observed.AUTO_DELAY_MINUTES),
    ):
        if rainfall_hold in (
            *rainfall_observed.CURRENT_SOURCE_FAILURES,
            rainfall_observed.SOURCE_WINDOW_SHORT,
            rainfall_observed.SOURCE_WINDOW_EXPIRED,
        ):
            _record_source_save_hold(bot_state, event_id, score, source="gpm_imerg",
                                     stage="rainfall_save_source", reason=rainfall_hold)
        return False
    if rainfall_observed.operation_hold(rainfall_draft, bot_state):
        return False
    from src.data import awc_gust, awc_observed
    if tweet_type == awc_gust.KIND:
        bundle = (review_context or {}).get("two_bot", {}).get("bundle", {})
        if awc_gust.operation_hold(bundle, bot_state, now=_utc_now):
            return False
    awc_draft = {"type": tweet_type, "event_id": event_id, "text": tweet_text,
                 "review_context": review_context}
    if hold := awc_observed.current_draft_hold(awc_draft, live=True, now=_utc_now):
        if tweet_type == awc_observed.KIND and hold == "awc_observation_expired":
            _record_source_save_hold(bot_state, event_id, score, source="awc_observed",
                                     stage="awc_save_source", reason=hold)
        return False
    if tweet_type == "coastal_observed_report":
        from src.data import coastal_observed
        from src.editorial.coastal_copy import current_draft_hold as coastal_draft_hold

        coastal_draft = {"type": tweet_type, "event_id": event_id,
                         "text": tweet_text, "review_context": review_context}
        if (coastal_draft_hold(coastal_draft, live=True, now=_utc_now)
                or coastal_observed.legacy_station_day_hold(coastal_draft, bot_state)):
            return False
    if tweet_type == "monthly_climate_report":
        from src.data.c3s_monthly import current_draft_hold
        if current_draft_hold({"type": tweet_type, "review_context": review_context}, live=True, now=clock):
            return False
    from src.data import c3s_daily_record

    daily_report = tweet_type == c3s_daily_record.KIND
    if daily_report and c3s_daily_record.operation_hold(event_id, bot_state):
        return False
    if c3s_daily_record.current_draft_hold(
            {"type": tweet_type, "event_id": event_id, "text": tweet_text, "review_context": review_context},
            clock=_utc_now, live=True, for_save=True):
        return False
    if daily_report and c3s_daily_record.operation_hold(event_id, bot_state):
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
            bot_state, clock=_utc_now):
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

    publication_policy = automatic_publication_policy(bot_state)
    # The hard automatic TEXT cap applies to both arming paths below. A longer
    # complete draft is saved for ordinary manual review, never shortened.
    from src.editorial.automatic_text import automatic_text_hold
    text_hold = automatic_text_hold(tweet_text)
    source_hold = air_quality_admission
    nws_auto = False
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
            nws_auto = tweet_type == "severe_weather"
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
        and tweet_type in AUTOSHIP_ALLOWLIST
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
            timing_hold = (calendar_timing_hold(draft, now=_utc_now, publish_at=due_at, bot_state=planning_state)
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
        if nws_auto:
            from src.editorial.warning_automatic import draft_bundle
            from src.orchestrator.nws_publication import nws_generation_hold

            # Keep the original pending draft until the provisional binding's
            # full review delay fits the source window.
            armed = authorize_draft(draft.copy(), "auto", publication_epoch=publication_policy["epoch"])
            requested_at = armed["approval_binding"]["authorized_at"]
            checked_at = _parse_iso_utc(requested_at)
            if checked_at is None:
                draft["automatic_source_hold"] = "nws_source_time_invalid"
            else:
                publish_at = automatic_review_time(checked_at + timedelta(minutes=policy.recommended_delay_minutes))
                hold = nws_generation_hold(draft_bundle(armed) or {}, now=checked_at, publish_at=publish_at,
                                           bot_state=bot_state)
                if hold:
                    draft["automatic_source_hold"] = hold
                else:
                    armed["auto_approve_at"] = publish_at.isoformat().replace("+00:00", "Z")
                    armed["auto_approve_requested_at"] = requested_at
                    armed["approval_mode"] = "policy_auto"
                    draft.update(armed)
        else:
            draft["auto_approve_at"] = _maybe_defer_auto_approve_at(
                _utc_after_minutes_iso(policy.recommended_delay_minutes)
            )
            draft["auto_approve_requested_at"] = _utc_now_iso()
            draft["approval_mode"] = "policy_auto"
            authorize_draft(draft, "auto", publication_epoch=publication_policy["epoch"])

    if tweet_type == awc_observed.KIND and "auto_approve_at" in draft:
        due = _parse_iso_utc(draft["auto_approve_at"])
        if due is None:
            return False
        clock = _utc_now()
        if hold := awc_observed.current_draft_hold(draft, now=max(due, clock)):
            if hold == "awc_observation_expired" and not awc_observed.current_draft_hold(draft, now=clock):
                hold = awc_observed.SOURCE_WINDOW_SHORT
            _record_source_save_hold(bot_state, event_id, score, source="awc_observed",
                                     stage="awc_save_source", reason=hold)
            return False
    if tweet_type == rainfall_observed.KIND and "auto_approve_at" in draft:
        due = _parse_iso_utc(draft["auto_approve_at"])
        if due is None:
            return False
        clock = _utc_now()
        if hold := rainfall_observed.current_draft_hold(draft, now=max(due, clock)):
            if hold == rainfall_observed.SOURCE_WINDOW_EXPIRED:
                expired_now = rainfall_observed.current_draft_hold(draft, now=clock) == hold
                reason = hold if expired_now else rainfall_observed.SOURCE_WINDOW_SHORT
                _record_source_save_hold(bot_state, event_id, score, source="gpm_imerg",
                                         stage="rainfall_save_source", reason=reason)
            return False
    if tweet_type == "coastal_observed_report" and "auto_approve_at" in draft:
        due = _parse_iso_utc(draft["auto_approve_at"])
        if due is None:
            return False
        if hold := coastal_draft_hold(draft, now=max(due, _utc_now())):
            _record_source_save_hold(
                bot_state, event_id, score, source="water_levels", stage="coastal_save_source",
                reason=coastal_observed.SOURCE_WINDOW_SHORT if hold == "coastal_source_expired" else hold,
            )
            return False
    if tweet_type == nws_completed_rainfall.KIND:
        if nws_completed_rainfall.operation_hold(event_id, bot_state):
            return False
        due = _parse_iso_utc(draft.get("auto_approve_at", ""))
        if due is None or nws_completed_rainfall.draft_hold(draft, clock=lambda: max(due, _utc_now())):
            return False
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
    if daily_report and c3s_daily_record.current_draft_hold(draft, clock=_utc_now, live=False, for_save=True):
        return False
    if observed_report_delivery_held(bot_state, tweet_type, event_id):
        return False
    from src.data import regional_observations
    if hold := regional_observations.draft_time_hold(draft, now=_utc_now()):
        _record_save_rejection(bot_state=bot_state, event_id=event_id, score=score,
                               kill_stage="regional_save_source", kill_reason=hold, summary=None)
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
