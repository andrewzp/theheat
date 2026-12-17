"""Source-owned New Brunswick area comparison for ordinary scheduled posts."""

from __future__ import annotations

import math
import os

from src.data.eccc_daily_records import ECCC_SUMMARY_URL
from src.editorial import eccc_area_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

FLAG = "THEHEAT_ECCC_AUTOMATIC_GRAPHIC"
RECIPE = "eccc_automatic_graphic"
KIND = "eccc-area-daily-comparison-v1"
_INK = "#F5F7FA"
_MUTED = "#BFCADB"
_PRIOR = "#73D7F0"
_CURRENT = "#FFAF70"
_GRID = "#37485A"
_BACKGROUND = "#101722"


def enabled() -> bool:
    return (os.environ.get(FLAG) == "1" and story.enabled()
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main")


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    """Use the exact publication bundle for both chart and description."""
    from src.media.gist_hazard_media import _Canvas

    summary = story.validate_bundle(bundle)
    lead = story.lead_record(summary)
    count = len(summary.broken_records)
    ties = len(summary.records) - count
    day = f"{summary.observed_on:%b} {summary.observed_on.day}, {summary.observed_on:%Y}"
    area = story._display(lead.area) + " area"
    prior, current = float(lead.prior_c), float(lead.current_c)
    delta = f"{lead.current_c - lead.prior_c:g}"
    canvas = _Canvas(_BACKGROUND)
    canvas.text((64, 105), "THEHEAT  /  OBSERVED HEAT", size=43, fill=_CURRENT)
    canvas.text((64, 214), "New Brunswick", size=76, fill=_INK)
    canvas.text((64, 290), day, size=49, fill=_MUTED)
    canvas.text((64, 392), f"{count} daily heat records broken", size=52, fill=_INK)
    canvas.text((64, 461), f"{ties} tied", size=42, fill=_MUTED)
    canvas.wrapped(64, 572, area, size=53, fill=_INK, lines=2, pitch=69)

    left, right = 80, 1112
    domain_min, domain_max = min(0, prior), max(0, current)
    step = next(n for n in (5, 10, 20, 40) if math.ceil(domain_max / n) - math.floor(domain_min / n) <= 5)
    low, high = math.floor(domain_min / step) * step, math.ceil(domain_max / step) * step

    def x(value):
        return round(left + (right - left) * (value - low) / (high - low))

    for tick in range(low, high + 1, step):
        tick_x = x(tick)
        canvas.draw.line((tick_x, 756, tick_x, 1020), fill=_GRID, width=2)
        canvas.text((tick_x, 1092), f"{tick}", size=42, fill=_MUTED, anchor="ms", maxwidth=130)
    canvas.text((64, 737), f"Previous mark · {lead.prior_year}", size=44, fill=_PRIOR, maxwidth=810)
    canvas.text((1136, 737), f"{lead.prior_c:g}°C", size=46, fill=_PRIOR, anchor="rs", maxwidth=270)
    canvas.text((64, 903), "Observed daily high", size=44, fill=_CURRENT, maxwidth=810)
    canvas.text((1136, 903), f"{lead.current_c:g}°C", size=46, fill=_CURRENT, anchor="rs", maxwidth=270)
    for value, y, color in ((prior, 805, _PRIOR), (current, 969, _CURRENT)):
        px = x(value)
        canvas.draw.line((left, y, right, y), fill=_GRID, width=3)
        canvas.draw.ellipse((px - 12, y - 12, px + 12, y + 12), fill=color)

    canvas.text((64, 1195), f"{delta}°C above the prior mark", size=52, fill=_CURRENT)
    public_summary = summary.bulletin.url == ECCC_SUMMARY_URL
    if public_summary:
        canvas.text((64, 1319), "Weather summary for New Brunswick", size=42, fill=_MUTED)
        canvas.text((64, 1390), "Environment Canada · Preliminary", size=42, fill=_MUTED)
    else:
        canvas.text((64, 1319), "Environment Canada · AWCN14 CWHX", size=42, fill=_MUTED)
        canvas.text((64, 1390), "Preliminary daily area records · °C", size=42, fill=_MUTED)
    png = canvas.png()
    alt = (f"Environment Canada's preliminary {day} New Brunswick summary: "
           f"{count} daily area heat records broken, {ties} tied. Dot plot on one Celsius scale: "
           f"{area} reached {lead.current_c:g}°C, {delta}°C above the previous daily area "
           f"mark of {lead.prior_c:g}°C set in {lead.prior_year}.")
    if public_summary:
        alt += f" Source: Weather summary for New Brunswick, Environment Canada. {ECCC_SUMMARY_URL}"
    return png, alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle):
        raise ValueError("eccc_graphic_copy_changed")
    png, alt = render(bundle)
    return _recipe(bundle, text, png, alt)


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled():
        raise ValueError("eccc_graphic_authority_unavailable")
    if "media_attachment" in draft or draft.get("type") != story.KIND:
        raise ValueError("eccc_graphic_target_changed")
    context = draft["review_context"]
    bundle = context["two_bot"]["bundle"]
    text = draft["text"]
    if (not isinstance(bundle, dict) or draft.get("event_id") != bundle.get("event_id")
            or story.claims_hold(text, bundle)):
        raise ValueError("eccc_graphic_copy_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, text, png, alt):
        raise ValueError("eccc_graphic_recipe_changed")
    return png, alt
