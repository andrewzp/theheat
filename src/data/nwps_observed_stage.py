"""Observed stage comparisons on NOAA's own local gauge reference."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import os
import re
from typing import TYPE_CHECKING

from src.data import river_gauges
from src.data.usgs_water_data import GaugeObservation, GaugeSnapshot, read_gauge_document
from src.editorial.revisions import fingerprint

if TYPE_CHECKING:
    from src.two_bot.types import StoryBundle

FLAG = "THEHEAT_NWPS_OBSERVED_STAGE_REVIEW"
KIND = "observed_river_stage"
EVIDENCE_KEY = "nwps_observed_stage"
CAPTURE_SHA = "nwps_observed_stage_capture_sha256"
PRODUCT = "noaa_nwps.gauge_observed_stage"
MAX_AGE = timedelta(hours=6)
_SHA = re.compile(r"[0-9a-f]{64}")
_SITE = re.compile(r"[0-9]{8,15}")
_LID = re.compile(r"[A-Z0-9]{5}")
_IDENTITY = re.compile(r"[A-Za-z0-9_-]{1,80}")
_POINT = re.compile(r"HGIR[A-Z0-9]")
_NUMBER = re.compile(r"-?[0-9]{1,3}(?:\.[0-9]{1,9})?")
_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)")
_LEVELS = ("minor", "moderate", "major")
_ASTOR_STATION = "02236125"
_ASTOR_LID = "ASTF1"


def observed_stage_stations() -> tuple[tuple[str, str, str], ...]:
    """Add Astor only to the explicit observed-stage comparison."""
    return (*river_gauges.MAJOR_STATIONS, (_ASTOR_STATION, "St. Johns River", "Astor, FL"))


class BelowModerateStage(ValueError):
    """A successfully matched gauge with no moderate or major stage."""

    def __init__(self, lid: str) -> None:
        super().__init__("nwps_observed_stage_below_moderate")
        self.lid = lid


def enabled() -> bool:
    from src.editorial.observed_scope import enabled as observed_only

    return (observed_only() and os.environ.get("THEHEAT_USGS_WATER_DATA_V1") == "1"
            and os.environ.get(FLAG) == "1")


def _matches(pattern: re.Pattern[str], value: object) -> bool:
    return type(value) is str and pattern.fullmatch(value) is not None


def _instant(value: object) -> datetime:
    if not isinstance(value, str) or not _matches(_TIME, value) or value.endswith("-00:00"):
        raise ValueError("nwps_time_invalid")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _stage(value: object) -> Decimal:
    if not _matches(_NUMBER, value):
        raise ValueError("nwps_stage_invalid")
    result = Decimal(str(value))
    if not -100 < result < 500:
        raise ValueError("nwps_stage_invalid")
    return result


def _numeric_field(value: object) -> str:
    if type(value) not in (int, Decimal):
        raise ValueError("nwps_stage_invalid")
    return str(value)


def _read_reference(observation: GaugeObservation, snapshot: GaugeSnapshot) -> dict:
    if not _matches(_SITE, observation.station_id):
        raise ValueError("nwps_gauge_identity_mismatch")
    gauge, gauge_sha = read_gauge_document(
        river_gauges.FLOOD_URL.format(site_id=observation.station_id), product="NWPS observed stage",
        max_bytes=200_000,
    )
    try:
        observed = gauge["status"]["observed"]
        flood = gauge["flood"]
        return {
            "product": PRODUCT,
            "usgs": {
                "station": observation.station_id, "series": observation.series_id,
                "feature": observation.observation_id, "status": observation.approval_status,
                "at": observation.observed_at.isoformat(), "stage_ft": format(observation.height_ft, "f"),
                "series_sha256": snapshot.series_sha256, "observations_sha256": snapshot.observations_sha256,
            },
            "noaa": {
                "station": gauge["usgsId"], "lid": gauge["lid"], "pedts": gauge["pedts"]["observed"],
                "at": observed["validTime"], "stage_ft": _numeric_field(observed["primary"]),
                "observation_units": observed["primaryUnit"], "threshold_units": flood["stageUnits"],
                "category": observed["floodCategory"], "sha256": gauge_sha,
                "thresholds": {level: _numeric_field(flood["categories"][level]["stage"]) for level in _LEVELS},
            },
        }
    except (KeyError, TypeError) as exc:
        raise ValueError("nwps_observed_reference_unavailable") from exc


def collect_bundle(
    observation: GaugeObservation, snapshot: GaugeSnapshot, clock: Callable[[], datetime],
) -> StoryBundle:
    evidence = _read_reference(observation, snapshot)
    _fresh(_instant(evidence["noaa"]["at"]), clock())
    return _rebuild(evidence, fingerprint(evidence))


def _rebuild(evidence: dict, digest: str) -> StoryBundle:
    from src.two_bot.types import StoryBundle

    usgs, noaa = evidence["usgs"], evidence["noaa"]
    if (set(evidence) != {"product", "usgs", "noaa"}
            or set(usgs) != {"station", "series", "feature", "status", "at", "stage_ft",
                             "series_sha256", "observations_sha256"}
            or set(noaa) != {"station", "lid", "pedts", "at", "stage_ft", "observation_units",
                             "threshold_units", "category", "sha256", "thresholds"}
            or set(noaa["thresholds"]) != set(_LEVELS)):
        raise ValueError("nwps_source_evidence_unqualified")
    if (evidence["product"] != PRODUCT or not _matches(_SITE, usgs["station"])
            or noaa["station"] != usgs["station"] or not _matches(_LID, noaa["lid"])
            or (usgs["station"] == _ASTOR_STATION) != (noaa["lid"] == _ASTOR_LID)):
        raise ValueError("nwps_gauge_identity_mismatch")
    if (not _matches(_IDENTITY, usgs["series"]) or not _matches(_IDENTITY, usgs["feature"])
            or usgs["status"] not in ("Approved", "Provisional")
            or not all(_matches(_SHA, digest) for digest in
                       (usgs["series_sha256"], usgs["observations_sha256"], noaa["sha256"]))):
        raise ValueError("nwps_source_evidence_unqualified")
    if (not _matches(_POINT, noaa["pedts"])
            or noaa["observation_units"] != "ft" or noaa["threshold_units"] != "ft"):
        raise ValueError("nwps_local_stage_reference_unqualified")

    # NOAA's native river-stage observation and category thresholds are
    # compared within the same gauge document. The matching USGS point
    # checks identity, time and value only, with no cross-datum arithmetic.
    observed_at = _instant(noaa["at"])
    stage = _stage(noaa["stage_ft"])
    if observed_at != _instant(usgs["at"]) or stage != _stage(usgs["stage_ft"]):
        raise ValueError("nwps_observation_disagrees")
    minor, moderate, major = (_stage(noaa["thresholds"][level]) for level in _LEVELS)
    if not minor < moderate < major:
        raise ValueError("nwps_thresholds_disagree")
    category = "major" if stage >= major else "moderate" if stage >= moderate else None
    if category is None:
        expected = ("minor",) if stage >= minor else ("no_flood", "action")
        if noaa["category"] not in expected:
            raise ValueError("nwps_category_disagrees")
        raise BelowModerateStage(noaa["lid"])
    if noaa["category"] != category:
        raise ValueError("nwps_category_disagrees")

    station = usgs["station"]
    roster = {site: (river, place) for site, river, place in observed_stage_stations()}
    if station not in roster:
        raise ValueError("nwps_gauge_outside_roster")
    river, place = roster[station]
    day = observed_at.date().isoformat()
    above = float(stage - minor)
    source_url = f"https://water.noaa.gov/gauges/{noaa['lid'].lower()}"
    return StoryBundle(
        signal_kind=KIND, event_id=f"flood_{station}_{day}", where=place, when=day, country="US",
        headline_metric={"label": "above_flood_stage_ft", "value": above, "unit": "ft"},
        current_facts=[
            {"label": "river", "value": river},
            {"label": "observed_stage_ft", "value": float(stage), "unit": "ft"},
            {"label": "flood_stage_ft", "value": float(minor), "unit": "ft"},
            {"label": "observed_flood_category", "value": category},
            {"label": "observed_at_utc", "value": observed_at.isoformat()},
            {"label": "usgs_data_status", "value": usgs["status"]},
            {"label": "data_source", "value": "NOAA/NWS National Water Prediction Service"},
            {"label": "public_source_url", "value": source_url},
            {"label": "major_flood_stage_ft", "value": float(major), "unit": "ft"},
        ],
        historical_context={"claim_scope": "Observed stage at this gauge only. No impact, extent or record claim. "
                                            "Credit the provisional reading when its USGS status is Provisional.",
                            "reference": "NOAA local gauge stage and flood categories"},
        raw_signal_dump={EVIDENCE_KEY: evidence, CAPTURE_SHA: digest},
    )


def _fresh(at: datetime, now: datetime) -> None:
    if now.utcoffset() is None or not timedelta(0) <= now - at <= MAX_AGE:
        raise ValueError("nwps_observed_stage_stale")


def bundle_hold(bundle: StoryBundle, now: datetime | None = None) -> str | None:
    """Recompute the exact place, source date, category, threshold and excess."""
    try:
        evidence = bundle.raw_signal_dump[EVIDENCE_KEY]
        digest = bundle.raw_signal_dump[CAPTURE_SHA]
        if not _matches(_SHA, digest) or fingerprint(evidence) != digest:
            return "nwps_observed_stage_capture_changed"
        rebuilt = _rebuild(evidence, digest)
        if (bundle.to_dict() != rebuilt.to_dict()
                or type(bundle.headline_metric["value"]) is not float
                or any(type(row["value"]) is not float for row in bundle.current_facts if row.get("unit") == "ft")):
            return "nwps_observed_stage_projection_changed"
        if now is not None:
            _fresh(_instant(evidence["noaa"]["at"]), now)
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError, RecursionError):
        return "nwps_observed_stage_evidence_unqualified"
    return None


def generation_hold(bundle: StoryBundle, now: datetime) -> str | None:
    from src.two_bot.pipeline import _critic_enabled

    if not enabled():
        return "nwps_observed_stage_review_disabled"
    if not _critic_enabled():
        return "nwps_observed_stage_critic_required"
    return bundle_hold(bundle, now)


def copy_hold(bundle: StoryBundle, text: str) -> str | None:
    from src.two_bot.source_links import source_citation

    if source_citation(bundle) not in text.split():
        return "nwps_observed_stage_citation_missing"
    if bundle.raw_signal_dump[EVIDENCE_KEY]["usgs"]["status"] == "Provisional":
        body = text.split("https://", 1)[0]
        positive_label = re.search(r"\b(?:preliminary|provisional) (?:reading|stage|data|measurement)\b", body, re.I)
        negated_label = re.search(
            r"\b(?:not|never|no longer|non)[ -]+(?:(?:a|an|the) )?(?:preliminary|provisional)\b", body, re.I,
        )
        if not positive_label or negated_label:
            return "nwps_observed_stage_provisional_label_missing"
    return None


def is_stage_bundle(bundle: StoryBundle | dict | None) -> bool:
    kind = bundle.get("signal_kind") if isinstance(bundle, dict) else getattr(bundle, "signal_kind", None)
    raw = bundle.get("raw_signal_dump") if isinstance(bundle, dict) else getattr(bundle, "raw_signal_dump", None)
    return kind == KIND or isinstance(raw, dict) and (EVIDENCE_KEY in raw or CAPTURE_SHA in raw)


def review_only(draft: dict) -> bool:
    context = draft.get("review_context")
    two_bot = context.get("two_bot") if isinstance(context, dict) else None
    bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
    return draft.get("type") == KIND or is_stage_bundle(bundle)
