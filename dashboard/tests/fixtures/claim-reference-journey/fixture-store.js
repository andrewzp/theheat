// Invented in-memory transport only. Actual draft route/state-store/revision
// handlers run unchanged; every attempted external transport is trapped here.
import fixture from "../../../../tests/fixtures/operator_claim_references.json" with { type: "json" }
import { readFileSync } from "node:fs"
import { initializeRevision } from "../../../lib/draft-revisions.js"
const key = Symbol.for("theheat.invented.claim.reference.journey")
export function fixtureStore() {
  if (!globalThis[key]) {
    const draft = id => initializeRevision({ id, event_id: id, type: fixture.bundle.signal_kind, status: "pending", text: fixture.text,
      created_at: "2032-01-02T00:00:00Z", review_context: { source: "Invented fixture", two_bot: { bundle: { ...structuredClone(fixture.bundle), event_id: id } } } })
    const seed = process.env.THEHEAT_CLAIM_OBSERVED_SEED
    const drafts = seed ? Object.entries(JSON.parse(readFileSync(seed, "utf8"))).map(([source, bundle]) =>
      initializeRevision({ id: `invented-${source}`, event_id: bundle.event_id, type: bundle.signal_kind,
        status: "pending", text: `Invented ${source} observation.`, created_at: bundle.when,
        review_context: { source: "Invented source fixture", two_bot: { bundle } } }))
      : [draft("invented-reference"), draft("invented-other")]
    globalThis[key] = { state: { drafts, publish_ledger: {}, run_history: [] }, writes: 0, refused: [] }
  }
  return globalThis[key]
}
export async function inventedFetch(url, options = {}) {
  const store = fixtureStore()
  if (String(url) !== "https://api.github.com/gists/invented-claim-journey") {
    store.refused.push(String(url)); throw new Error("External transport refused in invented journey")
  }
  if (options.method === "PATCH") {
    store.state = JSON.parse(JSON.parse(options.body).files["state.json"].content); store.writes++
    return Response.json({})
  }
  return Response.json({ files: { "state.json": { content: JSON.stringify(store.state) } } })
}
let handlerTail = Promise.resolve()
export async function actualHandler(handler, request) {
  // Sibling panels can now read concurrently. Keep the explicit in-memory
  // transport installed only for its own handler, and restore it in all cases.
  const priorHandler = handlerTail
  let release
  handlerTail = new Promise(resolve => { release = resolve })
  await priorHandler
  const previous = globalThis.fetch
  globalThis.fetch = inventedFetch
  try { return await handler(request) } finally { globalThis.fetch = previous; release() }
}
