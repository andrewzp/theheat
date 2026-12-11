// W16.1/W16.2: weekly evidence joins and one supported improvement, from invented retained state only.
import test from "node:test"
import assert from "node:assert/strict"
import { draftIdentity } from "../lib/draft-revisions.js"
import { buildWeeklyReview, weeklyReviewMarkdown } from "../lib/weekly-review.js"

const asOf = "2026-10-30T12:00:00.000Z"
function state(extra = {}) {
  const d = { id: "invented-draft", event_id: "invented-event", status: "posted", publish_outcome: "confirmed", tweet_id: "1234567890",
    text: "Invented Port Example forecast text.", content_revision: 1, posted_at: "2026-10-29T12:00:00.000Z" }
  return { drafts: [d], publish_ledger: { [d.event_id]: { ...draftIdentity(d), text: d.text, tweet_id: d.tweet_id, phase: "confirmed",
    intent_id: "10a97d68-2e51-4998-92ed-f830863f7218" } }, ...extra }
}
function sample(draft, hours, counts, extra = {}) {
  return {
    schema_version: 1,
    tweet_id: draft.tweet_id,
    source: "x_api.public_metrics",
    posted_at: draft.posted_at,
    sampled_at: new Date(Date.parse(draft.posted_at) + hours * 3600000).toISOString(),
    post_time_basis: "x_api.created_at",
    post_time_status: "recorded",
    post_age_seconds: hours * 3600,
    published_revision_status: "recorded",
    published_text_sha256: draftIdentity(draft).text_sha256,
    counts,
    ...extra,
  }
}
const RUN = { started_at: "2026-10-30T01:00:00Z", sources: [
  { source: "gpm_imerg", status: "failed", error: "EARTHDATA_TOKEN expired 2026-08-22T15:18:07Z" },
  { source: "leaderboard", status: "degraded", observed: 638, promoted: 0, note: "hot10_short_slate: 0 of 10 required qualified locations" },
  { source: "air_quality", status: "success", observed: 624, promoted: 2, details: { aq_availability: { requested_cities: 633, observed_cities: 624 } } },
] }

test("missing inputs produce a useful partial report, never zeros", () => {
  const r = buildWeeklyReview({ state: state(), asOf })
  assert.equal(r.evidence.source_outcomes.status, "unavailable")
  assert.equal(r.evidence.cost_reconciliation.status, "unavailable")
  assert.equal(r.evidence.post_age_outcomes.metrics_available, false)
  assert.equal(r.evidence.post_age_outcomes.posts[0].status, "unavailable")
  assert.equal(r.improvement.kind, "none")
  assert.equal(r.improvement.automatic_changes, false)
})

test("source outcomes, stage failures and post-age samples are joined from retained evidence", () => {
  const s = state({ run_history: [RUN],
    suppressions: [...Array(4)].map((_, i) => ({ ts: `2026-10-2${8 + (i % 2)}T0${i}:00:00Z`, stage: "fact_check", source: "air_quality" }))
      .concat([{ ts: "2026-10-01T00:00:00Z", stage: "critic" }]),
  })
  const draft = s.drafts[0]
  s.tweet_metrics = { [draft.tweet_id]: { samples: {
    a: sample(draft, 20, { likes: 3, retweets: 1 }),
    b: sample(draft, 70, { likes: 9, retweets: 2 }, { posted_at: "2026-10-29T08:00:00-04:00" }),
    c: sample(draft, 100, { likes: 11, retweets: 2 }),
  } } }
  const r = buildWeeklyReview({ state: s, asOf: "2026-11-02T12:00:00Z" })
  const rows = Object.fromEntries(r.evidence.source_outcomes.rows.map(row => [row.source, row]))
  assert.equal(rows.gpm_imerg.state, "access_expired")
  assert.equal(rows.air_quality.universe_checked, 633)
  assert.equal(r.evidence.stage_failures.counts.fact_check, 4)
  assert.equal(r.evidence.stage_failures.counts.critic, 0)  // Outside the window.
  const age = r.evidence.post_age_outcomes.posts[0]
  assert.equal(age.samples, 2)
  assert.deepEqual([age.within_24h.post_age_hours, age.within_24h.counts.likes, age.within_72h.counts.likes], [20, 3, 9])
  assert.equal(r.improvement.kind, "owner_action")
  assert.match(r.improvement.proposed_change, /Renew the expired credential/)
})

for (const [name, changed] of [
  ["another post", { tweet_id: "1234567891" }],
  ["receipt time proxy", { post_time_basis: "receipt.confirmed_at" }],
  ["incorrect age", { post_age_seconds: 12 }],
  ["negative age", { post_age_seconds: -1 }],
  ["report cutoff", { sampled_at: asOf, post_age_seconds: 24 * 3600 }],
  ["future collection", { sampled_at: "2026-10-30T12:00:01Z", post_age_seconds: 24 * 3600 + 1 }],
  ["conflicting published text", { published_text_sha256: "a".repeat(64) }],
  ["unknown counts", { counts: { likes: -1, impressions: null } }],
]) test(`post-age metrics exclude ${name}`, () => {
  const s = state(), draft = s.drafts[0]
  s.tweet_metrics = { [draft.tweet_id]: { samples: { a: sample(draft, 20, { likes: 0 }, changed) } } }
  const outcomes = buildWeeklyReview({ state: s, asOf }).evidence.post_age_outcomes
  assert.equal(outcomes.metrics_available, false)
  assert.deepEqual(outcomes.posts[0], {
    tweet_id: draft.tweet_id, samples: 0, within_24h: null, within_72h: null, status: "unavailable",
  })
})

test("exact sample duplicates count once and same-time conflicts hold both", () => {
  const s = state(), draft = s.drafts[0], observation = sample(draft, 20, { likes: 0 })
  s.tweet_metrics = { [draft.tweet_id]: { samples: { a: observation, b: structuredClone(observation) } } }
  const build = () => buildWeeklyReview({ state: s, asOf }).evidence.post_age_outcomes.posts[0]
  assert.equal(build().samples, 1)
  assert.equal(build().within_24h.counts.likes, 0)
  s.tweet_metrics[draft.tweet_id].samples.b.counts.likes = 1
  assert.equal(build().samples, 0)
  assert.equal(build().within_24h, null)
})

test("conflicting revisions at or after the cutoff cannot erase a past sample", () => {
  const s = state(), draft = s.drafts[0]
  const past = sample(draft, 20, { likes: 3 })
  s.tweet_metrics = { [draft.tweet_id]: { samples: { past } } }
  const build = () => buildWeeklyReview({ state: s, asOf }).evidence.post_age_outcomes
  const before = build()
  for (const hours of [24, 25]) {
    s.tweet_metrics[draft.tweet_id].samples.future = sample(
      draft, hours, { likes: 999 }, { published_text_sha256: "a".repeat(64) },
    )
    assert.deepEqual(build(), before)
  }
})

test("different validated platform creation times hold both ages", () => {
  const s = state(), draft = s.drafts[0]
  s.tweet_metrics = { [draft.tweet_id]: { samples: {
    first: sample(draft, 20, { likes: 3 }),
    second: sample(draft, 22, { likes: 4 }, {
      posted_at: "2026-10-29T13:00:00Z",
      post_age_seconds: 21 * 3600,
    }),
  } } }
  const outcomes = buildWeeklyReview({ state: s, asOf }).evidence.post_age_outcomes
  assert.equal(outcomes.metrics_available, false)
  assert.deepEqual(outcomes.posts[0], {
    tweet_id: draft.tweet_id, samples: 0, within_24h: null, within_72h: null, status: "conflict",
  })
})

function matchedAgeState() {
  const saved = { drafts: [], publish_ledger: {}, tweet_metrics: {} }
  for (const [id, type] of [["101", "coastal_observed_report"], ["102", "coastal_observed_report"],
    ["103", "observed_metar_gust"], ["104", "observed_metar_gust"]]) {
    const draft = { ...state().drafts[0], id: "draft-" + id, event_id: "event-" + id, type,
      tweet_id: id, posted_at: "2026-10-26T12:00:00.000Z" }
    saved.drafts.push(draft)
    saved.publish_ledger[draft.event_id] = { ...draftIdentity(draft), text: draft.text, tweet_id: id,
      phase: "confirmed", intent_id: "10a97d68-2e51-4998-92ed-f830863f7" + id }
    saved.tweet_metrics[id] = { samples: {} }
  }
  return saved
}

const pairs = saved => buildWeeklyReview({ state: saved, asOf }).evidence.post_age_outcomes.same_type_impressions
const setSamples = (state, id, values) => {
  const draft = state.drafts.find(row => row.tweet_id === id)
  state.tweet_metrics[id].samples = Object.fromEntries(values.map(([age, impressions, change], index) =>
    ["sample-" + index, sample(draft, age, { impressions }, change)]))
}

test("weekly review prints one nearest-age impression pair per story type and age band", () => {
  const saved = matchedAgeState()
  setSamples(saved, "101", [[10, 0], [20, 1000], [48, 2]])
  setSamples(saved, "102", [[10.5, 4], [21.25, 9000], [48.75, 8]])
  setSamples(saved, "103", [[10.1, 99]])
  setSamples(saved, "104", [[13, 99]])
  const result = pairs(saved)
  const [firstDay, throughThirdDay] = result.windows
  const [coast, gust] = firstDay.rows
  assert.equal(result.known_story_type_posts, 4)
  assert.equal(coast.receipt_posts, 2)
  assert.equal(coast.posts_with_samples, 2)
  assert.deepEqual(coast.closest_pair, {
    age_gap_seconds: 1800,
    samples: [{ tweet_id: "101", post_age_seconds: 36000, impressions: 0 },
      { tweet_id: "102", post_age_seconds: 37800, impressions: 4 }],
  })
  assert.equal(gust.posts_with_samples, 2)
  assert.equal(gust.closest_pair, null)
  assert.deepEqual(throughThirdDay.rows[0].closest_pair, {
    age_gap_seconds: 2700,
    samples: [{ tweet_id: "101", post_age_seconds: 172800, impressions: 2 },
      { tweet_id: "102", post_age_seconds: 175500, impressions: 8 }],
  })
  assert.match(weeklyReviewMarkdown(buildWeeklyReview({ state: saved, asOf })),
    /\| coastal observed report \| 1–24 h \| 2\/2 \| 0 at 10\.00 h · 4 at 10\.50 h \|/)
  assert.equal(buildWeeklyReview({ state: saved, asOf }).decision.promotion, "HOLD")
  saved.drafts.reverse()
  for (const entry of Object.values(saved.tweet_metrics)) entry.samples = Object.fromEntries(Object.entries(entry.samples).reverse())
  assert.deepEqual(pairs(saved), result)
})

test("matched ages refuse guessed story types, unbound receipts, absent counts and conflicting sample clocks", () => {
  const saved = matchedAgeState()
  setSamples(saved, "101", [[10, 2]])
  setSamples(saved, "102", [[10.5, 5], [11, 6, {
    posted_at: "2026-10-26T12:30:00.000Z", post_age_seconds: 10.5 * 3600,
  }]])
  setSamples(saved, "103", [[10, null]])
  setSamples(saved, "104", [[10.5, 10]])
  saved.drafts.find(draft => draft.tweet_id === "104").type = "coastal_observed_report"
  const result = pairs(saved), [coast, gust] = result.windows[0].rows
  assert.equal(result.known_story_type_posts, 3) // Changed draft is outside exact delivery inventory.
  assert.equal(coast.posts_with_samples, 1)
  assert.equal(coast.closest_pair, null)
  assert.equal(gust.posts_with_samples, 0)
  assert.equal(gust.closest_pair, null)
})

test("matched ages use disjoint age bands and a strict cutoff", () => {
  const saved = matchedAgeState()
  setSamples(saved, "101", [[1, 1], [24, 2], [72, 3]])
  setSamples(saved, "102", [[1.05, 4], [23, 5], [71, 6], [96, 9, { published_text_sha256: "a".repeat(64) }]])
  const [earlier, later] = pairs(saved).windows
  assert.equal(earlier.rows[0].closest_pair.age_gap_seconds, 3600)
  assert.deepEqual(earlier.rows[0].closest_pair.samples.map(row => row.impressions), [5, 2])
  assert.equal(later.rows[0].closest_pair.age_gap_seconds, 3600)
  assert.deepEqual(later.rows[0].closest_pair.samples.map(row => row.impressions), [6, 3])
})

test("selection order: owner access, then missing inputs, then a repeated local rejection", () => {
  const withoutOwner = { ...RUN, sources: RUN.sources.slice(1) }
  const input = buildWeeklyReview({ state: state({ run_history: [withoutOwner] }), asOf })
  assert.equal(input.improvement.kind, "source_uncertainty")
  assert.match(input.improvement.proposed_change, /build_normals/)
  const healthy = { ...RUN, sources: [RUN.sources[2]] }
  const local = buildWeeklyReview({ state: state({ run_history: [healthy], suppressions: [...Array(3)].map((_, i) => ({ ts: `2026-10-29T0${i}:00:00Z`, stage: "critic" })) }), asOf })
  assert.equal(local.improvement.kind, "local_repair")
  assert.match(local.improvement.issue, /3 candidates were rejected at critic/)
  assert.equal(local.improvement.publication_authorized, false)
})

test("a supplied cost reconciliation is carried without inventing totals", () => {
  const r = buildWeeklyReview({ state: state(), asOf, costReconciliation: { coverage: "partial", discrepancies: 2, unmatched_charges: 1 } })
  assert.deepEqual(r.evidence.cost_reconciliation, { status: "supplied", coverage: "partial", discrepancies: 2, reconciled_total_usd: null, unmatched_charges: 1 })
  assert.match(weeklyReviewMarkdown(r), /cost reconciliation supplied/)
  assert.equal(r.decision.promotion, "HOLD")
})

test("weekly source evidence uses the newest completed collection before the report cutoff", () => {
  const collected = { ...structuredClone(RUN), id: "collected", mode: "both",
    ended_at: "2026-10-30T01:06:00Z" }
  collected.sources.unshift({ source: "load_cities", status: "success", observed: 633, promoted: 633 })
  const notYetFinished = { ...structuredClone(collected), id: "after-cutoff",
    started_at: "2026-10-30T11:59:00Z", ended_at: asOf,
    sources: [{ source: "gpm_imerg", status: "success", observed: 1 }] }
  const sender = { id: "sender", mode: "auto_publish_due",
    started_at: "2026-10-30T03:00:00Z", ended_at: "2026-10-30T03:01:00Z",
    sources: [{ source: "auto_publish_due", status: "success", promoted: 3 }] }
  const result = buildWeeklyReview({ state: state({ run_history: [notYetFinished, sender, collected] }), asOf })
  assert.equal(result.evidence.source_outcomes.started_at, collected.started_at)
  assert.equal(result.evidence.source_outcomes.rows.length, 3)
  assert.equal(result.evidence.source_outcomes.rows[0].source, "gpm_imerg")
  assert.equal(result.improvement.kind, "owner_action")
  assert.match(weeklyReviewMarkdown(result), /Latest retained collection has 3 source rows/)
})

test("sender-only and configuration-only history cannot establish weekly source evidence", () => {
  const result = buildWeeklyReview({ state: state({ run_history: [
    { id: "sender", mode: "auto_publish_due", started_at: RUN.started_at,
      sources: [{ source: "auto_publish_due", status: "success", observed: 20 }] },
    { ...RUN, mode: "alerts", configuration_only: true },
  ] }), asOf })
  assert.deepEqual(result.evidence.source_outcomes, { status: "unavailable", rows: null })
  assert.equal(result.improvement.kind, "none")
})
