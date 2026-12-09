"""Expose a completed JMA comparison for source review in ordinary alerts history."""
from __future__ import annotations

from datetime import date, datetime, timedelta
import os
import re
import time

from src.commands.schema import CommandError, utc_datetime, utc_text
from src.data import jma_completed_highs as jma
from src.orchestrator.common import _utc_now
from src.orchestrator.telemetry import _record_source_run
from src.state_schema import BotState


def _refresh_window(now: datetime) -> datetime | None:
    """JMA publishes at about 01, 05, 13 and 19 JST. Allow ten minutes for arrival."""
    local = now.astimezone(jma.ZONE)
    for hour in (19, 13, 5, 1):
        window = local.replace(hour=hour, minute=10, second=0, microsecond=0)
        if local >= window:
            return window
    return None


def _complete_leader(value, day: date) -> bool:
    if not isinstance(value, dict):
        return False
    station_id = value.get("station_id")
    names = [value.get(key) for key in ("prefecture", "station")]
    temperatures = [value.get(key, "") for key in ("high_c", "prior_high_c", "difference_c")]
    if (not isinstance(station_id, str) or not re.fullmatch("[0-9]{5}", station_id)
            or not all(isinstance(name, str) and 1 <= len(name) <= 100 and name.isprintable() for name in names)
            or not all(isinstance(temp, str) and re.fullmatch(r"-?[0-9]{1,3}\.[0-9]", temp) for temp in temperatures)):
        return False
    try:
        prior = date.fromisoformat(value.get("prior_day", ""))
    except (TypeError, ValueError):
        return False
    first_year = value.get("first_year")
    high, previous, excess = (int(temp.replace(".", "")) for temp in temperatures)
    return (prior.isoformat() == value["prior_day"] and prior.month == day.month and prior < day
            and type(first_year) is int and 1800 <= first_year <= prior.year
            and high - previous == excess > 0)


def _complete_capture(row: dict, receipt: dict, day: date) -> bool:
    counts = [receipt.get(key, -1) for key in (
        "station_rows", "normal_observations", "records_broken", "records_tied", "held_marked_records",
    )]
    if not all(type(count) is int and 0 <= count <= jma.MAX_ROWS for count in counts):
        return False
    stations, normal, broken, tied, held = counts
    leader = receipt.get("leader")
    return (
        receipt.get("timezone") == jma.ZONE.key
        and type(row.get("observed")) is int and row["observed"] == normal
        and all(type(row.get(key)) is int and row[key] == 0 for key in ("promoted", "writer_attempted", "drafted"))
        and 0 < normal <= stations and broken + tied <= normal and broken + tied + held <= stations
        and (_complete_leader(leader, day) if broken else "leader" in receipt and leader is None)
    )


def _saved_in_window(state: BotState, window: datetime, now: datetime) -> bool:
    day = window.date() - timedelta(days=1)
    for run in state.get("run_history", []):
        if (not isinstance(run, dict) or not run.get("id") or run.get("retention_conflict") or run.get("collection_paused")
                or run.get("mode") not in ("alerts", "both")):
            continue
        sources = run.get("sources")
        if not isinstance(sources, list):
            continue
        rows = [row for row in sources
                if isinstance(row, dict) and row.get("source") == jma.SOURCE_KEY]
        if len(rows) != 1 or rows[0].get("status") != "success":
            continue
        details = rows[0].get("details")
        if not isinstance(details, dict):
            continue
        receipt = details.get(jma.SOURCE_KEY)
        if not isinstance(receipt, dict) or not _complete_capture(rows[0], receipt, day):
            continue
        digest = receipt.get("sha256")
        if (receipt.get("day") != day.isoformat() or receipt.get("url") != jma.source_url(day)
                or not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest)):
            continue
        try:
            began = utc_datetime(details.get("jma_fetch_started_at"))
            captured = utc_datetime(receipt.get("retrieved_at"))
            run_start = utc_datetime(run.get("started_at"))
            run_end = utc_datetime(run.get("ended_at"))
        except CommandError:
            continue
        if window <= began and run_start <= began <= captured <= run_end <= now:
            return True
    return False


def run_jma_completed_highs(bot_state: BotState, current_run: dict | None) -> None:
    if os.environ.get(jma.FLAG) != "1":
        return
    before = _utc_now()
    window = _refresh_window(before)
    if window is None or _saved_in_window(bot_state, window, before):
        return
    started = time.perf_counter()
    try:
        _, receipt = jma.capture_current(clock=_utc_now)
    except jma.CaptureHold as hold:
        _record_source_run(current_run, bot_state, jma.SOURCE_KEY, started, status="degraded", note=str(hold))
        return
    _record_source_run(current_run, bot_state, jma.SOURCE_KEY, started, status="success",
                       observed=receipt["normal_observations"],
                       details={jma.SOURCE_KEY: receipt, "jma_fetch_started_at": utc_text(before)})
