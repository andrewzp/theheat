import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { hasUnresolvedPublish } from "../lib/draft-revisions.js"
import { inspectReconciliation, retryPermitted } from "../lib/delivery-reconciliation.js"
import { publicationAttempt } from "../lib/publication-attempt.js"
import { projectRecoveredRecord } from "../lib/recovery-continuity.js"
import { mergePublishLedger } from "../lib/state-store.js"

const cases = JSON.parse(readFileSync(new URL("../../tests/fixtures/publication_uncertainty_contract.json", import.meta.url)))
const draft = { id: "draft", event_id: "event", text: "Current reviewed text.", status: "pending" }

test("the operator sees a held legacy attempt when its confirmation time contradicts its phase", () => {
  const row = { phase: "not_sent", confirmed_at: "2026-12-08T02:02:00Z" }
  const state = { publish_ledger: { " event ": row } }
  assert.equal(retryPermitted(row), false)
  assert.equal(publicationAttempt(draft, state).phase, "unknown")
  assert.equal(publicationAttempt(draft, state).legacy_identity, true)
  assert.equal(retryPermitted({ phase: "not_sent", confirmed_at: null }), true)
  assert.equal(retryPermitted({ phase: "not_sent", attempt_conflicts: null }), false)
  const [view] = inspectReconciliation({ drafts: [draft], publish_ledger: { event: row } }).rows
  assert.equal(view.phase, "unknown")
  assert.equal(view.hold, "delivery_phase_conflict")
  assert.ok(!view.actions.includes("confirm"))
  state.publish_ledger.event = { phase: "not_sent" }
  for (const surface of ["operations", "published"]) {
    const recovery = projectRecoveredRecord(draft, state, { surface })
    assert.equal(recovery.attempt.retry_permitted, false)
    assert.ok(!recovery.actions.includes("retry"))
    assert.ok(recovery.holds.some(hold => hold.code === "unknown_delivery_never_retried"))
  }
})

test("ordinary state merging preserves a contradictory confirmation time in either order", () => {
  for (const empty of [null, ""]) {
    const clean = { phase: "not_sent", intent_id: "retained-attempt", confirmed_at: empty }
    const conflict = { ...clean, confirmed_at: "2026-12-08T02:02:00Z" }
    const merged = mergePublishLedger({ event: conflict }, { event: clean })
    assert.deepEqual(merged, mergePublishLedger({ event: clean }, { event: conflict }))
    assert.equal(hasUnresolvedPublish(draft, { publish_ledger: merged }), true)
    assert.ok(containsValue(merged.event, conflict))
    assert.deepEqual(mergePublishLedger(merged, { event: clean }), merged)
    assert.equal(publicationAttempt(draft, { publish_ledger: merged }).phase, "unknown")
    const [view] = inspectReconciliation({ drafts: [draft], publish_ledger: merged }).rows
    assert.equal(view.phase, "unknown")
    assert.deepEqual(view.actions, [])
  }
})

function malformedSubtrees(row) {
  if (!row || typeof row !== "object" || Array.isArray(row)) return [row]
  const conflicts = Object.hasOwn(row, "attempt_conflicts") ? row.attempt_conflicts : []
  if (!Array.isArray(conflicts) || conflicts.some((child) => !child || typeof child !== "object" || Array.isArray(child))) return [row]
  return conflicts.flatMap(malformedSubtrees)
}

function containsValue(value, target) {
  try { assert.deepEqual(value, target); return true } catch { /* Keep looking through nested evidence. */ }
  return Boolean(value && typeof value === "object" && Object.values(value).some((child) => containsValue(child, target)))
}

for (const example of cases) {
  test(`shared uncertainty gate: ${example.name}`, () => {
    for (const outcome of [undefined, "not_sent", "confirmed", "unknown"]) {
      const record = { ...draft, ...example.draft, ...(outcome ? { publish_outcome: outcome } : {}) }
      const state = {
        publish_ledger: example.ledger ?? (Object.hasOwn(example, "row") ? { event: example.row } : {}),
        posted_events: example.posted_events ?? [],
      }
      const original = structuredClone([record, state])
      assert.equal(hasUnresolvedPublish(record, state), example.unresolved || outcome === "unknown")
      assert.deepEqual([record, state], original)
    }
  })
  if (!example.malformed) continue
  test(`merge preserves opaque uncertainty: ${example.name}`, () => {
    const bad = { event: example.row }, original = structuredClone(bad)
    for (const incoming of [{}, { event: { phase: "not_sent" } }, { event: { phase: "confirmed", tweet_id: "receipt", text: draft.text } }]) {
      const forward = mergePublishLedger(bad, incoming)
      assert.deepEqual(mergePublishLedger(incoming, bad), forward)
      assert.equal(hasUnresolvedPublish(draft, { publish_ledger: forward }), true)
      for (const payload of malformedSubtrees(example.row)) assert.equal(containsValue(forward.event, payload), true)
      assert.deepEqual(mergePublishLedger(forward, bad), forward)
      assert.deepEqual(mergePublishLedger(forward, forward), forward)
    }
    assert.deepEqual(bad, original)
    const known = { event: { phase: "not_sent" } }
    assert.deepEqual(mergePublishLedger(mergePublishLedger(known, bad), bad), mergePublishLedger(known, mergePublishLedger(bad, bad)))
  })
}

test("unidentified nested unknown attempts cannot be absorbed by not-sent evidence", () => {
  const row = cases.find((example) => example.name === "unknown nested attempt").row
  const ledger = mergePublishLedger({ event: row }, { event: { phase: "not_sent" } })
  assert.equal(hasUnresolvedPublish(draft, { publish_ledger: ledger }), true)
  assert.equal(containsValue(ledger, { phase: "unknown" }), true)
  assert.deepEqual(mergePublishLedger(ledger, { event: row }), ledger)
})

test("container marker cannot hide other retained attempt fields", () => {
  const row = { preserved_evidence_only: true, attempt_conflicts: [], phase: "unknown", text: "Original evidence" }
  const merged = mergePublishLedger({ event: row }, {})
  assert.equal(merged.event.phase, "unknown")
  assert.equal(merged.event.text, row.text)
})
