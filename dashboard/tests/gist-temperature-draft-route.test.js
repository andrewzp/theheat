/** Invented Gist boundary; real Python PNG qualification, route and lossless state writers.
 * No source/model/platform requests: the only fetches are explicitly intercepted below.
 */
import assert from "node:assert/strict"
import test from "node:test"
import { spawnFixtureWithFileInput } from "./helpers/fixture-file-input.js"
import { createHash } from "node:crypto"
import path from "node:path"
import React from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { importFresh } from "./helpers/import-fresh.js"
import { policy, runtimeRun } from "./helpers/review-policy.js"
import { draftIdentity, fingerprint, reviewIsCurrent, approvalIsCurrent } from "../lib/draft-revisions.js"
import { prepareGistTemperatureMedia, validGistTemperatureMedia } from "../lib/gist-temperature-media.js"
import { draftReviewControls } from "../lib/draft-review-ui.js"
import { dispatchSender, outboxEntry, planOutbox } from "../lib/gist-sender-outbox.js"
import { temperatureMediaTiming } from "../lib/temperature-media-timing.js"
import { GraphicState, MediaControls } from "../app/components/GraphicPreview.js"
import manifest from "../lib/graphic-runtime-manifest.json" with { type: "json" }

const root = path.resolve(process.cwd(), "..")
const python = process.env.THEHEAT_TEST_PYTHON || "python3"
const digest = bytes => createHash("sha256").update(bytes).digest("hex")
const fixtureCode = `
import json,sys,socket
socket.socket.connect=lambda *a,**k: (_ for _ in ()).throw(AssertionError('external connection trapped'))
from tests.dashboard_graphic_helpers import saved_temperature_preview
value=json.load(sys.stdin)
state,request=saved_temperature_preview()
draft=state['drafts'][0]
draft.update(content_revision=1,decision_revision=0,event_id=draft['review_context']['two_bot']['bundle']['event_id'],created_at=value['now'])
state.update(run_history=[value['runtime']],publish_ledger={},errors=[])
other=dict(draft,id='invented-secondary')
state['drafts'].append(other)
print(json.dumps(dict(raw_state=json.dumps(state,ensure_ascii=False),raw_bundle=json.dumps(draft['review_context']['two_bot']['bundle'],ensure_ascii=False))))
`
const renderCode = `
import json,sys,socket
socket.socket.connect=lambda *a,**k: (_ for _ in ()).throw(AssertionError('external connection trapped'))
from src.dashboard_preview.preview import build_preview
from src.dashboard_preview.reader import Budget
value=json.load(sys.stdin)
state=json.loads(value['raw_state'])
body=build_preview(value['request'],policy_sha=value['policy'],runtime_sha=value['runtime'],read_state=lambda:state,budget=Budget())
sys.stdout.buffer.write(body)
`
function pythonJSON(code, input) {
  const result = spawnFixtureWithFileInput(python, ["-c", code], { cwd: root, input: JSON.stringify(input), encoding: "utf8", timeout: 30000,
    env: { PATH: process.env.PATH, HOME: "/nonexistent-invented-gist-test", LC_ALL: "C", LANG: "C", NETRC: "/dev/null",
      PYTHON_DOTENV_DISABLED: "1", PYTHONDONTWRITEBYTECODE: "1", NO_PROXY: "*", no_proxy: "*" } })
  assert.equal(result.status, 0, JSON.stringify({ stderr: result.stderr, signal: result.signal,
    error: result.error ? { name: result.error.name, code: result.error.code, message: result.error.message } : null }))
  return JSON.parse(result.stdout)
}
let fixture
const fixtureTime = "2026-09-09T13:00:00.000Z"
const reportTime = "2026-09-09T12:59:00.000Z"
const dayMs = 24 * 60 * 60 * 1000
function inventedFixture() {
  fixture ??= pythonJSON(fixtureCode, { now: fixtureTime, runtime: runtimeRun(reportTime) })
  return structuredClone(fixture)
}
function revision(draft) { return { ...draftIdentity(draft), decision_revision: draft.decision_revision ?? 0 } }
function body(draft, action, extra = {}) { return { draftId: draft.id, action, expectedRevision: revision(draft), ...extra } }

async function withGist(run, options = {}) {
  const values = inventedFixture()
  let rawState = values.raw_state, patches = [], previews = [], dispatches = [], reads = 0
  const originalFetch = globalThis.fetch
  const originalNow = Date.now
  let clock = Date.parse(fixtureTime)
  let stamp = reportTime
  Date.now = () => clock
  const keys = ["NODE_ENV", "DASHBOARD_USERNAME", "DASHBOARD_PASSWORD", "THEHEAT_STATE_BACKEND", "THEHEAT_DB_PATH", "GIST_ID", "GITHUB_TOKEN", "VERCEL", "VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"]
  const previous = Object.fromEntries(keys.map(k => [k, process.env[k]]))
  Object.assign(process.env, { NODE_ENV: "production", DASHBOARD_USERNAME: "invented-reviewer", DASHBOARD_PASSWORD: "invented-password",
    THEHEAT_STATE_BACKEND: "gist", THEHEAT_DB_PATH: "", GIST_ID: "invented-gist-media-route", GITHUB_TOKEN: "invented-not-a-real-token" })
  for (const key of ["VERCEL", "VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"]) delete process.env[key]
  const headers = { "Content-Type": "application/json", Host: "localhost:3000", Authorization: `Basic ${Buffer.from("invented-reviewer:invented-password").toString("base64")}` }
  const state = () => JSON.parse(rawState)
  const get = (id = "invented-station") => state().drafts.find(d => d.id === id)
  function replaceState(value) { rawState = typeof value === "string" ? value : JSON.stringify(value) }
  function at(time) {
    clock = time
    const reportAt = new Date(time - 60000).toISOString()
    // Keep the unrelated policy heartbeat current without rewriting source or draft identity.
    rawState = rawState.replaceAll(`"${stamp}"`, `"${reportAt}"`)
    stamp = reportAt
  }
  globalThis.fetch = async (url, request = {}) => {
    url = String(url)
    if (url === "http://localhost:3000/api/graphic_preview") {
      const requestBody = JSON.parse(request.body)
      assert.equal(request.method, "POST"); assert.equal(request.redirect, "error")
      assert.equal(request.headers.Origin, "http://localhost:3000")
      assert.equal(request.headers.authorization, headers.Authorization)
      assert.equal(requestBody.format, "png")
      previews.push(requestBody)
      options.onPreview?.({ state, get, replaceState, previews })
      if (options.previewFailure) return new Response("invented refused preview", { status: 409 })
      const response = pythonJSON(renderCode, { raw_state: rawState, request: requestBody,
        policy: manifest.identity.policy_source_sha256, runtime: manifest.runtime_sha256 })
      assert.equal(response.png_sha256, digest(Buffer.from(response.png_base64, "base64")))
      options.changePreview?.(response)
      return new Response(JSON.stringify(response), { headers: { "Content-Type": "application/json" } })
    }
    if (url === "https://api.github.com/gists/invented-gist-media-route") {
      if (request.method === "PATCH") {
        const patch = JSON.parse(request.body)
        assert.deepEqual(Object.keys(patch.files), ["state.json"])
        rawState = patch.files["state.json"].content
        patches.push(rawState)
        assert.ok(!rawState.includes('"png_base64"'), "PNG bytes must never be stored in Gist")
        options.onPatch?.({ state, get, replaceState, patches, at })
        return new Response("{}")
      }
      assert.ok(!request.method || request.method === "GET")
      reads++
      options.onRead?.({ state, get, replaceState, raw: () => rawState, reads })
      return new Response(JSON.stringify({ files: { "state.json": { content: rawState } } }))
    }
    if (url === "https://api.github.com/repos/andrewzp/theheat/actions/workflows/bot.yml/dispatches") {
      assert.equal(request.method, "POST")
      dispatches.push(JSON.parse(request.body))
      return new Response(null, { status: 204 })
    }
    assert.fail(`Unexpected external request: ${url}`)
  }
  try {
    const route = await importFresh("app/api/drafts/route.js")
    async function post(value) {
      const response = await route.POST(new Request("http://localhost:3000/api/drafts", { method: "POST", headers, body: JSON.stringify(value) }))
      return { status: response.status, body: await response.json() }
    }
    const previewRequest = request => pythonJSON(renderCode, { raw_state: rawState, request,
      policy: manifest.identity.policy_source_sha256, runtime: manifest.runtime_sha256 })
    const preview = draft => previewRequest({ draft_id: draft.id, expected_revision: revision(draft),
      expected_policy_source_sha256: manifest.identity.policy_source_sha256, expected_preview_runtime_sha256: manifest.runtime_sha256, format: "png" })
    const list = async (query = "") => {
      const response = await route.GET(new Request(`http://localhost:3000/api/drafts${query}`, { headers }))
      assert.equal(response.status, 200)
      return response.json()
    }
    await run({ post, state, get, replaceState, raw: () => rawState, patches, previews, dispatches, preview, at, list, rawBundle: values.raw_bundle })
  } finally {
    globalThis.fetch = originalFetch
    Date.now = originalNow
    for (const key of keys) { if (previous[key] === undefined) delete process.env[key]; else process.env[key] = previous[key] }
  }
}
async function attach(t) {
  const original = t.get(), preview = t.preview(original)
  const result = await t.post(body(original, "attach_graphic", { expectedMediaSha256: preview.media_descriptor_sha256 }))
  assert.equal(result.status, 200, JSON.stringify(result.body))
  assert.equal(validGistTemperatureMedia(t.get()), true)
  return { original, preview, attached: t.get() }
}
async function joint(t) {
  const current = t.get(), preview = t.preview(current)
  const result = await t.post(body(current, "review", { reviewConfirmed: true, mediaReviewConfirmed: true,
    expectedMediaSha256: preview.media_descriptor_sha256, expectedPolicySha256: fingerprint(policy) }))
  assert.equal(result.status, 200, JSON.stringify(result.body))
  return t.get()
}

const sourceMidnight = draft => Date.parse(`${draft.media_attachment.valid_date}T00:00:00Z`)
const expiresAt = draft => sourceMidnight(draft) + 5 * dayMs

test("temperature PNG approval matches the sender's UTC calendar window", async () => {
  await withGist(async t => {
    await attach(t)
    const reviewed = await joint(t), expires = expiresAt(reviewed)
    for (const [clock, code] of [[sourceMidnight(reviewed) - 1, "media_source_future"], [expires, "media_source_stale"]]) {
      t.at(clock)
      const before = t.raw()
      const held = await t.post(body(reviewed, "approve"))
      assert.equal(held.status, 409)
      assert.equal(held.body.code, code)
      assert.equal(t.raw(), before)
      assert.equal(t.dispatches.length, 0)
    }
    t.at(expires - 1)
    const saved = (await t.list()).drafts.find(row => row.id === reviewed.id)
    assert.equal(draftReviewControls(saved, expires - 1).canApprove, true)
    assert.equal((await t.post(body(reviewed, "approve"))).status, 200)
    assert.equal(t.dispatches.length, 1)
  })
})

test("expired temperature PNG stays inspectable, jointly reviewable and removable", async () => {
  await withGist(async t => {
    const { preview, attached } = await attach(t)
    const expires = expiresAt(attached)
    t.at(expires)
    const reviewed = await joint(t)
    const saved = (await t.list()).drafts.find(row => row.id === reviewed.id)
    const controls = draftReviewControls(saved, expires)
    assert.equal(controls.canEdit, true)
    assert.equal(controls.canApprove, false)
    assert.match(controls.sourceHold, /station date is outside the four-day posting window/)
    const status = { status: "ready", value: t.preview(reviewed) }
    assert.equal(status.value.png_sha256, preview.png_sha256)
    assert.equal(status.value.alt_text, preview.alt_text)
    const render = Component => renderToStaticMarkup(React.createElement(Component, { draft: saved, preview: status, onAction() {} }))
    assert.match(render(GraphicState), /data-graphic-state="temperature_source_held"/)
    assert.match(render(MediaControls), /Remove graphic/)
    assert.match(render(MediaControls), /Record joint review/)
    assert.equal((await t.post(body(reviewed, "remove_graphic"))).status, 200)
    assert.equal(t.get().media_attachment, undefined)
    assert.equal(reviewIsCurrent(t.get(), policy), false)
    const review = await t.post(body(t.get(), "review", { reviewConfirmed: true, expectedPolicySha256: fingerprint(policy) }))
    assert.equal(review.status, 200)
    assert.equal((await t.post(body(t.get(), "approve"))).status, 200)
    assert.equal(t.dispatches.length, 1)
  })
})

test("temperature timing requires a real date matching the retained observation", async () => {
  await withGist(async t => {
    const { attached } = await attach(t)
    assert.equal(temperatureMediaTiming(attached, sourceMidnight(attached)), null)
    for (const day of ["2026-09-09", "2026-09-31", "0000-09-08", "2026-09-08T00:00:00Z", null]) {
      const bad = structuredClone(attached)
      bad.media_attachment.valid_date = day
      if (day !== "2026-09-09") bad.review_context.two_bot.bundle.raw_signal_dump.evidence.valid_date = day
      assert.equal(temperatureMediaTiming(bad)?.code, "media_source_unqualified")
    }
    assert.equal(temperatureMediaTiming(attached, NaN)?.code, "media_source_unqualified")
  })
})

test("temperature expiry after the approval write rolls back only the unsent request", async () => {
  let expires
  await withGist(async t => {
    await attach(t)
    const reviewed = await joint(t)
    expires = expiresAt(reviewed)
    t.at(expires - 1)
    const held = await t.post(body(reviewed, "approve"))
    assert.equal(held.status, 409)
    assert.equal(held.body.code, "media_source_stale")
    assert.equal(held.body.rollbackSkipped, false)
    assert.equal(t.dispatches.length, 0)
    assert.equal(t.get().status, "pending")
    assert.equal(t.get().publish_intent_id, undefined)
    assert.deepEqual(t.get().review_binding, reviewed.review_binding)
  }, { onPatch: ({ patches, at }) => { if (patches.length === 3) at(expires) } })
})

test("temperature expiry holds queued sends while preserving unknown outcomes", async () => {
  await withGist(async t => {
    await attach(t)
    const reviewed = await joint(t), expires = expiresAt(reviewed)
    t.at(expires - 1)
    assert.equal((await t.post(body(reviewed, "approve"))).status, 200)
    const approved = t.get()
    const entry = outboxEntry({ commandId: "invented", draft: approved, publishIntentId: approved.publish_intent_id,
      activation: "invented", at: new Date(expires - 1).toISOString() })
    const plan = (row, at) => planOutbox({ outbox: { entry: row }, state: t.state(), activation: "invented", runs: {}, at: new Date(at) })
    assert.deepEqual(plan(entry, expires - 1).dispatch, ["entry"])
    t.at(expires)
    const held = plan(entry, expires)
    assert.deepEqual(held.dispatch, [])
    assert.equal(held.outbox.entry.code, "media_source_stale")
    const uncertain = { ...entry, state: "uncertain", attempts: 1, code: "dispatch_request_uncertain" }
    assert.deepEqual(plan(uncertain, expires).outbox.entry, uncertain)
    assert.deepEqual(await dispatchSender(approved, entry, {
      now: () => new Date(expires), fetchImpl() { assert.fail("Expired graphic reached dispatch") },
    }), { state: "superseded", code: "media_source_stale" })
  })
})

test("a prior-policy temperature image dispatch remains open to late reconciliation", async () => {
  await withGist(async t => {
    await attach(t)
    await joint(t)
    assert.equal((await t.post(body(t.get(), "approve"))).status, 200)
    const approved = t.get(), now = Date.now()
    const entry = outboxEntry({ commandId: "invented", draft: approved, publishIntentId: approved.publish_intent_id,
      activation: "invented", at: new Date(now - 600000).toISOString() })
    const state = t.state()
    state.run_history[0].runtime_inventory.editorial_policy.execution_sha256 = "b".repeat(64)
    const plan = (row, runs = {}) => planOutbox({ outbox: { entry: row }, state, activation: "invented", runs, at: new Date(now) })
    assert.equal(plan(entry).outbox.entry.code, "approval_not_current")
    const uncertain = { ...entry, state: "uncertain", attempts: 1, attempt_at: entry.created_at, code: "dispatch_request_uncertain" }
    const stillOpen = plan(uncertain)
    assert.deepEqual(stillOpen.dispatch, [])
    assert.deepEqual(stillOpen.outbox.entry, uncertain)
    const cancelled = plan(uncertain, { entry: { id: 1, status: "completed", conclusion: "cancelled", updated_at: entry.created_at } })
    assert.deepEqual(cancelled.dispatch, [])
    assert.equal(cancelled.outbox.entry.code, "approval_not_current")
    state.publish_ledger[entry.event_id] = { intent_id: entry.publish_intent_id, phase: "confirmed", tweet_id: "12345" }
    assert.equal(plan(stillOpen.outbox.entry).outbox.entry.state, "completed")
  })
})

test("real PNG -> lossless Gist attach -> joint review -> manual approval preserves exact recipe and source", async () => {
  await withGist(async t => {
    const { original, preview, attached } = await attach(t)
    assert.equal(attached.content_revision, original.content_revision + 1)
    assert.equal(attached.decision_revision, original.decision_revision + 1)
    assert.deepEqual(attached.media_attachment, preview.media_descriptor)
    assert.equal(reviewIsCurrent(attached, policy), false)
    assert.ok(t.raw().includes(t.rawBundle), "original source numeric tokens must be retained")
    assert.ok(attached.revision_history.some(row => row.content_revision === original.content_revision
      && fingerprint(row.review_context?.two_bot?.bundle) === fingerprint(original.review_context.two_bot.bundle)))
    const unreviewed = await t.post(body(attached, "approve"))
    assert.equal(unreviewed.status, 409); assert.equal(t.dispatches.length, 0)
    const reviewed = await joint(t)
    assert.equal(reviewed.review_binding.kind, "human_media")
    assert.equal(reviewed.review_binding.media_sha256, fingerprint(preview.media_descriptor))
    assert.equal(reviewIsCurrent(reviewed, policy), true)
    const approved = await t.post(body(reviewed, "approve"))
    assert.equal(approved.status, 200, JSON.stringify(approved.body))
    const saved = t.get()
    assert.equal(approvalIsCurrent(saved, "manual", policy), true)
    assert.deepEqual(saved.media_attachment, preview.media_descriptor)
    assert.equal(t.dispatches.length, 1)
    assert.equal(t.dispatches[0].inputs.publish_intent_id, saved.publish_intent_id)
    assert.equal(t.dispatches[0].inputs.text_source, "state")
    assert.equal(Object.hasOwn(t.dispatches[0].inputs, "tweet_text"), false)
    assert.equal((await t.post(body(saved, "approve"))).status, 409)
    assert.equal(t.dispatches.length, 1)
  })
})

test("repeated attach is idempotent; removal changes revision and retains exact prior attachment in history", async () => {
  await withGist(async t => {
    const { preview, attached } = await attach(t)
    const repeated = await t.post(body(attached, "attach_graphic", { expectedMediaSha256: preview.media_descriptor_sha256 }))
    assert.equal(repeated.status, 200, JSON.stringify(repeated.body))
    assert.equal(t.get().content_revision, attached.content_revision)
    assert.equal(t.get().revision_history.length, attached.revision_history.length)
    await joint(t)
    const reviewed = t.get(), removed = await t.post(body(reviewed, "remove_graphic"))
    assert.equal(removed.status, 200, JSON.stringify(removed.body))
    assert.equal(Object.hasOwn(t.get(), "media_attachment"), false)
    assert.equal(t.get().content_revision, reviewed.content_revision + 1)
    assert.equal(reviewIsCurrent(t.get(), policy), false)
    assert.ok(t.get().revision_history.some(row => row.content_revision === reviewed.content_revision
      && row.text === reviewed.text && row.review_binding?.kind === "human_media"
      && fingerprint(row.media_attachment) === fingerprint(preview.media_descriptor)))
    assert.ok(t.raw().includes(t.rawBundle))
    const revisionBefore = revision(t.get())
    assert.equal((await t.post(body(t.get(), "remove_graphic"))).status, 200)
    assert.deepEqual(revision(t.get()), revisionBefore)
    assert.equal(t.dispatches.length, 0)
  })
})

for (const failure of ["missing_checkbox", "missing_hash", "stale_hash", "text_only"]) test(`joint media review refuses ${failure} without write or dispatch`, async () => {
  await withGist(async t => {
    const { preview } = await attach(t)
    const before = t.raw(), count = t.patches.length
    const extra = { reviewConfirmed: true, mediaReviewConfirmed: true, expectedMediaSha256: preview.media_descriptor_sha256, expectedPolicySha256: fingerprint(policy) }
    if (failure === "missing_checkbox" || failure === "text_only") delete extra.mediaReviewConfirmed
    if (failure === "missing_hash") delete extra.expectedMediaSha256
    if (failure === "stale_hash") extra.expectedMediaSha256 = "0".repeat(64)
    const result = await t.post(body(t.get(), "review", extra))
    assert.equal(result.status, 409, JSON.stringify(result.body))
    assert.equal(t.raw(), before); assert.equal(t.patches.length, count); assert.equal(t.dispatches.length, 0)
  })
})

for (const change of ["png", "alt", "draft", "policy", "renderer", "extra_descriptor", "unknown_kind"]) test(`attach rejects changed ${change} response through actual route`, async () => {
  await withGist(async t => {
    const original = t.get(), preview = t.preview(original), before = t.raw()
    const result = await t.post(body(original, "attach_graphic", { expectedMediaSha256: preview.media_descriptor_sha256 }))
    assert.equal(result.status, 409, JSON.stringify(result.body)); assert.equal(t.raw(), before)
    assert.equal(t.patches.length, 0); assert.equal(t.dispatches.length, 0)
  }, { changePreview(value) {
    if (change === "png") value.png_base64 = Buffer.from("invented changed bytes").toString("base64")
    if (change === "alt") value.alt_text += " changed"
    if (change === "draft") value.draft_id = "invented-secondary"
    if (change === "policy") value.policy_source_sha256 = "0".repeat(64)
    if (change === "renderer") value.media_descriptor.renderer.implementation_sha256 = "0".repeat(64)
    if (change === "extra_descriptor") value.media_descriptor.url = "https://example.invalid/arbitrary.png"
    if (change === "unknown_kind") value.media_descriptor.kind = "experimental_pg_image"
  } })
})

test("preview refusal and stale draft revision never write an attachment", async () => {
  await withGist(async t => {
    const before = t.raw(), original = t.get(), preview = t.preview(original)
    assert.equal((await t.post(body(original, "attach_graphic", { expectedMediaSha256: preview.media_descriptor_sha256 }))).status, 409)
    assert.equal(t.raw(), before); assert.equal(t.dispatches.length, 0)
  }, { previewFailure: true })
  await withGist(async t => {
    const original = t.get(), preview = t.preview(original)
    assert.equal((await t.post(body(original, "edit", { editedText: "Invented changed station wording." }))).status, 200)
    const before = t.raw()
    assert.equal((await t.post(body(original, "attach_graphic", { expectedMediaSha256: preview.media_descriptor_sha256 }))).status, 409)
    assert.equal(t.raw(), before); assert.equal(t.dispatches.length, 0)
  })
})

test("draft switch rechecks the selected draft even when both retained source recipes are identical", async () => {
  await withGist(async t => {
    const preview = t.preview(t.get()), other = t.get("invented-secondary"), before = t.raw()
    // The preview transport returns a real image for the selected second draft,
    // but the client must name exactly its own descriptor/revision, not reuse an old result.
    const result = await t.post(body(other, "attach_graphic", { expectedMediaSha256: preview.media_descriptor_sha256 }))
    // Identical retained source recipes can legitimately have the same digest;
    // exact selected draft/revision binding is independently checked by the helper.
    assert.equal(result.status, 200, JSON.stringify(result.body))
    assert.equal(t.get().media_attachment, undefined)
    assert.equal(validGistTemperatureMedia(t.get("invented-secondary")), true)
    assert.notEqual(t.raw(), before)
  })
})

for (const action of ["attach_graphic", "remove_graphic", "review", "approve"]) test(`${action} preserves unresolved send fences and never writes or dispatches`, async () => {
  await withGist(async t => {
    const preview = t.preview(t.get())
    const state = t.state(), selected = state.drafts[0]
    state.publish_ledger[selected.event_id] = { phase: "unknown", publish_intent_id: "invented-unknown-attempt" }
    t.replaceState(state)
    const before = t.raw()
    const result = await t.post(body(t.get(), action, { reviewConfirmed: true, mediaReviewConfirmed: true,
      expectedPolicySha256: fingerprint(policy), expectedMediaSha256: preview.media_descriptor_sha256 }))
    assert.equal(result.status, 409); assert.equal(result.body.code, "publication_unresolved")
    assert.equal(t.raw(), before); assert.equal(t.patches.length, 0); assert.equal(t.previews.length, 0); assert.equal(t.dispatches.length, 0)
  })
})

test("source numeric-token change at confirmation is refused without overwriting the changed Gist", async () => {
  let changed
  await withGist(async t => {
    const preview = t.preview(t.get())
    const result = await t.post(body(t.get(), "attach_graphic", { expectedMediaSha256: preview.media_descriptor_sha256 }))
    assert.equal(result.status, 409, JSON.stringify(result.body))
    assert.equal(t.patches.length, 0); assert.equal(t.dispatches.length, 0)
    assert.equal(t.raw(), changed)
  }, { onRead({ reads, raw, replaceState }) {
    if (reads !== 2) return
    const original = raw()
    changed = original.replace('"lat": 40.0', '"lat": 40')
    assert.notEqual(changed, original, "fixture must retain an actual numeric spelling distinction")
    replaceState(changed)
  } })
})

test("legacy zero revision draft can attach using its explicit projected revision", async () => {
  await withGist(async t => {
    // Preserve the original source JSON and only remove the revision field.
    const raw = t.raw().replace('"content_revision": 1, ', '')
    assert.notEqual(raw, t.raw())
    t.replaceState(raw)
    const preview = t.preview(t.get())
    const result = await t.post(body(t.get(), "attach_graphic", { expectedMediaSha256: preview.media_descriptor_sha256 }))
    assert.equal(result.status, 200, JSON.stringify(result.body))
    assert.equal(t.get().content_revision, 1)
    assert.equal(validGistTemperatureMedia(t.get()), true)
    assert.ok(t.raw().includes(t.rawBundle))
  })
})

test("editing reviewed media invalidates review and stale approval cannot dispatch", async () => {
  await withGist(async t => {
    await attach(t); const reviewed = await joint(t)
    assert.equal((await t.post(body(reviewed, "edit", { editedText: "Invented changed text needs a new joint review." }))).status, 200)
    assert.equal(reviewIsCurrent(t.get(), policy), false)
    assert.equal((await t.post(body(reviewed, "approve"))).status, 409)
    assert.equal((await t.post(body(t.get(), "approve"))).status, 409)
    assert.equal(t.dispatches.length, 0)
    assert.ok(t.get().revision_history.some(row => row.content_revision === reviewed.content_revision
      && row.text === reviewed.text && row.review_binding?.kind === "human_media"))
  })
})

test("caller-supplied media and encoded bytes cannot replace the server-derived descriptor", async () => {
  await withGist(async t => {
    const original = t.get(), preview = t.preview(original)
    const result = await t.post(body(original, "attach_graphic", { expectedMediaSha256: preview.media_descriptor_sha256,
      media_attachment: { kind: "arbitrary", url: "https://example.invalid/pixel", png_sha256: "0".repeat(64) },
      png_base64: Buffer.from("invented caller bytes").toString("base64") }))
    assert.equal(result.status, 200, JSON.stringify(result.body))
    assert.deepEqual(t.get().media_attachment, preview.media_descriptor)
    assert.ok(!t.raw().includes("example.invalid")); assert.equal(t.dispatches.length, 0)
  })
})

for (const [url, host, destination] of [
  ["http://localhost:3388/api/drafts", "127.0.0.1:3388", "http://127.0.0.1:3388"],
  ["http://127.0.0.1:3388/api/drafts", "localhost:3388", "http://localhost:3388"],
  ["http://localhost:3388/api/drafts", "localhost:3388", "http://localhost:3388"],
  ["http://localhost:3388/api/drafts", "127.0.0.1:3389", null],
  ["http://localhost:3388/api/drafts", "example.invalid:3388", null],
  ["http://example.invalid:3388/api/drafts", "127.0.0.1:3388", null],
  ["https://localhost:3388/api/drafts", "127.0.0.1:3388", null],
  ["http://localhost:3388/api/drafts", "127.0.0.1:3388@example.invalid", null],
]) test(`preview origin confines Next normalization ${url} / ${host}`, async () => {
  const previous = process.env.VERCEL; delete process.env.VERCEL
  const calls = []
  try {
    const request = new Request(url, { method: "POST", headers: { Host: host, authorization: "Basic invented" } })
    await assert.rejects(prepareGistTemperatureMedia(request, { id: "invented-origin", text: "Invented text." }, "a".repeat(64), async (url, options) => {
      calls.push(String(url)); assert.equal(options.headers.authorization, "Basic invented")
      assert.equal(options.headers.Origin, destination)
      return new Response("invented refused response", { status: 409 })
    }))
    assert.deepEqual(calls, destination ? [`${destination}/api/graphic_preview`] : [])
  } finally { if (previous === undefined) delete process.env.VERCEL; else process.env.VERCEL = previous }
})

for (const invalid of [null, false, { kind: "unsupported_invented_attachment" }]) test(`present broken attachment ${JSON.stringify(invalid)} can be removed through the actual lossless route`, async () => {
  await withGist(async t => {
    await attach(t)
    const expected = JSON.stringify(t.get().media_attachment), raw = t.raw().replace(expected, JSON.stringify(invalid))
    assert.notEqual(raw, t.raw(), "replace the actual stored descriptor only")
    t.replaceState(raw)
    const before = t.get(), previewCount = t.previews.length
    assert.equal((await t.post(body(before, "approve"))).status, 409)
    assert.equal((await t.post(body(before, "remove_graphic"))).status, 200)
    assert.equal(Object.hasOwn(t.get(), "media_attachment"), false)
    assert.equal(t.previews.length, previewCount, "recovery must not require a usable PNG")
    assert.ok(t.get().revision_history.some(row => Object.hasOwn(row, "media_attachment") && fingerprint(row.media_attachment) === fingerprint(invalid)))
    assert.equal(t.dispatches.length, 0)
    assert.ok(t.raw().includes(t.rawBundle))
  })
})
