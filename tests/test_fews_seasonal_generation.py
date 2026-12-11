"""The reviewed seasonal story stays bound to its exact scope and citation."""

import pytest

from src.commands import fews_seasonal_generation as fews, retain_fews_seasonal as report
from src.commands import postgres_sourced_generation as generation
from src.commands.schema import CommandError
from src.two_bot.fact_check import local_rejection
from src.two_bot.source_links import format_source_link
from src.two_bot.types import StoryBundle


def _bundle():
    return StoryBundle(signal_kind=fews.KIND, event_id=fews.EVENT_ID, when="2026-09-30", where="Much of South Sudan",
        country="SS", headline_metric={"label": "comparison length", "value": 46, "unit": "years"},
        current_facts=[{"label": "public_source_url", "value": report.SOURCE}],
        raw_signal_dump={"source": report.SOURCE, "evidence": {"source_product": fews.SOURCE_KEY}})


def test_exact_copy_reaches_the_local_fact_check_with_the_source_attached():
    bundle = _bundle()
    linked = format_source_link(report.COPY, bundle)
    assert linked == f"{report.COPY}\n{report.SOURCE}"
    assert local_rejection(linked, [], bundle, {}) is None


@pytest.mark.parametrize(("old", "new"), [
    ("Much of", "All of"),
    ("46 years", "45 years"),
    ("had its", "could see its"),
    ("June–September", "June–November"),
    (report.SOURCE, report.RANK_MAP),
])
def test_changed_scope_or_citation_refuses_before_paid_checks(old, new):
    bundle = _bundle()
    linked = format_source_link(report.COPY, bundle)
    rejected = local_rejection(linked.replace(old, new), [], bundle, {})
    assert rejected is not None and "fews_seasonal_copy_scope" in rejected.failures


def test_another_collector_cannot_claim_the_retained_report_identity():
    bundle = _bundle()
    value = dict(schema_version=1, source_key="regional_observed", source_revision="invented",
                 captured_at="2026-12-05T19:51:50Z", useful_until="2026-12-05T23:00:00Z", urgent=True,
                 bundle=bundle.to_dict(), save=dict(legacy_type=fews.KIND, event_id=fews.EVENT_ID, score=None,
                 city="", tweet_date="", cooldown_exempt=False, review_context=None, evaluator_metadata=None))
    with pytest.raises(CommandError) as refused:
        generation.document(value)
    assert refused.value.code == "generation_source_unknown"


@pytest.mark.parametrize("url, revision", [
    (report.SOURCE, "invented"),
    (report.SOURCE + "/print?ref=ordinary", "invented"),
    ("https://example.test/observed", report.REVIEWED_HTML_SHA256),
])
def test_edition_cannot_enter_generic_writer_even_without_a_fews_marker(url, revision):
    bundle = _bundle()
    bundle.signal_kind = "regional_temperature_anomaly"
    bundle.event_id = "invented-regional-story"
    bundle.raw_signal_dump = {"source": url}
    bundle.current_facts = [{"label": "public_source_url", "value": url}]
    value = dict(schema_version=1, source_key="regional_observed", source_revision=revision,
                 captured_at="2026-12-05T19:51:50Z", useful_until="2026-12-05T23:00:00Z", urgent=True,
                 bundle=bundle.to_dict(), save=dict(legacy_type=bundle.signal_kind, event_id=bundle.event_id, score=None,
                 city="", tweet_date="", cooldown_exempt=False, review_context=None, evaluator_metadata=None))
    with pytest.raises(CommandError) as refused:
        generation.document(value)
    assert refused.value.code == "generation_source_unknown"
