"""TheHeat's map drawn from the dated CHIRPS3 seasonal rank raster."""

from __future__ import annotations

import base64
from hashlib import sha256
from io import BytesIO
from itertools import groupby
import json
from pathlib import Path
from typing import cast

from src.commands import fews_seasonal_generation as fews, retain_fews_seasonal as report
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

TEMPLATE = "fews_chirps_seasonal_rank"
TEMPLATE_VERSION = "fews-chirps-rank-v1"
ADAPTER_VERSION = TEMPLATE_VERSION
TITLE = "Where rains hit record lows"
SCOPE = "South Sudan and nearby areas. Rank 1 in the June–September 1981–2026 CHIRPS3 series."
_BASE = ("https://data.chc.ucsb.edu/products/Early_Estimates/v3/Seasonal_Rainfall/"
         "observed/africa_east/jun_to_sep/")
RASTER_URL = _BASE + "tifs/archive/Rank_24PentAccum_2026_p54.tif"
LOG_URL = _BASE + "logs/log_eesr_current.txt"
RASTER_SHA = "3f8afcdcbe505a66b2144943f0edf0bf41cca9c7ebcd031c9f3705b4aa4b05c0"
LOG_SHA = "8119fea2b4af1940e782fe3ebbcc93ab47957b5938f50cd0d34c59e6b5d45c1c"
BOUNDARY_SHA = "6866c877d39cba9c357620878839b336d569f8c662d3cfab4cb1dbe2d39c977f"
GRID_SHA = "be102f117e2633fd7f16ed9396b1b7b4a293a581603468c3e61290c997573f4c"
OUTLINE_SHA = "0901f5a3e387056cab882933d2be02834c6870d7b2eb30f204e125d978d14480"
BOUNDARY = Path(__file__).resolve().parents[2] / "data/geography/ne_110m_admin_0_countries_v5_1_2.geojson"
_CROP = (25, 183, 295, 403)  # EPSG:4326, 23–36.5°E and 2–13°N.
_COLS, _ROWS = 270, 220
_WEST, _SOUTH = 23.0, 2.0
SOURCE = {
    "product": "CHIRPS3 final seasonal rainfall rank",
    "url": RASTER_URL, "revision_sha256": RASTER_SHA,
    "producer_log_sha256": LOG_SHA, "producer_log_url": LOG_URL,
    "credit": "UC Santa Barbara Climate Hazards Center / USGS",
    "data_citation": "https://doi.org/10.15780/G2JQ0P",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
    "boundary_sha256": BOUNDARY_SHA,
    "boundary_license": "https://www.naturalearthdata.com/about/terms-of-use/",
}


def _require(condition, code="fews_rank_map_evidence_changed"):
    if not condition:
        raise ValueError(code)


def crop_raster(raw: bytes, log: bytes) -> bytes:
    """Classify native cells at full source resolution, with rank 1 kept separate."""
    from PIL import Image, TiffImagePlugin

    _require(sha256(raw).hexdigest() == RASTER_SHA and sha256(log).hexdigest() == LOG_SHA)
    _require(b"CHIRPS3 Final Data: Jun_p1 1981 to Sep_p6 2026" in log
             and b"CHIRPS3 Prelim Data: NOT USED" in log
             and b"/Rank_24PentAccum_2026_p54.tif" in log)
    with Image.open(BytesIO(raw)) as image:
        if not isinstance(image, TiffImagePlugin.TiffImageFile):
            raise ValueError("fews_rank_map_evidence_changed")
        _require(image.mode == "F" and image.size == (605, 683)
                 and image.n_frames == 1 and image.tag_v2[33922] == (0.0, 0.0, 0.0, 21.75, 22.15, 0.0)
                 and abs(image.tag_v2[33550][0] - 0.05) < 1e-8
                 and abs(image.tag_v2[33550][1] - 0.05) < 1e-8)
        crop = image.crop(_CROP)
        values = cast(tuple[float, ...], crop.get_flattened_data())
    _require(len(values) == _COLS * _ROWS and all(value == -1 or 1 <= value <= 46 for value in values))
    # -1 is no assigned rank. Fractions and ties stay in "other ranks".
    return bytes(0 if value == -1 else 1 if value == 1 else 2 for value in values)


def country_outline() -> list[list[float]]:
    raw = BOUNDARY.read_bytes()
    _require(sha256(raw).hexdigest() == BOUNDARY_SHA)
    country, = [feature for feature in json.loads(raw)["features"]
                if feature["properties"].get("ISO_A3") == "SSD"]
    geometry = country["geometry"]
    _require(geometry["type"] == "Polygon" and len(geometry["coordinates"]) == 1)
    outline = geometry["coordinates"][0]
    _require(outline[0] == outline[-1] and all(
        _WEST <= lon <= 36.5 and _SOUTH <= lat <= 13.0 for lon, lat in outline))
    return outline


def graphic_spec(bundle: dict, raw: bytes, log: bytes) -> dict:
    story = StoryBundle(**bundle)
    _require(story.signal_kind == fews.KIND and story.event_id == fews.EVENT_ID
             and story.raw_signal_dump["source"] == report.SOURCE)
    evidence = {"schema_version": 1, "synthetic": False, "event_id": fews.EVENT_ID,
                "scope": SCOPE, "source": dict(SOURCE), "rank_bins": base64.b64encode(crop_raster(raw, log)).decode("ascii"),
                "outline": country_outline(), "input_binding": {"adapter_version": ADAPTER_VERSION,
                "bundles": [{"bundle": bundle, "bundle_sha256": fingerprint(bundle)}]}}
    validate(evidence)
    return dict(template=TEMPLATE, expected_evidence_sha256=fingerprint(evidence), evidence=evidence)


def validate(evidence):
    _require(set(evidence) == {"schema_version", "synthetic", "event_id", "scope", "source", "rank_bins",
                               "outline", "input_binding"}
             and type(evidence["schema_version"]) is int and evidence["schema_version"] == 1
             and evidence["synthetic"] is False and evidence["event_id"] == fews.EVENT_ID
             and evidence["scope"] == SCOPE and evidence["source"] == SOURCE)
    grid = base64.b64decode(evidence["rank_bins"], validate=True)
    _require(len(grid) == _COLS * _ROWS and sha256(grid).hexdigest() == GRID_SHA
             and fingerprint(evidence["outline"]) == OUTLINE_SHA)
    binding = evidence["input_binding"]
    _require(set(binding) == {"adapter_version", "bundles"} and binding["adapter_version"] == ADAPTER_VERSION
             and len(binding["bundles"]) == 1)
    saved, = binding["bundles"]
    story = StoryBundle(**saved["bundle"])
    _require(saved["bundle_sha256"] == fingerprint(saved["bundle"]) and story.signal_kind == fews.KIND
             and story.event_id == fews.EVENT_ID and story.raw_signal_dump["source"] == report.SOURCE)
    return evidence


def caption_matches(text, evidence):
    bundle = evidence["input_binding"]["bundles"][0]["bundle"]
    return fews.copy_hold(text, StoryBundle(**bundle)) is None


def alt_text(_evidence):
    return ("Map of South Sudan and nearby areas, June to September 2026. Orange cells had their lowest "
            "seasonal rainfall in 46 years. Slate shows other ranks. The white outline marks South Sudan. "
            "Seasonal totals are estimates from rain gauges and "
            "satellite observations. Source: Climate Hazards Center and USGS, CHIRPS3 Final "
            "(CC BY 4.0, doi.org/10.15780/G2JQ0P). Boundary: Natural Earth.")


def draw(drawing, evidence, text, colors):
    from reportlab.graphics.shapes import Circle, Path as VectorPath, PolyLine, Rect
    from reportlab.lib.colors import HexColor

    palette = [HexColor(value) for value in ("#17212B", "#E78F4D", "#3C596B")]
    grid = base64.b64decode(evidence["rank_bins"], validate=True)
    left, bottom, cell = 56.0, 350.0, 1088 / _COLS
    drawing.add(Rect(left, bottom, _COLS * cell, _ROWS * cell, fillColor=palette[2], strokeColor=None))
    overlays = {value: VectorPath(fillColor=palette[value], strokeColor=None) for value in (0, 1)}
    for row in range(_ROWS):
        x = left
        y = bottom + (_ROWS - row - 1) * cell
        for value, run in groupby(grid[row * _COLS:(row + 1) * _COLS]):
            width = sum(1 for _ in run) * cell
            if value in overlays:
                path = overlays[value]
                path.moveTo(x, y)
                path.lineTo(x + width, y)
                path.lineTo(x + width, y + cell)
                path.lineTo(x, y + cell)
                path.closePath()
            x += width
    for path in overlays.values():
        if path.points:
            drawing.add(path)

    def point(lon, lat):
        return left + (lon - _WEST) * 20 * cell, bottom + (lat - _SOUTH) * 20 * cell

    line = [coordinate for lon, lat in evidence["outline"] for coordinate in point(lon, lat)]
    drawing.add(PolyLine(line, strokeColor=colors["bg"], strokeWidth=8))
    drawing.add(PolyLine(line, strokeColor=colors["text"], strokeWidth=3))
    x, y = point(31.6, 4.8)
    drawing.add(Circle(x, y, 5, fillColor=colors["text"], strokeColor=colors["bg"], strokeWidth=3))
    drawing.add(Rect(x + 12, y - 23, 111, 46, fillColor=colors["bg"], strokeColor=None))
    text(x + 19, y - 12, "Juba", 40)
    text(56, 1325, TITLE, 62)
    text(56, 1266, "South Sudan | Jun–Sep 2026", 40, "muted")
    for bucket, y, label in ((1, 265, "Rank 1: lowest since 1981"), (2, 213, "Other ranks")):
        drawing.add(Rect(56, y, 40, 37, fillColor=palette[bucket], strokeColor=None))
        text(114, y + 1, label, 40)
    text(56, 158, "CHIRPS3 Final estimates | CC BY 4.0", 40, "muted")
    text(56, 105, "UCSB Climate Hazards Center / USGS", 40, "muted")
    text(56, 52, "South Sudan outline: Natural Earth", 40, "muted")
