import { retainedInstant } from "./post-outcomes.js"

const HOUR = 3_600_000_000
const SECOND = 1_000_000
const BAND_HOURS = [[1, 24], [24, 72]]
const STORY_TYPE = /^[a-z][a-z0-9_]{0,79}$/

function impressionSamples(outcome, cutoff) {
  let platformClock
  const samples = []
  for (const row of outcome.observations) {
    if (row.kind !== "sample" || row.association !== "recorded" || row.age_status !== "recorded") continue
    const collected = retainedInstant(row.collected_at, cutoff)
    if (collected === null) continue
    const created = retainedInstant(row.platform_created_at, collected.microseconds)
    if (created === null) continue
    const age = Number(collected.microseconds - created.microseconds)
    if (!Number.isSafeInteger(age) || row.post_age_seconds !== age / SECOND) continue
    if (platformClock !== undefined && platformClock !== created.microseconds) return []
    platformClock = created.microseconds
    const impressions = row.counts?.impressions
    if (row.conflict === false && Number.isSafeInteger(impressions) && impressions >= 0)
      samples.push({ tweet_id: outcome.tweet_id, age, impressions })
  }
  return samples
}

function nearestPair(samples) {
  // The nearest samples from different posts are adjacent in age order.
  // Exact ties use later ages and then stable post ID order. Counts never rank.
  samples.sort((a, b) => a.age - b.age || a.tweet_id.localeCompare(b.tweet_id))
  let best = null
  for (let index = 1; index < samples.length; index++) {
    const left = samples[index - 1], right = samples[index], gap = right.age - left.age
    if (left.tweet_id === right.tweet_id || gap > HOUR) continue
    if (!best || gap < best.gap || gap === best.gap && left.age > best.left.age) best = { gap, left, right }
  }
  if (!best) return null
  return { age_gap_seconds: best.gap / SECOND, samples: [best.left, best.right].map(({ tweet_id, age, impressions }) =>
    ({ tweet_id, post_age_seconds: age / SECOND, impressions })) }
}

/** Descriptive pairs from exact receipt-backed outcomes already selected for the report. */
export function sameTypeImpressions(outcomes, end) {
  const cutoff = BigInt(end) * 1000n - 1n
  const groups = new Map()
  for (const outcome of outcomes) {
    const context = outcome?.publication_context
    if (outcome?.revision_status !== "recorded" || context?.status !== "recorded"
        || typeof context.type !== "string" || !STORY_TYPE.test(context.type)) continue
    if (!groups.has(context.type)) groups.set(context.type, [])
    groups.get(context.type).push(impressionSamples(outcome, cutoff))
  }
  const stories = [...groups].sort(([left], [right]) => left.localeCompare(right))
  return {
    known_story_type_posts: stories.reduce((total, [, group]) => total + group.length, 0),
    max_age_gap_seconds: HOUR / SECOND,
    scope: "Descriptive saved impressions for different posts of the same story type. A post can appear in both age bands. Audience and exposure differ.",
    windows: BAND_HOURS.map(([start, finish]) => ({ start_hours: start, end_hours: finish, start_exclusive: true,
      rows: stories.map(([story_type, group]) => {
        const eligible = group.map(samples => samples.filter(row => row.age > start * HOUR && row.age <= finish * HOUR))
        return { story_type, receipt_posts: group.length, posts_with_samples: eligible.filter(samples => samples.length).length,
          closest_pair: nearestPair(eligible.flat()) }
      }) })),
  }
}
