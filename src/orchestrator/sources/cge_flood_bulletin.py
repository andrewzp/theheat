"""Queue a qualified São Paulo CGE observation through the shared writer slot."""

import time

from src import state
from src.data.cge_flood_bulletin import BulletinHeld, fetch_completed_bulletin
from src.editorial import cge_flood_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import (
    BotState, _enqueue_story_candidate, _record_source_run, _should_draft, _utc_now,
)


def run_cge_flood_bulletin(bot_state: BotState, current_run: dict | None) -> None:
    if not story.enabled():
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = None
    details = {}
    try:
        bulletin = fetch_completed_bulletin(_utc_now)
        observed = len(bulletin.confirmed_waterways)
        bundle = story.build_bundle(bulletin)
        details = {
            "event_id": bundle.event_id, "article_id": bulletin.article_id,
            "observed_through": bulletin.observed_through.isoformat(), "edition_sha256": bulletin.article_sha256,
        }
        score = _build_score(
            story.KIND, severity=88, novelty=82, timeliness=86, confidence=90, shareability=90,
            sensitivity=0, threshold=72, reasons=["Official named overflows", "City rain compared with same-source monthly average"],
        )
        note = story.episode_hold(bundle, bot_state.get("drafts", []))
        if note is None and not state.is_duplicate(bot_state, bundle.event_id) and _should_draft(score, bundle.event_id):
            promoted = int(_enqueue_story_candidate(
                bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                event_id=bundle.event_id, review_context={"source": "São Paulo CGE", "source_key": story.SOURCE,
                    "headline": "Observed flooding in São Paulo", "facts": bundle.current_facts},
                tweet_date=bulletin.observed_through.isoformat(),
            ))
    except BulletinHeld as hold:
        note = str(hold)
    no_candidate = {"cge_recent_city_flood", "cge_below_editorial_gate", "cge_missing_scoped_observation",
                    "cge_observation_stale_or_future"}
    _record_source_run(current_run, bot_state, story.SOURCE, started,
                       observed=observed, promoted=promoted, drafted=0,
                       status="degraded" if note and note not in no_candidate else "success", note=note, details=details or None)
