"""Exact copy, saved evidence, and freshness rules for reported NWS rain."""

from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from decimal import Decimal
import os
import re

from src.data import nws_precipitation_statement as pns
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.observed_scope import (
    NWS_RAIN_FLAG as FLAG, NWS_RAIN_KIND as KIND, NWS_RAIN_PREFIX as PREFIX,
    NWS_RAIN_PRODUCT as PRODUCT, NWS_RAIN_SCHEMA as SCHEMA,
    enabled as observed_only, is_nws_rain as is_family,
)
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

SOURCE = "nws_precipitation_statement"
AUTO_DELAY = timedelta(minutes=1)
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def enabled() -> bool:
    return (observed_only() and os.environ.get(FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule" and os.environ.get("GITHUB_REF") == "refs/heads/main")


def _retained(report: pns.Statement) -> dict:
    return {"id": report.product_id, "issue": report.issued_at.isoformat(), "start": report.start.isoformat(),
            "end": report.end.isoformat(), "text_sha256": report.text_sha256,
            "gauges": [vars(g).copy() for g in report.gauges]}


def _decode(raw: object) -> pns.Statement:
    if not isinstance(raw, dict):
        raise pns.StatementHeld("nws_rain_bundle_invalid")
    ident, digest = raw.get("id"), raw.get("text_sha256")
    if (not isinstance(ident, str) or not re.fullmatch(pns.UUID, ident)
            or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)
            or not isinstance(raw.get("gauges"), list) or len(raw["gauges"]) != 3):
        raise pns.StatementHeld("nws_rain_bundle_invalid")
    issue = pns._instant(raw.get("issue"))
    start, end = date.fromisoformat(raw["start"]), date.fromisoformat(raw["end"])
    end_at = datetime(end.year, end.month, end.day, 7, tzinfo=pns.LOCAL)
    top, middle, last = (pns.Gauge(**row) for row in raw["gauges"])
    gauges = (top, middle, last)
    if (not timedelta(days=1) <= end - start <= timedelta(days=4)
            or not timedelta() <= issue - end_at <= timedelta(hours=14)
            or not all(pns.checked_gauge(g, start, end, issue) for g in gauges)
            or not all(Decimal(a.inches) >= Decimal(b.inches) for a, b in zip(gauges, gauges[1:]))
            or not pns.qualify(gauges)):
        raise pns.StatementHeld("nws_rain_bundle_unqualified")
    report = pns.Statement(ident, issue, start, end, digest, gauges)
    if _retained(report) != raw:
        raise pns.StatementHeld("nws_rain_bundle_changed")
    return report


def _event_id(report: pns.Statement) -> str:
    return f"{PREFIX}{report.end:%Y%m%d}"


def build_bundle(report: pns.Statement) -> StoryBundle:
    raw = _retained(report)
    _decode(raw)
    lead, *peers = report.gauges
    return StoryBundle(
        signal_kind=KIND, country="US", where=f"{lead.county} County, Florida", when=report.issued_at.isoformat(),
        event_id=_event_id(report), headline_metric={"label": "reported_storm_rainfall", "value": float(lead.inches), "unit": "inches"},
        current_facts=[{"label": "rain_gauges", "value": [vars(g).copy() for g in report.gauges]},
                       {"label": "nearby_gauges_at_least_inches", "value": int(min(Decimal(g.inches) for g in peers))},
                       {"label": "storm_dates", "value": [report.start.isoformat(), report.end.isoformat()]},
                       {"label": "public_source_url", "value": report.url}],
        historical_context={"scope": "Three different gauge reports in one county. No common station cutoff, city average, record or flood impact is asserted."},
        raw_signal_dump={"report_schema": SCHEMA, "source_product": PRODUCT, "evidence": raw},
    )


def validate_bundle(bundle: object) -> pns.Statement:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    if not isinstance(raw, dict):
        raise pns.StatementHeld("nws_rain_bundle_invalid")
    try:
        report = _decode(raw.get("evidence"))
        if fingerprint(payload) != fingerprint(build_bundle(report).to_dict()):
            raise pns.StatementHeld("nws_rain_bundle_changed")
    except (KeyError, TypeError, OverflowError, RecursionError) as exc:
        raise pns.StatementHeld("nws_rain_bundle_invalid") from exc
    return report


def body(report: pns.Statement) -> str:
    lead, *peers = report.gauges
    peer_floor = int(min(Decimal(g.inches) for g in peers))
    month = MONTHS[report.start.month - 1]
    end = str(report.end.day) if report.start.month == report.end.month else f"{MONTHS[report.end.month - 1]} {report.end.day}"
    return (f"A gauge near {lead.locality}, Florida, reported {Decimal(lead.inches):g} inches of rain in the "
            f"{month} {report.start.day}–{end} storm. Two nearby gauges reached at least {peer_floor} inches, the NWS reports.")


def claims_hold(text: str, bundle: StoryBundle | dict) -> str | None:
    try:
        return None if text == body(validate_bundle(bundle)) else "nws_rain_copy_outside_supported_claim"
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "nws_rain_bundle_invalid"


def episode_hold(bundle: StoryBundle | dict, drafts: Iterable[dict]) -> str | None:
    try:
        report = validate_bundle(bundle)
        for draft in drafts:
            if (draft.get("status") not in ("pending", "approved", "posted") or draft.get("event_id") == _event_id(report)
                    or not is_family({"signal_kind": draft.get("type"), "event_id": draft.get("event_id")})):
                continue
            prior = validate_bundle(draft["review_context"]["two_bot"]["bundle"])
            if max(prior.start, report.start) < min(prior.end, report.end):
                return "nws_rain_overlapping_storm"
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "nws_rain_episode_history_unavailable"
    return None


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "nws_rain_route_disabled"
    try:
        report = validate_bundle(bundle)
        moment = now()
        if (moment.utcoffset() is None or not timedelta() <= moment - report.issued_at
                or moment + minimum_delay - report.issued_at > pns.MAX_AGE):
            return "nws_rain_issue_stale_or_future"
        copy = body(report)
        if len(copy) > 200 or automatic_text_hold(copy):
            return "nws_rain_copy_exceeds_cap"
        if live and pns.fetch_statement(now) != report:
            return "nws_rain_source_changed"
        if not enabled():
            return "nws_rain_route_disabled"
    except pns.StatementHeld as hold:
        return str(hold)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "nws_rain_bundle_invalid"
    return None


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool,
               prior_drafts: Iterable[dict] = ()) -> str | None:
    context = draft.get("review_context")
    checks = context.get("two_bot") if isinstance(context, dict) else None
    bundle = checks.get("bundle") if isinstance(checks, dict) else None
    if not (is_family({"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}) or is_family(bundle)):
        return None
    if (not isinstance(bundle, dict) or draft.get("type") != KIND or bundle.get("signal_kind") != KIND
            or draft.get("event_id") != bundle.get("event_id") or not isinstance(draft.get("text"), str)):
        return "nws_rain_draft_identity_changed"
    return (claims_hold(draft["text"], bundle) or episode_hold(bundle, prior_drafts)
            or source_hold(bundle, now=now, live=live))
