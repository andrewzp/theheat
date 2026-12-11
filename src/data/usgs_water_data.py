"""Bounded observed gauge acquisition from USGS Water Data for the Nation v1."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import re
from typing import Any

import requests

from src.data._http import fetch_with_retry
from src.data.river_gauges import GAUGE_HEIGHT_CODE, _measurement_day
from src.data.source_status import SourceFetchError

BASE = "https://api.waterdata.usgs.gov/ogcapi/v1/collections"
SERIES_URL = f"{BASE}/time-series-metadata/items"
LATEST_URL = f"{BASE}/latest-continuous/items"
PRODUCT = "usgs_nwis.wdfn_latest_continuous"
# One complete page for the existing small station roster. A server that
# returns more series must be qualified separately before any are accepted.
MAX_FEATURES = 128
MAX_DOCUMENT_BYTES = 2 * 1024 * 1024
_SITE = re.compile(r"[0-9]{8,15}", re.ASCII)
_IDENTITY = re.compile(r"[A-Za-z0-9_-]{1,80}", re.ASCII)
_VALUE = re.compile(r"[+-]?[0-9]{1,9}(?:\.[0-9]{1,9})?", re.ASCII)


@dataclass(frozen=True)
class GaugeObservation:
    station_id: str
    series_id: str
    observation_id: str
    observed_at: datetime
    height_ft: Decimal
    approval_status: str


@dataclass(frozen=True)
class GaugeSnapshot:
    readings: tuple[GaugeObservation, ...]
    holds: dict[str, str]
    series_sha256: str
    observations_sha256: str
    retrieved_at: datetime


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_number(_: str) -> None:
    raise ValueError("nonfinite JSON value")


def read_gauge_document(
    url: str, *, product: str, max_bytes: int, params: dict[str, str | int] | None = None,
) -> tuple[dict, str]:
    """Read one public gauge document without ambient or redirect credentials."""
    with requests.Session() as session:
        session.trust_env = False
        with fetch_with_retry(url, params=params, timeout=(5, 15), attempts=1, stream=True,
                              allow_redirects=False, request=session.get) as response:
            if response.status_code != 200:
                raise SourceFetchError(f"{product} did not return a complete response")
            body = bytearray()
            for chunk in response.iter_content(chunk_size=8192):
                if len(body) + len(chunk) > max_bytes:
                    raise SourceFetchError(f"{product} response exceeds its byte bound")
                body.extend(chunk)
    try:
        payload = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_fields,
                             parse_float=Decimal, parse_constant=_invalid_number)
    except (ValueError, InvalidOperation, RecursionError) as exc:
        raise SourceFetchError(f"{product} schema drift: invalid JSON response") from exc
    if not isinstance(payload, dict):
        raise SourceFetchError(f"{product} schema drift: expected a JSON object")
    return payload, sha256(body).hexdigest()


def _read_page(url: str, params: dict[str, str | int]) -> tuple[list[dict], str]:
    payload, digest = read_gauge_document(url, product="USGS v1", max_bytes=MAX_DOCUMENT_BYTES, params=params)
    if payload.get("type") != "FeatureCollection":
        raise SourceFetchError("USGS v1 schema drift: expected a feature collection")
    features, links = payload.get("features"), payload.get("links")
    if (not isinstance(features, list) or len(features) > MAX_FEATURES
            or any(type(payload.get(key)) is not int or payload[key] != len(features)
                   for key in ("numberMatched", "numberReturned"))
            or not isinstance(links, list)
            or any(not isinstance(link, dict) or not isinstance(link.get("rel"), str)
                   or link["rel"].strip().lower() == "next" for link in links)):
        raise SourceFetchError("USGS v1 feature page is incomplete")
    return features, digest


def _by_station(features: list[dict], stations: set[str]) -> dict[str, list[tuple[str, dict]]]:
    grouped: dict[str, list[tuple[str, dict]]] = defaultdict(list)
    station_by_location = {f"USGS-{station}": station for station in stations}
    seen_ids: dict[str, str] = {}
    for row in features:
        if not isinstance(row, dict) or row.get("type") != "Feature" or not isinstance(row.get("properties"), dict):
            raise SourceFetchError("USGS v1 schema drift: invalid feature")
        identity, properties = row.get("id"), row["properties"]
        location = properties.get("monitoring_location_id")
        if not isinstance(location, str) or location not in station_by_location:
            raise SourceFetchError("USGS v1 returned a location outside the request")
        if not isinstance(identity, str) or _IDENTITY.fullmatch(identity) is None:
            # Keep an attributable bad row so a better-looking duplicate
            # cannot hide it, while retaining the other stations.
            identity = ""
        station = station_by_location[location]
        if identity and seen_ids.setdefault(identity, station) != station:
            raise SourceFetchError("USGS v1 reused a feature identity across stations")
        grouped[station].append((identity, properties))
    return grouped


def _observation(station: str, metadata: list[tuple[str, dict]], rows: list[tuple[str, dict]],
                 now: datetime) -> GaugeObservation:
    if not metadata:
        raise ValueError("station_series_missing")
    if not rows:
        raise ValueError("station_observation_missing")
    ranked = []
    seen: dict[str, dict] = {}
    for identity, row in rows:
        if (not identity or row.get("parameter_code") != GAUGE_HEIGHT_CODE
                or row.get("unit_of_measure") != "ft"):
            raise ValueError("observation_series_mismatch")
        prior = seen.setdefault(identity, row)
        if prior != row:
            raise ValueError("observation_identity_conflict")
        stamp = row.get("time")
        _day, hold = _measurement_day(stamp, now)
        if not isinstance(stamp, str) or hold not in (None, "stale"):
            raise ValueError("observation_" + (hold or "invalid_timestamp"))
        # Rank by the exact observation rather than provider row order.
        # Sub-microsecond rows cannot be collapsed onto the same clock tick.
        if re.search(r"\.\d{7,}", stamp):
            raise ValueError("observation_precision_unsupported")
        at = datetime.fromisoformat(stamp.strip().replace("Z", "+00:00")).astimezone(UTC)
        ranked.append((at, identity, row, hold))
    latest = max(item[0] for item in ranked)
    newest = [item for item in ranked if item[0] == latest]
    if any(item != newest[0] for item in newest):
        raise ValueError("observation_conflict")
    _at, identity, row, time_hold = newest[0]
    if time_hold:
        raise ValueError("observation_" + time_hold)

    series_id = row.get("time_series_id")
    if not isinstance(series_id, str) or _IDENTITY.fullmatch(series_id) is None:
        raise ValueError("observation_series_mismatch")
    matching = [properties for identity, properties in metadata if identity == series_id]
    if not matching or any(not identity for identity, _ in metadata):
        raise ValueError("observation_series_mismatch")
    series = matching[0]
    if (any(item != series for item in matching)
            or series.get("id", series_id) != series_id
            or series.get("parameter_code") != GAUGE_HEIGHT_CODE or series.get("unit_of_measure") != "ft"
            or series.get("computation_identifier") != "Instantaneous"
            or series.get("computation_period_identifier") != "Points"):
        raise ValueError("station_series_unqualified")
    if row.get("statistic_id") != series.get("statistic_id"):
        raise ValueError("observation_series_mismatch")
    value, status = row.get("value"), row.get("approval_status")
    if ("qualifier" not in row or row["qualifier"] not in (None, "", [])
            or not isinstance(status, str) or status not in ("Approved", "Provisional")
            or not isinstance(value, str) or _VALUE.fullmatch(value) is None):
        raise ValueError("observation_quality_unverified")
    return GaugeObservation(station, series_id, identity, latest, Decimal(value), status)


def fetch_latest_gage_heights(station_ids: list[str], *, clock: Callable[[], datetime] | None = None) -> GaugeSnapshot:
    """Read the exact requested set from both v1 collections, without fallbacks."""
    if (not station_ids or len(station_ids) > MAX_FEATURES
            or any(not isinstance(site, str) or _SITE.fullmatch(site) is None for site in station_ids)
            or len(station_ids) != len(set(station_ids))):
        raise SourceFetchError("USGS v1 station request is invalid")
    stations = set(station_ids)
    locations = ",".join(f"'USGS-{site}'" for site in sorted(stations))
    params: dict[str, str | int] = {"f": "json", "limit": MAX_FEATURES, "skipGeometry": "true",
              "filter-lang": "cql2-text",
              "filter": f"monitoring_location_id IN ({locations}) AND parameter_code = '{GAUGE_HEIGHT_CODE}'"}
    metadata, metadata_sha = _read_page(SERIES_URL, params)
    series_by_station = _by_station(metadata, stations)
    rows, rows_sha = _read_page(LATEST_URL, params)
    rows_by_station = _by_station(rows, stations)
    now = clock() if clock is not None else datetime.now(UTC)
    if not isinstance(now, datetime) or now.utcoffset() != UTC.utcoffset(now):
        raise SourceFetchError("USGS v1 freshness check failed: invalid UTC clock")
    readings: list[GaugeObservation] = []
    holds: dict[str, str] = {}
    for station in sorted(stations):
        try:
            reading = _observation(station, series_by_station.get(station, []), rows_by_station.get(station, []), now)
        except ValueError as exc:
            holds[station] = str(exc)
        else:
            readings.append(reading)
    return GaugeSnapshot(tuple(readings), holds, metadata_sha, rows_sha, now)
