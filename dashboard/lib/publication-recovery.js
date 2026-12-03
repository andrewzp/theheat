// W09.4: a read-only view of the publication attempt that pauses a draft. Display only:
// hasUnresolvedPublish (draft-revisions.js) stays the authority, and no field here
// enables an action. An unknown outcome is reconciled against the platform record by
// its owner; this page never offers a retry, resend or replacement for it.
export const RECOVERY_NOTE = "Nothing on this page publishes, resends or spends for this draft. "
  + "Reconcile this attempt against the platform record first (owner action); an unknown outcome is never retried automatically."

const PHASE_TEXT = { submitted: "submitted; the platform outcome was never confirmed", unknown: "outcome unknown (an acknowledgement was lost)",
  confirmed: "confirmed for a different revision than this draft", not_sent: "recorded as not sent, with conflicting attempts" }

export function publicationAttemptLines(attempt) {
  if (!attempt) return []
  if (attempt.status === "multiple_identities") return ["Delivery evidence spans multiple saved identifiers. Reconcile the attempts before approval."]
  if (attempt.status === "legacy_marker") return ["An earlier posting marker uses an older identifier. A matching X receipt still needs verification."]
  const legacy = attempt.legacy_identity ? ["This attempt was retained under an older draft or event ID."] : []
  if (attempt.status === "unreadable") return [...legacy, "The recorded attempt is unreadable; treat its outcome as unknown."]
  const phase = attempt.legacy_identity && attempt.phase === "confirmed" ? "confirmation needs verification for this draft" : PHASE_TEXT[attempt.phase]
  return [
    ...legacy,
    `Affected attempt: ${attempt.intent_id ? `intent ${attempt.intent_id}` : "intent not recorded"}${attempt.content_revision === null ? "" : ` for version ${attempt.content_revision}`}.`,
    `State: ${phase || "unknown"}${attempt.at ? ` · recorded ${attempt.at}` : ""}.`,
    attempt.receipt === "recorded" ? "A platform receipt is recorded for that attempt." : "No platform receipt is recorded; delivery may or may not have happened.",
    ...(attempt.conflicts ? [`${attempt.conflicts} conflicting attempt record(s) also need reconciliation.`] : attempt.conflicts === null ? ["Conflicting attempt records are unreadable."] : []),
  ]
}
