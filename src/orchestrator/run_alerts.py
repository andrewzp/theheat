"""Top-level alerts orchestration."""

from __future__ import annotations

from contextlib import nullcontext

# ruff: noqa: F403,F405
from src.data.cwa_capture import FLAG as CWA_TAIPEI_FLAG
from src.data.jma_completed_highs import FLAG as JMA_HIGHS_FLAG
from src.data.nwps_major_forecasts import ENABLE_FLAG as NWPS_FORECAST_FLAG
from src.orchestrator.common import *
from src.orchestrator.finalize import _fire_surviving_draft_callbacks, _prune_weakest_cycle_drafts
from src.orchestrator.scheduler import SourceRunner, concurrent_sources_enabled, run_stage1_then_synthesis
from src.orchestrator.staging import attach_late_evidence
from src.orchestrator.sources.co2 import run_co2
from src.orchestrator.sources.awc_observed import run_awc_observed
from src.orchestrator.sources.co_ops import run_water_levels
from src.orchestrator.sources.climate_indices import run_climate_indices
from src.orchestrator.sources.copernicus_ems import run_copernicus_ems
from src.orchestrator.sources.coral_dhw import run_coral_dhw
from src.orchestrator.sources.cwa_taipei_review import run_cwa_taipei_review
from src.orchestrator.sources.drought import run_drought
from src.orchestrator.sources.enso import run_enso
from src.orchestrator.sources.firms import run_firms
from src.orchestrator.sources.gdacs import run_gdacs
from src.orchestrator.sources.gpm_imerg import run_gpm_imerg
from src.orchestrator.sources.hko_daily_comparison import run_hko_daily_comparison
from src.orchestrator.sources.ice_mass import run_ice_mass
from src.orchestrator.sources.jma_completed_highs import run_jma_completed_highs
from src.orchestrator.sources.marine import run_ocean
from src.orchestrator.sources.methane import run_methane
from src.orchestrator.sources.nifc import run_fire_footprint
from src.orchestrator.sources.nws_alerts import run_nws_alerts
from src.orchestrator.sources.nws_completed_rainfall import run_nws_completed_rainfall
from src.orchestrator.sources.nsidc_snow import run_nsidc_snow
from src.orchestrator.sources.ocean_sst import run_ocean_sst
from src.orchestrator.sources.ocean_sst_anomaly import run_ocean_sst_anomaly
from src.orchestrator.sources.air_quality import run_air_quality
from src.orchestrator.sources.ozone_hole import run_ozone_hole
from src.orchestrator.sources.open_meteo import run_extreme_signals
from src.orchestrator.sources.newsworthiness import run_newsworthiness
from src.orchestrator.sources.reanalysis_anomaly import run_reanalysis_anomaly
from src.orchestrator.sources.regional_observed import run_regional_observed
from src.orchestrator.sources.river_gauges import run_nwps_major_forecasts, run_river_gauges
from src.orchestrator.sources.sea_ice import run_sea_ice
from src.orchestrator.sources.synthesis import run_synthesis
from src.orchestrator.sources.usgs_quakes import run_usgs_quakes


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
                *([SourceRunner("nwps_major_forecasts", lambda bs, run: run_nwps_major_forecasts(bs, run))]
                  if os.environ.get(NWPS_FORECAST_FLAG) == "1" else []),
                SourceRunner(
                    "ice_mass",
                    lambda bs, run: run_ice_mass(bs, run),
                    health_sources=("ice_mass_greenland", "ice_mass_antarctica"),
                ),
                SourceRunner("gpm_imerg", lambda bs, run: run_gpm_imerg(bs, run, cities)),
                SourceRunner("hko_daily_comparison", lambda bs, run: run_hko_daily_comparison(bs, run)),
                *([SourceRunner("jma_completed_highs", lambda bs, run: run_jma_completed_highs(bs, run))]
                  if os.environ.get(JMA_HIGHS_FLAG) == "1" else []),
                *([SourceRunner("cwa_taipei_review", lambda bs, run: run_cwa_taipei_review(bs, run))]
                  if os.environ.get(CWA_TAIPEI_FLAG) == "1" else []),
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
        run_nwps_major_forecasts(bot_state, current_run)
        run_ice_mass(bot_state, current_run)
        run_gpm_imerg(bot_state, current_run, cities)
        run_hko_daily_comparison(bot_state, current_run)
        run_jma_completed_highs(bot_state, current_run)
        if os.environ.get(CWA_TAIPEI_FLAG) == "1":
            run_cwa_taipei_review(bot_state, current_run)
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
    SourceRunner("nws_lox_cli_cma", lambda bs, run: run_nws_completed_rainfall(bs, run)).run(bot_state, current_run)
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
    queued_count = len(cast(dict, bot_state).get("_triage_queue", []))
    alerts_budget = CandidateBudget.for_operation("alerts")
    with warning_context, operation_scope("alerts") as cost_join:
        try:
            drafted = _drain_and_write_triage_queue(
                bot_state, current_run, defer_callbacks=pending_callbacks, funnel_sink=funnel_sink,
                candidate_budget=alerts_budget,
            )
        finally:
            # Persisted with the run, so an interrupted request survives a reload.
            selection_cost = operation_cost_row("alerts", join=cost_join, candidate_budget=alerts_budget)
            record_operation_cost(current_run, selection_cost)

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

    # Public workflow logs need only operation-local counts to distinguish
    # empty selection, pre-writer refusal and checked drafts that did not survive.
    # Counts cover the recorded operation window; cached checks need no dispatch.
    # A truncated join cannot prove stage totals.
    requests = selection_cost["requests"]
    stages = requests["by_stage"]
    writer_dispatches: int | str = "unknown"
    check_dispatches: int | str = "unknown"
    if not requests["truncated"]:
        writer_dispatches = stages.get("writer", {}).get("requests", 0)
        check_dispatches = sum(stages.get(name, {}).get("requests", 0) for name in ("safety", "fact_check", "critic"))
    print(f"[alerts] Draft flow: queued={queued_count} slots_used={alerts_budget.attempts} "
          f"pre_writer_returns={alerts_budget.refused_before_writer} writer_dispatches={writer_dispatches} "
          f"check_dispatches={check_dispatches} drafts={drafted}")
    print(f"[alerts] Done. Saved {drafted} drafts.")
    return bot_state
