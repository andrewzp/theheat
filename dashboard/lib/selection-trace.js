import { sourceOutcome } from "./live-content-status.js"
import { reportTimestamp } from "./runtime-report.js"
import { latestCollectionRun } from "./collection-history.js"
import { isSourceAttempt } from "./source-registry.js"
import { retainedDraftXReceipt, retainedInstant } from "./post-outcomes.js"

// Source gaps: why a source supplied nothing in the latest run, with its owner/next action.
const GAP_STATES = new Set(["access_expired", "access_refused", "baseline_unavailable", "unqualified_input",
  "endpoint_missing", "regional_hold", "unavailable", "reachable_unqualified", "alternate_served", "stale_data"])

// Coverage-to-selection trace (W08.6) from retained state only. A queue entry
// proves admission. An explicit downstream record proves a later disposition.
export const TRACE_OUTCOMES = Object.freeze({
  missing_trace: "No retained trace for this reference",
  candidate_only: "Candidate queued; no later outcome retained",
  unclassified: "Saved outcome outside these categories",
  unqualified: "Fetched, but withheld by evidence/qualification checks",
  not_selected: "Recorded selection hold",
  failed_checks: "Selected; copy failed a required check",
  waiting: "Draft waiting for review or delivery",
  publication_unverified: "Saved as posted; exact X receipt unresolved",
  legacy_x_receipt: "Legacy X ID; exact draft revision unverified",
  posted: "Posted with a matching X receipt",
})
const CHECK_STAGES = new Set(["writer", "safety", "fact_check", "critic", "honesty_gate", "copy_gate"])
const QUALIFICATION_STAGES = new Set(["evidence_contract", "evidence", "admission", "qualification"])
// episode_repeat: a repeated poll with no new material fact; portfolio_not_selected: outside the plan.
const SELECTION_STAGES = new Set(["candidate_budget", "selector", "triage", "triage_cap", "global_cap", "budget", "episode_repeat",
  "portfolio_not_selected"])
const OUTCOME_ORDER = Object.keys(TRACE_OUTCOMES)

function list(value) { return Array.isArray(value) ? value : [] }
function validEventId(value) { return typeof value === "string" && value !== "" && value === value.trim() }

export function selectionTrace(state, { referenceOpportunities = null, asOf = new Date().toISOString() } = {}) {
  const rows = new Map()
  const cutoff = retainedInstant(asOf, BigInt(Number.MAX_SAFE_INTEGER) * 1000n)?.microseconds
  const put = (eventId, outcome, detail) => {
    if (!validEventId(eventId)) return
    const current = rows.get(eventId)
    if (!current || OUTCOME_ORDER.indexOf(outcome) > OUTCOME_ORDER.indexOf(current.outcome)) {
      rows.set(eventId, { event_id: eventId, outcome, label: TRACE_OUTCOMES[outcome], detail })
    }
  }
  for (const row of list(state?.candidates_log)) put(row?.event_id, "candidate_only", "no later outcome retained")
  for (const s of list(state?.suppressions)) {
    const stage = String(s?.stage ?? "")
    if (QUALIFICATION_STAGES.has(stage)) put(s?.event_id, "unqualified", stage)
    else if (CHECK_STAGES.has(stage)) put(s?.event_id, "failed_checks", stage)
    else if (SELECTION_STAGES.has(stage)) put(s?.event_id, "not_selected", stage)
    else put(s?.event_id, "unclassified", "saved suppression")
  }
  for (const d of list(state?.drafts)) {
    if (["unknown", "submitted"].includes(d?.publish_outcome)) put(d?.event_id, "waiting", "delivery outcome unresolved")
    else if (d?.status === "posted") {
      const receipt = retainedDraftXReceipt(d, state, cutoff)
      if (receipt === "exact") put(d.event_id, "posted", "matching X confirmation retained")
      else if (receipt === "legacy") put(d.event_id, "legacy_x_receipt", "matching legacy X ID retained")
      else put(d.event_id, "publication_unverified", "saved post could not be joined to an exact X confirmation")
    } else if (d?.status === "pending" || d?.status === "approved") {
      put(d.event_id, "waiting", d.status)
    } else put(d?.event_id, "unclassified", "saved draft")
  }
  const notFetched = []
  const gaps = []
  const collection = latestCollectionRun(state?.run_history)
  const startedAt = reportTimestamp(collection?.started_at)
  for (const s of list(collection?.sources)) {
    if (!isSourceAttempt(s?.source)) continue
    if (s.status === "failed" || s.status === "skipped") notFetched.push(s.source)
    const why = sourceOutcome(s)
    if (GAP_STATES.has(why.state)) {
      gaps.push({ source: why.source, status: why.status, state: why.state, reason: why.label, detail: why.detail,
        next_action: why.next_action })
    }
  }
  const reference = Array.isArray(referenceOpportunities) ? new Set(referenceOpportunities.filter(validEventId)) : null
  for (const id of reference ?? []) {
    if (!rows.has(id)) put(id, "missing_trace", "no matching candidate, suppression or draft retained")
  }
  const counts = Object.fromEntries(OUTCOME_ORDER.map(k => [k, 0]))
  for (const row of rows.values()) counts[row.outcome] += 1
  return {
    events: [...rows.values()].sort((a, b) => a.event_id.localeCompare(b.event_id)),
    counts,
    collection_run: collection ? {
      id: typeof collection.id === "string" ? collection.id : null,
      mode: collection.mode ?? null,
      started_at: Number.isFinite(startedAt) ? new Date(startedAt).toISOString() : null,
    } : null,
    not_fetched_sources: notFetched.sort(),
    // Miss reasons for the coverage view and weekly cadence; a gap is not a count of missed events.
    source_gaps: gaps.sort((a, b) => String(a.source).localeCompare(String(b.source))),
    supplied_references: reference?.size ?? null,
    reference_denominator: null,
    recall: null,
    scope: "Retained candidates, checks and drafts only; not global recall or calibrated editor preference.",
  }
}
