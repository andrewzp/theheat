import assert from "node:assert/strict"
import { spawnSync } from "node:child_process"
import { readFileSync } from "node:fs"
import { createRequire } from "node:module"
import { dirname, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import test from "node:test"
import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { transformSync } from "next/dist/build/swc/index.js"
import { buildSourceHealthPayload } from "../lib/source-health.js"
import { buildWeeklyReview } from "../lib/weekly-review.js"

const output = spawnSync(process.env.THEHEAT_TEST_PYTHON || "python3", ["-m", "dashboard.tests.fixtures.rainfall_grid_hold_producer"], {
  cwd: fileURLToPath(new URL("../../", import.meta.url)), encoding: "utf8", timeout: 20000,
  env: { PATH: process.env.PATH, PYTHON_DOTENV_DISABLED: "1", PYTHONDONTWRITEBYTECODE: "1", LC_ALL: "C", LANG: "C", NO_PROXY: "*", no_proxy: "*" },
})
assert.equal(output.status, 0, output.stderr)
const fixtures = JSON.parse(output.stdout)
const copy = name => structuredClone(fixtures[name])
const row = state => state.run_history[0].sources[0]
const projected = state => buildSourceHealthPayload(state, { asOf: "2026-11-16T17:02:00Z" }).sources.find(s => s.source === "gpm_imerg")
const labels = { time: "source time metadata", units: "precipitation units", axes: "coordinate axes", counts: "dataset structure", scaling: "packed or scaled data" }

test("actual HTTP/HDF5 collector and durable rows explain an inland refusal without inventing zero weather", () => {
  for (const [name, label] of Object.entries(labels)) {
    const state = copy(name), before = structuredClone(state), outcome = projected(state).outcome
    assert.equal(outcome.state, "rainfall_grid_held")
    assert.match(outcome.detail, /Saved inland rainfall scan held:/)
    assert.ok(outcome.detail.includes(label), outcome.detail)
    assert.match(outcome.detail, /1 input rows; 0 qualified events; 0 nominated; 0 queued/)
    assert.deepEqual(state, before)
  }
  assert.equal(projected(copy("city")).outcome.state, "supplying")
  assert.match(projected(copy("city")).outcome.detail, /Saved inland rainfall scan held:/)
  assert.doesNotMatch(projected(copy("qualified")).outcome.detail, /scan held/)
})

test("legacy, unknown and malformed codes never render supplied strings or claim qualification", () => {
  for (const change of [
    d => { delete d.hold_code }, d => { d.hold_code = "<script>private-token</script>" },
    d => { d.hold_code = "constructor" }, d => { d.hold_code = { toString: "private-token" } },
  ]) {
    const state = copy("time")
    change(row(state).details.rainfall_grid_discovery)
    const out = projected(state).outcome
    assert.equal(out.state, "rainfall_grid_held")
    assert.match(out.detail, /specific cause was not retained/)
    assert.doesNotMatch(JSON.stringify(out), /private-token|<script>|constructor/)
  }
  const extra = copy("time")
  row(extra).details.rainfall_grid_discovery.prose = "private-token"
  assert.equal(projected(extra).outcome.state, "alternate_served")
  assert.doesNotMatch(JSON.stringify(projected(extra).outcome), /private-token|Saved inland rainfall scan held/)
})

test("a mismatched durable source interval cannot lend currency to the scan or nomination", () => {
  const state = copy("time")
  state.source_health.gpm_imerg.runs.at(-1).ts = "2026-11-16T17:01:30Z"
  const out = projected(state).outcome
  assert.equal(out.state, "alternate_served")
  assert.doesNotMatch(JSON.stringify(out), /Saved inland rainfall scan held/)
})

test("NASA's actual grid recheck refusal is visible for an otherwise supplying source", () => {
  const state = copy("recheck"), before = structuredClone(state)
  const [rejection] = state.suppressions.filter(row => row.stage === "rainfall_source")
  assert.equal(rejection.run_id, state.run_history[0].id)
  assert.equal(rejection.source, "gpm_imerg")
  assert.deepEqual(rejection.reasons, ["rainfall_current_source_access_refused"])
  assert.equal(row(state).promoted, 1)
  assert.equal(row(state).writer_attempted, 0)
  assert.equal(row(state).drafted, 0)
  assert.equal(projected(state).outcome.state, "rainfall_recheck_hold")
  assert.match(projected(state).outcome.detail, /NASA grid access was refused during the reread/)
  assert.deepEqual(state, before)
})

test("a legacy generic recheck hold cannot be presented as an access refusal", () => {
  const state = copy("recheck")
  state.suppressions[0].reasons = ["rainfall_current_source_unavailable"]
  assert.equal(projected(state).outcome.state, "rainfall_recheck_hold")
  assert.match(projected(state).outcome.detail, /NASA grid could not be verified again before writing/)
  assert.doesNotMatch(projected(state).outcome.detail, /access was refused/)
})

test("a different run, source, stage or later outcome cannot claim the grid recheck hold", () => {
  for (const change of [
    s => { s.suppressions[0].run_id = "older-run" },
    s => { s.suppressions[0].source = "alerts" },
    s => { s.suppressions[0].stage = "writer" },
    s => { s.suppressions[0].ts = "2026-11-16T17:01:30Z" },
    s => { s.suppressions[0].ts = { toString: "unusable timestamp" } },
    s => { s.suppressions[0].event_id = "unrelated-rainfall-point" },
    s => { s.suppressions[0].reasons = ["rainfall_current_source_changed"] },
    s => { s.suppressions[0].reasons.push("rainfall_current_source_changed") },
    s => { row(s).writer_attempted = 1 },
    s => { delete row(s).writer_attempted },
    s => { s.source_health.gpm_imerg.runs.at(-1).ts = "2026-11-16T17:01:30Z" },
  ]) {
    const state = copy("recheck")
    change(state)
    assert.notEqual(projected(state).outcome.state, "rainfall_recheck_hold")
  }
})

const require = createRequire(import.meta.url), modules = new Map()
function component(filename) {
  if (modules.has(filename)) return modules.get(filename).exports
  const module = { exports: {} }
  modules.set(filename, module)
  const code = transformSync(readFileSync(filename, "utf8"), {
    filename, jsc: { parser: { syntax: "ecmascript", jsx: true }, target: "es2022", transform: { react: { runtime: "automatic" } } },
    module: { type: "commonjs" },
  }).code
  new Function("require", "module", "exports", code)(name => name.startsWith(".") ? component(resolve(dirname(filename), name)) : require(name), module, module.exports)
  return module.exports
}
const { SourcesView } = component(fileURLToPath(new URL("../app/components/SourcesView.js", import.meta.url)))

test("the real Sources tab and weekly review show the same bound grid recheck hold", () => {
  const state = copy("recheck"), asOf = "2026-11-16T17:02:00Z"
  const payload = buildSourceHealthPayload(state, { asOf })
  const markup = renderToStaticMarkup(createElement(SourcesView, payload))
  assert.match(markup, /Rainfall source recheck failed before writing/)
  assert.match(markup, /zero writer attempts and zero drafts/)
  const review = buildWeeklyReview({ state, asOf })
  assert.equal(review.evidence.source_outcomes.rows.find(row => row.source === "gpm_imerg").state, "rainfall_recheck_hold")
})

test("static rainfall timing holds are attributed to rainfall in both readers", () => {
  for (const [name, stage, reason, detail] of [
    ["short-window", "rainfall_source", "rainfall_source_insufficient_window", /automatic review delay/],
    ["expired-window", "rainfall_source", "rainfall_completed_window_expired", /source window had expired/],
    ["autoship-window", "autoship_source", "autoship_source_stale", /configured age limit/],
  ]) {
    const state = copy(name), before = structuredClone(state)
    const run = state.run_history[0], asOf = new Date(Date.parse(run.ended_at) + 1000).toISOString()
    const [hold] = state.suppressions
    assert.equal(hold.run_id, run.id)
    assert.equal(hold.source, "gpm_imerg")
    assert.equal(hold.stage, stage)
    assert.deepEqual(hold.reasons, [`pre-writer: ${reason}`])
    assert.equal(row(state).promoted, 1)
    assert.equal(row(state).writer_attempted, 0)
    assert.equal(row(state).drafted, 0)
    const payload = buildSourceHealthPayload(state, { asOf })
    const outcome = payload.sources.find(item => item.source === "gpm_imerg").outcome
    assert.equal(outcome.state, "rainfall_window_hold")
    assert.match(outcome.detail, detail)
    assert.doesNotMatch(outcome.detail, /access was refused|could not be verified again/)
    const markup = renderToStaticMarkup(createElement(SourcesView, payload))
    assert.match(markup, /Rainfall timing hold before writing/)
    const review = buildWeeklyReview({ state, asOf })
    assert.equal(review.evidence.source_outcomes.rows.find(item => item.source === "gpm_imerg").state, outcome.state)
    assert.deepEqual(state, before)
  }
})

test("rainfall timing requires the matching stage, run, event, clock and zero writer count", () => {
  for (const change of [
    (state, hold) => { hold.stage = "nws_source" },
    (state, hold) => { hold.stage = "rainfall_save_source" },
    (state, hold) => { hold.run_id = "older-run" },
    (state, hold) => { hold.event_id = "unrelated-rainfall-report" },
    (state, hold) => { hold.ts = "2026-11-17T12:00:00Z" },
    (state, hold) => { hold.reasons.push("other explanation") },
    (state, hold) => { delete hold.stage; hold.reasons = ["unrecognized reason"] },
    state => { row(state).writer_attempted = 1 },
    state => { delete row(state).writer_attempted },
  ]) {
    const state = copy("short-window"), asOf = "2026-11-17T12:01:00Z"
    change(state, state.suppressions[0])
    const outcome = buildSourceHealthPayload(state, { asOf }).sources.find(item => item.source === "gpm_imerg").outcome
    assert.notEqual(outcome.state, "rainfall_window_hold")
    const weekly = buildWeeklyReview({ state, asOf }).evidence.source_outcomes.rows.find(item => item.source === "gpm_imerg")
    assert.notEqual(weekly.state, "rainfall_window_hold")
  }
})

for (const [reason, detail] of [
  ["rainfall_spacing_exceeds_source_window", /expired before the next send allowed by post spacing/],
  ["rainfall_daily_cap_exceeds_source_window", /expired before the daily automatic posting limit reset/],
]) test(`${reason} reports a timing hold in both readers`, () => {
  const asOf = "2026-11-17T12:01:00Z"
  for (const [name, prefix] of [["short-window", "pre-writer: "], ["writer-window", ""]]) {
    const state = copy(name)
    const hold = state.suppressions.find(row => row.stage === "rainfall_source")
    hold.reasons = [`${prefix}${reason}`]
    const payload = buildSourceHealthPayload(state, { asOf })
    const outcome = payload.sources.find(item => item.source === "gpm_imerg").outcome
    assert.equal(outcome.state, "rainfall_window_hold")
    assert.match(outcome.detail, detail)
    assert.match(renderToStaticMarkup(createElement(SourcesView, payload)), /Rainfall timing hold before writing/)
    const weekly = buildWeeklyReview({ state, asOf }).evidence.source_outcomes.rows.find(item => item.source === "gpm_imerg")
    assert.equal(weekly.state, outcome.state)
    hold.stage = "rainfall_save_source"
    assert.notEqual(buildSourceHealthPayload(state, { asOf }).sources.find(item => item.source === "gpm_imerg").outcome.state,
      "rainfall_window_hold")
  }
})

test("an expired rainfall reread retains its writer or save stage in both readers", () => {
  const asOf = "2026-11-17T12:01:00Z"
  for (const [name, stage, kind, detail] of [
    ["writer-window", "rainfall_source", "rainfall_window_hold", /source window had expired before writing/],
    ["save-window", "rainfall_save_source", "rainfall_save_window_hold", /source window had expired at draft save/],
  ]) {
    const state = copy(name)
    state.suppressions.find(row => row.stage === stage).reasons = ["rainfall_completed_window_expired"]
    const outcome = buildSourceHealthPayload(state, { asOf }).sources.find(item => item.source === "gpm_imerg").outcome
    assert.equal(outcome.state, kind)
    assert.match(outcome.detail, detail)
    const weekly = buildWeeklyReview({ state, asOf }).evidence.source_outcomes.rows.find(item => item.source === "gpm_imerg")
    assert.equal(weekly.state, kind)
  }
})

test("a finished reread with too little review time retains its exact writer or save stage", () => {
  const asOf = "2026-11-17T12:01:00Z"
  for (const [name, stage, attempts, kind, label] of [
    ["writer-window", "rainfall_source", 0, "rainfall_window_hold", "Rainfall timing hold before writing"],
    ["save-window", "rainfall_save_source", 1, "rainfall_save_window_hold", "Rainfall timing hold at draft save"],
  ]) {
    const state = copy(name), before = structuredClone(state)
    const [hold] = state.suppressions.filter(row => row.stage === stage)
    assert.deepEqual(hold.reasons, ["rainfall_source_insufficient_window"])
    assert.equal(row(state).writer_attempted, attempts)
    assert.equal(row(state).drafted, 0)
    const payload = buildSourceHealthPayload(state, { asOf })
    const outcome = payload.sources.find(item => item.source === "gpm_imerg").outcome
    assert.equal(outcome.state, kind)
    assert.match(outcome.detail, /automatic review delay/)
    assert.match(renderToStaticMarkup(createElement(SourcesView, payload)), new RegExp(label))
    const weekly = buildWeeklyReview({ state, asOf }).evidence.source_outcomes.rows.find(item => item.source === "gpm_imerg")
    assert.equal(weekly.state, kind)
    assert.deepEqual(state, before)

    const conflicting = structuredClone(hold)
    conflicting.reasons = ["contradictory reason"]
    state.suppressions.push(conflicting)
    assert.notEqual(buildSourceHealthPayload(state, { asOf }).sources.find(item => item.source === "gpm_imerg").outcome.state, kind)
    state.suppressions.pop()
    hold.reasons.push("contradictory reason")
    assert.notEqual(buildSourceHealthPayload(state, { asOf }).sources.find(item => item.source === "gpm_imerg").outcome.state, kind)
    hold.reasons.pop()

    const crossed = { ...hold, stage: stage === "rainfall_source" ? "rainfall_save_source" : "rainfall_source",
      reasons: ["rainfall_current_source_access_refused"] }
    state.suppressions.push(crossed)
    assert.notEqual(buildSourceHealthPayload(state, { asOf }).sources.find(item => item.source === "gpm_imerg").outcome.state, kind)
    const conflictingWeekly = buildWeeklyReview({ state, asOf }).evidence.source_outcomes.rows.find(item => item.source === "gpm_imerg")
    assert.notEqual(conflictingWeekly.state, kind)
    crossed.event_id = crossed.event_id === "rain_report_imerg_cell_1_1_2026-11-15"
      ? "rain_report_imerg_cell_1_2_2026-11-15" : "rain_report_imerg_cell_1_1_2026-11-15"
    assert.equal(buildSourceHealthPayload(state, { asOf }).sources.find(item => item.source === "gpm_imerg").outcome.state, kind)
  }
})

test("a refused grid reread at draft save remains distinct from an unused writer slot", () => {
  const state = copy("save"), before = structuredClone(state), asOf = "2026-11-16T17:02:00Z"
  const [hold] = state.suppressions.filter(row => row.stage === "rainfall_save_source")
  assert.equal(hold.run_id, state.run_history[0].id)
  assert.equal(hold.source, "gpm_imerg")
  assert.deepEqual(hold.reasons, ["rainfall_current_source_access_refused"])
  assert.equal(row(state).writer_attempted, 1)
  assert.equal(row(state).drafted, 0)
  assert.equal(state.source_health.gpm_imerg.runs.at(-1).writer_attempted, undefined)
  const payload = buildSourceHealthPayload(state, { asOf })
  const markup = renderToStaticMarkup(createElement(SourcesView, payload))
  assert.match(markup, /Rainfall source recheck failed at draft save/)
  assert.match(markup, /one writer attempt and zero drafts/)
  assert.equal(projected(state).outcome.state, "rainfall_save_recheck_hold")
  const review = buildWeeklyReview({ state, asOf })
  assert.equal(review.evidence.source_outcomes.rows.find(row => row.source === "gpm_imerg").state, "rainfall_save_recheck_hold")
  assert.deepEqual(state, before)
})

test("save-time rainfall attribution requires a unique current refusal and one writer attempt", () => {
  const weeklyOutcome = state => buildWeeklyReview({ state, asOf: "2026-11-16T17:02:00Z" })
    .evidence.source_outcomes.rows.find(row => row.source === "gpm_imerg").state
  for (const change of [
    (s, h) => { h.run_id = "older-run" },
    (s, h) => { h.source = "alerts" },
    (s, h) => { h.stage = "rainfall_source" },
    (s, h) => { h.ts = "2026-11-16T17:01:30Z" },
    (s, h) => { h.ts = "2026-11-16T16:59:30Z" },
    (s, h) => { h.event_id = "unrelated-rainfall-point" },
    (s, h) => { h.reasons.push("rainfall_current_source_changed") },
    (s, h) => { s.suppressions.push({ ...h, id: "different", reasons: ["rainfall_current_source_unavailable"] }) },
    (s, h) => { row(s).writer_attempted = 0 },
    (s, h) => { row(s).writer_attempted = 2 },
    (s, h) => { row(s).drafted = 1 },
    (s, h) => { s.source_health.gpm_imerg.runs.at(-1).ts = "2026-11-16T17:01:30Z" },
    (s, h) => { s.source_health.gpm_imerg.runs.at(-1).promoted += 1 },
    (s, h) => { s.source_health.gpm_imerg.runs.at(-1).writer_attempted = 2 },
    (s, h) => { s.source_health.gpm_imerg.runs.at(-1).drafted = 1 },
    (s, h) => { delete s.source_health },
  ]) {
    const state = copy("save")
    change(state, state.suppressions.find(row => row.stage === "rainfall_save_source"))
    assert.notEqual(projected(state).outcome.state, "rainfall_save_recheck_hold")
    assert.notEqual(weeklyOutcome(state), "rainfall_save_recheck_hold")
  }
  const generic = copy("save")
  generic.suppressions.find(row => row.stage === "rainfall_save_source").reasons = ["rainfall_current_source_unavailable"]
  assert.equal(projected(generic).outcome.state, "rainfall_save_recheck_hold")
  assert.doesNotMatch(projected(generic).outcome.detail, /access was refused/)
})

test("SourcesView renders actual producer refusal and city counts without any publication action", () => {
  for (const name of Object.keys(labels)) {
    const state = copy(name), payload = buildSourceHealthPayload(state, { asOf: "2026-11-16T17:02:00Z" })
    const markup = renderToStaticMarkup(createElement(SourcesView, payload))
    assert.match(markup, /Saved inland rainfall scan held:/)
    assert.ok(markup.includes(labels[name]))
    assert.match(markup, /Inland rainfall scan held/)
    assert.doesNotMatch(markup, /private-token|Approve|Post now|190\.5/)
  }
})
