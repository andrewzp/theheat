from copy import deepcopy

import pytest

from src.commands.hko_comparison_generation import NORMAL_SCOPE, comparison_family, expected_copy
from src.data.hko_daily_capture import DAILY_URL, NORMALS_URL, OPEN_BASELINE, OPEN_CREDIT, OPEN_MAXIMA_URL
from src.editorial.revisions import fingerprint
from src.media.evidence_graphic_render import render_svg
from src.media.hko_comparison_graphic import ADAPTER_VERSION, TEMPLATE_VERSION, caption_matches, graphic_spec, validate
from src.two_bot.types import StoryBundle


def bundle():
    observation_url = f"{DAILY_URL}20261207"
    return StoryBundle(signal_kind="hko_daily_warm_low", event_id="hko-hq-warm-low:2026-12-07", when="2026-12-07",
        where="Hong Kong Observatory, Hong Kong", country="HK",
        headline_metric={"label":"observed_daily_minimum_temperature", "value":25.2, "unit":"°C"},
        current_facts=[{"label":key, "value":value} for key, value in {
            "local_date":"2026-12-07", "timezone":"Asia/Hong_Kong", "observed_value_provisional":True,
            "normal_daily_maximum_c":21.0, "above_normal_daily_maximum_c":4.2, "public_source_url":observation_url,
            "normal_scope":NORMAL_SCOPE,
        }.items()], raw_signal_dump={"source":observation_url, "evidence": {
            "source_product":"hko_daily_comparison", "report_sha256":"a"*64, "observed_sha256":"b"*64,
            "normals_sha256":"c"*64, "observed_low_c":"25.2", "normal_daily_max_c":"21.0", "difference_c":"4.2",
            "observation_issued_at":"2026-12-07T16:15:00Z", "normals_url":f"{NORMALS_URL}12.htm",
        }})


def test_native_template_distinguishes_measurement_reference_and_delta():
    story = bundle()
    spec = graphic_spec(story, synthetic=True)
    chart = render_svg(**spec)
    assert chart["binding"]["template_version"] == TEMPLATE_VERSION
    assert spec["evidence"]["input_binding"]["adapter_version"] == ADAPTER_VERSION
    assert chart["width"] == 1200 and chart["height"] == 1500 and not chart["publication_approved"]
    assert b"rgb(100%,68%,46%)" in chart["svg"] and b"rgb(38%,87%,79%)" in chart["svg"]
    assert b"<circle" in chart["svg"] and b"<polygon" in chart["svg"]
    for phrase in ("2026-12-07 local day", "provisional daily low was 25.2°C",
                   "4.2°C above the normal daytime high of 21.0°C", "1991–2020 mean daily maximum"):
        assert phrase in chart["alt_text"]
    caption = expected_copy(story) + "\n" + story.raw_signal_dump["source"]
    assert caption_matches(caption, spec["evidence"])
    assert not caption_matches(caption.replace("4.2°C", "4.9°C"), spec["evidence"])


@pytest.mark.parametrize("field,replacement", [
    ("day", "2026-12-08"), ("observed_low_c", "25.3"), ("normal_high_c", "20.0"), ("difference_c", "2.0"),
    ("observation_issued_at", "2026-12-07T15:15:00Z"), ("unit", "°F"),
    ("normals_url", "https://www.weather.gov.hk/en/cis/normal/1991_2020/dnormal11.htm"),
])
def test_rehash_cannot_replace_any_plotted_value_or_date(field, replacement):
    spec = graphic_spec(bundle(), synthetic=True)
    changed = deepcopy(spec["evidence"])
    changed[field] = replacement
    with pytest.raises(ValueError, match="Invalid Observatory daily chart evidence"):
        render_svg(spec["template"], changed, expected_evidence_sha256=fingerprint(changed))


def test_changed_raw_normal_must_agree_with_the_checked_bundle():
    spec = graphic_spec(bundle(), synthetic=True)
    changed = deepcopy(spec["evidence"])
    bound = changed["input_binding"]["bundles"][0]
    bound["bundle"]["raw_signal_dump"]["evidence"]["normal_daily_max_c"] = "19.0"
    bound["bundle_sha256"] = fingerprint(bound["bundle"])
    with pytest.raises(ValueError, match="Invalid Observatory daily chart evidence"):
        validate(changed)


def test_changed_normal_window_cannot_render_fixed_1991_2020_label():
    changed = bundle()
    next(row for row in changed.current_facts if row["label"] == "normal_scope")["value"] = "1981–2010 mean minimum"
    with pytest.raises(ValueError, match="Invalid Observatory daily chart evidence"):
        graphic_spec(changed, synthetic=True)


def test_open_archive_source_cannot_bypass_comparison_admission():
    assert comparison_family({"raw_signal_dump": {"source": OPEN_MAXIMA_URL}})
    assert comparison_family({"current_facts": [{"label": "source_url", "value": OPEN_MAXIMA_URL}]})


def test_open_archive_copy_and_chart_require_the_derived_scope_and_credit():
    story = bundle()
    evidence = story.raw_signal_dump["evidence"]
    evidence["normals_url"] = OPEN_MAXIMA_URL
    assert expected_copy(story) is None
    next(row for row in story.current_facts if row["label"] == "normal_scope")["value"] = OPEN_BASELINE
    assert OPEN_CREDIT in expected_copy(story)
    chart = render_svg(**graphic_spec(story))
    assert OPEN_CREDIT in chart["alt_text"]
    assert b"DATA.GOV.HK" in chart["svg"]
    for wrong in (None, f"{NORMALS_URL}12.htm", f"{NORMALS_URL}11.htm"):
        evidence["normals_url"] = wrong
        assert expected_copy(story) is None
