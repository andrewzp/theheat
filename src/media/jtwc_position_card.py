"""An observed cyclone center on the same longitude scale as the historical sample."""

from collections import Counter
import os

from src.data import cyclone_rarity as rarity
from src.data.cyclone_wind import wind_instant
from src.editorial import jtwc_position_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

FLAG = "THEHEAT_JTWC_SOUTH_PACIFIC_AUTOMATIC_GRAPHIC"
RECIPE = "jtwc_position_automatic_graphic"
KIND = "jtwc-south-pacific-position-card-v1"
_BACKGROUND = "#101722"
_INK = "#F5F7FA"
_MUTED = "#C5D2E6"
_GRID = "#455979"
_HISTORICAL = "#84B0E4"
_RARE = "#FFB36E"
_CURRENT = "#89E3E4"


def enabled() -> bool:
    return os.environ.get(FLAG) == "1" and story.enabled()


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import MAX_DELIVERY, _Canvas

    observation = story.validate_bundle(bundle)
    clock = wind_instant(observation.wind.analyzed_at)
    if clock is None:
        raise ValueError("jtwc_graphic_analysis_time_unavailable")
    compare, center = observation.comparison, observation.center
    points = rarity.comparison_longitudes(compare)
    boundary = 10 * (360 - rarity.LONGITUDE_BOUNDARY_W)
    if len(points) != compare.storm_count or sum(point > boundary for point in points) != compare.eastern_count:
        raise ValueError("jtwc_graphic_archive_changed")
    actual = (360 + center.lon) * 10
    low = min(1300, ((min(points) - 1) // 100) * 100)
    high = max(2400, ((max(max(points), actual) // 100) + 1) * 100)
    if low < 1100 or high > 2800:
        raise ValueError("jtwc_graphic_longitude_window_unavailable")

    left, right = 76, 1124
    axis_y, plot_top = 1120, 742
    canvas = _Canvas(_BACKGROUND)

    def x(longitude: float) -> int:
        return left + round((right - left) * (longitude - low) / (high - low))

    month = story._MONTHS[compare.month - 1]
    meridian = f"{rarity.LONGITUDE_BOUNDARY_W}°W"
    observed_longitude = f"{-center.lon:g}°W"
    analyzed_day = f"{clock.day} {story._MONTHS[clock.month - 1][:3]} {clock.year}"
    canvas.text((64, 102), "THEHEAT / SOUTH PACIFIC", size=43, fill=_RARE)
    canvas.text((64, 229), f"Cyclone {observation.name}", size=87, fill=_INK)
    canvas.text((64, 307), "An unusually far-east center", size=53, fill=_MUTED)
    canvas.text((64, 462), f"{compare.eastern_count} of {compare.storm_count}", size=117, fill=_RARE)
    canvas.text((64, 533), f"{month} storm centers east of {meridian}", size=48, fill=_INK)
    canvas.text((64, 596), f"with winds of at least {rarity.MIN_WIND_KT} knots", size=44, fill=_MUTED)

    canvas.draw.rectangle((x(boundary), plot_top, right, axis_y), fill="#26303D")
    canvas.draw.line((x(boundary), plot_top, x(boundary), axis_y), fill=_RARE, width=3)
    canvas.text((64, 701), f"JTWC center at {observed_longitude}", size=43, fill=_CURRENT)
    center_x = x(actual)
    canvas.draw.polygon(((center_x - 14, 712), (center_x + 14, 712), (center_x, 737)), fill=_CURRENT)

    # Right-closed five-degree bins keep a center exactly on the meridian on the western side.
    bins = Counter((position - 1) // 50 * 50 + 25 for position in points)
    pitch = min(32, (axis_y - plot_top - 24) // max(bins.values()))
    radius = min(12, (pitch - 4) // 2)
    if radius < 7:
        raise ValueError("jtwc_graphic_dots_too_dense")
    for midpoint, count in sorted(bins.items()):
        px = x(midpoint)
        color = _RARE if midpoint > boundary else _HISTORICAL
        for row in range(count):
            py = axis_y - 22 - pitch * row
            canvas.draw.ellipse((px - radius, py - radius, px + radius, py + radius), fill=color)

    canvas.draw.line((left, axis_y, right, axis_y), fill=_GRID, width=4)
    ticks = (1400, 1800, boundary, 2400)
    for tick in ticks:
        px = x(tick)
        label = f"{tick // 10}°E" if tick < 1800 else "180°" if tick == 1800 else f"{360 - tick // 10}°W"
        label_x = min(max(px, 129), 1071)
        canvas.draw.line((px, axis_y, px, axis_y + 12), fill=_GRID, width=3)
        canvas.text((label_x, 1159), label, size=42, fill=_MUTED, anchor="mt", maxwidth=126)

    canvas.text((64, 1253), "5° bins · One easternmost center per storm", size=42, fill=_INK)
    canvas.text((64, 1336), f"NOAA IBTrACS / JTWC · {compare.first_year}–{compare.last_year}", size=42, fill=_MUTED)
    canvas.text((64, 1420), f"{analyzed_day}, {clock:%H:%M} UTC · Estimated {observation.wind.wind_kt} kt", size=42, fill=_MUTED)
    alt = (
        f"South Pacific longitude chart for Cyclone {observation.name}. A triangle marks JTWC's analyzed center "
        f"at {abs(center.lat):g} degrees south, {-center.lon:g} degrees west on {analyzed_day} at {clock:%H:%M} UTC, "
        f"with estimated one-minute sustained winds of {observation.wind.wind_kt} knots and stated position accuracy "
        f"within {center.accuracy_nm} nautical miles. Each dot shows one storm's easternmost {month} center in a five-degree "
        f"longitude bin, using positions where its winds "
        f"were at least {rarity.MIN_WIND_KT} knots. Orange dots mark the {compare.eastern_count} of {compare.storm_count} "
        f"centers east of {rarity.LONGITUDE_BOUNDARY_W} degrees west in NOAA's {compare.first_year} to {compare.last_year} "
        f"IBTrACS sample of JTWC tracks. Current source: {observation.wind.product_url}. Historical source: {rarity.ARCHIVE_URL}"
    )
    if len(alt.encode("utf-8")) > MAX_DELIVERY:
        raise ValueError("jtwc_graphic_description_too_long")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, image: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, image, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle):
        raise ValueError("jtwc_graphic_copy_changed")
    image, alt = render(bundle)
    return _recipe(bundle, text, image, alt)


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("jtwc_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle = context["two_bot"]["bundle"]
    text = draft["text"]
    if (not isinstance(bundle, dict) or draft.get("event_id") != bundle.get("event_id")
            or story.claims_hold(text, bundle)):
        raise ValueError("jtwc_graphic_copy_changed")
    image, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, image, alt):
        raise ValueError("jtwc_graphic_recipe_changed")
    return image, alt
