"""Read and verify the official Camarillo completed local day and its same-date record."""
from __future__ import annotations

from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
import json
import re
from time import monotonic
from typing import Any
from zoneinfo import ZoneInfo

import requests

from src.commands.schema import utc_datetime, utc_text
from src.data._http import fetch_with_retry
from src.two_bot.types import StoryBundle


SOURCE_KEY = "nws_lox_cli_cma"
KIND = "nws_lox_daily_rainfall_record"
_LOCATION = "Camarillo Airport, California"
_MAX_CAPTURE = 256 * 1024
_PRODUCT_ROOT = "https://api.weather.gov/products/"
_INDEX_URL = f"{_PRODUCT_ROOT}types/CLI/locations/CMA"
_PRODUCT_ID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
_MAX_PRODUCT_READS = 4
_PARTIAL = re.compile(r"VALID TODAY AS OF (\d{4}) ([AP]M) LOCAL TIME\.")
_UNITS = "PRECIPITATION (IN)"
_MONTH_NAMES = ("JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER").split()
_TITLE = re.compile(r"\.\.\.THE CAMARILLO AIRPORT CA CLIMATE SUMMARY FOR ([A-Z]+) (\d{1,2}) (\d{4})\.\.\.")
_ROW = re.compile(r"YESTERDAY +(T|[0-9]{1,2}\.[0-9]{2})(R?) +([0-9]{1,2}\.[0-9]{2}) (\d{4}) +")
_NUMERIC_COLUMNS = re.compile(r"(?:-?[0-9]{1,2}\.[0-9]{2}|MM|T)(?: +(?:-?[0-9]{1,2}\.[0-9]{2}|MM|T)){2}")
_COPY_AMOUNT = re.compile(r"(?<![\w.,+−-])([0-9]+(?:\.[0-9]+)?)[ -]inch(?:es)?\b", re.I)
_COPY_RECORD = re.compile(
    r"\b(?:(?:same[- ]date|date) record|record for (?:the|that|this|the same) (?:calendar )?(?:date|day))\b", re.I,
)
_COPY_BROADER_RECORD = re.compile(
    r"\b(?:all[- ]time|wettest|rainiest|forecast|predicted)\b|"
    r"\b(?:state(?:wide)?|regional|county(?:wide)?|national|nationwide|world|global|monthly|annual|storm) "
    r"(?:rainfall )?record\b|\brecord (?:for|across|in) (?:all of )?(?:California|the state|the country)\b|"
    r"\b(?:California|state|county|region|nation|country|world)['’]s\b",
    re.I,
)
_COPY_RATIO = re.compile(
    r"\b(?:(more than|over|nearly|almost|about|exactly) )?"
    r"(doubl(?:e|es|ed|ing)|twice|tripl(?:e|es|ed|ing))\b", re.I,
)
_COPY_OTHER_RATIO = re.compile(
    r"\b(?:thrice|times|[a-z-]*fold|(?:quadrupl|quintupl)[a-z]*|multiplied|percent)\b|[×%]", re.I,
)
_COPY_EXTRA_LINK = re.compile(r"https?:|//|\b(?:[\w-]+[.。．｡])+(?:[^\W\d_]{2,63}|xn--[\w-]+)\b", re.I)


_PACIFIC = ZoneInfo("America/Los_Angeles")
_WEEKDAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_ISSUE = re.compile(r"(\d{3,4}) (AM|PM) (PST|PDT) ([A-Z]{3}) ([A-Z]{3}) (\d{1,2}) (\d{4})")


def require(condition: object, code: str) -> None:
    if not condition:
        raise ValueError(code)


def strict_json(raw: bytes) -> Any:
    def pairs(rows):
        value = {}
        for key, item in rows:
            if key in value:
                raise ValueError("duplicate_json_key")
            value[key] = item
        return value

    def nonfinite(_):
        raise ValueError("invalid_json")

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=nonfinite)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("invalid_json") from exc


def _clock(digits: str, period: str) -> time:
    hour, minute = divmod(int(digits), 100)
    if not 1 <= hour <= 12 or minute >= 60:
        raise ValueError("nws_rainfall_clock")
    return time(hour % 12 + (12 if period == "PM" else 0), minute)


def _local(day: date, value: time, *, zone_label: str | None = None) -> datetime:
    naive = datetime.combine(day, value)
    candidates = [naive.replace(tzinfo=_PACIFIC, fold=fold) for fold in (0, 1)]
    candidates = [candidate for candidate in candidates
                  if candidate.astimezone(UTC).astimezone(_PACIFIC).replace(tzinfo=None) == naive
                  and (zone_label is None or candidate.tzname() == zone_label)]
    utc = {candidate.astimezone(UTC) for candidate in candidates}
    if len(utc) != 1:
        raise ValueError("nws_rainfall_clock")
    return utc.pop()


def _fetch_api_response(source_url: str) -> tuple[bytes, str]:
    """Read one bounded response from the fixed official index or product API."""
    require(source_url == _INDEX_URL or (source_url.startswith(_PRODUCT_ROOT)
            and _PRODUCT_ID.fullmatch(source_url.removeprefix(_PRODUCT_ROOT))),
            "nws_completed_rainfall_url_refused")
    started = monotonic()
    with closing(requests.adapters.HTTPAdapter(max_retries=0)) as transport:
        def send(url, *, headers, timeout, stream):
            # A Session can consume the body of a redirect while preparing its
            # next request. The adapter returns the original streamed response.
            request = requests.Request("GET", url, headers=headers).prepare()
            return transport.send(request, timeout=timeout, stream=stream, verify=True, cert=None, proxies={})

        with fetch_with_retry(
            source_url, request=send, attempts=1, timeout=(5, 8), stream=True,
            headers={"Accept": "application/ld+json", "Accept-Encoding": "identity"},
        ) as response:
            mime = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            require(response.status_code == 200 and response.url == source_url
                    and mime in {"application/ld+json", "application/json"}
                    and response.headers.get("Content-Encoding", "identity").lower() == "identity",
                    "nws_capture_api_unavailable")
            declared = response.headers.get("Content-Length")
            require(declared is None or re.fullmatch(r"[0-9]{1,7}", declared)
                    and 0 < int(declared) <= _MAX_CAPTURE, "nws_capture_size")
            body = bytearray()
            for chunk in response.iter_content(16 * 1024):
                body.extend(chunk)
                # Reject late captures even if the socket never hit its idle timeout.
                require(len(body) <= _MAX_CAPTURE and monotonic() - started <= 15, "nws_capture_api_bound")
            require(monotonic() - started <= 15, "nws_capture_api_bound")
            require(bool(body) and (declared is None or len(body) == int(declared)), "nws_capture_api_incomplete")
    return bytes(body), utc_text(datetime.now(UTC))


@dataclass(frozen=True)
class ClimateDay:
    url: str
    text: bytes
    anchors: tuple[str, ...]
    day: date
    issue: datetime
    amount: Decimal | None
    previous: Decimal | None
    previous_day: date | None
    new_record: bool
    trace: bool = False

    @property
    def lineage(self) -> str:
        return f"nws-lox-cli:cma:{self.day}"

    @property
    def deadline(self) -> datetime:
        # Editorial cutoff only. A calendar-day summary supplies no exact UTC sample time.
        return datetime.combine(self.day + timedelta(days=2), time(), _PACIFIC).astimezone(UTC)


def _api_identity(value: object) -> tuple[str, datetime]:
    require(type(value) is dict, "nws_cli_api_identity")
    assert type(value) is dict
    product_id = value.get("id")
    require(isinstance(product_id, str) and _PRODUCT_ID.fullmatch(product_id)
            and value.get("@id") == f"{_PRODUCT_ROOT}{product_id}"
            and (value.get("productCode"), value.get("issuingOffice"), value.get("wmoCollectiveId"))
                == ("CLI", "KLOX", "CDUS46"), "nws_cli_api_identity")
    timestamp = value.get("issuanceTime")
    if isinstance(timestamp, str) and timestamp.endswith("+00:00"):
        timestamp = timestamp[:-6] + "Z"
    issue = utc_datetime(timestamp)
    require(issue.second == issue.microsecond == 0, "nws_cli_api_identity")
    return value["@id"], issue


@dataclass(frozen=True)
class _ClimateProduct:
    url: str
    issue: datetime
    day: date
    text: bytes
    lines: list[str]
    anchors: tuple[str, ...]


def _decode_product(raw: bytes) -> _ClimateProduct:
    require(0 < len(raw) <= _MAX_CAPTURE, "nws_cli_capture_size")
    value = strict_json(raw)
    url, issue = _api_identity(value)
    require(type(value.get("productText")) is str, "nws_cli_api_identity")
    raw_text = value["productText"].encode("ascii")
    lines = [line.strip() for line in value["productText"].splitlines() if line.strip()]
    header = lines[1] if len(lines) > 1 else ""
    require(len(lines) > 15 and re.fullmatch(r"\d{3}", lines[0])
            and re.fullmatch(rf"CDUS46 KLOX {issue:%d%H%M}(?: (?:COR|CC[A-Z]))?", header)
            and lines[2:5] == ["CLICMA", "CLIMATE REPORT", "NATIONAL WEATHER SERVICE LOS ANGELES/OXNARD"]
            and lines[-1] == "$$" and lines.count("$$") == 1,
            "nws_cli_product")
    title = _TITLE.fullmatch(lines[7])
    require(title is not None and re.fullmatch(r"\.{10,}", lines[6])
            and sum("CLIMATE SUMMARY FOR" in line.upper() for line in lines) == 1, "nws_cli_station_day")
    assert title is not None
    month, day_number, year = title.groups()
    require(month in _MONTH_NAMES, "nws_cli_station_day")
    day = date(int(year), _MONTH_NAMES.index(month) + 1, int(day_number))
    printed = _ISSUE.fullmatch(lines[5])
    require(printed is not None, "nws_cli_issue_clock")
    assert printed is not None
    digits, period, zone, weekday, issued_month, issued_day, issued_year = printed.groups()
    issued_day_value = date(int(issued_year), _MONTHS.index(issued_month) + 1, int(issued_day))
    require(_WEEKDAYS[issued_day_value.weekday()].startswith(weekday)
            and _local(issued_day_value, _clock(digits, period), zone_label=zone) == issue, "nws_cli_issue_clock")

    identity = (header, lines[5], lines[7])
    require(all(raw_text.count(anchor.encode()) == 1 for anchor in identity), "nws_cli_ambiguous_scope")
    return _ClimateProduct(url, issue, day, raw_text, lines, identity)


def parse_capture(raw: bytes, *, allow_unavailable: bool = False) -> ClimateDay:
    return _completed_day(_decode_product(raw), allow_unavailable=allow_unavailable)


def _completed_day(product: _ClimateProduct, *, allow_unavailable: bool) -> ClimateDay:
    require(product.issue.astimezone(_PACIFIC).date() == product.day + timedelta(days=1)
            and not any(line.startswith("VALID TODAY AS OF") for line in product.lines), "nws_cli_incomplete_day")
    try:
        current, previous, previous_day, marked, row = _precipitation(product.lines, product.day)
        anchors = (*product.anchors, _UNITS, row)
        require(all(product.text.count(anchor.encode()) == 1 for anchor in anchors), "nws_cli_ambiguous_scope")
    except ValueError:
        if not allow_unavailable:
            raise
        return ClimateDay(product.url, product.text, product.anchors, product.day, product.issue, None, None, None, False)
    return ClimateDay(
        product.url, product.text, anchors, product.day, product.issue, current, previous, previous_day,
        marked and current is not None and current > previous, trace=current is None,
    )


def _require_partial_today(product: _ClimateProduct) -> None:
    lines = product.lines
    cutoff = _PARTIAL.fullmatch(lines[8])
    require(cutoff is not None and sum(line.startswith("VALID TODAY AS OF") for line in lines) == 1,
            "nws_cli_incomplete_day")
    assert cutoff is not None
    require(_local(product.day, _clock(*cutoff.groups())) <= product.issue
            and lines.count(_UNITS) == lines.count("SNOWFALL (IN)") == 1, "nws_cli_incomplete_day")
    section = lines[lines.index(_UNITS) + 1:lines.index("SNOWFALL (IN)")]
    require(len(section) > 0 and section[0].startswith("TODAY ")
            and sum(line == "TODAY" or line.startswith("TODAY ") for line in section) == 1
            and not any(line == "YESTERDAY" or line.startswith("YESTERDAY ") for line in lines),
            "nws_cli_incomplete_day")


class CurrentProductChanged(ValueError):
    """The public index or edition contradicts the admitted product."""


def fetch_current_completed_day(
    *, reader: Callable[[str], tuple[bytes, str]] | None = None,
    expected_product: tuple[str, datetime] | None = None,
) -> tuple[bytes, str]:
    """Select yesterday's newest completed report from the fixed Camarillo feed."""
    read = _fetch_api_response if reader is None else reader
    index, captured = read(_INDEX_URL)
    as_of = utc_datetime(captured)
    today = as_of.astimezone(_PACIFIC).date()
    feed = strict_json(index)
    require(type(feed) is dict and type(feed.get("@graph")) is list, "nws_cli_index")
    issues: dict[str, datetime] = {}
    for row in feed["@graph"]:
        url, issue = _api_identity(row)
        require(issue <= as_of and issues.get(url, issue) == issue, "nws_cli_index_disagreement")
        issues[url] = issue
    current = sorted(((issue, url) for url, issue in issues.items() if issue.astimezone(_PACIFIC).date() == today),
                     reverse=True)
    require(len({issue for issue, _ in current}) == len(current), "nws_cli_index_disagreement")
    if expected_product is not None:
        expected_url, expected_issue = expected_product
        if (expected_issue, expected_url) not in current:
            raise CurrentProductChanged
    previous_receipt = as_of
    for issue, url in current[:_MAX_PRODUCT_READS]:
        raw, retrieved_at = read(url)
        received = utc_datetime(retrieved_at)
        product = _decode_product(raw)
        require((product.url, product.issue) == (url, issue), "nws_cli_index_disagreement")
        require(received >= previous_receipt and received.astimezone(_PACIFIC).date() == today,
                "nws_cli_discovery_clock")
        previous_receipt = received
        if product.day == today:
            if expected_product == (url, issue):
                raise CurrentProductChanged
            _require_partial_today(product)
            continue
        _completed_day(product, allow_unavailable=True)
        return raw, retrieved_at
    raise ValueError("nws_cli_no_completed_day")


def _precipitation(lines: list[str], day: date) -> tuple[Decimal | None, Decimal, date, bool, str]:
    require(lines.count(_UNITS) == 1 and lines.count("SNOWFALL (IN)") == 1, "nws_cli_precipitation_scope")
    start, end = lines.index(_UNITS), lines.index("SNOWFALL (IN)")
    section = lines[start + 1:end]
    require(len(section) == 5 and all(line.startswith(label) for line, label in zip(
        section[1:], ("MONTH TO DATE ", "SINCE JUL 1 ", "SINCE OCT 1 ", "SINCE JAN 1 "), strict=True,
    )), "nws_cli_precipitation_scope")
    row = _ROW.match(section[0])
    require(row is not None and _NUMERIC_COLUMNS.fullmatch(section[0][row.end():]), "nws_cli_precipitation_row")
    assert row is not None
    amount, marked, old, prior_year = row.groups()
    require(amount != "T" or not marked, "nws_cli_precipitation_row")
    previous_day = day.replace(year=int(prior_year))
    current = None if amount == "T" else Decimal(amount)
    previous = Decimal(old)
    require(previous_day < day and previous > 0, "nws_cli_record_comparison")
    return current, previous, previous_day, bool(marked), section[0]


def observed_bundle(report: ClimateDay, report_sha256: str) -> StoryBundle:
    require(report.new_record, "nws_cli_daily_record_unavailable")
    assert report.amount is not None and report.previous is not None and report.previous_day is not None
    day, old = report.day.isoformat(), report.previous_day.isoformat()
    facts = {"station": _LOCATION, "observed_local_day": day, "prior_same_date_inches": float(report.previous),
             "prior_record_local_day": old, "quality": "operational NWS daily climate report",
             "scope": "Same calendar date at Camarillo Airport; not a regional or all-time record"}
    return StoryBundle(signal_kind=KIND, where=_LOCATION, when=day, event_id=report.lineage,
        headline_metric=dict(label="completed_daily_rainfall", value=float(report.amount), unit="in"),
        current_facts=[dict(label=key, value=value) for key, value in facts.items()],
        raw_signal_dump=dict(source=report.url, evidence=dict(source_product=SOURCE_KEY,
            report_sha256=report_sha256, issue_time=utc_text(report.issue),
            original_precipitation_row=report.anchors[-1])), country="US")


def source_citation(bundle: StoryBundle) -> str | None:
    """Read the original product address bound by retained NWS evidence."""
    raw = bundle.raw_signal_dump
    if bundle.signal_kind != KIND or not isinstance(raw, dict):
        return None
    url = raw.get("source")
    evidence = raw.get("evidence")
    if (not isinstance(evidence, dict) or evidence.get("source_product") != SOURCE_KEY
            or not isinstance(url, str) or not url.startswith(_PRODUCT_ROOT)
            or not _PRODUCT_ID.fullmatch(url.removeprefix(_PRODUCT_ROOT))):
        return None
    return url


def cited_body(text: str, url: str | None) -> str | None:
    """Separate the exact terminal product link from otherwise unlinked prose."""
    parts = text.rsplit(maxsplit=1)
    if url is None or len(parts) != 2 or parts[1] != url or _COPY_EXTRA_LINK.search(parts[0]):
        return None
    return parts[0]


def copy_hold(text: str, bundle: StoryBundle) -> str | None:
    """Check the local-day comparison before a required model can be called."""
    code = "nws_cli_daily_record_copy_scope"
    if len(text) > 280:
        return code
    try:
        facts = {fact["label"]: fact["value"] for fact in bundle.current_facts}
        day = date.fromisoformat(facts["observed_local_day"])
        previous_day = date.fromisoformat(facts["prior_record_local_day"])
        current = Decimal(str(bundle.headline_metric["value"]))
        previous = Decimal(str(facts["prior_same_date_inches"]))
        if (bundle.when != day.isoformat() or bundle.where != _LOCATION
                or bundle.headline_metric["unit"] != "in" or (previous_day.month, previous_day.day) != (day.month, day.day)
                or previous_day >= day or not current.is_finite() or not previous.is_finite()
                or not current > previous > 0):
            return code
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return code

    # The linked final text is checked as a whole. Ignore the product UUID
    # when testing prose quantities, and reject missing or additional links.
    body = cited_body(text, source_citation(bundle))
    if body is None:
        return code
    if (not re.search(r"\bCamarillo Airport\b", body, re.I)
            or not re.search(r"\b(?:NWS|National Weather Service)\b", body, re.I)
            or not re.search(r"\brain(?:fall)?\b", body, re.I) or _COPY_BROADER_RECORD.search(body)):
        return code

    amounts = list(_COPY_AMOUNT.finditer(body))
    record = _COPY_RECORD.search(body)
    if len(amounts) != 2 or record is None or [Decimal(m[1]) for m in amounts] != [current, previous]:
        return code
    if record.start() <= amounts[0].end():
        return code

    month = _MONTH_NAMES[day.month - 1]
    abbreviation = r"Sept?\.?" if month == "SEPTEMBER" else rf"{month[:3]}\.?"
    month_label = rf"(?:{month}|{abbreviation})"
    day_number = f"0?{day.day}" if day.day < 10 else str(day.day)
    observed_date = re.compile(
        rf"\b(?:(?:{month_label} {day_number}|{day_number} {month_label})(?:,? ([0-9]{{4}}))?|{day.isoformat()})\b",
        re.I,
    )
    comparator = min(amounts[1].start(), record.start())
    dated = observed_date.search(body, 0, comparator)
    if dated is None or dated[1] not in (None, str(day.year)):
        return code

    remainder = body[:dated.start()] + body[dated.end():]
    remainder = _COPY_AMOUNT.sub("", remainder)
    old_year = str(previous_day.year)
    if re.findall(r"[0-9]+", remainder) != [old_year] or not re.search(rf"\b{old_year}\b", body[dated.end():]):
        return code

    if _COPY_OTHER_RATIO.search(body):
        return code
    for ratio in _COPY_RATIO.finditer(body):
        qualifier = ratio[1].lower() if ratio[1] else None
        factor = 3 if ratio[2].lower().startswith("tripl") else 2
        if not (current > factor * previous if qualifier in {"more than", "over"}
                else qualifier in {None, "exactly"} and current == factor * previous):
            return code
    return None
