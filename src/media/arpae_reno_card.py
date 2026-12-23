"""Original Reno gauge chart with exact delivery identity."""

from math import ceil, floor

from src.data import arpae_reno as river
from src.editorial import arpae_reno_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

RECIPE = "arpae_reno_automatic_graphic"
KIND = "arpae-reno-gauge-phase-v1"
enabled = story.enabled


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    phase = story.validate_bundle(bundle)
    points = phase.points
    end = phase.receded
    threshold = river.THRESHOLD_CM
    peak = phase.peak_cm
    low = min(floor(min(point.cm for point in points) / 20) * 20, threshold - 20)
    high = ceil((peak + 1) / 20) * 20
    cyan, white, grey, amber = "#80e4ff", "#f7fbff", "#c4d2df", "#ffc282"
    canvas = _Canvas("#101d2b")
    canvas.text((70, 124), "THEHEAT / RIVER FLOODING", size=45, fill=cyan)
    canvas.text((70, 237), "Reno River, Italy", size=80, fill=white)
    canvas.text((70, 334), "Gandazzolo gauge near Bologna", size=52, fill=white)
    canvas.text((70, 447), f"{story.span_label(phase)} at or above", size=54, fill=cyan)
    canvas.text((70, 521), "the local second flood threshold", size=52, fill=cyan)
    canvas.text((70, 621), "Measured gauge height (metres)", size=43, fill=grey)
    left, right, top, bottom = 194, 1100, 712, 1082

    def y(cm: int) -> int:
        return bottom - round((bottom - top) * (cm - low) / (high - low))

    path = [(left + round((right - left) * i / (len(points) - 1)), y(point.cm)) for i, point in enumerate(points)]
    boundary = y(threshold)
    canvas.draw.rectangle((left, top, right, bottom), fill="#162a3d", outline="#475b6f", width=3)
    canvas.draw.line((left, boundary, right, boundary), fill=amber, width=6)
    for level in (low, threshold, high):
        canvas.text((left - 17, y(level)), f"{level / 100:.2f}", size=42,
                    fill=amber if level == threshold else grey, anchor="rm")
    canvas.draw.line(path, fill=cyan, width=9)
    crest_x, crest_y = path[next(i for i, point in enumerate(points) if point.cm == peak)]
    canvas.draw.ellipse((crest_x - 11, crest_y - 11, crest_x + 11, crest_y + 11), fill=white)
    x, endpoint_y = path[-1]
    canvas.draw.ellipse((x - 11, endpoint_y - 11, x + 11, endpoint_y + 11), fill=white)
    canvas.text((left, 1140), points[0].at.strftime("%d %b %H:%M UTC"), size=42, fill=grey)
    canvas.text((right, 1140), end.strftime("%d %b %H:%M UTC"), size=42, fill=grey, anchor="rs")
    canvas.text((70, 1252), f"Peak {peak / 100:.2f} m  •  Threshold {threshold / 100:.2f} m",
                size=46, fill=white)
    canvas.text((70, 1355), "Quarter-hour readings", size=42, fill=grey)
    canvas.text((70, 1420), "Arpae · CC BY 4.0 · Chart by TheHeat", size=42, fill=grey)
    alt = (f"Reno River height at Gandazzolo near Bologna. Quarter-hour readings at or above the "
           f"14.80 m second threshold span {story.span_label(phase)}. The peak was {peak / 100:.2f} m, "
           f"{peak - threshold} cm above the threshold. The first reading below it was "
           f"{end:%d %b %Y at %H:%M UTC}. Heights are relative to the gauge datum. "
           f"Chart by TheHeat from Arpae Emilia-Romagna data, CC BY 4.0. {river.CATALOGUE_URL} {river.LICENSE_URL}")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle, require_source=True):
        raise ValueError("reno_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("reno_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, text = context["two_bot"]["bundle"], draft["text"]
    if (not isinstance(bundle, dict) or bundle.get("event_id") != draft.get("event_id")
            or story.claims_hold(text, bundle, require_source=True)):
        raise ValueError("reno_graphic_identity_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("reno_graphic_recipe_changed")
    return png, alt
