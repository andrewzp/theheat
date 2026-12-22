"""Read observed New Brunswick daily-area highs from Environment Canada."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time as wall_time, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
import time
from typing import Literal
from zoneinfo import ZoneInfo

from src.data._bulletin_http import BulletinReadError, ECCC_SUMMARY_URL, fetch_page

INDEX_URL = "https://api.weather.gc.ca/collections/bulletins-realtime/items"
ArchiveProduct = Literal["AWCN14", "AWCN16"]
PRODUCT: ArchiveProduct = "AWCN14"
OFFICE = "CWHX"
STATION_CLOCK = ZoneInfo("America/Moncton")
MAX_AGE = timedelta(hours=30)
MAX_BYTES = 32 * 1024
MAX_HTML_BYTES = 96 * 1024
MAX_INDEX_ROWS = 8
MAX_RECORDS = 32
READ_SECONDS = 10

_INERT_TAGS = {"template", "noscript", "script", "style", "textarea"}
_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
              "meta", "param", "source", "track", "wbr"}
_HIDDEN_STYLE = re.compile(r"(?:display:none|visibility:(?:hidden|collapse)|opacity:0(?:[;!]|$))")
_SUMMARY_TAGS = {"div", "h2", "details", "summary", "strong", "pre", "p"}
_LAYOUT_LABELS = {"hidden-xs": "h2", "hidden-sm hidden-md hidden-lg": "summary"}
_ISSUE_COMMENT = re.compile(r"AWCN14 CWHX (\d{2})(\d{2})(\d{2})")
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


def _archive_base(issued_at: datetime, product: ArchiveProduct) -> tuple[str, str]:
    day = issued_at.strftime("%Y%m%d")
    hour = issued_at.strftime("%H")
    stem = f"{product}_{OFFICE}_{issued_at:%d%H%M}___"
    return f"https://dd.weather.gc.ca/{day}/WXO-DD/bulletins/alphanumeric/{day}/AW/{OFFICE}/{hour}/", stem


def _archive_name(url: str, issued_at: datetime, product: ArchiveProduct) -> str:
    base, stem = _archive_base(issued_at, product)
    prefix = base + stem
    if not url.startswith(prefix) or re.fullmatch(r"[0-9]{1,8}", url[len(prefix):]) is None:
        raise SummaryHeld("eccc_bulletin_url_changed")
    return url[len(base):]


def validate_bulletin_url(url: str, issued_at: datetime) -> None:
    if url != ECCC_SUMMARY_URL:
        _archive_name(url, issued_at, PRODUCT)


def _reference(row: object, now: datetime, product: ArchiveProduct) -> BulletinRef:
    if not isinstance(row, dict) or row.get("type") != "Feature":
        raise SummaryHeld("eccc_index_invalid_row")
    props = row.get("properties")
    if not isinstance(props, dict) or (props.get("type"), props.get("ttaaii"), props.get("issuer_code")) != (
        "AW", product, OFFICE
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
    name = _archive_name(url, at, product)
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


def current_reference(body: bytes, *, now: datetime, product: ArchiveProduct = PRODUCT) -> BulletinRef:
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
    refs = {_reference(row, now, product) for row in rows}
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
    validate_bulletin_url(ref.url, issued)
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


def _read(url: str, *, deadline: float, media_type: str,
          params: dict[str, str] | None = None, limit: int = MAX_BYTES) -> bytes:
    try:
        return fetch_page(url, params=params, deadline=deadline, media_type=media_type, limit=limit)
    except BulletinReadError as exc:
        holds = {"response": "eccc_source_status_invalid", "limit": "eccc_read_limit"}
        raise SummaryHeld(holds.get(str(exc), "eccc_source_unavailable")) from None


def fetch_archive_bulletin(now: Callable[[], datetime], *, product: ArchiveProduct) -> tuple[bytes, BulletinRef, datetime]:
    """Read one exact CWHX product through the bounded shared archive transport."""
    before = _utc(now())
    deadline = time.monotonic() + READ_SECONDS
    span = f"{before - MAX_AGE:%Y-%m-%dT%H:%M:%SZ}/{before:%Y-%m-%dT%H:%M:%SZ}"
    index = _read(INDEX_URL, deadline=deadline, media_type="application/geo+json", params={
        "f": "json", "datetime": span, "limit": str(MAX_INDEX_ROWS),
        "filter": f"properties.ttaaii = '{product}' AND properties.issuer_code = '{OFFICE}'",
    })
    ref = current_reference(index, now=before, product=product)
    bulletin = _read(ref.url, deadline=deadline, media_type="text/plain")
    after = _utc(now())
    if after < before:
        raise SummaryHeld("eccc_invalid_clock")
    return bulletin, ref, after


def fetch_archive_summary(now: Callable[[], datetime]) -> DailySummary:
    """Ad hoc area-heat archive check. Scheduled reads use the public summary."""
    bulletin, ref, after = fetch_archive_bulletin(now, product=PRODUCT)
    return parse_summary(bulletin, ref, now=after)



class _SummaryHTML(HTMLParser):
    """Accept the same complete New Brunswick bulletin in both page layouts."""

    def __init__(self) -> None:
        super().__init__()
        self.active = False
        self.section_seen = False
        self.closed = False
        self.inert: list[str] = []
        self.heading: str | None = None
        self.body: list[str] | None = None
        self.renderings: dict[str, str] = {}
        self.layout: str | None = None
        self.div_depth = 0
        self.empty_text: list[str] | None = None
        self.empty_layouts: set[str] = set()
        self.labeled: set[str] = set()
        self.label_text: list[str] | None = None
        self.product_text: list[str] | None = None
        self.product_seen = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        section = tag == "section" and ("id", "NB") in attrs
        attributes = dict(attrs)
        if ((section or self.active) and len(attributes) != len(attrs)) or (self.active and tag not in _SUMMARY_TAGS):
            raise SummaryHeld("eccc_public_summary_markup_changed")
        style = "".join((attributes.get("style") or "").casefold().split())
        classes = set((attributes.get("class") or "").casefold().split())
        hidden = ("hidden" in attributes or (attributes.get("aria-hidden") or "").strip().casefold() == "true"
                  or bool(_HIDDEN_STYLE.search(style))
                  or bool(classes & {"hidden", "d-none", "visually-hidden", "sr-only"}))
        if self.inert or tag in _INERT_TAGS or hidden:
            if self.active or section:
                raise SummaryHeld("eccc_public_summary_markup_changed")
            if tag not in _VOID_TAGS:
                self.inert.append(tag)
            return
        if tag == "section" and (self.active or section):
            if self.section_seen or attrs.count(("id", "NB")) != 1 or sum(k == "id" for k, _ in attrs) != 1:
                raise SummaryHeld("eccc_public_summary_section_changed")
            self.active = self.section_seen = True
        elif self.active and any(value is not None for value in (self.body, self.empty_text, self.label_text, self.product_text)):
            raise SummaryHeld("eccc_public_summary_markup_changed")
        elif self.active and tag in _LAYOUT_LABELS.values():
            if (self.layout is None or _LAYOUT_LABELS[self.layout] != tag
                    or self.layout in self.labeled or self.heading is not None):
                raise SummaryHeld("eccc_public_summary_markup_changed")
            self.label_text = []
        elif self.active and tag == "div":
            if not self.div_depth:
                layout = dict(attrs).get("class")
                if layout not in _LAYOUT_LABELS or layout in self.labeled:
                    raise SummaryHeld("eccc_public_summary_markup_changed")
                self.layout = layout
            self.div_depth += 1
        elif self.active and tag == "p":
            if (attrs or self.heading is not None or self.layout is None
                    or self.layout not in self.labeled or self.layout in self.empty_layouts or self.layout in self.renderings):
                raise SummaryHeld("eccc_public_summary_markup_changed")
            self.empty_text = []
        elif self.active and tag == "strong":
            if self.heading is None or self.product_seen:
                raise SummaryHeld("eccc_public_summary_markup_changed")
            self.product_text = []
        elif self.active and tag == "pre":
            if (self.heading is None or not self.product_seen or attrs != [("class", "bulletintext")] or self.layout is None
                    or self.layout in self.renderings or self.layout in self.empty_layouts):
                raise SummaryHeld("eccc_public_summary_markup_changed")
            self.body = []
        elif self.active and self.heading is not None and tag != "strong":
            raise SummaryHeld("eccc_public_summary_markup_changed")

    def handle_endtag(self, tag: str) -> None:
        if self.inert:
            if tag == self.inert[-1]:
                self.inert.pop()
            return
        if self.active and tag != "section" and tag not in _SUMMARY_TAGS:
            raise SummaryHeld("eccc_public_summary_markup_changed")
        if self.active and self.body is not None:
            if tag != "pre" or self.heading is None or self.layout is None:
                raise SummaryHeld("eccc_public_summary_markup_changed")
            plain = "".join(self.body)
            if not plain.isascii():
                raise SummaryHeld("eccc_public_summary_invalid")
            lines = plain.strip().splitlines()
            self.renderings[self.layout] = self.heading + "\n" + "\n".join(line.strip().upper() for line in lines)
            self.heading, self.body = None, None
            self.product_seen = False
        elif self.active and self.product_text is not None:
            if tag != "strong" or "".join(self.product_text).strip() != f"{PRODUCT} {OFFICE}":
                raise SummaryHeld("eccc_public_summary_product_changed")
            self.product_text = None
            self.product_seen = True
        elif self.active and self.label_text is not None:
            if (self.layout is None or tag != _LAYOUT_LABELS[self.layout]
                    or "".join(self.label_text).strip().upper() != "NEW BRUNSWICK"):
                raise SummaryHeld("eccc_public_summary_province_changed")
            self.labeled.add(self.layout)
            self.label_text = None
        elif self.active and self.empty_text is not None:
            if (tag != "p" or self.layout is None
                    or "".join(self.empty_text).strip() != "No weather summaries at this time."):
                raise SummaryHeld("eccc_public_summary_markup_changed")
            self.empty_layouts.add(self.layout)
            self.empty_text = None
        elif self.active and tag == "section":
            if self.div_depth:
                raise SummaryHeld("eccc_public_summary_markup_changed")
            self.active, self.closed = False, True
        elif self.active and tag == "div":
            if not self.div_depth or self.heading is not None:
                raise SummaryHeld("eccc_public_summary_markup_changed")
            self.div_depth -= 1
            if not self.div_depth:
                self.layout = None
        elif self.active and self.heading is not None and tag != "strong":
            raise SummaryHeld("eccc_public_summary_markup_changed")

    def handle_data(self, data: str) -> None:
        if self.body is not None:
            self.body.append(data)
        if self.empty_text is not None:
            self.empty_text.append(data)
        if self.label_text is not None:
            self.label_text.append(data)
        if self.product_text is not None:
            self.product_text.append(data)
        if (self.active and data.strip()
                and all(value is None for value in (self.body, self.empty_text, self.label_text, self.product_text))):
            raise SummaryHeld("eccc_public_summary_markup_changed")

    def handle_comment(self, comment: str) -> None:
        if not self.active:
            return
        if self.layout not in self.labeled or self.heading is not None or not _ISSUE_COMMENT.fullmatch(comment):
            raise SummaryHeld("eccc_public_summary_markup_changed")
        self.heading = comment


def parse_public_summary(html: bytes, *, now: datetime) -> DailySummary:
    """Bind the website issue and its exact text to the existing Celsius and date guards."""
    now = _utc(now)
    if not 0 < len(html) <= MAX_HTML_BYTES:
        raise SummaryHeld("eccc_read_limit")
    page = _SummaryHTML()
    try:
        page.feed(html.decode("utf-8"))
        page.close()
        if page.closed and page.heading is None and len(page.empty_layouts) == 2 and not page.renderings:
            raise SummaryHeld("eccc_no_public_summary")
        if (not page.closed or page.heading is not None
                or page.renderings.get("hidden-xs") != page.renderings.get("hidden-sm hidden-md hidden-lg")
                or len(page.renderings) != 2):
            raise SummaryHeld("eccc_public_summary_copies_disagree")
        text = page.renderings["hidden-xs"]
        heading = _ISSUE_COMMENT.fullmatch(text.splitlines()[0])
        assert heading is not None  # The parser requires an exact header before collecting each body.
        day, hour, minute = map(int, heading.groups())
        for age in range(3):
            candidate = now.date() - timedelta(days=age)
            if candidate.day == day:
                issued = datetime.combine(candidate, wall_time(hour, minute), timezone.utc)
                return parse_summary(text.encode("ascii"), BulletinRef(ECCC_SUMMARY_URL, issued), now=now)
    except SummaryHeld:
        raise
    except (ValueError, OverflowError) as exc:
        raise SummaryHeld("eccc_public_summary_invalid") from exc
    raise SummaryHeld("eccc_no_current_issue")


def fetch_summary(now: Callable[[], datetime]) -> DailySummary:
    """Read and qualify the official public page once, with no redirect or fallback."""
    before = _utc(now())
    body = _read(ECCC_SUMMARY_URL, deadline=time.monotonic() + READ_SECONDS, media_type="text/html",
                 limit=MAX_HTML_BYTES)
    after = _utc(now())
    if after < before:
        raise SummaryHeld("eccc_invalid_clock")
    return parse_public_summary(body, now=after)
