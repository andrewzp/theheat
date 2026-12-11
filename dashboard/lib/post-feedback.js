import { fingerprint } from "./draft-revisions.js"
import { FeedbackError, UUID, fail, exact, object, feedbackRecord, feedbackInput, feedbackTarget, isRevision, recordInput,
  revisionFeedbackInput, revisionFeedbackSummary, revisionTarget, matchingFeedback } from "./feedback-records.js"
import { parseGistDocument } from "./lossless-gist.js"
import { postOutcomes } from "./post-outcomes.js"
import { activeRouteActivation, assertDirectGistWrite, RESULTS_FILE, routeEffective, routeRecordFromFiles } from "./gist-write-route.js"
import { completeGistInventory, inlineGistFileText, rawGistStateReference } from "./gist-state-inventory.js"

export { FeedbackError, REVISION_TAGS, feedbackRecord, feedbackInput, feedbackTarget,
  revisionFeedbackInput, revisionFeedbackSummary, revisionTarget } from "./feedback-records.js"

const PREFIX = "editorial-feedback-"
const LIMIT = 100
const READ_LIMIT = 1000

const STAGES = new Set(["configuration", "feedback_archive", "feedback_records", "production_state_metadata", "production_state_raw", "production_state_document"])
const REASONS = new Set(["missing_or_invalid", "request_failed", "http_error", "response_unreadable", "invalid_json", "invalid_document", "not_private", "missing_state_file", "invalid_raw_origin"])
const storeFailure = (stage, reason, http_status = null) => fail("feedback_store_unavailable", 503, {stage, reason, http_status})

// Server logs get only this fixed vocabulary, never provider messages, URLs,
// credentials, receipt/text data or an arbitrary Error object's properties.
export function feedbackDiagnostic(error) {
  if (!(error instanceof FeedbackError) || error.code !== "feedback_store_unavailable") return null
  const value = error.diagnostic
  if (!exact(value, ["stage", "reason", "http_status"]) || !STAGES.has(value.stage) || !REASONS.has(value.reason) ||
      (value.http_status !== null && (!Number.isInteger(value.http_status) || value.http_status < 100 || value.http_status > 599))) return null
  return {stage:value.stage, reason:value.reason, http_status:value.http_status}
}

function filename(id) { return `${PREFIX}${id}.json` }
function decodeRecord(file, name) {
  if (!file || file.truncated || typeof file.content !== "string" || Buffer.byteLength(file.content) > 8192) fail("feedback_store_unavailable")
  let record
  try { record = feedbackRecord(JSON.parse(file.content)) } catch { fail("feedback_store_unavailable") }
  if (name !== filename(record.request_id)) fail("feedback_store_unavailable")
  return record
}

async function github(path, options = {}, storage = "feedback") {
  const token = process.env.GITHUB_TOKEN, gistId = storage === "state" ? process.env.GIST_ID : process.env.THEHEAT_FEEDBACK_GIST_ID
  const stage = storage === "state" ? "production_state_metadata" : "feedback_archive"
  if (!token || !/^[a-zA-Z0-9_]+$/.test(gistId || "")) storeFailure("configuration", "missing_or_invalid")
  try {
    return await fetch(`https://api.github.com/gists/${gistId}${path}`, {
      ...options, headers:{ Accept:"application/vnd.github+json", Authorization:`token ${token}`,
        ...(options.body ? { "Content-Type":"application/json" } : {}) },
      cache:"no-store", redirect:"error", signal:AbortSignal.timeout(8000),
    })
  } catch { storeFailure(stage, "request_failed") }
}

async function boundedText(response, limit, stage, expectedBytes = null) {
  if (!response.body) storeFailure(stage, "response_unreadable")
  const reader = response.body.getReader(), chunks = []
  let size = 0, timer
  const deadline = new Promise((_, reject) => {timer = setTimeout(() => reject(new FeedbackError("feedback_store_unavailable")), 8000)})
  try {
    while (true) {
      const {done, value} = await Promise.race([reader.read(), deadline])
      if (done) break
      size += value.byteLength
      if (size > limit) fail("feedback_store_unavailable")
      chunks.push(Buffer.from(value))
    }
    if (expectedBytes !== null && size !== expectedBytes) fail("feedback_store_unavailable")
    return new TextDecoder("utf-8", {fatal:true, ignoreBOM:expectedBytes !== null}).decode(Buffer.concat(chunks))
  } catch { storeFailure(stage, "response_unreadable") }
  finally {clearTimeout(timer); void reader.cancel().catch(() => {})}
}

async function load(requestId = null) {
  const response = await github("")
  if (!response.ok) storeFailure("feedback_archive", "http_error", response.status)
  let gist
  try { gist = JSON.parse(await boundedText(response, 16 * 1024 * 1024, "feedback_archive")) }
  catch (error) { if (error instanceof FeedbackError) throw error; storeFailure("feedback_archive", "invalid_json") }
  // Opinions belong only in the separately configured secret feedback Gist. Never
  // follow raw feedback URLs or expose the provider's response/error body.
  if (!completeGistInventory(gist, process.env.THEHEAT_FEEDBACK_GIST_ID)) storeFailure("feedback_archive", "invalid_document")
  if (gist.public !== false) storeFailure("feedback_archive", "not_private")
  const names = Object.keys(gist.files).filter(name => name.startsWith(PREFIX))
  // The write threshold is admission, not a transactional ceiling. Concurrent
  // writers can cross it; keep those receipts readable. Beyond the full archive
  // read bound, an exact request ID still has a bounded recovery path.
  if (names.length > READ_LIMIT && !requestId) fail("feedback_capacity")
  const selected = names.length > READ_LIMIT ? names.filter(name => name === filename(requestId)) : names
  let records
  try { records = selected.map(name => decodeRecord(gist.files[name], name)) }
  catch { storeFailure("feedback_records", "invalid_document") }
  const stateResponse = await github("", {}, "state")
  if (!stateResponse.ok) storeFailure("production_state_metadata", "http_error", stateResponse.status)
  let stateGist
  try {stateGist = JSON.parse(await boundedText(stateResponse, 16 * 1024 * 1024, "production_state_metadata"))}
  catch (error) { if (error instanceof FeedbackError) throw error; storeFailure("production_state_metadata", "invalid_json") }
  if (!completeGistInventory(stateGist, process.env.GIST_ID)) storeFailure("production_state_metadata", "invalid_document")
  const file = stateGist.files?.["state.json"]
  if (!file) storeFailure("production_state_metadata", "missing_state_file")
  if (!object(file) || (Object.hasOwn(file, "truncated") && typeof file.truncated !== "boolean")) {
    storeFailure("production_state_metadata", "invalid_document")
  }
  let content
  if (!file.truncated) {
    content = inlineGistFileText(file, "state.json")
    if (content === null) storeFailure("production_state_metadata", "invalid_document")
  } else {
    const raw = rawGistStateReference(stateGist, file, process.env.GIST_ID)
    if (!raw) storeFailure("production_state_raw", "invalid_raw_origin")
    if (raw.bytes > 8 * 1024 * 1024) storeFailure("production_state_raw", "response_unreadable")
    let response
    try { response = await fetch(raw.url, {cache:"no-store", credentials:"omit", redirect:"error", signal:AbortSignal.timeout(8000)}) } catch { storeFailure("production_state_raw", "request_failed") }
    if (response.status !== 200) storeFailure("production_state_raw", "http_error", response.status)
    content = await boundedText(response, raw.bytes, "production_state_raw", raw.bytes)
  }
  let state
  try { state = parseGistDocument(content).value } catch { storeFailure("production_state_document", "invalid_document") }
  if (!object(state) || !Array.isArray(state.drafts)) storeFailure("production_state_document", "invalid_document")
  // P00c: the route record rides the same state read; command results live in this feedback Gist.
  return { state, records, recordCount:names.length, route:routeRecordFromFiles(stateGist.files),
    resultsFiles:Object.hasOwn(gist.files, RESULTS_FILE) ? { [RESULTS_FILE]:gist.files[RESULTS_FILE] } : {} }
}

// P00c consumer reuse: the exact store reads used by the legacy writer.
export { load as loadFeedbackStores, filename as feedbackFilename }

function currentTargets(state) {
  return state.drafts.map(d => feedbackTarget(d, state)).filter(Boolean)
    .sort((a, b) => Date.parse(b.posted_at) - Date.parse(a.posted_at))
}

export async function readPostFeedback(requestId = null) {
  if (requestId !== null && !UUID.test(requestId)) fail("invalid_feedback", 400)
  const { state, records, recordCount } = await load(requestId)
  const targets = currentTargets(state)
  const now = Date.now()
  const matches = matchingFeedback(state, records, { through:BigInt(now) * 1000n })
  const opinions = matches.filter(r => !isRevision(r)), notes = matches.filter(isRevision)
  const posts = targets.map(target => ({ target, ratings:opinions.filter(r => fingerprint(r.target) === fingerprint(target)) }))
  const revisions = state.drafts.map(d => revisionTarget(d, state)).filter(Boolean).slice(0, 200).map(target => {
    const feedback = notes.filter(r => fingerprint(r.target) === fingerprint(target))
    return { target, feedback, summary:revisionFeedbackSummary(feedback) }
  })
  // W15.6: the same two reads also give the published outcome history with this feedback joined in.
  let outcomes = null
  try { outcomes = postOutcomes(state, { now, feedbackRecords:records }) } catch { outcomes = null }
  return { posts, revisions, outcomes, remaining:Math.max(0, LIMIT - recordCount),
    request:requestId ? records.find(r => r.request_id === requestId) || null : null,
    kind:"dashboard_editorial_opinion", archive_complete:recordCount <= READ_LIMIT, independent_human_benchmark:false }
}

export function feedbackInputOf(value) { return isRevision(value) ? revisionFeedbackInput(value) : feedbackInput(value) }

// The legacy writer's exact decision on loaded stores: an identical existing record, or the new
// record to write. Shared by savePostFeedback and the P00c serialized consumer.
export function planFeedbackSave(input, { state, records, recordCount }, now = new Date()) {
  const revision = isRevision(input)
  const existing = records.find(r => r.request_id === input.request_id)
  if (existing) {
    if (fingerprint(recordInput(existing)) !== fingerprint(input)) fail("feedback_id_conflict", 409)
    return { record:existing, already_saved:true }
  }
  if (recordCount >= LIMIT) fail("feedback_capacity", 409)
  const current = revision ? state.drafts.map(d => revisionTarget(d, state)).filter(Boolean) : currentTargets(state)
  if (!current.some(target => fingerprint(target) === fingerprint(input.target))) fail("post_changed", 409)
  const record = revision
    ? { ...input, schema_version:2, kind:"dashboard_revision_feedback", category:"human_feedback", received_at:now.toISOString() }
    : { ...input, schema_version:1, kind:"dashboard_editorial_opinion", received_at:now.toISOString() }
  return { record, already_saved:false }
}

// One PATCH of the feedback Gist only (record file plus, for the consumer, its result file).
export async function patchFeedbackGist(files) {
  const result = await github("", { method:"PATCH", body:JSON.stringify({files}) })
  if (!result.ok) fail("feedback_write_uncertain")
}

export async function savePostFeedback(value, { routeSubmit } = {}) {
  const input = feedbackInputOf(value)
  const loaded = await load(input.request_id)
  const { record, already_saved } = planFeedbackSave(input, loaded)
  if (already_saved) return { record, already_saved:true }
  if (routeEffective(loaded.route) && routeSubmit) {
    // P00c v2: submission only while the variable AND the record say serialized (fail closed between).
    try { activeRouteActivation(loaded.route) } catch (error) { fail(error.code, 409) }
    return { submitted:await routeSubmit(input, loaded.route) }
  }
  // P00c: in route mode a direct writer without the serialized-group marker refuses before PATCH.
  try { assertDirectGistWrite(loaded.route) } catch (error) { fail(error.code, 409) }
  // Auxiliary immutable UUID file in the secret feedback archive only. No state.json rewrite or review/approval
  // command. Separate IDs do not overwrite one shared feedback list. Gist is
  // still not transactional; do not retry an uncertain PATCH automatically.
  try {
    const result = await github("", { method:"PATCH", body:JSON.stringify({files:{[filename(input.request_id)]:{content:JSON.stringify(record)}}}) })
    if (!result.ok) fail("feedback_write_uncertain")
    const after = await load(input.request_id)
    const saved = after.records.find(r => r.request_id === input.request_id)
    if (!saved || fingerprint(saved) !== fingerprint(record)) fail("feedback_write_uncertain")
    return {record:saved, already_saved:false}
  } catch { fail("feedback_write_uncertain") }
}
