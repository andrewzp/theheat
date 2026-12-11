"""Enroll the reviewed December 7 Hong Kong daily minimum in the local writer."""

import argparse
from calendar import monthrange
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from posixpath import normpath
import re
from urllib.parse import parse_qs, unquote, urlsplit
from zoneinfo import ZoneInfo

from src.commands.hko_autumn_generation import HkoTable, _text
from src.commands.preview_ingress import safe_environment
from src.commands.schema import CommandError, utc_datetime, utc_text
from src.storage import postgres_projection as p
from src.storage.retained_reports import RetainedReportSession, hold_current_report_heads, require
from src.two_bot.sourced_generation import refuse
from src.two_bot.types import StoryBundle

SOURCE_KEY = "hko_daily_minimum"
KIND = "hko_daily_minimum_record"
REFERENCE_KEY = "hko_daily_minimum_report"
EVENT_ID = "hko-hq-daily-minimum:2026-12-07"
EXPIRY = "hko_daily_review_expired"
CHANGED = "hko_daily_evidence_changed"
COPY_HOLD = "hko_daily_copy_scope"
LINEAGE = "hko:2026-12-07:december-daily-minimum"
REPORT = "292dc554d2dfe952732f3b74ed60990fc05a171dd4f1fd5260f57f30b5dde76c"
OBSERVED = ("https://data.weather.gov.hk/weatherAPI/opendata/opendata.php"
            "?dataType=RYES&lang=en&date=20261207")
BULLETIN = "https://www.info.gov.hk/gia/wr/202612/08/P2026120800040.htm"
NORMALS = "https://www.weather.gov.hk/en/cis/normal/1991_2020/dnormal12.htm"
COPY = ("Hong Kong Observatory’s low on Dec. 7 was 25.2°C (77.4°F), its warmest December low on record "
        "and 4.2°C above the usual daytime high for that date.")
_ARTIFACTS = {
    OBSERVED: ("application/json", "4f574778b4e80be7f28bcce022803d1d503ea4e4b29409be734a3fe772277d62"),
    BULLETIN: ("text/html", "7cc550e906ee2d21e12de9878eed62223029bb9a95bebd7a29157aa949b085f3"),
    NORMALS: ("text/html", "0ee835bfc977092378420cac54da88e68b6bfed6824c63cde63665770b437dc0"),
}
_ISSUED = utc_datetime("2026-12-07T16:45:00Z")
_DAY = date(2026, 12, 7)
_HK = ZoneInfo("Asia/Hong_Kong")
_MONTHS = ("January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December")
_NORMAL = "the 30 years from 1991 to 2020 for the 5-day period centred on the day specified"


def _temperature(raw: object) -> Decimal:
    if not isinstance(raw, str) or not re.fullmatch(r"-?[0-9]{1,2}\.[0-9]", raw):
        raise ValueError("hko_daily_temperature_shape")
    return Decimal(raw)


def _unique_json(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("hko_daily_observation_ambiguous")
    return result


def normal_maxima(normals: bytes, month_number: int) -> dict[int, Decimal]:
    """Read the dated HKO normal maxima present in one official monthly table."""
    require(type(month_number) is int and 1 <= month_number <= 12, "hko_daily_normal_date")
    month = _MONTHS[month_number - 1]
    require(_NORMAL in _text(normals), "hko_daily_normal_period")
    parser = HkoTable("title", f"This table lists Daily Normals of the meteorological elements for Hong Kong, {month} 1991-2020",
                      shape_error="hko_daily_normal_table")
    parser.feed(normals.decode("utf-8"))
    parser.close()
    tables = [table for table in parser.tables if any(attrs.get("id") == "tmax"
              for line in table for attrs, _ in line)]
    require(not parser.active and len(tables) == 1 and len(tables[0]) >= 4, "hko_daily_normal_table")
    title, temperature_header, *body = tables[0]
    require([(attrs.get("id"), attrs.get("rowspan")) for attrs, _ in title[:3]]
            == [("date", "2"), ("press", "2"), ("temp", None)]
            and title[2][0].get("colspan") == "3"
            and [(attrs.get("id"), label) for attrs, label in temperature_header]
            == [("tmax", "Mean Maximum (deg. C)"), ("tmean", "Mean (deg. C)"), ("tmin", "Mean Minimum (deg. C)")],
            "hko_daily_normal_columns")
    require([label for _, label in body[-1]] == ["Observed at", "Hong Kong Observatory"]
            and body[-1][1][0].get("colspan") == "9", "hko_daily_normal_station")
    days = body[:-1]
    require(all(len(line) == 10 and all("rowspan" not in attrs and "colspan" not in attrs for attrs, _ in line)
                for line in days), "hko_daily_normal_date")
    labels = {f"{day}-{month[:3]}": day for day in range(1, monthrange(2000, month_number)[1] + 1)}
    if month_number == 2:
        # The Observatory spells just this calendar row with a space.
        labels["29 Feb"] = 29
    output = {}
    for line in days:
        day = labels.get(line[0][1])
        require(day is not None and day not in output, "hko_daily_normal_date")
        assert day is not None
        output[day] = _temperature(line[2][1])
    return output


def completed_day_low(observed: bytes, *, day: date, retrieved_at: datetime) -> tuple[Decimal, datetime]:
    """Return the provisional Observatory low and the printed bulletin instant."""
    require(0 < len(observed) <= 64 * 1024, "hko_daily_observation_bound")
    row = json.loads(observed, object_pairs_hook=_unique_json)
    following = day + timedelta(days=1)
    require(isinstance(row, dict) and row.get("ReportTimeInfoDate") == day.strftime("%Y%m%d")
            and row.get("BulletinDate") == following.strftime("%Y%m%d"), "hko_daily_observation_date")
    clock = row.get("BulletinTime")
    require(isinstance(clock, str) and re.fullmatch(r"[0-9]{4}", clock), "hko_daily_observation_clock")
    dispatch = datetime.combine(following, time(int(clock[:2]), int(clock[2:])), _HK)
    require(retrieved_at.tzinfo is not None and retrieved_at >= dispatch, "hko_daily_observation_clock")
    require(row.get("NoteDesc3") == "The data displayed is provisional. Only limited data validation has been carried out.",
            "hko_daily_observation_quality")
    low = _temperature(row.get("HKOReadingsMinTemp"))
    require(low <= _temperature(row.get("HKOReadingsMaxTemp")), "hko_daily_observation_order")
    return low, dispatch


def daily_comparison(observed: bytes, normals: bytes, *, day: date, retrieved_at: datetime) -> tuple[Decimal, Decimal]:
    """Return the completed Observatory low and its same-day 1991–2020 mean maximum."""
    low, _ = completed_day_low(observed, day=day, retrieved_at=retrieved_at)
    maximum = normal_maxima(normals, day.month)
    require(day.day in maximum, "hko_daily_normal_date")
    return low, maximum[day.day]


def validate_reference(value):
    refuse(value == {"lineage_id": LINEAGE, "report_sha256": REPORT}, "hko_daily_report_reference")
    return value


def copy_hold(text: str, bundle: StoryBundle) -> str | None:
    if (bundle.event_id != EVENT_ID or bundle.when != "2026-12-07"
            or (bundle.raw_signal_dump or {}).get("source") != BULLETIN
            or text != f"{COPY}\n{BULLETIN}"):
        return COPY_HOLD
    return None


def names_reviewed_report(bundle: dict, source_revision: str) -> bool:
    if source_revision == REPORT:
        return True
    raw = bundle.get("raw_signal_dump")
    evidence = raw.get("evidence") if isinstance(raw, dict) else None
    if isinstance(evidence, dict) and evidence.get("report_sha256") == REPORT:
        return True
    urls = [raw.get("source")] if isinstance(raw, dict) else []
    urls.extend(fact.get("value") for fact in bundle.get("current_facts") or []
                if isinstance(fact, dict) and fact.get("label") in {"public_source_url", "public_advisory_url", "source_url"})
    for url in urls:
        if not isinstance(url, str):
            continue
        try:
            parts = urlsplit(url.strip())
            host = (parts.hostname or "").rstrip(".")
            path = normpath("/" + unquote(parts.path, errors="strict").lstrip("/"))
            report_path = urlsplit(BULLETIN).path
            if host in {"www.info.gov.hk", "info.gov.hk"} and path in (report_path, report_path[:-4] + "p.htm"):
                return True
            if host == "data.weather.gov.hk" and path == urlsplit(OBSERVED).path:
                query = parse_qs(parts.query)
                if "RYES" in query.get("dataType", []) and "20261207" in query.get("date", []):
                    return True
        except ValueError:
            continue
    return False


def _replay(authority, connection, reference, *, deadline: str, now: datetime):
    refuse(authority.environment == "local", "hko_daily_local_only")
    ref = validate_reference(reference)
    session = RetainedReportSession(authority.projections)
    try:
        hold_current_report_heads(connection, LINEAGE)
        head = session._head(connection, LINEAGE)
        require(head is not None and head[0].canonical_sha256 == REPORT, CHANGED)
        assert head is not None
        report = head[1]["document"]
        captured = utc_datetime(report["captured_at"])
        originals = {}
        for artifact in report["artifact_refs"]:
            _, wrapper, body = session.read_artifact(artifact, _connection=connection)
            meta = wrapper["metadata"]
            if meta["original_artifact_id"] is not None:
                continue
            url = meta["source_url"]
            require(url in _ARTIFACTS and url not in originals, CHANGED)
            kind, digest = _ARTIFACTS[url]
            retrieved = utc_datetime(meta["retrieved_at"])
            require(meta["media_type"] == kind and sha256(body).hexdigest() == digest
                    and _ISSUED <= retrieved <= now, CHANGED)
            originals[url] = (body, retrieved)
        require(originals.keys() == _ARTIFACTS.keys(), CHANGED)
        observed, retrieved = originals[OBSERVED]
        low, normal_maximum = daily_comparison(observed, originals[NORMALS][0], day=_DAY, retrieved_at=retrieved)
        anomaly = low - normal_maximum
        # The record bulletin and reviewed text remain limited to this exact claim.
        require((low, normal_maximum, anomaly) == tuple(map(Decimal, ("25.2", "21.0", "4.2"))), CHANGED)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        raise CommandError(CHANGED, "Reopen the reviewed Hong Kong Observatory report") from None
    refuse(_ISSUED <= captured <= now < utc_datetime(deadline) <= _ISSUED + timedelta(hours=36), EXPIRY)
    bundle = StoryBundle(signal_kind=KIND, event_id=EVENT_ID, when="2026-12-07",
        where="Hong Kong Observatory, Hong Kong", country="HK",
        headline_metric=dict(label="observed_daily_minimum_temperature", value=float(low), unit="°C"),
        current_facts=[dict(label=key, value=value) for key, value in {
            "local_date": "2026-12-07", "timezone": "Asia/Hong_Kong",
            "observed_value_provisional": True, "december_rank": "highest daily minimum reported by HKO",
            "normal_daily_maximum_c": float(normal_maximum), "above_normal_daily_maximum_c": float(anomaly),
            "normal_scope": "1991–2020, five-day window centered on December 7, same station",
            "public_source_url": BULLETIN,
        }.items()], raw_signal_dump={"source": BULLETIN, "evidence": {"source_product": SOURCE_KEY, "report_sha256": REPORT}})
    return dict(schema_version=1, source_key=SOURCE_KEY, source_revision=REPORT, captured_at=utc_text(captured),
        useful_until=deadline, urgent=True, bundle=bundle.to_dict(), save=dict(legacy_type=KIND, event_id=EVENT_ID,
            score=None, city="", tweet_date="", cooldown_exempt=False,
            review_context={REFERENCE_KEY: ref}, evaluator_metadata=None))


def assert_current(authority, connection, value, now):
    from src.commands import postgres_sourced_generation as generation

    actual = _replay(authority, connection, value["save"]["review_context"][REFERENCE_KEY],
                     deadline=value["useful_until"], now=now)
    refuse(actual == value, CHANGED)
    generation.hold_retained_deadline(connection, actual, code="hko_daily_deadline_extension")


def review_target(draft: dict) -> bool:
    review = draft.get("review_context")
    writer = review.get("two_bot") if isinstance(review, dict) else None
    bundle = writer.get("bundle") if isinstance(writer, dict) else None
    raw = bundle.get("raw_signal_dump") if isinstance(bundle, dict) else None
    evidence = raw.get("evidence") if isinstance(raw, dict) else None
    return (draft.get("type") == KIND or draft.get("event_id") == EVENT_ID
            or isinstance(review, dict) and REFERENCE_KEY in review
            or isinstance(bundle, dict) and (bundle.get("signal_kind") == KIND or bundle.get("event_id") == EVENT_ID)
            or isinstance(evidence, dict) and evidence.get("source_product") == SOURCE_KEY)


def verify_draft_review(authority, connection, draft: dict, *, now: datetime) -> datetime:
    from src.commands import postgres_revision_checks as revisions, postgres_sourced_generation as generation

    try:
        _, retained, captured = revisions.source(connection, draft)
        brief = generation.document(generation.read(connection, generation.INPUT, retained["brief_id"]))
        require(brief["source_key"] == SOURCE_KEY and draft["type"] == KIND
                and draft["review_context"][REFERENCE_KEY] == brief["save"]["review_context"][REFERENCE_KEY], CHANGED)
        deadline = min(utc_datetime(retained["source_useful_until"]), utc_datetime(retained["provenance_useful_until"]))
        bundle = StoryBundle(**captured["bundle"])
    except (ValueError, TypeError, KeyError, AttributeError):
        raise CommandError(CHANGED, "Reopen the reviewed Hong Kong Observatory report") from None
    refuse(now < deadline, EXPIRY)
    assert_current(authority, connection, brief, now)
    refuse(copy_hold(draft["text"], bundle) is None, COPY_HOLD)
    return deadline


def enroll(authority, reference, *, useful_until: str, clock: Callable[[], datetime]):
    from src.commands import postgres_sourced_generation as generation

    safe_environment()
    refuse(authority.environment == "local", "hko_daily_local_only")
    deadline = utc_text(utc_datetime(useful_until))
    with authority.projections._connection(writing=True) as connection:
        authority._validate(connection)
        _, state = authority._state(connection, lock=True)
        refuse((state.get("publication_control") or {}).get("enabled") is not True, "candidate_publication_must_be_paused")
        now = clock()
        refuse(utc_datetime(deadline) - now > timedelta(minutes=10), "generation_window_or_request_invalid")
        value = generation.document(_replay(authority, connection, reference, deadline=deadline, now=now))
        brief = p._sha(p._canonical(value))
        retained = generation.hold_retained_deadline(connection, value, code="hko_daily_deadline_extension")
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
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--review-until", required=True)
    parser.add_argument("--comparison-day", help="Local date of a retained two-source warm-low comparison")
    args = parser.parse_args()
    try:
        safe_environment()
        authority = PostgresCommandAuthority(socket_directory=args.socket_directory, port=args.database_port,
            database=args.database, user=args.user, environment="local")
        lineage, enroll_report = LINEAGE, enroll
        if args.comparison_day is not None:
            from src.commands import hko_comparison_generation as comparison
            lineage, enroll_report = comparison.LINEAGE_PREFIX + args.comparison_day, comparison.enroll
        result = enroll_report(authority, {"lineage_id": lineage, "report_sha256": args.report_sha256},
                               useful_until=args.review_until, clock=lambda: datetime.now(UTC))
    except (OSError, ValueError):
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
