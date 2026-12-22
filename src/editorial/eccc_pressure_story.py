"""Keep the ECCC land-pressure observation, historical scope and copy together."""

from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
import os
import re

from src.data import eccc_daily_records as archive, eccc_pressure_records as pressure
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.observed_scope import (
    ECCC_PRESSURE_KIND as KIND, ECCC_PRESSURE_PREFIX as PREFIX,
    ECCC_PRESSURE_PRODUCT as PRODUCT, ECCC_PRESSURE_SCHEMA as SCHEMA,
    enabled as observed_enabled, is_eccc_pressure_record as is_family,
)
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

PUBLISHER = "Environment and Climate Change Canada"
REGION = "Newfoundland and Labrador"
SOURCE = "eccc_pressure_records"
FLAG = "THEHEAT_ECCC_PRESSURE_RECORDS_ENABLED"
AUTO_FLAG = "THEHEAT_ECCC_PRESSURE_AUTOMATIC_TEXT"
AUTO_DELAY = timedelta(minutes=1)
LICENCE_URL = "https://eccc-msc.github.io/open-data/en/licence/"
_MONTHS = (
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
)
_CAPTURE_FIELDS = (
    "url", "issued_at", "retrieved_at", "response_sha256", "observed_on",
    "station", "current_hpa", "prior_on", "prior_station", "prior_hpa",
)


def enabled() -> bool:
    return observed_enabled() and os.environ.get(FLAG) == "1"


def automatic_enabled() -> bool:
    from src.editorial.approval import autoship_on_critic_pass_enabled

    return (enabled() and os.environ.get(AUTO_FLAG) == "1"
            and autoship_on_critic_pass_enabled()
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main")


def _capture(record: pressure.PressureRecord) -> dict[str, str]:
    return {
        "url": record.bulletin.url, "issued_at": record.bulletin.issued_at.isoformat(),
        "retrieved_at": record.retrieved_at.isoformat(), "response_sha256": record.response_sha256,
        "observed_on": record.observed_on.isoformat(), "station": record.station,
        "current_hpa": f"{record.current_hpa:.1f}", "prior_on": record.prior_on.isoformat(),
        "prior_station": record.prior_station, "prior_hpa": f"{record.prior_hpa:.1f}",
    }


def build_bundle(record: pressure.PressureRecord) -> StoryBundle:
    pressure.validate_record(record)
    return StoryBundle(
        event_id=f"{PREFIX}{record.observed_on:%Y%m%d}", signal_kind=KIND,
        where=f"{REGION}, Canada", country="CA", when=record.observed_on.isoformat(),
        headline_metric={"label": "monthly_land_minimum_pressure", "value": float(record.current_hpa), "unit": "hPa"},
        current_facts=[
            {"label": "current_station", "value": record.station},
            {"label": "previous_station", "value": record.prior_station},
            {"label": "previous_local_day", "value": record.prior_on.isoformat()},
            {"label": "previous_pressure", "value": float(record.prior_hpa), "unit": "hPa"},
            {"label": "below_previous_record", "value": float(record.change_hpa), "unit": "hPa"},
            {"label": "source", "value": PUBLISHER},
            {"label": "public_source_url", "value": record.bulletin.url},
        ],
        historical_context={
            "scope": "Province-wide monthly minimum measured on land, per the preliminary official summary.",
            "month": _MONTHS[record.observed_on.month - 1],
        },
        raw_signal_dump={"report_schema": SCHEMA, "source_product": PRODUCT, "evidence": _capture(record)},
    )


def validate_bundle(bundle: StoryBundle | dict) -> pressure.PressureRecord:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    data = raw.get("evidence") if isinstance(raw, dict) else None
    if (not isinstance(data, dict) or set(data) != set(_CAPTURE_FIELDS)
            or not all(isinstance(value, str) and 0 < len(value) <= 190 for value in data.values())
            or not all(re.fullmatch(r"[0-9]{3,4}\.[0-9]", data[key]) for key in ("current_hpa", "prior_hpa"))):
        raise archive.SummaryHeld("eccc_pressure_capture_invalid")
    record = pressure.PressureRecord(
        bulletin=archive.BulletinRef(data["url"], datetime.fromisoformat(data["issued_at"])),
        retrieved_at=datetime.fromisoformat(data["retrieved_at"]), response_sha256=data["response_sha256"],
        observed_on=date.fromisoformat(data["observed_on"]), station=data["station"],
        current_hpa=Decimal(data["current_hpa"]), prior_on=date.fromisoformat(data["prior_on"]),
        prior_station=data["prior_station"], prior_hpa=Decimal(data["prior_hpa"]),
    )
    if fingerprint(build_bundle(record).to_dict()) != fingerprint(payload):
        raise archive.SummaryHeld("eccc_pressure_bundle_changed")
    return record


def expected_text(bundle: StoryBundle | dict) -> str:
    record = validate_bundle(bundle)
    month = _MONTHS[record.observed_on.month - 1]
    station = record.station.title().replace("'S", "'s")
    text = (f"{station} hit {record.current_hpa:.1f} hPa, {record.change_hpa:.1f} hPa below "
            f"{REGION}’s old {month} low on land. Source: {PUBLISHER}.\n{LICENCE_URL}")
    if automatic_text_hold(text):
        raise archive.SummaryHeld("eccc_pressure_copy_exceeds_cap")
    return text


def claims_hold(text: str, bundle: StoryBundle | dict) -> str | None:
    try:
        expected = expected_text(bundle)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "eccc_pressure_source_invalid"
    return None if text == expected else "eccc_pressure_copy_outside_supported_claim"


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "eccc_pressure_route_disabled"
    try:
        record = validate_bundle(bundle)
        current_time = archive._utc(now())
        if (current_time < record.retrieved_at
                or current_time + minimum_delay - record.bulletin.issued_at > archive.MAX_AGE):
            return "eccc_no_current_issue"
        if live:
            latest = pressure.fetch_record(now)
            evidence = _capture(record)
            evidence["retrieved_at"] = latest.retrieved_at.isoformat()
            if evidence != _capture(latest):
                return "eccc_pressure_source_changed"
        if not enabled():
            return "eccc_pressure_route_disabled"
    except archive.SummaryHeld as exc:
        return str(exc)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "eccc_pressure_source_invalid"
    return None


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool) -> str | None:
    context = draft.get("review_context")
    checks = context.get("two_bot") if isinstance(context, dict) else None
    retained = checks.get("bundle") if isinstance(checks, dict) else None
    outer = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
    if not (is_family(outer) or is_family(retained)):
        return None
    if (not isinstance(retained, dict) or draft.get("type") != KIND or retained.get("signal_kind") != KIND
            or retained.get("event_id") != draft.get("event_id") or not isinstance(draft.get("text"), str)):
        return "eccc_pressure_draft_identity_changed"
    approval = draft.get("approval_binding")
    if isinstance(approval, dict) and approval.get("mode") == "auto" and not automatic_enabled():
        return "eccc_pressure_automatic_route_disabled"
    return claims_hold(draft["text"], retained) or source_hold(retained, now=now, live=live)
