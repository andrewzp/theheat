// Closed dispatch paired with src/media/gist_media.py and gist_hazard_media.py;
// never a plugin registry. The deployed temperature kind delegates unchanged. A
// kind joins only with its complete preview, joint-review, approval and sender
// path; any other attachment, including an experimental or PG one, stays refused
// (removal remains available). Source qualification and rendering stay in Python:
// this module checks structure, the retained-source binding and code pins only.
import { createHash } from "node:crypto"
import manifest from "./graphic-runtime-manifest.json" with { type: "json" }
import { EDITORIAL_POLICY_MANIFEST } from "./editorial-policy-manifest.js"
import { draftIdentity, fingerprint } from "./draft-revisions.js"
import { retainedPacketReference, validRiverMediaShape, validateGraphicResponse } from "./graphic-preview.js"
import { IMERG, IMERG_FAMILY, IMERG_SIGNAL, IMERG_TEMPLATE, isImergCell } from "./imerg-graphic.js"
import { COASTAL, COASTAL_FAMILY, COASTAL_SIGNAL, COASTAL_SCHEMA, coastalContext, coastalTextMatches, isCoastalGauge } from "./coastal-graphic.js"
import { prepareGistTemperatureMedia, validGistTemperatureMedia } from "./gist-temperature-media.js"
import { C3S_CHART, c3sDailySourceTiming } from "./c3s-daily-source-timing.js"
import { GIST_TEMPERATURE_KIND as TEMPERATURE, temperatureMediaTiming } from "./temperature-media-timing.js"

// Literals, not imports: an import cycle with draft-revisions.js must never
// evaluate another module's binding while this module initializes.
const PM25 = "gist_pm25_forecast_v1"
const MODIS = "gist_modis_locator_v1"
const VIIRS = "gist_viirs_locator_v1"
const HOT10 = "gist_hot10_bulletin_v1"
const AWC = "gist_awc_observed_pair_v1"
const C3S_DAILY = "gist_c3s_daily_record_v1"
const NWPS = "gist_nwps_forecast_v1"
const FONT = "src/media/fonts/DejaVuSansMono.ttf"
// Schema 2: canonical, host-independent PNG bytes (src/media/canonical_png.py).
import { NINO12, NINO12_EVENT_PREFIX, NINO12_FAMILY, NINO12_SIGNAL, NINO12_PRODUCT, claimsNOAARecord, noaaCaptionMatches, noaaRecordContext } from "./nino12-graphic.js"

const CODEC_FILE = "src/media/canonical_png.py", PNG_CODEC = "canonical-png-fixed-huffman-1"
const FAMILIES = Object.freeze({
  [NINO12]: NINO12_FAMILY,
  [C3S_DAILY]: Object.freeze({ template: "c3s_daily_record_bars", ...C3S_CHART,
    signalKind: "c3s_daily_archive_record", products: ["copernicus-c3s-era5-global-daily-record-v1"],
    files: ["src/media/gist_media.py", "src/media/gist_hazard_media.py", CODEC_FILE, FONT,
      "src/media/evidence_graphic.py", "src/media/c3s_daily_graphic_adapter.py", "src/data/c3s_daily_record.py",
      "src/data/c3s_monthly.py", "src/editorial/revisions.py"],
    source: ["bundle_sha256", "evidence_sha256", "source_product", "finding_sha256", "response_sha256", "issued_at", "retrieved_at"] }),
  [COASTAL]: COASTAL_FAMILY,
  [IMERG]: IMERG_FAMILY,
  [AWC]: Object.freeze({ template: "awc_airport_temperature_pair", templateVersion: "p31-awc-airport-pair-2",
    adapterVersion: "p31-awc-observed-pair-2", derivation: "awc_pair_delivery_v2", signalKind: "observed_metar_contrast",
    products: ["awc-observed-airport-pair-v1"],
    files: ["src/media/gist_media.py", "src/media/gist_hazard_media.py", CODEC_FILE, FONT, "src/media/evidence_graphic.py",
      "src/media/awc_graphic_adapter.py", "src/data/awc_observed.py", "src/data/places.py",
      "src/data/registry/country_names.json", "src/two_bot/types.py", "src/editorial/revisions.py"],
    source: ["bundle_sha256", "evidence_sha256", "source_product", "source_sha256", "points_sha256", "observed_at", "retrieved_at"] }),
  [PM25]: Object.freeze({ template: "pm25_forecast_day", templateVersion: "p31-pm25-forecast-1",
    adapterVersion: "p31-cams-pm25-1", derivation: "pm25_delivery_v1", signalKind: "air_quality_hazard",
    products: ["open-meteo-cams-air-quality-auto"],
    files: ["src/media/gist_media.py", "src/media/gist_hazard_media.py", CODEC_FILE, FONT, "src/media/evidence_graphic.py",
      "src/media/temperature_graphic_adapter.py", "src/media/air_quality_graphic_adapter.py",
      "src/data/air_quality_contract.py", "src/data/air_quality_evidence.py", "src/data/json_evidence.py", "src/editorial/revisions.py"],
    source: ["bundle_sha256", "evidence_sha256", "source_product", "window_sha256", "selected_record_sha256",
      "valid_date", "timezone", "valid_start", "valid_end", "requested_at", "retrieved_at"] }),
  [MODIS]: Object.freeze({ template: "modis_thermal_detection_map", templateVersion: "p31-modis-locator-2-social",
    adapterVersion: "p31-firms-modis-map-2", derivation: "modis_delivery_v1", signalKind: "fire", products: ["MODIS_NRT"],
    files: ["src/media/gist_media.py", "src/media/gist_hazard_media.py", CODEC_FILE, FONT, "src/media/evidence_graphic.py",
      "src/media/temperature_graphic_adapter.py", "src/media/fire_graphic_adapter.py", "src/media/fire_map_graphic_adapter.py",
      "src/data/fire_source_contract.py", "src/data/fire_evidence.py", "src/media/maps/ne_110m_land_v4_1_0.json",
      "src/media/maps/manifest.json"],
    source: ["bundle_sha256", "evidence_sha256", "source_product", "receipt_sha256", "acquired_at"] }),
  [VIIRS]: Object.freeze({ template: "viirs_thermal_detection_map", templateVersion: "p31-viirs-locator-1",
    adapterVersion: "p31-firms-viirs-map-1", derivation: "viirs_delivery_v1", signalKind: "fire",
    products: ["VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT"],
    files: ["src/media/gist_media.py", "src/media/gist_hazard_media.py", CODEC_FILE, FONT, "src/media/evidence_graphic.py",
      "src/media/temperature_graphic_adapter.py", "src/media/fire_graphic_adapter.py", "src/media/fire_map_graphic_adapter.py",
      "src/media/viirs_map_graphic_adapter.py", "src/data/fire_source_contract.py", "src/data/fire_evidence.py",
      "src/media/maps/ne_110m_land_v4_1_0.json", "src/media/maps/manifest.json"],
    source: ["bundle_sha256", "evidence_sha256", "source_product", "receipt_sha256", "acquired_at"] }),
  // The qualified Hot10 bulletin (src/editorial/hot10_contract.py), rendered from its retained rows only.
  [HOT10]: Object.freeze({ template: "hot10_departure_table", templateVersion: "w01-hot10-table-1",
    adapterVersion: "w01-hot10-bulletin-1", derivation: "hot10_delivery_v1", signalKind: "hot10",
    products: ["openmeteo-best-match-forecast-daily-v1"],
    files: ["src/media/gist_media.py", "src/media/gist_hazard_media.py", CODEC_FILE, FONT, "src/media/evidence_graphic.py",
      "src/media/hot10_graphic_adapter.py", "src/editorial/hot10_contract.py", "src/data/temperature_evidence.py",
      "src/data/json_evidence.py", "src/editorial/revisions.py"],
    source: ["bundle_sha256", "evidence_sha256", "source_product", "baseline_product", "rows_sha256", "local_days"] }),
})
// Bundle signals the hazard families own; any other signal keeps the temperature path.
const SIGNALS = ["air_quality_hazard", "fire", "hot10", "observed_metar_contrast", NINO12_SIGNAL, COASTAL_SIGNAL, IMERG_SIGNAL, "c3s_daily_archive_record"]
// Store-backed kinds (src/media/gist_crw_media.py, gist_published_media.py): Gist keeps
// only the exact SHA256 of a retained CRW source packet or published asset manifest.
const CRW = "gist_crw_anomaly_v1", RADAR = "gist_published_radar_v1", CHART = "gist_published_chart_v1"
const CRW_FAMILY = Object.freeze({ template: "crw_sampled_cells", templateVersion: "p31-crw-gist-cells-1",
  adapterVersions: ["p31-crw-erddap-1", "p31-crw-erddap-2"], derivation: "crw_delivery_v1", version: "gist-crw-png-1",
  files: ["src/media/gist_media.py", "src/media/gist_crw_media.py", "src/media/gist_hazard_media.py", CODEC_FILE,
    "src/media/gist_assets.py", FONT, "src/media/crw_graphic_adapter.py", "src/data/crw_contract.py",
    "src/data/crw_regions.py", "src/two_bot/intern/marine_crw.py", "src/media/temperature_graphic_adapter.py"],
  source: ["bundle_sha256", "evidence_sha256", "packet_artifact_sha256", "packet_sha256", "region_slug",
    "product_date", "valid_cells", "total_cells"] })
const PUBLISHED_FILES = ["src/media/gist_media.py", "src/media/gist_published_media.py", CODEC_FILE,
  "src/media/gist_assets.py", "src/media/published_radar.py"]
const PRODUCTS = Object.freeze({
  nws_local_standard_radar_v1: Object.freeze({ kind: RADAR, derivation: "ktlx_radar_delivery_v1",
    attestations: ["named_point_context_matches", "raster_labels_match", "unaltered_product_reuse_conditions_met"],
    source: ["bundle_sha256", "source_feature_sha256", "point_sha256", "frame_minute_utc", "valid_end", "useful_until"] }),
  nhc_track_cone_v1: Object.freeze({ kind: CHART, derivation: "nhc_cone_delivery_v1",
    attestations: ["chart_labels_match", "storm_and_advisory_match", "unaltered_product_reuse_conditions_met"],
    source: ["bundle_sha256", "storm_id", "advisory_number", "issued_utc", "useful_until"] }),
})
const CYCLONE_SIGNALS = ["cyclone_rapid_intensification", "cyclone_tier_crossing", "cyclone_landfall",
  "cyclone_land_threat", "cyclone_basin_record"]
export const GIST_STORE_KINDS = Object.freeze([CRW, RADAR, CHART, NWPS])
export const GIST_MEDIA_KINDS = Object.freeze([TEMPERATURE, ...Object.keys(FAMILIES), ...GIST_STORE_KINDS])
export const GIST_HAZARD_KINDS = Object.freeze(Object.keys(FAMILIES))
// Paired with gist_media.NATIVE_KINDS: rendered from retained source only, the
// only kinds a trusted delegated joint review may cover.
export const GIST_NATIVE_KINDS = Object.freeze([TEMPERATURE, ...Object.keys(FAMILIES)])
export const GIST_DELEGATABLE_NATIVE_KINDS = Object.freeze(GIST_NATIVE_KINDS.filter(kind => kind !== NINO12 && kind !== COASTAL && kind !== IMERG))
export const MAX_DELIVERY = 1000
const MAX_DESCRIPTOR_BYTES = 16384, MAX_PNG_BYTES = 750000, MAX_FULL_BYTES = 100000
const SHA = /^[a-f0-9]{64}$/
const isSHA = value => typeof value === "string" && SHA.test(value)
const plain = value => value !== null && typeof value === "object" && Object.getPrototypeOf(value) === Object.prototype
const exact = (value, keys) => plain(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const digest = value => createHash("sha256").update(value).digest("hex")
const refusal = (message, code = "graphic_recheck_required") => Object.assign(new Error(message), { status: 409, code })

export function gistMediaKind(value) {
  const kind = plain(value) ? value.kind : null
  return typeof kind === "string" && GIST_MEDIA_KINDS.includes(kind) ? kind : null
}

export const gistHazardClaims = bundle => plain(bundle) && SIGNALS.includes(bundle.signal_kind)

// The single family a retained bundle can request; only its own signal and retained
// primary product decide. A MODIS receipt is never reinterpreted as VIIRS.
export function gistHazardFamilyFor(bundle) {
  if (!gistHazardClaims(bundle)) return null
  if (bundle.signal_kind === IMERG_SIGNAL) return isImergCell(bundle) ? IMERG : null
  if (bundle.signal_kind === COASTAL_SIGNAL) return isCoastalGauge(bundle) ? COASTAL : null
  const product = bundle.signal_kind === "fire" ? bundle.raw_signal_dump?.acquisition_provenance?.source_product
    : bundle.signal_kind === "hot10" ? bundle.raw_signal_dump?.source_product : null
  return Object.keys(FAMILIES).find(kind => bundle.signal_kind === FAMILIES[kind].signalKind
    && (!["fire", "hot10"].includes(bundle.signal_kind) || FAMILIES[kind].products.includes(product))) ?? null
}

function receipts(bundle) {
  const related = bundle.related_signals === undefined ? [] : bundle.related_signals
  return [bundle.raw_signal_dump.acquisition_provenance, ...related.map(row => row.acquisition_evidence)]
}

function wellFormed(text) {
  return typeof text === "string" && Buffer.from(text, "utf8").toString("utf8") === text
}

function sourceFields(kind, bundle) {
  const raw = bundle.raw_signal_dump
  if (kind === IMERG) {
    const source = raw.evidence, window = raw.rainfall_window
    const context = { kind: IMERG_TEMPLATE, region: bundle.current_facts.find(fact => fact.label === "map_region")?.value,
      source_date: source.source_date, accumulation_start: window.accumulation_start, accumulation_end: window.accumulation_end,
      estimate_mm: bundle.headline_metric.value, center: window.footprint.center }
    return { bundle_sha256: fingerprint(bundle), evidence_sha256: fingerprint(context), source_product: source.schema,
      source_sha256: fingerprint(source), window_sha256: fingerprint(window), source_date: source.source_date,
      accumulation_start: window.accumulation_start, accumulation_end: window.accumulation_end }
  }
  if (kind === COASTAL && isCoastalGauge(bundle)) {
    const context = coastalContext(bundle)
    return { bundle_sha256: fingerprint(bundle), evidence_sha256: fingerprint(context), source_product: COASTAL_SCHEMA,
      source_sha256: fingerprint(raw.evidence), observed_at: context.observed_at, retrieved_at: context.retrieved_at }
  }
  if (kind === NINO12) {
    const context = noaaRecordContext(bundle)
    return { bundle_sha256: fingerprint(bundle), evidence_sha256: fingerprint(context), source_product: NINO12_PRODUCT,
      table_sha256: context.table_sha256, captured_at: context.captured_at }
  }
  if (kind === C3S_DAILY) {
    return { bundle_sha256: fingerprint(bundle), source_product: raw.source_product, finding_sha256: fingerprint(raw.finding),
      response_sha256: raw.finding.response_sha256, issued_at: raw.finding.issued_at, retrieved_at: raw.finding.retrieved_at }
  }
  if (kind === AWC) {
    const source = raw.evidence
    return { bundle_sha256: fingerprint(bundle), source_product: "awc-observed-airport-pair-v1",
      source_sha256: fingerprint(source), points_sha256: fingerprint(source.points),
      observed_at: source.points[0].valid_time, retrieved_at: source.retrieved_at }
  }
  if (kind === PM25) {
    const window = raw.forecast_window
    return { bundle_sha256: fingerprint(bundle), source_product: window.source_product, window_sha256: fingerprint(window),
      selected_record_sha256: window.selected_record_sha256, valid_date: window.date,
      ...Object.fromEntries(["timezone", "valid_start", "valid_end", "requested_at", "retrieved_at"].map(key => [key, window[key]])) }
  }
  if (FAMILIES[kind]?.signalKind === "fire") {
    const rows = receipts(bundle)
    return { bundle_sha256: fingerprint(bundle), source_product: rows[0].source_product,
      receipt_sha256: rows.map(row => fingerprint(row)), acquired_at: rows[0].acquired_at }
  }
  if (kind === HOT10) {
    return { bundle_sha256: fingerprint(bundle), source_product: raw.source_product, baseline_product: raw.evidence.baseline_product,
      rows_sha256: fingerprint(raw.cities.map(row => row.row_fingerprint)), local_days: raw.universe.local_days.join(",") }
  }
  throw new Error("unsupported attachment")
}

function validHazardMedia(draft, value) {
  const family = FAMILIES[value.kind], bundle = draft?.review_context?.two_bot?.bundle
  const keys = ["schema_version", "kind", "template", "template_version", "adapter_version", "synthetic", "source", "renderer", "image", "description"]
  if (!exact(value, keys) || value.schema_version !== 2 || value.template !== family.template
      || value.template_version !== family.templateVersion || value.adapter_version !== family.adapterVersion
      || value.synthetic !== false || Buffer.byteLength(JSON.stringify(value), "utf8") > MAX_DESCRIPTOR_BYTES) return false
  // The legacy Hot10 card is never a second image; the Hot10 family is that bulletin's own image.
  if (value.kind !== HOT10 && Array.isArray(draft.hot10_rows) && draft.hot10_rows.length) return false
  if (!plain(bundle) || bundle.signal_kind !== family.signalKind) return false
  if (value.kind === NINO12 && !noaaCaptionMatches(draft, bundle)) return false
  if (value.kind === COASTAL && !coastalTextMatches(draft.text, bundle.headline_metric?.value)) return false
  const source = value.source
  const fire = family.signalKind === "fire", list = source?.receipt_sha256
  if (!exact(source, family.source) || !Object.keys(source).every(k => k === "receipt_sha256" || typeof source[k] === "string")
      || !Object.keys(source).filter(k => k.endsWith("_sha256") && k !== "receipt_sha256").every(k => isSHA(source[k]))
      || fire !== Object.hasOwn(source, "receipt_sha256")
      || (fire && (!Array.isArray(list) || list.length < 1 || list.length > 4 || !list.every(isSHA)))
      || !family.products.includes(source.source_product)) return false
  const expected = sourceFields(value.kind, bundle)
  if (Object.keys(expected).some(key => JSON.stringify(expected[key]) !== JSON.stringify(source[key]))) return false
  const r = value.renderer, files = manifest.identity.files
  if (!exact(r, ["version", "files", "pillow", "freetype", "png_codec", "layout", "width", "height"])
      || r.version !== "gist-hazard-png-2" || r.pillow !== "12.2.0" || r.layout !== "basic" || r.png_codec !== PNG_CODEC
      || r.width !== 1200 || r.height !== 1500
      || !(typeof r.freetype === "string" && r.freetype.length > 0 && r.freetype.length <= 64)
      || !exact(r.files, family.files) || !family.files.every(path => isSHA(files[path]) && r.files[path] === files[path])) return false
  const image = value.image
  if (!exact(image, ["mime_type", "png_sha256", "byte_count", "width", "height", "mode"]) || image.mime_type !== "image/png"
      || !isSHA(image.png_sha256) || !Number.isSafeInteger(image.byte_count) || image.byte_count <= 0
      || image.byte_count > MAX_PNG_BYTES || image.width !== 1200 || image.height !== 1500 || image.mode !== "RGB") return false
  const d = value.description, text = d?.delivery_text
  return exact(d, ["derivation", "delivery_text", "delivery_sha256", "delivery_scalars", "delivery_bytes", "full_sha256", "full_bytes"])
    && d.derivation === family.derivation && wellFormed(text) && text.length > 0
    && (!family.attribution || text.endsWith(family.attribution))
    && [...text].length <= MAX_DELIVERY && Buffer.byteLength(text, "utf8") <= MAX_DELIVERY
    && d.delivery_scalars === [...text].length && d.delivery_bytes === Buffer.byteLength(text, "utf8")
    && d.delivery_sha256 === digest(text) && isSHA(d.full_sha256)
    && Number.isSafeInteger(d.full_bytes) && d.full_bytes > 0 && d.full_bytes <= MAX_FULL_BYTES
}

const UTC = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$/
const isUTC = value => typeof value === "string" && UTC.test(value) && micros(value) !== null

function validDescription(d, derivation) {
  const text = d?.delivery_text
  return exact(d, ["derivation", "delivery_text", "delivery_sha256", "delivery_scalars", "delivery_bytes", "full_sha256", "full_bytes"])
    && d.derivation === derivation && wellFormed(text) && text.length > 0
    && [...text].length <= MAX_DELIVERY && Buffer.byteLength(text, "utf8") <= MAX_DELIVERY
    && d.delivery_scalars === [...text].length && d.delivery_bytes === Buffer.byteLength(text, "utf8")
    && d.delivery_sha256 === digest(text) && isSHA(d.full_sha256)
    && Number.isSafeInteger(d.full_bytes) && d.full_bytes > 0 && d.full_bytes <= MAX_FULL_BYTES
}

// Store-backed modules are not packaged in the native preview runtime; their exact
// source hashes come from the editorial policy manifest generated from the same tree.
const pin = path => manifest.identity.files[path] ?? EDITORIAL_POLICY_MANIFEST.files[path]
const pinned = (value, paths) => exact(value, paths) && paths.every(path => isSHA(pin(path)) && value[path] === pin(path))

function validCrwMedia(draft, value) {
  const f = CRW_FAMILY, bundle = draft?.review_context?.two_bot?.bundle, raw = bundle?.raw_signal_dump
  const keys = ["schema_version", "kind", "template", "template_version", "adapter_version", "synthetic", "source", "renderer", "image", "description"]
  if (!exact(value, keys) || value.schema_version !== 1 || value.template !== f.template || value.template_version !== f.templateVersion
      || !f.adapterVersions.includes(value.adapter_version) || value.synthetic !== false
      || Buffer.byteLength(JSON.stringify(value), "utf8") > MAX_DESCRIPTOR_BYTES) return false
  if ((Array.isArray(draft.hot10_rows) && draft.hot10_rows.length) || !plain(bundle) || bundle.signal_kind !== "regional_sst_anomaly") return false
  const s = value.source
  if (!exact(s, f.source) || !["bundle_sha256", "evidence_sha256", "packet_artifact_sha256", "packet_sha256"].every(k => isSHA(s[k]))
      || !Number.isSafeInteger(s.valid_cells) || !Number.isSafeInteger(s.total_cells) || s.valid_cells < 10
      || s.valid_cells > s.total_cells || s.total_cells > 20000 || s.bundle_sha256 !== fingerprint(bundle)
      || s.region_slug !== raw?.region_slug || s.product_date !== raw?.date) return false
  // A collector-retained packet reference binds the only acceptable packet (paired with Python).
  const reference = retainedPacketReference(draft)
  if (reference && (reference.invalid || s.packet_artifact_sha256 !== reference.artifact_sha256
      || s.packet_sha256 !== reference.packet_sha256)) return false
  const r = value.renderer
  if (!exact(r, ["version", "files", "pillow", "freetype", "png_codec", "layout", "width", "height"]) || r.version !== f.version
      || r.pillow !== "12.2.0" || r.png_codec !== PNG_CODEC || r.layout !== "basic" || r.width !== 1200 || r.height !== 1500
      || !(typeof r.freetype === "string" && r.freetype.length > 0 && r.freetype.length <= 64) || !pinned(r.files, f.files)) return false
  const image = value.image
  return exact(image, ["mime_type", "png_sha256", "byte_count", "width", "height", "mode"]) && image.mime_type === "image/png"
    && isSHA(image.png_sha256) && Number.isSafeInteger(image.byte_count) && image.byte_count > 0 && image.byte_count <= MAX_PNG_BYTES
    && image.width === 1200 && image.height === 1500 && image.mode === "RGB" && validDescription(value.description, f.derivation)
}

function publishedProductFor(bundle) {
  const raw = bundle?.raw_signal_dump
  if (!plain(bundle) || !plain(raw)) return null
  if (bundle.signal_kind === "severe_weather" && Object.hasOwn(raw, "source_evidence")) return "nws_local_standard_radar_v1"
  if (CYCLONE_SIGNALS.includes(bundle.signal_kind) && raw.source === "nhc") return "nhc_track_cone_v1"
  return null
}

function validPublishedMedia(draft, value) {
  const bundle = draft?.review_context?.two_bot?.bundle, raw = bundle?.raw_signal_dump
  const keys = ["schema_version", "kind", "product", "synthetic", "asset", "source", "converter", "attestations", "description"]
  const product = PRODUCTS[value?.product]
  if (!exact(value, keys) || value.schema_version !== 1 || !product || product.kind !== value.kind || value.synthetic !== false
      || Buffer.byteLength(JSON.stringify(value), "utf8") > MAX_DESCRIPTOR_BYTES) return false
  if ((Array.isArray(draft.hot10_rows) && draft.hot10_rows.length) || publishedProductFor(bundle) !== value.product) return false
  const a = value.asset
  if (!exact(a, ["manifest_sha256", "original_sha256", "original_bytes", "original_mime", "derivative_sha256", "derivative_bytes", "width", "height"])
      || ![a.manifest_sha256, a.original_sha256, a.derivative_sha256].every(isSHA)
      || ![a.original_bytes, a.derivative_bytes, a.width, a.height].every(Number.isSafeInteger)
      || a.original_bytes <= 0 || a.original_bytes > 2 * 1024 * 1024 || a.derivative_bytes <= 0 || a.derivative_bytes > 8 * 1024 * 1024
      || !["image/gif", "image/png"].includes(a.original_mime) || a.width < 1 || a.width > 2400 || a.height < 1 || a.height > 2400) return false
  const s = value.source
  if (!exact(s, product.source) || s.bundle_sha256 !== fingerprint(bundle) || !isUTC(s.useful_until)) return false
  if (value.product === "nws_local_standard_radar_v1") {
    if (s.source_feature_sha256 !== raw?.source_evidence?.feature_sha256 || !isSHA(s.point_sha256)
        || !isUTC(s.frame_minute_utc) || !isUTC(s.valid_end)) return false
  } else if (s.storm_id !== raw?.storm_id || s.advisory_number !== String(raw?.advisory_number) || !isUTC(s.issued_utc)) return false
  const c = value.converter
  if (!exact(c, ["version", "method", "png_codec", "pillow", "files"]) || c.version !== "gist-published-png-1"
      || c.method !== "decode_rgba_canonical_png_v1" || c.png_codec !== PNG_CODEC || c.pillow !== "12.2.0"
      || !pinned(c.files, PUBLISHED_FILES)) return false
  return exact(value.attestations, ["version", "required"]) && value.attestations.version === 1
    && JSON.stringify(value.attestations.required) === JSON.stringify(product.attestations)
    && validDescription(value.description, product.derivation)
}

export function validGistMedia(draft, value = draft?.media_attachment) {
  const kind = gistMediaKind(value)
  if (claimsNOAARecord(draft) && kind !== NINO12) return false
  if (kind === TEMPERATURE) return validGistTemperatureMedia(draft, value)
  if (!kind) return false
  try {
    if (kind === CRW) return validCrwMedia(draft, value)
    if (kind === NWPS) {
      const review = draft?.review_context, bundle = review?.two_bot?.bundle
      return riverClaims(bundle) && validRiverMediaShape(value, manifest)
        && fingerprint(value.reference) === fingerprint(review.nwps_point_capture)
        && value.reference.bundle_sha256 === fingerprint(bundle) && digest(value.alt_text) === value.binding.alt_sha256
    }
    if (kind === RADAR || kind === CHART) return validPublishedMedia(draft, value)
    return validHazardMedia(draft, value)
  } catch { return false }
}

// Exact names a joint review must confirm (published originals only).
export function requiredAttestations(value) {
  return (value?.kind === RADAR || value?.kind === CHART) && PRODUCTS[value.product]?.kind === value.kind
    ? [...PRODUCTS[value.product].attestations] : []
}

export function gistNeedsRetainedInput(bundle) {
  return (plain(bundle) && bundle.signal_kind === "regional_sst_anomaly") || publishedProductFor(bundle) !== null
}

// Microseconds since the epoch for the exact UTC spelling the source contract accepts.
function micros(value) {
  const match = typeof value === "string"
    && /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?(?:Z|\+00:00)$/.exec(value)
  if (!match) return null
  const ms = Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]), Number(match[4]), Number(match[5]), Number(match[6]))
  if (!Number.isFinite(ms) || new Date(ms).toISOString().slice(0, 19) !== value.slice(0, 19)) return null
  return ms * 1000 + Number((match[7] || "").padEnd(6, "0"))
}

// Same completed-month window for the NOAA text and image. Python still
// validates and rereads the exact source before safety and publication.
export function noaaReportTiming(draft, nowMs = Date.now()) {
  if (!claimsNOAARecord(draft)) return null
  const bundle = draft?.review_context?.two_bot?.bundle, source = bundle?.raw_signal_dump?.evidence
  const captured = micros(source?.captured_at), now = new Date(nowMs)
  const unqualified = { code: "media_source_unqualified", message: "The saved NOAA comparison is not qualified" }
  if (draft.type !== NINO12_SIGNAL || bundle?.signal_kind !== NINO12_SIGNAL || bundle.event_id !== draft.event_id
      || source?.source_product !== NINO12_PRODUCT || captured === null || !Number.isFinite(now.getTime()))
    return unqualified
  if (captured > nowMs * 1000) return { code: "media_source_future", message: "The saved NOAA table is dated in the future" }
  const end = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 0)).toISOString().slice(0, 10)
  if (bundle.when !== end || source.captured_at.slice(0, 7) !== now.toISOString().slice(0, 7))
    return { code: "media_source_stale", message: "The NOAA report is past its completed-month review window" }
  if (draft.event_id !== NINO12_EVENT_PREFIX + end.slice(0, 7)) return unqualified
  return null
}

// Paired with gist_hazard_media.currentness: explicit image-path recency for manual
// approval and sending, not a provider-certified expiry. Null when current.
export function gistMediaCurrentness(draft, nowMs = Date.now()) {
  const kind = gistMediaKind(draft?.media_attachment)
  if (!kind) return null
  if (kind === TEMPERATURE) return temperatureMediaTiming(draft, nowMs)
  const now = nowMs * 1000, bundle = draft.review_context?.two_bot?.bundle
  if (kind === IMERG) {
    const end = micros(bundle?.when)
    if (!isImergCell(bundle) || !Number.isFinite(now) || end === null)
      return { code: "media_source_unqualified", message: "The retained IMERG cell is not qualified" }
    if (now < end) return { code: "media_source_future", message: "The IMERG accumulation window has not ended" }
    if (now - end > 36 * 3600 * 1000000)
      return { code: "media_source_stale", message: "The IMERG accumulation window ended more than 36 hours ago" }
    return null
  }
  if (kind === COASTAL) {
    const saved = bundle?.raw_signal_dump?.evidence
    const observed = micros(saved?.valid_time), captured = micros(saved?.retrieved_at)
    if (!isCoastalGauge(bundle) || !Number.isFinite(now) || observed === null || captured === null || observed > captured)
      return { code: "media_source_unqualified", message: "The retained gauge comparison is not qualified" }
    if (captured > now) return { code: "media_source_future", message: "The retained gauge capture is in the future" }
    if (now - observed > 6 * 3600 * 1000000)
      return { code: "media_source_stale", message: "The saved coastal observation is older than six hours" }
    return null
  }
  if (kind === NINO12) {
    if (!noaaCaptionMatches(draft, bundle))
      return { code: "media_source_unqualified", message: "The saved NOAA comparison is not qualified" }
    return noaaReportTiming(draft, nowMs)
  }
  if (kind === C3S_DAILY) {
    const timing = c3sDailySourceTiming(draft, nowMs)
    return timing.blocked ? { code: "media_source_unqualified", message: timing.message } : null
  }
  if (kind === AWC) {
    const evidence = bundle?.raw_signal_dump?.evidence, points = evidence?.points
    const captured = micros(evidence?.retrieved_at)
    if (!Number.isFinite(now) || evidence?.schema !== "awc-observed-airport-pair-v1"
        || !Array.isArray(points) || points.length !== 2 || captured === null
        || points[0]?.valid_time !== points[1]?.valid_time)
      return { code: "media_source_unqualified", message: "The retained airport observations are not qualified" }
    const observed = micros(points[0]?.valid_time)
    if (observed === null || observed % 60000000 !== 0 || observed > captured)
      return { code: "media_source_unqualified", message: "The retained airport observation time is not qualified" }
    if (captured > now || observed > now)
      return { code: "media_source_future", message: "The retained airport capture or observation is in the future" }
    if (now - observed > 2 * 3600 * 1000000)
      return { code: "media_source_stale", message: "The airport observations are older than two hours" }
    return null
  }
  if (kind === NWPS) {
    const evidence = bundle?.raw_signal_dump?.evidence
    const issued = micros(evidence?.issued_at), first = micros(evidence?.forecast_valid_at)
    if (issued === null || first === null || now < issued || now - issued > 6 * 3600 * 1000000
        || now >= first || first - now > 72 * 3600 * 1000000)
      return { code: "media_source_stale", message: "The saved river forecast is outside its current-source window" }
    return null
  }
  if (kind === CRW) {
    // Paired with crw_contract.fresh_day: product day 0-5 UTC days old.
    const day = bundle?.raw_signal_dump?.date
    if (typeof day !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(day) || micros(`${day}T00:00:00Z`) === null)
      return { code: "media_source_unqualified", message: "The retained CRW product day is not qualified" }
    const age = Math.floor(nowMs / 86400000) - Math.floor(Date.parse(`${day}T00:00:00Z`) / 86400000)
    if (age < 0) return { code: "media_source_future", message: "The CRW product day is in the future" }
    if (age > 5) return { code: "media_source_stale", message: "The CRW product day is older than the 0-5 day source window" }
    return null
  }
  if (kind === RADAR || kind === CHART) {
    // Paired with gist_published_media.currentness: radar 15 minutes, cone 6 hours (editorial ceilings).
    const s = draft.media_attachment.source
    const start = micros(kind === RADAR ? s?.frame_minute_utc : s?.issued_utc), until = micros(s?.useful_until)
    if (start === null || until === null) return { code: "media_source_unqualified", message: "The retained published time is not qualified" }
    if (now < start) return { code: "media_source_future", message: "The published image time is in the future" }
    if (now >= until) return { code: "media_published_stale", message: `The published image is past its editorial ceiling (${kind === RADAR ? "15 minutes for radar" : "6 hours for the forecast cone"})` }
    return null
  }
  if (kind === PM25) {
    const window = bundle?.raw_signal_dump?.forecast_window
    const [requested, retrieved, start, end] = ["requested_at", "retrieved_at", "valid_start", "valid_end"].map(key => micros(window?.[key]))
    if ([requested, retrieved, start, end].includes(null)) return { code: "media_source_unqualified", message: "The retained forecast window is not qualified" }
    if (!(requested <= retrieved) || retrieved > now) return { code: "media_source_future", message: "The forecast retrieval time is in the future or inconsistent" }
    if (now < start) return { code: "media_forecast_not_started", message: "The forecast day has not started" }
    if (now >= end) return { code: "media_forecast_ended", message: "The forecast day has ended" }
    if (now - requested > 24 * 3600 * 1000000) return { code: "media_forecast_request_old", message: "The forecast was requested more than 24 hours ago" }
    return null
  }
  if (kind === HOT10) {
    // Paired with hot10_contract.current_hold over every ranked row: local day current,
    // capture not in the future (5 minutes tolerance) and at most 12 hours old.
    const rows = bundle?.raw_signal_dump?.cities
    if (!Array.isArray(rows) || rows.length !== 10) return { code: "media_source_unqualified", message: "The retained Hot 10 bulletin is not qualified" }
    for (const row of rows) {
      const [start, end, retrieved] = ["valid_start", "valid_end", "retrieved_at"].map(key => micros(row?.[key]))
      if (start === null || end === null || retrieved === null || start >= end)
        return { code: "media_source_unqualified", message: "The retained Hot 10 bulletin is not qualified" }
      if (now >= end) return { code: "media_hot10_local_day_over", message: "A ranked city's forecast local day has ended" }
      if (now < start || retrieved > now + 5 * 60 * 1000000)
        return { code: "media_hot10_not_yet_valid", message: "A ranked city's forecast day has not started or its capture is in the future" }
      if (now - retrieved > 12 * 3600 * 1000000) return { code: "media_hot10_capture_stale", message: "A ranked forecast was captured more than 12 hours ago" }
    }
    return null
  }
  if (FAMILIES[kind]?.signalKind === "fire") {
    // Paired with fire_source_contract.freshness: the existing 0-2 UTC source-day rule.
    let rows
    try { rows = receipts(bundle).map(row => row?.acquired_at) } catch { rows = null }
    if (!rows || rows.some(value => typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00Z$/.test(value) || micros(value) === null))
      return { code: "media_source_unqualified", message: "A retained detection receipt is not qualified" }
    const minute = Math.floor(nowMs / 60000) * 60000, today = Math.floor(nowMs / 86400000)
    const results = rows.map(value => {
      const stamp = micros(value) / 1000
      if (stamp > minute) return "future"
      const days = today - Math.floor(stamp / 86400000)
      return days >= 0 && days <= 2 ? "fresh" : "stale"
    })
    if (results.includes("future")) return { code: "media_detection_future", message: "A detection's reported minute is in the future" }
    if (results.some(result => result !== "fresh")) return { code: "media_detection_stale", message: "A detection is older than the 0-2 UTC source-day window" }
    return null
  }
  return { code: "media_unsupported", message: "Unsupported attachment" }
}

function previewOrigin(request) {
  // Same confinement as the deployed temperature recheck in gist-temperature-media.js.
  const input = new URL(request.url), rawHost = (request.headers.get("host") || "").toLowerCase()
  if (process.env.VERCEL === "1") {
    const host = (process.env.VERCEL_URL || "").toLowerCase()
    const production = (process.env.VERCEL_PROJECT_PRODUCTION_URL || "").toLowerCase()
    const allowed = [host, production].filter(value => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.vercel\.app$/.test(value))
    if (input.protocol !== "https:" || !allowed.includes(input.hostname) || rawHost !== input.host)
      throw refusal("Open the protected dashboard to attach this graphic")
    return input.origin
  }
  const destination = new URL(`http://${rawHost}`)
  if (input.protocol !== "http:" || !["127.0.0.1", "localhost"].includes(input.hostname)
      || !["127.0.0.1", "localhost"].includes(destination.hostname)
      || destination.host !== rawHost || destination.port !== input.port)
    throw refusal("Graphic preview origin is unavailable")
  return destination.origin
}

const hazardResponseKeys = ["schema_version", "draft_id", "revision_identity", "policy_source_sha256", "preview_runtime_sha256",
  "media_kind", "media_descriptor", "media_descriptor_sha256", "png_base64", "png_sha256", "title", "delivery_text",
  "expanded_description", "scope", "source", "source_context", "posting_window", "width", "height", "publication_approved", "attachment"]

async function prepareHazardMedia(request, draft, kind, expectedMediaSha256, fetcher) {
  const origin = previewOrigin(request), headers = { "Content-Type": "application/json", Origin: origin }
  for (const name of ["authorization", "cookie", "x-vercel-protection-bypass"]) {
    const value = request.headers.get(name)
    if (value) headers[name] = value
  }
  const revision = { ...draftIdentity(draft), decision_revision: draft.decision_revision ?? 0 }
  const response = await fetcher(`${origin}/api/graphic_preview`, { method: "POST", headers,
    body: JSON.stringify({ draft_id: draft.id, expected_revision: revision, format: "png",
      expected_policy_source_sha256: manifest.identity.policy_source_sha256,
      expected_preview_runtime_sha256: manifest.runtime_sha256 }), cache: "no-store", redirect: "error",
    signal: AbortSignal.timeout(30000) })
  if (!response.ok || !response.headers.get("Content-Type")?.startsWith("application/json")) throw refusal("The saved graphic could not be rechecked")
  const reader = response.body.getReader(), chunks = []
  let total = 0
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      total += value.byteLength
      if (total > 1024 * 1024) throw refusal("Graphic response exceeds its limit")
      chunks.push(Buffer.from(value))
    }
  } finally { await reader.cancel() }
  const result = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(Buffer.concat(chunks)))
  const descriptor = result?.media_descriptor
  if (!exact(result, hazardResponseKeys) || result.schema_version !== 4 || result.draft_id !== draft.id
      || fingerprint(result.revision_identity) !== fingerprint(revision)
      || result.policy_source_sha256 !== manifest.identity.policy_source_sha256 || result.preview_runtime_sha256 !== manifest.runtime_sha256
      || result.publication_approved !== false || result.attachment !== false || result.media_kind !== kind
      || gistMediaKind(descriptor) !== kind || !validGistMedia(draft, descriptor)
      || result.media_descriptor_sha256 !== fingerprint(descriptor) || result.media_descriptor_sha256 !== expectedMediaSha256)
    throw refusal("The graphic changed; preview and review it again")
  const { image, description } = descriptor
  if (result.png_sha256 !== image.png_sha256 || result.delivery_text !== description.delivery_text
      || !wellFormed(result.expanded_description) || Buffer.byteLength(result.expanded_description, "utf8") !== description.full_bytes
      || digest(result.expanded_description) !== description.full_sha256
      || typeof result.png_base64 !== "string" || !/^[A-Za-z0-9+/]+={0,2}$/.test(result.png_base64))
    throw refusal("The graphic bytes or description changed")
  const png = Buffer.from(result.png_base64, "base64")
  if (png.length > MAX_PNG_BYTES || png.length < 24 || png.length !== image.byte_count || png.toString("base64") !== result.png_base64
      || !png.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))
      || png.readUInt32BE(16) !== 1200 || png.readUInt32BE(20) !== 1500 || digest(png) !== image.png_sha256)
    throw refusal("The graphic bytes changed; preview again")
  return descriptor
}

const storeResponseKeys = {
  4: hazardResponseKeys,
  5: ["schema_version", "draft_id", "revision_identity", "policy_source_sha256", "preview_runtime_sha256", "media_kind",
    "media_descriptor", "media_descriptor_sha256", "png_base64", "png_sha256", "title", "delivery_text", "expanded_description",
    "scope", "posting_window", "publication_approved", "attachment", "original_base64", "original_sha256", "original_mime",
    "inspection", "width", "height"],
}

async function previewJSON(request, draft, extra, fetcher) {
  const origin = previewOrigin(request), headers = { "Content-Type": "application/json", Origin: origin }
  for (const name of ["authorization", "cookie", "x-vercel-protection-bypass"]) {
    const value = request.headers.get(name)
    if (value) headers[name] = value
  }
  const revision = { ...draftIdentity(draft), decision_revision: draft.decision_revision ?? 0 }
  const response = await fetcher(`${origin}/api/graphic_preview`, { method: "POST", headers,
    body: JSON.stringify({ draft_id: draft.id, expected_revision: revision, format: "png", ...extra,
      expected_policy_source_sha256: manifest.identity.policy_source_sha256,
      expected_preview_runtime_sha256: manifest.runtime_sha256 }), cache: "no-store", redirect: "error",
    signal: AbortSignal.timeout(30000) })
  if (!response.ok || !response.headers.get("Content-Type")?.startsWith("application/json")) throw refusal("The saved graphic could not be rechecked")
  const reader = response.body.getReader(), chunks = []
  let total = 0
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      total += value.byteLength
      if (total > 1024 * 1024) throw refusal("Graphic response exceeds its limit")
      chunks.push(Buffer.from(value))
    }
  } finally { await reader.cancel() }
  return { result: JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(Buffer.concat(chunks))), revision }
}

async function prepareStoreMedia(request, draft, kind, expectedMediaSha256, retainedInputSha256, fetcher) {
  if (!isSHA(retainedInputSha256)) throw refusal("Select the retained source packet or published asset for this image", "media_retained_input_required")
  const { result, revision } = await previewJSON(request, draft, { retained_input_sha256: retainedInputSha256 }, fetcher)
  const descriptor = result?.media_descriptor, schema = kind === CRW ? 4 : 5
  if (!exact(result, storeResponseKeys[schema]) || result.schema_version !== schema || result.draft_id !== draft.id
      || fingerprint(result.revision_identity) !== fingerprint(revision)
      || result.policy_source_sha256 !== manifest.identity.policy_source_sha256 || result.preview_runtime_sha256 !== manifest.runtime_sha256
      || result.publication_approved !== false || result.attachment !== false || result.media_kind !== kind
      || gistMediaKind(descriptor) !== kind || !validGistMedia(draft, descriptor)
      || result.media_descriptor_sha256 !== fingerprint(descriptor) || result.media_descriptor_sha256 !== expectedMediaSha256)
    throw refusal("The graphic changed; preview and review it again")
  const reference = kind === CRW ? descriptor.source.packet_artifact_sha256 : descriptor.asset.manifest_sha256
  if (reference !== retainedInputSha256) throw refusal("The selected retained input changed; preview it again")
  const description = descriptor.description
  if (result.delivery_text !== description.delivery_text || !wellFormed(result.expanded_description)
      || Buffer.byteLength(result.expanded_description, "utf8") !== description.full_bytes
      || digest(result.expanded_description) !== description.full_sha256
      || typeof result.png_base64 !== "string" || !/^[A-Za-z0-9+/]+={0,2}$/.test(result.png_base64))
    throw refusal("The graphic bytes or description changed")
  const png = Buffer.from(result.png_base64, "base64")
  const [size, sha, width, height] = kind === CRW
    ? [descriptor.image.byte_count, descriptor.image.png_sha256, 1200, 1500]
    : [descriptor.asset.derivative_bytes, descriptor.asset.derivative_sha256, descriptor.asset.width, descriptor.asset.height]
  if (png.length !== size || png.length < 24 || png.toString("base64") !== result.png_base64
      || !png.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))
      || png.readUInt32BE(16) !== width || png.readUInt32BE(20) !== height || digest(png) !== sha || result.png_sha256 !== sha)
    throw refusal("The graphic bytes changed; preview again")
  if (kind !== CRW) {
    const original = Buffer.from(String(result.original_base64), "base64")
    if (original.length !== descriptor.asset.original_bytes || digest(original) !== descriptor.asset.original_sha256
        || result.original_sha256 !== descriptor.asset.original_sha256 || result.original_mime !== descriptor.asset.original_mime)
      throw refusal("The published original changed; retain and preview it again")
  }
  return descriptor
}

function riverClaims(bundle) {
  return bundle?.signal_kind === "river_flood" && Object.hasOwn(bundle.raw_signal_dump ?? {}, "nwps_index_hint")
}

async function prepareRiverMedia(request, draft, expectedMediaSha256, fetcher, retainedInputSha256) {
  if (!isSHA(expectedMediaSha256) || retainedInputSha256 !== null) throw refusal("Preview the river graphic from this draft's own packet")
  const {result, revision} = await previewJSON(request, draft, {}, fetcher)
  try {
    await validateGraphicResponse(result, { draft_id: draft.id, expected_revision: revision, format: "png",
      expected_policy_source_sha256: manifest.identity.policy_source_sha256,
      expected_preview_runtime_sha256: manifest.runtime_sha256 }, manifest)
    if (result.media_kind === NWPS && result.media_descriptor_sha256 === expectedMediaSha256
        && validGistMedia(draft, result.media_descriptor)) return result.media_descriptor
  } catch {
    throw refusal("The river graphic changed; preview it again")
  }
  throw refusal("The river graphic changed; preview it again")
}

export async function prepareGistMedia(request, draft, expectedMediaSha256, fetcher = globalThis.fetch, retainedInputSha256 = null) {
  const bundle = draft?.review_context?.two_bot?.bundle
  if (riverClaims(bundle)) return prepareRiverMedia(request, draft, expectedMediaSha256, fetcher, retainedInputSha256)
  if (gistNeedsRetainedInput(bundle)) {
    if (typeof expectedMediaSha256 !== "string" || !SHA.test(expectedMediaSha256)) throw refusal("Preview this exact graphic first")
    const kind = bundle.signal_kind === "regional_sst_anomaly" ? CRW : PRODUCTS[publishedProductFor(bundle)].kind
    return prepareStoreMedia(request, draft, kind, expectedMediaSha256, retainedInputSha256, fetcher)
  }
  const kind = gistHazardFamilyFor(bundle)
  if (!kind && gistHazardClaims(bundle)) throw refusal("This saved source has no reviewed post-image family")
  if (!kind) return prepareGistTemperatureMedia(request, draft, expectedMediaSha256, fetcher)
  if (typeof expectedMediaSha256 !== "string" || !SHA.test(expectedMediaSha256)) throw refusal("Preview this exact graphic first")
  return prepareHazardMedia(request, draft, kind, expectedMediaSha256, fetcher)
}
