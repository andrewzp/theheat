"""Nominate at most one large, qualified fire estimate per ordinary collection."""

import time

from src import state
from src.data import gwis_wildfire_area as area
from src.editorial import gwis_wildfire_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import (
    BotState, _enqueue_story_candidate, _record_source_run, _review_context, _should_draft, _utc_now,
)


def run_gwis_wildfire(bot_state: BotState, current_run: dict | None) -> None:
    if not story.enabled():
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = None
    try:
        seen = story.retained_events(bot_state.get("drafts", []))
        seen.update(bot_state.get("posted_events", []))
        seen.update(bot_state.get("publish_ledger", {}).keys())
        estimate = area.fetch_current(_utc_now, excluded_event_ids=seen)
        if estimate is not None:
            observed = 1
            bundle = story.build_bundle(estimate)
            note = (story.nomination_hold(bundle, bot_state.get("drafts", []))
                    or story.source_hold(bundle, now=_utc_now, minimum_delay=story.AUTO_DELAY))
            score = _build_score("fire", severity=88, novelty=80, timeliness=85, confidence=84,
                                 shareability=89, sensitivity=48, threshold=72,
                                 reasons=["Current satellite-derived affected area exceeds the area of Barbados"])
            if note is None and not state.is_duplicate(bot_state, bundle.event_id) and _should_draft(score, bundle.event_id):
                promoted = int(_enqueue_story_candidate(
                    bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                    event_id=bundle.event_id, review_context=_review_context(
                        source="Copernicus GWIS via GDACS", source_key=story.SOURCE,
                        headline="Large satellite-derived wildfire area estimate", current_run=current_run,
                        facts=list(bundle.current_facts),
                    ),
                ))
    except area.GwisAreaHeld as exc:
        note = str(exc)
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed,
                       promoted=promoted, drafted=0, note=note, status="degraded" if note else "success")
