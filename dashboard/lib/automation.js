import { getStateBackend, readStateWithRuntimeReport } from "./state-store.js"
import { botWorkflowActivity, collectionRecoverySummary, recordedBotLaneStarts, recoveryRegistrationWindow,
  selectLatestDecisiveRun } from "./automation-status.js"
import { previewConfigured } from "./draft-command-client.js"
import { approvalIsCurrent, hasUnresolvedPublish } from "./draft-revisions.js"
import { dashboardEditorialPolicy } from "./editorial-policy.js"
import { dashboardAutomaticPolicy } from "./publication-control.js"
import { reportTimestamp } from "./runtime-report.js"

const DEFAULT_PRODUCTION_BRANCH = "main"
const ROUTINE_BEACON_VARIABLE = "ROUTINE_BEACON"
const SELFHEAL_BEACON_VARIABLE = "SELFHEAL_BEACON"
const COLLECTION_PAUSE_VARIABLE = "THEHEAT_PRODUCTION_PAUSED"
const WORKFLOW_READ_TIMEOUT_MS = 4000
const AUTOMATION_STATE_READ_TIMEOUT_MS = 8000

// Kept in lockstep with scripts/workflow_health.py MONITORED_WORKFLOWS — both
// monitor the same five scheduled workflows.
const WORKFLOWS = [
  { name: "theheat-bot", file: "bot.yml" },
  { name: "voice-regression", file: "voice-regression.yml" },
  { name: "refresh-thresholds", file: "refresh-thresholds.yml" },
  { name: "source-health-sentinel", file: "source-health-sentinel.yml" },
  { name: "time-travel-canary", file: "time-travel-canary.yml" },
]

const ROUTINE = {
  name: "TheHeat daily plan refinement (15:00 UTC)",
  cron: "0 15 * * *",
}

function ghHeaders() {
  const githubToken = process.env.GITHUB_TOKEN || ""
  return {
    ...(githubToken ? { Authorization: `token ${githubToken}` } : {}),
    Accept: "application/vnd.github.v3+json",
  }
}

function readWorkflowMetadata(url) {
  return fetch(url, { headers: ghHeaders(), cache: "no-store", signal: AbortSignal.timeout(WORKFLOW_READ_TIMEOUT_MS) })
}

function repo() {
  return process.env.THEHEAT_REPO || "andrewzp/theheat"
}

function productionBranch() {
  return process.env.THEHEAT_AUTOMATION_BRANCH || DEFAULT_PRODUCTION_BRANCH
}

export async function fetchWorkflowState(file) {
  if (!process.env.GITHUB_TOKEN) {
    throw new Error("GITHUB_TOKEN not configured")
  }
  const url = `https://api.github.com/repos/${repo()}/actions/workflows/${file}`
  const res = await readWorkflowMetadata(url)
  if (!res.ok) {
    throw new Error(`fetchWorkflowState(${file}) failed: ${res.status}`)
  }
  const data = await res.json()
  return { state: data.state, updated_at: data.updated_at }
}

async function fetchWorkflowRunSnapshot(file, now = Date.now) {
  if (!process.env.GITHUB_TOKEN) {
    throw new Error("GITHUB_TOKEN not configured")
  }
  // Fetch a small window (not per_page=1) and pick the latest DECISIVE run, so a
  // newer cancelled/in-progress run can't mask a real failure — mirrors the
  // Python observer's select_latest_decisive_run.
  const params = new URLSearchParams({
    branch: productionBranch(),
    per_page: "10",
    exclude_pull_requests: "true",
  })
  const url = `https://api.github.com/repos/${repo()}/actions/workflows/${file}/runs?${params.toString()}`
  const requestedAt = now()
  const res = await readWorkflowMetadata(url)
  if (!res.ok) {
    throw new Error(`fetchWorkflowLastRun(${file}) failed: ${res.status}`)
  }
  const data = await res.json()
  const runs = data.workflow_runs
  if (!Array.isArray(runs)) throw new Error("Workflow run response invalid")
  const options = { repository: repo(), branch: productionBranch(), now: now() }
  const activity = file === "bot.yml" ? botWorkflowActivity(runs, options) : null
  const currentActivity = activity ? { ...activity, checked_at: new Date(options.now).toISOString() } : null
  const window = file === "bot.yml" || file === "source-health-sentinel.yml"
    ? recoveryRegistrationWindow(runs, options, activity) : null
  const recoveryWindow = window ? { ...window, checked_at: requestedAt } : null
  if (runs.length === 0) return { lastRun: null, currentActivity, recoveryWindow }
  const decisive = selectLatestDecisiveRun(runs)
  const r = decisive || runs[0]
  return { currentActivity, recoveryWindow, lastRun: {
    id: r.id,
    status: r.status,
    // null when no decisive run in the window → dot renders gray, not green.
    conclusion: decisive ? r.conclusion : null,
    created_at: r.created_at,
  } }
}

export async function fetchWorkflowLastRun(file) {
  return (await fetchWorkflowRunSnapshot(file)).lastRun
}

async function readBeaconVariable(name, label) {
  if (!process.env.GITHUB_TOKEN) return null
  const url = `https://api.github.com/repos/${repo()}/actions/variables/${name}`
  const res = await readWorkflowMetadata(url)
  if (res.status === 404) return null
  if (!res.ok) {
    throw new Error(`${label}: variable read failed: ${res.status}`)
  }
  const { value } = await res.json()
  try {
    return JSON.parse(value)
  } catch {
    return null
  }
}

export async function readRoutineBeacon() {
  // Reads the ROUTINE_BEACON repository variable. The routine writes it
  // each cycle via `gh variable set` in Step 9.5 — uses the routine's
  // existing `repo` scope, sidestepping the gist:write scope mismatch
  // that broke the prior gist-based beacon.
  return readBeaconVariable(ROUTINE_BEACON_VARIABLE, "readRoutineBeacon")
}

export async function readSelfHealBeacon() {
  // Reads the SELFHEAL_BEACON repository variable, written by the daily
  // workflow-self-heal routine at the end of each run. A 404 (never set) is a
  // null beacon, not an error — the dashboard renders it gray, matching the
  // observer's "missing beacon = quiet" rule.
  return readBeaconVariable(SELFHEAL_BEACON_VARIABLE, "readSelfHealBeacon")
}

export async function readCollectionPause() {
  const unknown = (reason) => ({ status: "unknown", checked_at: null, reason })
  if (!process.env.GITHUB_TOKEN) return unknown("missing_credentials")
  const signal = AbortSignal.timeout(WORKFLOW_READ_TIMEOUT_MS)
  try {
    const url = `https://api.github.com/repos/${repo()}/actions/variables/${COLLECTION_PAUSE_VARIABLE}`
    const response = await fetch(url, { headers: ghHeaders(), cache: "no-store", signal })
    // A 404 can mean insufficient access. It never proves the flag is absent.
    if (!response.ok) return unknown("unavailable")
    let data
    try {
      data = await response.json()
    } catch (error) {
      return unknown(signal.aborted || error?.name === "TimeoutError" ? "timeout" : "invalid_response")
    }
    if (!data || Array.isArray(data) || typeof data.value !== "string") {
      return unknown("invalid_response")
    }
    return {
      status: data.value === "1" ? "configured" : "not_configured",
      checked_at: new Date().toISOString(),
      reason: null,
    }
  } catch (error) {
    return unknown(signal.aborted || error?.name === "TimeoutError" ? "timeout" : "read_failed")
  }
}

function summarizePostingModes(drafts) {
  const summary = { manual_only_count: 0, armed_auto_count: 0, suggested_count: 0 }
  for (const d of drafts || []) {
    if (d?.status !== "pending") continue
    const mode = d?.approval_policy?.mode
    if (mode === "manual_only") summary.manual_only_count++
    else if (mode === "armed_auto") summary.armed_auto_count++
    else if (mode === "suggested_auto") summary.suggested_count++
  }
  return summary
}

export function summarizePostingStates(state, { runtimeReport = null, now = Date.now() } = {}) {
  const time = typeof now === "number" && Number.isFinite(now) ? new Date(now) : null
  const checked_at = time && Number.isFinite(time.getTime()) ? time.toISOString() : null
  const unavailable = { schema_version: 1, status: "unavailable", checked_at }
  if (!checked_at || !Array.isArray(state?.drafts)) return unavailable
  const summary = { schema_version: 1, status: "recorded", checked_at, pending_count: 0,
    attention_required_count: 0, auto_scheduled_count: 0, manual_approved_count: 0, unresolved_send_count: 0 }
  const ids = new Map()
  for (const row of state.drafts) {
    if (!row || typeof row !== "object" || Array.isArray(row)
        || !["pending", "approved", "posted", "rejected"].includes(row.status)) return unavailable
    if (typeof row.id === "string" && row.id.length) ids.set(row.id, (ids.get(row.id) || 0) + 1)
  }
  try {
    const policy = dashboardEditorialPolicy(state, { now, runtimeReport }).policy
    const publication = dashboardAutomaticPolicy(state, { now, runtimeReport })
    for (const row of state.drafts) {
      if (!["pending", "approved"].includes(row.status)) continue
      if (typeof row.id !== "string" || !row.id.length || ids.get(row.id) !== 1) return unavailable
      summary.pending_count++
      if (hasUnresolvedPublish(row, state)) summary.unresolved_send_count++
      else if (row.status === "pending" && row.approval_mode === "auto"
          && row.autoship_on_critic_pass === true && Number.isFinite(reportTimestamp(row.auto_approve_at))
          && row.approval_policy?.can_auto_approve !== false
          && publication.enabled && row.approval_binding?.publication_epoch === publication.epoch
          && approvalIsCurrent(row, "auto", policy)) summary.auto_scheduled_count++
      else if (row.status === "approved" && row.approval_mode === "manual"
          && approvalIsCurrent(row, "manual", policy)) summary.manual_approved_count++
      else summary.attention_required_count++
    }
    return summary
  } catch { return unavailable }
}

async function fetchWorkflowFull(spec, now) {
  let workflowState = null
  let lastRun = null
  let currentActivity = null
  let recoveryWindow = null
  let error = null
  try {
    workflowState = await fetchWorkflowState(spec.file)
  } catch (e) {
    error = e.message
  }
  try {
    const snapshot = await fetchWorkflowRunSnapshot(spec.file, now)
    lastRun = snapshot.lastRun
    currentActivity = snapshot.currentActivity
    recoveryWindow = snapshot.recoveryWindow
  } catch (e) {
    error = error || e.message
  }
  return {
    name: spec.name,
    file: spec.file,
    state: workflowState?.state ?? "unknown",
    last_run_at: lastRun?.created_at ?? null,
    last_run_conclusion: lastRun?.conclusion ?? null,
    ...(spec.file === "bot.yml" ? { current_activity: currentActivity ?? {
      status: "unavailable", window_size: null, runs: [], checked_at: null,
    } } : {}),
    recovery_window: recoveryWindow,
    error,
  }
}

async function readSavedAutomationSummary(now) {
  const requestedAt = now()
  try {
    const { state, runtimeReport } = await readStateWithRuntimeReport(undefined, {
      signal: AbortSignal.timeout(AUTOMATION_STATE_READ_TIMEOUT_MS),
    })
    const drafts = state?.drafts ?? []
    const observedAt = now()
    const lanes = !previewConfigured() && getStateBackend() === "gist"
      ? { ...recordedBotLaneStarts(state?.run_history, observedAt), checked_at: new Date(observedAt).toISOString() }
      : null
    return {
      posting_mode_summary: summarizePostingModes(drafts),
      posting_mode_summary_basis: "policy_recommendations",
      posting_state_summary: summarizePostingStates(state, { runtimeReport, now: observedAt }),
      posting_mode_error: null,
      saved_bot_lanes: lanes,
      collection_start: lanes ? { last_at: lanes.alerts, checked_at: requestedAt } : null,
    }
  } catch (e) {
    return {
      posting_mode_summary: null,
      posting_mode_summary_basis: "policy_recommendations",
      posting_state_summary: null,
      posting_mode_error: e?.message || String(e),
      saved_bot_lanes: null,
      collection_start: null,
    }
  }
}

export async function getAutomationStatus({ now = Date.now } = {}) {
  const [workflows, beacon, selfHealBeacon, { collection_start, ...saved }, collectionPause] = await Promise.all([
    Promise.all(WORKFLOWS.map(spec => fetchWorkflowFull(spec, now))),
    readRoutineBeacon().catch(() => null),
    readSelfHealBeacon().catch(() => null),
    readSavedAutomationSummary(now),
    readCollectionPause(),
  ])

  return {
    workflows: workflows.map(({ recovery_window, ...workflow }) => workflow),
    collection_pause: collectionPause,
    collection_recovery: collectionRecoverySummary(collection_start, collectionPause, workflows, now()),
    dashboard_generation_pause: process.env.THEHEAT_PRODUCTION_PAUSED === "1",
    routine: {
      name: ROUTINE.name,
      cron: ROUTINE.cron,
      last_run_at: beacon?.routine_last_run_at ?? null,
      last_run_outcome: beacon?.routine_last_run_outcome ?? null,
    },
    self_heal: {
      // Written by the daily workflow-self-heal routine. run_at/outcome mirror
      // the SELFHEAL_BEACON shape the routine writes.
      last_run_at: selfHealBeacon?.run_at ?? null,
      last_run_outcome: selfHealBeacon?.outcome ?? null,
      failing: selfHealBeacon?.failing ?? null,
      fixed: selfHealBeacon?.fixed ?? null,
    },
    ...saved,
  }
}
