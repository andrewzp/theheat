"""Observed river stage chart tied to one checked Astor crossing."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

from src.data import nwps_observed_stage as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity
from src.two_bot.types import StoryBundle

RECIPE = "astor_river_automatic_graphic"
KIND = "astor-major-flood-stage-v1"


def enabled() -> bool:
    return story.automatic_enabled()


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: StoryBundle) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    if (not bundle.event_id.startswith(story.ASTOR_EVENT_PREFIX) or story.bundle_hold(bundle)):
        raise ValueError("astor_graphic_evidence_invalid")
    evidence = bundle.raw_signal_dump[story.EVIDENCE_KEY]
    points = story._astor_rows(evidence["astor_series"]["rows"])
    threshold = Decimal(evidence["noaa"]["thresholds"]["major"])
    first_at, _ = points[0]
    crossing_at, crossing_stage = points[-1]
    span = (crossing_at - first_at).total_seconds()
    tick = Decimal("0.1")
    floor = min(stage for _, stage in points).quantize(tick, rounding=ROUND_FLOOR) - tick
    ceiling = crossing_stage.quantize(tick, rounding=ROUND_CEILING) + tick
    local_at = crossing_at.astimezone(story._ASTOR_TIME)
    right_label = f"{local_at:%b} {local_at.day}, {local_at:%H:%M %Z}"
    first_local = first_at.astimezone(story._ASTOR_TIME)
    left_label = f"{first_local:%b} {first_local.day}, {first_local:%H:%M %Z}"
    ink, muted, river, major = "#F0F6FF", "#B3C4D6", "#6BDBE7", "#FFBD7D"
    canvas = _Canvas("#0B1928")
    canvas.text((66, 120), "THEHEAT / RIVER FLOODING", size=44, fill=river)
    canvas.text((66, 239), "St. Johns River", size=81, fill=ink)
    canvas.text((66, 325), "Astor, Florida", size=58, fill=ink)
    canvas.text((66, 419), f"{crossing_stage:g} ft at the crossing", size=61, fill=river)
    canvas.text((66, 491), "Gauge height in feet", size=43, fill=muted)
    left, right, top, bottom = 138, 1098, 648, 1139

    def y(stage: Decimal) -> int:
        return bottom - round((bottom - top) * (stage - floor) / (ceiling - floor))

    chart_points = [(left + round((right - left) * (at - first_at).total_seconds() / span), y(stage))
                    for at, stage in points]
    level = y(threshold)
    canvas.draw.rectangle((left, top, right, bottom), fill="#12273C", outline="#3D536A", width=3)
    canvas.draw.line((left, level, right, level), fill=major, width=7)
    canvas.text((left, 606), f"Major flood threshold · {threshold:g} ft", size=45, fill=major)
    canvas.text((left - 18, top), f"{ceiling:g}", size=43, fill=muted, anchor="rm")
    canvas.text((left - 18, bottom), f"{floor:g}", size=43, fill=muted, anchor="rm")
    canvas.draw.line(chart_points, fill=river, width=9)
    px, py = chart_points[-1]
    canvas.draw.ellipse((px - 12, py - 12, px + 12, py + 12), fill=river, outline=ink, width=3)
    canvas.text((left, 1210), left_label, size=42, fill=muted)
    canvas.text((right, 1210), right_label, size=42, fill=muted, anchor="rs")
    canvas.text((66, 1340), "Source: NOAA / National Weather Service", size=43, fill=ink)
    canvas.text((66, 1414), "Observed stage · preliminary readings", size=43, fill=muted)
    alt = (f"Observed gauge height at Astor, Florida, from {left_label} to {right_label}. "
           f"The St. Johns River reached {crossing_stage:g} feet, meeting NOAA's major flood threshold of "
           f"{threshold:g} feet. Cyan is gauge height. The orange line is the major flood threshold. "
           "Heights are relative to the gauge. Source: NOAA National Weather Service, gauge ASTF1.")
    return canvas.png(), alt


def _recipe(bundle: StoryBundle, text: str, image: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle.to_dict()), **delivery_identity(text, image, alt)}


def prepare(bundle: StoryBundle, text: str) -> dict:
    if story.copy_hold(bundle, text):
        raise ValueError("astor_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("astor_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle = StoryBundle(**context["two_bot"]["bundle"])
    text = draft["text"]
    if bundle.event_id != draft.get("event_id") or story.bundle_hold(bundle) or story.copy_hold(bundle, text):
        raise ValueError("astor_graphic_copy_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("astor_graphic_recipe_changed")
    return png, alt
