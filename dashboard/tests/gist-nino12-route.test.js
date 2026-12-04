/** Actual Gist drafts route and deterministic native PNG, with a fake X transport. */
import assert from "node:assert/strict"
import test from "node:test"
import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { GraphicPreviewFigure } from "../app/components/GraphicPreview.js"
import { validateGraphicResponse } from "../lib/graphic-preview.js"
import { fingerprint } from "../lib/draft-revisions.js"
import { assertSavedSourceTiming } from "../lib/draft-decision-confirm.js"
import { GIST_DELEGATABLE_NATIVE_KINDS, validGistMedia } from "../lib/gist-media.js"
import { NINO12 } from "../lib/nino12-graphic.js"
import manifest from "../lib/graphic-runtime-manifest.json" with { type: "json" }
import { attach, body, pythonJSON, revision, withGist } from "./helpers/gist-hazard-harness.js"

const pins = { expected_policy_source_sha256: manifest.identity.policy_source_sha256,
  expected_preview_runtime_sha256: manifest.runtime_sha256 }
const deliveryCode = `
from contextlib import redirect_stdout
from hashlib import sha256
import json, os, socket, sys
from unittest.mock import patch
from freezegun import freeze_time
os.environ["THEHEAT_OBSERVED_WEATHER_ONLY"] = "1"
os.environ["THEHEAT_SENDER_TEXT_SOURCE"] = "state"
socket.socket.connect = lambda *_: (_ for _ in ()).throw(AssertionError("external connection trapped"))
from src.data import nino12_monthly_capture as capture
from src.dashboard_preview.preview import build_preview
from src.dashboard_preview.reader import Budget
from src.editorial.revisions import decision_revision, draft_identity
from tests.gist_hazard_helpers import deliver_with_fake_x
from tests.nino12_fixtures import archive
from tests.test_nino12_observed_report import MONTH
value = json.load(sys.stdin)
state = json.loads(value["raw"])
draft = state["drafts"][0]
raw = archive(MONTH)
responses = [raw, raw.replace(b" 2.30 ", b" 1.00 ") if value["changed"] else raw]
with patch.object(capture, "capture_monthly_table", side_effect=[capture.Capture(row, value["at"]) for row in responses]) as reads, redirect_stdout(sys.stderr):
    calls = deliver_with_fake_x(state, {**draft, "text": ""}, at=value["at"])
assert reads.call_count == 2
receipt = state["publish_ledger"][draft["event_id"]]
if value["changed"]:
    assert calls == [] and receipt["phase"] == "not_sent" and draft["status"] == "pending"
    print(json.dumps({"phase": receipt["phase"]}))
else:
    assert [call[0] for call in calls] == ["upload", "alt", "create"]
    request = {"draft_id": draft["id"], "format": "png", "delivered": True, **value["pins"],
               "expected_revision": {**draft_identity(draft), "decision_revision": decision_revision(draft)}}
    with freeze_time(value["expired"]):
        inspected = json.loads(build_preview(request, policy_sha=request["expected_policy_source_sha256"],
            runtime_sha=request["expected_preview_runtime_sha256"], read_state=lambda: state, budget=Budget()))
    print(json.dumps({"png": sha256(calls[0][1]).hexdigest(), "alt": calls[1][2], "text": calls[2][1],
                      "receipt": receipt["tweet_id"], "inspected": inspected, "request": request}))
`

test("the NOAA image reaches the recipient only with the exact reviewed copy and current source", async () => {
  const policy = pythonJSON(`
import json, os
os.environ["THEHEAT_OBSERVED_WEATHER_ONLY"] = "1"
from src.editorial.policy import current_editorial_policy
print(json.dumps(current_editorial_policy()))
`, {})
  await withGist("nino12", async t => {
    const { original, attached, preview } = await attach(t)
    assert.equal(preview.media_kind, NINO12)
    assert.ok(!GIST_DELEGATABLE_NATIVE_KINDS.includes(NINO12))
    assert.throws(() => assertSavedSourceTiming(attached, "auto_approve"), { code: "manual_only" })
    const request = { draft_id: original.id, expected_revision: revision(original), format: "png", ...pins }
    assert.equal(await validateGraphicResponse(preview, request, manifest), preview)
    const altered = structuredClone(preview)
    altered.source_context.table_sha256 = "a".repeat(64)
    await assert.rejects(() => validateGraphicResponse(altered, request, manifest))
    const markup = renderToStaticMarkup(createElement(GraphicPreviewFigure, { value: preview, url: "blob:invented" }))
    assert.match(markup, /Monthly ocean-temperature comparison/)
    assert.match(markup, /Image description sent to X/)

    // The text and source hashes still match; neither a failed verdict nor a stale
    // policy receipt may be promoted to a manual joint review.
    const trusted = t.raw()
    for (const rowChange of [
      row => { row.review_context.two_bot.critic.passed = false },
      row => { row.review_context.two_bot.reviewed_policy_sha256 = "a".repeat(64) },
    ]) {
      const state = t.state()
      for (const row of state.drafts[0].revision_history.filter(row => row.review_binding?.kind === "model")) rowChange(row)
      t.replaceState(state)
      const rejected = await t.post(body(t.get(), "review", { reviewConfirmed: true, mediaReviewConfirmed: true,
        expectedMediaSha256: preview.media_descriptor_sha256, expectedPolicySha256: fingerprint(policy) }))
      assert.equal(rejected.status, 409, JSON.stringify(rejected.body))
      assert.equal(rejected.body.code, "nino12_image_check_required")
      assert.equal(t.dispatches.length, 0)
      t.replaceState(trusted)
    }
    assert.equal(attached.content_revision, original.content_revision + 1)
    assert.equal(validGistMedia({ ...attached, text: "The revised wording is no longer qualified." }), false)
    assert.equal((await t.post(body(attached, "approve"))).status, 409)
    const token = { reviewConfirmed: true, mediaReviewConfirmed: true, expectedMediaSha256: preview.media_descriptor_sha256,
      expectedPolicySha256: fingerprint(policy) }
    const review = await t.post(body(t.get(), "review", token))
    assert.equal(review.status, 200, JSON.stringify(review.body))
    const reviewed = t.get()
    assert.equal(reviewed.review_binding.kind, "human_media")
    assert.equal(reviewed.review_binding.media_sha256, fingerprint(preview.media_descriptor))
    assert.equal(t.dispatches.length, 0)

    t.at(t.clock.expired)
    const expired = await t.post(body(t.get(), "approve"))
    assert.equal(expired.body.code, "media_source_stale", JSON.stringify(expired.body))
    assert.equal(t.dispatches.length, 0)
    t.at(t.clock.current)

    const approved = await t.post(body(t.get(), "approve"))
    assert.equal(approved.status, 200, JSON.stringify(approved.body))
    assert.equal(t.dispatches.length, 1)
    const saved = t.get()
    assert.deepEqual(t.dispatches[0].inputs, { mode: "manual_tweet", text_source: "state",
      draft_id: saved.id, publish_intent_id: saved.publish_intent_id })
    const delivery = { raw: t.raw(), at: new Date(t.clock.current).toISOString(),
      expired: new Date(t.clock.expired).toISOString(), pins }
    const sent = pythonJSON(deliveryCode, { ...delivery, changed: false })
    assert.equal(sent.png, preview.png_sha256)
    assert.equal(sent.alt, preview.delivery_text)
    assert.equal(sent.text, original.text)
    assert.equal(sent.receipt, "invented-x-receipt-invented-nino12")
    assert.equal(await validateGraphicResponse(sent.inspected, sent.request, manifest), sent.inspected)
    assert.equal(sent.inspected.png_base64, preview.png_base64)
    assert.deepEqual(pythonJSON(deliveryCode, { ...delivery, changed: true }), { phase: "not_sent" })
  }, { editorialPolicy: policy })
})
