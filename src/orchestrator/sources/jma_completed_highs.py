"""Expose a completed JMA comparison for source review in ordinary alerts history."""
from __future__ import annotations

import os
import time

from src.data import jma_completed_highs as jma
from src.orchestrator.common import _utc_now
from src.orchestrator.telemetry import _record_source_run
from src.state_schema import BotState


def run_jma_completed_highs(bot_state: BotState, current_run: dict | None) -> None:
    if os.environ.get(jma.FLAG) != "1":
        return
    started = time.perf_counter()
    try:
        _, receipt = jma.capture_current(clock=_utc_now)
    except jma.CaptureHold as hold:
        _record_source_run(current_run, bot_state, jma.SOURCE_KEY, started, status="degraded", note=str(hold))
        return
    _record_source_run(current_run, bot_state, jma.SOURCE_KEY, started, status="success",
                       observed=receipt["normal_observations"], details={jma.SOURCE_KEY: receipt})
