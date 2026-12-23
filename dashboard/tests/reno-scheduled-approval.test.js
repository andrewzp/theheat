import assert from "node:assert/strict"
import test from "node:test"
import { applyDraftAction } from "../lib/draft-operations.js"

test("Reno evidence cannot leave the scheduled source route through dashboard actions", async () => {
  const direct = { type: "arpae_observed_reno_flood" }
  const event = { event_id: "arpae_reno_flood_13252_20260808T1200Z" }
  const product = { review_context: { two_bot: { bundle: {
    raw_signal_dump: { source_product: "arpae.reno_gandazzolo_instantaneous_height" },
  } } } }
  for (const action of ["approve", "auto_approve", "attach_graphic"]) {
    for (const variant of [direct, event, product]) {
      const draft = { id: "invented", status: "pending", text: "Invented draft.", ...variant }
      const original = structuredClone(draft)
      await assert.rejects(applyDraftAction(draft, { drafts: [draft] }, {
        action, body: {}, prepareMedia: () => assert.fail("media preparation must not run"),
        newPublishIntentId: () => assert.fail("publish intent must not be requested"),
      }), { code: "reno_scheduled_source_required" })
      assert.deepEqual(draft, original)
    }
  }
})

test("Preliminary tornado drafts require the scheduled source and chart checks", async () => {
  const variants = [
    { type: "spc_observed_tornado_damage" },
    { event_id: "spc_observed_tornado_2026_LCH_0038" },
    { review_context: { two_bot: { bundle: { raw_signal_dump: {
      report_schema: "spc-observed-tornado-damage-v1",
    } } } } },
  ]
  for (const action of ["approve", "auto_approve", "attach_graphic"]) {
    for (const variant of variants) {
      const draft = { id: "invented", status: "pending", text: "Invented draft.", ...variant }
      const original = structuredClone(draft)
      await assert.rejects(applyDraftAction(draft, { drafts: [draft] }, {
        action, body: {}, prepareMedia: () => assert.fail("media preparation must not run"),
        newPublishIntentId: () => assert.fail("publish intent must not be requested"),
      }), { code: "spc_scheduled_source_required" })
      assert.deepEqual(draft, original)
    }
  }
})
