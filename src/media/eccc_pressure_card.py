"""The official Newfoundland pressure comparison rendered from the exact draft evidence."""

from datetime import date
from decimal import Decimal
import math
import os

from src.editorial import eccc_pressure_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

FLAG = "THEHEAT_ECCC_PRESSURE_AUTOMATIC_GRAPHIC"
RECIPE = "eccc_pressure_automatic_graphic"
KIND = "eccc-province-land-pressure-v1"
_BACKGROUND = "#101722"
_INK = "#F5F7FA"
_MUTED = "#C4CFDE"
_GRID = "#425571"
_PREVIOUS = "#7CDAEE"
_CURRENT = "#FFB36E"


def enabled() -> bool:
    return os.environ.get(FLAG) == "1" and story.automatic_enabled()


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def _axis(current: Decimal, previous: Decimal) -> tuple[int, int, int]:
    for step in (5, 10, 20, 50, 100):
        low = (math.ceil(current / step) - 1) * step
        high = (math.floor(previous / step) + 1) * step
        if (high - low) // step <= 5:
            return low, high, step
    raise ValueError("eccc_pressure_graphic_axis_unavailable")


def _day(observed: date) -> str:
    month = story._MONTHS[observed.month - 1][:3]
    return f"{observed.day} {month} {observed.year}"


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas, MAX_DELIVERY

    record = story.validate_bundle(bundle)
    station = record.station.title().replace("'S", "'s")
    prior_station = record.prior_station.title().replace("'S", "'s")
    month = story._MONTHS[record.observed_on.month - 1]
    issued = record.bulletin.issued_at
    canvas = _Canvas(_BACKGROUND)
    canvas.text((64, 104), "THEHEAT / OBSERVED STORM", size=43, fill=_CURRENT)
    canvas.text((64, 218), f"{month} pressure record", size=66, fill=_INK)
    canvas.text((64, 295), story.REGION, size=47, fill=_MUTED)
    canvas.text((64, 456), f"{record.change_hpa:.1f} hPa lower", size=91, fill=_CURRENT)
    canvas.text((64, 535), "than the previous low on land", size=43, fill=_INK)

    left, right = 88, 1112
    low, high, step = _axis(record.current_hpa, record.prior_hpa)

    def x(value: Decimal | int) -> int:
        return left + round((right - left) * (value - low) / (high - low))

    for tick in range(low, high + 1, step):
        px = x(tick)
        canvas.draw.line((px, 790, px, 1105), fill=_GRID, width=2)
        canvas.text((px, 1179), str(tick), size=42, fill=_MUTED, anchor="ms", maxwidth=120)

    for day, label, amount, date_y, station_y, plot_y, color in (
        (record.observed_on, station, record.current_hpa, 654, 719, 808, _CURRENT),
        (record.prior_on, prior_station, record.prior_hpa, 947, 1012, 1089, _PREVIOUS),
    ):
        canvas.text((64, date_y), _day(day), size=43, fill=color)
        canvas.wrapped(64, station_y, label, size=43, fill=_INK, lines=2, pitch=54, maxwidth=720)
        canvas.text((1136, station_y), f"{amount:.1f}", size=60, fill=color, anchor="rs", maxwidth=260)
        canvas.draw.line((left, plot_y, right, plot_y), fill=_GRID, width=4)
        px = x(amount)
        canvas.draw.ellipse((px - 16, plot_y - 16, px + 16, plot_y + 16), fill=color)

    canvas.text((600, 1250), "Air pressure (hPa)", size=42, fill=_MUTED, anchor="ms")
    canvas.text((64, 1359), story.PUBLISHER, size=42, fill=_INK)
    canvas.text((64, 1431), f"Preliminary · {_day(issued.date())}, {issued:%H:%M} UTC", size=42, fill=_MUTED)
    alt = (
        f"Lowest {month} pressure measured on land in {story.REGION}, from "
        f"{story.PUBLISHER}'s preliminary {_day(issued.date())} bulletin at {issued:%H:%M} UTC. "
        f"On a shared hPa scale, {station} recorded {record.current_hpa:.1f} hPa on {_day(record.observed_on)}, "
        f"{record.change_hpa:.1f} hPa below {prior_station}'s {record.prior_hpa:.1f} hPa record on "
        f"{_day(record.prior_on)}. Data source: {record.bulletin.url}"
    )
    if len(alt.encode("utf-8")) > MAX_DELIVERY:
        raise ValueError("eccc_pressure_graphic_description_too_long")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle):
        raise ValueError("eccc_pressure_graphic_copy_changed")
    png, alt = render(bundle)
    return _recipe(bundle, text, png, alt)


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled():
        raise ValueError("eccc_pressure_graphic_authority_unavailable")
    if "media_attachment" in draft or draft.get("type") != story.KIND:
        raise ValueError("eccc_pressure_graphic_target_changed")
    context = draft["review_context"]
    bundle = context["two_bot"]["bundle"]
    text = draft["text"]
    if (not isinstance(bundle, dict) or draft.get("event_id") != bundle.get("event_id")
            or story.claims_hold(text, bundle)):
        raise ValueError("eccc_pressure_graphic_copy_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("eccc_pressure_graphic_recipe_changed")
    return png, alt
