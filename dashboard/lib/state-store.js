import { decodeRuntimeReportFile, RUNTIME_REPORT_FILE } from "./runtime-report.js"
import { collectionMarker, retainedCollectionInstant, ALERT_RUN_MODES, SAVED_RUN_MODES } from "./collection-history.js"
import { localCommandRequest, previewConfigured } from "./draft-command-client.js"
import { mergeUsageObservations } from "./usage-observations.js"
import { mergePublicationControl } from "./publication-control.js"
import { mergeUsageLedgers } from "./usage-ledger.js"
import { DatabaseSync } from "node:sqlite"
import { createHash } from "node:crypto"
import { inflateSync } from "node:zlib"
import { GIST_EDIT_MAX_BYTES, assertGistEditByteLimit, parseGistDocument, stringifyGistDocument, assertGistEvidenceUnchanged, gistDraftNumericIdentity } from "./lossless-gist.js"
import { completeGistInventory, inlineGistFileText, rawGistStateReference } from "./gist-state-inventory.js"
import { STATE_DEFAULTS, METADATA_JSON_KEYS, DRAFT_RETENTION } from "./state-contract.js"
import { decisionRevision, draftIdentity, fingerprint, mergePassiveMaps, passiveComparisonValue, normalizePassiveSnapshots } from "./draft-revisions.js"
import { decideReconciliation } from "./delivery-reconciliation.js"
import { activeRouteActivation, assertDirectGistWrite, CODE_GENERATION, resultsDocumentFromFiles, routeEffective, routeRecordFromFiles, RouteError } from "./gist-write-route.js"

// Durable fields are generated from Python; this legacy dashboard-only queue
// remains readable for older local fixtures, but the Python bot no longer uses it.
const DEFAULT_STATE = { ...STATE_DEFAULTS, pending_confirmations: [] }
// Read-only provenance, returned beside state and never persisted by a writer.
function publicationInventoryKnown(raw) {
  return !!raw && typeof raw === "object" && !Array.isArray(raw)
    && Array.isArray(raw.drafts) && !!raw.publish_ledger && typeof raw.publish_ledger === "object" && !Array.isArray(raw.publish_ledger)
}

const SQLITE_SCHEMA = `
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS metadata (
  key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS posted_events (
  seq INTEGER PRIMARY KEY,
  event_id TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS pending_confirmations (
  seq INTEGER PRIMARY KEY,
  event_id TEXT NOT NULL UNIQUE,
  detected TEXT,
  source TEXT,
  city TEXT,
  state_code TEXT,
  country TEXT,
  payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_tweet_count (
  day TEXT PRIMARY KEY,
  count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS streaks (
  city TEXT PRIMARY KEY,
  consecutive_days INTEGER NOT NULL,
  last_seen TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drafts (
  draft_id TEXT PRIMARY KEY,
  seq INTEGER NOT NULL,
  event_id TEXT,
  type TEXT,
  status TEXT,
  created_at TEXT,
  approved_at TEXT,
  posted_at TEXT,
  auto_approve_at TEXT,
  approval_mode TEXT,
  payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY,
  seq INTEGER NOT NULL,
  mode TEXT,
  status TEXT,
  started_at TEXT,
  ended_at TEXT,
  source_count INTEGER,
  failure_count INTEGER,
  drafted_count INTEGER,
  payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_runs (
  run_id TEXT NOT NULL,
  seq INTEGER NOT NULL,
  source TEXT,
  status TEXT,
  duration_ms INTEGER,
  observed INTEGER,
  promoted INTEGER,
  drafted INTEGER,
  error TEXT,
  note TEXT,
  payload_json TEXT NOT NULL,
  PRIMARY KEY (run_id, seq),
  FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS errors (
  seq INTEGER PRIMARY KEY,
  source TEXT,
  ts TEXT,
  msg TEXT,
  payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS suppressions (
  supp_id TEXT PRIMARY KEY,
  seq INTEGER NOT NULL,
  ts TEXT,
  source TEXT,
  run_id TEXT,
  event_id TEXT,
  category TEXT,
  score_total INTEGER,
  threshold INTEGER,
  payload_json TEXT NOT NULL
);
`


const PYTHON_OWNED_METADATA_KEYS = METADATA_JSON_KEYS.filter((key) => key !== "suppressions")

function gistHeaders() {
  const headers = { Accept: "application/vnd.github.v3+json" }
  const githubToken = process.env.GITHUB_TOKEN || ""
  if (githubToken) headers.Authorization = `token ${githubToken}`
  return headers
}

function configuredDbPath() {
  return process.env.THEHEAT_DB_PATH || ""
}

function configuredStateBackend() {
  return (process.env.THEHEAT_STATE_BACKEND || "").trim().toLowerCase()
}

function configuredGistId() {
  return process.env.GIST_ID || ""
}

function normalizeState(state) {
  return {
    ...structuredClone(DEFAULT_STATE),
    ...(state || {}),
  }
}

function configuredBackend() {
  const stateBackend = configuredStateBackend()
  if (stateBackend && !["sqlite", "gist"].includes(stateBackend)) {
    throw new Error(`Unsupported state backend: ${stateBackend}; use gist or sqlite`)
  }
  const backend = stateBackend || (configuredDbPath() ? "sqlite" : "gist")
  if (backend === "sqlite" && !configuredDbPath()) {
    throw new Error("SQLite backend selected but THEHEAT_DB_PATH is not set")
  }
  return backend
}

function parseTimestamp(value) {
  if (!value) return 0
  // Python interprets legacy timestamps without an offset as UTC. Browser or
  // worker local time must not shift retention boundaries or revision ordering.
  const utcValue = typeof value === "string" && /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/.test(value)
    ? `${value}Z` : value
  const parsed = Date.parse(utcValue)
  return Number.isFinite(parsed) ? parsed : 0
}

function mergeOrderedUnique(current = [], incoming = [], maxItems) {
  const merged = []
  const seen = new Set()
  ;[...current, ...incoming].forEach((item) => {
    if (seen.has(item)) return
    seen.add(item)
    merged.push(item)
  })
  return typeof maxItems === "number" && merged.length > maxItems
    ? merged.slice(-maxItems)
    : merged
}

function draftStatusRank(draft) {
  return {
    posted: 4,
    approved: 3,
    rejected: 2,
    pending: 1,
  }[draft?.status] || 0
}

function draftRecencyKey(draft) {
  return [
    parseTimestamp(draft?.updated_at || draft?.posted_at || draft?.approved_at || draft?.created_at),
    draftStatusRank(draft),
  ]
}

function compareTuple(a, b) {
  if (a[0] !== b[0]) return a[0] - b[0]
  return a[1] - b[1]
}

function draftAttemptProtected(draft) {
  return Boolean(draft.publish_intent_id || draft.revision_conflicts?.length || ["submitted", "unknown"].includes(draft.publish_outcome) || (
    (draft.autoship_attempted || draft.last_publish_attempt_at)
    && !["not_sent", "confirmed"].includes(draft.publish_outcome)
  ))
}

function uniqueSnapshots(rows) {
  const byFingerprint = new Map(rows.filter((row) => row && typeof row === "object" && !Array.isArray(row))
    .map((row) => [fingerprint(row), structuredClone(row)]))
  return [...byFingerprint.keys()].sort().map((key) => byFingerprint.get(key))
}

function revisionSnapshot(draft) {
  return structuredClone(Object.fromEntries(Object.entries(draft)
    .filter(([key]) => !["revision_history", "revision_conflicts"].includes(key))))
}

function mergeDraftPair(current, incoming) {
  const currentIdentity = draftIdentity(current)
  const incomingIdentity = draftIdentity(incoming)
  const recencyDelta = compareTuple(draftRecencyKey(incoming), draftRecencyKey(current))
  const decisionDelta = decisionRevision(incoming) - decisionRevision(current)
  const incomingWins = incomingIdentity.content_revision > currentIdentity.content_revision
    || (incomingIdentity.content_revision === currentIdentity.content_revision
      && (decisionDelta > 0 || (decisionDelta === 0
        && (recencyDelta > 0 || (recencyDelta === 0 && fingerprint(incomingIdentity) >= fingerprint(currentIdentity))))))
  const [winner, loser] = incomingWins ? [incoming, current] : [current, incoming]
  const out = structuredClone(winner)
  if (Object.hasOwn(current, "writer_observations") || Object.hasOwn(incoming, "writer_observations")) {
    out.writer_observations = mergePassiveMaps(...[current, incoming].filter(row => Object.hasOwn(row, "writer_observations")).map(row => row.writer_observations))
  }
  const sameIdentity = fingerprint(currentIdentity) === fingerprint(incomingIdentity)
  const histories = [...(current.revision_history || []), ...(incoming.revision_history || [])]
  if (!sameIdentity || fingerprint(current.review_binding ?? null) !== fingerprint(incoming.review_binding ?? null)
    || fingerprint(current.approval_binding ?? null) !== fingerprint(incoming.approval_binding ?? null)) {
    histories.push(revisionSnapshot(loser))
  }
  if (histories.length) out.revision_history = uniqueSnapshots(histories)
  const winningRevision = draftIdentity(winner).content_revision
  const conflicts = [current, incoming].filter((draft) => draftIdentity(draft).content_revision === winningRevision)
    .flatMap((draft) => draft.revision_conflicts || [])
  if (!sameIdentity && currentIdentity.content_revision === incomingIdentity.content_revision) {
    conflicts.push(revisionSnapshot(current), revisionSnapshot(incoming))
  }
  if (sameIdentity && decisionRevision(current) === decisionRevision(incoming)
    && fingerprint(current.approval_binding ?? null) !== fingerprint(incoming.approval_binding ?? null)) {
    conflicts.push(revisionSnapshot(current), revisionSnapshot(incoming))
  }
  if (conflicts.length) {
    out.revision_conflicts = uniqueSnapshots(conflicts)
    delete out.approval_binding
    delete out.auto_approve_at
    delete out.autoship_on_critic_pass
  }
  if (sameIdentity && loser.tweet_id) {
    for (const key of ["tweet_id", "posted_at", "last_publish_attempt_at"]) {
      if (loser[key]) out[key] = structuredClone(loser[key])
    }
    if (winner.tweet_id != null && winner.tweet_id !== "" && winner.tweet_id !== loser.tweet_id) delete out.undated_receipt_spacing_at
    const losingClock = retainedCollectionInstant(loser.undated_receipt_spacing_at)?.microseconds ?? null
    const winningClock = retainedCollectionInstant(out.undated_receipt_spacing_at)?.microseconds ?? null
    if (losingClock !== null && (winningClock === null || losingClock > winningClock)) {
      out.undated_receipt_spacing_at = loser.undated_receipt_spacing_at
    }
    out.status = "posted"
    out.publish_outcome = "confirmed"
  } else if (!sameIdentity && (loser.tweet_id || draftAttemptProtected(loser))) {
    if (loser.tweet_id || loser.autoship_attempted || loser.last_publish_attempt_at || ["submitted", "unknown"].includes(loser.publish_outcome)) {
      out.autoship_attempted = true
      out.publish_outcome = "unknown"
      out.post_error = "Publication evidence exists for a different draft revision; reconciliation required."
      if (loser.last_publish_attempt_at) out.last_publish_attempt_at = loser.last_publish_attempt_at
    }
  } else if (sameIdentity && draftAttemptProtected(loser)) {
    const sameAttempt = loser.last_publish_attempt_at === out.last_publish_attempt_at
    if (!(sameAttempt && ["not_sent", "confirmed"].includes(out.publish_outcome))) {
      if (loser.autoship_attempted || loser.last_publish_attempt_at || ["submitted", "unknown"].includes(loser.publish_outcome)) {
        out.autoship_attempted = true
        out.publish_outcome = "unknown"
        if (loser.last_publish_attempt_at) out.last_publish_attempt_at = loser.last_publish_attempt_at
      }
    }
  }
  return out
}

function attemptRows(row) {
  // Keep opaque malformed subtrees out of receipt/phase winner selection.
  const clean = [], malformed = [], pending = [normalizePassiveSnapshots(row)]
  const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value)
  while (pending.length) {
    const attempt = pending.pop()
    if (!isObject(attempt)) {
      malformed.push({ phase: "unknown", attempt_conflicts: [structuredClone(attempt)] })
      continue
    }
    const conflicts = Object.hasOwn(attempt, "attempt_conflicts") ? attempt.attempt_conflicts : []
    if (!Array.isArray(conflicts) || conflicts.some((child) => !isObject(child))
        || (attempt.phase === "not_sent" && attempt.confirmed_at != null && attempt.confirmed_at !== "")) {
      malformed.push(structuredClone(attempt))
      continue
    }
    const containerOnly = attempt.preserved_evidence_only === true && Object.keys(attempt).length === 2
      && Object.hasOwn(attempt, "attempt_conflicts")
    if (!containerOnly) clean.push(Object.fromEntries(Object.entries(attempt).filter(([key]) => key !== "attempt_conflicts")))
    pending.push(...conflicts)
  }
  return { clean, malformed }
}

function attemptDeliveryPayload(row) {
  // Keep legacy keys/order byte-identical; passive maps never rank a send.
  return Object.fromEntries(Object.entries(row).filter(([key]) => key !== "publication_observations"))
}

function attemptRank(row) {
  return row.tweet_id ? 4 : ({ confirmed: 4, not_sent: 3, unknown: 2, submitted: 1 }[row.phase] || 0)
}

export function mergePublishLedger(base = {}, next = {}) {
  const merged = {}
  for (const eventId of [...new Set([...Object.keys(base || {}), ...Object.keys(next || {})])].sort()) {
    const attempts = new Map()
    const clean = [], malformed = []
    for (const ledger of [base, next]) {
      if (ledger && Object.hasOwn(ledger, eventId)) {
        const parts = attemptRows(ledger[eventId])
        clean.push(...parts.clean)
        malformed.push(...parts.malformed)
      }
    }
    for (const row of clean) {
      if (Object.hasOwn(row, "publication_observations")) row.publication_observations = mergePassiveMaps(row.publication_observations)
      const identity = Object.fromEntries(["intent_id", "at", "content_revision", "text_sha256", "evidence_sha256", "text"]
        .map((key) => [key, row[key] ?? null]))
      // A missing intent ID cannot prove that different phases are one call.
      const identified = typeof row.intent_id === "string" && row.intent_id.length > 0
      const key = fingerprint(identified ? identity : { unidentified_attempt: attemptDeliveryPayload(row) })
      const existing = attempts.get(key)
      if (!existing) attempts.set(key, structuredClone(row))
      else if (existing.tweet_id && row.tweet_id && existing.tweet_id !== row.tweet_id) {
        const alternateKey = fingerprint(attemptDeliveryPayload(row)), alternate = attempts.get(alternateKey)
        const combined = structuredClone(row)
        if (alternate && (Object.hasOwn(alternate, "publication_observations") || Object.hasOwn(row, "publication_observations"))) {
          combined.publication_observations = mergePassiveMaps(...[alternate, row].filter(item => Object.hasOwn(item, "publication_observations")).map(item => item.publication_observations))
        }
        attempts.set(alternateKey, combined)
      } else {
        const [winner, loser] = attemptRank(row) >= attemptRank(existing) ? [row, existing] : [existing, row]
        const combined = structuredClone({ ...loser, ...winner })
        if (Object.hasOwn(loser, "publication_observations") || Object.hasOwn(winner, "publication_observations")) {
          combined.publication_observations = mergePassiveMaps(...[loser, winner].filter(row => Object.hasOwn(row, "publication_observations")).map(row => row.publication_observations))
        }
        attempts.set(key, combined)
      }
    }
    const rows = [...attempts.values()].sort((a, b) => Number(Boolean(a.tweet_id)) - Number(Boolean(b.tweet_id))
      || parseTimestamp(a.at) - parseTimestamp(b.at) || attemptRank(a) - attemptRank(b)
      || (fingerprint(attemptDeliveryPayload(a)) < fingerprint(attemptDeliveryPayload(b)) ? -1 : fingerprint(attemptDeliveryPayload(a)) > fingerprint(attemptDeliveryPayload(b)) ? 1 : 0))
    // Preserve unreadable evidence without inventing a platform attempt.
    const primary = rows.pop() || { preserved_evidence_only: true }
    if (rows.length || malformed.length) primary.attempt_conflicts = uniqueSnapshots([...rows, ...malformed])
      .sort((a, b) => fingerprint(attemptDeliveryPayload(a)).localeCompare(fingerprint(attemptDeliveryPayload(b))))
    merged[eventId] = primary
  }
  return merged
}

// Shared policy: the cap may trim only unprotected records. Delivery intent,
// uncertainty and conflicting revisions remain available for reconciliation.
export function retainDrafts(drafts, maxItems = DRAFT_RETENTION.maxItems, { now = Date.now() } = {}) {
  const cutoff = Number(now) - DRAFT_RETENTION.rejectedDays * 86400000
  const expired = []
  let retained = drafts.filter((draft) => {
    if (draft.status === "rejected" && !draftAttemptProtected(draft) && parseTimestamp(draft.created_at) < cutoff) {
      expired.push(draft)
      return false
    }
    return true
  })
  if (!retained.length && expired.length) {
    retained = expired.sort((a, b) => parseTimestamp(a.created_at) - parseTimestamp(b.created_at))
      .slice(-DRAFT_RETENTION.rejectedGuardrailCount)
  }
  if (retained.length <= maxItems) return retained
  const protectedRow = (draft) => DRAFT_RETENTION.protectedStatuses.includes(draft.status) || draftAttemptProtected(draft)
  const protectedDrafts = retained.filter(protectedRow)
  const candidates = retained.filter((draft) => !protectedRow(draft))
  const slots = Math.max(0, maxItems - protectedDrafts.length)
  const kept = new Set([...protectedDrafts, ...(slots ? candidates.slice(-slots) : [])])
  return retained.filter((draft) => kept.has(draft))
}

export function mergeDrafts(current = [], incoming = [], maxItems = DRAFT_RETENTION.maxItems, { now = Date.now() } = {}) {
  const merged = new Map()
  const anonymous = []

  ;[...current, ...incoming].forEach((draft) => {
    const copy = normalizePassiveSnapshots(draft)
    if (!copy.id) {
      anonymous.push(copy)
      return
    }
    const existing = merged.get(copy.id)
    merged.set(copy.id, existing ? mergeDraftPair(existing, copy) : copy)
  })

  const ordered = [...merged.values(), ...anonymous].sort((a, b) => {
    const createdDelta = parseTimestamp(a.created_at || a.updated_at) - parseTimestamp(b.created_at || b.updated_at)
    if (createdDelta !== 0) return createdDelta
    return parseTimestamp(a.updated_at || a.created_at) - parseTimestamp(b.updated_at || b.created_at)
  })

  return retainDrafts(ordered, maxItems, { now })
}

function runRetentionConflict(current, incoming) {
  // Match the Python writer's rule so a dashboard save retains the conflict
  // even when its normally selected run carries only one of the two outcomes.
  const flagged = (run, key) => Object.hasOwn(run, key) && run[key] !== false
  const excluded = run => flagged(run, "configuration_only") || flagged(run, "collection_paused")
  const completed = run => ["success", "partial_failure", "failed"].includes(run.status)
  if (flagged(current, "retention_conflict") || flagged(incoming, "retention_conflict")) return true
  const exclusionsDiffer = excluded(current) !== excluded(incoming)
  if (ALERT_RUN_MODES.has(current.mode) || ALERT_RUN_MODES.has(incoming.mode)) {
    if (current.mode !== incoming.mode || exclusionsDiffer) return true
    if (current.started_at !== incoming.started_at) {
      const previousStart = retainedCollectionInstant(current.started_at)
      const incomingStart = retainedCollectionInstant(incoming.started_at)
      if (!previousStart || !incomingStart || previousStart.microseconds !== incomingStart.microseconds) return true
    }
  }
  if (!completed(current) || !completed(incoming)) return false
  if (exclusionsDiffer) return true
  const outcome = run => {
    if (!Array.isArray(run.sources)) return null
    const stages = run.sources.filter(stage => stage?.source === "synthesis_fire_drought_heat")
    return stages.length === 0 ? null
      : stages.length === 1 && stages[0].status === "success" && run.status !== "failed"
  }
  const earlier = outcome(current), later = outcome(incoming)
  return earlier !== null && later !== null && earlier !== later
}

function mergeRunHistory(current = [], incoming = [], maxItems = 20) {
  const merged = new Map()
  const anonymous = []

  ;[...current, ...incoming].forEach((run) => {
    const copy = structuredClone(run)
    if (!copy.id) {
      anonymous.push(copy)
      return
    }
    const existing = merged.get(copy.id)
    if (!existing) {
      merged.set(copy.id, copy)
      return
    }
    const existingKey = [
      parseTimestamp(existing.ended_at || existing.started_at),
      existing.sources?.length || 0,
    ]
    const candidateKey = [
      parseTimestamp(copy.ended_at || copy.started_at),
      copy.sources?.length || 0,
    ]
    let selected = compareTuple(candidateKey, existingKey) >= 0 ? copy : existing
    if (runRetentionConflict(existing, copy)) {
      const existingCollector = ALERT_RUN_MODES.has(existing.mode)
      const incomingCollector = ALERT_RUN_MODES.has(copy.mode)
      if (existingCollector !== incomingCollector) selected = existingCollector ? existing : copy
      selected.retention_conflict = true
    }
    merged.set(copy.id, selected)
  })

  const ordered = [...merged.values(), ...anonymous]
    .sort((a, b) => parseTimestamp(b.started_at || b.ended_at) - parseTimestamp(a.started_at || a.ended_at))
  const recent = ordered.slice(0, maxItems)
  if (ordered.length <= maxItems || maxItems < 2) return recent
  const now = BigInt(Date.now()) * 1000n
  let newest = null
  let uncertain = null
  let futureSkip = null
  for (const [index, run] of ordered.entries()) {
    const isAlerts = ALERT_RUN_MODES.has(run.mode)
    const start = isAlerts ? (retainedCollectionInstant(run.started_at)?.microseconds ?? null) : null
    const marker = isAlerts ? collectionMarker(run) : "skipped"
    if (!SAVED_RUN_MODES.has(run.mode) || marker === "conflict" || (isAlerts && start === null)) {
      uncertain ??= index
      continue
    }
    if (marker === "actual" && (newest === null || start > newest.start)) newest = { index, start }
    if (marker === "skipped" && start !== null && start > now
        && (futureSkip === null || start > futureSkip.start)) futureSkip = { index, start }
  }
  // Match the catch-up reader's two distinct witnesses across dashboard saves.
  const required = new Set()
  if (uncertain !== null) required.add(uncertain)
  else if (futureSkip !== null) required.add(futureSkip.index)
  if (newest !== null) required.add(newest.index)
  if ([...required].every(index => index < maxItems)) return recent
  for (let index = 0; required.size < maxItems; index++) required.add(index)
  return [...required].sort((a, b) => a - b).map(index => ordered[index])
}

function mergeErrors(current = [], incoming = [], maxItems = 50) {
  const merged = []
  const seen = new Set()
  ;[...current, ...incoming].forEach((error) => {
    const key = `${error?.source || ""}|${error?.ts || ""}|${error?.msg || ""}`
    if (seen.has(key)) return
    seen.add(key)
    merged.push(structuredClone(error))
  })
  // The Python writer retains microseconds. Sort the full list at that
  // precision before the cap discards the oldest diagnostic records.
  const errorTime = (error) => {
    const fraction = typeof error.ts === "string" ? error.ts.match(/\.(\d+)/)?.[1] : undefined
    return [parseTimestamp(error.ts), Number((fraction || "").padEnd(6, "0").slice(3, 6))]
  }
  merged.sort((a, b) => compareTuple(errorTime(a), errorTime(b)))
  let newestSizeWarning = null
  let newestSizeTime = null
  for (const error of merged) {
    if (error.source !== "state_size") continue
    const time = errorTime(error)
    if (newestSizeTime === null || compareTuple(time, newestSizeTime) > 0) {
      newestSizeWarning = error
      newestSizeTime = time
    }
  }
  return merged.filter((error) => error.source !== "state_size" || error === newestSizeWarning).slice(-maxItems)
}

function mergeSuppressions(current = [], incoming = [], maxItems = 200) {
  const merged = new Map()
  const anonymous = []
  ;[...current, ...incoming].forEach((supp) => {
    const copy = structuredClone(supp)
    if (!copy.id) {
      anonymous.push(copy)
      return
    }
    const existing = merged.get(copy.id)
    if (!existing || parseTimestamp(copy.ts) >= parseTimestamp(existing.ts)) {
      merged.set(copy.id, copy)
    }
  })
  const ordered = [...merged.values(), ...anonymous]
  ordered.sort((a, b) => parseTimestamp(a.ts) - parseTimestamp(b.ts))
  return ordered.length > maxItems ? ordered.slice(-maxItems) : ordered
}

const PACKED_BASELINE = "era5-baseline-deflate-v1"
const MAX_BASELINE_ROW_BYTES = 256 * 1024

function readBaselineRevision(row, remaining, decodedRows) {
  if (typeof row?.encoding !== "string" || !row.encoding.startsWith("era5-baseline-deflate-")) {
    return { semantic: row, bytes: 0 }
  }
  const { kind, encoding, bytes, sha256, data } = row
  if (encoding !== PACKED_BASELINE || kind !== "baseline_revision"
      || Object.keys(row).length !== 5 || !["kind", "encoding", "bytes", "sha256", "data"].every(k => Object.hasOwn(row, k))
      || !Number.isSafeInteger(bytes) || bytes < 1 || bytes > MAX_BASELINE_ROW_BYTES
      || typeof sha256 !== "string" || !/^[a-f0-9]{64}$/.test(sha256) || sha256.length !== 64
      || typeof data !== "string" || !data || data.length > 2 * MAX_BASELINE_ROW_BYTES) {
    throw new Error("Invalid packed temperature baseline envelope")
  }
  const identity = `${bytes}:${sha256}:${data}`
  if (decodedRows.has(identity)) return { semantic: decodedRows.get(identity), bytes: 0 }
  if (bytes > remaining) throw new Error("Packed temperature baseline exceeds merge budget")
  try {
    const compressed = Buffer.from(data, "base64")
    if (compressed.toString("base64") !== data) throw new Error("noncanonical encoding")
    const { buffer, engine } = inflateSync(compressed, { info: true, maxOutputLength: bytes + 1 })
    if (buffer.length !== bytes || engine.bytesWritten !== compressed.length
        || createHash("sha256").update(buffer).digest("hex") !== sha256) throw new Error("invalid compressed bytes or digest")
    const { value } = parseGistDocument(new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(buffer))
    if (value.kind !== "baseline_revision" || Object.hasOwn(value, "encoding")) throw new Error("invalid revision shape")
    JSON.stringify(value, (key, item) => {
      if (!key.isWellFormed() || (typeof item === "string" && !item.isWellFormed())) throw new Error("invalid unicode")
      return item
    })
    decodedRows.set(identity, value)
    return { semantic: value, bytes }
  } catch {
    throw new Error("Invalid packed temperature baseline payload")
  }
}

function mergeTemperatureHistory(base, incoming) {
  // Conflict suffixes are reserved reducer IDs. Canonicalize them first so
  // a generated ID never overwrites an earlier conflicting payload.
  const groups = new Map()
  const decodedRows = new Map()
  const savedRevisions = new Set()
  let remaining = GIST_EDIT_MAX_BYTES
  for (const [isSaved, source] of [[true, base ?? {}], [false, incoming ?? {}]]) {
    if (!source || typeof source !== "object" || Array.isArray(source)) {
      throw new Error("Malformed temperature revision history")
    }
    for (const [key, value] of Object.entries(source)) {
      const root = key.replace(/(?::conflict:[0-9a-f]{64})+$/, "")
      if (!groups.has(root)) groups.set(root, new Map())
      const { semantic, bytes } = readBaselineRevision(value, remaining, decodedRows)
      remaining -= bytes
      const rows = groups.get(root), id = fingerprint(semantic), existing = rows.get(id)
      // The saved representation can reflect a compaction or rollback the editor has not seen.
      const identity = `${root}:${id}`
      if (isSaved) savedRevisions.add(identity)
      else if (savedRevisions.has(identity)) continue
      if (existing?.encoding === PACKED_BASELINE && (value?.encoding !== PACKED_BASELINE || existing.data <= value.data)) continue
      rows.set(id, value)
    }
  }
  const result = {}
  // Count retained copies under distinct IDs as separate output rows.
  let outputRemaining = GIST_EDIT_MAX_BYTES
  for (const [key, rows] of groups) {
    Array.from(rows.keys()).sort().forEach((revisionId, index) => {
      const target = index === 0 ? key : `${key}:conflict:${revisionId}`
      const row = rows.get(revisionId)
      if (row?.encoding === PACKED_BASELINE) {
        outputRemaining -= row.bytes
        if (outputRemaining < 0) throw new Error("Packed temperature baseline exceeds merge budget")
      }
      Object.defineProperty(result, target, {
        value: structuredClone(row), enumerable: true, configurable: true, writable: true,
      })
    })
  }
  return result
}

function mergeDailyTweetCounts(base = {}, next = {}) {
  const merged = { ...base, ...next }
  for (const [day, previous] of Object.entries(base || {})) {
    const incoming = merged[day]
    if (Number.isSafeInteger(previous) && previous >= 0 &&
        (!Number.isSafeInteger(incoming) || incoming < previous)) merged[day] = previous
  }
  return merged
}

function mergeState(current, incoming) {
  const base = normalizeState(current)
  const next = normalizeState(incoming)
  const rawIncoming = incoming || {}
  const incomingOrBase = (key, fallback) => structuredClone(
    Object.prototype.hasOwnProperty.call(rawIncoming, key)
      ? (rawIncoming[key] ?? fallback)
      : base[key]
  )
  const pythonOwnedMetadata = Object.fromEntries(
    PYTHON_OWNED_METADATA_KEYS.map((key) => [
      key,
      structuredClone(
        Object.prototype.hasOwnProperty.call(rawIncoming, key)
          ? rawIncoming[key]
          : base[key]
      ),
    ])
  )
  // Preserve Python-owned top-level state keys that the dashboard never
  // sets but must not overwrite. Without the spread, every dashboard
  // approve/reject/edit click was rewriting state.json with only this
  // dashboard-era subset, erasing memory / record_streaks /
  // data_source_failures / ocean_sst_streak / ice_mass_* /
  // fire_complex_tiers / synthesis_*. Found 2026-05-08 via codex review.
  return normalizeState({
    ...base,
    ...next,
    // Explicit merge logic for keys the dashboard does manage:
    last_hot10: incomingOrBase("last_hot10", DEFAULT_STATE.last_hot10),
    streaks: incomingOrBase("streaks", DEFAULT_STATE.streaks),
    posted_events: mergeOrderedUnique(base.posted_events, next.posted_events, 500),
    daily_tweet_count: mergeDailyTweetCounts(base.daily_tweet_count, next.daily_tweet_count),
    pending_confirmations: incomingOrBase("pending_confirmations", DEFAULT_STATE.pending_confirmations),
    drafts: mergeDrafts(base.drafts, next.drafts),
    run_history: mergeRunHistory(base.run_history, next.run_history),
    errors: mergeErrors(base.errors, next.errors),
    suppressions: mergeSuppressions(base.suppressions, next.suppressions),
    ...pythonOwnedMetadata,
    llm_usage: Object.hasOwn(rawIncoming, "llm_usage") ? mergeUsageLedgers(base.llm_usage, rawIncoming.llm_usage) : base.llm_usage,
    llm_usage_observations: mergeUsageObservations(base.llm_usage_observations, rawIncoming.llm_usage_observations),
    publication_control: mergePublicationControl(base.publication_control, next.publication_control),
    temperature_history: mergeTemperatureHistory(base.temperature_history, rawIncoming.temperature_history),
    publish_ledger: mergePublishLedger(base.publish_ledger, rawIncoming.publish_ledger),
  })
}

async function readRawGistState(gist, file, gistId, { signal, forEdit }) {
  const raw = rawGistStateReference(gist, file, gistId)
  if (!raw) {
    throw new Error("Gist raw state metadata does not match the configured state file")
  }
  if (forEdit) assertGistEditByteLimit(raw.bytes)
  try {
    const rawDeadline = AbortSignal.timeout(30000)
    const response = await fetch(raw.url, {
      cache: "no-store", credentials: "omit", redirect: "error",
      signal: signal ? AbortSignal.any([signal, rawDeadline]) : rawDeadline,
    })
    if (response.status !== 200 || !response.body) throw new Error("Unavailable file")
    const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true })
    let size = 0
    const parts = []
    for await (const chunk of response.body) {
      size += chunk.byteLength
      if (size > raw.bytes) throw new Error("Unexpected file length")
      parts.push(decoder.decode(chunk, { stream: true }))
    }
    if (size !== raw.bytes) throw new Error("Unexpected file length")
    parts.push(decoder.decode())
    return parts.join("")
  } catch {
    throw new Error("Gist raw state could not be read as complete UTF-8")
  }
}

async function readGistState({ preserveNumbers = false, forEdit = false, includeRuntimeReport = false, includeRoute = false,
  includeResults = false, resultsWhenOversized = false, signal } = {}) {
  const gistId = configuredGistId()
  if (!gistId) {
    const state = structuredClone(DEFAULT_STATE)
    return preserveNumbers ? { state, document: parseGistDocument(JSON.stringify(state)), ...(includeRuntimeReport ? { runtimeReport: null } : {}), ...(includeRoute ? { route: null } : {}), ...(includeResults ? { results: {}, resultsDocument: { results: {}, outbox: {}, rejected: {} } } : {}) }
      : includeRuntimeReport ? { state, runtimeReport: null, publicationInventoryKnown: false } : state
  }
  const res = await fetch(`https://api.github.com/gists/${gistId}`, {
    headers: gistHeaders(),
    cache: "no-store",
    ...(signal ? { signal } : {}),
  })
  if (!res.ok) {
    const errorText = await res.text()
    throw new Error(`Failed to read state: ${res.status} ${errorText}`)
  }
  const gist = await res.json()
  if (!completeGistInventory(gist, gistId)) {
    throw new Error("Gist state file inventory is incomplete or does not match")
  }
  const stateFile = gist?.files?.["state.json"]
  if (stateFile && Object.hasOwn(stateFile, "truncated") && typeof stateFile.truncated !== "boolean") {
    throw new Error("Gist state truncation flag is invalid")
  }
  if (!stateFile) throw new Error("state.json not found in Gist")
  let content = stateFile.truncated ? null : inlineGistFileText(stateFile, "state.json")
  if (resultsWhenOversized) {
    const size = stateFile.truncated ? rawGistStateReference(gist, stateFile, gistId)?.bytes
      : content !== null ? Buffer.byteLength(content, "utf8") : 0
    if (size > GIST_EDIT_MAX_BYTES) {
      // Durable receipts share this Gist revision. Their cleanup needs no
      // state decode and cannot authorize a state edit or sender dispatch.
      return { route: routeRecordFromFiles(gist.files), resultsDocument: resultsDocumentFromFiles(gist.files) }
    }
  }
  if (stateFile.truncated) {
    content = await readRawGistState(gist, stateFile, gistId, { signal, forEdit: preserveNumbers || forEdit })
  }
  if (content === null) throw new Error("Gist inline state does not match its metadata")
  if (!content) {
    throw new Error("state.json not found in Gist")
  }
  if (preserveNumbers) {
    const document = parseGistDocument(content)
    return { state: normalizeState(structuredClone(document.value)), document,
      ...(includeRuntimeReport ? { runtimeReport: decodeRuntimeReportFile(gist?.files?.[RUNTIME_REPORT_FILE]), publicationInventoryKnown: publicationInventoryKnown(document.value) } : {}),
      // P00c: the route record and results ride the same GET; absent files are the legacy state.
      ...(includeRoute ? { route: routeRecordFromFiles(gist?.files) } : {}),
      ...(includeResults ? (() => { const resultsDocument = resultsDocumentFromFiles(gist?.files); return { results: resultsDocument.results, resultsDocument } })() : {}) }
  }
  if (forEdit && !stateFile.truncated) assertGistEditByteLimit(Buffer.byteLength(content, "utf8"))
  const raw = JSON.parse(content), state = normalizeState(raw)
  return includeRuntimeReport ? {
    state, runtimeReport: decodeRuntimeReportFile(gist?.files?.[RUNTIME_REPORT_FILE]),
    publicationInventoryKnown: publicationInventoryKnown(raw),
    editCapacity: { bytes: Buffer.byteLength(content, "utf8"), limit_bytes: GIST_EDIT_MAX_BYTES },
  } : state
}

async function writeGistState(state, document) {
  const content = stringifyGistDocument(state, document)
  await patchStateGistFiles({ "state.json": { content } })
}

// One Gist PATCH of the named files (a single commit: state plus route/result files together).
export async function patchStateGistFiles(files) {
  const gistId = configuredGistId()
  const res = await fetch(`https://api.github.com/gists/${gistId}`, {
    method: "PATCH",
    headers: { ...gistHeaders(), "Content-Type": "application/json" },
    body: JSON.stringify({ files }),
  })
  if (!res.ok) {
    const errorText = await res.text()
    throw new Error(`Failed to write state: ${res.status} ${errorText}`)
  }
}

// P00c consumer read: one GET with exact numbers, runtime report, route record and results.
export async function readStateGistSnapshot() {
  return readGistState({ preserveNumbers: true, includeRuntimeReport: true, includeRoute: true, includeResults: true })
}

export async function readStateGistResults() {
  const { route, resultsDocument } = await readGistState({ preserveNumbers: true, includeRoute: true, includeResults: true,
    resultsWhenOversized: true })
  if (route && CODE_GENERATION < route.generation) throw new RouteError("stale_writer_generation")
  return resultsDocument
}

// Model a persisted write followed by a re-read, so each queued command sees exactly the
// document (numeric spellings included) it would have seen had the previous one been PATCHed.
export function reparseGistState(state, document) {
  const content = stringifyGistDocument(state, document)
  const next = parseGistDocument(content)
  return { state: normalizeState(structuredClone(next.value)), document: next, content }
}

export function mergeDraftIntoState(state, draft) {
  const merged = mergeState(state, { drafts: [draft] })
  const index = merged.drafts.findIndex((candidate) => candidate.id === draft.id)
  const updated = normalizePassiveSnapshots(draft)
  // This path runs only after the exact observed row and ledger are checked.
  // Honor intentional status/approval revocation even within one millisecond;
  // generic snapshot rank must not undo an authorized cancel or rollback.
  if (index >= 0) {
    if (merged.drafts[index].revision_history?.length) updated.revision_history = merged.drafts[index].revision_history
    if (Object.hasOwn(merged.drafts[index], "writer_observations")) updated.writer_observations = merged.drafts[index].writer_observations
    merged.drafts[index] = updated
  } else merged.drafts.push(updated)
  return merged
}

function connectDb() {
  const db = new DatabaseSync(configuredDbPath())
  db.exec(SQLITE_SCHEMA)
  return db
}

function tableCount(db, table) {
  return db.prepare(`SELECT COUNT(*) AS count FROM ${table}`).get().count
}

function sqliteIsEmpty(db) {
  return [
    "metadata",
    "posted_events",
    "pending_confirmations",
    "daily_tweet_count",
    "streaks",
    "drafts",
    "runs",
    "errors",
    "suppressions",
  ].reduce((sum, table) => sum + tableCount(db, table), 0) === 0
}

function writeSqliteState(db, state) {
  const normalized = normalizeState(state)
  const insertPosted = db.prepare("INSERT INTO posted_events (seq, event_id) VALUES (?, ?)")
  const insertPending = db.prepare(`
    INSERT INTO pending_confirmations
    (seq, event_id, detected, source, city, state_code, country, payload_json)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
  `)
  const insertDaily = db.prepare("INSERT INTO daily_tweet_count (day, count) VALUES (?, ?)")
  const insertStreak = db.prepare("INSERT INTO streaks (city, consecutive_days, last_seen) VALUES (?, ?, ?)")
  const insertDraft = db.prepare(`
    INSERT INTO drafts
    (draft_id, seq, event_id, type, status, created_at, approved_at, posted_at, auto_approve_at, approval_mode, payload_json)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `)
  const insertRun = db.prepare(`
    INSERT INTO runs
    (run_id, seq, mode, status, started_at, ended_at, source_count, failure_count, drafted_count, payload_json)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `)
  const insertSourceRun = db.prepare(`
    INSERT INTO source_runs
    (run_id, seq, source, status, duration_ms, observed, promoted, drafted, error, note, payload_json)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `)
  const insertError = db.prepare("INSERT INTO errors (seq, source, ts, msg, payload_json) VALUES (?, ?, ?, ?, ?)")
  const insertSuppression = db.prepare(`
    INSERT INTO suppressions
    (supp_id, seq, ts, source, run_id, event_id, category, score_total, threshold, payload_json)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `)
  const insertMeta = db.prepare("INSERT INTO metadata (key, value_json) VALUES (?, ?)")

  db.exec("BEGIN")
  try {
    db.exec("DELETE FROM metadata")
    insertMeta.run("last_hot10", JSON.stringify(normalized.last_hot10 || DEFAULT_STATE.last_hot10))
    METADATA_JSON_KEYS.forEach((key) => {
      if (Object.prototype.hasOwnProperty.call(normalized, key)) {
        insertMeta.run(key, JSON.stringify(normalized[key]))
      }
    })

    db.exec("DELETE FROM posted_events")
    normalized.posted_events.forEach((eventId, index) => insertPosted.run(index, eventId))

    db.exec("DELETE FROM pending_confirmations")
    normalized.pending_confirmations.forEach((pending, index) => {
      insertPending.run(
        index,
        pending.event_id,
        pending.detected ?? null,
        pending.source ?? null,
        pending.city ?? null,
        pending.state_code ?? null,
        pending.country ?? null,
        JSON.stringify(pending)
      )
    })

    db.exec("DELETE FROM daily_tweet_count")
    Object.entries(normalized.daily_tweet_count || {}).forEach(([day, count]) => {
      insertDaily.run(day, count)
    })

    db.exec("DELETE FROM streaks")
    Object.entries(normalized.streaks || {}).forEach(([city, details]) => {
      insertStreak.run(city, details.consecutive_days ?? 0, details.last_seen ?? "")
    })

    db.exec("DELETE FROM drafts")
    normalized.drafts.forEach((draft, index) => {
      insertDraft.run(
        draft.id,
        index,
        draft.event_id ?? null,
        draft.type ?? null,
        draft.status ?? null,
        draft.created_at ?? null,
        draft.approved_at ?? null,
        draft.posted_at ?? null,
        draft.auto_approve_at ?? null,
        draft.approval_mode ?? null,
        JSON.stringify(draft)
      )
    })

    db.exec("DELETE FROM source_runs")
    db.exec("DELETE FROM runs")
    normalized.run_history.forEach((run, runIndex) => {
      insertRun.run(
        run.id,
        runIndex,
        run.mode ?? null,
        run.status ?? null,
        run.started_at ?? null,
        run.ended_at ?? null,
        run.source_count ?? (run.sources?.length || 0),
        run.failure_count ?? 0,
        run.drafted_count ?? 0,
        JSON.stringify({ ...run, sources: [] })
      )
      ;(run.sources || []).forEach((sourceRun, sourceIndex) => {
        insertSourceRun.run(
          run.id,
          sourceIndex,
          sourceRun.source ?? null,
          sourceRun.status ?? null,
          sourceRun.duration_ms ?? 0,
          sourceRun.observed ?? 0,
          sourceRun.promoted ?? 0,
          sourceRun.drafted ?? 0,
          sourceRun.error ?? null,
          sourceRun.note ?? null,
          JSON.stringify(sourceRun)
        )
      })
    })

    db.exec("DELETE FROM errors")
    normalized.errors.forEach((error, index) => {
      insertError.run(
        index,
        error.source ?? null,
        error.ts ?? null,
        error.msg ?? null,
        JSON.stringify(error)
      )
    })

    db.exec("DELETE FROM suppressions")
    normalized.suppressions.forEach((supp, index) => {
      insertSuppression.run(
        supp.id,
        index,
        supp.ts ?? null,
        supp.source ?? null,
        supp.run_id ?? null,
        supp.event_id ?? null,
        supp.category ?? null,
        Number.isFinite(supp.score_total) ? supp.score_total : null,
        Number.isFinite(supp.threshold) ? supp.threshold : null,
        JSON.stringify(supp)
      )
    })

    db.exec("COMMIT")
  } catch (error) {
    db.exec("ROLLBACK")
    throw error
  }
}

function readSqliteState(db) {
  const state = structuredClone(DEFAULT_STATE)
  const metadataKeys = new Set()
  const supportedMetadata = new Set(["last_hot10", ...METADATA_JSON_KEYS])
  const unsupported = db.prepare("SELECT key FROM metadata").all().map((row) => row.key)
    .filter((key) => !supportedMetadata.has(key))
  if (unsupported.length) {
    throw new Error(`Unsupported SQLite metadata fields: ${unsupported.sort().join(", ")}; upgrade this reader before writing`)
  }
  const lastHot10 = db.prepare("SELECT value_json FROM metadata WHERE key = 'last_hot10'").get()
  if (lastHot10?.value_json) {
    state.last_hot10 = JSON.parse(lastHot10.value_json)
  }
  for (const key of METADATA_JSON_KEYS) {
    const row = db.prepare("SELECT value_json FROM metadata WHERE key = ?").get(key)
    if (row?.value_json) {
      state[key] = JSON.parse(row.value_json)
      metadataKeys.add(key)
    }
  }

  state.posted_events = db.prepare("SELECT event_id FROM posted_events ORDER BY seq ASC").all().map((row) => row.event_id)
  state.pending_confirmations = db.prepare("SELECT payload_json FROM pending_confirmations ORDER BY seq ASC").all().map((row) => JSON.parse(row.payload_json))
  state.daily_tweet_count = Object.fromEntries(
    db.prepare("SELECT day, count FROM daily_tweet_count ORDER BY day ASC").all().map((row) => [row.day, row.count])
  )
  state.streaks = Object.fromEntries(
    db.prepare("SELECT city, consecutive_days, last_seen FROM streaks ORDER BY city ASC").all().map((row) => [
      row.city,
      { consecutive_days: row.consecutive_days, last_seen: row.last_seen },
    ])
  )
  state.drafts = db.prepare("SELECT payload_json FROM drafts ORDER BY seq ASC").all().map((row) => JSON.parse(row.payload_json))

  const runs = db.prepare("SELECT run_id, payload_json FROM runs ORDER BY seq ASC").all()
  const sourceRuns = db.prepare("SELECT run_id, payload_json FROM source_runs ORDER BY run_id ASC, seq ASC").all()
  const sourceMap = new Map()
  sourceRuns.forEach((row) => {
    const group = sourceMap.get(row.run_id) || []
    group.push(JSON.parse(row.payload_json))
    sourceMap.set(row.run_id, group)
  })
  state.run_history = runs.map((row) => {
    const payload = JSON.parse(row.payload_json)
    payload.sources = sourceMap.get(row.run_id) || payload.sources || []
    return payload
  })

  state.errors = db.prepare("SELECT payload_json FROM errors ORDER BY seq ASC").all().map((row) => JSON.parse(row.payload_json))
  const tableSuppressions = db.prepare("SELECT payload_json FROM suppressions ORDER BY seq ASC").all().map((row) => JSON.parse(row.payload_json))
  // Python writes suppressions only to metadata. A present metadata row (even
  // []) supersedes the obsolete dashboard table, preventing removed rows from
  // reappearing after a Python write. Old table-only databases still migrate.
  if (!metadataKeys.has("suppressions")) state.suppressions = tableSuppressions
  return normalizeState(state)
}

function upsertSqliteDraft(db, draftId, draft, fallbackSeq) {
  const existing = db.prepare("SELECT seq FROM drafts WHERE draft_id = ?").get(draftId)
  const seq = existing?.seq ?? fallbackSeq
  db.prepare(`
    INSERT INTO drafts
    (draft_id, seq, event_id, type, status, created_at, approved_at, posted_at, auto_approve_at, approval_mode, payload_json)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(draft_id) DO UPDATE SET
      seq = excluded.seq,
      event_id = excluded.event_id,
      type = excluded.type,
      status = excluded.status,
      created_at = excluded.created_at,
      approved_at = excluded.approved_at,
      posted_at = excluded.posted_at,
      auto_approve_at = excluded.auto_approve_at,
      approval_mode = excluded.approval_mode,
      payload_json = excluded.payload_json
  `).run(
    draft.id,
    seq,
    draft.event_id ?? null,
    draft.type ?? null,
    draft.status ?? null,
    draft.created_at ?? null,
    draft.approved_at ?? null,
    draft.posted_at ?? null,
    draft.auto_approve_at ?? null,
    draft.approval_mode ?? null,
    JSON.stringify(draft)
  )
}

async function bootstrapSqliteFromGist(db) {
  if (!configuredGistId() || sqliteIsEmpty(db) === false) return
  const gistState = await readGistState()
  writeSqliteState(db, gistState)
}

export function getStateBackend() {
  return configuredBackend()
}

export async function readStateStore(request, { forEdit = false } = {}) {
  if (previewConfigured()) return (await localCommandRequest(request, "/state")).payload.state
  if (configuredBackend() === "sqlite") {
    const db = connectDb()
    try {
      await bootstrapSqliteFromGist(db)
      return readSqliteState(db)
    } finally {
      db.close()
    }
  }
  return readGistState({ forEdit })
}

export async function readStateWithRuntimeReport(request, { signal } = {}) {
  if (previewConfigured() || configuredBackend() !== "gist") {
    return { state: await readStateStore(request), runtimeReport: null, publicationInventoryKnown: false }
  }
  return readGistState({ includeRuntimeReport: true, signal })
}

export async function writeStateStore(state) {
  if (previewConfigured()) throw new Error("Local preview requires a domain command")
  if (configuredBackend() === "sqlite") {
    const db = connectDb()
    try {
      await bootstrapSqliteFromGist(db)
      const merged = mergeState(readSqliteState(db), state)
      writeSqliteState(db, merged)
      return
    } finally {
      db.close()
    }
  }
  const latest = await readGistState({ preserveNumbers: true, includeRoute: true })
  // P00c: no production caller; in route mode this whole-state writer refuses before any PATCH.
  assertDirectGistWrite(latest.route)
  if (Object.hasOwn(state, "drafts")) assertGistEvidenceUnchanged(latest.document, state.drafts)
  const merged = mergeState(latest.state, state)
  await writeGistState(merged, latest.document)
}

export function reconciliationSnapshot(state, eventId) {
  return fingerprint({ row: state.publish_ledger?.[eventId] ?? null,
    drafts: (state.drafts || []).filter(draft => (draft?.event_id || draft?.id) === eventId) })
}

export function reconciliationNumericSnapshot({ state, document }, eventId) {
  const draft = state.drafts.find(candidate => (candidate?.event_id || candidate?.id) === eventId)
  return fingerprint({ draft: gistDraftNumericIdentity(document, draft.id),
    // Pin the complete attempt bytes as well: its numeric spellings are evidence.
    attempt: document.children.get("publish_ledger")?.children.get(eventId)?.raw ?? null })
}

// Reconcile on the actual snapshot used for persistence, never a stale patch.
// Gist still has a GET-to-PATCH race; these checks are not a transaction.
export async function reconcileDeliveryStore(request, { actor, at, routeCommand } = {}) {
  if (previewConfigured()) throw new Error("Local preview requires a domain command")
  if (configuredBackend() === "sqlite") {
    const db = connectDb()
    try {
      await bootstrapSqliteFromGist(db)
      db.exec("BEGIN IMMEDIATE")
      try {
        const state = readSqliteState(db)
        const { state: updated, result } = decideReconciliation(state, request, { actor, at })
        if (result.status === "applied") {
          db.prepare("INSERT INTO metadata (key, value_json) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json")
            .run("publish_ledger", JSON.stringify(updated.publish_ledger))
          if (request.action === "cancel") {
            const index = updated.drafts.findIndex(draft => (draft.event_id || draft.id) === request.event_id)
            upsertSqliteDraft(db, updated.drafts[index].id, updated.drafts[index], index)
          }
        }
        db.exec("COMMIT")
        return result
      } catch (error) {
        db.exec("ROLLBACK")
        throw error
      }
    } finally {
      db.close()
    }
  }
  const initial = await readGistState({ preserveNumbers: true, includeRoute: true })
  const { result: proposed } = decideReconciliation(initial.state, request, { actor, at })
  if (proposed.status !== "applied") return proposed
  const expected = reconciliationSnapshot(initial.state, request.event_id)
  const numeric = reconciliationNumericSnapshot(initial, request.event_id)
  if (routeEffective(initial.route)) {
    // P00c route mode: the serialized consumer re-runs these exact snapshot checks and the
    // same decision on its single read, then writes state + result in one PATCH.
    if (!routeCommand) throw new RouteError("direct_write_disabled_by_route")
    // P00c v2: submission only while the variable AND the record say serialized (fail closed between).
    activeRouteActivation(initial.route)
    return { status: "submitted", submitted: await routeCommand({ event_id: request.event_id, request_json: JSON.stringify(request),
      actor, at, expected_snapshot: expected, expected_numeric_sha256: sha256Hex(numeric) }, initial.route) }
  }
  const check = snapshot => {
    if (reconciliationSnapshot(snapshot.state, request.event_id) !== expected
      || reconciliationNumericSnapshot(snapshot, request.event_id) !== numeric) throw revisionConflict()
  }
  // Keep all three existing observations, binding numeric evidence from the first.
  const observed = await readGistState({ preserveNumbers: true })
  check(observed)
  const latest = await readGistState({ preserveNumbers: true, includeRoute: true })
  check(latest)
  assertDirectGistWrite(latest.route)
  // Includes cross-event receipt ownership that may have changed independently.
  const { state: updated, result } = decideReconciliation(latest.state, request, { actor, at })
  if (result.status === "applied") await writeGistState(updated, latest.document)
  return result
}

export function revisionConflict() {
  const error = new Error("This draft changed. Refresh it before applying this action.")
  error.status = 409
  error.statusCode = 409
  error.code = "revision_conflict"
  return error
}

function checkExpectedRevision(draft, expectedRevision) {
  if (expectedRevision && fingerprint({ ...draftIdentity(draft), decision_revision: decisionRevision(draft) })
    !== fingerprint({ decision_revision: 0, ...expectedRevision })) throw revisionConflict()
}

function passiveGuardPayload(value) {
  const out = structuredClone(value)
  if (!out || typeof out !== "object" || Array.isArray(out)) return out
  for (const key of ["writer_observations", "publication_observations"]) {
    if (Object.hasOwn(out, key)) out[key] = passiveComparisonValue(out[key])
  }
  const two = out.review_context?.two_bot
  if (two && typeof two === "object" && !Array.isArray(two) && Object.hasOwn(two, "accepted_writer_observation")) {
    two.accepted_writer_observation = passiveComparisonValue(two.accepted_writer_observation)
  }
  for (const key of ["revision_history", "revision_conflicts", "attempt_conflicts"]) {
    if (Array.isArray(out[key])) out[key] = out[key].map(passiveGuardPayload)
  }
  if (Object.hasOwn(out, "published_revision")) out.published_revision = passiveGuardPayload(out.published_revision)
  return out
}

export function draftMutationSnapshot(draft, state) {
  const eventId = draft.event_id || draft.id
  return fingerprint({ draft: passiveGuardPayload(draft), publish_ledger: passiveGuardPayload(state.publish_ledger?.[eventId] ?? null) })
}

// Keep the first complete raw tree and defensive state clone out of the second
// read's lifetime. The updater never receives the authoritative raw baseline.
async function prepareGistDraftUpdate(draftId, updater, expectedRevision) {
  const initial = await readGistState({ preserveNumbers: true, includeRuntimeReport: true, includeRoute: true })
  const state = initial.state
  const drafts = state.drafts || []
  const draftIndex = drafts.findIndex((draft) => draft.id === draftId)
  if (draftIndex === -1) {
    return { state, draft: null }
  }

  const draft = structuredClone(drafts[draftIndex])
  const original = structuredClone(drafts[draftIndex])
  checkExpectedRevision(draft, expectedRevision)
  const observedSnapshot = draftMutationSnapshot(draft, state)
  const nextDraft = await updater(draft, state, { runtimeReport: initial.runtimeReport })
  if (!nextDraft) {
    return { state, draft: null }
  }

  assertGistEvidenceUnchanged(initial.document, [nextDraft])
  return {
    nextDraft,
    observedSnapshot,
    observedNumericIdentity: gistDraftNumericIdentity(initial.document, draftId),
    original,
    route: initial.route,
    state,
  }
}

function sha256Hex(text) { return createHash("sha256").update(text, "utf8").digest("hex") }

// P00c: the compare-and-swap identity of a prepared update (exact revision, guarded snapshot and
// numeric digest). v2 carries NO draft content or patch: the consumer re-runs the operation itself.
export function draftCommandUpdate({ original, observedSnapshot, observedNumericIdentity }) {
  return { target: { draft_id: original.id, ...draftIdentity(original), decision_revision: decisionRevision(original) },
    update: { draft_id: original.id, expected_snapshot: observedSnapshot, expected_numeric_sha256: sha256Hex(observedNumericIdentity) } }
}

export function numericIdentitySha256(document, draftId) { return sha256Hex(gistDraftNumericIdentity(document, draftId)) }
export function reconciliationNumericSha256(snapshot, eventId) { return sha256Hex(reconciliationNumericSnapshot(snapshot, eventId)) }

export async function updateDraftStore(draftId, updater, { expectedRevision, confirmContext, routeCommand } = {}) {
  if (previewConfigured()) throw new Error("Local preview requires a domain command")
  if (configuredBackend() === "sqlite") {
    const db = connectDb()
    try {
      await bootstrapSqliteFromGist(db)
      // Lock before the read so another SQLite writer cannot invalidate the
      // authorization check between loading the row and updating it.
      db.exec("BEGIN IMMEDIATE")
      try {
        const state = readSqliteState(db)
        const drafts = state.drafts || []
        const draftIndex = drafts.findIndex((draft) => draft.id === draftId)
        if (draftIndex === -1) {
          db.exec("COMMIT")
          return { state, draft: null }
        }
        const draft = structuredClone(drafts[draftIndex])
        checkExpectedRevision(draft, expectedRevision)
        const nextDraft = await updater(draft, state, { runtimeReport: null })
        if (!nextDraft) {
          db.exec("COMMIT")
          return { state, draft: null }
        }
        if (confirmContext) await confirmContext(state, { runtimeReport: null })
        nextDraft.updated_at = new Date().toISOString()
        state.drafts[draftIndex] = nextDraft
        upsertSqliteDraft(db, draftId, nextDraft, draftIndex)
        db.exec("COMMIT")
        return { state, draft: nextDraft }
      } catch (error) {
        db.exec("ROLLBACK")
        throw error
      }
    } finally {
      db.close()
    }
  }

  const prepared = await prepareGistDraftUpdate(draftId, updater, expectedRevision)
  if (!prepared.nextDraft) return prepared
  if (routeEffective(prepared.route)) {
    // P00c route mode: never PATCH. Submit this exact decision as a compare-and-swap command;
    // the serialized consumer re-runs the snapshot, numeric and confirmation checks below.
    if (!routeCommand) throw new RouteError("direct_write_disabled_by_route")
    // P00c v2: submission only while the variable AND the record say serialized (fail closed between).
    activeRouteActivation(prepared.route)
    return { state: prepared.state, draft: null, submitted: await routeCommand([draftCommandUpdate(prepared)], prepared.route) }
  }
  const { nextDraft, observedSnapshot, observedNumericIdentity } = prepared
  nextDraft.updated_at = new Date().toISOString()
  const latest = await readGistState({ preserveNumbers: true, includeRuntimeReport: true, includeRoute: true })
  const latestState = latest.state
  const latestDraft = latestState.drafts?.find((candidate) => candidate.id === draftId)
  // Reject changes visible at the second read, including approval revocation or
  // a newly submitted platform attempt with an unchanged content revision.
  // Gist has no transaction here: the remaining GET-to-PATCH race is unchanged.
  if (!latestDraft || draftMutationSnapshot(latestDraft, latestState) !== observedSnapshot
    || observedNumericIdentity !== gistDraftNumericIdentity(latest.document, draftId)) throw revisionConflict()
  if (confirmContext) await confirmContext(latestState, { runtimeReport: latest.runtimeReport })
  assertDirectGistWrite(latest.route)
  const mergedState = mergeDraftIntoState(latestState, nextDraft)
  await writeGistState(mergedState, latest.document)
  const mergedDraft = (mergedState.drafts || []).find((candidate) => candidate.id === draftId) || nextDraft
  return { state: mergedState, draft: mergedDraft, runtimeReport: latest.runtimeReport }
}
