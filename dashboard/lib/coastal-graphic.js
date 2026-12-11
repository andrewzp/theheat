// Paired with the native Python recipe. These labels and times grant no source authority.
export const COASTAL = "gist_coastal_gauge_v1"
export const COASTAL_SIGNAL = "coastal_observed_report"
export const COASTAL_SCHEMA = "noaa-coops-observed-point-v1"
export const COASTAL_TEMPLATE = "coastal_gauge_comparison"
export const COASTAL_SOURCE = "NOAA Tides & Currents"
export const COASTAL_FAMILY = Object.freeze({
  template: COASTAL_TEMPLATE, templateVersion: "p31-coastal-pair-1", adapterVersion: "p31-noaa-coops-pair-1",
  derivation: "coastal_pair_delivery_v1", signalKind: COASTAL_SIGNAL, products: [COASTAL_SCHEMA],
  files: ["src/media/gist_media.py", "src/media/gist_hazard_media.py", "src/media/canonical_png.py",
    "src/media/fonts/DejaVuSansMono.ttf", "src/media/evidence_graphic.py", "src/media/coastal_graphic_adapter.py",
    "src/data/coastal_observed.py", "src/data/water_levels.py", "src/two_bot/types.py", "src/editorial/revisions.py"],
  source: ["bundle_sha256", "evidence_sha256", "source_product", "source_sha256", "observed_at", "retrieved_at"],
})

export function isCoastalGauge(bundle) {
  return bundle?.signal_kind === COASTAL_SIGNAL && bundle.raw_signal_dump?.report_schema === COASTAL_SCHEMA
}

export function coastalContext(bundle) {
  const row = bundle.raw_signal_dump.evidence
  return { kind: COASTAL_TEMPLATE, station: bundle.where, station_id: row.station_id, observed_at: row.valid_time,
    retrieved_at: row.retrieved_at, observed_m: row.observed_m, predicted_m: row.predicted_tide_m,
    difference_m: bundle.headline_metric.value, quality: row.quality_status }
}

// The metric printed on the figure must match the text's single residual claim.
export function coastalTextMatches(text, difference) {
  if (typeof text !== "string" || !Number.isFinite(difference) || difference <= 0) return false
  const prose = text.replace(/https?:\/\/\S+/gi, "")
  const amounts = [...prose.matchAll(/(?<![\w.,])(?<amount>(?:[+\-−]\s*)?(?:[0-9][0-9.,]*|\.[0-9][0-9.,]*))\s*[-‐‑]?\s*(?<unit>m|metres?|meters?|ft|foot|feet|cm|centimetres?|centimeters?|mm|millimetres?|millimeters?|inch(?:es)?|in(?=[.)\],;!?]|$|\s+above\b))\b/gi)]
  if (amounts.length !== 1) return false
  const [amount] = amounts
  const { amount: spelling, unit } = amount.groups
  const units = unit.toLowerCase()
  const prefix = prose.slice(0, amount.index)
  const contradictoryPrefix = /(?:[+\-−–—<>≤≥~±]|\b(?:not|minus|negative|under|over|less than|more than|up to|at least|at most)|\d\s+(?:to|or|and))\s*(?:about\s+)?$/i
  if (!/^[0-9]{1,4}(?:\.[0-9]{1,3})?$/.test(spelling)
    || !/^\s+above\s+(?:the\s+)?predicted\s+tide\b/i.test(prose.slice(amount.index + amount[0].length))
    || contradictoryPrefix.test(prefix)) return false
  const places = spelling.split(".")[1]?.length ?? 0
  const actual = Number(spelling.replace(".", ""))
  if (actual <= 0) return false
  if (["ft", "foot", "feet"].includes(units))
    return /\babout\s+$/i.test(prefix) && places === 0 && actual === Math.floor(difference * 3.28084 + 0.5)
  if (!["m", "metre", "metres", "meter", "meters"].includes(units)) return false
  // The canonical residual is already rounded to the nearest millimetre.
  const millimetres = Math.round(difference * 1000)
  return actual === Math.floor((millimetres * 10 ** places + 500) / 1000)
}
