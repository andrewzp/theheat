"""The native rank map never accepts substitute season data or broader copy."""

import base64

import pytest

from src.commands import fews_seasonal_generation as fews, retain_fews_seasonal as report
from src.editorial.revisions import fingerprint
from src.media import fews_rank_map as rank
from src.two_bot.types import StoryBundle


def test_source_binding_rejects_an_unreviewed_raster_or_producer_log():
    with pytest.raises(ValueError, match="fews_rank_map_evidence_changed"):
        rank.crop_raster(b"Invented raster", b"Invented producer log")


def test_outline_uses_the_pinned_public_south_sudan_boundary():
    assert fingerprint(rank.country_outline()) == rank.OUTLINE_SHA


def test_shape_correct_but_substituted_rank_grid_cannot_be_rendered():
    evidence = {"schema_version": 1, "synthetic": False, "event_id": fews.EVENT_ID, "scope": rank.SCOPE,
                "source": dict(rank.SOURCE), "rank_bins": base64.b64encode(bytes([1]) * (270 * 220)).decode(),
                "outline": rank.country_outline(), "input_binding": {}}
    with pytest.raises(ValueError, match="fews_rank_map_evidence_changed"):
        rank.validate(evidence)


def test_caption_preserves_exact_footprint_and_observed_period():
    bundle = StoryBundle(signal_kind=fews.KIND, event_id=fews.EVENT_ID, when="2026-09-30", where="Much of South Sudan",
        country="SS", headline_metric={"label": "years", "value": 46, "unit": "years"},
        current_facts=[], raw_signal_dump={"source": report.SOURCE})
    evidence = {"input_binding": {"bundles": [{"bundle": bundle.to_dict()}]}}
    text = f"{report.COPY}\n{report.SOURCE}"
    assert rank.caption_matches(text, evidence)
    assert not rank.caption_matches(text.replace("Much of", "All of"), evidence)
    assert not rank.caption_matches(text.replace("June–September", "August"), evidence)
