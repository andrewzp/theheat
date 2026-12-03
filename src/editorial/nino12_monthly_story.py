"""Fact and source bindings for a completed-month regional NOAA record."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
import os
import re

from src.commands.schema import utc_datetime, utc_text
from src.data import nino12_monthly_capture
from src.data.nino12_monthly_contract import (
    BASELINE, COPY_HOLD as COPY_HOLD, KIND, LINEAGE_PREFIX, METRIC, PLACE, PRODUCT,
    PUBLISHER as PUBLISHER, SERIES_START, SOURCE as SOURCE, _current_facts, _last_complete_month, _month_end,
    expected_copy as expected_copy, is_nino12 as is_nino12,
)
from src.storage.retained_reports import ReportError, require
from src.two_bot.types import StoryBundle

SOURCE_KEY = "nino12_monthly_record"
NOMINATION_PREFIX = "nino12:"
_REPORT_INVOCATION: ContextVar[str | None] = ContextVar("nino12_report_invocation", default=None)
HEADER = "YR MON NINO1+2 ANOM NINO3 ANOM NINO4 ANOM NINO3.4 ANOM".split()
_NUMBER = re.compile(rb"-?[0-9]{1,2}\.[0-9]{2}")


@dataclass(frozen=True)
class Month:
    day: date
    anomaly: Decimal


def _read_months(raw: bytes, cutoff: date) -> list[Month]:
    require(type(raw) is bytes and 0 < len(raw) <= nino12_monthly_capture.MAX_BYTES and raw.isascii(),
            "nino12_monthly_capture_invalid")
    lines = raw.splitlines(keepends=True)
    require(lines[0].decode("ascii").split() == HEADER, "nino12_monthly_header_changed")
    rows = []
    for offset, line in enumerate(lines[1:]):
        fields = line.split()
        require(len(fields) == 10 and re.fullmatch(rb"[0-9]{4}", fields[0])
                and re.fullmatch(rb"[0-9]{1,2}", fields[1])
                and all(_NUMBER.fullmatch(raw_number) for raw_number in fields[2:]),
                "nino12_monthly_row_invalid")
        year, month = int(fields[0]), int(fields[1])
        require(1 <= month <= 12 and
                year * 12 + month == SERIES_START.year * 12 + SERIES_START.month + offset,
                "nino12_monthly_history_gap")
        numbers = [Decimal(field.decode("ascii")) for field in fields[2:]]
        require(all(0 <= value <= 40 for value in numbers[::2]) and
                all(abs(value) <= 15 for value in numbers[1::2]), "nino12_monthly_value_invalid")
        rows.append(Month(date(year, month, 1), numbers[1]))
    require(len(rows) >= 2 and rows[-1].day == cutoff, "nino12_monthly_period_unavailable")
    return rows


def _current_month(lineage: str, captured_at: str, now: str) -> date | None:
    clock = utc_datetime(now)
    captured = utc_datetime(captured_at)
    month = _last_complete_month(clock.date())
    if (captured > clock or _last_complete_month(captured.date()) != month
            or lineage != f"{LINEAGE_PREFIX}{month:%Y-%m}"):
        return None
    return month


def _bundle_from_table(raw: bytes, lineage: str, *, captured_at: str,
                       month: date) -> StoryBundle | None:
    rows = _read_months(raw, month)
    current = rows[-1]
    previous = max(reversed(rows[:-1]), key=lambda row: row.anomaly)
    if current.anomaly <= 0 or current.anomaly <= previous.anomaly:
        return None
    end = _month_end(current.day)
    previous_value = float(previous.anomaly)
    return StoryBundle(signal_kind=KIND, event_id=lineage, where=PLACE, when=end.isoformat(),
        headline_metric={"label": METRIC, "value": float(current.anomaly), "unit": "°C above normal"},
        current_facts=_current_facts(end),
        historical_context={"series_first_month": SERIES_START.isoformat()[:7], "monthly_entries": len(rows),
                            "previous_month": previous.day.isoformat()[:7], "previous_departure_c": previous_value},
        raw_signal_dump={"source": SOURCE, "evidence": {"source_product": PRODUCT, "report_sha256": None,
                         "table_sha256": sha256(raw).hexdigest(), "captured_at": captured_at,
                         "climatology_period": BASELINE}})


def nominate_current_report(nomination: str, *, clock: Callable[[], datetime]) -> StoryBundle | None:
    """Acquire one explicit previous-month nomination from the fixed public table."""
    month = _last_complete_month(clock().date())
    require(nomination == f"{NOMINATION_PREFIX}{month:%Y-%m}", "nino12_nomination_not_current")
    capture = nino12_monthly_capture.capture_monthly_table()
    lineage = f"{LINEAGE_PREFIX}{month:%Y-%m}"
    require(_current_month(lineage, capture.captured_at, utc_text(clock())) == month, "nino12_report_not_current")
    return _bundle_from_table(capture.raw, lineage, captured_at=capture.captured_at, month=month)


@contextmanager
def report_invocation(nomination: str, mode: str | None) -> Iterator[None]:
    """Bind the shared writer and save step to this actual report invocation."""
    token = _REPORT_INVOCATION.set(nomination if mode == "observed_report" else None)
    try:
        yield
    finally:
        _REPORT_INVOCATION.reset(token)


def nomination_context_matches(month: str) -> bool:
    """Only the existing explicitly requested report execution buys a direct draft."""
    return (_REPORT_INVOCATION.get() == f"{NOMINATION_PREFIX}{month}"
            and os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1"
            and os.environ.get("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0") == "0"
            and os.environ.get("THEHEAT_OBSERVED_REPORT_MONTH") == f"{NOMINATION_PREFIX}{month}")


def is_direct(bundle: StoryBundle) -> bool:
    raw = bundle.raw_signal_dump
    source = raw.get("evidence") if isinstance(raw, dict) else None
    return (is_nino12(bundle) and isinstance(source, dict) and "report_sha256" in source
            and source["report_sha256"] is None)


def current_bundle_hold(bundle: StoryBundle, *, live: bool, clock: Callable[[], datetime]) -> str | None:
    """Check the carried month and, at live boundaries, reconstruct the exact warrant."""
    from src.editorial.revisions import fingerprint
    from src.two_bot.bundle_capture import capture_bundle

    if not is_direct(bundle) or expected_copy(bundle) is None:
        return "nino12_reviewed_claim_changed"
    source = bundle.raw_signal_dump["evidence"]
    captured = utc_datetime(source["captured_at"])
    if _current_month(bundle.event_id, source["captured_at"], utc_text(clock())) is None:
        return "nino12_report_not_current"
    if not live:
        return None
    try:
        current = nino12_monthly_capture.capture_monthly_table()
        checked_at = clock()
        if not captured <= utc_datetime(current.captured_at) <= checked_at:
            return "nino12_report_not_current"
        month = _current_month(bundle.event_id, source["captured_at"], utc_text(checked_at))
        if month is None:
            return "nino12_report_not_current"
        updated = _bundle_from_table(current.raw, bundle.event_id,
                                     captured_at=source["captured_at"], month=month)
        if (updated is None or fingerprint(capture_bundle(updated).payload()) != fingerprint(capture_bundle(bundle).payload())):
            return "nino12_current_source_changed"
    except ReportError as exc:
        return "nino12_current_source_changed" if str(exc) == "nino12_monthly_period_unavailable" else "nino12_current_source_unavailable"
    except (ValueError, TypeError, AttributeError):
        return "nino12_current_source_unavailable"
    return None


def direct_draft_hold(draft: dict, *, clock: Callable[[], datetime]) -> str | None:
    """Recheck a directly nominated report when the draft is about to be saved."""
    if draft.get("type") != KIND and not str(draft.get("event_id", "")).startswith(LINEAGE_PREFIX):
        return None
    from src.two_bot.candidate_derivation import retained_bundle

    try:
        bundle = retained_bundle(draft["review_context"]["two_bot"]["bundle"])
    except (AttributeError, KeyError, TypeError, ValueError):
        return "nino12_reviewed_claim_changed"
    copy = expected_copy(bundle)
    if (draft.get("type") != KIND or draft.get("event_id") != bundle.event_id
            or copy is None or draft.get("text") != copy):
        return "nino12_reviewed_claim_changed"
    if not is_direct(bundle):
        return "nino12_direct_report_required"
    if not nomination_context_matches(bundle.when[:7]):
        return "nino12_explicit_report_run_required"
    return current_bundle_hold(bundle, live=True, clock=clock)


def current_draft_hold(draft: dict, *, live: bool, clock: Callable[[], datetime]) -> str | None:
    """Check approved manual text and exact current provider bytes.

    The sender binds a live source read to the approved draft.
    """
    review = draft.get("review_context")
    two_bot = review.get("two_bot") if isinstance(review, dict) else None
    saved = two_bot.get("bundle") if isinstance(two_bot, dict) else None
    raw = saved.get("raw_signal_dump") if isinstance(saved, dict) else None
    source = raw.get("evidence") if isinstance(raw, dict) else None
    if not (draft.get("type") == KIND or str(draft.get("event_id", "")).startswith(LINEAGE_PREFIX)
            or isinstance(saved, dict) and saved.get("signal_kind") == KIND
            or isinstance(source, dict) and source.get("source_product") == PRODUCT):
        return None

    from src.editorial.revisions import fingerprint
    from src.two_bot.bundle_capture import capture_bundle
    from src.two_bot.candidate_derivation import retained_bundle

    approval = draft.get("approval_binding")
    if (not isinstance(approval, dict) or approval.get("mode") != "manual"
            or draft.get("hot10_rows")):
        return "nino12_manual_text_review_required"
    if not isinstance(saved, dict) or not isinstance(source, dict):
        return "nino12_reviewed_claim_changed"
    try:
        bundle = retained_bundle(saved)
        copy = expected_copy(bundle)
        if (draft.get("type") != KIND or draft.get("event_id") != bundle.event_id
                or copy is None or draft.get("text") != copy
                or fingerprint(capture_bundle(bundle).payload()) != fingerprint(saved)):
            return "nino12_reviewed_claim_changed"
    except (AttributeError, KeyError, TypeError, ValueError):
        return "nino12_reviewed_claim_changed"
    if "media_attachment" in draft:
        from src.media.nino12_graphic_adapter import MEDIA_KIND, spec_for_saved_nomination

        attachment, review = draft["media_attachment"], draft.get("review_binding")
        if not (isinstance(attachment, dict) and attachment.get("kind") == MEDIA_KIND
                and isinstance(review, dict) and review.get("kind") == "human_media"):
            return "nino12_manual_text_review_required"
        try:
            policy = approval["editorial_policy"]
            spec_for_saved_nomination(draft, synthetic=False, policy_source_sha256=policy["source_sha256"],
                                      editorial_policy=policy)
        except (AttributeError, KeyError, TypeError, ValueError):
            return "nino12_reviewed_claim_changed"
    return current_bundle_hold(bundle, live=live, clock=clock)
