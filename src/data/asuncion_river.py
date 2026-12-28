"""Read the MADES daily stage series for the Asunción gauge in Paraguay."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
import time
from typing import Any
from zoneinfo import ZoneInfo

import requests

from src.data._http import fetch_with_retry

STATION_CODE = "2000086218"
STATION_URL = "https://siaguapy.mades.gov.py/historico-datos/12/asuncion"
DATA_URL = "https://siaguapy.mades.gov.py/historico-datos/12/data"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
LOCAL_ZONE = ZoneInfo("America/Asuncion")
MAX_RESPONSE_BYTES = 256 * 1024
MAX_ROWS = 4_000
TIMEOUT_SECONDS = 10
DAILY_LABEL_MS = 86_400_000
COMPARISON_DAYS = 14
# ANNP's 17 June 2026 gauge chart covers the complete annual maxima through
# 2025. Its 1984–2025 maximum is 8.55 m in 1992. The 2026 bar is partial,
# so verify that year onward against the complete observed MADES daily series.
HISTORICAL_ARCHIVE_URL = "https://annp.gov.py/?p=22784"
HISTORICAL_ARCHIVE_SHA256 = "0cbd3acbedd2dc6941068cc40c17a3eaf8e12acd505cf7dd0b505208a2594b09"
HISTORICAL_PEAK_YEAR = 1983
HISTORICAL_PEAK_M = Decimal("9.01")
LATER_ARCHIVE_MAX_M = Decimal("8.55")
LIVE_COMPARISON_START = date(2026, 1, 1)
MILESTONE_MAX_DAYS = 2
_THRESHOLD = re.compile(r"(Alerta|Crítico|Desastre):\s*(\d+(?:\.\d+)?)\s*m")
_THRESHOLD_KEYS = {"Alerta": "alert", "Crítico": "critical", "Desastre": "disaster"}


class AsuncionSourceHeld(ValueError):
    """The exact product could not substantiate the reported gauge stages."""


@dataclass(frozen=True)
class DailyStage:
    day: date
    metres: Decimal


@dataclass(frozen=True)
class HistoricalMilestone:
    first_higher: DailyStage
    previous_max: DailyStage
    series_sha256: str
    historical_peak_crossing: bool = False


@dataclass(frozen=True)
class AsuncionStage:
    retrieved_at: datetime
    recent: tuple[DailyStage, ...]
    disaster_stage_m: Decimal
    # The adjacent dated observations bound the crossing. Neither is an exact crossing time.
    crossing: tuple[DailyStage, DailyStage] | None
    metadata_sha256: str
    data_sha256: str
    historical_milestone: HistoricalMilestone | None = None

    @property
    def latest(self) -> DailyStage:
        return self.recent[-1]

    @property
    def rise_m(self) -> Decimal:
        return self.latest.metres - self.recent[0].metres


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for key, value in pairs:
        if key in fields:
            raise AsuncionSourceHeld("asuncion_duplicate_json_key")
        fields[key] = value
    return fields


def _json_object(payload: bytes | str) -> dict[str, Any]:
    try:
        value = json.loads(payload, parse_float=Decimal, object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise AsuncionSourceHeld("asuncion_invalid_json") from exc
    if not isinstance(value, dict):
        raise AsuncionSourceHeld("asuncion_invalid_json")
    return value


class _StationPage(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.datasets: list[dict[str, Any]] = []
        self.thresholds: dict[str, Decimal] = {}
        self.script: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script" and dict(attrs).get("type") == "application/ld+json":
            self.script = []

    def handle_data(self, data: str) -> None:
        if self.script is not None:
            self.script.append(data)
            return
        match = _THRESHOLD.fullmatch(data.strip())
        if match:
            label, amount = match.groups()
            if label in self.thresholds:
                raise AsuncionSourceHeld("asuncion_duplicate_threshold")
            self.thresholds[label] = _stage(Decimal(amount))

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self.script is not None:
            value = _json_object("".join(self.script))
            if value.get("@type") == "Dataset":
                self.datasets.append(value)
            self.script = None


def _product(html: bytes) -> dict[str, Decimal]:
    page = _StationPage()
    try:
        page.feed(html.decode("utf-8"))
        page.close()
        dataset, = page.datasets
        distribution, = dataset["distribution"]
        measurement, = dataset["variableMeasured"]
        identity = (
            dataset.get("identifier"), dataset.get("url"), dataset.get("license"),
            dataset["publisher"]["alternateName"], distribution["contentUrl"],
            distribution["encodingFormat"], measurement["name"], measurement["unitText"],
        )
    except AsuncionSourceHeld:
        raise
    except (KeyError, ValueError, TypeError) as exc:
        raise AsuncionSourceHeld("asuncion_metadata_invalid") from exc
    expected = (STATION_CODE, STATION_URL, LICENSE_URL, "MADES", DATA_URL,
                "application/json", "Nivel del agua", "m")
    if identity != expected:
        raise AsuncionSourceHeld("asuncion_product_changed")
    return page.thresholds


def _stage(value: Any) -> Decimal:
    if type(value) not in (int, Decimal):
        raise AsuncionSourceHeld("asuncion_invalid_stage")
    height = Decimal(value)
    if not height.is_finite() or not -20 <= height <= 40 or height.as_tuple().exponent not in range(-3, 4):
        raise AsuncionSourceHeld("asuncion_invalid_stage")
    return height


def _label(value: Any) -> date:
    if type(value) is not int or value % DAILY_LABEL_MS:
        raise AsuncionSourceHeld("asuncion_invalid_daily_label")
    try:
        return date(1970, 1, 1) + timedelta(days=value // DAILY_LABEL_MS)
    except OverflowError as exc:
        raise AsuncionSourceHeld("asuncion_invalid_daily_label") from exc


def _utc(now: datetime) -> datetime:
    if now.utcoffset() != timedelta(0):
        raise AsuncionSourceHeld("asuncion_invalid_clock")
    return now.astimezone(UTC)


def _historical_milestone(points: list[tuple[date, Decimal | None]], flood_start: date) -> HistoricalMilestone | None:
    recent_day, recent_height = points[-1]
    if recent_height is None or recent_height <= LATER_ARCHIVE_MAX_M:
        return None
    elapsed = (recent_day - LIVE_COMPARISON_START).days
    if not 0 < elapsed < len(points):
        return None
    comparisons = points[-elapsed - 1:]
    series = tuple(DailyStage(day, height) for day, height in comparisons if height is not None)
    if len(series) != len(comparisons):
        return None
    previous = max(series[:-1], key=lambda row: (row.metres, row.day))
    if recent_height <= previous.metres:
        return None
    first = next(row for row in series if row.metres > LATER_ARCHIVE_MAX_M)
    historical_peak_crossing = False
    if first.day < flood_start or (recent_day - first.day).days > MILESTONE_MAX_DAYS:
        if recent_height <= HISTORICAL_PEAK_M:
            return None
        first = next(row for row in series if row.metres > HISTORICAL_PEAK_M)
        if first.day < flood_start or (recent_day - first.day).days > MILESTONE_MAX_DAYS:
            return None
        historical_peak_crossing = True
    # The strict date order above anchors the first day automatically. Compare
    # the numerical observations, so a new empty day or decimal spelling does
    # not invalidate the source proof before the next actual observation.
    encoded = "".join(f"{row.day.isoformat()} {row.metres.normalize():f}\n" for row in series).encode("ascii")
    return HistoricalMilestone(first, previous, sha256(encoded).hexdigest(), historical_peak_crossing)


def parse_stage(html: bytes, body: bytes, *, now: datetime) -> AsuncionStage:
    now = _utc(now)
    if not (0 < len(html) <= MAX_RESPONSE_BYTES and 0 < len(body) <= MAX_RESPONSE_BYTES):
        raise AsuncionSourceHeld("asuncion_payload_size")
    visible = _product(html)
    data = _json_object(body)
    if data.get("measurement_method") != "manual" or data.get("has_q") is not False:
        raise AsuncionSourceHeld("asuncion_product_changed")
    thresholds = {label: _stage(data.get(key)) for label, key in _THRESHOLD_KEYS.items()}
    alert, critical, disaster = (thresholds[label] for label in _THRESHOLD_KEYS)
    if thresholds != visible or not 0 < alert < critical < disaster:
        raise AsuncionSourceHeld("asuncion_threshold_changed")

    rows = data.get("series_data")
    if not isinstance(rows, list) or not COMPARISON_DAYS + 1 <= len(rows) <= MAX_ROWS:
        raise AsuncionSourceHeld("asuncion_invalid_daily_series")
    points: list[tuple[date, Decimal | None]] = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise AsuncionSourceHeld("asuncion_invalid_daily_series")
        day, height = _label(row[0]), None if row[1] is None else _stage(row[1])
        if points and day - points[-1][0] != timedelta(days=1):
            raise AsuncionSourceHeld("asuncion_missing_or_conflicting_date")
        points.append((day, height))
    local_today = now.astimezone(LOCAL_ZONE).date()
    # The published daily chart can add today's empty slot before the reading.
    # Keep the original bytes and require a complete window ending on the last measurement.
    if points[-1] == (local_today, None):
        points.pop()
    age = (local_today - points[-1][0]).days
    if not 0 <= age <= 1:
        raise AsuncionSourceHeld("asuncion_stale_or_future")
    recent = tuple(DailyStage(day, value) for day, value in points[-(COMPARISON_DAYS + 1):] if value is not None)
    if len(recent) != COMPARISON_DAYS + 1:
        raise AsuncionSourceHeld("asuncion_recent_stage_missing")

    crossing = None
    for left, right in zip(reversed(points[:-1]), reversed(points[1:])):
        before, after = left[1], right[1]
        if before is None or after is None or after < disaster:
            break
        if before < disaster:
            crossing = DailyStage(left[0], before), DailyStage(right[0], after)
            break
    milestone = _historical_milestone(points, crossing[1].day) if crossing is not None else None
    return AsuncionStage(now, recent, disaster, crossing, sha256(html).hexdigest(), sha256(body).hexdigest(), milestone)


def _read(url: str, content_type: str) -> bytes:
    deadline = time.monotonic() + TIMEOUT_SECONDS
    body = bytearray()
    try:
        with fetch_with_retry(url, headers={"Accept": content_type}, timeout=TIMEOUT_SECONDS,
                              attempts=1, allow_redirects=False, stream=True) as response:
            if (response.status_code != 200
                    or response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != content_type):
                raise AsuncionSourceHeld("asuncion_response_invalid")
            for part in response.iter_content(8_192):
                if time.monotonic() > deadline or len(body) + len(part) > MAX_RESPONSE_BYTES:
                    raise AsuncionSourceHeld("asuncion_read_limit")
                body.extend(part)
    except requests.RequestException as exc:
        raise AsuncionSourceHeld("asuncion_source_unavailable") from exc
    return bytes(body)


def fetch_stage(now: Callable[[], datetime]) -> AsuncionStage:
    """Read two bounded, fixed public responses. No fallback or model call."""
    start = _utc(now())
    descriptor = _read(STATION_URL, "text/html")
    _product(descriptor)
    body = _read(DATA_URL, "application/json")
    end = _utc(now())
    if end < start:
        raise AsuncionSourceHeld("asuncion_invalid_clock")
    return parse_stage(descriptor, body, now=end)
