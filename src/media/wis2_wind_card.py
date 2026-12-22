"""Five station gusts in the checked hour, on the same zero-based scale."""

from math import ceil

from src.data import wis2_french_synop as source
from src.editorial import wis2_wind_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

RECIPE = "wis2_coastal_wind_graphic"
KIND = "wis2-coastal-wind-hour-bars-v1"
enabled = story.enabled


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    capture = story.validate_bundle(bundle)
    hour = capture.observed_at
    selected, span = source.cluster(capture, hour)
    selected_sites = {row.station_id for row in selected}
    values = [(source.STATIONS[row.station_id][0], round(row.gust60_mps * 3.6, 1),
               row.station_id in selected_sites) for row in capture.observations]
    high = max(120, ceil(max(value for _, value, _ in values) / 30) * 30)
    ink, muted, orange, blue = "#f5f9ff", "#c4d4e3", "#ff9d68", "#80c2ed"
    canvas = _Canvas("#142335")
    left, right = 72, 1125
    canvas.text((left, 102), "FRANCE’S ATLANTIC COAST", size=46, fill=orange)
    canvas.text((left, 197), "Gusts across the coast", size=66, fill=ink)
    canvas.text((left, 275), f"{len(selected)} stations at 90+ km/h over about {round(span / 10) * 10} km",
                size=42, fill=muted)
    canvas.text((left, 343), f"Hour ending {hour:%H:%M UTC · %d %b %Y}", size=42, fill=muted)
    bar_left, bar_right = left, right - 151

    def x(value: float) -> int:
        return bar_left + round(value / high * (bar_right - bar_left))

    for index, (name, value, above) in enumerate(values):
        y = 460 + index * 143
        color = orange if above else blue
        canvas.text((left, y), name, size=47, fill=ink)
        canvas.text((right, y), f"{value:g} km/h", size=47, fill=color, anchor="rs")
        canvas.draw.rounded_rectangle((left, y + 15, x(max(value, 1)), y + 66), radius=6, fill=color)
    canvas.text((left, 1196), "Peak gusts in one hour", size=42, fill=muted)
    canvas.text((left, 1290), "Source  Météo-France via WMO WIS2", size=42, fill=muted)
    alt = (f"Peak gusts at five stations on France’s Atlantic coast in the hour ending {hour:%H:%M UTC, %d %B %Y}. "
           + ", ".join(f"{name} {value:g} km/h" for name, value, _ in values)
           + f". {len(selected_sites)} sites reported at least 90 km/h. Their straight-line span was "
           f"about {round(span / 10) * 10} km. Météo-France observations via WMO WIS2. {story.PRODUCT_DOC}")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle, require_source=True):
        raise ValueError("wis2_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("wis2_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, text = context["two_bot"]["bundle"], draft["text"]
    if (not isinstance(bundle, dict) or bundle.get("event_id") != draft.get("event_id")
            or story.claims_hold(text, bundle, require_source=True)):
        raise ValueError("wis2_graphic_identity_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("wis2_graphic_recipe_changed")
    return png, alt
