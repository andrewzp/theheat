"""Top-level alerts orchestration."""

from __future__ import annotations

from contextlib import nullcontext

# ruff: noqa: F403,F405
from src.data.nwps_major_forecasts import ENABLE_FLAG as NWPS_FORECAST_FLAG
from src.orchestrator.common import *
from src.orchestrator.finalize import _fire_surviving_draft_callbacks, _prune_weakest_cycle_drafts
from src.orchestrator.scheduler import SourceRunner, concurrent_sources_enabled, run_stage1_then_synthesis
from src.orchestrator.staging import attach_late_evidence
from src.orchestrator.triage_queue import _verified_sentinel_story_ranking
from src.orchestrator.sources.co2 import run_co2
from src.orchestrator.sources.awc_observed import run_awc_observed
from src.orchestrator.sources.co_ops import run_water_levels
from src.orchestrator.sources.climate_indices import run_climate_indices
from src.orchestrator.sources.copernicus_ems import run_copernicus_ems
from src.orchestrator.sources.coral_dhw import run_coral_dhw
from src.orchestrator.sources.drought import run_drought
from src.orchestrator.sources.enso import run_enso
from src.orchestrator.sources.firms import run_firms
from src.orchestrator.sources.gdacs import run_gdacs
from src.orchestrator.sources.gwis_wildfire import run_gwis_wildfire
from src.orchestrator.sources.gpm_imerg import run_gpm_imerg
from src.orchestrator.sources.ice_mass import run_ice_mass
from src.orchestrator.sources.marine import run_ocean
from src.orchestrator.sources.methane import run_methane
from src.orchestrator.sources.nifc import run_fire_footprint
from src.orchestrator.sources.nws_alerts import run_nws_alerts
from src.orchestrator.sources.nsidc_snow import run_nsidc_snow
from src.orchestrator.sources.ocean_sst import run_ocean_sst
from src.orchestrator.sources.ocean_sst_anomaly import run_ocean_sst_anomaly
from src.orchestrator.sources.air_quality import run_air_quality
from src.orchestrator.sources.ozone_hole import run_ozone_hole
from src.orchestrator.sources.open_meteo import run_extreme_signals
from src.orchestrator.sources.newsworthiness import run_newsworthiness
from src.orchestrator.sources.reanalysis_anomaly import run_reanalysis_anomaly
from src.orchestrator.sources.regional_observed import run_regional_observed
from src.editorial.spc_tornado_story import scheduled_drafting_allowed as spc_tornado_scheduled
from src.orchestrator.sources.spc_observed_tornado import run_spc_observed_tornado
from src.editorial.arpae_reno_story import enabled as arpae_reno_enabled
from src.orchestrator.sources.arpae_reno_flood import run_arpae_reno_flood
from src.orchestrator.sources.asuncion_gauge import run_asuncion_river
from src.orchestrator.sources.river_gauges import run_ina_river, run_nwps_major_forecasts, run_river_gauges
from src.orchestrator.sources.sea_ice import run_sea_ice
from src.orchestrator.sources.synthesis import run_synthesis
from src.orchestrator.sources.usgs_quakes import run_usgs_quakes
from src.editorial.asuncion_river_story import enabled as asuncion_river_enabled
from src.editorial.gwis_wildfire_story import enabled as gwis_wildfire_enabled
from src.editorial.ina_river_story import enabled as ina_river_enabled
from src.editorial.eccc_area_story import enabled as eccc_area_enabled
from src.editorial.eccc_pressure_story import enabled as eccc_pressure_enabled
from src.orchestrator.sources.eccc_daily_records import run_eccc_daily_records
from src.orchestrator.sources.eccc_pressure_records import run_eccc_pressure_records
from src.editorial.cge_flood_story import enabled as cge_flood_enabled
from src.orchestrator.sources.cge_flood_bulletin import run_cge_flood_bulletin
from src.editorial.mato_grosso_flood_story import enabled as mato_grosso_flood_enabled
from src.orchestrator.sources.mato_grosso_flood import run_mato_grosso_flood
from src.orchestrator.sources.sanews_storms import enabled as sanews_storms_enabled, run_sanews_storm_discovery
from src.editorial.jma_snow_story import enabled as jma_snow_enabled
from src.orchestrator.sources.jma_snow_records import run_jma_snow_records
from src.editorial.nws_snow_story import enabled as nws_snow_enabled
from src.orchestrator.sources.nws_snow_records import run_nws_snow_records
from src.editorial.nws_rain_story import enabled as nws_rain_enabled
from src.orchestrator.sources.nws_precipitation_statement import run_nws_precipitation_statement

from src.orchestrator.sources.wis2_french_synop import enabled as wis2_french_enabled, run_wis2_french_synop


def run_alerts(bot_state: BotState, current_run: dict | None = None, *, ghcn_supply=None,
               warning_source=None, warning_score=None) -> BotState:
    """Check all alert data sources and save drafts."""
    if ghcn_supply is not None:
        from src.storage.scientific_supply import ScientificSupplySession, require
        require(type(ghcn_supply) is ScientificSupplySession, "explicit_supply_session_required")
        ghcn_supply.validate(mode="capture")
    _activate_suppression_ctx(
        bot_state,
        source="alerts",
        run_id=(current_run or {}).get("id"),
    )
    # Guard: drop any stale triage queue from a crashed prior cron. This MUST
    # run before any source runners so the queue starts fresh each cycle.
    # (Two-guard pattern: this clears on entry; sqlite_store skips on persist.)
    # Cast to plain dict: _triage_queue is a transient key not declared in BotState.
    cast(dict, bot_state).pop("_triage_queue", None)
    grid_rejections = None
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" or _verified_sentinel_story_ranking(current_run):
        from src.orchestrator.triage import recent_grid_rejections

        grid_rejections = recent_grid_rejections(bot_state, now=_utc_now())

    # Phase A funnel telemetry (default OFF). Attach the sink BEFORE any source
    # runner so score-gate kills during the run are counted live. finalize_funnel
    # pops it after the cycle-cap prune. Transient — never persisted.
    from src.orchestrator import funnel as _funnel

    cast(dict, bot_state).pop("_funnel_sink", None)
    funnel_sink = _funnel.new_funnel() if _funnel.funnel_telemetry_enabled() else None
    _funnel.attach_sink(bot_state, funnel_sink)

    drafts_before = len(bot_state.get("drafts", []))
    us_city_state_map: dict[str, str] = {}
    cities_start = time.perf_counter()
    try:
        cities = open_meteo.load_cities()
        us_city_state_map = cities_to_state_map(cities)
        _record_source_run(
            current_run, bot_state, "load_cities", cities_start,
            status="success", observed=len(cities), promoted=len(cities)
        )
    except Exception as e:
        print(f"[alerts] Failed to load cities: {e}")
        state.log_error(bot_state, "load_cities", str(e))
        cities = []
        _record_source_run(
            current_run, bot_state, "load_cities", cities_start,
            status="failed", error=str(e)
        )

    # (city, country) → elevation lookup for downstream prompt enrichment
    # (notably the simultaneous_records roll-call format, which surfaces
    # stations spanning low and high altitudes). Keyed by the pair because
    # cities.csv has duplicate city names across countries (Hyderabad in
    # India and Pakistan, Barcelona in Spain and Venezuela, etc.) — keying
    # by city alone silently inherits the wrong country's elevation. Rows
    # where elevation_m is empty are silently skipped.
    city_elevations: dict[tuple[str, str], int] = {}
    for c in cities:
        raw = (c.get("elevation_m") or "").strip()
        if not raw:
            continue
        try:
            city_elevations[(c["city"], c["country"])] = int(float(raw))
        except (ValueError, TypeError):
            continue

    stage1_owner = None
    if concurrent_sources_enabled():
        # Each closure receives the state/run it acts on (a private staged view
        # under the scheduler); none captures the live bot_state/current_run.
        stage1_owner = run_stage1_then_synthesis(
            bot_state,
            current_run,
            serial_runners=[
                SourceRunner(
                    "open_meteo_extreme_signals",
                    lambda bs, run: run_extreme_signals(
                        bs,
                        run,
                        cities,
                        us_city_state_map,
                        city_elevations,
                        **({"ghcn_supply": ghcn_supply} if ghcn_supply is not None else {}),
                    ),
                ),
                SourceRunner("firms", lambda bs, run: run_firms(bs, run)),
                SourceRunner("drought", lambda bs, run: run_drought(bs, run)),
            ],
            concurrent_runners=[
                SourceRunner("awc_observed", lambda bs, run: run_awc_observed(bs, run)),
                SourceRunner("fire_footprint", lambda bs, run: run_fire_footprint(bs, run)),
                SourceRunner("co2", lambda bs, run: run_co2(bs, run)),
                SourceRunner("ch4_milestone", lambda bs, run: run_methane(bs, run)),
                SourceRunner("nws_alerts", lambda bs, run: run_nws_alerts(bs, run)),
                SourceRunner("gdacs", lambda bs, run: run_gdacs(bs, run)),
                *([SourceRunner("gwis_wildfire_area", lambda bs, run: run_gwis_wildfire(bs, run))]
                  if gwis_wildfire_enabled() else []),
                SourceRunner("usgs_quakes", lambda bs, run: run_usgs_quakes(bs, run)),
                SourceRunner("copernicus_ems", lambda bs, run: run_copernicus_ems(bs, run)),
                SourceRunner(
                    "nhc",
                    lambda bs, run: _process_cyclone_source(
                        bs,
                        run,
                        source_key="nhc",
                        source_label="NHC",
                        fetch_fn=nhc.fetch_active_cyclones,
                        detect_module=nhc,
                    ),
                ),
                SourceRunner(
                    "jtwc",
                    lambda bs, run: _process_cyclone_source(
                        bs,
                        run,
                        source_key="jtwc",
                        source_label="JTWC",
                        fetch_fn=jtwc.fetch_active_cyclones,
                        detect_module=jtwc,
                    ),
                ),
                SourceRunner(
                    "sea_ice",
                    lambda bs, run: run_sea_ice(bs, run),
                    health_sources=("sea_ice_arctic", "sea_ice_antarctic"),
                ),
                SourceRunner("enso", lambda bs, run: run_enso(bs, run)),
                SourceRunner(
                    "climate_indices",
                    lambda bs, run: run_climate_indices(bs, run),
                    health_sources=("nao", "ao", "pdo", "nao_ao_alignment"),
                ),
                SourceRunner("ocean", lambda bs, run: run_ocean(bs, run)),
                SourceRunner("ocean_sst", lambda bs, run: run_ocean_sst(bs, run)),
                SourceRunner("ocean_sst_anomaly", lambda bs, run: run_ocean_sst_anomaly(bs, run)),
                SourceRunner("air_quality", lambda bs, run: run_air_quality(bs, run, cities)),
                SourceRunner("coral_dhw", lambda bs, run: run_coral_dhw(bs, run)),
                SourceRunner("water_levels", lambda bs, run: run_water_levels(bs, run)),
                SourceRunner("river_gauges", lambda bs, run: run_river_gauges(bs, run)),
                *([SourceRunner("ina_river", lambda bs, run: run_ina_river(bs, run))]
                  if ina_river_enabled() else []),
                *([SourceRunner("spc_observed_tornado", lambda bs, run: run_spc_observed_tornado(bs, run))]
                  if spc_tornado_scheduled(bot_state) else []),
                *([SourceRunner("arpae_reno_flood", lambda bs, run: run_arpae_reno_flood(bs, run))]
                  if arpae_reno_enabled() else []),
                *([SourceRunner("asuncion_river", lambda bs, run: run_asuncion_river(bs, run))]
                  if asuncion_river_enabled() else []),
                *([SourceRunner("eccc_daily_records", lambda bs, run: run_eccc_daily_records(bs, run))]
                  if eccc_area_enabled() else []),
                *([SourceRunner("eccc_pressure_records", lambda bs, run: run_eccc_pressure_records(bs, run))]
                  if eccc_pressure_enabled() else []),
                *([SourceRunner("cge_flood_bulletin", lambda bs, run: run_cge_flood_bulletin(bs, run))]
                  if cge_flood_enabled() else []),
                *([SourceRunner("mato_grosso_flood", lambda bs, run: run_mato_grosso_flood(bs, run))] if mato_grosso_flood_enabled() else []),
                *([SourceRunner("sanews_storm_discovery", lambda bs, run: run_sanews_storm_discovery(bs, run))]
                  if sanews_storms_enabled() else []),
                *([SourceRunner("nws_precipitation_statement", lambda bs, run: run_nws_precipitation_statement(bs, run))]
                  if nws_rain_enabled() else []),
                *([SourceRunner("jma_snow_records", lambda bs, run: run_jma_snow_records(bs, run))]
                  if jma_snow_enabled() else []),
                *([SourceRunner("nws_seattle_daily_snow", lambda bs, run: run_nws_snow_records(bs, run))]
                  if nws_snow_enabled() else []),
                *([SourceRunner("wis2_french_synop", lambda bs, run: run_wis2_french_synop(bs, run))]
                  if wis2_french_enabled() else []),
                *([SourceRunner("nwps_major_forecasts", lambda bs, run: run_nwps_major_forecasts(bs, run))]
                  if os.environ.get(NWPS_FORECAST_FLAG) == "1" else []),
                SourceRunner(
                    "ice_mass",
                    lambda bs, run: run_ice_mass(bs, run),
                    health_sources=("ice_mass_greenland", "ice_mass_antarctica"),
                ),
                SourceRunner("gpm_imerg", lambda bs, run: run_gpm_imerg(bs, run, cities)),
                # W05: owner-supplied observed packets; returns at once unless its flag is exactly "1".
                SourceRunner("regional_observed", lambda bs, run: run_regional_observed(bs, run)),
                SourceRunner("nsidc_snow", lambda bs, run: run_nsidc_snow(bs, run)),
                SourceRunner("ozone_hole", lambda bs, run: run_ozone_hole(bs, run)),
                SourceRunner("reanalysis_anomaly", lambda bs, run: run_reanalysis_anomaly(bs, run)),
                SourceRunner("newsworthiness", lambda bs, run: run_newsworthiness(bs, run)),
            ],
            synthesis_runner=SourceRunner(
                "synthesis_fire_drought_heat",
                lambda bs, run: run_synthesis(bs, run),
            ),
        )
    else:
        run_awc_observed(bot_state, current_run)
        run_extreme_signals(
            bot_state,
            current_run,
            cities,
            us_city_state_map,
            city_elevations,
            **({"ghcn_supply": ghcn_supply} if ghcn_supply is not None else {}),
        )
        run_firms(bot_state, current_run)
        run_fire_footprint(bot_state, current_run)
        run_co2(bot_state, current_run)
        run_methane(bot_state, current_run)
        run_nws_alerts(bot_state, current_run)
        run_gdacs(bot_state, current_run)
        if gwis_wildfire_enabled():
            run_gwis_wildfire(bot_state, current_run)
        run_usgs_quakes(bot_state, current_run)
        run_copernicus_ems(bot_state, current_run)
        _process_cyclone_source(
            bot_state,
            current_run,
            source_key="nhc",
            source_label="NHC",
            fetch_fn=nhc.fetch_active_cyclones,
            detect_module=nhc,
        )
        _process_cyclone_source(
            bot_state,
            current_run,
            source_key="jtwc",
            source_label="JTWC",
            fetch_fn=jtwc.fetch_active_cyclones,
            detect_module=jtwc,
        )
        run_sea_ice(bot_state, current_run)
        run_drought(bot_state, current_run)
        run_enso(bot_state, current_run)
        run_climate_indices(bot_state, current_run)
        run_ocean(bot_state, current_run)
        run_ocean_sst(bot_state, current_run)
        run_ocean_sst_anomaly(bot_state, current_run)
        run_air_quality(bot_state, current_run, cities)
        run_coral_dhw(bot_state, current_run)
        run_water_levels(bot_state, current_run)
        run_river_gauges(bot_state, current_run)
        if ina_river_enabled():
            run_ina_river(bot_state, current_run)
        if spc_tornado_scheduled(bot_state):
            run_spc_observed_tornado(bot_state, current_run)
        if arpae_reno_enabled():
            run_arpae_reno_flood(bot_state, current_run)
        if asuncion_river_enabled():
            run_asuncion_river(bot_state, current_run)
        if eccc_area_enabled():
            run_eccc_daily_records(bot_state, current_run)
        if eccc_pressure_enabled():
            run_eccc_pressure_records(bot_state, current_run)
        if cge_flood_enabled():
            run_cge_flood_bulletin(bot_state, current_run)
        if mato_grosso_flood_enabled():
            run_mato_grosso_flood(bot_state, current_run)
        if sanews_storms_enabled():
            run_sanews_storm_discovery(bot_state, current_run)
        if nws_rain_enabled():
            run_nws_precipitation_statement(bot_state, current_run)
        if jma_snow_enabled():
            run_jma_snow_records(bot_state, current_run)
        if wis2_french_enabled():
            run_wis2_french_synop(bot_state, current_run)
        if nws_snow_enabled():
            run_nws_snow_records(bot_state, current_run)
        run_nwps_major_forecasts(bot_state, current_run)
        run_ice_mass(bot_state, current_run)
        run_gpm_imerg(bot_state, current_run, cities)
        run_regional_observed(bot_state, current_run)
        run_nsidc_snow(bot_state, current_run)
        run_ozone_hole(bot_state, current_run)
        run_reanalysis_anomaly(bot_state, current_run)
        run_newsworthiness(bot_state, current_run)
        run_synthesis(bot_state, current_run)

    # Drain the triage queue: rank + cap survivors, then call writer for each.
    # Source runners enqueue StoryBundle candidates; this is the only writer
    # gateway for ordinary alert sources.
    # Defer on_draft_success callbacks past the cycle-cap prune (Codex #5): a draft
    # that gets pruned must NOT consume dedup/cap state (annual counts, tiers).
    # Phase A funnel telemetry (default OFF). The drain accumulates writer/
    # fact_check/critic passes + captures the shadow slate into the sink created
    # above; finalize freezes the complete funnel onto current_run AFTER the
    # cycle-cap prune, so cycle_cap reclassification is included.
    pending_callbacks: list = []
    from src.orchestrator.sources.nhc_advisory import configured as nhc_advisory_configured, run_nhc_advisory_source
    if nhc_advisory_configured():
        # Explicit opt-in only; its owner/budget is installed by the CLI command.
        SourceRunner("nhc_advisory", lambda bs, run: run_nhc_advisory_source(bs, run)).run(bot_state, current_run)
    if warning_source is not None:
        from src.orchestrator.sources.official_warning import run_official_warning_source
        warning_runner = SourceRunner("official_warning", lambda bs, run: run_official_warning_source(
            bs, run, source=warning_source, score=warning_score))
        # Main thread, no deadline: it acts on the live objects it is handed.
        warning_runner.run(bot_state, current_run)
    from src.editorial.warning_runtime import WarningSource, warning_source_scope
    warning_context = warning_source_scope(warning_source) if type(warning_source) is WarningSource else nullcontext()
    # One attempt budget for this whole alerts operation (every drain, refill
    # included); a later independent operation starts with its own.
    from src.orchestrator.candidate_budget import CandidateBudget
    from src.two_bot.call_inventory import operation_cost_row, operation_scope, record_operation_cost
    alerts_budget = CandidateBudget.for_operation("alerts")
    with warning_context, operation_scope("alerts") as cost_join:
        try:
            drafted = _drain_and_write_triage_queue(
                bot_state, current_run, defer_callbacks=pending_callbacks, funnel_sink=funnel_sink,
                candidate_budget=alerts_budget, grid_rejections=grid_rejections,
            )
        finally:
            # Persisted with the run, so an interrupted request survives a reload.
            record_operation_cost(current_run, operation_cost_row(
                "alerts", join=cost_join, candidate_budget=alerts_budget))

    pruned_event_ids: set = set()
    drafted = _prune_weakest_cycle_drafts(
        bot_state, drafts_before, current_run, drafted,
        pruned_ids_out=pruned_event_ids,
    )
    _fire_surviving_draft_callbacks(pending_callbacks, pruned_event_ids)

    if funnel_sink is not None and current_run is not None:
        _funnel.finalize_funnel(
            funnel_sink, current_run, bot_state, pruned_event_ids=pruned_event_ids,
        )

    # Expired Stage 1 workers that finished by now leave late diagnostics only.
    attach_late_evidence(current_run, stage1_owner)
    # Feedback uses its existing opt-in/resource allowance and shared UTC-day
    # gate, including this unfinished run when both mode also visits Hot 10.
    from src.orchestrator.hot10 import _run_twitter_metrics
    _run_twitter_metrics(bot_state, current_run)
    print(f"[alerts] Done. Saved {drafted} drafts.")
    return bot_state
