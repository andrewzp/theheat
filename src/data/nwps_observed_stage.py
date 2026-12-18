"""Observed stage comparisons on NOAA's own local gauge reference."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import os
import re
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from requests import RequestException

from src.data import river_gauges
from src.data.source_status import SourceFetchError
from src.data.usgs_water_data import GaugeObservation, GaugeSnapshot, fetch_latest_gage_heights, read_gauge_document
from src.editorial.revisions import fingerprint

if TYPE_CHECKING:
    from src.two_bot.types import StoryBundle

FLAG = "THEHEAT_NWPS_OBSERVED_STAGE_REVIEW"
ASTOR_AUTO_FLAG = "THEHEAT_NWPS_ASTOR_AUTOMATIC"
AUTO_DELAY_MINUTES = 1
ASTOR_EVENT_PREFIX = "astor_major_stage_"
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
ASTOR_STATION = ("02236125", "St. Johns River", "Astor, FL")
_ASTOR_STATION = ASTOR_STATION[0]
_ASTOR_LID = "ASTF1"
_ASTOR_SERIES_URL = river_gauges.FLOOD_URL.format(site_id=_ASTOR_LID) + "/stageflow/observed"
_ASTOR_TIME = ZoneInfo("America/New_York")
# Cover a complete local tidal cycle before calling an Astor crossing new.
# USGS identifies a 24.84-hour cycle and a 72-minute station data-gap limit.
_ASTOR_RESET = timedelta(hours=25)
_ASTOR_MAX_GAP = timedelta(minutes=72)


def observed_stage_stations() -> tuple[tuple[str, str, str], ...]:
    """Add Astor only to the explicit observed-stage comparison."""
    return (*river_gauges.MAJOR_STATIONS, ASTOR_STATION)


class BelowModerateStage(ValueError):
    """A successfully matched gauge with no moderate or major stage."""

    def __init__(self, lid: str) -> None:
        super().__init__("nwps_observed_stage_below_moderate")
        self.lid = lid


def enabled() -> bool:
    from src.editorial.observed_scope import enabled as observed_only

    return (observed_only() and os.environ.get("THEHEAT_USGS_WATER_DATA_V1") == "1"
            and os.environ.get(FLAG) == "1")


def automatic_enabled() -> bool:
    from src.editorial.observed_scope import enabled as observed_only

    return (observed_only() and os.environ.get(ASTOR_AUTO_FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def astor_publication_enabled(bot_state: Mapping[str, Any]) -> bool:
    from src.editorial.approval import autoship_on_critic_pass_enabled
    from src.editorial.publication import automatic_publication_policy

    return (automatic_enabled() and autoship_on_critic_pass_enabled()
            and automatic_publication_policy(bot_state)["enabled"])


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


def _astor_rows(rows: object) -> list[tuple[datetime, Decimal]]:
    if not isinstance(rows, list) or not 3 <= len(rows) <= 600:
        raise ValueError("nwps_astor_series_invalid")
    result = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("nwps_astor_series_invalid")
        result.append((_instant(row[0]), _stage(row[1])))
    if any(a[0] >= b[0] for a, b in zip(result, result[1:])):
        raise ValueError("nwps_astor_series_conflict")
    return result


def _astor_crossing(evidence: dict) -> tuple[datetime, Decimal]:
    crossing = evidence["astor_series"]
    noaa = evidence["noaa"]
    if (noaa["lid"] != _ASTOR_LID or noaa["category"] != "major"
            or set(crossing) != {"sha256", "rows"} or not _matches(_SHA, crossing["sha256"])):
        raise ValueError("nwps_astor_series_identity_changed")
    points = _astor_rows(crossing["rows"])
    threshold = _stage(noaa["thresholds"]["major"])
    if (points[-1][0] > _instant(noaa["at"])
            or points[-2][0] - points[0][0] < _ASTOR_RESET
            or any(b[0] - a[0] > _ASTOR_MAX_GAP for a, b in zip(points, points[1:]))
            or any(height >= threshold for _, height in points[:-1])
            or points[-1][1] < threshold):
        raise ValueError("nwps_astor_new_crossing_unqualified")
    return points[-1]


def _read_astor_series(evidence: dict) -> dict:
    raw, digest = read_gauge_document(_ASTOR_SERIES_URL, product="Astor observed hydrograph", max_bytes=200_000)
    noaa = evidence["noaa"]
    if (raw.get("pedts") != noaa["pedts"] or raw.get("primaryName") != "Stage"
            or raw.get("primaryUnits") != "ft" or raw.get("issuedTime") not in (None, "")):
        raise ValueError("nwps_astor_series_not_observed_stage")
    observations = raw.get("data")
    if not isinstance(observations, list) or not 3 <= len(observations) <= 600:
        raise ValueError("nwps_astor_series_invalid")
    try:
        rows = [[row["validTime"], _numeric_field(row["primary"])] for row in observations]
        rows.sort(key=lambda row: _instant(row[0]))
    except (TypeError, KeyError) as exc:
        raise ValueError("nwps_astor_series_invalid") from exc
    points = _astor_rows(rows)
    if points[-1] != (_instant(noaa["at"]), _stage(noaa["stage_ft"])):
        raise ValueError("nwps_astor_series_latest_disagrees")
    threshold = _stage(noaa["thresholds"]["major"])
    below = next((i for i in range(len(points) - 2, -1, -1) if points[i][1] < threshold), None)
    if below is None:
        raise ValueError("nwps_astor_new_crossing_unqualified")
    reset_before = points[below][0] - _ASTOR_RESET
    reset = next((i for i in range(below - 1, -1, -1) if points[i][0] <= reset_before), None)
    if reset is None or any(b[0] - a[0] > _ASTOR_MAX_GAP for a, b in zip(points[below:], points[below + 1:])):
        raise ValueError("nwps_astor_new_crossing_unqualified")
    return {"sha256": digest, "rows": [[at.isoformat(), format(height.normalize(), "f")]
                                       for at, height in points[reset:below + 2]]}


def collect_bundle(
    observation: GaugeObservation, snapshot: GaugeSnapshot, clock: Callable[[], datetime],
) -> StoryBundle:
    evidence = _read_reference(observation, snapshot)
    _fresh(_instant(evidence["noaa"]["at"]), clock())
    # Qualify the exact gauge and category before reading the additional history.
    baseline = _rebuild(evidence, fingerprint(evidence))
    if not automatic_enabled() or observation.station_id != _ASTOR_STATION:
        return baseline
    evidence["astor_series"] = _read_astor_series(evidence)
    _fresh(_astor_crossing(evidence)[0], clock())
    return _rebuild(evidence, fingerprint(evidence))


def _rebuild(evidence: dict, digest: str) -> StoryBundle:
    from src.two_bot.types import StoryBundle

    usgs, noaa = evidence["usgs"], evidence["noaa"]
    expected_fields = {"product", "usgs", "noaa"}
    if "astor_series" in evidence:
        expected_fields.add("astor_series")
    if (set(evidence) != expected_fields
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
    crossing = _astor_crossing(evidence) if "astor_series" in evidence else None
    event_id = f"flood_{station}_{day}"
    when = day
    if crossing:
        crossing_at, crossing_height = crossing
        event_id = f"{ASTOR_EVENT_PREFIX}{crossing_at:%Y%m%dT%H%M%S%fZ}"
        when = crossing_at.isoformat()
    bundle = StoryBundle(
        signal_kind=KIND, event_id=event_id, where=place, when=when, country="US",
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
    if crossing:
        bundle.current_facts.extend([
            {"label": "crossing_at_utc", "value": crossing_at.isoformat()},
            {"label": "crossing_stage_ft", "value": float(crossing_height), "unit": "ft"},
        ])
    return bundle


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
            if "astor_series" in evidence:
                _fresh(_astor_crossing(evidence)[0], now)
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError, RecursionError):
        return "nwps_observed_stage_evidence_unqualified"
    return None


def generation_hold(bundle: StoryBundle, now: datetime) -> str | None:
    from src.two_bot.pipeline import _critic_enabled

    astor = bundle.event_id.startswith(ASTOR_EVENT_PREFIX)
    if astor and not automatic_enabled():
        return "nwps_astor_automatic_disabled"
    if not astor and not enabled():
        return "nwps_observed_stage_review_disabled"
    if not _critic_enabled():
        return "nwps_observed_stage_critic_required"
    return bundle_hold(bundle, now)


def copy_hold(bundle: StoryBundle, text: str) -> str | None:
    from src.two_bot.source_links import source_citation

    citation = source_citation(bundle)
    if citation not in text.split():
        return "nwps_observed_stage_citation_missing"
    if body := astor_copy(bundle):
        return None if text == f"{body}\n{citation}" else "nwps_astor_copy_changed"
    if bundle.raw_signal_dump[EVIDENCE_KEY]["usgs"]["status"] == "Provisional":
        body = text.split("https://", 1)[0]
        positive_label = re.search(r"\b(?:preliminary|provisional) (?:reading|stage|data|measurement)\b", body, re.I)
        negated_label = re.search(
            r"\b(?:not|never|no longer|non)[ -]+(?:(?:a|an|the) )?(?:preliminary|provisional)\b", body, re.I,
        )
        if not positive_label or negated_label:
            return "nwps_observed_stage_provisional_label_missing"
    return None


def astor_copy(bundle: StoryBundle) -> str | None:
    if not bundle.event_id.startswith(ASTOR_EVENT_PREFIX):
        return None
    evidence = bundle.raw_signal_dump[EVIDENCE_KEY]
    at, stage = _astor_crossing(evidence)
    local = at.astimezone(_ASTOR_TIME)
    threshold = _stage(evidence["noaa"]["thresholds"]["major"])
    return (f"The St. Johns River reached major flood stage at Astor, Florida, on {local:%b} {local.day}, "
            f"with a preliminary reading of {stage:g} ft against a {threshold:g}-ft threshold.")


def astor_operation_hold(bundle: StoryBundle, bot_state: Mapping[str, Any]) -> str | None:
    if not bundle.event_id.startswith(ASTOR_EVENT_PREFIX):
        return None
    if not astor_publication_enabled(bot_state):
        return "nwps_astor_publication_disabled"
    reset = _astor_rows(bundle.raw_signal_dump[EVIDENCE_KEY]["astor_series"]["rows"])[0][0]
    prefix = ASTOR_EVENT_PREFIX
    known = [draft["event_id"] for draft in bot_state.get("drafts", [])
             if str(draft.get("event_id", "")).startswith(prefix) and draft.get("status") in {"pending", "posted"}]
    known.extend(event_id for event_id in bot_state.get("posted_events", []) if str(event_id).startswith(prefix))
    known.extend(event_id for event_id in bot_state.get("publish_ledger", {}) if str(event_id).startswith(prefix))
    try:
        for event_id in known:
            if event_id != bundle.event_id and datetime.strptime(
                    event_id.removeprefix(prefix), "%Y%m%dT%H%M%S%fZ").replace(tzinfo=UTC) >= reset:
                return "nwps_astor_prior_episode_not_reset"
    except (ValueError, AttributeError):
        return "nwps_astor_episode_history_invalid"
    return None


def current_astor_draft_hold(
    draft: dict, bot_state: Mapping[str, Any], *, clock: Callable[[], datetime], live: bool,
) -> str | None:
    if not review_only(draft):
        return None
    if (not str(draft.get("event_id", "")).startswith(ASTOR_EVENT_PREFIX) or not automatic_enabled()
            or draft.get("approval_mode") != "auto" or draft.get("autoship_on_critic_pass") is not True):
        return "nwps_observed_stage_review_only"
    policy = draft.get("approval_policy")
    if (not isinstance(policy, dict) or policy.get("key") != "nwps_astor_crossing"
            or policy.get("mode") != "armed_auto" or policy.get("can_auto_approve") is not True):
        return "nwps_astor_automatic_approval_disabled"
    from src.two_bot.types import StoryBundle

    try:
        bundle = StoryBundle(**draft["review_context"]["two_bot"]["bundle"])
        if bundle.signal_kind != KIND or draft.get("type") != KIND or bundle.event_id != draft["event_id"]:
            return "nwps_observed_stage_identity_changed"
        if hold := (generation_hold(bundle, clock()) or copy_hold(bundle, draft["text"])
                    or astor_operation_hold(bundle, bot_state)):
            return hold
        if not live:
            return None
        return astor_live_hold(bundle, clock)
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError, RecursionError,
            RequestException, SourceFetchError):
        return "nwps_astor_current_source_unavailable"


def astor_live_hold(bundle: StoryBundle, clock: Callable[[], datetime]) -> str | None:
    try:
        snapshot = fetch_latest_gage_heights([_ASTOR_STATION], clock=clock)
        if len(snapshot.readings) != 1:
            return "nwps_astor_current_reading_unavailable"
        fresh = collect_bundle(snapshot.readings[0], snapshot, clock)
        old = bundle.raw_signal_dump[EVIDENCE_KEY]
        new = fresh.raw_signal_dump[EVIDENCE_KEY]
        if (fresh.event_id != bundle.event_id or old["noaa"]["thresholds"] != new["noaa"]["thresholds"]
                or old["astor_series"]["rows"] != new["astor_series"]["rows"]):
            return "nwps_astor_observations_changed"
        return bundle_hold(bundle, clock())
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError, RecursionError,
            RequestException, SourceFetchError):
        return "nwps_astor_current_source_unavailable"


def is_stage_bundle(bundle: StoryBundle | dict | None) -> bool:
    kind = bundle.get("signal_kind") if isinstance(bundle, dict) else getattr(bundle, "signal_kind", None)
    raw = bundle.get("raw_signal_dump") if isinstance(bundle, dict) else getattr(bundle, "raw_signal_dump", None)
    event_id = bundle.get("event_id") if isinstance(bundle, dict) else getattr(bundle, "event_id", None)
    return (kind == KIND or str(event_id).startswith(ASTOR_EVENT_PREFIX)
            or isinstance(raw, dict) and (EVIDENCE_KEY in raw or CAPTURE_SHA in raw))


def review_only(draft: dict) -> bool:
    context = draft.get("review_context")
    two_bot = context.get("two_bot") if isinstance(context, dict) else None
    bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
    return (draft.get("type") == KIND or str(draft.get("event_id", "")).startswith(ASTOR_EVENT_PREFIX)
            or is_stage_bundle(bundle))
