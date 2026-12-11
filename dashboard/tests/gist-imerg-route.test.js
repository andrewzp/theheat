import assert from "node:assert/strict"
import test from "node:test"
import React from "react"
import { renderToStaticMarkup } from "react-dom/server"

import { GraphicPreview, GraphicPreviewFigure, MediaControls, graphicState } from "../app/components/GraphicPreview.js"
import { gistHazardFamilyFor, gistMediaCurrentness } from "../lib/gist-media.js"
import { reviewIsCurrent } from "../lib/draft-revisions.js"
import { mediaPNGRequest, validateGraphicResponse } from "../lib/graphic-preview.js"
import manifest from "../lib/graphic-runtime-manifest.json" with { type: "json" }
import { attach, body, joint, revision, withGist } from "./helpers/gist-hazard-harness.js"
import { policy } from "./helpers/review-policy.js"

test("the operator sees this cell's estimate, time and exact PNG and cannot approve an expired source", async () => {
  await withGist("imerg", async t => {
    const draft = { ...t.get(), revision_identity: revision(t.get()) }
    const html = props => renderToStaticMarkup(React.createElement(GraphicPreview, props))
    assert.match(html({ draft }), /Map the location and daily precipitation estimate/)
    const namedPoint = structuredClone(draft)
    const wrongBundle = namedPoint.review_context.two_bot.bundle
    wrongBundle.raw_signal_dump.report_schema = "nasa-imerg-late-daily-point-v1"
    assert.equal(gistHazardFamilyFor(wrongBundle), null)
    assert.doesNotMatch(html({ draft: namedPoint }), /Preview graphic/)
    const { preview } = await attach(t)
    const request = mediaPNGRequest(draft, manifest)
    assert.equal(await validateGraphicResponse(preview, request, manifest), preview)
    const markup = renderToStaticMarkup(
      React.createElement(GraphicPreviewFigure, { value: preview, url: "blob:invented" }))
    assert.match(markup, /24 hours on 2026-11-15 UTC · one 0.1° grid cell/)
    assert.match(markup, /alt="[^"]*estimated 190.5 mm liquid-water-equivalent precipitation/)
    for (const [field, replacement] of [["estimate_mm", 191], ["center", [-11.05, -50.05]],
      ["region", "A different country"], ["source_date", "2026-11-16"]]) {
      const changed = structuredClone(preview)
      changed.source_context[field] = replacement
      await assert.rejects(validateGraphicResponse(changed, request, manifest), /invalid preview/)
    }
    await joint(t)
    const forged = structuredClone(t.get())
    assert.equal(reviewIsCurrent(forged, policy), true)
    forged.review_binding.kind = "delegated_media"
    forged.review_binding.delegation = { scope: "one_manual_post", reviewer: "codex",
      authorization_sha256: "a".repeat(64), review_receipt_sha256: "b".repeat(64) }
    assert.equal(reviewIsCurrent(forged, policy), false)
    const end = Date.parse("2026-11-16T00:00:00Z"), limit = end + 36 * 3600000
    assert.equal(gistMediaCurrentness(t.get(), end - 1).code, "media_source_future")
    assert.equal(gistMediaCurrentness(t.get(), limit), null)
    assert.equal(gistMediaCurrentness(t.get(), limit + 1).code, "media_source_stale")
    t.at(t.clock.expired)
    const held = (await t.list()).find(row => row.id === t.primary)
    const mediaPreview = { status: "ready", value: preview }
    assert.equal(graphicState({ draft: held, preview: mediaPreview, present: true, matching: true }).key, "rainfall_source_held")
    const controls = renderToStaticMarkup(React.createElement(MediaControls, { draft: held, preview: mediaPreview, onAction() {} }))
    assert.doesNotMatch(controls, /Record joint review/)
    assert.match(controls, /Remove graphic/)
    const expired = await t.post(body(t.get(), "approve"))
    assert.equal(expired.status, 409)
    assert.equal(t.dispatches.length, 0)
  })
})
