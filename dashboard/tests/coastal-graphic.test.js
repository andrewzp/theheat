import test from "node:test"
import assert from "node:assert/strict"
import { coastalTextMatches } from "../lib/coastal-graphic.js"
import { attach, body, joint, withGist } from "./helpers/gist-hazard-harness.js"
import { fingerprint, initializeRevision, policy, textHash } from "./helpers/review-policy.js"
import { consume, entry, identity, withRoute } from "./helpers/route-repair-fixture.js"
import { buildSealedCommand } from "../lib/gist-route-submit.js"
import { draftMutationSnapshot, numericIdentitySha256, readStateGistSnapshot } from "../lib/state-store.js"

test("the chart agrees with one printed coastal residual, in metres or rounded feet", () => {
  for (const value of ["2.10 m above the predicted tide", "2.1 metres above predicted tide",
    "about 7 ft above the predicted tide"]) assert.ok(coastalTextMatches(value, 2.1), value)
  for (const value of ["1.0 m above the predicted tide", "7 ft above predicted tide",
    "2.1 m below predicted tide", "−2.1 m above predicted tide", "not 2.1 m above predicted tide",
    "minus 2.1 m above predicted tide", "2.1 m above predicted tide and 4 m observed",
    "1–2.1 m above predicted tide", "1 – 2.1 m above predicted tide", "1 to 2.1 m above predicted tide",
    "up to about 2.1 m above predicted tide", "≥ about 2.1 m above predicted tide",
    "2.1 m above a record", "2.1 m above predicted tide, versus −4 m at the same gauge",
    "2.1 m above predicted tide and 2.1001 m above predicted tide",
    "2.1 m above predicted tide and .5 ft observed",
    "2.1 m above predicted tide, versus 40 cm elsewhere"]) assert.equal(coastalTextMatches(value, 2.1), false, value)
})

test("half ties round to one positive reading at the printed precision", () => {
  assert.equal(coastalTextMatches("0 m above predicted tide", 0.5), false)
  assert.equal(coastalTextMatches("1 m above predicted tide", 0.5), true)
  assert.equal(coastalTextMatches("2.1 m above predicted tide", 2.15), false)
  assert.equal(coastalTextMatches("2.2 m above predicted tide", 2.15), true)
})


test("an expired attached gauge stays available for inspection but cannot be reviewed or approved", async () => {
  await withGist("coastal", async t => {
    const { preview } = await attach(t)
    const reviewed = await joint(t)
    const policySha = (await t.list()).find(draft => draft.id === t.primary).editorial_policy.policy_sha256
    t.at(t.clock.expired)
    const before = t.raw()
    const inspected = t.preview(t.get())
    assert.equal(inspected.png_base64, preview.png_base64)
    assert.equal(inspected.posting_window.code, "media_source_stale")
    const refusedReview = await t.post(body(reviewed, "review", {
      reviewConfirmed: true, mediaReviewConfirmed: true, expectedPolicySha256: policySha,
      expectedMediaSha256: preview.media_descriptor_sha256,
    }))
    const refusedApproval = await t.post(body(reviewed, "approve"))
    const refusedAttachment = await t.post(body(t.get(t.secondary), "attach_graphic", {
      expectedMediaSha256: preview.media_descriptor_sha256,
    }))
    for (const result of [refusedReview, refusedApproval, refusedAttachment]) {
      assert.equal(result.status, 409)
      assert.equal(result.body.code, "coastal_source_review_required")
    }
    assert.equal(t.raw(), before)
    assert.deepEqual(t.dispatches, [])
  })
})

test("the serialized attach refuses a gauge that expires while opening the saved state", async () => {
  let fixture
  await withGist("coastal", async t => {
    fixture = { raw: t.raw(), preview: t.preview(t.get()), primary: t.primary }
  })
  await withRoute(JSON.parse(fixture.raw), async gist => {
    gist.store.routestategist["state.json"] = fixture.raw
    const { state, route, document } = await readStateGistSnapshot()
    const draft = state.drafts.find(row => row.id === fixture.primary)
    const before = Date.parse("2026-11-13T13:23:59Z")
    const { raw } = buildSealedCommand({ action: "draft_update", operation: "attach_graphic",
      producerKind: "dashboard_editor", actorSubject: "dashboard-operator", route,
      now: new Date(before), targets: [{ draft_id: draft.id, ...identity(draft) }],
      payload: { operation: "attach_graphic", checked_automatic_epoch: null, checked_policy_sha256: null,
        media_descriptor_json: JSON.stringify(fixture.preview.media_descriptor), publish_intent_id: null,
        params_json: JSON.stringify({ expectedMediaSha256: fixture.preview.media_descriptor_sha256 }),
        updates: [{ draft_id: draft.id, expected_snapshot: draftMutationSnapshot(draft, state),
          expected_numeric_sha256: numericIdentitySha256(document, draft.id) }] } })
    let clock = before
    const memory = globalThis.fetch
    globalThis.fetch = async (url, options) => {
      const result = await memory(url, options)
      if (String(url) === "https://api.github.com/gists/routestategist" && (options?.method ?? "GET") === "GET")
        clock = before + 2000
      return result
    }
    try {
      const report = await consume([entry(raw)], {}, { now: () => new Date(clock) })
      assert.deepEqual(report.applied, [])
      assert.equal(report.refused[0].code, "coastal_source_review_required")
      assert.equal(gist.store.routestategist["state.json"], fixture.raw)
      assert.deepEqual(gist.dispatches, [])
    } finally {
      globalThis.fetch = memory
    }
  })
})


test("the coastal text schedule must fit inside the current source window", async () => {
  const settings = ["THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "THEHEAT_AUTOMATIC_PUBLICATION_EPOCH"]
  const previous = settings.map(key => process.env[key])
  process.env[settings[0]] = "1"
  process.env[settings[1]] = "coastal-window-fixture"
  try {
    await withGist("coastal", async t => {
      t.at("2026-11-13T13:18:00Z")
      const state = t.state()
      state.run_history[0].runtime_inventory.flags = {
        automatic_publication_enabled: true, automatic_publication_epoch: "coastal-window-fixture",
      }
      const draft = state.drafts.find(row => row.id === t.primary)
      const checks = draft.review_context.two_bot
      Object.assign(checks, {
        fact_check: { passed: true }, critic: { passed: true },
        reviewed_bundle_sha256: fingerprint(checks.bundle),
        reviewed_text_sha256: textHash(draft.text), reviewed_policy_sha256: fingerprint(policy),
      })
      initializeRevision(draft)
      t.replaceState(state)
      const before = t.raw()
      const refused = await t.post(body(t.get(), "auto_approve", { delayMinutes: 10 }))
      assert.equal(refused.status, 409, JSON.stringify(refused.body))
      assert.equal(refused.body.code, "coastal_source_review_required")
      assert.equal(t.raw(), before)
      const accepted = await t.post(body(t.get(), "auto_approve", { delayMinutes: 5 }))
      assert.equal(accepted.status, 200, JSON.stringify(accepted.body))
      assert.equal(t.get().auto_approve_at, "2026-11-13T13:23:00.000Z")
    })
  } finally {
    settings.forEach((key, index) => {
      if (previous[index] === undefined) delete process.env[key]
      else process.env[key] = previous[index]
    })
  }
})
