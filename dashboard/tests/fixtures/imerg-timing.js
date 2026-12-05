import { fingerprint, textHash } from "../../lib/draft-revisions.js"

const DAY = 24 * 3600000
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
const iso = time => new Date(time).toISOString().replace(".000Z", "Z")

export function withIMERGTiming(draft, endAt, { point = false } = {}) {
  const start = iso(endAt - DAY), end = iso(endAt), day = start.slice(0, 10)
  const schema = point ? "nasa-imerg-late-daily-point-v1" : "nasa-imerg-late-daily-grid-cell-v1"
  const reading = { date: day, source_product: "late", source_leg: null, event_id: `gpm_imerg_loc1-pl99999-ptaaaaaaaaaaaaaaaa_${day}` }
  const evidence = { schema, source_url: "https://gpm.nasa.gov/data/imerg",
    ...(point ? { reading } : { source_date: day, source_time_utc: start, column: 2270, row: 720,
      source_product: "late", product_version: "V07C", valid_half_hours: 48 }) }
  const event = point ? `rain_report_${reading.event_id}` : `rain_report_imerg_cell_2270_720_${day}`
  const window = { schema: "theheat.rainfall-window/v1", evidence_type: "satellite_derived",
    integration_interval_hours: 24, accumulation_start: start, accumulation_end: end }
  Object.assign(draft, { type: "satellite_precipitation_report", event_id: event,
    text: "NASA's invented grid estimate was 160 mm over the UTC day in one cell." })
  const proof = draft.review_context.two_bot
  proof.bundle = { signal_kind: draft.type, event_id: event, when: end,
    raw_signal_dump: { report_schema: schema, evidence, rainfall_window: window },
    current_facts: [
      { label: "accumulation_start", value: start }, { label: "accumulation_end", value: end },
      { label: "period_hours", value: 24 },
      { label: "source_date_utc", value: `${Number(day.slice(8))} ${MONTHS[Number(day.slice(5, 7)) - 1]}` },
    ] }
  proof.reviewed_text_sha256 = textHash(draft.text)
  proof.reviewed_bundle_sha256 = fingerprint(proof.bundle)
  return draft
}
