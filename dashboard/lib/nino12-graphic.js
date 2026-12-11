// The server-side NOAA adapter independently qualifies the monthly table and draft.
export const NINO12_SIGNAL = "nino12_monthly_sst_record"
export const NINO12 = "gist_nino12_monthly_record_v1"
export const NINO12_TEMPLATE = "nino12_monthly_comparator"
export const NINO12_PRODUCT = "noaa_cpc_oisst_v2_1_monthly_nino12"
export const NINO12_EVENT_PREFIX = "noaa-cpc-nino12-monthly-oisst:"
const monthLabel = new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric", timeZone: "UTC" })
export const NINO12_FAMILY = Object.freeze({
  template: NINO12_TEMPLATE, templateVersion: "nino12-monthly-bars-1",
  adapterVersion: "nino12-monthly-evidence-1", derivation: "nino12_monthly_record_delivery_v1",
  signalKind: NINO12_SIGNAL, products: [NINO12_PRODUCT],
  files: ["src/media/gist_media.py", "src/media/gist_hazard_media.py", "src/media/canonical_png.py",
    "src/media/fonts/DejaVuSansMono.ttf", "src/data/nino12_monthly_contract.py",
    "src/media/nino12_graphic_adapter.py", "src/editorial/revisions.py"],
  source: ["bundle_sha256", "evidence_sha256", "source_product", "table_sha256", "captured_at"],
})

export function claimsNOAARecord(draft) {
  const bundle = draft?.review_context?.two_bot?.bundle
  return draft?.type === NINO12_SIGNAL || bundle?.signal_kind === NINO12_SIGNAL
    || (typeof draft?.event_id === "string" && draft.event_id.startsWith(NINO12_EVENT_PREFIX))
    || bundle?.raw_signal_dump?.evidence?.source_product === NINO12_PRODUCT
}

export function noaaRecordContext(bundle) {
  const source = bundle.raw_signal_dump.evidence, history = bundle.historical_context
  return { kind: NINO12_TEMPLATE, table_sha256: source.table_sha256, current_month: bundle.when.slice(0, 7),
    current_departure_c: bundle.headline_metric.value, previous_month: history.previous_month,
    previous_departure_c: history.previous_departure_c, first_month: history.series_first_month,
    captured_at: source.captured_at }
}

export function noaaCaptionMatches(draft, bundle = draft?.review_context?.two_bot?.bundle) {
  const source = bundle?.raw_signal_dump?.evidence, month = bundle?.when?.slice?.(0, 7)
  const c = bundle?.headline_metric?.value
  if (draft?.type !== NINO12_SIGNAL || bundle?.signal_kind !== NINO12_SIGNAL
      || !/^\d{4}-(?:0[1-9]|1[0-2])$/.test(month ?? "") || draft.event_id !== NINO12_EVENT_PREFIX + month
      || bundle.event_id !== draft.event_id || source?.source_product !== NINO12_PRODUCT
      || source.report_sha256 !== null || source.climatology_period !== "1991–2020"
      || !Number.isFinite(c) || c <= 0 || c > 15 || Number(c.toFixed(2)) !== c) return false
  const tenthsF = Math.floor((Math.round(c * 100) * 9 + 25) / 50)
  const label = monthLabel.format(new Date(month + "-01T00:00:00Z"))
  return draft.text === `The sea off Peru and Ecuador ran ${c.toFixed(2)}°C (${(tenthsF / 10).toFixed(1)}°F) above normal in ${label}, the largest monthly departure in NOAA’s series since 1982.`
}
