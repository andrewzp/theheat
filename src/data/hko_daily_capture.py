"""Collect the completed Observatory station day and its published daily normal."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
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
OBSERVATION_BYTES = 64 * 1024
NORMALS_BYTES = 256 * 1024
LIMITS = Limits(max_requests=2, max_transfer_bytes=400 * 1024, max_decoded_bytes=320 * 1024,
                deadline_seconds=12, max_retries=0, max_redirects=0, max_response_bytes=NORMALS_BYTES)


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
            "baseline": "1991–2020, five-day window centered on this calendar date",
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


def capture_current(*, clock: Callable[[], datetime], get: Callable[[str], Response] | None = None) -> Comparison:
    """Read only yesterday in Hong Kong and the matching official monthly table."""
    start = clock()
    if start.utcoffset() is None:
        raise CaptureHold("hko_capture_clock")
    today = start.astimezone(ZONE).date()
    day = today - timedelta(days=1)
    if get is None:
        get = BoundedTransport(LIMITS, allowed_origins=(OBSERVED_ORIGIN, NORMALS_ORIGIN)).get
    observed_url = f"{DAILY_URL}{day:%Y%m%d}"
    normal_url = f"{NORMALS_URL}{day.month:02d}.htm"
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
    normal = _get(get, normal_url, "text/html", NORMALS_BYTES, "normals")
    normal_at = clock()
    if normal_at.utcoffset() is None or normal_at < observed_at or normal_at.astimezone(ZONE).date() != today:
        raise CaptureHold("hko_capture_clock")
    try:
        high = normal_maxima(normal, day.month)[day.day]
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        reason = str(exc)
        raise CaptureHold(reason if re.fullmatch(r"hko_daily_[a-z_]+", reason)
                          else "hko_normals_payload_unqualified") from None
    if normal_at >= issued + REVIEW_WINDOW:
        raise CaptureHold("hko_review_expired")
    return Comparison(day, issued, low, high, SourceCapture(observed_url, body, observed_at),
                      SourceCapture(normal_url, normal, normal_at))
