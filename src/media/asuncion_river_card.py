"""Original Asunción gauge chart bound to the checked observations and copy."""

from math import ceil, floor

from src.data import asuncion_river as river
from src.editorial import asuncion_river_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

RECIPE = "asuncion_automatic_river_graphic"
KIND = "asuncion-daily-disaster-stage-v1"
enabled = story.enabled


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    stage = story.validate_bundle(bundle)
    levels = [row.metres for row in stage.recent]
    milestone = stage.historical_milestone
    bottom_m = floor(min(levels)) - 1
    top_m = ceil(max(max(levels), river.HISTORICAL_PEAK_M) if milestone else max(levels)) + 1
    first_day, last_day = stage.recent[0].day, stage.latest.day
    start, end = story.label(first_day), story.label(last_day)
    if first_day.year != last_day.year:
        start = f"{start}, {first_day.year}"
    cyan, white, grey, amber = "#80e4ff", "#f7fbff", "#c4d2df", "#ffc282"
    canvas = _Canvas("#101d2b")
    canvas.text((70, 123), "THEHEAT / RIVER FLOODING", size=45, fill=cyan)
    canvas.text((70, 239), "Paraguay River", size=81, fill=white)
    canvas.text((70, 331), "Asunción, Paraguay", size=58, fill=white)
    headline = (f"Highest since {river.HISTORICAL_PEAK_YEAR}" if milestone else
                f"{story.quantity(stage.rise_m)} m rise in two weeks")
    peak_crossing = bool(milestone and milestone.historical_peak_crossing)
    if peak_crossing:
        headline = f"Above the {river.HISTORICAL_PEAK_YEAR} high"
    canvas.text((70, 428), headline, size=63, fill=cyan)
    canvas.text((70, 514), "Observed daily gauge height (m)", size=48, fill=grey)
    left, right, top, bottom = 140, 1100, 670, 1110

    def y(level) -> int:
        return bottom - round((bottom - top) * (level - bottom_m) / (top_m - bottom_m))

    chart_points = [(left + round((right - left) * index / river.COMPARISON_DAYS), y(level))
                    for index, level in enumerate(levels)]
    boundary = y(stage.disaster_stage_m)
    canvas.draw.rectangle((left, top, right, bottom), fill="#162a3d", outline="#475b6f", width=3)
    canvas.draw.line((left, boundary, right, boundary), fill=amber, width=6)
    canvas.text((left, 625), f"Disaster threshold · {story.quantity(stage.disaster_stage_m)} m",
                size=45, fill=amber)
    if milestone:
        previous_high = y(river.HISTORICAL_PEAK_M)
        canvas.draw.line((left, previous_high, right, previous_high), fill=white, width=4)
        canvas.text((left + 26, previous_high - 23), f"{river.HISTORICAL_PEAK_YEAR} high · "
                    f"{story.quantity(river.HISTORICAL_PEAK_M)} m", size=42, fill=white, anchor="ls")
    canvas.text((left - 19, top), f"{top_m}", size=42, fill=grey, anchor="rm")
    canvas.text((left - 19, bottom), f"{bottom_m}", size=42, fill=grey, anchor="rm")
    canvas.draw.line(chart_points, fill=cyan, width=10)
    for px, py in chart_points:
        canvas.draw.ellipse((px - 7, py - 7, px + 7, py + 7), fill=cyan)
    px, py = chart_points[-1]
    canvas.draw.ellipse((px - 14, py - 14, px + 14, py + 14), fill=cyan, outline=white, width=3)
    canvas.text((left, 1182), start, size=43, fill=grey)
    canvas.text((right, 1182), end, size=43, fill=grey, anchor="rs")
    canvas.text((70, 1300), f"{end}, {stage.latest.day.year} · {story.quantity(stage.latest.metres)} m",
                size=51, fill=white)
    credit = "MADES / DMH-DINAC · ANNP archive" if milestone else "MADES / DMH-DINAC · CC BY 4.0"
    canvas.text((70, 1406), credit, size=42, fill=grey)
    alt = (f"Daily Paraguay River gauge readings at Asunción from {start} to {end}, {last_day.year}. "
           f"The readings rose from {story.quantity(levels[0])} to {story.quantity(levels[-1])} metres. "
           f"The amber line marks the local disaster threshold of {story.quantity(stage.disaster_stage_m)} metres. "
           f"Chart by TheHeat from MADES data, gauge {river.STATION_CODE}, CC BY 4.0. {river.STATION_URL}")
    if milestone:
        final_comparison = "The final reading is the highest observed since that year."
        if peak_crossing:
            difference_cm = (stage.latest.metres - river.HISTORICAL_PEAK_M) * 100
            final_comparison = f"The final reading is {story.quantity(difference_cm)} cm above that high."
        alt += (f" The white line marks the port authority's {story.quantity(river.HISTORICAL_PEAK_M)} metre "
                f"high in {river.HISTORICAL_PEAK_YEAR}. {final_comparison} "
                f"{river.HISTORICAL_ARCHIVE_URL}")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle, require_source=True):
        raise ValueError("asuncion_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("asuncion_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, text = context["two_bot"]["bundle"], draft["text"]
    if (not isinstance(bundle, dict) or bundle.get("event_id") != draft.get("event_id")
            or story.claims_hold(text, bundle, require_source=True)):
        raise ValueError("asuncion_graphic_identity_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("asuncion_graphic_recipe_changed")
    return png, alt
