"""Original zero-based fire-area comparison tied to the checked estimate and text."""

from math import ceil

from src.editorial import gwis_wildfire_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

RECIPE = "gwis_automatic_wildfire_graphic"
KIND = "gwis-wildfire-barbados-bars-v1"
enabled = story.enabled


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    estimate = story.validate_bundle(bundle)
    event = estimate.episode
    day = event.updated_at.date()
    amount = round(estimate.area_km2)
    orange, white, muted, blue = "#ff9e66", "#f5faff", "#bacadd", "#8bcaff"
    canvas = _Canvas("#111d2d")
    left, right = 76, 1124
    canvas.text((left, 113), "THEHEAT / WILDFIRES", size=47, fill=orange)
    canvas.text((left, 226), "Larger than Barbados", size=80, fill=white)
    canvas.wrapped(left, 310, story.place(estimate), size=54, fill=white, lines=2, pitch=60)
    canvas.text((left, 446), f"Estimate issued · {day:%d %b %Y}", size=48, fill=muted)
    high = ceil(amount / 100) * 100

    def x(value: int) -> int:
        return left + round((right - left) * value / high)

    for mark in (0, high):
        pos = x(mark)
        canvas.draw.line((pos, 540, pos, 1023), fill="#4a5e74", width=3)
        canvas.text((pos, 1092), f"{mark} km²" if mark == high else "0", size=46, fill=muted,
                    anchor="rs" if mark == high else "ls")
    for y, label, value, color in (
        (603, "Fire area estimate", amount, orange),
        (846, "Barbados", story.BARBADOS_KM2, blue),
    ):
        canvas.text((left, y), label, size=51, fill=white)
        canvas.text((right, y), f"{value:,} km²", size=51, fill=color, anchor="rs")
        canvas.draw.rounded_rectangle((left, y + 34, x(value), y + 131), radius=10, fill=color)
    canvas.text((left, 1199), "Satellite-derived area estimate", size=47, fill=muted)
    canvas.text((left, 1292), "Copernicus GWIS via GDACS · UN Data", size=45, fill=muted)
    alt = (f"Two bars from zero compare about {amount:,} square kilometres estimated to have been affected "
           f"by wildfires in {story.place(estimate)} with the {story.BARBADOS_KM2} square kilometres "
           f"of Barbados. Estimate issued {event.updated_at:%d %B %Y %H:%M} UTC. "
           f"Chart by TheHeat using {story.GWIS_CREDIT} data via {story.GDACS_CREDIT}, "
           f"and UN Data for Barbados. {event.report_url} {story.BARBADOS_SOURCE}")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle, require_source=True):
        raise ValueError("gwis_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("gwis_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, text = context["two_bot"]["bundle"], draft["text"]
    if (not isinstance(bundle, dict) or bundle.get("event_id") != draft.get("event_id")
            or story.claims_hold(text, bundle, require_source=True)):
        raise ValueError("gwis_graphic_identity_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("gwis_graphic_recipe_changed")
    return png, alt
