"""Conservative cartographic labels from TheHeat's pinned Natural Earth map."""

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
import json
import math
import re

from src.data.places import DATA, _registry_text


MAP_PATH = "geography/ne_110m_admin_0_countries_v5_1_2.geojson"
SOURCE_SHA256 = "6866c877d39cba9c357620878839b336d569f8c662d3cfab4cb1dbe2d39c977f"
SOURCE_BYTES = 838726
TINY_PATH = "geography/ne_50m_admin_0_tiny_countries_v5_1_1.geojson"
TINY_SHA256 = "e44d2a67feed7fd0c74b4b2c0342ade1983c038e43e32acc461c82bfa6538009"
TINY_BYTES = 276247
SCALE = 1_000_000
MARGIN = SCALE // 2
Point = tuple[int, int]
Rect = tuple[int, int, int, int]
Ring = tuple[Point, ...]


def cross(a: Point, b: Point, p: Point) -> int:
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def on_segment(a: Point, b: Point, p: Point) -> bool:
    return (cross(a, b, p) == 0 and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
            and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))


def touching(a: Point, b: Point, c: Point, d: Point) -> bool:
    x, y, z, w = cross(a, b, c), cross(a, b, d), cross(c, d, a), cross(c, d, b)
    if ((x > 0 > y or y > 0 > x) and (z > 0 > w or w > 0 > z)):
        return True
    return (x == 0 and on_segment(a, b, c) or y == 0 and on_segment(a, b, d)
            or z == 0 and on_segment(c, d, a) or w == 0 and on_segment(c, d, b))


def relation(point: Point, ring: Ring) -> int:
    """Strict inside=1, boundary=0, outside=-1, with exact integer predicates."""
    inside = False
    for a, b in zip(ring, ring[1:]):
        if on_segment(a, b, point):
            return 0
        if (a[1] > point[1]) != (b[1] > point[1]):
            if (cross(a, b, point) > 0) == (b[1] > a[1]):
                inside = not inside
    return 1 if inside else -1


def corners(rect: Rect) -> tuple[Point, ...]:
    x0, y0, x1, y1 = rect
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def in_box(point: Point, rect: Rect) -> bool:
    return rect[0] <= point[0] <= rect[2] and rect[1] <= point[1] <= rect[3]


def boxes_overlap(a: Rect, b: Rect) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def ring_touches_box(ring: Ring, rect: Rect) -> bool:
    points = corners(rect)
    edges = tuple(zip(points, points[1:] + points[:1]))
    return any(in_box(a, rect) or any(touching(a, b, c, d) for c, d in edges)
               for a, b in zip(ring, ring[1:]))


@dataclass(frozen=True)
class Polygon:
    feature: int
    code: str
    eligible: bool
    rings: tuple[Ring, ...]
    bounds: Rect


def polygon_relation(point: Point, polygon: Polygon) -> int:
    outer = relation(point, polygon.rings[0])
    if outer <= 0:
        return outer
    for hole in polygon.rings[1:]:
        result = relation(point, hole)
        if result >= 0:
            return 0 if result == 0 else -1
    return 1


def contains_box(polygon: Polygon, rect: Rect) -> bool:
    # Corners alone miss concave inlets, interior holes and boundary crossings.
    return (all(polygon_relation(point, polygon) == 1 for point in corners(rect))
            and not any(ring_touches_box(ring, rect) for ring in polygon.rings))


def intersects_box(polygon: Polygon, rect: Rect) -> bool:
    if not boxes_overlap(polygon.bounds, rect):
        return False
    return (any(polygon_relation(point, polygon) >= 0 for point in corners(rect))
            or any(ring_touches_box(ring, rect) for ring in polygon.rings))


def coordinate(value) -> int:
    if type(value) not in (int, Decimal):
        raise ValueError("geography_coordinate_type")
    scaled = Decimal(value) * SCALE
    if not scaled.is_finite() or scaled != scaled.to_integral_value():
        raise ValueError("geography_coordinate_precision")
    return int(scaled)


def polygons(document, names: dict[str, str]) -> tuple[list[Polygon], list[Rect]]:
    result, unsupported = [], []
    if document.get("type") != "FeatureCollection" or not 100 <= len(document["features"]) <= 300:
        raise ValueError("geography_document_shape")
    for index, feature in enumerate(document["features"]):
        props, geometry = feature["properties"], feature["geometry"]
        code = props.get("ISO_A2_EH")
        eligible = (isinstance(code, str) and re.fullmatch(r"[A-Z]{2}", code) is not None
                    and code in names and props.get("TYPE") in {"Sovereign country", "Country"}
                    and props.get("FCLASS_ISO") == "Admin-0 country"
                    and type(props.get("BRK_DIFF")) is int and props["BRK_DIFF"] == 0
                    and not props.get("NOTE_BRK"))
        kind = geometry.get("type")
        groups = ([geometry["coordinates"]] if kind == "Polygon" else geometry["coordinates"]
                  if kind == "MultiPolygon" else None)
        if groups is None:
            raise ValueError("geography_geometry_type")
        for group in groups:
            rings = tuple(tuple((coordinate(p[0]), coordinate(p[1])) for p in ring) for ring in group)
            if not rings or any(len(ring) < 4 or ring[0] != ring[-1] for ring in rings):
                raise ValueError("geography_ring_shape")
            points = [p for ring in rings for p in ring]
            if any(abs(x) > 180 * SCALE or abs(y) > 90 * SCALE for x, y in points):
                raise ValueError("geography_coordinate_bounds")
            bounds = (min(p[0] for p in points), min(p[1] for p in points),
                      max(p[0] for p in points), max(p[1] for p in points))
            if any(abs(a[0] - b[0]) > 180 * SCALE for ring in rings for a, b in zip(ring, ring[1:])):
                unsupported.append(bounds)
                continue
            result.append(Polygon(index, code if isinstance(code, str) else "", eligible, rings, bounds))
    return result, unsupported


def _map_document(path: str, size: int, digest: str) -> dict:
    with (DATA / path).open("rb") as source:
        raw = source.read(size + 1)
    if len(raw) != size or sha256(raw).hexdigest() != digest:
        raise ValueError("geography_source_identity")
    return json.loads(raw, parse_float=Decimal)


@lru_cache(maxsize=1)
def _country_map() -> tuple[tuple[Polygon, ...], tuple[Rect, ...], dict[str, str]]:
    names = json.loads(_registry_text("country_names.json"))["names"]
    shapes, unsupported = polygons(_map_document(MAP_PATH, SOURCE_BYTES, SOURCE_SHA256), names)
    return tuple(shapes), tuple(unsupported), names


@lru_cache(maxsize=1)
def _tiny_country_points() -> tuple[tuple[str, Point], ...]:
    document = _map_document(TINY_PATH, TINY_BYTES, TINY_SHA256)
    points = []
    for feature in document["features"]:
        geometry = feature["geometry"]
        if geometry["type"] != "Point":
            raise ValueError("geography_tiny_country_geometry")
        longitude, latitude = geometry["coordinates"]
        points.append((feature["properties"]["ISO_A2_EH"], (coordinate(longitude), coordinate(latitude))))
    return tuple(points)


def country_at(latitude: float, longitude: float) -> tuple[str, str] | None:
    """Approximate an inland country without choosing across a nearby border.

    The same half-degree exclusion used in the IMERG map applies to competing
    countries and unresolved features. Coastlines alone do not rule out the
    country if the observed point is strictly inside its mapped land.
    """
    if not (math.isfinite(latitude) and math.isfinite(longitude)):
        return None
    if not (-90 < latitude < 90 and -180 + MARGIN / SCALE < longitude < 180 - MARGIN / SCALE):
        return None
    shapes, unsupported, names = _country_map()
    x, y = point = (round(longitude * SCALE), round(latitude * SCALE))
    area = (x - MARGIN, y - MARGIN, x + MARGIN, y + MARGIN)
    if any(boxes_overlap(area, bounds) for bounds in unsupported):
        return None
    containing = [shape for shape in shapes
                  if shape.eligible and in_box(point, shape.bounds) and polygon_relation(point, shape) == 1]
    if len(containing) != 1:
        return None
    match, = containing
    if any(shape.feature != match.feature and intersects_box(shape, area) for shape in shapes):
        return None
    # The coarse polygons omit some enclaves. A point layer can screen
    # nearby country assertions, but cannot establish polygon membership.
    if any(code != match.code and in_box(small, area) for code, small in _tiny_country_points()):
        return None
    return match.code, names[match.code]
