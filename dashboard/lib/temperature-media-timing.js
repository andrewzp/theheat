import { reportTimestamp } from "./runtime-report.js"

export const GIST_TEMPERATURE_KIND = "gist_temperature_comparator_v1"
const DAY_MS = 24 * 60 * 60 * 1000

// Match gist_temperature_media.py: elapsed UTC calendar days, inclusive from
// zero through four. The retained source date does not specify an observation hour.
export function temperatureMediaTiming(draft, now = Date.now(), attachment = draft?.media_attachment) {
  if (attachment?.kind !== GIST_TEMPERATURE_KIND) return null
  const day = attachment.valid_date
  const sourceDay = draft?.review_context?.two_bot?.bundle?.raw_signal_dump?.evidence?.valid_date
  const midnight = typeof day === "string" && /^\d{4}-\d{2}-\d{2}$/.test(day) && !day.startsWith("0000-")
    ? reportTimestamp(`${day}T00:00:00Z`) : NaN
  if (day !== sourceDay || !Number.isFinite(midnight) || !Number.isSafeInteger(now))
    return { code: "media_source_unqualified", message: "The temperature graphic needs a verified station date" }
  const age = Math.floor(now / DAY_MS) - midnight / DAY_MS
  if (age < 0) return { code: "media_source_future", message: "The temperature graphic's station date is in the future" }
  if (age > 4) return { code: "media_source_stale", message: "The temperature graphic's station date is outside the four-day posting window" }
  return null
}
