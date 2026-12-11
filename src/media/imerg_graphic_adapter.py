"""A single retained, completed NASA IMERG cell, with no extrapolated weather."""
from __future__ import annotations

from datetime import datetime
from math import hypot

from src.data import rainfall_grid
from src.editorial.revisions import fingerprint
from src.media import fire_map_graphic_adapter as locator

TEMPLATE = "imerg_daily_cell"
TEMPLATE_VERSION = "p31-imerg-cell-locator-1"
ADAPTER_VERSION = "p31-imerg-grid-1"
SOURCE = "NASA IMERG Late daily V07C"
TITLE = "Satellite precipitation estimate"
SCOPE = "One 0.1° cell. The map shows location only. Precipitation phase and neighboring values are unknown."


def graphic_spec(bundle, *, synthetic=False):
    # The archival recipe has no wall-clock inputs. Approval and upload
    # independently check the same completed window against the current clock.
    end = datetime.fromisoformat(bundle["when"].replace("Z", "+00:00"))
    retained = rainfall_grid.validate_bundle(bundle, now=end)
    window = bundle["raw_signal_dump"]["rainfall_window"]
    context = {
        "kind": TEMPLATE,
        "region": rainfall_grid.region(retained["column"], retained["row"])[1],
        "source_date": retained["source_date"],
        "accumulation_start": window["accumulation_start"],
        "accumulation_end": window["accumulation_end"],
        "estimate_mm": bundle["headline_metric"]["value"],
        "center": window["footprint"]["center"],
    }
    return {"template": TEMPLATE, "evidence": {"context": context, "synthetic": synthetic, "scope": SCOPE},
            "expected_evidence_sha256": fingerprint(context)}


def coordinates(center):
    lat, lon = center
    return f"{abs(lat):.2f}° {'S' if lat < 0 else 'N'} · {abs(lon):.2f}° {'W' if lon < 0 else 'E'}"


def delivery_text(evidence):
    context = evidence["context"]
    return ("Synthetic data. " if evidence["synthetic"] else "") + (
        f"{SOURCE} estimated {context['estimate_mm']:.1f} mm liquid-water-equivalent precipitation "
        f"in one 0.1° cell in {context['region']} ({coordinates(context['center'])}) on "
        f"{context['source_date']} UTC. Cyan marks this cell. The land outline shows location only; "
        "no values for neighboring cells or precipitation phase are shown."
    )


def full_description(evidence):
    context = evidence["context"]
    return (f"{delivery_text(evidence)} The 24-hour UTC window is {context['accumulation_start']} to "
            f"{context['accumulation_end']}. Source: {rainfall_grid.SOURCE_URL}. "
            "Retrieval time is unavailable. Land outlines: Natural Earth 4.1.0.")


def draw_cell(canvas, evidence):
    """North-up angular locator; the outline ring is only a location marker."""
    context = evidence["context"]
    lat, lon = context["center"]
    teal, foreground, secondary = "#59ddf2", "#e7f3fc", "#b0c6d8"
    canvas.text((64, 88), "THEHEAT · SATELLITE ESTIMATE", size=50, fill=teal)
    if evidence["synthetic"]:
        canvas.text((64, 153), "SYNTHETIC DATA", size=42, fill="#ffb38a")
    canvas.wrapped(64, 242, context["region"], size=69, fill=foreground, lines=2, pitch=80)
    canvas.text((64, 467), f"{context['estimate_mm']:.1f} mm", size=140, fill=teal)
    canvas.text((64, 544), f"24 hours on {context['source_date']} UTC", size=49, fill=foreground)

    x0, y0, x1, y1 = 64, 590, 1136, 1130
    rings, _ = locator.basemap()
    # An inland close-up can have no coastline at all. Expand deterministically
    # until there is enough geographic context to place the marked cell.
    for span in (20, 40, 80, 120):
        scale = (x1 - x0) / span
        half_y = (y1 - y0) / (2 * scale)
        center_lat = min(90 - half_y, max(-90 + half_y, lat))
        bounds = (lon - span / 2, center_lat - half_y, lon + span / 2, center_lat + half_y)
        segments = list(locator.clipped_segments(rings, bounds))
        if sum(hypot(c - a, d - b) for a, b, c, d in segments) * scale >= 280:
            break
    else:
        locator.require(False, "graphic_map_basemap_unavailable")

    def project(x, y):
        return (x0 + (x - bounds[0]) * scale, y1 - (y - bounds[1]) * scale)

    canvas.draw.rectangle((x0, y0, x1, y1), fill="#12263b", outline="#39546b", width=2)
    for a, b, c, d in segments:
        canvas.draw.line([project(a, b), project(c, d)], fill="#809bb0", width=4)
    x, y = project(lon, lat)
    canvas.draw.rectangle((*project(lon - .05, lat + .05), *project(lon + .05, lat - .05)), fill=teal)
    canvas.draw.ellipse((x - 24, y - 24, x + 24, y + 24), outline=teal, width=4)
    canvas.draw.rectangle((64, 1153, 106, 1195), fill=teal)
    canvas.text((128, 1192), "One 0.1° cell · " + coordinates(context["center"]), size=44, fill=foreground)
    canvas.text((64, 1270), "Map shows location only", size=46, fill=secondary)
    canvas.text((64, 1356), "Source: " + SOURCE, size=44, fill=foreground)
    canvas.text((64, 1420), "Liquid-water-equivalent depth", size=44, fill=secondary)
    canvas.text((64, 1476), "Land outlines: Natural Earth", size=42, fill=secondary)
