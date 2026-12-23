"""Nominate an observed tornado with separately reported building damage."""

import time

from src import state
from src.data import spc_tornado as source
from src.editorial import spc_tornado_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import BotState, _enqueue_story_candidate, _record_source_run, _should_draft, _utc_now


def run_spc_observed_tornado(bot_state: BotState, current_run: dict | None) -> None:
    if not story.scheduled_drafting_allowed(bot_state):
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = None
    try:
        case = source.read_case(_utc_now)
        if case:
            observed = 1
            bundle = story.build_bundle(case)
            if not state.is_duplicate(bot_state, bundle.event_id):
                note = (story.episode_hold(bundle, bot_state.get("drafts", []))
                        or story.source_hold(bundle, now=_utc_now, minimum_delay=story.AUTO_DELAY))
                score = _build_score("tornado", severity=78, novelty=77, timeliness=90, confidence=90,
                                     shareability=85, sensitivity=30, threshold=72,
                                     reasons=["Observed tornado and attributed reports of significant building damage"])
                if not note and _should_draft(score, bundle.event_id):
                    promoted = int(_enqueue_story_candidate(
                        bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                        event_id=bundle.event_id, review_context={"source": "NOAA Storm Prediction Center",
                            "source_key": story.SOURCE, "headline": "Observed tornado and preliminary damage",
                            "facts": bundle.current_facts},
                        tweet_date=case.ground.at.isoformat(),
                    ))
    except source.TornadoHeld as exc:
        note = str(exc)
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed,
                       promoted=promoted, status="degraded" if note else "success", note=note)
