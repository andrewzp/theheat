/** Invented IDs/times, no provider, platform or state-writing calls. */
import test from "node:test"
import assert from "node:assert/strict"
import React from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { postingCadence, postingEvidence } from "../lib/posting-cadence.js"
import { buildProductHealth } from "../lib/product-health.js"
import { ProductHealthPanel } from "../app/components/ProductHealthPanel.js"
import { readStateWithRuntimeReport } from "../lib/state-store.js"
import { draftIdentity } from "../lib/draft-revisions.js"
import { importFresh } from "./helpers/import-fresh.js"

const now = Date.parse("2026-11-24T12:00:00Z")
const draft = (id = "10001", at = "2026-11-24T11:00:00Z") => ({ id: `draft-${id}`, status: "posted", tweet_id: id, posted_at: at })
const state = (drafts = [], publish_ledger = {}) => ({ drafts, publish_ledger })
const read = value => postingCadence(value, { now })
const sample = (changes = {}) => ({ schema_version: 1, tweet_id: "10001", source: "x_api.public_metrics",
  sampled_at: "2026-11-24T11:00:00Z", posted_at: "2026-11-23T12:00:00Z",
  post_time_basis: "x_api.created_at", post_time_status: "recorded", post_age_seconds: 82800,
  published_revision_status: "unknown", counts: { likes: 0 }, ...changes })
function withSamples(value, samples) { return { ...value, tweet_metrics: { "10001": { samples } } } }

test("four distinct dated receipts meet the recorded goal; flags, approvals and drafts do not", () => {
  const value = state([...Array.from({ length: 4 }, (_, i) => draft(String(10001 + i))),
    { status: "posted", posted_at: "2026-11-24T11:00:00Z" }, { status: "approved" }])
  const before = structuredClone(value), result = read(value)
  assert.equal(result.target_per_day, 4)
  assert.equal(result.target_max_per_day, 6)
  assert.deepEqual(result.today, { status: "recorded", minimum_count: 4, uncertain_receipt_count: 0, target_met: true })
  assert.equal(result.last_24h.minimum_count, 4)
  assert.deepEqual(result.spacing.last_24h, { status: "bunched", closest_gap_minutes: 0 })
  assert.deepEqual(value, before)
})

test("receipt spacing catches a pair across midnight and preserves the exact two-hour boundary", () => {
  const first = draft("10001", "2026-11-23T23:30:00Z")
  const second = draft("10002", "2026-11-24T01:30:00Z")
  assert.deepEqual(read(state([first, second])).spacing.last_24h, { status: "spaced", closest_gap_minutes: 120 })
  assert.deepEqual(read(state([first, { ...second, posted_at: "2026-11-24T01:29:59.999999Z" }])).spacing.last_24h,
    { status: "bunched", closest_gap_minutes: 119 })
  assert.equal(read(state([first, first, second, draft("10003", null)])).spacing.last_24h.status, "unverified")
  assert.equal(read(state([first, { ...second, posted_at: "2026-11-24T00:00:00Z" }, draft("10003", null)])).spacing.last_24h.status, "bunched")
})

test("unresolved times within one counting window cannot establish spacing", () => {
  const twoTimes = [draft("10001", "2026-11-24T02:00:00Z"), draft("10001", "2026-11-24T02:30:00Z")]
  const result = read(state([...twoTimes, draft("10002", "2026-11-24T08:00:00Z")]))
  assert.equal(result.last_24h.minimum_count, 2)
  assert.deepEqual(result.spacing.last_24h, { status: "unverified", closest_gap_minutes: null })
})

test("a gap straddling the rolling cutoff is visible without adding an earlier receipt to the count", () => {
  const result = read(state([
    draft("10001", "2026-11-23T11:50:00Z"),
    draft("10002", "2026-11-23T12:10:00Z"),
  ]))
  assert.equal(result.last_24h.minimum_count, 1)
  assert.deepEqual(result.spacing.last_24h, { status: "bunched", closest_gap_minutes: 20 })
})

test("conflicting earlier clocks near midnight cannot establish spacing the following day", () => {
  const result = read(state([
    draft("10001", "2026-11-22T20:00:00Z"),
    draft("10002", "2026-11-22T21:00:00Z"),
    draft("10002", "2026-11-22T23:50:00Z"),
    draft("10003", "2026-11-23T00:20:00Z"),
    draft("10004", "2026-11-23T04:20:00Z"),
  ]))
  assert.equal(result.completed_utc_days.at(-1).minimum_count, 2)
  assert.equal(result.completed_utc_days.at(-1).status, "recorded")
  assert.deepEqual(result.spacing.completed_utc_days.at(-1), {
    date_utc: "2026-11-23", status: "unverified", closest_gap_minutes: 240,
  })
})

test("ambiguous earlier times can shorten the recorded gap without breaching two hours", () => {
  const known = [draft("10001", "2026-11-22T20:00:00Z"), draft("10003", "2026-11-23T00:00:00Z")]
  const conflicting = [draft("10002", "2026-11-22T21:00:00Z"), draft("10002", "2026-11-22T22:00:00Z")]
  const spacing = rows => read(state(rows)).spacing.completed_utc_days.at(-1)
  assert.equal(spacing([...known, ...conflicting]).status, "unverified")
  assert.equal(spacing([known[1], ...conflicting]).status, "unverified")
  assert.deepEqual(spacing([...known, ...conflicting, draft("10004", "2026-11-22T22:00:00Z")]),
    { date_utc: "2026-11-23", status: "spaced", closest_gap_minutes: 120 })
})

test("a seven-post day exceeds the goal and uncertain dates can leave the range unknown", () => {
  const confirmed = Array.from({ length: 7 }, (_, i) => draft(String(10001 + i)))
  assert.equal(read(state(confirmed)).today.target_met, false)
  assert.equal(read(state(confirmed.slice(0, 6))).today.target_met, true)
  assert.equal(read(state([...confirmed.slice(0, 6), draft("11000", null)])).today.target_met, null)
  assert.equal(read(state([...confirmed.slice(0, 2), draft("11000", null)])).today.target_met, null)
})

test("an empty retained inventory records zero; absent or malformed collections cannot", () => {
  assert.equal(read(state()).today.status, "recorded")
  assert.equal(read(state()).today.minimum_count, 0)
  for (const value of [{}, { drafts: [] }, { drafts: null, publish_ledger: {} }, state([null]), state([], { malformed: null })]) {
    assert.equal(read(value).today.status, "unknown")
    assert.equal(read(value).today.target_met, null)
  }
})

test("draft, published revision and nested confirmed receipt copies count once in either order", () => {
  const saved = draft(), receipt = { phase: "confirmed", tweet_id: saved.tweet_id, confirmed_at: saved.posted_at }
  const data = state([saved, structuredClone(saved), { published_revision: receipt }], {
    a: receipt, b: { phase: "unknown", attempt_conflicts: [structuredClone(receipt),
      { phase: "confirmed", tweet_id: "10002", confirmed_at: "2026-11-24T10:00:00Z" }] },
  })
  assert.equal(read(data).retained_receipt_count, 2)
  assert.equal(read(data).today.minimum_count, 2)
  data.drafts.reverse()
  data.publish_ledger = Object.fromEntries(Object.entries(data.publish_ledger).reverse())
  assert.equal(read(data).today.minimum_count, 2)
})

test("disagreeing X IDs for a single recorded attempt cannot meet the daily target", () => {
  const a = { phase: "confirmed", intent_id: "one-attempt", content_revision: 1,
    text_sha256: "a".repeat(64), evidence_sha256: "b".repeat(64),
    tweet_id: "10001", at: "2026-11-24T11:44:00Z", confirmed_at: "2026-11-24T11:45:00Z" }
  const b = { ...a, tweet_id: "10002", at: "2026-11-24T06:44:00-05:00" }
  const healthy = [draft("10003"), draft("10004"), draft("10005")]
  for (const [first, second] of [[a, b], [b, a]]) {
    // A posted-state copy and saved platform-date sample cannot choose a local attempt winner.
    const data = withSamples(state([...healthy, draft("10001")], {
      event: { ...first, attempt_conflicts: [second] },
    }), { earlier: sample() })
    const before = structuredClone(data)
    const { cadence, outcomes } = postingEvidence(data, { now })
    assert.deepEqual(cadence.today, {
      status: "partial", minimum_count: 3, uncertain_receipt_count: 2, target_met: null,
    })
    assert.equal(cadence.latest_dated_receipt.tweet_id, "10003")
    assert.deepEqual(outcomes.posts.filter(row => row.receipt_identity_conflict).map(row => row.tweet_id),
      ["10001", "10002"])
    assert.ok(outcomes.posts.filter(row => row.receipt_identity_conflict).every(row => row.revision_status === "conflict"))
    const html = renderToStaticMarkup(React.createElement(ProductHealthPanel, { health: buildProductHealth(data, { now }) }))
    assert.match(html, /2 post IDs have uncertain receipts or dates/)
    assert.deepEqual(data, before)
  }
  const duplicate = state(healthy, { event: { ...a, attempt_conflicts: [structuredClone(a)] } })
  assert.equal(read(duplicate).today.minimum_count, 4)
  const separate = state(healthy, { event: { ...a, attempt_conflicts: [{ ...b, intent_id: "other-attempt" }] } })
  assert.equal(read(separate).today.minimum_count, 5)
  const later = state(healthy, { event: { ...a, attempt_conflicts: [{ ...b, at: "2026-11-24T11:44:30Z" }] } })
  assert.equal(read(later).today.minimum_count, 5)
})

test("legacy revision zero keeps competing IDs for the same attempt uncertain", () => {
  const first = { phase: "confirmed", intent_id: "legacy-attempt", content_revision: 0,
    text_sha256: "a".repeat(64), evidence_sha256: "b".repeat(64),
    tweet_id: "10001", at: "2026-11-24T11:44:00Z", confirmed_at: "2026-11-24T11:45:00Z" }
  const clean = [draft("10003"), draft("10004"), draft("10005")]
  const data = state(clean, { event: { ...first, attempt_conflicts: [{ ...first, tweet_id: "10002" }] } })
  assert.deepEqual(read(data).today, {
    status: "partial", minimum_count: 3, uncertain_receipt_count: 2, target_met: null,
  })
})

test("the strict metrics cutoff still includes receipt conflicts at the reporting instant", () => {
  const current = new Date(now).toISOString()
  const first = { phase: "confirmed", intent_id: "boundary-attempt", content_revision: 1,
    text_sha256: "a".repeat(64), evidence_sha256: "b".repeat(64),
    tweet_id: "10001", at: current, confirmed_at: current }
  const data = state([draft("10003"), draft("10004")], {
    event: { ...first, attempt_conflicts: [{ ...first, tweet_id: "10002" }] },
  })
  const strict = postingCadence(data, { now, strictObservationCutoff: true })
  assert.deepEqual(strict.today, {
    status: "partial", minimum_count: 2, uncertain_receipt_count: 2, target_met: null,
  })
  assert.deepEqual(strict.today, read(data).today)
})

test("a draft and its exact ledger receipt cannot claim two different posts", () => {
  const posted = { ...draft("10001"), event_id: "event", type: "global_flood",
    text: "Invented source-bound flood report.", content_revision: 1 }
  const matching = { ...draftIdentity(posted), phase: "confirmed", tweet_id: posted.tweet_id,
    text: posted.text, intent_id: "intent", at: "2026-11-24T10:59:00Z", confirmed_at: posted.posted_at }
  const healthy = [draft("10003"), draft("10004"), draft("10005")]
  assert.equal(read(state([...healthy, posted], { event: matching })).today.minimum_count, 4)
  const conflict = withSamples(state([...healthy, posted], { event: { ...matching, tweet_id: "10002" } }),
    { earlier: sample() })
  const { cadence, outcomes } = postingEvidence(conflict, { now })
  assert.deepEqual(cadence.today, { status: "partial", minimum_count: 3, uncertain_receipt_count: 2, target_met: null })
  assert.equal(cadence.latest_dated_receipt.tweet_id, "10003")
  assert.deepEqual(outcomes.posts.filter(row => row.receipt_identity_conflict).map(row => row.tweet_id), ["10001", "10002"])
  const historical = postingCadence(conflict, { now: Date.parse("2026-11-25T12:00:00Z") }).completed_utc_days.at(-1)
  assert.deepEqual(historical, { date_utc: "2026-11-24", ...cadence.today })
  const olderRevision = { ...matching, ...draftIdentity({ ...posted, content_revision: 0 }), tweet_id: "10002" }
  const separate = postingEvidence(state([posted], { event: olderRevision }), { now })
  assert.equal(separate.cadence.today.minimum_count, 2)
  assert.equal(separate.outcomes.posts.some(row => row.receipt_identity_conflict), false)
})

test("a conflicting confirmation embedded in the draft also holds both IDs", () => {
  const posted = { ...draft("10001"), event_id: "event", type: "global_flood",
    text: "Invented source report.", content_revision: 1 }
  posted.published_revision = { ...draftIdentity(posted), phase: "confirmed", tweet_id: "10002",
    intent_id: "one", at: "2026-11-24T10:59:00Z", confirmed_at: posted.posted_at }
  const { cadence, outcomes } = postingEvidence(state([posted]), { now })
  assert.equal(cadence.today.minimum_count, 0)
  assert.equal(cadence.today.uncertain_receipt_count, 2)
  assert.equal(outcomes.posts.every(row => row.receipt_identity_conflict), true)
})

test("independent exact confirmations can establish two attempts of the same revision", () => {
  const posted = { ...draft("10001"), event_id: "event", type: "global_flood",
    text: "Invented source report.", content_revision: 1 }
  const first = { ...draftIdentity(posted), phase: "confirmed", tweet_id: posted.tweet_id, intent_id: "first",
    at: "2026-11-24T10:59:00Z", confirmed_at: posted.posted_at }
  const second = { ...first, tweet_id: "10002", intent_id: "second",
    at: "2026-11-24T11:05:00Z", confirmed_at: "2026-11-24T11:06:00Z" }
  posted.published_revision = first
  assert.equal(read(state([posted], { event:second })).today.minimum_count, 2)
  assert.equal(read(state([posted], { event: { ...second, intent_id:"first", at:first.at } })).today.minimum_count, 0)
})

test("a nested invalid ID cannot cancel a matching positive receipt", () => {
  const posted = { ...draft("10001"), event_id: "event", type: "global_flood",
    text: "Invented source report.", content_revision: 1 }
  const first = { ...draftIdentity(posted), phase: "confirmed", tweet_id: posted.tweet_id, intent_id: "one",
    at: "2026-11-24T10:59:00Z", confirmed_at: posted.posted_at }
  const { cadence, outcomes } = postingEvidence(state([posted], {
    event: { ...first, attempt_conflicts: [{ ...first, tweet_id:"0" }] },
  }), { now })
  assert.equal(cadence.today.minimum_count, 1)
  assert.equal(cadence.inventory_known, false)
  assert.equal(outcomes.posts.find(post => post.tweet_id === posted.tweet_id).receipt_identity_conflict, undefined)
})

test("a later send attempt without a publication time never creates a fresh post milestone", () => {
  const value = state([{ id: "invented", status: "posted", tweet_id: "10001", last_publish_attempt_at: "2026-11-24T11:00:00Z" }])
  const health = buildProductHealth(value, { now })
  assert.equal(health.milestones.post_confirmed.status, "unknown")
  assert.equal(health.publication_cadence.today.minimum_count, 0)
  assert.equal(health.publication_cadence.today.target_met, null)
})

test("conflicting dates for one ID cannot be resolved by choosing the newest or the first", () => {
  for (const reverse of [false, true]) {
    const copies = [draft("10001", "2026-11-20T12:00:00Z"), draft("10001")]
    if (reverse) copies.reverse()
    const result = read(state(copies))
    assert.equal(result.retained_receipt_count, 1)
    assert.equal(result.today.minimum_count, 0)
    assert.equal(result.today.uncertain_receipt_count, 1)
    assert.equal(result.latest_dated_receipt.status, "unknown")
  }
  const health = buildProductHealth(state([draft("10001", "2026-11-20T12:00:00Z")], {
    event: { phase: "confirmed", tweet_id: "10001", confirmed_at: "2026-11-24T11:00:00Z" },
  }), { now })
  assert.equal(health.milestones.post_confirmed.status, "unknown")
})

test("different supplied times wholly inside one window count one receipt but do not establish an exact time", () => {
  const result = read(state([draft(), draft("10001", "2026-11-24T10:00:00Z")]))
  assert.equal(result.today.minimum_count, 1)
  assert.equal(result.today.target_met, false)
  assert.equal(result.latest_dated_receipt.status, "unknown")
})

test("UTC midnight, offsets and inclusive rolling boundary retain microsecond distinctions", () => {
  const result = read(state([
    draft("10001", "2026-11-24T00:00:00Z"),
    draft("10002", "2026-11-23T19:00:00-05:00"),
    draft("10003", "2026-11-23T12:00:00Z"),
    draft("10004", "2026-11-23T11:59:59.999999Z"),
  ]))
  assert.equal(result.today.minimum_count, 2)
  assert.equal(result.last_24h.minimum_count, 3)
  assert.equal(read(state([draft("10001", "2026-11-24T12:00:00.000001Z")])).today.uncertain_receipt_count, 1)
})

test("bad dates, local clocks and future values remain unknown even beside a good copy", () => {
  for (const at of ["bad-date", "2026-02-30T12:00:00Z", "2026-11-24T11:00:00", "2026-11-25T00:00:00Z"]) {
    const result = read(state([draft(), draft("10001", at)]))
    assert.equal(result.today.minimum_count, 0)
    assert.equal(result.today.uncertain_receipt_count, 1)
  }
})

test("an undated copy can use a genuine confirmation, while unknown attempt dates cannot", () => {
  const a = state([draft("10001", null)], { event: { phase: "confirmed", tweet_id: "10001", confirmed_at: "2026-11-24T11:00:00Z" } })
  assert.equal(read(a).today.minimum_count, 1)
  delete a.publish_ledger.event.confirmed_at; a.publish_ledger.event.at = "2026-11-24T11:00:00Z"; a.publish_ledger.event.phase = "unknown"
  assert.equal(read(a).today.minimum_count, 0)
  assert.equal(read(a).today.uncertain_receipt_count, 1)
})

test("an unresolved attempt cannot use a stray confirmation timestamp to meet the goal", () => {
  const dated = [draft("10002"), draft("10003"), draft("10004")]
  for (const fields of [{ phase: "unknown" }, { phase: "submitted" }, { intent_id: "invented-intent" }]) {
    const ledger = { event: { ...fields, tweet_id: "10001", confirmed_at: "2026-11-24T11:00:00Z" } }
    const withoutReceipt = read(state(dated, ledger))
    assert.equal(withoutReceipt.today.minimum_count, 3)
    assert.equal(withoutReceipt.today.uncertain_receipt_count, 1)
    assert.equal(withoutReceipt.today.target_met, null)
    assert.equal(read(state([...dated, draft()], ledger)).today.target_met, true)
  }
})

test("a confirmation before its recorded send cannot meet the daily goal", () => {
  const known = [draft("10002"), draft("10003"), draft("10004")]
  const confirmedAt = "2026-11-24T11:00:00Z"
  const receipt = { phase: "confirmed", tweet_id: "10001", confirmed_at: confirmedAt }
  for (const at of ["2026-11-24T06:00:00.000001-05:00", "not-a-clock", "2026-11-25T00:00:00Z"]) {
    for (const matchingDraft of [[], [draft()]]) {
      const data = state([...known, ...matchingDraft], { event: { ...receipt, at } })
      const before = structuredClone(data)
      const cadence = buildProductHealth(data, { now }).publication_cadence
      assert.deepEqual(cadence.today, {
        status: "partial", minimum_count: 3, uncertain_receipt_count: 1, target_met: null,
      })
      assert.equal(cadence.latest_dated_receipt.tweet_id, "10002")
      assert.deepEqual(data, before)
      const nextDay = postingCadence(data, { now: Date.parse("2026-11-25T12:00:00Z") })
      assert.deepEqual(nextDay.completed_utc_days.at(-1), { date_utc: "2026-11-24", ...cadence.today })
    }
  }
  for (const at of [undefined, "2026-11-24T06:00:00-05:00", "2026-11-24T10:59:59.999999Z"]) {
    const ledger = { event: { ...receipt, at } }
    assert.equal(read(state(known, ledger)).today.target_met, true)
  }
})

test("independent X creation evidence can date a receipt with contradictory local clocks", () => {
  const receipt = { phase: "confirmed", tweet_id: "10001", at: "2026-11-24T11:00:00Z",
    confirmed_at: "2026-11-24T10:00:00Z" }
  const data = withSamples(state([draft()], { event: receipt }), { observed: sample() })
  const cadence = read(data)
  assert.equal(cadence.today.minimum_count, 0)
  assert.equal(cadence.last_24h.minimum_count, 1)
  assert.equal(cadence.latest_dated_receipt.at, "2026-11-23T12:00:00.000Z")
})

test("the last seven completed UTC days keep their own counts and uncertain boundaries", () => {
  const result = read(state([
    draft("10001", "2026-11-17T00:00:00Z"),
    draft("10002", "2026-11-16T23:59:59.999999Z"),
    draft("10003", "2026-11-23T23:59:59.999999Z"),
    draft("10004", "2026-11-24T01:00:00+01:00"),
    draft("10005", "2026-11-22T23:59:59.999999Z"),
    draft("10005", "2026-11-23T00:00:00Z"),
    ...Array.from({ length: 4 }, (_, i) => draft(String(10010 + i), "2026-11-21T14:00:00Z")),
  ]))
  const days = result.completed_utc_days
  assert.deepEqual(days.map(day => day.date_utc), [
    "2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20", "2026-11-21", "2026-11-22", "2026-11-23",
  ])
  assert.deepEqual(days.map(day => day.minimum_count), [1, 0, 0, 0, 4, 0, 1])
  assert.deepEqual(days.map(day => day.target_met), [false, false, false, false, true, null, null])
  assert.deepEqual(days.map(day => day.uncertain_receipt_count), [0, 0, 0, 0, 0, 1, 1])
  assert.equal(result.today.minimum_count, 1)
})

test("invalid IDs and contradictory not-sent records cannot inflate counts or erase confirmed children", () => {
  const result = read(state([draft("<script>secret</script>"), draft(10001)], {
    event: { phase: "not_sent", tweet_id: "10002", confirmed_at: "2026-11-24T11:00:00Z", attempt_conflicts: [
      { phase: "confirmed", tweet_id: "10003", confirmed_at: "2026-11-24T11:00:00Z" },
    ] },
  }))
  assert.equal(result.today.minimum_count, 1)
  assert.equal(result.inventory_known, false)
  assert.doesNotMatch(JSON.stringify(result), /script|secret/)
})

test("partial evidence preserves a supported lower bound and never awards an unsupported goal", () => {
  const result = read({ drafts: [draft()] })
  assert.equal(result.today.status, "partial")
  assert.equal(result.today.minimum_count, 1)
  assert.equal(result.today.target_met, null)
  assert.equal(read({ drafts: Array.from({ length: 4 }, (_, i) => draft(String(10001 + i))) }).today.target_met, null)
})

test("a supported platform creation time resolves local acknowledgement dates through the real outcome reader", () => {
  const value = withSamples(state([draft()], {
    event: { phase: "confirmed", tweet_id: "10001", confirmed_at: "2026-11-20T12:00:00Z" },
  }), { original: sample(), repeated: sample() })
  const before = structuredClone(value), health = buildProductHealth(value, { now })
  assert.equal(health.post_outcomes.posts[0].observations.length, 1)
  assert.equal(health.post_outcomes.posts[0].observations[0].age_status, "recorded")
  assert.equal(health.publication_cadence.today.minimum_count, 0)
  assert.equal(health.publication_cadence.last_24h.minimum_count, 1)
  assert.equal(health.milestones.post_confirmed.at, "2026-11-23T12:00:00.000Z")
  assert.deepEqual(value, before)
})

test("different supported platform dates stay alternatives in either input order", () => {
  const a = sample(), b = sample({ posted_at: "2026-11-24T10:00:00Z", post_age_seconds: 3600 })
  for (const samples of [{ a, b }, { b, a }]) {
    const result = read(withSamples(state([draft()]), samples))
    assert.equal(result.today.minimum_count, 0)
    assert.equal(result.today.uncertain_receipt_count, 1)
    assert.equal(result.last_24h.minimum_count, 1)
    assert.equal(result.latest_dated_receipt.status, "unknown")
  }
})

test("unusable associations, unsupported clock labels and inconsistent ages cannot redouble a saved post", () => {
  for (const changes of [{ tweet_id: "10002" }, { source: "unqualified" }, { post_time_basis: "receipt.confirmed_at" },
    { post_time_status: "unknown" }, { post_age_seconds: 1 }, { posted_at: "2026-11-25T00:00:00Z" },
    { sampled_at: "2026-11-25T00:00:00Z" }]) {
    const result = read(withSamples(state([draft("10001", "2026-11-20T12:00:00Z")]), { unqualified: sample(changes) }))
    assert.equal(result.today.minimum_count, 0)
    assert.equal(result.last_24h.minimum_count, 0)
    assert.equal(result.latest_dated_receipt.at, changes.post_age_seconds === 1 ? null : "2026-11-20T12:00:00.000Z")
  }
  const result = read(withSamples(state([draft()]), { valid: sample(), inconsistent: sample({ post_age_seconds: 1 }) }))
  assert.equal(result.today.uncertain_receipt_count, 1)
  assert.equal(result.latest_dated_receipt.status, "unknown")
})

test("a pending draft with a stray ID and metrics is not a publication receipt", () => {
  const result = read(withSamples(state([{ ...draft(), status: "pending" }]), { original: sample() }))
  assert.equal(result.retained_receipt_count, 0)
  assert.equal(result.today.minimum_count, 0)
  const revision = { phase: "confirmed", tweet_id: "10001", confirmed_at: "2026-11-24T11:00:00Z" }
  assert.equal(read(state([{ status: "pending", published_revision: revision }])).today.minimum_count, 1)
})

test("an older dated receipt beside an undated ID is described as dated evidence, never full recent history", () => {
  const health = buildProductHealth(state([draft("10001", "2026-11-20T12:00:00Z"), draft("10002", null)]), { now,
    settings: { auto_publish_enabled: true } })
  assert.equal(health.publication_cadence.today.target_met, null)
  assert.equal(health.publication_cadence.uncertain_time_receipts, 1)
  const html = renderToStaticMarkup(React.createElement(ProductHealthPanel, { health }))
  assert.match(html, /1 post ID has an uncertain receipt or date/)
})

test("bounded malformed and cyclic conflict trees withhold inventory certainty", () => {
  const receipt = { phase: "confirmed", tweet_id: "10001", confirmed_at: "2026-11-24T11:00:00Z" }
  receipt.attempt_conflicts = [receipt]
  assert.equal(read(state([], { receipt })).inventory_known, false)
  const tooMany = state(Array.from({ length: 10_001 }, () => draft()))
  assert.equal(read(tooMany).inventory_known, false)
  assert.equal(read(tooMany).today.minimum_count, 0)
  assert.equal(read(tooMany).today.target_met, null)
})

test("padded spellings share one numeric identity and preserve every supplied date", () => {
  const ids = ["713", "0713", "00713", "000713"]
  const result = read(state(ids.map(id => draft(id))))
  assert.equal(result.retained_receipt_count, 1)
  assert.equal(result.today.minimum_count, 0)
  assert.equal(result.today.uncertain_receipt_count, 1)
  assert.equal(result.today.target_met, null)
  for (const rows of [[draft("713"), draft("0713", "2026-11-20T12:00:00Z")],
    [draft("0713", "2026-11-20T12:00:00Z"), draft("713")]]) {
    assert.equal(read(state(rows)).today.minimum_count, 0)
    assert.equal(read(state(rows)).latest_dated_receipt.status, "unknown")
  }
  assert.equal(read(state([draft("0000")])).retained_receipt_count, 0)
})

test("a padded receipt cannot hide its canonical platform observation behind a failed exact-spelling join", () => {
  for (const drafts of [[draft("010001")], [draft("010001"), draft("10001")]]) {
    const value = withSamples(state(drafts), { original: sample({ posted_at: "2026-11-20T12:00:00Z", post_age_seconds: 342000 }) })
    const result = read(value)
    assert.equal(result.retained_receipt_count, 1)
    assert.equal(result.today.minimum_count, 0)
    assert.equal(result.today.target_met, null)
    assert.equal(result.latest_dated_receipt.status, "unknown")
  }
})

test("platform timestamps from padded copies are merged without choosing an input-order winner", () => {
  for (const ids of [["713", "0713"], ["0713", "713"]]) {
    const value = state(ids.map(id => draft(id)))
    value.tweet_metrics = Object.fromEntries(ids.map(id => [id, { samples: { first: sample({ tweet_id: id,
      posted_at: id === "713" ? "2026-11-23T12:00:00Z" : "2026-11-24T10:00:00Z",
      post_age_seconds: id === "713" ? 82800 : 3600 }) } }]))
    assert.equal(read(value).retained_receipt_count, 1)
    assert.equal(read(value).today.minimum_count, 0)
    assert.equal(read(value).latest_dated_receipt.status, "unknown")
  }
})

test("modern intent clocks cannot substitute for confirmation; legacy receipt clocks remain explicit proxies", () => {
  for (const row of [{ phase: "confirmed", intent_id: "invented-intent" }, { phase: "posted" }, { intent_id: "invented-intent" }]) {
    const result = read(state([], { event: { tweet_id: "10001", at: "2026-11-24T11:00:00Z", ...row } }))
    assert.equal(result.today.minimum_count, 0)
    assert.equal(result.latest_dated_receipt.status, "unknown")
  }
  const legacy = read(state([], { event: { tweet_id: "10001", at: "2026-11-24T11:00:00Z" } }))
  assert.equal(legacy.today.minimum_count, 1)
})

test("a lone inconsistent platform age withholds a recent local receipt rather than disappearing", () => {
  const value = withSamples(state([draft()]), { mismatch: sample({ post_age_seconds: 1 }) })
  const health = buildProductHealth(value, { now })
  assert.equal(health.post_outcomes.posts[0].observations[0].age_status, "conflict")
  assert.equal(health.publication_cadence.today.minimum_count, 0)
  assert.equal(health.publication_cadence.today.target_met, null)
  assert.equal(health.milestones.post_confirmed.status, "unknown")
})

test("a recovered draft cannot relabel the modern pre-send clock as its publication time", () => {
  const value = state([draft()], { event: { phase: "confirmed", intent_id: "invented-intent", tweet_id: "10001", at: "2026-11-24T11:00:00Z" } })
  assert.equal(read(value).latest_dated_receipt.status, "unknown")
  value.publish_ledger.event.confirmed_at = "2026-11-24T11:00:00Z"
  assert.equal(read(value).today.minimum_count, 1)
})

test("disagreeing platform timestamps cannot turn an unconfirmed attempt clock into dated evidence", () => {
  const event = { phase: "confirmed", intent_id: "invented-attempt", tweet_id: "10001", at: "2026-11-24T11:00:00Z" }
  const value = state([draft()], { event })
  const first = sample()
  const second = sample({ posted_at: "2026-11-23T11:00:00Z", post_age_seconds: 86400 })
  for (const samples of [{ first, second }, { second, first }]) {
    const view = buildProductHealth(withSamples(value, samples), { now })
    assert.equal(view.milestones.post_confirmed.status, "unknown")
    assert.equal(view.metrics.undated_receipt_count, 1)
    assert.equal(view.metrics.eligible_post_count, 1)
  }
  const supported = buildProductHealth(withSamples(value, { first }), { now })
  assert.equal(supported.milestones.post_confirmed.status, "recorded")
  assert.equal(supported.metrics.undated_receipt_count, 0)
})

test("a capped scan cannot grant lower bounds or a milestone when omitted rows could contradict counted IDs", () => {
  const rows = Array.from({ length: 10_000 }, (_, i) => draft(String(710 + i % 4)))
  rows.push(draft("710", "2026-11-20T12:00:00Z"))
  for (const drafts of [rows, [...rows].reverse()]) {
    const result = read(state(drafts))
    assert.equal(result.scan_truncated, true)
    assert.equal(result.today.minimum_count, 0)
    assert.equal(result.today.target_met, null)
    assert.equal(result.latest_dated_receipt.status, "unknown")
  }
})

test("raw Gist inventory provenance survives normalization through the actual dashboard handler", async () => {
  const keys = ["THEHEAT_STATE_BACKEND", "THEHEAT_DB_PATH", "GIST_ID", "DASHBOARD_USERNAME", "DASHBOARD_PASSWORD", "DASHBOARD_AUTH_DISABLED"]
  const saved = Object.fromEntries(keys.map(key => [key, process.env[key]])), originalFetch = globalThis.fetch
  Object.assign(process.env, { THEHEAT_STATE_BACKEND: "gist", THEHEAT_DB_PATH: "", GIST_ID: "invented-cadence-gist",
    DASHBOARD_USERNAME: "invented", DASHBOARD_PASSWORD: "offline-only", DASHBOARD_AUTH_DISABLED: "0" })
  let raw = {}, reads = 0
  globalThis.fetch = async (url, options = {}) => {
    assert.ok(!options.method || options.method === "GET")
    if (String(url) === "https://api.github.com/gists/invented-cadence-gist") {
      reads++
      return Response.json({ files: { "state.json": { content: JSON.stringify(raw) } } })
    }
    assert.match(String(url), /^https:\/\/api.github.com\/repos\/andrewzp\/theheat\/actions\/runs/)
    return Response.json({ workflow_runs: [] })
  }
  try {
    const route = await importFresh("app/api/dashboard/route.js")
    const headers = { authorization: `Basic ${Buffer.from("invented:offline-only").toString("base64")}` }
    for (const [value, expected] of [[{}, "unknown"], [state(), "recorded"], [{ drafts: [] }, "unknown"], [state([draft()]), "recorded"]]) {
      raw = value
      const loaded = await readStateWithRuntimeReport()
      assert.equal(Object.hasOwn(loaded.state, "publicationInventoryKnown"), false)
      assert.equal(buildProductHealth(loaded.state, { now, publicationInventoryKnown: loaded.publicationInventoryKnown }).publication_cadence.today.status, expected)
      const response = await route.GET(new Request("http://localhost/api/dashboard", { headers }))
      assert.equal(response.status, 200)
      const payload = await response.json()
      assert.equal(payload.stateError, undefined)
      assert.equal(payload.productHealth.publication_cadence.inventory_known, expected === "recorded")
    }
    assert.equal(reads, 8)
  } finally {
    globalThis.fetch = originalFetch
    for (const key of keys) if (saved[key] === undefined) delete process.env[key]; else process.env[key] = saved[key]
  }
})

test("the actual panel displays the goal and supported counts without changing publication settings", () => {
  const input = state([draft(), draft("10002", "2026-11-23T14:00:00Z")])
  const before = structuredClone(input)
  const health = buildProductHealth(input, { now })
  const html = renderToStaticMarkup(React.createElement(ProductHealthPanel, { health }))
  assert.match(html, /Goal: 4–6 per day/)
  assert.match(html, /Today \(UTC\): 1 · Last 24 hours: 2/)
  assert.match(html, /Closest recorded gap ending in the last 24 hours · 21h \(2h target\)/)
  assert.match(html, /Last seven completed UTC days/)
  assert.match(html, /datetime="2026-11-23">2026-11-23<\/time> · 1 · Below range/i)
  assert.match(html, /Drafts and send attempts are not posts/)
  assert.deepEqual(input, before)
  const unknown = renderToStaticMarkup(React.createElement(ProductHealthPanel, { health: buildProductHealth({}, { now }) }))
  assert.match(unknown, /Today \(UTC\): Unknown/)
})
