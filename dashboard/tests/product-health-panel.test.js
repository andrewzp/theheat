import test from "node:test"
import assert from "node:assert/strict"
import React from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { ProductHealthPanel } from "../app/components/ProductHealthPanel.js"
import { buildProductHealth } from "../lib/product-health.js"

function render(props) { return renderToStaticMarkup(React.createElement(ProductHealthPanel, props)) }

test("operating status explains the completed collection that tried writing and saved zero drafts", () => {
  const now = Date.parse("2026-12-01T16:10:00Z")
  const selection = { source: "gpm_imerg", status: "success", observed: 633, promoted: 1, writer_attempted: 1, drafted: 0 }
  const collection = { id: "invented-alerts", mode: "alerts", status: "success",
    started_at: "2026-12-01T15:56:00Z", ended_at: "2026-12-01T16:00:00Z",
    sources: [selection], source_count: 1, drafted_count: 0 }
  const sender = { ...collection, id: "invented-sender", mode: "auto_publish_due",
    started_at: "2026-12-01T16:01:00Z", ended_at: "2026-12-01T16:02:00Z" }
  const exact = { run_id: collection.id, source: "alerts", ts: "2026-12-01T15:59:00Z", stage: "fact_check",
    reasons: ["private rejected wording"] }
  const match = (run_history, suppressions = [exact]) => {
    const state = { drafts: [], publish_ledger: {}, run_history, suppressions }
    return render({ health: buildProductHealth(state, { now }) })
  }
  const saved = match([sender, collection])
  assert.match(saved, /Latest completed collection/)
  assert.match(saved, /1 writer attempt · 0 drafts saved/)
  assert.match(saved, /Recorded hold · factual check/)
  assert.match(saved, /datetime="2026-12-01T15:56:00.000Z"/i)
  assert.doesNotMatch(saved, /private rejected wording/)
  const paused = { ...sender, id: "invented-paused", mode: "alerts", collection_paused: true,
    sources: [], source_count: 0, drafted_count: 0 }
  assert.match(match([paused, sender, collection]), /1 writer attempt · 0 drafts saved/)
  assert.doesNotMatch(match([{ ...paused, sources: [selection] }, collection]), /Latest completed collection/)
  const unrelated = [
    { ...exact, run_id: sender.id }, { ...exact, ts: sender.started_at },
    { ...exact, stage: "<script>untrusted stop</script>" }, { ...exact, source: "unrelated" },
  ]
  for (const row of unrelated) {
    const markup = match([sender, collection], [row])
    assert.match(markup, /1 writer attempt · 0 drafts saved/)
    assert.doesNotMatch(markup, /Recorded hold|untrusted stop/)
  }
  const incomplete = { ...collection, ended_at: null }
  assert.doesNotMatch(match([incomplete]), /1 writer attempt · 0 drafts saved/)
  const duplicate = { ...collection, sources: [selection, { ...selection }], source_count: 2 }
  assert.doesNotMatch(match([duplicate]), /0 drafts saved|Recorded hold/)
  const inconsistent = { ...collection, drafted_count: 1 }
  assert.match(match([inconsistent]), /Draft saves unavailable/)
  assert.doesNotMatch(match([inconsistent]), /Recorded hold/)
  const drafts = { ...collection, sources: [{ ...selection, drafted: 1 }], drafted_count: 1 }
  assert.match(match([drafts]), /1 writer attempt · 1 draft saved/)
  assert.doesNotMatch(match([drafts]), /Recorded hold/)
})

test("operating status links only to a dated, receipt-backed X post", () => {
  const now = Date.parse("2026-12-01T16:10:00Z")
  const draft = { id: "invented-approved", status: "approved", tweet_id: "10001",
    created_at: "2026-12-01T16:00:00Z", posted_at: "2026-12-01T16:05:00Z" }
  const markup = (drafts, publish_ledger = {}) => render({ health: buildProductHealth({ drafts, publish_ledger }, { now }) })
  assert.doesNotMatch(markup([draft]), /x\.com\/i\/web\/status/)
  assert.doesNotMatch(markup([], { event: { phase: "not_sent", tweet_id: "10001", confirmed_at: draft.posted_at } }), /x\.com\/i\/web\/status/)
  assert.doesNotMatch(markup([{ ...draft, status: "posted", tweet_id: "unexpected" }]), /x\.com\/i\/web\/status/)
  assert.match(markup([{ ...draft, status: "posted" }]),
    /href="https:\/\/x\.com\/i\/web\/status\/10001" aria-label="Open the latest recorded X post"/)
})

test("panel explains the latest rejected draft's retained window and text hold without implying approval", () => {
  const value = buildProductHealth({ drafts: [{ id: "draft_latest", created_at: "2026-09-08T17:00:00Z",
    status: "rejected", text: "x".repeat(201), rejected_reason: "awc_source_window_elapsed" }], publish_ledger: {} },
  { now: Date.parse("2026-09-08T18:00:00Z") })
  const markup = render({ health: value })
  assert.match(markup, /data-latest-draft-disposition="rejected"/)
  assert.match(markup, /Latest saved draft: rejected/)
  assert.match(markup, /airport observations expired/i)
  assert.match(markup, /200 characters/)
  assert.doesNotMatch(markup, /xxxxx|Approved to post|publishing has recovered/)
})

test("latest draft panel keeps ambiguous and unknown outcomes distinct and never renders arbitrary reason strings", () => {
  const draft = { id: "invented", created_at: "2026-09-08T17:00:00Z", status: "rejected", text: "A short fact.",
    automatic_text_hold: "automatic_text_over_200_scalars", rejected_reason: "<script>private-reason</script>",
    post_error: "Observed airport report needs fresh source review: awc_source_changed" }
  const state = buildProductHealth({ drafts: [draft], publish_ledger: {} }, { now: Date.parse("2026-09-08T18:00:00Z") })
  const markup = render({ health: state })
  assert.match(markup, /Current text no longer has that automatic text hold/)
  assert.match(markup, /Last recorded send hold: the airport source changed at recheck/)
  assert.doesNotMatch(markup, /private-reason|<script>/)
  assert.match(render({ health: { ...state, latest_saved_draft: { status: "ambiguous" } } }), /cannot be uniquely identified/)
  assert.match(render({ health: { ...state, latest_saved_draft: { status: "unknown" } } }), /outcome is unavailable/)
})
const health = {
  milestones: { post_confirmed: { at: "2026-07-23T12:00:00Z", age_hours: 47 * 24 } },
  queue: { waiting_count: 2, unresolved_publish_count: 1, oldest_waiting_at: "2026-06-11T12:00:00Z", oldest_waiting_age_hours: 90 * 24 },
  writer: { status: "unknown", notes: ["No retained writer call proves current access."] },
  metrics: { status: "inactive", lookback_days: 30, eligible_post_count: 0, notes: ["No retained receipt-backed post is within the collection window."] },
}

test("missing operating evidence renders unknown instead of a zero healthy dashboard", () => {
  const markup = render({})
  assert.match(markup, /Operating evidence is unavailable/)
  assert.doesNotMatch(markup, /0 waiting|0 unresolved|healthy<\/|Present/)
})

test("dashboard storage status reports the byte limit and keeps oversized evidence readable", () => {
  const size = (bytes, limit_bytes = 8 * 1024 * 1024) => render({
    health: { ...health, state_edit_capacity: { bytes, limit_bytes } },
  })
  assert.match(size(7211694), /6\.88 of 8 MiB used/)
  assert.match(size(8 * 1024 * 1024 + 1), /Dashboard edits are blocked by the 8 MiB byte limit. Saved drafts remain viewable\./)
  assert.doesNotMatch(size("7211694"), /Dashboard edit capacity/)
  assert.doesNotMatch(render({ health }), /Dashboard edit capacity/)
})

test("panel exposes old queue, uncertain delivery and inactive metrics without treating missing data as zero", () => {
  const markup = render({ health, config: { status: "unknown" } })
  assert.match(markup, /2 waiting · 1 unresolved deliveries/)
  assert.match(markup, /90d ago/)
  assert.match(markup, /Writing pipeline · unknown/)
  assert.match(markup, /Engagement collection · inactive/)
  assert.match(markup, /Latest dated X receipt/)
  assert.match(markup, /47d ago/)
  assert.match(markup, /<summary>Bot settings and evidence · unknown/)
  assert.match(markup, /Last saved draft<\/dt><dd>Unknown/)
  assert.doesNotMatch(markup, /0 likes|self-heal will|claude-sonnet/)
})

test("panel labels stale views and credential presence separately from successful access", () => {
  const markup = render({ health, stale: true, config: {
    status: "stale", writer_model: "recorded-writer", flags: { autoship_on_critic_pass: false },
    credentials_present: { anthropic: true, twitter: false },
  } })
  assert.match(markup, /Refresh failed/)
  assert.match(markup, /Present · access unverified/)
  assert.match(markup, /twitter<\/dt><dd>Missing/)
  assert.match(markup, /Automatic scheduling after critic pass<\/dt><dd>Off/)
  assert.match(markup, /recorded-writer/)
})

test("configuration-only refresh cannot claim continued ingestion or successful provider access", () => {
  const markup = render({ health, config: { status: "recorded", report_kind: "configuration_only",
    flags: { automatic_publication_enabled: false } } })
  assert.match(markup, /Configuration refreshed only/)
  assert.match(markup, /did not collect stories, write drafts or verify provider access/)
  assert.doesNotMatch(markup, /Ingestion and review continue/)
})

const observationClock = Date.parse("2026-11-17T07:00:00Z")
function publicationEvidence(at) {
  return buildProductHealth({ drafts: [], publish_ledger: at === null ? {} : {
    invented: { phase: "confirmed", tweet_id: "123456789", confirmed_at: at },
  }, source_health: { awc_observed: { runs: [{ ts: "2026-11-17T06:59:00Z", status: "success", observed: 1 }] } } },
  { now: observationClock })
}

test("enabled publication with fresh collection but old receipt needs visible attention", () => {
  const value = publicationEvidence("2026-11-13T07:00:00Z")
  assert.equal(value.milestones.source_observed.age_hours, 1 / 60)
  const markup = render({ health: value, config: { flags: { automatic_publication_enabled: true } } })
  assert.match(markup, /data-publication-evidence="old_receipt"/)
  assert.match(markup, /No recent dated X receipt in saved data/)
  assert.match(markup, /latest dated receipt is 4d ago/)
  assert.doesNotMatch(markup, /X is down|healthy|publishing has recovered/)
})

test("enabled publication with missing or invalid receipt clocks stays unverified", () => {
  for (const at of [null, "not-a-clock", "2026-11-18T07:00:00Z", "2026-11-31T07:00:00Z"]) {
    const value = publicationEvidence(at)
    const markup = render({ health: value, config: { flags: { automatic_publication_enabled: true } } })
    assert.match(markup, /data-publication-evidence="undated_receipt"/)
    assert.match(markup, /No dated X receipt is available in saved data/)
    assert.doesNotMatch(markup, /0 posts|No posts were published|publishing has recovered/)
  }
})

test("publication attention threshold changes no receipt, pause or stale-view semantics", () => {
  const config = { flags: { automatic_publication_enabled: true } }
  const recent = render({ health: publicationEvidence("2026-11-16T07:00:01Z"), config })
  assert.doesNotMatch(recent, /data-publication-evidence=/)
  assert.doesNotMatch(recent, /healthy|publishing has recovered/)
  const boundary = render({ health: publicationEvidence("2026-11-16T07:00:00Z"), config, stale: true })
  assert.match(boundary, /data-publication-evidence="old_receipt"/)
  assert.match(boundary, /Refresh failed · showing the last loaded evidence/)
  for (const flags of [{}, { automatic_publication_enabled: false }]) {
    const markup = render({ health: publicationEvidence(null), config: { flags } })
    assert.doesNotMatch(markup, /data-publication-evidence=/)
    assert.match(markup, /publication paused|publication state is unverified/)
  }
})
