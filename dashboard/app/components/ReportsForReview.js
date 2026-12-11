"use client"
import { createElement as h, useCallback, useEffect, useState } from "react"
import { clearCommandReference, commandRequestSHA, readCommandReference, recoveryKey,
  saveCommandReference, withCommandReference } from "../../lib/local-command-recovery.js"
import { retainedInstant } from "../../lib/retained-timestamp.js"

const reportClockLimit = BigInt(Number.MAX_SAFE_INTEGER) * 1000n
const expiredReviewMessage = "The source review window has ended. Recheck the source before opening a current review."

function reportRecoveryKey(subject) {
  const key = recoveryKey(window.location.origin, subject)
  return key && `${key}:reports`
}

function reportStorage() {
  try { return window.sessionStorage } catch { return null }
}

function reportsMessage(reports) {
  return reports.length ? "Review a report’s evidence, even when there is no sensor alert." : "No retained reports are configured."
}

export function reportOptionLabels(reports) {
  const labels = reports.map(report => {
    const places = new Set((report.claims || []).flatMap(claim => {
      const geography = claim.geography
      const place = typeof geography?.reported_scope === "string" ? geography.reported_scope.trim() : ""
      return place && geography.role !== "meeting_location" ? [place] : []
    }))
    const [place] = places.size === 1 ? places : []
    return [place !== report.source_label && place, report.source_label, report.development_status.replaceAll("_", " ")]
      .filter(Boolean).join(" · ")
  })
  return labels.map((label, index) => labels.indexOf(label) === labels.lastIndexOf(label)
    ? label : `${label} · ${reports[index].lineage_id}`)
}

export function reportCommand(report, now = new Date()) {
  return { command_id: crypto.randomUUID(), action: "open_report_evidence", targets: [],
    requested_at: now.toISOString(), expires_at: new Date(now.getTime() + 3600000).toISOString(),
    payload: Object.fromEntries(["lineage_id", "report_sha256", "expected_policy_sha256", "episode_reference"].map(key => [key, report[key]])) }
}

function reportSourceHref(value) {
  if (typeof value !== "string" || value.length > 2048) return null
  try {
    const url = new URL(value)
    return url.protocol === "https:" && url.hostname && !url.username && !url.password && !url.hash ? url.href : null
  } catch {
    return null
  }
}

function reportedAmount(quantity) {
  if (quantity == null) return null
  const operator = quantity.operator === "reported" ? "" : quantity.operator.replaceAll("_", " ") + " "
  const scope = quantity.scope === "unknown" ? "scope unknown" : quantity.scope.replaceAll("_", " ")
  return `${operator}${quantity.value} ${quantity.unit} (${scope})`
}

function reportTime(value) {
  if (!value?.original) return "Unknown"
  if (value.precision === "calendar") {
    const date = value.date
    if (typeof date !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(date) ||
        !retainedInstant(`${date}T00:00:00Z`, reportClockLimit))
      return `${value.original} · date only`
    return [date !== value.original && `${value.original} · `,
      h("time", { key: "date", dateTime: date }, date), " · date only"]
  }
  if (value.precision === "unknown") return `${value.original} · exact time unverified`
  if (value.precision !== "instant" || typeof value.utc !== "string" || !value.utc.endsWith("Z") ||
      !retainedInstant(value.utc, reportClockLimit)) return value.original
  const utcLabel = value.utc.replace("T", " ").replace(/(?:\.0+)?Z$/, " UTC")
  if (value.original === value.utc || value.original === utcLabel) return value.original
  return [value.original, " · ", h("time", { key: "utc", dateTime: value.utc }, utcLabel)]
}

export function ReportDetail({ report }) {
  const sourceHref = reportSourceHref(report.source_url)
  return h("div", null,
    sourceHref && h("p", null, h("a", { href: sourceHref, target: "_blank", rel: "noreferrer noopener" },
      `${report.source_label || "Open source report"} (opens in a new tab)`)),
    !sourceHref && report.source_label && h("p", null, report.source_label),
    report.lineage_id && report.report_sha256 && h("details", null,
      h("summary", null, "Report identity"),
      h("dl", null,
        h("dt", null, "Lineage"), h("dd", null, h("code", { style: { overflowWrap: "anywhere" } }, report.lineage_id)),
        h("dt", null, "Saved revision"), h("dd", null, h("code", { style: { overflowWrap: "anywhere" } }, report.report_sha256)))),
    h("p", null, report.development_status === "evidence_review_expired" ? expiredReviewMessage
      : "Reported claims — evidence review required. Opening a report does not request a draft."),
    report.review_until && h("p", null, "Source recheck due ",
      h("time", { dateTime: report.review_until }, report.review_until.replace("T", " ").replace(/Z$/, " UTC"))),
    report.related_story && h("p", null, "This report refers to a current story’s source identity. Its claims have not been added to the draft evidence."),
    ...(report.claims || []).map(claim => h("article", { key: claim.claim_id, style: { marginTop: 16 } },
      h("h3", null, claim.summary),
      h("p", { className: "runtime-note" }, `${claim.kind.replaceAll("_", " ")} · attributed to ${claim.attribution}`),
      h("details", null, h("summary", null, "Original source wording"),
        ...(claim.excerpts || []).map((entry, index) => {
          const href = reportSourceHref(report.excerpt_sources?.[entry.artifact_id])
          return h("div", { key: index },
            h("blockquote", null, entry.text),
            href && h("p", null, h("a", { href, target: "_blank", rel: "noreferrer noopener" },
              "Open source for this excerpt (new tab)")))
        })),
      h("p", null, `Original language: ${claim.original_language}.`),
      claim.translation?.text && h("p", null, `Translation (${claim.translation.status.replaceAll("_", " ")}): ${claim.translation.text}`),
      h("dl", null,
        claim.geography?.reported_scope && [
          h("dt", { key: "scope-label" }, "Reported scope"),
          h("dd", { key: "scope" }, claim.geography.reported_scope),
        ],
        claim.quantity && [
          h("dt", { key: "amount-label" }, "Reported amount"),
          h("dd", { key: "amount" }, reportedAmount(claim.quantity)),
        ],
        claim.times?.issued_at?.original && [
          h("dt", { key: "issued-label" }, "Issued at"),
          h("dd", { key: "issued" }, reportTime(claim.times.issued_at)),
        ],
        ...Object.entries({event_start: "Event start", event_end: "Event end", published_at: "Report published", as_of: "Data as of"}).flatMap(([key, label]) => [
          h("dt", { key: `${key}-label` }, label), h("dd", { key }, reportTime(claim.times?.[key]))]),
        ...Object.entries({valid_from: "Valid from", valid_until: "Valid until"}).flatMap(([key, label]) => claim.times?.[key]?.original ? [
          h("dt", { key: `${key}-label` }, label), h("dd", { key }, reportTime(claim.times[key]))] : [])),
      h("p", null, `Still needed: ${(claim.holds || []).map(value => value.replaceAll("_", " ")).join("; ") || "Claim qualification"}`))))
}

function sameReportInput(report, requested) {
  const current = report.episode_reference
  const previous = requested.episode_reference
  const sameEpisode = (current === null && previous === null) || (current && previous &&
    current.episode_id === previous.episode_id && current.revision_sha256 === previous.revision_sha256 &&
    current.claim_id === previous.claim_id)
  return report.report_sha256 === requested.report_sha256 &&
    report.expected_policy_sha256 === requested.expected_policy_sha256 && sameEpisode
}

export async function reportReadback(command, status, operatorSubject) {
  const mismatch = () => new Error("The report result does not match this operator's request. Refresh to check it again.")
  if (!operatorSubject || status.receipt?.command_id !== command.command_id ||
      status.submission_reference?.original_action !== command.action ||
      status.submission_reference?.request_sha256 !== await commandRequestSHA(command)) throw mismatch()
  const result = status.result
  if (status.status === "pending" && !result) return null
  if (status.status !== "completed" || result?.command_id !== command.command_id ||
      result.actor_subject !== operatorSubject || !["applied", "rejected"].includes(result.status)) throw mismatch()
  const item = result.report_development
  if (result.status === "applied" && (item?.lineage_id !== command.payload.lineage_id ||
      item.report_sha256 !== command.payload.report_sha256 || !/^[a-f0-9]{64}$/.test(item.item_sha256))) throw mismatch()
  return result
}

export default function ReportsForReview({ readOnly = false, operatorSubject = "", selectedLineage = "", onSelectionConsumed }) {
  const [reports, setReports] = useState([])
  const [selected, setSelected] = useState("")
  const [pending, setPending] = useState(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState("Loading retained reports…")
  const load = useCallback(async () => {
    const res = await fetch("/api/reports", { cache: "no-store" })
    const data = await res.json()
    if (!res.ok) throw new Error(data.error || "Retained reports are unavailable.")
    if (!Array.isArray(data.reports)) throw new Error("Retained reports could not be read.")
    setReports(data.reports)
    return data.reports
  }, [])
  useEffect(() => {
    const saved = readCommandReference(reportStorage(), reportRecoveryKey(operatorSubject))
    const restored = saved?.original_action === "open_report_evidence" && saved.action === "open_report_evidence"
    if (restored) {
      setPending({ ...saved, accepted: true, result: null })
      setSelected(saved.draftId)
    }
    load().then(rows => setMessage(restored ? "Previous evidence request restored. Refresh to check its result." : reportsMessage(rows)))
      .catch(error => setMessage(error.message))
  }, [load, operatorSubject])
  useEffect(() => {
    if (selectedLineage && !busy && !pending && reports.some(row => row.lineage_id === selectedLineage)) {
      setSelected(selectedLineage)
      onSelectionConsumed?.()
    }
  }, [selectedLineage, reports, busy, pending, onSelectionConsumed])
  const report = reports.find(row => row.lineage_id === selected)
  const optionLabels = reportOptionLabels(reports)
  const canOpenReport = report && !["unavailable", "evidence_review_expired"].includes(report.development_status)
  async function open() {
    if (busy || readOnly || !operatorSubject || pending?.result || pending && !pending.command.payload ||
        !pending && !canOpenReport) return
    const command = pending?.command || reportCommand(report)
    setBusy(true)
    try {
      const reference = await withCommandReference({ ...pending, command, result: null, action: command.action,
        draftId: command.payload.lineage_id })
      setPending(reference)
      const res = await fetch("/api/reports", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(command) })
      const result = await res.json()
      if (!res.ok) {
        if (!reference.accepted && [400, 401, 403, 409, 413, 415, 422].includes(res.status)) setPending(null)
        throw new Error(result.error || "Status is unknown. Retry the same request.")
      }
      if (res.status !== 202 || result.receipt?.command_id !== command.command_id) {
        throw new Error("The acceptance receipt does not match this request. Refresh to check its result.")
      }
      setPending({ ...reference, accepted: true })
      const saved = saveCommandReference(reportStorage(), reportRecoveryKey(operatorSubject), reference)
      setMessage(saved ? "Request accepted. Refresh to see the evidence-review item."
        : "Request accepted. Keep this tab open to check its result.")
    } catch (error) { setMessage(error.message) }
    finally { setBusy(false) }
  }
  async function refresh() {
    if (busy) return
    setBusy(true)
    try {
      if (!pending) {
        setMessage(reportsMessage(await load()))
        return
      }
      let { command } = pending
      let result = pending.result
      if (!result) {
        const res = await fetch(`/api/drafts?commandId=${command.command_id}`, { cache: "no-store" })
        const status = await res.json()
        if (!res.ok) throw new Error(status.error || "Status is unavailable. Keep this request for retry.")
        if (!command.payload) {
          const recovered = status.recoverable_command
          if (recovered?.command_id !== command.command_id || recovered.action !== pending.original_action ||
              recovered.payload?.lineage_id !== pending.draftId ||
              await commandRequestSHA(recovered) !== pending.request_sha256) {
            throw new Error("The restored request does not match the saved reference.")
          }
          command = recovered
        }
        result = await reportReadback(command, status, operatorSubject)
        setPending({ ...pending, command, result })
        if (result === null) {
          setMessage("Accepted. Waiting for evidence review to open.")
          return
        }
      }

      const requested = command.payload
      const current = (await load()).find(row => row.lineage_id === requested.lineage_id)
      if (result.status === "rejected") {
        setMessage(result.message || "The report request was declined. Review the latest evidence.")
      } else if (current?.development_status === "unavailable") {
        throw new Error("The current report is unavailable. Refresh to confirm the review.")
      } else if (!current) {
        setMessage("This report is no longer listed for review.")
      } else if (current.development_status === "evidence_review_expired") {
        setMessage(expiredReviewMessage)
      } else if (!sameReportInput(current, requested) || current.development_status === "evidence_changed_refresh_required") {
        setMessage("This report has changed. Open the current evidence to review it.")
      } else {
        const review = current.development
        if (review?.current !== true || !/^[a-f0-9]{64}$/.test(review.item_sha256)) {
          throw new Error("The current review could not be confirmed. Refresh to check it again.")
        }
        setMessage(review.item_sha256 === result.report_development.item_sha256
          ? "Evidence review is open for this revision."
          : "This report’s review has changed. Open the current evidence to review it.")
      }
      clearCommandReference(reportStorage(), reportRecoveryKey(operatorSubject))
      setPending(null)
    } catch (error) { setMessage(error.message) }
    finally { setBusy(false) }
  }
  return h("section", { className: "card full", "aria-labelledby": "reports-review-title", style: { marginTop: 16 } },
    h("h2", { id: "reports-review-title" }, "Reports needing evidence"),
    h("p", { className: "runtime-note" }, "Review source reports, forecasts and impact claims in their original scope."),
    h("label", { htmlFor: "report-choice" }, "Retained report"),
    h("select", { id: "report-choice", value: selected, onChange: e => setSelected(e.target.value), disabled: busy || !!pending,
      style: { width: "100%", maxWidth: "100%", minHeight: 44 } },
      h("option", { value: "" }, "Choose a report"), ...reports.map((row, index) =>
        h("option", { key: row.lineage_id, value: row.lineage_id }, optionLabels[index]))),
    report && h(ReportDetail, { report }),
    h("div", { className: "preview-actions" },
      h("button", { type: "button", className: "btn", style: { minHeight: 44 }, onClick: open,
        disabled: busy || readOnly || !operatorSubject || !!pending?.result || pending && !pending.command.payload ||
          !pending && !canOpenReport },
        pending && (!pending.command.payload || pending.result) ? "Awaiting report readback" : pending ? "Retry same request" : "Open evidence"),
      h("button", { type: "button", className: "btn", style: { minHeight: 44 }, onClick: refresh, disabled: busy }, "Refresh")),
    h("p", { role: "status", "aria-live": "polite" }, message))
}
