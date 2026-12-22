"""Bind Seattle's completed daily snowfall claim to the current NWS issue."""

from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from decimal import Decimal
import os
import re

from src.data import nws_completed_snow as snow
from src.data._bulletin_http import NWS_PRODUCTS
from src.editorial import observed_scope as scope
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

FLAG = scope.NWS_SNOW_FLAG
KIND = scope.NWS_SNOW_KIND
SOURCE = "nws_seattle_daily_snow"
AUTO_DELAY = timedelta(minutes=1)
is_family = scope.is_nws_snow
MONTHS = ("Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.")
SITE = "Seattle–Tacoma International Airport"


def enabled() -> bool:
    return (scope.enabled() and os.environ.get(FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def event_id(record: snow.SnowReport) -> str:
    return f"{scope.NWS_SNOW_PREFIX}{record.day}"


def _evidence(record: snow.SnowReport) -> dict:
    # An unrelated index inventory change does not alter the exact product.
    return {"url": record.source_url, "sha256": record.source_sha256,
            "issued_at": record.issued_at.isoformat(), "day": record.day.isoformat(),
            "inches": str(record.inches), "prior_inches": str(record.prior_inches),
            "prior_year": record.prior_year, "since": record.record_period_start_year}


def _decode(raw: object) -> snow.SnowReport:
    try:
        if not isinstance(raw, dict):
            raise ValueError
        day, issued = date.fromisoformat(raw["day"]), datetime.fromisoformat(raw["issued_at"])
        if (not re.fullmatch(rf"{re.escape(NWS_PRODUCTS)}/[0-9a-f]{{8}}(?:-[0-9a-f]{{4}}){{3}}-[0-9a-f]{{12}}", raw["url"])
                or not re.fullmatch(r"[0-9a-f]{64}", raw["sha256"])
                or issued.utcoffset() != timedelta() or issued.second or issued.microsecond
                or issued.astimezone(snow.LOCAL).date() - day != timedelta(days=1)
                or any(not re.fullmatch(r"[0-9]{1,2}\.[0-9]", raw[key]) for key in ("inches", "prior_inches"))
                or any(type(raw[key]) is not int for key in ("since", "prior_year"))):
            raise ValueError
        inches, prior = Decimal(raw["inches"]), Decimal(raw["prior_inches"])
        day.replace(year=raw["prior_year"])
        if (not 1800 <= raw["since"] <= raw["prior_year"] < day.year
                or not snow.qualifies_amounts(inches, prior)):
            raise ValueError
        record = snow.SnowReport(raw["url"], raw["sha256"], "", issued, day, inches,
                                 prior, raw["prior_year"], raw["since"], ())
        if _evidence(record) == raw:
            return record
    except (TypeError, KeyError, ValueError, OverflowError):
        pass
    raise snow.SnowReportHeld("nws_snow_evidence_invalid")


def build_bundle(record: snow.SnowReport) -> StoryBundle:
    evidence = _evidence(record)
    _decode(evidence)
    return StoryBundle(
        signal_kind=KIND, country="US", where=f"{SITE}, Washington", when=record.issued_at.isoformat(),
        event_id=event_id(record),
        headline_metric={"label": "completed_day_snowfall", "value": float(record.inches), "unit": "in"},
        current_facts=[
            {"label": "observed_local_calendar_day", "value": record.day.isoformat()},
            {"label": "public_source_url", "value": record.source_url},
        ],
        historical_context={"scope": "NWS same-calendar-date snowfall record at the same airport",
                            "prior_inches": float(record.prior_inches), "prior_year": record.prior_year},
        raw_signal_dump={"report_schema": scope.NWS_SNOW_SCHEMA, "source_product": scope.NWS_SNOW_PRODUCT,
                         "evidence": evidence},
    )


def validate_bundle(bundle: object) -> snow.SnowReport:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    record = _decode(raw.get("evidence") if isinstance(raw, dict) else None)
    if fingerprint(payload) != fingerprint(build_bundle(record).to_dict()):
        raise snow.SnowReportHeld("nws_snow_bundle_changed")
    return record


def body(record: snow.SnowReport) -> str:
    local_day = f"{MONTHS[record.day.month - 1]} {record.day.day}"
    amount = f"{record.inches.normalize():f}"
    difference = f"{(record.inches - record.prior_inches).normalize():f}"
    return (f"Sea-Tac got {amount} inches of snow on {local_day}, beating its record for the date "
            f"by {difference} inches, the National Weather Service reports.")


def claims_hold(text: str, bundle: StoryBundle | dict) -> str | None:
    try:
        return None if text == body(validate_bundle(bundle)) else "nws_snow_copy_outside_supported_claim"
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "nws_snow_bundle_invalid"


def episode_hold(bundle: StoryBundle | dict, prior_drafts: Iterable[dict]) -> str | None:
    try:
        record = validate_bundle(bundle)
        for draft in prior_drafts:
            if (draft.get("status") not in ("pending", "approved", "posted")
                    or not is_family({"signal_kind": draft.get("type"), "event_id": draft.get("event_id")})):
                continue
            earlier = validate_bundle(draft["review_context"]["two_bot"]["bundle"])
            if earlier.day != record.day and abs(earlier.day - record.day) <= timedelta(days=1):
                return "nws_snow_adjacent_observation"
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "nws_snow_episode_history_unavailable"
    return None


def _fresh(record: snow.SnowReport, now: datetime, delay: timedelta) -> bool:
    moment = now + delay
    return (now.utcoffset() is not None and record.issued_at <= now
            and moment - record.issued_at <= snow.MAX_AGE
            and moment.astimezone(snow.LOCAL).date() - record.day == timedelta(days=1))


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "nws_snow_route_disabled"
    try:
        record = validate_bundle(bundle)
        if not _fresh(record, now(), minimum_delay):
            return "nws_snow_expired_or_incomplete"
        if automatic_text_hold(body(record)):
            return "nws_snow_copy_unqualified"
        if live and _evidence(snow.read_current(now)) != _evidence(record):
            return "nws_snow_source_changed"
        if not enabled():
            return "nws_snow_route_disabled"
        if not _fresh(record, now(), minimum_delay):
            return "nws_snow_expired_or_incomplete"
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        return str(exc) if isinstance(exc, snow.SnowReportHeld) else "nws_snow_bundle_invalid"
    return None


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool = False,
               prior_drafts: Iterable[dict] = ()) -> str | None:
    context = draft.get("review_context")
    two_bot = context.get("two_bot") if isinstance(context, dict) else None
    bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
    if not is_family({"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}) and not is_family(bundle):
        return None
    if (draft.get("type") != KIND or not isinstance(bundle, dict) or bundle.get("signal_kind") != KIND
            or draft.get("event_id") != bundle.get("event_id")):
        return "nws_snow_draft_identity_changed"
    return (claims_hold(draft.get("text", ""), bundle) or episode_hold(bundle, prior_drafts)
            or source_hold(bundle, now=now, live=live))
