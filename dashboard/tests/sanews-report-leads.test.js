import test from "node:test"
import assert from "node:assert/strict"
import React from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { SaNewsReportLeads, sanewsReportRows } from "../app/components/SaNewsReportLeads.js"

const lead = {
  url: "https://www.sanews.gov.za/south-africa/test-impact-report",
  item_id: "123",
  published: "2026-12-20T10:17:56+00:00",
  decision: "reported_impact_lead",
}
const run = reports => ({
  source: "sanews_storm_discovery",
  details: { evidence_role: "editorial_lead_only", reports },
})

test("recorded reports expose the publisher and publication time for editorial review", () => {
  const forecast = { ...lead, item_id: "124", url: lead.url + "-forecast", decision: "forecast_or_mixed" }
  const markup = renderToStaticMarkup(React.createElement(SaNewsReportLeads, { reports: sanewsReportRows(run([lead, forecast])) }))
  assert.match(markup, /SAnews editorial leads/)
  assert.match(markup, /Reported impacts/)
  assert.match(markup, /Forecast or mixed report/)
  assert.match(markup, /href="https:\/\/www\.sanews\.gov\.za\/south-africa\/test-impact-report"/)
  assert.match(markup, /Published 2026-12-20 10:17 UTC/)
})

test("other sources and ambiguous evidence cannot produce outbound links", () => {
  const invalid = [
    { ...lead, url: "javascript:alert(1)" },
    { ...lead, url: lead.url + "?redirect=example.com" },
    { ...lead, url: lead.url + "\n" },
    { ...lead, url: lead.url.replace(".gov.za/", ".gov.za.example/") },
    { ...lead, decision: "__proto__" },
    { ...lead, decision: ["reported_impact_lead"] },
    { ...lead, published: "unknown" },
    { ...lead, published: "2026-12-20T10:17:56" },
  ]
  for (const report of invalid) assert.deepEqual(sanewsReportRows(run([report])), [])
  assert.deepEqual(sanewsReportRows({ ...run([lead]), source: "unknown" }), [])
  assert.deepEqual(sanewsReportRows(run([lead, lead, lead, lead])), [])
})
