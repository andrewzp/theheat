"""Original precipitation map of qualified cells from one NASA IMERG daily frame."""

from datetime import date
import os

from src.data import rainfall_grid, rainfall_observed
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

FLAG = "THEHEAT_IMERG_AUTOMATIC_GRAPHIC"
RECIPE = "imerg_automatic_graphic"
KIND = "imerg-adjacent-precipitation-v1"
_INK, _MUTED, _BACKGROUND = "#F4F8FB", "#B9C8D9", "#101B2B"
_COLORS = ("#77D3E7", "#B3A0F1", "#FFB875")
_DIRECTIONS = {(-1, 0): "west", (0, -1): "south", (0, 1): "north", (1, 0): "east"}


def enabled() -> bool:
    return os.environ.get(FLAG) == "1" and rainfall_observed.settings_hold() is None


def admission_enabled() -> bool:
    return (enabled() and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main")


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def contextual(bundle: dict) -> bool:
    raw = bundle.get("raw_signal_dump") if isinstance(bundle, dict) else None
    return isinstance(raw, dict) and raw.get("report_schema") == rainfall_grid.CONTEXT_SCHEMA


def _amount(value: float) -> str:
    return f"{value:.1f}".removesuffix(".0")


def render(bundle: dict, *, now=None) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    evidence = rainfall_grid.validate_bundle(bundle, now=now)
    if evidence["schema"] != rainfall_grid.CONTEXT_SCHEMA:
        raise ValueError("imerg_graphic_neighborhood_required")
    column, row = evidence["column"], evidence["row"]
    _, region = rainfall_grid.region(column, row)
    latitude, longitude = rainfall_grid.coordinates(column, row)
    observed = date.fromisoformat(evidence["source_date"])
    day = f"{observed.day} {rainfall_grid.MONTHS[observed.month - 1]} {observed.year}"
    lead = _amount(evidence["mm_per_day"])
    cells = {(0, 0): lead}
    for cell in evidence["neighbors"]:
        offset = cell["column"] - column, cell["row"] - row
        cells[offset] = _amount(cell["mm"])

    canvas = _Canvas(_BACKGROUND)
    canvas.text((64, 115), "THEHEAT / DAILY PRECIPITATION", size=43, fill=_COLORS[0])
    canvas.text((64, 234), f"{lead} mm", size=96, fill=_INK)
    canvas.text((64, 329), region, size=55, fill=_INK)
    canvas.text((64, 413), f"{day} UTC · 24 hours", size=44, fill=_MUTED)
    canvas.text((64, 490), "Water-equivalent precipitation", size=44, fill=_MUTED)

    left, top, pitch = 282, 540, 212
    canvas.text((140, 607), "N", size=46, fill=_INK, anchor="ms")
    canvas.draw.polygon(((140, 627), (120, 673), (160, 673)), fill=_INK)
    for east in range(-1, 2):
        for north in range(-1, 2):
            x, y = left + (east + 1) * pitch, top + (1 - north) * pitch
            label = cells.get((east, north))
            if label is None:
                canvas.draw.rectangle((x, y, x + pitch - 8, y + pitch - 8), outline="#41546A", width=3)
                continue
            amount = float(label)
            fill = _COLORS[2] if amount >= 300 else _COLORS[1] if amount >= 200 else _COLORS[0]
            outline, width = (_INK, 7) if (east, north) == (0, 0) else (fill, 1)
            canvas.draw.rectangle((x, y, x + pitch - 8, y + pitch - 8), fill=fill, outline=outline, width=width)
            canvas.text((x + 102, y + 120), label, size=48, fill=_BACKGROUND, anchor="ms", maxwidth=182)

    canvas.text((64, 1247), "Selected 0.1° cells · depth in mm", size=42, fill=_MUTED)
    for x, color, label in zip((64, 431, 798), _COLORS, ("150–199.9", "200–299.9", "300+ mm"), strict=True):
        canvas.draw.rectangle((x, 1301, x + 30, 1331), fill=color)
        canvas.text((x + 46, 1333), label, size=42, fill=_INK, maxwidth=266)
    canvas.text((64, 1436), "NASA satellite estimates · IMERG Late V07C", size=42, fill=_MUTED)

    neighbors = ", ".join(f"{_DIRECTIONS[offset]} cell {value} mm"
                          for offset, value in cells.items() if offset != (0, 0))
    alt = (
        f"Map of selected 0.1-degree grid cells in {region}, with north at the top. "
        f"NASA satellite estimates for the 24 hours of {day} UTC, in millimeters of water-equivalent "
        f"precipitation. The outlined center cell at {latitude:.2f} degrees latitude and "
        f"{longitude:.2f} degrees longitude estimated {lead} mm. Adjacent estimates: {neighbors}. "
        f"Source: NASA GPM IMERG Late V07C. {rainfall_grid.SOURCE_URL}"
    )
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str, *, now=None) -> dict:
    if not contextual(bundle) or rainfall_observed.claim_failures(text, bundle, now=now):
        raise ValueError("imerg_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle, now=now))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != rainfall_grid.KIND or "media_attachment" in draft:
        raise ValueError("imerg_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, copy = context["two_bot"]["bundle"], draft["text"]
    if (not contextual(bundle) or bundle.get("event_id") != draft.get("event_id")
            or rainfall_observed.claim_failures(copy, bundle)):
        raise ValueError("imerg_graphic_copy_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, copy, png, alt):
        raise ValueError("imerg_graphic_recipe_changed")
    return png, alt
