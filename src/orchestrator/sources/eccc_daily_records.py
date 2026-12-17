"""Nominate only qualified Environment Canada observed area summaries."""

from dataclasses import replace
import time

from src import state
from src.data import eccc_daily_records
from src.editorial import eccc_area_story as story
from src.editorial.scoring import score_simultaneous_records
from src.orchestrator.common import (
    BotState, _enqueue_story_candidate, _fact, _record_source_run, _review_context, _should_draft, _utc_now,
)


def run_eccc_daily_records(bot_state: BotState, current_run: dict | None) -> None:
    if not story.enabled():
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = None
    try:
        summary = eccc_daily_records.fetch_summary(_utc_now)
        observed = len(summary.records)
        bundle = story.build_bundle(summary)
        count = len(summary.broken_records)
        score = replace(
            score_simultaneous_records(count, []),
            reasons=[f"{count} official daily area highs exceeded previous marks", "qualifying historical comparator"],
        )
        note = story.episode_hold(bundle, bot_state.get("drafts", []))
        if note is None and not state.is_duplicate(bot_state, bundle.event_id) and _should_draft(score, bundle.event_id):
            context = _review_context(
                source="Environment Canada", source_key=story.SOURCE,
                headline="Observed New Brunswick daily heat records", current_run=current_run,
                facts=[_fact("Observation date", summary.observed_on.isoformat()),
                       _fact("Broken area records", count),
                       _fact("Bulletin", summary.bulletin.url)],
            )
            promoted = int(_enqueue_story_candidate(
                bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                event_id=bundle.event_id, review_context=context, tweet_date=summary.observed_on.isoformat(),
            ))
    except eccc_daily_records.SummaryHeld as exc:
        note = str(exc)
    ordinary_holds = {"eccc_below_editorial_gate", "eccc_recent_area_heat_story", "eccc_no_public_summary"}
    _record_source_run(current_run, bot_state, story.SOURCE, started,
                       observed=observed, promoted=promoted, drafted=0,
                       status="degraded" if note and note not in ordinary_holds else "success", note=note)
