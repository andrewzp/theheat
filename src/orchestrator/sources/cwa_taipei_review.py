"""Record a bounded Taipei station review opportunity during ordinary collection."""
from __future__ import annotations

from datetime import datetime, timedelta
import os
import time

from src.commands.schema import CommandError, utc_datetime, utc_text
from src.data import cwa_capture as cwa
from src.orchestrator.common import _utc_now
from src.orchestrator.telemetry import _record_source_run
from src.state_schema import BotState


def _window(now: datetime) -> datetime | None:
    local = now.astimezone(cwa.ZONE)
    if (local.date() - timedelta(days=1)).month == 12:
        for hour in (18, 12):
            start = local.replace(hour=hour, minute=45, second=0, microsecond=0)
            if local >= start:
                return start
    return None


def _completed_attempt(state: BotState, window: datetime, now: datetime) -> bool:
    for run in state.get("run_history", []):
        if (not isinstance(run, dict) or not run.get("id") or run.get("retention_conflict") or run.get("collection_paused")
                or run.get("configuration_only")
                or run.get("mode") not in ("alerts", "both") or not isinstance(run.get("sources"), list)):
            continue
        rows = [row for row in run["sources"] if isinstance(row, dict) and row.get("source") == cwa.SOURCE_KEY]
        if len(rows) != 1 or rows[0].get("status") not in ("success", "degraded"):
            continue
        details = rows[0].get("details")
        if not isinstance(details, dict) or details.get("cwa_collection_window") != utc_text(window):
            continue
        try:
            begun = utc_datetime(details.get("cwa_fetch_started_at"))
            run_start = utc_datetime(run.get("started_at"))
            run_end = utc_datetime(run.get("ended_at"))
        except CommandError:
            continue
        if window <= begun and run_start <= begun <= run_end <= now:
            return True
    return False


def run_cwa_taipei_review(bot_state: BotState, current_run: dict | None) -> None:
    if os.environ.get(cwa.FLAG) != "1" or current_run is None:
        return
    if any(isinstance(row, dict) and row.get("source") == cwa.SOURCE_KEY for row in current_run.get("sources", [])):
        return
    before = _utc_now()
    window = _window(before)
    if window is None or _completed_attempt(bot_state, window, before):
        return
    details = dict(cwa_collection_window=utc_text(window), cwa_fetch_started_at=utc_text(before))
    started = time.perf_counter()
    try:
        raw, receipt = cwa.capture_public(clock=_utc_now)
        capture_time = utc_datetime(receipt["completed_utc"])
        if not before <= capture_time <= _utc_now() or _window(capture_time) != window:
            raise cwa.CwaCaptureError("cwa_collection_window_changed")
        evidence = cwa.review_evidence(raw, receipt)
    except cwa.CwaCaptureError as error:
        _record_source_run(current_run, bot_state, cwa.SOURCE_KEY, started, status="degraded",
                           note=str(error), details=details)
        return
    note = ("Completed Taipei station streak available for source review."
            if evidence["status"] == "available_for_source_review" else "No qualifying Taipei December streak.")
    _record_source_run(current_run, bot_state, cwa.SOURCE_KEY, started, status="success", observed=1,
                       note=note, details=details | {cwa.SOURCE_KEY: evidence})
