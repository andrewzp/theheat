// W08.6: only retained evidence can establish a selection disposition.
import test from "node:test"
import assert from "node:assert/strict"
import { draftIdentity, textHash } from "../lib/draft-revisions.js"
import { buildSourceHealthPayload } from "../lib/source-health.js"
import { selectionTrace } from "../lib/selection-trace.js"

const delivered = { id: "draft-posted", event_id: "e-posted", status: "posted",
  tweet_id: "1900000000000000001", text: "Invented observed story.",
  created_at: "2026-10-29T05:00:00Z", content_revision: 1 }
const confirmation = { phase: "confirmed", tweet_id: delivered.tweet_id, text: delivered.text,
  at: "2026-10-29T05:10:00Z", confirmed_at: "2026-10-29T05:11:00Z", ...draftIdentity(delivered) }
const state = {
  candidates_log: [{ event_id: "e-qualified" }, { event_id: "e-failed" }, { event_id: "e-waiting" }, { event_id: "e-posted" }],
  suppressions: [{ event_id: "e-unqualified", stage: "evidence_contract" }, { event_id: "e-failed", stage: "fact_check" }],
  drafts: [{ event_id: "e-waiting", status: "pending" }, delivered,
    { event_id: "e-unknown", status: "approved", publish_outcome: "unknown" }],
  publish_ledger: { [delivered.event_id]: confirmation },
  run_history: [{ started_at: "2026-10-29T06:00:00Z", sources: [{ source: "firms", status: "failed" }, { source: "gdacs", status: "success" }] }],
}

test("each event has one supported outcome without inferring collection or selection failure", () => {
  const trace = selectionTrace(state, { referenceOpportunities: ["e-posted", "e-missing"] })
  const outcomes = Object.fromEntries(trace.events.map(e => [e.event_id, e.outcome]))
  assert.deepEqual(outcomes, {
    "e-failed": "failed_checks", "e-missing": "missing_trace", "e-posted": "posted", "e-qualified": "candidate_only",
    "e-unknown": "waiting", "e-unqualified": "unqualified", "e-waiting": "waiting",
  })
  assert.equal(trace.supplied_references, 2)
  assert.equal(trace.reference_denominator, null)
  assert.equal(trace.recall, null)
  assert.deepEqual(trace.not_fetched_sources, ["firms"])
})

test("Sources counts only a saved X confirmation bound to the exact posted draft", () => {
  const before = "2026-10-30T00:00:00Z"
  const outcome = (draft, ledger) => buildSourceHealthPayload({
    drafts: [draft], publish_ledger: ledger,
  }, { asOf: before }).selection_trace.events[0].outcome
  const main = receipt => ({ [delivered.event_id]: receipt })
  assert.equal(outcome(delivered, main(confirmation)), "posted")
  assert.equal(outcome(delivered, { ...main(confirmation), [delivered.id]: { ...confirmation } }), "posted")
  assert.equal(outcome({ ...delivered, published_revision: { ...confirmation } },
    main({ ...confirmation, delivery_outcome: { status: "confirmed" } })), "posted")
  const older = { ...delivered }
  delete older.content_revision
  const legacy = { ...confirmation, text_sha256: textHash(older.text) }
  delete legacy.content_revision
  delete legacy.evidence_sha256
  assert.equal(outcome(older, main(legacy)), "posted")
  const historicalDraft = { ...older, publish_outcome: "confirmed", posted_at: confirmation.confirmed_at }
  const historicalLedger = { tweet_id: older.tweet_id, at: confirmation.at, intent_id: "invented-earlier-intent" }
  assert.equal(outcome(historicalDraft, main(historicalLedger)), "legacy_x_receipt")
  assert.equal(outcome({ ...historicalDraft, content_revision: 1 }, main(historicalLedger)), "publication_unverified")
  assert.equal(outcome(historicalDraft, main({ ...historicalLedger, at: before })), "publication_unverified")
  for (const ledger of [
    {}, main({ ...confirmation, phase: "unknown" }),
    main({ ...confirmation, delivery_outcome: { status: "not_sent" } }),
    main({ ...confirmation, delivery_outcome: null }),
    main({ ...confirmation, text: "Different text." }),
    main({ ...confirmation, evidence_sha256: "f".repeat(64) }),
    main({ ...confirmation, confirmed_at: "2026-10-30T00:00:00.000001Z" }),
    main({ ...confirmation, confirmed_at: "2026-10-29T05:09:59Z" }),
    { ...main(confirmation), [delivered.id]: { ...confirmation, tweet_id: "1900000000000000002" } },
    { ...main(confirmation), [delivered.id]: { phase: "unknown" } },
    { ...main(confirmation), "other-event": { ...confirmation } },
    { ...main(confirmation), "other-event": { phase: "unknown", attempt_conflicts: [{ ...confirmation }] } },
  ]) {
    assert.equal(outcome(delivered, ledger), "publication_unverified")
  }
  assert.equal(outcome({ ...delivered, tweet_id: null, receipt: true }, {}), "publication_unverified")
  assert.equal(outcome({ ...delivered, publish_outcome: "unknown" }, main(confirmation)), "waiting")
  const olderClaim = { ...confirmation, tweet_id: "1900000000000000002" }
  assert.equal(outcome({ ...delivered, published_revision: olderClaim }, main(confirmation)), "publication_unverified")
  assert.equal(outcome(delivered, main({ ...confirmation, published_revision: olderClaim })), "publication_unverified")
  const reused = selectionTrace({
    drafts: [delivered, { event_id: "older-event", status: "rejected", published_revision: { ...confirmation } }],
    publish_ledger: main(confirmation),
  }, { asOf: before })
  assert.equal(reused.events.find(row => row.event_id === delivered.event_id).outcome, "publication_unverified")
})

test("the Sources payload separates a missing decision from an explicit cap or evidence hold", () => {
  const input = {
    candidates_log: [{ event_id: "queued" }, { event_id: "evidence-held" }, { event_id: "cap-held" }],
    suppressions: [
      { event_id: "evidence-held", stage: "evidence_contract" },
      { event_id: "cap-held", stage: "triage_cap", reasons: ["global_cap=1"] },
      { event_id: "archived-cap", stage: "triage_cap", reasons: ["per_country_cap=1"] },
    ],
  }
  const { selection_trace: trace } = buildSourceHealthPayload(input, { asOf: "2026-10-30T00:00:00Z" })
  assert.deepEqual(trace.events.map(({ event_id, outcome, detail }) => [event_id, outcome, detail]), [
    ["archived-cap", "not_selected", "triage_cap"],
    ["cap-held", "not_selected", "triage_cap"],
    ["evidence-held", "unqualified", "evidence_contract"],
    ["queued", "candidate_only", "no later outcome retained"],
  ])
  assert.equal(trace.counts.candidate_only, 1)
  assert.equal(trace.counts.unqualified, 1)
  assert.equal(trace.counts.not_selected, 2)
  assert.equal(trace.supplied_references, null)
  assert.equal(trace.recall, null)
})

test("duplicate supplied IDs count once and a failing source cannot establish a reference miss", () => {
  const trace = selectionTrace(state, {
    referenceOpportunities: ["e-qualified", "e-missing", "e-missing", "", null, {}],
  })
  assert.equal(trace.supplied_references, 2)
  assert.equal(trace.reference_denominator, null)
  assert.equal(trace.counts.missing_trace, 1)
  assert.equal(trace.events.find(row => row.event_id === "e-qualified").outcome, "candidate_only")
  assert.equal(trace.events.find(row => row.event_id === "e-missing").outcome, "missing_trace")
  assert.deepEqual(trace.not_fetched_sources, ["firms"])
})

test("an unclassified saved outcome is still a retained trace", () => {
  const trace = selectionTrace({
    candidates_log: [{ event_id: "queued-and-pruned" }],
    suppressions: [
      { event_id: "queued-and-pruned", stage: "cycle_cap" },
      { event_id: "pruned-only", stage: "cycle_cap" },
    ],
    drafts: [{ event_id: "rejected", status: "rejected" }],
  }, { referenceOpportunities: ["pruned-only", "rejected"] })
  assert.deepEqual(trace.events.map(({ event_id, outcome }) => [event_id, outcome]), [
    ["pruned-only", "unclassified"], ["queued-and-pruned", "unclassified"], ["rejected", "unclassified"],
  ])
  assert.equal(trace.counts.missing_trace, 0)
  assert.equal(trace.counts.candidate_only, 0)
})

test("Sources payload carries the trace with an unknown denominator", () => {
  const payload = buildSourceHealthPayload(state, { asOf: "2026-10-30T00:00:00Z" })
  assert.equal(payload.selection_trace.reference_denominator, null)
  assert.equal(payload.selection_trace.counts.posted, 1)
  assert.match(payload.selection_trace.scope, /not global recall/)
})

test("a repeated episode poll and a portfolio miss are 'not selected', never unqualified", () => {
  const trace = selectionTrace({ suppressions: [{ event_id: "e-repeat", stage: "episode_repeat" },
    { event_id: "e-incomplete", stage: "portfolio_not_selected" }] })
  assert.deepEqual(trace.events.map(e => [e.event_id, e.outcome, e.detail]), [
    ["e-incomplete", "not_selected", "portfolio_not_selected"], ["e-repeat", "not_selected", "episode_repeat"]])
})

test("sender and config runs cannot hide the latest collection's actual source gaps", () => {
  const collection = { id: "collection-1", mode: "alerts", started_at: "2026-10-29T06:00:00Z",
    sources: [{ source: "firms", status: "failed", error: "HTTP 404" },
      { source: "twitter_metrics", status: "failed", error: "401 Unauthorized" },
      { source: "auto_publish_due", status: "skipped" }] }
  const run_history = [
    { id: "sender-1", mode: "auto_publish_due", sources: [{ source: "auto_publish_due", status: "skipped" }] },
    { id: "config-1", mode: "alerts", configuration_only: true },
    collection,
  ]
  const trace = buildSourceHealthPayload({ run_history }, { asOf: "2026-10-30T00:00:00Z" }).selection_trace
  assert.deepEqual(trace.collection_run,
    { id: "collection-1", mode: "alerts", started_at: "2026-10-29T06:00:00.000Z" })
  assert.deepEqual(trace.not_fetched_sources, ["firms"])
  assert.deepEqual(trace.source_gaps.map(row => [row.source, row.state]), [["firms", "unavailable"]])
})

test("sender-only retained history supplies no collection or source gaps", () => {
  const trace = selectionTrace({ run_history: [
    { id: "legacy-sender", sources: [{ source: "auto_publish_due", status: "failed" }] },
    { id: "sender-2", mode: "auto_publish_due", sources: [{ source: "firms", status: "failed" }] },
  ] })
  assert.equal(trace.collection_run, null)
  assert.deepEqual(trace.not_fetched_sources, [])
  assert.deepEqual(trace.source_gaps, [])
})

test("an empty collection stays current and a legacy source record retains its unknown mode", () => {
  const legacy = selectionTrace(state)
  assert.deepEqual(legacy.collection_run, { id: null, mode: null, started_at: "2026-10-29T06:00:00.000Z" })
  const trace = selectionTrace({ run_history: [
    { id: "empty-1", mode: "both", started_at: "2026-10-32T06:00:00Z", sources: [] },
    ...state.run_history,
  ] })
  assert.deepEqual(trace.collection_run, { id: "empty-1", mode: "both", started_at: null })
  assert.deepEqual(trace.not_fetched_sources, [])
  assert.deepEqual(trace.source_gaps, [])
})
