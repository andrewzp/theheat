"""Posting and publish queue modes."""

from __future__ import annotations
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
import re
from zoneinfo import ZoneInfo
from src.data.fire_identity import legacy_history_reason
from src.data.places import has_unregistered_identity, legacy_publication_status, requires_identity_review

from copy import deepcopy
from src.posting import outbox_outcome
from src.posting.twitter import sender_text_source

# ruff: noqa: F403,F405
from src.orchestrator.common import *
from src.editorial.approval import (
    AUTOSHIP_ALLOWLIST,
    autoship_max_age_hours,
    autoship_on_critic_pass_enabled,
)
from src.editorial.publication import automatic_approval_allowed, observe_publication_policy
from src.orchestrator.draft_save import _critic_passed
from src.editorial.automatic_text import HOLD_MESSAGES, automatic_text_hold
from src.orchestrator.nws_publication import current_nws_source as _retained_nws_source
from src.editorial.revisions import (
    approval_is_current,
    binding_matches,
    draft_identity,
    has_unresolved_publish,
    fingerprint,
    publication_observation,
    recorded_no_send,
    revoke_approval,
)


_MIN_AUTOMATIC_SPACING_MIN = 60
_MAX_EASTERN_DAILY_POSTS = 6
_PUBLISH_TIME_ZONE = ZoneInfo("America/New_York")


def _current_nws_source(draft, *, live, bot_state=None):
    # The supplied-warning seam has no implicit URL lookup. Without its owner's
    # independently current input this family stops before paid safety/transport.
    from src.editorial.nhc_advisory_runtime import current_advisory_source
    from src.editorial.warning_runtime import current_warning_source
    from src.two_bot.intern.nwps_forecast import current_nwps_forecast
    from src.data.c3s_monthly import current_draft_hold
    from src.editorial.nino12_monthly_story import current_draft_hold as nino12_draft_hold
    from src.editorial.ina_river_story import draft_hold as ina_draft_hold
    from src.editorial.spc_tornado_story import draft_hold as spc_draft_hold
    from src.editorial.arpae_reno_story import draft_hold as reno_draft_hold
    from src.editorial.asuncion_river_story import draft_hold as asuncion_draft_hold
    from src.editorial.gwis_wildfire_story import draft_hold as gwis_draft_hold
    from src.editorial.wis2_wind_story import draft_hold as wis2_draft_hold
    from src.editorial.eccc_area_story import draft_hold as eccc_draft_hold
    from src.editorial.eccc_pressure_story import draft_hold as eccc_pressure_draft_hold
    from src.editorial.jtwc_position_story import draft_hold as jtwc_position_draft_hold
    from src.editorial.cge_flood_story import draft_hold as cge_draft_hold
    from src.editorial.mato_grosso_flood_story import draft_hold as mato_draft_hold
    from src.editorial.jma_snow_story import draft_hold as jma_snow_draft_hold
    from src.editorial.nws_rain_story import draft_hold as nws_rain_draft_hold
    from src.editorial.nws_snow_story import draft_hold as nws_snow_draft_hold
    from src.data import coastal_observed, awc_observed, rainfall_observed, ghcn_publication, nwps_observed_stage

    if nwps_observed_stage.review_only(draft):
        return nwps_observed_stage.current_astor_draft_hold(draft, bot_state or {}, clock=_utc_now, live=live)
    calendar_hold = _current_calendar_automatic(draft, bot_state)
    if calendar_hold:
        return calendar_hold
    # An NHC advisory needs this process's own owner: static before intent,
    # a fresh fixed read at the live boundaries (manual entry, after intent).
    return (_airport_automatic_hold(draft)
            or coastal_observed.automatic_draft_hold(draft)
            or current_warning_source(draft) or current_advisory_source(draft, live=live)
            or _retained_nws_source(draft, live=live) or _current_hot10_source(draft)
            or _current_air_quality_source(draft, live=live) or _current_warning_auto_source(draft)
            or current_nwps_forecast(draft, live=live, clock=_utc_now)
            or current_draft_hold(draft, live=live, now=_utc_now())
            or nino12_draft_hold(draft, live=live, clock=_utc_now)
            or spc_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or reno_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or asuncion_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or gwis_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or wis2_draft_hold(draft, live=live, now=_utc_now, bot_state=bot_state)
            or ina_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or eccc_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or eccc_pressure_draft_hold(draft, live=live, now=_utc_now)
            or jtwc_position_draft_hold(draft, live=live, now=_utc_now,
                                        history=(bot_state or {}).get("cyclone_wind_history", {}))
            or cge_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or mato_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or nws_rain_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or jma_snow_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or nws_snow_draft_hold(draft, live=live, now=_utc_now, prior_drafts=(bot_state or {}).get("drafts", []))
            or coastal_observed.current_draft_hold(draft, live=live, now=_utc_now)
            or coastal_observed.legacy_station_day_hold(draft, bot_state)
            or awc_observed.current_draft_hold(draft, live=live, now=_utc_now)
            or _gust_operation_hold(draft, bot_state)
            or rainfall_observed.current_draft_hold(draft, live=live, now=_utc_now)
            or rainfall_observed.operation_hold(draft, bot_state)
            or ghcn_publication.current_draft_hold(draft, live=live, now=_utc_now)
            or _current_calendar_automatic(draft, bot_state))


def _gust_operation_hold(draft, bot_state):
    from src.data import awc_gust
    if draft.get("type") != awc_gust.KIND:
        return None
    try:
        bundle = draft["review_context"]["two_bot"]["bundle"]
    except (KeyError, TypeError):
        return "awc_gust_history_unavailable"
    return awc_gust.operation_hold(bundle, bot_state, now=_utc_now)


def _airport_automatic_hold(draft):
    # Existing automatic approvals may predate the reader-context policy.
    from src.editorial.approval import AIRPORT_READER_CONTEXT_HOLDS, routine_airport_hold

    approval = draft.get("approval_binding")
    if isinstance(approval, dict) and approval.get("mode") == "auto":
        kind = draft.get("type")
        if kind == "observed_metar_gust":
            return AIRPORT_READER_CONTEXT_HOLDS[kind]
        if isinstance(kind, str):
            return routine_airport_hold(kind)
    return None


def _current_calendar_automatic(draft, bot_state):
    """Calendar authority and timing stay current after safety, storage and I/O."""
    from src.data import ghcn_publication

    if not ghcn_publication.is_automatic_calendar(draft):
        return None
    if (not autoship_on_critic_pass_enabled()
            or not automatic_approval_allowed(draft, bot_state or {})
            or not _critic_passed(draft.get("review_context"))):
        return "ghcn_calendar_automatic_authority_changed"
    clock = _utc_now()
    try:
        created = _parse_iso_utc(draft.get("created_at"))
        requested = _parse_iso_utc(draft.get("auto_approve_requested_at"))
        due = _parse_iso_utc(draft.get("auto_approve_at"))
    except (AttributeError, TypeError, ValueError, OverflowError):
        return "ghcn_calendar_time_invalid"
    if (created is None or requested is None or due is None
            or due < max(created, requested) + timedelta(minutes=90)
            or due > clock):
        return "ghcn_calendar_review_window_not_due"
    return ghcn_publication.calendar_timing_hold(draft, now=clock)


def _current_warning_auto_source(draft) -> str | None:
    # An automatic warning binding keeps its opt-in eligibility (flag, text only,
    # qualified copy) at every send boundary. The family owner above re-reads the
    # source; this adds no read. Manual sends keep their existing gates.
    from src.editorial import warning_automatic
    if not warning_automatic.governs(draft):
        return None
    if (draft.get("approval_binding") or {}).get("mode") != "auto":
        return None
    return warning_automatic.auto_text_hold(draft)


def _current_air_quality_source(draft, *, live) -> str | None:
    # An automatic air-quality binding keeps its opt-in eligibility (flag, text
    # only, forecast wording, intact unexpired recent window) at every send
    # boundary. The one live re-read happens in process_due_drafts before safety,
    # never again after the durable intent. Manual sends keep their existing gates.
    del live  # Fixed bounded rules here; the single re-read is the caller's.
    if draft.get("type") not in ("air_quality_hazard", "dust_event"):
        return None
    if (draft.get("approval_binding") or {}).get("mode") != "auto":
        return None
    from src.data import air_quality_current
    return air_quality_current.auto_text_hold(draft, {}, _utc_now(), live=False)


def _current_hot10_source(draft) -> str | None:
    # The retained bulletin is the whole source: intact rows, leader day current.
    if draft.get("type") != "hot10":
        return None
    from src.editorial.hot10_contract import current_hold
    review, two_bot = draft.get("review_context"), None
    if isinstance(review, dict):
        two_bot = review.get("two_bot")
    return current_hold(two_bot.get("bundle") if isinstance(two_bot, dict) else None, _utc_now())


def _hold_nws_draft(draft: dict, reason: str) -> None:
    if reason.startswith("ghcn_") and draft.get("publish_outcome") in (None, "not_sent"):
        # A source refusal before the intent is proven not sent. Never replace
        # a submitted/unknown outcome with a fresh-source refusal.
        draft["publish_outcome"] = "not_sent"
    revoke_approval(draft)
    draft["status"] = "pending"
    draft["approval_mode"] = "manual"
    if reason == "nwps_observed_stage_review_only":
        draft["post_error"] = "This gauge comparison is available for review only."
        _touch_draft(draft)
        return
    if reason == "coastal_automatic_context_unverified":
        draft["post_error"] = "Automatic coastal coverage needs a separately verified level and supported context."
        _touch_draft(draft)
        return
    source_names: dict[object, str] = {"official_warning": "Official warning", "nhc_advisory": "NHC advisory",
                                       "hot10": "Hot10 bulletin", "air_quality_hazard": "PM2.5 forecast",
                                       "dust_event": "Dust forecast", "river_flood": "River forecast", "coastal_observed_report": "Observed coastal report",
                                       "ina_observed_river": "Observed river level",
                                       "arpae_observed_reno_flood": "Observed Reno River threshold",
                                       "asuncion_observed_river": "Observed Asunción river level",
                                       "gwis_observed_wildfire_area": "GWIS wildfire area estimate",
                                       "wis2_observed_coastal_wind": "Observed French coastal gusts",
                                       "observed_river_stage": "Observed river stage",
                                       "eccc_area_heat_records": "Environment Canada area record",
                                       "cge_observed_city_flood": "São Paulo flood bulletin",
                                       "mato_grosso_observed_flood": "Mato Grosso do Sul flood assessment",
                                       "nws_observed_rain_statement": "NWS reported storm rainfall",
                                       "jma_observed_snow_record": "JMA observed snowfall",
                                       "nws_observed_snow_record": "NWS Seattle completed snowfall",
                                       "observed_metar_contrast": "Observed airport report",
                                       "observed_metar_gust": "Observed airport gust",
                                       "nino12_monthly_sst_record": "NOAA monthly ocean record",
                                       "cyclone_south_pacific_rarity": "JTWC cyclone position"}
    source = "GHCN station record" if reason.startswith("ghcn_") else source_names.get(draft.get("type"), "NWS warning")
    draft["post_error"] = f"{source} needs fresh source review: {reason}"
    _touch_draft(draft)


def _demote_autoship_to_manual(draft: dict, reason: str) -> None:
    """Pull a marked auto-ship draft back to manual review (Phase B guard)."""
    revoke_approval(draft)
    draft["approval_mode"] = "manual"
    draft["post_error"] = reason
    _touch_draft(draft)


def _autoship_freshness_anchor(draft: dict):
    """Oldest of the draft's queue age and its source-observation date.

    ``created_at`` catches drafts that SAT in the queue; the source date
    (``tweet_date`` or the persisted bundle ``when``, e.g. a CO2/CH4 milestone's
    measurement date) catches a freshly-created draft built from stale upstream
    data. Either being older than the ceiling blocks the auto-ship.
    """
    anchors = [
        _parse_iso_utc(draft.get("created_at")),
        _parse_iso_utc(draft.get("tweet_date")),
    ]
    review = draft.get("review_context")
    bundle = review.get("two_bot", {}).get("bundle") if isinstance(review, dict) else None
    if draft.get("type") == "monthly_climate_report":
        # A completed-month finding is retrospective by design. Its actual
        # measurement period stays in bundle.when; queue age and independently
        # captured report retrieval bound this nominated publication instead.
        from src.data.c3s_monthly import validate_bundle
        try:
            report = validate_bundle(bundle, now=_utc_now())
            captured = _parse_iso_utc(report["retrieved_at"])
            created = _parse_iso_utc(draft.get("created_at"))
            if captured is None or created is None or created > _utc_now():
                raise ValueError("c3s_queue_time_invalid")
            return min(created, captured)
        except (ValueError, KeyError, TypeError):
            return datetime.min.replace(tzinfo=UTC)
    if draft.get("type") == "wis2_observed_coastal_wind":
        from src.editorial import wis2_wind_story

        try:
            capture = wis2_wind_story.validate_bundle(bundle)
            created = _parse_iso_utc(draft.get("created_at"))
            if created is None or not capture.observed_at <= created <= _utc_now():
                raise ValueError("wis2_queue_time_invalid")
            return capture.observed_at
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            return datetime.min.replace(tzinfo=UTC)
    if draft.get("type") == "gwis_observed_wildfire_area":
        from src.editorial import gwis_wildfire_story

        try:
            estimate = gwis_wildfire_story.validate_bundle(bundle)
            created = _parse_iso_utc(draft.get("created_at"))
            if created is None or not estimate.captured_at <= created <= _utc_now():
                raise ValueError("gwis_queue_time_invalid")
            return min(created, estimate.episode.latest_detection_day)
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            return datetime.min.replace(tzinfo=UTC)
    if draft.get("type") == "asuncion_observed_river":
        from src.editorial import asuncion_river_story

        try:
            stage = asuncion_river_story.validate_bundle(bundle)
            created = _parse_iso_utc(draft.get("created_at"))
            if created is None or not stage.retrieved_at <= created <= _utc_now():
                raise ValueError("asuncion_queue_time_invalid")
            return min(created, asuncion_river_story.earliest_possible_observation(stage))
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            return datetime.min.replace(tzinfo=UTC)
    if draft.get("type") == "eccc_area_heat_records":
        # The local calendar day stays in the claim. The dated agency issue
        # is the publication anchor, with a separate current-source bound.
        from src.editorial.eccc_area_story import validate_bundle as validate_eccc
        try:
            summary = validate_eccc(bundle)
            created = _parse_iso_utc(draft.get("created_at"))
            if created is None or created > _utc_now() or created < summary.retrieved_at:
                raise ValueError("eccc_queue_time_invalid")
            return min(created, summary.bulletin.issued_at)
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            return datetime.min.replace(tzinfo=UTC)
    if isinstance(bundle, dict):
        anchors.append(_parse_iso_utc(bundle.get("when")))
    valid = [a for a in anchors if a is not None]
    return min(valid) if valid else None


def _hot10_card_enabled() -> bool:
    return os.environ.get("THEHEAT_HOT10_CARD_ENABLED", "0") == "1"


def _log_publish_error(summary: str, error: Exception) -> None:
    if sender_text_source() == "state":
        print(summary)
    else:
        print(f"{summary}: {error!r}")


def _hot10_media_for_draft(draft: dict) -> tuple[bytes | None, str | None]:
    if not _hot10_card_enabled():
        return None, None
    # Images never gain automatic authority: an automatic send is always text only.
    if (draft.get("approval_binding") or {}).get("mode") != "manual":
        return None, None
    rows = draft.get("hot10_rows")
    if not isinstance(rows, list) or not rows:
        return None, None

    try:
        from src.media.hot10_card import (build_hot10_alt_text, hot10_bulletin_alt_text, render_hot10_bulletin,
                                          render_hot10_card)

        review, two_bot = draft.get("review_context"), None
        if isinstance(review, dict):
            two_bot = review.get("two_bot")
        bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
        if isinstance(bundle, dict) and bundle.get("signal_kind") == "hot10":
            # A qualified bulletin renders only from its exact retained rows, or not at all.
            return render_hot10_bulletin(bundle), hot10_bulletin_alt_text(bundle)
        return render_hot10_card(rows), build_hot10_alt_text(rows)
    except Exception as exc:
        _log_publish_error("[post] Hot 10 card render failed; posting text-only", exc)
        return None, None


def _coerce_publish_draft(draft_or_text: dict | str) -> dict:
    if isinstance(draft_or_text, dict):
        return draft_or_text
    return {"text": str(draft_or_text or "")}


def _publish_event_id(draft: dict, *, ensure: bool = True) -> str:
    event_id = str(draft.get("event_id") or draft.get("id") or "").strip()
    if not event_id:
        event_id = f"manual:{secrets.token_hex(8)}"
    if ensure:
        draft.setdefault("event_id", event_id)
    return event_id


def _publish_intent_id(draft: dict, event_id: str) -> str:
    return str(draft.get("publish_intent_id") or draft.get("id") or event_id)


def _publish_ledger(bot_state: BotState) -> dict:
    ledger = bot_state.get("publish_ledger")
    if not isinstance(ledger, dict):
        ledger = {}
        bot_state["publish_ledger"] = ledger
    return ledger


def _reconcile_publish_ledger(bot_state: BotState) -> None:
    """Repair matching receipts without erasing unknown delivery evidence."""
    ledger = _publish_ledger(bot_state)
    for event_id, row in list(ledger.items()):
        if not isinstance(row, dict):
            continue
        tweet_id = row.get("tweet_id")
        if tweet_id:
            for draft in bot_state.get("drafts", []):
                if _publish_event_id(draft, ensure=False) != event_id:
                    continue
                if draft.get("status") == "posted":
                    continue
                receipt_view = {**draft, "status": "posted", "publish_outcome": "confirmed"}
                if not binding_matches(draft, row) or has_unresolved_publish(receipt_view, bot_state):
                    draft["post_error"] = "Published receipt belongs to another or unverified revision; reconcile before publishing"
                    _touch_draft(draft)
                    continue
                draft["status"] = "posted"
                draft["publish_outcome"] = "confirmed"
                draft["tweet_id"] = str(tweet_id)
                draft["posted_at"] = row.get("confirmed_at") or row.get("at") or _utc_now_iso()
                draft["last_publish_attempt_at"] = (
                    row.get("at") or draft.get("last_publish_attempt_at") or draft["posted_at"]
                )
                draft.pop("auto_approve_at", None)
                draft.pop("auto_approve_requested_at", None)
                draft.pop("post_error", None)
                draft.pop("publish_intent_id", None)
                _touch_draft(draft)
                print(f"[post] Repaired posted draft {draft.get('id') or event_id} from publish ledger")
            continue
        # Absence of a receipt does not establish absence of publication. Keep
        # legacy, submitted and unknown attempts regardless of elapsed time.


def _publish_intent_in_progress(draft: dict, bot_state: BotState) -> bool:
    return has_unresolved_publish(draft, bot_state)


def _min_tweet_spacing() -> timedelta:
    raw = os.environ.get("THEHEAT_MIN_TWEET_SPACING_MIN", str(_MIN_AUTOMATIC_SPACING_MIN))
    try:
        minutes = max(_MIN_AUTOMATIC_SPACING_MIN, int(raw))
        return timedelta(minutes=minutes)
    except (ValueError, OverflowError):
        return timedelta(minutes=_MIN_AUTOMATIC_SPACING_MIN)


def _cadence_time(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return _parse_iso_utc(value)
    except OverflowError:
        return None


def _cadence_receipt_id(value) -> str:
    # Legacy rows may have a numeric ID. Count spelling variants of that ID once.
    if type(value) is int and 0 < value < 10**80:
        value = str(value)
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value) is None:
        return ""
    return value.lstrip("0") if value.isdecimal() else value


def _draft_post_times(bot_state: BotState):
    for draft in bot_state.get("drafts", []):
        if not isinstance(draft, dict) or draft.get("status") != "posted":
            continue
        posted_at = _cadence_time(draft.get("posted_at"))
        if posted_at is not None:
            yield _cadence_receipt_id(draft.get("tweet_id")), posted_at


def _ledger_attempts(bot_state: BotState, *, exclude_attempt: dict | None = None):
    ledger = bot_state.get("publish_ledger") or {}
    if not isinstance(ledger, dict):
        return
    pending = list(ledger.values())
    seen: set[int] = set()
    while pending:
        row = pending.pop()
        if not isinstance(row, dict) or id(row) in seen:
            continue
        seen.add(id(row))
        if row is not exclude_attempt and row.get("preserved_evidence_only") is not True:
            yield row
        conflicts = row.get("attempt_conflicts")
        if isinstance(conflicts, list):
            pending.extend(conflicts)


def _receipt_time(row: dict) -> tuple[str, datetime] | None:
    tweet_id = _cadence_receipt_id(row.get("tweet_id"))
    if not tweet_id or ("phase" in row and row["phase"] != "confirmed"):
        return None
    posted_at = _cadence_time(row.get("confirmed_at") or row.get("at"))
    return (tweet_id, posted_at) if posted_at else None


def _last_posted_at(bot_state: BotState):
    latest = max((posted_at for _, posted_at in _draft_post_times(bot_state)), default=None)
    for row in _ledger_attempts(bot_state):
        if receipt := _receipt_time(row):
            possible_clocks = (latest, receipt[1], _cadence_time(row.get("at")))
            latest = max(clock for clock in possible_clocks if clock is not None)
    return latest


def _possible_create_times(row: dict) -> tuple[datetime, ...]:
    if _receipt_time(row) is not None or recorded_no_send(row):
        return ()
    outcome = row.get("delivery_outcome")
    if (row.get("phase") == "unknown" and isinstance(outcome, dict)
            and outcome.get("status") == "unknown" and outcome.get("proof") is None
            and outcome.get("stage") in ("upload", "alt")
            and outcome.get("reason") == f"{outcome['stage']}_response_missing"):
        return ()  # The transport stopped before it could call Create.
    return tuple(clock for field in ("at", "delivery_observed_at", "confirmed_at")
                 if (clock := _cadence_time(row.get(field))) is not None)


def _eastern_day(value: datetime) -> date:
    return value.astimezone(_PUBLISH_TIME_ZONE).date()


def _daily_slots_used(bot_state: BotState, day: date, *, exclude_attempt: dict | None = None) -> int:
    receipts = {tweet_id for tweet_id, at in _draft_post_times(bot_state) if tweet_id and _eastern_day(at) == day}
    resolved, possible = set(), set()
    for row in _ledger_attempts(bot_state, exclude_attempt=exclude_attempt):
        intent = row.get("intent_id")
        submitted = _cadence_time(row.get("at"))
        key = (intent, submitted) if isinstance(intent, str) and intent and submitted is not None else id(row)
        if receipt := _receipt_time(row):
            tweet_id, confirmed_at = receipt
            resolved.add(key)
            # An inverted clock leaves the dispatch day possible. Reserve a
            # slot there without reporting a second confirmed X publication.
            if (_eastern_day(confirmed_at) == day
                    or submitted is not None and submitted > confirmed_at and _eastern_day(submitted) == day):
                receipts.add(tweet_id)
        elif any(_eastern_day(clock) == day for clock in _possible_create_times(row)):
            possible.add(key)
    return len(receipts) + len(possible - resolved)


def _automatic_cadence_deferral(
    bot_state: BotState, now: datetime, *, exclude_attempt: dict | None = None,
) -> str | None:
    spacing = _min_tweet_spacing()
    last_post = _last_posted_at(bot_state)
    if last_post is not None and now - last_post < spacing:
        return "spacing_deferred"
    if any(now - clock < spacing
           for row in _ledger_attempts(bot_state, exclude_attempt=exclude_attempt)
           for clock in _possible_create_times(row)):
        return "uncertain_delivery_deferred"
    if _daily_slots_used(bot_state, _eastern_day(now), exclude_attempt=exclude_attempt) >= _MAX_EASTERN_DAILY_POSTS:
        return "daily_cadence_deferred"
    return None


def _record_published_two_bot_memory(bot_state: BotState, draft: dict) -> None:
    try:
        from src.two_bot.memory import record_published_draft

        record_published_draft(bot_state, draft)
    except Exception as exc:  # noqa: BLE001
        _log_publish_error("[post] Failed to record two-bot publish memory", exc)


def _automatic_policy_permits(draft: dict) -> bool:
    policy = draft.get("approval_policy")
    if not isinstance(policy, dict) or policy.get("can_auto_approve") is False:
        return False
    mode = policy.get("mode")
    return mode == "armed_auto" or (mode == "suggested_auto" and draft.get("approval_mode") == "auto")


def _persisted_create_hold(snapshot: dict, event_id: str, row: dict, mode: str | None) -> str | None:
    """Recheck the saved publication intent and cadence immediately before X Create."""
    withdrawn = "publication_authority_withdrawn"
    try:
        latest = state.read_state()
    except state.StateReadError:
        return withdrawn
    ledger = latest.get("publish_ledger") or {}
    if not isinstance(ledger, dict):
        return withdrawn
    stored = ledger.get(event_id)
    attempt_fields = ("intent_id", "at", "content_revision", "text", "text_sha256",
                      "evidence_sha256", "delivery_identity")
    if (not isinstance(stored, dict) or stored.get("phase") != "submitted"
            or any(stored.get(key) is not None for key in (
                "tweet_id", "confirmed_at", "delivery_observed_at", "delivery_outcome",
            ))
            or any(stored.get(key) != row.get(key) for key in attempt_fields)
            or event_id in (latest.get("posted_events") or [])):
        return withdrawn
    matches = [draft for draft in latest.get("drafts", []) if draft.get("id") == snapshot.get("id")]
    if len(matches) != 1:
        return withdrawn
    current = matches[0]
    if (current.get("type") != snapshot.get("type") or current.get("status") != snapshot.get("status")
            or current.get("publish_outcome") != "submitted" or current.get("last_publish_attempt_at") != stored.get("at")):
        return withdrawn
    if mode == "auto" and (not _automatic_policy_permits(current)
                           or any(current.get(key) != snapshot.get(key)
                                  for key in ("auto_approve_at", "auto_approve_requested_at"))):
        return withdrawn
    from src.data import nwps_observed_stage

    if event_id.startswith(nwps_observed_stage.ASTOR_EVENT_PREFIX):
        if current.get("status") != "pending" or nwps_observed_stage.current_astor_draft_hold(
            current, latest, clock=_utc_now, live=False,
        ):
            return withdrawn
    if snapshot.get("type") == "satellite_precipitation_report":
        from src.data.rainfall_observed import operation_hold
        if operation_hold(current, latest):
            return withdrawn
    from src.editorial import (
        arpae_reno_story, asuncion_river_story, eccc_area_story, eccc_pressure_story, gwis_wildfire_story, jma_snow_story,
        mato_grosso_flood_story, nws_snow_story, spc_tornado_story, wis2_wind_story,
    )

    from src.media import ghcn_record_card

    if ghcn_record_card.has_recipe(snapshot) and (
        _current_calendar_automatic(current, latest) or ghcn_record_card.hold(current, now=_utc_now)
    ):
        return withdrawn
    if snapshot.get("type") == wis2_wind_story.KIND and wis2_wind_story.draft_hold(
        current, now=_utc_now, live=False, bot_state=latest,
    ):
        return withdrawn
    for source_story in (arpae_reno_story, asuncion_river_story, eccc_area_story, gwis_wildfire_story, jma_snow_story,
                         mato_grosso_flood_story, nws_snow_story, spc_tornado_story):
        if snapshot.get("type") == source_story.KIND and source_story.draft_hold(
            current, now=_utc_now, live=False, prior_drafts=latest.get("drafts", []),
        ):
            return withdrawn
    if eccc_pressure_story.draft_hold(current, now=_utc_now, live=False):
        return withdrawn
    from src.editorial import jtwc_position_story
    if jtwc_position_story.draft_hold(current, now=_utc_now, live=False,
                                      history=latest.get("cyclone_wind_history", {})):
        return withdrawn
    if (current.get("status") not in ("pending", "approved") or current.get("event_id") != event_id
            or not binding_matches(current, stored) or current.get("approval_binding") != snapshot.get("approval_binding")
            or not approval_is_current(current, mode)
            or (mode == "auto" and not automatic_approval_allowed(current, latest))):
        return withdrawn
    # Project only this exact reservation as unsent for the ordinary
    # prior-delivery check. Never write this view or drop its conflict rows.
    prior_delivery = {"phase": "not_sent", "attempt_conflicts": stored.get("attempt_conflicts", [])}
    if has_unresolved_publish(
        {**current, "publish_outcome": "not_sent"},
        {**latest, "publish_ledger": {**ledger, event_id: prior_delivery}},
    ):
        return withdrawn
    if mode == "auto":
        # This reservation has not called Create. Keep all other ledger
        # entries, including unresolved conflicts nested under this intent.
        return _automatic_cadence_deferral(latest, _utc_now(), exclude_attempt=stored)
    return None


def post_approved(draft_or_text: dict | str, bot_state: BotState) -> str:
    """Post current authorized copy, retaining the exact submitted revision.

    Every submission requires a retained, reviewed draft and exact approval.
    """
    if not state.check_daily_cap(bot_state):
        print("[post] Daily tweet cap reached, skipping")
        return "failed"

    draft = _coerce_publish_draft(draft_or_text)
    from src.editorial.observed_scope import MESSAGE, story_hold
    if scope_hold := story_hold(draft):
        # Keep any unresolved delivery ledger intact. Scope withdrawal cannot
        # erase evidence of an earlier send or authorize another attempt.
        draft["post_error"] = scope_hold + ": " + MESSAGE
        _touch_draft(draft)
        return "failed"
    tracked = bool(draft.get("id") or draft.get("event_id") or draft.get("approval_binding"))
    if not tracked or not draft.get("id"):
        print("[post] Untracked text cannot publish; create and review a sourced draft")
        return "failed"
    mode = (draft.get("approval_binding") or {}).get("mode")
    if airport_hold := _airport_automatic_hold(draft):
        draft["post_error"] = airport_hold
        _touch_draft(draft)
        return "failed"
    if calendar_hold := _current_calendar_automatic(draft, bot_state):
        _hold_nws_draft(draft, calendar_hold)
        return "failed"
    if mode == "auto" and not automatic_approval_allowed(draft, bot_state):
        draft["post_error"] = "Automatic publication paused or approval belongs to an obsolete release epoch"
        return "failed"
    if tracked:
        mode = (draft.get("approval_binding") or {}).get("mode")
        if not approval_is_current(draft, mode):
            draft["post_error"] = "Current revision needs review and approval before publishing"
            _touch_draft(draft)
            return "failed"
        if (mode == "manual" and draft.get("status") != "approved") or (
            mode == "auto" and draft.get("status") != "pending"
        ):
            draft["post_error"] = "Draft is not in an authorized publication state"
            _touch_draft(draft)
            return "failed"
        if has_unresolved_publish(draft, bot_state):
            draft["post_error"] = "Publication outcome unresolved; reconcile before another attempt"
            _touch_draft(draft)
            return "failed"
        if mode == "auto" and (draft.get("approval_policy") or {}).get("can_auto_approve") is False:
            draft["post_error"] = "Auto-approval blocked by policy"
            _touch_draft(draft)
            return "failed"

    fire_hold = legacy_history_reason(bot_state, draft.get("event_id", ""))
    if fire_hold:
        draft["post_error"] = f"Fire history requires reconciliation: {fire_hold}"
        return "failed"
    if has_unregistered_identity(draft):
        draft["post_error"] = "Unregistered sampling identity requires registry attribution before publishing"
        return "failed"
    history_status = legacy_publication_status(bot_state, draft.get("event_id", ""))
    if history_status in ("duplicate", "unresolved"):
        draft["post_error"] = (
            "Legacy publication outcome unresolved; reconcile before publishing this identity"
            if history_status == "unresolved" else "This place event was already published under its legacy identity"
        )
        return "failed"
    if mode == "auto" and (requires_identity_review(draft) or history_status == "ambiguous"):
        draft["post_error"] = "Legacy place evidence requires identity review"
        return "failed"

    if mode == "auto" and (deferral := _automatic_cadence_deferral(bot_state, _utc_now())):
        return deferral

    source_hold = _current_nws_source(draft, live=False, bot_state=bot_state)
    if source_hold:
        _hold_nws_draft(draft, source_hold)
        return "failed"
    text_hold = automatic_text_hold(draft.get("text")) if mode == "auto" else None
    if text_hold is not None:
        draft["post_error"] = HOLD_MESSAGES[text_hold]
        return "failed"

    # Capture this before any sender mutation for the storage stale-read check.
    expected_draft = deepcopy(draft) if tracked else None
    snapshot = deepcopy(draft)
    tweet_text = str(snapshot.get("text") or "")
    event_id = _publish_event_id(draft, ensure=not tracked)
    intent_id = _publish_intent_id(draft, event_id)
    ledger = _publish_ledger(bot_state)
    prior = ledger.get(event_id)
    expected_publish_ledger = deepcopy(prior)
    if (tracked and event_id in (bot_state.get("posted_events") or [])) or (prior is not None and (
        not isinstance(prior, dict)
        or prior.get("tweet_id")
        or (tracked and has_unresolved_publish(draft, bot_state))
    )):
        draft["post_error"] = "Event already published or has unresolved delivery evidence"
        _touch_draft(draft)
        return "failed"
    from src.data import rainfall_observed
    from src.media import ghcn_record_card, scheduled_card

    try:
        automatic_graphic = scheduled_card.select(snapshot, mode)
    except ValueError:
        draft["publish_outcome"] = "not_sent"
        _demote_autoship_to_manual(draft, "The saved automatic graphic needs fresh source approval")
        return "failed"
    media_png: bytes | None
    alt_text: str | None
    if automatic_graphic:
        try:
            media_png, alt_text = automatic_graphic.for_scheduled_send(snapshot, mode)
        except (ValueError, KeyError, TypeError, OSError, UnicodeError, OverflowError, RecursionError):
            draft["publish_outcome"] = "not_sent"
            _demote_autoship_to_manual(draft, "The saved automatic graphic needs fresh source approval")
            return "failed"
    elif "media_attachment" in snapshot:
        # Deterministic work is preflight, not an external-send attempt. Retain
        # the original expected snapshots above for the later conditional write.
        # An interruption here must leave no phantom submitted intent.
        try:
            from src.media.gist_media import HOT10, media_for_draft
            # The Hot10 family is the bulletin's own image; its legacy compact rows never add a second one.
            attached = snapshot["media_attachment"]
            if snapshot.get("hot10_rows") and not (isinstance(attached, dict) and attached.get("kind") == HOT10):
                raise ValueError("Only one explicitly selected image is allowed")
            media_png, alt_text = media_for_draft(snapshot)
        except (ValueError, KeyError, TypeError, OSError, UnicodeError) as exc:
            draft["publish_outcome"] = "not_sent"
            draft["post_error"] = "Graphic needs a new preview and joint review: " + str(exc)[:200]
            draft.pop("autoship_attempted", None)
            _touch_draft(draft)
            return "failed"
    identity = draft_identity(snapshot)
    row = {
        **identity,
        "text": tweet_text,
        "intent_id": intent_id,
        "tweet_id": None,
        "phase": "submitted",
        "at": _utc_now_iso(),
    }
    if automatic_graphic or "media_attachment" in snapshot:
        # Exact PNG/alt bytes are durable with the intent, before any egress.
        row["delivery_identity"] = outbox_outcome.delivery_identity(tweet_text, media_png, alt_text)
    context = publication_observation(snapshot, event_id, row)
    if context is not None:
        row["publication_observations"] = {fingerprint(context): context}
    ledger[event_id] = row
    draft["publish_outcome"] = "submitted"
    draft["last_publish_attempt_at"] = row["at"]
    if tracked and (draft.get("approval_binding") or {}).get("mode") == "auto":
        draft["autoship_attempted"] = True
    _touch_draft(draft)
    persisted = (
        state.write_state(
            bot_state,
            expected_draft=expected_draft,
            expected_publish_ledger=expected_publish_ledger,
        )
        if tracked else state.write_state(bot_state)
    )
    if not persisted:
        row["phase"] = "not_sent"
        draft["publish_outcome"] = "not_sent"
        draft["post_error"] = "Publish intent could not be saved for the expected revision; nothing sent"
        draft.pop("autoship_attempted", None)
        _touch_draft(draft)
        print(f"[post] Failed to durably record current publish intent for {event_id}, aborting")
        return "failed"

    if not automatic_graphic and "media_attachment" not in snapshot:
        media_png, alt_text = _hot10_media_for_draft(snapshot)
    source_hold = _current_nws_source(snapshot, live=True, bot_state=bot_state)
    if source_hold:
        row["phase"] = "not_sent"
        draft["publish_outcome"] = "not_sent"
        draft.pop("autoship_attempted", None)
        _hold_nws_draft(draft, source_hold)
        return "failed"
    # Storage/media work may outlive a configuration change. Recompute live
    # policy immediately before transport; a stored runtime report cannot send.
    if not approval_is_current(snapshot, mode):
        row["phase"] = "not_sent"
        draft["publish_outcome"] = "not_sent"
        draft["post_error"] = "Editorial policy changed before transport; nothing sent. Review again."
        draft.pop("autoship_attempted", None)
        _touch_draft(draft)
        return "failed"
    if "media_attachment" in snapshot:
        # Source time can expire during rendering, storage and checks; recheck it
        # last, immediately before the first upload, including temperature.
        try:
            from src.media.gist_media import recheck_before_upload
            recheck_before_upload(snapshot)
        except (ValueError, KeyError, TypeError) as exc:
            row["phase"] = "not_sent"
            draft["publish_outcome"] = "not_sent"
            draft["post_error"] = "Graphic source is no longer current; nothing sent: " + str(exc)[:200]
            draft.pop("autoship_attempted", None)
            _touch_draft(draft)
            return "failed"
    # A text-only row is already bound by text/text_sha256; a graphic adds PNG/alt.
    bound = outbox_outcome.delivery_identity(tweet_text, media_png, alt_text)
    if (media_png is not None or "delivery_identity" in row) and row.setdefault("delivery_identity", bound) != bound:
        row["phase"] = "not_sent"
        draft["publish_outcome"] = "not_sent"
        draft["post_error"] = "Delivery bytes changed after the intent was recorded; nothing sent"
        draft.pop("autoship_attempted", None)
        _touch_draft(draft)
        return "failed"
    if scope_hold := story_hold(snapshot):
        row["phase"] = "not_sent"
        draft["publish_outcome"] = "not_sent"
        draft["post_error"] = scope_hold + ": " + MESSAGE
        draft.pop("autoship_attempted", None)
        _touch_draft(draft)
        return "failed"
    # Global automatic authority is separate from the editorial fingerprint.
    # Source, storage and policy work cannot carry an obsolete epoch to X.
    if mode == "auto" and (not automatic_approval_allowed(snapshot, bot_state)
            or snapshot.get("autoship_on_critic_pass") and not autoship_on_critic_pass_enabled()
            or _airport_automatic_hold(snapshot) or automatic_graphic and not automatic_graphic.enabled()):
        row["phase"] = "not_sent"
        draft["publish_outcome"] = "not_sent"
        draft.pop("autoship_attempted", None)
        _demote_autoship_to_manual(draft, "Automatic publication authority changed before transport; nothing sent")
        return "failed"
    from src.editorial.cge_flood_story import draft_hold as cge_draft_hold
    from src.editorial.mato_grosso_flood_story import draft_hold as mato_draft_hold
    from src.editorial.eccc_area_story import draft_hold as eccc_draft_hold
    from src.editorial.eccc_pressure_story import draft_hold as eccc_pressure_draft_hold
    from src.editorial.observed_scope import is_eccc_pressure_record, is_jtwc_position
    from src.editorial.jtwc_position_story import draft_hold as jtwc_position_draft_hold
    prior = bot_state.get("drafts", [])
    if hold := eccc_pressure_draft_hold(snapshot, now=_utc_now, live=False):
        row["phase"] = "not_sent"
        draft["publish_outcome"] = "not_sent"
        draft.pop("autoship_attempted", None)
        _hold_nws_draft(draft, hold)
        return "failed"
    from src.editorial.nws_rain_story import KIND as NWS_RAIN_KIND, draft_hold as nws_rain_draft_hold
    from src.editorial import jma_snow_story, nws_snow_story
    for check in (eccc_draft_hold, cge_draft_hold, mato_draft_hold, nws_rain_draft_hold,
                  jma_snow_story.draft_hold, nws_snow_story.draft_hold):
        if hold := check(snapshot, now=_utc_now, live=False, prior_drafts=prior):
            row["phase"] = "not_sent"
            draft["publish_outcome"] = "not_sent"
            draft.pop("autoship_attempted", None)
            _hold_nws_draft(draft, hold)
            return "failed"
    def graphic_authority_current() -> bool:
        return (automatic_graphic is not None and automatic_graphic.enabled() and approval_is_current(snapshot, mode)
                and automatic_approval_allowed(snapshot, bot_state) and autoship_on_critic_pass_enabled())

    def rain_revision_current() -> bool:
        return graphic_authority_current() and approval_is_current(draft, mode) and binding_matches(draft, row)

    def rain_authority_current() -> bool:
        return (rain_revision_current()
                and not nws_rain_draft_hold(snapshot, now=_utc_now, live=False, prior_drafts=prior))

    def imerg_authority_current() -> bool:
        return rain_revision_current() and not rainfall_observed.current_draft_hold(snapshot, now=_utc_now)

    from src.data import nwps_observed_stage as river_stage

    def astor_authority_current() -> bool:
        return rain_revision_current() and not river_stage.current_astor_draft_hold(
            snapshot, bot_state, clock=_utc_now, live=False)

    from src.editorial import arpae_reno_story, spc_tornado_story
    from src.editorial import asuncion_river_story, gwis_wildfire_story, mato_grosso_flood_story, wis2_wind_story

    late_cadence: str | None = None
    late_source_hold: str | None = None
    story_identity = {"signal_kind": snapshot.get("type"), "event_id": event_id}
    pressure_record = is_eccc_pressure_record(story_identity)
    cyclone_position = is_jtwc_position(story_identity)

    def chart_create_allowed(authority_current: Callable[[], bool]) -> bool:
        nonlocal late_cadence
        hold = _persisted_create_hold(snapshot, event_id, row, mode)
        if hold == "publication_authority_withdrawn" or not authority_current():
            return False
        late_cadence = hold
        return hold is None

    def graphic_write_allowed(stage: str) -> bool:
        nonlocal late_source_hold
        if ghcn_record_card.has_recipe(snapshot):
            def ghcn_authority_current() -> bool:
                return rain_revision_current() and not ghcn_record_card.hold(snapshot, now=_utc_now)

            if not ghcn_authority_current():
                return False
            return (stage != "create"
                    or (not ghcn_record_card.hold(snapshot, now=_utc_now, live=True)
                        and chart_create_allowed(ghcn_authority_current)))
        if snapshot.get("type") == wis2_wind_story.KIND:
            def wis2_authority_current() -> bool:
                return rain_revision_current() and not wis2_wind_story.draft_hold(
                    snapshot, now=_utc_now, bot_state=bot_state,
                )

            if not wis2_authority_current():
                return False
            return (stage != "create"
                    or (not wis2_wind_story.draft_hold(snapshot, now=_utc_now, live=True, bot_state=bot_state)
                        and chart_create_allowed(wis2_authority_current)))
        for story in (arpae_reno_story, asuncion_river_story, gwis_wildfire_story, mato_grosso_flood_story, spc_tornado_story):
            if snapshot.get("type") != story.KIND:
                continue

            def authority_current() -> bool:
                return rain_revision_current() and not story.draft_hold(
                    snapshot, now=_utc_now, live=False, prior_drafts=prior)

            if not authority_current():
                return False
            if stage != "create":
                return True
            hold = story.draft_hold(snapshot, now=_utc_now, live=True, prior_drafts=prior)
            if story in (arpae_reno_story, spc_tornado_story) and hold:
                late_source_hold = hold
            return not hold and chart_create_allowed(authority_current)
        if event_id.startswith(river_stage.ASTOR_EVENT_PREFIX):
            if not astor_authority_current():
                return False
            if stage != "create":
                return True
            return (not river_stage.current_astor_draft_hold(snapshot, bot_state, clock=_utc_now, live=True)
                    and chart_create_allowed(astor_authority_current))
        if snapshot.get("type") == rainfall_observed.KIND:
            if not imerg_authority_current():
                return False
            if stage != "create":
                return True
            return (not rainfall_observed.current_draft_hold(snapshot, now=_utc_now, live=True)
                    and chart_create_allowed(imerg_authority_current))
        if snapshot.get("type") in {jma_snow_story.KIND, nws_snow_story.KIND}:
            snow = jma_snow_story if snapshot["type"] == jma_snow_story.KIND else nws_snow_story

            def snow_authority_current() -> bool:
                return rain_revision_current() and not snow.draft_hold(
                    snapshot, now=_utc_now, live=False, prior_drafts=prior)

            if not snow_authority_current():
                return False
            if stage != "create":
                return True
            return (not snow.draft_hold(snapshot, now=_utc_now, live=True, prior_drafts=prior)
                    and chart_create_allowed(snow_authority_current))
        if snapshot.get("type") != NWS_RAIN_KIND:
            if not rain_revision_current() or eccc_draft_hold(snapshot, now=_utc_now, live=False, prior_drafts=prior):
                return False
            return stage != "create" or (
                not eccc_draft_hold(snapshot, now=_utc_now, live=True, prior_drafts=prior)
                and chart_create_allowed(rain_revision_current))
        if not rain_authority_current():
            return False
        if stage != "create":
            return True
        return (not nws_rain_draft_hold(snapshot, now=_utc_now, live=True, prior_drafts=prior)
                and chart_create_allowed(rain_authority_current))

    def source_write_allowed(stage: str) -> bool:
        nonlocal late_cadence, late_source_hold
        if cyclone_position and (mode != "auto" or "media_attachment" in snapshot):
            return False
        if (stage != "create" and automatic_graphic is None
                or automatic_graphic is not None and not rain_revision_current()):
            return False
        if cyclone_position:
            late_source_hold = jtwc_position_draft_hold(snapshot, now=_utc_now, live=True,
                                                        history=bot_state.get("cyclone_wind_history", {}))
        else:
            late_source_hold = eccc_pressure_draft_hold(snapshot, now=_utc_now, live=True)
        if late_source_hold:
            return False
        hold = _persisted_create_hold(snapshot, event_id, row, mode)
        if hold == "publication_authority_withdrawn":
            return False
        late_cadence = hold
        return hold is None and (automatic_graphic is None or rain_revision_current())

    authorization = source_write_allowed if pressure_record or cyclone_position else graphic_write_allowed if automatic_graphic else None
    with outbox_outcome.recording(authorize=authorization) as stage_report:
        try:
            result = post_tweet(tweet_text, media_png=media_png, alt_text=alt_text)
        except Exception as exc:  # A lost response must never authorize a blind retry.
            _log_publish_error("[post] Publication outcome unknown", exc)
            result = None
    outcome = outbox_outcome.classify(stage_report, result)
    if stage_report["stages"] or stage_report["refused_before_egress"]:
        row["delivery_outcome"] = {key: outcome[key] for key in ("status", "stage", "reason", "media_state", "proof")}
    if outcome["status"] == "not_sent":
        row["phase"] = "not_sent"
        draft["publish_outcome"] = "not_sent"
        draft.pop("autoship_attempted", None)
        if outcome["reason"] == "publication_authority_withdrawn":
            if late_cadence and outcome["proof"] == "create_not_attempted":
                draft["post_error"] = f"Automatic publication deferred before Create ({late_cadence})"
                _touch_draft(draft)
                return late_cadence
            if pressure_record or cyclone_position:
                reason = late_source_hold or "Publication authority changed before post creation. Review again."
                _demote_autoship_to_manual(draft, reason)
            else:
                _demote_autoship_to_manual(draft, late_source_hold or "Chart publication authority changed before post creation. Review again.")
        elif not outcome["rate_limited"] and outcome["proof"] != "legacy_rate_limited_contract":
            draft["post_error"] = f"Nothing was sent ({outcome['reason']}); a new attempt is allowed"
        _touch_draft(draft)
        if outcome["rate_limited"]:
            return "rate_limited"
        return "failed"

    tweet_id = str((result or {}).get("id") or "") if outcome["status"] == "confirmed" else ""
    if not tweet_id:
        row["phase"] = "unknown"
        row["delivery_observed_at"] = _utc_now_iso()
        draft["publish_outcome"] = "unknown"
        draft["post_error"] = "Publication outcome unknown; reconcile before another attempt"
        _touch_draft(draft)
        return "failed"

    row["tweet_id"] = tweet_id
    row["phase"] = "confirmed"
    row["confirmed_at"] = _utc_now_iso()
    snapshot.update(tweet_id=tweet_id, status="posted", posted_at=row["confirmed_at"], publish_outcome="confirmed")
    if binding_matches(draft, identity):
        draft.update(tweet_id=tweet_id, status="posted", posted_at=row["confirmed_at"], publish_outcome="confirmed")
    else:
        draft["post_error"] = "A prior revision was published; current text was not sent"
    if event_id and event_id not in bot_state.get("posted_events", []):
        state.record_event(bot_state, event_id)
    _record_published_two_bot_memory(bot_state, snapshot)
    state.increment_daily_count(bot_state)
    if sender_text_source() == "state":
        print("[post] X delivery confirmed")
    else:
        print(f"[post] Posted to X: {tweet_text[:60]}...")
    return "posted"


def run_manual_tweet(bot_state: BotState, current_run: dict | None = None) -> BotState:
    """Post an approved tweet from the TWEET_TEXT env var.

    P00c route sender (THEHEAT_SENDER_TEXT_SOURCE=state): the dispatch carries only the draft id and
    publish intent; the exact approved bytes are resolved privately from the authoritative state
    read by this run and are never logged. Every check below (approval under that intent, revision
    and text binding, source/media/safety, write-first claim, unknown-delivery fences) is unchanged.
    """
    manual_start = time.perf_counter()
    tweet_text = os.environ.get("TWEET_TEXT", "")
    draft_id = os.environ.get("DRAFT_ID", "").strip()
    publish_intent_id = os.environ.get("PUBLISH_INTENT_ID", "").strip()
    text_source = sender_text_source()
    _reconcile_publish_ledger(bot_state)
    if not draft_id:
        _record_source_run(current_run, bot_state, "manual_publish", manual_start,
                           status="failed", error="Untracked text cannot publish; review a sourced draft first")
        return bot_state
    if text_source not in ("", "state") or (text_source == "state" and tweet_text):
        # A reference dispatch never carries text, and no other source exists.
        reason = "Invalid sender text source; nothing sent"
        print(f"[manual] {reason}")
        _record_source_run(current_run, bot_state, "manual_publish", manual_start, status="failed", error=reason)
        return bot_state
    draft = _find_draft(bot_state, draft_id=draft_id, tweet_text=tweet_text)
    if text_source == "state":
        # Only the draft with this exact id supplies text; the checks below bind it to the intent.
        exact = draft if draft and draft.get("id") == draft_id else None
        tweet_text = exact["text"] if exact and isinstance(exact.get("text"), str) else ""
    if not tweet_text.strip():
        print("[manual] No TWEET_TEXT provided, skipping")
        _record_source_run(
            current_run, bot_state, "manual_publish", manual_start,
            status="skipped", note="No TWEET_TEXT provided"
        )
        return bot_state

    if not draft or draft.get("id") != draft_id:
        reason = f"Draft not found for id {draft_id}"
        print(f"[manual] {reason}, skipping")
        _record_source_run(
            current_run, bot_state, "manual_publish", manual_start,
            status="failed", observed=1, error=reason
        )
        return bot_state

    if draft and draft.get("status") == "posted":
        print(f"[manual] Draft {draft_id} already posted, skipping duplicate publish")
        _record_source_run(
            current_run, bot_state, "manual_publish", manual_start,
            status="skipped", observed=1, note=f"Draft {draft_id} already posted"
        )
        return bot_state

    if draft and draft.get("status") != "approved":
        reason = f"Draft {draft_id} is not approved for publishing"
        print(f"[manual] {reason}")
        _record_source_run(
            current_run, bot_state, "manual_publish", manual_start,
            status="failed", observed=1, error=reason
        )
        return bot_state

    if draft and (
        tweet_text != draft.get("text")
        or not publish_intent_id
        or draft.get("publish_intent_id") != publish_intent_id
        or (draft.get("approval_binding") or {}).get("publish_intent_id") != publish_intent_id
        or not approval_is_current(draft, "manual")
        or has_unresolved_publish(draft, bot_state)
    ):
        reason = f"Draft {draft.get('id')} request is stale, unreviewed, or has unresolved delivery"
        print(f"[manual] {reason}, skipping")
        _record_source_run(
            current_run, bot_state, "manual_publish", manual_start,
            status="skipped", observed=1, note=reason
        )
        return bot_state

    if len(tweet_text) > 280:
        print(f"[manual] Tweet too long ({len(tweet_text)} chars), skipping")
        if draft:
            draft["status"] = "pending"
            draft["post_error"] = f"Tweet too long ({len(tweet_text)} chars)"
            revoke_approval(draft)
            _touch_draft(draft)
        _record_source_run(
            current_run, bot_state, "manual_publish", manual_start,
            status="failed", observed=1, error=f"Tweet too long ({len(tweet_text)} chars)"
        )
        return bot_state

    fire_hold = legacy_history_reason(bot_state, draft.get("event_id", "") if draft else "")
    if fire_hold:
        reason = f"Fire history requires reconciliation: {fire_hold}"
        if draft:
            draft["post_error"] = reason
        _record_source_run(current_run, bot_state, "manual_publish", manual_start,
                           status="failed", observed=1, error=reason)
        return bot_state

    source_hold = _current_nws_source(draft, live=True, bot_state=bot_state)
    if source_hold:
        _hold_nws_draft(draft, source_hold)
        _record_source_run(current_run, bot_state, "manual_publish", manual_start,
                           status="failed", observed=1, error=draft["post_error"])
        return bot_state
    if not approval_is_current(draft, "manual"):
        _record_source_run(current_run, bot_state, "manual_publish", manual_start,
                           status="failed", observed=1, error="Editorial policy changed before final safety")
        return bot_state

    from src.editorial.official_warning import WarningHold
    from src.editorial.warning_runtime import warning_final_safety_scope
    try:
        with warning_final_safety_scope(draft):
            passed, safety_reason = run_safety_pipeline(tweet_text)
    except WarningHold as exc:
        _hold_nws_draft(draft, exc.code)
        _record_source_run(current_run, bot_state, "manual_publish", manual_start,
                           status="failed", observed=1, error=draft["post_error"])
        return bot_state
    if not passed:
        reason = safety_reason or "Safety pipeline rejected tweet"
        # A reason can quote the text: route (state-sourced) sends keep it in the private state only.
        print(f"[manual] Safety rejected tweet: {reason}" if text_source != "state" else f"[manual] Safety rejected draft {draft_id}")
        if draft:
            draft["status"] = "pending"
            draft["post_error"] = reason
            revoke_approval(draft)
            _touch_draft(draft)
        _record_source_run(
            current_run, bot_state, "manual_publish", manual_start,
            status="failed", observed=1, error=reason
        )
        return bot_state

    if text_source == "state":
        print(f"[manual] Posting draft {draft_id} under intent {publish_intent_id} (text resolved from state; not logged)")
    else:
        print(f"[manual] Posting: {tweet_text}")
    publish_draft = draft or {"text": tweet_text}
    requested_identity = draft_identity(publish_draft)
    result = post_approved(publish_draft, bot_state)

    # Update draft status with post result
    if draft:
        if result == "posted" and not binding_matches(draft, requested_identity):
            draft["post_error"] = "A prior revision was published; current text was not sent"
        elif result == "posted":
            draft["status"] = "posted"
            draft["posted_at"] = draft.get("posted_at") or _utc_now_iso()
            draft.pop("post_error", None)
            draft.pop("publish_intent_id", None)
        elif result == "rate_limited":
            draft["status"] = "pending"
            draft["post_error"] = "Rate limited — retry later"
            draft.pop("publish_intent_id", None)
            print("[manual] Rate limited, draft kept as pending for retry")
        else:
            draft["status"] = "pending"
            draft["post_error"] = draft.get("post_error") or "Failed to post to X"
            if draft.get("publish_outcome") == "not_sent":
                draft.pop("publish_intent_id", None)
        _touch_draft(draft)

    source_status = "success" if result == "posted" else "failed"
    error = None if result == "posted" else ("Rate limited — retry later" if result == "rate_limited" else "Failed to post to X")
    _record_source_run(
        current_run, bot_state, "manual_publish", manual_start,
        status=source_status, observed=1, promoted=1, drafted=1 if result == "posted" else 0, error=error
    )
    return bot_state


def _log_automatic_outcome(**counts: int) -> None:
    # Public Actions logs may carry fixed field names and counts only.
    fields = " ".join(f"{key}={count}" for key, count in sorted(counts.items()))
    print(f"[posting] automatic outcome {fields}")


def process_due_drafts(bot_state: BotState, current_run: dict | None = None) -> BotState:
    """Post drafts whose auto-approval window has elapsed."""
    queue_start = time.perf_counter()
    _reconcile_publish_ledger(bot_state)
    policy = observe_publication_policy(bot_state)
    if not policy["enabled"]:
        _record_source_run(current_run, bot_state, "auto_publish_due", queue_start,
                           status="skipped", note=policy["reason"])
        _log_automatic_outcome(policy_hold=1)
        return bot_state
    now = _utc_now()
    due_drafts = []
    waiting = unscheduled = 0
    for draft in bot_state.get("drafts", []):
        if draft.get("status") != "pending":
            continue
        auto_approve_at = _parse_iso_utc(draft.get("auto_approve_at"))
        if auto_approve_at is None:
            unscheduled += 1
        elif auto_approve_at > now:
            waiting += 1
        else:
            due_drafts.append(draft)

    if not due_drafts:
        _record_source_run(
            current_run, bot_state, "auto_publish_due", queue_start,
            status="skipped", observed=0, note="No drafts due for auto-approval"
        )
        _log_automatic_outcome(due=0, waiting=waiting, unscheduled=unscheduled)
        return bot_state

    published = 0
    failures = []
    outcomes: Counter[str] = Counter()

    def record_hold(code: str, detail: str) -> None:
        outcomes[code] += 1
        failures.append(detail)

    def defer_pending(deferral: str, remaining_drafts: list[dict]) -> None:
        deferred = sum(1 for draft in remaining_drafts if draft.get("status") == "pending")
        guard = {"spacing_deferred": "spacing", "daily_cadence_deferred": "Eastern daily cadence",
                 "uncertain_delivery_deferred": "recent unresolved delivery",
                 "create_rate_limit_deferred": "X post creation rate limit"}[deferral]
        print(f"[posting] {guard} guard: deferring {deferred} due drafts")
        outcomes[deferral] += deferred

    for idx, draft in enumerate(due_drafts):
        if _publish_intent_in_progress(draft, bot_state):
            revoke_approval(draft, preserve_publish_request=True)
            draft["post_error"] = "Publish intent already recorded; waiting for post result"
            _touch_draft(draft)
            record_hold("delivery_hold", f"{draft.get('id')}: publish intent in progress")
            continue

        if deferral := _automatic_cadence_deferral(bot_state, _utc_now()):
            defer_pending(deferral, due_drafts[idx:])
            break

        if airport_hold := _airport_automatic_hold(draft):
            _demote_autoship_to_manual(draft, "An airport observation needs supported context before automatic publication")
            record_hold("editorial_hold", f"{draft.get('id')}: {airport_hold}")
            continue

        if not automatic_approval_allowed(draft, bot_state) or not approval_is_current(draft, "auto"):
            _demote_autoship_to_manual(draft, "Auto-approval needs a current model review and revision authorization")
            record_hold("approval_hold", f"{draft.get('id')}: stale review or approval")
            continue

        if not _automatic_policy_permits(draft):
            revoke_approval(draft)
            draft["post_error"] = "Auto-approval blocked by policy"
            _touch_draft(draft)
            record_hold("approval_hold", f"{draft.get('id')}: blocked by policy")
            continue

        # Phase B auto-ship guards. A draft is "managed" if it was armed at save
        # time (the marker) OR — to close the activation-window hole — it is a due
        # allowlist-type draft while the flag is ON (e.g. an armed_auto policy_auto
        # draft created before the flag was flipped on). When the flag is OFF and a
        # draft has no marker, only these additional flag/freshness guards are skipped;
        # the revision and approval checks above always apply.
        flag_on = autoship_on_critic_pass_enabled()
        managed = bool(draft.get("autoship_on_critic_pass")) or (
            flag_on and draft.get("type") in AUTOSHIP_ALLOWLIST
        )
        if managed:
            # (1) Rollback: flag flipped OFF stops auto-shipping even pre-marked drafts.
            if not flag_on:
                _demote_autoship_to_manual(draft, "Autoship disabled (flag off)")
                record_hold("approval_hold", f"{draft.get('id')}: autoship disabled")
                continue
            # (1b) Critic PASS remains mandatory at send time, including for a draft
            # marked at save time (fail-closed: no critic PASS means manual review).
            if not _critic_passed(draft.get("review_context")):
                _demote_autoship_to_manual(draft, "Autoship blocked: no critic PASS")
                record_hold("approval_hold", f"{draft.get('id')}: autoship no critic pass")
                continue
            # (2) Idempotency (one-shot): a prior attempt that didn't confirm 'posted'
            # is handed to a human — never blind-retried (unknown-success double-post).
            if draft.get("autoship_attempted"):
                _demote_autoship_to_manual(draft, "Autoship attempt unconfirmed; needs human review")
                record_hold("delivery_hold", f"{draft.get('id')}: autoship attempt unconfirmed")
                continue
            # (3) Freshness: stale real-time framing must not auto-ship — checks
            # both queue age AND source-observation date (oldest wins).
            anchor = _autoship_freshness_anchor(draft)
            if anchor is not None and _utc_now() - anchor > timedelta(hours=autoship_max_age_hours()):
                _demote_autoship_to_manual(draft, "Autoship blocked: stale framing (queue or source age)")
                record_hold("source_hold", f"{draft.get('id')}: autoship stale")
                continue
            # (4) Event idempotency: never auto-post an event already posted (a
            # second pending draft for the same event_id from a state merge must
            # be demoted before reaching the sender's final duplicate guard).
            event_id = _publish_event_id(draft, ensure=False)
            ledger_row = _publish_ledger(bot_state).get(event_id)
            already_posted = (event_id and event_id in (bot_state.get("posted_events") or [])) or (
                isinstance(ledger_row, dict) and ledger_row.get("tweet_id")
            )
            if already_posted:
                _demote_autoship_to_manual(draft, "Autoship blocked: event already posted")
                record_hold("delivery_hold", f"{draft.get('id')}: autoship event already posted")
                continue
            # post_approved marks the attempt immediately before its durable write.

        fire_hold = legacy_history_reason(bot_state, draft.get("event_id", ""))
        if fire_hold:
            _demote_autoship_to_manual(draft, f"Fire history requires reconciliation: {fire_hold}")
            record_hold("identity_hold", f"{draft.get('id')}: {fire_hold}")
            continue
        history_status = legacy_publication_status(bot_state, draft.get("event_id", ""))
        if has_unregistered_identity(draft) or requires_identity_review(draft) or history_status != "clear":
            identity_reason = (
                "Unregistered sampling identity requires registry attribution before publishing"
                if has_unregistered_identity(draft) else
                "Legacy publication outcome unresolved; reconcile before publishing this identity"
                if history_status == "unresolved" else
                "This place event was already published under its legacy identity"
                if history_status == "duplicate" else
                "Legacy place evidence requires identity review"
            )
            _demote_autoship_to_manual(draft, identity_reason)
            record_hold("identity_hold", f"{draft.get('id')}: {identity_reason}")
            continue

        source_hold = _current_nws_source(draft, live=True, bot_state=bot_state)
        if source_hold:
            _hold_nws_draft(draft, source_hold)
            record_hold("source_hold", f"{draft.get('id')}: {source_hold}")
            continue
        if not approval_is_current(draft, "auto"):
            _demote_autoship_to_manual(draft, "Editorial policy changed before final safety")
            record_hold("approval_hold", f"{draft.get('id')}: policy changed")
            continue
        text_hold = automatic_text_hold(draft.get("text"))
        if text_hold is not None:
            _demote_autoship_to_manual(draft, HOLD_MESSAGES[text_hold])
            record_hold("editorial_hold", f"{draft.get('id')}: {text_hold}")
            continue
        if draft.get("type") in ("air_quality_hazard", "dust_event"):
            # The one bounded live re-read of this city/window, with the episode
            # rules (first post or a rise; an unknown delivery blocks), before safety.
            from src.data.air_quality_current import auto_text_hold
            aq_hold = auto_text_hold(draft, bot_state, _utc_now(), live=True)
            if aq_hold is not None:
                _hold_nws_draft(draft, aq_hold)
                record_hold("source_hold", f"{draft.get('id')}: {aq_hold}")
                continue
        from src.editorial import warning_automatic
        if warning_automatic.governs(draft):
            # Episode/update rules against the current queue and ledger, before safety.
            # The family's fresh source read already happened above; no second read.
            warning_hold = warning_automatic.auto_text_hold(draft, bot_state, _utc_now())
            if warning_hold is not None:
                _hold_nws_draft(draft, warning_hold)
                record_hold("source_hold", f"{draft.get('id')}: {warning_hold}")
                continue

        from src.media import ghcn_record_card, scheduled_card
        try:
            card = scheduled_card.select(draft, "auto")
            card_available = ((card is None or card.enabled())
                              and not (ghcn_record_card.has_recipe(draft) and ghcn_record_card.hold(draft, now=_utc_now)))
        except ValueError:
            card_available = False
        if not card_available:
            _demote_autoship_to_manual(draft, "The saved automatic graphic is unavailable")
            record_hold("approval_hold", f"{draft.get('id')}: automatic graphic disabled")
            continue

        # Safety check before auto-posting (same gate as manual path)
        passed, reason = run_safety_pipeline(draft["text"])
        if not passed:
            revoke_approval(draft)
            draft["status"] = "pending"
            draft["approval_mode"] = "manual"
            draft["post_error"] = f"Auto-post safety rejected: {reason}"
            _touch_draft(draft)
            record_hold("safety_hold", f"{draft.get('id')}: safety rejected: {reason}")
            continue

        requested_identity = draft_identity(draft)
        result = post_approved(draft, bot_state)
        if result == "posted" and not binding_matches(draft, requested_identity):
            draft["post_error"] = "A prior revision was published; current text was not sent"
            published += 1
            outcomes["confirmed_earlier_revision"] += 1
        elif result == "posted":
            draft["status"] = "posted"
            draft["approved_at"] = draft.get("approved_at") or _utc_now_iso()
            draft["posted_at"] = draft.get("posted_at") or _utc_now_iso()
            draft["approval_mode"] = draft.get("approval_mode") or "auto"
            draft.pop("auto_approve_at", None)
            draft.pop("auto_approve_requested_at", None)
            draft.pop("post_error", None)
            published += 1
            outcomes["confirmed_current_revision"] += 1
        elif result in ("spacing_deferred", "daily_cadence_deferred", "uncertain_delivery_deferred"):
            defer_pending(result, due_drafts[idx:])
            break
        elif result == "rate_limited":
            draft["post_error"] = "Rate limited — retry later"
            # Clean pre-post rejection (no tweet sent) — safe to retry next cycle, so
            # clear the one-shot marker on any auto-ship draft we attempted (marked
            # or transition-window). Keyed on autoship_attempted, which only managed
            # drafts ever carry.
            if draft.get("autoship_attempted"):
                draft.pop("autoship_attempted", None)
            record_hold("rate_limited", f"{draft.get('id')}: rate limited")
            row = _publish_ledger(bot_state).get(_publish_event_id(draft, ensure=False), {})
            if (idx + 1 < len(due_drafts) and recorded_no_send(row)
                    and (row.get("delivery_outcome") or {}).get("proof") == "complete_create_rate_limit_response"):
                # Do not buy final checks for other drafts in the same pass when
                # X has just refused the shared Create endpoint. An upload-only
                # limit can leave that endpoint open for a text draft.
                _touch_draft(draft)
                defer_pending("create_rate_limit_deferred", due_drafts[idx + 1:])
                break
        else:
            draft["post_error"] = draft.get("post_error") or "Failed to post to X"
            outcome = "delivery_unresolved" if has_unresolved_publish(draft, bot_state) else "send_stopped"
            # Unknown outcome (request may have reached X) — hand to a human rather
            # than blind-retry into a possible double-post.
            revoke_approval(draft)
            record_hold(outcome, f"{draft.get('id')}: failed to post")
        _touch_draft(draft)

    status = "success" if not failures else "partial_failure"
    _record_source_run(
        current_run, bot_state, "auto_publish_due", queue_start,
        status=status,
        observed=len(due_drafts),
        promoted=len(due_drafts),
        drafted=published,
        error="; ".join(failures[:3]) if failures else None,
    )
    _log_automatic_outcome(due=len(due_drafts), waiting=waiting, unscheduled=unscheduled, **outcomes)
    return bot_state
