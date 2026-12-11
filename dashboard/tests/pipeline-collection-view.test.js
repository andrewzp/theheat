import assert from "node:assert/strict"
import test from "node:test"
import { readFileSync } from "node:fs"
import { createRequire } from "node:module"
import { dirname, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { transformSync } from "next/dist/build/swc/index.js"
import { collectionVolumes, latestCollectionRun } from "../lib/collection-history.js"
import { selectionTrace } from "../lib/selection-trace.js"
import { buildSourceHealthPayload } from "../lib/source-health.js"
import { textHash } from "../lib/draft-revisions.js"

const require = createRequire(import.meta.url)
const components = new Map()

function loadComponent(filename) {
  if (filename.endsWith(".json")) return JSON.parse(readFileSync(filename, "utf8"))
  if (components.has(filename)) return components.get(filename).exports
  const module = { exports: {} }
  components.set(filename, module)
  const code = transformSync(readFileSync(filename, "utf8"), {
    filename,
    jsc: { parser: { syntax: "ecmascript", jsx: true }, target: "es2022", transform: { react: { runtime: "automatic" } } },
    module: { type: "commonjs" },
  }).code
  const localRequire = name => name.startsWith(".") ? loadComponent(resolve(dirname(filename), name)) : require(name)
  new Function("require", "module", "exports", code)(localRequire, module, module.exports)
  return module.exports
}

const { PipelineView } = loadComponent(fileURLToPath(new URL("../app/components/PipelineView.js", import.meta.url)))
const { SourcesView } = loadComponent(fileURLToPath(new URL("../app/components/SourcesView.js", import.meta.url)))

test("the Sources view distinguishes queued candidates, cap decisions, and source failures", () => {
  const state = {
    candidates_log: [{ event_id: "queued" }, { event_id: "held" }],
    suppressions: [{ event_id: "held", stage: "triage_cap", reasons: ["global_cap=1"] }],
    drafts: [
      { event_id: "confirmed", status: "posted", tweet_id: "111", text: "Invented weather story.",
        created_at: "2026-12-01T01:00:00Z" },
      { event_id: "older", status: "posted", tweet_id: "222", text: "Invented earlier issue.",
        publish_outcome: "confirmed", created_at: "2026-12-01T01:00:00Z", posted_at: "2026-12-01T01:50:00Z" },
      { event_id: "uncertain", status: "posted", receipt: true },
    ],
    publish_ledger: {
      confirmed: { phase: "confirmed", tweet_id: "111", text: "Invented weather story.",
        text_sha256: textHash("Invented weather story."), confirmed_at: "2026-12-01T01:30:00Z" },
      older: { tweet_id: "222", intent_id: "invented-older-attempt", at: "2026-12-01T01:40:00Z" },
    },
    run_history: [{ mode: "alerts", started_at: "2026-12-01T01:59:00Z", sources: [
      { source: "gpm_imerg", status: "failed" },
    ] }],
  }
  const payload = buildSourceHealthPayload(state, { asOf: "2026-12-01T05:00:00Z" })
  const html = renderToStaticMarkup(createElement(SourcesView, { ...payload, trace: payload.selection_trace }))
  assert.match(html, /candidate only 1/)
  assert.match(html, /not selected 1/)
  assert.match(html, /posted with matching X receipt 1/)
  assert.match(html, /legacy X receipt 1/)
  assert.match(html, /publication unverified 1/)
  assert.match(html, /Source attempts failed or skipped: gpm_imerg/)
  assert.doesNotMatch(html, /not fetched \d+|missing trace 0/i)
  const referenceTrace = selectionTrace(state, { referenceOpportunities: ["outside-reference"] })
  const linked = renderToStaticMarkup(createElement(SourcesView, { ...payload, trace: referenceTrace }))
  assert.match(linked, /missing trace 1/)
})

test("the Pipeline view shows the newest collection and excludes inventory and metric volumes", () => {
  const state = { run_history: [
    { id: "sender", mode: "auto_publish_due", started_at: "2026-12-01T02:13:00Z" },
    { id: "combined", mode: "both", started_at: "2026-12-01T01:59:00Z", drafted_count: 0, sources: [
      { source: "load_cities", status: "success", observed: 633, promoted: 633 },
      { source: "twitter_metrics", status: "success", observed: 10, promoted: 10 },
      { source: "gpm_imerg", status: "failed", observed: 0, promoted: 0 },
      { source: "awc_observed", status: "success", observed: 9, promoted: 1 },
    ] },
    { id: "old-alerts", mode: "alerts", started_at: "2026-11-30T21:18:00Z", drafted_count: 1 },
  ] }
  const run = latestCollectionRun(state.run_history)
  assert.equal(run.id, selectionTrace(state).collection_run.id)
  const drafts = [{ id: "earlier-draft", candidates: [1, 2, 3] }]
  const html = renderToStaticMarkup(createElement(PipelineView, { run, drafts }))
  assert.match(html, /1 of 2 source attempts succeeded/)
  assert.match(html, /2026-12-01 01:59 UTC/)
  assert.match(html, /Source records reported<\/h2><div class="stat">9<\/div>/)
  assert.match(html, /1 promoted · 0 drafts saved/)
  assert.match(html, /drafts waiting now/)
  assert.match(html, /load_cities/)
  assert.match(html, /workflow step/)
  assert.doesNotMatch(html, /633|3-5 variants|queue updated/)
})

test("sender-only history does not render a zero-result collection", () => {
  const run = latestCollectionRun([{ id: "sender", mode: "auto_publish_due" }])
  const html = renderToStaticMarkup(createElement(PipelineView, { run }))
  assert.match(html, /No retained collection source data/)
  assert.doesNotMatch(html, /Latest saved collection|0 drafts saved/)
})

test("collection selection keeps the newer combined run ahead of alerts and skips sender runs", () => {
  const sender = { mode: "auto_publish_due", sources: [{ source: "auto_publish_due" }] }
  const configuration = { mode: "alerts", configuration_only: true }
  const combined = { mode: "both", sources: [{ source: "awc_observed" }] }
  const older = { mode: "alerts", sources: [{ source: "load_cities" }] }
  assert.equal(latestCollectionRun([sender, configuration, combined, older]), combined)
  assert.equal(latestCollectionRun([sender, configuration]), null)
  const oldSourceRun = { sources: [{ source: "awc_observed" }] }
  assert.equal(latestCollectionRun([{ sources: [{ source: "load_cities" }] }, oldSourceRun]), oldSourceRun)
})

test("the Pipeline and selection trace skip a paused receipt and hold a conflicting receipt", () => {
  const actual = { id: "collected", mode: "alerts", started_at: "2026-12-01T03:00:00Z",
    sources: [{ source: "gpm_imerg", status: "success" }] }
  const skipped = { id: "paused", mode: "both", started_at: "2026-12-01T06:30:00Z",
    collection_paused: true, sources: [], source_count: 0, drafted_count: 0 }
  assert.equal(latestCollectionRun([skipped, actual]), actual)
  assert.equal(selectionTrace({ run_history: [skipped, actual] }).collection_run.id, actual.id)
  for (const conflict of [
    { collection_paused: "true" }, { sources: actual.sources }, { failure_count: 1 },
  ]) {
    const history = [{ ...skipped, ...conflict }, actual]
    assert.equal(latestCollectionRun(history), null)
    assert.equal(selectionTrace({ run_history: history }).collection_run, null)
  }
})

test("run volumes exclude workflow metadata and keep missing counts distinct from zero", () => {
  const input = { drafted_count: 0, sources: [
    { source: "load_cities", observed: 633, promoted: 633 },
    { source: "twitter_metrics", observed: 10, promoted: 10 },
    { source: "automatic_selection", observed: 81, promoted: 81 },
    { source: "awc_observed", observed: 2, promoted: 0 },
    { source: "legacy_weather_adapter", observed: 3, promoted: 1 },
    { source: "gpm_imerg", observed: null, promoted: "100" },
  ] }
  const before = structuredClone(input)
  assert.deepEqual(collectionVolumes(input), { observed: 5, promoted: 1, drafted: 0 })
  assert.deepEqual(input, before)
  assert.deepEqual(collectionVolumes({ sources: input.sources.slice(0, 3) }), {
    observed: null, promoted: null, drafted: null,
  })
})
