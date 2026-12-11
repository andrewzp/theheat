"""Local chart for the Observatory's retained autumn record and complete seasons."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import math

from src.commands import hko_autumn_generation as hko
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

TEMPLATE = "hko_autumn_record"
TEMPLATE_VERSION = "p31-hko-autumn-record-1"
ADAPTER_VERSION = "p31-hko-retained-season-1"
TITLE = "Hong Kong’s warmest autumn"
SCOPE = "September–November means at the Hong Kong Observatory station."


def graphic_spec(bundle: StoryBundle, history: dict[int, int]) -> dict:
    year = int(bundle.when[:4])
    facts = {fact["label"]: fact["value"] for fact in bundle.current_facts}
    source = bundle.raw_signal_dump
    report = source["evidence"]["report_sha256"]
    prior = facts["previous_autumn_record_year"]
    previous = Decimal(str(facts["reported_previous_autumn_mean_c"]))
    current = Decimal(str(bundle.headline_metric["value"]))
    if (bundle.signal_kind != hko.KIND or bundle.event_id != f"hko-hq-autumn:{year}"
            or bundle.when != f"{year}-11-30" or bundle.where != "Hong Kong Observatory, Hong Kong"
            or bundle.headline_metric["unit"] != "°C" or not hko.ISSUE_URL.fullmatch(source["source"])
            or source["source"] != facts["public_source_url"] or len(report) != 64
            or any(c not in "0123456789abcdef" for c in report)
            or set(history) != set(range(1884, year)).difference(range(1940, 1947))
            or any(type(total) is not int or not 0 < total < 50 * 910 for total in history.values())
            or type(prior) is not int or prior not in history):
        raise ValueError("Invalid Observatory autumn chart evidence")
    peak = max(history.values())
    if ([season for season, total in history.items() if total == peak] != [prior]
            or (Decimal(peak) / 910).quantize(Decimal("0.1"), ROUND_HALF_UP) != previous
            or not previous < current < 50):
        raise ValueError("The Observatory record comparison differs from the chart")
    raw = bundle.to_dict()
    evidence = dict(schema_version=1, synthetic=False, event_id=bundle.event_id, scope=SCOPE,
        current_year=year, current_mean_c=format(current, ".1f"),
        previous_year=prior, previous_mean_c=format(previous, ".1f"),
        complete_seasons=[[season, history[season]] for season in sorted(history)],
        input_binding=dict(adapter_version=ADAPTER_VERSION,
                           bundles=[dict(bundle=raw, bundle_sha256=fingerprint(raw))]))
    return dict(template=TEMPLATE, expected_evidence_sha256=fingerprint(evidence), evidence=evidence)


def validate(evidence: dict) -> dict:
    try:
        bundle = StoryBundle(**evidence["input_binding"]["bundles"][0]["bundle"])
        expected = graphic_spec(bundle, dict(evidence["complete_seasons"]))
        if evidence["synthetic"] is not False or expected["evidence"] != evidence:
            raise ValueError("The Observatory chart projection changed")
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError) as exc:
        raise ValueError("Invalid Observatory autumn chart evidence") from exc
    return expected["evidence"]


def caption_matches(text: str, evidence: dict) -> bool:
    bundle = StoryBundle(**evidence["input_binding"]["bundles"][0]["bundle"])
    return hko.copy_hold(text, bundle) is None


def alt_text(evidence: dict) -> str:
    return (f"Hong Kong Observatory September–November mean temperatures, 1884–{evidence['current_year']}. "
            f"The {len(evidence['complete_seasons'])} earlier complete autumns exclude 1940–1946. "
            f"The Observatory reports {evidence['current_mean_c']}°C in {evidence['current_year']}, "
            f"above the {evidence['previous_mean_c']}°C record from {evidence['previous_year']}.")


def draw(drawing, evidence, text, colors):
    from reportlab.graphics.shapes import Circle, Line
    from reportlab.lib.colors import HexColor

    current_year, current_mean = evidence["current_year"], float(evidence["current_mean_c"])
    previous_year = evidence["previous_year"]
    historical = {year: total / 910 for year, total in evidence["complete_seasons"]}
    start = min(historical)
    lower, upper = math.floor(min(historical.values())), math.ceil(current_mean)
    step = max(1, math.ceil((upper - lower) / 7))
    upper = lower + math.ceil((upper - lower) / step) * step
    current_color, prior_color, history_color = "#FFB270", "#60DFCA", "#79B5CB"
    left, right, bottom, top = 160, 1112, 330, 813

    def x(year):
        return left + (year - start) * (right - left) / (current_year - start)

    def y(value):
        return bottom + (value - lower) * (top - bottom) / (upper - lower)

    text(56, 1290, TITLE, 51)
    text(56, 1205, "Mean temperature · September–November", 43, "muted")
    for anchor, year, amount, legend, color in (
        (56, current_year, evidence["current_mean_c"], "Reported record", current_color),
        (617, previous_year, evidence["previous_mean_c"], "Previous record", prior_color),
    ):
        text(anchor, 1103, f"{year} · {legend}", 40)
        colors[legend] = HexColor(color)
        text(anchor, 1008, f"{amount}°C", 65, legend)

    for tick in range(lower, upper + 1, step):
        height = y(tick)
        drawing.add(Line(left, height, right, height, strokeColor=colors["grid"], strokeWidth=2))
        text(left - 17, height - 13, f"{tick}°C", 40, "muted", "end")
    ticks = [start, *range(1920, current_year - 15, 40), current_year]
    for year in ticks:
        text(x(year), bottom - 52, str(year), 40, "muted", "middle")
    line_color = HexColor(history_color)
    for year, value in historical.items():
        if year + 1 in historical:
            drawing.add(Line(x(year), y(value), x(year + 1), y(historical[year + 1]),
                             strokeColor=line_color, strokeWidth=5))
    for year, value, color in (
        (previous_year, historical[previous_year], prior_color),
        (current_year, current_mean, current_color),
    ):
        drawing.add(Circle(x(year), y(value), 12, fillColor=HexColor(color), strokeColor=None))

    text(56, 202, f"{len(historical)} complete earlier autumns · 1940–1946 gap", 40, "muted")
    text(56, 124, "Source: Hong Kong Observatory · DATA.GOV.HK", 40)
