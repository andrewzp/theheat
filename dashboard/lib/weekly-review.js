import { feedbackRecord, feedbackTarget, isRevision, matchingFeedback, revisionFeedbackSummary } from "./feedback-records.js"
import { fingerprint, textHash } from "./draft-revisions.js"
import { summarizeUsage } from "./usage-ledger.js"
import { buildProductHealth } from "./product-health.js"
import { reportTimestamp } from "./runtime-report.js"
import { sameTypeImpressions } from "./post-age-comparison.js"
import { retainedInstant } from "./retained-timestamp.js"
import { coverageRow, sourceCheckWindow, sourceOutcome } from "./live-content-status.js"
import { rainfallRecheckContext, sourceDetailsAreCurrent } from "./source-health.js"
import { latestCollectionRun } from "./collection-history.js"
import { isSourceAttempt } from "./source-registry.js"
import { postingGapLabel } from "./format.js"

const DAY = 86400000
const object = value => value && Object.getPrototypeOf(value) === Object.prototype
const fail = () => {throw new Error("weekly_review_input_unavailable")}
function time(value) {const t=reportTimestamp(value); return Number.isFinite(t) ? t : null}
function bounded(value, max) {
  try { if (Buffer.byteLength(JSON.stringify(value)) > max) fail(); fingerprint(value) } catch {fail()}
}
function unique(rows, key) {
  const values = new Map(), conflicts = new Set()
  for (const row of rows) {
    if (values.has(row[key]) && fingerprint(values.get(row[key])) !== fingerprint(row)) conflicts.add(row[key])
    else values.set(row[key], row)
  }
  return {rows:[...values].filter(([id]) => !conflicts.has(id)).map(([,row]) => row),conflicts:conflicts.size,duplicates:rows.length-values.size}
}

const CHECK_STAGES = ["writer", "safety", "fact_check", "critic", "honesty_gate", "copy_gate", "evidence_contract"]
const OWNER_STATES = new Set(["access_expired", "access_refused"]), INPUT_STATES = new Set(["baseline_unavailable", "unqualified_input"])

// W16.1: joins retained source outcomes, stage failures, post-age samples and supplied cost reconciliation.
function weeklyEvidence(state, posts, inWindow, end, costReconciliation, retained) {
  const history = Array.isArray(state.run_history) ? state.run_history : []
  const latestRun = latestCollectionRun(history.filter(run => {
    if (!object(run)) return false
    const started = time(run.started_at)
    const finished = time(run.ended_at ?? run.started_at)
    // Legacy run receipts can lack a completion timestamp. An explicit
    // completion at or beyond the report cutoff is never visible here.
    return started !== null && finished !== null && started <= finished && finished < end
  }))
  const asOf = new Date(end).toISOString()
  const rejections = Array.isArray(state.suppressions) ? state.suppressions.slice(-200) : []
  const checkWindow = sourceCheckWindow(history, latestRun, asOf)
  const sources = Array.isArray(latestRun?.sources) ? latestRun.sources.filter(row => object(row) && isSourceAttempt(row.source)).map(row => {
    const outcome = sourceOutcome(row, rejections, {
      checkWindow,
      rainfallRecheck: rainfallRecheckContext(state, latestRun, row, asOf),
      fireReportCurrent: row.source === "fire_footprint"
        && sourceDetailsAreCurrent(state, latestRun, row, asOf, "fire_footprint",
          ["observed", "promoted", "triaged_in", "triaged_out", "writer_attempted", "drafted"]),
    })
    const coverage = coverageRow(row)
    return { source: String(row.source || "unknown"), state: outcome.state, label: outcome.label, next_action: outcome.next_action,
      detail: outcome.detail, observed: coverage.observed, promoted: coverage.promoted, drafted: coverage.drafted,
      universe_checked: coverage.universe.checked, universe_usable: coverage.universe.usable }
  }) : null
  const failures = Object.fromEntries(CHECK_STAGES.map(stage => [stage, 0]))
  let otherHolds = 0
  for (const row of Array.isArray(state.suppressions) ? state.suppressions : []) {
    if (!object(row) || !inWindow(time(row.ts))) continue
    if (Object.hasOwn(failures, row.stage)) failures[row.stage]++
    else otherHolds++
  }
  const outcomes = new Map(retained.posts.map(row => [row.tweet_id, row]))
  const postAge = posts.map(post => {
    const outcome = outcomes.get(post.tweet_id)
    const samples = outcome?.revision_status === "recorded" ? outcome.observations.filter(sample =>
      sample.kind === "sample" && sample.association === "recorded" && sample.age_status === "recorded" &&
      !sample.conflict
    ) : []
    const clockConflict = new Set(samples.map(sample => sample.platform_created_at)).size > 1
    const aged = clockConflict ? [] : samples.filter(sample => Object.values(sample.counts).some(value => value !== null))
      .sort((a, b) => a.post_age_seconds - b.post_age_seconds)
    const at = hours => aged.filter(sample => sample.post_age_seconds <= hours * 3600).at(-1) ?? null
    const pick = sample => sample === null ? null : {
      post_age_hours: Math.round(sample.post_age_seconds / 360) / 10, counts: sample.counts,
    }
    return { tweet_id: post.tweet_id, samples: aged.length, within_24h: pick(at(24)), within_72h: pick(at(72)),
      status: clockConflict ? "conflict" : aged.length ? "observed_samples" : "unavailable" }
  })
  const reconciliation = object(costReconciliation) ? {
    status: "supplied", coverage: costReconciliation.coverage ?? null, discrepancies: costReconciliation.discrepancies ?? null,
    reconciled_total_usd: Number.isFinite(costReconciliation.reconciled_total_usd) ? costReconciliation.reconciled_total_usd : null,
    unmatched_charges: costReconciliation.unmatched_charges ?? null } : { status: "unavailable", reconciled_total_usd: null }
  return { scope: "Joins of supplied retained evidence only; missing inputs stay unavailable, never zero.",
    source_outcomes: sources === null ? { status: "unavailable", rows: null } : { status: "latest_retained_run", started_at: latestRun.started_at ?? null, rows: sources },
    stage_failures: { counts: failures, other_holds: otherHolds, scope: "Suppressions timestamped inside the window; one row per recorded kill, not unique events." },
    post_age_outcomes: { posts: postAge, metrics_available: postAge.some(row => row.status === "observed_samples"),
      same_type_impressions: sameTypeImpressions(posts.map(post => outcomes.get(post.tweet_id)), end),
      scope: "Latest validated sample at or before each post age and before the report cutoff. Unavailable metrics are not zero reach." },
    cost_reconciliation: reconciliation }
}

// W16.2: one specific supported issue, its evidence, impact and a bounded proposed change. Never applied.
function improvementSelection(evidence, posts) {
  const rows = evidence.source_outcomes.rows || []
  const owner = rows.filter(row => OWNER_STATES.has(row.state))
  if (owner.length) return { kind: "owner_action", issue: owner.map(row => `${row.source}: ${row.label}`).join("; "),
    evidence: owner.map(row => ({ source: row.source, state: row.state, detail: row.detail })),
    impact: "These sources supply nothing until the owner restores access.", proposed_change: owner[0].next_action }
  const input = rows.filter(row => INPUT_STATES.has(row.state))
  if (input.length) return { kind: "source_uncertainty", issue: input.map(row => `${row.source}: ${row.label}`).join("; "),
    evidence: input.map(row => ({ source: row.source, state: row.state, observed: row.observed })),
    impact: "Qualified comparison inputs are missing, so these candidates hold before writing.", proposed_change: input[0].next_action }
  const [stage, count] = Object.entries(evidence.stage_failures.counts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0]
  if (count >= 3) return { kind: "local_repair", issue: `${count} candidates were rejected at ${stage} this week.`,
    evidence: [{ stage, count, posts_delivered: posts.length }],
    impact: "Paid writer attempts end without a draft.",
    proposed_change: `Inspect the ${stage} rejection reasons on the retained suppressions and repair the specific brief, qualifier or source contract that fails; no prompt, model, flag or budget change follows automatically.` }
  return { kind: "none", issue: null, evidence: [], impact: null,
    proposed_change: "No supported issue in the supplied evidence; do not force an experiment." }
}

// W15.6: supplied correction candidates (theheat_evaluation.py correction-candidates) are listed for review only.
function correctionSummary(report) {
  if (!object(report) || !Array.isArray(report.candidates)) return { status: "not_supplied" }
  const candidates = report.candidates.filter(c => object(c) && c.automatic_correction === false && c.deletion === false)
  return { status: "supplied", review_only: true, candidates: candidates.length,
    posts: [...new Set(candidates.map(c => String(c.tweet_id)))].sort(), kinds: [...new Set(candidates.map(c => String(c.kind)))].sort(),
    incomplete: Array.isArray(report.incomplete) ? report.incomplete.length : 0 }
}

export function buildWeeklyReview({state, feedbackRecords = null, asOf, costReconciliation = null, correctionReport = null}) {
  const end = time(asOf)
  if (!object(state) || !Array.isArray(state.drafts) || state.drafts.length > 1024 || end === null ||
      (feedbackRecords !== null && (!Array.isArray(feedbackRecords) || feedbackRecords.length > 1000))) fail()
  bounded(state,8*1024*1024);if(feedbackRecords!==null)bounded(feedbackRecords,8*1024*1024)
  const start=end-7*DAY, inWindow=t => t !== null && t >= start && t < end
  const health = buildProductHealth(state, { now: end, strictObservationCutoff: true })
  const disputed = new Set(health.post_outcomes.posts.filter(row => row.receipt_identity_conflict).map(row => row.tweet_id))
  const issues={receipt_inventory_unavailable:object(state.publish_ledger)?0:1,invalid_draft_rows:0,duplicate_draft_ids:0,conflicting_draft_ids:0,unqualified_receipt_rows:0,
    undated_or_future_receipts:0,ambiguous_tweet_ids:0,conflicting_receipt_ids:disputed.size,
    invalid_opinions:0,duplicate_opinion_ids:0,conflicting_opinion_ids:0,stale_opinion_targets:0,undated_or_future_opinions:0,opinions_before_post:0}
  const suppliedDrafts=state.drafts.filter(d => {const valid=object(d)&&typeof d.id==="string"&&!!d.id;if(!valid)issues.invalid_draft_rows++;return valid})
  const deduped=unique(suppliedDrafts,"id");issues.duplicate_draft_ids=deduped.duplicates;issues.conflicting_draft_ids=deduped.conflicts
  const allTargets=[]
  for(const draft of deduped.rows){
    if(draft.status!=="posted"&&!draft.tweet_id)continue
    const target=feedbackTarget(draft,state)
    if(!target){issues.unqualified_receipt_rows++;continue}
    if(time(target.posted_at)===null||time(target.posted_at)>=end){issues.undated_or_future_receipts++;continue}
    allTargets.push({target,draft})
  }
  const claims=new Map()
  for(const draft of suppliedDrafts)if(typeof draft.tweet_id==="string"&&/^[0-9]{1,30}$/.test(draft.tweet_id)){
    if(!claims.has(draft.tweet_id))claims.set(draft.tweet_id,new Set());claims.get(draft.tweet_id).add(draft.id)
  }
  issues.ambiguous_tweet_ids=[...claims.values()].filter(ids=>ids.size>1).length
  const targets=allTargets.filter(({target})=>claims.get(target.tweet_id)?.size===1 && !disputed.has(target.tweet_id))
  const weekly=targets.filter(({target})=>inWindow(time(target.posted_at)))
  const targetMap=new Map(targets.map(({target})=>[fingerprint(target),target]))
  // W15.3 revision feedback is a separate human-feedback category, never a punch/clarity/economy opinion.
  const revisionRows=(feedbackRecords||[]).filter(row=>object(row)&&row.kind==="dashboard_revision_feedback")
  const opinionRows=(feedbackRecords||[]).filter(row=>object(row)&&typeof row.request_id==="string"&&row.kind!=="dashboard_revision_feedback")
  issues.invalid_opinions=(feedbackRecords||[]).length-opinionRows.length-revisionRows.length
  for(const row of revisionRows){try{feedbackRecord(row)}catch{issues.invalid_opinions++}}
  const feedbackCutoff = BigInt(end) * 1000n - 1n
  const matchedFeedback = matchingFeedback(state, feedbackRecords || [], {
    through:feedbackCutoff, since:BigInt(start) * 1000n,
  })
  const revisionValid = matchedFeedback.filter(isRevision)
  const matchingOpinions = new Set(matchedFeedback.filter(row => !isRevision(row)).map(row => row.request_id))
  const opinions=unique(opinionRows,"request_id");issues.duplicate_opinion_ids=opinions.duplicates;issues.conflicting_opinion_ids=opinions.conflicts
  const validOpinions=[]
  for(const row of opinions.rows){try{validOpinions.push(feedbackRecord(row))}catch{issues.invalid_opinions++}}
  const selected=[]
  for(const row of validOpinions){
    const received = retainedInstant(row.received_at, feedbackCutoff)
    if(!received){issues.undated_or_future_opinions++;continue}
    if(!retainedInstant(row.target.posted_at, received.microseconds)){issues.opinions_before_post++;continue}
    if(!targetMap.has(fingerprint(row.target))){issues.stale_opinion_targets++;continue}
    if(matchingOpinions.has(row.request_id))selected.push({ row, at: received.microseconds })
  }
  selected.sort((a, b) => Number(b.at - a.at) || b.row.request_id.localeCompare(a.row.request_id))
  const latest=new Map();for(const {row} of selected)if(!latest.has(row.target.tweet_id))latest.set(row.target.tweet_id,row)
  const posts=weekly.map(({target,draft})=>{
    const opinion=latest.get(target.tweet_id)
    return {draft_id_sha256:textHash(target.draft_id),tweet_id:target.tweet_id,posted_at:target.posted_at,
      text_sha256:target.text_sha256,evidence_sha256:target.evidence_sha256,characters:[...target.text].length,
      authorship:draft.manual_override===true?"manual_or_edited":"unverified",
      editorial_opinion:opinion?{request_id:opinion.request_id,received_at:opinion.received_at,punch:opinion.punch,clarity:opinion.clarity,economy:opinion.economy,
        note_present:!!opinion.note.trim(),note_sha256:textHash(opinion.note)}:null}
  }).sort((a,b)=>Date.parse(b.posted_at)-Date.parse(a.posted_at)||a.tweet_id.localeCompare(b.tweet_id))
  const lengths=posts.map(p=>p.characters).sort((a,b)=>a-b),n=lengths.length
  const cost=summarizeUsage(state,{now:end})
  const costKeys=["coverage","pricing_coverage","known_cost_usd","legacy_estimate_usd","recorded_estimate_usd","recorded_calls","priced_calls","unpriced_calls","missing_usage_calls","legacy_calls","inconsistent_rows","excluded_rows"]
  const evidence=weeklyEvidence(state,posts,inWindow,end,costReconciliation,health.post_outcomes)
  const report={schema_version:1,kind:"weekly_retained_outcome_review",reader_contract:"retained_weekly_v1",as_of:new Date(end).toISOString(),
    evidence,corrections:correctionSummary(correctionReport),improvement:{...improvementSelection(evidence,posts),automatic_changes:false,publication_authorized:false},
    window:{start:new Date(start).toISOString(),end:new Date(end).toISOString(),end_exclusive:true,hours:168},
    input_semantic_sha256:{state:fingerprint(state),feedback:feedbackRecords===null?null:fingerprint(feedbackRecords)},
    delivery:{scope:"Exact matching current draft and confirmed ledger receipts in supplied state; not independent public-page verification or complete account history.",
      inventory_status:issues.receipt_inventory_unavailable?"unavailable":
        ["invalid_draft_rows","duplicate_draft_ids","conflicting_draft_ids","unqualified_receipt_rows","undated_or_future_receipts","ambiguous_tweet_ids","conflicting_receipt_ids"].some(k=>issues[k]>0)?"partial":"retained_only",
      complete_account_inventory:false,all_account_post_count:null,count:posts.length,posts},
    copy:{scope:"Descriptive lengths of qualifying retained posts; brevity is not quality or factual correctness.",count:n,min_characters:n?lengths[0]:null,max_characters:n?lengths[n-1]:null,
      median_characters:n?(lengths[Math.floor((n-1)/2)]+lengths[Math.floor(n/2)])/2:null,
      manual_or_edited:posts.filter(p=>p.authorship==="manual_or_edited").length,verified_model_authorship:null,unverified_authorship:posts.filter(p=>p.authorship==="unverified").length},
    revision_feedback:feedbackRecords===null?{status:"unavailable"}:
      {...revisionFeedbackSummary(revisionValid),note:"Human feedback matched to exact retained revisions and received within the review week."},
    editorial_feedback:{status:feedbackRecords===null?"unavailable":"supplied_records_only",records_in_window:feedbackRecords===null?null:selected.length,
      posts_with_latest_opinion:feedbackRecords===null?null:latest.size,
      new_weekly_posts_with_opinion:feedbackRecords===null?null:posts.filter(p=>p.editorial_opinion!==null).length,
      older_posts_with_opinion:feedbackRecords===null?null:latest.size-posts.filter(p=>p.editorial_opinion!==null).length,
      scope:"Opinion timestamps use the review window; opinions on older posts have a separate denominator from new deliveries.",repeated_saves_not_independent_raters:true,
      unblinded:true,independent_human_benchmark:false,preference_result:null},
    cost_context:{...Object.fromEntries(costKeys.map(k=>[k,cost[k]])),period:"month_to_date_daily_buckets_not_weekly_total",month:new Date(end).toISOString().slice(0,7),
      scope:"Retained daily-bucket estimates; intra-day alignment and complete account charging are unknown. Historical prices are not refreshed.",
      weekly_total_usd:null,all_in_total_usd:null,provider_invoice_usd:null,cost_per_post_usd:null,budget_enforced:false},
    operational_context:{scope:"Existing retained projections retain their own windows; not a complete weekly census or health certificate.",
      publication_cadence:{target_per_day:health.publication_cadence.target_per_day,
        target_max_per_day:health.publication_cadence.target_max_per_day,
        completed_utc_days:health.publication_cadence.completed_utc_days,
        spacing:health.publication_cadence.spacing},
      milestones:Object.fromEntries(Object.entries(health.milestones).map(([k,v])=>[k,{status:v.status,at:v.at,age_hours:v.age_hours}])),
      queue:Object.fromEntries(["status","waiting_count","pending_count","approved_count","unresolved_publish_count","oldest_waiting_at","unknown_age_count"].map(k=>[k,health.queue[k]])),
      writer_retained_status:health.writer.status,last_writer_response_day:health.writer.last_recorded_call_day,
      last_recorded_failure:health.writer.last_failure?{at:health.writer.last_failure.at,stage:health.writer.last_failure.stage}:null,
      writer_access:"unverified",engagement_status:health.metrics.status,engagement_lift:null},
    exclusions:issues,
    decision:{promotion:"HOLD",automatic_changes:false,paid_experiment_performed:false,publication_authorized:false,
      reasons:["No qualified blinded model-copy comparison is supplied.","Unblinded editorial opinions and short manual posts do not establish model improvement.","Global opportunity recall and scientific truth are not measured here.","Weekly all-in cost and provider invoice remain unavailable. Saved impressions give descriptive reach only."],
      next_step:"Use actual editorial feedback to prepare one evidence-qualified bounded experiment; keep current source, budget, approval and pause controls. Do not reopen closed experiments."}}
  return {...report,report_id:fingerprint(report)}
}

function completedDayTable(cadence) {
  if (!cadence?.completed_utc_days?.length) return ""
  const targetLabel = cadence.target_max_per_day == null ? cadence.target_per_day
    : `${cadence.target_per_day}–${cadence.target_max_per_day}`
  const byDate = new Map((cadence.spacing?.completed_utc_days || []).map(row => [row.date_utc, row]))
  const rows = cadence.completed_utc_days.map(day => {
    const recorded = day.status === "recorded" ? String(day.minimum_count)
      : day.minimum_count > 0 ? `At least ${day.minimum_count}` : "Unknown"
    const target = day.target_met === null ? "Unknown" : day.target_met ? "Yes" : "No"
    return `| ${day.date_utc} | ${recorded} | ${target} | ${postingGapLabel(byDate.get(day.date_utc)) ?? "Unknown"} |`
  })
  return "## Completed UTC days\n\n" +
    "Dates use the platform creation time when supported and the saved confirmation time otherwise. The current UTC day is excluded.\n\n" +
    "A gap across midnight belongs to the day of the later post.\n\n" +
    `| UTC day | Recorded X posts | Within ${targetLabel} posts | Closest recorded gap |\n| --- | --- | --- | --- |\n${rows.join("\n")}\n\n`
}

function impressionComparisonTable(comparison) {
  if (!comparison?.known_story_type_posts) return ""
  const rows = comparison.windows.flatMap(window => window.rows.map(row => {
    const samples = row.closest_pair?.samples.map(sample =>
      `${sample.impressions} at ${(sample.post_age_seconds / 3600).toFixed(2)} h`).join(" · ") ?? "Unavailable"
    return `| ${row.story_type.replaceAll("_", " ")} | ${window.start_hours}–${window.end_hours} h | ${row.posts_with_samples}/${row.receipt_posts} | ${samples} |`
  }))
  return `### Same-type impressions at comparable ages\n\n${comparison.scope}\n\n` +
    `| Story type | Age band | Posts with samples | Closest pair within one hour |\n| --- | --- | --- | --- |\n${rows.join("\n")}\n\n`
}

export function weeklyReviewMarkdown(report){
  const sourceRows = report.evidence.source_outcomes.rows
  const show=v=>v===null||v===undefined?"Unknown":String(v)
  return `# TheHeat retained weekly outcome review\n\n${report.window.start} to ${report.window.end} (end exclusive).\n\n`+
    `| Retained outcome | Result |\n| --- | --- |\n| Exact receipt-bound posts | ${report.delivery.count} |\n| Median characters (descriptive only) | ${show(report.copy.median_characters)} |\n| Manual or edited posts | ${report.copy.manual_or_edited} |\n| Verified model authorship | ${show(report.copy.verified_model_authorship)} |\n| Explicit opinions in supplied window | ${show(report.editorial_feedback.records_in_window)} |\n| Feedback availability | ${report.editorial_feedback.status} |\n| Comparable engagement lift | Unknown |\n| Weekly all-in cost and cost per post | Unknown |\n\n`+
    completedDayTable(report.operational_context?.publication_cadence)+
    `Cost context is a separate month-to-date retained estimate (${report.cost_context.month}), not a weekly bill. Known priced subtotal: ${show(report.cost_context.known_cost_usd)} USD; unpriced responses: ${show(report.cost_context.unpriced_calls)}. Provider invoice and complete monthly cap are unverified.\n\n`+
    (report.corrections?.status === "supplied" ? `Correction candidates for editor review (none applied): ${report.corrections.candidates} across ${report.corrections.posts.length} post(s); ${report.corrections.incomplete} supplied discrepancy record(s) still need evidence.\n\n` : "")+
    `Improvement focus (${report.improvement.kind}): ${report.improvement.issue ?? "none supported"}. ${report.improvement.proposed_change}\n\n`+
    `${sourceRows ? `Latest retained collection has ${sourceRows.length} source rows.` : "Retained collection source evidence is unavailable."} Post-age metrics are ${report.evidence.post_age_outcomes.metrics_available ? "partly available" : "unavailable"}, with cost reconciliation ${report.evidence.cost_reconciliation.status}.\n\n`+
    impressionComparisonTable(report.evidence.post_age_outcomes.same_type_impressions)+
    `Promotion: **HOLD**. ${report.decision.reasons.join(" ")}\n\n${report.decision.next_step}\n\n`+
    `Missing telemetry is unknown, not zero. Saved receipts are not independent public-page verification; retained history is incomplete. No raw tweet or note text is reproduced. Report ${report.report_id}.\n`
}
