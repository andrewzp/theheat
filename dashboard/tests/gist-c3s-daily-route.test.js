/** Actual Gist review route with the native Python preview and invented responses. */
import assert from "node:assert/strict"
import test from "node:test"
import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { GraphicPreviewFigure, MediaControls } from "../app/components/GraphicPreview.js"
import { validateGraphicResponse } from "../lib/graphic-preview.js"
import { fingerprint } from "../lib/draft-revisions.js"
import { confirmDraftDecision } from "../lib/draft-decision-confirm.js"
import { draftReviewControls } from "../lib/draft-review-ui.js"
import { c3sDailyReview } from "../lib/c3s-daily-source-timing.js"
import { dispatchSender } from "../lib/gist-sender-outbox.js"
import manifest from "../lib/graphic-runtime-manifest.json" with { type: "json" }
import deliveredProfiles from "../lib/delivered-renderer-profiles.json" with { type: "json" }
import { attach, body, joint, pythonJSON, revision, withGist } from "./helpers/gist-hazard-harness.js"

const observedPolicyCode = `
import json, os
os.environ["THEHEAT_OBSERVED_WEATHER_ONLY"] = "1"
from src.editorial.policy import current_editorial_policy
print(json.dumps(current_editorial_policy()))
`
const deliveryCode = `
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json, os, socket, sys
from unittest.mock import patch
from freezegun import freeze_time
os.environ["THEHEAT_OBSERVED_WEATHER_ONLY"] = "1"
socket.socket.connect = lambda *_: (_ for _ in ()).throw(AssertionError("external connection trapped"))
from src.data import c3s_daily_record as daily
from src.dashboard_preview.preview import build_preview
from src.dashboard_preview.reader import Budget
from src.editorial.revisions import decision_revision, draft_identity
from tests.gist_hazard_helpers import deliver_with_fake_x
value = json.load(sys.stdin)
state = json.loads(value["raw"])
draft = next(d for d in state["drafts"] if d["id"] == value["id"])
finding = draft["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["finding"]
log = StringIO()
with patch.object(daily, "fetch_report", return_value=finding), redirect_stdout(log):
    calls = deliver_with_fake_x(state, draft, at=value["at"], reference_only=True)
assert [call[0] for call in calls] == ["upload", "alt", "create"]
assert draft["text"].splitlines()[0] not in log.getvalue()
request = {"draft_id": draft["id"], "format": "png", "delivered": True, **value["pins"],
           "expected_revision": {**draft_identity(draft), "decision_revision": decision_revision(draft)}}
with freeze_time(value["expired"]):
    inspected = json.loads(build_preview(request, policy_sha=request["expected_policy_source_sha256"],
        runtime_sha=request["expected_preview_runtime_sha256"], read_state=lambda: state, budget=Budget()))
print(json.dumps({"png": sha256(calls[0][1]).hexdigest(), "alt": calls[1][2], "text": calls[2][1],
                  "receipt": state["publish_ledger"][draft["event_id"]]["tweet_id"], "inspected": inspected,
                  "inspection_request": request}))
`

test("Copernicus chart attaches to the exact draft and only dispatches after joint review", async () => {
  const policy = pythonJSON(observedPolicyCode, {})
  await withGist("c3s", async t => {
    const { original, attached, preview } = await attach(t)
    assert.equal(preview.schema_version, 4)
    assert.equal(preview.media_kind, "gist_c3s_daily_record_v1")
    assert.match(preview.delivery_text, /TheHeat calculated both streaks/)
    assert.ok(preview.delivery_text.endsWith("https://creativecommons.org/licenses/by/4.0/"))
    const request = { draft_id: original.id, expected_revision: revision(original), format: "png",
      expected_policy_source_sha256: manifest.identity.policy_source_sha256,
      expected_preview_runtime_sha256: manifest.runtime_sha256 }
    assert.equal(await validateGraphicResponse(preview, request, manifest), preview)
    const editedSource = structuredClone(preview)
    editedSource.source_context.finding.previous_first_day = "2026-11-21"
    await assert.rejects(() => validateGraphicResponse(editedSource, request, manifest))
    const markup = renderToStaticMarkup(createElement(GraphicPreviewFigure, { value: preview, url: "blob:invented" }))
    assert.match(markup, /Global daily heat-streak comparison/)
    assert.match(markup, /4 days, Nov 27–30, 2026/)
    assert.match(markup, /2 days, Nov 22–23, 2026/)
    assert.match(markup, /Image description sent to X/)
    assert.equal(attached.content_revision, original.content_revision + 1)
    assert.equal((await t.post(body(attached, "approve"))).status, 409)
    const current = t.get()
    const reviewedResult = await t.post(body(current, "review", { reviewConfirmed: true, mediaReviewConfirmed: true,
      expectedMediaSha256: preview.media_descriptor_sha256, expectedPolicySha256: fingerprint(policy) }))
    assert.equal(reviewedResult.status, 200, JSON.stringify(reviewedResult.body))
    const reviewed = t.get()
    assert.equal(reviewed.review_binding.kind, "human_media")
    assert.equal(reviewed.review_binding.media_sha256, fingerprint(preview.media_descriptor))
    assert.equal(t.dispatches.length, 0)
    const approved = await t.post(body(reviewed, "approve"))
    assert.equal(approved.status, 200, JSON.stringify(approved.body))
    assert.equal(t.dispatches.length, 1)
    assert.deepEqual(t.dispatches[0].inputs, { mode: "manual_tweet", text_source: "state",
      draft_id: reviewed.id, publish_intent_id: t.get().publish_intent_id })
    assert.equal(t.get().media_attachment.image.png_sha256, preview.png_sha256)
    const sent = pythonJSON(deliveryCode, { raw: t.raw(), id: t.primary, at: new Date(t.clock.current).toISOString(),
      expired: new Date(t.clock.expired).toISOString(), pins: {
        expected_policy_source_sha256: manifest.identity.policy_source_sha256,
        expected_preview_runtime_sha256: manifest.runtime_sha256,
      } })
    assert.equal(sent.png, preview.png_sha256)
    assert.equal(sent.alt, preview.delivery_text)
    assert.equal(sent.text, original.text)
    assert.equal(sent.receipt, `invented-x-receipt-${t.primary}`)
    assert.equal(await validateGraphicResponse(sent.inspected, sent.inspection_request, manifest), sent.inspected)
    assert.equal(sent.inspected.schema_version, 6)
    assert.equal(sent.inspected.png_base64, preview.png_base64)
    assert.equal(sent.inspected.delivery_text, preview.delivery_text)
    assert.equal(sent.inspected.delivered.text, original.text)
    assert.equal(sent.inspected.delivered.tweet_id, sent.receipt)
    const mixed = structuredClone(sent.inspected)
    const prior = deliveredProfiles.profiles.find(profile => profile.commit === "a383da24")
    Object.assign(mixed.media_descriptor.renderer.files, prior.files)
    mixed.media_descriptor_sha256 = fingerprint(mixed.media_descriptor)
    await assert.rejects(() => validateGraphicResponse(mixed, sent.inspection_request, manifest), /invalid preview/)
  }, { editorialPolicy: policy })
})

test("an expired daily archive keeps its chart inspectable and refuses approval without writing", async () => {
  await withGist("c3s", async t => {
    const { preview } = await attach(t)
    const reviewed = await joint(t)
    t.at(t.clock.expired)
    const before = t.raw()
    assert.equal(t.preview(reviewed).png_sha256, preview.png_sha256)
    const refused = await t.post(body(reviewed, "approve"))
    assert.equal(refused.status, 409)
    assert.equal(refused.body.code, "c3s_daily_source_review_required")
    assert.equal(t.raw(), before)
    assert.equal(t.dispatches.length, 0)
  })
})

test("the queued text transport checks the Copernicus edition again immediately before dispatch", async () => {
  await withGist("c3s", async t => {
    const draft = t.get(), entry = { publish_intent_id: "invented-intent" }
    const fetchImpl = async () => new Response(null, { status: 204 })
    const transport = { fetchImpl, repo: "invented/theheat", token: "invented" }
    const fresh = await dispatchSender(draft, entry, { ...transport, now: () => new Date(t.clock.current) })
    assert.equal(fresh.state, "dispatched")
    const expired = await dispatchSender(draft, entry, { ...transport, now: () => new Date(t.clock.expired),
      fetchImpl: async () => assert.fail("an obsolete edition reached transport") })
    assert.deepEqual(expired, { state: "superseded", code: "c3s_daily_source_review_required" })
  })
})

test("an unsupported edit stays editable and cannot receive joint review or dispatch", async () => {
  const policy = pythonJSON(observedPolicyCode, {})
  await withGist("c3s", async t => {
    const { preview, attached } = await attach(t)
    const review = { reviewConfirmed: true, mediaReviewConfirmed: true, expectedMediaSha256: preview.media_descriptor_sha256,
      expectedPolicySha256: fingerprint(policy) }
    assert.equal((await t.post(body(attached, "review", review))).status, 200)
    const reviewed = t.get()
    const incorrect = reviewed.text.replace("4 straight days", "14 straight days")
    assert.notEqual(incorrect, reviewed.text)
    const savedEdit = await t.post(body(reviewed, "edit", { editedText: incorrect }))
    assert.equal(savedEdit.status, 200)
    const edited = t.get()
    assert.equal(edited.content_revision, reviewed.content_revision + 1)
    assert.equal(edited.review_binding, undefined)
    assert.equal(edited.approval_binding, undefined)
    const raw = t.raw(), previewCount = t.previews.length
    const refused = await t.post(body(edited, "review", review))
    assert.equal(refused.status, 409)
    assert.equal(refused.body.code, "c3s_daily_copy_scope")
    assert.equal(t.raw(), raw)
    assert.equal(t.previews.length, previewCount)
    assert.equal(t.dispatches.length, 0)
    const [projected] = (await t.list()).filter(row => row.id === edited.id)
    const controls = draftReviewControls(projected)
    assert.equal(controls.canEdit, true)
    assert.equal(controls.canApprove, false)
    assert.match(controls.sourceHold, /wording/)
    assert.equal(controls.holdLabel, "copy revision needed")
    const mediaControls = draft => renderToStaticMarkup(createElement(MediaControls, {
      draft: { ...draft, editorial_policy: { policy_sha256: fingerprint(policy) },
        media_attachment_sha256: preview.media_descriptor_sha256 },
      preview: { status: "ready", value: preview }, reviewConfirmed: true, onConfirm() {}, onAction() {},
    }))
    assert.match(mediaControls(reviewed), /Record joint review/)
    const heldMedia = mediaControls(edited)
    assert.doesNotMatch(heldMedia, /Record joint review/)
    assert.match(heldMedia, /Remove graphic/)
    assert.throws(() => confirmDraftDecision(t.state(), {}, { action: "approve", draftId: edited.id }), { code: "c3s_daily_copy_scope" })

    const alternate = pythonJSON(`
import json, sys
from src.data import c3s_daily_record as daily
print(json.dumps(daily.copy_options(json.load(sys.stdin))[1] + "\\n" + daily.LINK))
`, edited.review_context.two_bot.bundle.raw_signal_dump.finding)
    assert.notEqual(alternate, reviewed.text)
    assert.equal((await t.post(body(edited, "edit", { editedText: alternate }))).status, 200)
    assert.equal((await t.post(body(t.get(), "approve"))).status, 409)
    assert.equal((await t.post(body(t.get(), "review", review))).status, 200)
    assert.equal(t.get().review_binding.kind, "human_media")
    assert.equal(t.preview(t.get()).png_sha256, preview.png_sha256)
    assert.equal((await t.post(body(t.get(), "approve"))).status, 200)
    assert.equal(t.dispatches.length, 1)
  }, { editorialPolicy: policy })
})

test("a contradictory Copernicus bundle cannot earn human review or dispatch", async () => {
  const policy = pythonJSON(observedPolicyCode, {})
  await withGist("c3s", async t => {
    const original = t.state()
    const mutations = {
      archive_hash: bundle => { bundle.raw_signal_dump.finding.response_sha256 = "missing" },
      comparison_count: bundle => { bundle.headline_metric.value += 10 },
      observation_scope: bundle => { bundle.where = "New York" },
      published_window: bundle => { bundle.when = "2026-12-01" },
      record_identity: (bundle, draft) => { bundle.event_id = draft.event_id = "c3s-daily-streak:2026-11-26" },
      changed_claim: bundle => { bundle.current_facts.find(row => row.label === "previous_longest_days").value = 42 },
      adjacent_streaks: bundle => {
        const { finding } = bundle.raw_signal_dump
        finding.previous_first_day = "2026-11-25"
        finding.previous_last_day = "2026-11-26"
        bundle.current_facts.find(row => row.label === "previous_start_date").value = finding.previous_first_day
        bundle.current_facts.find(row => row.label === "previous_end_date").value = finding.previous_last_day
      },
    }
    for (const [name, mutate] of Object.entries(mutations)) {
      const changed = structuredClone(original)
      const draft = changed.drafts.find(row => row.id === t.primary)
      const bundle = draft.review_context.two_bot.bundle
      mutate(bundle, draft)
      t.replaceState(changed)
      const before = t.raw()
      const refused = await t.post(body(draft, "review", { reviewConfirmed: true,
        expectedPolicySha256: fingerprint(policy) }))
      assert.equal(refused.status, 409, name)
      assert.equal(refused.body.code, "c3s_daily_source_review_required", name)
      assert.equal(t.raw(), before, name)
      assert.equal(t.dispatches.length, 0, name)
      assert.throws(() => confirmDraftDecision(t.state(), {}, { action: "approve", draftId: draft.id }),
        { code: "c3s_daily_source_review_required" })
    }
    t.replaceState(original)
    assert.equal((await t.post(body(t.get(), "review", { reviewConfirmed: true,
      expectedPolicySha256: fingerprint(policy) }))).status, 200)
    assert.equal(t.get().review_binding.kind, "human")
    assert.equal(t.dispatches.length, 0)
  }, { editorialPolicy: policy })
})

test("both editor wordings match Python across month, year and singular comparisons", () => {
  const cases = pythonJSON(`
import json
from src.data import c3s_daily_record as daily
rows = []
for first, last, previous_first, previous_last, issued, finalized in [
    ("2026-11-19", "2026-11-30", "2024-02-08", "2024-02-10", "2026-12-03", None),
    ("2026-11-29", "2026-12-02", "2024-02-08", "2024-02-08", "2026-12-03", None),
    ("2026-12-30", "2027-01-02", "2024-02-08", "2024-02-09", "2027-01-03", None),
    ("2026-11-19", "2026-12-03", "2024-02-08", "2024-02-10", "2026-12-08", "2026-12-05"),
]:
    finding = dict(first_day=first, last_day=last, previous_first_day=previous_first, previous_last_day=previous_last,
        issued_at=issued + "T04:19:00+00:00", retrieved_at=issued + "T08:00:00+00:00", response_sha256="a" * 64)
    if finalized is not None:
        finding["finalized_through"] = finalized
    bundle = daily.build_bundle(finding).to_dict()
    options = [text + "\\n" + daily.LINK for text in daily.copy_options(finding)]
    rows.append({"draft": {"type": daily.KIND, "event_id": bundle["event_id"],
        "review_context": {"two_bot": {"bundle": bundle}}}, "now": finding["retrieved_at"], "options": options})
print(json.dumps(rows))
`, {})
  for (const { draft, now, options } of cases) {
    for (const text of options) {
      const review = c3sDailyReview({ ...draft, text: text.replaceAll("’", "'") }, Date.parse(now))
      assert.equal(review.blocked, false)
      assert.equal(review.manualOnly, true)
      assert.deepEqual(review.options, options)
    }
    for (const text of [options[0].replace("2°C", "2.1°C"), options[0].split("\n")[0]]) {
      assert.equal(c3sDailyReview({ ...draft, text }, Date.parse(now)).code, "c3s_daily_copy_scope")
    }
    const saved = draft.review_context.two_bot.bundle.raw_signal_dump.finding
    if (saved.finalized_through) {
      for (const forgedEnd of [undefined, "2026-12-03", "2026-12-06", "2026-12-08"]) {
        const changed = structuredClone(draft)
        const finding = changed.review_context.two_bot.bundle.raw_signal_dump.finding
        if (forgedEnd === undefined) delete finding.finalized_through
        else finding.finalized_through = forgedEnd
        assert.equal(c3sDailyReview({ ...changed, text: options[0] }, Date.parse(now)).blocked, true)
      }
    }
  }
})
