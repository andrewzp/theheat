"""Local writer source for the Observatory's retained September–November record."""
from __future__ import annotations

import argparse
from collections import defaultdict
from collections.abc import Callable
import csv
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from html.parser import HTMLParser
from io import StringIO
import json
import re
from zoneinfo import ZoneInfo

from src.commands.preview_ingress import safe_environment
from src.commands.schema import CommandError, utc_datetime, utc_text
from src.storage import postgres_projection as p
from src.storage.retained_reports import RetainedReportSession, hold_current_report_heads, identifier, require, sha
from src.two_bot.sourced_generation import refuse
from src.two_bot.types import StoryBundle

SOURCE_KEY = "hko_autumn_record"
KIND = "hko_autumn_temperature_record"
REFERENCE_KEY = "hko_retained_report"
PUBLISHER = "Hong Kong Observatory"
ARCHIVE = "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=CLMTEMP&rformat=csv&station=HKO"
ISSUE_URL = re.compile(
    r"https://www\.info\.gov\.hk/gia/general/(?P<year>[0-9]{4})12/(?P<day>[0-9]{2})/"
    r"P(?P=year)12(?P=day)[0-9]{5}\.htm",
)
CURRENT = re.compile(
    r"warmest autumn on record from September to November ([0-9]{4})\. "
    r"The mean temperature of ([0-9]{2}\.[0-9]) degrees, mean minimum temperature",
)
HISTORY = re.compile(
    r"warmest autumn on record from September to November ([0-9]{4})\. "
    r"The mean temperature of ([0-9]{2}\.[0-9]) degrees and mean minimum temperature",
)
ISSUE_CLOCK = re.compile(r"Ends/([A-Za-z]+), December ([0-9]{1,2}), ([0-9]{4}) Issued at HKT ([0-9]{2}):([0-9]{2})")
NOVEMBER_TABLE = re.compile(r"https://www\.weather\.gov\.hk/wxinfo/pastwx/metob([0-9]{4})11\.htm")
HK = ZoneInfo("Asia/Hong_Kong")
_TENTH = Decimal("0.1")
_ARCHIVE_LIMIT = 2 * 1024 * 1024
_AUTUMN_PERIOD = r"(?:September|Sep\.?|Sept\.?)\s*(?:[–—-]|through|to)\s*(?:November|Nov\.?)"
_AFFIRMATIVE_COMPARISON = re.compile(
    rf"\s*(?:(?:(?:in|from|over|for|during|this)\s+)?{_AUTUMN_PERIOD}(?:\s+[0-9]{{4}})?)?\s*"
    r"(?:[,;.–—]\s*)?(?:(?:and|which|that|it)\s+)?"
    r"(?P<action>edging\s+(?:past|above)|edged\s+past|beat(?:ing)?|broke|break(?:s|ing)|"
    r"topp(?:ed|ing)|tops?|surpass(?:ed|es|ing)|exceed(?:ed|s|ing))\s+"
    r"(?:(?:the|its)\s+)?(?:(?:previous|prior|old|earlier)\s+)?(?:[0-9]{4}(?:['’]s)?\s+)?"
    r"(?:(?:autumn\s+)?(?:record|mark)(?:\s+of)?\s+)?",
    re.I,
)


class ReportText(HTMLParser):
    """Visible English text from the retained bulletin. Ignore scripts and styles."""

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden -= 1

    def handle_data(self, data):
        if self.hidden == 0:
            self.parts.append(data)


def _text(raw: bytes) -> str:
    require(0 < len(raw) <= 256 * 1024, "hko_report_size")
    parser = ReportText()
    parser.feed(raw.decode("utf-8"))
    parser.close()
    return " ".join(" ".join(parser.parts).split())


def _single(pattern, text):
    matches = pattern.findall(text)
    require(len(matches) == 1, "hko_report_identity")
    return matches[0]


class HkoTable(HTMLParser):
    def __init__(self, attribute: str, description: str, *, shape_error: str) -> None:
        super().__init__()
        self.attribute = attribute
        self.description = description
        self.shape_error = shape_error
        self.active = False
        self.tables: list[list[list[tuple[dict[str, str | None], str]]]] = []
        self.rows: list[list[tuple[dict[str, str | None], str]]] = []
        self.row: list[tuple[dict[str, str | None], str]] | None = None
        self.cell: tuple[str, dict[str, str | None], list[str]] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            require(not self.active, self.shape_error)
            if dict(attrs).get(self.attribute) == self.description:
                self.active = True
                self.rows = []
        if not self.active:
            return
        if tag == "tr":
            require(self.row is None, self.shape_error)
            self.row = []
        elif tag in {"td", "th"}:
            require(self.row is not None and self.cell is None and len(dict(attrs)) == len(attrs),
                    self.shape_error)
            self.cell = (tag, dict(attrs), [])
        elif self.cell is not None and tag == "br":
            self.cell[2].append(" ")
        elif tag in {"script", "style"}:
            raise ValueError(self.shape_error)

    def handle_endtag(self, tag):
        if not self.active:
            return
        if tag in {"td", "th"}:
            require(self.row is not None and self.cell is not None and self.cell[0] == tag,
                    self.shape_error)
            assert self.row is not None and self.cell is not None
            self.row.append((self.cell[1], " ".join("".join(self.cell[2]).split())))
            self.cell = None
        elif tag == "tr":
            require(self.cell is None, self.shape_error)
            if self.row is not None:
                self.rows.append(self.row)
                self.row = None
        elif tag == "table":
            require(self.row is None and self.cell is None, self.shape_error)
            self.active = False
            self.tables.append(self.rows)

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[2].append(data)


def _november_daily(raw: bytes, year: int, reported_mean: Decimal) -> list[Decimal]:
    require(0 < len(raw) <= 256 * 1024, "hko_november_table_size")
    parser = HkoTable("summary", f"This table lists summary of meteorological observations in Hong Kong for November, {year}",
                      shape_error="hko_november_table_shape")
    parser.feed(raw.decode("iso-8859-1"))
    parser.close()
    # The publisher uses the same summary on its separate visibility/wind table.
    temperature = [table for table in parser.tables if any(
        attrs.get("id") == "tme" for row in table for attrs, _ in row)]
    require(not parser.active and len(temperature) == 1 and len(temperature[0]) == 35,
            "hko_november_table_shape")
    dates, headers, *rows = temperature[0]
    require([value for attrs, value in dates if attrs.get("id") == "date"] == ["Date November"]
            and [(attrs.get("colspan"), value) for attrs, value in dates if attrs.get("id") == "tt"]
                == [("3", "Air Temperature")]
            and [(attrs["id"], value) for attrs, value in headers if attrs.get("id") in {"tma", "tme", "tmi"}]
                == [("tma", "Maximum (deg. C)"), ("tme", "Mean (deg. C)"), ("tmi", "Minimum (deg. C)")],
            "hko_november_table_columns")

    def reading(row, column: str) -> Decimal:
        values = [value for attrs, value in row if attrs.get("headers") == f"{column} d32"]
        require(len(values) == 1 and re.fullmatch(r"-?[0-9]{1,2}\.[0-9]", values[0]),
                "hko_november_table_columns")
        return Decimal(values[0])

    station = rows[-1]
    require([value for attrs, value in station if attrs.get("headers") == "place"] == [PUBLISHER],
            "hko_november_table_station")
    require([value for attrs, value in rows[30] if attrs.get("id") == "d32"] == ["Mean/Total"]
            and reading(rows[30], "tme") == reported_mean,
            "hko_november_table_mean")
    days = []
    for day, row in enumerate(rows[:30], 1):
        require([value for attrs, value in row if attrs.get("id") == f"d{day}"] == [str(day)],
                "hko_november_table_days")
        mean = reading(row, "tme")
        require(reading(row, "tmi") <= mean <= reading(row, "tma"), "hko_november_table_range")
        days.append(mean)
    require((sum(days, Decimal(0)) / 30).quantize(_TENTH, ROUND_HALF_UP) == reported_mean,
            "hko_november_table_mean")
    return days


def _history(raw: bytes, year: int) -> tuple[dict[int, int], list[Decimal], list[Decimal]]:
    require(0 < len(raw) <= _ARCHIVE_LIMIT, "hko_archive_size")
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    next(reader, None)
    require(next(reader, None) == ["Daily Mean Temperature (°C) at the Hong Kong Observatory"]
        and next(reader, None) == ["年/Year", "月/Month", "日/Day", "數值/Value", "數據完整性/data Completeness"],
        "hko_archive_identity")
    autumns: dict[int, dict[date, Decimal | None]] = defaultdict(dict)
    last: date | None = None
    for row in reader:
        if row == ["*** 沒有數據/unavailable"]:
            require(list(reader) == [["# 數據不完整/data incomplete"], ["C 數據完整/data Complete"]],
                    "hko_archive_identity")
            break
        if row == ["1900", "2", "29", "***", ""]:
            continue
        require(len(row) == 5, "hko_archive_identity")
        y, m, d, amount, flag = row
        day = date(int(y), int(m), int(d))
        require((last is None or last < day) and 1884 <= day.year <= year, "hko_archive_date")
        last = day
        require(amount == "***" and not flag or flag == "C" and re.fullmatch(r"-?[0-9]{1,2}\.[0-9]", amount),
                "hko_archive_quality")
        if day.month in (9, 10, 11):
            autumns[day.year][day] = None if amount == "***" else Decimal(amount)
    else:
        raise ValueError("hko_archive_identity")
    require(last in (date(year, 10, 31), date(year, 11, 30)), "hko_archive_currentness")
    complete = {}
    for earlier in range(1884, year):
        rows = autumns[earlier]
        if earlier in range(1940, 1947):
            require(all(value is None for value in rows.values()), "hko_archive_gap_changed")
            continue
        valid = [v for v in rows.values() if v is not None]
        require(len(valid) == len(rows) == 91, "hko_archive_gap_changed")
        complete[earlier] = int(sum(valid, Decimal(0)) * 10)
    expected_days = 91 if last == date(year, 11, 30) else 61
    current = [v for v in autumns[year].values() if v is not None]
    require(len(current) == len(autumns[year]) == expected_days, "hko_archive_currentness")
    return complete, current[:61], current[61:]


def observation(*, issue_url: str, current_report: bytes, old_report: bytes, archive: bytes,
                captured: datetime, report_hash: str,
                november_table: bytes | None = None,
                archive_captured: datetime | None = None) -> tuple[StoryBundle, datetime, dict[int, int]]:
    match = ISSUE_URL.fullmatch(issue_url)
    require(match is not None, "hko_report_identity")
    assert match is not None
    current = _text(current_report)
    year, mean = _single(CURRENT, current)
    weekday, day, stamp_year, hour, minute = _single(ISSUE_CLOCK, current)
    issued = datetime(int(year), 12, int(day), int(hour), int(minute), tzinfo=HK)
    require(int(year) > 1947 and stamp_year == year == match[1]
            and int(match[2]) == int(day) and issued.strftime("%A") == weekday
            and 1 <= int(day) <= 7 and issued <= captured, "hko_report_clock")
    prior_year, prior_mean = _single(HISTORY, _text(old_report))
    history, current_rows, november_days = _history(archive, int(year))
    peak = max(history.values())
    leaders = [earlier for earlier, total in history.items() if total == peak]
    require(len(leaders) == 1, "hko_archive_comparison")
    highest_year, highest_mean = leaders[0], Decimal(peak) / 910
    prior = Decimal(prior_mean)
    require(highest_year == int(prior_year) and highest_mean.quantize(_TENTH, ROUND_HALF_UP) == prior,
            "hko_archive_comparison")
    november = Decimal(_single(re.compile(r"The monthly mean temperature of ([0-9]{2}\.[0-9]) degrees,"), current))
    midpoint = sum(current_rows, Decimal(0)) + 30 * november
    mean_value = Decimal(mean)
    low, high = (midpoint - Decimal("1.50")) / 91, (midpoint + Decimal("1.50")) / 91
    require(mean_value > prior and low > highest_mean
            and low.quantize(_TENTH, ROUND_HALF_UP) == high.quantize(_TENTH, ROUND_HALF_UP) == mean_value,
            "hko_report_comparison")
    if november_days:
        require(archive_captured is not None and archive_captured.utcoffset() is not None
                and archive_captured >= datetime(int(year), 12, 1, tzinfo=HK), "hko_open_november_clock")
        require((sum(november_days, Decimal(0)) / 30).quantize(_TENTH, ROUND_HALF_UP) == november,
                "hko_open_november_mean")
    if november_table is not None:
        table_days = _november_daily(november_table, int(year), november)
        require(not november_days or november_days == table_days, "hko_open_november_disagreement")
        november_days = table_days
    if november_days:
        daily_mean = (sum(current_rows, Decimal(0)) + sum(november_days, Decimal(0))) / 91
        require(daily_mean > highest_mean and daily_mean.quantize(_TENTH, ROUND_HALF_UP) == mean_value,
                "hko_november_season_comparison")
    end = f"{year}-11-30"
    bundle = StoryBundle(signal_kind=KIND, event_id=f"hko-hq-autumn:{year}", when=end,
        where="Hong Kong Observatory, Hong Kong", country="HK",
        headline_metric={"label": "reported_autumn_mean_temperature", "value": float(mean_value), "unit": "°C"},
        current_facts=[{"label": key, "value": value} for key, value in {
            "period": f"September–November {year}", "reported_previous_autumn_mean_c": float(prior),
            "previous_autumn_record_year": highest_year, "publisher": PUBLISHER,
            "period_scope": "Hong Kong Observatory station, autumn mean, with reported current figure",
            "public_source_url": issue_url,
        }.items()],
        raw_signal_dump={"source": issue_url, "evidence": {"source_product": SOURCE_KEY, "report_sha256": report_hash}})
    return bundle, issued.astimezone(UTC) + timedelta(hours=36), history


def copy_hold(text: str, bundle: StoryBundle) -> str | None:
    code = "hko_autumn_copy_scope"
    try:
        source = bundle.raw_signal_dump["source"]
        facts = {fact["label"]: fact["value"] for fact in bundle.current_facts}
        require(ISSUE_URL.fullmatch(source) and facts["public_source_url"] == source, code)
        parts = text.rsplit(maxsplit=1)
        require(len(parts) == 2 and parts[1] == source and len(text) <= 280, code)
        body = parts[0]
        require(not re.search(r"https?:|//|\b[\w.-]+\.[a-z]{2,}\b", body, re.I), code)
        current = Decimal(str(bundle.headline_metric["value"]))
        old = Decimal(str(facts["reported_previous_autumn_mean_c"]))
        year = str(facts["previous_autumn_record_year"])
        values = list(re.finditer(r"(?<![\w.,+−-])([0-9]{2}\.[0-9])\s*°C\b", body))
        require([Decimal(val[1]) for val in values] == [current, old], code)
        comparison = body[values[0].end():values[1].start()]
        relation = _AFFIRMATIVE_COMPARISON.fullmatch(comparison)
        require(relation is not None, code)
        assert relation is not None
        lead = body[:values[0].start()] + comparison[:relation.start("action")]
        comparator = comparison[relation.end("action"):] + body[values[1].end():]
        require(re.findall(r"\d+", lead) in ([], [bundle.when[:4]])
            and re.findall(r"\d+", comparator) == [year], code)
        require(re.search(r"\bHong Kong\b", body, re.I)
            and re.search(r"\b(?:Observatory|HKO)\b", body)
            and re.search(r"\b(?:warmest autumn on record|autumn (?:temperature )?record)\b", body, re.I)
            and re.search(rf"\b{_AUTUMN_PERIOD}\b", body, re.I)
            and not re.search(r"\b(?:not|never|didn['’]t|wasn['’]t|tie[ds]?|tying|below|coldest|"
                              r"(?:still\s+(?:holds|stands))|unbroken|global|annual|forecast|"
                              r"hottest\s+day|heat\s*wave)\b", body, re.I), code)
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError):
        return code
    return None


def validate_reference(value):
    refuse(type(value) is dict and set(value) == {"lineage_id", "report_sha256"}, "hko_report_reference")
    try:
        identifier(value["lineage_id"])
        sha(value["report_sha256"])
    except ValueError:
        raise CommandError("hko_report_reference", "Select the exact retained Observatory report") from None
    return value


def _replay(authority, connection, reference, *, deadline: str, now: datetime):
    refuse(authority.environment == "local", "hko_report_local_only")
    ref = validate_reference(reference)
    session = RetainedReportSession(authority.projections)
    try:
        hold_current_report_heads(connection, ref["lineage_id"])
        head = session._head(connection, ref["lineage_id"])
        require(head is not None and head[0].canonical_sha256 == ref["report_sha256"], "report_head_changed")
        assert head is not None
        report = head[1]["document"]
        require(report["publisher"] == PUBLISHER and report["original_language"] == "en"
                and report["upstream_lineage_refs"] == [] and report["legacy_metadata"] is None, "hko_report_identity")
        originals = {}
        issue_url = report["source_url"]
        issue_match = ISSUE_URL.fullmatch(issue_url)
        require(issue_match is not None, "hko_report_identity")
        assert issue_match is not None
        for artifact in report["artifact_refs"]:
            _, wrapper, raw = session.read_artifact(artifact, _connection=connection)
            meta = wrapper["metadata"]
            url = meta["source_url"]
            old = isinstance(url, str) and re.fullmatch(r"https://www\.hko\.gov\.hk/en/wxinfo/pastwx/([0-9]{4})/ywx\1\.htm", url)
            november = isinstance(url, str) and NOVEMBER_TABLE.fullmatch(url)
            if meta["original_artifact_id"] is not None or not (url in (issue_url, ARCHIVE) or old or november):
                continue
            if november:
                require(november[1] == issue_match["year"], "hko_november_table_year")
            key = "current" if url == issue_url else "archive" if url == ARCHIVE else "november" if november else "prior"
            require(key not in originals and meta["media_type"] == ("text/plain" if key == "archive" else "text/html"),
                    "hko_report_identity")
            originals[key] = (meta, raw)
        require({"current", "archive", "prior"}.issubset(originals), "hko_report_identity")
        issue_meta = originals["current"][0]
        require(issue_meta["retrieved_at"] == report["captured_at"], "hko_report_identity")
        captured = utc_datetime(issue_meta["retrieved_at"])
        require(all(utc_datetime(meta["retrieved_at"]) <= now for meta, _ in originals.values()), "hko_report_clock")
        if "november" in originals:
            month_end = datetime(int(issue_match["year"]), 12, 1, tzinfo=HK)
            require(utc_datetime(originals["november"][0]["retrieved_at"]) >= month_end, "hko_november_table_clock")
        bundle, window, history = observation(issue_url=issue_url, current_report=originals["current"][1],
            old_report=originals["prior"][1], archive=originals["archive"][1], captured=captured,
            report_hash=ref["report_sha256"], november_table=originals["november"][1] if "november" in originals else None,
            archive_captured=utc_datetime(originals["archive"][0]["retrieved_at"]))
        require(ref["lineage_id"] == f"hk-autumn-{issue_match['year']}12{issue_match['day']}:hko", "hko_report_identity")
        year = next(fact["value"] for fact in bundle.current_facts if fact["label"] == "previous_autumn_record_year")
        require(originals["prior"][0]["source_url"].endswith(f"/{year}/ywx{year}.htm"), "hko_report_identity")
    except (ValueError, UnicodeError, csv.Error, KeyError, TypeError, OverflowError):
        raise CommandError("hko_report_evidence_changed", "Refresh the retained Observatory record") from None
    refuse(captured <= now < utc_datetime(deadline) <= window, "hko_report_review_expired")
    previous = next(fact["value"] for fact in bundle.current_facts if fact["label"] == "reported_previous_autumn_mean_c")
    revision = p._sha(p._canonical([bundle.event_id, bundle.headline_metric["value"], year, previous]))
    return dict(schema_version=1, source_key=SOURCE_KEY, source_revision=revision, captured_at=utc_text(captured),
        useful_until=deadline, urgent=True, bundle=bundle.to_dict(), save=dict(legacy_type=KIND, event_id=bundle.event_id,
            score=None, city="", tweet_date="", cooldown_exempt=False,
            review_context={REFERENCE_KEY: ref}, evaluator_metadata=None)), history


def assert_current(authority, connection, value, now) -> dict[int, int]:
    from src.commands import postgres_sourced_generation as generation

    ref = value["save"]["review_context"][REFERENCE_KEY]
    actual, history = _replay(authority, connection, ref, deadline=value["useful_until"], now=now)
    refuse(actual == value, "hko_report_evidence_changed")
    generation.hold_retained_deadline(connection, actual, code="hko_report_deadline_extension")
    return history


def review_target(draft: dict) -> bool:
    review = draft.get("review_context")
    writer = review.get("two_bot") if isinstance(review, dict) else None
    bundle = writer.get("bundle") if isinstance(writer, dict) else None
    return (draft.get("type") == KIND or str(draft.get("event_id", "")).startswith("hko-hq-autumn:")
            or isinstance(review, dict) and REFERENCE_KEY in review
            or isinstance(bundle, dict) and bundle.get("signal_kind") == KIND)


def verify_draft_review(authority, connection, draft: dict, *, now: datetime) -> datetime:
    """Reopen the exact generation source before this local text is reviewed or approved."""
    from src.commands import postgres_revision_checks as revisions, postgres_sourced_generation as generation

    refuse(authority.environment == "local", "hko_report_local_only")
    try:
        _, retained, captured = revisions.source(connection, draft)
        brief = generation.document(generation.read(connection, generation.INPUT, retained["brief_id"]))
        require(brief["source_key"] == SOURCE_KEY and draft["type"] == KIND
                and draft["review_context"][REFERENCE_KEY] == brief["save"]["review_context"][REFERENCE_KEY],
                "hko_report_identity")
        deadline = min(utc_datetime(retained["source_useful_until"]), utc_datetime(retained["provenance_useful_until"]))
        bundle = StoryBundle(**captured["bundle"])
    except (ValueError, TypeError, KeyError, AttributeError):
        raise CommandError("hko_report_evidence_changed", "Refresh the retained Observatory record") from None
    refuse(now < deadline, "hko_report_review_expired")
    assert_current(authority, connection, brief, now)
    hold = copy_hold(draft["text"], bundle)
    if hold:
        raise CommandError(hold, "Keep the Observatory's verified autumn comparison and exact source link")
    return deadline


def enroll(authority, reference, *, useful_until: str, clock: Callable[[], datetime]):
    from src.commands import postgres_sourced_generation as generation

    safe_environment()
    refuse(authority.environment == "local", "hko_report_local_only")
    deadline = utc_text(utc_datetime(useful_until))
    with authority.projections._connection(writing=True) as connection:
        authority._validate(connection)
        _, state = authority._state(connection, lock=True)
        refuse((state.get("publication_control") or {}).get("enabled") is not True, "candidate_publication_must_be_paused")
        now = clock()
        refuse(utc_datetime(deadline) - now > timedelta(minutes=10), "generation_window_or_request_invalid")
        replayed, _ = _replay(authority, connection, reference, deadline=deadline, now=now)
        value = generation.document(replayed)
        brief = p._sha(p._canonical(value))
        retained = generation.hold_retained_deadline(connection, value, code="hko_report_deadline_extension")
        refuse(brief in retained or len(retained) < generation.REVISION_INPUT_LOOKUP_LIMIT, "generation_purchase_lookup_bound")
        generation.record(connection, generation.INPUT, brief, value)
    return dict(brief_id=brief, brief_sha256=brief, useful_until=deadline, required_checks="pending",
                publication_approved=False)


def main() -> int:
    from src.commands.postgres_authority import PostgresCommandAuthority

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket-directory", required=True)
    parser.add_argument("--database-port", type=int, required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--lineage-id", required=True)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--review-until", required=True)
    args = parser.parse_args()
    try:
        safe_environment()
        authority = PostgresCommandAuthority(socket_directory=args.socket_directory, port=args.database_port,
            database=args.database, user=args.user, environment="local")
        result = enroll(authority, {"lineage_id": args.lineage_id, "report_sha256": args.report_sha256},
                        useful_until=args.review_until, clock=lambda: datetime.now(UTC))
    except (OSError, ValueError):
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
