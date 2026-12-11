"""Current and revision-bound public NWS completed-day rainfall nomination."""
from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
import os
import re

import requests

from src.data import nws_daily_climate as daily
from src.commands.schema import utc_datetime
from src.editorial.scheduling import automatic_review_time
from src.state_schema import BotState
from src.two_bot.types import StoryBundle


ENABLE_FLAG = "THEHEAT_NWS_COMPLETED_RAINFALL"
SOURCE_KEY = daily.SOURCE_KEY
KIND = daily.KIND
AUTO_DELAY_MINUTES = 1
REVISION = "public_product_sha256"
REREAD_TRANSPORT_UNAVAILABLE = "nws_completed_rainfall_transport_unavailable"
WINDOW_CLOSED = "nws_completed_rainfall_window_closed"
SPACING_WINDOW_SHORT = "nws_completed_rainfall_spacing_exceeds_source_window"
DAILY_CAP_WINDOW_SHORT = "nws_completed_rainfall_daily_cap_exceeds_source_window"
_EVENT_PREFIX = "nws-lox-cli:cma:"


class SourceHold(ValueError):
    """A fixed operational reason, not transport or reporter text."""


def settings_hold() -> str | None:
    from src.editorial.approval import autoship_on_critic_pass_enabled
    from src.editorial.observed_scope import enabled as observed_only
    from src.editorial.publication import valid_epoch
    from src.orchestrator.candidate_budget import CandidateBudgetConfigError, configured_max_candidates
    from src.two_bot.pipeline import _critic_enabled
    from src.voice import safety

    if (os.environ.get(ENABLE_FLAG) != "1" or not observed_only() or not _critic_enabled()
            or not safety.GEMINI_API_KEY):
        return "nws_completed_rainfall_disabled"
    if (not autoship_on_critic_pass_enabled() or os.environ.get("THEHEAT_PRODUCTION_PAUSED") == "1"
            or os.environ.get("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED") != "1"
            or not valid_epoch(os.environ.get("THEHEAT_AUTOMATIC_PUBLICATION_EPOCH"))):
        return "nws_completed_rainfall_publication_paused"
    try:
        if configured_max_candidates() != 1:
            return "nws_completed_rainfall_one_candidate_required"
    except CandidateBudgetConfigError:
        return "nws_completed_rainfall_one_candidate_required"
    if (os.environ.get("THEHEAT_WRITER_SAMPLES", "1") != "1"
            or os.environ.get("THEHEAT_REFILL_ENABLED", "0") != "0"
            or os.environ.get("THEHEAT_CRITIC_REVISE_ENABLED", "0") != "0"):
        return "nws_completed_rainfall_one_sample_required"
    return None


def operation_hold(event_id: str, bot_state: BotState) -> str | None:
    """Check loaded publication authority before nominating, writing or saving."""
    from src.editorial.publication import automatic_publication_policy

    if not automatic_publication_policy(bot_state)["enabled"]:
        return "nws_completed_rainfall_publication_paused"
    ledger = bot_state.get("publish_ledger", {})
    drafts = bot_state.get("drafts", [])
    posted = bot_state.get("posted_events", [])
    if not isinstance(ledger, dict) or not isinstance(drafts, list) or not isinstance(posted, list):
        return "nws_completed_rainfall_history_unavailable"
    if event_id in ledger or event_id in posted or any(
        isinstance(draft, dict) and draft.get("event_id") == event_id for draft in drafts
    ):
        return "nws_completed_rainfall_event_retained"
    return None


def capture_current(*, expected_product: tuple[str, datetime] | None = None) -> tuple[StoryBundle | None, datetime]:
    """Read the newest completed day. A valid non-record is an empty result."""
    try:
        raw, captured = daily.fetch_current_completed_day(expected_product=expected_product)
        report = daily.parse_capture(raw, allow_unavailable=True)
        at = utc_datetime(captured)
    except daily.CurrentProductChanged as exc:
        raise SourceHold("nws_completed_rainfall_source_changed") from exc
    except requests.HTTPError as exc:
        response = exc.response
        # A different edition might supersede the admitted report. Only an
        # index outage or a failed read of the still-bound edition can hand off.
        expected_read = (expected_product is None or response is not None
                         and response.url in (daily._INDEX_URL, expected_product[0]))
        if response is not None and expected_read and (response.status_code == 429 or 500 <= response.status_code < 600):
            raise SourceHold(REREAD_TRANSPORT_UNAVAILABLE) from exc
        raise SourceHold("nws_completed_rainfall_unavailable") from exc
    except (ValueError, TypeError, OSError, requests.RequestException) as exc:
        raise SourceHold("nws_completed_rainfall_unavailable") from exc
    if report.trace:
        return None, at
    if report.amount is None or report.previous is None:
        raise SourceHold("nws_completed_rainfall_comparison_unavailable")
    if not report.new_record or report.amount <= 2 * report.previous:
        return None, at
    bundle = daily.observed_bundle(report, sha256(raw).hexdigest())
    evidence = bundle.raw_signal_dump["evidence"]
    evidence[REVISION] = evidence.pop("report_sha256")
    return bundle, at


def is_family(payload: object) -> bool:
    if isinstance(payload, dict):
        kind, event_id, raw = payload.get("signal_kind"), payload.get("event_id"), payload.get("raw_signal_dump")
    else:
        kind = getattr(payload, "signal_kind", None)
        event_id = getattr(payload, "event_id", None)
        raw = getattr(payload, "raw_signal_dump", None)
    proof = raw.get("evidence") if isinstance(raw, dict) else None
    return (kind == KIND or str(event_id).startswith(_EVENT_PREFIX)
            or isinstance(proof, dict) and (proof.get("source_product") == SOURCE_KEY or REVISION in proof))


def _window(bundle: StoryBundle, now: datetime, *, pending_delay: bool,
            bot_state: BotState | None = None) -> tuple[str, datetime]:
    from src.editorial.approval import autoship_max_age_hours

    evidence = bundle.raw_signal_dump["evidence"]
    day = date.fromisoformat(bundle.when)
    issued = utc_datetime(evidence["issue_time"])
    citation = daily.source_citation(bundle)
    if (bundle.signal_kind != KIND or bundle.event_id != _EVENT_PREFIX + day.isoformat()
            or citation is None
            or not re.fullmatch(r"[0-9a-f]{64}", evidence[REVISION]) or "report_sha256" in evidence
            or issued.astimezone(daily._PACIFIC).date() != day + timedelta(days=1)
            or now.utcoffset() is None or issued > now):
        raise SourceHold("nws_completed_rainfall_identity_changed")
    deadline = datetime.combine(day + timedelta(days=2), time(), daily._PACIFIC).astimezone(UTC)
    effective = automatic_review_time(now + timedelta(minutes=AUTO_DELAY_MINUTES)) if pending_delay else now
    if effective >= deadline:
        raise SourceHold(WINDOW_CLOSED)
    age_limit = timedelta(hours=autoship_max_age_hours())
    if effective - issued > age_limit:
        raise SourceHold("nws_completed_rainfall_automatic_age_exceeded")
    if pending_delay and bot_state is not None:
        from src.orchestrator.posting import _automatic_confirmed_cap_outlasts, _automatic_spacing_hold, _min_tweet_spacing

        # The source day ends at midnight local time. The age limit allows equality.
        last_send = min(deadline - timedelta(microseconds=1), issued + age_limit)
        if _automatic_spacing_hold(bot_state, last_send, _min_tweet_spacing()):
            raise SourceHold(SPACING_WINDOW_SHORT)
        if _automatic_confirmed_cap_outlasts(bot_state, now, last_send):
            raise SourceHold(DAILY_CAP_WINDOW_SHORT)
    return citation, issued


def bundle_hold(bundle: StoryBundle, *, clock, live: bool = False, pending_delay: bool = False,
                bot_state: BotState | None = None) -> str | None:
    if not is_family(bundle):
        return None
    if hold := settings_hold():
        return hold
    try:
        before = clock()
        expected_product = _window(bundle, before, pending_delay=pending_delay, bot_state=None if live else bot_state)
        if live:
            latest, captured = capture_current(expected_product=expected_product)
            after = clock()
            if not before <= captured <= after or latest is None or latest.to_dict() != bundle.to_dict():
                return "nws_completed_rainfall_source_changed"
            _window(bundle, after, pending_delay=pending_delay, bot_state=bot_state)
    except SourceHold as exc:
        return str(exc)
    except (AttributeError, KeyError, OverflowError, TypeError, ValueError):
        return "nws_completed_rainfall_identity_changed"
    return None


def _draft_bundle(draft: dict):
    context = draft.get("review_context")
    metadata = context.get("two_bot") if isinstance(context, dict) else None
    return metadata.get("bundle") if isinstance(metadata, dict) else None


def is_draft(draft: dict) -> bool:
    bundle = _draft_bundle(draft)
    return (draft.get("type") == KIND or str(draft.get("event_id", "")).startswith(_EVENT_PREFIX)
            or isinstance(bundle, dict) and is_family(bundle))


def send_hold(draft: dict, bot_state: dict | None, *, clock, live: bool) -> str | None:
    """The production pilot only uses the existing automatic text authority."""
    from src.editorial.publication import automatic_approval_allowed

    if not is_draft(draft):
        return None
    binding = draft.get("approval_binding")
    if not isinstance(binding, dict) or binding.get("mode") != "auto" or draft.get("media_attachment") is not None:
        return "nws_completed_rainfall_automatic_text_only"
    if bot_state is None or not automatic_approval_allowed(draft, bot_state):
        return "nws_completed_rainfall_publication_paused"
    return draft_hold(draft, clock=clock, live=live)


def draft_hold(draft: dict, *, clock, live: bool = False, pending_delay: bool = False) -> str | None:
    if not is_draft(draft):
        return None
    raw_bundle = _draft_bundle(draft)
    try:
        if (draft.get("type") != KIND or not isinstance(raw_bundle, dict)
                or raw_bundle.get("event_id") != draft.get("event_id")):
            return "nws_completed_rainfall_identity_changed"
        bundle = StoryBundle(**raw_bundle)
        if bundle.signal_kind != KIND:
            return "nws_completed_rainfall_identity_changed"
        if hold := daily.copy_hold(draft.get("text", ""), bundle):
            return hold
        return bundle_hold(bundle, clock=clock, live=live, pending_delay=pending_delay)
    except (AttributeError, TypeError, ValueError):
        return "nws_completed_rainfall_identity_changed"
