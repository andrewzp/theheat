import { COASTAL_SOURCE_HOLD_CODE, coastalSourceTiming } from "./coastal-source-timing.js"
import { RAINFALL_SOURCE_HOLD_CODE, rainfallSourceTiming } from "./rainfall-source-timing.js"
import { temperatureMediaTiming } from "./temperature-media-timing.js"

const sources = [
  [coastalSourceTiming, COASTAL_SOURCE_HOLD_CODE],
  [rainfallSourceTiming, RAINFALL_SOURCE_HOLD_CODE],
]

export function observationWindowHold(draft, now = Date.now(), scheduledAt = now) {
  for (const [timing, code] of sources) {
    const result = timing(draft, now, scheduledAt)
    if (result.blocked) return { ...result, code }
  }
  return null
}

export function publicationWindowHold(draft, now = Date.now()) {
  return observationWindowHold(draft, now) ?? temperatureMediaTiming(draft, now)
}
