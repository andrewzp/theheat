/** Read-only retained observations. No collection, attribution or billing authority. */
import { bindingMatches, draftIdentity, fingerprint, hasUnresolvedPublish, mergePassiveMaps, publicationIdentity,
  publicationObservationStatus, textHash } from "./draft-revisions.js"
import { summarizeUsageObservations, validUsageObservation } from "./usage-observations.js"

export const OUTCOME_METRICS = ["likes", "retweets", "replies", "quotes", "impressions", "bookmarks"]
const object = value => value !== null && typeof value === "object" && !Array.isArray(value)
const sha = value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value)
const postId = value => typeof value === "string" && /^[0-9]{1,30}$/.test(value)
export const canonicalReceiptId = value => postId(value) && BigInt(value) > 0n ? BigInt(value).toString() : null
const count = value => Number.isSafeInteger(value) && value >= 0 ? value : null
const nonblank = value => typeof value === "string" && value.trim().length > 0
const emptyContext = status => ({ status, type: null, source: null })

function contextKey(eventId, identity) {
  return fingerprint([eventId, identity.content_revision, identity.text_sha256, identity.evidence_sha256])
}

function retainedContexts(drafts) {
  const contexts = new Map(), pending = Array.isArray(drafts) ? [...drafts] : [], seen = new Set()
  while (pending.length) {
    const snapshot = pending.pop()
    if (!object(snapshot) || seen.has(snapshot)) continue
    seen.add(snapshot)
    if (Array.isArray(snapshot.revision_history)) pending.push(...snapshot.revision_history)
    // Ordinary text-edit history omits id/event/type. Never complete that
    // partial snapshot with today's draft fields, even when the text matches.
    if (!["id", "event_id", "type", "text", "content_revision"].every(key => Object.hasOwn(snapshot, key)) ||
        !nonblank(snapshot.id) || !nonblank(snapshot.event_id) || !nonblank(snapshot.type) ||
        (Object.hasOwn(snapshot, "revision_conflicts") &&
          (!Array.isArray(snapshot.revision_conflicts) || snapshot.revision_conflicts.length))) continue
    try {
      const identity = draftIdentity(snapshot), bundle = snapshot.review_context?.two_bot?.bundle
      const source = object(bundle) && nonblank(bundle.event_id) && nonblank(bundle.signal_kind) && bundle.event_id === snapshot.event_id
        ? { event_id: bundle.event_id, signal_kind: bundle.signal_kind, bundle_sha256: fingerprint(bundle) } : null
      contexts.set(contextKey(snapshot.event_id, identity), { type: snapshot.type, source })
    } catch { /* Malformed or incomplete evidence cannot establish context. */ }
  }
  return contexts
}

function publicationContext(rows, contexts, textConflict) {
  const identities = new Set()
  let unavailable = false
  for (const { event_id, receipt } of rows || []) {
    try {
      if (!nonblank(event_id) || receipt.phase !== "confirmed" || !nonblank(receipt.intent_id) ||
          !Number.isSafeInteger(receipt.content_revision) || receipt.content_revision < 1 ||
          !sha(receipt.text_sha256) || !sha(receipt.evidence_sha256) ||
          typeof receipt.text !== "string" || textHash(receipt.text) !== receipt.text_sha256 ||
          (Object.hasOwn(receipt, "attempt_conflicts") && !Array.isArray(receipt.attempt_conflicts))) {
        unavailable = true
        continue
      }
      identities.add(contextKey(event_id, receipt))
    } catch { unavailable = true }
  }
  if (textConflict || identities.size > 1) return emptyContext("conflict")
  if (unavailable || identities.size !== 1) return emptyContext("unknown")
  const context = contexts.get([...identities][0])
  return context ? { status: "recorded", ...context, source: context.source && { ...context.source } } : emptyContext("unknown")
}

function writerContexts(rows) {
  const values = new Map()
  let unavailable = false, conflict = false
  for (const { event_id, receipt } of rows || []) {
    if (receipt.phase !== "confirmed" || !receipt.tweet_id || !Object.hasOwn(receipt, "publication_observations")) {
      unavailable = true; continue
    }
    if (Object.hasOwn(receipt, "attempt_conflicts") && (!Array.isArray(receipt.attempt_conflicts) || receipt.attempt_conflicts.some(row => !object(row)))) unavailable = true
    const maps = Object.entries(mergePassiveMaps(receipt.publication_observations))
    if (!maps.length) unavailable = true
    if (maps.length > 1) conflict = true
    for (const [digest, payload] of maps) {
      let status = "unknown"
      try { status = publicationObservationStatus(payload, event_id, receipt) } catch { /* Unreadable evidence stays unknown. */ }
      if (status === "conflict") conflict = true
      if (status === "unknown") unavailable = true
      const previous = values.get(digest)
      const rank = { recorded: 0, unknown: 1, conflict: 2 }
      if (!previous || rank[status] > rank[previous.status]) values.set(digest, { status, payload })
    }
  }
  if (values.size > 1) conflict = true
  const status = conflict ? "conflict" : unavailable || values.size !== 1 ? "unknown" : "recorded"
  const [digest, row] = values.entries().next().value || []
  if (status !== "recorded") return { status, variants: [...values].sort(([a], [b]) => a.localeCompare(b)).map(([sha256, item]) => ({ sha256, ...item })) }
  const payload = row.payload, writer = Object.values(mergePassiveMaps(payload.writer_observations))[0]
  return { status, sha256: digest, writer_reported_angle: writer.angle_chosen,
    text_comparison: writer.text_sha256 === payload.identity.text_sha256 ? "matches" : "differs",
    retained_different_text: Object.values(payload.text_observations).some(item => item.text_sha256 !== writer.text_sha256),
    history_scope: payload.history_scope, history_unavailable: payload.history_unavailable,
    actor_status: "unknown", source_relation: "matches", variants: [{ sha256: digest, status, payload }] }
}

function instant(value, latest) {
  if (typeof value !== "string") return null
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?(Z|[+-](\d{2}):(\d{2}))$/.exec(value)
  if (!match || Number(value.slice(0, 4)) < 1 || Number(match[2]) > 23 || Number(match[3]) > 59 || Number(match[4]) > 59 || Number(match[7] || 0) > 23 || Number(match[8] || 0) > 59) return null
  const day = new Date(`${match[1]}T00:00:00Z`)
  if (!Number.isFinite(day.getTime()) || day.toISOString().slice(0, 10) !== match[1]) return null
  const parsed = Date.parse(value.replace(/\.\d+(?=Z|[+-])/, ""))
  if (!Number.isFinite(parsed)) return null
  const fraction = (match[5] || "").padEnd(6, "0")
  const microseconds = BigInt(parsed) * 1000n + BigInt(fraction)
  if (microseconds > latest) return null
  return { microseconds, iso: new Date(parsed).toISOString().replace(".000Z", `.${fraction}Z`) }
}

// The cadence projection uses the same strict, microsecond-aware retained clock.
export { instant as retainedInstant }

function draftConfirmationKind(draft, receipt, cutoff) {
  if (!object(receipt) || receipt.tweet_id !== draft.tweet_id
      || (Object.hasOwn(receipt, "event_id") && receipt.event_id !== draft.event_id)
      || (Object.hasOwn(receipt, "draft_id") && receipt.draft_id !== draft.id)
      || (Object.hasOwn(receipt, "delivery_outcome") && receipt.delivery_outcome?.status !== "confirmed")
      || [draft, receipt].some(row => ["attempt_conflicts", "revision_conflicts"].some(key =>
        Object.hasOwn(row, key) && (!Array.isArray(row[key]) || row[key].length)))) return null
  const modernBinding = [draft, receipt].some(row =>
    Object.hasOwn(row, "content_revision") || Object.hasOwn(row, "evidence_sha256"))
  const created = instant(draft.created_at || draft.posted_at, cutoff)
  if (!created || !nonblank(draft.text) || (Object.hasOwn(receipt, "text") && receipt.text !== draft.text)) return null
  if (!Object.hasOwn(receipt, "phase")) {
    // Older senders retained the X ID and attempt clock, and saved the
    // confirmation clock on the posted draft. This is not a revision binding.
    if (modernBinding || draft.publish_outcome !== "confirmed" || !nonblank(receipt.intent_id)
        || Object.hasOwn(receipt, "confirmed_at") || Object.hasOwn(receipt, "text_sha256")) return null
    const posted = instant(draft.posted_at, cutoff)
    const attempted = posted && instant(receipt.at, posted.microseconds)
    return attempted && attempted.microseconds >= created.microseconds ? "legacy" : null
  }
  if (receipt.phase !== "confirmed") return null
  const confirmed = instant(receipt.confirmed_at, cutoff)
  if (!confirmed || confirmed.microseconds < created.microseconds) return null
  if (Object.hasOwn(receipt, "at")) {
    const attempted = instant(receipt.at, confirmed.microseconds)
    if (!attempted || attempted.microseconds < created.microseconds) return null
  }
  if (modernBinding) return bindingMatches(draft, receipt) ? "exact" : null
  try { return receipt.text === draft.text && receipt.text_sha256 === textHash(draft.text) ? "exact" : null }
  catch { return null }
}

function attachedConfirmationsAgree(draft, root, cutoff) {
  let depth = 0
  for (let receipt = root?.published_revision; receipt != null; receipt = receipt.published_revision) {
    if (depth++ >= 32 || !draftConfirmationKind(draft, receipt, cutoff)) return false
  }
  return true
}

function claimsXId(root, id) {
  const pending = [root], seen = new Set()
  while (pending.length) {
    const row = pending.pop()
    if (!object(row) || seen.has(row)) continue
    seen.add(row)
    if (canonicalReceiptId(row.tweet_id) === id) return true
    if (object(row.published_revision)) pending.push(row.published_revision)
    if (Array.isArray(row.attempt_conflicts)) for (const attempt of row.attempt_conflicts) pending.push(attempt)
  }
  return false
}

/** A confirmation of a specific draft in the supplied state, not a new X lookup. */
export function retainedDraftXReceipt(draft, state, cutoff) {
  const ledger = state?.publish_ledger
  const id = canonicalReceiptId(draft?.tweet_id)
  if (cutoff == null || id === null || id !== draft.tweet_id || !object(ledger)
      || draft.status !== "posted" || ![undefined, null, "confirmed"].includes(draft.publish_outcome)) return null
  const { eventId, isAlias } = publicationIdentity(draft)
  if (!eventId || !Object.hasOwn(ledger, eventId)) return null
  const primary = ledger[eventId]
  const kind = draftConfirmationKind(draft, primary, cutoff)
  if (!kind || !attachedConfirmationsAgree(draft, draft, cutoff) || !attachedConfirmationsAgree(draft, primary, cutoff)) return null
  for (const [key, row] of Object.entries(ledger)) {
    if (key === eventId) continue
    if (isAlias(key)) {
      if (!attachedConfirmationsAgree(draft, row, cutoff)) return null
      if (draftConfirmationKind(draft, row, cutoff)) continue
      if (row?.phase !== "not_sent" || hasUnresolvedPublish(draft, { publish_ledger: { [key]: row } })) return null
    } else if (claimsXId(row, id)) return null
  }
  const anotherDraftClaimsId = Array.isArray(state.drafts) && state.drafts.some(other =>
    object(other) && publicationIdentity(other).eventId !== eventId && claimsXId(other, id))
  return anotherDraftClaimsId ? null : kind
}

function observation(raw, kind, key, tweetId, now) {
  const valid = object(raw) && (kind === "legacy" ? (!Object.hasOwn(raw, "tweet_id") || raw.tweet_id === tweetId) : (raw.schema_version === 1 && raw.tweet_id === tweetId && raw.source === "x_api.public_metrics"))
  const time = valid ? instant(kind === "legacy" ? raw.at : raw.sampled_at, now) : null
  const counts = valid && object(kind === "legacy" ? raw : raw.counts) ? (kind === "legacy" ? raw : raw.counts) : {}
  const posted = valid && kind === "sample" && raw.post_time_status === "recorded" && raw.post_time_basis === "x_api.created_at" && time !== null
    ? instant(raw.posted_at, time.microseconds) : null
  const age = posted === null ? null : Number(time.microseconds - posted.microseconds) / 1_000_000
  const ageMatches = age !== null && typeof raw.post_age_seconds === "number" && raw.post_age_seconds === age
  return {
    id: key, kind, association: valid ? "recorded" : "unusable",
    collected_at: time?.iso ?? null,
    platform_created_at: ageMatches ? posted.iso : null,
    post_age_seconds: ageMatches ? age : null,
    age_status: age !== null && !ageMatches ? "conflict" : ageMatches ? "recorded" : "unknown",
    counts: Object.fromEntries(OUTCOME_METRICS.map(field => [field, count(counts[field])])),
    conflict: false,
  }
}

/** Receipt identity and historical text are independent of today's draft text. */
// W15.6: what is still unknown about a delivered post, named rather than implied.
function evidenceNeeded(row) {
  const needed = []
  if (row.revision_status !== "recorded") needed.push("published_revision")
  if (row.publication_context?.status !== "recorded") needed.push("published_type_and_source")
  if (!row.observations.length) needed.push("metric_observation")
  else if (!row.observations.some(item => item.age_status === "recorded")) needed.push("platform_creation_time")
  return needed
}

// Optional supplied joins. Absent inputs are "not_loaded", distinct from "none recorded".
function feedbackFor(tweetId, records) {
  if (!Array.isArray(records)) return { status: "not_loaded" }
  const mine = records.filter(r => object(r) && object(r.target) && r.target.tweet_id === tweetId)
  const opinions = mine.filter(r => r.kind === "dashboard_editorial_opinion").length
  const tags = Object.fromEntries(["concise", "useful", "confusing", "incorrect"].map(tag => [tag, 0]))
  for (const r of mine) if (r.kind === "dashboard_revision_feedback" && Array.isArray(r.tags)) for (const tag of r.tags) if (Object.hasOwn(tags, tag)) tags[tag]++
  return { status: mine.length ? "recorded" : "none_recorded", editorial_opinions: opinions, revision_tags: tags, category: "human_feedback" }
}
function correctionsFor(tweetId, report) {
  if (!object(report) || !Array.isArray(report.candidates)) return { status: "not_loaded" }
  const candidates = report.candidates.filter(c => object(c) && c.tweet_id === tweetId && c.automatic_correction === false && c.deletion === false)
    .map(c => ({ claim: c.claim, kind: c.kind, uncertainty: c.uncertainty, source_retrieved_at: c.source_evidence?.retrieved_at ?? null,
      source_statement: c.source_evidence?.statement ?? null, action: "editor_review_only" }))
  const incomplete = (Array.isArray(report.incomplete) ? report.incomplete : []).filter(r => object(r) && r.tweet_id === tweetId)
    .map(r => (Array.isArray(r.needed) ? r.needed : []))
  return { status: candidates.length ? "candidates" : incomplete.length ? "evidence_needed" : "none_supplied", candidates, incomplete }
}

// The coverage class/region a delivered post was logged under, joined only by the
// receipt's exact event ID. One distinct class/region is required; the log is
// output geography, never a recall denominator or evidence of worldwide coverage.
const COVERAGE_TEXT = /^[^\u0000-\u001f]{1,80}$/
function coverageFor(eventIds, raw) {
  // The state contract defaults coverage_log to [], so absent and empty agree with
  // the dashboard's decoded read; only a malformed container is unknown.
  const log = raw === undefined ? [] : raw
  if (!Array.isArray(log)) return { status: "unknown", rows: 0 }
  const matches = log.filter(row => object(row) && eventIds.has(row.event_id))
  if (!matches.length) return { status: "not_recorded", rows: 0 }
  const readable = matches.filter(row => ["cls", "continent", "country"].every(key => typeof row[key] === "string" && COVERAGE_TEXT.test(row[key])))
  const distinct = new Map(readable.map(row => [JSON.stringify([row.cls, row.continent, row.country]), row]))
  if (readable.length !== matches.length) return { status: "unknown", rows: matches.length }
  if (distinct.size !== 1) return { status: "conflict", rows: matches.length }
  const row = [...distinct.values()][0]
  return { status: "recorded", rows: matches.length, coverage_class: row.cls, continent: row.continent, country: row.country,
    date: typeof row.date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(row.date) ? row.date : null,
    scope: "output_geography_not_recall" }
}

// Model responses attributed to a delivered post's exact receipt event (the
// attempt join written by src/two_bot/usage_ledger.py). Rows without an
// attribution, unjoined or operation-only rows are never assigned to a post.
// The window is bounded and older rows carry no attribution, so absence is
// "not_joined", not zero; token counts are usage, never a charge.
function costFor(eventIds, window) {
  const rows = object(window) && Array.isArray(window.observations) ? window.observations : null
  if (rows === null) return { status: "not_loaded", charge: "unknown" }
  const joined = rows.filter(row => validUsageObservation(row) && Object.hasOwn(row, "attribution")
    && row.attribution.status === "joined_attempt" && eventIds.has(row.attribution.event_id))
  if (!joined.length) return { status: "not_joined", charge: "unknown" }
  const stages = {}
  for (const row of joined) {
    const stage = stages[row.stage ?? "unknown"] ??= { responses: 0, usage_present: 0, providers: [] }
    stage.responses += 1
    stage.usage_present += row.usage_status === "present" ? 1 : 0
    if (!stage.providers.includes(row.provider)) stage.providers.push(row.provider)
  }
  for (const stage of Object.values(stages)) stage.providers.sort()
  return { status: "joined", responses: joined.length, attempts: new Set(joined.map(row => row.attribution.attempt)).size,
    by_stage: stages, charge: "unknown", scope: "retained_window_all_attempts_for_event",
    window_truncated: window.truncated === true }
}

function conflictingReceiptIds(receipts, drafts, clock) {
  const conflicts = new Set()
  const receiptByAttempt = new Map(), attemptsByRevision = new Map()
  for (const [tweetId, rows] of receipts) {
    const id = canonicalReceiptId(tweetId)
    if (id === null) continue
    for (const { event_id, receipt } of rows) {
      if (receipt.phase !== "confirmed" || !nonblank(event_id)
          || !Number.isSafeInteger(receipt.content_revision) || receipt.content_revision < 0
          || !sha(receipt.text_sha256) || !sha(receipt.evidence_sha256)) continue
      const revision = contextKey(event_id, receipt)
      const time = instant(receipt.at, clock)
      // A proved later attempt can reuse an intent after a known no-send.
      const attempt = time && nonblank(receipt.intent_id)
        ? fingerprint([revision, receipt.intent_id, time.microseconds.toString()]) : null
      // Legacy revision zero can prove an exact attempt, while the draft join
      // requires a positively identified revision.
      if (receipt.content_revision > 0) {
        if (!attemptsByRevision.has(revision)) attemptsByRevision.set(revision, new Map())
        const ids = attemptsByRevision.get(revision)
        if (!ids.has(id)) ids.set(id, new Set())
        if (attempt !== null) ids.get(id).add(attempt)
      }
      if (attempt === null) continue
      const earlier = receiptByAttempt.get(attempt)
      if (earlier === undefined) receiptByAttempt.set(attempt, id)
      else if (earlier !== id) {
        conflicts.add(earlier)
        conflicts.add(id)
      }
    }
  }
  for (const draft of drafts) {
    const id = canonicalReceiptId(draft?.tweet_id)
    if (id === null || draft.status !== "posted") continue
    try {
      const ids = attemptsByRevision.get(contextKey(draft.event_id || draft.id, draftIdentity(draft)))
      if (!ids) continue
      const own = ids.get(id)
      for (const [other, attempts] of ids) {
        if (other === id) continue
        const separate = own?.size && attempts.size && ![...attempts].some(attempt => own.has(attempt))
        if (separate) continue
        conflicts.add(id)
        conflicts.add(other)
      }
    } catch { /* An unreadable draft revision cannot tie two IDs together. */ }
  }
  return conflicts
}

function publicationReceiptIdentity({ event_id, receipt }) {
  const { phase, intent_id, content_revision, text_sha256, evidence_sha256 } = receipt
  if (phase !== "confirmed" || !nonblank(event_id) || !nonblank(intent_id)
      || !postId(receipt.tweet_id) || receipt.tweet_id.startsWith("0")
      || count(content_revision) === null || !sha(text_sha256) || !sha(evidence_sha256)) return null
  try {
    return fingerprint([event_id, intent_id, content_revision, text_sha256, evidence_sha256])
  } catch {
    return null
  }
}

function finalSafetyUsage(identities, repeatedTargets, window, { conflict, receipts, cutoff }) {
  const observations = window.observations.filter(row => identities.has(row.attribution?.publication_sha256))
  if (!observations.length) return { status: "not_joined", charge: "unknown" }
  if (conflict || [...identities].some(identity => repeatedTargets.has(identity))
      || observations.some(row => window.retained_conflicting_ids.includes(row.id))) {
    return { status: "conflict", charge: "unknown" }
  }
  if (identities.has(null)) return { status: "not_joined", charge: "unknown" }
  if (identities.size > 1) return { status: "conflict", charge: "unknown" }
  for (const { receipt } of receipts) {
    const confirmed = instant(receipt.confirmed_at, cutoff)
    const attempt = confirmed && instant(receipt.at, confirmed.microseconds)
    if (attempt === null || observations.some(row => instant(row.observed_at, attempt.microseconds) === null)) {
      return { status: "not_joined", charge: "unknown" }
    }
  }
  return { status: "joined", responses: observations.length, charge: "unknown", window_truncated: window.truncated }
}

export function postOutcomes(
  rawState, { now = Date.now(), feedbackRecords = null, correctionReport = null, strictObservationCutoff = false } = {},
) {
  const clock = now instanceof Date ? now.getTime() : now
  if (!Number.isFinite(clock) || !Number.isFinite(new Date(clock).getTime())) throw new TypeError("Outcome history requires a valid clock")
  const state = object(rawState) ? rawState : {}
  const reportClock = BigInt(Math.floor(clock * 1000))
  const clockMicroseconds = reportClock - (strictObservationCutoff ? 1n : 0n)
  const drafts = Array.isArray(state.drafts) ? state.drafts : []
  let inventoryKnown = Array.isArray(state.drafts) && state.drafts.every(object) && object(state.publish_ledger)
  const posts = new Map(), receipts = new Map(), contexts = retainedContexts(drafts)
  const unresolvedEvents = new Set(), receiptIdByEvent = new Map()
  const draftReceipts = []
  const ensure = id => {
    if (!posts.has(id)) posts.set(id, { hashes: new Set(), texts: new Map(), conflict: false })
    return posts.get(id)
  }
  function text(post, value) {
    if (typeof value !== "string") return
    try { post.texts.set(textHash(value), value) } catch { /* Malformed text cannot establish a revision. */ }
  }
  const pending = object(state.publish_ledger) ? Object.entries(state.publish_ledger).map(([event_id, receipt]) => ({
    event_id, receipt, missingPrimaryReceipt: !postId(receipt?.tweet_id),
  })) : []
  for (const draft of drafts) {
    if (!object(draft)) continue
    const event_id = draft.event_id || draft.id
    if (["submitted", "unknown"].includes(draft.publish_outcome)) unresolvedEvents.add(event_id)
    if (draft.tweet_id != null && draft.tweet_id !== "") draftReceipts.push([event_id, draft.tweet_id])
    if (postId(draft.tweet_id) && draft.status === "posted") ensure(draft.tweet_id)
    if (draft.published_revision != null) pending.push({ event_id, receipt: draft.published_revision,
      missingPrimaryReceipt: !postId(draft.published_revision?.tweet_id) })
  }
  const seen = new Map()
  while (pending.length) {
    const { event_id, receipt, missingPrimaryReceipt } = pending.pop()
    if (!object(receipt)) {
      inventoryKnown = false
      unresolvedEvents.add(event_id)
      continue
    }
    const hasReceiptId = postId(receipt.tweet_id)
    // A receipt-free primary cannot settle delivery with a nested alternative.
    // Track both paths if the same in-memory row appears under different roots.
    if (!seen.has(receipt)) seen.set(receipt, new Map())
    const visited = seen.get(receipt)
    if (visited.get(event_id) === true || visited.get(event_id) === missingPrimaryReceipt) continue
    const repeated = visited.has(event_id)
    visited.set(event_id, missingPrimaryReceipt)
    if (hasReceiptId && missingPrimaryReceipt) unresolvedEvents.add(event_id)
    if (Array.isArray(receipt.attempt_conflicts)) for (const child of receipt.attempt_conflicts) {
      pending.push({ event_id, receipt: child, missingPrimaryReceipt })
    } else if (receipt.attempt_conflicts != null) inventoryKnown = false
    if (repeated) continue
    const hasRecordedId = receipt.tweet_id != null && receipt.tweet_id !== ""
    const definiteNoSend = receipt.phase === "not_sent" && !hasRecordedId
    const confirmedOrLegacy = hasReceiptId && (!Object.hasOwn(receipt, "phase") || receipt.phase === "confirmed")
    if ((!definiteNoSend && !confirmedOrLegacy)
        || (Object.hasOwn(receipt, "attempt_conflicts") && !Array.isArray(receipt.attempt_conflicts))) {
      unresolvedEvents.add(event_id)
    }
    if (hasReceiptId) {
      if (receiptIdByEvent.has(event_id) && receiptIdByEvent.get(event_id) !== receipt.tweet_id) unresolvedEvents.add(event_id)
      receiptIdByEvent.set(event_id, receipt.tweet_id)
      if (!receipts.has(receipt.tweet_id)) receipts.set(receipt.tweet_id, [])
      receipts.get(receipt.tweet_id).push({ event_id, receipt })
    }
    if (hasReceiptId && receipt.phase !== "not_sent") {
      const post = ensure(receipt.tweet_id)
      if (sha(receipt.text_sha256)) post.hashes.add(receipt.text_sha256)
      text(post, receipt.text)
      if (sha(receipt.text_sha256) && typeof receipt.text === "string") {
        try { if (textHash(receipt.text) !== receipt.text_sha256) post.conflict = true } catch { post.conflict = true }
      }
    }
  }
  for (const [eventId, draftReceipt] of draftReceipts) {
    if (receiptIdByEvent.has(eventId) && receiptIdByEvent.get(eventId) !== draftReceipt) unresolvedEvents.add(eventId)
  }
  const results = []
  const disputed = conflictingReceiptIds(receipts, drafts, reportClock)
  const usageWindow = summarizeUsageObservations(state.llm_usage_observations)
  const targetsByTweet = new Map(), seenTargets = new Set(), repeatedTargets = new Set()
  for (const [tweetId, rows] of receipts) {
    const targets = new Set(rows.map(publicationReceiptIdentity))
    targetsByTweet.set(tweetId, targets)
    for (const target of targets) {
      if (target === null) continue
      if (seenTargets.has(target)) repeatedTargets.add(target)
      seenTargets.add(target)
    }
  }
  for (const [tweet_id, post] of posts) {
    const row = object(state.tweet_metrics) && object(state.tweet_metrics[tweet_id]) ? state.tweet_metrics[tweet_id] : null
    const retained = new Map()
    const postReceipts = receipts.get(tweet_id) || []
    const writerContext = writerContexts(postReceipts)
    function add(raw, kind, storageKey) {
      let key
      try { key = `${kind}:${fingerprint(raw)}` } catch { key = `${kind}:unreadable:${storageKey}` }
      if (retained.has(key)) return
      const item = observation(raw, kind, key, tweet_id, clockMicroseconds)
      // Historical reviews exclude out-of-window samples before they can
      // contribute publication identity or same-time conflict evidence.
      if (strictObservationCutoff && item.collected_at === null) return
      if (object(raw) && Object.hasOwn(raw, "publication_context_sha256")) {
        item.writer_context_status = writerContext.status === "conflict" ? "conflict"
          : item.association === "recorded" && kind === "sample" && writerContext.status === "recorded" && raw.publication_context_sha256 === writerContext.sha256 ? "recorded" : "unknown"
        item.publication_context_sha256 = sha(raw.publication_context_sha256) ? raw.publication_context_sha256 : null
      }
      retained.set(key, item)
      if (item.association === "recorded" && kind === "sample") {
        if (raw.published_revision_status === "conflict") post.conflict = true
        if (raw.published_revision_status === "recorded" && sha(raw.published_text_sha256)) post.hashes.add(raw.published_text_sha256)
      }
    }
    if (row) {
      if (object(row.samples)) for (const [key, raw] of Object.entries(row.samples)) add(raw, "sample", key)
      if (object(row.legacy_rows)) for (const [key, raw] of Object.entries(row.legacy_rows)) add(raw, "legacy", key)
      if (!Object.hasOwn(row, "samples") && !Object.hasOwn(row, "legacy_rows")) add(row, "legacy", "flat")
    }
    // Recover only text whose bytes match the retained published fingerprint.
    // No editorial metadata or authorship is inferred from the current draft.
    for (const draft of drafts) {
      if (!object(draft) || draft.tweet_id !== tweet_id) continue
      text(post, draft.text)
      for (const revision of Array.isArray(draft.revision_history) ? draft.revision_history : []) {
        if (object(revision)) text(post, revision.text)
      }
    }
    const observations = [...retained.values()].sort((a, b) =>
      (a.collected_at === null) - (b.collected_at === null) || (a.collected_at || "").localeCompare(b.collected_at || "") || a.id.localeCompare(b.id))
    const times = new Map()
    for (const item of observations) {
      if (item.collected_at !== null) times.set(item.collected_at, (times.get(item.collected_at) || 0) + 1)
    }
    for (const item of observations) item.conflict = item.collected_at !== null && times.get(item.collected_at) > 1
    const receiptConflict = disputed.has(canonicalReceiptId(tweet_id))
    const conflict = post.conflict || post.hashes.size > 1 || receiptConflict
    const hash = !conflict && post.hashes.size === 1 ? [...post.hashes][0] : null
    results.push({ tweet_id, revision_status: conflict ? "conflict" : hash ? "recorded" : "unknown",
      ...(receiptConflict ? { receipt_identity_conflict: true } : {}),
      published_text_sha256: hash, text: hash ? post.texts.get(hash) ?? null : null, observations,
      publication_context: publicationContext(postReceipts, contexts, conflict),
      writer_context: conflict ? { status: "conflict", variants: writerContext.variants } : writerContext,
      history_status: observations.length ? "retained" : row ? "unreadable_or_empty" : "not_retained",
      retained_text_versions: post.texts.size })
    const last = results.at(-1)
    last.evidence_needed = evidenceNeeded(last)
    last.feedback = feedbackFor(tweet_id, feedbackRecords)
    last.corrections = correctionsFor(tweet_id, correctionReport)
    const eventIds = new Set(postReceipts.map(row => row.event_id).filter(nonblank))
    last.generation_usage = costFor(eventIds, state.llm_usage_observations)
    last.final_safety_usage = finalSafetyUsage(targetsByTweet.get(tweet_id) || new Set(), repeatedTargets, usageWindow, {
      conflict: conflict || [...eventIds].some(eventId => unresolvedEvents.has(eventId)),
      receipts: postReceipts, cutoff: clockMicroseconds,
    })
    last.coverage = coverageFor(eventIds, state.coverage_log)
  }
  results.sort((a, b) => a.tweet_id.localeCompare(b.tweet_id))
  return { status: results.length ? "retained" : inventoryKnown ? "no_retained_receipts" : "unknown", posts: results }
}
