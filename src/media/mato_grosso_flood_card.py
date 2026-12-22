"""Source-bound comparison of statewide flood damage and emergency declarations."""

from src.data import mato_grosso_flood as source
from src.editorial import mato_grosso_flood_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

RECIPE = "mato_automatic_flood_graphic"
KIND = "mato-grosso-municipal-impact-v1"
enabled = story.enabled


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    report = story.validate_bundle(bundle)
    affected = report.municipalities_affected
    declared = report.municipalities_in_emergency
    total = source.TOTAL_MUNICIPALITIES
    day = report.entry.published_at.astimezone(source.LOCAL_TZ).date()
    cyan, white, muted = "#93ddea", "#f5fbff", "#c2d2e5"
    gold, coral, empty = "#ffd174", "#ffa189", "#3a5069"
    canvas = _Canvas("#111c2c")
    left, right = 70, 1130
    canvas.text((left, 120), "MATO GROSSO DO SUL / BRAZIL", size=48, fill=cyan)
    canvas.text((left, 243), "Heavy rain damage", size=86, fill=white)
    canvas.text((left, 363), f"About {affected} of {total}", size=79, fill=gold)
    canvas.text((left, 441), "municipalities affected", size=58, fill=white)
    canvas.text((left, 531), f"State assessment · {day:%d %b %Y}", size=48, fill=muted)

    # Each bar is zero-based and uses the same statewide denominator.
    # The declarations are already included in the damage assessment.
    canvas.text((left, 682), "Reported damage", size=54, fill=white)
    canvas.text((right, 682), f"~{affected}", size=57, fill=gold, anchor="rs")
    canvas.text((left, 922), "Emergency or disaster", size=52, fill=white)
    canvas.text((left, 985), "declarations", size=52, fill=white)
    canvas.text((right, 985), str(declared), size=57, fill=coral, anchor="rs")
    for top, count, color in ((716, affected, gold), (1019, declared, coral)):
        end = left + round((right - left) * count / total)
        canvas.draw.rounded_rectangle((left, top, right, top + 87), radius=12, fill=empty)
        canvas.draw.rounded_rectangle((left, top, end, top + 87), radius=12, fill=color)
        canvas.text((left, top + 153), "0", size=44, fill=muted)
        canvas.text((right, top + 153), f"{total} municipalities", size=44, fill=muted, anchor="rs")

    canvas.text((left, 1292), f"The {declared} are part of the ~{affected}.", size=50, fill=white)
    canvas.text((left, 1404), "Mato Grosso do Sul government", size=47, fill=muted)
    alt = (f"Two bars on the same 0–{total} scale. Heavy rain caused damage in about {affected} of {total} "
           f"municipalities in Brazil's Mato Grosso do Sul. Emergency or disaster declarations cover "
           f"{declared} of those affected municipalities. State government assessment issued "
           f"{day:%d %B %Y} local time. {report.source_link}")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle):
        raise ValueError("mato_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("mato_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, text = context["two_bot"]["bundle"], draft["text"]
    if (not isinstance(bundle, dict) or bundle.get("event_id") != draft.get("event_id")
            or story.claims_hold(text, bundle)):
        raise ValueError("mato_graphic_identity_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("mato_graphic_recipe_changed")
    return png, alt
