"use client"

import React from "react"

const h = React.createElement
const REPORT_URL = /^https:\/\/www\.sanews\.gov\.za\/south-africa\/[a-z0-9]+(?:-[a-z0-9]+){0,32}$/
const ITEM_ID = /^[1-9][0-9]{0,8}$/
const UTC_STAMP = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\+00:00|Z)$/
const DECISIONS = {
  reported_impact_lead: "Reported impacts",
  forecast_or_mixed: "Forecast or mixed report",
  no_clear_observed_impact: "No clear observed impact",
}

export function sanewsReportRows(source) {
  const { details } = source ?? {}
  if (source?.source !== "sanews_storm_discovery" || details?.evidence_role !== "editorial_lead_only"
      || !Array.isArray(details.reports) || details.reports.length > 3) return []

  return details.reports.flatMap(report => {
    if (typeof report?.url !== "string" || report.url.length > 240 || report.url !== report.url.trim()
        || !REPORT_URL.test(report.url)
        || typeof report.item_id !== "string" || report.item_id !== report.item_id.trim() || !ITEM_ID.test(report.item_id)
        || typeof report.decision !== "string" || !Object.hasOwn(DECISIONS, report.decision)
        || typeof report.published !== "string" || !UTC_STAMP.test(report.published)
        || report.published !== report.published.trim() || !Number.isFinite(Date.parse(report.published))) return []
    return [{ url: report.url, item_id: report.item_id, published: report.published, label: DECISIONS[report.decision] }]
  })
}

export function SaNewsReportLeads({ reports }) {
  return h("div", { className: "inline-events" },
    h("div", { className: "inline-events-title" }, "SAnews editorial leads"),
    reports.map(report => h("div", { className: "inline-event-row", key: report.item_id },
      h("span", { className: "badge neutral" }, report.label),
      h("a", { href: report.url, target: "_blank", rel: "noopener noreferrer" }, "SAnews report ", report.item_id),
      h("time", { dateTime: report.published, className: "inline-event-meta" },
        "Published ", new Date(report.published).toISOString().slice(0, 16).replace("T", " "), " UTC"))))
}
