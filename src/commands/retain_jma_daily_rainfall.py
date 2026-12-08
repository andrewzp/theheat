"""Retain three captured JMA station tables for local rainfall evidence review."""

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
    "observed": ("daily_s1.php", "h0"),
    "rank": ("rank_s.php", "a2s"),
    "normal": ("nml_sfc_ym.php", "a1s"),
}
AMOUNT = r"[0-9]{1,5}\.[0-9]"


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
    tables = {role: station_table(raw[role], capture["pages"][role], role, station=station, prefecture=prefecture,
                                  day=day, page=page, view=view) for role, (page, view) in PAGES.items()}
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
    newest, newest_day = rank_value(ranked[1], AMOUNT)
    prior, prior_day = rank_value(ranked[2], AMOUNT)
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
        origin, excerpt, anchor = retain_table_excerpt(session, raw[role], capture["pages"][role], role, selection)
        artifacts.extend((origin, excerpt))
        event_day = dates[role]
        calendar = calendar_day(event_day) if event_day is not None else None
        claims.append(dict(claim_id="jma-" + role, summary=summaries[role],
            kind="source_reported_observation" if calendar else "unclassified",
            anchors=[anchor],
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
    return run_station_intake(__doc__, PAGES, retain)


if __name__ == "__main__":
    raise SystemExit(main())
