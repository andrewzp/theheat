"""Hold publication and generic-source aliases for a reviewed HKO draft."""

import pytest

from src.commands import hko_daily_generation as daily, postgres_sourced_generation as generation
from src.commands import hko_comparison_generation as comparison, hko_thunder_generation as thunder
from src.commands.reducer import reduce_command
from src.commands.schema import CommandError
from src.editorial.policy import current_editorial_policy
from src.editorial.revisions import fingerprint, record_human_review
from src.two_bot.types import StoryBundle
from tests.test_command_authority import EDITOR, NOW, PUBLISHER, authority, command, resolver, story


@pytest.mark.parametrize("source,evidence", [
    (daily.BULLETIN.replace(".htm", "p.htm"), {}),
    (daily.BULLETIN.replace("/P2026", "/%502026"), {}),
    (daily.OBSERVED.replace("dataType=RYES&lang=en", "lang=en&dataType=%52YES"), {}),
    ("https://example.invalid/invented", {"report_sha256":daily.REPORT}),
    (thunder.THUNDER.replace("www.info.gov.hk", "info.gov.hk.").replace("P2026", "%502026"), {}),
    (thunder.RAINFALL.replace(".htm", "p.htm") + "?lang=en", {}),
])
def test_regional_brief_cannot_adopt_the_reviewed_record_citation_or_digest(source, evidence):
    kind = "local_temperature"
    event = "unrelated-region-label:2026-12-07"
    bundle = StoryBundle(signal_kind=kind, event_id=event, when="2026-12-07", where="Example site", country="HK",
        headline_metric={"label":"temperature", "value":25.2, "unit":"°C"},
        current_facts=[{"label":"public_advisory_url", "value":source}, {"label":"observed", "value":True}],
        raw_signal_dump={"source":"https://example.invalid/invented", "evidence":evidence})
    generation.source_bundle(bundle.to_dict())
    value = dict(schema_version=1, source_key="regional_observed", source_revision="unrelated",
        captured_at="2026-12-08T00:00:00Z", useful_until="2026-12-28T00:00:00Z", urgent=True,
        bundle=bundle.to_dict(), save=dict(legacy_type=kind, event_id=event, score=None, city="", tweet_date="",
            cooldown_exempt=False, review_context=None, evaluator_metadata=None))
    with pytest.raises(CommandError) as held:
        generation.document(value)
    assert held.value.code == "generation_source_unknown"


@pytest.mark.parametrize("action,payload", [
    ("approve_revision", {"reason":"Synthetic approval"}),
    ("schedule_revision", {"publication_epoch":"fixture-epoch", "reason":"Synthetic schedule", "delay_minutes":30}),
])
@pytest.mark.parametrize("event", [daily.EVENT_ID, thunder.EVENT_ID])
def test_preview_report_never_creates_an_approval_intent(action, payload, event):
    draft = dict(story(), event_id=event)
    policy = current_editorial_policy()
    record_human_review(draft, policy=policy)
    state = {"drafts":[draft], "publish_ledger":{}}
    with pytest.raises(CommandError) as held:
        reduce_command(state, command(draft, action, payload, principal=PUBLISHER), PUBLISHER, now=NOW, editorial_policy=policy)
    assert held.value.code == "hko_daily_review_only"
    assert state["publish_ledger"] == {} and "publish_intent_id" not in draft


@pytest.mark.parametrize("source_key", ["hko_daily_comparison", "regional_observed"])
def test_hko_comparison_discovery_cannot_be_used_as_a_generic_generation_source(source_key):
    kind = "local_temperature"
    event = "unrelated-region-label:2026-12-06"
    bundle = StoryBundle(signal_kind=kind, event_id=event, when="2026-12-06", where="Example site", country="HK",
        headline_metric={"label":"temperature", "value":24.4, "unit":"°C"},
        current_facts=[{"label":"public_advisory_url", "value":
            "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?lang=en&dataType=%52YES&date=20261206"},
            {"label":"observed", "value":True}])
    value = dict(schema_version=1, source_key=source_key, source_revision="unrelated",
        captured_at="2026-12-07T00:00:00Z", useful_until="2026-12-08T00:00:00Z", urgent=True,
        bundle=bundle.to_dict(), save=dict(legacy_type=kind, event_id=event, score=None, city="", tweet_date="",
            cooldown_exempt=False, review_context=None, evaluator_metadata=None))
    with pytest.raises(CommandError) as held:
        generation.document(value)
    assert held.value.code == "generation_source_unknown"


def test_warm_low_review_never_creates_a_publish_intent():
    draft = dict(story(), event_id=comparison.EVENT_PREFIX + "2026-12-07")
    policy = current_editorial_policy()
    record_human_review(draft, policy=policy)
    state = {"drafts":[draft], "publish_ledger":{}}
    request = command(draft, "approve_revision", {"reason":"Synthetic approval"}, principal=PUBLISHER)
    with pytest.raises(CommandError) as held:
        reduce_command(state, request, PUBLISHER, now=NOW, editorial_policy=policy)
    assert held.value.code == "hko_daily_review_only"
    assert state["publish_ledger"] == {} and "publish_intent_id" not in draft


def test_review_only_comparison_refuses_revision_checks_before_loading_origin():
    from src.commands import check_journal, postgres_revision_checks

    draft = dict(story(), event_id=comparison.EVENT_PREFIX + "2026-12-07")
    with pytest.raises(check_journal.CheckJournalError, match="hko_daily_native_media_unavailable"):
        postgres_revision_checks.enroll(None, {}, 1, draft, now=NOW, policy={}, profile="", environment="local")


def test_thunder_review_requires_the_connected_report_authority(tmp_path):
    draft = dict(story(), event_id=thunder.EVENT_ID)
    store = authority(tmp_path, {"drafts": [draft], "publish_ledger": {}})
    before = store.read()
    payload = {"confirmed": True, "reason": "Invented review", "expected_policy_sha256": fingerprint(current_editorial_policy())}
    request = command(draft, "record_review", payload)
    store.accept(request, EDITOR, now=NOW)
    outcome = store.consume(resolver, command_id=request.command_id, now=NOW)
    assert outcome["status"] == "rejected" and outcome["code"] == "hko_thunder_local_review_required"
    assert store.read() == before
