import test from "node:test"
import assert from "node:assert/strict"
import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import ReportsForReview, { ReportDetail, reportCommand, reportOptionLabels, reportReadback } from "../app/components/ReportsForReview.js"
import { commandRequestSHA } from "../lib/local-command-recovery.js"
import { pythonJSON } from "./helpers/gist-hazard-harness.js"

test("actual report component opens evidence review without promising a draft", () => {
  const html = renderToStaticMarkup(createElement(ReportsForReview, { readOnly: true }))
  assert.match(html, /Reports needing evidence/)
  assert.match(html, /for="report-choice"/)
  assert.match(html, /aria-live="polite"/)
  assert.match(html, /Open evidence/)
  assert.doesNotMatch(html, /Request draft/)
})

test("report options use an unambiguous reported place and fall back to exact lineage", () => {
  const claim = (reported_scope, role = "unknown") => ({ geography: { reported_scope, role } })
  const shared = { source_label: "Invented river office", development_status: "not_opened" }
  const reports = [
    { ...shared, lineage_id: "report:a", claims: [claim("North Point"), claim(" North Point ")] },
    { ...shared, lineage_id: "report:b", claims: [claim("South Bank"), claim("Lake Junction")] },
    { ...shared, lineage_id: "report:c", claims: [claim("Operations centre", "meeting_location")] },
    { ...shared, lineage_id: "report:d", claims: [claim("North Point")] },
  ]
  const expected = ["North Point · Invented river office · not opened · report:a",
    "Invented river office · not opened · report:b", "Invented river office · not opened · report:c",
    "North Point · Invented river office · not opened · report:d"]
  assert.deepEqual(reportOptionLabels(reports), expected)
  assert.deepEqual(reportOptionLabels([...reports].reverse()), [...expected].reverse())
  assert.deepEqual(reportOptionLabels(reports.slice(0, 1)), ["North Point · Invented river office · not opened"])
})

test("report command is exact references only and cannot carry claims or verdicts", () => {
  const report = { lineage_id: "fixture:report", report_sha256: "a".repeat(64), expected_policy_sha256: "b".repeat(64),
    episode_reference: null, review_until: "2026-10-11T12:30:00Z", facts: "untrusted", human_reviewed: true, cost: 0 }
  const body = reportCommand(report, new Date("2026-10-11T12:00:00Z"))
  assert.equal(body.action, "open_report_evidence")
  assert.deepEqual(body.targets, [])
  assert.deepEqual(Object.keys(body.payload).sort(), ["episode_reference", "expected_policy_sha256", "lineage_id", "report_sha256"])
  assert.equal(body.expires_at, "2026-10-11T13:00:00.000Z")
})

test("expired evidence shows the retained source and requires a new source check", () => {
  const report = { source_label: "Invented gauge", source_url: "https://example.test/gauge",
    development_status: "evidence_review_expired", review_until: "2026-10-11T12:30:00Z" }
  const html = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.match(html, /Recheck the source before opening a current review/)
  assert.match(html, /<time dateTime="2026-10-11T12:30:00Z">2026-10-11 12:30:00 UTC<\/time>/)
  assert.match(html, /href="https:\/\/example\.test\/gauge"/)
})

test("report readback requires the exact submitted command and the same operator", async () => {
  const command = reportCommand({ lineage_id: "fixture:report", report_sha256: "a".repeat(64),
    expected_policy_sha256: "b".repeat(64), episode_reference: null })
  const operator = "fixture-editor"
  const receipt = { command_id: command.command_id }
  const serverSHA = pythonJSON(`
import json,sys
from src.commands.schema import Command, Principal, utc_datetime
from src.commands.submission_recovery import request_sha
body=json.load(sys.stdin)
command=Command.from_request(body, Principal("fixture-editor", "editor", "fixture-session"),
    environment="local", now=utc_datetime(body["requested_at"]))
print(json.dumps(request_sha(command)))
`, command)
  assert.equal(await commandRequestSHA(command), serverSHA)
  const submission_reference = { original_action: command.action, request_sha256: serverSHA }
  const result = { command_id: command.command_id, actor_subject: operator, status: "applied",
    report_development: { lineage_id: command.payload.lineage_id, report_sha256: command.payload.report_sha256,
      item_sha256: "c".repeat(64) } }
  const complete = { receipt, submission_reference, status: "completed", result }
  assert.equal(await reportReadback(command, complete, operator), result)
  assert.equal(await reportReadback(command, { ...complete, status: "pending", result: null }, operator), null)
  for (const invalid of [
    { receipt: { command_id: "foreign" } },
    { submission_reference: undefined },
    { submission_reference: { ...submission_reference, request_sha256: "e".repeat(64) } },
    { status: "pending", submission_reference: { ...submission_reference, original_action: "edit_revision" } },
    { result: { ...result, status: "rejected", actor_subject: "different-editor" } },
    { result: { ...result, report_development: { ...result.report_development, report_sha256: "f".repeat(64) } } },
  ]) await assert.rejects(reportReadback(command, { ...complete, ...invalid }, operator), /does not match/)
})

test("source wording is escaped, translation remains unreviewed and unknown time stays unknown", () => {
  const report = { claims: [{ claim_id: "claim1", summary: "Invented report", kind: "forecast", attribution: "Invented agency",
    original_language: "pt", excerpts: [{ text: '<script>fetch("https://invalid.test")</script>' }],
    translation: { text: "Invented interpretation", status: "unreviewed" }, times: {}, holds: ["translation_review_pending"] }] }
  const html = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.match(html, /&lt;script&gt;/)
  assert.doesNotMatch(html, /<script>/)
  assert.match(html, /Translation \(unreviewed\)/)
  assert.match(html, /Unknown/)
  assert.match(html, /<details><summary>Original source wording/)
})

test("each excerpt links only to its own safe retained source", () => {
  const report = { source_url: "https://example.test/daily", source_label: "Invented agency",
    excerpt_sources: { daily: "https://example.test/daily", rank: "https://example.test/rank?month=12&view=daily",
      unsafe: "javascript:alert(1)", insecure: "http://example.test/normal" },
    claims: [{ claim_id: "rain", summary: "Daily rain", kind: "source_reported_observation", attribution: "Invented agency",
      original_language: "ja", excerpts: [{ artifact_id: "daily", text: "Daily rain cell" },
        { artifact_id: "rank", text: "Earlier record cell" }, { artifact_id: "unsafe", text: "Unsafe source cell" },
        { artifact_id: "insecure", text: "Insecure source cell" }, { artifact_id: "missing", text: "Unlinked source cell" }],
      times: {}, holds: ["translation_review_pending", "source_review_pending"] }] }
  const html = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.match(html, /Daily rain cell<\/blockquote><p><a href="https:\/\/example\.test\/daily"/)
  assert.match(html, /Earlier record cell<\/blockquote><p><a href="https:\/\/example\.test\/rank\?month=12&amp;view=daily"/)
  assert.doesNotMatch(html, /href="(?:javascript:|http:)|(?:Unsafe|Insecure|Unlinked) source cell<\/blockquote><p><a/)
  assert.equal((html.match(/Open source for this excerpt \(new tab\)/g) || []).length, 2)
  assert.match(html, /translation review pending/)
})

test("report detail exposes the retained source and exact saved report version", () => {
  const report = {
    source_label: "Invented national agency",
    source_url: "https://example.test/reports/current",
    lineage_id: "fixture:report-1",
    report_sha256: "a".repeat(64),
    claims: [],
  }
  const html = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.match(html, /href="https:\/\/example\.test\/reports\/current"/)
  assert.match(html, /target="_blank"/)
  assert.match(html, /rel="noreferrer noopener"/)
  assert.match(html, /Invented national agency/)
  assert.match(html, /fixture:report-1/)
  assert.match(html, new RegExp(report.report_sha256))
})

test("report detail shows the source's quantity, place scope and separate issuance clock", () => {
  const report = { claims: [{ claim_id: "reading", summary: "Invented rain gauge report", kind: "source_reported_observation",
    attribution: "Invented agency", original_language: "en",
    quantity: { value: 11.53, unit: "in", operator: "reported", scope: "period_total" },
    geography: { reported_scope: "Riverbend gauge, West County", role: "reported_footprint" },
    times: {
      event_start: { original: "2 a.m. local, May 3" },
      event_end: { original: "2 a.m. local, May 5" },
      issued_at: { original: "2:02 a.m. local, May 5" },
    },
    holds: ["provisional_measurement"] }] }
  const html = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.match(html, /<dt>Reported amount<\/dt><dd>11\.53 in \(period total\)/)
  assert.match(html, /<dt>Reported scope<\/dt><dd>Riverbend gauge, West County/)
  assert.match(html, /<dt>Issued at<\/dt><dd>2:02 a\.m\. local, May 5/)
  assert.match(html, /2 a\.m\. local, May 3/)
  assert.match(html, /2 a\.m\. local, May 5/)
  assert.match(html, /Still needed: provisional measurement/)
  report.claims[0].quantity = { value: 0, unit: "in", operator: "at_least", scope: "unknown" }
  const lowerBound = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.match(lowerBound, /<dd>at least 0 in \(scope unknown\)/)
})

test("report detail leaves an unreported amount, place and issuance absent", () => {
  const report = { claims: [{ claim_id: "closure", summary: "Invented impact report", kind: "reported_impact",
    attribution: "Invented agency", original_language: "en", quantity: null,
    geography: { reported_scope: "", role: "unknown" }, times: { published_at: { original: "May 5" } } }] }
  const html = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.doesNotMatch(html, /Reported amount|Reported scope|Issued at/)
  assert.match(html, /May 5/)
  assert.match(html, /<dt>Event start<\/dt><dd>Unknown/)
})

test("event precision, publication and warning validity have separate labels", () => {
  const report = { claims: [{ claim_id: "coastal", summary: "Invented coastal flooding", kind: "reported_impact",
    attribution: "Invented municipal agency", original_language: "en", times: {
      event_start: { original: "May 5", precision: "calendar", date: "2026-05-05", utc: null, timezone: null },
      published_at: { original: "May 5, 11:55 a.m.", precision: "unknown", date: null, utc: null, timezone: null },
      valid_from: { original: "May 5, 18:00 UTC", precision: "instant", date: null, utc: "2026-05-05T18:00:00Z", timezone: "UTC" },
    } }] }
  const html = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.match(html, /<dt>Event start<\/dt><dd>May 5 · <time dateTime="2026-05-05">2026-05-05<\/time> · date only<\/dd>/)
  assert.match(html, /<dt>Event end<\/dt><dd>Unknown<\/dd>/)
  assert.match(html, /<dt>Report published<\/dt><dd>May 5, 11:55 a\.m\. · exact time unverified<\/dd>/)
  assert.match(html, /<dt>Valid from<\/dt><dd>May 5, 18:00 UTC · <time dateTime="2026-05-05T18:00:00Z">2026-05-05 18:00:00 UTC<\/time><\/dd>/)
  assert.doesNotMatch(html, /Valid until|May 5, 11:55 a\.m\. UTC/)
})

test("report detail shows a retained UTC equivalent alongside original clock wording", () => {
  const report = { claims: [{ claim_id: "rain", summary: "Invented rainfall", kind: "source_reported_observation",
    attribution: "Invented agency", original_language: "ko", times: {
      event_start: { original: "7일 00시", precision: "instant", utc: "2026-12-06T15:00:00Z" },
      event_end: { original: "8일 17시 현재", precision: "instant", utc: "2026-12-08T08:00:00Z" },
      issued_at: { original: "8일 17시 30분", precision: "instant", utc: "2026-12-08T08:30:00Z" },
      published_at: { original: "December 8", precision: "calendar", utc: "2026-12-08T00:00:00Z" },
      as_of: { original: "Unverified time", precision: "unknown", utc: "2026-12-08T08:00:00Z" },
    } }] }
  const html = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.match(html, /<dd>7일 00시 · <time dateTime="2026-12-06T15:00:00Z">2026-12-06 15:00:00 UTC<\/time>/)
  assert.match(html, /<dd>8일 17시 현재 · <time dateTime="2026-12-08T08:00:00Z">2026-12-08 08:00:00 UTC<\/time>/)
  assert.match(html, /<dd>8일 17시 30분 · <time dateTime="2026-12-08T08:30:00Z">2026-12-08 08:30:00 UTC<\/time>/)
  assert.match(html, /<dd>December 8 · date only<\/dd>/)
  assert.match(html, /<dd>Unverified time · exact time unverified<\/dd>/)
  assert.equal((html.match(/<time /g) || []).length, 3)
})

test("report detail preserves an exact original UTC time and declines malformed equivalents", () => {
  const report = { claims: [{ claim_id: "snow", summary: "Invented snow depth", kind: "source_reported_observation",
    attribution: "Invented agency", original_language: "en", times: {
      as_of: { original: "2026-12-08T08:00:00.123456Z", precision: "instant", utc: "2026-12-08T08:00:00.123456Z" },
      issued_at: { original: "Original issuance", precision: "instant", utc: "2026-02-30T08:30:00Z" },
      published_at: { original: "Original publication", precision: "instant", utc: "2026-12-08T17:30:00+09:00" },
      event_start: { original: "Last Saturday", precision: "calendar", date: "2026-02-30" },
      event_end: { original: "2026-12-05", precision: "calendar", date: "2026-12-05" },
    } }] }
  const html = renderToStaticMarkup(createElement(ReportDetail, { report }))
  assert.match(html, /<dd>2026-12-08T08:00:00\.123456Z<\/dd>/)
  assert.match(html, /<dd>Original issuance<\/dd>/)
  assert.match(html, /<dd>Original publication<\/dd>/)
  assert.match(html, /<dd>Last Saturday · date only<\/dd>/)
  assert.match(html, /<dd><time dateTime="2026-12-05">2026-12-05<\/time> · date only<\/dd>/)
  assert.equal((html.match(/<time /g) || []).length, 1)
})

test("report detail leaves unsafe or absent source URLs as text", () => {
  for (const source_url of [undefined, "", "https://", "javascript:example()", "http://example.test/report",
    "https://operator@example.test/report", "https://example.test/report#fragment"]) {
    const html = renderToStaticMarkup(createElement(ReportDetail, { report: {
      source_label: "Invented national agency", source_url, lineage_id: "fixture:report-1", report_sha256: "a".repeat(64),
    } }))
    assert.match(html, /Invented national agency/)
    assert.doesNotMatch(html, /href=/)
  }
})


test("actual report HTTP and component command survive separate consumer and exact retry", { skip: !process.env.THEHEAT_REPORT_TEST_CONFIG }, async () => {
  const { readFileSync } = await import("node:fs")
  const { spawnSync } = await import("node:child_process")
  const { createServer } = await import("node:http")
  const { Readable } = await import("node:stream")
  const config = JSON.parse(readFileSync(process.env.THEHEAT_REPORT_TEST_CONFIG, "utf8"))
  const saved = { ...process.env }
  process.env.NODE_ENV = "test"
  process.env.DASHBOARD_AUTH_DISABLED = "1"
  process.env.THEHEAT_PRODUCTION_PAUSED = "1"
  process.env.THEHEAT_LOCAL_COMMAND_URL = config.endpoint
  const reports = await import("../app/api/reports/route.js")
  const drafts = await import("../app/api/drafts/route.js")
  const { localPreviewGuard } = await import("../lib/local-preview-boundary.js")
  const actualFetch = globalThis.fetch
  globalThis.fetch = (url, options) => {
    assert.ok([config.endpoint, config.origin].includes(new URL(url).origin), "External network refused")
    return actualFetch(url, options)
  }
  const server = createServer(async (incoming, outgoing) => {
    try {
      const request = new Request(`${config.origin}${incoming.url}`, { method: incoming.method, headers: incoming.headers,
        ...(incoming.method === "POST" ? { body: Readable.toWeb(incoming), duplex: "half" } : {}) })
      const route = incoming.url.startsWith("/api/reports") ? reports : drafts
      const response = localPreviewGuard(request) || await route[incoming.method](request)
      outgoing.writeHead(response.status, Object.fromEntries(response.headers))
      outgoing.end(Buffer.from(await response.arrayBuffer()))
    } catch (error) { outgoing.writeHead(500); outgoing.end(JSON.stringify({ error: error.message })) }
  })
  await new Promise((resolve, reject) => { server.once("error", reject); server.listen(Number(new URL(config.origin).port), "127.0.0.1", resolve) })
  async function request(path, command, role = "editor", extras = {}) {
    const response = await actualFetch(config.origin + path, { method: command ? "POST" : "GET", headers: {
      Origin: config.origin, Authorization: `Basic ${Buffer.from(`${role}:invented-${role}`).toString("base64")}`,
      "Content-Type": "application/json", ...extras }, ...(command ? { body: JSON.stringify(command) } : {}) })
    assert.match(response.headers.get("cache-control"), /no-store/)
    const text = await response.text()
    return { status: response.status, body: response.headers.get("content-type")?.includes("application/json") ? JSON.parse(text) : text }
  }
  function consume(command) {
    const result = spawnSync(config.python, ["-m", "src.commands.preview_worker", ...config.arguments, "--command-id", command],
      { cwd: config.root, env: { PATH: process.env.PATH, PYTHONPATH: config.root, no_proxy: "*" }, encoding: "utf8", timeout: 30000 })
    assert.equal(result.status, 0, result.stdout+result.stderr)
    return JSON.parse(result.stdout).result
  }
  try {
    const view = await request("/api/reports", null, "viewer")
    assert.equal(view.status, 200, JSON.stringify(view.body))
    for (const entry of view.body.reports) {
    const command = reportCommand(entry)
    assert.equal((await request("/api/reports", command, "viewer")).status, 403)
    assert.equal((await request("/api/reports", command, "editor", { Origin: "https://invalid.test" })).status, 403)
    assert.equal((await request("/api/reports", { ...command, payload: { ...command.payload, human_reviewed: true } })).status, 409)
    const accepted = await request("/api/reports", command)
    assert.equal(accepted.status, 202, JSON.stringify(accepted.body))
    assert.deepEqual((await request("/api/reports", command)).body, accepted.body)
    assert.equal((await request("/api/reports", { ...command, payload: { ...command.payload, report_sha256: "f".repeat(64) } })).status, 409)
    assert.equal((await request(`/api/drafts?commandId=${command.command_id}`)).body.status, "pending")
    const result = consume(command.command_id)
    assert.equal(result.status, "applied", JSON.stringify(result))
    assert.equal(result.state_version, 0)
    assert.deepEqual(result.changed_ids, [])
    assert.equal(result.report_development.draft_mutated, false)
    assert.equal(result.report_development.provider_request_created, false)
    assert.deepEqual(consume(command.command_id), result)
    assert.deepEqual((await request(`/api/drafts?commandId=${command.command_id}`)).body.result, result)
    const opened = (await request("/api/reports")).body.reports.find(row => row.lineage_id === entry.lineage_id)
    assert.equal(opened.development_status, "evidence_review_required")
    assert.equal(!!opened.related_story, config.linked)
    assert.equal(opened.generation_available, false)
    const html = renderToStaticMarkup(createElement(ReportDetail, { report: opened }))
    assert.match(html, /evidence review required/)
    const repeat = reportCommand(opened)
    assert.equal((await request("/api/reports", repeat)).status, 202)
    const reused = consume(repeat.command_id)
    assert.equal(reused.report_development.reused, true)
    assert.equal(reused.report_development.item_sha256, result.report_development.item_sha256)
    }
    process.env.NODE_ENV = "production"
    assert.equal((await request("/api/reports")).status, 503)
    delete process.env.THEHEAT_LOCAL_COMMAND_URL
    assert.equal((await request("/api/reports")).status, 503)
  } finally {
    server.closeAllConnections(); await new Promise(resolve => server.close(resolve))
    globalThis.fetch = actualFetch
    for (const key of Object.keys(process.env)) if (!Object.hasOwn(saved, key)) delete process.env[key]
    Object.assign(process.env, saved)
  }
})
