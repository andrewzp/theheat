// Server-side projection for drafts held by the delivery guard.
import { publicationIdentity, recordedNoSend } from "./draft-revisions.js"

const PHASES = ["submitted", "unknown", "confirmed", "not_sent"]
const INTENT = /^[A-Za-z0-9_.:-]{1,128}$/
const ISO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$/

function attemptEvidence(row) {
  if (!row || typeof row !== "object" || Array.isArray(row) || !PHASES.includes(row.phase)) return { status: "unreadable" }
  const conflicts = Array.isArray(row.attempt_conflicts) ? row.attempt_conflicts.length : Object.hasOwn(row, "attempt_conflicts") ? null : 0
  return {
    status: "recorded", phase: row.phase === "not_sent" && (conflicts !== 0 || !recordedNoSend(row)) ? "unknown" : row.phase,
    intent_id: typeof row.intent_id === "string" && INTENT.test(row.intent_id) ? row.intent_id : null,
    at: typeof row.at === "string" && ISO.test(row.at) ? row.at : null,
    content_revision: Number.isSafeInteger(row.content_revision) && row.content_revision >= 0 ? row.content_revision : null,
    receipt: typeof row.tweet_id === "string" && row.tweet_id ? "recorded" : "none",
    conflicts,
  }
}

function settledWithoutSend(row) {
  return recordedNoSend(row)
    && (!Object.hasOwn(row, "attempt_conflicts") || (Array.isArray(row.attempt_conflicts) && row.attempt_conflicts.length === 0))
}

export function publicationAttempt(draft, state) {
  const { eventId, isAlias } = publicationIdentity(draft)
  const saved = state?.publish_ledger
  const ledger = saved && typeof saved === "object" && !Array.isArray(saved) ? saved : {}
  const row = typeof eventId === "string" && Object.hasOwn(ledger, eventId) ? ledger[eventId] : undefined
  const aliases = Object.entries(ledger).filter(([key, value]) => isAlias(key) && !settledWithoutSend(value))
  const primaryEvidence = row !== undefined && !settledWithoutSend(row)

  if (aliases.length > 1 || (aliases.length === 1 && primaryEvidence)) return { status: "multiple_identities" }
  if (aliases.length === 1) return { ...attemptEvidence(aliases[0][1]), legacy_identity: true }
  if (!primaryEvidence && Array.isArray(state?.posted_events) && state.posted_events.some(isAlias)) return { status: "legacy_marker" }
  if (row !== undefined) return attemptEvidence(row)
  return ["submitted", "unknown"].includes(draft?.publish_outcome)
    ? { status: "outcome_only", phase: draft.publish_outcome, intent_id: null, at: null, content_revision: null, receipt: "none", conflicts: 0 }
    : null
}
