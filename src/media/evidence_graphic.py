"""Local scientific graphic contract; no renderer, network or publishing imports.

Validation establishes an exact evidence binding and structural claim limits.
It is not source verification or posting approval. Production adapters must
supply the expected hash from the reviewed evidence, never from edited media.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timezone
import math
import json
import re
from urllib.parse import urlparse

from src.editorial.revisions import fingerprint

TEMPLATE_VERSION = "p31-preview-3-mobile"
NWS_RAINFALL_TEMPLATES = frozenset({"nws_rainfall_gauges", "nws_rainfall_region"})
SEASONAL_RANK_TEMPLATE = "fews_chirps_seasonal_rank"
HKO_COMPARISON_TEMPLATE = "hko_daily_comparison"
HKO_TEMPLATES = {"hko_autumn_record", HKO_COMPARISON_TEMPLATE}
TEMPLATES = frozenset({"temperature_comparator", "temperature_trajectory", "crw_regional_anomaly", "pm25_forecast_day", "modis_thermal_detections", "modis_thermal_detection_map", "viirs_thermal_detection_map", "nwps_river_forecast", SEASONAL_RANK_TEMPLATE}) | HKO_TEMPLATES | NWS_RAINFALL_TEMPLATES
MAP_TEMPLATES = frozenset({"modis_thermal_detection_map", "viirs_thermal_detection_map"})
VARIABLE_LABELS = {"daily_maximum_temperature": "Daily maximum temperature",
                   "daily_minimum_temperature": "Daily minimum temperature"}
WIDTH, HEIGHT = 1200, 1500


def hko_chart(template):
    if template == "hko_autumn_record":
        from src.media import hko_autumn_graphic
        return hko_autumn_graphic
    if template == HKO_COMPARISON_TEMPLATE:
        from src.media import hko_comparison_graphic
        return hko_comparison_graphic
    raise ValueError("Unknown Observatory chart")


def template_version(template):
    if template == SEASONAL_RANK_TEMPLATE:
        from src.media.fews_rank_map import TEMPLATE_VERSION as version
        return version
    if template in HKO_TEMPLATES:
        return hko_chart(template).TEMPLATE_VERSION
    if template == "nws_rainfall_region":
        from src.media.nws_rainfall_graphic import REGIONAL_TEMPLATE_VERSION
        return REGIONAL_TEMPLATE_VERSION
    if template == "nws_rainfall_gauges":
        from src.media.nws_rainfall_graphic import TEMPLATE_VERSION as version
        return version
    if template == "nwps_river_forecast":
        from src.media.nwps_graphic_adapter import TEMPLATE_VERSION as version
        return version
    if template == "viirs_thermal_detection_map":
        from src.media.viirs_map_graphic_adapter import TEMPLATE_VERSION as version
        return version
    if template == "modis_thermal_detection_map":
        from src.media.fire_map_graphic_adapter import TEMPLATE_VERSION as version
        return version
    if template == "modis_thermal_detections":
        from src.media.fire_graphic_adapter import TEMPLATE_VERSION as version
        return version
    if template == "pm25_forecast_day":
        from src.media.air_quality_graphic_adapter import TEMPLATE_VERSION as version
        return version
    if template == "crw_regional_anomaly":
        from src.media.crw_graphic_adapter import TEMPLATE_VERSION as version
        return version
    if template not in TEMPLATES:
        raise ValueError("Unknown graphic template")
    return TEMPLATE_VERSION


def adapter_filename(template):
    if template == SEASONAL_RANK_TEMPLATE:
        return "fews_rank_map.py"
    if template == "hko_autumn_record":
        return "hko_autumn_graphic.py"
    if template == HKO_COMPARISON_TEMPLATE:
        return "hko_comparison_graphic.py"
    if template in NWS_RAINFALL_TEMPLATES:
        return "nws_rainfall_graphic.py"
    if template == "nwps_river_forecast":
        return "nwps_graphic_adapter.py"
    if template == "viirs_thermal_detection_map":
        return "viirs_map_graphic_adapter.py"
    if template == "modis_thermal_detection_map":
        return "fire_map_graphic_adapter.py"
    if template == "modis_thermal_detections":
        return "fire_graphic_adapter.py"
    if template == "pm25_forecast_day":
        return "air_quality_graphic_adapter.py"
    return "crw_graphic_adapter.py" if template == "crw_regional_anomaly" else "temperature_graphic_adapter.py"


def _text(value, name, limit=160):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(c) < 32 for c in value):
        raise ValueError(f"Invalid {name}")
    return value


def _time(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("Valid times require a timezone-qualified ISO timestamp") from exc


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Temperatures must be finite numbers, never missing-value substitutes")
    return value


def date_only(evidence):
    return evidence.get("time_basis") == "source_calendar_date"


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Source calendar dates require YYYY-MM-DD, without an invented time")
    return date.fromisoformat(value)


def point_label(point, evidence):
    return point["valid_date"] if date_only(evidence) else point["valid_time"]


def _source(source, synthetic):
    if not isinstance(source, dict):
        raise ValueError("Every series requires source provenance")
    _text(source.get("product"), "source product", 70)
    url = _text(source.get("url"), "source URL", 250)
    parsed = urlparse(url)
    if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or parsed.password or any(c.isspace() for c in url):
        raise ValueError("Invalid source URL")
    if not synthetic and parsed.hostname.endswith(".invalid"):
        raise ValueError("Synthetic source URLs cannot represent real evidence")
    revision = source.get("revision_sha256")
    if not isinstance(revision, str) or len(revision) != 64 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("Source revision fingerprint required")


def _point(point, evidence):
    if not isinstance(point, dict):
        raise ValueError("Missing point evidence")
    _number(point.get("value"))
    if point.get("unit") != evidence["unit"]:
        raise ValueError("Mismatched units; conversions require a separate reviewed evidence revision")
    if point.get("evidence_type") not in {"observed", "forecast", "reanalysis"}:
        raise ValueError("Declare observed, forecast or reanalysis evidence explicitly")
    _source(point.get("source"), evidence["synthetic"])
    if date_only(evidence):
        if point.get("valid_time") is not None or point["evidence_type"] != "observed":
            raise ValueError("Date-only station values cannot acquire an instant or forecast status")
        if point["source"].get("station_id") != evidence["station_id"]:
            raise ValueError("Date-only points must identify the same source station")
        return _date(point.get("valid_date"))
    return _time(point.get("valid_time"))


def validate_graphic(template, evidence, *, expected_evidence_sha256):
    if template not in TEMPLATES:
        raise ValueError("Unknown graphic template")
    if not isinstance(evidence, dict) or type(evidence.get("schema_version")) is not int or evidence.get("schema_version") != 1:
        raise ValueError("Unsupported graphic evidence schema")
    try:
        encoded = json.dumps(evidence, allow_nan=False, ensure_ascii=False).encode("utf-8")
        if len(encoded) > 1_000_000:
            raise ValueError("Evidence packet exceeds local preview bound")
    except (ValueError, TypeError, UnicodeError) as exc:
        raise ValueError("Evidence must be bounded finite JSON") from exc
    if fingerprint(evidence) != expected_evidence_sha256:
        raise ValueError("Graphic evidence differs from the expected review binding")
    if type(evidence.get("synthetic")) is not bool:
        raise ValueError("Synthetic status must be explicit")
    if template == SEASONAL_RANK_TEMPLATE:
        from src.media.fews_rank_map import validate as validate_rank
        return validate_rank(evidence)
    if template in HKO_TEMPLATES:
        return hko_chart(template).validate(evidence)
    if template in NWS_RAINFALL_TEMPLATES:
        from src.media.nws_rainfall_graphic import validate
        return validate(evidence, regional=template == "nws_rainfall_region")
    if template == "nwps_river_forecast":
        from src.media.nwps_graphic_adapter import validate_nwps_adapter_binding
        return validate_nwps_adapter_binding(evidence)
    if template == "viirs_thermal_detection_map":
        from src.media.viirs_map_graphic_adapter import validate_viirs_map_binding
        validate_viirs_map_binding(evidence)
        return deepcopy(evidence)
    if template == "modis_thermal_detection_map":
        from src.media.fire_map_graphic_adapter import validate_map_adapter_binding
        validate_map_adapter_binding(evidence)
        return deepcopy(evidence)
    if template == "modis_thermal_detections":
        from src.media.fire_graphic_adapter import validate_fire_adapter_binding
        validate_fire_adapter_binding(evidence)
        return deepcopy(evidence)
    if template == "pm25_forecast_day":
        from src.media.air_quality_graphic_adapter import validate_pm25_adapter_binding
        validate_pm25_adapter_binding(evidence)
        return deepcopy(evidence)
    if template == "crw_regional_anomaly":
        from src.media.crw_graphic_adapter import validate_crw_adapter_binding
        validate_crw_adapter_binding(evidence)
        return deepcopy(evidence)
    if evidence.get("time_basis", "instant") not in {"instant", "source_calendar_date"}:
        raise ValueError("Unsupported graphic time basis")
    if date_only(evidence) and (
        evidence.get("spatial_scope") != "station"
        or not re.fullmatch(r"[A-Z0-9]{11}", str(evidence.get("station_id", "")))
        or evidence.get("reporting_interval_known") is not False
        or evidence.get("timezone") is not None
    ):
        raise ValueError("Date-only station scope must retain its unknown reporting interval/timezone")
    if date_only(evidence) and "input_binding" not in evidence:
        raise ValueError("Date-only station graphics require a qualified input bundle binding")
    for key, limit in (("event_id", 120), ("location", 45), ("scope", 105)):
        _text(evidence.get(key), key, limit)
    if evidence.get("variable") not in VARIABLE_LABELS:
        raise ValueError("Unsupported temperature variable; this prototype supports daily maximum/minimum only")
    if evidence.get("unit") not in {"°C", "°F"}:
        raise ValueError("Supported temperature units are °C or °F")
    points = evidence.get("points")
    if not isinstance(points, list) or not points or len(points) > 8:
        raise ValueError("Provide one to eight explicit temperature points")
    times = [_point(point, evidence) for point in points]
    as_of = _time(evidence.get("evidence_as_of"))
    comparison_as_of = as_of.date() if date_only(evidence) else as_of
    for point, valid in zip(points, times):
        if point["evidence_type"] != "forecast" and valid > comparison_as_of:
            raise ValueError("Observed/reanalysis values cannot occur after the evidence cutoff")
        if point["evidence_type"] == "forecast" and valid <= comparison_as_of:
            raise ValueError("This preview supports forecasts valid after the evidence cutoff")
    if any(left >= right for left, right in zip(times, times[1:])):
        raise ValueError("Trajectory times must be unique and strictly increasing")
    types = [point["evidence_type"] for point in points]
    if "reanalysis" in types and len(set(types)) > 1:
        raise ValueError("This prototype cannot combine reanalysis with another trajectory class")
    if "forecast" in types and any(kind != "forecast" for kind in types[types.index("forecast"):]):
        raise ValueError("An observed value cannot follow the forecast segment")
    if template == "temperature_comparator":
        if len(points) != 1:
            raise ValueError("Comparator template requires one candidate point")
        baseline = evidence.get("baseline")
        if not isinstance(baseline, dict) or baseline.get("complete") is not True:
            raise ValueError("Incomplete comparators cannot be plotted as an archive extreme")
        _text(baseline.get("scope"), "baseline scope", 100)
        if date_only(evidence):
            if baseline.get("coverage_kind") != "available_accepted_source_samples":
                raise ValueError("Station comparison must retain available accepted sample scope")
            count, cells = baseline.get("accepted_sample_count"), baseline.get("source_calendar_count")
            expected = baseline.get("source_calendar_expected_count")
            if type(count) is not int or type(cells) is not int or type(expected) is not int or not 0 < count <= cells == expected:
                raise ValueError("Station comparator needs accepted counts and complete source-calendar coverage")
            for key in ("source_missing_count", "source_qc_rejected_count"):
                if type(baseline.get(key)) is not int or not 0 <= baseline[key] <= cells:
                    raise ValueError("Station comparator exclusions must remain explicit")
            start, cutoff = _date(baseline.get("start")), _date(baseline.get("cutoff"))
            if (cutoff - start).days + 1 != expected:
                raise ValueError("Source-calendar count does not cover the declared interval")
        else:
            count, expected = baseline.get("sample_count"), baseline.get("expected_count")
            if type(count) is not int or type(expected) is not int or count <= 0 or count != expected:
                raise ValueError("Comparator coverage must be explicit and complete")
            start, cutoff = _time(baseline.get("start")), _time(baseline.get("cutoff"))
        if not start <= cutoff < times[0]:
            raise ValueError("Comparator cutoff must precede candidate valid time")
        comparator = baseline.get("point")
        if not isinstance(comparator, dict):
            raise ValueError("Missing comparator point evidence")
        observed = _point(comparator, evidence)
        if comparator["evidence_type"] == "forecast" or not start <= observed <= cutoff <= comparison_as_of:
            raise ValueError("Comparator must be an observed/reanalysis point inside its stated interval")
    elif len(points) < 2 or evidence.get("baseline") is not None:
        raise ValueError("Trajectory requires two to eight points and no implied record comparator")
    if "input_binding" in evidence:
        from src.media.temperature_graphic_adapter import validate_temperature_adapter_binding
        validate_temperature_adapter_binding(template, evidence)
    return deepcopy(evidence)


def chart_title(template, evidence):
    if template == SEASONAL_RANK_TEMPLATE:
        from src.media.fews_rank_map import TITLE
        return TITLE
    if template in HKO_TEMPLATES:
        return hko_chart(template).TITLE
    if template == "nws_rainfall_region":
        from src.media.nws_rainfall_graphic import REGIONAL_TITLE
        return REGIONAL_TITLE
    if template == "nws_rainfall_gauges":
        from src.media.nws_rainfall_graphic import TITLE
        return TITLE
    if template == "nwps_river_forecast":
        return "River flood forecast"
    if template in MAP_TEMPLATES:
        return "Satellite heat detections"
    if template == "modis_thermal_detections":
        return "Satellite heat detections"
    if template == "pm25_forecast_day":
        return "PM2.5 forecast"
    if template == "crw_regional_anomaly":
        return "Sea temperature anomaly"
    if template == "temperature_trajectory":
        return VARIABLE_LABELS[evidence["variable"]] + " trajectory"
    point = evidence["points"][0]
    return f"{point['value']:g}{point['unit']} {point['evidence_type']}"


def build_alt_text(template, evidence):
    if template == SEASONAL_RANK_TEMPLATE:
        from src.media.fews_rank_map import alt_text
        return alt_text(evidence)
    if template in HKO_TEMPLATES:
        return hko_chart(template).alt_text(evidence)
    if template in NWS_RAINFALL_TEMPLATES:
        from src.media.nws_rainfall_graphic import alt_text
        return alt_text(evidence)
    if template == "nwps_river_forecast":
        from src.media.nwps_graphic_adapter import nwps_alt_text
        return nwps_alt_text(evidence)
    if template == "viirs_thermal_detection_map":
        from src.media.viirs_map_graphic_adapter import viirs_alt_text
        return viirs_alt_text(evidence)
    if template == "modis_thermal_detection_map":
        from src.media.fire_map_graphic_adapter import map_alt_text
        return map_alt_text(evidence)
    if template == "modis_thermal_detections":
        from src.media.fire_graphic_adapter import fire_alt_text
        return fire_alt_text(evidence)
    if template == "pm25_forecast_day":
        from src.media.air_quality_graphic_adapter import pm25_alt_text
        return pm25_alt_text(evidence)
    if template == "crw_regional_anomaly":
        from src.media.crw_graphic_adapter import anomaly_alt_text
        return anomaly_alt_text(evidence)
    prefix = "SYNTHETIC DEMONSTRATION; no actual weather. " if evidence["synthetic"] else ""
    rows = [f"{point_label(p, evidence)}: {p['value']:g}{p['unit']} {p['evidence_type']} ({p['source']['product']})" for p in evidence["points"]]
    text = prefix + f"{chart_title(template, evidence)} for {evidence['location']}. Variable: {VARIABLE_LABELS[evidence['variable']]}. Scope: {evidence['scope']}. Evidence as of {evidence['evidence_as_of']}. " + "; ".join(rows) + "."
    if date_only(evidence):
        text += " Dates are station source-calendar labels; reporting interval and timezone are unknown, with no implied UTC observation time."
    if template == "temperature_comparator":
        baseline, candidate = evidence["baseline"], evidence["points"][0]
        prior = baseline["point"]
        coverage = (f"{baseline['accepted_sample_count']} accepted samples; {baseline['source_calendar_count']} source-calendar cells, including {baseline['source_missing_count']} missing and {baseline['source_qc_rejected_count']} QC-rejected cells across the full interval"
                    if date_only(evidence) else f"complete {baseline['sample_count']} samples")
        text += (f" Comparator: {prior['value']:g}{prior['unit']} {prior['evidence_type']} on {point_label(prior, evidence)} "
                 f"from {prior['source']['product']}. {baseline['scope']}; {coverage} "
                 f"from {baseline['start']} through {baseline['cutoff']}. Difference {candidate['value'] - prior['value']:+g}{prior['unit']}. "
                 "This dated comparison does not establish an official or unrestricted record.")
        if date_only(evidence):
            text += f" Latest accepted sample: {baseline['accepted_sample_cutoff']}; verified source-calendar cutoff: {baseline['cutoff']}."
    return text
