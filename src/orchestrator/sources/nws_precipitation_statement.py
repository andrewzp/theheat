"""Rank one attributable NWS gauge comparison in the ordinary collection."""

import time

from src import state
from src.data.nws_precipitation_statement import StatementHeld, fetch_statement
from src.editorial import nws_rain_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import BotState, _enqueue_story_candidate, _record_source_run, _should_draft, _utc_now


def run_nws_precipitation_statement(bot_state: BotState, current_run: dict | None) -> None:
    if not story.enabled():
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = details = None
    try:
        bulletin = fetch_statement(_utc_now)
        bundle = story.build_bundle(bulletin)
        observed = len(bulletin.gauges)
        details = {"event_id": bundle.event_id, "product_id": bulletin.product_id,
                   "product_issued_at": bulletin.issued_at.isoformat(), "statement_sha256": bulletin.text_sha256}
        score = _build_score(story.KIND, severity=91, novelty=75, timeliness=87, confidence=84,
                             shareability=88, sensitivity=0, threshold=72,
                             reasons=["Extreme storm rainfall reported by separate nearby gauges"])
        note = (story.source_hold(bundle, now=_utc_now, minimum_delay=story.AUTO_DELAY)
                or story.episode_hold(bundle, bot_state.get("drafts", [])))
        if not note and not state.is_duplicate(bot_state, bundle.event_id) and _should_draft(score, bundle.event_id):
            promoted = int(_enqueue_story_candidate(
                bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                event_id=bundle.event_id, review_context={"source": "National Weather Service Tampa Bay",
                    "source_key": story.SOURCE, "headline": "Reported storm rainfall", "facts": bundle.current_facts},
                tweet_date=bulletin.issued_at.isoformat(),
            ))
    except StatementHeld as hold:
        note = str(hold)
    no_candidate = {"nws_rain_below_editorial_gate", "nws_rain_no_recent_statement", "nws_rain_issue_stale_or_future",
                    "nws_rain_overlapping_storm", "nws_rain_copy_exceeds_cap"}
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed, promoted=promoted,
                       drafted=0, status="degraded" if note and note not in no_candidate else "success",
                       note=note, details=details)
