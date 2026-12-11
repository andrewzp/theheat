"""Retain a completed JMA station temperature record for local evidence review."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import re

from src.commands.jma_station_tables import (
    PUBLISHER, STATION, calendar_day, rank_value, retain_table_excerpt, run_station_intake, station_table,
)
from src.commands.schema import utc_datetime
from src.storage.retained_reports import RetainedReportSession, TIME_KEYS, fixed, require, sha

PAGES = {
    "observed": ("daily_a1.php", "a1"),
    "rank": ("rank_a.php", "a4"),
    "normal": ("nml_amd_ym.php", "a2"),
}
TEMPERATURE = r"-?[0-9]{1,2}\.[0-9]"


def retain(session: RetainedReportSession, raw: dict[str, bytes], capture: dict, *,
           expected_head: str | None, operation_id: str) -> dict:
    """Compare a station's new calendar-month daily maximum with its normals."""
    fixed(capture, "station_code prefecture_code observation_date comparison_month pages")
    fixed(capture["pages"], " ".join(PAGES))
    fixed(raw, " ".join(PAGES))
    station, prefecture = capture["station_code"], capture["prefecture_code"]
    require(type(station) is str and re.fullmatch(r"[0-9]{4}", station) is not None
            and type(prefecture) is str and re.fullmatch(r"[0-9]{2}", prefecture) is not None, "jma_station_code")
    day = date.fromisoformat(capture["observation_date"])
    require(day.isoformat() == capture["observation_date"] and 2000 <= day.year <= 2099, "jma_date_invalid")
    comparison = capture["comparison_month"]
    require(type(comparison) is int and 1 <= comparison <= 12 and comparison != day.month,
            "jma_comparison_month_invalid")
    if expected_head is not None:
        sha(expected_head)
    tables = {role: station_table(raw[role], capture["pages"][role], role, station=station, prefecture=prefecture,
                                  day=day, page=page, view=view) for role, (page, view) in PAGES.items()}
    sites = [STATION.match(table.heading("h3")) for table in tables.values()]
    require(all(site is not None for site in sites)
            and len({site.groups() for site in sites if site}) == 1, "jma_capture_station_changed")

    observed, rank, normal = (tables[role] for role in PAGES)
    require(f"{day.year}年{day.month}月（日ごとの値）" in observed.heading("h3")
            and observed.rows[0][:3] == ["日", "降水量", "気温"]
            and observed.rows[1][:6] == ["合計 (mm)", "最大1時間", "最大10分間", "平均 (℃)", "最高", "最低"]
            and observed.rows[2][:6] == ["降水量(mm)", "時分", "降水量(mm)", "時分", "気温(℃)", "時分"],
            "jma_daily_column_changed")
    daily = observed.row_named(str(day.day), unspanned_width=15)
    require(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]|24:00", daily[8]) is not None, "jma_observation_time")

    require(rank.rows[0][:3] == ["要素名／順位", "1位", "2位"]
            and rank.heading("h1") == f"観測史上1～10位の値（{day.month}月としての値）",
            "jma_rank_scope_changed")
    ranked = rank.row_named("日最高気温の高い方から (℃)", unspanned_width=12)
    newest, newest_day = rank_value(ranked[1], TEMPERATURE)
    prior, prior_day = rank_value(ranked[2], TEMPERATURE)
    record_period = ranked[-1]
    period_match = re.fullmatch(rf"([0-9]{{4}})/{day.month} {day.year}/{day.month}", record_period)
    require(period_match is not None and 1 <= int(period_match[1]) <= prior_day.year
            and newest_day == day and prior_day < day and prior_day.month == day.month
            and daily[7] == newest and Decimal(newest) > Decimal(prior), "jma_rank_disagreement")

    require("平年値（年・月ごとの値）" in normal.heading("h3") and normal.rows[0] == ["要素", "気温"]
            and normal.rows[1][:3] == ["平均 (℃)", "日最高 (℃)", "日最低 (℃)"], "jma_normal_column_changed")
    normal_month = normal.row_named(f"{day.month}月", unspanned_width=12)
    comparison_month = normal.row_named(f"{comparison}月", unspanned_width=12)
    period = normal.row_named("統計期間", unspanned_width=12)
    samples = normal.row_named("資料年数", unspanned_width=12)
    require(period[2] == "1991～ 2020" and samples[2] == "30"
            and all(re.fullmatch(TEMPERATURE, row[2]) is not None for row in (normal_month, comparison_month)),
            "jma_normal_unqualified")

    excerpts = {
        "observed": f"{day.isoformat()} | 最高気温 {daily[7]} ℃ | 最高気温の時分 {daily[8]} JST",
        "rank": " | ".join(ranked[:3] + [record_period]),
        "normal": "\n".join(" | ".join([row[0], row[2]]) for row in (normal_month, comparison_month, period, samples)),
    }
    artifacts: list[str] = []
    anchors: dict[str, dict] = {}
    for role, excerpt in excerpts.items():
        origin_id, excerpt_id, anchor = retain_table_excerpt(session, raw[role], capture["pages"][role], role, excerpt)
        artifacts.extend((origin_id, excerpt_id))
        anchors[role] = anchor

    facts = (
        ("observed", "observed", newest, day, "Completed local-day station maximum"),
        ("prior", "rank", prior, prior_day, "Previous station daily maximum for this calendar month"),
        ("observed-month-normal", "normal", normal_month[2], None, "Usual daily maximum for the observation month"),
        ("comparison-month-normal", "normal", comparison_month[2], None, "Usual daily maximum for the comparison month"),
    )
    claims = []
    for key, role, value, event_day, summary in facts:
        calendar = calendar_day(event_day) if event_day is not None else None
        times = dict.fromkeys(TIME_KEYS) | dict(event_start=calendar, event_end=calendar)
        claims.append(dict(claim_id="jma-" + key, summary=summary,
            kind="source_reported_observation" if calendar else "unclassified", anchors=[anchors[role]],
            original_language="ja", translation=dict(text=None, status="unreviewed", decision_ref=None),
            source_review=dict(status="pending", decision_ref=None), attribution=PUBLISHER, times=times,
            quantity=dict(value=value, unit="°C", operator="reported", scope="unknown"),
            geography=dict(reported_scope=f"{observed.heading('h3').split('　')[0]} · JMA {prefecture}/{station}",
                           role="unknown", map_marker=None, geometry=None), identity_reference=None, holds=[]))
    captured_at = max((capture["pages"][role]["retrieved_at"] for role in PAGES), key=utc_datetime)
    document = dict(schema_version=1, lineage_id=f"jma:{prefecture}:{station}:daily-temperature:{day.isoformat()}",
        previous_report_sha256=expected_head, publisher=PUBLISHER,
        source_url=capture["pages"]["observed"]["source_url"], hazards=["heat"],
        original_language="ja", artifact_refs=artifacts, upstream_lineage_refs=[], claims=claims,
        limits=["Same station. Completed Japan local day compared with its calendar-month daily rank.",
                "Normals are 1991–2020 monthly averages of daily maxima.",
                "Captured pages require source and translation review."],
        captured_at=captured_at, reference_review=dict(candidate_id=None,
            adjudication="pending_human_and_source_review", benchmark_eligible=False, importance=None,
            detection_deadline=None, bot_match="not_evaluated"), legacy_metadata=None)
    return session.retain_revision(document, expected_head=expected_head, operation_id=operation_id)


def main() -> int:
    return run_station_intake(__doc__, PAGES, retain)


if __name__ == "__main__":
    raise SystemExit(main())
