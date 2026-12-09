"""Collect the completed Observatory station day and its published daily normal."""
from __future__ import annotations

from collections.abc import Callable
import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from io import StringIO
import re
from zoneinfo import ZoneInfo

from src.commands.hko_daily_generation import completed_day_low, normal_maxima
from src.commands.schema import utc_text
from src.data.bounded_http import BoundedTransport, Limits, Response, TransportOutcome, TransportStop

SOURCE_KEY = "hko_daily_comparison"
FLAG = "THEHEAT_HKO_DAILY_COMPARISON"
ZONE = ZoneInfo("Asia/Hong_Kong")
REVIEW_WINDOW = timedelta(hours=36)
OBSERVED_ORIGIN = "https://data.weather.gov.hk"
NORMALS_ORIGIN = "https://www.weather.gov.hk"
DAILY_URL = f"{OBSERVED_ORIGIN}/weatherAPI/opendata/opendata.php?dataType=RYES&lang=en&date="
NORMALS_URL = f"{NORMALS_ORIGIN}/en/cis/normal/1991_2020/dnormal"
OPEN_MAXIMA_URL = f"{OBSERVED_ORIGIN}/weatherAPI/opendata/opendata.php?dataType=CLMMAXT&rformat=csv&station=HKO"
PUBLISHED_BASELINE = "1991–2020, five-day window centered on this calendar date"
OPEN_BASELINE = "1991–2020, five-day daily maximum average derived from HKO open data"
OPEN_CREDIT = "Hong Kong SAR Government / Hong Kong Observatory via DATA.GOV.HK"
OBSERVATION_BYTES = 64 * 1024
NORMALS_BYTES = 256 * 1024
OPEN_MAXIMA_BYTES = 1024 * 1024
LIMITS = Limits(max_requests=2, max_transfer_bytes=1200 * 1024,
                max_decoded_bytes=OPEN_MAXIMA_BYTES + OBSERVATION_BYTES,
                deadline_seconds=12, max_retries=0, max_redirects=0, max_response_bytes=OPEN_MAXIMA_BYTES)


class CaptureHold(ValueError):
    """A fixed explanation safe to save in the collector log or dashboard."""


@dataclass(frozen=True)
class SourceCapture:
    url: str
    body: bytes
    retrieved_at: datetime

    def evidence(self) -> dict[str, str]:
        return {"url": self.url, "sha256": sha256(self.body).hexdigest(),
                "retrieved_at": utc_text(self.retrieved_at)}


@dataclass(frozen=True)
class Comparison:
    day: date
    issued_at: datetime
    low: Decimal
    normal_high: Decimal
    observation: SourceCapture
    normals: SourceCapture

    def review_evidence(self) -> dict:
        difference = self.low - self.normal_high
        return {
            "station": "Hong Kong Observatory", "day": self.day.isoformat(), "timezone": ZONE.key,
            "observed_low_c": str(self.low), "normal_daily_max_c": str(self.normal_high),
            "difference_c": str(difference), "provisional": True,
            "baseline": OPEN_BASELINE if self.normals.url == OPEN_MAXIMA_URL else PUBLISHED_BASELINE,
            "bulletin_at": utc_text(self.issued_at), "review_until": utc_text(self.issued_at + REVIEW_WINDOW),
            "status": "available_for_review" if difference > 0 else "no_warm_low_comparison",
            "observed_source": self.observation.evidence(), "normal_source": self.normals.evidence(),
        }


def _get(get: Callable[[str], Response], url: str, mime: str, size: int, stage: str) -> bytes:
    try:
        result = get(url)
    except TransportStop as exc:
        raise CaptureHold(f"hko_{stage}_{exc.reason}") from None
    except TransportOutcome as exc:
        raise CaptureHold(f"hko_{stage}_{exc.outcome}") from None
    content_type = result.headers.get("content-type", "").partition(";")[0].strip().lower()
    if result.status != 200 or result.url != url or result.final_url != url or content_type != mime:
        raise CaptureHold(f"hko_{stage}_response_unqualified")
    if not 0 < len(result.body) <= size:
        raise CaptureHold(f"hko_{stage}_response_size")
    return result.body


def open_daily_maximum(raw: bytes, day: date) -> Decimal:
    """Calculate the station mean of the five-day windows centered in 1991–2020."""
    if not 0 < len(raw) <= OPEN_MAXIMA_BYTES:
        raise CaptureHold("hko_normals_response_size")
    try:
        rows = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        next(rows)
        if next(rows) != ["Daily Maximum Temperature (°C) at the Hong Kong Observatory"]:
            raise CaptureHold("hko_archive_station")
        if next(rows) != ["年/Year", "月/Month", "日/Day", "數值/Value", "數據完整性/data Completeness"]:
            raise CaptureHold("hko_archive_columns")
        first, last = date(1990, 12, 30), date(2021, 1, 2)
        archive_years = {str(year) for year in range(first.year, last.year + 1)}
        maxima: dict[date, Decimal] = {}
        for row in rows:
            if not row or row[0] not in archive_years:
                continue
            year, month, number = map(int, row[:3])
            measured_day = date(year, month, number)
            if not first <= measured_day <= last:
                continue
            if (measured_day in maxima or len(row) != 5 or row[4] != "C"
                    or not re.fullmatch(r"-?\d{1,2}\.\d", row[3])):
                raise CaptureHold("hko_archive_incomplete")
            value = Decimal(row[3])
            if not -20 <= value <= 55:
                raise CaptureHold("hko_archive_temperature")
            maxima[measured_day] = value
        if len(maxima) != (last - first).days + 1:
            raise CaptureHold("hko_archive_incomplete")
    except CaptureHold:
        raise
    except (ValueError, StopIteration, csv.Error) as exc:
        raise CaptureHold("hko_archive_invalid") from exc
    values: list[Decimal] = []
    for year in range(1991, 2021):
        try:
            center = day.replace(year=year)
        except ValueError:  # February 29 uses the leap years in the baseline.
            continue
        values.extend(maxima[center + timedelta(days=offset)] for offset in range(-2, 3))
    return (sum(values, Decimal(0)) / len(values)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def reference_maximum(body: bytes, day: date, url: str) -> Decimal:
    if url == OPEN_MAXIMA_URL:
        return open_daily_maximum(body, day)
    if url == f"{NORMALS_URL}{day.month:02d}.htm":
        return normal_maxima(body, day.month)[day.day]
    raise CaptureHold("hko_normals_url")


def capture_current(*, clock: Callable[[], datetime], get: Callable[[str], Response] | None = None) -> Comparison:
    """Read yesterday's observation and the baseline archive from the open-data host."""
    start = clock()
    if start.utcoffset() is None:
        raise CaptureHold("hko_capture_clock")
    today = start.astimezone(ZONE).date()
    day = today - timedelta(days=1)
    if get is None:
        get = BoundedTransport(LIMITS, allowed_origins=(OBSERVED_ORIGIN,)).get
    observed_url = f"{DAILY_URL}{day:%Y%m%d}"
    body = _get(get, observed_url, "application/json", OBSERVATION_BYTES, "observation")
    observed_at = clock()
    if observed_at.utcoffset() is None or observed_at < start or observed_at.astimezone(ZONE).date() != today:
        raise CaptureHold("hko_capture_clock")
    try:
        low, issued = completed_day_low(body, day=day, retrieved_at=observed_at)
    except (ValueError, TypeError, RecursionError) as exc:
        reason = str(exc)
        raise CaptureHold(reason if re.fullmatch(r"hko_daily_[a-z_]+", reason)
                          else "hko_observation_payload_unqualified") from None
    normal = _get(get, OPEN_MAXIMA_URL, "text/csv", OPEN_MAXIMA_BYTES, "normals")
    normal_at = clock()
    if normal_at.utcoffset() is None or normal_at < observed_at or normal_at.astimezone(ZONE).date() != today:
        raise CaptureHold("hko_capture_clock")
    high = open_daily_maximum(normal, day)
    after_parse = clock()
    if after_parse.utcoffset() is None or after_parse < normal_at or after_parse.astimezone(ZONE).date() != today:
        raise CaptureHold("hko_capture_clock")
    if after_parse >= issued + REVIEW_WINDOW:
        raise CaptureHold("hko_review_expired")
    return Comparison(day, issued, low, high, SourceCapture(observed_url, body, observed_at),
                      SourceCapture(OPEN_MAXIMA_URL, normal, normal_at))
