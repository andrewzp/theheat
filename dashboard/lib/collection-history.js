import { isSourceAttempt, sourceContract } from "./source-registry.js"

const COLLECTION_MODES = new Set(["alerts", "both", "leaderboard"])

export function latestCollectionRun(history) {
  // Saved history is newest first. A legacy run without a mode needs a recognized source.
  const runs = Array.isArray(history) ? history : []
  return runs.find(run => {
    if (run?.configuration_only === true) return false
    if (COLLECTION_MODES.has(run?.mode)) return true
    return run?.mode == null && Array.isArray(run?.sources)
      && run.sources.some(row => sourceContract(row?.source).registered)
  }) ?? null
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
