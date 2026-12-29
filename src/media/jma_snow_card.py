"""An original same-station comparison for a qualified JMA snowfall record."""

from src.editorial import jma_snow_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

RECIPE = "jma_snow_automatic_graphic"
KIND = "jma-24h-snow-record-bars-v1"
KIND_72H = "jma-72h-snow-record-bars-v1"
enabled = story.enabled


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    record = story.validate_bundle(bundle)
    month = story.MONTH_NAMES[record.report_day.month - 1]
    ink, muted, lead, peer = "#f5faff", "#b5c5d9", "#77d9fa", "#748cad"
    canvas = _Canvas("#101a2b")
    left, right = 76, 1124
    canvas.text((left, 126), "THEHEAT", size=45, fill=lead)
    canvas.wrapped(left, 255, f"{record.station_name}, Japan", size=62, fill=ink, lines=2, pitch=67)
    canvas.text((left, 406), f"{month} snowfall in {record.window_hours} hours", size=49, fill=muted)
    difference = record.snowfall_cm - record.previous_cm
    canvas.text((left, 500), f"{difference} cm above the prior mark", size=49, fill=ink)
    step = 10 if record.snowfall_cm <= 50 else 25 if record.snowfall_cm <= 125 else 50
    high = ((record.snowfall_cm + step - 1) // step) * step

    def x(value):
        return left + round((right - left) * value / high)

    for tick in range(0, high + 1, step):
        px = x(tick)
        canvas.draw.line((px, 650, px, 1060), fill="#314459", width=3)
        canvas.text((px, 1135), f"{tick} cm" if tick == high else str(tick),
                    size=42, fill=muted, anchor="ls" if tick == 0 else "rs" if tick == high else "ms")
    for y, label, amount, color in (
        (619, f"{record.ended_at:%b %d, %Y %H:%M} JST", record.snowfall_cm, lead),
        (850, f"Prior winters · {record.previous_day.year}", record.previous_cm, peer),
    ):
        canvas.text((left, y), label, size=48, fill=ink)
        canvas.text((right, y), f"{amount} cm", size=52, fill=ink, anchor="rs")
        canvas.draw.rounded_rectangle((left, y + 65, x(amount), y + 146), radius=10, fill=color)
    canvas.text((left, 1260), f"Station series began in {record.since_year}", size=43, fill=ink)
    canvas.text((left, 1334), "Japan Meteorological Agency data", size=43, fill=muted)
    canvas.text((left, 1408), "Chart by TheHeat · preliminary JMA data", size=42, fill=muted)
    alt = (f"Two bars share a scale from zero. {record.station_name}, Japan recorded {record.snowfall_cm} cm "
           f"of snowfall in the {record.window_hours} hours ending {record.ended_at:%Y-%m-%d %H:%M} JST. "
           f"The best {month} measurement before this winter was {record.previous_cm} cm, "
           f"in {record.previous_day.year}. Chart by TheHeat from preliminary Japan Meteorological Agency data: "
           f"{record.url}")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    kind = KIND_72H if story.validate_bundle(bundle).window_hours == 72 else KIND
    return {"kind": kind, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle):
        raise ValueError("jma_snow_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("jma_snow_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, copy = context["two_bot"]["bundle"], draft["text"]
    if (not isinstance(bundle, dict) or bundle.get("event_id") != draft.get("event_id")
            or story.claims_hold(copy, bundle)):
        raise ValueError("jma_snow_graphic_identity_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, copy, png, alt):
        raise ValueError("jma_snow_graphic_recipe_changed")
    return png, alt
