"""Nominate one current completed-day snowfall record from NWS Seattle."""

import time

from src import state
from src.data import nws_completed_snow as snow
from src.editorial import nws_snow_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import BotState, _enqueue_story_candidate, _record_source_run, _should_draft, _utc_now


def run_nws_snow_records(bot_state: BotState, current_run: dict | None) -> None:
    if not story.enabled():
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = details = None
    try:
        record = snow.read_current(_utc_now)
        observed = 1
        candidate = story.event_id(record)
        if not state.is_duplicate(bot_state, candidate):
            bundle = story.build_bundle(record)
            note = (story.episode_hold(bundle, bot_state.get("drafts", []))
                    or story.source_hold(bundle, now=_utc_now, minimum_delay=story.AUTO_DELAY))
            score = _build_score(story.KIND, severity=83, novelty=88, timeliness=86, confidence=90,
                                 shareability=88, sensitivity=0, threshold=72,
                                 reasons=["Completed snowfall substantially above the same-station date record"])
            if not note and _should_draft(score, candidate):
                promoted = int(_enqueue_story_candidate(
                    bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                    event_id=candidate, review_context={"source": "National Weather Service Seattle",
                        "source_key": story.SOURCE, "headline": "Completed daily snowfall", "facts": bundle.current_facts},
                    tweet_date=record.issued_at.isoformat(),
                ))
                if promoted:
                    details = {"event_id": candidate, "report_day": record.day.isoformat(),
                               "bulletin_sha256": record.source_sha256}
    except snow.SnowReportHeld as hold:
        note = str(hold)
    ordinary_hold = {"nws_snow_incomplete_day", "nws_snow_product_stale", "nws_snow_record_unqualified",
                     "nws_snow_adjacent_observation", "nws_snow_expired_or_incomplete"}
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed, promoted=promoted,
                       drafted=0, note=note, details=details,
                       status="degraded" if note and note not in ordinary_hold else "success")
