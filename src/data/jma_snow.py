"""Completed snowfall records from JMA's dated 24- and 72-hour bulletins."""

import csv
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
import hashlib
import io
import json
import re
from time import monotonic
from zoneinfo import ZoneInfo

from src.data import _bulletin_http as http

LOCAL = ZoneInfo("Asia/Tokyo")
MAX_AGE = timedelta(hours=36)
WINDOWS = (24, 72)
_STATION_ID = re.compile(r"[0-9]{5}")
_ENGLISH_NAME = re.compile(r"[A-Za-z][A-Za-z .'-]{0,38}")
_ANNUAL_EXTREME_UPDATE = "13"  # JMA's CSV flag takes precedence over a monthly update.
_COLUMNS_START = ["観測所番号", "都道府県", "地点", "国際地点番号"]
_COLUMNS_END = ["極値更新", "10年未満での極値更新", "昨冬までの観測史上1位の値(cm)",
                "昨冬までの観測史上1位の値の品質情報", "昨冬までの観測史上1位の値の年",
                "昨冬までの観測史上1位の値の月", "昨冬までの観測史上1位の値の日"]


class SnowHeld(ValueError):
    """The bulletin does not establish a qualified observed record."""


class SnowDayStillOpen(SnowHeld):
    """The dated file still carries the publisher's in-progress clock."""


@dataclass(frozen=True)
class Record:
    station_id: str
    station_name: str
    report_day: date
    ended_at: datetime
    snowfall_cm: int
    previous_cm: int
    previous_day: date
    since_year: int
    bulletin_sha256: str
    catalog_sha256: str
    window_hours: int = 24

    @property
    def url(self) -> str:
        return bulletin_url(self.report_day, window_hours=self.window_hours)


def valid_window(window_hours: object) -> bool:
    return type(window_hours) is int and window_hours in WINDOWS


def bulletin_url(day: date, *, window_hours: int = 24) -> str:
    if not valid_window(window_hours):
        raise SnowHeld("jma_snow_window_invalid")
    return f"{http.JMA_SNOW_BASE}/snd{window_hours}h{day:%m%d}.csv"


def _integer(raw: str, *, digits: int) -> int:
    if not re.fullmatch(r"[0-9]{1," + str(digits) + r"}", raw):
        raise SnowHeld("jma_snow_row_invalid")
    return int(raw)


def record_qualifies(day: date, end: datetime, amount: int, prior: int, prior_day: date, since: int) -> bool:
    if any(type(value) is not int for value in (amount, prior, since)):
        return False
    midnight = datetime.combine(day, time(), LOCAL)
    return (
        midnight + timedelta(hours=1) <= end <= midnight + timedelta(days=1)
        and end.minute == end.second == end.microsecond == 0
        and end.utcoffset() == timedelta(hours=9)
        and 30 <= amount <= 250 and 10 <= prior < amount
        and amount - prior >= 10 and 4 * amount >= 5 * prior
        and prior_day.month == day.month and since <= prior_day.year < day.year
        and 1900 <= since <= day.year - 10
    )


def _header(day: date, clock: str) -> list[str]:
    prefix = f"{day.day}日の最大値"
    return [
        *_COLUMNS_START, *(f"{clock}({part})" for part in "年月日時分"),
        "現在値(cm)", "現在値の品質情報", f"{prefix}(cm)", f"{prefix}の品質情報",
        f"{prefix}起時（時）(まで)", f"{prefix}起時（分）(まで)", f"{prefix}起時(まで)の品質情報",
        *_COLUMNS_END, f"昨冬までの{day.month}月の1位の値(cm)", f"昨冬までの{day.month}月の1位の値の品質情報",
        f"昨冬までの{day.month}月の1位の値の年", f"昨冬までの{day.month}月の1位の値の月",
        f"昨冬までの{day.month}月の1位の値の日", "統計開始年",
    ]


def _rows(payload: bytes, day: date) -> list[tuple[list[str], datetime, int, int, date, int]]:
    try:
        fields, *rows = list(csv.reader(io.StringIO(payload.decode("cp932"), newline=""), strict=True))
    except (ValueError, csv.Error) as exc:
        raise SnowHeld("jma_snow_csv_invalid") from exc
    if fields not in (_header(day, "観測時刻"), _header(day, "現在時刻")) or not 1 <= len(rows) <= 700:
        raise SnowHeld("jma_snow_schema_changed")
    today_header = fields[4] == "現在時刻(年)"
    expected_date = day.strftime("%Y %m %d").split()
    allowed_clocks = (["24", "00"],) if today_header else (["", ""], ["24", "00"])
    if today_header:
        clock = rows[0][7:9]
        if (len(clock) == 2 and re.fullmatch(r"(?:[01][0-9]|2[0-3])", clock[0]) and clock[1] == "00"
                and all(len(row) == len(fields) and row[4:7] == expected_date and row[7:9] == clock for row in rows)):
            raise SnowDayStillOpen("jma_snow_incomplete_or_wrong_day")
    known_ids: set[str] = set()
    values = []
    for row in rows:
        if len(row) != len(fields) or row[4:7] != expected_date or row[7:9] not in allowed_clocks:
            raise SnowHeld("jma_snow_incomplete_or_wrong_day")
        if not _STATION_ID.fullmatch(row[0]) or row[0] in known_ids:
            raise SnowHeld("jma_snow_station_identity_invalid")
        known_ids.add(row[0])
        flag = row[16]
        if flag not in (str(day.month), _ANNUAL_EXTREME_UPDATE) or (
            row[17], row[12], row[15], row[24]
        ) != ("0", "8", "8", "8"):
            continue
        try:
            hour = _integer(row[13], digits=2)
            if not 1 <= hour <= 24 or row[14] != "00":
                continue
            ended = datetime.combine(day, time(), LOCAL) + timedelta(hours=hour)
            amount = _integer(row[11], digits=3)
            prior = _integer(row[23], digits=3)
            prior_day = date.fromisoformat("-".join(row[25:28]))
            since = _integer(row[28], digits=4)
            if flag == _ANNUAL_EXTREME_UPDATE:
                # This flag still has to agree with both historical comparators.
                annual = _integer(row[18], digits=3)
                annual_day = date.fromisoformat("-".join(row[20:23]))
                winter_start_year = day.year if day.month >= 8 else day.year - 1
                winter_start = date(winter_start_year, 8, 1)
                if (row[19] != "8" or not prior <= annual <= amount
                        or annual_day.year < since or annual_day >= winter_start
                        or (annual_day.month == day.month and annual != prior)):
                    continue
        except (ValueError, OverflowError):
            continue
        if record_qualifies(day, ended, amount, prior, prior_day, since):
            values.append((row, ended, amount, prior, prior_day, since))
    return values


def _catalog_object(payload: bytes) -> dict:
    def unique(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise SnowHeld("jma_snow_catalog_invalid")
        return value

    try:
        result = json.loads(payload, object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise SnowHeld("jma_snow_catalog_invalid") from exc
    if not isinstance(result, dict) or len(result) > 3000:
        raise SnowHeld("jma_snow_catalog_invalid")
    return result


def _qualified(bulletin: bytes, catalog: bytes, rows, *, window_hours: int = 24) -> list[Record]:
    if not valid_window(window_hours):
        raise SnowHeld("jma_snow_window_invalid")
    roster = _catalog_object(catalog)
    catalog_hash, bulletin_hash = hashlib.sha256(catalog).hexdigest(), hashlib.sha256(bulletin).hexdigest()
    records = []
    for row, ended, amount, prior, prior_day, since in rows:
        station = roster.get(row[0])
        name = station.get("enName") if isinstance(station, dict) else None
        if (not isinstance(name, str) or not _ENGLISH_NAME.fullmatch(name)
                or station.get("kjName") != row[2].split("（", 1)[0]
                or sum(isinstance(entry, dict) and isinstance(entry.get("enName"), str)
                       and entry["enName"].casefold() == name.casefold() for entry in roster.values()) != 1):
            continue
        records.append(Record(row[0], name, date.fromisoformat("-".join(row[4:7])), ended, amount, prior,
                              prior_day, since, bulletin_hash, catalog_hash, window_hours))
    return sorted(records, key=lambda item: (-(item.snowfall_cm - item.previous_cm), -item.snowfall_cm, item.station_id))


def fetch_records(day: date, now: datetime, *, window_hours: int = 24, deadline: float | None = None) -> list[Record]:
    if now.utcoffset() is None:
        raise SnowHeld("jma_snow_clock_invalid")
    today = now.astimezone(LOCAL).date()
    if not timedelta(days=1) <= today - day <= timedelta(days=2):
        raise SnowHeld("jma_snow_incomplete_or_wrong_day")
    deadline = monotonic() + 12 if deadline is None else deadline
    try:
        bulletin = http.fetch_page(bulletin_url(day, window_hours=window_hours), deadline=deadline,
                                   media_type="text/csv", limit=80 * 1024)
        rows = [row for row in _rows(bulletin, day) if timedelta() <= now - row[1] <= MAX_AGE]
        if not rows:
            return []
        catalog = http.fetch_page(http.JMA_STATION_CATALOG, deadline=deadline, media_type="application/json", limit=240 * 1024)
    except http.BulletinReadError as exc:
        raise SnowHeld(f"jma_snow_{exc}") from exc
    return _qualified(bulletin, catalog, rows, window_hours=window_hours)
