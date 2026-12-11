"""Prepare one reported gauge from a retained NWS issue for local editorial review."""
from __future__ import annotations

import argparse
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
import json
import sys

from src.commands.preview_ingress import safe_environment
from src.commands.retain_nws_rainfall import PUBLISHER, SOURCE_URL, _PACIFIC, _claim, _retained_capture
from src.commands.schema import utc_datetime, utc_text
from src.data import ventura_beach_notice as county
from src.data.nws_precipitation_summary import regional_caption, regional_fact, regional_gauges, report_labels
from src.storage.postgres_projection import PostgresProjectionRepository
from src.storage.retained_reports import RetainedReportSession, require, sha
from src.two_bot.copy_gates import copy_rejection
from src.two_bot.evidence_contract import assert_prompt_ready
from src.two_bot.fact_check import local_rejection
from src.two_bot.types import StoryBundle

KIND = "nws_lox_gauge_rainfall"


def _county_context(session: RetainedReportSession, lineage_id: str, report_sha256: str,
                    *, gauge_end_day: date, now: datetime) -> dict:
    _, document = session.read_current(lineage_id, sha(report_sha256))
    require(document["publisher"] == county.PUBLISHER and document["source_url"] == county.URL
            and document["legacy_metadata"] is None, "county_context_source")
    originals = []
    for artifact_id in document["artifact_refs"]:
        _, artifact, raw = session.read_artifact(artifact_id)
        metadata = artifact["metadata"]
        if metadata["media_type"] == "text/html" and metadata["original_artifact_id"] is None:
            originals.append((artifact, raw))
    require(len(originals) == 1, "county_context_artifact")
    artifact, raw = originals[0]
    require(artifact["metadata"]["source_url"] == county.URL
            and artifact["metadata"]["retrieved_at"] == document["captured_at"], "county_context_artifact")
    notice = county.qualified_notice(raw)
    require(notice.modified_at <= utc_datetime(document["captured_at"]) <= now,
            "county_context_capture_clock")
    require(notice.source_date == gauge_end_day, "county_context_calendar_day")
    return dict(lineage_id=lineage_id, report_sha256=report_sha256, original_sha256=artifact["sha256"],
                captured_at=document["captured_at"],
                notice_date=notice.source_date.isoformat(), notice_published_at=utc_text(notice.published_at),
                notice_modified_at=utc_text(notice.modified_at),
                event_time=None, association="separate_reports_same_county_and_local_day")


def prepare_gauge(session: RetainedReportSession, *, lineage_id: str, report_sha256: str,
                  gauge_name: str, now: datetime, county_lineage_id: str | None = None,
                  county_report_sha256: str | None = None, regional: bool = False) -> dict:
    """Read the exact report head and rederive the brief and copy from its source."""
    safe_environment()
    return _prepare_retained_gauge(session, lineage_id=lineage_id, report_sha256=report_sha256,
                                   gauge_name=gauge_name, now=now, county_lineage_id=county_lineage_id,
                                   county_report_sha256=county_report_sha256, regional=regional)


def _prepare_retained_gauge(session: RetainedReportSession, *, lineage_id: str, report_sha256: str,
                            gauge_name: str, now: datetime, county_lineage_id: str | None = None,
                            county_report_sha256: str | None = None, include_product: bool = False,
                            regional: bool = False) -> dict:
    require(type(session) is RetainedReportSession and type(session.repository) is PostgresProjectionRepository
            and session.repository.environment == "local", "nws_brief_local_repository_required")
    require(now.utcoffset() == timedelta(0), "nws_brief_clock")
    _, document = session.read_current(lineage_id, sha(report_sha256))
    capture, original, extract_id = _retained_capture(session, document)
    text, report = capture.text, capture.report
    require(lineage_id == f"nws-lox-rrm:{report.issued_at:%Y%m%dT%H%MZ}"
            and max(report.issued_at, report.transmitted_at) <= utc_datetime(document["captured_at"]) <= now,
            "nws_brief_clock")
    # A well-formed, hashed report can still misstate its own source. Check
    # the selected gauge, amount, attribution, window and exact anchors together.
    found = [(number, gauge) for number, gauge in enumerate(report.ventura_gauges, start=1)
             if gauge.station == gauge_name]
    require(len(found) == 1, "nws_brief_gauge")
    number, gauge = found[0]
    claim = _claim(text, report, gauge, number, extract_id)
    require(claim in document["claims"], "nws_brief_claim_changed")
    station = gauge.station.title()
    through = report.through.astimezone(_PACIFIC)
    period, cutoff, date_label = report_labels(report)
    issue, end = utc_text(report.issued_at), utc_text(report.through)
    scope = claim["geography"]["reported_scope"]
    facts: dict[str, object] = {
        "gauge": station, "reported_period": period, "reported_scope": scope, "observation_end": end,
        "reported_local_end": through.isoformat(timespec="minutes"), "issue_time": issue, "quality": "preliminary",
        "source_name": PUBLISHER, "source_url": SOURCE_URL,
    }
    evidence = dict(source_product="nws_lox_rrm", source_url=SOURCE_URL, report_sha256=report_sha256,
                    original_sha256=original["sha256"], extracted_sha256=report.source_sha256,
                    issue=report.transmission_header, original_row=gauge.source_line,
                    period_statement=report.units_line, interval_start=None)
    prefix = f"California’s {station} gauge"
    copy = (f"{prefix} logged {gauge.inches} inches in {period} through {cutoff}, "
            "a preliminary NWS tally shows.")
    if regional:
        require(county_lineage_id is None and county_report_sha256 is None, "nws_regional_rainfall_scope")
        rows = regional_gauges(text, report, gauge_name)
        facts["regional_top_gauges"] = regional_fact(rows)
        copy = regional_caption(report, rows)
        evidence["regional_chart_caption"] = copy
    identifier = sha256(f"{lineage_id}:{gauge.station}".encode()).hexdigest()
    bundle = StoryBundle(signal_kind=KIND, where=scope, when=end, event_id=f"nws_lox:{identifier}",
                         headline_metric=dict(label="preliminary_gauge_rainfall", value=float(gauge.inches), unit="in"),
                         current_facts=[dict(label=label, value=value) for label, value in facts.items()],
                         raw_signal_dump=dict(evidence=evidence, source=SOURCE_URL), country="US")
    require((county_lineage_id is None) == (county_report_sha256 is None), "county_context_reference")
    context = None
    if county_lineage_id is not None and county_report_sha256 is not None:
        context = _county_context(session, county_lineage_id, county_report_sha256,
                                  gauge_end_day=through.date(), now=now)
        copy += f" Ventura County’s {date_label} notice said all beaches were closed."
        bundle.human_impact = [
            dict(claim=statement, value=statement, source_name=county.PUBLISHER,
                 url=county.URL, as_of=context["notice_date"], attribution=county.PUBLISHER,
                 evidence_class="attributed_county_notice_statement", report_sha256=county_report_sha256,
                 original_sha256=context["original_sha256"], event_time=None,
                 association=context["association"])
            for statement in ("Ventura County reported flooding along its coast.",
                              "Ventura County said all its beaches were closed at the time of the notice.")
        ]
    assert_prompt_ready(bundle)
    require(local_rejection(copy, [], bundle, {}) is None and copy_rejection(copy, bundle) is None,
            "nws_brief_local_copy_hold")
    session.read_current(lineage_id, report_sha256)
    prepared = dict(lineage_id=lineage_id, report_sha256=report_sha256, claim_id=claim["claim_id"],
                    captured_at=document["captured_at"],
                    state="private_copy_preflight_passed", bundle=bundle.to_dict(), proposed_text=copy,
                    required_checks="pending", approval="none", delivery="none")
    if context is not None:
        session.read_current(context["lineage_id"], context["report_sha256"])
        prepared["county_notice"] = context
    if include_product:
        prepared["product_text"] = text
    return prepared


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lineage-id", required=True)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--gauge", required=True, help="Exact gauge name as printed in the source")
    parser.add_argument("--regional", action="store_true", help="Use the verified two-county top amounts")
    parser.add_argument("--county-lineage-id", help="Optional separate retained county notice")
    parser.add_argument("--county-report-sha256", help="Exact revision of the separate retained county notice")
    parser.add_argument("--socket-directory", required=True)
    parser.add_argument("--database-port", required=True, type=int)
    parser.add_argument("--database", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--writer-review-until", help="Enroll the brief in the local writer queue until this UTC time")
    args = parser.parse_args()
    try:
        safe_environment()
        database = dict(socket_directory=args.socket_directory, port=args.database_port,
                        database=args.database, user=args.user, environment="local")
        references = dict(lineage_id=args.lineage_id, report_sha256=args.report_sha256, gauge_name=args.gauge,
                          county_lineage_id=args.county_lineage_id, county_report_sha256=args.county_report_sha256)
        if args.regional:
            references["regional"] = True
        if args.writer_review_until is None:
            repository = PostgresProjectionRepository(**database)
            brief = prepare_gauge(RetainedReportSession(repository), now=datetime.now(UTC), **references)
        else:
            from src.commands.nws_rainfall_generation import enroll
            from src.commands.postgres_authority import PostgresCommandAuthority
            authority = PostgresCommandAuthority(**database)
            brief = enroll(authority, references, useful_until=args.writer_review_until, clock=lambda: datetime.now(UTC))
    except (OSError, ValueError):
        print('{"error":"nws_rainfall_brief_refused"}', file=sys.stderr)
        return 1
    print(json.dumps(brief, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
