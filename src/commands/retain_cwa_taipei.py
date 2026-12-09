"""Retain a verified CWA Taipei December heat streak for local report review."""
from __future__ import annotations

import argparse
import base64
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
import gzip
from hashlib import sha256
import json
import sys
from uuid import UUID
import zlib

from src.commands.preview_ingress import safe_environment, strict_json
from src.commands.schema import CommandError, utc_datetime, utc_text
from src.data.cwa_capture import (CATALOG, FILE_HOST, GATEWAY_HOST, MAX_SOURCE, PRODUCT, SOURCE_KEY, STATION, ZONE,
                                  CwaCaptureError, capture_public, review_evidence, taipei_window)
from src.evaluation.file_boundary import FileBoundaryError, read_regular
from src.storage.postgres_projection import ProjectionError
from src.storage.retained_reports import MAX_ARTIFACT, ReportError, RetainedReportSession, TIME_KEYS, require, sha

LICENSE = "https://data.gov.tw/en/license"
PUBLISHER = "Taiwan Central Weather Administration"
ARCHIVE = dict(version=1, encoding="gzip-base64", catalog=CATALOG, product=PRODUCT, license=LICENSE)
REVIEW_LIMIT = "Local review cutoff: "
CLAIM_ID = "taipei-december-highs"


def _capture_origin(receipt: dict) -> None:
    require(type(receipt) is dict and receipt.get("catalog_url") == CATALOG
            and receipt.get("download_product") == PRODUCT and type(receipt.get("catalog_http")) is int
            and receipt["catalog_http"] == 200
            and "failure" not in receipt, "cwa_capture_origin")
    requests = receipt.get("requests")
    if type(requests) is not list or len(requests) != 2 or any(type(row) is not dict for row in requests):
        raise ReportError("cwa_capture_origin")
    first, final = requests
    require(all(type(row.get("status")) is int for row in requests)
            and (first.get("host"), first.get("status")) == (GATEWAY_HOST, 302)
            and (final.get("host"), final.get("status")) == (FILE_HOST, 200),
            "cwa_capture_origin")


def _capture(raw: bytes, receipt: dict) -> datetime:
    _capture_origin(receipt)
    require(0 < len(raw) <= MAX_SOURCE and type(receipt.get("body_bytes")) is int
            and len(raw) == receipt["body_bytes"]
            and sha256(raw).hexdigest() == sha(receipt.get("body_sha256")), "cwa_capture_bytes")
    captured = datetime.fromisoformat(receipt["completed_utc"])
    require(captured.utcoffset() == timedelta(0), "cwa_capture_clock")
    return captured


def collector_evidence(row, *, now: datetime, expected_head: str | None = None) -> dict:
    """Check a saved ordinary collector receipt before attempting a reread."""
    require(isinstance(row, dict) and row.get("source") == SOURCE_KEY and row.get("status") == "success"
            and type(row.get("observed")) is int and row["observed"] == 1
            and all(type(row.get(key)) is int and row[key] == 0 for key in ("promoted", "writer_attempted", "drafted")),
            "cwa_collector_receipt_unqualified")
    evidence = row["details"][SOURCE_KEY]
    require(type(evidence) is dict and evidence.get("station_id") == STATION
            and type(evidence.get("streak_days")) is int, "cwa_collector_receipt_unqualified")
    if evidence.get("status") == "no_qualifying_streak":
        require(evidence["streak_days"] == 0, "cwa_collector_receipt_unqualified")
        require(expected_head is not None, "cwa_collector_correction_head_required")
        sha(expected_head)
    else:
        require(evidence.get("status") == "available_for_source_review" and 4 <= evidence["streak_days"] <= 32,
                "cwa_collector_receipt_unqualified")
    receipt = evidence["capture"]
    _capture_origin(receipt)
    require(type(receipt.get("body_bytes")) is int and 0 < receipt["body_bytes"] <= MAX_SOURCE,
            "cwa_collector_receipt_unqualified")
    sha(receipt.get("catalog_sha256"))
    sha(receipt["body_sha256"])
    issued = utc_datetime(evidence["publisher_issued_at"])
    captured = utc_datetime(receipt["completed_utc"])
    today = now.astimezone(ZONE).date()
    require(issued <= captured <= now and issued.astimezone(ZONE).date() == today
            and captured.astimezone(ZONE).date() == today
            and evidence["observation_day"] == (today - timedelta(days=1)).isoformat(),
            "cwa_collector_receipt_expired")
    return evidence


def bind_collected_evidence(expected: dict, raw: bytes, receipt: dict) -> None:
    """Require the collector's exact edition and fully recompute its station evidence."""
    require(receipt["body_sha256"] == expected["capture"]["body_sha256"]
            and receipt["body_bytes"] == expected["capture"]["body_bytes"]
            and utc_datetime(receipt["completed_utc"]) >= utc_datetime(expected["capture"]["completed_utc"]),
            "cwa_collector_capture_changed")
    actual = review_evidence(raw, receipt)
    require({key: value for key, value in actual.items() if key != "capture"}
            == {key: value for key, value in expected.items() if key != "capture"}, "cwa_collector_evidence_changed")


def _encode_capture(raw: bytes, captured: datetime) -> bytes:
    value = dict(ARCHIVE, source_bytes=len(raw), source_sha256=sha256(raw).hexdigest(), captured_at=utc_text(captured),
                 compressed_base64=base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii"))
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def recover_capture(packet: bytes) -> bytes:
    """Recover a local capture with a bounded single gzip member and exact digest."""
    require(0 < len(packet) <= MAX_ARTIFACT, "cwa_archive_bound")
    try:
        value = strict_json(packet)
        fields = ARCHIVE.keys() | {"source_bytes", "source_sha256", "captured_at", "compressed_base64"}
        require(type(value) is dict and set(value) == fields and type(value.get("version")) is int
                and all(value[key] == item for key, item in ARCHIVE.items()), "cwa_archive_identity")
        length = value["source_bytes"]
        require(type(length) is int and 0 < length <= MAX_SOURCE, "cwa_archive_bound")
        utc_datetime(value["captured_at"])
        decoder = zlib.decompressobj(wbits=31)
        raw = decoder.decompress(base64.b64decode(value["compressed_base64"], validate=True), max_length=length + 1)
        require(len(raw) == length and decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data,
                "cwa_archive_length")
        require(sha256(raw).hexdigest() == sha(value["source_sha256"]), "cwa_archive_bytes")
        return raw
    except ReportError:
        raise
    except (zlib.error, ValueError, TypeError, KeyError) as exc:
        raise ReportError("cwa_archive_unreadable") from exc


def _retained_cutoff(prior: dict) -> datetime:
    require(prior["source_url"] == CATALOG and prior["publisher"] == PUBLISHER and len(prior["claims"]) == 1
            and prior["claims"][0]["claim_id"] == CLAIM_ID and prior["limits"]
            and prior["limits"][-1].startswith(REVIEW_LIMIT), "cwa_predecessor_identity")
    return utc_datetime(prior["limits"][-1].removeprefix(REVIEW_LIMIT))


def _reread(session: RetainedReportSession, lineage: str, raw: bytes, expected_head: str | None, operation_id: str,
            *, start: datetime, expires: datetime, clock: Callable[[], datetime]) -> dict | None:
    try:
        receipt, prior = session.read_current(lineage)
    except ReportError as error:
        if str(error) != "report_not_found":
            raise
        require(expected_head is None, "report_head_changed")
        return None
    retained_cutoff = _retained_cutoff(prior)
    cutoff = min(expires, retained_cutoff)
    _, _, current_archive = session.read_artifact(prior["artifact_refs"][0])
    if recover_capture(current_archive) != raw:
        require(receipt.canonical_sha256 == expected_head, "report_head_changed")
        return None
    result = dict(lineage_id=lineage, report_sha256=receipt.canonical_sha256, status="unchanged")
    if expected_head is not None and expected_head != receipt.canonical_sha256:
        require(prior["previous_report_sha256"] == expected_head, "report_head_changed")
        require(expires == retained_cutoff, "report_operation_conflict")
        # Let the existing operation journal verify the exact prior inputs.
        # An unrelated operation still hits the head fence before any append.
        result = session.retain_revision(prior, expected_head=expected_head, operation_id=operation_id)
        require(result["report_sha256"] == receipt.canonical_sha256, "report_operation_conflict")
    finish = clock()
    require(finish >= start, "cwa_capture_clock")
    reference = None
    if finish < cutoff and not prior["claims"][0]["holds"]:
        reference = dict(lineage_id=lineage, report_sha256=receipt.canonical_sha256,
                         episode_reference=None, review_until=utc_text(cutoff))
    return result | dict(current_report=reference)


def retain(authority, raw: bytes, receipt: dict, *, expected_head: str | None, operation_id: str, review_until: str,
           clock: Callable[[], datetime], reread_current: bool = False) -> dict:
    """Admit one bounded source edition as evidence for review by the local operator."""
    safe_environment()
    require(authority.environment == "local", "cwa_review_local_only")
    require(str(UUID(operation_id)) == operation_id, "cwa_operation_id")
    if expected_head is not None:
        sha(expected_head)
    captured = _capture(raw, receipt)
    issued, observed_day, latest_high, streak = taipei_window(raw)
    lineage = f"cwa:taipei-december-highs:{observed_day}"
    expires = min(datetime.combine(issued.date() + timedelta(days=1), time.min, tzinfo=ZONE), utc_datetime(review_until))
    start = clock()
    require(issued <= captured <= start < expires, "cwa_capture_stale_or_future")
    session = RetainedReportSession(authority.projections)
    if reread_current:
        unchanged = _reread(session, lineage, raw, expected_head, operation_id, start=start, expires=expires, clock=clock)
        if unchanged is not None:
            return unchanged
    require(bool(streak) or expected_head is not None, "cwa_no_complete_december_streak")
    archive = _encode_capture(raw, captured)
    require(recover_capture(archive) == raw, "cwa_archive_round_trip")

    source_meta = dict(source_url=CATALOG, retrieved_at=utc_text(captured))
    original = session.retain_artifact(archive, declared_sha256=sha256(archive).hexdigest(),
        metadata=dict(source_meta, media_type="application/json", original_artifact_id=None, extraction=None))
    readings = streak or [(observed_day, latest_high)]
    excerpt = "\n".join(f"Taipei {STATION} | {day} | daily maximum {high} °C" for day, high in readings)
    text = excerpt.encode()
    extracted = session.retain_artifact(text, declared_sha256=sha256(text).hexdigest(),
        metadata=dict(source_meta, media_type="text/plain", original_artifact_id=original.snapshot_id,
                      extraction=dict(method="CWA calendar-day maximum from verified lossless capture",
                                      version="1", section=f"{readings[0][0]} to {observed_day}")))

    def calendar(day: date) -> dict:
        return dict(original=day.isoformat(), date=day.isoformat(), utc=None, precision="calendar", timezone=ZONE.key)

    times = dict.fromkeys(TIME_KEYS) | dict(event_start=calendar(readings[0][0]), event_end=calendar(observed_day),
        issued_at=dict(original=issued.isoformat(), date=None, utc=utc_text(issued), precision="instant", timezone=ZONE.key))
    summary = (f"{len(streak)} consecutive completed December days above 30°C at Taipei station {STATION}" if streak
               else f"Latest completed Taipei station maximum: {latest_high}°C. The previous streak is withdrawn.")
    quantity = (dict(value=len(streak), unit="days", operator="derived", scope="period_total") if streak
                else dict(value=latest_high, unit="°C", operator="reported", scope="unknown"))
    claim = dict(claim_id=CLAIM_ID, kind="source_reported_observation",
        summary=summary,
        anchors=[dict(artifact_id=extracted.snapshot_id, content_sha256=sha256(text).hexdigest(),
                      start=0, end=len(text), text=excerpt)],
        original_language="en", translation=dict(text=None, status="not_needed", decision_ref=None),
        source_review=dict(status="pending", decision_ref=None), attribution=PUBLISHER, times=times,
        quantity=quantity,
        geography=dict(reported_scope=f"Taipei station {STATION}, Taiwan", role="reported_footprint",
                       map_marker=None, geometry=None), identity_reference=None,
        holds=[] if streak else ["cwa_previous_streak_withdrawn"])
    document = dict(schema_version=1, lineage_id=lineage, previous_report_sha256=expected_head,
        publisher=PUBLISHER, source_url=CATALOG, hazards=["heat"], original_language="zh-TW",
        artifact_refs=[original.snapshot_id, extracted.snapshot_id], upstream_lineage_refs=[], claims=[claim],
        limits=["The CWA source covers completed local calendar days at this station.",
                f"Publisher data credited under Taiwan's Open Government Data License 1.0: {LICENSE}",
                REVIEW_LIMIT + utc_text(expires)],
        captured_at=utc_text(captured), reference_review=dict(candidate_id=None,
            adjudication="pending_human_and_source_review", benchmark_eligible=False, importance=None,
            detection_deadline=None, bot_match="not_evaluated"), legacy_metadata=None)

    def before_append():
        # This runs after the repository locks and matches the predecessor.
        # Exact operation retries return before this callback.
        if expected_head is not None:
            _, prior = session.read_current(lineage, expected_head)
            require(expires <= _retained_cutoff(prior), "cwa_review_deadline_extended")
            previous = utc_datetime(prior["claims"][0]["times"]["issued_at"]["utc"])
            require(previous < issued, "cwa_publisher_edition_not_newer")
        require(start <= clock() < expires, "cwa_capture_stale_or_future")

    result = session.retain_revision(document, expected_head=expected_head, operation_id=operation_id,
                                     require_newer_capture=True, _before_append=before_append)
    reference = dict(lineage_id=lineage, report_sha256=result["report_sha256"], episode_reference=None,
                     review_until=utc_text(expires)) if streak else None
    return result | dict(current_report=reference)


def main() -> int:
    from src.commands.postgres_authority import PostgresCommandAuthority

    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("socket-directory", "database", "user", "operation-id", "review-until"):
        parser.add_argument("--" + option, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source", help="Use a retained official source file with --receipt")
    mode.add_argument("--fetch-current", action="store_true", help="Retrieve the official public file once")
    mode.add_argument("--collector-receipt", help="Verify a saved ordinary collector receipt against the official file")
    parser.add_argument("--receipt")
    parser.add_argument("--database-port", type=int, required=True)
    parser.add_argument("--expected-head")
    args = parser.parse_args()
    if bool(args.source) != bool(args.receipt):
        parser.error("--receipt is required with --source and allowed only in that mode")
    try:
        safe_environment()
        require(str(UUID(args.operation_id)) == args.operation_id, "cwa_operation_id")
        if args.expected_head is not None:
            sha(args.expected_head)
        def clock() -> datetime:
            return datetime.now(UTC)

        require(clock() < utc_datetime(args.review_until), "cwa_capture_stale_or_future")
        authority = PostgresCommandAuthority(socket_directory=args.socket_directory, database=args.database,
                                             port=args.database_port, user=args.user, environment="local")
        collected = None
        if args.collector_receipt:
            collected = collector_evidence(strict_json(read_regular(args.collector_receipt, 8192)),
                                           now=clock(), expected_head=args.expected_head)
        live_capture = args.fetch_current or collected is not None
        if live_capture:
            raw, receipt = capture_public(clock=clock)
            if collected is not None:
                bind_collected_evidence(collected, raw, receipt)
        else:
            raw = read_regular(args.source, MAX_SOURCE)
            receipt = strict_json(read_regular(args.receipt, 8192))
        result = retain(authority, raw, receipt, expected_head=args.expected_head, operation_id=args.operation_id,
                        review_until=args.review_until, clock=clock, reread_current=live_capture)
        if live_capture:
            result["capture"] = receipt
    except (ReportError, ProjectionError, FileBoundaryError, CommandError, CwaCaptureError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError):
        print("cwa_taipei_review_refused", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
