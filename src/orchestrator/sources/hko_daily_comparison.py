"""Save the official station comparison in normal alerts run history for review."""
from __future__ import annotations

import os
import time

from src.data import hko_daily_capture as hko
from src.orchestrator.common import _utc_now
from src.orchestrator.telemetry import _record_source_run
from src.state_schema import BotState


def run_hko_daily_comparison(bot_state: BotState, current_run: dict | None) -> None:
    if os.environ.get(hko.FLAG) != "1":
        return
    started = time.perf_counter()
    try:
        comparison = hko.capture_current(clock=_utc_now)
    except hko.CaptureHold as hold:
        _record_source_run(current_run, bot_state, hko.SOURCE_KEY, started, status="degraded", note=str(hold))
        return
    evidence = comparison.review_evidence()
    if evidence["status"] == "available_for_review":
        note = (f'Hong Kong Observatory, {evidence["day"]}: provisional low {evidence["observed_low_c"]}°C, '
                f'{evidence["difference_c"]}°C above the derived daily high baseline ({evidence["normal_daily_max_c"]}°C). '
                'Available for source review.')
    else:
        note = "The completed Observatory low stayed at or below the derived daily high baseline."
    _record_source_run(current_run, bot_state, hko.SOURCE_KEY, started, status="success", observed=1,
                       note=note, details={"hko_daily_comparison": evidence})
