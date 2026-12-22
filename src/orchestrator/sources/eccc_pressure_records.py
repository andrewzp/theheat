"""Nominate a dated provincial pressure record for editorial review."""

import time

from src import state
from src.data import eccc_daily_records, eccc_pressure_records
from src.editorial import eccc_pressure_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import (
    BotState, _enqueue_story_candidate, _fact, _record_source_run, _review_context, _should_draft, _utc_now,
)


def run_eccc_pressure_records(bot_state: BotState, current_run: dict | None) -> None:
    if not story.enabled():
        return
    started = time.perf_counter()
    promoted = observed = 0
    note = None
    try:
        record = eccc_pressure_records.fetch_record(_utc_now)
        observed = 1
        bundle = story.build_bundle(record)
        story.expected_text(bundle)
        score = _build_score(
            story.KIND, severity=92, novelty=95, timeliness=87, confidence=93, shareability=89,
            sensitivity=4, threshold=80, reasons=["Official provincial monthly land-pressure record"],
        )
        if not state.is_duplicate(bot_state, bundle.event_id) and _should_draft(score, bundle.event_id):
            context = _review_context(
                source=story.PUBLISHER, source_key=story.SOURCE,
                headline="Observed Newfoundland and Labrador land-pressure record", current_run=current_run,
                facts=[_fact("New record", f"{record.current_hpa:.1f} hPa at {record.station}"),
                       _fact("Previous record", f"{record.prior_hpa:.1f} hPa at {record.prior_station}"),
                       _fact("Bulletin", record.bulletin.url)],
            )
            promoted = int(_enqueue_story_candidate(
                bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                event_id=bundle.event_id, review_context=context, tweet_date=record.observed_on.isoformat(),
            ))
    except eccc_daily_records.SummaryHeld as exc:
        note = str(exc)
    ordinary_holds = {"eccc_no_current_issue", "eccc_pressure_no_record_reported"}
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed, promoted=promoted, drafted=0,
                       status="degraded" if note and note not in ordinary_holds else "success", note=note)
