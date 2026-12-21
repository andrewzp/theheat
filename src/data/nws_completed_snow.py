"""Qualify a retained Seattle NWS completed-day snowfall comparison."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
import re
from time import monotonic
from zoneinfo import ZoneInfo

from src.data import _bulletin_http as http

MAX_BYTES = 160 * 1024
MAX_AGE = timedelta(hours=18)
LOCAL = ZoneInfo("America/Los_Angeles")
_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00(?:Z|\+00:00)")
_TITLE = re.compile(r"\.\.\.THE SEATTLE-TACOMA WA AIRPORT CLIMATE SUMMARY FOR ([A-Z]+ [0-9]{1,2} [0-9]{4})\.\.\.")
_PERIOD = re.compile(r"CLIMATE RECORD PERIOD ([0-9]{4}) TO ([0-9]{4})")
_SNOW = "SNOWFALL (IN)"
_ROW = re.compile(r"YESTERDAY[ \t]+([0-9]{1,2}\.[0-9])[ \t]*R[ \t]{2,}"
                  r"([0-9]{1,2}\.[0-9])[ \t]+([0-9]{4})(?:[ \t]{2,}(?:[0-9]{1,2}\.[0-9]|T|MM))?")
_ARTICLE_DAY = {
    name: number for number, name in enumerate(
        "JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER".split(), 1)
}
_WEEKDAY = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
_MONTH = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


class SnowReportHeld(ValueError):
    """The retained report cannot establish a current completed-day comparison."""


@dataclass(frozen=True)
class SnowReport:
    source_url: str
    source_sha256: str
    index_sha256: str
    issued_at: datetime
    day: date
    inches: Decimal
    prior_inches: Decimal
    prior_year: int
    record_period_start_year: int
    anchors: tuple[str, ...]


def _object(raw: bytes) -> dict:
    def unique(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise SnowReportHeld("nws_snow_json_invalid")
        return value

    try:
        if not 0 < len(raw) <= MAX_BYTES:
            raise ValueError("source length")
        result = json.loads(raw, object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise SnowReportHeld("nws_snow_json_invalid") from exc
    if not isinstance(result, dict):
        raise SnowReportHeld("nws_snow_json_invalid")
    return result


def _identity(entry: dict) -> tuple[str, datetime]:
    ident, issued = entry.get("id"), entry.get("issuanceTime")
    if (not isinstance(ident, str) or not _ID.fullmatch(ident)
            or entry.get("@id") != f"{http.NWS_PRODUCTS}/{ident}"
            or (entry.get("issuingOffice"), entry.get("productCode"), entry.get("wmoCollectiveId"))
               != ("KSEW", "CLI", "CDUS46")
            or not isinstance(issued, str) or not _TIMESTAMP.fullmatch(issued)):
        raise SnowReportHeld("nws_snow_product_invalid")
    try:
        return entry["@id"], datetime.fromisoformat(issued).astimezone(UTC)
    except ValueError as exc:
        raise SnowReportHeld("nws_snow_product_invalid") from exc


def _latest(index: dict) -> tuple[str, datetime]:
    rows = index.get("@graph")
    # The NWS list does not repeat an index URL in its response body. Every
    # product row must carry the fixed office/type and an exact provider URL.
    if not isinstance(rows, list) or not 1 <= len(rows) <= 50 or any(not isinstance(row, dict) for row in rows):
        raise SnowReportHeld("nws_snow_index_invalid")
    entries = [_identity(row) for row in rows]
    _, issued = max(entries, key=lambda entry: entry[1])
    latest = {entry for entry in entries if entry[1] == issued}
    if len(latest) != 1:
        raise SnowReportHeld("nws_snow_latest_ambiguous")
    return latest.pop()


def _printed_clock(issued: datetime) -> str:
    local = issued.astimezone(LOCAL)
    clock = f"{local.hour % 12 or 12}{local.minute:02d}"
    zone = local.tzname()
    period = "AM" if local.hour < 12 else "PM"
    return f"{clock} {period} {zone} {_WEEKDAY[local.weekday()]} {_MONTH[local.month - 1]} {local.day} {local.year}"


def _report_day(line: str) -> date:
    match = _TITLE.fullmatch(line)
    if not match:
        raise SnowReportHeld("nws_snow_station_invalid")
    month, day, year = match[1].split()
    try:
        return date(int(year), _ARTICLE_DAY[month], int(day))
    except (KeyError, ValueError) as exc:
        raise SnowReportHeld("nws_snow_station_invalid") from exc


def qualifies_amounts(inches: Decimal, prior: Decimal) -> bool:
    return (Decimal(3) <= inches <= Decimal(30) and Decimal(1) <= prior < inches
            and inches - prior >= Decimal("1.5"))


def qualify(product_bytes: bytes, index_bytes: bytes, *, now: datetime) -> SnowReport:
    """Require an exact fresh, completed local day and a marked snowfall record.

    This binds an issuer-reported same-date comparison. It does not certify
    the archive's coverage or any claim about a month, region or storm total.
    """
    product = _object(product_bytes)
    url, issued = _identity(product)
    if (url, issued) != _latest(_object(index_bytes)):
        raise SnowReportHeld("nws_snow_product_superseded")
    if now.utcoffset() is None or not timedelta() <= now - issued <= MAX_AGE:
        raise SnowReportHeld("nws_snow_product_stale")
    body = product.get("productText")
    if not isinstance(body, str) or not body.isascii():
        raise SnowReportHeld("nws_snow_product_invalid")
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    if (len(lines) < 16 or not re.fullmatch(r"[0-9]{3}", lines[0])
            or not re.fullmatch(rf"CDUS46 KSEW {issued:%d%H%M}(?: (?:COR|CC[A-Z]))?", lines[1])
            or lines[2:5] != ["CLISEA", "CLIMATE REPORT", "NATIONAL WEATHER SERVICE SEATTLE"]
            or " ".join(lines[5].split()) != _printed_clock(issued)
            or not re.fullmatch(r"\.{10,}", lines[6])
            or lines[-1] != "$$" or lines.count("$$") != 1
            or sum("CLIMATE SUMMARY FOR" in line for line in lines) != 1):
        raise SnowReportHeld("nws_snow_product_invalid")
    day = _report_day(lines[7])
    if (day != issued.astimezone(LOCAL).date() - timedelta(days=1)
            or day != now.astimezone(LOCAL).date() - timedelta(days=1)
            or any(line.startswith("VALID TODAY AS OF") for line in lines)):
        raise SnowReportHeld("nws_snow_incomplete_day")
    periods = [line for line in lines if line.startswith("CLIMATE RECORD PERIOD")]
    if len(periods) != 1 or not (period := _PERIOD.fullmatch(periods[0])):
        raise SnowReportHeld("nws_snow_comparator_invalid")
    if lines.count(_SNOW) != 1 or lines.count("DEGREE DAYS") != 1:
        raise SnowReportHeld("nws_snow_table_invalid")
    start, stop = lines.index(_SNOW), lines.index("DEGREE DAYS")
    section = lines[start + 1:stop]
    other_rows = ("MONTH TO DATE", "SINCE OCT 1", "SINCE JUL 1", "SNOW DEPTH")
    if len(section) != len(other_rows) + 1 or any(
        not re.fullmatch(rf"{label}[ \t]{{2,}}[0-9.TM]+(?:[ \t]{{2,}}[0-9.TM]+)?", row)
        for label, row in zip(other_rows, section[1:], strict=True)
    ):
        raise SnowReportHeld("nws_snow_table_invalid")
    if not (match := _ROW.fullmatch(section[0])):
        raise SnowReportHeld("nws_snow_row_invalid")
    inches, prior = Decimal(match[1]), Decimal(match[2])
    prior_year, start_year, through = int(match[3]), int(period[1]), int(period[2])
    if not 1800 <= start_year <= prior_year < day.year == through:
        raise SnowReportHeld("nws_snow_comparator_invalid")
    try:
        day.replace(year=prior_year)
    except ValueError as exc:
        raise SnowReportHeld("nws_snow_comparator_invalid") from exc
    # Large enough to be an editorial candidate even before consequence is known.
    if not qualifies_amounts(inches, prior):
        raise SnowReportHeld("nws_snow_record_unqualified")
    return SnowReport(url, sha256(product_bytes).hexdigest(), sha256(index_bytes).hexdigest(),
                      issued, day, inches, prior, prior_year, start_year,
                      (lines[1], lines[5], lines[7], periods[0], _SNOW, section[0]))


def read_current(now: Callable[[], datetime]) -> SnowReport:
    """At most two allowed public reads under one time limit, with no fallback."""
    deadline = monotonic() + 12
    try:
        index = http.fetch_page(http.NWS_SEATTLE_DAILY_INDEX, deadline=deadline,
                                media_type="application/ld+json", limit=MAX_BYTES)
        url, issued = _latest(_object(index))
        moment = now()
        if moment.utcoffset() is None or not timedelta() <= moment - issued <= MAX_AGE:
            raise SnowReportHeld("nws_snow_product_stale")
        product = http.fetch_page(url, deadline=deadline, media_type="application/ld+json", limit=MAX_BYTES)
        return qualify(product, index, now=now())
    except http.BulletinReadError as exc:
        raise SnowReportHeld("nws_snow_source_unavailable") from exc
