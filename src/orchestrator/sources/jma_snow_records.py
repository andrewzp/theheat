"""Nominate at most one qualified Japanese snowfall story per ordinary run."""

from datetime import timedelta
import time

from src import state
from src.data import jma_snow as snow
from src.editorial import jma_snow_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import BotState, _enqueue_story_candidate, _record_source_run, _should_draft, _utc_now


def run_jma_snow_records(bot_state: BotState, current_run: dict | None) -> None:
    if not story.enabled():
        return
    started = time.perf_counter()
    promoted = observed = 0
    note = details = None
    try:
        now = _utc_now()
        local = now.astimezone(snow.LOCAL)
        report_day = local.date() - timedelta(days=1)
        reports = [(report_day, hours) for hours in snow.WINDOWS]
        previous_end = local.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
        if now + story.AUTO_DELAY - previous_end <= snow.MAX_AGE:
            reports.append((report_day - timedelta(days=1), 72))
        deadline = time.monotonic() + 12
        for day, hours in reports:
            try:
                records = snow.fetch_records(day, now, window_hours=hours, deadline=deadline)
            except snow.SnowDayStillOpen as hold:
                note = str(hold)
                continue
            observed += len(records)
            for record in records:
                candidate_id = story.event_id(record)
                if state.is_duplicate(bot_state, candidate_id):
                    continue
                bundle = story.build_bundle(record)
                note = (story.episode_hold(bundle, bot_state.get("drafts", []))
                        or story.source_hold(bundle, now=_utc_now, minimum_delay=story.AUTO_DELAY))
                if note:
                    continue
                headline = f"Observed {hours}-hour snowfall"
                score = _build_score(story.KIND, severity=83, novelty=90, timeliness=86, confidence=90,
                                     shareability=88, sensitivity=0, threshold=72,
                                     reasons=[f"{headline} substantially above a same-station monthly mark"])
                if _should_draft(score, candidate_id) and _enqueue_story_candidate(
                        bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                        event_id=candidate_id, review_context={"source": "Japan Meteorological Agency",
                            "source_key": story.SOURCE, "headline": headline, "facts": bundle.current_facts},
                        tweet_date=record.ended_at.isoformat()):
                    promoted = 1
                    details = {"event_id": candidate_id, "report_day": day.isoformat(),
                               "bulletin_sha256": record.bulletin_sha256, "window_hours": hours}
                    break
            if promoted:
                break
    except snow.SnowHeld as hold:
        note = str(hold)
    ordinary_hold = {"jma_snow_overlapping_observation", "jma_snow_expired_or_incomplete"}
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed, promoted=promoted,
                       drafted=0, note=note, details=details,
                       status="degraded" if note and note not in ordinary_hold else "success")
