"""Bounded Tampa Bay NWS statements with corroborated reported gauge totals."""

from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
import re
from time import monotonic
from zoneinfo import ZoneInfo

from src.data import _bulletin_http as http
from src.editorial._regions import _haversine_km

LOCAL = ZoneInfo("America/New_York")
MAX_AGE = timedelta(hours=20)
MAX_PRODUCT_BYTES = 150 * 1024
NETWORKS = frozenset({"COCORAHS", "CWOP", "HADS"})
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_WORDS = re.compile(r"[A-Za-z][A-Za-z .'-]{0,45}")
UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
_WINDOW = re.compile(r"\.\.\.STORM PRECIPITATION REPORTS FROM\n7 AM (EST|EDT) ([A-Z]{3}) (\d{1,2})(?:ST|ND|RD|TH)? "
                     r"THROUGH 7 AM (EST|EDT) ([A-Z]{3}) (\d{1,2})(?:ST|ND|RD|TH)?\.\.\.")
_DISPLAY = re.compile(r"(.+?)\s+(\d{1,2}\.\d{1,2}) Inch\s+(\d{2}\.\d{1,2})N/(\d{2}\.\d{1,2})W")
_COUNTY = re.compile(r"\.\.\.([A-Za-z][A-Za-z .'-]{0,45}) County\.\.\.")
_SITE = re.compile(r"([1-9]\d?) (NNE|ENE|ESE|SSE|SSW|WSW|WNW|NNW|NE|SE|SW|NW|N|E|S|W) ([A-Za-z][A-Za-z .'-]{0,45})")


class StatementHeld(ValueError):
    """A report does not establish a current, publishable comparison."""


class OtherProduct(StatementHeld):
    """A PNS clearly identified as unrelated to a rainfall statement."""


@dataclass(frozen=True)
class Gauge:
    site: str
    county: str
    inches: str
    lat: str
    lon: str
    network: str
    observed_at: str

    @property
    def locality(self) -> str:
        match = _SITE.fullmatch(self.site)
        return match[3] if match else self.site


@dataclass(frozen=True)
class Statement:
    product_id: str
    issued_at: datetime
    start: date
    end: date
    text_sha256: str
    gauges: tuple[Gauge, Gauge, Gauge]

    @property
    def url(self) -> str:
        return f"{http.NWS_PRODUCTS}/{self.product_id}"


def _instant(value: object) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00(?:Z|\+00:00)", value):
        raise StatementHeld("nws_rain_issue_invalid")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise StatementHeld("nws_rain_issue_invalid") from exc


def _metadata(value: dict) -> tuple[str, datetime]:
    ident = value.get("id")
    if (not isinstance(ident, str) or not re.fullmatch(UUID, ident)
            or value.get("@id") != f"{http.NWS_PRODUCTS}/{ident}"
            or (value.get("issuingOffice"), value.get("productCode"), value.get("wmoCollectiveId"))
               != ("KTBW", "PNS", "NOUS42")):
        raise StatementHeld("nws_rain_product_invalid")
    return ident, _instant(value.get("issuanceTime"))


def _object(payload: bytes) -> dict:
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise StatementHeld("nws_rain_json_invalid")
        return result

    try:
        result = json.loads(payload, object_pairs_hook=unique)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise StatementHeld("nws_rain_json_invalid") from exc
    if not isinstance(result, dict):
        raise StatementHeld("nws_rain_json_invalid")
    return result


def _window(lead: str, issued: datetime) -> tuple[date, date]:
    windows = _WINDOW.findall(lead)
    if len(windows) != 1:
        raise StatementHeld("nws_rain_window_unqualified")
    start_zone, start_month, start_day, end_zone, end_month, end_day = windows[0]
    local_issue = issued.astimezone(LOCAL)
    try:
        end = date(local_issue.year, MONTHS.index(end_month) + 1, int(end_day))
        if end > local_issue.date():
            end = end.replace(year=end.year - 1)
        start = date(end.year, MONTHS.index(start_month) + 1, int(start_day))
        if start > end:
            start = start.replace(year=start.year - 1)
    except ValueError as exc:
        raise StatementHeld("nws_rain_window_unqualified") from exc
    start_at = datetime(start.year, start.month, start.day, 7, tzinfo=LOCAL)
    end_at = datetime(end.year, end.month, end.day, 7, tzinfo=LOCAL)
    if ((start_at.tzname(), end_at.tzname()) != (start_zone, end_zone)
            or not timedelta(days=1) <= end - start <= timedelta(days=4)
            or not timedelta() <= issued - end_at <= timedelta(hours=14)):
        raise StatementHeld("nws_rain_window_unqualified")
    return start, end


def _displayed(table: str) -> dict[str, list[tuple[str, Decimal, Decimal, Decimal]]]:
    counties: dict[str, list[tuple[str, Decimal, Decimal, Decimal]]] = {}
    county = ""
    for line in table.splitlines():
        if match := _COUNTY.fullmatch(line.strip()):
            county = match[1]
        elif county and (match := _DISPLAY.fullmatch(line.strip())):
            site, amount, north, west = match.groups()
            counties.setdefault(county, []).append((site, Decimal(amount), Decimal(north), -Decimal(west)))
    return counties


def _same_site(shown: str, metadata: str) -> bool:
    if shown == metadata:
        return True
    display_offset, metadata_offset = _SITE.fullmatch(shown), _SITE.fullmatch(metadata)
    # The printed table can shorten a bearing (e.g. S rather than SSE).
    # Keep locality and numeric offset exact, with coordinates checked separately.
    return bool(display_offset and metadata_offset and display_offset[1] == metadata_offset[1]
                and display_offset[3] == metadata_offset[3]
                and len(display_offset[2]) == 1 and metadata_offset[2].startswith(display_offset[2]))


def checked_gauge(row: Gauge, start: date, end: date, issued: datetime) -> bool:
    if (not all(isinstance(v, str) for v in vars(row).values()) or not _WORDS.fullmatch(row.county)
            or not (_WORDS.fullmatch(row.site) or _SITE.fullmatch(row.site)) or row.network not in NETWORKS
            or not re.fullmatch(r"\d{2}(?:\.\d{1,2})?", row.inches)
            or not re.fullmatch(r"\d{2}\.\d{1,6}", row.lat) or not re.fullmatch(r"-\d{2}\.\d{1,6}", row.lon)):
        return False
    moment = _instant(row.observed_at)
    start_at = datetime(start.year, start.month, start.day, 7, tzinfo=LOCAL)
    return (Decimal(10) <= Decimal(row.inches) <= Decimal(30)
            and 26 <= float(row.lat) <= 30 and -84 <= float(row.lon) <= -80
            and start_at <= moment <= issued and moment.astimezone(LOCAL).date() <= end)


def _gauges(table: str, metadata: str, start: date, end: date, issued: datetime) -> list[Gauge]:
    visible = _displayed(table)
    positions: dict[tuple[Decimal, Decimal], Gauge] = {}
    witnesses: dict[tuple[Decimal, Decimal], tuple[str, int]] = {}
    discordant: set[tuple[Decimal, Decimal]] = set()
    for fields in csv.reader(metadata.splitlines(), skipinitialspace=True):
        if len(fields) != 15:
            continue
        day, clock, state, county, site, _, _, lat, lon, kind, value, unit, network, remark, tail = fields
        if (state, kind, unit, remark, tail) != ("FL", "RAIN", "Inch", "Storm total rainfall", ""):
            continue
        if not re.fullmatch(r"\d{2}\.\d{1,6}", lat) or not re.fullmatch(r"-\d{2}\.\d{1,6}", lon):
            continue
        p, q = point = (Decimal(lat), Decimal(lon))
        try:
            observed = datetime.strptime(f"{day} {clock}", "%m/%d/%Y %I%M %p").replace(tzinfo=LOCAL)
            row = Gauge(site, county, value, lat, lon, network, observed.astimezone(UTC).isoformat())
            if not checked_gauge(row, start, end, issued):
                discordant.add(point)
                continue
        except ValueError:
            discordant.add(point)
            continue
        other = positions.setdefault(point, row)
        if other != row:
            discordant.add(point)
        matches = [(i, amount) for i, (shown, amount, a, b) in enumerate(visible.get(county, ()))
                   if _same_site(shown, site) and abs(p - a) <= Decimal("0.005") and abs(q - b) <= Decimal("0.005")]
        if len(matches) == 1 and matches[0][1] == Decimal(value):
            witnesses[point] = (county, matches[0][0])
        else:
            discordant.add(point)
    multiplicity = Counter(witnesses.values())
    return [row for point, row in positions.items()
            if point not in discordant and point in witnesses and multiplicity[witnesses[point]] == 1]


def distance(left: Gauge, right: Gauge) -> float:
    return _haversine_km(float(left.lat), float(left.lon), float(right.lat), float(right.lon))


def qualify(gauges: tuple[Gauge, Gauge, Gauge]) -> bool:
    return (Decimal(gauges[0].inches) >= 12 and len({g.network for g in gauges}) >= 2
            and len({g.county for g in gauges}) == 1 and len({g.site for g in gauges}) == 3
            and all(0.5 <= distance(a, b) <= 25 for i, a in enumerate(gauges) for b in gauges[i + 1:]))


def _strongest(gauges: list[Gauge]) -> tuple[Gauge, Gauge, Gauge]:
    if len(gauges) > 120:
        raise StatementHeld("nws_rain_too_many_qualifying_gauges")
    ranked = sorted(gauges, key=lambda g: (-Decimal(g.inches), g.county, g.site, g.lat, g.lon))
    for top in ranked:
        if Decimal(top.inches) < 12:
            break
        nearby = [g for g in ranked if g.county == top.county and 0.5 <= distance(top, g) <= 25
                  and Decimal(top.inches) >= Decimal(g.inches)]
        for i, second in enumerate(nearby):
            for third in nearby[i + 1:]:
                group = (top, second, third)
                if qualify(group):
                    return group
    raise StatementHeld("nws_rain_below_editorial_gate")


def parse_statement(payload: bytes, *, product_id: str, issued_at: datetime) -> Statement:
    product = _object(payload)
    if _metadata(product) != (product_id, issued_at):
        raise StatementHeld("nws_rain_product_mismatch")
    text = product.get("productText")
    if not isinstance(text, str) or not re.search(rf"(?m)^NOUS42 KTBW {issued_at:%d%H%M}(?: [A-Z]{{3}})?\nPNSTBW\b", text[:260]):
        raise StatementHeld("nws_rain_text_identity_invalid")
    subject = re.search(r"(?m)^\.\.\.[A-Za-z].*", text[:1000])
    if not subject or not subject[0].startswith("...STORM PRECIPITATION REPORTS FROM"):
        if subject and re.match(r"(?i)\.\.\.NOAA WEATHER RADIO\b", subject[0]):
            raise OtherProduct("nws_rain_unrelated_product")
        raise StatementHeld("nws_rain_window_unqualified")
    start, end = _window(text[:1000], issued_at)
    table, marker, after = text.partition("\n**METADATA**\n")
    metadata, closing, _ = after.partition("\nObservations are collected from a variety of sources")
    if not marker or not closing or "**METADATA**" in after:
        raise StatementHeld("nws_rain_rows_unqualified")
    gauges = _strongest(_gauges(table, metadata, start, end, issued_at))
    return Statement(product_id, issued_at, start, end, sha256(text.encode()).hexdigest(), gauges)


def fetch_statement(now) -> Statement:
    moment = now()
    if moment.utcoffset() is None:
        raise StatementHeld("nws_rain_clock_invalid")
    end = moment.astimezone(UTC).replace(second=0, microsecond=0)
    start = end - MAX_AGE
    params = {"type": "PNS", "location": "TBW", "limit": "4",
              "start": start.isoformat().replace("+00:00", "Z"), "end": end.isoformat().replace("+00:00", "Z")}
    deadline = monotonic() + 12
    try:
        rows = _object(http.fetch_page(http.NWS_PRODUCTS, deadline=deadline,
                                       media_type="application/geo+json", limit=16 * 1024, params=params)).get("@graph")
        if not isinstance(rows, list) or len(rows) > 4 or any(not isinstance(row, dict) for row in rows):
            raise StatementHeld("nws_rain_index_invalid")
        eligible = [_metadata(row) for row in rows]
        if (len({ident for ident, _ in eligible}) != len(eligible) or len({t for _, t in eligible}) != len(eligible)
                or any(not start <= t <= end for _, t in eligible)):
            raise StatementHeld("nws_rain_index_ambiguous")
        for ident, issued in sorted(eligible, key=lambda row: row[1], reverse=True)[:3]:
            raw = http.fetch_page(f"{http.NWS_PRODUCTS}/{ident}", deadline=deadline,
                                  media_type="application/geo+json", limit=MAX_PRODUCT_BYTES)
            try:
                return parse_statement(raw, product_id=ident, issued_at=issued)
            except OtherProduct:
                continue
    except http.BulletinReadError as exc:
        raise StatementHeld(f"nws_rain_source_{exc}") from None
    raise StatementHeld("nws_rain_no_recent_statement")
