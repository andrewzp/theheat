// Mirrors the native Python recipe; browser display grants no source or posting authority.
export const IMERG = "gist_imerg_daily_cell_v1"
export const IMERG_SCHEMA = "nasa-imerg-late-daily-grid-cell-v1"
export const IMERG_SIGNAL = "satellite_precipitation_report"
export const IMERG_SOURCE = "NASA IMERG Late daily V07C"
export const IMERG_TEMPLATE = "imerg_daily_cell"
export const IMERG_FAMILY = Object.freeze({
  template: IMERG_TEMPLATE, templateVersion: "p31-imerg-cell-locator-1", adapterVersion: "p31-imerg-grid-1",
  derivation: "imerg_cell_delivery_v1", signalKind: IMERG_SIGNAL, products: [IMERG_SCHEMA],
  files: ["src/media/gist_media.py", "src/media/gist_hazard_media.py", "src/media/canonical_png.py",
    "src/media/fonts/DejaVuSansMono.ttf", "src/media/evidence_graphic.py", "src/media/imerg_graphic_adapter.py",
    "src/media/fire_map_graphic_adapter.py", "src/media/maps/ne_110m_land_v4_1_0.json", "src/media/maps/manifest.json",
    "src/data/rainfall_grid.py", "src/data/rainfall_supply.py", "src/data/places.py",
    "src/data/registry/country_names.json", "src/data/registry/geography/imerg_country_tiles_v1.json",
    "src/data/json_evidence.py", "src/two_bot/types.py", "src/editorial/revisions.py"],
  source: ["bundle_sha256", "evidence_sha256", "source_product", "source_sha256", "window_sha256",
    "source_date", "accumulation_start", "accumulation_end"],
})

export function isImergCell(bundle) {
  return bundle?.signal_kind === IMERG_SIGNAL && bundle.raw_signal_dump?.report_schema === IMERG_SCHEMA
}
