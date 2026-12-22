"""Queue a dated Mato Grosso do Sul assessment in the ordinary writer slate."""
import time

from src import state
from src.data.mato_grosso_flood import ReportHeld, fetch_report
from src.editorial import mato_grosso_flood_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import (
    BotState, _enqueue_story_candidate, _record_source_run, _should_draft, _utc_now,
)

_NO_STORY = frozenset({
    "mato_no_recent_report", "mato_impact_below_gate_or_inconsistent", "mato_recent_statewide_flood",
})


def run_mato_grosso_flood(bot_state: BotState, current_run: dict | None) -> None:
    if not story.enabled():
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = None
    details = None
    try:
        report = fetch_report(_utc_now)
        observed = 1
        bundle = story.build_bundle(report)
        details = {
            "event_id": bundle.event_id, "article_id": report.entry.article_id,
            "published_at": report.entry.published_at.isoformat(), "body_sha256": report.body_sha256,
        }
        note = story.episode_hold(bundle, bot_state.get("drafts", []))
        score = _build_score(story.KIND, severity=89, novelty=78, timeliness=88, confidence=91,
                             shareability=82, sensitivity=0, threshold=72,
                             reasons=["State report of damage and multiple municipal emergency declarations"])
        if note is None and not state.is_duplicate(bot_state, bundle.event_id) and _should_draft(score, bundle.event_id):
            promoted = int(_enqueue_story_candidate(
                bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                event_id=bundle.event_id, review_context={"source": "Mato Grosso do Sul state government",
                    "source_key": story.SOURCE, "headline": "Statewide rain damage in Mato Grosso do Sul",
                    "facts": bundle.current_facts}, tweet_date=report.entry.published_at.isoformat(),
            ))
    except ReportHeld as hold:
        note = str(hold)
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed,
                       promoted=promoted, drafted=0, note=note, details=details,
                       status="degraded" if note and note not in _NO_STORY else "success")
