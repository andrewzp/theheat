"""Retain one NWS storm summary for local evidence review."""
from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
import sys
from time import monotonic
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

import requests

from src.commands.preview_ingress import safe_environment, strict_json
from src.commands.schema import utc_datetime, utc_text
from src.data._http import fetch_with_retry
from src.data.nws_precipitation_summary import (
    MAX_ISSUE_CLOCK_DIFFERENCE, GaugeTotal, PrecipitationSummary, parse_lox_summary,
)
from src.evaluation.file_boundary import read_regular
from src.storage import postgres_projection as p
from src.storage.postgres_projection import PostgresProjectionRepository
from src.storage.retained_reports import (
    REVISION, ReportError, RetainedReportSession, TIME_KEYS, hold_current_report_heads, require, sha,
)


SOURCE_URL = ("https://forecast.weather.gov/product.php"
              "?format=txt&glossary=0&issuedby=LOX&product=RRM&site=LOX&version=1")
API_SOURCE_URL = "https://api.weather.gov/products/types/RRM/locations/LOX/latest"
PUBLISHER = "NWS Los Angeles/Oxnard"
_MAX_CAPTURE_BYTES = 256 * 1024
_PACIFIC = ZoneInfo("America/Los_Angeles")
_INTAKE_LOCK_NAMESPACE = int.from_bytes(b"NWSR", "big")
_ISSUE_NAMESPACE = "nws-lox-rrm-issues-v1"
_API_ID_NAMESPACE = "nws-lox-rrm-api-ids-v1"
_CONFLICT_NAMESPACE = "nws-lox-rrm-conflicts-v1"
_STREAM_LOCK = 0


class _ProductText(HTMLParser):
    """Extract exactly one plain-text product block from the official display."""

    def __init__(self) -> None:
        super().__init__()
        self.open = False
        self.blocks = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        require(not self.open, "nws_capture_product_markup")
        if tag == "pre":
            self.open = True
            self.blocks += 1

    def handle_endtag(self, tag):
        if tag == "pre":
            require(self.open, "nws_capture_product_markup")
            self.open = False
        else:
            require(not self.open, "nws_capture_product_markup")

    def handle_data(self, data):
        if self.open:
            self.parts.append(data)

    def extract(self, raw: bytes) -> bytes:
        require(0 < len(raw) <= _MAX_CAPTURE_BYTES, "nws_capture_size")
        self.feed(raw.decode("utf-8"))
        self.close()
        require(self.blocks == 1 and not self.open, "nws_capture_product_markup")
        return "".join(self.parts).encode("utf-8")


@dataclass(frozen=True)
class _Capture:
    source_url: str
    media_type: str
    extraction: dict
    text: bytes
    report: PrecipitationSummary
    api_id: str | None = None


def _decode_capture(raw: bytes, source_url: str) -> _Capture:
    if source_url == SOURCE_URL:
        text = _ProductText().extract(raw)
        return _Capture(source_url, "text/html",
                        dict(method="HTMLParser plain product block", version="1", section="single pre block"),
                        text, parse_lox_summary(text))
    require(source_url == API_SOURCE_URL, "nws_capture_source")
    require(0 < len(raw) <= _MAX_CAPTURE_BYTES, "nws_capture_size")
    product = strict_json(raw)
    require(type(product) is dict, "nws_capture_api_product")
    identity = product.get("id")
    require(type(identity) is str and re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", identity)
            and product.get("@id") == f"https://api.weather.gov/products/{identity}"
            and product.get("wmoCollectiveId") == "SRUS46" and product.get("issuingOffice") == "KLOX"
            and product.get("productCode") == "RRM" and type(product.get("productText")) is str,
            "nws_capture_api_identity")
    text = product["productText"].encode("ascii")
    report = parse_lox_summary(text)
    issued = product.get("issuanceTime")
    require(issued in (utc_text(report.transmitted_at), report.transmitted_at.isoformat()), "nws_capture_api_clock")
    return _Capture(source_url, "application/json", dict(method="NWS API product text", version="1", section="productText"),
                    text, report, identity)


def _retained_capture(session: RetainedReportSession, document: dict) -> tuple[_Capture, dict, str]:
    require(document["publisher"] == PUBLISHER and document["source_url"] == SOURCE_URL
            and document["legacy_metadata"] is None and len(document["artifact_refs"]) == 2, "nws_brief_source")
    original_id, extract_id = document["artifact_refs"]
    _, original, raw = session.read_artifact(original_id)
    _, extract, text = session.read_artifact(extract_id)
    capture = _decode_capture(raw, original["metadata"]["source_url"])
    require(original["metadata"]["media_type"] == capture.media_type
            and original["metadata"]["original_artifact_id"] is None
            and extract["metadata"]["media_type"] == "text/plain"
            and extract["metadata"]["original_artifact_id"] == original_id
            and all(artifact["metadata"]["source_url"] == capture.source_url
                    and artifact["metadata"]["retrieved_at"] == document["captured_at"]
                    for artifact in (original, extract))
            and (capture.api_id is None or extract["metadata"]["extraction"] == capture.extraction)
            and text == capture.text, "nws_brief_artifact")
    return capture, original, extract_id


def _wire_body(text: bytes) -> bytes:
    """Ignore the transport sequence line and exterior newlines only."""
    sequence, separator, body = text.replace(b"\r\n", b"\n").strip(b"\n").partition(b"\n")
    require(separator and re.fullmatch(rb"[0-9]{3}", sequence.strip(b" \t")), "nws_capture_issue_conflict")
    return body


def _fetch_latest_api() -> tuple[bytes, str]:
    safe_environment()
    started = monotonic()
    with closing(requests.adapters.HTTPAdapter(max_retries=0)) as transport:
        def send(url, *, headers, timeout, stream):
            # A Session can consume the body of a redirect while preparing its
            # next request. The adapter returns the original streamed response.
            request = requests.Request("GET", url, headers=headers).prepare()
            return transport.send(request, timeout=timeout, stream=stream, verify=True, cert=None, proxies={})

        with fetch_with_retry(
            API_SOURCE_URL, request=send, attempts=1, timeout=(5, 8), stream=True,
            headers={"Accept": "application/ld+json", "Accept-Encoding": "identity"},
        ) as response:
            mime = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            require(response.status_code == 200 and response.url == API_SOURCE_URL
                    and mime in {"application/ld+json", "application/json"}
                    and response.headers.get("Content-Encoding", "identity").lower() == "identity",
                    "nws_capture_api_unavailable")
            declared = response.headers.get("Content-Length")
            require(declared is None or re.fullmatch(r"[0-9]{1,7}", declared)
                    and 0 < int(declared) <= _MAX_CAPTURE_BYTES, "nws_capture_size")
            body = bytearray()
            for chunk in response.iter_content(16 * 1024):
                body.extend(chunk)
                # Reject late captures even if the socket never hit its idle timeout.
                require(len(body) <= _MAX_CAPTURE_BYTES and monotonic() - started <= 15, "nws_capture_api_bound")
            require(monotonic() - started <= 15, "nws_capture_api_bound")
            require(bool(body) and (declared is None or len(body) == int(declared)), "nws_capture_api_incomplete")
    return bytes(body), utc_text(datetime.now(UTC))


def _span(text: bytes, snippet: str) -> dict:
    encoded = snippet.encode()
    require(text.count(encoded) == 1, "nws_capture_span_ambiguous")
    start = text.index(encoded)
    return dict(start=start, end=start + len(encoded), text=snippet)


def _instant(clock: datetime, original: str) -> dict:
    return dict(original=original, utc=utc_text(clock), precision="instant", date=None,
                timezone="America/Los_Angeles")


def _claim(text: bytes, report: PrecipitationSummary, gauge: GaugeTotal, number: int, extracted_id: str) -> dict:
    snippets = (report.units_line, report.end_label, report.printed_issue, report.transmission_header,
                gauge.source_line)
    station = gauge.station.title()
    through = report.through.astimezone(_PACIFIC).isoformat(timespec="minutes")
    times = dict.fromkeys(TIME_KEYS) | {
        "event_end": _instant(report.through, f"{report.end_label} ({through})"),
        "issued_at": _instant(report.issued_at, report.printed_issue),
    }
    return dict(
        claim_id=f"gauge-{number}", kind="source_reported_observation",
        summary=f"Preliminary {report.period_label} rainfall at {station}",
        anchors=[dict(_span(text, snippet), artifact_id=extracted_id, content_sha256=report.source_sha256)
                 for snippet in snippets], original_language="en",
        translation=dict(text=None, status="not_needed", decision_ref=None),
        source_review=dict(status="pending", decision_ref=None), attribution=PUBLISHER, times=times,
        quantity=dict(value=float(gauge.inches), unit="in", operator="reported", scope="period_total"),
        geography=dict(reported_scope=f"{station} gauge, Ventura County, California", role="reported_footprint",
                       map_marker=None, geometry=None), identity_reference=None,
        holds=["provisional_measurement", "exact_interval_start_unreported"])


def hold_latest_issue(connection, lineage_id: str, report_sha256: str) -> None:
    locked = connection.execute("SELECT pg_try_advisory_xact_lock_shared(%s, %s)",
                                (_INTAKE_LOCK_NAMESPACE, _STREAM_LOCK)).fetchone()
    require(locked and locked[0], "nws_issue_intake_busy")
    row = connection.execute(
        f"SELECT snapshot_id FROM {p.SCHEMA}.versions WHERE namespace=%s ORDER BY snapshot_id DESC LIMIT 1",
        (_ISSUE_NAMESPACE,)).fetchone()
    require(row is not None, "nws_issue_index_unavailable")
    _, issue = PostgresProjectionRepository._read(connection, _ISSUE_NAMESPACE, row[0])
    require(issue == dict(lineage_id=lineage_id, report_sha256=report_sha256),
            "nws_issue_no_longer_latest")
    conflict = connection.execute(
        f"SELECT 1 FROM {p.SCHEMA}.versions WHERE namespace=%s AND snapshot_id >= %s LIMIT 1",
        (_CONFLICT_NAMESPACE, row[0])).fetchone()
    require(conflict is None, "nws_issue_conflict_observed")
    transmitted = datetime.strptime(row[0], "%Y%m%dT%H%MZ").replace(tzinfo=UTC)
    # Pre-index reports saved only the printed issue in their lineage. The
    # parser permits a later WMO transmission within this clock difference.
    # Hold any potentially newer legacy issue until its exact bytes are indexed.
    earliest = (transmitted - MAX_ISSUE_CLOCK_DIFFERENCE).strftime("%Y%m%dT%H%MZ")
    legacy = connection.execute(f"""
        SELECT 1 FROM {p.SCHEMA}.fields f
        JOIN {p.SCHEMA}.artifacts a ON a.sha=f.artifact_sha
        CROSS JOIN LATERAL (SELECT convert_from(a.payload,'UTF8')::jsonb AS doc) candidate
        WHERE f.namespace=%s AND f.name_json=%s
          AND candidate.doc->>'publisher'=%s AND candidate.doc->>'source_url'=%s
          AND candidate.doc->>'lineage_id' ~ '^nws-lox-rrm:[0-9]{{8}}T[0-9]{{4}}Z$'
          AND (candidate.doc->>'lineage_id') COLLATE "C" >= %s
          AND NOT EXISTS (
              SELECT 1 FROM {p.SCHEMA}.fields indexed
              WHERE indexed.namespace=%s AND indexed.name_json=%s
                AND indexed.artifact_sha=encode(sha256(convert_to(
                    to_jsonb(candidate.doc->>'lineage_id')::text, 'UTF8')), 'hex')
          )
        LIMIT 1
    """, (REVISION, b'"document"', PUBLISHER, SOURCE_URL, f"nws-lox-rrm:{earliest}",
          _ISSUE_NAMESPACE, b'"lineage_id"')).fetchone()
    require(legacy is None, "nws_issue_index_incomplete")


def _reconcile_api_capture(session, connection, capture, issue, issue_key, lineage_id, current_receipt,
                           current, captured_at, expected_sha256):
    """Retain the first matching API identity, or persist a writer hold."""
    first, original, _ = _retained_capture(session, current)
    require((capture.api_id is not None or first.api_id is not None)
            and utc_datetime(current["captured_at"]) <= utc_datetime(captured_at), "nws_capture_issue_conflict")
    hold_current_report_heads(connection, current["lineage_id"])
    session.read_current(current["lineage_id"], current_receipt.canonical_sha256)
    bound = connection.execute(f"SELECT 1 FROM {p.SCHEMA}.versions WHERE namespace=%s AND snapshot_id=%s",
                               (_API_ID_NAMESPACE, issue_key)).fetchone()
    first_api_id = first.api_id
    if bound:
        _, recorded = session.repository._read(connection, _API_ID_NAMESPACE, issue_key)
        first_api_id = recorded["api_id"]
    same_body = _wire_body(first.text) == _wire_body(capture.text)
    require(issue is not None or not same_body, "nws_issue_index_incomplete")
    if (issue == dict(lineage_id=lineage_id, report_sha256=current_receipt.canonical_sha256)
            and (capture.api_id is None or first_api_id is None or capture.api_id == first_api_id)
            and same_body):
        if first_api_id is None:
            encoded, fields = p._snapshot(dict(api_id=capture.api_id, capture_sha256=expected_sha256,
                                              captured_at=captured_at))
            session.repository._record(connection, _API_ID_NAMESPACE, issue_key, encoded, fields)
        return dict(lineage_id=lineage_id, report_sha256=current_receipt.canonical_sha256, episode_reference=None)
    if not connection.execute(f"SELECT 1 FROM {p.SCHEMA}.versions WHERE namespace=%s AND snapshot_id=%s",
                              (_CONFLICT_NAMESPACE, issue_key)).fetchone():
        encoded, fields = p._snapshot(dict(original_capture_sha256=original["sha256"],
            competing_capture_sha256=expected_sha256, competing_api_id=capture.api_id, captured_at=captured_at))
        session.repository._record(connection, _CONFLICT_NAMESPACE, issue_key, encoded, fields)
    # The caller refuses only after this transaction commits the hold.
    return None


def retain_capture(session: RetainedReportSession, raw: bytes, *, expected_sha256: str,
                   captured_at: str, source_url: str = SOURCE_URL) -> dict:
    """Add one immutable issue and return its reference for the existing review desk."""
    safe_environment()
    require(type(session) is RetainedReportSession
            and type(session.repository) is PostgresProjectionRepository and session.repository.environment == "local",
            "nws_capture_local_repository_required")
    require(sha(expected_sha256) == sha256(raw).hexdigest(), "nws_capture_changed")
    capture = _decode_capture(raw, source_url)
    text, report = capture.text, capture.report
    require(max(report.issued_at, report.transmitted_at) <= utc_datetime(captured_at) <= datetime.now(UTC),
            "nws_capture_clock")
    require(len(report.ventura_gauges) <= 32, "nws_capture_gauge_bound")

    # Refuse ambiguous anchors before persisting any artifacts.
    for snippet in (report.units_line, report.end_label, report.printed_issue, report.transmission_header,
                    *(gauge.source_line for gauge in report.ventura_gauges)):
        _span(text, snippet)
    lineage_id = f"nws-lox-rrm:{report.issued_at:%Y%m%dT%H%MZ}"
    issue_key = report.transmitted_at.strftime("%Y%m%dT%H%MZ")
    # Serialize this one official product stream before touching an issue.
    # The separate one-key report locks retain their original semantics.
    with session.repository._connection(writing=True) as connection:
        session.repository._validate(connection)
        connection.execute("SELECT pg_advisory_xact_lock(%s, %s)", (_INTAKE_LOCK_NAMESPACE, _STREAM_LOCK))
        indexed = connection.execute(f"SELECT 1 FROM {p.SCHEMA}.versions WHERE namespace=%s AND snapshot_id=%s",
                                     (_ISSUE_NAMESPACE, issue_key)).fetchone()
        issue = None
        if indexed:
            _, issue = session.repository._read(connection, _ISSUE_NAMESPACE, issue_key)
        existing_lineage = issue["lineage_id"] if issue else lineage_id
        try:
            current_receipt, current = session.read_current(existing_lineage)
        except ReportError as exc:
            if str(exc) != "report_not_found" or issue is not None:
                raise
            current = None
        if current is None:
            return _retain_issue(session, connection, capture, issue_key, lineage_id, raw, expected_sha256, captured_at)
        _, artifact, _ = session.read_artifact(current["artifact_refs"][0])
        if (existing_lineage == lineage_id and artifact["sha256"] == expected_sha256
                and current["captured_at"] == captured_at and artifact["metadata"]["source_url"] == source_url):
            return _retain_issue(session, connection, capture, issue_key, lineage_id, raw, expected_sha256, captured_at)
        require(source_url == API_SOURCE_URL or artifact["metadata"]["source_url"] == API_SOURCE_URL,
                "nws_capture_issue_conflict")
        result = _reconcile_api_capture(session, connection, capture, issue, issue_key, lineage_id, current_receipt,
                                        current, captured_at, expected_sha256)
    require(result is not None, "nws_capture_issue_conflict")
    return result


def _retain_issue(session, connection, capture, issue_key, lineage_id, raw, expected_sha256, captured_at):
    text, report = capture.text, capture.report
    original = session.retain_artifact(raw, declared_sha256=expected_sha256, metadata=dict(
        media_type=capture.media_type, source_url=capture.source_url, retrieved_at=captured_at,
        original_artifact_id=None, extraction=None))
    extracted = session.retain_artifact(text, declared_sha256=report.source_sha256, metadata=dict(
        media_type="text/plain", source_url=capture.source_url, retrieved_at=captured_at,
        original_artifact_id=original.snapshot_id, extraction=capture.extraction))
    claims = [_claim(text, report, gauge, number, extracted.snapshot_id)
              for number, gauge in enumerate(report.ventura_gauges, start=1)]
    document = dict(schema_version=1, lineage_id=lineage_id, previous_report_sha256=None, publisher=PUBLISHER,
                    source_url=SOURCE_URL, hazards=["heavy_rain"], original_language="en",
                    artifact_refs=[original.snapshot_id, extracted.snapshot_id], upstream_lineage_refs=[],
                    claims=claims, limits=["Named gauges in the source summary", "No exact interval start or historical comparison"],
                    captured_at=captured_at, reference_review=dict(candidate_id=None,
                        adjudication="pending_human_and_source_review", benchmark_eligible=False,
                        importance=None, detection_deadline=None, bot_match="not_evaluated"), legacy_metadata=None)
    retained = session.retain_revision(document, expected_head=None,
                                       operation_id=str(uuid5(NAMESPACE_URL, lineage_id)), _connection=connection)
    issue = dict(lineage_id=lineage_id, report_sha256=retained["report_sha256"])
    encoded, fields = p._snapshot(issue)
    session.repository._record(connection, _ISSUE_NAMESPACE, issue_key, encoded, fields)
    return dict(**issue, episode_reference=None)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--source", help="Original local product capture")
    source.add_argument("--fetch-latest-api", action="store_true", help="Read one public NWS API response")
    parser.add_argument("--source-format", choices=("html", "nws-api"), help="Format of the saved capture, default HTML")
    parser.add_argument("--source-sha256")
    parser.add_argument("--captured-at", help="Operator's actual UTC retrieval time")
    parser.add_argument("--socket-directory", required=True)
    parser.add_argument("--database-port", required=True, type=int)
    parser.add_argument("--database", required=True)
    parser.add_argument("--user", required=True)
    args = parser.parse_args()
    if args.fetch_latest_api and any((args.source_format, args.source_sha256, args.captured_at)):
        parser.error("a live capture records its own format, digest and retrieval time")
    if args.source and not (args.source_sha256 and args.captured_at):
        parser.error("a saved capture requires --source-sha256 and --captured-at")
    try:
        safe_environment()
        repository = PostgresProjectionRepository(socket_directory=args.socket_directory, port=args.database_port,
                                                  database=args.database, user=args.user, environment="local")
        if args.fetch_latest_api:
            raw, captured_at = _fetch_latest_api()
            source_url, digest = API_SOURCE_URL, sha256(raw).hexdigest()
        else:
            raw, captured_at = read_regular(args.source, _MAX_CAPTURE_BYTES), args.captured_at
            source_url = API_SOURCE_URL if args.source_format == "nws-api" else SOURCE_URL
            digest = args.source_sha256
        ref = retain_capture(RetainedReportSession(repository), raw, expected_sha256=digest,
                             captured_at=captured_at, source_url=source_url)
    except (OSError, ValueError):
        print('{"error":"nws_rainfall_intake_refused"}', file=sys.stderr)
        return 1
    print(json.dumps(dict(current_reports=[ref], decision_refs=[]), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
