/** Read-only recorded X receipts. Never an approval, quota or live platform check. */
import { canonicalReceiptId as postId, postOutcomes, retainedInstant } from "./post-outcomes.js"

const object = value => value !== null && typeof value === "object" && !Array.isArray(value)
// Numeric spellings of one platform identity never become separate posts.
const DAY = 86_400_000n * 1000n
const SPACING_MINUTES = 120
const SPACING_MICROSECONDS = BigInt(SPACING_MINUTES) * 60_000_000n
const MAX_ROWS = 10_000

export function postingEvidence(rawState, { now = Date.now(), publicationInventoryKnown, strictObservationCutoff = false } = {}) {
  const clock = now instanceof Date ? now.getTime() : now
  if (!Number.isFinite(clock) || !Number.isFinite(new Date(clock).getTime())) throw new TypeError("Posting cadence requires a valid clock")
  const latest = BigInt(Math.floor(clock * 1000))
  const date = new Date(clock).toISOString().slice(0, 10)
  const start = BigInt(Date.parse(`${date}T00:00:00Z`)) * 1000n
  const state = object(rawState) ? rawState : {}
  // Resolve actual retained observation associations once. A supplied label or
  // caller-provided "passed" projection cannot substitute for this consumer.
  const outcomes = postOutcomes(state, { now: clock, strictObservationCutoff })
  let known = publicationInventoryKnown !== false && Array.isArray(state.drafts) && object(state.publish_ledger)
  let truncated = false
  let invalidIds = 0, visitedRows = 0
  const receipts = new Map(), seen = new WeakSet(), pending = []

  function enqueue(row, kind, path = new Set()) {
    if (pending.length + visitedRows >= MAX_ROWS) { known = false; truncated = true; return }
    pending.push({ row, kind, path })
  }
  for (const row of Array.isArray(state.drafts) ? state.drafts : []) enqueue(row, "draft")
  for (const row of object(state.publish_ledger) ? Object.values(state.publish_ledger) : []) enqueue(row, "ledger")
  while (pending.length) {
    const { row, kind, path } = pending.pop()
    visitedRows++
    if (!object(row) || path.has(row)) { known = false; continue }
    if (path.size > 32) { known = false; truncated = true; continue }
    if (seen.has(row)) continue
    seen.add(row)
    const next = new Set(path).add(row)
    if (row.published_revision != null) enqueue(row.published_revision, "ledger", next)
    if (row.attempt_conflicts != null) {
      if (!Array.isArray(row.attempt_conflicts)) known = false
      else for (const child of row.attempt_conflicts) enqueue(child, "ledger", next)
    }
    if (kind === "draft" && row.status !== "posted") continue
    if (row.tweet_id == null || row.tweet_id === "") continue
    const id = postId(row.tweet_id)
    if (!id) { invalidIds++; known = false; continue }
    // A contradictory not-sent row is not a new receipt. Its confirmed children
    // are inspected independently and cannot be erased by the parent's status.
    if (kind === "ledger" && row.phase === "not_sent") { known = false; continue }
    if (!receipts.has(id)) receipts.set(id, { times: new Map(), attempts: new Set(), confirmations: new Set(), invalid: false, noncanonical: false })
    const receipt = receipts.get(id)
    if (row.tweet_id !== id) receipt.noncanonical = true
    const modernAttempt = kind === "ledger" && (Object.hasOwn(row, "phase") || Object.hasOwn(row, "intent_id"))
    const attempt = modernAttempt ? retainedInstant(row.at, latest) : null
    if (attempt) receipt.attempts.add(attempt.microseconds.toString())
    const value = kind === "draft" ? row.posted_at
      : modernAttempt ? (row.phase === "confirmed" ? row.confirmed_at : undefined)
        : row.confirmed_at ?? row.at
    // An absent time can be supplied by another copy. An explicit bad time is
    // retained as uncertainty, never silently replaced by a later good spelling.
    if (value == null || value === "") continue
    const time = retainedInstant(value, latest)
    // A local acknowledgement must follow its own recorded send attempt.
    const inconsistentAttempt = modernAttempt && row.at != null && row.at !== ""
      && (!attempt || (time && attempt.microseconds > time.microseconds))
    if (!time || inconsistentAttempt) receipt.invalid = true
    else {
      const key = time.microseconds.toString()
      receipt.times.set(key, time)
      if (kind === "ledger" && row.confirmed_at != null) receipt.confirmations.add(key)
    }
  }

  // A recovered draft may have copied intent.at into posted_at. An independently
  // retained confirmation can support that instant; the pre-send clock cannot.
  const unconfirmedAttemptClockIds = new Set()
  for (const [id, receipt] of receipts) {
    if ([...receipt.times.keys()].some(key => receipt.attempts.has(key) && !receipt.confirmations.has(key))) {
      receipt.invalid = true
      if (!receipt.confirmations.size) unconfirmedAttemptClockIds.add(id)
    }
  }

  const platformEvidence = new Map()
  for (const post of outcomes.posts) {
    const id = postId(post.tweet_id), receipt = receipts.get(id)
    if (!receipt) continue
    if (post.receipt_identity_conflict) {
      receipt.attemptConflict = true
      continue
    }
    if (!platformEvidence.has(id)) platformEvidence.set(id, { times: new Map(), conflict: false })
    const platform = platformEvidence.get(id)
    for (const observation of post.observations) {
      if (observation.age_status === "conflict") platform.conflict = true
      if (observation.association !== "recorded" || observation.age_status !== "recorded") continue
      const time = retainedInstant(observation.platform_created_at, latest)
      if (time) platform.times.set(time.microseconds.toString(), time)
    }
  }
  for (const [id, platform] of platformEvidence) {
    const receipt = receipts.get(id)
    // Supported platform creation times describe publication, unlike local
    // acknowledgement times. They may resolve local date disagreements.
    // Disagreeing platform observations remain alternatives, never first-wins.
    if (platform.times.size) {
      receipt.times = platform.times
      receipt.invalid = false
      if (platform.times.size === 1 && !platform.conflict) unconfirmedAttemptClockIds.delete(id)
    }
    if (platform.conflict) receipt.invalid = true
  }
  // The established outcome reader binds exact stored ID spellings. Grouping
  // aliases prevents double-counting; it does not repair a missed association.
  for (const receipt of receipts.values()) if (receipt.noncanonical || receipt.attemptConflict) receipt.invalid = true

  const targetMin = 4, targetMax = 6
  function window(lower, upper = null) {
    let count = 0, unknown = 0
    for (const receipt of receipts.values()) {
      if (truncated) { unknown++; continue }
      if (receipt.invalid || !receipt.times.size) { unknown++; continue }
      const inside = [...receipt.times.values()].map(time =>
        time.microseconds >= lower && (upper === null || time.microseconds < upper))
      if (inside.every(Boolean)) count++
      else if (inside.some(Boolean)) unknown++
    }
    const complete = known && unknown === 0
    const inRange = known && count >= targetMin && count + unknown <= targetMax
    const outsideRange = count > targetMax || (complete && count < targetMin)
    return { status: complete ? "recorded" : !known && count === 0 ? "unknown" : "partial",
      minimum_count: count, uncertain_receipt_count: unknown,
      target_met: inRange ? true : outsideRange ? false : null }
  }

  const dated = [...receipts].filter(([, row]) => !truncated && !row.invalid && row.times.size === 1)
    .map(([tweet_id, row]) => ({ tweet_id, time: [...row.times.values()][0] }))
    .sort((a, b) => a.time.microseconds < b.time.microseconds ? 1 : a.time.microseconds > b.time.microseconds ? -1 : a.tweet_id.localeCompare(b.tweet_id))
  function spacing(lower, upper, count) {
    let previous = null, closest = null, exactTimes = 0
    for (const { time: { microseconds } } of dated) {
      if (upper !== null && microseconds >= upper) continue
      if (previous !== null) {
        const gap = previous - microseconds
        if (closest === null || gap < closest) closest = gap
      }
      // Credit the gap to the later receipt, even across a window boundary.
      if (microseconds < lower) break
      exactTimes++
      previous = microseconds
    }
    let boundaryUncertain = false
    if (previous !== null && (closest === null || previous - lower < closest)) {
      const threshold = closest === null ? null : previous - closest
      boundaryUncertain = [...receipts.values()].some(({ times }) => times.size > 1 &&
        [...times.values()].some(({ microseconds }) => microseconds < lower &&
          (threshold === null || microseconds > threshold)))
    }
    const complete = count.status === "recorded" && exactTimes === count.minimum_count && !boundaryUncertain
    const belowMinimum = closest !== null && closest < SPACING_MICROSECONDS
    return { status: belowMinimum ? "bunched" : !complete ? "unverified" : closest === null ? "too_few" : "spaced",
      closest_gap_minutes: closest === null ? null : Number(closest / 60_000_000n) }
  }
  const last = dated[0]
  const undated = [...receipts.values()].filter(row => truncated || row.invalid || row.times.size !== 1).length
  const at = last ? last.time.microseconds % 1000n === 0n
    ? new Date(Number(last.time.microseconds / 1000n)).toISOString() : last.time.iso : null
  const completedDays = Array.from({ length: 7 }, (_, index) => {
    const lower = start - BigInt(7 - index) * DAY
    const counts = { date_utc: new Date(Number(lower / 1000n)).toISOString().slice(0, 10), ...window(lower, lower + DAY) }
    return { counts, spacing: { date_utc: counts.date_utc, ...spacing(lower, lower + DAY, counts) } }
  })
  const last24h = window(latest - DAY)
  const cadence = { schema_version: 1, target_per_day: targetMin, target_max_per_day: targetMax,
    date_utc: date, as_of: new Date(clock).toISOString(),
    inventory_known: known, scan_truncated: truncated, retained_receipt_count: receipts.size, invalid_id_records: invalidIds,
    uncertain_time_receipts: undated, today: window(start), last_24h: last24h,
    completed_utc_days: completedDays.map(day => day.counts),
    spacing: { minimum_gap_minutes: SPACING_MINUTES, last_24h: spacing(latest - DAY, null, last24h),
      completed_utc_days: completedDays.map(day => day.spacing) },
    latest_dated_receipt: last ? { status: "recorded", tweet_id: last.tweet_id, at,
      age_hours: Number(latest - last.time.microseconds) / 3_600_000_000,
      evidence: "retained_publication_receipt", uncertain_time_receipts: undated }
      : { status: "unknown", at: null, age_hours: null, uncertain_time_receipts: undated },
    notes: ["Recorded X post IDs only; drafts, posted flags and send attempts are not posts. Supported platform creation dates take precedence; otherwise dates describe saved local confirmations. This is retained evidence, not a complete platform history or a live check.",
      "The daily goal measures volume. Missing or conflicting dates and conflicting receipt IDs stay uncertain."] }
  return { cadence, outcomes, unconfirmedAttemptClockIds }
}

export function postingCadence(rawState, options) { return postingEvidence(rawState, options).cadence }
