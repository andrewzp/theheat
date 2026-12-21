"""Original same-date chart for the official Seattle snowfall record."""

from math import ceil

from src.editorial import nws_snow_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

RECIPE = "nws_snow_automatic_graphic"
KIND = "nws-completed-day-snow-record-bars-v1"
enabled = story.enabled


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    record = story.validate_bundle(bundle)
    label = f"{story.MONTHS[record.day.month - 1]} {record.day.day}"
    ink, muted, new, old = "#f5faff", "#b5c5d9", "#77d9fa", "#748cad"
    canvas = _Canvas("#101a2b")
    left, right = 76, 1124
    canvas.text((left, 126), "THEHEAT", size=45, fill=new)
    canvas.wrapped(left, 261, story.SITE, size=62, fill=ink, lines=2, pitch=68)
    canvas.text((left, 424), f"{label} snowfall, inches", size=53, fill=muted)
    canvas.text((left, 523), "A new record for the date", size=55, fill=ink)
    step = 2 if record.inches <= 10 else 5
    high = ((ceil(record.inches) + step - 1) // step) * step

    def x(value):
        return left + round((right - left) * value / high)

    for tick in range(0, high + 1, step):
        px = x(tick)
        canvas.draw.line((px, 650, px, 1060), fill="#314459", width=3)
        canvas.text((px, 1127), f"{tick} in" if tick == high else str(tick),
                    size=42, fill=muted, anchor="ls" if tick == 0 else "rs" if tick == high else "ms")
    for y, caption, amount, color in (
        (626, f"{record.day.year} · New record", record.inches, new),
        (857, f"{record.prior_year} · Previous record", record.prior_inches, old),
    ):
        canvas.text((left, y), caption, size=49, fill=ink)
        canvas.text((right, y), f"{amount} in", size=52, fill=ink, anchor="rs")
        canvas.draw.rounded_rectangle((left, y + 65, x(amount), y + 148), radius=10, fill=color)
    canvas.text((left, 1270), "Daily climate report · Provisional data", size=43, fill=muted)
    canvas.text((left, 1350), "Source: National Weather Service Seattle", size=43, fill=muted)
    alt = (f"Two bars from zero show {record.inches} inches of snowfall at {story.SITE} "
           f"on {label}, {record.day.year}, and the prior record for that date, {record.prior_inches} inches "
           f"in {record.prior_year}. Chart by TheHeat with preliminary National Weather Service Seattle data: "
           f"{record.source_url}")
    return canvas.png(), alt


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle):
        raise ValueError("nws_snow_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("nws_snow_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, text = context["two_bot"]["bundle"], draft["text"]
    if (not isinstance(bundle, dict) or bundle.get("event_id") != draft.get("event_id")
            or story.claims_hold(text, bundle)):
        raise ValueError("nws_snow_graphic_identity_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("nws_snow_graphic_recipe_changed")
    return png, alt
