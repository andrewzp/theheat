import { withIMERGTiming } from "./fixtures/imerg-timing.js"
// ROUTE repair B.3 (ROUTE-CONTRACT-v2 §5): the durable sender outbox. The approval writes its
// entry in the SAME PATCH; dispatch outcomes are persisted; definitely-unattempted/failed work is
// recovered; uncertain dispatch is exposed and never blindly resent; the sender's existing
// pre-egress ledger claim and the legacy pre-dispatch checks gate every (re)dispatch.
// OFFLINE transports only (recorded dispatches, invented runs). No real sender is run or dispatched.
// Red: receipts/red-b3-lost-sender-followup-v2.txt.
import test from "node:test"
import assert from "node:assert/strict"
import { runSenderOutbox } from "../lib/gist-command-consumer.js"
import { CODE_GENERATION, RESULTS_FILE, ROUTE_FILE } from "../lib/gist-write-route.js"
import { ledgerEvidence, OUTBOX_MAX_ACTIVE, OUTBOX_MAX_ATTEMPTS, RUN_TITLE_PREFIX } from "../lib/gist-sender-outbox.js"
import { NINO12_PRODUCT, NINO12_SIGNAL } from "../lib/nino12-graphic.js"
import { admit, byId, commandStatus, consume, entry, identity, post, resultsDoc, seed, stateOf, withConsumerEnv, withRoute } from "./helpers/route-repair-fixture.js"
import { fingerprint, initializeRevision, textHash } from "./helpers/review-policy.js"

const repo = "invented/theheat"
const outbox = (now, env = {}) => withConsumerEnv(env, () => runSenderOutbox({ token: "invented", repo, ...(now ? { now: () => now } : {}) }))
const bot = gist => gist.dispatches.filter(row => row.workflow === "bot.yml")
const entryOf = (gist, intent) => resultsDoc(gist).outbox[intent]

async function approved(gist, draftId = "draft_route_1") {
  const draft = stateOf(gist).drafts.find(row => row.id === draftId)
  const response = await post("app/api/drafts/route.js", { action: "approve", draftId, expectedRevision: identity(draft) })
  assert.equal(response.status, 202)
  const report = await consume([entry(response.body.command)])
  assert.equal(report.applied.length, 1, JSON.stringify(report.refused))
  return { commandId: response.body.command_id, intent: byId(gist, draftId).publish_intent_id }
}

test("a retired sender outbox generation cannot dispatch or change a queued approval", async () => {
  await withRoute(seed(1), async gist => {
    const { intent } = await approved(gist)
    const files = gist.store.routestategist
    const originalRoute = files[ROUTE_FILE]
    files[ROUTE_FILE] = JSON.stringify({ ...JSON.parse(originalRoute), generation: CODE_GENERATION + 1 })
    const before = {
      state: files["state.json"], results: files[RESULTS_FILE],
      patches: gist.patches.length, gets: gist.gets.length,
    }
    const workflowRequests = []
    const transport = globalThis.fetch
    const fetchImpl = (url, options) => {
      workflowRequests.push([url, options?.method ?? "GET"])
      return transport(url, options)
    }

    let refusal
    try {
      await withConsumerEnv({}, () => runSenderOutbox({ token: "invented", repo, fetchImpl }))
    } catch (error) {
      refusal = error
    }
    assert.deepEqual(workflowRequests, [])
    assert.equal(gist.gets.length, before.gets + 1)
    assert.equal(gist.patches.length, before.patches)
    assert.equal(files["state.json"], before.state)
    assert.equal(files[RESULTS_FILE], before.results)
    assert.equal(entryOf(gist, intent).state, "queued")
    assert.deepEqual(bot(gist), [])
    assert.equal(refusal?.code, "stale_writer_generation")

    files[ROUTE_FILE] = originalRoute
    const resumed = await outbox()
    assert.equal(resumed.dispatches.length, 1)
    assert.equal(bot(gist).length, 1)
  })
})

function noaaSeed(now, eventMonth = null) {
  const end = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 0))
  const day = end.toISOString().slice(0, 10), month = day.slice(0, 7)
  const event = `noaa-cpc-nino12-monthly-oisst:${eventMonth ?? month}`
  return seed(1, state => {
    const [draft] = state.drafts
    const name = new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric", timeZone: "UTC" }).format(end)
    draft.type = NINO12_SIGNAL
    draft.event_id = event
    draft.text = `The sea off Peru and Ecuador ran 2.30°C (4.1°F) above normal in ${name}, the largest monthly departure in NOAA’s series since 1982.`
    draft.approval_policy = { can_auto_approve: false }
    const review = draft.review_context.two_bot
    review.bundle = { event_id: event, signal_kind: NINO12_SIGNAL, when: day, headline_metric: { value: 2.30 },
      raw_signal_dump: { evidence: { source_product: NINO12_PRODUCT, captured_at: now.toISOString(),
        climatology_period: "1991–2020", report_sha256: null } } }
    review.reviewed_text_sha256 = textHash(draft.text)
    review.reviewed_bundle_sha256 = fingerprint(review.bundle)
    initializeRevision(draft)
  })
}

test("a reviewed NOAA draft uses sealed approval and references, and an uncertain dispatch stays fenced after expiry", async () => {
  const now = new Date(), cutoff = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 1))
  await withRoute(noaaSeed(now), async gist => {
    const draft = byId(gist, "draft_route_1")
    const response = await post("app/api/drafts/route.js", { action: "approve", draftId: draft.id, expectedRevision: identity(draft) })
    assert.equal(response.status, 202)
    assert.equal(admit(response.body.command).result.admitted, true)
    const applied = await consume([entry(response.body.command)])
    assert.equal(applied.applied.length, 1, JSON.stringify(applied))
    const approvedDraft = byId(gist, draft.id), intent = approvedDraft.publish_intent_id
    assert.equal(approvedDraft.text, draft.text)
    assert.deepEqual(gist.patches.at(-1).files, [RESULTS_FILE, "state.json"])
    await outbox()
    assert.equal(entryOf(gist, intent).state, "uncertain")
    assert.deepEqual(bot(gist).map(row => row.body.inputs), [
      { mode: "manual_tweet", draft_id: draft.id, publish_intent_id: intent, text_source: "state" },
    ])
    await outbox(cutoff)
    assert.equal(entryOf(gist, intent).state, "uncertain")
    assert.equal(bot(gist).length, 1)
    assert.ok(!JSON.stringify(resultsDoc(gist)).includes(draft.text))
  }, { gist: { dispatchHandler: row => new Response(null, { status: row.workflow === "bot.yml" ? 502 : 204 }) } })
})

test("an expired NOAA text draft is refused before forming a serialized approval command", async () => {
  const now = new Date(), lastMonth = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 15))
  await withRoute(noaaSeed(lastMonth), async gist => {
    const draft = byId(gist, "draft_route_1")
    const response = await post("app/api/drafts/route.js", { action: "approve", draftId: draft.id, expectedRevision: identity(draft) })
    assert.equal(response.status, 409)
    assert.equal(response.body.code, "media_source_stale")
    assert.deepEqual(gist.dispatches, [])
    assert.equal(byId(gist, draft.id).status, "pending")
  })
})

test("a NOAA text draft whose event ID names another month cannot reach dispatch", async () => {
  const now = new Date()
  const olderMonth = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 0)).toISOString().slice(0, 7)
  await withRoute(noaaSeed(now, olderMonth), async gist => {
    const draft = byId(gist, "draft_route_1")
    const response = await post("app/api/drafts/route.js", { action: "approve", draftId: draft.id, expectedRevision: identity(draft) })
    assert.equal(response.status, 409)
    assert.equal(response.body.code, "media_source_unqualified")
    assert.deepEqual(gist.dispatches, [])
    assert.equal(byId(gist, draft.id).status, "pending")
  })
})

for (const timing of ["before planning", "after attempt was journaled"]) {
  test(`queued NOAA release stops if the month rolls over ${timing}`, async () => {
    const now = new Date(), cutoff = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 1))
    await withRoute(noaaSeed(now), async gist => {
      const { commandId, intent } = await approved(gist)
      let clockReads = 0
      const drain = () => withConsumerEnv({}, () => runSenderOutbox({ token: "invented", repo,
        now: () => timing === "after attempt was journaled" && clockReads++ < 2 ? now : cutoff }))
      await drain()
      assert.equal(bot(gist).length, 0)
      assert.deepEqual([entryOf(gist, intent).state, entryOf(gist, intent).code], ["superseded", "media_source_stale"])
      assert.deepEqual(stateOf(gist).publish_ledger, {})
      const status = (await commandStatus(commandId)).body
      assert.equal(status.follow_up.code, "media_source_stale")
      await drain()
      assert.equal(bot(gist).length, 0)
    })
  })
}

function setOutbox(gist, intent, patch) {
  const document = resultsDoc(gist)
  document.outbox[intent] = { ...document.outbox[intent], ...patch }
  gist.store.routestategist[RESULTS_FILE] = JSON.stringify(document)
}

test("a queued IMERG approval cannot use the clock from before the serialized state read", async () => {
  const base = Date.now()
  const day = 24 * 3600000
  const endAt = Math.floor(base / day) * day
  const initial = seed(1, state => {
    state.drafts[0] = initializeRevision(withIMERGTiming(state.drafts[0], endAt))
  })
  await withRoute(initial, async gist => {
    const [draft] = stateOf(gist).drafts
    const response = await post("app/api/drafts/route.js", { action: "approve", draftId: draft.id, expectedRevision: identity(draft) })
    assert.equal(response.status, 202)
    const reads = gist.gets.length
    const clock = () => new Date(gist.gets.length === reads ? base + 500 : endAt + 36 * 3600000 + 1)
    const result = await consume([entry(response.body.command)], {}, { now: clock })
    assert.deepEqual(result.applied, [])
    assert.equal(result.refused[0]?.code, "rainfall_source_review_required")
    assert.deepEqual(gist.patches.map(change => change.files), [[RESULTS_FILE]])
    assert.deepEqual(result.outbox_queued, [])
    assert.deepEqual(byId(gist, draft.id), draft)
    assert.equal(bot(gist).length, 0)
  })
})

test("a dispatched IMERG request remains unresolved but a queued expiry stops before dispatch", async () => {
  const day = 24 * 3600000
  const endAt = Math.floor(Date.now() / day) * day
  const initial = seed(1, state => {
    state.drafts[0] = initializeRevision(withIMERGTiming(state.drafts[0], endAt))
  })
  for (const started of [false, true]) {
    await withRoute(initial, async gist => {
      const { intent } = await approved(gist)
      if (started) setOutbox(gist, intent, { state: "uncertain", attempts: 1, code: "invented_prior_outcome" })
      const result = await outbox(new Date(endAt + 36 * 3600000 + 1))
      assert.deepEqual(result.dispatches, [])
      assert.equal(bot(gist).length, 0)
      const stored = entryOf(gist, intent)
      assert.equal(stored.state, started ? "uncertain" : "superseded")
      assert.equal(stored.code, started ? "invented_prior_outcome" : "rainfall_source_review_required")
      assert.equal(stored.attempts, started ? 1 : 0)
    })
  }
})

test("B3 the outbox entry is written in the approval's own PATCH; a 403 fails definitely and a later drain recovers it", async () => {
  let reply = 403
  await withRoute(seed(1), async (gist) => {
    const { commandId, intent } = await approved(gist)
    const approvalPatch = gist.patches.at(-1)
    assert.deepEqual(approvalPatch.files, [RESULTS_FILE, "state.json"], "state + results(outbox) in ONE PATCH")
    assert.equal(entryOf(gist, intent).state, "queued")
    const first = await outbox()
    assert.deepEqual(first.dispatches.map(row => [row.state, row.code]), [["failed", "dispatch_http_403"]])
    assert.deepEqual([entryOf(gist, intent).state, entryOf(gist, intent).attempts], ["failed", 1])
    assert.deepEqual((await commandStatus(commandId)).body.follow_up, { state: "failed", code: "dispatch_http_403", attempts: 1, publish_intent_id: intent })
    reply = 204
    const second = await outbox()
    assert.deepEqual(second.dispatches.map(row => row.state), ["dispatched"])
    assert.equal(entryOf(gist, intent).attempts, 2)
    const sent = bot(gist).at(-1).body.inputs
    // Review R2 (deliberate): references only; the approved text is resolved by the sender from state.
    assert.deepEqual(sent, { mode: "manual_tweet", draft_id: "draft_route_1", publish_intent_id: intent, text_source: "state" })
    const text = byId(gist, "draft_route_1").text
    assert.ok(!JSON.stringify(bot(gist)).includes(text) && !JSON.stringify(resultsDoc(gist)).includes(text), "no dispatch or outbox carries text")
  }, { gist: { dispatchHandler: row => new Response(null, { status: row.workflow === "bot.yml" ? reply : 204 }) } })
})

test("B3 a stop between the approval PATCH and the dispatch loses nothing: the next drain dispatches the queued entry", async () => {
  await withRoute(seed(1), async (gist) => {
    const { intent } = await approved(gist)
    assert.equal(bot(gist).length, 0, "the consumer stopped before its outbox step")
    const later = await outbox()
    assert.deepEqual(later.dispatches.map(row => row.state), ["dispatched"])
    assert.equal(entryOf(gist, intent).state, "dispatched")
    assert.equal(bot(gist).length, 1)
  })
})

test("B3 uncertain dispatch (network error, 5xx, crash after the POST) is exposed and never resent", async () => {
  for (const handler of [() => { throw new TypeError("fetch failed") }, () => new Response("{}", { status: 502 })]) {
    await withRoute(seed(1), async (gist) => {
      const { commandId, intent } = await approved(gist)
      await outbox()
      assert.equal(entryOf(gist, intent).state, "uncertain")
      await outbox()
      await outbox()
      assert.equal(bot(gist).length, 1, "never blindly resent")
      assert.equal((await commandStatus(commandId)).body.follow_up.state, "uncertain")
    }, { gist: { dispatchHandler: row => row.workflow === "bot.yml" ? handler() : new Response(null, { status: 204 }) } })
  }
  await withRoute(seed(1), async (gist) => {
    const { intent } = await approved(gist)
    // Crash after `dispatching` was persisted, before its outcome: unknown whether GitHub got it.
    setOutbox(gist, intent, { state: "dispatching", attempts: 1, attempt_at: new Date().toISOString() })
    const report = await outbox()
    assert.deepEqual(report.dispatches, [])
    assert.deepEqual([entryOf(gist, intent).state, entryOf(gist, intent).code], ["uncertain", "dispatch_outcome_unknown"])
    assert.equal(bot(gist).length, 0)
  })
})

test("B3 the sender's pre-egress ledger claim resolves the entry (claimed -> completed / sender_refused), never a resend", async () => {
  await withRoute(seed(1), async (gist) => {
    const { intent } = await approved(gist)
    setOutbox(gist, intent, { state: "uncertain", code: "dispatch_request_uncertain", attempts: 1, attempt_at: new Date().toISOString() })
    const state = stateOf(gist)
    state.publish_ledger.event_draft_route_1 = { intent_id: intent, phase: "submitted", tweet_id: null, text: state.drafts[0].text }
    gist.store.routestategist["state.json"] = JSON.stringify(state)
    await outbox()
    assert.equal(entryOf(gist, intent).state, "claimed")
    state.publish_ledger.event_draft_route_1 = { intent_id: intent, phase: "confirmed", tweet_id: "1900000000000000002", text: state.drafts[0].text }
    gist.store.routestategist["state.json"] = JSON.stringify(state)
    await outbox()
    assert.equal(entryOf(gist, intent).state, "completed")
    assert.equal(bot(gist).length, 0)
  })
  await withRoute(seed(1), async (gist) => {
    const { intent } = await approved(gist)
    const state = stateOf(gist)
    state.publish_ledger.event_draft_route_1 = { intent_id: intent, phase: "not_sent", tweet_id: null }
    gist.store.routestategist["state.json"] = JSON.stringify(state)
    await outbox()
    assert.equal(entryOf(gist, intent).state, "sender_refused")
    assert.equal(bot(gist).length, 0)
  })
})

test("an uncertain sender stays fenced until the matching saved receipt is unambiguous", async () => {
  await withRoute(seed(1), async gist => {
    const { commandId, intent } = await approved(gist)
    const now = new Date()
    const attempt = now.toISOString()
    const event = byId(gist, "draft_route_1").event_id
    setOutbox(gist, intent, { state: "uncertain", attempts: 1, attempt_at: attempt, run_id: 77 })
    gist.runs.push({ id: 77, display_title: `${RUN_TITLE_PREFIX}${intent}`, status: "completed",
      conclusion: "cancelled", created_at: attempt, updated_at: attempt })
    const later = new Date(now.getTime() + 10 * 60000)
    const state = stateOf(gist)
    const receipt = { intent_id: intent, phase: "confirmed", tweet_id: "1900000000000000002", text: state.drafts[0].text }
    for (const ledgerRow of [
      { ...receipt, tweet_id: null },
      { ...receipt, phase: "unknown" },
      { ...receipt, phase: "not_sent" },
      { ...receipt, attempt_conflicts: [{ ...receipt, tweet_id: "1900000000000000003" }] },
      { ...receipt, attempt_conflicts: { phase: "not_sent" } },
    ]) {
      state.publish_ledger[event] = ledgerRow
      gist.store.routestategist["state.json"] = JSON.stringify(state)
      const held = await outbox(later)
      assert.deepEqual(held.dispatches, [])
      assert.equal(entryOf(gist, intent).state, "claimed")
      assert.equal(entryOf(gist, intent).code, "delivery_evidence_unresolved")
      assert.equal((await commandStatus(commandId)).body.follow_up.state, "claimed")
      assert.equal(entryOf(gist, intent).attempts, 1)
      assert.deepEqual(stateOf(gist).publish_ledger[event], ledgerRow)
    }
    // An unrelated, definitely unsent attempt must not obscure a unique receipt.
    state.publish_ledger[event] = { ...receipt,
      attempt_conflicts: [{ intent_id: "older-attempt", phase: "not_sent", tweet_id: null }] }
    gist.store.routestategist["state.json"] = JSON.stringify(state)
    await outbox(later)
    assert.equal(entryOf(gist, intent).state, "completed")
    assert.equal(entryOf(gist, intent).code, null)
    assert.equal(bot(gist).length, 0)
  })
})

test("receipt qualification preserves older IDs and refuses contradictory binding", () => {
  const event = "event", intent = "intent"
  const entry = { event_id: event, publish_intent_id: intent, draft_id: "draft" }
  const receipt = { intent_id: intent, phase: "confirmed", tweet_id: "901", text: "Invented receipt" }
  const outcome = (row, drafts = []) => ledgerEvidence({ publish_ledger: { [event]: row }, drafts }, entry)
  assert.deepEqual(outcome(receipt), { state: "completed", code: null })
  const { phase, ...legacy } = receipt
  assert.deepEqual(outcome(legacy), { state: "completed", code: null })
  const held = { state: "claimed", code: "delivery_evidence_unresolved" }
  for (const row of [
    null, { ...receipt, tweet_id: "0" }, { ...receipt, tweet_id: 901 },
    { ...receipt, intent_id: "another-intent" }, { ...receipt, text_sha256: "0".repeat(64) },
    { ...receipt, attempt_conflicts: [{ intent_id: intent, phase: "not_sent", tweet_id: null }] },
    { ...receipt, attempt_conflicts: [{ intent_id: "older", phase: "unknown", tweet_id: null }] },
  ]) {
    assert.deepEqual(outcome(row), held)
  }
  const activeDraft = { id: "draft", event_id: event, publish_intent_id: intent, text: "Different draft" }
  assert.deepEqual(outcome(receipt, [activeDraft]), held)
  const historicFailure = { intent_id: "older-attempt", phase: "not_sent", tweet_id: null }
  assert.equal(outcome(historicFailure), null)
  assert.deepEqual(outcome({ ...historicFailure, intent_id: intent }), { state: "sender_refused", code: null })
})

test("the draft's saved confirmation for the same intent cannot be overwritten by a competing ledger assertion", () => {
  const entry = { event_id: "event", publish_intent_id: "intent", draft_id: "draft" }
  const ledger = { intent_id: "intent", phase: "confirmed", tweet_id: "901", text: "Invented receipt" }
  const draft = { id: "draft", event_id: "event", status: "posted", text: ledger.text,
    tweet_id: "902", published_revision: { ...ledger, tweet_id: "902" } }
  const state = { drafts: [draft], publish_ledger: { event: ledger } }
  const held = { state: "claimed", code: "delivery_evidence_unresolved" }
  assert.deepEqual(ledgerEvidence(state, entry), held)
  assert.deepEqual(ledgerEvidence({ ...state, publish_ledger: { event: {
    intent_id: "intent", phase: "not_sent", tweet_id: null,
  } } }, entry), held)
  assert.deepEqual(ledgerEvidence({ ...state, publish_ledger: { event: draft.published_revision } }, entry),
    { state: "completed", code: null })
  const newer = { ...draft, publish_intent_id: "new-intent", published_revision: { ...draft.published_revision, intent_id: "new-intent" } }
  assert.deepEqual(ledgerEvidence({ ...state, drafts: [newer] }, entry), { state: "completed", code: null })
})

for (const olderReceipt of [false, true]) {
  test(`a recovered draft without an intent still needs its exact revision to settle delivery (older receipt: ${olderReceipt})`, async () => {
    await withRoute(seed(1), async gist => {
      const { commandId, intent } = await approved(gist)
      const state = stateOf(gist), [draft] = state.drafts
      const receipt = { ...identity(draft), intent_id: intent, phase: "confirmed", tweet_id: "901", text: draft.text }
      delete draft.publish_intent_id
      Object.assign(draft, { status: "posted", tweet_id: receipt.tweet_id, publish_outcome: "confirmed" })
      if (olderReceipt) {
        draft.published_revision = { intent_id: "older-intent", phase: "confirmed", tweet_id: "800", text: "Older saved copy" }
      }
      state.publish_ledger[draft.event_id] = receipt
      setOutbox(gist, intent, { state: "uncertain", attempts: 1, attempt_at: new Date().toISOString() })
      const original = structuredClone(draft)

      for (const change of [{ text: "Different saved copy" }, { content_revision: original.content_revision + 1 },
        { review_context: null }]) {
        state.drafts[0] = { ...original, ...change }
        gist.store.routestategist["state.json"] = JSON.stringify(state)
        assert.deepEqual((await outbox()).dispatches, [])
        assert.equal(entryOf(gist, intent).state, "claimed")
        assert.equal((await commandStatus(commandId)).body.follow_up.code, "delivery_evidence_unresolved")
        assert.deepEqual(stateOf(gist).publish_ledger[draft.event_id], receipt)
      }

      state.drafts[0] = original
      gist.store.routestategist["state.json"] = JSON.stringify(state)
      assert.deepEqual((await outbox()).dispatches, [])
      assert.equal(entryOf(gist, intent).state, "completed")
      assert.equal(entryOf(gist, intent).attempts, 1)
      assert.equal(bot(gist).length, 0)
    })
  })
}

test("a saved old revision can settle separately from the current draft", () => {
  const entry = { event_id: "event", publish_intent_id: "intent", draft_id: "draft" }
  const receipt = { intent_id: "intent", phase: "confirmed", tweet_id: "901", text: "Invented older copy" }
  const draft = { id: "draft", event_id: "event", text: "Invented newer copy", published_revision: receipt }
  const state = { drafts: [draft], publish_ledger: { event: receipt } }
  assert.deepEqual(ledgerEvidence(state, entry), { state: "completed", code: null })
})

test("a canonical X receipt must agree with every saved draft-ID alias before the outbox completes", async () => {
  await withRoute(seed(1), async gist => {
    const { intent } = await approved(gist)
    const state = stateOf(gist), [draft] = state.drafts
    const receipt = { intent_id: intent, phase: "confirmed", tweet_id: "901", text: draft.text }
    setOutbox(gist, intent, { state: "uncertain", attempts: 1, attempt_at: new Date().toISOString() })
    for (const [key, alias] of [
      [draft.id, { ...receipt, tweet_id: "902" }],
      [` ${draft.event_id}\u001f`, { ...receipt, phase: "unknown" }],
      [draft.id, { ...receipt, text: "Different invented draft" }],
      [draft.id, { intent_id: intent, phase: "not_sent", tweet_id: null }],
      [draft.id, null],
    ]) {
      state.publish_ledger = { [draft.event_id]: receipt, [key]: alias }
      gist.store.routestategist["state.json"] = JSON.stringify(state)
      assert.deepEqual((await outbox()).dispatches, [])
      assert.equal(entryOf(gist, intent).state, "claimed")
      assert.equal(entryOf(gist, intent).code, "delivery_evidence_unresolved")
    }
    state.publish_ledger = { [draft.id]: receipt }
    gist.store.routestategist["state.json"] = JSON.stringify(state)
    assert.deepEqual((await outbox()).dispatches, [])
    assert.equal(entryOf(gist, intent).state, "claimed", "alias-only delivery has no settled primary receipt")

    const { intent_id, phase, ...legacyReceipt } = receipt
    state.publish_ledger = { [draft.event_id]: receipt, [draft.id]: legacyReceipt,
      [` ${draft.id}`]: { intent_id: "older-attempt", phase: "not_sent", tweet_id: null } }
    gist.store.routestategist["state.json"] = JSON.stringify(state)
    assert.deepEqual((await outbox()).dispatches, [])
    assert.equal(entryOf(gist, intent).state, "completed")
    assert.equal(bot(gist).length, 0)
  })
})

test("a confirmation time contradicting the no-send phase keeps the outbox held", async () => {
  for (const matching of [true, false]) await withRoute(seed(1), async gist => {
    const { intent } = await approved(gist)
    const state = stateOf(gist), [draft] = state.drafts
    state.publish_ledger = { [draft.event_id]: {
      intent_id: matching ? intent : "invented-older-intent", phase: "not_sent",
      confirmed_at: "2026-12-08T02:02:00Z",
    } }
    gist.store.routestategist["state.json"] = JSON.stringify(state)
    await outbox()
    assert.equal(bot(gist).length, 0)
    const after = entryOf(gist, intent)
    assert.equal(after.state, "claimed")
    assert.equal(after.code, "delivery_evidence_unresolved")
    assert.deepEqual(stateOf(gist).publish_ledger, state.publish_ledger)
  })
})

test("an archived no-send with a contradictory child cannot settle an outbox intent", () => {
  const entry = { event_id: "event", draft_id: "draft", publish_intent_id: "intent" }
  const primary = { intent_id: "intent", phase: "not_sent" }
  const draft = { id: "draft", event_id: "event", published_revision: {
    ...primary, attempt_conflicts: [{ intent_id: "older", phase: "not_sent", confirmed_at: "2026-12-08T02:02:00Z" }],
  } }
  assert.deepEqual(ledgerEvidence({ drafts: [draft], publish_ledger: { event: primary } }, entry),
    { state: "claimed", code: "delivery_evidence_unresolved" })
})

test("aliases cannot supply conflicting text when the canonical legacy receipt has no text", () => {
  const entry = { event_id: "event", publish_intent_id: "intent", draft_id: "draft" }
  const primary = { intent_id: "intent", tweet_id: "901" }
  const claims = [["draft", { ...primary, text: "Invented text A" }],
    [" draft", { ...primary, text: "Invented text B" }]]
  for (const aliases of [claims, claims.toReversed()]) {
    const publish_ledger = Object.fromEntries([["event", primary], ...aliases])
    assert.deepEqual(ledgerEvidence({ publish_ledger }, entry),
      { state: "claimed", code: "delivery_evidence_unresolved" })
  }
})

test("unreadable or temporarily absent claim evidence cannot release a cancelled send", async () => {
  await withRoute(seed(1), async gist => {
    const { intent } = await approved(gist)
    const t0 = new Date(), check = new Date(t0.getTime() + 10 * 60000)
    setOutbox(gist, intent, { state: "uncertain", attempts: 1, attempt_at: t0.toISOString(), run_id: 77 })
    gist.runs.push({ id: 77, display_title: `${RUN_TITLE_PREFIX}${intent}`, status: "completed",
      conclusion: "cancelled", created_at: t0.toISOString(), updated_at: t0.toISOString() })
    const state = stateOf(gist), [draft] = state.drafts
    const save = () => { gist.store.routestategist["state.json"] = JSON.stringify(state) }
    state.publish_ledger = []
    save()
    assert.deepEqual((await outbox(check)).dispatches, [])
    assert.equal(entryOf(gist, intent).state, "claimed")

    state.publish_ledger = {}
    save()
    assert.deepEqual((await outbox(check)).dispatches, [])
    assert.equal(entryOf(gist, intent).state, "claimed")

    draft.status = "pending"
    save()
    assert.deepEqual((await outbox(check)).dispatches, [])
    assert.equal(entryOf(gist, intent).state, "claimed")

    state.publish_ledger[draft.event_id] = { intent_id: intent, phase: "confirmed", tweet_id: "901", text: draft.text }
    save()
    assert.deepEqual((await outbox(check)).dispatches, [])
    assert.equal(entryOf(gist, intent).state, "completed")
    assert.equal(bot(gist).length, 0)
  })
})

test("B3 a pending manual_tweet run cancelled/replaced before any claim is recovered (after it settles); a finished run without a claim is not", async () => {
  await withRoute(seed(1), async (gist) => {
    const { intent } = await approved(gist)
    const t0 = new Date()
    await outbox(t0)
    assert.equal(entryOf(gist, intent).state, "dispatched")
    const run = { id: 77, display_title: `${RUN_TITLE_PREFIX}${intent}`, status: "completed", conclusion: "cancelled", created_at: t0.toISOString(), updated_at: t0.toISOString() }
    gist.runs.push(run)
    await outbox(new Date(t0.getTime() + 60000))
    assert.equal(entryOf(gist, intent).state, "dispatched", "not judged before the settle window")
    assert.equal(bot(gist).length, 1)
    const report = await outbox(new Date(t0.getTime() + 10 * 60000))
    // Review R4: the plan records the definite failure; the attempt itself is journaled per entry around its POST.
    assert.deepEqual(report.changes.map(row => row.to), ["failed"])
    assert.deepEqual(report.dispatches.map(row => row.state), ["dispatched"])
    assert.deepEqual([entryOf(gist, intent).attempts, bot(gist).length], [2, 2], "re-dispatched exactly once")
    run.status = "completed"; run.conclusion = "success"; run.updated_at = new Date(t0.getTime() + 10 * 60000).toISOString()
    gist.runs.splice(0, 1, { ...run, id: 78, created_at: new Date(t0.getTime() + 10 * 60000).toISOString() })
    const finished = await outbox(new Date(t0.getTime() + 30 * 60000))
    assert.equal(entryOf(gist, intent).state, "sender_finished_without_claim", JSON.stringify({ finished, entry: entryOf(gist, intent), runs: gist.runs }))
    await outbox(new Date(t0.getTime() + 60 * 60000))
    assert.equal(bot(gist).length, 2, "a run that executed is never retried by the outbox")
  })
})

test("B3 a 200 dispatch response's workflow_run_id is recorded and used for reconciliation", async () => {
  await withRoute(seed(1), async (gist) => {
    const { intent } = await approved(gist)
    await outbox()
    assert.equal(entryOf(gist, intent).run_id, 4321)
    gist.runs.push({ id: 4321, display_title: "anything", status: "in_progress", conclusion: null, updated_at: new Date().toISOString() })
    await outbox()
    assert.equal(entryOf(gist, intent).state, "dispatched")
  }, { gist: { dispatchHandler: row => row.workflow === "bot.yml" ? Response.json({ workflow_run_id: 4321, run_url: "https://invented", html_url: "https://invented" }) : new Response(null, { status: 204 }) } })
})

test("B3 superseded, exhausted, route inactive and legacy credentials: no dispatch", async () => {
  await withRoute(seed(1), async (gist) => {
    const { intent } = await approved(gist)
    const state = stateOf(gist)
    state.drafts[0].status = "rejected"
    gist.store.routestategist["state.json"] = JSON.stringify(state)
    await outbox()
    assert.deepEqual([entryOf(gist, intent).state, entryOf(gist, intent).code], ["superseded", "approval_not_current"])
    assert.equal(bot(gist).length, 0)
  })
  await withRoute(seed(1), async (gist) => {
    const { intent } = await approved(gist)
    for (let attempt = 0; attempt < OUTBOX_MAX_ATTEMPTS + 2; attempt += 1) await outbox()
    assert.equal(entryOf(gist, intent).state, "exhausted")
    assert.equal(bot(gist).length, OUTBOX_MAX_ATTEMPTS)
  }, { gist: { dispatchHandler: row => row.workflow === "bot.yml" ? new Response("{}", { status: 403 }) : new Response(null, { status: 204 }) } })
  await withRoute(seed(1), async (gist) => {
    const { intent } = await approved(gist)
    const patches = gist.patches.length
    assert.equal((await outbox(null, { THEHEAT_GIST_WRITE_ROUTE: "legacy" })).status, "route_not_active")
    assert.equal((await outbox(null, { THEHEAT_LEGACY_CREDENTIALS_PRESENT: "true" })).status, "route_legacy_credentials_present")
    assert.equal((await outbox(null, { THEHEAT_GIST_CREDENTIAL: "legacy" })).status, "route_writer_credential_legacy")
    assert.deepEqual([gist.patches.length, bot(gist).length, entryOf(gist, intent).state], [patches, 0, "queued"])
  })
})

test("B3 the outbox is bounded: an approval beyond the active-entry limit is refused before it applies", async () => {
  await withRoute(seed(1), async (gist) => {
    const document = { schema_version: 1, results: {}, outbox: {} }
    for (let index = 0; index < OUTBOX_MAX_ACTIVE; index += 1) {
      const id = `${String(index).padStart(8, "0")}-0000-4000-8000-000000000000`
      document.outbox[id] = { kind: "bot_manual_tweet", publish_intent_id: id, state: "uncertain", route_activation: "x", updated_at: new Date().toISOString() }
    }
    gist.store.routestategist[RESULTS_FILE] = JSON.stringify(document)
    const draft = stateOf(gist).drafts[0]
    const response = await post("app/api/drafts/route.js", { action: "approve", draftId: draft.id, expectedRevision: identity(draft) })
    const report = await consume([entry(response.body.command)])
    assert.deepEqual(report.refused.map(row => row.code), ["sender_outbox_full"])
    assert.equal(byId(gist, draft.id).status, "pending")
  })
})

test("an IMERG outbox expiry after journaling does not send or consume a transport attempt", async () => {
  const day = 24 * 3600000
  const endAt = Math.floor(Date.now() / day) * day
  const cutoff = endAt + 36 * 3600000
  const initial = seed(1, state => {
    state.drafts[0] = initializeRevision(withIMERGTiming(state.drafts[0], endAt))
  })
  await withRoute(initial, async gist => {
    const { intent } = await approved(gist)
    const before = gist.patches.length
    const now = () => new Date(gist.patches.length === before ? cutoff - 1 : cutoff + 1)
    const result = await withConsumerEnv({}, () => runSenderOutbox({ token: "invented", repo, now }))
    assert.equal(bot(gist).length, 0)
    assert.deepEqual(result.dispatches, [])
    const stored = entryOf(gist, intent)
    assert.equal(stored.state, "superseded")
    assert.equal(stored.code, "rainfall_source_review_required")
    assert.equal(stored.attempts, 0)
    assert.equal(stored.attempt_at, null)
  })
})
