// ROUTE repair B.2 (ROUTE-CONTRACT-v2 §4): the drain budget counts NEW work after persisted
// duplicates are settled; an artifact is acknowledged (deleted) only after a fresh Gist read shows
// its terminal result; status is truthful by exact-name query. REAL drafts handler + REAL consumer;
// the paginated inbox scan is proven in tests/real_closure/test_route_repair_progress.py.
// OFFLINE FIXTURE (in-process Gist and artifact store). Red: red-b2-drain-starvation.txt.
import test from "node:test"
import assert from "node:assert/strict"
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { acknowledgeable, acknowledgeArtifacts, recordSettledRuns } from "../lib/gist-command-consumer.js"
import { CODE_GENERATION, RESULTS_FILE, ROUTE_FILE } from "../lib/gist-write-route.js"
import { GIST_EDIT_MAX_BYTES } from "../lib/lossless-gist.js"
import { byId, commandStatus, consume, entry, identity, post, resultsDoc, seed, sha, stateOf, withConsumerEnv, withRoute } from "./helpers/route-repair-fixture.js"

async function rejectAll(gist, ids) {
  const out = []
  for (const id of ids) {
    const draft = stateOf(gist).drafts.find(row => row.id === id)
    const response = await post("app/api/drafts/route.js", { action: "reject", draftId: id, expectedRevision: identity(draft) })
    assert.equal(response.status, 202)
    out.push(response.body.command)
  }
  return out
}

// Admitted artifacts as the inbox presents them: one per command, plus unrelated ones interleaved.
function artifactsFor(gist, raws, { unrelated = 0 } = {}) {
  let id = 1000
  const now = Date.now()
  raws.forEach((raw, index) => {
    for (let n = 0; n < unrelated; n += 1) gist.artifacts.push({ id: id++, name: `bot-report-${index}-${n}`, expired: false, created_at: new Date(now).toISOString() })
    gist.artifacts.push({ id: id++, name: `theheat-command-${JSON.parse(raw).command_id}`, expired: false, created_at: new Date(now).toISOString() })
  })
  return raws.map(raw => entry(raw, { artifact_id: gist.artifacts.find(row => row.name === `theheat-command-${JSON.parse(raw).command_id}`).id }))
}

const ack = entries => withConsumerEnv({}, () => acknowledgeArtifacts(entries, { token: "invented", repo: "invented/theheat" }))

for (const retired of [false, true]) test(retired
  ? "the CLI holds all capacity cleanup under a retired writer generation"
  : "the CLI retires a durable artifact above the edit limit and leaves a pending artifact queued", async () => {
  await withRoute(seed(2), async gist => {
    const raws = await rejectAll(gist, ["draft_route_1", "draft_route_2"])
    const entries = artifactsFor(gist, raws)
    assert.equal((await consume([entries[0]])).applied.length, 1)
    const files = gist.store.routestategist
    const original = files["state.json"]
    const oversized = original + " ".repeat(GIST_EDIT_MAX_BYTES + 1 - Buffer.byteLength(original))
    files["state.json"] = oversized
    if (retired) {
      const route = JSON.parse(files[ROUTE_FILE])
      files[ROUTE_FILE] = JSON.stringify({ ...route, generation: CODE_GENERATION + 1 })
    }

    const inbox = mkdtempSync(join(tmpdir(), "theheat-command-capacity-"))
    const reportPath = join(inbox, "report.json")
    const manifest = {}
    const argv = process.argv
    const exit = process.exit
    const stopped = new Error("fixture CLI exited")
    let exitStatus
    try {
      for (const [index, item] of entries.entries()) {
        const name = item.admission.command_id + "-" + item.artifact_id
        mkdirSync(join(inbox, name))
        writeFileSync(join(inbox, name, "command.json"), item.raw)
        writeFileSync(join(inbox, name, "admission.json"), JSON.stringify(item.admission))
        manifest[name] = { artifact_id: item.artifact_id, run_id: 501 + index, run_attempt: 1, run_completed: true,
          run_created_at: new Date().toISOString() }
      }
      writeFileSync(join(inbox, "manifest.json"), JSON.stringify(manifest))
      process.argv = [...argv.slice(0, 2), "--inbox", inbox, "--report", reportPath]
      process.exit = status => { exitStatus = status; throw stopped }
      const cli = new URL("../scripts/consume-gist-commands.mjs", import.meta.url)
      cli.searchParams.set("capacity-test", retired ? "retired" : "current")
      await withConsumerEnv({}, async () => {
        await assert.rejects(import(cli.href), error => error === stopped)
      })
      assert.equal(exitStatus, 2)
      const report = JSON.parse(readFileSync(reportPath, "utf8"))
      assert.equal(report.status, "failed")
      assert.equal(report.code, "state_evidence_limit")
      if (retired) {
        assert.equal(report.acknowledged.code, "stale_writer_generation")
        await assert.rejects(withConsumerEnv({}, () => recordSettledRuns({}, { discovery: null })),
          { code: "stale_writer_generation" })
        assert.deepEqual(gist.deleted, [])
        assert.deepEqual(gist.patches.slice(1), [])
        assert.equal(sha(files["state.json"]), sha(oversized))
        return
      }
      assert.deepEqual(report.acknowledged?.deleted.map(row => row.artifact_id), [entries[0].artifact_id])
      assert.deepEqual(gist.artifacts.map(row => row.id), [entries[1].artifact_id])
      assert.equal(files["state.json"].length, oversized.length)
      assert.equal(sha(files["state.json"]), sha(oversized))
      assert.equal(resultsDoc(gist).results[entries[1].admission.command_id], undefined)
      assert.deepEqual(Object.keys(resultsDoc(gist).inbox_settled_runs), ["501"])
      assert.deepEqual(gist.patches.slice(1).map(patch => patch.files), [[RESULTS_FILE]])
      assert.ok(gist.dispatches.every(row => row.workflow !== "bot.yml"))

      files["state.json"] = original
      assert.equal((await consume([entries[1]])).applied.length, 1)
      assert.equal((await ack([entries[1]])).deleted.length, 1)
    } finally {
      process.argv = argv
      process.exit = exit
      rmSync(inbox, { recursive: true, force: true })
    }
  })
})

test("a queued artifact needs an exact terminal receipt before cleanup", () => {
  const item = { artifact_id: 12, admission: { action: "draft_update", command_id: "invented-command", digest: "a".repeat(64) } }
  const check = receipt => acknowledgeable([item], {
    stateDocument: { results: { [item.admission.command_id]: receipt }, rejected: {} },
  })
  assert.deepEqual(check({ status: "pending", digest: item.admission.digest }), [])
  assert.deepEqual(check({ status: "applied", digest: "not a digest" }), [])
  assert.equal(check({ status: "applied", digest: item.admission.digest })[0].reason, "result_persisted")
  assert.equal(check({ status: "refused", digest: "b".repeat(64) })[0].reason, "command_id_reused")
})

test("the same command ID in another store does not retire a queued edit or feedback artifact", () => {
  const id = "invented-command"
  const item = { artifact_id: 12, admission: { action: "post_feedback", command_id: id, digest: "a".repeat(64) } }
  const receipt = { status: "applied", digest: "b".repeat(64) }
  const stateDocument = { results: { [id]: receipt }, rejected: {} }
  const feedbackDocument = { results: { [id]: receipt }, rejected: {} }
  assert.deepEqual(acknowledgeable([item], { stateDocument }), [])
  assert.deepEqual(acknowledgeable([{ ...item, admission: { ...item.admission, action: "draft_update" } }],
    { stateDocument: { results: {}, rejected: {} }, feedbackDocument }), [])
  assert.equal(acknowledgeable([item], { stateDocument, feedbackDocument })[0].reason, "command_id_reused")
})

test("capacity cleanup still refuses an unreadable result or mismatched state reference", async () => {
  await withRoute(seed(1), async gist => {
    const entries = artifactsFor(gist, await rejectAll(gist, ["draft_route_1"]))
    assert.equal((await consume(entries)).applied.length, 1)
    const files = gist.store.routestategist
    const validResults = files[RESULTS_FILE]
    files["state.json"] += " ".repeat(GIST_EDIT_MAX_BYTES + 1 - Buffer.byteLength(files["state.json"]))
    files[RESULTS_FILE] = "{"
    await assert.rejects(ack(entries), { code: "command_results_unreadable" })
    assert.deepEqual(gist.deleted, [])
    files[RESULTS_FILE] = validResults
    const fetch = globalThis.fetch
    globalThis.fetch = async (url, options) => {
      const response = await fetch(url, options)
      if (String(url) !== "https://api.github.com/gists/routestategist") return response
      const metadata = await response.json()
      metadata.owner = { login: "fixture" }
      metadata.files["state.json"] = { filename: "state.json", truncated: true, size: GIST_EDIT_MAX_BYTES + 1,
        raw_url: "https://gist.githubusercontent.com/fixture/" + "a".repeat(32) + "/raw/" + "b".repeat(40) + "/state.json" }
      return Response.json(metadata)
    }
    try {
      await assert.rejects(ack(entries), /raw state metadata does not match/)
      assert.deepEqual(gist.deleted, [])
    } finally {
      globalThis.fetch = fetch
    }
  })
})

test("B2 >100 commands: drain 1 applies 100 and defers 1; drain 2 applies the 101st (duplicates never use the budget); acks retire them", async () => {
  await withRoute(seed(101), async (gist) => {
    const raws = await rejectAll(gist, stateOf(gist).drafts.map(row => row.id))
    const entries = artifactsFor(gist, raws, { unrelated: 2 })
    const first = await consume(entries)
    assert.deepEqual([first.applied.length, first.duplicates.length, first.deferred], [100, 0, 1])
    const firstAck = await ack(entries)
    assert.equal(firstAck.deleted.length, 100, "only the 100 durably recorded artifacts are retired")
    assert.equal(gist.artifacts.filter(row => row.name.startsWith("theheat-command-")).length, 1)
    assert.equal(gist.artifacts.length, 101 * 2 + 1, "unrelated artifacts untouched")
    // Even if the retired artifacts were still listed (e.g. a failed delete), they settle first.
    const second = await consume(entries)
    assert.deepEqual([second.applied.length, second.duplicates.length, second.deferred], [1, 100, 0])
    const secondAck = await ack(entries)
    assert.ok(secondAck.deleted.some(row => row.command_id === JSON.parse(raws.at(-1)).command_id))
    assert.equal(gist.deleted.length, 101, "each artifact deleted exactly once (already-gone ones answer 404)")
    assert.equal(gist.artifacts.filter(row => row.name.startsWith("theheat-command-")).length, 0)
    assert.ok(stateOf(gist).drafts.every(row => row.status === "rejected"))
  })
})

test("B2 restart mid-drain: a failed PATCH persists and acknowledges nothing; a crash after PATCH re-settles as duplicates", async () => {
  await withRoute(seed(3), async (gist) => {
    const raws = await rejectAll(gist, ["draft_route_1", "draft_route_2", "draft_route_3"])
    const entries = artifactsFor(gist, raws)
    const before = JSON.stringify(gist.store.routestategist)
    gist.restore()
    const failing = (await import("./helpers/route-memory-gist.js")).installMemoryGist({ gists: { routestategist: { ...gist.store.routestategist }, routefeedbackgist: {} },
      artifacts: gist.artifacts, patchStatus: 500 })
    await assert.rejects(consume(entries))
    assert.equal((await ack(entries)).deleted.length, 0, "nothing durable, nothing acknowledged")
    assert.equal(JSON.stringify(failing.store.routestategist), before)
    failing.restore()
    const healthy = (await import("./helpers/route-memory-gist.js")).installMemoryGist({ gists: { routestategist: failing.store.routestategist, routefeedbackgist: {} },
      artifacts: failing.artifacts })
    const applied = await consume(entries)
    assert.equal(applied.applied.length, 3)
    // "Crash" between PATCH and acknowledgement: the next drain settles them as duplicates and retires them.
    const again = await consume(entries)
    assert.deepEqual([again.applied.length, again.duplicates.length, again.state_patches], [0, 3, 0])
    assert.equal((await ack(entries)).deleted.length, 3)
    healthy.restore()
  })
})

test("B2 expiry and truthful status: expired commands are recorded and retired; exact-name status is pending/expired/applied/unknown", async () => {
  await withRoute(seed(2), async (gist) => {
    const [first, second] = await rejectAll(gist, ["draft_route_1", "draft_route_2"])
    const entries = artifactsFor(gist, [first, second], { unrelated: 150 })
    const id1 = JSON.parse(first).command_id, id2 = JSON.parse(second).command_id
    assert.deepEqual((await commandStatus(id1)).body, { command_id: id1, status: "pending" }, "found by exact name among 300 unrelated artifacts")
    const old = gist.artifacts.find(row => row.name === `theheat-command-${id2}`)
    old.created_at = new Date(Date.now() - 25 * 3600000).toISOString()
    assert.deepEqual((await commandStatus(id2)).body, { command_id: id2, status: "refused", code: "expired" }, "unconsumed past its lifetime")
    const later = new Date(Date.now() + 2 * 3600000)
    const report = await consume([entries[0]], {}, { now: () => later })
    assert.deepEqual(report.refused.map(row => row.code), ["expired"])
    assert.equal(byId(gist, "draft_route_1").status, "pending")
    assert.equal((await ack([entries[0]])).deleted.length, 1)
    assert.deepEqual((await commandStatus(id1, sha(first))).body.code, "expired")
    assert.deepEqual((await commandStatus("71111111-2222-4333-8444-555555555555")).body.status, "unknown")
    assert.equal(resultsDoc(gist).results[id1].status, "refused")
  })
})

test("B2 acknowledgement never retires an unconsumed, deferred, skipped or unknown artifact", async () => {
  await withRoute(seed(2), async (gist) => {
    const raws = await rejectAll(gist, ["draft_route_1", "draft_route_2"])
    const entries = artifactsFor(gist, raws)
    assert.equal((await ack(entries)).deleted.length, 0, "nothing consumed yet")
    const skipped = await consume(entries, { THEHEAT_COMMAND_SEAL_KEY: undefined })
    assert.equal(skipped.skipped.length, 2)
    assert.equal((await ack(entries)).deleted.length, 0, "skipped (no key) is not terminal")
    assert.equal(gist.artifacts.length, 2)
  })
})
