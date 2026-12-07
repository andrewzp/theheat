"""Retain the FEWS NET East Africa rainfall finding for local evidence review."""

from __future__ import annotations

import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
import re

from src.commands.preview_ingress import safe_environment
from src.commands.schema import utc_datetime
from src.evaluation.file_boundary import read_regular
from src.storage.retained_reports import RetainedReportSession, TIME_KEYS, require, sha

SOURCE = "https://fews.net/global/special-report/december-2026"
REVIEWED_HTML_SHA256 = "59127aa1e0d31485038b4a31a7233eda8c896802d19b8d1f57668bfe49eab341"
PUBLISHER = "Famine Early Warning Systems Network"
LINEAGE = "fews-east-africa-june-september-2026"
ANNEX = "annex-1-june-to-september-2026-rainfall-performance-in-unimodal-east-africa"
ANNEX_TITLE = "Annex 1: June to September 2026 rainfall performance in unimodal East Africa"
RANK_MAP = ("https://data.chc.ucsb.edu/products/Early_Estimates/v3/Seasonal_Rainfall/"
            "observed/africa_east/jun_to_sep/pngs/Rank_Current.png")
RANK_TEXT = "driest in the 46-year record"
FOOTPRINT_TEXT = "record-low rainfall across much of South Sudan"
COPY = "Much of South Sudan had its driest June–September in 46 years, FEWS NET reports."
REPORT_DATE = "2026-12-02"
MAX_HTML_BYTES = 256 * 1024
FINDING = re.compile(
    rf"The June to September 2026 season was among the {RANK_TEXT} across unimodal East Africa, "
    rf"with {FOOTPRINT_TEXT},"
)


class _FindingParagraph(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.canonical: list[str | None] = []
        self.editions: list[str | None] = []
        self.annexes = 0
        self.depth = 0
        self.hidden = False
        self.paragraph: list[str] | None = None
        self.rank_anchor: list[str] | None = None
        self.ranks: list[str] = []
        self.paragraphs: list[tuple[str, list[str]]] = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag in {"script", "style"}:
            self.hidden = True
        if tag == "link" and fields.get("rel") == "canonical":
            self.canonical.append(fields.get("href"))
        if tag == "fews-anchor-nav-info-box" and fields.get("report-type") == "Special Report":
            self.editions.append(fields.get("coverage-period"))
        if tag == "div":
            if fields.get("id") == ANNEX:
                require(not self.depth, "fews_annex_ambiguous")
                self.annexes += 1
                self.depth = 1
            elif self.depth:
                self.depth += 1
        if self.depth and tag == "p":
            require(self.paragraph is None, "fews_annex_invalid")
            self.paragraph = []
            self.ranks = []
        if self.paragraph is not None and tag == "a" and fields.get("href") == RANK_MAP:
            require(self.rank_anchor is None, "fews_annex_invalid")
            self.rank_anchor = []

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = False
        if tag == "a" and self.rank_anchor is not None:
            self.ranks.append(" ".join("".join(self.rank_anchor).split()))
            self.rank_anchor = None
        if tag == "p" and self.paragraph is not None:
            require(self.rank_anchor is None, "fews_annex_invalid")
            self.paragraphs.append((" ".join("".join(self.paragraph).split()), self.ranks))
            self.paragraph = None
        if tag == "div" and self.depth:
            self.depth -= 1
            if not self.depth:
                require(self.paragraph is None, "fews_annex_invalid")

    def handle_data(self, data):
        if not self.hidden and self.paragraph is not None:
            self.paragraph.append(data)
            if self.rank_anchor is not None:
                self.rank_anchor.append(data)


def extract_finding(raw: bytes) -> str:
    """Recognize the completed rainfall period and linked rank, within Annex 1."""
    require(type(raw) is bytes and 0 < len(raw) <= MAX_HTML_BYTES, "fews_html_size")
    parser = _FindingParagraph()
    parser.feed(raw.decode("utf-8", "strict"))
    parser.close()
    require(parser.canonical == [SOURCE] and parser.editions == ["December 2, 2026"],
            "fews_edition_changed")
    require(parser.annexes == 1 and not parser.depth and parser.paragraph is None,
            "fews_annex_ambiguous")
    linked = [(paragraph, ranks) for paragraph, ranks in parser.paragraphs if ranks]
    require(len(linked) == 1 and linked[0][1] == [RANK_TEXT]
            and FINDING.search(linked[0][0]) is not None
            and all(linked[0][0].count(anchor) == 1 for anchor in (RANK_TEXT, FOOTPRINT_TEXT)),
            "fews_observed_finding_changed")
    return linked[0][0]


def _calendar_day(day):
    return dict(original=day, date=day, utc=None, precision="calendar", timezone=None)


def artifact_metadata(retrieved_at, original_id=None):
    metadata = dict(source_url=SOURCE, retrieved_at=retrieved_at)
    if original_id is None:
        return dict(metadata, media_type="text/html", original_artifact_id=None, extraction=None)
    return dict(metadata, media_type="text/plain", original_artifact_id=original_id,
                extraction=dict(method="normalized visible finding paragraph", version="1", section=ANNEX_TITLE))


def retained_document(original_id, excerpt_id, excerpt, *, retrieved_at, expected_head):
    excerpt_sha = sha256(excerpt).hexdigest()
    anchors = []
    for phrase in (RANK_TEXT, FOOTPRINT_TEXT):
        phrase_bytes = phrase.encode()
        start = excerpt.index(phrase_bytes)
        anchors.append(dict(artifact_id=excerpt_id, content_sha256=excerpt_sha,
                            start=start, end=start + len(phrase_bytes), text=phrase))
    times = dict.fromkeys(TIME_KEYS) | dict(event_start=_calendar_day("2026-06-01"),
        event_end=_calendar_day("2026-09-30"), published_at=_calendar_day(REPORT_DATE))
    claim = dict(claim_id="seasonal-record", kind="source_reported_observation",
        summary=COPY,
        original_language="en", attribution=PUBLISHER, times=times, anchors=anchors,
        quantity=dict(value=46, unit="years", operator="comparison length", scope="unknown"),
        geography=dict(reported_scope="Much of South Sudan within the June–September rainfall zone",
                       role="reported_footprint", map_marker=None, geometry=None),
        translation=dict(text=None, status="not_needed", decision_ref=None),
        source_review=dict(status="pending", decision_ref=None), identity_reference=None,
        holds=["publisher_rank_attributed"])
    return dict(schema_version=1, lineage_id=LINEAGE, previous_report_sha256=expected_head,
        publisher=PUBLISHER, source_url=SOURCE, hazards=["drought"], original_language="en",
        artifact_refs=[original_id, excerpt_id], upstream_lineage_refs=[RANK_MAP],
        claims=[claim], legacy_metadata=None, captured_at=retrieved_at,
        limits=["Gridded gauge and satellite estimates. The rank applies to parts of the country.",
                "The linked CHIRPS3 rank map is separate from Figure 6's percentage-of-average map."],
        reference_review=dict(candidate_id=None, adjudication="pending_human_and_source_review",
                              benchmark_eligible=False, importance=None, detection_deadline=None, bot_match="not_evaluated"))


def retain(session: RetainedReportSession, raw: bytes, *, declared_sha256: str, retrieved_at: str,
           expected_head: str | None, operation_id: str) -> dict:
    """Save exact original and excerpt bytes under the existing report authority."""
    content_sha = sha256(raw).hexdigest()
    require(sha(declared_sha256) == content_sha, "report_artifact_changed")
    # A correction can preserve the old sentence. A newly declared digest does
    # not authorize a different edition to keep its affirmative claim.
    require(content_sha == REVIEWED_HTML_SHA256, "fews_report_edition_unreviewed")
    require(utc_datetime(retrieved_at).date().isoformat() >= REPORT_DATE, "fews_capture_before_edition")
    excerpt = (extract_finding(raw) + "\n").encode()
    original = session.retain_artifact(raw, declared_sha256=declared_sha256,
        metadata=artifact_metadata(retrieved_at))
    extracted = session.retain_artifact(excerpt, declared_sha256=sha256(excerpt).hexdigest(),
        metadata=artifact_metadata(retrieved_at, original.snapshot_id))
    document = retained_document(original.snapshot_id, extracted.snapshot_id, excerpt,
                                 retrieved_at=retrieved_at, expected_head=expected_head)
    return session.retain_revision(document, expected_head=expected_head, operation_id=operation_id)


def main() -> int:
    from src.commands.postgres_authority import PostgresCommandAuthority

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("socket-directory", "database", "user", "input", "sha256", "retrieved-at", "operation-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--database-port", type=int, required=True)
    parser.add_argument("--expected-head")
    args = parser.parse_args()
    try:
        safe_environment()
        raw = read_regular(args.input, MAX_HTML_BYTES)
        authority = PostgresCommandAuthority(socket_directory=args.socket_directory, database=args.database,
                                             user=args.user, port=args.database_port, environment="local")
        result = retain(RetainedReportSession(authority.projections), raw, declared_sha256=args.sha256,
                        retrieved_at=args.retrieved_at, expected_head=args.expected_head, operation_id=args.operation_id)
    except (OSError, ValueError):
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
