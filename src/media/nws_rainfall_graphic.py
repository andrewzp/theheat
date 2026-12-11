"""Exact reported rain at selected gauges in a retained NWS Los Angeles summary."""
from __future__ import annotations

from datetime import UTC
from decimal import Decimal
import re
from zoneinfo import ZoneInfo

from src.data.nws_precipitation_summary import (
    REGIONAL_THRESHOLD_INCHES,
    parse_lox_summary,
    regional_caption,
    regional_fact,
    regional_gauges,
    report_labels,
)
from src.editorial.revisions import fingerprint


TEMPLATE = "nws_rainfall_gauges"
TEMPLATE_VERSION = "p31-nws-rainfall-gauges-1"
ADAPTER_VERSION = "p31-nws-rrm-gauges-1"
REGIONAL_TEMPLATE = "nws_rainfall_region"
REGIONAL_TEMPLATE_VERSION = "p31-nws-rainfall-region-1"
REGIONAL_ADAPTER_VERSION = "p31-nws-rrm-region-1"
TITLE = "Ventura County rainfall"
REGIONAL_TITLE = "Southern California rainfall"
SOURCE = "NWS Los Angeles/Oxnard"
SCOPE = "Preliminary totals at selected gauges. The exact accumulation start was unreported."
REGIONAL_SCOPE = "Named gauges above 8 inches in the NWS summary table. Exact accumulation start unreported."


def graphic_spec(bundle: dict, raw: bytes, station: str, *, synthetic: bool, regional: bool = False) -> dict:
    report = parse_lox_summary(raw)
    selected = [row for row in report.ventura_gauges if row.station == station]
    if len(selected) != 1:
        raise ValueError("rainfall_chart_gauge_missing")
    gauge = selected[0]
    period, cutoff, _ = report_labels(report)
    observed = report.through.astimezone(UTC).isoformat().replace("+00:00", "Z")
    bound_source = bundle["raw_signal_dump"]["evidence"]
    if (bundle["signal_kind"] != "nws_lox_gauge_rainfall" or bundle["when"] != observed
            or bundle["where"] != f"{station.title()} gauge, Ventura County, California"
            or bundle["headline_metric"] != {"label": "preliminary_gauge_rainfall", "value": float(gauge.inches), "unit": "in"}
            or bound_source["extracted_sha256"] != report.source_sha256
            or bound_source["period_statement"] != report.units_line
            or bound_source["original_row"] != gauge.source_line
            or bound_source["issue"] != report.transmission_header):
        raise ValueError("rainfall_chart_source_conflict")
    regional_facts = [fact["value"] for fact in bundle.get("current_facts", [])
                      if fact["label"] == "regional_top_gauges"]
    if regional:
        qualified = regional_gauges(raw, report, station)
        regional_evidence = regional_fact(qualified)
        caption = regional_caption(report, qualified)
        if regional_facts != [regional_evidence] or bound_source.get("regional_chart_caption") != caption:
            raise ValueError("rainfall_chart_regional_scope_conflict")
        evidence = dict(
            schema_version=1, event_id=bundle["event_id"], synthetic=synthetic, scope=REGIONAL_SCOPE,
            product_text=raw.decode("ascii"), station=station, period=period, cutoff=cutoff,
            cutoff_utc=observed, source_year=report.through.astimezone(ZoneInfo("America/Los_Angeles")).year,
            unit="in", rows=regional_evidence["gauges"], regional_caption=caption,
            input_binding=dict(adapter_version=REGIONAL_ADAPTER_VERSION,
                               bundles=[dict(bundle=bundle, bundle_sha256=fingerprint(bundle))]),
        )
        return dict(template=REGIONAL_TEMPLATE, evidence=evidence, expected_evidence_sha256=fingerprint(evidence))
    if regional_facts or "regional_chart_caption" in bound_source:
        raise ValueError("rainfall_chart_regional_scope_conflict")
    # Keep the story gauge even if several other readings are larger. Sorting
    # is for chart legibility within these named rows, never a coverage claim.
    others = sorted((row for row in report.ventura_gauges if row != gauge),
                    key=lambda row: (-row.inches, row.station))[:4]
    rows = sorted([gauge, *others], key=lambda row: (-row.inches, row.station))
    evidence = dict(schema_version=1, event_id=bundle["event_id"], synthetic=synthetic, scope=SCOPE,
        product_text=raw.decode("ascii"), station=station, period=period, cutoff=cutoff,
        cutoff_utc=observed, source_year=report.through.astimezone(ZoneInfo("America/Los_Angeles")).year, unit="in",
        rows=[dict(station=row.station.title(), inches=str(row.inches), story_gauge=row == gauge) for row in rows],
        input_binding=dict(adapter_version=ADAPTER_VERSION, bundles=[dict(bundle=bundle, bundle_sha256=fingerprint(bundle))]))
    return dict(template=TEMPLATE, evidence=evidence, expected_evidence_sha256=fingerprint(evidence))


def validate(evidence: dict, *, regional: bool = False) -> dict:
    bundle = evidence["input_binding"]["bundles"][0]["bundle"]
    expected = graphic_spec(bundle, evidence["product_text"].encode("ascii"), evidence["station"],
                            synthetic=evidence["synthetic"], regional=regional)
    if expected["evidence"] != evidence:
        raise ValueError("rainfall_chart_evidence_changed")
    return expected["evidence"]


def caption_matches(text: str, evidence: dict) -> bool:
    if "regional_caption" in evidence:
        return text.strip() == evidence["regional_caption"]
    prose = re.sub(r"https?://\S+", "", text)
    gauge = next(row for row in evidence["rows"] if row["story_gauge"])
    amounts = re.findall(r"(?<![\w.,+−-])(\d+(?:\.\d+)?)\s+inches?\b", prose, re.I)
    if len(amounts) != 1 or Decimal(amounts[0]) != Decimal(gauge["inches"]):
        return False
    # Keep the plotted amount, station and window in the same positive clause.
    # Joint review and every required factual check still cover the full copy.
    statement = (rf"^(?:California['’]s )?{re.escape(gauge['station'])} (?:rain )?gauge (?:logged|recorded) "
                 rf"{re.escape(amounts[0])} inches(?: of rain)? (?:in|over) {re.escape(evidence['period'])} "
                 rf"through {re.escape(evidence['cutoff'])}, (?:a|the) preliminary NWS tally shows\.(?=$|\s)")
    return re.search(statement, prose, re.I) is not None


def alt_text(evidence: dict) -> str:
    intro = "Synthetic example. " if evidence["synthetic"] else ""
    if "regional_caption" in evidence:
        readings = "; ".join(f"{row['station']} ({row['county']}) {row['inches']}" for row in evidence["rows"])
        return (f"{intro}{len(evidence['rows'])} gauges above {REGIONAL_THRESHOLD_INCHES} inches in preliminary "
                f"{evidence['period']} totals through {evidence['cutoff']}, {evidence['source_year']}. "
                f"{readings}. {REGIONAL_SCOPE} Source: {SOURCE}.")
    readings = ", ".join(f"{row['station']} {row['inches']}" for row in evidence["rows"])
    return (f"{intro}Preliminary {evidence['period']} rainfall in inches through {evidence['cutoff']}, "
            f"{evidence['source_year']}. {readings}. {SCOPE} Source: {SOURCE}.")


def draw(drawing, evidence, text, colors):
    from reportlab.graphics.shapes import Line, Rect
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics

    text(56, 1325, TITLE, 62)
    text(56, 1248, "California · selected gauges", 44, "muted")
    count, unit = evidence["period"].split()
    text(56, 1174, f"Preliminary {count}-{unit.removesuffix('s')} totals · inches", 42, "muted")
    text(56, 1110, f"Through {evidence['cutoff']}, {evidence['source_year']}", 42)
    values = [Decimal(row["inches"]) for row in evidence["rows"]]
    limit = max(5, (int(max(values)) // 5 + 1) * 5)
    colors["story_gauge"], colors["other_gauge"] = HexColor("#FDB577"), HexColor("#7CCDF2")
    axis_y = 994 - len(values) * 137
    for fraction, anchor in ((0, "start"), (0.5, "middle"), (1, "end")):
        x = 56 + fraction * 1088
        drawing.add(Line(x, axis_y + 58, x, 1015, strokeColor=colors["grid"], strokeWidth=2))
        text(x, axis_y, f"{limit * fraction:g} in", 41, "muted", anchor)
    for index, (row, value) in enumerate(zip(evidence["rows"], values, strict=True)):
        y = 1015 - 137 * index
        color = "story_gauge" if row["story_gauge"] else "other_gauge"
        label = row["station"] + (" *" if row["story_gauge"] else "")
        amount = row["inches"]
        if sum(pdfmetrics.stringWidth(item, "TheHeatMono", 42) for item in (label, amount)) > 1052:
            raise ValueError("Rain gauge labels exceed the readable chart width")
        text(56, y, label, 42)
        text(1144, y, amount, 42, color, "end")
        if value:
            drawing.add(Rect(56, y - 65, float(value) / limit * 1088, 38,
                             fillColor=colors[color], strokeColor=None))
    text(56, 204, "* Gauge in the story", 40, "story_gauge")
    text(56, 138, "Exact accumulation start unreported.", 40, "muted")
    text(56, 69, f"Source: {SOURCE}", 40)


def draw_regional(drawing, evidence, text, colors):
    from reportlab.graphics.shapes import Line, Rect
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics

    palette = {"Ventura County": "ventura_gauge", "Los Angeles County": "la_gauge"}
    colors["ventura_gauge"], colors["la_gauge"] = HexColor("#85D6FC"), HexColor("#F9BB80")
    text(56, 1328, REGIONAL_TITLE, 56)
    text(56, 1248, f"{len(evidence['rows'])} gauges above {REGIONAL_THRESHOLD_INCHES} inches", 43)
    text(56, 1182, f"Preliminary totals · {evidence['period']} · inches", 40, "muted")
    text(56, 1126, f"Through {evidence['cutoff']}, {evidence['source_year']}", 40)
    bar_start, bar_width = 553, 469
    maximum = max(12, (int(Decimal(evidence["rows"][0]["inches"])) // 4 + 1) * 4)
    pitch = min(103, 785 // len(evidence["rows"]))
    base = 990 - len(evidence["rows"]) * pitch
    for mark in (0, 4, 8, maximum):
        x = bar_start + mark * bar_width / maximum
        stroke = colors["muted"] if mark == REGIONAL_THRESHOLD_INCHES else colors["grid"]
        drawing.add(Line(x, base + pitch / 2, x, 1018, strokeColor=stroke, strokeWidth=2))
        text(x, 1038, str(mark), 40, "muted", "middle")
    for index, row in enumerate(evidence["rows"]):
        y = 990 - index * pitch
        color = palette[row["county"]]
        if pdfmetrics.stringWidth(row["station"], "TheHeatMono", 40) > bar_start - 84:
            raise ValueError("Regional rain gauge name exceeds the readable chart width")
        text(56, y - 8, row["station"], 40)
        drawing.add(Rect(bar_start, y - 26, float(row["inches"]) / maximum * bar_width, 32,
                         fillColor=colors[color], strokeColor=None))
        text(1144, y - 8, row["inches"], 40, color, "end")
    for x, county in ((56, "Ventura County"), (555, "Los Angeles County")):
        color = palette[county]
        drawing.add(Rect(x, 185, 30, 30, fillColor=colors[color], strokeColor=None))
        text(x + 44, 186, county, 40)
    text(56, 130, "Named gauges in the NWS top amounts table.", 40, "muted")
    text(56, 78, f"Source: {SOURCE}", 40)
