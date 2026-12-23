"""Observed recession at Arpae's Gandazzolo Reno gauge, one fixed station."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
import re
from time import monotonic

from src.data._bulletin_http import (
    ARPAE_RENO_SERIES,
    ARPAE_RENO_STATION,
    ARPAE_RIVER_SENSORS,
    ARPAE_RIVER_VARIABLE,
    ARPAE_VARIABLES,
    BulletinReadError,
    fetch_page,
)

PUBLISHER = "Arpae Emilia-Romagna"
STATION_CODE = "13252"
SOURCE_URL = "https://simc.arpae.it/rt_data/"
CATALOGUE_URL = "https://dati.arpae.it/explore/assets/meteo-dati-osservati-recenti/"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
THRESHOLD_CM = 1480
STEP = timedelta(minutes=15)
MAX_AGE = timedelta(hours=12)
LATEST_LIMIT = timedelta(minutes=45)
MINIMUM_SPAN = timedelta(hours=24)
MINIMUM_EXCESS_CM = 50
MAX_ROWS = 385
NO_PHASE = "reno_no_recent_qualifying_recession"
_TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00Z")


class RenoHeld(ValueError):
    """The source failed to prove a current, closed threshold episode."""


@dataclass(frozen=True)
class Reading:
    at: datetime
    cm: int


@dataclass(frozen=True)
class Phase:
    # Contiguous sequence including one observed below-threshold point at each end.
    points: tuple[Reading, ...]
    latest: Reading
    retrieved_at: datetime
    catalogue_sha256: str
    sensors_sha256: str
    series_sha256: str

    @property
    def start(self) -> datetime:
        return self.points[1].at

    @property
    def receded(self) -> datetime:
        return self.points[-1].at

    @property
    def span(self) -> timedelta:
        return self.points[-2].at - self.start

    @property
    def peak_cm(self) -> int:
        return max(point.cm for point in self.points[1:-1])


def utc(now: datetime) -> datetime:
    if now.utcoffset() is None:
        raise RenoHeld("reno_unzoned_clock")
    return now.astimezone(UTC)


def parse_time(value: object) -> datetime:
    if not isinstance(value, str) or not _TIMESTAMP.fullmatch(value):
        raise RenoHeld("reno_timestamp_invalid")
    try:
        result = datetime.fromisoformat(value)
    except ValueError:
        raise RenoHeld("reno_timestamp_invalid") from None
    if result.minute % 15:
        raise RenoHeld("reno_timestamp_invalid")
    return result


def _unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise RenoHeld("reno_ambiguous_json")
    return fields


def _json_rows(data: bytes) -> list[dict]:
    try:
        rows = json.loads(data.decode("utf-8"), parse_float=Decimal, object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise RenoHeld("reno_invalid_json") from None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise RenoHeld("reno_invalid_product")
    return rows


def _stage(value: object) -> int:
    if not isinstance(value, (int, Decimal)) or isinstance(value, bool):
        raise RenoHeld("reno_invalid_stage")
    amount = Decimal(value)
    if not amount.is_finite() or not -20 <= amount <= 40 or amount.as_tuple().exponent not in range(-2, 3):
        raise RenoHeld("reno_invalid_stage")
    return int(amount * 100)


def validate_metadata(variables: bytes, sensors: bytes) -> None:
    try:
        variable, = (row for row in _json_rows(variables) if row.get("id") == ARPAE_RIVER_VARIABLE)
        if (not all(type(variable[key]) is int for key in ("trange_pind", "trange_p1", "trange_p2", "level_t1"))
                or tuple(variable[key] for key in ("bcode", "trange_pind", "trange_p1", "trange_p2", "level_t1",
                                           "level_v1", "level_t2", "level_v2", "unit"))
                != ("B13215", 254, 0, 0, 1, None, None, None, "M")):
            raise RenoHeld("reno_product_changed")
        row, = (row for row in _json_rows(sensors) if row.get("station") == ARPAE_RENO_STATION)
        sensor = row["sensor"]
        if (sensor["code"], sensor["geometry"], sensor["basin"], sensor["subbasin"]) != (
                STATION_CODE, {"type": "Point", "coordinates": [Decimal("11.625126"), Decimal("44.673065")]},
                {"code": "0086", "name": "RENO"}, {"code": "0086", "name": "RENO"}):
            raise RenoHeld("reno_station_changed")
        hydro = sensor["hydroinfo"]
        if (hydro["hydro_zero"], hydro["hydro_zero_validity_date"],
            tuple(_stage(value) for value in hydro["thresholds"])) != (
                Decimal("-1.02"), "1998-12-01T00:00:00Z", (1250, THRESHOLD_CM, 1700)):
            raise RenoHeld("reno_threshold_or_datum_changed")
    except RenoHeld:
        raise
    except (KeyError, TypeError, ValueError):
        raise RenoHeld("reno_metadata_invalid") from None


def _readings(series: bytes, now: datetime) -> tuple[Reading, ...]:
    rows = _json_rows(series)
    if not rows:
        raise RenoHeld("reno_series_empty")
    if len(rows) > MAX_ROWS:
        raise RenoHeld("reno_row_limit")
    points = tuple(Reading(parse_time(row.get("t")), _stage(row.get("v"))) for row in rows)
    if (points[-1].at > now or points[0].at < now - timedelta(days=4)
            or any(b.at - a.at != STEP for a, b in zip(points, points[1:]))):
        raise RenoHeld("reno_series_discontinuous_or_outside_window")
    return points


def qualify_warrant(points: tuple[Reading, ...], latest: Reading, now: datetime) -> None:
    if (len(points) < 3 or len(points) > MAX_ROWS
            or any(b.at - a.at != STEP for a, b in zip(points, points[1:]))
            or not points[0].cm < THRESHOLD_CM or not points[-1].cm < THRESHOLD_CM
            or any(point.cm < THRESHOLD_CM for point in points[1:-1])
            or not points[-1].at <= latest.at <= now
            or latest.cm >= THRESHOLD_CM or (latest.at == points[-1].at and latest != points[-1])
            or now - latest.at > LATEST_LIMIT):
        raise RenoHeld("reno_recent_series_incomplete")
    if (now - points[-1].at > MAX_AGE or points[-2].at - points[1].at < MINIMUM_SPAN
            or max(point.cm for point in points[1:-1]) - THRESHOLD_CM < MINIMUM_EXCESS_CM):
        raise RenoHeld(NO_PHASE)


def _latest_closed_phase(points: tuple[Reading, ...], now: datetime) -> tuple[Reading, ...]:
    if now - points[-1].at > LATEST_LIMIT:
        raise RenoHeld("reno_latest_observation_stale")
    if points[-1].cm >= THRESHOLD_CM:
        raise RenoHeld(NO_PHASE)
    ending = next((i for i in range(len(points) - 2, -1, -1) if points[i].cm >= THRESHOLD_CM), None)
    if ending is None:
        raise RenoHeld(NO_PHASE)
    before = next((i for i in range(ending - 1, -1, -1) if points[i].cm < THRESHOLD_CM), None)
    if before is None:
        raise RenoHeld("reno_onset_outside_window")
    phase = points[before:ending + 2]
    qualify_warrant(phase, points[-1], now)
    return phase


def observed_phase(series: bytes, variables: bytes, sensors: bytes, now: datetime) -> Phase:
    """Interpret the exact retained official bytes, including provenance hashes."""
    now = utc(now)
    points = _readings(series, now)
    phase = _latest_closed_phase(points, now)
    validate_metadata(variables, sensors)
    return Phase(phase, points[-1], now, sha256(variables).hexdigest(), sha256(sensors).hexdigest(),
                 sha256(series).hexdigest())


def fetch_phase(clock: Callable[[], datetime]) -> Phase:
    now = utc(clock())
    start, end = now.date() - timedelta(days=3), now.date() + timedelta(days=1)
    deadline = monotonic() + 12

    def read(url: str, limit_kib: int) -> bytes:
        return fetch_page(url, deadline=deadline, media_type="application/json", limit=limit_kib * 1024)

    try:
        series = read(f"{ARPAE_RENO_SERIES}/{start}/{end}", 32)
        acquired = utc(clock())
        _latest_closed_phase(_readings(series, acquired), acquired)
        variables = read(ARPAE_VARIABLES, 48)
        sensors = read(ARPAE_RIVER_SENSORS, 384)
        final = utc(clock())
        if final < acquired or acquired < now:
            raise RenoHeld("reno_clock_reversed")
    except BulletinReadError as exc:
        raise RenoHeld(f"reno_http_{exc}") from None
    return observed_phase(series, variables, sensors, final)
