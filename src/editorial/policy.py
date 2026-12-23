"""Current editorial policy identity, independent of content and send receipts.

The bot reads its actual loaded model settings and current policy source files.
A historical runtime inventory is never an authorization source in Python.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from src.editorial.revisions import fingerprint

ROOT = Path(__file__).resolve().parents[2]
POLICY_FILES = (
    "scripts/runtime_report.py", "scripts/gen_runtime_report_workflow.py",
    ".github/workflows/bot.yml", ".github/workflows/runtime-report.yml", "src/runtime_inventory.py",
    "dashboard/lib/runtime-report.js", "dashboard/lib/runtime-inventory.js", "dashboard/lib/state-store.js", "dashboard/lib/publication-control.js",
    "dashboard/app/api/config/route.js", "dashboard/app/api/dashboard/route.js", "dashboard/app/api/drafts/route.js",
    # The drafts route's review/approval/scheduling checks, moved unchanged (P00c v2 consumer reuse).
    "dashboard/lib/draft-operations.js",
    "dashboard/lib/nws-source-timing.js", "dashboard/lib/nws-warning-evidence.js",
    "src/two_bot/important_variants.py", "src/two_bot/batch_contract.py",
    "src/commands/postgres_important_variants.py",
    "src/commands/postgres_cost_projection.py", "src/two_bot/retained_usage.py",
    "src/media/published_radar.py",
    "src/media/gist_temperature_media.py", "src/media/ghcn_record_card.py", "dashboard/lib/gist-temperature-media.js",
    "src/media/gist_media.py", "src/media/gist_hazard_media.py", "src/media/canonical_png.py",
    "src/media/awc_graphic_adapter.py",
    "src/media/gist_crw_media.py", "src/media/gist_published_media.py", "src/media/gist_assets.py",
    "src/media/gist_assets_postgres.py", "src/media/gist_media_export.py",
    "dashboard/lib/gist-media.js", "dashboard/lib/nino12-graphic.js",
    "dashboard/lib/delivered-renderer-profiles.json", "src/dashboard_preview/delivered_renderer.py",
    "dashboard/lib/lossless-gist.js", "dashboard/lib/request-json.js",
    "src/editorial/operator_claim_references.py", "dashboard/lib/operator-claim-references.js",
    "dashboard/lib/operator-claim-reference-input.js",
    "src/commands/postgres_published_media.py",
    "src/data/nws_alerts.py",
    "src/orchestrator/sources/nws_alerts.py",
    "src/storage/ghcn_runtime_inputs.py",
    "src/commands/postgres_ghcn_source_results.py",
    "src/orchestrator/ghcn_source_result_client.py",
    "src/two_bot/ghcn_claim_view.py",
    "src/two_bot/ghcn_claim_contract.py",
    "src/two_bot/ghcn_readable_warrant.py",
    "dashboard/lib/ghcn-readable-warrant.js",
    "dashboard/app/components/GhcnReadableWarrant.js",
    "dashboard/app/components/DraftWorkbench.js",
    "src/data/ghcn_db.py",
    "src/data/temperature_history.py",
    "scripts/threshold_artifacts.py",
    "src/orchestrator/common.py",
    "src/state.py",
    "src/storage/hosted_staging.py", "src/storage/postgres_projection.py",
    "src/storage/scientific_supply.py", "src/commands/preview_ingress.py",
    "src/commands/hosted_fixture.py", "src/commands/bulk_rejection_client.py",
    "src/commands/postgres_source_results.py", "src/orchestrator/source_result_client.py",
    "src/storage/cyclone_supply.py", "src/storage/physical_events.py",
    "src/data/nifc_perimeter.py", "src/storage/fire_episodes.py",
    "src/orchestrator/fire_episodes.py", "src/two_bot/intern/fire_perimeter.py",
    "src/orchestrator/cyclone_episodes.py", "src/orchestrator/cyclones.py",
    "src/editorial/newsworthiness.py", "src/editorial/report_development.py",
    "src/editorial/official_warning.py", "src/editorial/nhc_advisory.py",
    "src/editorial/warning_runtime.py", "src/orchestrator/sources/official_warning.py",
    "src/editorial/warning_automatic.py",
    # W07/W08 default-off admission and selection, plus their editor correction route.
    "src/editorial/hazard_episodes.py", "src/orchestrator/portfolio_selection.py",
    "dashboard/lib/hazard-episodes.js", "dashboard/app/api/episodes/route.js",
    "src/editorial/nhc_advisory_runtime.py", "src/orchestrator/sources/nhc_advisory.py", "src/data/nhc_advisory.py",
    "src/orchestrator/run_alerts.py", "src/orchestrator/hot10.py",
    "dashboard/lib/official-warning-evidence.js", "dashboard/lib/official-warning-validation.js",
    "dashboard/lib/nhc-advisory-evidence.js", "dashboard/lib/nhc-advisory-validation.js",
    "src/editorial/portfolio.py",
    "src/storage/retained_reports.py", "src/commands/postgres_report_development.py",
    "src/evaluation/coverage.py", "src/commands/postgres_coverage.py",
    "src/orchestrator/sources/newsworthiness.py",
    "src/data/newsworthiness.py",
    "src/data/places.py", "data/place_registry.json", "data/country_codes.json",
    "data/country_names.json", "src/data/awc_observed.py", "src/data/awc_gust.py", "src/orchestrator/sources/awc_observed.py",
    "src/data/rainfall_observed.py", "data/cities.csv",
    "src/data/rainfall_grid.py", "src/data/rainfall_grid_scan.py",
    "scripts/gen_imerg_country_tiles.py", "data/geography/NOTICE.json",
    "data/geography/ne_110m_admin_0_countries_v5_1_2.geojson",
    "data/geography/imerg_country_tiles_v1.json",
    "data/geography/ne_50m_admin_0_tiny_countries_v5_1_1.geojson",
    "src/orchestrator/metar_report.py",
    "scripts/post_collection_sender.py",
    "scripts/automatic_catchup_provenance.py",
    "src/commands/postgres_batch_results.py", "src/commands/postgres_checks.py",
    "src/commands/check_execution_journal.py", "src/two_bot/check_executor.py",
    "src/two_bot/check_requests.py", "src/two_bot/check_transport.py",
    "src/two_bot/candidate_derivation.py",
    "src/commands/check_journal.py", "src/commands/batch_result_journal.py",
    "src/config.py", "src/editorial/policy.py", "src/editorial/revisions.py",
    "src/orchestrator/posting.py", "src/orchestrator/nws_publication.py", "src/media/attachment.py", "src/media/review_packet.py",
    "dashboard/lib/editorial-policy.js", "dashboard/lib/draft-revisions.js",
    "dashboard/lib/automatic-text.js",
    "dashboard/lib/saved-claim-evidence.js",
    "src/two_bot/writer.py", "src/two_bot/critic.py", "src/two_bot/fact_check.py",
    "src/two_bot/trial_budget.py",
    "src/two_bot/google_output.py",
    "src/two_bot/pipeline.py", "src/two_bot/provider_preflight.py", "src/two_bot/memory.py", "src/two_bot/types.py",
    "src/two_bot/strict_contract.py", "src/two_bot/evidence_contract.py",
    "src/two_bot/scientific_claims.py", "src/two_bot/json_utils.py",
    "src/two_bot/air_quality_claims.py", "src/two_bot/hot10_claims.py",
    "src/two_bot/bundle_capture.py",
    "src/two_bot/source_links.py", "src/orchestrator/two_bot_dispatch.py",
    "src/two_bot/multisignal.py",
    "src/two_bot/rejected_candidate.py",
    "src/voice/safety.py", "src/data/temperature_evidence.py", "src/data/json_evidence.py",
    "src/editorial/approval.py", "src/editorial/observed_scope.py", "dashboard/lib/observed-weather.js",
    "src/data/coastal_observed.py", "src/data/water_levels.py",
    "src/data/nino12_monthly_contract.py", "src/data/nino12_monthly_capture.py",
    "src/editorial/nino12_monthly_story.py", "src/media/nino12_graphic_adapter.py", "src/data/c3s_monthly.py", "src/orchestrator/observed_report.py", "src/orchestrator/cli.py", "src/main.py",
    "src/data/world_thresholds.py", "src/data/open_meteo.py",
    "src/editorial/hot10_contract.py", "src/editorial/automatic_text.py", "src/editorial/format_spacing.py",
    "src/data/hot10_baselines.py", "src/data/ghcnd_monthly_normals.py",
    "src/data/air_quality_current.py", "src/editorial/delegated_media_review.py",
    "src/commands/delivery_reconciliation.py", "dashboard/lib/delivery-reconciliation.js",
    "dashboard/app/api/delivery-reconciliation/route.js",
    "src/commands/job_authority.py", "src/commands/writer_fencing.py",
    "src/commands/recovery_provenance.py", "src/commands/import_plan.py", "src/evaluation/file_boundary.py",
    "src/commands/command_roles.py", "src/commands/preview_worker.py",
    "src/editorial/report_supply.py", "src/data/gpm_imerg.py", "src/orchestrator/sources/gpm_imerg.py",
    "src/data/rainfall_supply.py", "src/two_bot/intern/precipitation.py",
    "src/data/nwps_major_forecasts.py", "src/two_bot/intern/nwps_forecast.py",
    "src/media/nwps_capture.py", "src/media/gist_nwps_media.py", "src/media/nwps_forecast_png.py",
    "src/data/river_gauges.py", "src/orchestrator/sources/river_gauges.py", "src/editorial/scoring/disasters.py",
    "src/data/nwps_observed_stage.py", "src/data/usgs_water_data.py", "src/media/astor_river_card.py",
    "src/data/ina_river.py", "src/editorial/ina_river_story.py",
    "src/data/arpae_reno.py", "src/editorial/arpae_reno_story.py", "src/media/arpae_reno_card.py",
    "src/orchestrator/sources/arpae_reno_flood.py",
    "src/data/spc_tornado.py", "src/editorial/spc_tornado_story.py", "src/media/spc_tornado_card.py",
    "src/orchestrator/sources/spc_observed_tornado.py",
    "src/data/asuncion_river.py", "src/editorial/asuncion_river_story.py", "src/media/asuncion_river_card.py",
    "src/data/gwis_wildfire_area.py", "src/editorial/gwis_wildfire_story.py", "src/media/gwis_wildfire_card.py",
    "src/orchestrator/sources/gwis_wildfire.py",
    "src/data/wis2_french_synop.py", "src/editorial/wis2_wind_story.py", "src/media/wis2_wind_card.py",
    "src/orchestrator/sources/wis2_french_synop.py", "requirements-wis2.txt",
    "src/data/eccc_daily_records.py", "src/editorial/eccc_area_story.py", "src/media/eccc_area_card.py",
    "src/data/eccc_pressure_records.py", "src/editorial/eccc_pressure_story.py",
    "src/orchestrator/sources/eccc_pressure_records.py", "src/media/eccc_pressure_card.py",
    "src/data/cge_flood_bulletin.py", "src/editorial/cge_flood_story.py",
    "src/data/mato_grosso_flood.py", "src/editorial/mato_grosso_flood_story.py", "src/media/mato_grosso_flood_card.py",
    "src/data/nws_precipitation_statement.py", "src/editorial/nws_rain_story.py",
    "src/media/nws_rain_card.py", "src/media/imerg_grid_card.py", "src/media/scheduled_card.py",
    "src/data/_bulletin_http.py",
    "src/data/jma_snow.py", "src/editorial/jma_snow_story.py", "src/media/jma_snow_card.py",
    "src/data/nws_completed_snow.py", "src/editorial/nws_snow_story.py", "src/media/nws_snow_card.py",
    "src/orchestrator/sources/nws_snow_records.py",
    "src/data/regional_observations.py", "src/orchestrator/sources/regional_observed.py",
    "src/data/ghcn.py", "src/data/ghcn_discovery.py", "src/data/ghcn_format.py", "src/data/ghcn_publication.py", "src/data/gdacs.py", "src/data/nhc.py", "src/data/cyclones.py",
    "src/data/gdacs_intake.py", "src/orchestrator/sources/gdacs.py",
    "src/data/cyclone_wind.py", "src/data/jtwc.py",
    "src/data/cyclone_rarity.py", "src/editorial/jtwc_position_story.py", "data/ibtracs-south-pacific-jtwc.json",
    "src/media/jtwc_position_card.py",
    "src/commands/postgres_check_observations.py",
    "src/commands/postgres_media.py", "src/commands/media_journal.py",
    "src/storage/migrations/009_media_staging.sql",
    "src/commands/postgres_media_commands.py", "src/storage/migrations/010_media_commands.sql",
    "src/commands/schema.py", "src/commands/reducer.py", "src/media/joint_review.py", "src/media/platform_description.py",
    "src/commands/postgres_authority.py", "src/commands/sqlite_authority.py",
    "src/commands/postgres_delivery.py", "src/commands/preview_delivery_worker.py",
    "src/posting/local_delivery.py", "src/posting/delivery_transport.py", "src/posting/delivery_receipts.py",
    "src/posting/twitter.py", "src/posting/x_media.py", "src/posting/outbox_outcome.py",
    "src/posting/bluesky.py", "src/storage/migrations/012_local_delivery.sql",
    "src/storage/migrations/014_preview_delivery.sql",
    "src/orchestrator/sources/open_meteo.py",
    "src/orchestrator/sources/air_quality.py",
    "src/data/ocean_sst_anomaly.py", "src/data/crw_contract.py", "src/data/crw_regions.py", "src/media/crw_capture.py",
    "src/data/coral_dhw.py", "src/data/coral_evidence.py", "src/data/coral_source_contract.py", "src/data/coral_regional_contract.py",
    "src/data/air_quality.py", "src/data/air_quality_availability.py", "src/data/air_quality_contract.py", "src/data/air_quality_evidence.py",
    "src/data/firms.py", "src/data/admin0_geography.py", "src/data/fire_source_contract.py", "src/data/fire_identity.py", "src/data/fire_evidence.py",
    "src/data/fire_footprint.py", "src/orchestrator/sources/nifc.py",
    "src/editorial/draft_admission.py", "src/orchestrator/dedup.py",
    "src/commands/postgres_candidate_admission.py",
    "src/commands/postgres_sourced_generation.py", "src/two_bot/sourced_generation.py",
    "src/commands/postgres_synchronous_generation.py", "src/commands/postgres_sync_checks.py",
    "src/two_bot/synchronous_writer.py", "src/two_bot/synchronous_origin.py", "src/storage/migrations/013_synchronous_checks.sql",
    "src/commands/postgres_revision_checks.py", "src/commands/postgres_editor_media.py",
    "src/commands/postgres_stage_revision_checks.py", "src/storage/migrations/015_stage_revision_checks.sql",
    "src/commands/preview_media_worker.py", "src/storage/migrations/011_saved_revision_checks.sql",
    "src/commands/submission_recovery.py",
    "src/media/native_profile.py",
    "src/two_bot/check_origin.py",
    "src/two_bot/batch_authority.py", "src/two_bot/batch_transport.py", "src/two_bot/batch_collector.py",
    "src/orchestrator/draft_save.py", "src/orchestrator/sources/firms.py", "src/orchestrator/triage_queue.py",
    "src/orchestrator/triage.py",
    "src/editorial/synthesis.py", "src/editorial/thresholds.py",
    "src/editorial/marine_evidence.py",
    "src/orchestrator/sources/ocean_sst_anomaly.py", "src/orchestrator/sources/coral_dhw.py",
    "src/orchestrator/sources/synthesis.py",
    "src/media/crw_graphic_adapter.py", "src/media/evidence_graphic.py",
    "src/media/air_quality_graphic_adapter.py",
    "src/media/fire_graphic_adapter.py",
    "src/media/fire_map_graphic_adapter.py",
    "src/media/viirs_map_graphic_adapter.py",
    "src/media/hot10_graphic_adapter.py",
    "src/media/maps/ne_110m_land_v4_1_0.json", "src/media/maps/manifest.json", "src/media/maps/NOTICE.md",
    "src/two_bot/call_inventory.py", "src/two_bot/engine_boundary.py",
    "src/two_bot/copy_gates.py",
)
MODEL_KEYS = {"writer", "writer_provider", "fact_check", "critic", "safety"}
FLAG_KEYS = {"critic_enabled", "critic_revise_enabled", "writer_samples", "safety_llm_enabled", "observed_weather_only"}


def source_manifest() -> dict:
    files = set(POLICY_FILES)
    for folder in ("src/two_bot/prompts", "src/two_bot/intern"):
        files.update(str(path.relative_to(ROOT)) for path in (ROOT / folder).glob("*.py"))
    sources = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in sorted(files)}
    return {"schema_version": 1, "source_sha256": fingerprint(sources), "files": sources}


def valid_policy(value) -> bool:
    if not isinstance(value, dict) or set(value) != {"schema_version", "source_sha256", "execution_sha256", "models", "flags"}:
        return False
    execution = value.get("execution_sha256")
    sha, models, flags = value.get("source_sha256"), value.get("models"), value.get("flags")
    return (type(value.get("schema_version")) is int and value["schema_version"] == 1
            and isinstance(sha, str) and len(sha) == 64 and all(c in "0123456789abcdef" for c in sha)
            and isinstance(execution, str) and len(execution) == 64 and all(c in "0123456789abcdef" for c in execution)
            and isinstance(models, dict) and set(models) == MODEL_KEYS
            and all(isinstance(v, str) and 0 < len(v) <= 160 for v in models.values())
            and isinstance(flags, dict) and set(flags) in (FLAG_KEYS, FLAG_KEYS - {"observed_weather_only"})
            and all(type(flags[k]) is bool for k in set(flags) - {"writer_samples"})
            and type(flags["writer_samples"]) is int and 1 <= flags["writer_samples"] <= 100)


def current_editorial_policy() -> dict | None:
    """Recompute from this process; inability to establish policy fails closed."""
    try:
        from src.two_bot import critic, fact_check, pipeline, writer
        from src.voice import safety
        from src.editorial.observed_scope import enabled as observed_weather_only
        execution = {"prompts": {module.__name__: {name: text for name, text in vars(module).items()
                     if name.isupper() and isinstance(text, str) and ("PROMPT" in name or "GUIDANCE" in name)}
                     for module in (writer, critic, fact_check, safety)},
                     "writer_schema": writer.WRITER_OUTPUT_SCHEMA, "fact_check_schema": fact_check.FACT_CHECK_OUTPUT_SCHEMA,
                     "safety_request_config": {"max_output_tokens": safety.SAFETY_MAX_OUTPUT_TOKENS}}
        value = {"schema_version": 1, "execution_sha256": fingerprint(execution), "source_sha256": source_manifest()["source_sha256"],
                 "models": {"writer": writer.WRITER_MODEL, "writer_provider": writer.WRITER_PROVIDER,
                            "fact_check": fact_check.FACT_CHECKER_MODEL, "critic": critic.CRITIC_MODEL,
                            "safety": safety.GEMINI_SAFETY_MODEL},
                 "flags": {"critic_enabled": pipeline._critic_enabled(),
                           "critic_revise_enabled": pipeline._critic_revise_enabled(),
                           "writer_samples": pipeline._writer_samples(),
                           "safety_llm_enabled": bool(safety.GEMINI_API_KEY),
                           "observed_weather_only": observed_weather_only()}}
        return value if valid_policy(value) else None
    except (OSError, ValueError, TypeError, UnicodeError, ImportError):
        return None
