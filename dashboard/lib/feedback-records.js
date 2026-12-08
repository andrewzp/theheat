import { bindingMatches, draftIdentity, fingerprint, textHash } from "./draft-revisions.js"
import { retainedInstant } from "./retained-timestamp.js"
import { canonicalReceiptId, claimedReceiptIds } from "./retained-receipt-identity.js"

export const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
export const object = v => v && Object.getPrototypeOf(v) === Object.prototype
export const exact = (v, keys) => object(v) && Object.keys(v).length === keys.length && keys.every(k => Object.hasOwn(v, k))
const TARGET_KEYS = ["draft_id", "tweet_id", "posted_at", "text", "content_revision", "text_sha256", "evidence_sha256", "intent_id"]
const INPUT_KEYS = ["request_id", "target", "punch", "clarity", "economy", "note", "own_rating"]
// W15.3: optional human feedback on one exact draft or posted revision (copy or graphic).
// It is a separate category from automated model checks, editor edits and source evidence;
// a blank form saves nothing and missing feedback is never a negative score.
export const REVISION_TAGS = ["concise", "useful", "confusing", "incorrect"]
const REVISION_KEYS = ["request_id", "target", "subject", "tags", "note"]
const REVISION_TARGET_KEYS = ["draft_id", "status", "tweet_id", "content_revision", "text_sha256", "evidence_sha256", "graphic_sha256"]
const REVISION_STATUSES = new Set(["pending", "approved", "posted"])

export class FeedbackError extends Error {
  constructor(code, status = 503, diagnostic = null) {
    super(code); this.code = code; this.status = status
    Object.defineProperty(this, "diagnostic", {value:diagnostic})
  }
}
export const fail = (code, status, diagnostic) => { throw new FeedbackError(code, status, diagnostic) }
export function feedbackTarget(draft, state) {
  try {
    const receipt = state.publish_ledger?.[draft.event_id || draft.id]
    if (draft.status !== "posted" || draft.publish_outcome !== "confirmed" ||
        typeof draft.id !== "string" || !draft.id || typeof draft.tweet_id !== "string" || !/^[0-9]{1,30}$/.test(draft.tweet_id) ||
        typeof draft.posted_at !== "string" || !Number.isFinite(Date.parse(draft.posted_at)) ||
        typeof draft.text !== "string" || !draft.text.trim() || [...draft.text].length > 280 ||
        (draft.content_revision ?? 0) < 1 || draft.revision_conflicts?.length || !object(receipt) || receipt.phase !== "confirmed" ||
        receipt.tweet_id !== draft.tweet_id || receipt.text !== draft.text ||
        !UUID.test(receipt.intent_id) || (Object.hasOwn(receipt, "attempt_conflicts") &&
          (!Array.isArray(receipt.attempt_conflicts) || receipt.attempt_conflicts.length)) ||
        !bindingMatches(draft, receipt)) return null
    return { draft_id:draft.id, tweet_id:draft.tweet_id, posted_at:draft.posted_at, text:draft.text,
      ...draftIdentity(draft), intent_id:receipt.intent_id }
  } catch { return null }
}

export function feedbackInput(value) {
  if (!exact(value, INPUT_KEYS) || !UUID.test(value.request_id) || !exact(value.target, TARGET_KEYS) ||
      value.own_rating !== true || ![value.punch, value.clarity, value.economy].every(v => Number.isInteger(v) && v >= 1 && v <= 5) ||
      typeof value.note !== "string" || [...value.note].length > 500 ||
      Buffer.from(value.note, "utf8").toString("utf8") !== value.note) fail("invalid_feedback", 400)
  const target = value.target
  try {
    if (typeof target.draft_id !== "string" || !target.draft_id || target.draft_id.length > 200 ||
        typeof target.tweet_id !== "string" || !/^[0-9]{1,30}$/.test(target.tweet_id) ||
        typeof target.posted_at !== "string" || !Number.isFinite(Date.parse(target.posted_at)) ||
        typeof target.text !== "string" || !target.text.trim() || [...target.text].length > 280 ||
        !Number.isSafeInteger(target.content_revision) || target.content_revision < 1 ||
        target.text_sha256 !== textHash(target.text) || !/^[a-f0-9]{64}$/.test(target.evidence_sha256) ||
        !UUID.test(target.intent_id)) fail("invalid_feedback", 400)
    fingerprint(value)
  } catch { fail("invalid_feedback", 400) }
  return structuredClone(value)
}

export function revisionTarget(draft, state) {
  try {
    if (!object(draft) || typeof draft.id !== "string" || !draft.id || draft.id.length > 200 || !REVISION_STATUSES.has(draft.status) ||
        typeof draft.text !== "string" || !draft.text.trim() || draft.revision_conflicts?.length) return null
    let tweet_id = null
    if (draft.status === "posted") {
      const posted = feedbackTarget(draft, state)
      if (!posted) return null
      tweet_id = posted.tweet_id
    }
    const media = Object.hasOwn(draft, "media_attachment") && object(draft.media_attachment) ? fingerprint(draft.media_attachment) : null
    return { draft_id:draft.id, status:draft.status, tweet_id, ...draftIdentity(draft), graphic_sha256:media }
  } catch { return null }
}

export function revisionFeedbackInput(value) {
  if (!exact(value, REVISION_KEYS) || !UUID.test(value.request_id) || !exact(value.target, REVISION_TARGET_KEYS) ||
      !["copy", "graphic"].includes(value.subject) || !Array.isArray(value.tags) || !value.tags.length ||
      value.tags.length > REVISION_TAGS.length || new Set(value.tags).size !== value.tags.length ||
      !value.tags.every(tag => REVISION_TAGS.includes(tag)) || typeof value.note !== "string" || [...value.note].length > 500 ||
      Buffer.from(value.note, "utf8").toString("utf8") !== value.note) fail("invalid_feedback", 400)
  const target = value.target
  if (typeof target.draft_id !== "string" || !target.draft_id || target.draft_id.length > 200 || !REVISION_STATUSES.has(target.status) ||
      (target.status === "posted" ? typeof target.tweet_id !== "string" || !/^[0-9]{1,30}$/.test(target.tweet_id) : target.tweet_id !== null) ||
      !Number.isSafeInteger(target.content_revision) || target.content_revision < 0 ||
      !/^[a-f0-9]{64}$/.test(target.text_sha256) || !/^[a-f0-9]{64}$/.test(target.evidence_sha256) ||
      (target.graphic_sha256 !== null && !/^[a-f0-9]{64}$/.test(target.graphic_sha256)) ||
      (value.subject === "graphic" && target.graphic_sha256 === null)) fail("invalid_feedback", 400)
  return structuredClone(value)
}

export const isRevision = value => object(value) && Object.hasOwn(value, "subject")
export function recordInput(record) { return Object.fromEntries((isRevision(record) ? REVISION_KEYS : INPUT_KEYS).map(k => [k, record[k]])) }
export function feedbackRecord(value) {
  const record = structuredClone(value)
  if (isRevision(record)) {
    try { revisionFeedbackInput(recordInput(record)) } catch { fail("feedback_store_unavailable") }
    if (!exact(record, [...REVISION_KEYS, "schema_version", "kind", "category", "received_at"]) || record.schema_version !== 2 ||
        record.kind !== "dashboard_revision_feedback" || record.category !== "human_feedback" ||
        typeof record.received_at !== "string" || !Number.isFinite(Date.parse(record.received_at))) fail("feedback_store_unavailable")
    return record
  }
  try { feedbackInput(recordInput(record)) } catch { fail("feedback_store_unavailable") }
  if (!exact(record, [...INPUT_KEYS, "schema_version", "kind", "received_at"]) || record.schema_version !== 1 ||
      record.kind !== "dashboard_editorial_opinion" ||
      typeof record.received_at !== "string" || !Number.isFinite(Date.parse(record.received_at))) fail("feedback_store_unavailable")
  return record
}
/** Tag counts per exact revision; absent feedback is "none_recorded", never a low score. */
export function revisionFeedbackSummary(records) {
  const tags = Object.fromEntries(REVISION_TAGS.map(tag => [tag, 0]))
  const subjects = { copy:0, graphic:0 }
  for (const record of records) { subjects[record.subject]++; for (const tag of record.tags) tags[tag]++ }
  return { status:records.length ? "recorded" : "none_recorded", records:records.length, subjects, tags, category:"human_feedback" }
}

/** Read-only join. A saved opinion belongs to its exact revision and observation window. */
export function matchingFeedback(state, records, { through, since = null }) {
  if (!records.length) return []
  const supplied = new Map(), conflicts = new Set()
  for (const row of records) {
    if (!object(row) || typeof row.request_id !== "string" || !UUID.test(row.request_id)) continue
    try {
      const hash = fingerprint(row)
      const previous = supplied.get(row.request_id)
      if (!previous) supplied.set(row.request_id, { row, hash })
      else if (hash !== previous.hash) conflicts.add(row.request_id)
    } catch {
      conflicts.add(row.request_id)
    }
  }
  const drafts = new Map(), draftConflicts = new Set(), postClaims = new Map()
  for (const draft of Array.isArray(state.drafts) ? state.drafts : []) {
    if (!object(draft) || typeof draft.id !== "string") continue
    for (const id of claimedReceiptIds(draft)) {
      if (!postClaims.has(id)) postClaims.set(id, new Set())
      postClaims.get(id).add(draft.id)
    }
    const previous = drafts.get(draft.id)
    if (!previous) drafts.set(draft.id, draft)
    else {
      try {
        if (fingerprint(draft) !== fingerprint(previous)) draftConflicts.add(draft.id)
      } catch {
        draftConflicts.add(draft.id)
      }
    }
  }
  const receiptClaims = new Map()
  for (const receipt of object(state.publish_ledger) ? Object.values(state.publish_ledger) : []) {
    for (const id of new Set(claimedReceiptIds(receipt))) {
      receiptClaims.set(id, (receiptClaims.get(id) || 0) + 1)
    }
  }
  const matches = []
  for (const [requestId, { row }] of supplied) {
    if (conflicts.has(requestId)) continue
    try {
      const record = feedbackRecord(row)
      const target = record.target
      const draft = drafts.get(target.draft_id)
      if (!draft || draftConflicts.has(target.draft_id)) continue
      if (draft.status === "posted" && (canonicalReceiptId(draft.tweet_id) !== draft.tweet_id
          || postClaims.get(draft.tweet_id)?.size !== 1 || receiptClaims.get(draft.tweet_id) !== 1)) continue
      const current = isRevision(record) ? revisionTarget(draft, state) : feedbackTarget(draft, state)
      if (!current || fingerprint(target) !== fingerprint(current)) continue
      const at = retainedInstant(record.received_at, through)
      if (!at || (since !== null && at.microseconds < since)) continue
      const earliest = draft.status === "posted" ? draft.posted_at : draft.created_at
      if (earliest != null && !retainedInstant(earliest, at.microseconds)) continue
      matches.push({ record, at:at.microseconds })
    } catch {
      // Partial or malformed supplied evidence cannot be attributed to a revision.
    }
  }
  return matches.sort((a, b) => Number(b.at - a.at) || b.record.request_id.localeCompare(a.record.request_id))
    .map(({record}) => record)
}
