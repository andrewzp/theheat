import { policy, runtimeRun } from "./helpers/review-policy.js"
import test from "node:test"
import assert from "node:assert/strict"
import { buildProductHealth } from "../lib/product-health.js"
import { mergeDrafts } from "../lib/state-store.js"
import { recordHumanReview } from "./helpers/review-policy.js"

const now = Date.parse("2026-09-08T18:00:00Z")
const build = (state) => buildProductHealth({ drafts: [], publish_ledger: {}, ...state }, { now })
const post = (tweet_id, posted_at = "2026-09-07T12:00:00Z") => ({ id: `d-${tweet_id}`, status: "posted", tweet_id, posted_at })

const latestDraft = (extra = {}) => ({ id: "draft_latest", created_at: "2026-09-08T17:00:00Z",
  status: "rejected", text: "x".repeat(201), rejected_reason: "awc_source_window_elapsed",
  automatic_text_hold: "automatic_text_over_200_scalars", ...extra })

test("receipt recovery keeps the sender's spacing clock out of the publication count", () => {
  const at = "2026-09-08T17:15:00Z"
  const old = { id: "draft-recovered", event_id: "event", text: "Invented reading.", created_at: "2026-09-08T16:00:00Z" }
  for (const attemptAt of [at, undefined]) {
    const recovered = { ...old, status: "posted", publish_outcome: "confirmed", tweet_id: "12345",
      undated_receipt_spacing_at: at, last_publish_attempt_at: attemptAt, updated_at: at }
    const stale = { ...old, status: "pending", updated_at: "2026-09-08T17:30:00Z" }
    const later = { ...recovered, undated_receipt_spacing_at: "2026-09-08T17:15:00.000001Z" }
    const ledger = { event: { phase: "confirmed", intent_id: "invented-attempt", tweet_id: "12345", at: attemptAt } }
    for (const [current, incoming] of [[recovered, stale], [stale, recovered]]) {
      const drafts = mergeDrafts([current], [incoming])
      assert.equal(drafts[0].status, "posted")
      assert.equal(drafts[0].undated_receipt_spacing_at, at)
      assert.equal(drafts[0].posted_at, undefined)
      const result = build({ drafts, publish_ledger: ledger })
      assert.equal(result.metrics.receipt_backed_post_count, 1)
      assert.equal(result.metrics.undated_receipt_count, 1)
      assert.equal(result.publication_cadence.today.minimum_count, 0)
      assert.equal(result.milestones.post_confirmed.status, "unknown")
    }
    for (const [current, incoming] of [[recovered, later], [later, recovered]]) {
      const [merged] = mergeDrafts([current], [incoming])
      assert.equal(merged.undated_receipt_spacing_at, later.undated_receipt_spacing_at)
    }
  }
})

test("product health withholds a legacy repaired timestamp matching an unconfirmed modern attempt", () => {
  const at = "2026-09-08T17:15:00Z"
  const draft = post("10001", at)
  const receipt = { phase: "confirmed", intent_id: "invented-attempt", tweet_id: "10001", at }
  const result = build({ drafts: [draft], publish_ledger: { event: receipt } })
  assert.equal(result.publication_cadence.today.minimum_count, 0)
  assert.equal(result.metrics.undated_receipt_count, 1)
  assert.equal(result.metrics.eligible_post_count, 1)

  const confirmed = build({ drafts: [draft], publish_ledger: { event: { ...receipt, confirmed_at: at } } })
  assert.equal(confirmed.publication_cadence.today.minimum_count, 1)
  assert.equal(confirmed.metrics.undated_receipt_count, 0)
  assert.equal(confirmed.metrics.eligible_post_count, 1)
})

test("latest saved disposition survives rejection without exposing private draft fields or changing state", () => {
  const latest = latestDraft({ post_error: "private-secret-error", review_context: { bundle: "private-source" } })
  const state = { drafts: [{ id: "older_pending", created_at: "2026-09-08T16:00:00Z", status: "pending" }, latest] }
  const before = structuredClone(state)
  const view = build(state).latest_saved_draft
  assert.equal(view.status, "recorded")
  assert.equal(view.id, "draft_latest")
  assert.equal(view.disposition, "rejected")
  assert.equal(view.rejection, "awc_source_window_elapsed")
  assert.equal(view.text_hold, "automatic_text_over_200_scalars")
  assert.equal(view.recorded_text_hold, view.text_hold)
  assert.equal(view.automatic_schedule_recorded, false)
  assert.deepEqual(state, before)
  assert.doesNotMatch(JSON.stringify(view), /private-secret|private-source|review_context|post_error|xxxxx/)
  assert.equal(build(state).milestones.draft_created.id, "draft_latest")
})

test("latest saved disposition distinguishes recorded holds, current text, receipts and unknown reasons", () => {
  const held = build({ drafts: [latestDraft({ text: "A short complete fact.", rejected_reason: "<script>secret</script>",
    automatic_source_hold: "private-source-error" })] }).latest_saved_draft
  assert.equal(held.text_hold, null)
  assert.equal(held.recorded_text_hold, "automatic_text_over_200_scalars")
  assert.equal(held.rejection, "unclassified")
  assert.equal(held.source_hold_recorded, true)
  assert.doesNotMatch(JSON.stringify(held), /script|secret|private-source/)
  const noReceipt = build({ drafts: [latestDraft({ status: "posted", text: "Fact." })] }).latest_saved_draft
  assert.equal(noReceipt.disposition, "posted_without_receipt")
  assert.equal(build({ drafts: [latestDraft({ status: "posted", tweet_id: "123456789", text: "Fact." })] }).latest_saved_draft.disposition, "receipt_recorded")
  const futureSchedule = build({ drafts: [latestDraft({ status: "pending", auto_approve_at: "2026-09-08T19:00:00Z" })] }).latest_saved_draft
  assert.equal(futureSchedule.automatic_schedule_recorded, true)
  assert.equal(build({ drafts: [latestDraft({ text: undefined, automatic_text_hold: "private-unrecognized" })] }).latest_saved_draft.text_hold, "unknown")
})

test("latest saved disposition refuses incomplete clocks and ambiguous latest records in either order", () => {
  for (const created_at of [null, "nonsense", "2026-09-31T00:00:00Z", "2026-09-09T00:00:00Z"]) {
    assert.equal(build({ drafts: [latestDraft({ created_at })] }).latest_saved_draft.status, "unknown")
  }
  const pairs = [
    [latestDraft(), latestDraft({ id: "other_same_time" })],
    [latestDraft(), latestDraft({ status: "pending" })],
    [latestDraft(), latestDraft({ created_at: "2026-09-08T16:00:00Z", status: "pending" })],
    [latestDraft(), latestDraft({ created_at: "bad-clock" })],
    [latestDraft({ review_context: { bundle: { amount: 1 } } }), latestDraft({ review_context: { bundle: { amount: 2 } } })],
  ]
  for (const pair of pairs) for (const drafts of [pair, [...pair].reverse()]) {
    assert.equal(build({ drafts }).latest_saved_draft.status, "ambiguous")
  }
  const repeated = latestDraft()
  assert.deepEqual(build({ drafts: [repeated, structuredClone(repeated)] }).latest_saved_draft,
    build({ drafts: [repeated] }).latest_saved_draft)
})

test("latest disposition preserves unknown sends even with a receipt or a rejection, and never leaks hostile metadata", () => {
  const draft = latestDraft({ status: "posted", tweet_id: "123456789", publish_outcome: "unknown" })
  assert.equal(build({ drafts: [draft] }).latest_saved_draft.disposition, "delivery_unresolved")
  const unresolved = latestDraft({ publish_outcome: "not_sent", event_id: "event_latest" })
  assert.equal(build({ drafts: [unresolved], publish_ledger: { event_latest: { phase: "intent" } } }).latest_saved_draft.disposition,
    "delivery_unresolved")
  const malformed = latestDraft({ id: "<script>private-id</script>" })
  assert.deepEqual(build({ drafts: [malformed] }).latest_saved_draft, { status: "unknown", id: null, disposition: "unknown" })
  const unicode = build({ drafts: [latestDraft({ text: "\ud800", automatic_text_hold: "__proto__", automatic_source_hold: { secret: "private-source" } })] }).latest_saved_draft
  assert.equal(unicode.text_hold, "automatic_text_malformed_unicode")
  assert.equal(unicode.recorded_text_hold, "unclassified")
  assert.equal(unicode.source_hold_recorded, null)
  assert.doesNotMatch(JSON.stringify(unicode), /private-source|__proto__/)
  assert.equal(build({ drafts: [latestDraft({ status: "pending" })] }).latest_saved_draft.rejection, null)
  for (const drafts of [null, {}, [latestDraft(), null]]) {
    assert.equal(build({ drafts }).latest_saved_draft.status, "unknown")
  }
  const legacy = latestDraft({ status: "posted", event_id: "shared_event", text: "Later saved text." })
  assert.notEqual(build({ drafts: [legacy], publish_ledger: { shared_event: {
    phase: "posted", tweet_id: "123456789", text: "Different earlier publication.",
  } } }).latest_saved_draft.disposition, "receipt_recorded")
})

test("latest draft projects only fixed recorded sender holds, keeping unknown error content private", () => {
  for (const [post_error, code] of [
    ["Observed airport report needs fresh source review: awc_source_changed", "awc_source_changed"],
    ["Observed airport report needs fresh source review: private-key-in-error", "airport_source_recheck"],
    ["Autoship blocked: event already posted", "event_already_posted"],
    ["Auto-approval needs a current model review and revision authorization", "approval_unverified"],
    ["private-key-in-error", "unclassified"],
    [null, null],
  ]) {
    const view = build({ drafts: [latestDraft({ post_error })] }).latest_saved_draft
    assert.equal(view.send_hold, code)
    assert.doesNotMatch(JSON.stringify(view), /private-key-in-error|post_error/)
  }
})

test("conflicting metric samples and empty partial lookups do not appear recovered", () => {
  const state = { drafts: [post("one")], tweet_metrics: {
    one: { at: "2026-09-08T12:00:00Z", likes: 2, retweets: 0, replies: 0, latest_sample_conflict: true },
  } }
  assert.deepEqual(build(state).metrics.totals, { likes: null, retweets: null, replies: null })
  state.source_health = { twitter_metrics: { runs: [{ ts: "2026-09-08T12:00:00Z", status: "partial_failure", error: "No usable metric counts" }] } }
  assert.equal(build(state).metrics.status, "unavailable")
})

test("legacy state and green workflows do not imply a working product", () => {
  const result = buildProductHealth({ run_history: [{ ended_at: "2026-09-08T17:59:00Z", status: "success", sources: [{ source: "weather", status: "success" }] }] }, { now })
  assert.equal(result.generated_at, "2026-09-08T18:00:00.000Z")
  assert.equal(result.milestones.source_observed.status, "unknown")
  assert.equal(result.milestones.draft_created.status, "unknown")
  assert.equal(result.milestones.draft_reviewed.status, "unknown")
  assert.equal(result.milestones.post_confirmed.status, "unknown")
  assert.equal(result.writer.status, "unknown")
  assert.equal(result.writer.last_recorded_call_count, null)
  assert.equal(result.queue.status, "unknown")
  assert.equal(result.metrics.status, "unknown")
  assert.equal(result.queue.waiting_count, null)
  assert.equal(result.metrics.eligible_post_count, null)
  assert.deepEqual(result.metrics.totals, { likes: null, retweets: null, replies: null })
})

test("only present, valid draft and ledger collections establish an empty inventory", () => {
  for (const state of [{}, { drafts: [] }, { publish_ledger: {} }, { drafts: null, publish_ledger: {} }, { drafts: [null], publish_ledger: {} }, { drafts: [], publish_ledger: [] }, { drafts: [], publish_ledger: { malformed: null } }, { drafts: [], publish_ledger: { malformed: { tweet_id: "one", attempt_conflicts: [{ tweet_id: "two", attempt_conflicts: "invalid" }] } } }]) {
    const result = buildProductHealth(state, { now })
    assert.equal(result.queue.status, "unknown")
    assert.equal(result.queue.waiting_count, null)
    assert.equal(result.queue.unresolved_publish_count, null)
    assert.equal(result.metrics.status, "unknown")
    assert.equal(result.metrics.receipt_backed_post_count, null)
    assert.equal(result.metrics.eligible_post_count, null)
    assert.equal(result.metrics.recorded_post_count, null)
  }
  const recordedEmpty = build({})
  assert.equal(recordedEmpty.queue.status, "recorded")
  assert.equal(recordedEmpty.queue.waiting_count, 0)
  assert.equal(recordedEmpty.metrics.status, "inactive")
  assert.equal(recordedEmpty.metrics.receipt_backed_post_count, 0)
  assert.equal(recordedEmpty.metrics.eligible_post_count, 0)
})

test("latest observed source needs positive recorded observations, with its status retained", () => {
  const result = build({ source_health: {
    empty: { last_success_ts: "2026-09-08T17:00:00Z", runs: [{ ts: "2026-09-08T17:00:00Z", status: "success", observed: 0 }] },
    weather: { runs: [{ ts: "2026-09-08T12:00:00Z", status: "degraded", observed: 6 }] },
    future: { runs: [{ ts: "2026-09-09T12:00:00Z", status: "success", observed: 100 }] },
    twitter_metrics: { runs: [{ ts: "2026-09-08T17:00:00Z", status: "success", observed: 2 }] },
  } })
  assert.equal(result.milestones.source_observed.source, "weather")
  assert.equal(result.milestones.source_observed.observed, 6)
  assert.equal(result.milestones.source_observed.reported_status, "degraded")
  assert.equal(result.milestones.source_observed.age_hours, 6)
  const fallback = build({ run_history: [{ ended_at: "2026-09-08T15:00:00Z", sources: [{ source: "ocean", status: "success", observed: 2 }] }] })
  assert.equal(fallback.milestones.source_observed.timestamp_precision, "run")
  assert.equal(fallback.milestones.source_observed.source, "ocean")
})

test("registry, sender and generation counters cannot refresh weather input freshness", () => {
  const internal = ["load_cities", "manual_publish", "auto_publish_due", "twitter_metrics",
    "budget", "triage", "billing", "generation", "automatic_selection"]
  const source = { source: "awc_observed", status: "degraded", observed: 2 }
  const metadata = internal.map((name) => ({ source: name, status: "success", observed: 633 }))
  const cases = [
    { source_health: Object.fromEntries([source, ...metadata].map((row) => [row.source, { runs: [{
      ...row, ts: row.source === source.source ? "2026-09-08T12:00:00Z" : "2026-09-08T17:59:00Z",
    }] }])) },
    { run_history: [
      { ended_at: "2026-09-08T17:59:00Z", sources: metadata },
      { ended_at: "2026-09-08T12:00:00Z", sources: [source] },
    ] },
  ]
  for (const state of cases) {
    const value = build(state).milestones.source_observed
    assert.equal(value.source, "awc_observed")
    assert.equal(value.observed, 2)
    assert.equal(value.reported_status, "degraded")
    assert.equal(value.at, "2026-09-08T12:00:00.000Z")
    assert.equal(value.age_hours, 6)
  }
})

test("operational counters alone leave the source observation milestone unknown", () => {
  for (const name of ["load_cities", "manual_publish", "auto_publish_due", "generation", "automatic_selection"]) {
    const row = { source: name, status: "success", observed: 633 }
    for (const state of [
      { source_health: { [name]: { runs: [{ ...row, ts: "2026-09-08T17:59:00Z" }] } } },
      { run_history: [{ ended_at: "2026-09-08T17:59:00Z", sources: [row] }] },
    ]) assert.deepEqual(build(state).milestones.source_observed, { status: "unknown", at: null, age_hours: null })
  }
})

test("source freshness keeps genuine and unregistered legacy inputs in either telemetry order", () => {
  const row = { source: "legacy_weather_adapter", observed: 3, status: "partial_failure" }
  const sources = [row, { source: "load_cities", observed: 633, status: "success" }]
  const forward = build({ run_history: [{ ended_at: "2026-09-08T17:00:00Z", sources }] }).milestones.source_observed
  const reverse = build({ run_history: [{ ended_at: "2026-09-08T17:00:00Z", sources: [...sources].reverse() }] }).milestones.source_observed
  assert.deepEqual(forward, reverse)
  assert.equal(forward.source, row.source)
  assert.equal(forward.observed, 3)
  assert.equal(forward.reported_status, "partial_failure")
  assert.equal(forward.timestamp_precision, "run")
})

test("review milestone verifies the current binding and excludes obsolete reviews", () => {
  const current = { id: "current", text: "40°C forecast", created_at: "2026-09-01T00:00:00Z", status: "pending" }
  recordHumanReview(current)
  current.review_binding.reviewed_at = "2026-09-07T12:00:00Z"
  const obsolete = structuredClone(current)
  Object.assign(obsolete, { id: "obsolete", text: "50°C forecast", created_at: "2026-09-08T12:00:00Z" })
  obsolete.review_binding.reviewed_at = "2026-09-08T13:00:00Z"
  const result = build({ drafts: [current, obsolete], run_history: [runtimeRun("2026-09-08T17:00:00Z")] })
  assert.equal(result.milestones.draft_created.id, "obsolete")
  assert.equal(result.milestones.draft_reviewed.id, "current")
  assert.equal(result.milestones.draft_reviewed.review_kind, "human")
})

test("billing failure remains visible despite green workflow and same-day writer calls", () => {
  const state = {
    llm_usage: { "2026-09-08": { "writer|claude-sonnet-4-6": { calls: 3 }, "critic|another-model": { calls: 50 } } },
    suppressions: [{ ts: "2026-09-08T10:00:00Z", stage: "budget_exhausted", reasons: ["anthropic writer: credit balance is too low"] }],
    run_history: [{ ended_at: "2026-09-08T17:00:00Z", status: "success", sources: [] }],
  }
  const result = build(state)
  assert.equal(result.writer.status, "failed")
  assert.equal(result.writer.last_recorded_call_count, 3)
  assert.deepEqual(result.writer.models, ["claude-sonnet-4-6"])
  assert.equal(result.writer.last_failure.stage, "budget_exhausted")
  state.suppressions[0].ts = "2026-09-07T10:00:00Z"
  assert.equal(build(state).writer.status, "calls_recorded")
  assert.equal(build(state).writer.last_failure.stage, "budget_exhausted")
})

test("missing, corrupt and future writer counters cannot become successful calls", () => {
  for (const calls of [undefined, "1", -1, 1.5, true, Infinity]) {
    assert.equal(build({ llm_usage: { "2026-09-08": { "writer|model": { calls } } } }).writer.status, "unknown")
  }
  assert.equal(build({ llm_usage: { "2026-02-31": { "writer|model": { calls: 1 } }, "2026-09-09": { "writer|model": { calls: 2 } } } }).writer.status, "unknown")
  assert.equal(build({ suppressions: [{ ts: "invalid", stage: "budget_exhausted" }] }).writer.status, "failed")
})

test("an undated writer error cannot disappear behind older failures and newer call counts", () => {
  const result = build({
    llm_usage: { "2026-09-08": { "writer|model": { calls: 1 } } },
    suppressions: [
      { ts: "2026-09-07T12:00:00Z", stage: "pipeline_error", reasons: ["older error"] },
      { ts: "invalid", stage: "budget_exhausted", reasons: ["undated credit failure"] },
    ],
  })
  assert.equal(result.writer.status, "failed")
  assert.equal(result.writer.last_failure.at, null)
  assert.deepEqual(result.writer.last_failure.reasons, ["undated credit failure"])
})

test("old receipt-backed posts mean metrics are inactive even with stored zero or green collection", () => {
  const result = build({
    drafts: [post("10001", "2026-07-23T12:00:00Z")],
    tweet_metrics: { "10001": { at: "2026-08-01T12:00:00Z", likes: 0, retweets: 0, replies: 0 } },
    source_health: { twitter_metrics: { runs: [{ ts: "2026-09-08T12:00:00Z", status: "success" }] } },
  })
  assert.equal(result.milestones.post_confirmed.tweet_id, "10001")
  assert.equal(result.metrics.status, "inactive")
  assert.equal(result.metrics.receipt_backed_post_count, 1)
  assert.equal(result.metrics.eligible_post_count, 0)
  assert.equal(result.metrics.last_sample_at, null)
  assert.equal(result.metrics.totals.likes, null)
})

test("missing metric fields remain unknown while explicit zero remains a measurement", () => {
  const state = { drafts: [post("one"), post("two")], tweet_metrics: {
    one: { at: "2026-09-08T12:00:00Z", likes: 0, retweets: 0, replies: 0 },
    two: { at: "2026-09-08T12:00:00Z", likes: 0, retweets: 0 },
  } }
  const result = build(state)
  assert.equal(result.metrics.status, "partial")
  assert.equal(result.metrics.recorded_post_count, 1)
  assert.equal(result.metrics.missing_post_count, 1)
  assert.deepEqual(result.metrics.totals, { likes: 0, retweets: 0, replies: null })
  state.tweet_metrics.two.replies = 0
  assert.equal(build(state).metrics.status, "recorded")
  assert.deepEqual(build(state).metrics.totals, { likes: 0, retweets: 0, replies: 0 })
})

test("fresh disabled collection is explicit without erasing existing metrics; stale settings are unknown", () => {
  const state = { drafts: [post("one")], tweet_metrics: {
    one: { at: "2026-09-08T12:00:00Z", likes: 0, retweets: 0, replies: 0 },
  }, run_history: [{ started_at: "2026-09-08T17:00:00Z", runtime_inventory: {
    schema_version: 1, captured_at: "2026-09-08T17:00:00Z", flags: { metrics_enabled: false },
  } }] }
  const result = build(state)
  assert.equal(result.metrics.collection_enabled, false)
  assert.equal(result.metrics.status, "recorded")
  assert.deepEqual(result.metrics.totals, { likes: 0, retweets: 0, replies: 0 })
  state.run_history[0].runtime_inventory.captured_at = "2026-09-07T17:00:00Z"
  assert.equal(build(state).metrics.collection_enabled, null)
  assert.equal(build(state).metrics.status, "recorded")
  delete state.run_history
  assert.equal(build(state).metrics.collection_enabled, null)
})

test("collector failure is unavailable, and no telemetry is unknown for eligible receipts", () => {
  const state = { drafts: [post("one")] }
  assert.equal(build(state).metrics.status, "unknown")
  state.source_health = { twitter_metrics: { runs: [{ ts: "2026-09-08T12:00:00Z", status: "failed", error: "401 Unauthorized" }] } }
  assert.equal(build(state).metrics.status, "unavailable")
  assert.equal(build(state).metrics.last_collector.error, "401 Unauthorized")
  assert.equal(build(state).metrics.totals.likes, null)
})

test("posted without ID and legacy generation memory never establish publication", () => {
  const result = build({ drafts: [{ id: "unconfirmed", status: "posted", posted_at: "2026-09-08T17:00:00Z" }],
    tweet_memory: [{ text: "Generated before publication", at: "2026-09-08T17:00:00Z" }],
    publish_ledger: { event: { phase: "unknown", at: "2026-09-08T16:00:00Z" } },
  })
  assert.equal(result.milestones.post_confirmed.status, "unknown")
  assert.equal(result.metrics.receipt_backed_post_count, 0)
  assert.equal(result.queue.unresolved_publish_count, 1)
})

test("unknown publish evidence remains in the waiting queue after rejection and alongside old receipts", () => {
  const state = { drafts: [
    { id: "pending", status: "pending", created_at: "2026-09-07T18:00:00Z" },
    { id: "rejected", event_id: "event", status: "rejected", text: "Edited text", created_at: "2026-09-01T18:00:00Z", publish_outcome: "unknown" },
    { id: "approved", status: "approved", created_at: "bad-date" },
  ], publish_ledger: {
    event: { phase: "confirmed", tweet_id: "10002", confirmed_at: "2026-09-02T18:00:00Z", text: "Old text", attempt_conflicts: [{ phase: "unknown", at: "2026-09-03T18:00:00Z" }] },
    orphan: { phase: "unknown", at: "2026-08-01T18:00:00Z" },
    refused: { phase: "not_sent", at: "2026-07-01T18:00:00Z" },
  } }
  const snapshot = structuredClone(state)
  const result = build(state)
  assert.equal(result.queue.waiting_count, 4)
  assert.equal(result.queue.pending_count, 1)
  assert.equal(result.queue.approved_count, 1)
  assert.equal(result.queue.unresolved_publish_count, 2)
  assert.equal(result.queue.oldest_waiting_age_hours, 38 * 24)
  assert.equal(result.queue.unknown_age_count, 1)
  assert.equal(result.milestones.post_confirmed.tweet_id, "10002")
  assert.deepEqual(state, snapshot)
})

test("receipt deduplication includes conflict receipts but missing dates cannot imply active collection", () => {
  const result = build({ drafts: [post("10001")], publish_ledger: {
    event: { phase: "confirmed", tweet_id: "10001", at: "2026-09-07T12:00:00Z", confirmed_at: "2026-09-07T12:01:00Z", attempt_conflicts: [{ phase: "confirmed", tweet_id: "10002", at: "bad-date" }] },
  } })
  assert.equal(result.metrics.receipt_backed_post_count, 2)
  assert.equal(result.metrics.eligible_post_count, 1)
  assert.equal(result.metrics.undated_receipt_count, 1)
  assert.equal(result.metrics.collector_unseen_receipt_count, 1)
  assert.equal(result.milestones.post_confirmed.status, "unknown")
  assert.equal(result.publication_cadence.uncertain_time_receipts, 2)
  assert.equal(build({ drafts: [post("undated", "bad-date")] }).metrics.status, "unknown")
})

test("a dated conflict receipt is publication evidence but outside the current collector's selection path", () => {
  const result = build({ publish_ledger: { event: { phase: "not_sent", attempt_conflicts: [{ phase: "confirmed", tweet_id: "10003", confirmed_at: "2026-09-07T12:00:00Z" }] } } })
  assert.equal(result.milestones.post_confirmed.tweet_id, "10003")
  assert.equal(result.metrics.receipt_backed_post_count, 1)
  assert.equal(result.metrics.eligible_post_count, 0)
  assert.equal(result.metrics.collector_unseen_receipt_count, 1)
})

test("invalid calendar and future timestamps are not freshness or engagement evidence", () => {
  const result = build({ drafts: [
    { id: "invalid", status: "pending", created_at: "2026-02-31T12:00:00Z" },
    { id: "future", status: "approved", created_at: "2026-09-09T12:00:00Z" },
    post("receipt"),
  ], tweet_metrics: { receipt: { at: "2026-09-09T12:00:00Z", likes: 100, retweets: 0, replies: 0 } } })
  assert.equal(result.milestones.draft_created.status, "unknown")
  assert.equal(result.queue.oldest_waiting_age_hours, null)
  assert.equal(result.queue.unknown_age_count, 2)
  assert.equal(result.metrics.totals.likes, null)
  assert.throws(() => buildProductHealth({}, { now: NaN }), /valid clock/)
})

test("metrics use the collector's inclusive 30-day boundary and 50-ID cap", () => {
  const boundary = build({ drafts: [post("included", "2026-08-09T18:00:00Z"), post("excluded", "2026-08-09T17:59:59Z")] })
  assert.equal(boundary.metrics.eligible_post_count, 1)
  const capped = build({ drafts: Array.from({ length: 51 }, (_, i) => post(`receipt-${i}`)) })
  assert.equal(capped.metrics.receipt_backed_post_count, 51)
  assert.equal(capped.metrics.eligible_post_count, 50)
})
