"""Nominate one newly receded observed phase at Arpae's Gandazzolo gauge."""

import time

from src import state
from src.data import arpae_reno as river
from src.editorial import arpae_reno_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import BotState, _enqueue_story_candidate, _record_source_run, _should_draft, _utc_now


def run_arpae_reno_flood(bot_state: BotState, current_run: dict | None) -> None:
    if not story.scheduled_drafting_allowed(bot_state):
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = None
    try:
        phase = river.fetch_phase(_utc_now)
        observed = 1
        bundle = story.build_bundle(phase)
        if not state.is_duplicate(bot_state, bundle.event_id):
            note = (story.episode_hold(bundle, bot_state.get("drafts", []))
                    or story.source_hold(bundle, now=_utc_now, minimum_delay=story.AUTO_DELAY))
            score = _build_score("river_flood", severity=83, novelty=71, timeliness=85, confidence=92,
                                 shareability=80, sensitivity=34, threshold=72,
                                 reasons=["Observed sustained exceedance of the station's local second flood threshold"])
            if not note and _should_draft(score, bundle.event_id):
                promoted = int(_enqueue_story_candidate(
                    bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                    event_id=bundle.event_id, review_context={
                        "source": river.PUBLISHER, "source_key": story.SOURCE,
                        "headline": "Observed Reno River recession near Bologna", "facts": bundle.current_facts,
                    },
                    tweet_date=phase.receded.isoformat(),
                ))
    except river.RenoHeld as exc:
        note = str(exc)
    ordinary_hold = {river.NO_PHASE, "reno_episode_already_retained", "reno_stale_or_future"}
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed,
                       promoted=promoted, status="degraded" if note and note not in ordinary_hold else "success",
                       note=note)
