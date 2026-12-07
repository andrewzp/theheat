"""Collection-only geographic ordering for GHCN archive requests."""

from collections import deque
from fractions import Fraction
import re

from src.data.temperature_evidence import finite
from src.editorial._regions import _haversine_km

ARCHIVE_CANDIDATE_SPACING_KM = 1.0


def _archive_location_groups(station_ids: list[str], station_by_id: dict[str, dict]) -> list[list[str]]:
    """Group near an earlier anchor for scheduling, without chaining locations."""
    points: list[tuple[float, float, str]] = []
    for sid in station_ids:
        station = station_by_id.get(sid, {})
        lat, lon = station.get("lat"), station.get("lon")
        if (lat is not None and lon is not None and finite(lat) and finite(lon)
                and -90 <= lat <= 90 and -180 <= lon <= 180):
            points.append((lat, lon, sid))

    anchors: deque[tuple[float, float, str]] = deque()
    assignments: dict[str, str] = {}
    for lat, lon, sid in sorted(points):
        # One kilometre is less than 0.01° of latitude everywhere.
        while anchors and lat - anchors[0][0] > 0.01:
            anchors.popleft()
        anchor = next((key for anchor_lat, anchor_lon, key in anchors
                       if _haversine_km(lat, lon, anchor_lat, anchor_lon) <= ARCHIVE_CANDIDATE_SPACING_KM), None)
        if anchor is None:
            anchors.append((lat, lon, sid))
        else:
            assignments[sid] = anchor
    groups: dict[str, list[str]] = {}
    for sid in station_ids:
        groups.setdefault(assignments.get(sid, sid), []).append(sid)
    return list(groups.values())


def _archive_candidate_order(candidate_ids: set[str], station_by_id: dict[str, dict]) -> list[str]:
    """Spread candidate requests by country and around separate local points."""
    groups: dict[str, list[str]] = {}
    for sid in sorted(candidate_ids):
        code = sid[:2] if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}", sid) else ""
        groups.setdefault(code, []).append(sid)
    country_orders: list[list[str]] = []
    for code, stations in groups.items():
        locations = _archive_location_groups(stations, station_by_id) if code else []
        if len(locations) == len(stations) or not locations:
            country_orders.append(stations)
            continue
        # Give each location a different starting phase and space its archives
        # around the full circle. Later IDs still get a slot in every sweep.
        positions: list[tuple[Fraction, str]] = []
        for index, ids in enumerate(locations):
            start = Fraction(index, len(locations))
            positions.extend(((start + Fraction(i, len(ids))) % 1, sid) for i, sid in enumerate(ids))
        country_orders.append([sid for _, sid in sorted(positions)])
    if len(country_orders) <= 1:
        return next(iter(country_orders), [])

    # Place each group's stations at the midpoints of equally sized intervals.
    # Every station keeps one slot per sweep, even when a group is sparse.
    spaced = [(Fraction(2 * i + 1, 2 * len(stations)), sid)
              for stations in country_orders for i, sid in enumerate(stations)]
    return [sid for _, sid in sorted(spaced)]
