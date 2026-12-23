"""Nominate one observed Asunción flood with a new crossing or historical high."""

import time

from src import state
from src.data import asuncion_river
from src.editorial import asuncion_river_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import BotState, _enqueue_story_candidate, _record_source_run, _review_context, _should_draft, _utc_now


def run_asuncion_river(bot_state: BotState, current_run: dict | None) -> None:
    if not story.enabled():
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = None
    try:
        reading = asuncion_river.fetch_stage(_utc_now)
        observed = len(reading.recent)
        bundle = story.build_bundle(reading)
        if not state.is_duplicate(bot_state, bundle.event_id):
            note = (story.nomination_hold(bundle, bot_state.get("drafts", []))
                    or story.source_hold(bundle, now=_utc_now, minimum_delay=story.AUTO_DELAY))
            reason = ("Highest observed stage since the port authority's 1983 comparison"
                      if reading.historical_milestone is not None else
                      "Observed rise and a new exceedance of the gauge's disaster threshold")
            score = _build_score("river_flood", severity=89, novelty=76, timeliness=85, confidence=90,
                                 shareability=80, sensitivity=58, threshold=72,
                                 reasons=[reason])
            if note is None and _should_draft(score, bundle.event_id):
                promoted = int(_enqueue_story_candidate(
                    bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                    event_id=bundle.event_id, review_context=_review_context(
                        source="MADES / DMH-DINAC", source_key=story.SOURCE,
                        headline="Observed Paraguay River rise at Asunción", current_run=current_run,
                        facts=list(bundle.current_facts),
                    ),
                ))
    except asuncion_river.AsuncionSourceHeld as exc:
        note = str(exc)
    ordinary_hold = {"asuncion_new_disaster_stage_required", "asuncion_prior_episode_not_reset",
                     "asuncion_episode_already_retained"}
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed,
                       promoted=promoted, drafted=0, note=note,
                       status="degraded" if note and note not in ordinary_hold else "success")
