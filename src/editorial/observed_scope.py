"""Apply the observed-only scope using structured source metadata."""
from __future__ import annotations

import os
from typing import Any

FLAG = "THEHEAT_OBSERVED_WEATHER_ONLY"
WIS2_KIND = "wis2_observed_coastal_wind"
WIS2_SCHEMA = "meteofrance-wis2-coastal-hour-v1"
WIS2_PRODUCT = "meteofrance.wis2_core_hourly_synop"
WIS2_PREFIX = "wis2_fr_coastal_wind_"
GWIS_FLAG = "THEHEAT_GWIS_WILDFIRE_AREA_ENABLED"
GWIS_KIND = "gwis_observed_wildfire_area"
GWIS_SCHEMA = "gdacs-gwis-affected-area-v1"
GWIS_PRODUCT = "gdacs.gwis_wildfire_affected_area"
GWIS_PREFIX = "gwis_wildfire_"
ASUNCION_FLAG = "THEHEAT_ASUNCION_OBSERVED_STAGE_ENABLED"
ASUNCION_KIND = "asuncion_observed_river"
ASUNCION_SCHEMA = "mades-asuncion-daily-stage-v1"
ASUNCION_PRODUCT = "mades.asuncion_daily_stage"
ASUNCION_PREFIX = "asuncion_stage_2000086218_"
INA_FLAG = "THEHEAT_INA_RIVER_ENABLED"
INA_KIND = "ina_observed_river"
INA_SCHEMA = "ina-pna-observed-river-v1"
INA_EVENT_PREFIX = "ina_river_55_"
NWPS_STAGE_KIND = "observed_river_stage"
NWPS_STAGE_EVIDENCE_KEY = "nwps_observed_stage"
NWPS_STAGE_CAPTURE_SHA = "nwps_observed_stage_capture_sha256"
ASTOR_AUTO_FLAG = "THEHEAT_NWPS_ASTOR_AUTOMATIC"
ASTOR_AUTO_DELAY_MINUTES = 1
ASTOR_EVENT_PREFIX = "astor_major_stage_"
INA_URL = "https://alerta.ina.gob.ar/a5/obs/puntual/series/55"
ECCC_FLAG = "THEHEAT_ECCC_AREA_RECORDS_ENABLED"
ECCC_KIND = "eccc_area_heat_records"
ECCC_PRODUCT = "eccc.nb_daily_area_maximum"
ECCC_SCHEMA = "eccc-daily-area-records-v1"
ECCC_PREFIX = "eccc_nb_area_high_"
ECCC_PRESSURE_KIND = "eccc_observed_pressure_record"
ECCC_PRESSURE_PRODUCT = "eccc.nl_monthly_land_pressure"
ECCC_PRESSURE_SCHEMA = "eccc-monthly-land-pressure-v1"
ECCC_PRESSURE_PREFIX = "eccc_nl_land_pressure_"
JTWC_POSITION_KIND = "cyclone_south_pacific_rarity"
JTWC_POSITION_PREFIX = "jtwc_south_pacific_east_"
JTWC_POSITION_SCHEMA = "jtwc-south-pacific-observed-position-v1"
JTWC_POSITION_PRODUCT = "jtwc.south_pacific_warning_position"
MATO_FLOOD_FLAG = "THEHEAT_MATO_GROSSO_FLOOD_ENABLED"
MATO_FLOOD_KIND = "mato_grosso_observed_flood"
MATO_FLOOD_PRODUCT = "gov_ms.statewide_flood_assessment"
MATO_FLOOD_SCHEMA = "mato-grosso-observed-flood-v1"
MATO_FLOOD_PREFIX = "mato_grosso_flood_"
CGE_FLAG = "THEHEAT_CGE_SAO_PAULO_ENABLED"
CGE_KIND = "cge_observed_city_flood"
CGE_PRODUCT = "cge.sao_paulo_municipal_bulletin"
CGE_SCHEMA = "cge-observed-city-flood-v1"
CGE_PREFIX = "cge_sao_paulo_flood_"
NWS_RAIN_FLAG = "THEHEAT_NWS_RAIN_STATEMENT_ENABLED"
NWS_RAIN_KIND = "nws_observed_rain_statement"
NWS_RAIN_PRODUCT = "nws.tbw_storm_gauge_totals"
NWS_RAIN_SCHEMA = "nws-tbw-reported-storm-gauges-v1"
NWS_RAIN_PREFIX = "tbw_storm_rain_"
JMA_SNOW_FLAG = "THEHEAT_JMA_SNOW_RECORD_ENABLED"
JMA_SNOW_KIND = "jma_observed_snow_record"
JMA_SNOW_PRODUCT = "jma.amedas_24h_snowfall"
JMA_SNOW_SCHEMA = "jma-same-station-snow-record-v1"
JMA_SNOW_72H_PRODUCT = "jma.amedas_72h_snowfall"
JMA_SNOW_72H_SCHEMA = "jma-same-station-72h-snow-record-v1"
JMA_SNOW_PREFIX = "jma_snow_record_"
ARPAE_RENO_FLAG = "THEHEAT_ARPAE_RENO_FLOOD_ENABLED"
ARPAE_RENO_KIND = "arpae_observed_reno_flood"
ARPAE_RENO_PRODUCT = "arpae.reno_gandazzolo_instantaneous_height"
ARPAE_RENO_SCHEMA = "arpae-reno-observed-threshold-phase-v1"
ARPAE_RENO_PREFIX = "arpae_reno_flood_"
SPC_TORNADO_FLAG = "THEHEAT_SPC_OBSERVED_TORNADO_ENABLED"
SPC_TORNADO_KIND = "spc_observed_tornado_damage"
SPC_TORNADO_PRODUCT = "spc.preliminary_tornado_reports_nws_cap"
SPC_TORNADO_SCHEMA = "spc-observed-tornado-damage-v1"
SPC_TORNADO_PREFIX = "spc_observed_tornado_"
NWS_SNOW_FLAG = "THEHEAT_NWS_SNOW_RECORD_ENABLED"
NWS_SNOW_KIND = "nws_observed_snow_record"
NWS_SNOW_PRODUCT = "nws.seattle_cli_snowfall"
NWS_SNOW_SCHEMA = "nws-seattle-completed-snow-record-v1"
NWS_SNOW_PREFIX = "seattle_cli_snow_record_"
HOLD = "editorial_forecast_excluded"
MESSAGE = "TheHeat reports observed events and factual context; forecast stories are outside the current editorial scope."
FORECAST_KINDS = frozenset({
    "hot10", "air_quality_hazard", "dust_event", "severe_weather",
    "official_warning", "nhc_advisory", "cyclone_land_threat", "wet_bulb_extreme", "extreme_wave",
})
FORECAST_PRODUCTS = frozenset({
    "openmeteo-best-match-forecast-daily-v1", "open-meteo-cams-air-quality-auto",
    "Open-Meteo multi-model forecast precipitation", "openmeteo-marine-forecast",
})
FORECAST_TYPES = frozenset({"forecast", "model_forecast"})


def enabled() -> bool:
    return os.environ.get(FLAG) == "1"


def astor_automatic_enabled() -> bool:
    return (enabled() and os.environ.get(ASTOR_AUTO_FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def _field(value: Any, key: str) -> Any:
    return value.get(key) if isinstance(value, dict) else getattr(value, key, None)


def is_nwps_observed_stage(value: Any) -> bool:
    raw = _field(value, "raw_signal_dump")
    return (_field(value, "signal_kind") == NWPS_STAGE_KIND
            or str(_field(value, "event_id")).startswith(ASTOR_EVENT_PREFIX)
            or isinstance(raw, dict) and (NWPS_STAGE_EVIDENCE_KEY in raw or NWPS_STAGE_CAPTURE_SHA in raw))


def is_ina_river(value: Any) -> bool:
    raw = _field(value, "raw_signal_dump")
    return (_field(value, "signal_kind") == INA_KIND
            or str(_field(value, "event_id")).startswith(INA_EVENT_PREFIX)
            or isinstance(raw, dict) and (raw.get("report_schema") == INA_SCHEMA or raw.get("source_url") == INA_URL))


def _bulletin_family(value: Any, kind: str, prefix: str, schema: str, product: str) -> bool:
    raw = _field(value, "raw_signal_dump")
    return (_field(value, "signal_kind") == kind or str(_field(value, "event_id")).startswith(prefix)
            or isinstance(raw, dict) and (raw.get("report_schema") == schema or raw.get("source_product") == product))


def is_wis2_french(value: Any) -> bool:
    return _bulletin_family(value, WIS2_KIND, WIS2_PREFIX, WIS2_SCHEMA, WIS2_PRODUCT)


def is_gwis_wildfire(value: Any) -> bool:
    return _bulletin_family(value, GWIS_KIND, GWIS_PREFIX, GWIS_SCHEMA, GWIS_PRODUCT)


def is_asuncion_river(value: Any) -> bool:
    return _bulletin_family(value, ASUNCION_KIND, ASUNCION_PREFIX, ASUNCION_SCHEMA, ASUNCION_PRODUCT)


def is_eccc_area_record(value: Any) -> bool:
    return _bulletin_family(value, ECCC_KIND, ECCC_PREFIX, ECCC_SCHEMA, ECCC_PRODUCT)


def is_eccc_pressure_record(value: Any) -> bool:
    return _bulletin_family(value, ECCC_PRESSURE_KIND, ECCC_PRESSURE_PREFIX, ECCC_PRESSURE_SCHEMA, ECCC_PRESSURE_PRODUCT)


def is_jtwc_position(value: Any) -> bool:
    return _bulletin_family(value, JTWC_POSITION_KIND, JTWC_POSITION_PREFIX, JTWC_POSITION_SCHEMA, JTWC_POSITION_PRODUCT)


def is_mato_grosso_flood(value: Any) -> bool:
    return _bulletin_family(value, MATO_FLOOD_KIND, MATO_FLOOD_PREFIX, MATO_FLOOD_SCHEMA, MATO_FLOOD_PRODUCT)


def is_cge_flood(value: Any) -> bool:
    return _bulletin_family(value, CGE_KIND, CGE_PREFIX, CGE_SCHEMA, CGE_PRODUCT)


def is_nws_rain(value: Any) -> bool:
    return _bulletin_family(value, NWS_RAIN_KIND, NWS_RAIN_PREFIX, NWS_RAIN_SCHEMA, NWS_RAIN_PRODUCT)


def is_arpae_reno(value: Any) -> bool:
    return _bulletin_family(value, ARPAE_RENO_KIND, ARPAE_RENO_PREFIX, ARPAE_RENO_SCHEMA, ARPAE_RENO_PRODUCT)


def is_spc_tornado(value: Any) -> bool:
    return _bulletin_family(value, SPC_TORNADO_KIND, SPC_TORNADO_PREFIX, SPC_TORNADO_SCHEMA, SPC_TORNADO_PRODUCT)


def is_jma_snow(value: Any) -> bool:
    return (_bulletin_family(value, JMA_SNOW_KIND, JMA_SNOW_PREFIX, JMA_SNOW_SCHEMA, JMA_SNOW_PRODUCT)
            or _bulletin_family(value, JMA_SNOW_KIND, JMA_SNOW_PREFIX, JMA_SNOW_72H_SCHEMA, JMA_SNOW_72H_PRODUCT))


def is_nws_snow(value: Any) -> bool:
    return _bulletin_family(value, NWS_SNOW_KIND, NWS_SNOW_PREFIX, NWS_SNOW_SCHEMA, NWS_SNOW_PRODUCT)


def _forecast(value: Any) -> bool:
    if not isinstance(value, dict):
        return False
    kind, product = value.get("evidence_type"), value.get("source_product")
    return (isinstance(kind, str) and kind in FORECAST_TYPES
            or isinstance(product, str) and product in FORECAST_PRODUCTS)


def _primary_forecast(value: Any) -> bool:
    kind = _field(value, "signal_kind") or _field(value, "type")
    if isinstance(kind, str) and kind in FORECAST_KINDS:
        return True
    raw = _field(value, "raw_signal_dump")
    if not isinstance(raw, dict):
        raw = {}
    # These exact fallback legs request forecast data; real gauges and GPM stay eligible.
    if raw.get("source_leg") == "open_meteo_flood" or (
        kind == "precipitation_extreme" and raw.get("source_leg") == "open_meteo"
    ):
        return True
    # A canonical product cannot be relabelled by a conflicting outer tag.
    if any(_forecast(row) for row in (raw, raw.get("evidence"), raw.get("forecast_window"),
                                      raw.get("source_evidence"), raw.get("rainfall_window"), _field(value, "air_quality_evidence"))):
        return True
    facts = _field(value, "current_facts")
    if isinstance(facts, list) and any(
        isinstance(row, dict) and (
            row.get("label") == "evidence_type" and isinstance(row.get("value"), str) and row["value"] in FORECAST_TYPES
            or row.get("label") == "source_product" and isinstance(row.get("value"), str) and row["value"] in FORECAST_PRODUCTS
        ) for row in facts
    ):
        return True
    metric = _field(value, "headline_metric")
    return isinstance(metric, dict) and (metric.get("is_forecast") is True
        or metric.get("label") == "modeled_discharge_m3s"
        or isinstance(metric.get("label"), str) and metric["label"].startswith("forecast_"))


def story_hold(value: Any, *, observed_only: bool | None = None) -> str | None:
    """Hold a forecast bundle or retained draft; absence of a hold grants nothing."""
    if not (enabled() if observed_only is None else observed_only):
        return None
    if _primary_forecast(value):
        return HOLD
    if isinstance(value, dict):
        context = value.get("review_context")
        two_bot = context.get("two_bot") if isinstance(context, dict) else None
        bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
        if isinstance(bundle, dict) and _primary_forecast(bundle):
            return HOLD
        if isinstance(bundle, dict):
            value = bundle
    related = _field(value, "related_signals")
    if isinstance(related, list) and any(_primary_forecast(row) for row in related):
        return HOLD
    return None
