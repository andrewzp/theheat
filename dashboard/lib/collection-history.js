import { isSourceAttempt, sourceContract } from "./source-registry.js"
import { retainedInstant } from "./retained-timestamp.js"

export const ALERT_RUN_MODES = new Set(["alerts", "both"])
export const SAVED_RUN_MODES = new Set([
  ...ALERT_RUN_MODES, "leaderboard", "manual_tweet", "auto_publish_due", "observed_report", "metar_report",
])
const COLLECTION_MODES = new Set([...ALERT_RUN_MODES, "leaderboard"])

export function retainedCollectionInstant(value, latest = BigInt(Number.MAX_SAFE_INTEGER) * 1000n) {
  // Keep the same timestamp form as the Python catch-up reader.
  if (typeof value !== "string" || value.trim() !== value || value.endsWith("-00:00")) return null
  const clock = retainedInstant(value, latest)
  return clock && /^\d{4}-/.test(clock.iso) && !clock.iso.startsWith("0000-") ? clock : null
}

// Same evidence rule as scripts/alerts_lane_catchup.py. These fields may be
// absent in older receipts. A present noncollection marker must be consistent.
export function collectionMarker(run) {
  if (Object.hasOwn(run, "retention_conflict") && run.retention_conflict !== false) return "conflict"
  const flags = ["configuration_only", "collection_paused"]
  if (flags.some(key => Object.hasOwn(run, key) && typeof run[key] !== "boolean")) return "conflict"
  if (!flags.some(key => run[key] === true)) return "actual"
  const rows = ["sources", "late_source_evidence"]
  const counts = ["source_count", "failure_count", "drafted_count"]
  if (rows.some(key => Object.hasOwn(run, key) && (!Array.isArray(run[key]) || run[key].length))
      || counts.some(key => Object.hasOwn(run, key) && run[key] !== 0)) return "conflict"
  return "skipped"
}

export function latestCollectionRun(history) {
  // Saved history is newest first. A legacy run without a mode needs a recognized source.
  const runs = Array.isArray(history) ? history : []
  for (const run of runs) {
    if (!COLLECTION_MODES.has(run?.mode) && !(run?.mode == null && Array.isArray(run?.sources)
        && run.sources.some(row => sourceContract(row?.source).registered))) continue
    const marker = collectionMarker(run)
    if (marker !== "skipped") return marker === "actual" ? run : null
  }
  return null
}

export function collectionVolumes(run) {
  const rows = Array.isArray(run?.sources) ? run.sources.filter(row => isSourceAttempt(row?.source)) : []
  const count = value => Number.isSafeInteger(value) && value >= 0
  const sum = field => {
    const values = rows.map(row => row[field]).filter(count)
    return values.length ? values.reduce((total, value) => total + value, 0) : null
  }
  return {
    observed: sum("observed"),
    promoted: sum("promoted"),
    drafted: count(run?.drafted_count) ? run.drafted_count : null,
  }
}
