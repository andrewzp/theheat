"""Source runner for river gauges."""

from __future__ import annotations

# ruff: noqa: F403,F405
from src.data import nwps_major_forecasts as nwps
from src.data._witness import degraded_via
from src.editorial.scoring.disasters import score_major_river_forecast, score_observed_river_exceedance
from src.orchestrator.common import *


def _run_v1_review(snapshot, bot_state: BotState, current_run: dict | None, started: float, details: dict) -> None:
    from collections import Counter
    from requests import RequestException
    from src.data import nwps_observed_stage as observed
    from src.data.source_status import SourceFetchError

    holds: Counter[str] = Counter()
    compared = []
    lid_counts: Counter[str] = Counter()
    quiet_lids = []
    for reading in snapshot.readings:
        try:
            bundle = observed.collect_bundle(reading, snapshot, _utc_now)
        except observed.BelowModerateStage as quiet:
            quiet_lids.append(quiet.lid)
            lid_counts[quiet.lid] += 1
            continue
        except ValueError as exc:
            # Fixed qualification codes are emitted by the parser. Keep
            # provider values and exception bodies out of the run report.
            code = str(exc)
            holds[code if code.startswith("nwps_") else "nwps_invalid_response"] += 1
            continue
        except (RequestException, SourceFetchError):
            holds["nwps_observed_reference_unavailable"] += 1
            continue
        lid = bundle.raw_signal_dump[observed.EVIDENCE_KEY]["noaa"]["lid"]
        compared.append((lid, bundle))
        lid_counts[lid] += 1
    if conflicts := sum(count for count in lid_counts.values() if count > 1):
        holds["nwps_gauge_identity_conflict"] = conflicts
    matched = promoted = 0
    for lid, bundle in compared:
        if lid_counts[lid] != 1:
            continue
        matched += 1
        if state.is_duplicate(bot_state, bundle.event_id):
            continue
        if observed.astor_operation_hold(bundle, bot_state):
            continue
        category = bundle.raw_signal_dump[observed.EVIDENCE_KEY]["noaa"]["category"]
        score = score_river_flood(bundle.headline_metric["value"], observed_category=category)
        if not _should_draft(score, bundle.event_id):
            continue
        review = _review_context(
            source="NOAA/NWS National Water Prediction Service", source_key="river_gauges",
            headline=f"Observed flood stage at {bundle.where}", current_run=current_run,
            facts=[_fact(row["label"], row["value"]) for row in bundle.current_facts],
        )
        if _enqueue_story_candidate(
                bot_state, bundle=bundle, score=score, source="river_gauges", legacy_type=observed.KIND,
                event_id=bundle.event_id, review_context=review):
            promoted += 1
    _record_source_run(
        current_run, bot_state, "river_gauges", started,
        status="degraded" if holds or snapshot.holds else "success",
        observed=len(snapshot.readings), promoted=promoted,
        note=f"Observed gauge review: {matched} qualified flood-stage comparisons.",
        details={**details, "qualified_stage_comparisons": matched,
                 "below_moderate_stage": sum(lid_counts[lid] == 1 for lid in quiet_lids),
                 "comparison_holds": dict(holds)},
    )


def run_river_gauges(bot_state: BotState, current_run: dict | None) -> None:
    # 11. River flood stages (every run)
    print("[alerts] Checking river flood stages...")
    river_start = time.perf_counter()
    try:
        from src.data import nwps_observed_stage

        astor = nwps_observed_stage.automatic_enabled()
        if astor and not nwps_observed_stage.astor_publication_enabled(bot_state):
            _record_source_run(current_run, bot_state, "river_gauges", river_start,
                               status="skipped", note="Astor automatic publication is unavailable.")
            return
        if astor or os.environ.get("THEHEAT_USGS_WATER_DATA_V1") == "1":
            from collections import Counter
            from src.data import usgs_water_data

            compare_stage = astor or nwps_observed_stage.enabled()
            roster: tuple[tuple[str, str, str], ...]
            if astor:
                roster = (nwps_observed_stage.ASTOR_STATION,)
            elif compare_stage:
                roster = nwps_observed_stage.observed_stage_stations()
            else:
                roster = tuple(river_gauges.MAJOR_STATIONS)
            stations = [site_id for site_id, _river, _place in roster]
            snapshot = usgs_water_data.fetch_latest_gage_heights(stations, clock=_utc_now)
            details = {"product": usgs_water_data.PRODUCT, "stations_requested": len(stations),
                       "qualified_gauge_readings": len(snapshot.readings),
                       "provisional_gauge_readings": sum(row.approval_status == "Provisional" for row in snapshot.readings),
                       "station_holds": dict(sorted(Counter(snapshot.holds.values()).items()))}
            if compare_stage:
                _run_v1_review(snapshot, bot_state, current_run, river_start, details)
                return
            comparison_hold = ("nwps_stage_reference_unverified" if snapshot.readings
                               else "qualified_gauge_observation_unavailable")
            _record_source_run(current_run, bot_state, "river_gauges", river_start,
                status="degraded", observed=len(snapshot.readings),
                note=("USGS v1 readings checked; the NOAA flood-stage comparison is held."
                      if snapshot.readings else "USGS v1 returned no qualified gauge observations."),
                details={**details, "comparison_hold": comparison_hold})
            return
        river_readings = _fetch_strict(river_gauges.fetch_river_levels)
        floods = river_gauges.detect_floods(river_readings)
        source_promoted = 0
        for flood in floods:
            if state.is_duplicate(bot_state, flood.event_id):
                continue
            is_model_fallback = flood.source_leg == "open_meteo_flood"
            score = (
                score_river_flood(discharge_ratio=flood.discharge_ratio)
                if is_model_fallback
                else score_river_flood(flood.above_by_ft)
            )
            if not _should_draft(score, flood.event_id):
                continue
            if is_model_fallback:
                review_source = "Open-Meteo Flood / GloFAS"
                review_facts = [
                    _fact("River", flood.river),
                    _fact("Location", flood.location),
                    _fact("Modeled discharge", f"{flood.discharge_m3s:.0f} m3/s" if flood.discharge_m3s is not None else None),
                    _fact("Model threshold", f"{flood.discharge_threshold_m3s:.0f} m3/s" if flood.discharge_threshold_m3s is not None else None),
                    _fact("Evidence", "model fallback; not a gauge reading"),
                ]
            else:
                review_source = "USGS Water"
                review_facts = [
                    _fact("River", flood.river),
                    _fact("Location", flood.location),
                    _fact("Gauge height", f"{flood.gauge_height_ft:.1f}ft" if flood.gauge_height_ft is not None else None),
                    _fact("Above flood stage", f"{flood.above_by_ft:.1f}ft" if flood.above_by_ft is not None else None),
                ]
            review_context = _review_context(
                source=review_source,
                source_key="river_gauges",
                headline=(
                    f"{flood.river} modeled high-discharge signal"
                    if is_model_fallback
                    else f"{flood.river} flood-stage exceedance"
                ),
                current_run=current_run,
                facts=review_facts,
            )
            from src.two_bot.intern import build_river_flood_bundle
            rf_bundle = build_river_flood_bundle(flood)
            admitted = _enqueue_story_candidate(
                bot_state,
                bundle=rf_bundle,
                score=score,
                source="river_gauges",
                legacy_type="river_flood",
                event_id=flood.event_id,
                review_context=review_context,
            )
            source_promoted += int(admitted)
        served = degraded_via(river_readings)
        _record_source_run(
            current_run, bot_state, "river_gauges", river_start,
            status="degraded" if served else "success",
            observed=len(river_readings), promoted=source_promoted, drafted=0,
            note=served,
        )
    except Exception as e:
        print(f"[alerts] River gauges error: {e}")
        state.log_error(bot_state, "river_gauges", str(e))
        _record_source_run(
            current_run, bot_state, "river_gauges", river_start,
            status="failed", error=str(e)
        )
    return


def run_ina_river(bot_state: BotState, current_run: dict | None) -> None:
    from src.data import ina_river
    from src.editorial import ina_river_story as story

    if not story.enabled():
        return
    started = time.perf_counter()
    observed = promoted = 0
    note = None
    try:
        reading = ina_river.fetch_series(_utc_now)
        observed = len(reading.points)
        bundle = story.build_bundle(reading)
        score = score_observed_river_exceedance(float(reading.exceedance_m), float(reading.weekly_change_m))
        note = story.episode_history_hold(bundle, bot_state.get("drafts", []))
        if note is None and not state.is_duplicate(bot_state, bundle.event_id) and _should_draft(score, bundle.event_id):
            context = _review_context(
                source="INA / Prefectura Naval Argentina", source_key=story.SOURCE,
                headline=f"Observed Paraguay River rise at {bundle.where}", current_run=current_run,
                facts=[_fact("Evacuation threshold", f"{reading.evacuation_level_m:g} m"),
                       _fact("Observed reading", f"{reading.current.gauge_height_m:g} m"),
                       _fact("Rise in seven days", f"{reading.weekly_change_m:g} m"),
                       _fact("Gauge observation", reading.current.observed_at.isoformat())],
            )
            promoted = int(_enqueue_story_candidate(
                bot_state, bundle=bundle, score=score, source=story.SOURCE, legacy_type=story.KIND,
                event_id=bundle.event_id, review_context=context,
            ))
    except ina_river.INASourceHeld as exc:
        note = str(exc)
    _record_source_run(current_run, bot_state, story.SOURCE, started, observed=observed,
                       promoted=promoted, drafted=0,
                       status="degraded" if note and note not in {"ina_below_editorial_gate", "ina_prior_episode_not_reset"}
                       else "success", note=note)


def run_nwps_major_forecasts(bot_state: BotState, current_run: dict | None) -> None:
    if os.environ.get(nwps.ENABLE_FLAG) != "1":
        return
    from src.two_bot.intern.nwps_forecast import build_nwps_forecast_bundle
    from src.media import gist_assets, nwps_capture
    from collections import Counter

    source = "nwps_major_forecasts"
    started = time.perf_counter()
    try:
        retention = nwps_capture.enabled()
        captures: dict = {}
        if retention:
            shortlist, forecasts = nwps.fetch_major_forecasts(_utc_now(), captures=captures)
        else:
            shortlist, forecasts = nwps.fetch_major_forecasts(_utc_now())
        store = None
        if retention:
            try:
                store = gist_assets.configured_writer()
            except Exception:
                # Unavailable graphic retention cannot discard a qualified text story.
                pass
        retention_outcomes: Counter[str] = Counter()
        promoted = 0
        for forecast in forecasts:
            bundle = build_nwps_forecast_bundle(forecast)
            if state.is_duplicate(bot_state, bundle.event_id):
                continue
            score = score_major_river_forecast()
            if not _should_draft(score, bundle.event_id):
                continue
            review = _review_context(
                source="NOAA/NWS National Water Prediction Service", source_key=source,
                headline=f"Major flood stage forecast at {bundle.where}", current_run=current_run,
                facts=[_fact("Gauge", forecast.lid), _fact("Forecast issue (UTC)", forecast.issued_at.isoformat()),
                       _fact("First major point (UTC)", forecast.first_major_at.isoformat()),
                       _fact("Forecast stage", f"{forecast.forecast_ft:g} ft")],
            )
            if retention:
                reference, outcome = nwps_capture.retain(bundle.to_dict(), captures.get(forecast.lid), store)
                retention_outcomes[outcome] += 1
                if reference is not None:
                    review[nwps_capture.CONTEXT_KEY] = reference
            if _enqueue_story_candidate(bot_state, bundle=bundle, score=score, source=source,
                                        legacy_type="river_flood", event_id=bundle.event_id, review_context=review):
                promoted += 1
        bounded = min(shortlist, nwps.MAX_DETAIL_GAUGES)
        _record_source_run(current_run, bot_state, source, started,
                           status="degraded" if len(forecasts) < bounded else "success",
                           observed=shortlist, promoted=promoted,
                           note=f"Major forecast shortlist {shortlist}; verified {len(forecasts)} of {bounded}",
                           details={"media_retention": {"enabled": True,
                               **{code: retention_outcomes[code] for code in nwps_capture.OUTCOMES}}}
                           if retention else None)
    except (ValueError, OSError) as exc:
        _record_source_run(current_run, bot_state, source, started, status="failed",
                           error=f"NWPS forecast intake failed ({type(exc).__name__})")
