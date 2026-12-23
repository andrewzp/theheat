"""Compare original JTWC analyses with the same agency's historical positions."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
import json
from math import asin, cos, degrees, radians, sin
from pathlib import Path
import re
from typing import Any

from src.data import jtwc
from src.data.cyclones import CycloneAdvisory
from src.data.cyclone_wind import CycloneWindAnalysis, wind_instant
from src.editorial.observed_scope import JTWC_POSITION_KIND, JTWC_POSITION_PREFIX
from src.state_schema import CycloneWindObservation

ARCHIVE_URL = "https://www.ncei.noaa.gov/products/international-best-track-archive"
ARCHIVE_PATH = Path(__file__).resolve().parents[2] / "data" / "ibtracs-south-pacific-jtwc.json"
ARCHIVE_FORMAT = "ibtracs-sp-jtwc-decimal-longitude-v1"
LONGITUDE_BOUNDARY_W = 150
MIN_WIND_KT = 35
MAX_ANALYSIS_AGE = timedelta(hours=12)
_MIN_STORMS = 30
_MAX_ARCHIVE_GAP_DAYS = 400
_FIELDS = {"source_url", "archive_sha256", "format", "first_year", "last_year", "months"}


class ComparisonHeld(ValueError):
    """The current position or the archive does not warrant a rarity claim."""


@dataclass(frozen=True)
class TrackComparison:
    month: int
    first_year: int
    last_year: int
    storm_count: int
    eastern_count: int
    archive_sha256: str


@dataclass(frozen=True)
class ObservedCyclone:
    name: str
    center: jtwc.SouthernPacificCenter
    wind: CycloneWindAnalysis
    comparison: TrackComparison


@lru_cache(maxsize=1)
def _archive() -> dict:
    try:
        with ARCHIVE_PATH.open("rb") as source:
            raw = source.read(32_769)
        value = json.loads(raw)
    except (OSError, ValueError, RecursionError):
        raise ComparisonHeld("jtwc_historical_positions_unavailable") from None
    if (not 0 < len(raw) <= 32_768 or not isinstance(value, dict) or value.keys() != _FIELDS
            or value["source_url"] != ARCHIVE_URL or value["format"] != ARCHIVE_FORMAT
            or not isinstance(value["archive_sha256"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", value["archive_sha256"])
            or type(value["first_year"]) is not int or value["first_year"] != 1980
            or type(value["last_year"]) is not int or not 1980 <= value["last_year"] <= 2100
            or not isinstance(value["months"], list) or len(value["months"]) != 12):
        raise ComparisonHeld("jtwc_historical_positions_invalid")
    for month in value["months"]:
        if (not isinstance(month, list) or len(month) > 2000
                or any(type(position) is not int or not 0 <= position < 3600 for position in month)
                or month != sorted(month)):
            raise ComparisonHeld("jtwc_historical_positions_invalid")
    return value


def month_comparison(observed_on: date) -> TrackComparison:
    archive = _archive()
    last = date(archive["last_year"], 12, 31)
    if not 0 < (observed_on - last).days <= _MAX_ARCHIVE_GAP_DAYS:
        raise ComparisonHeld("jtwc_historical_reference_outside_window")
    positions = archive["months"][observed_on.month - 1]
    cutoff = 10 * (360 - LONGITUDE_BOUNDARY_W)
    total, east = len(positions), sum(position > cutoff for position in positions)
    if total < _MIN_STORMS or east == 0 or east * 10 > total:
        raise ComparisonHeld("jtwc_historical_rarity_unqualified")
    return TrackComparison(observed_on.month, archive["first_year"], archive["last_year"],
                           total, east, archive["archive_sha256"])


def comparison_longitudes(comparison: TrackComparison) -> tuple[int, ...]:
    """Original comparison points in tenths of a degree east, one per storm."""
    archive = _archive()
    if not 1 <= comparison.month <= 12 or archive["archive_sha256"] != comparison.archive_sha256:
        raise ComparisonHeld("jtwc_historical_positions_changed")
    return tuple(archive["months"][comparison.month - 1])


def safely_east(center: jtwc.SouthernPacificCenter) -> bool:
    margin = center.lon + LONGITUDE_BOUNDARY_W
    if not 0 < margin <= 60:
        return False
    # Shortest angular distance from the center to the comparison meridian.
    # Using 59 nautical miles per degree gives a conservative lower bound.
    distance_nm = 59 * degrees(asin(cos(radians(center.lat)) * sin(radians(margin))))
    return distance_nm > center.accuracy_nm


def assess(advisory: CycloneAdvisory, *, now: datetime) -> ObservedCyclone:
    center = jtwc.southern_pacific_center(advisory)
    wind = advisory.wind_analysis
    if center is None or wind is None or wind.wind_kt < MIN_WIND_KT:
        raise ComparisonHeld("jtwc_current_storm_fix_unqualified")
    if not safely_east(center):
        raise ComparisonHeld("jtwc_current_position_west_or_uncertain")
    analyzed = wind_instant(wind.analyzed_at)
    issue = wind_instant(wind.issued_at)
    if (now.utcoffset() is None or analyzed is None or issue is None
            or not analyzed <= issue <= now.astimezone(UTC)
            or now.astimezone(UTC) - analyzed > MAX_ANALYSIS_AGE):
        raise ComparisonHeld("jtwc_current_position_expired")
    return ObservedCyclone(advisory.storm_name, center, wind, month_comparison(analyzed.date()))


def retained_position(wind: CycloneWindAnalysis, history: dict[str, list[CycloneWindObservation]] | None) -> bool:
    latest = wind_instant(wind.issued_at)
    if latest is None or not isinstance(history, dict):
        return False
    key = f"jtwc:{wind.storm_id.lower()}"
    rows = history.get(key)
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        return False
    retained = [(wind_instant(row.get("issued_at")), row) for row in rows]
    same_issue = [row for issue, row in retained if issue == latest]
    return (not any(issue is None or issue > latest for issue, _ in retained) and len(same_issue) == 1
            and same_issue[0].get("analysis_conflict") is not True
            and same_issue[0].get("south_pacific_position") == wind.analysis_sha256)


def observed_cyclones(advisories: list[CycloneAdvisory], history: dict[str, list[CycloneWindObservation]],
                      *, now: datetime) -> list[ObservedCyclone]:
    """Report an observed comparison only from each storm's latest unambiguous issue."""
    by_storm: dict[str, list[CycloneAdvisory]] = {}
    for advisory in advisories:
        if advisory.source == "jtwc" and advisory.storm_id.endswith("P"):
            by_storm.setdefault(advisory.tracking_key, []).append(advisory)

    observations = []
    for key in sorted(by_storm):
        timed = [(wind_instant(advisory.issued_at), advisory) for advisory in by_storm[key]]
        if any(issue is None for issue, _ in timed):
            continue
        latest = max(issue for issue, _ in timed if issue is not None)
        current = [advisory for issue, advisory in timed if issue == latest]
        advisory = current[0]
        if any(other != advisory for other in current[1:]):
            continue
        try:
            observation = assess(advisory, now=now)
        except ComparisonHeld:
            continue

        if retained_position(observation.wind, history):
            observations.append(observation)
    return observations


def event_id(observation: ObservedCyclone) -> str:
    product = observation.wind.product_url.rsplit("/", 1)[-1].lower()
    return JTWC_POSITION_PREFIX + product.removesuffix("web.txt")


def event_details(observation: ObservedCyclone) -> dict[str, Any]:
    warning = observation.wind
    return {
        "event_id": event_id(observation),
        "kind": JTWC_POSITION_KIND,
        "storm_id": warning.storm_id,
        "storm_name": observation.name,
        "basin": "South Pacific",
        "decision": "detected",
        "reason": "observed_position_compared_with_same_agency_tracks",
        "observed_at": warning.analyzed_at,
        "source_issue_at": warning.issued_at,
        "source_url": warning.product_url,
        "analysis_sha256": warning.analysis_sha256,
        "center": asdict(observation.center),
        "wind_kt": warning.wind_kt,
        "wind_average_minutes": 1,
        "comparison": {
            **asdict(observation.comparison),
            "source_url": ARCHIVE_URL,
            "minimum_wind_kt": MIN_WIND_KT,
            "strictly_east_of_longitude_w": LONGITUDE_BOUNDARY_W,
        },
    }
