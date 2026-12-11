import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import React from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { postOutcomes } from "../lib/post-outcomes.js"
import { fingerprint, textHash } from "../lib/draft-revisions.js"
import { validUsageObservation } from "../lib/usage-observations.js"
import PostOutcomeHistory from "../app/components/PostOutcomeHistory.js"

// Shared with src/two_bot/usage_observations.py (cost lane D3).
const vectors = JSON.parse(readFileSync(new URL("../../tests/final_closure/fixtures/cost_attribution_vectors.json", import.meta.url)))
const now = Date.parse("2026-11-02T12:00:00Z")
const text = "Invented delivered sentence about Fictionland."
const EVENT = "invented_event_1"
let serial = 0
const observation = (stage, attribution, changes = {}) => {
  serial += 1
  const row = { ...structuredClone(vectors.base_observation), id: serial.toString(16).padStart(32, "0"), stage, ...changes }
  return attribution === undefined ? row : { ...row, attribution }
}
const joined = (eventId, attempt = "0123456789abcdef") => ({ schema_version: 1, status: "joined_attempt", operation: "alerts",
  path: "ordinary", attempt, event_id: eventId })
const fixture = (observations, eventId = EVENT) => ({
  drafts: [{ id: "d1", event_id: eventId, status: "posted", tweet_id: "900", text }],
  publish_ledger: { [eventId]: { phase: "confirmed", tweet_id: "900", text, text_sha256: textHash(text) } },
  ...(observations === undefined ? {} : { llm_usage_observations: { schema_version: 1, observations, invalid: 0, truncated: false } }),
})
const usage = (state) => postOutcomes(state, { now }).posts[0].generation_usage
const VECTOR_EVENT = "gdacs_TC_1001_red"

test("model responses attributed to the post's exact receipt event join by stage, with the charge unknown", () => {
  const result = usage(fixture([
    observation("writer", joined(EVENT)),
    observation("critic", joined(EVENT), { usage_status: "absent" }),
    observation("writer", joined(EVENT, "fedcba9876543210")),
    observation("writer", joined("unrelated_event")),
  ]))
  assert.equal(result.status, "joined")
  assert.equal(result.responses, 3)
  assert.equal(result.attempts, 2)
  assert.deepEqual(result.by_stage, {
    writer: { responses: 2, usage_present: 2, providers: ["anthropic"] },
    critic: { responses: 1, usage_present: 0, providers: ["anthropic"] },
  })
  assert.equal(result.charge, "unknown")
})

test("unattributed, operation-only, late, unjoined and invalid rows are never assigned to a post", () => {
  const notAssigned = [
    observation("writer", undefined),
    observation("writer", { schema_version: 1, status: "joined_operation", operation: "alerts", path: "ordinary", attempt: null, event_id: null }),
    ...vectors.valid.filter((row) => row.status !== "joined_attempt").map((row) => observation("writer", row)),
    // Unchanged shared invalid vectors; several name the post's own event and must still never join.
    ...vectors.invalid.map((row) => observation("writer", row)),
  ]
  assert.deepEqual(usage(fixture(notAssigned, VECTOR_EVENT)), { status: "not_joined", charge: "unknown" })
  // The one valid joined vector for that event does join, proving the event matched.
  const valid = vectors.valid.find((row) => row.status === "joined_attempt" && row.event_id === VECTOR_EVENT)
  assert.equal(usage(fixture([...notAssigned, observation("writer", valid)], VECTOR_EVENT)).responses, 1)
  assert.deepEqual(usage(fixture(undefined)), { status: "not_loaded", charge: "unknown" })
})

test("the history view never presents missing attribution as zero cost", () => {
  const joinedView = renderToStaticMarkup(React.createElement(PostOutcomeHistory, { outcomes: postOutcomes(fixture([observation("writer", joined(EVENT))]), { now }) }))
  assert.match(joinedView, /1 model response\(s\) across 1 attempt\(s\) \(writer 1\)/)
  assert.match(joinedView, /the charge is unknown/)
  const none = renderToStaticMarkup(React.createElement(PostOutcomeHistory, { outcomes: postOutcomes(fixture([]), { now }) }))
  assert.match(none, /No generation usage matches this post in the retained response window. The charge is unknown./)
})

test("final safety usage belongs to a confirmed matching intent and revision", () => {
  const state = fixture([])
  const receipt = Object.assign(state.publish_ledger[EVENT], {
    intent_id: "invented_intent", content_revision: 2, evidence_sha256: "a".repeat(64),
    at: "2026-10-30T12:00:00.100Z", confirmed_at: "2026-10-30T12:00:00.200Z",
  })
  state.llm_usage_observations.invalid = false
  const digest = fingerprint([EVENT, receipt.intent_id, 2, receipt.text_sha256, receipt.evidence_sha256])
  const attribution = { schema_version: 1, status: "joined_operation", operation: "publish",
    path: "ordinary", attempt: null, event_id: null, publication_sha256: digest }
  const matched = observation("safety", attribution)
  const wrongRevision = observation("safety", { ...attribution,
    publication_sha256: fingerprint([EVENT, receipt.intent_id, 1, receipt.text_sha256, receipt.evidence_sha256]) })
  state.llm_usage_observations.observations.push(
    matched, structuredClone(matched), wrongRevision, observation("safety", joined(EVENT)),
    observation("writer", attribution),
  )
  assert.equal(validUsageObservation(matched), true)
  assert.equal(validUsageObservation(observation("writer", attribution)), false)
  assert.equal(validUsageObservation(observation("safety", { ...attribution, path: "batch" })), false)
  const outcomes = () => postOutcomes(state, { now })
  const final = () => outcomes().posts[0].final_safety_usage
  assert.deepEqual(final(), { status: "joined", responses: 1, charge: "unknown", window_truncated: false })
  assert.equal(outcomes().posts[0].generation_usage.responses, 1)
  assert.match(renderToStaticMarkup(React.createElement(PostOutcomeHistory, { outcomes: outcomes() })),
    /1 final safety model response\(s\) recorded for this post/)
  receipt.phase = "submitted"
  assert.equal(final().status, "not_joined")
  receipt.phase = "confirmed"
  receipt.attempt_conflicts = [{ ...receipt, tweet_id: "901" }]
  assert.deepEqual(outcomes().posts.map(post => [post.tweet_id, post.final_safety_usage.status]),
    [["900", "conflict"], ["901", "conflict"]])
  delete receipt.attempt_conflicts
  state.llm_usage_observations.observations.push({ ...matched, response_id: "different-provider-response" })
  assert.deepEqual(final(), { status: "conflict", charge: "unknown" })
})

test("final safety attribution holds when the same event has unresolved or conflicting sends", () => {
  const state = fixture([])
  const receipt = Object.assign(state.publish_ledger[EVENT], {
    intent_id: "invented_intent", content_revision: 2, evidence_sha256: "a".repeat(64),
    at: "2026-10-30T12:00:00.100Z", confirmed_at: "2026-10-30T12:00:00.200Z",
  })
  state.llm_usage_observations.invalid = false
  const digest = fingerprint([EVENT, receipt.intent_id, 2, receipt.text_sha256, receipt.evidence_sha256])
  state.llm_usage_observations.observations.push(observation("safety", {
    schema_version: 1, status: "joined_operation", operation: "publish", path: "ordinary", attempt: null,
    event_id: null, publication_sha256: digest,
  }))
  const unresolved = [
    { ...receipt, attempt_conflicts: [null] },
    { ...receipt, attempt_conflicts: null },
    { ...receipt, attempt_conflicts: [{ phase: "unknown" }] },
    { ...receipt, attempt_conflicts: [{ phase: "not_sent", tweet_id: "900" }] },
    { phase: "unknown", attempt_conflicts: [receipt] },
    { phase: "not_sent", attempt_conflicts: [receipt] },
    { ...receipt, attempt_conflicts: [{ ...receipt, intent_id: "other_intent", tweet_id: "901" }] },
  ]
  function reading(ledger) {
    return postOutcomes({ ...state, publish_ledger: ledger }, { now })
      .posts.find(post => post.tweet_id === "900").final_safety_usage
  }
  for (const ledger of unresolved) {
    assert.deepEqual(reading({ [EVENT]: ledger }), { status: "conflict", charge: "unknown" })
  }
  assert.equal(reading({
    [EVENT]: { ...receipt, attempt_conflicts: [{ phase: "not_sent" }] },
    unrelated: { phase: "unknown" },
  }).status, "joined")
  const originalDraft = state.drafts[0]
  for (const conflict of [{ publish_outcome: "unknown" }, { publish_outcome: "submitted" }, { tweet_id: "901" }]) {
    state.drafts[0] = { ...originalDraft, ...conflict }
    assert.deepEqual(reading({ [EVENT]: receipt }), { status: "conflict", charge: "unknown" })
  }
  state.drafts = [originalDraft, { id: "unrelated", publish_outcome: "unknown", tweet_id: "904" }]
  assert.equal(reading({ [EVENT]: receipt }).status, "joined")
})

test("final safety usage needs the retained response before a confirmation inside the report window", () => {
  const state = fixture([])
  const receipt = Object.assign(state.publish_ledger[EVENT], {
    intent_id: "invented_intent", content_revision: 2, evidence_sha256: "a".repeat(64),
    at: "2026-11-02T11:59:59.999999Z", confirmed_at: "2026-11-02T12:00:00.000000Z",
  })
  state.llm_usage_observations.invalid = false
  const digest = fingerprint([EVENT, receipt.intent_id, 2, receipt.text_sha256, receipt.evidence_sha256])
  const saved = observation("safety", {
    schema_version: 1, status: "joined_operation", operation: "publish", path: "manual", attempt: null,
    event_id: null, publication_sha256: digest,
  }, { observed_at: "2026-11-02T11:59:59.999Z" })
  state.llm_usage_observations.observations.push(saved)
  const status = options => postOutcomes(state, { now, ...options }).posts[0].final_safety_usage.status
  assert.equal(status(), "joined")
  assert.equal(status({ strictObservationCutoff: true }), "not_joined")
  receipt.confirmed_at = "2026-11-02T12:00:00.000001Z"
  assert.equal(status(), "not_joined")
  delete receipt.confirmed_at
  assert.equal(status(), "not_joined")
  receipt.confirmed_at = "2026-11-02T12:00:00.000000Z"
  receipt.at = "2026-11-02T12:00:00.000001Z"
  assert.equal(status(), "not_joined")
  receipt.at = "2026-11-02T11:59:59.999999Z"
  saved.observed_at = "2026-11-02T12:00:00.000Z"
  assert.equal(status(), "not_joined")
})
