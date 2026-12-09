import test from "node:test"
import assert from "node:assert/strict"
import { applyDraftAction } from "../lib/draft-operations.js"

for (const [label, context] of [
  ["minimum report reference", { hko_daily_minimum_report: { lineage_id: "invented-report" } }],
  ["warm low report reference", { hko_warm_low_report: { lineage_id: "invented-report" } }],
  ["minimum bundle event", { two_bot: { bundle: { event_id: "hko-hq-daily-minimum:2026-12-07" } } }],
  ["warm low bundle event", { two_bot: { bundle: { event_id: "hko-hq-warm-low:2026-12-08" } } }],
  ["minimum source product", { two_bot: { bundle: { raw_signal_dump: { evidence: { source_product: "hko_daily_minimum" } } } } }],
  ["warm low source product", { two_bot: { bundle: { raw_signal_dump: { evidence: { source_product: "hko_daily_comparison" } } } } }],
]) {
  for (const action of ["approve", "auto_approve", "attach_graphic"]) {
    test(`an imported ${label} fixture cannot ${action} through the Gist draft operation`, async () => {
      const draft = {
        id: "invented-draft",
        event_id: "invented-event",
        status: "pending",
        type: "local_temperature",
        text: "Invented test copy.",
        review_context: structuredClone(context),
      }
      const before = structuredClone(draft)
      await assert.rejects(applyDraftAction(draft, { publish_ledger:{} }, {
        action, body:{},
        prepareMedia: () => assert.fail("the review-only report cannot prepare an attachment"),
        newPublishIntentId: () => assert.fail("the review-only report cannot allocate a publish intent"),
      }), error => error.code === "hko_daily_review_only")
      assert.deepEqual(draft, before)
    })
  }
}
