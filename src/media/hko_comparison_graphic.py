"""Render the exact Observatory daily low and its same-date normal high."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
import math
import re

from src.commands import hko_comparison_generation as comparison
from src.commands.schema import utc_datetime
from src.data.hko_daily_capture import NORMALS_URL, OPEN_BASELINE, OPEN_CREDIT, OPEN_MAXIMA_URL, ZONE
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

TEMPLATE = "hko_daily_comparison"
TEMPLATE_VERSION = "p31-hko-daily-comparison-1"
ADAPTER_VERSION = "p31-hko-daily-two-source-1"
TITLE = "Hong Kong’s low above its usual high"
SCOPE = "Hong Kong Observatory station. Normal daytime high is the 1991–2020 mean maximum around this date."
_MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
                "October", "November", "December")


def graphic_spec(bundle: StoryBundle, *, synthetic: bool = False) -> dict:
    day = date.fromisoformat(bundle.when)
    facts = {row["label"]: row["value"] for row in bundle.current_facts}
    evidence = bundle.raw_signal_dump["evidence"]
    derived = evidence["normals_url"] == OPEN_MAXIMA_URL
    temperatures = [evidence[key] for key in ("observed_low_c", "normal_daily_max_c", "difference_c")]
    issued = utc_datetime(evidence["observation_issued_at"])
    if (comparison.expected_copy(bundle) is None or type(synthetic) is not bool
            or bundle.where != "Hong Kong Observatory, Hong Kong" or bundle.country != "HK"
            or len(facts) != len(bundle.current_facts)
            or any(not isinstance(value, str) or not re.fullmatch(r"-?\d{1,2}\.\d", value) for value in temperatures)
            or facts.get("local_date") != day.isoformat() or facts.get("timezone") != ZONE.key
            or facts.get("observed_value_provisional") is not True
            or facts.get("normal_scope") != (OPEN_BASELINE if derived else comparison.NORMAL_SCOPE)
            or (issued.astimezone(ZONE).date() - day).days != 1
            or (not derived and evidence["normals_url"] != f"{NORMALS_URL}{day.month:02d}.htm")
            or facts.get("public_source_url") != bundle.raw_signal_dump["source"]
            or any(not re.fullmatch(r"[a-f0-9]{64}", evidence[key])
                   for key in ("report_sha256", "observed_sha256", "normals_sha256"))):
        raise ValueError("Invalid Observatory daily chart evidence")
    low, high, excess = temperatures
    if (bundle.headline_metric != dict(label="observed_daily_minimum_temperature", value=float(low), unit="°C")
            or any(type(value) not in (int, float) for value in (bundle.headline_metric.get("value"),
                facts.get("normal_daily_maximum_c"), facts.get("above_normal_daily_maximum_c")))
            or facts.get("normal_daily_maximum_c") != float(high)
            or facts.get("above_normal_daily_maximum_c") != float(excess)):
        raise ValueError("The Observatory comparison quantities differ from the chart")
    raw = bundle.to_dict()
    mapped = dict(schema_version=1, synthetic=synthetic, event_id=bundle.event_id,
        day=day.isoformat(), timezone=ZONE.key, scope=f"Hong Kong Observatory station. {OPEN_BASELINE}." if derived else SCOPE,
        observed_low_c=low, normal_high_c=high, difference_c=excess, unit="°C",
        observation_issued_at=evidence["observation_issued_at"], observation_url=facts["public_source_url"],
        normals_url=evidence["normals_url"], input_binding=dict(adapter_version=ADAPTER_VERSION,
            bundles=[dict(bundle=raw, bundle_sha256=fingerprint(raw))]))
    return dict(template=TEMPLATE, expected_evidence_sha256=fingerprint(mapped), evidence=mapped)


def validate(evidence: dict) -> dict:
    try:
        bundle = StoryBundle(**evidence["input_binding"]["bundles"][0]["bundle"])
        expected = graphic_spec(bundle, synthetic=evidence["synthetic"])["evidence"]
        if evidence != expected:
            raise ValueError("The Observatory chart projection changed")
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError, AttributeError) as exc:
        raise ValueError("Invalid Observatory daily chart evidence") from exc
    return expected


def caption_matches(text: str, evidence: dict) -> bool:
    bundle = StoryBundle(**evidence["input_binding"]["bundles"][0]["bundle"])
    return comparison.copy_hold(text, bundle) is None


def alt_text(evidence: dict) -> str:
    prefix = "Synthetic demonstration. " if evidence["synthetic"] else ""
    if evidence["normals_url"] == OPEN_MAXIMA_URL:
        return (prefix + f"Hong Kong Observatory on {evidence['day']}. The provisional daily low was "
                f"{evidence['observed_low_c']}°C, {evidence['difference_c']}°C above the derived five-day "
                f"1991–2020 daily high baseline of {evidence['normal_high_c']}°C. Data: {OPEN_CREDIT}.")
    return (prefix + f"Hong Kong Observatory, {evidence['day']} local day. On a shared Celsius scale the provisional "
            f"daily low was {evidence['observed_low_c']}°C, {evidence['difference_c']}°C above the normal daytime high "
            f"of {evidence['normal_high_c']}°C. The normal is the 1991–2020 mean daily maximum in the five-day "
            "window centred on this date. Source: Observatory RYES daily readings and daily normals.")


def draw(drawing, evidence, text, colors):
    from reportlab.graphics.shapes import Circle, Line, Polygon
    from reportlab.lib.colors import HexColor

    low, high = [Decimal(evidence[key]) for key in ("observed_low_c", "normal_high_c")]
    bottom, top = math.floor(high) - 1, math.ceil(low) + 1
    step = max(1, math.ceil((top - bottom) / 6))
    top = bottom + math.ceil((top - bottom) / step) * step
    left, right = 119, 1080

    def x(value):
        return left + float((value - bottom) / (top - bottom)) * (right - left)

    day = date.fromisoformat(evidence["day"])
    derived = evidence["normals_url"] == OPEN_MAXIMA_URL
    orange, teal = "#FFAF76", "#62DECA"
    colors.update(observed=HexColor(orange), normal=HexColor(teal))
    text(56, 1310, "Hong Kong’s low", 70)
    text(56, 1228, "above its usual high", 70)
    text(56, 1156, f"{_MONTH_NAMES[day.month-1]} {day.day}, {day.year} · Hong Kong local day", 40, "muted")
    text(56, 1012, f"+{evidence['difference_c']}°C", 112, "observed")
    text(56, 932, "Above the derived daily high baseline" if derived else "Above the same-date normal daytime high", 41)
    for tick in range(bottom, top + 1, step):
        at = x(tick)
        drawing.add(Line(at, 397, at, 775, strokeColor=colors["grid"], strokeWidth=2))
        tick_text = f"{tick}°C".replace("-", "−")
        text(at, 343, tick_text, 40, "muted", "middle")

    for position, label, value, tone in (
        (718, "Observed daily low · provisional", low, "observed"),
        (511, "Derived daily high baseline" if derived else "Normal daytime high", high, "normal"),
    ):
        text(56, position + 80, label, 44)
        text(1144, position + 80, f"{value}°C".replace("-", "−"), 45, tone, "end")
        drawing.add(Line(left, position, right, position, strokeColor=colors["grid"], strokeWidth=4))
        centre = x(value)
        color = colors[tone]
        if tone == "observed":
            drawing.add(Circle(centre, position, 20, fillColor=color, strokeColor=None))
        else:
            drawing.add(Polygon([centre, position+22, centre+22, position, centre, position-22, centre-22, position],
                                fillColor=color, strokeColor=None))
    text(56, 247, "Derived: mean maximum for the five-day" if derived else "Normal: mean maximum for the five-day", 40, "muted")
    text(56, 194, "window around the date, 1991–2020", 40, "muted")
    if derived:
        text(56, 108, "Data: Hong Kong SAR Government", 42)
        text(56, 57, "Hong Kong Observatory via DATA.GOV.HK", 40, "muted")
    else:
        text(56, 108, "Source: Hong Kong Observatory", 42)
        text(56, 57, "RYES daily readings · daily normals", 40, "muted")
