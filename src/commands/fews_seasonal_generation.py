"""Enroll the exact reviewed FEWS NET observation in the local checked writer."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
import json
from urllib.parse import unquote, urlsplit

from src.commands import retain_fews_seasonal as report
from src.commands.preview_ingress import safe_environment
from src.commands.schema import CommandError, utc_datetime, utc_text
from src.storage import postgres_projection as p
from src.storage.retained_reports import RetainedReportSession, hold_current_report_heads, require, sha
from src.two_bot.sourced_generation import refuse
from src.two_bot.types import StoryBundle

SOURCE_KEY = "fews_seasonal_rainfall"
KIND = "fews_observed_seasonal_rainfall_record"
REFERENCE_KEY = "fews_retained_report"
EVENT_ID = "fews-jjas:2026:south-sudan"
EXPIRY = "fews_report_review_expired"
_CHANGED = "fews_report_evidence_changed"
_COPY_HOLD = "fews_seasonal_copy_scope"
_REPORT_PATH = urlsplit(report.SOURCE).path


def validate_reference(value):
    try:
        require(type(value) is dict and set(value) == {"lineage_id", "report_sha256"}
                and value["lineage_id"] == report.LINEAGE, "fews_report_reference")
        sha(value["report_sha256"])
    except ValueError:
        raise CommandError("fews_report_reference", "Select the exact retained FEWS NET report") from None


def copy_hold(text: str, bundle: StoryBundle) -> str | None:
    if (bundle.event_id != EVENT_ID or not isinstance(bundle.raw_signal_dump, dict)
            or bundle.raw_signal_dump.get("source") != report.SOURCE
            or text != f"{report.COPY}\n{report.SOURCE}"):
        return _COPY_HOLD
    return None


def names_reviewed_report(bundle: dict, source_revision: str) -> bool:
    """Do not allow a generic collector to enroll the reviewed report as its own."""
    if source_revision == report.REVIEWED_HTML_SHA256:
        return True
    raw = bundle.get("raw_signal_dump")
    urls = [raw.get("source")] if isinstance(raw, dict) else []
    urls.extend(fact.get("value") for fact in bundle.get("current_facts") or []
                if isinstance(fact, dict) and fact.get("label") in {"public_source_url", "source_url"})
    for url in urls:
        if not isinstance(url, str):
            continue
        try:
            parts = urlsplit(url.strip())
            path = unquote(parts.path).rstrip("/")
            if (parts.hostname or "").rstrip(".") in {"fews.net", "www.fews.net"} and path in {
                _REPORT_PATH, _REPORT_PATH + "/print",
            }:
                return True
        except ValueError:
            continue
    return False


def _replay(authority, connection, reference, *, deadline: str, now: datetime) -> dict:
    refuse(authority.environment == "local", "fews_report_local_only")
    validate_reference(reference)
    session = RetainedReportSession(authority.projections)
    try:
        hold_current_report_heads(connection, report.LINEAGE)
        head = session._head(connection, report.LINEAGE)
        require(head is not None and head[0].canonical_sha256 == reference["report_sha256"], _CHANGED)
        assert head is not None
        document = head[1]["document"]
        captured_at = document["captured_at"]
        captured = utc_datetime(captured_at)
        original_id, excerpt_id = document["artifact_refs"]
        _, original, raw = session.read_artifact(original_id, _connection=connection)
        _, extracted, excerpt = session.read_artifact(excerpt_id, _connection=connection)
        require(original["sha256"] == report.REVIEWED_HTML_SHA256
                and original["metadata"] == report.artifact_metadata(captured_at)
                and extracted["metadata"] == report.artifact_metadata(captured_at, original_id)
                and captured.date().isoformat() >= report.REPORT_DATE, _CHANGED)
        require(excerpt == (report.extract_finding(raw) + "\n").encode()
                and document == report.retained_document(original_id, excerpt_id, excerpt,
                    retrieved_at=captured_at, expected_head=document["previous_report_sha256"]), _CHANGED)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        raise CommandError(_CHANGED, "Refresh the retained FEWS NET report") from None
    refuse(captured <= now < utc_datetime(deadline) <= captured + timedelta(days=7), EXPIRY)
    bundle = StoryBundle(signal_kind=KIND, event_id=EVENT_ID, when="2026-09-30",
        where="Much of South Sudan", country="SS",
        headline_metric={"label": "rainfall_record_comparison_length", "value": 46, "unit": "years"},
        current_facts=[{"label": key, "value": value} for key, value in {
            "period": "June–September 2026",
            "footprint": "Much of South Sudan within the June–September rainfall zone",
            "record": "Lowest seasonal rainfall in the 46-year series across that footprint",
            "method": "Gauge and satellite rainfall estimates reported by FEWS NET",
            "report_date": report.REPORT_DATE, "public_source_url": report.SOURCE,
        }.items()],
        raw_signal_dump={"source": report.SOURCE, "evidence": {"source_product": SOURCE_KEY,
                         "report_sha256": reference["report_sha256"]}})
    return dict(schema_version=1, source_key=SOURCE_KEY, source_revision=report.REVIEWED_HTML_SHA256,
        captured_at=utc_text(captured), useful_until=deadline, urgent=True, bundle=bundle.to_dict(),
        save=dict(legacy_type=KIND, event_id=EVENT_ID, score=None, city="", tweet_date="",
                  cooldown_exempt=False, review_context={REFERENCE_KEY: reference}, evaluator_metadata=None))


def assert_current(authority, connection, value, now):
    from src.commands import postgres_sourced_generation as generation

    reference = value["save"]["review_context"][REFERENCE_KEY]
    fresh = _replay(authority, connection, reference, deadline=value["useful_until"], now=now)
    refuse(fresh == value, _CHANGED)
    generation.hold_retained_deadline(connection, fresh, code="fews_report_deadline_extension")


def review_target(draft: dict) -> bool:
    review = draft.get("review_context")
    writer = review.get("two_bot") if isinstance(review, dict) else None
    bundle = writer.get("bundle") if isinstance(writer, dict) else None
    return (draft.get("type") == KIND or draft.get("event_id") == EVENT_ID
            or isinstance(review, dict) and REFERENCE_KEY in review
            or isinstance(bundle, dict) and bundle.get("signal_kind") == KIND)


def verify_draft_review(authority, connection, draft: dict, *, now: datetime) -> datetime:
    from src.commands import postgres_revision_checks as revisions, postgres_sourced_generation as generation

    refuse(authority.environment == "local", "fews_report_local_only")
    try:
        _, origin, captured = revisions.source(connection, draft)
        brief = generation.document(generation.read(connection, generation.INPUT, origin["brief_id"]))
        require(brief["source_key"] == SOURCE_KEY and draft["type"] == KIND
                and origin["brief_id"] in generation.configuration(authority)["current_inputs"]
                and draft["review_context"][REFERENCE_KEY] == brief["save"]["review_context"][REFERENCE_KEY],
                _CHANGED)
        deadline = min(utc_datetime(origin["source_useful_until"]), utc_datetime(origin["provenance_useful_until"]))
        bundle = StoryBundle(**captured["bundle"])
    except (ValueError, TypeError, KeyError, AttributeError):
        raise CommandError(_CHANGED, "Refresh the retained FEWS NET report") from None
    refuse(now < deadline, EXPIRY)
    assert_current(authority, connection, brief, now)
    if hold := copy_hold(draft["text"], bundle):
        raise CommandError(hold, "Keep the verified seasonal comparison and exact source link")
    return deadline


def enroll(authority, reference, *, useful_until: str, clock: Callable[[], datetime]) -> dict:
    from src.commands import postgres_sourced_generation as generation

    safe_environment()
    refuse(authority.environment == "local", "fews_report_local_only")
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
        previous = generation.hold_retained_deadline(connection, value, code="fews_report_deadline_extension")
        refuse(brief in previous or len(previous) < generation.REVISION_INPUT_LOOKUP_LIMIT,
               "generation_purchase_lookup_bound")
        generation.record(connection, generation.INPUT, brief, value)
    return dict(brief_id=brief, brief_sha256=brief, useful_until=deadline, required_checks="pending",
                publication_approved=False)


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
        result = enroll(authority, {"lineage_id": report.LINEAGE, "report_sha256": args.report_sha256},
                        useful_until=args.review_until, clock=lambda: datetime.now(UTC))
    except (OSError, ValueError):
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
