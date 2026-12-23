import { configurationReportRun, reportTimestamp as timestamp } from "./runtime-report.js"

// Bot settings come from the bot process, never from the dashboard's environment.
export const RUNTIME_MAX_AGE_HOURS = 6
const FLAG_KEYS = [
  "observed_weather_only",
  "awc_observed_contrast", "awc_observed_gust", "eccc_area_records_enabled", "eccc_automatic_graphic", "cge_sao_paulo_enabled",
  "mato_grosso_flood_enabled", "arpae_reno_flood_enabled", "spc_observed_tornado_enabled",
  "nws_rain_statement_enabled", "nws_snow_record_enabled", "imerg_automatic_graphic",
  "asuncion_observed_stage_enabled", "gwis_wildfire_area_enabled", "wis2_french_synop_enabled", "ghcn_automatic_graphic_enabled",
  "automatic_publication_enabled", "automatic_publication_epoch", "automatic_publication_reason",
  "autoship_on_critic_pass", "autoship_max_age_hours", "critic_enabled",
  "critic_revise_enabled", "writer_samples", "triage_enabled", "refill_enabled",
  "funnel_telemetry", "concurrent_sources", "metrics_enabled", "reganom_enabled",
  "records_cluster_enabled", "newsworthiness_enabled", "news_enrich_enabled",
  "news_boost_enabled", "engagement_window_enabled", "shadow_ab_enabled",
  "signals_provider", "gpm_source", "aq_pm25_enabled", "aq_dust_enabled", "wetbulb_enabled",
  "pm25_forecast_auto_text_enabled", "dust_forecast_auto_text_enabled",
  "nhc_advisory_auto_text_enabled", "official_warning_auto_text_enabled", "nws_warning_auto_text_enabled",
  "regional_observed_enabled", "rainfall_window_provenance_enabled", "hazard_episodes_enabled", "portfolio_selection_enabled",
  "rainfall_regional_scan_enabled", "hms_previous_day_file_enabled", "earthdata_refusal_backoff_enabled",
  "hot10_normals_product",
]
const CREDENTIAL_KEYS = ["anthropic", "gemini", "safety_gemini", "twitter", "bluesky", "nasa_firms", "earthdata", "github_state"]

function text(value) {
  return typeof value === "string" && value.trim() ? value.slice(0, 160) : null
}

function sha(value) {
  return typeof value === "string" && /^[a-f0-9]{40,64}$/i.test(value) ? value : null
}

export function buildRuntimeConfig(state = {}, { now = Date.now(), runtimeReport = null } = {}) {
  const result = {
    status: "unknown", captured_at: null, age_hours: null, run_id: null, mode: null,
    reason: "No bot runtime inventory is recorded. Settings cannot be inferred from the dashboard server.",
    bot_git_sha: null, bot_version: null, state_backend: null,
    writer_model: null, writer_provider: null, fact_check_model: null,
    critic_model: null, safety_model: null, claim_extract_model: null,
    editorial_policy: null, flags: {}, credentials_present: {}, capabilities: {}, report_kind: null,
  }
  const history = Array.isArray(state?.run_history) ? state.run_history : []
  const reportRun = runtimeReport === null ? null : configurationReportRun(runtimeReport)
  if (runtimeReport !== null && !reportRun) return { ...result, reason: "The separate configuration report is invalid; current settings are unverified." }
  const latest = [...history, ...(reportRun ? [reportRun] : [])].filter((run) => Number.isFinite(timestamp(run?.started_at)))
    .sort((a, b) => timestamp(b.started_at) - timestamp(a.started_at))[0]
  if (!latest) return result
  // A newer uninstrumented run must not inherit an older run's settings.
  const snapshot = latest.runtime_inventory
  if (!snapshot || snapshot.schema_version !== 1) return result
  const capturedAt = timestamp(snapshot.captured_at)
  if (!Number.isFinite(capturedAt) || capturedAt > now || timestamp(latest.started_at) > now || capturedAt < timestamp(latest.started_at)) {
    return { ...result, reason: "The latest bot inventory has an invalid or future timestamp." }
  }
  const ageHours = (now - capturedAt) / 3600000
  const flags = Object.fromEntries(FLAG_KEYS.flatMap((key) => {
    const value = snapshot.flags?.[key]
    return typeof value === "boolean" || (typeof value === "number" && Number.isFinite(value)) || text(value)
      ? [[key, typeof value === "string" ? text(value) : value]] : []
  }))
  return {
    ...result,
    status: ageHours > RUNTIME_MAX_AGE_HOURS ? "stale" : "recorded",
    captured_at: new Date(capturedAt).toISOString(), age_hours: ageHours,
    report_kind: latest.configuration_only ? "configuration_only" : "bot_run",
    reason: ageHours > RUNTIME_MAX_AGE_HOURS
      ? `Last bot report is older than ${RUNTIME_MAX_AGE_HOURS} hours; present settings are unverified.`
      : latest.configuration_only
        ? "Configuration-only bot invocation; no source collection, drafting or provider access was tested."
        : "Settings reported by this bot invocation; credentials and provider credits are not verified.",
    run_id: text(latest.id || latest.run_id), mode: text(snapshot.mode),
    bot_git_sha: sha(snapshot.git_sha), bot_version: text(snapshot.version),
    state_backend: text(snapshot.state_backend),
    editorial_policy: snapshot.editorial_policy ?? null,
    writer_model: text(snapshot.models?.writer), writer_provider: text(snapshot.models?.writer_provider),
    fact_check_model: text(snapshot.models?.fact_check), critic_model: text(snapshot.models?.critic),
    safety_model: text(snapshot.models?.safety), claim_extract_model: text(snapshot.models?.claim_extract),
    flags,
    credentials_present: Object.fromEntries(CREDENTIAL_KEYS.flatMap((key) =>
      typeof snapshot.credentials_present?.[key] === "boolean" ? [[key, snapshot.credentials_present[key]]] : [])),
    capabilities: Object.fromEntries(["claim_extraction", "legacy_voice_generation", "safety_llm"].flatMap((key) =>
      text(snapshot.capabilities?.[key]) ? [[key, text(snapshot.capabilities[key])]] : [])),
  }
}

export function dashboardDeployment(env = process.env) {
  const platform = sha(env.VERCEL_GIT_COMMIT_SHA)
  const declared = sha(env.THEHEAT_DASHBOARD_GIT_SHA)
  return {
    // Manual deployments may omit the platform variable. A per-deployment,
    // non-secret declaration is verified against Vercel metadata at release.
    // Conflicting valid declarations remain unknown, never borrowed from a bot.
    git_sha: platform && declared && platform !== declared ? null : platform || declared,
    environment: text(env.VERCEL_ENV) || "local / unknown",
  }
}

// Three separate facts: the code this dashboard deployment serves, the code the
// bot last reported, and whether any retained pipeline run (not a configuration-
// only report) ran the deployed revision. A deployment never implies a run.
export function codeRevisionEvidence(state = {}, { deployment = null, runtimeReport = null, now = Date.now() } = {}) {
  const reportRun = runtimeReport === null ? null : configurationReportRun(runtimeReport)
  const history = [...(Array.isArray(state?.run_history) ? state.run_history : []), ...(reportRun ? [reportRun] : [])]
  const latestInvocation = history.filter(run => Number.isFinite(timestamp(run?.started_at)))
    .sort((a, b) => timestamp(b.started_at) - timestamp(a.started_at))[0]
  const runs = history
    .flatMap((run) => {
      const snapshot = run?.runtime_inventory
      const started = timestamp(run?.started_at)
      const captured = timestamp(snapshot?.captured_at)
      if (!snapshot || snapshot.schema_version !== 1 || !Number.isFinite(started) || !Number.isFinite(captured)
          || captured > now || started > now || captured < started) return []
      return [{ git_sha: sha(snapshot.git_sha)?.toLowerCase() ?? null, captured, run_id: text(run.id || run.run_id),
        kind: run.configuration_only ? "configuration_only" : "bot_run" }]
    })
    .sort((a, b) => b.captured - a.captured)
  const dashboard = sha(deployment?.git_sha)?.toLowerCase() ?? null
  const latest = runs.find(run => run.captured >= timestamp(latestInvocation?.started_at)) ?? null
  const pipeline = dashboard ? runs.find((run) => run.git_sha === dashboard && run.kind === "bot_run") ?? null : null
  const iso = (value) => new Date(value).toISOString()
  const status = !dashboard || !latest?.git_sha ? "unknown" : latest.git_sha === dashboard ? "matches" : "differs"
  return {
    status,
    dashboard_git_sha: dashboard,
    last_report: latest ? { git_sha: latest.git_sha, captured_at: iso(latest.captured), kind: latest.kind, run_id: latest.run_id } : null,
    deployed_revision_pipeline_run: pipeline ? { status: "observed", at: iso(pipeline.captured), run_id: pipeline.run_id }
      : { status: dashboard ? "not_observed" : "unknown", at: null, run_id: null },
    reason: status === "unknown"
      ? "The deployed or bot-reported code revision is unknown; they cannot be compared."
      : status === "differs"
        ? "The bot last reported different code than this dashboard deployment. Deployment does not show that the bot has run the deployed code."
        : pipeline ? "The bot has reported a pipeline run on the deployed code revision."
          : "The bot reported the deployed code revision, but no retained pipeline run on it is recorded.",
  }
}

export function summarizeSourceAttempts(sources) {
  const rows = Array.isArray(sources) ? sources : []
  const succeeded = rows.filter((row) => row?.status === "success").length
  const skipped = rows.filter((row) => row?.status === "skipped").length
  const active = rows.filter((row) => ["success", "failed", "partial_failure", "degraded"].includes(row?.status)).length
  return { succeeded, skipped, active, unknown: rows.length - active - skipped, success_rate: active ? succeeded / active : null }
}
