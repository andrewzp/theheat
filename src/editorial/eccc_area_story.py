"""Editorial qualification and current-source checks for ECCC area records."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
import os
import re
from typing import Any

from src.data import eccc_daily_records as eccc
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.observed_scope import ECCC_FLAG as FLAG, ECCC_KIND as KIND, ECCC_PREFIX as PREFIX
from src.editorial.observed_scope import ECCC_PRODUCT as PRODUCT, ECCC_SCHEMA as SCHEMA
from src.editorial.observed_scope import enabled as observed_enabled, is_eccc_area_record as is_family
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

SOURCE = "eccc_daily_records"
AUTO_DELAY = timedelta(minutes=1)
_MONTHS = ("Jan.", "Feb.", "March", "April", "May", "June", "July", "August", "Sept.", "Oct.", "Nov.", "Dec.")


def enabled() -> bool:
    return os.environ.get(FLAG) == "1" and observed_enabled()


def _evidence(summary: eccc.DailySummary) -> dict:
    return {
        "bulletin_url": summary.bulletin.url,
        "issued_at": summary.bulletin.issued_at.isoformat(),
        "retrieved_at": summary.retrieved_at.isoformat(),
        "response_sha256": summary.response_sha256,
        "areas": [[r.area, r.station, str(r.current_c), str(r.prior_c), r.prior_year, r.history_start_year]
                  for r in summary.records],
    }


def _clock(value: Any) -> datetime:
    if not isinstance(value, str) or len(value) > 40:
        raise eccc.SummaryHeld("eccc_capture_time_invalid")
    return eccc._utc(datetime.fromisoformat(value))


def _area(row: Any, year: int) -> eccc.AreaRecord:
    if not isinstance(row, list) or len(row) != 6:
        raise eccc.SummaryHeld("eccc_capture_row_invalid")
    place, station, current, prior, previous_year, earliest_year = row
    if (not all(isinstance(field, str) and 0 < len(field) <= 96 and "\n" not in field and "\r" not in field
                for field in (place, station, current, prior))
            or type(previous_year) is not int or type(earliest_year) is not int):
        raise eccc.SummaryHeld("eccc_capture_row_invalid")
    comparison = f"NEW RECORD OF {current}\nOLD RECORD OF {prior} SET IN {previous_year}"
    if current == prior:
        comparison = f"TIED RECORD OF {current} SET IN {previous_year}"
    return eccc._area_record(
        f"{place} AREA ({station})\n{comparison}\nRECORDS IN THIS AREA HAVE BEEN KEPT SINCE {earliest_year}",
        year, includes_ties=True,
    )


def _decode(evidence: Any) -> eccc.DailySummary:
    if not isinstance(evidence, dict):
        raise eccc.SummaryHeld("eccc_capture_missing")
    issue, retrieved = _clock(evidence.get("issued_at")), _clock(evidence.get("retrieved_at"))
    url, digest, rows = evidence.get("bulletin_url"), evidence.get("response_sha256"), evidence.get("areas")
    if (not isinstance(url, str) or not isinstance(digest, str) or re.fullmatch(r"[a-f0-9]{64}", digest) is None
            or not isinstance(rows, list) or not 1 <= len(rows) <= eccc.MAX_RECORDS
            or not timedelta(0) <= retrieved - issue <= eccc.MAX_AGE):
        raise eccc.SummaryHeld("eccc_capture_invalid")
    eccc.validate_bulletin_url(url, issue)
    observed_on = issue.astimezone(eccc.STATION_CLOCK).date() - timedelta(days=1)
    records = tuple(_area(row, observed_on.year) for row in rows)
    if len({r.area for r in records}) != len(records):
        raise eccc.SummaryHeld("eccc_duplicate_area")
    result = eccc.DailySummary(eccc.BulletinRef(url, issue), observed_on, records, retrieved, digest)
    if _evidence(result) != evidence:
        raise eccc.SummaryHeld("eccc_capture_changed")
    return result


def lead_record(summary: eccc.DailySummary) -> eccc.AreaRecord:
    broken = summary.broken_records
    # Require breadth and an unusually durable comparison, even on a day with
    # many routine date-specific records. Scope stays the issuer's named area.
    strong = [r for r in broken if summary.observed_on.year - r.prior_year >= 50 and r.current_c - r.prior_c >= 2]
    if len(broken) < 3 or not strong:
        raise eccc.SummaryHeld("eccc_below_editorial_gate")
    return max(strong, key=lambda r: (-r.prior_year, r.current_c - r.prior_c, r.area))


def _display(area: str) -> str:
    return area.replace("(", "").replace(")", "").title()


def _bundle(summary: eccc.DailySummary, evidence: dict) -> StoryBundle:
    lead = lead_record(summary)
    count = len(summary.broken_records)
    return StoryBundle(
        signal_kind=KIND, where="New Brunswick, Canada", country="CA",
        when=summary.observed_on.isoformat(), event_id=f"{PREFIX}{summary.observed_on:%Y%m%d}",
        headline_metric={"label": "daily_area_heat_records_broken", "value": count, "unit": "areas"},
        current_facts=[
            {"label": "observed_local_date", "value": summary.observed_on.isoformat()},
            {"label": "broken_area_records", "value": count},
            {"label": "tied_area_records", "value": len(summary.records) - count},
            {"label": "area", "value": _display(lead.area)},
            {"label": "reporting_station", "value": lead.station},
            {"label": "daily_high_c", "value": float(lead.current_c)},
            {"label": "same_area_calendar_day_prior_high_c", "value": float(lead.prior_c)},
            {"label": "prior_high_year", "value": lead.prior_year},
            {"label": "source", "value": "Environment Canada"},
            {"label": "public_source_url", "value": summary.bulletin.url},
        ],
        historical_context={
            "scope": "Preliminary Environment Canada same-calendar-day maxima in selected area histories.",
            "comparator": "An area can combine station histories. The previous mark is an area comparator.",
        },
        raw_signal_dump={"report_schema": SCHEMA, "source_product": PRODUCT, "evidence": evidence},
    )


def build_bundle(summary: eccc.DailySummary) -> StoryBundle:
    capture = _evidence(summary)
    rebuilt = _decode(capture)
    if rebuilt != summary:
        raise eccc.SummaryHeld("eccc_capture_changed")
    return _bundle(rebuilt, capture)


def validate_bundle(bundle: object) -> eccc.DailySummary:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    if not isinstance(raw, dict):
        raise eccc.SummaryHeld("eccc_capture_missing")
    capture = raw.get("evidence")
    if not isinstance(capture, dict):
        raise eccc.SummaryHeld("eccc_capture_missing")
    summary = _decode(capture)
    if fingerprint(_bundle(summary, capture).to_dict()) != fingerprint(payload):
        raise eccc.SummaryHeld("eccc_bundle_changed")
    return summary


def _body(summary: eccc.DailySummary) -> str:
    lead = lead_record(summary)
    date = f"{_MONTHS[summary.observed_on.month - 1]} {summary.observed_on.day}"
    if summary.bulletin.url == eccc.ECCC_SUMMARY_URL:
        return (f"{len(summary.broken_records)} daily records fell {date} — "
                f"{_display(lead.area)} area hit {lead.current_c:g}°C, "
                f"{lead.current_c - lead.prior_c:g}°C over {lead.prior_year}’s mark.\n"
                f"Weather summary for New Brunswick, Environment Canada\n{eccc.ECCC_SUMMARY_URL}")
    return (f"New Brunswick broke {len(summary.broken_records)} daily heat records on {date}, including "
            f"{lead.current_c:g}°C in the {_display(lead.area)} area, "
            f"{lead.current_c - lead.prior_c:g}°C above its {lead.prior_year} mark, Environment Canada reports.")


def expected_body(bundle: StoryBundle | dict) -> str:
    return _body(validate_bundle(bundle))


def claims_hold(text: str, bundle: StoryBundle | dict) -> str | None:
    try:
        expected = expected_body(bundle)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "eccc_source_invalid"
    return None if text == expected else "eccc_copy_outside_supported_claim"


def episode_hold(bundle: StoryBundle | dict, drafts: Iterable[dict]) -> str | None:
    try:
        incoming = validate_bundle(bundle)
        event_id = f"{PREFIX}{incoming.observed_on:%Y%m%d}"
        for draft in drafts:
            if draft.get("status") not in ("pending", "approved", "posted") or draft.get("event_id") == event_id:
                continue
            outer = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
            if not is_family(outer):
                continue
            previous = validate_bundle(draft["review_context"]["two_bot"]["bundle"])
            # Leave two source dates between stories based on the same
            # regional summary. This is an editorial repeat hold.
            if abs(incoming.observed_on - previous.observed_on) <= timedelta(days=2):
                return "eccc_recent_area_heat_story"
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "eccc_episode_history_unavailable"
    return None


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "eccc_observed_route_disabled"
    try:
        summary = validate_bundle(bundle)
        if summary.bulletin.url != eccc.ECCC_SUMMARY_URL:
            return "eccc_source_transport_changed"
        if automatic_text_hold(_body(summary)):
            return "eccc_supported_copy_exceeds_cap"
        clock = eccc._utc(now())
        if clock < summary.retrieved_at or clock + minimum_delay - summary.bulletin.issued_at > eccc.MAX_AGE:
            return "eccc_no_current_issue"
        if live:
            current = eccc.fetch_summary(now)
            if (current.bulletin, current.response_sha256, current.records) != (
                    summary.bulletin, summary.response_sha256, summary.records):
                return "eccc_source_changed"
        if not enabled():
            return "eccc_observed_route_disabled"
    except eccc.SummaryHeld as exc:
        return str(exc)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "eccc_source_invalid"
    return None


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool,
               prior_drafts: Iterable[dict] = ()) -> str | None:
    context = draft.get("review_context")
    checks = context.get("two_bot") if isinstance(context, dict) else None
    bundle = checks.get("bundle") if isinstance(checks, dict) else None
    outer = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
    if not (is_family(outer) or is_family(bundle)):
        return None
    if (not isinstance(bundle, dict) or draft.get("type") != KIND or bundle.get("signal_kind") != KIND
            or draft.get("event_id") != bundle.get("event_id") or not isinstance(draft.get("text"), str)):
        return "eccc_draft_identity_changed"
    return (claims_hold(draft["text"], bundle) or episode_hold(bundle, prior_drafts)
            or source_hold(bundle, now=now, live=live))
