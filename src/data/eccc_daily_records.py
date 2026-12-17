"""Read observed New Brunswick daily-area highs from Environment Canada."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
import re
import time
from zoneinfo import ZoneInfo

import requests

from src.data._http import fetch_with_retry

INDEX_URL = "https://api.weather.gc.ca/collections/bulletins-realtime/items"
PRODUCT = "AWCN14"
OFFICE = "CWHX"
STATION_CLOCK = ZoneInfo("America/Moncton")
MAX_AGE = timedelta(hours=30)
MAX_BYTES = 32 * 1024
MAX_INDEX_ROWS = 8
MAX_RECORDS = 32
READ_SECONDS = 10

_INDEX_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
_AREA = re.compile(r"(?P<area>[A-Z0-9 .'/()\-]+) AREA \((?P<station>[A-Z0-9 .'/()\-]+)\)")
_NEW = re.compile(r"NEW RECORD OF (-?\d{1,2}\.\d)")
_OLD = re.compile(r"OLD RECORD OF (-?\d{1,2}\.\d) SET IN (\d{4})")
_TIED = re.compile(r"TIED RECORD OF (-?\d{1,2}\.\d) SET IN (\d{4})")
_START = re.compile(r"RECORDS IN THIS AREA HAVE BEEN KEPT SINCE (\d{4})")
_FOOTER = (
    "NOTE: THE TEMPERATURE RECORDS REPORTED HERE HAVE BEEN DERIVED FROM A "
    "SELECTION OF HISTORICAL STATIONS IN EACH GEOGRAPHIC AREA THAT WERE "
    "ACTIVE DURING THE PERIOD OF RECORD.",
    "PLEASE NOTE THAT THIS SUMMARY MAY CONTAIN PRELIMINARY OR UNOFFICIAL "
    "INFORMATION AND DOES NOT CONSTITUTE A COMPLETE OR FINAL REPORT.",
    "END/ASPC",
)


class SummaryHeld(ValueError):
    """The public data does not establish a current daily-area record report."""


@dataclass(frozen=True)
class BulletinRef:
    url: str
    issued_at: datetime


@dataclass(frozen=True)
class AreaRecord:
    area: str
    station: str
    current_c: Decimal
    prior_c: Decimal
    prior_year: int
    history_start_year: int

    @property
    def broke_record(self) -> bool:
        return self.current_c > self.prior_c


@dataclass(frozen=True)
class DailySummary:
    bulletin: BulletinRef
    observed_on: date
    records: tuple[AreaRecord, ...]
    retrieved_at: datetime
    response_sha256: str

    @property
    def broken_records(self) -> tuple[AreaRecord, ...]:
        return tuple(record for record in self.records if record.broke_record)


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() != timedelta(0):
        raise SummaryHeld("eccc_invalid_clock")
    return value


def _archive_base(issued_at: datetime) -> tuple[str, str]:
    day = issued_at.strftime("%Y%m%d")
    hour = issued_at.strftime("%H")
    stem = f"{PRODUCT}_{OFFICE}_{issued_at:%d%H%M}___"
    return f"https://dd.weather.gc.ca/{day}/WXO-DD/bulletins/alphanumeric/{day}/AW/{OFFICE}/{hour}/", stem


def _archive_name(url: str, issued_at: datetime) -> str:
    base, stem = _archive_base(issued_at)
    prefix = base + stem
    if not url.startswith(prefix) or re.fullmatch(r"[0-9]{1,8}", url[len(prefix):]) is None:
        raise SummaryHeld("eccc_bulletin_url_changed")
    return url[len(base):]


def _reference(row: object, now: datetime) -> BulletinRef:
    if not isinstance(row, dict) or row.get("type") != "Feature":
        raise SummaryHeld("eccc_index_invalid_row")
    props = row.get("properties")
    if not isinstance(props, dict) or (props.get("type"), props.get("ttaaii"), props.get("issuer_code")) != (
        "AW", PRODUCT, OFFICE
    ):
        raise SummaryHeld("eccc_index_product_changed")
    value, url = props.get("datetime"), props.get("url")
    if not isinstance(value, str) or _INDEX_TIME.fullmatch(value) is None or not isinstance(url, str):
        raise SummaryHeld("eccc_index_invalid_row")
    try:
        at = datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise SummaryHeld("eccc_index_invalid_time") from exc
    if at > now:
        raise SummaryHeld("eccc_future_issue")
    name = _archive_name(url, at)
    identity = f"{at:%Y%m%d}.AW.{OFFICE}.{at:%H}.{name}"
    if row.get("id") != identity or props.get("identifier") != identity:
        raise SummaryHeld("eccc_index_identity_changed")
    return BulletinRef(url, at)


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise SummaryHeld("eccc_index_duplicate_key")
        result[key] = value
    return result


def current_reference(body: bytes, *, now: datetime) -> BulletinRef:
    """Select the latest exact issue, holding conflicting versions at its time."""
    now = _utc(now)
    if not body or len(body) > MAX_BYTES:
        raise SummaryHeld("eccc_read_limit")
    try:
        index = json.loads(body, object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise SummaryHeld("eccc_index_invalid_json") from exc
    if not isinstance(index, dict) or index.get("type") != "FeatureCollection":
        raise SummaryHeld("eccc_index_invalid_shape")
    rows = index.get("features")
    if (not isinstance(rows, list) or len(rows) > MAX_INDEX_ROWS
            or any(type(index.get(key)) is not int or index[key] != len(rows)
                   for key in ("numberReturned", "numberMatched"))):
        raise SummaryHeld("eccc_index_incomplete")
    refs = {_reference(row, now) for row in rows}
    candidates = sorted((ref for ref in refs if now - ref.issued_at <= MAX_AGE),
                        key=lambda ref: ref.issued_at, reverse=True)
    if not candidates:
        raise SummaryHeld("eccc_no_current_issue")
    if len(candidates) > 1 and candidates[0].issued_at == candidates[1].issued_at:
        raise SummaryHeld("eccc_conflicting_issues")
    return candidates[0]


def _area_record(block: str, year: int, *, includes_ties: bool) -> AreaRecord:
    lines = block.splitlines()
    if not (len(lines) == 4 or (len(lines) == 3 and includes_ties)):
        raise SummaryHeld("eccc_daily_record_row_changed")
    area = _AREA.fullmatch(lines[0])
    start = _START.fullmatch(lines[-1])
    if not (area and start):
        raise SummaryHeld("eccc_daily_record_row_changed")
    if len(lines) == 3:
        shared = _TIED.fullmatch(lines[1])
        if shared is None:
            raise SummaryHeld("eccc_daily_record_row_changed")
        current_c = prior_c = Decimal(shared[1])
        prior_year = int(shared[2])
    else:
        new = _NEW.fullmatch(lines[1])
        old = _OLD.fullmatch(lines[2])
        if not (new and old):
            raise SummaryHeld("eccc_daily_record_row_changed")
        current_c, prior_c = Decimal(new[1]), Decimal(old[1])
        prior_year = int(old[2])
        if current_c <= prior_c:
            raise SummaryHeld("eccc_daily_record_values_invalid")
    first_year = int(start[1])
    if not (-70 <= prior_c <= current_c <= 55 and 1800 <= first_year <= prior_year < year):
        raise SummaryHeld("eccc_daily_record_values_invalid")
    return AreaRecord(area["area"], area["station"], current_c, prior_c, prior_year, first_year)


def parse_summary(body: bytes, ref: BulletinRef, *, now: datetime) -> DailySummary:
    """Keep the date and area history distinct from a station observation."""
    now, issued = _utc(now), _utc(ref.issued_at)
    _archive_name(ref.url, issued)
    if not timedelta(0) <= now - issued <= MAX_AGE:
        raise SummaryHeld("eccc_no_current_issue")
    if not body or len(body) > MAX_BYTES:
        raise SummaryHeld("eccc_read_limit")
    try:
        lines = [line.strip() for line in body.decode("ascii").splitlines()]
    except UnicodeDecodeError as exc:
        raise SummaryHeld("eccc_bulletin_invalid_text") from exc
    blocks = re.split(r"\n{2,}", "\n".join(lines).strip())
    local = issued.astimezone(STATION_CLOCK)
    meridiem = "A.M." if local.hour < 12 else "P.M."
    stamp = (f"AT {local.hour % 12 or 12}:{local.minute:02d} {meridiem} {local.tzname()} "
             f"{local:%A} {local.day} {local:%B %Y}.").upper()
    if blocks[0].splitlines() != [
        f"{PRODUCT} {OFFICE} {issued:%d%H%M}",
        "WEATHER SUMMARY", "FOR NEW BRUNSWICK", "ISSUED BY ENVIRONMENT CANADA", stamp,
    ]:
        raise SummaryHeld("eccc_province_or_issue_changed")
    observed_on = local.date() - timedelta(days=1)
    marked_day = f"{observed_on:%B} {observed_on.day}, {observed_on:%Y}".upper()
    scope = (f"THE FOLLOWING AREAS SET A DAILY MAXIMUM TEMPERATURE RECORD ON "
             f"{marked_day} (TEMPERATURE VALUES GIVEN IN DEGREES CELSIUS):")
    actual_scope = " ".join(blocks[2].splitlines()) if len(blocks) > 2 else ""
    includes_ties = actual_scope == scope.replace("SET A", "SET OR TIED A", 1)
    if (not 7 <= len(blocks) <= MAX_RECORDS + 6 or blocks[1] != "DISCUSSION."
            or (actual_scope != scope and not includes_ties)
            or tuple(" ".join(block.splitlines()) for block in blocks[-3:]) != _FOOTER):
        raise SummaryHeld("eccc_daily_area_scope_changed")
    facts = tuple(_area_record(block, observed_on.year, includes_ties=includes_ties) for block in blocks[3:-3])
    if len({fact.area for fact in facts}) != len(facts):
        raise SummaryHeld("eccc_duplicate_area")
    return DailySummary(ref, observed_on, facts, now, sha256(body).hexdigest())


def _read(url: str, *, deadline: float, media_type: str, params: dict[str, str] | None = None) -> bytes:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise SummaryHeld("eccc_read_limit")
    body = bytearray()
    try:
        with fetch_with_retry(
            url, params=params, headers={"Accept": media_type}, attempts=1,
            timeout=remaining, allow_redirects=False, stream=True,
        ) as response:
            if response.status_code != 200:
                raise SummaryHeld("eccc_source_status_invalid")
            for part in response.iter_content(8_192):
                if time.monotonic() > deadline or len(body) + len(part) > MAX_BYTES:
                    raise SummaryHeld("eccc_read_limit")
                body.extend(part)
    except requests.RequestException as exc:
        raise SummaryHeld("eccc_source_unavailable") from exc
    if time.monotonic() > deadline:
        raise SummaryHeld("eccc_read_limit")
    return bytes(body)


def fetch_summary(now: Callable[[], datetime]) -> DailySummary:
    """Read the filtered metadata and one fixed-host bulletin without retries."""
    before = _utc(now())
    deadline = time.monotonic() + READ_SECONDS
    span = f"{before - MAX_AGE:%Y-%m-%dT%H:%M:%SZ}/{before:%Y-%m-%dT%H:%M:%SZ}"
    index = _read(INDEX_URL, deadline=deadline, media_type="application/geo+json", params={
        "f": "json", "datetime": span, "limit": str(MAX_INDEX_ROWS),
        "filter": f"properties.ttaaii = '{PRODUCT}' AND properties.issuer_code = '{OFFICE}'",
    })
    ref = current_reference(index, now=before)
    bulletin = _read(ref.url, deadline=deadline, media_type="text/plain")
    after = _utc(now())
    if after < before:
        raise SummaryHeld("eccc_invalid_clock")
    return parse_summary(bulletin, ref, now=after)
