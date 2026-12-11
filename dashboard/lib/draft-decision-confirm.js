// The final-read re-confirmation of a review / approval / scheduling decision. Extracted
// unchanged from app/api/drafts/route.js so the legacy direct path (its confirmContext) and the
// P00c serialized consumer run byte-identical checks against the state they are about to write.
import { gistMediaCurrentness, noaaReportTiming } from "./gist-media.js"
import { observationWindowHold } from "./observation-window-hold.js"
import { claimsNOAARecord, NINO12, noaaCaptionMatches } from "./nino12-graphic.js"
import { fingerprint, reviewIsCurrent, textHash } from "./draft-revisions.js"
import { nwsSourceTiming } from "./nws-source-timing.js"
import { officialWarningValidation } from "./official-warning-validation.js"
import { nhcAdvisoryValidation } from "./nhc-advisory-validation.js"
import { dashboardEditorialPolicy } from "./editorial-policy.js"
import { dashboardAutomaticPolicy } from "./publication-control.js"
import { c3sDailyReview } from "./c3s-daily-source-timing.js"

function fail(message, status = 409, code = "revision_conflict") {
  throw Object.assign(new Error(message), { status, code })
}

export function assertObservationSourceTiming(draft, now = Date.now(), scheduledAt = now) {
  const hold = observationWindowHold(draft, now, scheduledAt)
  if (hold) fail(hold.message, 409, hold.code)
}

export function assertSavedSourceTiming(draft, action, scheduledAt, now = Date.now()) {
  if (action === "auto_approve" && claimsNOAARecord(draft)) fail("This draft type requires manual approval", 400, "manual_only")
  const timing = nwsSourceTiming(draft, now)
  if (timing.blocked) fail(timing.message, 409, "nws_source_review_required")
  assertObservationSourceTiming(draft, now, scheduledAt)
  const warning = officialWarningValidation(draft)
  if (warning.blocked) fail(warning.message, 409, "warning_source_review_required")
  const advisory = nhcAdvisoryValidation(draft)
  if (advisory.blocked) fail(advisory.message, 409, "nhc_advisory_source_review_required")
  const c3s = c3sDailyReview(draft, now)
  if (c3s.blocked) fail(c3s.message, 409, c3s.code ?? "c3s_daily_source_review_required")
  if (action === "auto_approve" && c3s.manualOnly) fail("This draft type requires manual approval", 400, "manual_only")
}

// The sender rechecks source recency before publication. This preflight also
// covers NOAA text-only drafts. Historical previews stay inspectable.
export function assertMediaCurrent(draft, now = Date.now()) {
  const timing = gistMediaCurrentness(draft, now) || noaaReportTiming(draft, now)
  if (timing) {
    const refusal = draft.media_attachment
      ? "This image cannot be approved for posting; the draft is unchanged."
      : "This draft cannot be approved for posting. No changes were saved."
    fail(`${timing.message}. ${refusal}`, 409, timing.code)
  }
}

export function assertNino12ImageReview(draft, policy) {
  if (draft.media_attachment?.kind !== NINO12) return
  if (noaaCaptionMatches(draft) && policy?.flags?.observed_weather_only === true) {
    const bundleSha = fingerprint(draft.review_context.two_bot.bundle), textSha = textHash(draft.text)
    const policySha = fingerprint(policy)
    const stable = Object.fromEntries(["event_id", "type", "tweet_date", "hot10_rows"].map(key => [key, draft[key] ?? null]))
    const history = Array.isArray(draft.revision_history) ? draft.revision_history : []
    if (history.some(row => {
      const checked = row?.review_context?.two_bot
      if (row?.review_binding?.kind !== "model" || Object.hasOwn(row, "media_attachment")
          || checked?.reviewed_policy_sha256 !== policySha || checked.reviewed_bundle_sha256 !== bundleSha
          || checked.reviewed_text_sha256 !== textSha || typeof row.text !== "string") return false
      try {
        return textHash(row.text) === textSha && fingerprint(checked.bundle) === bundleSha
          && reviewIsCurrent({ ...row, ...stable }, policy)
      } catch { return false }
    })) return
  }
  fail("The NOAA image needs passing model checks for this exact source and text under the current policy.", 409, "nino12_image_check_required")
}

export function confirmDraftDecision(latestState, { runtimeReport = null } = {}, { action, draftId, checkedPolicySha, checkedAutomaticEpoch, autoApproveAt, now = Date.now() }) {
  const latestDraft = latestState.drafts?.find(draft => draft.id === draftId)
  if (!latestDraft) fail("This draft is no longer available.", 409, "draft_not_found")
  if (action === "attach_graphic") {
    assertObservationSourceTiming(latestDraft, now)
    return
  }
  assertSavedSourceTiming(latestDraft, action, autoApproveAt === undefined ? undefined : Date.parse(autoApproveAt), now)
  if (action === "approve") assertMediaCurrent(latestDraft, now)
  const current = dashboardEditorialPolicy(latestState, { runtimeReport })
  if (!current.policy || !checkedPolicySha || current.policy_sha256 !== checkedPolicySha) {
    fail("Editorial policy changed before this decision could be saved. Refresh and review again.", 409, "editorial_policy_changed")
  }
  if (action === "review" || action === "approve") assertNino12ImageReview(latestDraft, current.policy)
  if (action === "auto_approve") {
    const publication = dashboardAutomaticPolicy(latestState, { runtimeReport })
    if (!publication.enabled || publication.epoch !== checkedAutomaticEpoch) fail(publication.reason, 409, "automatic_publication_paused")
  }
}
