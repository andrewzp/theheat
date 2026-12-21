"""Collect one completed observation hour from five named French coastal stations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import importlib
from math import asin, cos, isclose, isfinite, radians, sin, sqrt
from time import monotonic
from typing import Any
import re
from xml.etree import ElementTree

from src.data import _bulletin_http as http

SOURCE = "wis2_french_synop"
FLAG = "THEHEAT_WIS2_FRENCH_SYNOP_ENABLED"
STATIONS = {
    "07100": ("Ouessant", 48.473333, -5.057),
    "07203": ("Île de Groix", 47.652333, -3.502333),
    "07314": ("Chassiron", 46.046833, -1.411667),
    "07503": ("Biscarrosse", 44.431667, -1.2475),
    "07600": ("Socoa", 43.3945, -1.6865),
}
SETTLE = timedelta(minutes=15)
MAX_CLOCK_AGE = timedelta(minutes=90)
COLLECTION_SECONDS = 24
MIN_GUST_MPS = 25.0
MIN_STATIONS = 3
MIN_SPAN_KM = 250


class SynopHold(ValueError):
    """The weather capture could not be qualified."""


@dataclass(frozen=True)
class Gust:
    station_id: str
    observed_at: datetime
    gust10_mps: float
    gust60_mps: float
    url: str
    digest: str


@dataclass(frozen=True)
class Capture:
    observed_at: datetime
    observations: tuple[Gust, ...]
    holds: dict[str, str]


def observation_hour(now: datetime) -> datetime:
    if now.utcoffset() is None:
        raise SynopHold("naive_observation_clock")
    settled = now.astimezone(UTC) - SETTLE
    return settled.replace(minute=0, second=0, microsecond=0)


def _read_object(station: str, hour: datetime, now: datetime, deadline: float) -> tuple[str, int, str]:
    key = f"{http.WIS2_FRENCH_PREFIX}{station}_{hour:%Y%m%dT%H0000}"
    xml = http.fetch_page(http.WIS2_BUCKET, deadline=deadline, media_type="application/xml", limit=8192,
                          params={"list-type": "2", "prefix": key, "max-keys": "3"})
    if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
        raise SynopHold("invalid_cache_listing")
    try:
        root = ElementTree.fromstring(xml)
        namespace = "{http://s3.amazonaws.com/doc/2006-03-01/}"
        objects = root.findall(namespace + "Contents")
        if (root.tag != namespace + "ListBucketResult"
                or root.findtext(namespace + "Name") != "wis2globalcache"
                or root.findtext(namespace + "Prefix") != key
                or root.findtext(namespace + "KeyCount") != str(len(objects))
                or root.findtext(namespace + "MaxKeys") != "3"):
            raise SynopHold("invalid_cache_listing")
        if root.findtext(namespace + "IsTruncated") != "false" or len(objects) > 1:
            raise SynopHold("ambiguous_object_revision")
        if not objects:
            raise SynopHold("observation_object_missing")
        item = objects[0]
        filename = key + ".bufr4"
        modified = datetime.fromisoformat(item.findtext(namespace + "LastModified") or "")
        size = int(item.findtext(namespace + "Size") or "")
        etag = item.findtext(namespace + "ETag") or ""
        if (item.findtext(namespace + "Key") != filename or modified.utcoffset() is None
                or not hour <= modified <= now or not 21 <= size <= 2048 or not re.fullmatch(r'"[0-9a-f]{32}"', etag)):
            raise SynopHold("invalid_observation_object")
    except SynopHold:
        raise
    except (ElementTree.ParseError, TypeError, ValueError, OverflowError) as exc:
        raise SynopHold("invalid_cache_listing") from exc
    return http.WIS2_BUCKET + filename, size, etag


def _gust_windows(ec: Any, handle: Any) -> dict[int, float]:
    iterator = ec.codes_bufr_keys_iterator_new(handle)
    gust_period = last_key = ""
    windows: dict[int, float] = {}
    try:
        while ec.codes_bufr_keys_iterator_next(iterator):
            key = ec.codes_bufr_keys_iterator_get_name(iterator)
            if key.endswith("#maximumWindGustDirection"):
                gust_period = last_key if last_key.endswith("#timePeriod") else ""
            elif key.endswith("#maximumWindGustSpeed") and not ec.codes_is_missing(handle, key):
                if (not last_key.endswith("#maximumWindGustDirection") or not gust_period
                        or ec.codes_is_missing(handle, gust_period)
                        or ec.codes_get(handle, gust_period + "->code") != "004025"
                        or ec.codes_get(handle, key + "->code") != "011041"
                        or ec.codes_get(handle, key + "->units") != "m/s"):
                    raise SynopHold("gust_window_unverified")
                minutes = ec.codes_get(handle, gust_period)
                velocity = ec.codes_get(handle, key)
                if minutes not in (-10, -60) or minutes in windows or not isfinite(velocity) or not 0 <= velocity <= 100:
                    raise SynopHold("gust_window_unverified")
                windows[minutes] = round(velocity, 1)
                gust_period = ""
            last_key = key
    finally:
        ec.codes_bufr_keys_iterator_delete(iterator)
    if set(windows) != {-10, -60} or windows[-60] < windows[-10]:
        raise SynopHold("gust_window_unverified")
    return windows


def _decode(ec: Any, message: bytes, station: str, hour: datetime, url: str) -> Gust:
    if (not 21 <= len(message) <= 2048 or not message.startswith(b"BUFR") or not message.endswith(b"7777")
            or int.from_bytes(message[4:7], "big") != len(message)):
        raise SynopHold("invalid_bufr_frame")
    handle = ec.codes_new_from_message(message)
    try:
        fields = ("edition", "numberOfSubsets", "dataCategory", "bufrHeaderCentre")
        if tuple(ec.codes_get(handle, field) for field in fields) != (4, 1, 0, 85):
            raise SynopHold("unexpected_bufr_product")
        if ec.codes_get(handle, "updateSequenceNumber") != 0:
            raise SynopHold("revised_weather_message")
        ec.codes_set(handle, "unpack", 1)
        origin = tuple(ec.codes_get(handle, key) for key in
                       ("wigosIdentifierSeries", "wigosIssuerOfIdentifier", "wigosIssueNumber",
                        "wigosLocalIdentifierCharacter"))
        observed = datetime(*(ec.codes_get(handle, key) for key in
                              ("year", "month", "day", "hour", "minute")), tzinfo=UTC)
        coords = tuple(ec.codes_get(handle, key) for key in ("latitude", "longitude"))
        if (origin != (0, 20000, 0, station) or observed != hour
                or not all(isclose(a, b, abs_tol=0.001)
                           for a, b in zip(coords, STATIONS[station][1:], strict=True))):
            raise SynopHold("station_or_clock_mismatch")
        windows = _gust_windows(ec, handle)
        return Gust(station, observed, windows[-10], windows[-60], url, sha256(message).hexdigest())
    finally:
        ec.codes_release(handle)


def fetch_hour(now: datetime, *, hour: datetime | None = None) -> Capture:
    latest = observation_hour(now)
    if hour is None:
        hour = latest
    if (hour.utcoffset() != timedelta() or hour != hour.replace(minute=0, second=0, microsecond=0)
            or not SETTLE <= now - hour <= MAX_CLOCK_AGE):
        raise SynopHold("weather_hour_stale_or_incomplete")
    try:
        ec = importlib.import_module("eccodes")
    except (ImportError, OSError, RuntimeError) as exc:
        raise SynopHold("weather_decoder_unavailable") from exc
    deadline = monotonic() + COLLECTION_SECONDS
    rows: list[Gust] = []
    holds: dict[str, str] = {}
    for station in STATIONS:
        try:
            url, size, etag = _read_object(station, hour, now, deadline)
            message = http.fetch_page(url, deadline=deadline, media_type="application/octet-stream", limit=2048,
                                      params={"etag": etag})
            if len(message) != size:
                raise SynopHold("object_size_changed")
            rows.append(_decode(ec, message, station, hour, url))
        except SynopHold as exc:
            holds[station] = str(exc)
        except http.BulletinReadError as exc:
            holds[station] = "weather_read_limit" if str(exc) == "limit" else "weather_read_unavailable"
        except (ec.CodesInternalError, ValueError, OverflowError):
            holds[station] = "invalid_weather_message"
    return Capture(hour, tuple(rows), holds)


def cluster(capture: Capture, now: datetime) -> tuple[tuple[Gust, ...], int]:
    """Use same-hour, one-hour peaks from at least three distinct stations."""
    if (now.utcoffset() is None or not timedelta() <= now - capture.observed_at <= MAX_CLOCK_AGE
            or any(row.observed_at != capture.observed_at for row in capture.observations)
            or len({row.station_id for row in capture.observations}) != len(capture.observations)):
        return (), 0
    strong = tuple(row for row in capture.observations if row.gust60_mps >= MIN_GUST_MPS)
    if len(strong) < MIN_STATIONS:
        return (), 0
    coords = [tuple(map(radians, STATIONS[row.station_id][1:])) for row in strong]
    span = max(
        6371.0088 * 2 * asin(sqrt(sin((a - c) / 2)**2 + cos(a) * cos(c) * sin((b - d) / 2)**2))
        for index, (a, b) in enumerate(coords) for c, d in coords[index + 1:]
    )
    return (strong, int(span)) if span >= MIN_SPAN_KM else ((), 0)
