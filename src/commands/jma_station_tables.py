"""Shared exact-capture reader for JMA station report commands."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urlsplit

from src.commands.preview_ingress import safe_environment, strict_json
from src.commands.schema import utc_datetime
from src.evaluation.file_boundary import FileBoundaryError, read_regular
from src.storage.postgres_projection import ProjectionError
from src.storage.retained_reports import ReportError, RetainedReportSession, fixed, require, sha

PUBLISHER = "Japan Meteorological Agency"
MAX_HTML_BYTES = 256 * 1024
STATION = re.compile(r"^([^（]+)（([^）)]+)[）)]")
JST = timezone(timedelta(hours=9))


class _StationTable(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.matches = 0
        self.in_table = False
        self.heading_tag: str | None = None
        self.headings: dict[str, list[str]] = {}
        self.station_indexes: list[str] = []
        self.row: list[str] | None = None
        self.cell: list[str] | None = None
        self.rows: list[list[str]] = []
        self.spanned_rows: set[int] = set()

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag in {"h1", "h3"}:
            require(tag not in self.headings and self.heading_tag is None, "jma_table_ambiguous")
            self.heading_tag = tag
            self.headings[tag] = []
        if tag == "a" and (href := attr.get("href")) and href.startswith("../index.php?"):
            self.station_indexes.append(href)
        if tag == "table" and attr.get("id") == "tablefix1":
            require(not self.in_table and not self.matches, "jma_table_ambiguous")
            self.matches += 1
            self.in_table = True
        elif tag == "table":
            require(not self.in_table, "jma_table_invalid")
        if not self.in_table:
            return
        if tag == "tr":
            require(self.row is None, "jma_table_invalid")
            self.row = []
        elif tag in {"td", "th"}:
            require(self.row is not None and self.cell is None, "jma_table_invalid")
            if attr.get("rowspan", "1") != "1" or attr.get("colspan", "1") != "1":
                self.spanned_rows.add(len(self.rows))
            self.cell = []
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")
        elif tag in {"script", "style", "template"}:
            require(False, "jma_table_invalid")

    def handle_data(self, data):
        if self.heading_tag is not None:
            self.headings[self.heading_tag].append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == self.heading_tag:
            self.heading_tag = None
        if not self.in_table:
            return
        if tag in {"td", "th"} and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            require(self.cell is None, "jma_table_invalid")
            self.rows.append(self.row)
            self.row = None
        elif tag == "table":
            require(self.row is None and self.cell is None, "jma_table_invalid")
            self.in_table = False

    def row_named(self, label: str, *, minimum: int = 1, unspanned_width: int | None = None) -> list[str]:
        matches = [(index, row) for index, row in enumerate(self.rows) if row and row[0] == label]
        require(len(matches) == 1 and len(matches[0][1]) >= minimum, "jma_row_unavailable")
        index, row = matches[0]
        if unspanned_width is not None:
            require(len(row) == unspanned_width and index not in self.spanned_rows, "jma_row_layout_changed")
        return row

    def heading(self, tag: str) -> str:
        return "".join(self.headings.get(tag, []))


def _query(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).query, keep_blank_values=True, max_num_fields=8)


def station_table(raw: bytes, site: dict, role: str, *, station: str, prefecture: str,
                  day: date, page: str, view: str) -> _StationTable:
    fixed(site, "source_url sha256 retrieved_at")
    require(type(raw) is bytes and 0 < len(raw) <= MAX_HTML_BYTES, "jma_capture_size")
    require(sha(site["sha256"]) == sha256(raw).hexdigest(), "jma_capture_changed")
    retrieved = utc_datetime(site["retrieved_at"])
    if role != "normal":
        require(retrieved >= datetime.combine(day + timedelta(days=1), time.min, JST),
                "jma_day_incomplete")
    require(type(site["source_url"]) is str, "jma_source_url")
    source = urlsplit(site["source_url"])
    require(source.scheme == "https" and source.netloc in {"www.data.jma.go.jp", "ds.data.jma.go.jp"}
            and not source.fragment
            and source.path in {"/stats/etrn/view/" + page, "/obd/stats/etrn/view/" + page}, "jma_source_url")
    source_params = _query(site["source_url"])
    year = "" if role == "normal" else str(day.year)
    if role == "rank":
        # The year query is a navigation selection on JMA's month climatology.
        rank_year = source_params.get("year", [])
        require(len(rank_year) == 1 and re.fullmatch(r"[0-9]{0,4}", rank_year[0]) is not None, "jma_source_url")
        year = rank_year[0]
    expected = dict(prec_no=[prefecture], block_no=[station], year=[year], day=[""],
                    month=["" if role == "normal" else str(day.month)], view=[view])
    require(source_params == expected, "jma_source_url")
    table = _StationTable()
    table.feed(raw.decode("utf-8"))
    table.close()
    require(table.matches == 1 and not table.in_table and table.heading_tag is None
            and len(table.rows) >= 4, "jma_table_invalid")
    # The index linked by the captured JMA page repeats its station, prefecture,
    # and navigation date. The rank page's index uses a different view flag.
    index_params = [_query(href) for href in table.station_indexes]
    require(all(params.get("block_no") == [station] and params.get("prec_no") == [prefecture]
                for params in index_params)
            and any(all(params.get(key) == expected[key] for key in ("year", "month", "day"))
                    for params in index_params), "jma_capture_station_changed")
    require(STATION.match(table.heading("h3")) is not None, "jma_capture_station_changed")
    return table


def calendar_day(day: date) -> dict:
    return dict(original=day.isoformat(), date=day.isoformat(), utc=None,
                precision="calendar", timezone="Asia/Tokyo")


def rank_value(cell: str, amount_pattern: str) -> tuple[str, date]:
    match = re.fullmatch(rf"({amount_pattern}) \(([0-9]{{4}})/([0-9]{{1,2}})/([0-9]{{1,2}})\)", cell)
    require(match is not None, "jma_rank_quality")
    assert match is not None
    amount, year, month, day = match.groups()
    return amount, date(int(year), int(month), int(day))


def retain_table_excerpt(session: RetainedReportSession, raw: bytes, site: dict, role: str,
                         selection: str) -> tuple[str, str, dict]:
    attribution = dict(source_url=site["source_url"], retrieved_at=site["retrieved_at"])
    origin = session.retain_artifact(raw, declared_sha256=site["sha256"],
        metadata=dict(attribution, media_type="text/html", original_artifact_id=None, extraction=None))
    snippet = selection.encode("utf-8")
    checksum = sha256(snippet).hexdigest()
    excerpt = session.retain_artifact(snippet, declared_sha256=checksum,
        metadata=dict(attribution, media_type="text/plain", original_artifact_id=origin.snapshot_id,
            extraction=dict(method="jma-station-table-cells", version="1", section=role)))
    return origin.snapshot_id, excerpt.snapshot_id, dict(
        artifact_id=excerpt.snapshot_id, content_sha256=checksum, start=0, end=len(snippet), text=selection)


def run_station_intake(description: str | None, pages: dict, retain: Callable[..., dict]) -> int:
    from src.commands.postgres_authority import PostgresCommandAuthority

    parser = argparse.ArgumentParser(description=description)
    for name in ("socket-directory", "database", "user", "capture-directory", "operation-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--database-port", type=int, required=True)
    parser.add_argument("--expected-head")
    args = parser.parse_args()
    try:
        safe_environment()
        path = Path(args.capture_directory)
        capture = strict_json(read_regular(str(path / "capture.json"), 8192))
        raw = {role: read_regular(str(path / (role + ".html")), MAX_HTML_BYTES) for role in pages}
        authority = PostgresCommandAuthority(socket_directory=args.socket_directory, database=args.database,
                                             user=args.user, port=args.database_port, environment="local")
        result = retain(RetainedReportSession(authority.projections), raw, capture,
                        expected_head=args.expected_head, operation_id=args.operation_id)
    except (ReportError, ProjectionError, FileBoundaryError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError):
        print("jma_intake_refused", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0
