"""Qualify a large, recent GWIS estimate from three bounded GDACS captures."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from hashlib import sha256
import json
import math
import re
from time import monotonic
from typing import Any, TypeGuard

from src.data._bulletin_http import BulletinReadError, GDACS_API, GWIS_SEARCH, fetch_page
from src.data.nifc_perimeter import MAX_INTERSECTION_CHECKS, MAX_VERTICES, validate_wgs84_rings

ORIGIN = "https://www.gdacs.org"
API = GDACS_API
# 450 km² leaves a clear margin over the UN's rounded 431 km² area for Barbados.
MIN_STORY_AREA_HA = 45_000
MAX_RESPONSE_BYTES = 160 * 1024
MAX_SEARCH_ROWS = 30
MAX_RINGS = 128
COLLECTION_SECONDS = 12
EARTH_MEAN_RADIUS_M = 6_371_008.8
MAX_UPDATE_AGE = timedelta(hours=18)
MAX_DETECTION_DAY_AGE = timedelta(hours=36)
_CLOCK = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}")


class GwisAreaHeld(ValueError):
    """No eligible current GWIS fire-area estimate can be used."""


@dataclass(frozen=True)
class Episode:
    event: int
    revision: int
    source_id: str
    countries: tuple[tuple[str, str, str], ...]
    first_detection_day: datetime
    latest_detection_day: datetime
    updated_at: datetime
    area_ha: Decimal
    centroid: tuple[float, float]

    @property
    def event_id(self) -> str:
        return f"gwis_wildfire_{self.event}"

    @property
    def detail_url(self) -> str:
        return f"{API}/events/geteventdata?eventtype=WF&eventid={self.event}"

    @property
    def map_url(self) -> str:
        return f"{API}/polygons/getgeometry?eventtype=WF&eventid={self.event}&episodeid={self.revision}"

    @property
    def report_url(self) -> str:
        return f"{ORIGIN}/report.aspx?eventid={self.event}&episodeid={self.revision}&eventtype=WF"

    @property
    def join_key(self) -> tuple:
        # SEARCH may omit the GWIS ID. The two current-event reads must name it.
        return (self.event, self.revision, self.countries, self.first_detection_day,
                self.latest_detection_day, self.updated_at, self.area_ha, self.centroid)


@dataclass(frozen=True)
class AreaEstimate:
    episode: Episode
    captured_at: datetime
    search_sha256: str
    detail_sha256: str
    map_sha256: str
    topology_sha256: str
    omitted_collapsed_interiors: int

    @property
    def area_km2(self) -> Decimal:
        return self.episode.area_ha / 100


def _unique_json(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise GwisAreaHeld("gwis_duplicate_json_key")
        obj[key] = value
    return obj


def _unsupported_constant(_: str) -> Any:
    raise GwisAreaHeld("gwis_nonfinite_json")


def _document(raw: bytes) -> dict[str, Any]:
    if not 0 < len(raw) <= MAX_RESPONSE_BYTES:
        raise GwisAreaHeld("gwis_payload_size")
    try:
        value = json.loads(raw, object_pairs_hook=_unique_json, parse_constant=_unsupported_constant)
    except GwisAreaHeld:
        raise
    except (ValueError, RecursionError) as exc:
        raise GwisAreaHeld("gwis_invalid_json") from exc
    if not isinstance(value, dict):
        raise GwisAreaHeld("gwis_invalid_document")
    return value


def _number(value: Any) -> TypeGuard[int | float]:
    # Avoid conversion overflow from untrusted large JSON integers.
    return type(value) in (int, float) and -20_000_000 <= value <= 20_000_000


def _id(value: Any) -> TypeGuard[int]:
    return type(value) is int and 0 < value <= 2_147_483_647


def _stamp(value: Any) -> datetime:
    if not isinstance(value, str) or not _CLOCK.fullmatch(value):
        raise GwisAreaHeld("gwis_invalid_source_clock")
    try:
        # GDACS's timezone-less JSON timestamps are UTC. No local-time fallback.
        return datetime.fromisoformat(value).replace(tzinfo=UTC)
    except ValueError as exc:
        raise GwisAreaHeld("gwis_invalid_source_clock") from exc


def _utc(now: datetime) -> datetime:
    if now.utcoffset() != timedelta(0):
        raise GwisAreaHeld("gwis_invalid_clock")
    return now.astimezone(UTC)


def _countries(values: Any) -> tuple[tuple[str, str, str], ...]:
    if not isinstance(values, list) or not 1 <= len(values) <= 8:
        raise GwisAreaHeld("gwis_country_scope")
    countries = []
    for row in values:
        if not isinstance(row, dict):
            raise GwisAreaHeld("gwis_country_scope")
        iso2, iso3, name = (row.get(key) for key in ("iso2", "iso3", "countryname"))
        if (not isinstance(iso2, str) or not re.fullmatch(r"[A-Z]{2}", iso2)
                or not isinstance(iso3, str) or not re.fullmatch(r"[A-Z]{3}", iso3)
                or not isinstance(name, str) or not 2 <= len(name) <= 80 or name.strip() != name
                or not all(char.isalpha() or char in " -'’()." for char in name)):
            raise GwisAreaHeld("gwis_country_scope")
        countries.append((iso2, iso3, name))
    if any(len({row[index] for row in countries}) != len(countries) for index in (0, 1, 2)):
        raise GwisAreaHeld("gwis_country_scope")
    return tuple(sorted(countries))


def _episode(
    props: dict[str, Any], *, centroid: tuple[float, float], now: datetime, require_source_id: bool,
) -> Episode:
    event, revision = props.get("eventid"), props.get("episodeid")
    if (props.get("eventtype") != "WF" or props.get("source") != "GWIS"
            or props.get("iscurrent") != "true" or props.get("istemporary") != "false"
            or not _id(event) or not _id(revision)):
        raise GwisAreaHeld("gwis_episode_identity")
    source_id = props.get("sourceid")
    if (not isinstance(source_id, str)
            or (not source_id and require_source_id)
            or (source_id and not re.fullmatch(r"[1-9][0-9]{0,15}", source_id))):
        raise GwisAreaHeld("gwis_source_identity")
    countries = _countries(props.get("affectedcountries"))
    primary = props.get("iso3")
    if (not any(row[1] == primary for row in countries)
            or not isinstance(props.get("country"), str)
            or sorted(props["country"].split(", ")) != sorted(row[2] for row in countries)):
        raise GwisAreaHeld("gwis_conflicting_country_scope")
    severity = props.get("severitydata")
    if not isinstance(severity, dict) or severity.get("severityunit") != "ha":
        raise GwisAreaHeld("gwis_area_units")
    hectares = severity.get("severity")
    if not _number(hectares) or not 0 < hectares:
        raise GwisAreaHeld("gwis_area_value")
    start, latest, updated = (_stamp(props.get(key)) for key in ("fromdate", "todate", "datemodified"))
    if (start.time() != time.min or latest.time() != time.min
            or not start <= latest <= updated <= now
            or now - updated > MAX_UPDATE_AGE
            or now - latest > MAX_DETECTION_DAY_AGE):
        raise GwisAreaHeld("gwis_stale_or_conflicting_clocks")
    return Episode(event, revision, source_id, countries, start, latest, updated, Decimal(str(hectares)), centroid)


def _feature_props(row: Any) -> dict[str, Any]:
    if not isinstance(row, dict) or row.get("type") != "Feature" or not isinstance(row.get("properties"), dict):
        raise GwisAreaHeld("gwis_invalid_feature")
    if "crs" in row:
        raise GwisAreaHeld("gwis_unsupported_crs")
    return row["properties"]


def _coordinate(value: Any) -> TypeGuard[list[float]]:
    return (isinstance(value, list) and len(value) == 2
            and _number(value[0]) and _number(value[1])
            and -180 <= value[0] <= 180 and -90 < value[1] < 90)


def _centroid(row: dict[str, Any]) -> tuple[float, float]:
    props, geometry = _feature_props(row), row.get("geometry")
    if (props.get("Class") != "Point_Centroid" or props.get("polygonlabel") != "Centroid"
            or not isinstance(geometry, dict) or "crs" in geometry or geometry.get("type") != "Point"
            or not _coordinate(geometry.get("coordinates"))):
        raise GwisAreaHeld("gwis_invalid_centroid")
    lon, lat = geometry["coordinates"]
    return lon, lat


def _features(value: dict[str, Any], maximum: int) -> list:
    # The provider serves RFC 7946 geometry; do not interpret alternate CRS.
    if "crs" in value:
        raise GwisAreaHeld("gwis_unsupported_crs")
    rows = value.get("features")
    if value.get("type") != "FeatureCollection" or not isinstance(rows, list) or len(rows) > maximum:
        raise GwisAreaHeld("gwis_invalid_feature_collection")
    return rows


def select_search(raw: bytes, *, now: datetime, excluded_event_ids: Collection[str] = ()) -> Episode | None:
    """Choose the largest eligible estimate in this one page."""
    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    now = _utc(now)
    for row in _features(_document(raw), MAX_SEARCH_ROWS):
        props = _feature_props(row)
        event = props.get("eventid")
        if not _id(event):
            raise GwisAreaHeld("gwis_unidentifiable_search_row")
        groups[event].append(row)

    eligible = []
    for group in groups.values():
        try:
            episodes = {_episode(_feature_props(row), centroid=_centroid(row), now=now,
                                 require_source_id=False) for row in group}
            if len(episodes) != 1:
                continue
            episode, = episodes
            if episode.event_id not in excluded_event_ids and episode.area_ha >= MIN_STORY_AREA_HA:
                eligible.append(episode)
        except GwisAreaHeld:
            # A bad row or competing revision holds its entire event.
            continue
    return max(eligible, key=lambda event: (event.area_ha, -event.event), default=None)


def _ring_area(ring: list[list[float]]) -> float:
    # Local spherical area cross-check, in hectares. Use GDACS's published
    # estimate for the claim. This only detects gross extent disagreements.
    terms = ((math.radians(b[0] - a[0]))
             * (math.sin(math.radians(a[1])) + math.sin(math.radians(b[1])))
             for a, b in zip(ring, ring[1:]))
    return abs(math.fsum(terms)) * EARTH_MEAN_RADIUS_M ** 2 / 20_000


def _map_topology(geometry: Any, episode: Episode) -> tuple[str, int]:
    if isinstance(geometry, dict) and "crs" in geometry:
        raise GwisAreaHeld("gwis_unsupported_crs")
    if not isinstance(geometry, dict) or geometry.get("type") != "Polygon":
        raise GwisAreaHeld("gwis_unsupported_map_geometry")
    rings = geometry.get("coordinates")
    if not isinstance(rings, list) or not 1 <= len(rings) <= MAX_RINGS:
        raise GwisAreaHeld("gwis_map_ring_limit")
    kept: list[list[list[float]]] = []
    dropped = vertices = 0
    for index, ring in enumerate(rings):
        if not isinstance(ring, list) or len(ring) < 4:
            raise GwisAreaHeld("gwis_invalid_map_ring")
        vertices += len(ring)
        if vertices > MAX_VERTICES:
            raise GwisAreaHeld("gwis_map_vertex_limit")
        if not all(_coordinate(point) for point in ring) or ring[0] != ring[-1]:
            raise GwisAreaHeld("gwis_invalid_map_coordinates")
        if index and len({tuple(p) for p in ring[:-1]}) <= 2:
            dropped += 1
            continue
        # Convert orientation for the shared Esri ring validator. Preserve
        # every coordinate and every nondegenerate interior ring.
        signed = math.fsum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:]))
        kept.append(ring if (signed < 0) == (index == 0) else ring[::-1])
    if any(not min(axis) <= value <= max(axis) for axis, value in zip(
        zip(*kept[0]), episode.centroid, strict=True,
    )):
        raise GwisAreaHeld("gwis_map_centroid_outside_extent")
    try:
        # Validate that all listed holes belong to this exterior and do not
        # nest or touch. Orientation checks enforce those invariants.
        _, digest, _ = validate_wgs84_rings(
            {"rings": kept}, [MAX_VERTICES, MAX_INTERSECTION_CHECKS], max_rings=MAX_RINGS,
        )
    except ValueError as exc:
        raise GwisAreaHeld("gwis_invalid_map_topology") from exc
    hectares = _ring_area(kept[0]) - math.fsum(_ring_area(ring) for ring in kept[1:])
    if not math.isclose(hectares, float(episode.area_ha), rel_tol=0.03):
        raise GwisAreaHeld("gwis_map_area_disagreement")
    return digest, dropped


def qualify_current(
    search: bytes, *, read: Callable[[str], bytes], now: Callable[[], datetime],
    excluded_event_ids: Collection[str] = (),
) -> AreaEstimate | None:
    """Join one eligible search row to its current detail and exact dated map.

    The caller owns the origin and transfer bounds for the search and the two
    fixed follow-up reads. Response-supplied URLs never control a request.
    """
    started = _utc(now())
    chosen = select_search(search, now=started, excluded_event_ids=excluded_event_ids)
    if chosen is None:
        return None
    return _current_estimate(chosen, sha256(search).hexdigest(), read, now, started)


def _current_estimate(
    chosen: Episode, search_sha256: str, read: Callable[[str], bytes],
    now: Callable[[], datetime], started: datetime,
) -> AreaEstimate:
    detail = read(chosen.detail_url)
    checked_at = _utc(now())
    if checked_at < started:
        raise GwisAreaHeld("gwis_invalid_clock")
    current_row = _document(detail)
    current = _episode(_feature_props(current_row), centroid=_centroid(current_row),
                       now=checked_at, require_source_id=True)
    if (current.join_key != chosen.join_key
            or chosen.source_id not in ("", current.source_id)):
        raise GwisAreaHeld("gwis_current_detail_changed")
    geometry = read(chosen.map_url)
    finished = _utc(now())
    if finished < checked_at:
        raise GwisAreaHeld("gwis_invalid_clock")
    matches = []
    centroids = 0
    rows = _features(_document(geometry), 2)
    for row in rows:
        props = _feature_props(row)
        role = props.get("Class"), props.get("polygonlabel")
        centroid = current.centroid
        if role == ("Point_Centroid", "Centroid"):
            centroid = _centroid(row)
            centroids += 1
        mapped_episode = _episode(props, centroid=centroid, now=finished, require_source_id=True)
        if mapped_episode != current:
            raise GwisAreaHeld("gwis_map_episode_disagreement")
        if role == ("Poly_area", "Affected Area"):
            if _stamp(props.get("polygondate")) != current.updated_at:
                raise GwisAreaHeld("gwis_map_revision_disagreement")
            matches.append(row.get("geometry"))
        elif role != ("Point_Centroid", "Centroid"):
            raise GwisAreaHeld("gwis_unqualified_map_feature")
    if len(matches) != 1 or centroids != 1:
        raise GwisAreaHeld("gwis_current_map_required")
    digest, dropped = _map_topology(matches[0], current)
    return AreaEstimate(current, finished, search_sha256, sha256(detail).hexdigest(),
                        sha256(geometry).hexdigest(), digest, dropped)


def fetch_current(
    now: Callable[[], datetime], *, excluded_event_ids: Collection[str] = (),
) -> AreaEstimate | None:
    """Read one wildfire search page and at most two current-event resources."""
    examined_at = _utc(now())
    deadline = monotonic() + COLLECTION_SECONDS
    params = {
        "eventlist": "WF", "alertlevel": "red;orange;green", "pagesize": str(MAX_SEARCH_ROWS),
        "fromdate": (examined_at.date() - timedelta(days=3)).isoformat(),
        "todate": (examined_at.date() + timedelta(days=1)).isoformat(),
    }
    try:
        search = fetch_page(GWIS_SEARCH, deadline=deadline, media_type="application/geo+json",
                            limit=MAX_RESPONSE_BYTES, params=params)

        def read(url: str) -> bytes:
            return fetch_page(url, deadline=deadline, media_type="application/geo+json", limit=MAX_RESPONSE_BYTES)

        return qualify_current(search, read=read, now=now, excluded_event_ids=excluded_event_ids)
    except BulletinReadError as exc:
        raise GwisAreaHeld("gwis_source_read_" + str(exc)) from exc


def recheck(estimate: AreaEstimate, now: Callable[[], datetime]) -> None:
    """Require the same qualified episode and topology at the live boundary."""
    started = _utc(now())
    deadline = monotonic() + COLLECTION_SECONDS

    def read(url: str) -> bytes:
        return fetch_page(url, deadline=deadline, media_type="application/geo+json", limit=MAX_RESPONSE_BYTES)

    try:
        current = _current_estimate(estimate.episode, estimate.search_sha256, read, now, started)
    except BulletinReadError as exc:
        raise GwisAreaHeld("gwis_source_read_" + str(exc)) from exc
    if current.topology_sha256 != estimate.topology_sha256:
        raise GwisAreaHeld("gwis_map_topology_changed")


def evidence(estimate: AreaEstimate) -> dict[str, Any]:
    """Compact exact claim and capture digests, without raw map or exposure data."""
    episode = estimate.episode
    return {
        "event": episode.event, "revision": episode.revision, "source_id": episode.source_id,
        "countries": [list(country) for country in episode.countries],
        "first_detection_day": episode.first_detection_day.isoformat(),
        "latest_detection_day": episode.latest_detection_day.isoformat(),
        "updated_at": episode.updated_at.isoformat(), "area_ha": float(episode.area_ha),
        "centroid": list(episode.centroid), "captured_at": estimate.captured_at.isoformat(),
        "search_sha256": estimate.search_sha256, "detail_sha256": estimate.detail_sha256,
        "map_sha256": estimate.map_sha256, "topology_sha256": estimate.topology_sha256,
        "omitted_collapsed_interiors": estimate.omitted_collapsed_interiors,
    }


def restore(value: Any) -> AreaEstimate:
    """Decode saved evidence under the original capture's UTC clock."""
    try:
        digests = [value[key] for key in ("search_sha256", "detail_sha256", "map_sha256", "topology_sha256")]
        if not all(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) for digest in digests):
            raise GwisAreaHeld("gwis_saved_digests")
        captured = _utc(datetime.fromisoformat(value["captured_at"]))
        omitted = value["omitted_collapsed_interiors"]
        if type(omitted) is not int or not 0 <= omitted < MAX_RINGS or not _coordinate(value["centroid"]):
            raise GwisAreaHeld("gwis_saved_geometry")
        country_rows = value["countries"]
        if not isinstance(country_rows, list) or not 1 <= len(country_rows) <= 8:
            raise GwisAreaHeld("gwis_country_scope")
        rows = [dict(zip(("iso2", "iso3", "countryname"), row, strict=True)) for row in country_rows]
        props = {
            "eventtype": "WF", "eventid": value["event"], "episodeid": value["revision"],
            "source": "GWIS", "sourceid": value["source_id"], "iscurrent": "true", "istemporary": "false",
            "iso3": rows[0]["iso3"], "country": ", ".join(row["countryname"] for row in rows),
            "affectedcountries": rows, "severitydata": {"severity": value["area_ha"], "severityunit": "ha"},
            "fromdate": value["first_detection_day"].removesuffix("+00:00"),
            "todate": value["latest_detection_day"].removesuffix("+00:00"),
            "datemodified": value["updated_at"].removesuffix("+00:00"),
        }
        episode = _episode(props, centroid=tuple(value["centroid"]), now=captured, require_source_id=True)
        rebuilt = AreaEstimate(episode, captured, *digests, omitted)
        if episode.area_ha >= MIN_STORY_AREA_HA and evidence(rebuilt) == value:
            return rebuilt
    except GwisAreaHeld:
        raise
    except (TypeError, ValueError, AttributeError, KeyError, OverflowError) as exc:
        raise GwisAreaHeld("gwis_saved_evidence_invalid") from exc
    raise GwisAreaHeld("gwis_saved_evidence_invalid")
