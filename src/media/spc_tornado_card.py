"""Original timeline of two linked preliminary NWS storm reports."""

from src.editorial import spc_tornado_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

RECIPE = "spc_observed_tornado_graphic"
KIND = "spc-tornado-report-timeline-v1"
enabled = story.enabled


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    case = story.validate_bundle(bundle)
    place = story.place(case)
    cyan, white, grey, amber = "#80e4ff", "#f7fbff", "#c4d2df", "#ffd28e"
    canvas = _Canvas("#101d2b")
    canvas.text((70, 100), "THEHEAT / TORNADO", size=48, fill=cyan)
    canvas.text((70, 224), "Tornado and damage", size=72, fill=white)
    canvas.wrapped(70, 317, place, size=54, fill=white, lines=2, pitch=70)
    canvas.text((70, 470), "Two preliminary NWS reports", size=50, fill=grey)
    canvas.draw.line((108, 615, 108, 1050), fill="#536783", width=7)
    entries = [
        (case.ground.at, "Tornado on the ground", "Reported near " + case.ground.place, cyan),
        (case.damage.at, "Significant building damage",
         "Reported · time estimated" if case.damage.estimated else "Time as reported", amber),
    ]
    for y, (clock, title, detail, color) in zip((630, 1020), sorted(entries)):
        canvas.draw.ellipse((93, y - 15, 123, y + 15), fill=color)
        canvas.text((171, y), clock.strftime("%d %b %Y · %H:%M UTC"), size=47, fill=color)
        canvas.text((171, y + 90), title, size=56, fill=white)
        canvas.text((171, y + 174), detail, size=45, fill=grey)
    canvas.text((70, 1350), "Report times · No surveyed path", size=46, fill=grey)
    canvas.text((70, 1430), "NOAA SPC · Chart by TheHeat", size=44, fill=grey)
    damage_clock = "an estimated " if case.damage.estimated else ""
    alt = (f"Two preliminary National Weather Service reports near {place}. A tornado was reported on the ground "
           f"at {case.ground.at:%H:%M UTC on %d %B %Y}. Significant damage to buildings was reported "
           f"at {damage_clock}{case.damage.at:%H:%M UTC on %d %B %Y}. The timeline shows report times. "
           "Chart by TheHeat using NOAA Storm Prediction Center data.")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle, require_source=True):
        raise ValueError("spc_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("spc_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, text = context["two_bot"]["bundle"], draft["text"]
    if (not isinstance(bundle, dict) or bundle.get("event_id") != draft.get("event_id")
            or story.claims_hold(text, bundle, require_source=True)):
        raise ValueError("spc_graphic_identity_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("spc_graphic_recipe_changed")
    return png, alt
