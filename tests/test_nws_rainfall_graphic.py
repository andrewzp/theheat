from copy import deepcopy
from hashlib import sha256

import pytest

from src.data.nws_precipitation_summary import parse_lox_summary, regional_caption, regional_fact, regional_gauges
from src.editorial.revisions import fingerprint
from src.media import nws_rainfall_graphic as graphic
from src.media.evidence_graphic import validate_graphic
from src.media.evidence_graphic_render import render_svg
from tests.test_nws_precipitation_summary import REGIONAL_REPORT, REPORT


@pytest.fixture
def rainfall_graphic():
    return graphic.graphic_spec(dict(
        signal_kind="nws_lox_gauge_rainfall", when="2026-12-03T18:00:00Z",
        where="Invented Hills gauge, Ventura County, California", event_id="invented_rain",
        headline_metric=dict(label="preliminary_gauge_rainfall", value=11.41, unit="in"),
        raw_signal_dump=dict(evidence=dict(extracted_sha256=sha256(REPORT).hexdigest(),
            period_statement="THE FOLLOWING ARE 2 DAY RAINFALL TOTALS IN INCHES",
            original_row="INVENTED HILLS (VTA COUNTY)...........11.41", issue="SRUS46 KLOX 031823"))),
        REPORT, "INVENTED HILLS", synthetic=True)


def test_plot_uses_named_gauges_and_the_exact_stated_window(rainfall_graphic):
    first = render_svg(**rainfall_graphic)
    second = render_svg(**rainfall_graphic)
    assert first["svg_sha256"] == second["svg_sha256"]
    assert "11.41" in first["alt_text"] and "6.20" in first["alt_text"]
    assert "10 a.m. PST on Dec 3" in first["alt_text"]
    assert "unreported" in first["alt_text"]
    assert "Other Gauge" not in first["alt_text"]
    assert b"0 in" in first["svg"] and b"Gauge in the story" in first["svg"]
    assert b"Preliminary 2-day totals" in first["svg"]


@pytest.mark.parametrize("field,replacement", [("inches", "11.14"), ("story_gauge", False), ("station", "Other Gauge")])
def test_graph_does_not_trust_rehashed_plot_rows(rainfall_graphic, field, replacement):
    changed = deepcopy(rainfall_graphic["evidence"])
    changed["rows"][0][field] = replacement
    with pytest.raises(ValueError, match="rainfall_chart_evidence_changed"):
        validate_graphic(graphic.TEMPLATE, changed, expected_evidence_sha256=fingerprint(changed))


def test_chart_checks_the_single_gauge_claim_before_media_review(rainfall_graphic):
    evidence = rainfall_graphic["evidence"]
    text = ("California’s Invented Hills gauge logged 11.41 inches of rain over 2 days through 10 a.m. PST "
            "on Dec 3, a preliminary NWS tally shows.")
    assert graphic.caption_matches(text, evidence)
    for changed in (text.replace("11.41", "11.14"), text.replace("Dec 3", "Dec 30"),
                    text.replace("logged", "denied logging"), text.replace("PST", "UTC"), "The source disputed that " + text,
                    text.replace("2 days", "3 days"), text.replace("shows.", "disputes."),
                    text.replace("shows.", "shows the gauge failed.")):
        assert not graphic.caption_matches(changed, evidence)


def test_regional_chart_draws_the_count_and_two_county_legend(rainfall_graphic):
    bundle = deepcopy(rainfall_graphic["evidence"]["input_binding"]["bundles"][0]["bundle"])
    report = parse_lox_summary(REGIONAL_REPORT)
    rows = regional_gauges(REGIONAL_REPORT, report, "INVENTED HILLS")
    bundle["current_facts"] = [dict(label="regional_top_gauges", value=regional_fact(rows))]
    bundle["raw_signal_dump"]["evidence"].update(
        extracted_sha256=report.source_sha256, regional_chart_caption=regional_caption(report, rows))
    spec = graphic.graphic_spec(bundle, REGIONAL_REPORT, "INVENTED HILLS", synthetic=True, regional=True)
    preview = render_svg(**spec)
    assert preview["binding"]["template"] == graphic.REGIONAL_TEMPLATE
    assert "2 gauges above 8 inches" in preview["alt_text"]
    assert "Other Gauge (Los Angeles County) 8.20" in preview["alt_text"]
    assert all(label in preview["svg"] for label in (b"Los Angeles County", b"Ventura County", b"2 gauges above 8 inches"))
    changed = deepcopy(spec["evidence"])
    changed["rows"][1]["inches"] = "9.20"
    with pytest.raises(ValueError, match="rainfall_chart_evidence_changed"):
        validate_graphic(graphic.REGIONAL_TEMPLATE, changed, expected_evidence_sha256=fingerprint(changed))
