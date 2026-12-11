"""Nominate a meaningful completed-day Camarillo record into the ordinary slate."""
from __future__ import annotations

import os
import time

from src.data import nws_completed_rainfall as source
from src.editorial.publication import automatic_publication_policy
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import _record_source_run, _should_draft, _utc_now
from src.orchestrator.triage_queue import _enqueue_story_candidate
from src.state_schema import BotState


def run_nws_completed_rainfall(bot_state: BotState, current_run: dict | None) -> None:
    if os.environ.get(source.ENABLE_FLAG) != "1":
        return
    started = time.perf_counter()
    hold = source.settings_hold()
    if hold is not None or not automatic_publication_policy(bot_state)["enabled"]:
        _record_source_run(current_run, bot_state, source.SOURCE_KEY, started, status="skipped",
                           note=hold or "nws_completed_rainfall_publication_paused")
        return
    try:
        bundle, captured = source.capture_current()
    except source.SourceHold as exc:
        _record_source_run(current_run, bot_state, source.SOURCE_KEY, started, status="degraded", note=str(exc))
        return
    if captured > _utc_now():
        _record_source_run(current_run, bot_state, source.SOURCE_KEY, started, status="degraded", observed=1,
                           note="nws_completed_rainfall_capture_clock")
        return
    if bundle is None:
        _record_source_run(current_run, bot_state, source.SOURCE_KEY, started, status="success", observed=1,
                           note="Completed report has no marked record above twice its prior same-date value")
        return
    if hold := source.bundle_hold(bundle, clock=_utc_now, pending_delay=True, bot_state=bot_state):
        _record_source_run(current_run, bot_state, source.SOURCE_KEY, started, status="degraded", observed=1,
                           note=hold)
        return
    event_id = bundle.event_id
    hold = source.operation_hold(event_id, bot_state)
    promoted = False
    if hold is None:
        score = _build_score(source.KIND, severity=88, novelty=90, timeliness=88, confidence=90,
            shareability=90, sensitivity=0, threshold=80,
            reasons=["Completed official airport rainfall exceeds twice the previous same-date record"])
        if _should_draft(score, event_id):
            promoted = _enqueue_story_candidate(bot_state, bundle=bundle, score=score, source=source.SOURCE_KEY,
                legacy_type=source.KIND, event_id=event_id, review_context={"source": "NWS Los Angeles/Oxnard",
                    "source_key": source.SOURCE_KEY, "headline": "Completed Camarillo Airport rainfall record",
                    "facts": bundle.current_facts})
    status = "success" if hold in (None, "nws_completed_rainfall_event_retained") else "skipped"
    _record_source_run(current_run, bot_state, source.SOURCE_KEY, started, status=status, observed=1,
                       promoted=int(promoted), drafted=0, note=hold)
