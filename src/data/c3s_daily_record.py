"""A nominated record from the finalized daily global ERA5 archive."""

from __future__ import annotations

import csv
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import os
import re
from time import monotonic
from typing import TypedDict, cast

from src.two_bot.types import StoryBundle


KEY = "c3s_daily_record"
KIND = "c3s_daily_archive_record"
NOMINATION = "latest-daily-record"
PRODUCT = "copernicus-c3s-era5-global-daily-record-v1"
ARCHIVE = ("https://sites.ecmwf.int/data/climatepulse/timeseries/csv/daily/"
           "timeseries_era5_t2m_daily_global.csv")
LINK = "https://pulse.climate.copernicus.eu/"
PUBLISHER = "Copernicus Climate Change Service / ECMWF"
ARCHIVE_START = date(1940, 1, 1)
HEADER = "date,t2m,clim_1991_2020,anom_1991_2020,offset_1850_1900,anom_1850_1900,status"
MAX_BYTES = 4 * 1024 * 1024
WINDOW = timedelta(hours=36)
DAY = timedelta(days=1)
_EVENT_PREFIX = "c3s-daily-streak:"
_METRIC = "finalized_days_above_2c"
_METADATA = (
    "# Title: ERA5 daily 2m temperature, Global domain",
    "# Region: Global domain; all points; all longitudes, all latitudes",
    "# Units: degC",
    "# Source: Copernicus Climate Change Service (C3S), ECMWF",
    "# Licence: CC-BY-4.0 (Creative Commons Attribution 4.0 International)",
)


class ReportHeld(ValueError):
    """Fixed source refusal."""


class _FindingCore(TypedDict):
    first_day: str
    last_day: str
    previous_first_day: str
    previous_last_day: str
    issued_at: str
    retrieved_at: str
    response_sha256: str


class Finding(_FindingCore, total=False):
    finalized_through: str


def _time(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None or value != stamp.astimezone(UTC).isoformat():
        raise ValueError("noncanonical UTC timestamp")
    return stamp


def _date(value: str) -> date:
    day = date.fromisoformat(value)
    if value != day.isoformat():
        raise ValueError("noncanonical calendar date")
    return day


def _length(period: tuple[date, date]) -> int:
    return (period[1] - period[0]).days + 1


def _assemble_streaks(lines: list[str], issued: datetime) -> tuple[date, list[tuple[date, date]]]:
    """Count consecutive finalized days above 2°C."""
    expected = ARCHIVE_START
    start = last_final = None
    periods: list[tuple[date, date]] = []
    preliminary = False
    for day, absolute, normal, modern, offset, anomaly, status in csv.reader(lines, strict=True):
        stamp = _date(day)
        if stamp != expected or preliminary or status not in ("FINAL", "PRELIMINARY"):
            raise ValueError("invalid archive sequence")
        exact, baseline, modern_value, offset_value, delta = (
            Decimal(value) for value in (absolute, normal, modern, offset, anomaly)
        )
        if (not all(value.is_finite() and abs(value) <= 50
                    for value in (exact, baseline, modern_value, offset_value, delta))
                or abs(modern_value + offset_value - delta) > Decimal("0.0002")
                or abs(exact - baseline - modern_value) > Decimal("0.0002")):
            raise ValueError("invalid archive values")
        preliminary = status == "PRELIMINARY"
        if not preliminary:
            last_final = stamp
        if not preliminary and delta > 2:
            start = stamp if start is None else start
        elif start is not None:
            periods.append((start, stamp - DAY))
            start = None
        expected += DAY
    if start is not None:
        periods.append((start, expected - DAY))
    if (last_final is None or not 1 <= (issued.date() - last_final).days <= 4
            or not 1 <= (issued.date() - (expected - DAY)).days <= 4):
        raise ValueError("invalid last daily row")
    return last_final, periods


def parse_archive(raw: bytes, *, captured: datetime) -> Finding | None:
    """Find the current or just-ended record in finalized observations."""
    if not 0 < len(raw) <= MAX_BYTES:
        raise ReportHeld("c3s_daily_archive_size")
    try:
        if captured.tzinfo is None or captured.utcoffset() is None:
            raise ValueError("missing capture clock")
        lines = raw.decode("utf-8").splitlines()
        header = lines.index(HEADER)
        metadata = lines[:header]
        if not all(line.startswith("#") for line in metadata) or any(metadata.count(row) != 1 for row in _METADATA):
            raise ValueError("invalid archive metadata")
        creation, = [line for line in metadata if line.startswith("# Created: ")]
        issued = datetime.strptime(creation, "# Created: %Y-%m-%d %H:%M UTC").replace(tzinfo=UTC)
        if not issued <= captured < issued + WINDOW:
            raise ReportHeld("c3s_daily_archive_stale")
        last_final, periods = _assemble_streaks(lines[header + 1:], issued)
    except ReportHeld:
        raise
    except (ArithmeticError, ValueError, csv.Error):
        raise ReportHeld("c3s_daily_archive_unqualified") from None
    if len(periods) < 2 or last_final - periods[-1][1] > 2 * DAY:
        return None
    current = periods.pop()
    previous = max(periods, key=_length)
    if _length(current) <= _length(previous):
        return None
    finding = Finding(
        first_day=current[0].isoformat(), last_day=current[1].isoformat(),
        previous_first_day=previous[0].isoformat(), previous_last_day=previous[1].isoformat(),
        issued_at=issued.isoformat(), retrieved_at=captured.astimezone(UTC).isoformat(),
        response_sha256=sha256(raw).hexdigest(),
    )
    if last_final != current[1]:
        finding["finalized_through"] = last_final.isoformat()
    return finding


def fetch_report() -> Finding | None:
    """Read the fixed public archive once."""
    import requests
    from src.data._http import fetch_with_retry
    body = bytearray()
    deadline = monotonic() + 15
    try:
        with requests.Session() as session:
            session.trust_env = False
            with fetch_with_retry(ARCHIVE, attempts=1, timeout=(5, 5), request=session.get,
                                  allow_redirects=False, stream=True) as response:
                if response.status_code != 200:
                    raise ReportHeld("c3s_daily_source_unavailable")
                for part in response.iter_content(16_384):
                    if len(body) + len(part) > MAX_BYTES:
                        raise ReportHeld("c3s_daily_archive_size")
                    if monotonic() >= deadline:
                        raise ReportHeld("c3s_daily_source_timeout")
                    body.extend(part)
    except requests.RequestException:
        raise ReportHeld("c3s_daily_source_unavailable") from None
    return parse_archive(bytes(body), captured=datetime.now(UTC))


def build_bundle(finding: Finding) -> StoryBundle:
    first, last = _date(finding["first_day"]), _date(finding["last_day"])
    prior_first, prior_last = _date(finding["previous_first_day"]), _date(finding["previous_last_day"])
    facts = {
        "publisher": PUBLISHER, "public_source_url": LINK, "start_date": str(first), "end_date": str(last),
        "previous_start_date": str(prior_first), "previous_end_date": str(prior_last),
        "previous_longest_days": _length((prior_first, prior_last)), "reference_period": "1850–1900",
        "evidence_type": "retrospective ERA5 estimates, finalized daily global archive since 1940",
    }
    return StoryBundle(
        signal_kind=KIND, event_id=_EVENT_PREFIX + str(first), where="Global", when=str(last),
        headline_metric={"label": _METRIC, "value": _length((first, last)), "unit": "days"},
        current_facts=[{"label": key, "value": value} for key, value in facts.items()],
        historical_context={"scope": "Consecutive finalized global ERA5 daily anomalies since 1940; "
                                     "no annual, long-term, local or forecast claim."},
        raw_signal_dump={"source": ARCHIVE, "source_product": PRODUCT, "finding": dict(finding)},
    )


def is_family(bundle: StoryBundle | dict) -> bool:
    if isinstance(bundle, dict):
        raw, metric, event = bundle.get("raw_signal_dump"), bundle.get("headline_metric"), bundle.get("event_id")
        kind = bundle.get("signal_kind") or bundle.get("type")
    else:
        raw = getattr(bundle, "raw_signal_dump", None)
        metric = getattr(bundle, "headline_metric", None)
        event = getattr(bundle, "event_id", None)
        kind = getattr(bundle, "signal_kind", None)
    return (kind == KIND
            or isinstance(event, str) and event.startswith(_EVENT_PREFIX)
            or isinstance(raw, dict) and (raw.get("source") == ARCHIVE or raw.get("source_product") == PRODUCT)
            or isinstance(metric, dict) and metric.get("label") == _METRIC)


def validate_bundle(bundle: StoryBundle | dict, *, now: datetime) -> Finding:
    try:
        row = bundle if isinstance(bundle, dict) else bundle.to_dict()
        retained = row["raw_signal_dump"]["finding"]
        if (not isinstance(retained, dict) or set(retained) - Finding.__optional_keys__ != Finding.__required_keys__
                or not all(isinstance(value, str) for value in retained.values())):
            raise ValueError("invalid retained archive fields")
        finding = cast(Finding, retained)
        issued, captured = _time(finding["issued_at"]), _time(finding["retrieved_at"])
        current = (_date(finding["first_day"]), _date(finding["last_day"]))
        previous = (_date(finding["previous_first_day"]), _date(finding["previous_last_day"]))
        final = _date(finding.get("finalized_through", finding["last_day"]))
        if "finalized_through" in finding and not current[1] < final <= current[1] + 2 * DAY:
            raise ValueError
        if (not ARCHIVE_START <= previous[0] <= previous[1] < current[0] <= current[1]
                or current[0] - previous[1] <= DAY
                or _length(current) <= _length(previous)
                or issued.second or issued.microsecond
                or not 1 <= (issued.date() - final).days <= 4
                or not issued <= captured <= now < issued + WINDOW
                or not re.fullmatch(r"[0-9a-f]{64}", finding["response_sha256"])
                or row != build_bundle(finding).to_dict()):
            raise ValueError("invalid retained archive finding")
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        raise ReportHeld("c3s_daily_retained_finding_invalid") from None
    return finding


def bundle_failures(bundle: StoryBundle) -> list[str]:
    if not is_family(bundle):
        return []
    try:
        validate_bundle(bundle, now=datetime.now(UTC))
    except ReportHeld as exc:
        return [str(exc)]
    return []


def copy_options(finding: Finding) -> tuple[str, str]:
    from src.data.c3s_monthly import MONTHS

    first, last = _date(finding["first_day"]), _date(finding["last_day"])
    prior = _length((_date(finding["previous_first_day"]), _date(finding["previous_last_day"])))
    days = _length((first, last))
    start = f"{MONTHS[first.month][:3]} {first.day}"
    end = f"{MONTHS[last.month][:3]} {last.day}"
    if (first.year, first.month) == (last.year, last.month):
        dates = f"{start}–{last.day}"
    elif first.year == last.year:
        dates = f"{start} to {end}"
    else:
        dates = f"{start}, {first.year}, to {end}, {last.year}"
    prior_length = "1 day" if prior == 1 else f"{prior} days"
    return (
        f"Earth spent {days} straight days more than 2°C above the 1850–1900 average, "
        f"{dates}, in Copernicus’s ERA5 estimates. Its previous longest streak was {prior_length}.",
        f"Global temperatures ran more than 2°C above the 1850–1900 average for {days} days straight "
        f"({dates}) in Copernicus’s ERA5 estimates. The prior record was {prior_length}.",
    )


def copy_hold(text: str, bundle: StoryBundle | dict, *, now: datetime) -> str | None:
    finding = validate_bundle(bundle, now=now)
    allowed = {f"{copy}\n{LINK}".replace("’", "'") for copy in copy_options(finding)}
    if not isinstance(text, str) or text.replace("’", "'") not in allowed:
        return "c3s_daily_copy_scope"
    return None


def current_bundle_hold(bundle: StoryBundle | dict, *, clock: Callable[[], datetime], live: bool) -> str | None:
    from src.editorial.observed_scope import enabled
    if os.environ.get("THEHEAT_PRODUCTION_PAUSED") == "1":
        return "c3s_generation_paused"
    if not enabled():
        return "c3s_observed_mode_disabled"
    try:
        original = validate_bundle(bundle, now=clock())
        if live:
            current = fetch_report()
            # Any edition change supersedes the saved evidence.
            if current is None or {**current, "retrieved_at": original["retrieved_at"]} != original:
                return "c3s_daily_archive_changed"
            validate_bundle(bundle, now=clock())
    except ReportHeld as exc:
        return str(exc)
    return None


def operation_hold(event_id: str, state: Mapping) -> str | None:
    """Hold retained events and uncertain deliveries."""
    from src.editorial.revisions import has_pending_delivery_evidence

    drafts = state.get("drafts", [])
    if (not isinstance(drafts, list)
            or any(not isinstance(row, dict) or row.get("event_id") == event_id for row in drafts)
            or has_pending_delivery_evidence({"event_id": event_id}, state)):
        return "c3s_daily_event_retained_or_unresolved"
    return None


def current_draft_hold(
    draft: dict, *, clock: Callable[[], datetime], live: bool, for_save: bool = False,
) -> str | None:
    context = draft.get("review_context")
    two_bot = context.get("two_bot") if isinstance(context, dict) else None
    bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
    if not is_family(draft) and not (isinstance(bundle, dict) and is_family(bundle)):
        return None
    if not isinstance(bundle, dict) or draft.get("type") != KIND or draft.get("event_id") != bundle.get("event_id"):
        return "c3s_daily_draft_identity_changed"
    approval = draft.get("approval_binding")
    if isinstance(approval, dict) and approval.get("mode") == "auto":
        return "c3s_daily_manual_review_required"
    from src.editorial.observed_scope import explicit_report_matches

    if for_save and not explicit_report_matches(NOMINATION):
        return "c3s_daily_explicit_report_run_required"
    try:
        hold = copy_hold(draft.get("text", ""), bundle, now=clock()) or current_bundle_hold(bundle, clock=clock, live=live)
    except ReportHeld as exc:
        return str(exc)
    if not hold and for_save and not explicit_report_matches(NOMINATION):
        return "c3s_daily_explicit_report_run_required"
    return hold
