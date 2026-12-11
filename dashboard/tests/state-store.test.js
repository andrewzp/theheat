import { draftIdentity } from "../lib/draft-revisions.js"
import test from "node:test"
import assert from "node:assert/strict"
import { mkdtempSync, rmSync, readFileSync } from "node:fs"
import { createHash } from "node:crypto"
import os from "node:os"
import path from "node:path"
import { deflateSync } from "node:zlib"

import { importFresh } from "./helpers/import-fresh.js"

function gistResponse(state) {
  return {
    ok: true,
    status: 200,
    async json() {
      return {
        files: {
          "state.json": {
            content: JSON.stringify(state),
          },
        },
      }
    },
    async text() {
      return JSON.stringify(state)
    },
  }
}

test("a dashboard state save preserves the saved revision format and genuine conflicts", async (t) => {
  for (const [key, value] of Object.entries({
    THEHEAT_STATE_BACKEND: "gist", THEHEAT_DB_PATH: "", GIST_ID: "gist_123", GITHUB_TOKEN: "invented-local-fixture",
  })) {
    const previous = process.env[key]
    process.env[key] = value
    t.after(() => {
      if (previous === undefined) delete process.env[key]
      else process.env[key] = previous
    })
  }
  const plain = { kind: "baseline_revision", changes: { before: 30.5, after: 31 }, station: "Cádiz" }
  const distinct = { ...plain, changes: { before: 30.5, after: 32 } }
  const nextId = `revision:conflict:${"0".repeat(64)}`
  const pack = (raw = Buffer.from(JSON.stringify(plain)), level = 9) => ({
    kind: "baseline_revision", encoding: "era5-baseline-deflate-v1", bytes: raw.length,
    sha256: createHash("sha256").update(raw).digest("hex"), data: deflateSync(raw, { level }).toString("base64"),
  })
  const compact = pack(), other = pack(Buffer.from(JSON.stringify(plain)), 0)
  const originalFetch = globalThis.fetch
  t.after(() => { globalThis.fetch = originalFetch })
  let saved, writes = 0
  globalThis.fetch = async (_url, options = {}) => {
    if (!options.method || options.method === "GET") {
      if (typeof saved === "string") return new Response(JSON.stringify({ files: { "state.json": { content: saved } } }))
      return gistResponse(saved)
    }
    assert.equal(options.method, "PATCH")
    writes++
    saved = JSON.parse(JSON.parse(options.body).files["state.json"].content)
    return new Response("{}", { status: 200 })
  }
  const { writeStateStore } = await importFresh("lib/state-store.js")
  const left = { revision: plain }
  const right = { revision: compact, [nextId]: distinct }
  saved = { temperature_history: left }
  await writeStateStore({ temperature_history: right })
  const merged = saved.temperature_history
  assert.equal(Object.keys(merged).length, 2)
  assert.ok(Object.values(merged).some(row => row.changes?.after === 31 && !row.encoding))
  assert.ok(Object.values(merged).some(row => row.changes?.after === 32))
  saved = { temperature_history: right }
  await writeStateStore({ temperature_history: left })
  assert.equal(Object.keys(saved.temperature_history).length, 2)
  assert.ok(Object.values(saved.temperature_history).some(row => row.data === compact.data))
  assert.ok(Object.values(saved.temperature_history).some(row => row.changes?.after === 32))
  await writeStateStore({ temperature_history: { revision: other } })
  assert.ok(Object.values(saved.temperature_history).some(row => row.data === compact.data))
  assert.equal(Object.keys(saved.temperature_history).length, 2)

  const largeHistory = Object.fromEntries(Array.from({ length: 42 }, (_, number) => [
    String(number), pack(Buffer.from(JSON.stringify({ kind: "baseline_revision", station: number, table: "x".repeat(200_000) }))),
  ]))
  const retained = Object.fromEntries(Object.entries(largeHistory).slice(0, 26))
  saved = JSON.stringify({ temperature_history: retained }).replace(/("bytes":\d+)/, "$1.0")
  await writeStateStore({ temperature_history: retained })
  assert.deepEqual(saved.temperature_history, retained)
  const writesBeforeOverflow = writes
  for (const tooLarge of [
    largeHistory,
    Object.fromEntries(Object.keys(largeHistory).map(key => [key, largeHistory["0"]])),
  ]) {
    saved = { temperature_history: tooLarge }
    await assert.rejects(writeStateStore({}), /merge budget/)
    assert.equal(writes, writesBeforeOverflow)
  }

  const corrupt = [
    { ...compact, sha256: "0".repeat(64) },
    { ...compact, bytes: 256 * 1024 + 1 },
    { ...compact, encoding: "era5-baseline-deflate-v2" },
    { ...compact, extra: true },
    { ...compact, data: compact.data + "\n" },
    { ...compact, data: Buffer.concat([Buffer.from(compact.data, "base64"), Buffer.from("trailer")]).toString("base64") },
    { ...compact, data: Buffer.from(compact.data, "base64").subarray(0, -1).toString("base64") },
    ...[
      '\uFEFF{"kind":"baseline_revision"}',
      '{"kind":"baseline_revision","a":0,"a":1}',
      '{"kind":"baseline_revision","a":9007199254740993}',
      '{"kind":"baseline_revision","a":"\\ud800"}',
      '{"kind":"affected_claim"}',
      '{"kind":"baseline_revision","encoding":"other"}',
      '{"kind":"baseline_revision","a":' + "[".repeat(65) + "0" + "]".repeat(65) + "}",
      Buffer.concat([Buffer.from('{"kind":"baseline_revision","a":"'), Buffer.from([0xff]), Buffer.from('"}')]),
    ].map(raw => pack(Buffer.from(raw))),
  ]
  for (const row of corrupt) {
    saved = { temperature_history: { revision: row } }
    const priorWrites = writes
    await assert.rejects(writeStateStore({ temperature_history: left }), /Invalid packed temperature baseline/)
    assert.equal(writes, priorWrites)
  }
})

test("updateDraftStore merges an edited draft into the latest gist state", async () => {
  process.env.THEHEAT_STATE_BACKEND = "gist"
  process.env.THEHEAT_DB_PATH = ""
  process.env.GIST_ID = "gist_123"
  process.env.GITHUB_TOKEN = "token_123"

  const failures = Array.from({ length: 50 }, (_, i) => ({
    source: "weather",
    ts: `2026-11-28T10:${String(i).padStart(2, "0")}:00Z`,
    msg: `loss ${i}`,
  }))
  const olderWarnings = Array.from({ length: 47 }, (_, i) => ({
    source: "state_size",
    ts: `2026-11-29T10:${String(i).padStart(2, "0")}:00Z`,
    msg: `bytes ${i}`,
  }))
  const older = { source: "state_size", ts: "2026-11-30T10:00:00.123001Z", msg: "older" }
  const latest = { source: "state_size", ts: "2026-11-30T10:00:00.123999Z", msg: "latest" }
  const initialState = {
    drafts: [
      { id: "draft_1", text: "Original draft", status: "pending", created_at: "2026-04-09T00:00:00Z" },
    ],
    posted_events: ["event_1"],
    run_history: [{ id: "run_1", mode: "alerts", status: "success", sources: [] }],
    errors: [failures[49], older],
    last_hot10: { date: null, cities: [] },
    streaks: {},
    daily_tweet_count: {},
    pending_confirmations: [],
  }
  const latestState = {
    ...initialState,
    errors: [...failures, ...olderWarnings, latest],
    drafts: [
      { id: "draft_1", text: "Original draft", status: "pending", created_at: "2026-04-09T00:00:00Z" },
      { id: "draft_2", text: "Fresh bot draft", status: "pending", created_at: "2026-04-09T00:05:00Z" },
    ],
    last_hot10: {
      date: "2026-05-14",
      cities: [{ city: "Phoenix", anomaly_c: 9.1 }],
    },
    streaks: {
      Phoenix: { consecutive_days: 3, last_seen: "2026-05-14" },
    },
    pending_confirmations: [
      {
        event_id: "pending_1",
        detected: "2026-05-14",
        source: "open_meteo",
        city: "Phoenix",
      },
    ],
    posted_events: ["event_1", "event_2"],
    run_history: [
      { id: "run_2", mode: "alerts", status: "success", sources: [] },
      { id: "run_1", mode: "alerts", status: "success", sources: [] },
    ],
    memory: {
      ongoing_events: [{ event_id: "storm_1", last_seen: "2026-05-09T00:00:00Z" }],
      used_era_anchors: ["Spider-Man 2002"],
      used_peer_comparisons: [],
      used_framings: [],
      shipped_tweets: [],
    },
    data_source_failures: { ghcn: 2 },
    source_health: { twitter_metrics: { runs: [{ ts: "2026-05-15T00:00:01Z", status: "success", metrics_opportunity_day_utc: "2026-05-14" }] } },
    synthesis_components: JSON.parse(readFileSync(new URL("../../tests/fixtures/marine-components.json", import.meta.url), "utf8")),
  }

  const fetchCalls = []
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url, options = {}) => {
    fetchCalls.push({ url: String(url), options })
    if (!options.method || options.method === "GET") {
      const getCount = fetchCalls.filter((call) => !call.options.method || call.options.method === "GET").length
      return getCount === 1 ? gistResponse(initialState) : gistResponse(latestState)
    }
    assert.equal(options.method, "PATCH")
    return {
      ok: true,
      status: 200,
      async json() {
        return {}
      },
      async text() {
        return ""
      },
    }
  }

  try {
    const stateStore = await importFresh("lib/state-store.js")
    const result = await stateStore.updateDraftStore("draft_1", async (draft) => {
      draft.status = "approved"
      draft.text = "Reviewed draft"
      return draft
    })

    const patchCall = fetchCalls.find((call) => call.options.method === "PATCH")
    assert.ok(patchCall, "expected a PATCH write to the gist")
    const written = JSON.parse(JSON.parse(patchCall.options.body).files["state.json"].content)

    assert.deepEqual(written.posted_events, ["event_1", "event_2"])
    assert.deepEqual(written.errors, [...failures.slice(1), latest])
    assert.equal(written.run_history[0].id, "run_2")
    assert.equal(written.drafts.length, 2)
    assert.equal(written.drafts.find((draft) => draft.id === "draft_1").status, "approved")
    assert.equal(written.drafts.find((draft) => draft.id === "draft_2").text, "Fresh bot draft")
    assert.deepEqual(written.last_hot10, latestState.last_hot10)
    assert.deepEqual(written.streaks, latestState.streaks)
    assert.deepEqual(written.pending_confirmations, latestState.pending_confirmations)
    assert.deepEqual(written.memory, latestState.memory)
    assert.deepEqual(written.data_source_failures, { ghcn: 2 })
    assert.deepEqual(written.source_health, latestState.source_health)
    assert.deepEqual(written.synthesis_components, latestState.synthesis_components)

    assert.equal(result.state.drafts.length, 2)
    assert.equal(result.draft.status, "approved")
  } finally {
    globalThis.fetch = originalFetch
  }
})

test("dashboard save keeps the latest warning and errors in sub-millisecond order", async (t) => {
  const settings = {
    THEHEAT_STATE_BACKEND: "gist",
    THEHEAT_DB_PATH: "",
    GIST_ID: "gist_123",
    GITHUB_TOKEN: "invented-local-fixture",
  }
  for (const [key, value] of Object.entries(settings)) {
    const previous = process.env[key]
    process.env[key] = value
    t.after(() => {
      if (previous === undefined) delete process.env[key]
      else process.env[key] = previous
    })
  }
  const latest = { source: "state_size", ts: "2026-11-30T10:00:00.123999Z", msg: "latest" }
  const failures = Array.from({ length: 50 }, (_, i) => ({
    source: "weather",
    ts: `2026-11-30T10:00:00.${123000 + i}Z`,
    msg: `loss ${i}`,
  }))
  const input = {
    drafts: [{ id: "draft_1", text: "Original draft", status: "pending", created_at: "2026-04-09T00:00:00Z" }],
    errors: [latest, ...failures],
  }
  const originalFetch = globalThis.fetch
  t.after(() => { globalThis.fetch = originalFetch })
  let saved
  globalThis.fetch = async (_url, options = {}) => {
    if (!options.method || options.method === "GET") return gistResponse(input)
    assert.equal(options.method, "PATCH")
    saved = JSON.parse(JSON.parse(options.body).files["state.json"].content)
    return new Response("{}", { status: 200 })
  }
  const stateStore = await importFresh("lib/state-store.js")
  await stateStore.updateDraftStore("draft_1", (draft) => ({ ...draft, text: "Edited draft" }))
  assert.deepEqual(saved.errors, [...failures.slice(1), latest])
})

test("dashboard state saves preserve bounded collection evidence and daily post counts", async (t) => {
  const environment = {
    THEHEAT_STATE_BACKEND: "gist", THEHEAT_DB_PATH: "", GIST_ID: "gist_123", GITHUB_TOKEN: "invented-local-fixture",
  }
  for (const [key, value] of Object.entries(environment)) {
    const previous = process.env[key]
    process.env[key] = value
    t.after(() => {
      if (previous === undefined) delete process.env[key]
      else process.env[key] = previous
    })
  }
  const completed = {
    id: "conflicting_run", status: "success", mode: "alerts", started_at: "2026-11-30T10:00:00Z",
    ended_at: "2026-11-30T10:01:00Z", sources: [{ source: "synthesis_fire_drought_heat", status: "success" }],
  }
  const originalFetch = globalThis.fetch
  t.after(() => { globalThis.fetch = originalFetch })
  let saved
  globalThis.fetch = async (_url, options = {}) => {
    if (!options.method || options.method === "GET") return gistResponse(saved)
    assert.equal(options.method, "PATCH")
    saved = JSON.parse(JSON.parse(options.body).files["state.json"].content)
    return new Response("{}", { status: 200 })
  }
  const { writeStateStore } = await importFresh("lib/state-store.js")
  const { recordedBotLaneStarts } = await importFresh("lib/automation-status.js")
  for (const conflicting of [
    { ...completed, sources: [{ source: "synthesis_fire_drought_heat", status: "failed" }] },
    { ...completed, collection_paused: true },
  ]) {
    saved = { run_history: [conflicting] }
    await writeStateStore({ run_history: [completed] })
    assert.deepEqual(saved.run_history, [{ ...completed, retention_conflict: true }])
    await writeStateStore({ run_history: [completed] })
    assert.deepEqual(saved.run_history, [{ ...completed, retention_conflict: true }])
  }

  const changedStart = { ...completed, started_at: "2026-11-30T10:00:00.000001Z" }
  const missingStatus = { ...changedStart }
  delete missingStatus.status
  for (const conflict of [
    changedStart, { ...changedStart, status: "running" }, missingStatus,
    { ...changedStart, mode: "auto_publish_due" }, { ...completed, status: "running", collection_paused: true },
  ]) {
    for (const [first, second] of [[completed, conflict], [conflict, completed]]) {
      saved = { run_history: [first] }
      await writeStateStore({ run_history: [second] })
      assert.equal(saved.run_history.length, 1)
      assert.equal(saved.run_history[0].mode, "alerts")
      assert.equal(saved.run_history[0].retention_conflict, true)
      assert.deepEqual(recordedBotLaneStarts(saved.run_history), { alerts: null, dueSender: null })
      await writeStateStore({ run_history: [second] })
      assert.equal(saved.run_history[0].retention_conflict, true)
    }
  }
  saved = { run_history: [completed] }
  await writeStateStore({ run_history: [{ ...completed, started_at: "2026-11-30T05:00:00-05:00" }] })
  assert.equal(saved.run_history[0].retention_conflict, undefined)
  assert.equal(recordedBotLaneStarts(saved.run_history).alerts, "2026-11-30T10:00:00.000Z")

  const newer = Array.from({ length: 20 }, (_, index) => ({
    id: `noncollection_${index}`,
    mode: index % 2 ? "auto_publish_due" : "both",
    ...(index % 2 ? {} : { configuration_only: true }),
    started_at: new Date(Date.parse(completed.started_at) + (index + 1) * 60_000).toISOString(),
  }))
  for (const anchor of [
    completed,
    { ...completed, retention_conflict: true },
    { ...completed, mode: "unknown" },
  ]) {
    saved = { run_history: [anchor] }
    await writeStateStore({ run_history: newer })
    const expected = [...newer.slice(1).reverse(), anchor]
    assert.deepEqual(saved.run_history, expected)
    assert.equal(recordedBotLaneStarts(saved.run_history).alerts,
      anchor === completed ? "2026-11-30T10:00:00.000Z" : null)
    await writeStateStore({ run_history: [] })
    assert.deepEqual(saved.run_history, expected)
  }

  const olderConflict = {
    ...completed, id: "older_conflict", started_at: "2026-11-30T09:00:00Z", retention_conflict: true,
  }
  for (const older of [
    olderConflict,
    { ...olderConflict, mode: "local_source_result", retention_conflict: false },
    { ...olderConflict, started_at: "2026-11-30 09:00:00Z", retention_conflict: false },
  ]) {
    saved = { run_history: [completed, older] }
    await writeStateStore({ run_history: newer })
    assert.deepEqual(saved.run_history, [...newer.slice(2).reverse(), completed, older])
    assert.equal(recordedBotLaneStarts(saved.run_history).alerts, null)
  }

  const submillisecondLater = { ...completed, id: "microsecond_later", started_at: "2026-11-30T10:00:00.000001Z" }
  saved = { run_history: [completed, submillisecondLater] }
  await writeStateStore({ run_history: newer })
  assert.deepEqual(saved.run_history, [...newer.slice(1).reverse(), submillisecondLater])

  const future = { ...completed, id: "future", started_at: "2199-01-01T00:00:00Z" }
  saved = { run_history: [olderConflict] }
  await writeStateStore({ run_history: [...newer, future] })
  assert.deepEqual(saved.run_history, [future, ...newer.slice(2).reverse(), olderConflict])
  const afterFuture = Date.parse("2199-01-01T12:00:00Z")
  assert.equal(recordedBotLaneStarts(saved.run_history, afterFuture).alerts, null)

  const firstCounts = { "2026-12-08": 6, "2026-12-09": 0 }
  const secondCounts = { "2026-12-08": 5, "2026-12-07": 3 }
  for (const [current, incoming] of [[firstCounts, secondCounts], [secondCounts, firstCounts]]) {
    saved = { daily_tweet_count: current }
    await writeStateStore({ daily_tweet_count: incoming })
    assert.deepEqual(saved.daily_tweet_count, { "2026-12-07": 3, "2026-12-08": 6, "2026-12-09": 0 })
  }
})

test("readStateStore fetches raw gist content when state.json is truncated", async () => {
  process.env.THEHEAT_STATE_BACKEND = "gist"
  process.env.THEHEAT_DB_PATH = ""
  const gistId = "a".repeat(32)
  const rawUrl = `https://gist.githubusercontent.com/fixture/${gistId}/raw/${"b".repeat(40)}/state.json`
  process.env.GIST_ID = gistId
  process.env.GITHUB_TOKEN = "token_123"

  const fullState = {
    drafts: [
      { id: "draft_1", text: "Full state draft at 17 °C", status: "pending", created_at: "2026-05-14T00:00:00Z" },
    ],
    posted_events: [],
    run_history: [
      {
        id: "run_1",
        mode: "alerts",
        started_at: "2026-05-14T00:00:00Z",
        sources: [{ source: "ocean_sst", status: "failed", error: "fetch failed" }],
      },
    ],
    errors: [],
    last_hot10: { date: null, cities: [] },
    streaks: {},
    daily_tweet_count: {},
    pending_confirmations: [],
  }

  const fetchCalls = []
  const full = JSON.stringify({ ...fullState, captured_value: "number-token" }).replace('"number-token"', "1.000e+0")
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url, options = {}) => {
    fetchCalls.push({ url: String(url), options })
    if (String(url).includes("api.github.com/gists")) {
      return {
        ok: true,
        status: 200,
        async json() {
          return {
            id: gistId, owner: { login: "Fixture" },
            files: {
              "state.json": {
                content: "{\"drafts\":[",
                truncated: true,
                raw_url: rawUrl,
                filename: "state.json",
                size: Buffer.byteLength(full),
              },
            },
          }
        },
        async text() {
          return ""
        },
      }
    }
    if (String(url) === rawUrl) return new Response(full)
    throw new Error(`unexpected fetch ${url}`)
  }

  try {
    const stateStore = await importFresh("lib/state-store.js")
    const loaded = await stateStore.readStateStore()

    assert.equal(loaded.drafts[0].text, "Full state draft at 17 °C")
    assert.equal(loaded.run_history[0].sources[0].source, "ocean_sst")
    assert.equal(fetchCalls.length, 2)
    assert.equal(fetchCalls[1].url, rawUrl)
    assert.match(fetchCalls[0].options.headers.Authorization, /^token /)
    assert.equal(fetchCalls[1].options.headers, undefined)
    assert.equal(fetchCalls[1].options.credentials, "omit")
    assert.equal(fetchCalls[1].options.redirect, "error")
    const { document } = await stateStore.readStateGistSnapshot()
    assert.equal(document.children.get("captured_value").raw, "1.000e+0")
    assert.equal(fetchCalls.length, 4)
  } finally {
    globalThis.fetch = originalFetch
  }
})

test("oversized raw state stays readable and refuses editing before another raw download", async () => {
  process.env.THEHEAT_STATE_BACKEND = "gist"
  process.env.THEHEAT_DB_PATH = ""
  const gistId = "c".repeat(32)
  const rawUrl = `https://gist.githubusercontent.com/fixture/${gistId}/raw/${"b".repeat(40)}/state.json`
  process.env.GIST_ID = gistId
  process.env.GITHUB_TOKEN = "token_123"
  Object.assign(process.env, { NODE_ENV: "production", DASHBOARD_USERNAME: "reviewer", DASHBOARD_PASSWORD: "fixture-password" })
  const draft = { id: "draft_1", status: "pending", score: { total: 2 }, text: "Invented draft." }
  const empty = JSON.stringify({ drafts: [draft], publish_ledger: {}, diagnostic_fixture: "" })
  const limit = 8 * 1024 * 1024
  let full = empty.replace('""', `"${"a".repeat(limit + 1 - Buffer.byteLength(empty))}"`)
  assert.equal(Buffer.byteLength(full), limit + 1)
  const originalFetch = globalThis.fetch, calls = []
  globalThis.fetch = async (url, options = {}) => {
    calls.push([String(url), options.method || "GET"])
    if (String(url).includes("api.github.com/gists")) return Response.json({ id: gistId, owner: { login: "Fixture" },
      files: { "state.json": { truncated: true, raw_url: rawUrl, filename: "state.json", size: Buffer.byteLength(full) } } })
    assert.equal(String(url), rawUrl)
    return new Response(full)
  }
  try {
    const store = await importFresh("lib/state-store.js")
    const base = `https://api.github.com/gists/${gistId}`
    await assert.rejects(store.readStateGistSnapshot(), { code: "state_evidence_limit", status: 409 })
    assert.deepEqual(calls, [[base, "GET"]])
    const { POST } = await importFresh("app/api/drafts/route.js")
    const bulk = await POST(new Request("http://localhost/api/drafts", {
      method: "POST",
      headers: { authorization: `Basic ${Buffer.from("reviewer:fixture-password").toString("base64")}`,
        "Content-Type": "application/json" },
      body: JSON.stringify({ action: "bulk_reject_below",
        expectedRevisions: { [draft.id]: { ...draftIdentity(draft), decision_revision: 0 } } }),
    }))
    assert.equal(bulk.status, 409)
    assert.equal((await bulk.json()).code, "state_evidence_limit")
    assert.deepEqual(calls, [[base, "GET"], [base, "GET"]])
    const { state, editCapacity } = await store.readStateWithRuntimeReport()
    assert.deepEqual(state.drafts.map(row => row.id), [draft.id])
    assert.deepEqual(editCapacity, { bytes: limit + 1, limit_bytes: limit })
    assert.deepEqual(calls.slice(-2), [[base, "GET"], [rawUrl, "GET"]])
    full = full.replace(/a"\}$/, '"}')
    assert.equal(Buffer.byteLength(full), limit)
    const { document } = await store.readStateGistSnapshot()
    assert.equal(Buffer.byteLength(document.raw), limit)
    assert.deepEqual(calls.slice(-2), [[base, "GET"], [rawUrl, "GET"]])
  } finally { globalThis.fetch = originalFetch }
})

test("refuses contradictory raw state before dashboard edits can write", async (t) => {
  const gistId = "a".repeat(32)
  const revision = "b".repeat(40)
  const rawUrl = `https://gist.githubusercontent.com/example-owner/${gistId}/raw/${revision}/state.json`
  const full = Buffer.from('{"drafts":[{"id":"draft_1","text":"17 °C","status":"pending"}]}')
  process.env.THEHEAT_STATE_BACKEND = "gist"
  process.env.THEHEAT_DB_PATH = ""
  process.env.GIST_ID = gistId
  process.env.GITHUB_TOKEN = "invented"
  const { updateDraftStore } = await importFresh("lib/state-store.js")
  for (const problem of ["foreign_id", "foreign_owner", "missing_revision", "invalid_flag", "incomplete_inventory",
    "redirect", "partial", "short_json", "extra_bytes", "invalid_utf8"]) {
    await t.test(problem, async (inner) => {
      const entry = { filename: "state.json", truncated: true, size: full.length, raw_url: rawUrl }
      const gist = { id: gistId, owner: { login: "Example-Owner" }, files: { "state.json": entry } }
      let bytes = full, status = 200
      if (problem === "foreign_id") gist.id = "c".repeat(32)
      if (problem === "foreign_owner") entry.raw_url = rawUrl.replace("example-owner", "other-owner")
      if (problem === "missing_revision") entry.raw_url = rawUrl.replace(`${revision}/`, "")
      if (problem === "invalid_flag") entry.truncated = "true"
      if (problem === "incomplete_inventory") gist.truncated = true
      if (problem === "redirect") status = 302
      if (problem === "partial") status = 206
      if (problem === "short_json") bytes = Buffer.from('{"drafts":[]}')
      if (problem === "extra_bytes") bytes = Buffer.concat([full, Buffer.from(" ")])
      if (problem === "invalid_utf8") {
        bytes = Buffer.from(full)
        bytes[bytes.indexOf("17")] = 0xfe
      }
      const calls = []
      inner.mock.method(globalThis, "fetch", async (url, options = {}) => {
        calls.push({ url, method: options.method || "GET" })
        return String(url).startsWith("https://api.github.com/")
          ? Response.json(gist) : new Response(bytes, { status })
      })
      const edit = inner.mock.fn()
      await assert.rejects(updateDraftStore("draft_1", edit), /raw state|truncation|inventory/i)
      assert.equal(edit.mock.callCount(), 0)
      assert.ok(calls.every(call => call.method === "GET"))
      if (["foreign_id", "foreign_owner", "missing_revision", "invalid_flag", "incomplete_inventory"].includes(problem)) {
        assert.equal(calls.length, 1)
      }
    })
  }
})

test("refuses parseable short inline state before a dashboard edit", async (t) => {
  const gistId = "a".repeat(32)
  const content = '{"drafts":[{"id":"draft_1","text":"17 °C","status":"pending"}]}'
  const entry = { filename: "state.json", truncated: false, size: Buffer.byteLength(content) + 1, content }
  process.env.THEHEAT_STATE_BACKEND = "gist"
  process.env.GIST_ID = gistId
  process.env.GITHUB_TOKEN = "invented"
  t.mock.method(globalThis, "fetch", async (_, options = {}) => {
    assert.notEqual(options.method, "PATCH")
    return Response.json({ id: gistId, files: { "state.json": entry } })
  })
  const { readStateStore, updateDraftStore } = await importFresh("lib/state-store.js")
  const edit = t.mock.fn()
  await assert.rejects(updateDraftStore("draft_1", edit), /inline state/i)
  assert.equal(edit.mock.callCount(), 0)
  entry.size--
  assert.equal((await readStateStore()).drafts[0].text, "17 °C")
})

test("reads a retained legacy Gist ID and an equivalent raw filename", async (t) => {
  const gistId = "abcde1234"
  const url = `https://gist.githubusercontent.com:443/fixture/${gistId}/raw/${"b".repeat(40)}/%73tate.json`
  const content = '{"drafts":[{"id":"draft_1"}]}'
  process.env.THEHEAT_STATE_BACKEND = "gist"
  process.env.GIST_ID = gistId
  process.env.GITHUB_TOKEN = "invented"
  t.mock.method(globalThis, "fetch", async (target) => {
    if (target === url) return new Response(content)
    assert.equal(target, `https://api.github.com/gists/${gistId}`)
    return Response.json({ id: gistId, owner: { login: "Fixture" }, truncated: false, files: {
      "state.json": { truncated: true, filename: "state.json", size: Buffer.byteLength(content), raw_url: url },
    } })
  })
  const { readStateStore } = await importFresh("lib/state-store.js")
  assert.equal((await readStateStore()).drafts[0].id, "draft_1")
})

test("sqlite state store preserves Python-owned metadata keys", async () => {
  const tmp = mkdtempSync(path.join(os.tmpdir(), "theheat-state-store-"))
  const dbPath = path.join(tmp, "state.sqlite")
  process.env.THEHEAT_STATE_BACKEND = "sqlite"
  process.env.THEHEAT_DB_PATH = dbPath
  process.env.GIST_ID = ""
  process.env.GITHUB_TOKEN = ""

  try {
    const stateStore = await importFresh("lib/state-store.js")
    const sourceState = {
      last_hot10: { date: "2026-05-14", cities: [{ city: "Phoenix", anomaly_c: 9.1 }] },
      streaks: { Phoenix: { consecutive_days: 3, last_seen: "2026-05-14" } },
      posted_events: [],
      daily_tweet_count: {},
      pending_confirmations: [
        {
          event_id: "pending_1",
          detected: "2026-05-14",
          source: "open_meteo",
          city: "Phoenix",
        },
      ],
      drafts: [],
      run_history: [],
      errors: [],
      suppressions: [
        {
          id: "supp_1",
          ts: "2026-05-09T00:00:00Z",
          source: "ghcn",
          stage: "fact_check",
          event_id: "ev_1",
        },
      ],
      memory: {
        ongoing_events: [{ event_id: "storm_1", last_seen: "2026-05-09T00:00:00Z" }],
        used_era_anchors: ["Spider-Man 2002"],
        used_peer_comparisons: [],
        used_framings: [],
        shipped_tweets: [],
      },
      data_source_failures: { ghcn: 2 },
      source_health: { twitter_metrics: { runs: [{ ts: "2026-05-15T00:00:01Z", status: "success", metrics_opportunity_day_utc: "2026-05-14" }] } },
      synthesis_components: {
        ...JSON.parse(readFileSync(new URL("../../tests/fixtures/marine-components.json", import.meta.url), "utf8")),
        fires: { CA: [{ event_id: "fire_1", at: "2026-05-09T00:00:00Z" }] },
        heats: {},
        drought_snapshot: null,
      },
      synthesis_cooldown: { fire_drought_heat: { CA: "2026-05-09T00:00:00Z" } },
      fire_complex_tiers: { complex_1: 3 },
      record_streaks: { station_1: { days: 2, last_date: "2026-05-08" } },
      ice_mass_last_seen: { greenland: "2026-03" },
      cyclone_tiers: { "nhc:al012026": 3 },
      cyclone_wind_history: {
        "nhc:al012026": [{ issued_at: "2026-05-14T00:00:00Z", wind_kt: 80 }],
      },
      cyclone_annual_count: { 2026: 1 },
      precip_daily_records: { "france:paris:05-14": { mm: 75, year: 2026 } },
      precip_recent_by_city: { "france:paris": [{ date: "2026-05-14", mm: 75 }] },
      snow_daily_swe_gain_records: { albro_lake: { mm: 50, year: 2026 } },
      snow_recent_by_station: { albro_lake: [{ date: "2026-05-14", mm: 50 }] },
      snow_annual_count: { 2026: 1 },
      seasonal_snow_records: { albro_lake: { mm: 800, year: 2026 } },
      flood_activation_tiers: { EMSR999: "Major" },
      flood_annual_count: { 2026: 2 },
      nao_annual_count: { 2026: 2 },
      ao_annual_count: { 2026: 3 },
      pdo_annual_count: { 2026: 1 },
      nao_last_phase: "Negative",
      ao_last_phase: "Negative",
      pdo_last_phase: "Positive",
      ozone_hole_last_peak: { 2026: { peak_date: "2026-09-20", area_million_km2: 23 } },
      ozone_hole_annual_count: { 2026: 1 },
      publish_ledger: {
        event_1: {
          intent_id: "intent_1",
          tweet_id: "tweet_123",
          at: "2026-06-12T12:00:00Z",
        },
      },
      _state_rev: 7,
    }

    await stateStore.writeStateStore(sourceState)
    await stateStore.writeStateStore({
      drafts: [
        {
          id: "draft_1",
          text: "Dashboard-only partial write",
          status: "pending",
          created_at: "2026-05-09T00:10:00Z",
        },
      ],
    })
    const loaded = await stateStore.readStateStore()

    assert.equal(loaded.drafts[0].text, "Dashboard-only partial write")
    assert.deepEqual(loaded.last_hot10, sourceState.last_hot10)
    assert.deepEqual(loaded.streaks, sourceState.streaks)
    assert.deepEqual(loaded.pending_confirmations, sourceState.pending_confirmations)
    assert.deepEqual(loaded.memory.used_era_anchors, ["Spider-Man 2002"])
    assert.deepEqual(loaded.memory.ongoing_events, sourceState.memory.ongoing_events)
    assert.deepEqual(loaded.data_source_failures, { ghcn: 2 })
    assert.deepEqual(loaded.source_health, sourceState.source_health)
    assert.deepEqual(loaded.synthesis_components, sourceState.synthesis_components)
    assert.deepEqual(loaded.synthesis_cooldown, sourceState.synthesis_cooldown)
    assert.deepEqual(loaded.fire_complex_tiers, { complex_1: 3 })
    assert.deepEqual(loaded.record_streaks, sourceState.record_streaks)
    assert.deepEqual(loaded.ice_mass_last_seen, { greenland: "2026-03" })
    assert.deepEqual(loaded.cyclone_tiers, sourceState.cyclone_tiers)
    assert.deepEqual(loaded.cyclone_wind_history, sourceState.cyclone_wind_history)
    assert.deepEqual(loaded.cyclone_annual_count, sourceState.cyclone_annual_count)
    assert.deepEqual(loaded.precip_daily_records, sourceState.precip_daily_records)
    assert.deepEqual(loaded.precip_recent_by_city, sourceState.precip_recent_by_city)
    assert.deepEqual(loaded.snow_daily_swe_gain_records, sourceState.snow_daily_swe_gain_records)
    assert.deepEqual(loaded.snow_recent_by_station, sourceState.snow_recent_by_station)
    assert.deepEqual(loaded.snow_annual_count, sourceState.snow_annual_count)
    assert.deepEqual(loaded.seasonal_snow_records, sourceState.seasonal_snow_records)
    assert.deepEqual(loaded.flood_activation_tiers, sourceState.flood_activation_tiers)
    assert.deepEqual(loaded.flood_annual_count, sourceState.flood_annual_count)
    assert.deepEqual(loaded.nao_annual_count, sourceState.nao_annual_count)
    assert.deepEqual(loaded.ao_annual_count, sourceState.ao_annual_count)
    assert.deepEqual(loaded.pdo_annual_count, sourceState.pdo_annual_count)
    assert.equal(loaded.nao_last_phase, "Negative")
    assert.equal(loaded.ao_last_phase, "Negative")
    assert.equal(loaded.pdo_last_phase, "Positive")
    assert.deepEqual(loaded.ozone_hole_last_peak, sourceState.ozone_hole_last_peak)
    assert.deepEqual(loaded.ozone_hole_annual_count, sourceState.ozone_hole_annual_count)
    assert.deepEqual(loaded.publish_ledger, sourceState.publish_ledger)
    assert.equal(loaded._state_rev, 7)
    assert.equal(loaded.suppressions.length, 1)
    assert.equal(loaded.suppressions[0].stage, "fact_check")
  } finally {
    rmSync(tmp, { recursive: true, force: true })
  }
})
