"""Pure evidence and copy contract shared by the NOAA writer and chart."""
from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

from src.commands.schema import utc_datetime
from src.two_bot.types import StoryBundle

SOURCE = "https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices"
PUBLISHER = "NOAA Climate Prediction Center"
REGION = "Niño 1+2 (0–10°S, 90–80°W)"
SERIES_START = date(1982, 1, 1)
LINEAGE_PREFIX = "noaa-cpc-nino12-monthly-oisst:"
KIND = "nino12_monthly_sst_record"
PRODUCT = "noaa_cpc_oisst_v2_1_monthly_nino12"
METRIC = "monthly_sst_departure_from_normal"
PLACE = "Eastern Pacific off Peru and Ecuador"
BASELINE = "1991–2020"
COPY_HOLD = "nino12_monthly_record_copy_scope"
_SHA = re.compile(r"[a-f0-9]{64}")


def fahrenheit_departure(anomaly: Decimal) -> Decimal:
    return (anomaly * Decimal(9) / 5).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def record_summary(day: date, anomaly: Decimal, *, historical: bool = False) -> str:
    scope = "then the largest" if historical else "the largest"
    return (f"The sea off Peru and Ecuador ran {anomaly:.2f}°C ({fahrenheit_departure(anomaly)}°F) above normal in {day:%B %Y}, "
            f"{scope} monthly departure in NOAA’s series since {SERIES_START.year}.")


def is_nino12(bundle: StoryBundle) -> bool:
    raw = bundle.raw_signal_dump
    evidence = raw.get("evidence") if isinstance(raw, dict) else None
    return (bundle.signal_kind == KIND or str(bundle.event_id).startswith(LINEAGE_PREFIX)
            or isinstance(evidence, dict) and evidence.get("source_product") == PRODUCT)


def expected_copy(bundle: StoryBundle) -> str | None:
    """The bounded sentence keeps qualifier, region and comparison in place."""
    try:
        day = date.fromisoformat(bundle.when)
        metric = bundle.headline_metric
        evidence = bundle.raw_signal_dump["evidence"]
        history = bundle.historical_context
        previous_month = date.fromisoformat(f"{history['previous_month']}-01")
        current = Decimal(str(metric["value"]))
        previous = Decimal(str(history["previous_departure_c"]))
        if not current.is_finite() or not 0 < current <= 15 or current != current.quantize(Decimal("0.01")):
            return None
        if (not previous.is_finite() or not -15 <= previous < current or previous != previous.quantize(Decimal("0.01"))
                or not SERIES_START <= previous_month < day.replace(day=1)
                or history["series_first_month"] != SERIES_START.isoformat()[:7]
                or history["monthly_entries"] != (day.year - SERIES_START.year) * 12 + day.month):
            return None
        if (bundle.signal_kind != KIND or bundle.event_id != f"{LINEAGE_PREFIX}{day:%Y-%m}"
                or bundle.where != PLACE or metric["label"] != METRIC or metric["unit"] != "°C above normal"
                or bundle.raw_signal_dump["source"] != SOURCE or evidence["source_product"] != PRODUCT
                or evidence["climatology_period"] != BASELINE or day != _month_end(day)
                or _last_complete_month(utc_datetime(evidence["captured_at"]).date()) != day.replace(day=1)
                or not _SHA.fullmatch(evidence["table_sha256"])
                or (evidence["report_sha256"] is not None and not _SHA.fullmatch(evidence["report_sha256"]))
                or bundle.current_facts != _current_facts(day)
                or bundle.human_impact or bundle.related_signals):
            return None
    except (InvalidOperation, OverflowError, TypeError, ValueError, AttributeError, KeyError):
        return None
    return record_summary(day, current)


def _month_end(day: date) -> date:
    return day.replace(day=monthrange(day.year, day.month)[1])


def _last_complete_month(day: date) -> date:
    return (day.replace(day=1) - timedelta(days=1)).replace(day=1)


def _current_facts(day: date) -> list[dict[str, str]]:
    return [{"label": key, "value": value} for key, value in {
        "region": REGION, "calendar_month": day.isoformat()[:7], "baseline": BASELINE,
        "evidence_type": "observed_analysis", "source": PUBLISHER,
    }.items()]
