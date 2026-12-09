// Retained draft preflight. Python replays the exact current archive before sending.
const KIND = "c3s_daily_archive_record"
const PRODUCT = "copernicus-c3s-era5-global-daily-record-v1"
const SOURCE = "https://sites.ecmwf.int/data/climatepulse/timeseries/csv/daily/timeseries_era5_t2m_daily_global.csv"
const LINK = "https://pulse.climate.copernicus.eu/"
const PUBLISHER = "Copernicus Climate Change Service / ECMWF"
const BASELINE = "1850–1900"
const METRIC = "finalized_days_above_2c"
const DAY_MS = 24 * 60 * 60 * 1000
const WINDOW_MS = 36 * 60 * 60 * 1000
const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")
const isEvent = value => typeof value === "string" && value.startsWith("c3s-daily-streak:")
const needsSource = message => ({ blocked: true, message })

export const C3S_CHART = Object.freeze({
  templateVersion: "c3s-daily-record-bars-2",
  adapterVersion: "c3s-daily-record-gist-2",
  derivation: "c3s_daily_record_delivery_v2",
  attribution: "TheHeat calculated both streaks using the Climate Pulse daily CSV from "
    + "Copernicus C3S / ECMWF. Data licensed CC BY 4.0, https://creativecommons.org/licenses/by/4.0/",
})
export const C3S_DELIVERED_V1 = Object.freeze({
  templateVersion: "c3s-daily-record-bars-1",
  adapterVersion: "c3s-daily-record-gist-1",
  derivation: "c3s_daily_record_delivery_v1",
  profile: "a383da24",
  attribution: null,
})

function utcInstant(value) {
  const parts = typeof value === "string" && /^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{6}))?\+00:00$/.exec(value)
  if (!parts || parts[0] !== value || parts[1].startsWith("0000-") || parts[2] === "000000") return null
  const ms = Date.parse(parts[1] + "Z")
  if (!Number.isFinite(ms) || new Date(ms).toISOString().slice(0, 19) !== parts[1]) return null
  const micros = Number(parts[2] || 0)
  return { floor: ms + Math.floor(micros / 1000), ceil: ms + Math.ceil(micros / 1000) }
}

function exactRecord(value, expected) {
  return value && Object.getPrototypeOf(value) === Object.prototype
    && Object.keys(value).length === Object.keys(expected).length
    && Object.entries(expected).every(([key, field]) => Object.hasOwn(value, key) && value[key] === field)
}

function sourceTiming(draft, now) {
  const bundle = draft?.review_context?.two_bot?.bundle, raw = bundle?.raw_signal_dump
  if (draft?.type !== KIND && bundle?.signal_kind !== KIND && !isEvent(draft?.event_id)
      && !isEvent(bundle?.event_id) && raw?.source_product !== PRODUCT && raw?.source !== SOURCE
      && bundle?.headline_metric?.label !== METRIC) return { blocked: false }

  if (draft?.type !== KIND || bundle?.signal_kind !== KIND || !isEvent(draft?.event_id)
      || bundle.event_id !== draft.event_id || raw?.source_product !== PRODUCT || raw?.source !== SOURCE) {
    return needsSource("Refresh the saved Copernicus source before reviewing or approving this draft.")
  }
  const issued = utcInstant(raw.finding?.issued_at), retrieved = utcInstant(raw.finding?.retrieved_at)
  // The CSV declares its own issue to the minute. Round the captured time up
  // for this browser preflight so time precision can never extend eligibility.
  if (!issued || !retrieved || !Number.isSafeInteger(now) || issued.floor % 60_000 !== 0
      || issued.floor !== issued.ceil || issued.ceil > retrieved.floor || retrieved.ceil > now) {
    return needsSource("The saved Copernicus source times are invalid or in the future.")
  }
  if (now >= issued.floor + WINDOW_MS) {
    return needsSource("The saved Copernicus archive is outside its 36-hour review window.")
  }
  const periods = c3sDailyFindingPeriods(raw.finding, issued.floor)
  if (!periods || !validSourceBundle(bundle, raw, periods)) {
    return needsSource("Refresh the saved Copernicus source. The archive and draft evidence disagree.")
  }
  return { blocked: false, manualOnly: true, periods }
}

export function c3sDailySourceTiming(draft, now = Date.now()) {
  const { periods, ...timing } = sourceTiming(draft, now)
  return timing
}

function day(value) {
  if (typeof value !== "string" || !/^\d{4}-\d\d-\d\d$/.test(value)) return null
  const stamp = new Date(`${value}T00:00:00Z`)
  return Number.isFinite(stamp.getTime()) && stamp.getUTCFullYear() >= 1940
    && stamp.toISOString().slice(0, 10) === value ? stamp : null
}

export function c3sDailyFindingPeriods(finding, issuedAt) {
  if (!finding || !Number.isFinite(issuedAt)) return null
  const { first_day, last_day, previous_first_day, previous_last_day, issued_at, retrieved_at,
    response_sha256, finalized_through } = finding
  const ended = Object.hasOwn(finding, "finalized_through")
  const expected = { first_day, last_day, previous_first_day, previous_last_day, issued_at, retrieved_at, response_sha256 }
  if (ended) expected.finalized_through = finalized_through
  if (!exactRecord(finding, expected) || typeof response_sha256 !== "string" || response_sha256.length !== 64
      || !/^[a-f0-9]{64}$/.test(response_sha256)) return null
  const first = day(first_day), last = day(last_day)
  const priorFirst = day(previous_first_day), priorLast = day(previous_last_day)
  const final = ended ? day(finalized_through) : last
  if (!first || !last || !priorFirst || !priorLast || first > last || priorFirst > priorLast
      || !final || first.getTime() - priorLast.getTime() <= DAY_MS) return null
  const daysToIssue = Math.floor(issuedAt / DAY_MS) - final.getTime() / DAY_MS
  if (daysToIssue < 1 || daysToIssue > 4 || (ended && (final <= last || final - last > 2 * DAY_MS))) return null
  const count = (last.getTime() - first.getTime()) / DAY_MS + 1
  const previous = (priorLast.getTime() - priorFirst.getTime()) / DAY_MS + 1
  return count > previous ? { first, last, count, previous } : null
}

function validSourceBundle(bundle, raw, periods) {
  const { finding } = raw
  const { first_day, last_day, previous_first_day, previous_last_day } = finding
  if (!exactRecord(raw, { source: SOURCE, source_product: PRODUCT, finding })) return false

  // Match the compact public claims built by Python. The sender still reads
  // the publisher archive independently and checks that its bytes agree.
  const { headline_metric, current_facts, historical_context } = bundle
  const facts = Object.entries({
    publisher: PUBLISHER, public_source_url: LINK, start_date: first_day, end_date: last_day,
    previous_start_date: previous_first_day, previous_end_date: previous_last_day,
    previous_longest_days: periods.previous, reference_period: BASELINE,
    evidence_type: "retrospective ERA5 estimates, finalized daily global archive since 1940",
  })
  return exactRecord(bundle, { signal_kind: KIND, where: "Global", when: last_day,
    event_id: `c3s-daily-streak:${first_day}`, headline_metric, current_facts, historical_context, raw_signal_dump: raw })
    && exactRecord(headline_metric, { label: METRIC, value: periods.count, unit: "days" })
    && exactRecord(historical_context, { scope: "Consecutive finalized global ERA5 daily anomalies since 1940; no annual, long-term, local or forecast claim." })
    && Array.isArray(current_facts) && current_facts.length === facts.length
    && facts.every(([label, value], index) => exactRecord(current_facts[index], { label, value }))
}

function dayLabel(stamp) { return `${MONTHS[stamp.getUTCMonth()]} ${stamp.getUTCDate()}` }

function copyOptions({ first, last, count, previous }) {
  const firstYear = first.getUTCFullYear(), lastYear = last.getUTCFullYear()
  let dates = `${dayLabel(first)}, ${firstYear}, to ${dayLabel(last)}, ${lastYear}`
  if (firstYear === lastYear) {
    dates = first.getUTCMonth() === last.getUTCMonth()
      ? `${dayLabel(first)}–${last.getUTCDate()}`
      : `${dayLabel(first)} to ${dayLabel(last)}`
  }
  const prior = previous === 1 ? "1 day" : `${previous} days`
  // Match the two exact forms accepted by src/data/c3s_daily_record.py.
  return [
    `Earth spent ${count} straight days more than 2°C above the 1850–1900 average, ${dates}, in Copernicus’s ERA5 estimates. Its previous longest streak was ${prior}.\n${LINK}`,
    `Global temperatures ran more than 2°C above the 1850–1900 average for ${count} days straight (${dates}) in Copernicus’s ERA5 estimates. The prior record was ${prior}.\n${LINK}`,
  ]
}

export function c3sDailyReview(draft, now = Date.now()) {
  const { periods, ...timing } = sourceTiming(draft, now)
  if (timing.blocked || !timing.manualOnly) return timing
  const options = copyOptions(periods)
  const normalize = text => text.replaceAll("’", "'")
  if (typeof draft.text === "string" && options.some(text => normalize(text) === normalize(draft.text))) {
    return { ...timing, options }
  }
  return { ...timing, blocked: true, options, code: "c3s_daily_copy_scope", label: "copy revision needed",
    message: "Use one of the Copernicus wordings shown in the editor, including the source link." }
}
