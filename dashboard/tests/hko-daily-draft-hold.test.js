import test from "node:test"
import assert from "node:assert/strict"
import { applyDraftAction } from "../lib/draft-operations.js"

for (const reference of ["hko_daily_minimum_report", "hko_warm_low_report"]) {
  for (const action of ["approve", "auto_approve", "attach_graphic"]) {
    test(`an imported ${reference} fixture cannot ${action} through the Gist draft operation`, async () => {
      const draft = {
        id: "invented-draft",
        event_id: "invented-event",
        status: "pending",
        type: "local_temperature",
        text: "Invented test copy.",
        review_context: { [reference]: { lineage_id:"invented-report" } },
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
