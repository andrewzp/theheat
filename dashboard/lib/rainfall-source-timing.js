import { reportTimestamp } from "./runtime-report.js"

export const RAINFALL_SOURCE_HOLD_CODE = "rainfall_source_review_required"

const IMERG_SCHEMA = "nasa-imerg-late-daily-grid-cell-v1"
const IMERG_SIGNAL = "satellite_precipitation_report"
const POINT_SCHEMA = "nasa-imerg-late-daily-point-v1"
const SOURCE_URL = "https://gpm.nasa.gov/data/imerg"
const DAY_MS = 24 * 60 * 60 * 1000
const WINDOW_MS = 36 * 60 * 60 * 1000
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
const POINT_ID = /^gpm_imerg_loc1-pl[0-9]+-pt[a-f0-9]{16}_\d{4}-\d{2}-\d{2}$/
const isPointReadingId = value => typeof value === "string" && value.startsWith("gpm_imerg_")
const isRainfallId = value => typeof value === "string" && value.startsWith("rain_report_")
const hasRainfallSchema = value => value === IMERG_SCHEMA || value === POINT_SCHEMA
const needsSource = message => ({ status: "needs_source", blocked: true, message })

// Saved-window preflight for the Gist editor. The sender independently qualifies
// the exact source, checks the claim and rereads the provider before sending.
export function rainfallSourceTiming(draft, now = Date.now(), scheduledAt = now) {
  const bundle = draft?.review_context?.two_bot?.bundle
  const raw = bundle?.raw_signal_dump, evidence = raw?.evidence, window = raw?.rainfall_window
  const pointReading = evidence?.reading
  const applies = draft?.type === IMERG_SIGNAL || bundle?.signal_kind === IMERG_SIGNAL
    || isRainfallId(draft?.event_id) || isRainfallId(bundle?.event_id)
    || hasRainfallSchema(raw?.report_schema) || hasRainfallSchema(evidence?.schema) || isPointReadingId(pointReading?.event_id)
  if (!applies) return { status: "not_applicable", blocked: false }

  const grid = raw?.report_schema === IMERG_SCHEMA
  const day = grid ? evidence?.source_date : pointReading?.date
  const invalid = "The saved IMERG source day is missing or inconsistent. Review and approval need a current source."
  if (draft.type !== IMERG_SIGNAL || bundle?.signal_kind !== IMERG_SIGNAL
      || !hasRainfallSchema(raw?.report_schema) || raw.report_schema !== evidence?.schema
      || evidence.source_url !== SOURCE_URL || typeof day !== "string" || !/^(?!0000)\d{4}-\d{2}-\d{2}$/.test(day)
      || !isRainfallId(draft.event_id) || draft.event_id !== bundle.event_id
      || !Number.isSafeInteger(now) || !Number.isSafeInteger(scheduledAt) || scheduledAt < now) return needsSource(invalid)

  let sourceId
  if (grid && Number.isInteger(evidence.column) && evidence.column >= 0 && evidence.column < 3600
      && Number.isInteger(evidence.row) && evidence.row >= 0 && evidence.row < 1800) {
    if (evidence.source_product !== "late" || evidence.product_version !== "V07C"
        || evidence.valid_half_hours !== 48) return needsSource(invalid)
    sourceId = `rain_report_imerg_cell_${evidence.column}_${evidence.row}_${day}`
    const stamp = evidence.source_time_utc
    if (typeof stamp !== "string" || !stamp.startsWith(`${day}T`)
        || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.(?!000000)\d{6})?Z$/.test(stamp)
        || !Number.isFinite(reportTimestamp(stamp))) return needsSource(invalid)
  } else if (!grid && pointReading?.source_product === "late" && pointReading.source_leg === null
      && typeof pointReading.event_id === "string" && POINT_ID.test(pointReading.event_id)
      && pointReading.event_id.endsWith(`_${day}`)) {
    sourceId = `rain_report_${pointReading.event_id}`
  }
  const start = `${day}T00:00:00Z`
  const startAt = reportTimestamp(start)
  if (draft.event_id !== sourceId || !Number.isFinite(startAt)) return needsSource(invalid)
  const endAt = startAt + DAY_MS
  const end = new Date(endAt).toISOString().replace(".000Z", "Z")
  if (window?.schema !== "theheat.rainfall-window/v1" || window.evidence_type !== "satellite_derived"
      || window.integration_interval_hours !== 24 || window.accumulation_start !== start
      || window.accumulation_end !== end || bundle.when !== end) return needsSource(invalid)
  const displayDay = `${Number(day.slice(8))} ${MONTHS[Number(day.slice(5, 7)) - 1]}`
  const facts = Array.isArray(bundle.current_facts) ? bundle.current_facts : []
  for (const [label, expected] of Object.entries({
    accumulation_start: start, accumulation_end: end, period_hours: 24, source_date_utc: displayDay,
  })) {
    const matches = facts.filter(fact => fact?.label === label)
    if (matches.length !== 1 || matches[0].value !== expected) return needsSource(invalid)
  }

  const cutoff = endAt + WINDOW_MS
  if (now < endAt) return needsSource("The saved IMERG source day has yet to end. Review and approval need a completed day.")
  if (now > cutoff) return needsSource("This IMERG estimate is outside its 36-hour review window. Review and approval need a current source.")
  if (scheduledAt > cutoff) return needsSource("The proposed send falls after this IMERG estimate’s 36-hour window. Choose an earlier time.")
  return { status: "saved_window", blocked: false, cutoff: new Date(cutoff).toISOString() }
}
