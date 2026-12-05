import test from "node:test"
import assert from "node:assert/strict"

import { importFresh } from "./helpers/import-fresh.js"

function basicAuth(username, password) {
  return `Basic ${Buffer.from(`${username}:${password}`, "utf-8").toString("base64")}`
}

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

function actionsResponse() {
  return {
    ok: true,
    status: 200,
    async json() {
      return {
        workflow_runs: [
          {
            id: 123,
            status: "completed",
            conclusion: "success",
            created_at: "2026-05-20T10:00:00Z",
            updated_at: "2026-05-20T10:05:00Z",
            event: "schedule",
            html_url: "https://github.com/andrewzp/theheat/actions/runs/123",
          },
        ],
      }
    },
    async text() {
      return JSON.stringify({ workflow_runs: [] })
    },
  }
}

function setupEnv() {
  process.env.NODE_ENV = "production"
  process.env.DASHBOARD_USERNAME = "reviewer"
  process.env.DASHBOARD_PASSWORD = "secret-pass"
  process.env.THEHEAT_STATE_BACKEND = "gist"
  process.env.THEHEAT_DB_PATH = ""
  process.env.GIST_ID = "gist_123"
  process.env.GITHUB_TOKEN = "token_123"
}

for (const [postError, sendHold] of [["private-error", "unclassified"],
  ["Observed airport report needs fresh source review: awc_source_changed", "awc_source_changed"]]) {
test(`dashboard GET exposes a bounded latest rejected disposition (${sendHold}) with zero writes`, async () => {
  setupEnv()
  const state = { drafts: [
    { id: "draft_old", status: "pending", created_at: "2026-05-20T08:00:00Z", text: "Older fact." },
    { id: "draft_latest", status: "rejected", created_at: "2026-05-20T09:00:00Z", text: "x".repeat(201),
      automatic_text_hold: "automatic_text_over_200_scalars", rejected_reason: "awc_source_window_elapsed",
      post_error: postError, review_context: { retained: "private-source" } },
  ], publish_ledger: {}, suppressions: [], source_health: {}, run_history: [] }
  const before = structuredClone(state), originalFetch = globalThis.fetch, methods = []
  globalThis.fetch = async (url, options = {}) => {
    methods.push(options.method || "GET")
    return String(url).includes("/actions/runs") ? actionsResponse() : gistResponse(state)
  }
  try {
    const { GET } = await importFresh("app/api/dashboard/route.js")
    const response = await GET(new Request("http://localhost/api/dashboard", {
      headers: { authorization: basicAuth("reviewer", "secret-pass") },
    }))
    assert.equal(response.status, 200)
    const body = await response.json(), view = body.productHealth.latest_saved_draft
    assert.deepEqual(body.productHealth.state_edit_capacity, {
      bytes: Buffer.byteLength(JSON.stringify(state)), limit_bytes: 8 * 1024 * 1024,
    })
    assert.equal(view.id, "draft_latest")
    assert.equal(view.disposition, "rejected")
    assert.equal(view.rejection, "awc_source_window_elapsed")
    assert.equal(view.recorded_text_hold, "automatic_text_over_200_scalars")
    assert.equal(view.send_hold, sendHold)
    assert.deepEqual(body.drafts.drafts.map(row => row.id), ["draft_old"])
    assert.doesNotMatch(JSON.stringify(view), /private-error|private-source|xxxxx|post_error|needs fresh source review/)
    assert.ok(methods.every(method => method === "GET"))
    assert.deepEqual(state, before)
  } finally { globalThis.fetch = originalFetch }
})
}

test("dashboard API hydrates page data with one state read and one workflow read", async () => {
  setupEnv()
  const state = {
    drafts: [
      { id: "draft_low", status: "pending", score: { total: 20 }, created_at: "2026-05-20T09:00:00Z" },
      { id: "draft_high", status: "pending", score: { total: 80 }, created_at: "2026-05-20T08:00:00Z", tweet_id: "tweet_123" },
      { id: "draft_posted", status: "posted", score: { total: 99 }, created_at: "2026-05-20T07:00:00Z" },
    ],
    suppressions: [
      { id: "s1", source: "triage", stage: "triage", ts: "2026-05-20T09:00:00Z" },
      { id: "s2", source: "writer", stage: "writer", ts: "2026-05-20T08:00:00Z" },
    ],
    source_health: {
      ghcn: {
        success: 1,
        degraded: 0,
        failed: 0,
        skipped: 0,
        total_observed: 100,
        total_drafted: 1,
        avg_duration_ms: 1200,
        runs: [{ ts: "2026-05-20T09:00:00Z", status: "success", observed: 100, drafted: 1 }],
      },
    },
    run_history: [],
    posted_events: [],
    errors: [],
    last_hot10: { date: null, cities: [] },
    streaks: {},
    daily_tweet_count: {},
    pending_confirmations: [],
    publish_ledger: { event_1: { tweet_id: "tweet_123" } },
    memory: { shipped_tweets: ["large payload omitted"] },
  }

  const fetchCalls = []
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url) => {
    const href = String(url)
    fetchCalls.push(href)
    if (href.includes("/actions/runs")) return actionsResponse()
    return gistResponse(state)
  }

  try {
    const { GET } = await importFresh("app/api/dashboard/route.js")
    const response = await GET(
      new Request("http://localhost/api/dashboard?limit=1&source=triage", {
        headers: { authorization: basicAuth("reviewer", "secret-pass") },
      })
    )

    assert.equal(response.status, 200)
    const payload = await response.json()
    assert.equal(payload.stateBackend, "gist")
    assert.deepEqual(Object.keys(payload.state).sort(), [
      "credential_expiry",
      "daily_tweet_count",
      "errors",
      "last_hot10",
      "run_history",
      "streaks",
    ])
    assert.equal(payload.state.publish_ledger, undefined)
    assert.equal(payload.state.memory, undefined)
    assert.deepEqual(payload.drafts.drafts.map((d) => d.id), ["draft_high", "draft_low"])
    assert.equal(payload.drafts.drafts[0].tweet_id, "tweet_123")
    assert.deepEqual(payload.suppressions.suppressions.map((s) => s.id), ["s1"])
    assert.equal(payload.suppressions.stats.total, 1)
    assert.equal(payload.sourceHealth.sources[0].source, "ghcn")
    assert.equal(payload.sourceHealth.sources[0].avg_duration_ms, 1200)
    assert.equal(payload.config.writer_model, null)
    assert.equal(payload.config.status, "unknown")
    assert.equal(payload.productHealth.queue.waiting_count, 2)
    assert.equal(payload.runs[0].id, 123)
    assert.equal(fetchCalls.filter((href) => href.includes("/gists/")).length, 1)
    assert.equal(fetchCalls.filter((href) => href.includes("/actions/runs")).length, 1)
  } finally {
    globalThis.fetch = originalFetch
  }
})

test("dashboard API joins posted drafts to their tweet_metrics (row 9)", async () => {
  setupEnv()
  const state = {
    drafts: [
      { id: "d_pending", status: "pending", score: { total: 50 }, created_at: "2026-05-20T09:00:00Z" },
      { id: "d_posted_metrics", status: "posted", type: "fire", event_id: "ev1", tweet_id: "t_100", text: "posted A", posted_at: "2026-05-19T12:00:00Z", score: { total: 80 } },
      { id: "d_posted_nometrics", status: "posted", type: "record", event_id: "ev2", tweet_id: "t_200", text: "posted B", posted_at: "2026-05-18T12:00:00Z", score: { total: 70 } },
      { id: "d_posted_noid", status: "posted", type: "dust", event_id: "ev3", text: "posted C, never got a tweet_id", posted_at: "2026-05-17T12:00:00Z" },
    ],
    tweet_metrics: {
      t_100: { at: "2026-05-20T00:00:00Z", likes: 42, retweets: 7, replies: 3 },
    },
    suppressions: [],
    source_health: {},
    run_history: [],
    posted_events: [],
    errors: [],
    last_hot10: { date: null, cities: [] },
    streaks: {},
    daily_tweet_count: {},
    pending_confirmations: [],
    publish_ledger: {},
    memory: {},
  }

  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url) => {
    const href = String(url)
    if (href.includes("/actions/runs")) return actionsResponse()
    return gistResponse(state)
  }

  try {
    const { GET } = await importFresh("app/api/dashboard/route.js")
    const response = await GET(
      new Request("http://localhost/api/dashboard", {
        headers: { authorization: basicAuth("reviewer", "secret-pass") },
      })
    )
    assert.equal(response.status, 200)
    const payload = await response.json()

    // Only posted drafts WITH a tweet_id (the metrics join key) are surfaced,
    // most-recently-posted first. The posted draft that never got a tweet_id
    // is excluded (it cannot be correlated to metrics).
    assert.deepEqual(payload.drafts.posted.map((d) => d.id), ["d_posted_metrics", "d_posted_nometrics"])

    const withMetrics = payload.drafts.posted.find((d) => d.id === "d_posted_metrics")
    assert.deepEqual(withMetrics.metrics, { at: "2026-05-20T00:00:00Z", likes: 42, retweets: 7, replies: 3 })
    // The grade-join keys the corpus routine needs travel with the row.
    assert.equal(withMetrics.type, "fire")
    assert.equal(withMetrics.event_id, "ev1")
    assert.equal(withMetrics.tweet_id, "t_100")

    // A posted draft with no metrics yet joins to null, not undefined/missing.
    const noMetrics = payload.drafts.posted.find((d) => d.id === "d_posted_nometrics")
    assert.equal(noMetrics.metrics, null)

    // The pending lane is unchanged.
    assert.deepEqual(payload.drafts.drafts.map((d) => d.id), ["d_pending"])
  } finally {
    globalThis.fetch = originalFetch
  }
})

test("state read failure stays unknown even when workflow runs succeed", async () => {
  setupEnv()
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url) => {
    if (String(url).includes("/actions/runs")) return actionsResponse()
    return { ok: false, status: 503, text: async () => "unavailable" }
  }
  try {
    const { GET } = await importFresh("app/api/dashboard/route.js")
    const response = await GET(new Request("http://localhost/api/dashboard", {
      headers: { authorization: basicAuth("reviewer", "secret-pass") },
    }))
    const payload = await response.json()
    assert.match(payload.stateError, /Failed to fetch state/)
    assert.equal(payload.productHealth, null)
    assert.equal(payload.config.status, "unknown")
    assert.equal(payload.config.writer_model, null)
    assert.equal(payload.runs[0].conclusion, "success")
  } finally { globalThis.fetch = originalFetch }
})

test("config endpoint reads the same actual bot snapshot and fails closed on unavailable state", async () => {
  setupEnv()
  const at = new Date().toISOString()
  const state = { run_history: [{ id: "actual-run", started_at: at, runtime_inventory: {
    schema_version: 1, captured_at: at, mode: "alerts", models: { writer: "recorded-bot-model" },
    flags: { metrics_enabled: false },
  } }] }
  const originalFetch = globalThis.fetch
  globalThis.fetch = async () => gistResponse(state)
  const request = () => new Request("http://localhost/api/config", {
    headers: { authorization: basicAuth("reviewer", "secret-pass") },
  })
  try {
    const { GET } = await importFresh("app/api/config/route.js")
    assert.equal((await GET(new Request("http://localhost/api/config"))).status, 401)
    const payload = await (await GET(request())).json()
    assert.equal(payload.writer_model, "recorded-bot-model")
    assert.equal(payload.status, "recorded")
    assert.equal(payload.flags.metrics_enabled, false)
    globalThis.fetch = async () => { throw new Error("unavailable") }
    const failed = await GET(request())
    assert.equal(failed.status, 503)
    assert.equal((await failed.json()).writer_model, null)
  } finally { globalThis.fetch = originalFetch }
})

test("cost projection uses the single authenticated state read and never exposes raw usage", async () => {
  setupEnv()
  const state = {drafts: [], llm_usage_observations: {schema_version: 1, observations: [], truncated: true, invalid: false}}
  const before = structuredClone(state), calls = [], originalFetch = globalThis.fetch
  globalThis.fetch = async url => { calls.push(String(url)); return String(url).includes("/actions/runs") ? actionsResponse() : gistResponse(state) }
  try {
    const {GET} = await importFresh("app/api/dashboard/route.js")
    const url = "http://localhost/api/dashboard?cost_scenario=google-standard-paid-2026-10-02"
    assert.equal((await GET(new Request(url))).status, 401)
    assert.equal(calls.length, 0)
    const response = await GET(new Request(url, {headers: {authorization: basicAuth("reviewer", "secret-pass")}}))
    const body = await response.json()
    assert.equal(body.costEvidence.scenario.eligible_records, 0)
    assert.equal(body.costEvidence.scenario.token_subtotal_usd, null)
    assert.equal(body.costEvidence.recorded.priced_subtotal_usd, null)
    assert.equal(body.state.llm_usage_observations, undefined)
    assert.equal(calls.length, 2)
    assert.deepEqual(state, before)
    state.llm_usage_observations = {private: "PRIVATE"}
    const bad = await (await GET(new Request(url, {headers: {authorization: basicAuth("reviewer", "secret-pass")}}))).json()
    assert.equal(bad.costEvidence.scenario.error, "invalid_usage_window")
    assert.ok(bad.state)
    assert.equal(bad.stateError, undefined)
    assert.equal(JSON.stringify(bad.costEvidence).includes("PRIVATE"), false)
    globalThis.fetch = async () => {throw new Error("offline")}
    const unavailable = await (await GET(new Request(url, {headers: {authorization: basicAuth("reviewer", "secret-pass")}}))).json()
    assert.equal(unavailable.costEvidence.recorded.status, "unavailable")
    assert.equal(unavailable.costEvidence.scenario.status, "unavailable")
  } finally { globalThis.fetch = originalFetch }
})
