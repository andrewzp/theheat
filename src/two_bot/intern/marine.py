"""Marine two-bot intern builders."""



from __future__ import annotations



from dataclasses import asdict

from datetime import date
from typing import Any

from src.data.coral_dhw import CoralBleachingEvent
from src.data.coral_evidence import (
    DHW_POINT_SOURCE, DHW_POINT_SCOPE, DHW_ONLY_LIMIT, REGIONAL_SCOPE, regional_baa_scale, regional_claim_limit,
)

from src.data.ice_mass import IceMassRecord

from src.data.ocean import ExtremeWaveEvent

# The CRW builder lives in marine_crw (same functions re-exported) so the sealed
# preview runtime can rebuild CRW bundles without every marine source.
from src.two_bot.intern.marine_crw import (  # noqa: F401
    _regional_sst_anomaly_bundle, build_regional_sst_anomaly_bundle, legacy_regional_sst_anomaly_snapshot,
)

from src.data.ocean_sst import MarineHeatwaveStreakEvent
from src.data.reef_context import reef_context_facts

from src.data.sea_ice import NSIDC_DAILY_START, SeaIceRecord, nsidc_record_capture

from src.two_bot.types import StoryBundle

from ._shared import _climate_context_facts



def build_coral_bleaching_bundle(event: CoralBleachingEvent) -> StoryBundle:
    """A Coral Reef Watch region crossed a DHW bleaching threshold."""
    current_facts: list[dict[str, Any]] = [
        {"label": "region_id", "value": event.region_id},
        {"label": "region_full_name", "value": event.region_full_name},
        {"label": "dhw_value", "value": event.dhw_value, "unit": "°C-weeks"},
        {"label": "dhw_tier", "value": event.dhw_tier, "unit": "°C-weeks"},
        {"label": "bleaching_level", "value": event.bleaching_level},
        {"label": "stress_level", "value": event.stress_level},
        {"label": "source_name", "value": event.source_name},
        {"label": "lat", "value": event.lat},
        {"label": "lon", "value": event.lon},
        *_climate_context_facts(event.lat, event.lon, category="coral"),
        *reef_context_facts(event.region_id),
    ]
    if event.source_leg == "crw_erddap":
        current_facts.extend([
            {"label": "data_source", "value": DHW_POINT_SOURCE},
            {"label": "evidence_grade", "value": "satellite_analysis"},
            {"label": "sample_scope", "value": DHW_POINT_SCOPE},
            {"label": "bleaching_alert_status", "value": "unavailable"},
            {"label": "claim_limit", "value": DHW_ONLY_LIMIT},
        ])

    elif event.source_leg is None:
        current_facts.extend([
            {"label": "data_source", "value": "NOAA Coral Reef Watch regional virtual station"},
            {"label": "evidence_grade", "value": "satellite_analysis"},
            {"label": "sample_scope", "value": REGIONAL_SCOPE},
            {"label": "baa_7day_max", "value": event.baa_7day_max},
            {"label": "baa_scale", "value": regional_baa_scale(event.provenance)},
            {"label": "baa_window_days", "value": 7},
            {"label": "dhw_window_weeks", "value": 12},
            {"label": "source_date", "value": event.date},
            {"label": "claim_limit", "value": regional_claim_limit(event.provenance)},
        ])

    raw = asdict(event)
    if event.baa_7day_max is None:
        raw.pop("baa_7day_max")
    if event.provenance is None:
        # Preserve absent legacy fields; absence never qualifies a source.
        raw.pop("provenance")
    return StoryBundle(
        signal_kind="coral_bleaching",
        where=event.region_full_name,
        when=event.date,
        event_id=event.event_id,
        headline_metric={
            "label": "DHW",
            "value": event.dhw_value,
            "unit": "°C-weeks",
        },
        current_facts=current_facts,
        historical_context={
            "scope": "coral_reef_watch_regional_dhw_threshold",
            "thresholds_c_weeks": [4, 8, 12],
        },
        raw_signal_dump=raw,
    )

def build_sea_ice_bundle(record: SeaIceRecord) -> StoryBundle:
    """A polar sea-ice extent reading set a new record."""
    current_facts: list[dict[str, Any]] = [
        {"label": "hemisphere", "value": record.hemisphere},
        {"label": "extent_million_km2", "value": record.extent_million_km2},
        {"label": "record_type", "value": record.record_type},
        {"label": "date", "value": record.date},
    ]
    if record.source_leg == "osi_saf":
        current_facts.extend([
            {"label": "data_source", "value": "OSI SAF sea-ice concentration grid"},
            {"label": "evidence_grade", "value": "observed_alt_host"},
        ])

    raw = asdict(record)
    raw.pop("capture")
    raw.pop("prior_same_date_samples")
    capture = nsidc_record_capture(record)
    if capture is not None:
        product = capture.source_product
        raw["provenance"] = {
            "source_url": capture.source_url,
            "source_product": product,
            "parsed_csv_sha256": capture.parsed_csv_sha256,
            "source_record_id": f"{product}:{capture.current_date}",
            "comparison_record_id": f"{product}:{capture.previous_date}",
            "prior_same_date_samples": capture.prior_same_date_samples,
            "verified_comparison_start": NSIDC_DAILY_START.isoformat(),
        }

    return StoryBundle(
        signal_kind="sea_ice_record",
        where=f"{record.hemisphere} hemisphere",
        when=record.date,
        event_id=record.event_id,
        headline_metric={
            "label": "extent_million_km2",
            "value": record.extent_million_km2,
            "unit": "million_km2",
        },
        current_facts=current_facts,
        historical_context={
            "previous_extent": record.previous_extent,
            "previous_year": record.previous_year,
            "scope": (
                f"lowest satellite-derived extent for that calendar date in the complete daily series since {NSIDC_DAILY_START.year}"
                if capture is not None else f"satellite_archive_{record.record_type}"
            ),
        },
        raw_signal_dump=raw,
    )

def build_ice_mass_bundle(
    record: IceMassRecord,
    *,
    years_of_record: int | None = None,
    archive_start_year: int | None = None,
) -> StoryBundle:
    """GRACE ice mass loss / cumulative milestone for a polar region."""

    return StoryBundle(
        signal_kind="ice_mass_record",
        where=record.region,
        when=date.today().isoformat(),
        event_id=record.event_id,
        headline_metric={
            "label": "monthly_delta_gt" if record.monthly_delta_gt is not None else "current_mass_gt",
            "value": record.monthly_delta_gt if record.monthly_delta_gt is not None else record.current_mass_gt,
            "unit": "Gt",
        },
        current_facts=[
            {"label": "region", "value": record.region},
            {"label": "kind", "value": record.kind},
            {"label": "month", "value": record.month},
            {"label": "monthly_delta_gt", "value": record.monthly_delta_gt},
            {"label": "current_mass_gt", "value": record.current_mass_gt},
            {"label": "years_of_record", "value": years_of_record},
        ],
        historical_context={
            "previous_worst_gt": record.previous_worst_gt,
            "previous_worst_month": record.previous_worst_month,
            "threshold_gt": record.threshold_gt,
            "years_of_record": years_of_record,
            "archive_start_year": archive_start_year,
            "scope": "grace_satellite_archive",
        },
        raw_signal_dump=asdict(record),
    )

def build_marine_heatwave_bundle(mhw: MarineHeatwaveStreakEvent) -> StoryBundle:
    """A streak milestone in the global ocean SST anomaly record."""

    return StoryBundle(
        signal_kind="marine_heatwave",
        where="Global ocean (60°S–60°N)",
        when=mhw.date,
        event_id=mhw.event_id,
        headline_metric={
            "label": "streak_days",
            "value": mhw.days,
            "unit": "days",
        },
        current_facts=[
            {"label": "kind", "value": mhw.kind},
            {"label": "streak_days", "value": mhw.days},
            {"label": "today_c", "value": mhw.today_c},
            {"label": "peak_anomaly_c", "value": mhw.peak_anomaly_c},
        ],
        historical_context={
            "archive_max_c": mhw.archive_max_c,
            "archive_max_year": mhw.archive_max_year,
            "archive_years": mhw.years_of_data,
            "scope": "noaa_oisst_global_archive",
        },
        raw_signal_dump=asdict(mhw),
    )

def build_extreme_wave_bundle(wave: ExtremeWaveEvent) -> StoryBundle:
    """Open-Meteo marine forecast shows extreme wave heights."""

    where = f"{wave.location} ({wave.ocean})" if wave.ocean else wave.location
    return StoryBundle(
        signal_kind="extreme_wave",
        where=where,
        when=wave.date,
        event_id=wave.event_id,
        headline_metric={
            "label": "wave_height_m",
            "value": wave.wave_height_m,
            "unit": "m",
        },
        current_facts=[
            {"label": "location", "value": wave.location},
            {"label": "ocean", "value": wave.ocean},
            {"label": "wave_height_m", "value": wave.wave_height_m},
            {"label": "evidence_type", "value": "forecast"},
            {"label": "provider_time", "value": wave.evidence},
            {"label": "claim_limit", "value": "A marine model forecast for the stated provider-local day, not an observed wave measurement"},
        ],
        historical_context={},
        raw_signal_dump=asdict(wave),
    )
