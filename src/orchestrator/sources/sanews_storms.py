"""Retain source-owned storm leads without spending a writer slot."""

from dataclasses import asdict
import os
from time import perf_counter

from src.data.sanews_storms import ReportHeld, discover
from src.orchestrator.common import BotState, _record_source_run, _utc_now

SOURCE = "sanews_storm_discovery"
ENABLE_FLAG = "THEHEAT_SANEWS_STORM_DISCOVERY"


def enabled() -> bool:
    return os.environ.get(ENABLE_FLAG) == "1"


def run_sanews_storm_discovery(bot_state: BotState, current_run: dict | None) -> None:
    if not enabled():
        return
    started = perf_counter()
    try:
        result = discover(_utc_now)
    except ReportHeld as exc:
        _record_source_run(current_run, bot_state, SOURCE, started, status="degraded", note=str(exc))
        return
    _record_source_run(
        current_run, bot_state, SOURCE, started, status="degraded" if result.held else "success",
        observed=len(result.reports), note="; ".join(result.held) or None,
        details={
            "source_credit": "SAnews.gov.za",
            "index_entries": result.index_entries,
            "rss_entries": result.rss_entries,
            "deferred": result.deferred,
            "reports": [asdict(lead) for lead in result.reports],
            "evidence_role": "editorial_lead_only",
        },
    )
