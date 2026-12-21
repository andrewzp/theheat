"""Nominate one verified, properly scoped French coastal wind story."""

import time

from src import state
from src.data import wis2_french_synop as synop
from src.editorial import wis2_wind_story as story
from src.editorial.scoring._shared import _build_score
from src.orchestrator.common import (
    BotState, _enqueue_story_candidate, _record_source_run, _should_draft, _utc_now,
)

enabled = story.enabled


def run_wis2_french_synop(bot_state: BotState, current_run: dict | None) -> None:
    if not enabled():
        return
    started = time.perf_counter()
    try:
        capture = synop.fetch_hour(_utc_now())
    except synop.SynopHold as exc:
        _record_source_run(current_run, bot_state, synop.SOURCE, started, status="degraded", note=str(exc))
        return
    cluster, span = synop.cluster(capture, _utc_now())
    promoted = 0
    gate = None
    if cluster and not capture.holds:
        bundle = story.build_bundle(capture)
        gate = (story.episode_hold(bundle, bot_state)
                or story.source_hold(bundle, now=_utc_now, minimum_delay=story.AUTO_DELAY))
        if state.is_duplicate(bot_state, bundle.event_id):
            gate = "wis2_coastal_wind_episode_already_retained"
        if not gate:
            score = _build_score(story.KIND, severity=81, novelty=84, timeliness=90, confidence=90,
                                 shareability=87, sensitivity=0, threshold=72,
                                 reasons=["Multiple stations recorded strong coastal gusts in the same hour"])
            if _should_draft(score, bundle.event_id):
                admission: dict = {}
                promoted = int(_enqueue_story_candidate(
                    bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                    event_id=bundle.event_id, tweet_date=capture.observed_at.isoformat(),
                    review_context={"source": "Météo-France", "source_key": story.SOURCE,
                                    "headline": "Observed coastal wind gusts", "facts": bundle.current_facts},
                    admission_out=admission,
                ))
                if not promoted:
                    gate = str(admission.get("disposition", "wis2_candidate_not_admitted"))
            else:
                gate = "wis2_score_below_gate"
    _record_source_run(
        current_run, bot_state, synop.SOURCE, started, promoted=promoted,
        status="degraded" if capture.holds else "success", observed=len(capture.observations),
        note="Some station observations were held" if capture.holds else gate,
        details={
            "observation_hour_utc": capture.observed_at.isoformat(),
            "station_holds": capture.holds,
            "observations": [
                {"station_id": row.station_id, "gust10_mps": row.gust10_mps, "gust60_mps": row.gust60_mps,
                 "source_url": row.url, "source_sha256": row.digest}
                for row in capture.observations
            ],
            "qualified_cluster": [row.station_id for row in cluster],
            "straight_line_span_km_floor": span,
        },
    )
