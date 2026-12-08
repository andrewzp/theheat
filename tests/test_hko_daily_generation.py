"""Hold publication and generic-source aliases for a reviewed HKO draft."""

import pytest

from src.commands import hko_daily_generation as daily, postgres_sourced_generation as generation
from src.commands.reducer import reduce_command
from src.commands.schema import CommandError
from src.editorial.policy import current_editorial_policy
from src.editorial.revisions import record_human_review
from src.two_bot.types import StoryBundle
from tests.test_command_authority import NOW, PUBLISHER, command, story


@pytest.mark.parametrize("source,evidence", [
    (daily.BULLETIN.replace(".htm", "p.htm"), {}),
    (daily.BULLETIN.replace("/P2026", "/%502026"), {}),
    (daily.OBSERVED.replace("dataType=RYES&lang=en", "lang=en&dataType=%52YES"), {}),
    ("https://example.invalid/invented", {"report_sha256":daily.REPORT}),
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
def test_preview_report_never_creates_an_approval_intent(action, payload):
    draft = dict(story(), event_id=daily.EVENT_ID)
    policy = current_editorial_policy()
    record_human_review(draft, policy=policy)
    state = {"drafts":[draft], "publish_ledger":{}}
    with pytest.raises(CommandError) as held:
        reduce_command(state, command(draft, action, payload, principal=PUBLISHER), PUBLISHER, now=NOW, editorial_policy=policy)
    assert held.value.code == "hko_daily_review_only"
    assert state["publish_ledger"] == {} and "publish_intent_id" not in draft
