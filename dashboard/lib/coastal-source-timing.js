import { reportTimestamp } from "./runtime-report.js"

export const COASTAL_SOURCE_HOLD_CODE = "coastal_source_review_required"

const COASTAL_SCHEMA = "noaa-coops-observed-point-v1"
const COASTAL_SIGNAL = "coastal_observed_report"
const COOPS_URL = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
const WINDOW_MS = 6 * 60 * 60 * 1000
const coastalId = value => typeof value === "string" && value.startsWith("coastal_report_")
const needSource = message => ({ status: "needs_source", blocked: true, message })

function coopsRequest(station, at, product) {
  const stamp = value => new Date(value).toISOString().slice(0, 16).replaceAll("-", "").replace("T", " ")
  const prediction = product === "predictions"
  return new URLSearchParams({ begin_date: stamp(at - (prediction ? 360000 : 0)), end_date: stamp(at),
    station, datum: "MLLW", units: "metric", time_zone: "gmt", application: "theheat_bot", format: "json",
    product, ...(prediction ? { interval: "6" } : {}) }).toString()
}

export function coastalSourceTiming(draft, now = Date.now(), scheduledAt = now) {
  const bundle = draft?.review_context?.two_bot?.bundle
  const raw = bundle?.raw_signal_dump, evidence = raw?.evidence
  const isCoastal = draft?.type === COASTAL_SIGNAL || bundle?.signal_kind === COASTAL_SIGNAL
    || raw?.report_schema === COASTAL_SCHEMA || coastalId(draft?.event_id) || coastalId(bundle?.event_id)
    || (bundle?.signal_kind !== "storm_surge"
      && (evidence?.source_url === COOPS_URL || evidence?.source_product === "noaa-coops-water-level-v1"))
  if (!isCoastal) return { status: "not_applicable", blocked: false }

  const valid = evidence?.valid_time, retrieved = evidence?.retrieved_at
  const invalid = "The saved NOAA gauge evidence is missing or inconsistent. Review and approval need a current gauge reading."
  if (draft.type !== COASTAL_SIGNAL || bundle?.signal_kind !== COASTAL_SIGNAL
      || raw?.report_schema !== COASTAL_SCHEMA || evidence?.source_url !== COOPS_URL
      || evidence?.source_product !== "noaa-coops-water-level-v1" || evidence?.evidence_type !== "observed"
      || typeof evidence.station_id !== "string" || !/^\d{7}$/.test(evidence.station_id)
      || typeof valid !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00Z$/.test(valid)
      || valid.startsWith("0000-") || Number(valid.slice(14, 16)) % 6 !== 0
      || bundle.when !== valid || evidence.prediction_valid_time !== valid
      || evidence.valid_date !== valid.slice(0, 10)
      || draft.event_id !== bundle.event_id
      || draft.event_id !== `coastal_report_${evidence.station_id}_${evidence.valid_date}`
      || typeof retrieved !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$/.test(retrieved)
      || retrieved.startsWith("0000-")) {
    return needSource(invalid)
  }
  const observedAt = reportTimestamp(valid)
  const capturedAt = reportTimestamp(retrieved) + Number(/\.\d{3}\d*[1-9]\d*Z$/.test(retrieved))
  if (!Number.isSafeInteger(now) || !Number.isSafeInteger(scheduledAt) || scheduledAt < now
      || !Number.isFinite(observedAt) || !Number.isFinite(capturedAt)
      || observedAt > capturedAt || capturedAt > now) return needSource(invalid)

  const times = Array.isArray(bundle.current_facts) ? bundle.current_facts.filter(fact => fact?.label === "valid_time_utc") : []
  if (times.length !== 1 || times[0].value !== valid
      || evidence.source_requests?.observation_query !== coopsRequest(evidence.station_id, observedAt, "water_level")
      || evidence.source_requests?.tide_comparison_query !== coopsRequest(evidence.station_id, observedAt, "predictions"))
    return needSource(invalid)

  const cutoff = observedAt + WINDOW_MS
  if (now > cutoff) return needSource("This NOAA gauge reading is outside its six-hour review window. A current gauge reading is required.")
  if (scheduledAt > cutoff) return needSource("The proposed send falls after the NOAA gauge reading’s six-hour window. Choose an earlier time.")
  // Saved time preflight only. The sender still verifies current source and checks.
  return { status: "saved_window", blocked: false, cutoff: new Date(cutoff).toISOString() }
}
