"""Original gauge comparison bound to one reviewed NWS statement."""

from decimal import Decimal, ROUND_CEILING

from src.editorial import nws_rain_story as story
from src.editorial.revisions import fingerprint
from src.posting.outbox_outcome import delivery_identity

RECIPE = "nws_rain_automatic_graphic"
KIND = "nws-rain-gauge-bars-v1"


def enabled() -> bool:
    return story.enabled()


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def render(bundle: dict) -> tuple[bytes, str]:
    from src.media.gist_hazard_media import _Canvas

    report = story.validate_bundle(bundle)
    lead = report.gauges[0]
    date = f"{story.MONTHS[report.end.month - 1]} {report.end.day}, {report.end.year}"
    ink, muted, warm, peer = "#f8f9fc", "#bac6d8", "#ffad79", "#78cfe5"
    canvas = _Canvas("#121b29")
    left, right = 70, 1130
    canvas.text((left, 124), "THEHEAT", size=44, fill=warm)
    canvas.text((left, 231), f"{Decimal(lead.inches):g} inches of rain", size=67, fill=ink)
    canvas.wrapped(left, 316, f"{lead.county} County, Florida", size=48, fill=ink, lines=2, pitch=53)
    canvas.text((left, 427), f"Storm totals reported {date}", size=43, fill=muted)
    high = int((Decimal(lead.inches) / 5).to_integral_value(rounding=ROUND_CEILING)) * 5

    def x(value):
        return left + round(Decimal(right - left) * Decimal(value) / high)

    for tick in range(0, high + 1, 5):
        px = x(tick)
        canvas.draw.line((px, 596, px, 1125), fill="#344456", width=3)
        canvas.text((px, 1200), f"{tick} in" if tick == high else str(tick), size=42, fill=muted,
                    anchor="ls" if tick == 0 else "rs" if tick == high else "ms")
    for y, gauge in zip((565, 759, 953), report.gauges, strict=True):
        paint = warm if gauge == lead else peer
        canvas.text((left, y), gauge.site, size=43, fill=ink, maxwidth=800)
        canvas.text((right, y), f"{Decimal(gauge.inches):g} in", size=48, fill=paint, anchor="rs", maxwidth=235)
        canvas.draw.rounded_rectangle((left, y + 53, x(gauge.inches), y + 112), radius=9, fill=paint)
    canvas.text((left, 1327), "Source: National Weather Service Tampa Bay", size=42, fill=ink)
    canvas.text((left, 1400), "Separate reports from nearby gauges", size=42, fill=muted)
    stations = "; ".join(f"{g.site}, {Decimal(g.inches):g} inches" for g in report.gauges)
    alt = (f"National Weather Service Tampa Bay storm rainfall statement for {date}. Three reported gauge totals "
           f"in {lead.county} County, Florida: {stations}. Bars share one scale from zero. Source: {report.url}")
    return canvas.png(), alt


def _recipe(bundle: dict, text: str, png: bytes, alt: str) -> dict:
    return {"kind": KIND, "bundle_sha256": fingerprint(bundle), **delivery_identity(text, png, alt)}


def prepare(bundle: dict, text: str) -> dict:
    if story.claims_hold(text, bundle):
        raise ValueError("nws_rain_graphic_copy_changed")
    return _recipe(bundle, text, *render(bundle))


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    if mode != "auto" or not enabled() or draft.get("type") != story.KIND or "media_attachment" in draft:
        raise ValueError("nws_rain_graphic_authority_unavailable")
    context = draft["review_context"]
    bundle, copy = context["two_bot"]["bundle"], draft["text"]
    if not isinstance(bundle, dict) or bundle.get("event_id") != draft.get("event_id") or story.claims_hold(copy, bundle):
        raise ValueError("nws_rain_graphic_copy_changed")
    png, alt = render(bundle)
    if context[RECIPE] != _recipe(bundle, copy, png, alt):
        raise ValueError("nws_rain_graphic_recipe_changed")
    return png, alt
