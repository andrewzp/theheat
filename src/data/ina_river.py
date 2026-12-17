"""Observed gauge levels from INA, scoped to the qualified Puerto Pilcomayo series."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
import re
import time
from typing import Any

import requests

from src.data._http import fetch_with_retry
from src.editorial.observed_scope import INA_URL as URL

PUBLIC_CITATION = "https://alerta.ina.gob.ar/a5/secciones?seriesId=55"
SERIES_ID = 55
METER_UNIT_ID = 11
STATION = "Puerto Pilcomayo"
COUNTRY = "Argentina"
RIVER = "Paraguay River"
STATION_CLOCK = timezone(timedelta(hours=-3))
MAX_AGE = timedelta(hours=36)
COMPARISON_SPAN = timedelta(days=7)
EPISODE_LOOKBACK = timedelta(days=14)
MAX_SAMPLE_GAP = timedelta(hours=36)
READ_TIMEOUT_SECONDS = 10
MAX_RESPONSE_BYTES = 256 * 1024
MAX_ROWS = 96
# Require a substantial observed exceedance for this station's editorial
# pilot. The observed evacuation level comes from the station metadata.
MIN_EXCEEDANCE_M = Decimal("1.00")
_UTC_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)")


class INASourceHeld(ValueError):
    """The response cannot warrant the stated observed river comparison."""


@dataclass(frozen=True)
class INAPoint:
    observation_id: int
    observed_at: datetime
    revised_at: datetime
    gauge_height_m: Decimal


@dataclass(frozen=True)
class INAThresholdEpisode:
    last_below: INAPoint
    first_at_or_above: INAPoint


@dataclass(frozen=True)
class INASeries:
    evacuation_level_m: Decimal
    points: tuple[INAPoint, ...]
    retrieved_at: datetime
    response_sha256: str
    episode: INAThresholdEpisode | None

    @property
    def current(self) -> INAPoint:
        return self.points[-1]

    @property
    def prior(self) -> INAPoint:
        return self.points[0]

    @property
    def exceedance_m(self) -> Decimal:
        return self.current.gauge_height_m - self.evacuation_level_m

    @property
    def weekly_change_m(self) -> Decimal:
        return self.current.gauge_height_m - self.prior.gauge_height_m


def _time(value: Any) -> datetime:
    if not isinstance(value, str) or _UTC_TIMESTAMP.fullmatch(value) is None:
        raise INASourceHeld("ina_invalid_timestamp")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise INASourceHeld("ina_invalid_timestamp") from exc


def _clock(now: datetime) -> datetime:
    if not isinstance(now, datetime) or now.utcoffset() != timedelta(0):
        raise INASourceHeld("ina_invalid_clock")
    return now


def _number(value: Any) -> Decimal:
    if type(value) not in (int, Decimal):
        raise INASourceHeld("ina_invalid_height")
    result = Decimal(value)
    exponent = result.as_tuple().exponent
    if not isinstance(exponent, int) or not -30 <= result <= 100 or exponent < -3:
        raise INASourceHeld("ina_invalid_height")
    return result


def _int(value: Any, expected: int) -> bool:
    return type(value) is int and value == expected


def _object(value: Any) -> dict:
    if not isinstance(value, dict):
        raise INASourceHeld("ina_invalid_response_shape")
    return value


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    output: dict = {}
    for key, value in pairs:
        if key in output:
            raise INASourceHeld("ina_duplicate_json_key")
        output[key] = value
    return output


def _point(value: Any, *, now: datetime) -> INAPoint:
    row = _object(value)
    if not _int(row.get("series_id"), SERIES_ID) or row.get("tipo") != "puntual":
        raise INASourceHeld("ina_observation_identity_changed")
    unit = row.get("unit_id")
    if "unit_id" not in row or (unit is not None and not _int(unit, METER_UNIT_ID)):
        raise INASourceHeld("ina_unit_changed")
    observation_id = row.get("id")
    if type(observation_id) is not int or observation_id <= 0:
        raise INASourceHeld("ina_observation_identity_changed")
    observed = _time(row.get("timestart"))
    revised = _time(row.get("timeupdate"))
    if _time(row.get("timeend")) != observed or not observed <= revised <= now:
        raise INASourceHeld("ina_observation_time_invalid")
    return INAPoint(observation_id, observed, revised, _number(row.get("valor")))


def _episode(points: tuple[INAPoint, ...], threshold: Decimal) -> INAThresholdEpisode | None:
    """Identify one observed above-threshold spell, with no interpolation."""
    following = points[-1]
    if following.gauge_height_m < threshold:
        return None
    for point in reversed(points[:-1]):
        if following.observed_at - point.observed_at > MAX_SAMPLE_GAP:
            return None
        if point.gauge_height_m < threshold:
            return INAThresholdEpisode(point, following)
        following = point
    return None


def parse_series(
    body: bytes, *, now: datetime, start: datetime, end: datetime,
    anchor: datetime | None = None,
) -> INASeries:
    """Require exact same-gauge endpoints seven days apart and preserve revisions."""
    now, start, end = _clock(now), _clock(start), _clock(end)
    if not COMPARISON_SPAN <= end - start <= EPISODE_LOOKBACK or end > now:
        raise INASourceHeld("ina_invalid_query_window")
    if not body or len(body) > MAX_RESPONSE_BYTES:
        raise INASourceHeld("ina_response_size_invalid")
    try:
        data = _object(json.loads(body, parse_float=Decimal, object_pairs_hook=_unique_object))
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise INASourceHeld("ina_invalid_response_shape") from exc
    station = _object(data.get("estacion"))
    if (not _int(data.get("id"), SERIES_ID) or not _int(station.get("id"), SERIES_ID)
            or data.get("tipo") != "puntual" or station.get("nombre") != STATION
            or station.get("pais") != COUNTRY or station.get("rio") != "PARAGUAY"
            or station.get("tabla") != "alturas_prefe" or station.get("propietario") != "PNA"
            or station.get("real") is not True or station.get("public") is not True
            or not _int(_object(data.get("procedimiento")).get("id"), 1)
            or not _int(_object(data.get("var")).get("id"), 2)):
        raise INASourceHeld("ina_station_identity_changed")
    units = _object(data.get("unidades"))
    if not _int(units.get("id"), METER_UNIT_ID) or units.get("abrev") != "m":
        raise INASourceHeld("ina_unit_changed")
    threshold = _number(station.get("nivel_evacuacion"))
    if threshold <= 0:
        raise INASourceHeld("ina_evacuation_level_missing")
    rows = data.get("observaciones")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise INASourceHeld("ina_invalid_observation_count")
    by_time: dict[datetime, INAPoint] = {}
    by_id: dict[int, INAPoint] = {}
    for row in rows:
        point = _point(row, now=now)
        if not start <= point.observed_at <= end:
            raise INASourceHeld("ina_observation_outside_query")
        if (by_time.setdefault(point.observed_at, point) != point
                or by_id.setdefault(point.observation_id, point) != point):
            raise INASourceHeld("ina_conflicting_observations")
    if not by_time:
        raise INASourceHeld("ina_observations_unavailable")
    latest = max(by_time) if anchor is None else _clock(anchor)
    if latest not in by_time or not timedelta(0) <= now - latest <= MAX_AGE:
        raise INASourceHeld("ina_observation_stale_or_missing")
    comparison = latest - COMPARISON_SPAN
    if comparison not in by_time:
        raise INASourceHeld("ina_weekly_comparison_missing")
    series = tuple(by_time[at] for at in sorted(by_time) if at <= latest)
    points = tuple(point for point in series if point.observed_at >= comparison)
    return INASeries(threshold, points, now, sha256(body).hexdigest(), _episode(series, threshold))


def fetch_series(now: Callable[[], datetime], *, anchor: datetime | None = None) -> INASeries:
    """Read one fixed public endpoint with no fallback, redirect or retry."""
    before = _clock(now())
    end = before if anchor is None else _clock(anchor)
    if not timedelta(0) <= before - end <= MAX_AGE:
        raise INASourceHeld("ina_observation_stale_or_missing")
    start = end - EPISODE_LOOKBACK
    deadline = time.monotonic() + READ_TIMEOUT_SECONDS
    body = bytearray()
    try:
        with fetch_with_retry(
            URL, params={"timestart": start.isoformat(), "timeend": end.isoformat(), "format": "json"},
            headers={"Accept": "application/json"}, timeout=READ_TIMEOUT_SECONDS,
            attempts=1, allow_redirects=False, stream=True,
        ) as response:
            if response.status_code != 200:
                raise INASourceHeld("ina_source_status_invalid")
            for part in response.iter_content(8_192):
                if time.monotonic() > deadline or len(body) + len(part) > MAX_RESPONSE_BYTES:
                    raise INASourceHeld("ina_read_limit")
                body.extend(part)
    except requests.RequestException as exc:
        raise INASourceHeld("ina_source_unavailable") from exc
    after = _clock(now())
    if after < before:
        raise INASourceHeld("ina_invalid_clock")
    return parse_series(bytes(body), now=after, start=start, end=end, anchor=anchor)
