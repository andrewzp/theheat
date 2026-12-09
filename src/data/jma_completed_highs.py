"""Observed calendar-month station highs in JMA's completed-day CSV."""
from __future__ import annotations

import csv
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import re
from zoneinfo import ZoneInfo

from src.commands.schema import utc_text
from src.data.bounded_http import BoundedTransport, Limits, Response, TransportOutcome, TransportStop

SOURCE_KEY = "jma_completed_highs"
FLAG = "THEHEAT_JMA_COMPLETED_HIGHS"
ORIGIN = "https://www.data.jma.go.jp"
ZONE = ZoneInfo("Asia/Tokyo")
MAX_BYTES = 400_000
MAX_ROWS = 2000
LIMITS = Limits(max_requests=1, max_transfer_bytes=450_000, max_decoded_bytes=MAX_BYTES,
                deadline_seconds=12, max_retries=0, max_redirects=0, max_response_bytes=MAX_BYTES)
_COLUMNS = {
    0: "観測所番号", 1: "都道府県", 2: "地点", 4: "観測時刻(年)", 5: "観測時刻(月)",
    6: "観測時刻(日)", 7: "観測時刻(時)", 8: "観測時刻(分)",
    18: "極値更新", 19: "10年未満での極値更新", 36: "統計開始年",
}


class CaptureHold(ValueError):
    """Fixed source refusal safe for an ordinary run record."""


def source_url(day: date) -> str:
    return f"{ORIGIN}/stats/data/mdrr/tem_rct/alltable/mxtemsadext{day:%m%d}.csv"


def _check_header(header: list[str], day: date) -> None:
    today = f"{day.day}日の最高気温"
    previous = f"{(day - timedelta(days=1)).day}日までの{day.month}月の1位の値"
    required = _COLUMNS | {
        9: today + "(℃)", 10: today + "の品質情報",
        11: today + "起時（時）", 12: today + "起時（分）", 13: today + "起時の品質情報",
        31: previous, 32: previous + "の品質情報", 33: previous + "の起日（年）",
        34: previous + "の起日（月）", 35: previous + "の起日（日）",
    }
    if len(header) != 37 or any(header[index] != label for index, label in required.items()):
        raise CaptureHold("jma_daily_highs_header")


def _temperature(value: str) -> Decimal:
    if not re.fullmatch(r"-?[0-9]{1,2}\.[0-9]", value):
        raise CaptureHold("jma_daily_highs_temperature")
    return Decimal(value)


def _name(value: str) -> str:
    if not 1 <= len(value) <= 100 or any(not char.isprintable() for char in value):
        raise CaptureHold("jma_daily_highs_identity")
    return value


def _record(row: list[str], day: date, maximum: Decimal) -> tuple[Decimal, dict]:
    prior = _temperature(row[31])
    prior_day = date(*(int(value) for value in row[33:36]))
    first_year = int(row[36])
    if prior_day.month != day.month or prior_day >= day or not 1800 <= first_year <= prior_day.year:
        raise CaptureHold("jma_daily_highs_prior_date")
    delta = maximum - prior
    if delta < 0:
        raise CaptureHold("jma_daily_highs_record_disagreement")
    return delta, dict(station_id=row[0], prefecture=_name(row[1]), station=_name(row[2]),
                       high_c=str(maximum), prior_high_c=str(prior), difference_c=str(delta),
                       prior_day=prior_day.isoformat(), first_year=first_year)


def parse(raw: bytes, *, day: date) -> dict:
    """Count only marked records whose current and prior values have normal quality."""
    if not 0 < len(raw) <= MAX_BYTES or not raw.endswith(b"\r\n"):
        raise CaptureHold("jma_daily_highs_size_or_truncation")
    stations: set[str] = set()
    observed = exceeded = tied = held = 0
    leaders: list[tuple[Decimal, Decimal, str, dict]] = []
    try:
        rows = csv.reader(StringIO(raw.decode("cp932"), newline=""), strict=True)
        _check_header(next(rows), day)
        expected_day = [f"{day.year:04}", f"{day.month:02}", f"{day.day:02}", "", ""]
        for row in rows:
            if len(stations) >= MAX_ROWS or len(row) != 37 or row[4:9] != expected_day:
                raise CaptureHold("jma_daily_highs_row_or_day")
            if not re.fullmatch(r"[0-9]{5}", row[0]) or row[0] in stations:
                raise CaptureHold("jma_daily_highs_station_conflict")
            stations.add(row[0])
            marked = row[18] in {str(day.month), "13"}
            if row[18] and not marked:
                raise CaptureHold("jma_daily_highs_record_period")
            if row[10] != "8":
                held += int(marked)
                continue
            maximum = _temperature(row[9])
            observed += 1
            if not marked:
                continue
            if row[19] != "0" or row[32] != "8":
                held += 1
                continue
            delta, record = _record(row, day, maximum)
            if delta == 0:
                tied += 1
            else:
                exceeded += 1
                leaders.append((delta, maximum, row[0], record))
    except CaptureHold:
        raise
    except (UnicodeError, StopIteration, csv.Error, ValueError) as exc:
        raise CaptureHold("jma_daily_highs_unreadable") from exc
    if not observed:
        raise CaptureHold("jma_daily_highs_no_normal_observations")
    leader = max(leaders, key=lambda item: (item[0], item[1], -int(item[2])))[3] if leaders else None
    return dict(day=day.isoformat(), timezone=ZONE.key, station_rows=len(stations), normal_observations=observed,
                records_broken=exceeded, records_tied=tied, held_marked_records=held, leader=leader)


def capture_current(*, clock: Callable[[], datetime], get: Callable[[str], Response] | None = None) -> tuple[bytes, dict]:
    before = clock()
    local_today = before.astimezone(ZONE).date()
    day = local_today - timedelta(days=1)
    url = source_url(day)
    read = get or BoundedTransport(LIMITS, allowed_origins=(ORIGIN,)).get
    try:
        response = read(url)
    except TransportStop as stop:
        raise CaptureHold(f"jma_daily_highs_{stop.reason}") from None
    except TransportOutcome as failure:
        raise CaptureHold(f"jma_daily_highs_{failure.outcome}") from None
    after = clock()
    if after < before or after.astimezone(ZONE).date() != local_today:
        raise CaptureHold("jma_daily_highs_capture_clock")
    mime = response.headers.get("content-type", "").partition(";")[0].strip().lower()
    if response.status != 200 or response.url != url or response.final_url != url or mime != "text/csv":
        raise CaptureHold("jma_daily_highs_unqualified_response")
    evidence = parse(response.body, day=day)
    evidence.update(url=url, sha256=sha256(response.body).hexdigest(), retrieved_at=utc_text(after))
    return response.body, evidence
