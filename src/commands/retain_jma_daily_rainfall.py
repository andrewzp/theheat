"""Retain three captured JMA station tables for local rainfall evidence review."""

from __future__ import annotations

import argparse
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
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
from src.storage.retained_reports import ReportError, RetainedReportSession, TIME_KEYS, fixed, require, sha

PUBLISHER = "Japan Meteorological Agency"
MAX_HTML_BYTES = 256 * 1024
PAGES = {
    "observed": ("daily_s1.php", "h0"),
    "rank": ("rank_s.php", "a2s"),
    "normal": ("nml_sfc_ym.php", "a1s"),
}
AMOUNT = r"[0-9]{1,5}\.[0-9]"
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

    def row_named(self, label: str, *, minimum: int) -> list[str]:
        matches = [row for row in self.rows if row and row[0] == label]
        require(len(matches) == 1 and len(matches[0]) >= minimum, "jma_row_unavailable")
        return matches[0]

    def heading(self, tag: str) -> str:
        return "".join(self.headings.get(tag, []))


def _query(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).query, keep_blank_values=True, max_num_fields=8)


def _table(raw: bytes, site: dict, role: str, *, station: str, prefecture: str, day: date) -> _StationTable:
    fixed(site, "source_url sha256 retrieved_at")
    require(type(raw) is bytes and 0 < len(raw) <= MAX_HTML_BYTES, "jma_capture_size")
    require(sha(site["sha256"]) == sha256(raw).hexdigest(), "jma_capture_changed")
    retrieved = utc_datetime(site["retrieved_at"])
    if role != "normal":
        require(retrieved >= datetime.combine(day + timedelta(days=1), time.min, JST),
                "jma_day_incomplete")
    require(type(site["source_url"]) is str, "jma_source_url")
    source = urlsplit(site["source_url"])
    page, view = PAGES[role]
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


def _rank_value(cell: str) -> tuple[str, date]:
    match = re.fullmatch(rf"({AMOUNT}) \(([0-9]{{4}})/([0-9]{{1,2}})/([0-9]{{1,2}})\)", cell)
    require(match is not None, "jma_rank_quality")
    assert match is not None
    amount, year, month, day = match.groups()
    return amount, date(int(year), int(month), int(day))


def _calendar_day(day: date) -> dict:
    return dict(original=day.isoformat(), date=day.isoformat(), utc=None,
                precision="calendar", timezone="Asia/Tokyo")


def retain(session: RetainedReportSession, raw: dict[str, bytes], capture: dict, *,
           expected_head: str | None, operation_id: str) -> dict:
    """Save an exact completed-day comparison without granting writer eligibility."""
    fixed(capture, "station_code prefecture_code observation_date pages")
    fixed(capture["pages"], " ".join(PAGES))
    fixed(raw, " ".join(PAGES))
    station, prefecture = capture["station_code"], capture["prefecture_code"]
    require(type(station) is str and re.fullmatch(r"[0-9]{5}", station) is not None
            and type(prefecture) is str and re.fullmatch(r"[0-9]{2}", prefecture) is not None, "jma_station_code")
    day = date.fromisoformat(capture["observation_date"])
    require(day.isoformat() == capture["observation_date"] and 2000 <= day.year <= 2099, "jma_date_invalid")
    if expected_head is not None:
        sha(expected_head)
    tables = {role: _table(raw[role], capture["pages"][role], role, station=station, prefecture=prefecture, day=day)
              for role in PAGES}
    headings = {role: table.heading("h3") for role, table in tables.items()}
    sites = [STATION.match(heading) for heading in headings.values()]
    require(all(site is not None for site in sites)
            and len({site.groups() for site in sites if site}) == 1, "jma_capture_station_changed")
    observed, rank, normal = (tables[role] for role in PAGES)
    require(f"{day.year}年{day.month}月（日ごとの値）" in headings["observed"]
            and observed.rows[0][:3] == ["日", "気圧(hPa)", "降水量(mm)"]
            and observed.rows[2][:5] == ["平均", "平均", "合計", "最大", "平均"], "jma_daily_column_changed")
    daily = observed.row_named(str(day.day), minimum=6)
    require(rank.rows[0][:3] == ["要素名／順位", "1位", "2位"]
            and rank.heading("h1") == f"観測史上1～10位の値（{day.month}月としての値）",
            "jma_rank_scope_changed")
    ranked = rank.row_named("日降水量 (mm)", minimum=12)
    newest, newest_day = _rank_value(ranked[1])
    prior, prior_day = _rank_value(ranked[2])
    record_period = ranked[-1]
    period_match = re.fullmatch(rf"([0-9]{{4}})/{day.month} {day.year}/{day.month}", record_period)
    require(period_match is not None and 1 <= int(period_match[1]) <= prior_day.year
            and newest_day == day and prior_day < day and prior_day.month == day.month
            and daily[3] == newest and Decimal(newest) > Decimal(prior) > 0, "jma_rank_disagreement")
    require("平年値（年・月ごとの値）" in headings["normal"] and normal.rows[0] == ["要素", "気圧", "降水量"]
            and normal.rows[1][2] == "合計 (mm)", "jma_normal_column_changed")
    monthly = normal.row_named(f"{day.month}月", minimum=4)
    period = normal.row_named("統計期間", minimum=4)
    samples = normal.row_named("資料年数", minimum=4)
    require(re.fullmatch(AMOUNT, monthly[3]) is not None and Decimal(monthly[3]) > 0
            and period[3] == "1991～ 2020" and samples[3] == "30", "jma_normal_unqualified")

    excerpts = {
        "observed": " | ".join(daily[:6]),
        "rank": " | ".join(ranked[:3] + [record_period]),
        "normal": "\n".join(" | ".join(row[:4]) for row in (monthly, period, samples)),
    }
    amounts = dict(observed=newest, rank=prior, normal=monthly[3])
    summaries = dict(observed="Completed local-day station rainfall",
                     rank="Previous station daily rainfall record for this calendar month",
                     normal="Normal station rainfall for the full calendar month, 1991–2020")
    dates = dict(observed=day, rank=prior_day, normal=None)
    artifacts: list[str] = []
    claims = []
    for role, selection in excerpts.items():
        site = capture["pages"][role]
        attribution = dict(source_url=site["source_url"], retrieved_at=site["retrieved_at"])
        origin = session.retain_artifact(raw[role], declared_sha256=site["sha256"],
            metadata=dict(attribution, media_type="text/html", original_artifact_id=None, extraction=None))
        snippet = selection.encode("utf-8")
        checksum = sha256(snippet).hexdigest()
        excerpt = session.retain_artifact(snippet, declared_sha256=checksum,
            metadata=dict(attribution, media_type="text/plain", original_artifact_id=origin.snapshot_id,
                extraction=dict(method="jma-station-table-cells", version="1", section=role)))
        artifacts.extend((origin.snapshot_id, excerpt.snapshot_id))
        event_day = dates[role]
        calendar = _calendar_day(event_day) if event_day is not None else None
        claims.append(dict(claim_id="jma-" + role, summary=summaries[role],
            kind="source_reported_observation" if calendar else "unclassified",
            anchors=[dict(artifact_id=excerpt.snapshot_id, content_sha256=checksum, start=0,
                          end=len(snippet), text=selection)],
            original_language="ja", translation=dict(text=None, status="unreviewed", decision_ref=None),
            source_review=dict(status="pending", decision_ref=None), attribution=PUBLISHER,
            times=dict.fromkeys(TIME_KEYS) | dict(event_start=calendar, event_end=calendar),
            quantity=dict(value=amounts[role], unit="mm", operator="reported", scope="period_total"),
            geography=dict(reported_scope=f"JMA station {station}, Japan", role="unknown",
                           map_marker=None, geometry=None),
            identity_reference=None, holds=[]))
    captured_at = max((capture["pages"][role]["retrieved_at"] for role in PAGES), key=utc_datetime)
    document = dict(schema_version=1, lineage_id=f"jma:{station}:daily-rainfall:{day.isoformat()}",
        previous_report_sha256=expected_head, publisher=PUBLISHER,
        source_url=capture["pages"]["observed"]["source_url"], hazards=["rainfall"],
        original_language="ja", artifact_refs=artifacts, upstream_lineage_refs=[], claims=claims,
        limits=["Same station. Completed local calendar day and calendar-month daily rank.",
                "The 1991–2020 normal covers a full month. It is not an event window.",
                "Captured pages need translation and source review before any editorial use."],
        captured_at=captured_at, reference_review=dict(candidate_id=None,
            adjudication="pending_human_and_source_review", benchmark_eligible=False,
            importance=None, detection_deadline=None, bot_match="not_evaluated"), legacy_metadata=None)
    return session.retain_revision(document, expected_head=expected_head, operation_id=operation_id)


def main() -> int:
    from src.commands.postgres_authority import PostgresCommandAuthority

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("socket-directory", "database", "user", "capture-directory", "operation-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--database-port", type=int, required=True)
    parser.add_argument("--expected-head")
    args = parser.parse_args()
    try:
        safe_environment()
        path = Path(args.capture_directory)
        capture = strict_json(read_regular(str(path / "capture.json"), 8192))
        raw = {role: read_regular(str(path / (role + ".html")), MAX_HTML_BYTES) for role in PAGES}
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


if __name__ == "__main__":
    raise SystemExit(main())
