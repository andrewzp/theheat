import test from "node:test"
import assert from "node:assert/strict"

import { importFresh } from "./helpers/import-fresh.js"

function workflowResponse(state, updatedAt = "2026-05-22T10:00:00Z") {
  return {
    ok: true,
    status: 200,
    async json() {
      return { id: 12345, name: state, state, updated_at: updatedAt }
    },
    async text() {
      return JSON.stringify({ state })
    },
  }
}

function workflowRunsResponse(runs = []) {
  return {
    ok: true,
    status: 200,
    async json() {
      return { workflow_runs: runs }
    },
    async text() {
      return JSON.stringify({ workflow_runs: runs })
    },
  }
}

function gistStateResponse(stateJson) {
  // readStateStore still hits the gist for state.json. The beacon moved off
  // the gist entirely (now lives in a repository variable).
  return {
    ok: true,
    status: 200,
    async json() {
      return {
        files: { "state.json": { content: JSON.stringify(stateJson), truncated: false } },
      }
    },
    async text() {
      return JSON.stringify({ state: stateJson })
    },
  }
}

function beaconVariableResponse(beaconJson) {
  // readRoutineBeacon now hits /repos/.../actions/variables/ROUTINE_BEACON,
  // which returns {name, value, created_at, updated_at} — value is the
  // beacon JSON serialized as a string.
  if (beaconJson === undefined) {
    return { ok: false, status: 404, async text() { return "Not Found" } }
  }
  return {
    ok: true,
    status: 200,
    async json() {
      return { name: "ROUTINE_BEACON", value: JSON.stringify(beaconJson) }
    },
  }
}

function basicAuth(username, password) {
  return `Basic ${Buffer.from(`${username}:${password}`, "utf-8").toString("base64")}`
}

test("fetchWorkflowState returns state + updated_at", async () => {
  const calls = []
  global.fetch = async (url) => {
    calls.push(url)
    return workflowResponse("active", "2026-05-22T09:00:00Z")
  }
  process.env.GITHUB_TOKEN = "ghp_test"

  const { fetchWorkflowState } = await importFresh("lib/automation.js")
  const result = await fetchWorkflowState("bot.yml")

  assert.equal(result.state, "active")
  assert.equal(result.updated_at, "2026-05-22T09:00:00Z")
  assert.match(calls[0], /actions\/workflows\/bot\.yml$/)
})

test("fetchWorkflowLastRun returns the most recent run", async () => {
  const calls = []
  global.fetch = async (url) => {
    calls.push(String(url))
    return (
    workflowRunsResponse([
      {
        id: 999,
        status: "completed",
        conclusion: "success",
        created_at: "2026-05-22T08:00:00Z",
      },
    ])
    )
  }
  process.env.GITHUB_TOKEN = "ghp_test"
  delete process.env.THEHEAT_AUTOMATION_BRANCH

  const { fetchWorkflowLastRun } = await importFresh("lib/automation.js")
  const result = await fetchWorkflowLastRun("bot.yml")

  assert.equal(result.id, 999)
  assert.equal(result.conclusion, "success")
  assert.match(calls[0], /branch=main/)
})

test("fetchWorkflowLastRun returns null when no runs exist", async () => {
  global.fetch = async () => workflowRunsResponse([])
  process.env.GITHUB_TOKEN = "ghp_test"

  const { fetchWorkflowLastRun } = await importFresh("lib/automation.js")
  const result = await fetchWorkflowLastRun("bot.yml")

  assert.equal(result, null)
})

test("readRoutineBeacon returns parsed value from ROUTINE_BEACON variable", async () => {
  const calls = []
  global.fetch = async (url) => {
    calls.push(String(url))
    return beaconVariableResponse({
      routine_last_run_at: "2026-05-22T15:04:58Z",
      routine_last_run_outcome: "graded",
    })
  }
  process.env.GITHUB_TOKEN = "ghp_test"

  const { readRoutineBeacon } = await importFresh("lib/automation.js")
  const result = await readRoutineBeacon()

  assert.equal(result.routine_last_run_at, "2026-05-22T15:04:58Z")
  assert.equal(result.routine_last_run_outcome, "graded")
  assert.match(calls[0], /\/actions\/variables\/ROUTINE_BEACON$/)
})

test("readRoutineBeacon returns null on 404 (variable unset)", async () => {
  global.fetch = async () => beaconVariableResponse(undefined)
  process.env.GITHUB_TOKEN = "ghp_test"

  const { readRoutineBeacon } = await importFresh("lib/automation.js")
  const result = await readRoutineBeacon()

  assert.equal(result, null)
})

test("getAutomationStatus composes workflows + routine + posting mode", async () => {
  global.fetch = async (url) => {
    const u = String(url)
    if (u.includes("/runs?")) {
      return workflowRunsResponse([
        {
          id: 1,
          status: "completed",
          conclusion: "success",
          created_at: "2026-05-22T08:00:00Z",
        },
      ])
    }
    if (u.includes("/actions/workflows/")) {
      return workflowResponse("active")
    }
    if (u.includes("/actions/variables/")) {
      return beaconVariableResponse({
        routine_last_run_at: "2026-05-22T15:04:58Z",
        routine_last_run_outcome: "graded",
      })
    }
    // Falls through to the gist URL for state.json.
    return gistStateResponse({
      drafts: [
        { status: "pending", approval_policy: { mode: "manual_only" } },
        { status: "pending", approval_policy: { mode: "manual_only" } },
        { status: "pending", approval_policy: { mode: "armed_auto" } },
        { status: "pending", approval_policy: { mode: "suggested_auto" } },
      ],
    })
  }
  process.env.GITHUB_TOKEN = "ghp_test"
  process.env.GIST_ID = "test_gist_id"
  process.env.STATE_BACKEND = "gist"
  process.env.THEHEAT_STATE_BACKEND = "gist"

  const { getAutomationStatus } = await importFresh("lib/automation.js")
  const status = await getAutomationStatus()

  assert.equal(status.workflows.length, 5)
  assert.equal(status.workflows[0].file, "bot.yml")
  assert.equal(status.workflows[3].file, "source-health-sentinel.yml")
  assert.equal(status.routine.last_run_outcome, "graded")
  assert.equal(status.posting_mode_summary.manual_only_count, 2)
  assert.equal(status.posting_mode_summary.armed_auto_count, 1)
  assert.equal(status.posting_mode_summary.suggested_count, 1)
})

test("getAutomationStatus reports posting mode unavailable when state store read fails", async () => {
  global.fetch = async (url) => {
    if (url.includes("/runs?")) {
      return workflowRunsResponse([
        {
          id: 1,
          status: "completed",
          conclusion: "success",
          created_at: "2026-05-22T08:00:00Z",
        },
      ])
    }
    if (url.includes("/actions/workflows/")) {
      return workflowResponse("active")
    }
    throw new Error("gist unavailable")
  }
  process.env.GITHUB_TOKEN = "ghp_test"
  process.env.GIST_ID = "test_gist_id"
  process.env.THEHEAT_STATE_BACKEND = "gist"

  const { getAutomationStatus } = await importFresh("lib/automation.js")
  const status = await getAutomationStatus()

  assert.equal(status.posting_mode_summary, null)
  assert.match(status.posting_mode_error, /gist unavailable|fetch failed/i)
})

test("GET /api/automation returns 401 without auth when configured", async () => {
  process.env.DASHBOARD_USERNAME = "admin"
  process.env.DASHBOARD_PASSWORD = "secret"
  process.env.GITHUB_TOKEN = "ghp_test"
  process.env.GIST_ID = "test_gist_id"
  process.env.STATE_BACKEND = "gist"
  process.env.THEHEAT_STATE_BACKEND = "gist"

  const { GET } = await importFresh("app/api/automation/route.js")
  const req = new Request("http://localhost/api/automation")
  const res = await GET(req)

  assert.equal(res.status, 401)
})

test("GET /api/automation returns combined status with valid auth", async () => {
  process.env.DASHBOARD_USERNAME = "admin"
  process.env.DASHBOARD_PASSWORD = "secret"
  process.env.GITHUB_TOKEN = "ghp_test"
  process.env.GIST_ID = "test_gist_id"
  process.env.STATE_BACKEND = "gist"
  process.env.THEHEAT_STATE_BACKEND = "gist"

  global.fetch = async (url) => {
    const u = String(url)
    if (u.includes("/runs?")) {
      return workflowRunsResponse([
        {
          id: 7,
          status: "completed",
          conclusion: "success",
          created_at: "2026-05-22T08:00:00Z",
        },
      ])
    }
    if (u.includes("/actions/workflows/")) {
      return workflowResponse("active")
    }
    if (u.includes("/actions/variables/")) {
      return beaconVariableResponse({
        routine_last_run_at: "2026-05-22T15:04:58Z",
        routine_last_run_outcome: "graded",
      })
    }
    return gistStateResponse({
      drafts: [{ status: "pending", approval_policy: { mode: "manual_only" } }],
    })
  }

  const { GET } = await importFresh("app/api/automation/route.js")
  const req = new Request("http://localhost/api/automation", {
    headers: { authorization: basicAuth("admin", "secret") },
  })
  const res = await GET(req)
  const body = await res.json()

  assert.equal(res.status, 200)
  assert.equal(body.workflows.length, 5)
  assert.equal(body.routine.last_run_outcome, "graded")
  assert.equal(body.posting_mode_summary.manual_only_count, 1)
})

test("GET /api/automation degrades to 200 with workflow errors when GH API throws", async () => {
  // getAutomationStatus catches per-workflow + per-helper errors and returns a
  // degraded-but-valid response. The dashboard strip should then show red dots
  // (per-workflow .error populated) rather than the whole strip failing.
  process.env.DASHBOARD_USERNAME = "admin"
  process.env.DASHBOARD_PASSWORD = "secret"
  process.env.GITHUB_TOKEN = "ghp_test"
  process.env.GIST_ID = "test_gist_id"
  process.env.STATE_BACKEND = "gist"
  process.env.THEHEAT_STATE_BACKEND = "gist"

  global.fetch = async () => {
    throw new Error("ECONNREFUSED")
  }

  const { GET } = await importFresh("app/api/automation/route.js")
  const req = new Request("http://localhost/api/automation", {
    headers: { authorization: basicAuth("admin", "secret") },
  })
  const res = await GET(req)
  const body = await res.json()

  assert.equal(res.status, 200, "degraded — getAutomationStatus catches errors")
  assert.equal(body.workflows.length, 5, "all 5 workflow rows present")
  for (const wf of body.workflows) {
    assert.ok(wf.error, `workflow ${wf.name} should have .error populated`)
    assert.match(wf.error, /ECONNREFUSED|fetch failed/i)
  }
  // Routine + posting-mode helpers also return null on fetch fail.
  assert.equal(body.routine.last_run_at, null)
  assert.equal(body.posting_mode_summary, null)
  assert.match(body.posting_mode_error, /ECONNREFUSED|fetch failed/i)
})

test("GET /api/automation reuses the short-lived status cache", async () => {
  process.env.DASHBOARD_USERNAME = "admin"
  process.env.DASHBOARD_PASSWORD = "secret"
  process.env.GITHUB_TOKEN = "ghp_test"
  process.env.GIST_ID = "test_gist_id"
  process.env.THEHEAT_STATE_BACKEND = "gist"
  delete process.env.THEHEAT_AUTOMATION_CACHE_TTL_MS

  let actionCalls = 0
  let gistCalls = 0
  let beaconCalls = 0
  global.fetch = async (url) => {
    const u = String(url)
    if (u.includes("/runs?")) {
      actionCalls++
      return workflowRunsResponse([
        {
          id: 7,
          status: "completed",
          conclusion: "success",
          created_at: "2026-05-22T08:00:00Z",
        },
      ])
    }
    if (u.includes("/actions/workflows/")) {
      actionCalls++
      return workflowResponse("active")
    }
    if (u.includes("/actions/variables/")) {
      beaconCalls++
      return beaconVariableResponse({
        routine_last_run_at: "2026-05-22T15:04:58Z",
        routine_last_run_outcome: "graded",
      })
    }
    gistCalls++
    return gistStateResponse({
      drafts: [{ status: "pending", approval_policy: { mode: "manual_only" } }],
    })
  }

  const { GET } = await importFresh("app/api/automation/route.js")
  const req = new Request("http://localhost/api/automation", {
    headers: { authorization: basicAuth("admin", "secret") },
  })
  const first = await GET(req)
  const second = await GET(req)

  assert.equal(first.status, 200)
  assert.equal(second.status, 200)
  // 5 workflows × 2 calls (state + runs) = 10, but cache dedupes the second
  // request entirely. The gist is hit once by readStateStore, and the variables
  // endpoint is hit three times on the first pass (both beacons + collection pause).
  // The second GET is a cache hit on all.
  assert.equal(actionCalls, 10)
  assert.equal(gistCalls, 1)
  assert.equal(beaconCalls, 3)
})

function pauseRequest() {
  return new Request("http://localhost/api/automation", {
    headers: { authorization: basicAuth("pause-reviewer", "invented-password") },
  })
}

function configurePauseBoundary() {
  Object.assign(process.env, {
    NODE_ENV: "production", DASHBOARD_USERNAME: "pause-reviewer", DASHBOARD_PASSWORD: "invented-password",
    GITHUB_TOKEN: "invented-token", GIST_ID: "invented-gist", THEHEAT_STATE_BACKEND: "gist", STATE_BACKEND: "gist",
  })
  delete process.env.DASHBOARD_AUTH_DISABLED
  delete process.env.THEHEAT_AUTOMATION_CACHE_TTL_MS
}

function pauseBoundaryFetch(pauseResponse, calls, savedState = { drafts: [], source_health: { invented: { status: "failed" } } }) {
  return async (url, options) => {
    const u = String(url)
    calls.push({ url: u, options })
    if (u.endsWith("/actions/variables/THEHEAT_PRODUCTION_PAUSED")) return pauseResponse()
    if (u.includes("/actions/variables/")) return beaconVariableResponse(undefined)
    if (u.includes("/runs?")) return workflowRunsResponse([{ conclusion: "success", created_at: "2026-10-10T01:00:00Z" }])
    if (u.includes("/actions/workflows/")) return workflowResponse("active")
    return gistStateResponse(savedState)
  }
}

test("automation boundary authenticates before all reads including unconfigured auth", async () => {
  configurePauseBoundary()
  const calls = []
  global.fetch = pauseBoundaryFetch(() => Response.json({ value: "1" }), calls)
  const { GET } = await importFresh("app/api/automation/route.js")
  assert.equal((await GET(new Request("http://localhost/api/automation"))).status, 401)
  delete process.env.DASHBOARD_USERNAME
  delete process.env.DASHBOARD_PASSWORD
  assert.equal((await GET(pauseRequest())).status, 503)
  assert.deepEqual(calls, [])
})

test("automation boundary keeps separate flags, retained workflow details and source state without mutation", async () => {
  configurePauseBoundary()
  process.env.THEHEAT_PRODUCTION_PAUSED = "0"
  const calls = []
  const saved = { drafts: [], source_health: { invented: { status: "failed" } }, runtime_inventory: { marker: "retained" } }
  const original = structuredClone(saved)
  global.fetch = pauseBoundaryFetch(() => Response.json({ value: "1" }), calls, saved)
  const { GET } = await importFresh("app/api/automation/route.js")
  const response = await GET(pauseRequest())
  assert.equal(response.headers.get("cache-control"), "private, no-store")
  const body = await response.json()
  assert.equal(body.collection_pause.status, "configured")
  assert.equal(body.dashboard_generation_pause, false)
  assert.equal(body.workflows[0].last_run_at, "2026-10-10T01:00:00Z")
  assert.equal(body.workflows[0].last_run_conclusion, "success")
  assert.deepEqual(saved, original)
  assert.ok(calls.every(call => !call.options?.method || call.options.method === "GET"))
  assert.equal("runtime_inventory" in body, false)
})

test("shared cache coalesces the pause read and keeps the default fifteen-second age", async () => {
  configurePauseBoundary()
  const originalNow = Date.now
  let now = originalNow()
  Date.now = () => now
  let release
  const pauseResponse = new Promise(resolve => { release = resolve })
  const calls = []
  global.fetch = pauseBoundaryFetch(() => pauseResponse, calls)
  try {
    const { GET } = await importFresh("app/api/automation/route.js")
    const firstPromise = GET(pauseRequest())
    const secondPromise = GET(pauseRequest())
    release(Response.json({ value: "1" }))
    const [first, second] = await Promise.all([firstPromise, secondPromise])
    const firstBody = await first.json()
    assert.deepEqual(await second.json(), firstBody)
    const pauseCalls = () => calls.filter(call => call.url.endsWith("/THEHEAT_PRODUCTION_PAUSED")).length
    assert.equal(pauseCalls(), 1)
    now += 14999
    assert.deepEqual(await (await GET(pauseRequest())).json(), firstBody)
    assert.equal(pauseCalls(), 1)
    now += 1
    global.fetch = pauseBoundaryFetch(() => new Response("upstream private denial", { status: 403 }), calls)
    const failedRefresh = await GET(pauseRequest())
    assert.equal(failedRefresh.headers.get("cache-control"), "private, no-store")
    assert.deepEqual((await failedRefresh.json()).collection_pause, { status: "unknown", checked_at: null, reason: "unavailable" })
    assert.equal(pauseCalls(), 2)
  } finally {
    Date.now = originalNow
  }
})

for (const stage of ["workflow-state", "workflow-body", "beacon", "gist-body", "raw-body"]) {
  test(`a stalled ${stage} read leaves the authenticated automation response usable`, async (t) => {
    configurePauseBoundary()
    const now = Date.parse("2026-12-02T07:54:44Z")
    const gistId = "a".repeat(32)
    process.env.GIST_ID = gistId
    const rawUrl = `https://gist.githubusercontent.com/fixture/${gistId}/raw/${"b".repeat(40)}/state.json`
    const state = { drafts: [], run_history: [{ mode: "alerts", started_at: "2026-12-01T21:37:45Z" }] }
    t.mock.method(Date, "now", () => now)
    const nativeTimeout = AbortSignal.timeout.bind(AbortSignal)
    t.mock.method(AbortSignal, "timeout", delay =>
      nativeTimeout(delay === 4000 || delay === 8000 ? 15 : 1000))
    const ordinary = pauseBoundaryFetch(() => Response.json({ value: "0" }), [], state)
    const registrations = file => workflowRunsResponse([{
      id: file === "bot" ? 1 : 2, status: "completed", event: "schedule",
      head_branch: "main", head_sha: "a".repeat(40), conclusion: "success",
      created_at: file === "bot" ? "2026-12-01T21:37:00Z" : "2026-12-01T21:36:45Z",
    }])
    let stallCount = 0
    let releaseStall
    let hardStop
    const stall = signal => new Promise((_resolve, reject) => {
      stallCount++
      releaseStall = () => reject(new Error("fixture cleanup"))
      if (signal?.aborted) reject(signal.reason)
      else signal?.addEventListener("abort", () => reject(signal.reason), { once: true })
    })
    t.mock.method(globalThis, "fetch", async (url, options) => {
      const u = String(url)
      assert.equal(options.method || "GET", "GET")
      const { signal } = options
      if (stage === "workflow-state" && u.endsWith("/workflows/source-health-sentinel.yml")) return stall(signal)
      if (u.includes("/workflows/source-health-sentinel.yml/runs?")) {
        if (stage === "workflow-body") return { ok: true, json: () => stall(signal) }
        return registrations("sentinel")
      }
      if (u.includes("/workflows/bot.yml/runs?")) return registrations("bot")
      if (stage === "beacon" && u.endsWith("/actions/variables/ROUTINE_BEACON")) return stall(signal)
      if (u.endsWith(`/gists/${gistId}`)) {
        if (stage === "gist-body") return { ok: true, json: () => stall(signal) }
        if (stage === "raw-body") {
          const bytes = Buffer.byteLength(JSON.stringify(state))
          return Response.json({ id: gistId, owner: { login: "fixture" },
            files: { "state.json": { filename: "state.json", truncated: true, size: bytes, raw_url: rawUrl } } })
        }
      }
      if (u === rawUrl) {
        assert.equal(options.credentials, "omit")
        assert.equal(options.redirect, "error")
        assert.equal(options.headers, undefined)
        const body = new ReadableStream({ async start(controller) {
          controller.enqueue(new TextEncoder().encode("{"))
          try { await stall(signal) } catch (error) { controller.error(error) }
        } })
        return new Response(body, { status: 200 })
      }
      return ordinary(url, options)
    })
    try {
      const { GET } = await importFresh("app/api/automation/route.js")
      const [a, b] = await Promise.race([
        Promise.all([GET(pauseRequest()), GET(pauseRequest())]),
        new Promise((_resolve, reject) => {
          hardStop = setTimeout(() => reject(new Error("automation did not settle after one stalled read")), 350)
        }),
      ])
      assert.equal(a.status, 200)
      const status = await a.json()
      assert.deepEqual(await b.json(), status)
      assert.equal(stallCount, 1, "shared pending reads must settle without retry")
      assert.equal(status.collection_pause.status, "not_configured")
      assert.equal(status.workflows.find(row => row.file === "bot.yml").last_run_conclusion, "success")
      if (stage.startsWith("workflow")) {
        const sentinel = status.workflows.find(row => row.file === "source-health-sentinel.yml")
        assert.match(sentinel.error, /abort|time/i)
        assert.equal(status.collection_recovery.status, "activity_unavailable")
      } else if (stage === "beacon") {
        assert.equal(status.routine.last_run_at, null)
        assert.equal(status.collection_recovery.status, "registration_gap")
      } else {
        assert.equal(status.posting_state_summary, null)
        assert.match(status.posting_mode_error, /abort|time|raw state/i)
        assert.equal(status.collection_recovery, null)
      }
    } finally {
      clearTimeout(hardStop)
      releaseStall?.()
    }
  })
}

test("authenticated serialization failure retains no-store response policy", async () => {
  configurePauseBoundary()
  const calls = []
  const ordinary = pauseBoundaryFetch(() => Response.json({ value: "0" }), calls)
  global.fetch = async (url, options) => {
    if (String(url).endsWith("/workflows/bot.yml")) return { ok: true, json: async () => ({ state: 1n }) }
    return ordinary(url, options)
  }
  const { GET } = await importFresh("app/api/automation/route.js")
  const response = await GET(pauseRequest())
  assert.equal(response.status, 500)
  assert.equal(response.headers.get("cache-control"), "private, no-store")
})
