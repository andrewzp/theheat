"""Build conservative cartographic IMERG tiles from pinned public map bytes.

No network, station lookup or weather data. The angular inset is an operating
exclusion, not a positional-accuracy warranty or administrative certification.
"""
from __future__ import annotations

import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from src.data.admin0_geography import (  # noqa: E402
    MARGIN, MAP_PATH, SCALE, SOURCE_BYTES, SOURCE_SHA256, Polygon, Rect,
    boxes_overlap, contains_box, intersects_box, polygons,
)


GEOGRAPHY = ROOT / "data/geography"
SOURCE = ROOT / "data" / MAP_PATH
TARGET = GEOGRAPHY / "imerg_country_tiles_v1.json"
SOURCE_COMMIT = "f1890d9f152c896d250a77557a5751a93d494776"


def tile_rectangle(column: int, row: int) -> Rect:
    x, y = (column - 180) * SCALE, (row - 90) * SCALE
    return x - MARGIN, y - MARGIN, x + SCALE + MARGIN, y + SCALE + MARGIN


def build_tiles(shapes: list[Polygon], unsupported: list[Rect]) -> list[list]:
    accepted: dict[tuple[int, int], set[str]] = {}
    for polygon in shapes:
        if not polygon.eligible:
            continue
        x0, y0, x1, y1 = polygon.bounds
        for column in range(max(0, x0 // SCALE + 180), min(360, x1 // SCALE + 181)):
            for row in range(max(30, y0 // SCALE + 90), min(150, y1 // SCALE + 91)):
                rect = tile_rectangle(column, row)
                if not contains_box(polygon, rect) or any(boxes_overlap(rect, box) for box in unsupported):
                    continue
                if any(other.feature != polygon.feature and intersects_box(other, rect) for other in shapes):
                    continue
                accepted.setdefault((column, row), set()).add(polygon.code)
    return [[column, row, next(iter(codes))] for (column, row), codes in sorted(accepted.items()) if len(codes) == 1]


def generate() -> bytes:
    raw = SOURCE.read_bytes()
    if len(raw) != SOURCE_BYTES or sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("geography_source_identity")
    country_bytes = (ROOT / "data/country_names.json").read_bytes()
    names = json.loads(country_bytes)["names"]
    shapes, unsupported = polygons(json.loads(raw, parse_float=Decimal), names)
    tiles = build_tiles(shapes, unsupported)
    if not tiles or len(tiles) > 43200:
        raise ValueError("geography_tile_population")
    document = {
        "schema": "theheat.imerg-cartographic-tiles/v1",
        "source": {"product": "Natural Earth 110m admin0", "version": "5.1.2",
                   "commit": SOURCE_COMMIT, "sha256": SOURCE_SHA256},
        "country_names_sha256": sha256(country_bytes).hexdigest(),
        "tile_degrees": 1, "angular_margin_degrees": .5,
        "latitude_band": [-60, 60], "tiles": tiles,
        "scope": "Inland cartographic context only; excluded borders, coasts, holes and ambiguous regions. "
                 "Not administrative certification, global coverage or a rainfall-area statistic.",
    }
    return (json.dumps(document, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = generate()
    if args.check:
        if not TARGET.is_file() or TARGET.is_symlink() or TARGET.read_bytes() != rendered:
            raise SystemExit("IMERG cartographic tiles stale. Run python scripts/gen_imerg_country_tiles.py")
    else:
        if TARGET.is_symlink() or GEOGRAPHY.is_symlink():
            raise ValueError("geography_output_refused")
        TARGET.write_bytes(rendered)
    doc = json.loads(rendered)
    print(json.dumps({"tiles": len(doc["tiles"]), "regions": len({r[2] for r in doc["tiles"]}),
                      "bytes": len(rendered), "sha256": sha256(rendered).hexdigest()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
