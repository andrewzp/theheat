"""Open a saved JMA completed-day CSV and collector receipt in local report review."""
from __future__ import annotations

import argparse
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
import json
import sys

from src.commands.jma_station_tables import PUBLISHER, calendar_day
from src.commands.preview_ingress import safe_environment, strict_json
from src.commands.schema import CommandError, utc_datetime, utc_text
from src.data import jma_completed_highs as jma
from src.evaluation.file_boundary import FileBoundaryError, read_regular
from src.storage.postgres_projection import ProjectionError
from src.storage.retained_reports import JMA_DAILY_CSV_MEDIA, ReportError, RetainedReportSession, TIME_KEYS, require


def retain(authority, raw: bytes, receipt: dict, *, expected_head: str | None, operation_id: str,
           clock: Callable[[], datetime]) -> dict:
    """Recompute all counters and the selected station before retaining either original or claims."""
    safe_environment()
    require(authority.environment == "local", "jma_highs_review_local_only")
    require(isinstance(receipt, dict) and receipt.get("source") == jma.SOURCE_KEY
            and receipt.get("status") == "success"
            and all(type(receipt.get(key)) is int and receipt[key] == 0
                    for key in ("promoted", "writer_attempted", "drafted")), "jma_highs_review_receipt_unqualified")
    details = receipt.get("details")
    recorded = details.get(jma.SOURCE_KEY) if isinstance(details, dict) else None
    require(isinstance(recorded, dict) and isinstance(recorded.get("day"), str), "jma_highs_review_receipt_unqualified")
    assert isinstance(recorded, dict)
    day = date.fromisoformat(recorded["day"])
    retrieved = utc_datetime(recorded.get("retrieved_at"))
    as_of = clock()
    next_local_day = day + timedelta(days=1)
    require(retrieved <= as_of and retrieved.astimezone(jma.ZONE).date() == next_local_day
            and as_of.astimezone(jma.ZONE).date() == next_local_day, "jma_highs_review_expired")
    expected = jma.parse(raw, day=day) | dict(url=jma.source_url(day), sha256=sha256(raw).hexdigest(),
                                              retrieved_at=utc_text(retrieved))
    # JSON comparison preserves the distinction between booleans and numerical counts.
    require(json.dumps(expected, sort_keys=True) == json.dumps(recorded, sort_keys=True)
            and type(receipt.get("observed")) is int and receipt["observed"] == expected["normal_observations"],
            "jma_highs_review_receipt_changed")
    require(expected["records_broken"] or expected["records_tied"], "jma_highs_review_no_record")

    session = RetainedReportSession(authority.projections)
    attribution = dict(source_url=expected["url"], retrieved_at=expected["retrieved_at"])
    original = session.retain_artifact(raw, declared_sha256=expected["sha256"],
        metadata=dict(attribution, media_type=JMA_DAILY_CSV_MEDIA, original_artifact_id=None, extraction=None))
    excerpt = (f'{day.isoformat()} JST | station rows {expected["station_rows"]} | '
               f'new calendar-month station highs {expected["records_broken"]} | '
               f'tied {expected["records_tied"]} | held {expected["held_marked_records"]}')
    leader = expected["leader"]
    if leader is not None:
        excerpt += (f'\n{leader["prefecture"]} · {leader["station"]} · {leader["station_id"]} | '
                    f'daily high {leader["high_c"]} °C | prior {leader["prior_high_c"]} °C on {leader["prior_day"]} | '
                    f'normal quality 8 on both')
    text = excerpt.encode()
    digest = sha256(text).hexdigest()
    extracted = session.retain_artifact(text, declared_sha256=digest, metadata=dict(
        attribution, media_type="text/plain", original_artifact_id=original.snapshot_id,
        extraction=dict(method="jma-completed-daily-highs-csv", version="1", section=day.isoformat())))
    anchor = dict(artifact_id=extracted.snapshot_id, content_sha256=digest, start=0, end=len(text), text=excerpt)

    def claim(key, summary, amount, unit, when, location, scope):
        calendar = calendar_day(when)
        return dict(claim_id=key, summary=summary, kind="source_reported_observation",
            anchors=[anchor], original_language="ja", translation=dict(text=None, status="unreviewed", decision_ref=None),
            source_review=dict(status="pending", decision_ref=None), attribution=PUBLISHER,
            times=dict.fromkeys(TIME_KEYS) | dict(event_start=calendar, event_end=calendar),
            quantity=dict(value=amount, unit=unit, operator="derived" if unit == "stations" else "reported", scope=scope),
            geography=dict(reported_scope=location, role="unknown", map_marker=None, geometry=None),
            identity_reference=None, holds=[])

    claims = [claim("jma-broken", "Daily station high records broken for the calendar month",
                    str(expected["records_broken"]), "stations", day, "JMA reporting stations in Japan", "period_total"),
              claim("jma-tied", "Daily high records tied for the calendar month",
                    str(expected["records_tied"]), "stations", day, "JMA reporting stations in Japan", "period_total")]
    if leader is not None:
        station = f'{leader["prefecture"]} · {leader["station"]} · JMA {leader["station_id"]}'
        claims += [claim("jma-leading-high", "Daily maximum at the station with the largest verified increase",
                         leader["high_c"], "°C", day, station, "unknown"),
                   claim("jma-leading-prior", "Previous daily high in the same calendar month",
                         leader["prior_high_c"], "°C", date.fromisoformat(leader["prior_day"]), station, "unknown")]
    document = dict(schema_version=1, lineage_id=f"jma:completed-highs:{day.isoformat()}",
        previous_report_sha256=expected_head, publisher=PUBLISHER, source_url=expected["url"], hazards=["heat"],
        original_language="ja", artifact_refs=[original.snapshot_id, extracted.snapshot_id],
        upstream_lineage_refs=[], claims=claims,
        limits=["Completed Japan local calendar day. The saved capture time records retrieval.",
                "Counts cover only stations in this file and marked values with normal quality on both sides.",
                "The exact CSV is provisional and requires source and language review before drafting."],
        captured_at=expected["retrieved_at"], reference_review=dict(candidate_id=None,
            adjudication="pending_human_and_source_review", benchmark_eligible=False, importance=None,
            detection_deadline=None, bot_match="not_evaluated"), legacy_metadata=None)

    def current():
        now = clock()
        require(as_of <= now and now.astimezone(jma.ZONE).date() == next_local_day, "jma_highs_review_expired")

    return session.retain_revision(document, expected_head=expected_head, operation_id=operation_id,
                                   require_newer_capture=True, _before_append=current)


def main() -> int:
    from src.commands.postgres_authority import PostgresCommandAuthority

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("csv", "receipt", "socket-directory", "database", "user", "operation-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--database-port", type=int, required=True)
    parser.add_argument("--expected-head")
    args = parser.parse_args()
    try:
        safe_environment()
        raw = read_regular(args.csv, jma.MAX_BYTES)
        receipt = strict_json(read_regular(args.receipt, 8192))
        authority = PostgresCommandAuthority(socket_directory=args.socket_directory, database=args.database,
                                             user=args.user, port=args.database_port, environment="local")
        result = retain(authority, raw, receipt, expected_head=args.expected_head,
                        operation_id=args.operation_id, clock=lambda: datetime.now(UTC))
    except (ReportError, ProjectionError, FileBoundaryError, CommandError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError):
        print("jma_highs_review_refused", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
