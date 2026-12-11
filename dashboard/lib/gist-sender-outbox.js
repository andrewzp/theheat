// P00c durable sender outbox (ROUTE-CONTRACT-v2 §5). An approval applied by the serialized
// consumer writes a `queued` entry, tied to its exact publish intent, in the SAME PATCH as the
// approval. Later steps of the same group job (and every later drain) dispatch it, record each
// outcome durably, recover definitely-unattempted or definitely-failed work, and expose (never
// blindly resend) uncertain dispatches. Dispatching a workflow is never evidence that a post is
// safe: the sender's own checks and its write-first publish-intent ledger row remain the gate.
// Entries hold ids, states and codes only — never draft text.
import { approvalIsCurrent, bindingMatches, hasUnresolvedPublish, publicationIdentity, recordedNoSend, textHash } from "./draft-revisions.js"
import { dashboardEditorialPolicy } from "./editorial-policy.js"
import { noaaReportTiming } from "./gist-media.js"
import { publicationWindowHold } from "./observation-window-hold.js"
import { c3sDailyReview } from "./c3s-daily-source-timing.js"

export const OUTBOX_MAX_ACTIVE = 50
export const OUTBOX_MAX_ATTEMPTS = 5
export const OUTBOX_TERMINAL_RETENTION_MS = 3 * 86400000
export const OUTBOX_UNSEEN_UNCERTAIN_MS = 6 * 3600000
// A run is judged only after it settled: an in-flight claim PATCH lands well within this window.
export const RUN_SETTLE_MS = 300000
// Every in-flight entry is observed each drain (active entries are bounded by OUTBOX_MAX_ACTIVE):
// run ids by one GET each, everything else from ONE shared bounded listing of bot.yml runs.
export const OUTBOX_MAX_LOOKUPS = OUTBOX_MAX_ACTIVE
export const RUN_LISTING_PAGES = 5
export const RUN_TITLE_PREFIX = "theheat-bot manual_tweet "
export const TERMINAL_STATES = new Set(["completed", "superseded", "sender_refused", "sender_finished_without_claim", "exhausted", "route_generation_changed"])
const OBSERVED_DISPATCH_STATES = new Set(["dispatching", "dispatched", "uncertain"])
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/
const X_ID = /^[1-9][0-9]{0,29}$/
const DIGEST = /^[a-f0-9]{64}$/
const RECEIPT_BINDING_FIELDS = ["content_revision", "text_sha256", "evidence_sha256"]
const MAX_ATTEMPT_ROWS = 10000
const object = value => value !== null && typeof value === "object" && !Array.isArray(value)
const recordedIntent = value => typeof value === "string" && value.length > 0 && value.trim() === value
const hasReceiptId = row => row?.tweet_id != null && row.tweet_id !== ""

export function outboxEntry({ commandId, draft, publishIntentId, activation, at }) {
  return { kind: "bot_manual_tweet", command_id: commandId, draft_id: draft.id, event_id: draft.event_id || draft.id,
    publish_intent_id: publishIntentId, route_activation: activation, state: "queued", code: null, attempts: 0,
    attempt_at: null, run_id: null, created_at: at, updated_at: at }
}

export function activeOutboxCount(outbox) {
  return Object.values(outbox || {}).filter(entry => !TERMINAL_STATES.has(entry?.state)).length
}

export function pruneOutbox(outbox, at) {
  const kept = {}
  for (const [id, entry] of Object.entries(outbox || {})) {
    const updated = Date.parse(entry?.updated_at)
    if (TERMINAL_STATES.has(entry?.state) && Number.isFinite(updated) && updated + OUTBOX_TERMINAL_RETENTION_MS < at.getTime()) continue
    kept[id] = entry
  }
  return kept
}

function onlyOtherRefusals(row, intent) {
  const pending = [row]
  let visited = 0
  while (pending.length) {
    const attempt = pending.pop()
    const conflicts = Object.hasOwn(attempt, "attempt_conflicts") ? attempt.attempt_conflicts : []
    if (++visited > MAX_ATTEMPT_ROWS || !Array.isArray(conflicts)
        || conflicts.length + pending.length + visited > MAX_ATTEMPT_ROWS) return false
    for (const child of conflicts) {
      if (!object(child) || !recordedIntent(child.intent_id) || child.intent_id === intent || !recordedNoSend(child)) return false
      pending.push(child)
    }
  }
  return true
}

function matchingReceipt(row, draft, entry) {
  if (typeof row.tweet_id !== "string" || !X_ID.test(row.tweet_id)
      || (Object.hasOwn(row, "phase") && row.phase !== "confirmed")) return false
  const bound = RECEIPT_BINDING_FIELDS.some(key => Object.hasOwn(row, key))
  if (bound) {
    try {
      if (!Number.isSafeInteger(row.content_revision) || row.content_revision < 0
          || typeof row.evidence_sha256 !== "string" || !DIGEST.test(row.evidence_sha256)
          || textHash(row.text) !== row.text_sha256) return false
    } catch { return false }
  }
  if (!draft) return true
  if ((draft.event_id || draft.id) !== entry.event_id) return false
  return bound ? bindingMatches(draft, row) : !Object.hasOwn(row, "text") || row.text === draft.text
}

function aliasesAgree(ledger, isAlias, primary, active, archived, entry) {
  const intent = entry.publish_intent_id
  const fields = [...RECEIPT_BINDING_FIELDS, "text"]
  const assertions = new Map()
  for (const row of [primary, archived]) {
    if (!object(row)) continue
    for (const key of fields) if (Object.hasOwn(row, key)) assertions.set(key, row[key])
  }
  for (const [key, row] of Object.entries(ledger)) {
    if (!isAlias(key)) continue
    if (!object(row) || !onlyOtherRefusals(row, intent)) return false
    if (recordedNoSend(row)) {
      if (!recordedIntent(row.intent_id)
          || (row.intent_id === intent && !(primary?.intent_id === intent && recordedNoSend(primary)))) return false
      continue
    }
    if (primary?.intent_id !== intent || row.tweet_id !== primary.tweet_id
        || (Object.hasOwn(row, "intent_id") && row.intent_id !== intent)
        || !matchingReceipt(row, active, entry)) return false
    // The primary may omit a legacy field. Two aliases must still agree on it.
    for (const field of fields) {
      if (!Object.hasOwn(row, field)) continue
      if (assertions.has(field) && assertions.get(field) !== row[field]) return false
      assertions.set(field, row[field])
    }
  }
  return true
}

// A durable write-first claim fences retries even when its saved evidence
// conflicts. Only a settled primary attempt can close the exact outbox intent.
export function ledgerEvidence(state, entry) {
  const held = { state: "claimed", code: "delivery_evidence_unresolved" }
  const ledger = state.publish_ledger, intent = entry.publish_intent_id
  if (Object.hasOwn(state, "publish_ledger") && !object(ledger)) return held
  if (!recordedIntent(intent)) return held
  const { eventId, isAlias } = publicationIdentity({ event_id: entry.event_id, id: entry.draft_id })
  if (!recordedIntent(eventId) || eventId !== entry.event_id) return held
  const hasPrimary = !!ledger && Object.hasOwn(ledger, eventId)
  const row = hasPrimary ? ledger[eventId] : null
  // Recovery drops the current intent but keeps the current X ID and any older
  // archive. The exact primary intent and ID distinguish the two receipts.
  const isRecoveredCurrent = draft => draft.publish_intent_id == null && hasReceiptId(draft)
    && (draft.published_revision?.intent_id == null || (draft.published_revision.intent_id !== intent
      && row?.intent_id === intent && row.tweet_id === draft.tweet_id))
  const drafts = Array.isArray(state.drafts) ? state.drafts.filter(draft =>
    draft?.id === entry.draft_id && (draft.publish_intent_id === intent || draft.published_revision?.intent_id === intent
      || isRecoveredCurrent(draft))) : []
  if (drafts.length > 1) return held
  const [draft] = drafts
  if (draft && (draft.event_id || draft.id) !== entry.event_id) return held
  const archived = draft?.published_revision?.intent_id === intent ? draft.published_revision : null
  if (archived && !onlyOtherRefusals(archived, intent)) return held
  const draftId = draft?.publish_intent_id == null || draft.publish_intent_id === intent ? draft?.tweet_id : null
  const draftHasReceipt = draftId != null && draftId !== ""
  const draftHasSendEvidence = draftHasReceipt || (archived !== null && !recordedNoSend(archived))
  const active = draft && (draft.publish_intent_id === intent || isRecoveredCurrent(draft)) ? draft : null
  if (ledger && !aliasesAgree(ledger, isAlias, row, active, archived, entry)) return held
  if (!hasPrimary) return draftHasSendEvidence ? held : null
  if (!object(row) || !recordedIntent(row.intent_id)
      || !onlyOtherRefusals(row, intent)) return held
  if (row.intent_id !== intent) return recordedNoSend(row) && !draftHasSendEvidence ? null : held
  if (recordedNoSend(row)) return draftHasSendEvidence ? held : { state: "sender_refused", code: null }
  if (row.phase === "submitted" && !hasReceiptId(row) && !draftHasSendEvidence) {
    return { state: "claimed", code: null }
  }
  if (draftHasReceipt && draftId !== row.tweet_id) return held
  if (archived && (archived.tweet_id !== row.tweet_id || !matchingReceipt(archived, null, entry)
      || [...RECEIPT_BINDING_FIELDS, "text"].some(key => Object.hasOwn(row, key)
        && Object.hasOwn(archived, key) && row[key] !== archived[key]))) return held
  return matchingReceipt(row, active, entry) ? { state: "completed", code: null } : held
}

// The exact legacy pre-dispatch check (app/api/drafts/route.js before its bot.yml dispatch).
export function dispatchEligible(state, runtimeReport, entry) {
  const draft = state.drafts?.find(candidate => candidate?.id === entry.draft_id)
  if (!draft) return null
  const policy = dashboardEditorialPolicy(state, { runtimeReport }).policy
  return draft.status === "approved" && approvalIsCurrent(draft, "manual", policy) && draft.publish_intent_id === entry.publish_intent_id
    && !hasUnresolvedPublish(draft, state) ? draft : null
}

function transition(entry, state, code, at, extra = {}) {
  return { ...entry, ...extra, state, code, updated_at: at }
}

export function manualDispatchSourceHold(draft, now = Date.now()) {
  const hold = publicationWindowHold(draft, now) ?? noaaReportTiming(draft, now)
  if (hold) return hold
  const climate = c3sDailyReview(draft, now)
  return climate.blocked ? { ...climate, code: climate.code ?? "c3s_daily_source_review_required" } : null
}

// Pure reconciliation on one fresh state read plus observed runs. Returns the next outbox and the
// entries due for a dispatch now. Due entries keep their state (queued/failed): the caller journals
// ONE entry as `dispatching` immediately before its own POST (review R4), never a batch.
export function planOutbox({ outbox, state, runtimeReport, activation, runs, at }) {
  const now = at.toISOString(), next = {}, dispatch = [], changes = []
  for (const [id, entry] of Object.entries(outbox || {})) {
    let row = entry
    if (!TERMINAL_STATES.has(row.state)) {
      if (row.route_activation !== activation) row = transition(row, "route_generation_changed", "route_generation_not_current", now)
      else {
        const evidence = ledgerEvidence(state, row)
        const draft = evidence || row.state === "claimed" ? null : dispatchEligible(state, runtimeReport, row)
        if (evidence) {
          if (evidence.state !== row.state || evidence.code !== row.code) {
            row = transition(row, evidence.state, evidence.code, now)
          }
        } else if (!draft && row.state !== "claimed" && !OBSERVED_DISPATCH_STATES.has(row.state)) {
          row = transition(row, "superseded", "approval_not_current", now)
        } else {
          // A changed approval can stop a new attempt. An earlier request may still
          // return a run or a ledger receipt and remains eligible for reconciliation.
          if (row.state === "dispatching") row = transition(row, "uncertain", "dispatch_outcome_unknown", now)
          const run = runs?.[id]
          if (["dispatched", "uncertain"].includes(row.state) && run) {
            const extra = { run_id: run.id ?? row.run_id }
            if (run.status !== "completed") { if (row.state !== "dispatched") row = transition(row, "dispatched", null, now, extra) }
            else if (run.conclusion === "cancelled") {
              // Cancelled (e.g. a replaced pending group entry) with NO sender claim: nothing was sent.
              if (at.getTime() - Date.parse(run.updated_at) >= RUN_SETTLE_MS) row = transition(row, "failed", "run_cancelled_before_claim", now, extra)
            } else row = transition(row, "sender_finished_without_claim", `run_${run.conclusion || "completed"}`, now, extra)
          } else if (row.state === "dispatched" && !run && Date.parse(row.attempt_at) + OUTBOX_UNSEEN_UNCERTAIN_MS < at.getTime()) {
            row = transition(row, "uncertain", "run_not_visible", now)
          }
          if (["queued", "failed"].includes(row.state)) {
            const sourceHold = draft ? manualDispatchSourceHold(draft, at.getTime()) : null
            if (!draft)
              row = transition(row, "superseded", "approval_not_current", now)
            else if (sourceHold)
              row = transition(row, "superseded", sourceHold.code, now)
            else if ((row.attempts ?? 0) >= OUTBOX_MAX_ATTEMPTS) row = transition(row, "exhausted", row.code, now)
            else {
              dispatch.push(id)
            }
          }
        }
      }
    }
    if (row !== entry) changes.push({ publish_intent_id: id, from: entry.state, to: row.state, code: row.code ?? null })
    next[id] = row
  }
  return { outbox: next, dispatch, changes }
}

// Entries whose GitHub run must be observed this drain (bounded).
// The journal entry written immediately before one POST. A new attempt observes only its own run.
export function startAttempt(entry, at) {
  return { ...entry, state: "dispatching", attempts: (entry.attempts ?? 0) + 1, attempt_at: at, run_id: null, updated_at: at }
}

export const MAX_DISPATCHES_PER_DRAIN = 10

export function lookupTargets(outbox) {
  return Object.entries(outbox || {}).filter(([, entry]) => OBSERVED_DISPATCH_STATES.has(entry?.state))
    .slice(0, OUTBOX_MAX_LOOKUPS).map(([id, entry]) => ({ id, entry }))
}

const runView = run => ({ id: run.id, status: run.status, conclusion: run.conclusion ?? null, updated_at: run.updated_at, created_at: run.created_at })

// The run for each target: an attempt that is still running dominates; otherwise its newest run.
export async function observeRuns(targets, { fetchImpl = globalThis.fetch, token, repo }) {
  const runs = {}
  let failed = 0
  const titled = []
  for (const { id, entry } of targets) {
    if (Number.isSafeInteger(entry.run_id)) {
      try {
        const response = await fetchImpl(`https://api.github.com/repos/${repo}/actions/runs/${entry.run_id}`, { headers: headers(token), cache: "no-store" })
        if (!response.ok) throw new Error("run lookup failed")
        runs[id] = runView(await response.json())
      } catch { failed += 1 }
    } else if (UUID.test(entry.publish_intent_id) && Number.isFinite(Date.parse(entry.attempt_at))) titled.push({ id, entry })
  }
  if (!titled.length) return { runs, failed }
  const oldest = Math.min(...titled.map(({ entry }) => Date.parse(entry.attempt_at)))
  const since = new Date(oldest - 60000).toISOString().replace(/\.\d{3}Z$/, "Z")
  const listed = []
  try {
    for (let page = 1; page <= RUN_LISTING_PAGES; page += 1) {
      const response = await fetchImpl(`https://api.github.com/repos/${repo}/actions/workflows/bot.yml/runs?event=workflow_dispatch&per_page=100&page=${page}&created=${encodeURIComponent(`>=${since}`)}`,
        { headers: headers(token), cache: "no-store" })
      if (!response.ok) throw new Error("run listing failed")
      const rows = (await response.json())?.workflow_runs
      if (!Array.isArray(rows)) throw new Error("run listing failed")
      listed.push(...rows)
      if (rows.length < 100) break
    }
  } catch { return { runs, failed: failed + titled.length } }
  for (const { id, entry } of titled) {
    const title = `${RUN_TITLE_PREFIX}${entry.publish_intent_id}`
    const after = Date.parse(entry.attempt_at) - 60000
    const matches = listed.filter(run => run?.display_title === title && !(Date.parse(run.created_at) < after))
    if (!matches.length) continue
    const live = matches.find(run => run.status !== "completed")
    runs[id] = runView(live ?? matches.sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0])
  }
  return { runs, failed }
}

function headers(token) {
  return { Accept: "application/vnd.github+json", ...(token ? { Authorization: `token ${token}` } : {}) }
}

// One bot.yml manual_tweet dispatch carrying REFERENCES only (review R2): the draft id, the publish
// intent and text_source=state. Workflow inputs are public run metadata, so the approved text never
// travels here; the sender resolves the exact bytes from the authoritative state it reads and
// re-verifies approval under this intent, the text binding, sources, the write-first claim and the
// unknown-delivery fences (src/orchestrator/posting.py run_manual_tweet). No MAC: a reference can
// only name a draft that the state already approves under that exact intent.
// 2xx accepted; 4xx (incl. 429) definitely not accepted; a thrown request or 5xx is uncertain.
export function senderDispatchInputs(draft, entry) {
  return { mode: "manual_tweet", draft_id: draft.id, publish_intent_id: entry.publish_intent_id, text_source: "state" }
}

export async function dispatchSender(draft, entry, { fetchImpl = globalThis.fetch, token, repo, now = () => new Date() }) {
  const sourceHold = manualDispatchSourceHold(draft, now().getTime())
  if (sourceHold) return { state: "superseded", code: sourceHold.code }
  let response
  try {
    response = await fetchImpl(`https://api.github.com/repos/${repo}/actions/workflows/bot.yml/dispatches`, {
      method: "POST", headers: { ...headers(token), "Content-Type": "application/json" },
      body: JSON.stringify({ ref: "main", inputs: senderDispatchInputs(draft, entry) }),
    })
  } catch { return { state: "uncertain", code: "dispatch_request_uncertain" } }
  if (response.status >= 200 && response.status < 300) {
    let runId = null
    try { const body = await response.json(); if (Number.isSafeInteger(body?.workflow_run_id)) runId = body.workflow_run_id } catch { /* 204 has no body */ }
    return { state: "dispatched", code: null, run_id: runId }
  }
  if (response.status >= 400 && response.status < 500) return { state: "failed", code: `dispatch_http_${response.status}` }
  return { state: "uncertain", code: `dispatch_http_${response.status}` }
}
