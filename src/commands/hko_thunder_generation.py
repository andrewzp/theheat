"""Enroll the verified Dec 9 Hong Kong observation in the local checked writer."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from html import unescape
import json
from posixpath import normpath
import re
from urllib.parse import unquote, urlsplit

from src.commands.preview_ingress import safe_environment
from src.commands.schema import CommandError, utc_datetime, utc_text
from src.storage import postgres_projection as p
from src.storage.retained_reports import RetainedReportSession, digest, hold_current_report_heads, require, sha
from src.two_bot.sourced_generation import refuse
from src.two_bot.types import StoryBundle

SOURCE_KEY = "hko_headquarters_thunder"
KIND = "hko_observed_december_thunder"
REFERENCE_KEY = "hko_thunder_report"
LINEAGE = "hko:2026-12-09:december-headquarters-thunder"
EVENT_ID = "hko-hq-december-thunder:2026-12-09"
EXPIRY = "hko_thunder_review_expired"
CHANGED = "hko_thunder_evidence_changed"
COPY_HOLD = "hko_thunder_copy_scope"
THUNDER = "https://www.info.gov.hk/gia/wr/202612/09/P2026120900206p.htm"
RAINFALL = "https://www.info.gov.hk/gia/wr/202612/09/P2026120900255.htm"
COPY = (
    "Hong Kong’s Observatory recorded its first December thunderstorms at headquarters "
    "since full records began in 1947. The Islands District saw up to 57 mm of rain in an hour."
)
_ARTIFACTS = {
    THUNDER: "c588554f7e575995bb78ad5b6846a28978d986b5f79c367a7d40b7f7732b1baa",
    RAINFALL: "cf133365dac56d392424c1be09ad0034160ded8d118cfc2a1c016600cb3a4e84",
}
# Exact retained claim records, including their source anchors and observed scope.
_CLAIMS = {
    "station-thunder": "8ac0a90d810b5286806c82a9ee6ef0fab55b785a7b93eee1b43db6b675f4ee70",
    "islands-hourly-upper": "e63bc1536ebd33211e83b3db3c729d0df868816bdb454abb302984def6a8ed3f",
}
_ISSUED = {THUNDER: utc_datetime("2026-12-09T00:45:00Z"), RAINFALL: utc_datetime("2026-12-09T02:02:00Z")}
SOURCE_REVISION = sha256("".join(_ARTIFACTS.values()).encode()).hexdigest()
_REPORT_PATHS = {urlsplit(url).path.removesuffix(".htm").removesuffix("p") for url in _ARTIFACTS}
_THUNDER_FINDING = (
    "THUNDERSTORMS WERE RECORDED AT THE HONG KONG OBSERVATORY'S HEADQUARTERS, "
    "THE FIRST TIME RECORDED IN DECEMBER SINCE 1947 WITH FULL RECORDS AVAILABLE."
)
_RAIN_WINDOW = "BETWEEN 8:45 AND 9:45 A.M., LIGHTNING WAS DETECTED OVER ALL REGIONS."
_RAIN_FINDING = "ISLANDS DISTRICT 1 TO 57 MM"


def validate_reference(value):
    refuse(type(value) is dict and set(value) == {"lineage_id", "report_sha256"}
           and value["lineage_id"] == LINEAGE, "hko_thunder_report_reference")
    try:
        sha(value["report_sha256"])
    except ValueError:
        raise CommandError("hko_thunder_report_reference", "The Observatory report digest is required") from None


def copy_hold(text: str, bundle: StoryBundle) -> str | None:
    if (bundle.event_id != EVENT_ID or not isinstance(bundle.raw_signal_dump, dict)
            or bundle.raw_signal_dump.get("source") != THUNDER or text != f"{COPY}\n{THUNDER}"):
        return COPY_HOLD
    return None


def _family(bundle: dict) -> bool:
    raw = bundle.get("raw_signal_dump")
    evidence = raw.get("evidence") if isinstance(raw, dict) else None
    return (bundle.get("signal_kind") == KIND or bundle.get("event_id") == EVENT_ID
            or isinstance(evidence, dict) and evidence.get("source_product") == SOURCE_KEY)


def review_target(draft: dict) -> bool:
    review = draft.get("review_context")
    writer = review.get("two_bot") if isinstance(review, dict) else None
    bundle = writer.get("bundle") if isinstance(writer, dict) else None
    return (draft.get("type") == KIND or draft.get("event_id") == EVENT_ID
            or isinstance(review, dict) and REFERENCE_KEY in review
            or isinstance(bundle, dict) and _family(bundle))


def names_reviewed_report(bundle: dict, source_revision: str = "") -> bool:
    if _family(bundle) or source_revision == SOURCE_REVISION or source_revision in _ARTIFACTS.values():
        return True
    raw = bundle.get("raw_signal_dump")
    urls = [raw.get("source")] if isinstance(raw, dict) else []
    evidence = raw.get("evidence") if isinstance(raw, dict) else None
    if isinstance(evidence, dict) and evidence.get("lineage_id") == LINEAGE:
        return True
    facts = bundle.get("current_facts")
    if isinstance(facts, list):
        urls.extend(fact.get("value") for fact in facts if isinstance(fact, dict)
                    and fact.get("label") in {"public_source_url", "public_advisory_url", "source_url", "rain_observation_url"})
    for url in urls:
        if not isinstance(url, str):
            continue
        try:
            parts = urlsplit(url.strip())
            path = normpath("/" + unquote(parts.path, errors="strict").lstrip("/"))
            if (parts.hostname or "").rstrip(".") in {"www.info.gov.hk", "info.gov.hk"}:
                if path.endswith(".htm") and path.removesuffix(".htm").removesuffix("p") in _REPORT_PATHS:
                    return True
        except ValueError:
            continue
    return False


def _weather_text(raw: bytes) -> str:
    bodies = re.findall(r'<div id="weather_report">(.*?)</div>', raw.decode("utf-8"), re.DOTALL)
    require(len(bodies) == 1, CHANGED)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", bodies[0])).split())


def _verified_sources(session, connection, document, now):
    originals = {}
    for artifact_id in document["artifact_refs"]:
        _, artifact, raw = session.read_artifact(artifact_id, _connection=connection)
        meta = artifact["metadata"]
        url = meta["source_url"]
        if meta["original_artifact_id"] is not None or url not in _ARTIFACTS:
            continue
        require(url not in originals and meta["media_type"] == "text/html"
                and sha256(raw).hexdigest() == _ARTIFACTS[url]
                and _ISSUED[url] <= utc_datetime(meta["retrieved_at"]) <= now, CHANGED)
        originals[url] = _weather_text(raw)
    require(originals.keys() == _ARTIFACTS.keys(), CHANGED)
    observed, divider, forecast = originals[THUNDER].partition("WEATHER FORECAST FOR TODAY")
    rain = originals[RAINFALL]
    require(divider and _THUNDER_FINDING in observed and _THUNDER_FINDING not in forecast
            and _RAIN_WINDOW in rain and _RAIN_FINDING in rain.partition(_RAIN_WINDOW)[2], CHANGED)


def _replay(authority, connection, reference, *, deadline: str, now: datetime):
    refuse(authority.environment == "local", "hko_thunder_local_only")
    validate_reference(reference)
    session = RetainedReportSession(authority.projections)
    try:
        hold_current_report_heads(connection, LINEAGE)
        head = session._head(connection, LINEAGE)
        require(head is not None and head[0].canonical_sha256 == reference["report_sha256"], CHANGED)
        assert head is not None
        report = head[1]["document"]
        require(report["publisher"] == "Hong Kong Observatory" and report["source_url"] == THUNDER
                and report["original_language"] == "en", CHANGED)
        claims = {claim["claim_id"]: digest(claim) for claim in report["claims"] if claim["claim_id"] in _CLAIMS}
        require(claims == _CLAIMS, CHANGED)
        captured = utc_datetime(report["captured_at"])
        _verified_sources(session, connection, report, now)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        raise CommandError(CHANGED, "Reopen the exact Hong Kong Observatory bulletins") from None
    refuse(max(_ISSUED.values()) <= captured <= now < utc_datetime(deadline)
           <= _ISSUED[THUNDER] + timedelta(hours=36), EXPIRY)
    bundle = StoryBundle(signal_kind=KIND, event_id=EVENT_ID, when="2026-12-09",
        where="Hong Kong Observatory headquarters, Hong Kong", country="HK",
        headline_metric={"label": "first_december_thunderstorms_since_complete_records_started",
                         "value": 1947, "unit": "year"},
        current_facts=[{"label": key, "value": value} for key, value in {
            "local_date": "2026-12-09", "timezone": "Asia/Hong_Kong",
            "publisher": "Hong Kong Observatory", "record_scope": "Observatory headquarters only",
            "observed_record": "First December thunderstorms in complete headquarters records since 1947",
            "rain_scope": "Islands District", "rain_window_start_hkt": "08:45", "rain_window_end_hkt": "09:45",
            "rain_reported_min_mm": 1, "rain_reported_max_mm": 57,
            "rain_scope_explanation": "Observed range of local measurements in one hour, not a district average",
            "public_source_url": THUNDER, "rain_observation_url": RAINFALL,
        }.items()], raw_signal_dump={"source": THUNDER, "evidence": {
            "source_product": SOURCE_KEY, "report_sha256": reference["report_sha256"]}})
    return dict(schema_version=1, source_key=SOURCE_KEY, source_revision=SOURCE_REVISION,
        captured_at=utc_text(captured), useful_until=deadline, urgent=True, bundle=bundle.to_dict(),
        save=dict(legacy_type=KIND, event_id=EVENT_ID, score=None, city="", tweet_date="",
                  cooldown_exempt=False, review_context={REFERENCE_KEY: reference}, evaluator_metadata=None))


def assert_current(authority, connection, value, now):
    from src.commands import postgres_sourced_generation as generation

    reference = value["save"]["review_context"][REFERENCE_KEY]
    fresh = _replay(authority, connection, reference, deadline=value["useful_until"], now=now)
    refuse(fresh == value, CHANGED)
    generation.hold_retained_deadline(connection, fresh, code="hko_thunder_deadline_extension")


def verify_draft_review(authority, connection, draft: dict, *, now: datetime) -> datetime:
    from src.commands import postgres_revision_checks as revisions, postgres_sourced_generation as generation

    try:
        _, origin, captured = revisions.source(connection, draft)
        brief = generation.document(generation.read(connection, generation.INPUT, origin["brief_id"]))
        require(brief["source_key"] == SOURCE_KEY and draft["type"] == KIND
                and origin["brief_id"] in generation.configuration(authority)["current_inputs"]
                and draft["review_context"][REFERENCE_KEY] == brief["save"]["review_context"][REFERENCE_KEY], CHANGED)
        deadline = min(utc_datetime(origin["source_useful_until"]), utc_datetime(origin["provenance_useful_until"]))
        bundle = StoryBundle(**captured["bundle"])
    except (ValueError, TypeError, KeyError, AttributeError):
        raise CommandError(CHANGED, "Reopen the exact Hong Kong Observatory bulletins") from None
    refuse(now < deadline, EXPIRY)
    assert_current(authority, connection, brief, now)
    refuse(copy_hold(draft["text"], bundle) is None, COPY_HOLD)
    return deadline


def enroll(authority, reference, *, useful_until: str, clock: Callable[[], datetime]):
    from src.commands import postgres_sourced_generation as generation

    safe_environment()
    refuse(authority.environment == "local", "hko_thunder_local_only")
    deadline = utc_text(utc_datetime(useful_until))
    with authority.projections._connection(writing=True) as connection:
        authority._validate(connection)
        _, state = authority._state(connection, lock=True)
        refuse((state.get("publication_control") or {}).get("enabled") is not True,
               "candidate_publication_must_be_paused")
        now = clock()
        refuse(utc_datetime(deadline) - now > timedelta(minutes=10), "generation_window_or_request_invalid")
        value = generation.document(_replay(authority, connection, reference, deadline=deadline, now=now))
        brief = p._sha(p._canonical(value))
        previous = generation.hold_retained_deadline(connection, value, code="hko_thunder_deadline_extension")
        refuse(brief in previous or len(previous) < generation.REVISION_INPUT_LOOKUP_LIMIT,
               "generation_purchase_lookup_bound")
        generation.record(connection, generation.INPUT, brief, value)
    return dict(brief_id=brief, brief_sha256=brief, useful_until=deadline,
                required_checks="pending", publication_approved=False)


def main() -> int:
    from src.commands.postgres_authority import PostgresCommandAuthority

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("socket-directory", "database", "user", "report-sha256", "review-until"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--database-port", type=int, required=True)
    args = parser.parse_args()
    try:
        safe_environment()
        authority = PostgresCommandAuthority(socket_directory=args.socket_directory, database=args.database,
                                             user=args.user, port=args.database_port, environment="local")
        result = enroll(authority, {"lineage_id": LINEAGE, "report_sha256": args.report_sha256},
                        useful_until=args.review_until, clock=lambda: datetime.now(UTC))
    except (OSError, ValueError):
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
