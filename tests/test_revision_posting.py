"""P02: exact revision authorization at the Python publication boundary."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
import importlib
from unittest.mock import MagicMock
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.usefixtures("automatic_publication_release")

from src.editorial.revisions import (
    authorize_draft,
    draft_identity,
    fingerprint,
    initialize_revision,
    has_unresolved_publish,
    invalidate_text,
    record_human_review,
    review_is_current,
)
from src.orchestrator import posting
from src.state import DEFAULT_STATE
from tests.revision_helpers import bind_reviewed_draft, model_review_context
from tests.test_publication_uncertainty import MALFORMED


def _draft(mode="manual", *, suffix="revision", temperature=40):
    draft = {
        "id": f"draft_{suffix}", "event_id": f"event_{suffix}", "type": "monthly_high",
        "text": f"A measured temperature was {temperature} C.",
        "created_at": posting._utc_now_iso(), "updated_at": posting._utc_now_iso(),
        "approval_policy": {"mode": "armed_auto", "can_auto_approve": True},
        "review_context": {"two_bot": {"bundle": {
            "event_id": f"event_{suffix}", "signal_kind": "monthly_high",
            "current_facts": [{"label": "temperature", "value": temperature}],
        }}},
    }
    if mode == "auto":
        draft["auto_approve_at"] = "2000-01-01T00:00:00Z"
        draft["autoship_on_critic_pass"] = True
    return bind_reviewed_draft(draft, mode, "intent_current" if mode == "manual" else None)


@pytest.fixture
def external(monkeypatch):
    # The legacy main facade copies patched public wrappers into split modules.
    # Restore the real sender before boundary tests so a mock left by another
    # test cannot make them pass or fail without exercising production code.
    importlib.reload(posting)
    storage = MagicMock()
    storage.check_daily_cap.return_value = True
    storage.write_state.return_value = True
    send = MagicMock(return_value={"id": "tweet_current"})
    monkeypatch.setattr(posting, "state", storage)
    monkeypatch.setattr(posting, "post_tweet", send)
    monkeypatch.setattr(posting, "post_to_bluesky", MagicMock())
    monkeypatch.setattr(posting, "run_safety_pipeline", MagicMock(return_value=(True, None)))
    monkeypatch.setenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "1")
    return storage, send


def _state(draft):
    state = deepcopy(DEFAULT_STATE)
    state["drafts"] = [draft]
    return state


def _automatic_outcome(capsys):
    prefix = "[posting] automatic outcome "
    [line] = [line.removeprefix(prefix) for line in capsys.readouterr().out.splitlines()
              if line.startswith(prefix)]
    return dict(field.split("=", 1) for field in line.split())


def _legacy_receipt(state, *, conflicting=""):
    event_id = "legacy-event"
    posted = {
        "id": "legacy-draft", "event_id": event_id, "status": "posted",
        "publish_outcome": "confirmed", "tweet_id": "0006",
        "posted_at": "2026-12-08T00:01:00.600Z", "last_publish_attempt_at": "2026-12-08T00:01:00.500Z",
    }
    row = {"intent_id": "legacy-intent", "tweet_id": "0006", "at": "2026-12-07T23:59:59Z"}
    if conflicting == "intent_clock":
        posted["posted_at"] = posted["last_publish_attempt_at"] = row["at"]
    elif conflicting == "crossed_after_return":
        posted["last_publish_attempt_at"] = "2026-12-07T23:59:59.800Z"
    elif conflicting == "future_post_clock":
        posted["posted_at"] = "2026-12-08T15:00:00Z"
    elif conflicting == "no_post_clock":
        posted.pop("posted_at")
    elif conflicting == "draft_only":
        state["drafts"].append(posted)
        return
    elif conflicting == "receipt_mismatch":
        posted["tweet_id"] = "600"
    elif conflicting == "missing_utc_offset":
        posted["posted_at"] = posted["posted_at"].removesuffix("Z")
    elif conflicting == "contradictory_schema":
        row["phase"] = "not_sent"
    elif conflicting == "repeated_x_id":
        row["tweet_id"] = posted["tweet_id"] = "0005"
    elif conflicting == "foreign_event":
        posted["event_id"] = "different-event"
    elif conflicting == "conflicting_post_day":
        state["drafts"].append({**posted, "posted_at": "2026-12-07T23:59:59.500Z",
                                "last_publish_attempt_at": "2026-12-07T23:59:59.400Z"})
    state["publish_ledger"][event_id] = row
    state["drafts"].append(posted)


@pytest.mark.parametrize("conflicting", [
    "", "intent_clock", "crossed_after_return", "future_post_clock", "no_post_clock", "draft_only", "receipt_mismatch", "missing_utc_offset",
    "contradictory_schema", "repeated_x_id", "foreign_event", "conflicting_post_day",
])
def test_legacy_receipt_with_separate_posted_clock_reserves_existing_cap(external, monkeypatch, capsys, conflicting):
    now = datetime(2026, 12, 8, 14, tzinfo=UTC)
    monkeypatch.setattr(posting, "_utc_now", lambda: now)
    draft = _draft("auto")
    bot_state = _state(draft)
    bot_state["daily_tweet_count"] = {now.date().isoformat(): 1}
    bot_state["publish_ledger"] = {
        f"confirmed-{index}": {"phase": "confirmed", "tweet_id": str(index), "confirmed_at": "2026-12-08T07:00:00Z"}
        for index in range(1, 6)
    }
    _legacy_receipt(bot_state, conflicting=conflicting)
    before = deepcopy(bot_state)
    assert posting._automatic_confirmed_slots_remaining(bot_state, now) == int(bool(conflicting))
    assert posting._automatic_confirmed_cap_outlasts(bot_state, now, now + timedelta(hours=1)) is (not conflicting)
    assert not posting._automatic_confirmed_cap_outlasts(bot_state, now, now + timedelta(days=1))
    posting.process_due_drafts(bot_state)
    expected_sends = int(bool(conflicting) and conflicting != "future_post_clock")
    assert posting.run_safety_pipeline.call_count == external[1].call_count == expected_sends
    if not conflicting:
        assert bot_state["drafts"] == before["drafts"] and bot_state["publish_ledger"] == before["publish_ledger"]
        assert _automatic_outcome(capsys)["daily_cap_deferred"] == "1"
    if conflicting == "future_post_clock":
        assert _automatic_outcome(capsys)["spacing_deferred"] == "1"


@pytest.mark.parametrize("mode", ["direct_manual", "direct_auto", "queued_manual", "due_auto"])
@pytest.mark.parametrize("family", ["hko_daily_minimum_record", "hko_daily_warm_low", "hko_observed_december_thunder"])
@pytest.mark.parametrize("marker", ["kind", "event", "reference", "bundle", "bundle_event", "source_product"])
def test_review_only_hong_kong_drafts_hold_before_the_sender(external, monkeypatch, mode, family, marker):
    from src.commands import hko_comparison_generation as comparison, hko_daily_generation as daily
    from src.commands import hko_thunder_generation as thunder

    binding = "auto" if mode.endswith("auto") else "manual"
    draft = _draft(binding)
    source = next(module for module in (daily, comparison, thunder) if module.KIND == family)
    event = comparison.EVENT_PREFIX + "2026-12-08" if source is comparison else source.EVENT_ID
    bundle = draft["review_context"]["two_bot"]["bundle"]
    if marker == "kind":
        draft["type"] = family
    elif marker == "event":
        draft["event_id"] = event
    elif marker == "reference":
        draft["review_context"][source.REFERENCE_KEY] = {"report_sha256": "1" * 64}
    elif marker == "bundle_event":
        bundle["event_id"] = event
    elif marker == "source_product":
        bundle["raw_signal_dump"] = {"evidence": {"source_product": source.SOURCE_KEY}}
    else:
        bundle["signal_kind"] = family
    draft = bind_reviewed_draft(draft, binding, "intent_current" if binding == "manual" else None)
    state = _state(draft)
    if mode == "due_auto":
        posting.process_due_drafts(state)
    elif mode == "queued_manual":
        monkeypatch.setenv("DRAFT_ID", draft["id"])
        monkeypatch.setenv("TWEET_TEXT", draft["text"])
        monkeypatch.setenv("PUBLISH_INTENT_ID", "intent_current")
        posting.run_manual_tweet(state)
    else:
        assert posting.post_approved(draft, state) == "failed"
    assert draft["post_error"] == "This Hong Kong Observatory report is available for local review only."
    assert state["publish_ledger"] == {}
    posting.run_safety_pipeline.assert_not_called()
    external[0].write_state.assert_not_called()
    external[1].assert_not_called()


def test_automatic_outcome_separates_waiting_and_unscheduled_drafts(external, capsys):
    future = _draft("auto")
    future["auto_approve_at"] = "2100-01-01T00:00:00Z"
    manual = {"id": "private-manual", "status": "pending", "text": "private unpublished copy"}
    invalid = {"id": "private-invalid", "status": "pending", "auto_approve_at": "private bad date"}
    bot_state = _state(future)
    bot_state["drafts"].extend([manual, invalid, {"status": "posted"}])
    posting.process_due_drafts(bot_state)
    assert _automatic_outcome(capsys) == {"due": "0", "waiting": "1", "unscheduled": "2"}
    external[1].assert_not_called()


def test_automatic_outcome_reports_policy_hold_without_draft_details(external, monkeypatch, capsys):
    bot_state = _state(_draft("auto"))
    monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "0")
    posting.process_due_drafts(bot_state)
    assert _automatic_outcome(capsys) == {"policy_hold": "1"}
    posting.run_safety_pipeline.assert_not_called()
    external[1].assert_not_called()


@pytest.mark.parametrize("outcome,expected", [
    ("source_hold", "source_hold"),
    ("safety_hold", "safety_hold"),
    ("approval_hold", "approval_hold"),
    ("spacing", "spacing_deferred"),
    ("cap", "daily_cap_deferred"),
    ("unknown", "delivery_unresolved"),
    ("rate_limited", "rate_limited"),
    ("confirmed", "confirmed_current_revision"),
    ("changed_revision", "confirmed_earlier_revision"),
])
def test_automatic_outcome_reports_fixed_disposition(external, monkeypatch, capsys, outcome, expected):
    private_reason = "private diagnostic https://example.invalid/metadata"
    draft = _draft("auto")
    bot_state = _state(draft)
    if outcome == "source_hold":
        monkeypatch.setattr(posting, "_current_nws_source", lambda *_a, **_kw: private_reason)
    elif outcome == "safety_hold":
        posting.run_safety_pipeline.return_value = (False, private_reason)
    elif outcome == "approval_hold":
        draft["text"] = "Private edited text went through no checks."
    elif outcome == "spacing":
        monkeypatch.setattr(posting, "_last_posted_at", lambda _state: posting._utc_now())
    elif outcome == "cap":
        external[0].check_daily_cap.return_value = False
    elif outcome == "unknown":
        external[1].return_value = None
    elif outcome == "rate_limited":
        external[1].return_value = {"error": "rate_limited"}
    elif outcome == "changed_revision":
        def changed(_text, **_attachments):
            invalidate_text(draft, "A different revision")
            return {"id": "older_fixture_receipt"}
        external[1].side_effect = changed

    posting.process_due_drafts(bot_state)
    assert _automatic_outcome(capsys) == {"due": "1", "waiting": "0", "unscheduled": "0", expected: "1"}
    assert external[1].call_count == int(outcome in {"unknown", "rate_limited", "confirmed", "changed_revision"})


@pytest.mark.parametrize("prior_receipts", [0, 5])
def test_lost_create_reply_reserves_spacing_across_sender_runs(external, monkeypatch, prior_receipts):
    from src.posting import outbox_outcome
    from src.state import _merge_publish_ledger

    now = datetime(2026, 12, 8, 14, tzinfo=UTC)
    monkeypatch.delenv("THEHEAT_MIN_TWEET_SPACING_MIN", raising=False)
    monkeypatch.setattr(posting, "_utc_now", lambda: now)
    monkeypatch.setattr(posting, "_utc_now_iso", lambda: now.isoformat())
    first = _draft("auto")
    second = _draft("auto", suffix="second", temperature=41)
    expected_second = deepcopy(second)
    bot_state = _state(first)
    bot_state["drafts"].append(second)
    bot_state["publish_ledger"] = {
        f"prior-{index}": {"phase": "confirmed", "tweet_id": str(index), "confirmed_at": (
            now - timedelta(hours=index * 2)
        ).isoformat()}
        for index in range(1, prior_receipts + 1)
    }

    def lost_reply(_text, **_attachments):
        nonlocal now
        outbox_outcome.begin("create")
        now += timedelta(minutes=1)
        raise TimeoutError("Invented lost Create response")

    storage, send = external
    saved_intent = {}

    def save(state, **_expected):
        saved_intent.update(deepcopy(state["publish_ledger"]))
        return True

    storage.write_state.side_effect = save
    send.side_effect = lost_reply
    posting.process_due_drafts(bot_state)
    assert send.call_count == 1
    assert posting.run_safety_pipeline.call_count == 1
    assert second == expected_second
    assert first["publish_outcome"] == "unknown"
    assert bot_state["publish_ledger"][first["event_id"]]["tweet_id"] is None
    assert saved_intent[first["event_id"]]["phase"] == "submitted"
    storage.increment_daily_count.assert_not_called()

    returned_at = now
    bot_state["publish_ledger"] = _merge_publish_ledger(saved_intent, bot_state["publish_ledger"])
    send.side_effect = None
    send.return_value = {"id": "54321"}
    now = returned_at + timedelta(minutes=119)
    posting.process_due_drafts(bot_state)
    assert send.call_count == 1
    assert posting.run_safety_pipeline.call_count == 1
    assert second == expected_second

    now = returned_at + timedelta(minutes=120)
    posting.process_due_drafts(bot_state)
    if prior_receipts == 5:
        assert send.call_count == posting.run_safety_pipeline.call_count == 1
        assert second == expected_second
        assert has_unresolved_publish(first, bot_state)
        storage.increment_daily_count.assert_not_called()
        now = datetime(2026, 12, 9, 0, 1, tzinfo=UTC)
        # Refresh only time-dependent approved fixture evidence. The real draft
        # remains unresolved and this fixture uses a distinct new-day candidate.
        second = _draft("auto", suffix="day-two", temperature=42)
        bot_state["drafts"] = [first, second]
        posting.process_due_drafts(bot_state)
    assert send.call_count == posting.run_safety_pipeline.call_count == 2
    assert second["tweet_id"] == "54321"
    assert has_unresolved_publish(first, bot_state)
    storage.increment_daily_count.assert_called_once()


@pytest.mark.parametrize("phase,stage,seconds_ago,expected_sends", [
    ("submitted", None, 1800, 0),
    ("submitted", None, -1, 0),
    ("unknown", "create", 1800, 0),
    ("unknown", "upload", 1800, 1),
    ("unknown", "alt", 1800, 1),
    ("not_sent", "create", 1800, 1),
])
def test_retained_possible_create_paces_other_stories_only_if_create_could_have_run(
    external, monkeypatch, phase, stage, seconds_ago, expected_sends,
):
    now = datetime(2026, 12, 8, 14, tzinfo=UTC)
    monkeypatch.delenv("THEHEAT_MIN_TWEET_SPACING_MIN", raising=False)
    monkeypatch.setattr(posting, "_utc_now", lambda: now)
    bot_state = _state(_draft("auto"))
    bot_state["publish_ledger"]["other_event"] = {
        "phase": "not_sent",
        "attempt_conflicts": [{
            "phase": phase, "at": (now - timedelta(seconds=seconds_ago)).isoformat(),
            "delivery_outcome": {"stage": stage},
        }],
    }
    posting.process_due_drafts(bot_state)
    assert external[1].call_count == expected_sends
    assert posting.run_safety_pipeline.call_count == expected_sends


@pytest.mark.parametrize("case,confirmed,aggregate,expected_sends", [
    ("lost-create", 5, 1, 0),
    ("lost-create", 3, 5, 0),
    ("lost-create", 4, 4, 1),
    ("duplicate", 4, 4, 1),
    ("not-sent", 5, 5, 1),
    ("earlier-day", 5, 5, 1),
    ("across-midnight", 5, 5, 0),
    ("submitted-across-midnight", 5, 5, 0),
    ("submitted-before-crossing-window", 5, 5, 1),
    ("pre-create", 5, 5, 1),
    ("submitted", 5, 5, 0),
    ("resolved-to-receipt", 4, 4, 1),
    ("distinct-revision", 4, 4, 0),
])
def test_possible_create_reserves_daily_capacity_without_becoming_a_receipt(
    external, monkeypatch, case, confirmed, aggregate, expected_sends,
):
    now = datetime(2026, 12, 8, 14, tzinfo=UTC)
    monkeypatch.delenv("THEHEAT_MIN_TWEET_SPACING_MIN", raising=False)
    monkeypatch.setattr(posting, "_utc_now", lambda: now)
    bot_state = _state(_draft("auto"))
    bot_state["daily_tweet_count"] = {now.date().isoformat(): aggregate}
    receipt_time = "2026-12-08T07:00:00Z"
    bot_state["publish_ledger"] = {
        f"confirmed-{index}": {"phase": "confirmed", "tweet_id": str(index), "confirmed_at": receipt_time}
        for index in range(1, confirmed + 1)
    }
    possible = {
        "phase": "unknown", "tweet_id": None, "at": receipt_time,
        "intent_id": "fixture-intent", "content_revision": 1,
        "text": "Invented approved text", "text_sha256": "a" * 64, "evidence_sha256": "b" * 64,
        "delivery_outcome": {"status": "unknown", "stage": "create"},
    }
    if case in {"earlier-day", "across-midnight"}:
        possible["at"] = "2026-12-07T23:59:00Z"
    if case == "earlier-day":
        possible["outcome_unknown_at"] = "2026-12-07T23:59:30Z"
    if case == "across-midnight":
        possible["outcome_unknown_at"] = "2026-12-08T00:01:00Z"
    if case == "pre-create":
        possible["delivery_outcome"]["stage"] = "upload"
    if case.startswith("submitted"):
        possible["phase"] = "submitted"
        del possible["delivery_outcome"]
    if case == "submitted-across-midnight":
        possible["at"] = "2026-12-07T23:40:00Z"
    if case == "submitted-before-crossing-window":
        possible["at"] = "2026-12-07T23:39:59Z"
    row = possible
    if case == "duplicate":
        row = possible | {"attempt_conflicts": [deepcopy(possible)]}
    elif case == "not-sent":
        row = possible | {"phase": "not_sent", "attempt_conflicts": [deepcopy(possible)],
                          "delivery_outcome": {"status": "not_sent", "stage": "create",
                                               "proof": "complete_create_rate_limit_response"}}
    elif case in {"resolved-to-receipt", "distinct-revision"}:
        row = possible | {"phase": "confirmed", "tweet_id": "11111", "confirmed_at": receipt_time,
                          "attempt_conflicts": [deepcopy(possible)]}
        if case == "distinct-revision":
            row["content_revision"] = 2
    bot_state["publish_ledger"]["earlier-event"] = row
    before = deepcopy(row)
    approval = deepcopy(bot_state["drafts"][0])

    posting.process_due_drafts(bot_state)

    storage, transport = external
    assert transport.call_count == posting.run_safety_pipeline.call_count == expected_sends
    assert storage.increment_daily_count.call_count == expected_sends
    assert bot_state["publish_ledger"]["earlier-event"] == before
    if not expected_sends:
        assert bot_state["drafts"] == [approval]


@pytest.mark.parametrize("outcome", ["confirmed", "unknown", "exception", "rate_limited"])
def test_x_only_delivery_preserves_receipt_and_never_crossposts(external, monkeypatch, outcome):
    from src.posting import bluesky

    monkeypatch.setattr(bluesky, "BLUESKY_HANDLE", "invented.test")
    monkeypatch.setattr(bluesky, "BLUESKY_APP_PASSWORD", "invented-test-only")
    posting.post_to_bluesky.side_effect = AssertionError("X approval must not crosspost")
    draft = _draft()
    identity = draft_identity(draft)
    bot_state = _state(draft)
    if outcome == "unknown":
        external[1].return_value = None
    elif outcome == "exception":
        external[1].side_effect = TimeoutError("Invented lost X response")
    elif outcome == "rate_limited":
        external[1].return_value = {"error": "rate_limited"}

    result = posting.post_approved(draft, bot_state)
    expected = {"confirmed": "posted", "rate_limited": "rate_limited"}.get(outcome, "failed")
    assert result == expected
    external[1].assert_called_once_with(draft["text"], media_png=None, alt_text=None)
    posting.post_to_bluesky.assert_not_called()
    row = bot_state["publish_ledger"][draft["event_id"]]
    assert all(row[key] == value for key, value in identity.items())
    assert row["phase"] == {"confirmed": "confirmed", "rate_limited": "not_sent"}.get(outcome, "unknown")
    if outcome == "confirmed":
        assert row["tweet_id"] == draft["tweet_id"] == "tweet_current"
        assert draft["status"] == "posted"
        external[0].increment_daily_count.assert_called_once_with(bot_state)
    else:
        assert not row["tweet_id"] and not draft.get("tweet_id")
        external[0].increment_daily_count.assert_not_called()

    if outcome != "rate_limited":
        # Restarting from retained state cannot resend a receipt or an unknown attempt.
        restarted = deepcopy(bot_state)
        assert posting.post_approved(restarted["drafts"][0], restarted) == "failed"
        assert external[1].call_count == 1
        posting.post_to_bluesky.assert_not_called()


@pytest.mark.parametrize("mode", ["manual", "auto"])
@pytest.mark.parametrize("outcome", ["missing_credential", "provider_error", "empty_response"])
def test_unavailable_required_safety_blocks_real_posting_paths(external, monkeypatch, mode, outcome):
    from google import genai
    from src.voice import safety

    safety._SAFETY_CACHE.clear()
    monkeypatch.setattr(safety, "GEMINI_API_KEY", "" if outcome == "missing_credential" else "synthetic-key")
    generate = MagicMock(return_value=SimpleNamespace(text=""))
    if outcome == "provider_error":
        generate.side_effect = RuntimeError("synthetic failure")
    monkeypatch.setattr(genai, "Client", MagicMock(return_value=SimpleNamespace(
        models=SimpleNamespace(generate_content=generate))))
    real_safety = MagicMock(wraps=safety.run_safety_pipeline)
    monkeypatch.setattr(posting, "run_safety_pipeline", real_safety)
    draft = _draft(mode)
    state = _state(draft)
    if mode == "manual":
        monkeypatch.setenv("DRAFT_ID", draft["id"])
        monkeypatch.setenv("TWEET_TEXT", draft["text"])
        monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
        posting.run_manual_tweet(state)
    else:
        posting.process_due_drafts(state)
    real_safety.assert_called_once_with(draft["text"])
    assert generate.call_count == (0 if outcome == "missing_credential" else 1)
    external[1].assert_not_called()
    assert not state["publish_ledger"]
    assert draft["status"] == "pending" and not draft.get("approval_binding")
    assert "safety_" in draft["post_error"] and "auto_approve_at" not in draft


@pytest.mark.parametrize("mode", ["manual", "auto"])
def test_final_safety_usage_joins_exact_revision_and_receipt(external, monkeypatch, mode):
    from google import genai
    from src.two_bot import usage_ledger
    from src.voice import safety

    monkeypatch.setattr(usage_ledger, "_BUFFER", [])
    monkeypatch.setattr(safety, "_SAFETY_CACHE", safety.OrderedDict())
    monkeypatch.setattr(safety, "GEMINI_API_KEY", "synthetic-key")
    generate = MagicMock(return_value=SimpleNamespace(
        text="NO", candidates=[SimpleNamespace(finish_reason="STOP")],
        usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=1),
    ))
    monkeypatch.setattr(genai, "Client", MagicMock(return_value=SimpleNamespace(
        models=SimpleNamespace(generate_content=generate))))
    monkeypatch.setattr(posting, "run_safety_pipeline", safety.run_safety_pipeline)
    external[1].return_value = {"id": "900"}
    draft = _draft(mode)
    state = _state(draft)
    if mode == "manual":
        monkeypatch.setenv("DRAFT_ID", draft["id"])
        monkeypatch.setenv("TWEET_TEXT", draft["text"])
        monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
        posting.run_manual_tweet(state)
    else:
        posting.process_due_drafts(state)
    external[1].assert_called_once()
    receipt = state["publish_ledger"][draft["event_id"]]
    assert receipt["phase"] == "confirmed" and receipt["tweet_id"] == "900"
    assert usage_ledger.drain_into_state(state) == 1
    [row] = state["llm_usage_observations"]["observations"]
    assert row["stage"] == "safety"
    assert row["attribution"] == {
        "schema_version": 1, "status": "joined_operation", "operation": "publish",
        "path": "manual" if mode == "manual" else "ordinary", "attempt": None, "event_id": None,
        "publication_sha256": fingerprint([
            draft["event_id"], receipt["intent_id"], receipt["content_revision"],
            receipt["text_sha256"], receipt["evidence_sha256"],
        ]),
    }
    assert generate.call_count == 1
    # Subsequent safety work on this process cannot inherit the publishing identity.
    assert safety.check_llm("A separate ground observer reported a reading.") == (True, None)
    [next_row] = usage_ledger._BUFFER
    assert "publication_sha256" not in next_row["usage_observation"]["attribution"]


@pytest.mark.parametrize("change", ["text", "evidence", "fact_check", "approval", "conflict", "revision"])
def test_final_send_rejects_stale_or_conflicting_binding(external, change):
    draft = _draft()
    if change == "text":
        draft["text"] = "A measured temperature was 50 C."
    elif change == "evidence":
        draft["review_context"]["two_bot"]["bundle"]["current_facts"][0]["value"] = 50
    elif change == "fact_check":
        draft["review_context"]["two_bot"]["fact_check"]["passed"] = False
    elif change == "approval":
        draft["approval_binding"]["text_sha256"] = "stale"
    elif change == "conflict":
        draft["revision_conflicts"] = [{"text": "another revision"}]
    else:
        draft["content_revision"] += 1
    state = _state(draft)

    assert posting.post_approved(draft, state) == "failed"
    external[1].assert_not_called()
    external[0].write_state.assert_not_called()
    assert not state["publish_ledger"]


def test_legacy_approved_status_does_not_authorize_tracked_send(external):
    draft = {"id": "legacy", "text": "Legacy approved text", "status": "approved"}
    assert posting.post_approved(draft, _state(draft)) == "failed"
    external[1].assert_not_called()


@pytest.mark.parametrize("remove", ["review_binding", "approval_binding", "review_context"])
def test_premarked_autoship_cannot_skip_current_checks(external, remove):
    draft = _draft("auto")
    draft.pop(remove)
    posting.process_due_drafts(_state(draft))
    external[1].assert_not_called()
    assert draft["approval_mode"] == "manual"
    assert "auto_approve_at" not in draft
    assert "autoship_attempted" not in draft


def test_current_auto_revision_is_marked_before_durable_write_and_network(external):
    draft = _draft("auto")
    original = deepcopy(draft)
    state = _state(draft)

    def write(submitted_state, *, expected_draft, expected_publish_ledger, before_write):
        assert expected_draft == original
        assert expected_publish_ledger is None
        assert before_write(_state(expected_draft))
        assert draft["autoship_attempted"] is True
        assert draft["publish_outcome"] == "submitted"
        row = submitted_state["publish_ledger"][draft["event_id"]]
        assert row["phase"] == "submitted"
        assert row["text"] == original["text"]
        assert all(row[k] == v for k, v in draft_identity(original).items())
        external[1].assert_not_called()
        return True

    external[0].write_state.side_effect = write
    assert posting.post_approved(draft, state) == "posted"
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    assert draft["publish_outcome"] == "confirmed"
    external[1].assert_called_once_with(original["text"], media_png=None, alt_text=None)


def test_observed_stale_storage_write_aborts_without_network(external):
    draft = _draft()
    external[0].write_state.return_value = False
    state = _state(draft)
    assert posting.post_approved(draft, state) == "failed"
    external[1].assert_not_called()
    assert draft["publish_outcome"] == "not_sent"
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "not_sent"


@pytest.mark.parametrize("change", ["text", "intent", "identity", "missing_intent", "wrong_draft"])
def test_queued_manual_request_rejects_superseded_request(external, monkeypatch, change):
    draft = _draft()
    monkeypatch.setenv("DRAFT_ID", draft["id"])
    monkeypatch.setenv("TWEET_TEXT", draft["text"])
    monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
    if change == "text":
        monkeypatch.setenv("TWEET_TEXT", "different text that passes safety")
    elif change == "intent":
        monkeypatch.setenv("PUBLISH_INTENT_ID", "intent_old")
    elif change == "identity":
        # Same text after A -> B -> A still requires a new authorization.
        original_text = draft["text"]
        invalidate_text(draft, "A different draft.")
        invalidate_text(draft, original_text)
        record_human_review(draft)
        authorize_draft(draft, "manual", "intent_new")
        draft["status"] = "approved"
    elif change == "missing_intent":
        monkeypatch.delenv("PUBLISH_INTENT_ID")
    else:
        monkeypatch.setenv("DRAFT_ID", "nonexistent")
    posting.run_manual_tweet(_state(draft))
    external[1].assert_not_called()
    posting.run_safety_pipeline.assert_not_called()


def test_queued_manual_request_uses_exact_current_text(external, monkeypatch):
    draft = _draft()
    monkeypatch.setenv("DRAFT_ID", draft["id"])
    monkeypatch.setenv("TWEET_TEXT", draft["text"])
    monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
    posting.run_manual_tweet(_state(draft))
    external[1].assert_called_once_with(draft["text"], media_png=None, alt_text=None)
    assert draft["status"] == "posted"


@pytest.mark.parametrize("phase", [None, "submitted", "unknown"])
def test_old_unresolved_attempt_never_expires_or_retries(external, phase):
    draft = _draft("auto")
    row = {"intent_id": "old_attempt", "tweet_id": None, "at": "2000-01-01T00:00:00Z"}
    if phase:
        row["phase"] = phase
    state = _state(draft)
    state["publish_ledger"][draft["event_id"]] = deepcopy(row)
    posting.process_due_drafts(state)
    assert state["publish_ledger"][draft["event_id"]] == row
    external[1].assert_not_called()


def test_attempt_conflict_blocks_even_when_top_receipt_matches(external):
    draft = _draft()
    state = _state(draft)
    state["publish_ledger"][draft["event_id"]] = {
        **draft_identity(draft), "tweet_id": "known", "phase": "confirmed",
        "attempt_conflicts": [{"intent_id": "other", "phase": "unknown"}],
    }
    assert posting.post_approved(draft, state) == "failed"
    external[1].assert_not_called()


@pytest.mark.parametrize("path", ["manual", "auto", "queued_manual", "due"])
@pytest.mark.parametrize("evidence", ["nested", "draft_only", "draft_with_not_sent", "alias_unknown", "alias_confirmed",
                                      "clock_conflict", "alias_clock_conflict"])
def test_retained_receipt_blocks_real_sender(external, monkeypatch, path, evidence):
    draft = _draft("auto" if path in ("auto", "due") else "manual")
    state = _state(draft)
    receipt = {**draft_identity(draft), "phase": "confirmed", "tweet_id": "already_on_x"}
    ledger = state["publish_ledger"]
    if evidence == "nested":
        ledger[draft["event_id"]] = {"phase": "not_sent", "attempt_conflicts": [receipt]}
    elif evidence == "alias_unknown":
        ledger[draft["id"]] = {"phase": "unknown", "intent_id": "prior_attempt"}
    elif evidence == "alias_confirmed":
        ledger[draft["id"]] = receipt
    elif evidence in ("clock_conflict", "alias_clock_conflict"):
        key = draft["event_id"] if evidence == "clock_conflict" else f" {draft['event_id']} "
        ledger[key] = {"phase": "not_sent", "confirmed_at": "2026-12-08T02:02:00Z"}
    else:
        draft["tweet_id"] = receipt["tweet_id"]
        if evidence == "draft_with_not_sent":
            ledger[draft["event_id"]] = {"phase": "not_sent"}
    original = deepcopy(ledger)

    if path == "queued_manual":
        monkeypatch.setenv("DRAFT_ID", draft["id"])
        monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
        monkeypatch.setenv("THEHEAT_SENDER_TEXT_SOURCE", "state")
        posting.run_manual_tweet(state)
    elif path == "due":
        posting.process_due_drafts(state)
    else:
        assert posting.post_approved(draft, state) == "failed"

    external[1].assert_not_called()
    external[0].write_state.assert_not_called()
    posting.run_safety_pipeline.assert_not_called()
    assert state["publish_ledger"] == original
    assert draft.get("status") != "posted"


def test_distinct_confirmed_ids_do_not_repair_an_interrupted_draft(external):
    draft = _draft("auto")
    draft.update(publish_outcome="submitted", autoship_attempted=True)
    state = _state(draft)
    receipt = {**draft_identity(draft), "phase": "confirmed", "tweet_id": "one_receipt"}
    receipt["attempt_conflicts"] = [{**receipt, "tweet_id": "another_receipt"}]
    state["publish_ledger"][draft["event_id"]] = deepcopy(receipt)

    posting.process_due_drafts(state)

    external[1].assert_not_called()
    assert draft["publish_outcome"] == "submitted"
    assert draft.get("status") != "posted"
    assert state["publish_ledger"][draft["event_id"]] == receipt


@pytest.mark.parametrize("case", MALFORMED, ids=lambda case: case["name"])
@pytest.mark.parametrize("path", ["manual", "auto", "queued_manual", "due"])
def test_malformed_conflicts_never_reach_storage_or_platform(external, monkeypatch, case, path):
    draft = _draft("auto" if path in ("auto", "due") else "manual")
    state = _state(draft)
    state["publish_ledger"][draft["event_id"]] = deepcopy(case["row"])
    original = deepcopy(state["publish_ledger"])
    if path == "due":
        posting.process_due_drafts(state)
    elif path == "queued_manual":
        monkeypatch.setenv("DRAFT_ID", draft["id"])
        monkeypatch.setenv("TWEET_TEXT", draft["text"])
        monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
        posting.run_manual_tweet(state)
    else:
        assert posting.post_approved(draft, state) == "failed"
    assert state["publish_ledger"] == original
    assert has_unresolved_publish(draft, state)
    external[0].write_state.assert_not_called()
    external[1].assert_not_called()
    posting.post_to_bluesky.assert_not_called()
    posting.run_safety_pipeline.assert_not_called()


@pytest.mark.parametrize("case", [case for case in MALFORMED if isinstance(case["row"], dict)], ids=lambda case: case["name"])
def test_matching_receipt_cannot_clear_unknown_with_malformed_conflicts(external, case):
    draft = _draft("auto")
    draft.update(publish_outcome="unknown", autoship_attempted=True)
    state = _state(draft)
    row = {**draft_identity(draft), "tweet_id": "retained_receipt", "phase": "confirmed",
           "attempt_conflicts": deepcopy(case["row"]["attempt_conflicts"])}
    state["publish_ledger"][draft["event_id"]] = deepcopy(row)
    posting._reconcile_publish_ledger(state)
    assert draft["publish_outcome"] == "unknown"
    assert draft["status"] != "posted"
    assert state["publish_ledger"][draft["event_id"]] == row
    assert "unverified revision" in draft["post_error"]
    external[0].write_state.assert_not_called()
    external[1].assert_not_called()


def test_lost_response_retains_attempt_and_blocks_reapproval_retry(external):
    draft = _draft()
    state = _state(draft)
    external[1].side_effect = TimeoutError("response lost")
    assert posting.post_approved(draft, state) == "failed"
    row = deepcopy(state["publish_ledger"][draft["event_id"]])
    assert row["phase"] == "unknown"
    assert draft["publish_outcome"] == "unknown"
    authorize_draft(draft, "manual", "new_queue_intent")
    assert posting.post_approved(draft, state) == "failed"
    assert state["publish_ledger"][draft["event_id"]] == row
    assert external[1].call_count == 1


def test_known_rate_limit_remains_retryable_for_unchanged_revision(external):
    draft = _draft("auto")
    state = _state(draft)
    external[1].side_effect = [{"error": "rate_limited"}, {"id": "second_attempt"}]
    assert posting.post_approved(draft, state) == "rate_limited"
    assert draft["publish_outcome"] == "not_sent"
    assert "autoship_attempted" not in draft
    assert posting.post_approved(draft, state) == "posted"
    assert external[1].call_count == 2


def test_receipt_for_older_revision_does_not_label_current_text_posted(external):
    draft = _draft("auto")
    receipt = {**draft_identity(draft), "text": draft["text"], "tweet_id": "older", "phase": "confirmed"}
    invalidate_text(draft, "A revised temperature statement.")
    state = _state(draft)
    state["publish_ledger"][draft["event_id"]] = deepcopy(receipt)
    posting.process_due_drafts(state)
    assert draft["status"] == "pending"
    assert not draft.get("tweet_id")
    assert state["publish_ledger"][draft["event_id"]] == receipt
    assert "another or unverified revision" in draft["post_error"]
    external[1].assert_not_called()


def test_matching_receipt_repairs_interrupted_submitted_state(external):
    draft = _draft("auto")
    attempt_at = "2026-06-12T12:00:00Z"
    confirmed_at = "2026-06-12T12:01:00Z"
    draft.update(publish_outcome="submitted", autoship_attempted=True, last_publish_attempt_at=attempt_at)
    state = _state(draft)
    state["publish_ledger"][draft["event_id"]] = {
        **draft_identity(draft), "text": draft["text"], "tweet_id": "already_sent", "phase": "confirmed",
        "at": attempt_at, "confirmed_at": confirmed_at,
    }
    posting.process_due_drafts(state)
    assert draft["status"] == "posted"
    assert draft["publish_outcome"] == "confirmed"
    assert draft["last_publish_attempt_at"] == attempt_at
    assert draft["posted_at"] == confirmed_at
    external[1].assert_not_called()


@pytest.mark.parametrize("evidence", ["no_clock", "modern_attempt", "legacy_clock"])
def test_receipt_recovery_does_not_turn_an_attempt_or_the_repair_time_into_a_post_time(
    external, monkeypatch, evidence,
):
    now = datetime(2026, 12, 9, 2, tzinfo=UTC)
    monkeypatch.setattr(posting, "_utc_now", lambda: now)
    monkeypatch.setattr(posting, "_utc_now_iso", lambda: now.isoformat())
    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
    recovered = _draft("auto")
    recovered.update(publish_outcome="submitted", autoship_attempted=True)
    stale_snapshot = deepcopy(recovered)
    stale_snapshot["updated_at"] = "2099-01-01T00:00:00+00:00"
    alternate = _draft("auto", suffix="alternate")
    state = _state(recovered)
    state["drafts"].append(alternate)
    at = (now - timedelta(minutes=3)).isoformat()
    receipt = {**draft_identity(recovered), "tweet_id": "12345"}
    if evidence != "legacy_clock":
        receipt["phase"] = "confirmed"
        receipt["intent_id"] = "invented-attempt"
    if evidence != "no_clock":
        receipt["at"] = at
    state["publish_ledger"][recovered["event_id"]] = deepcopy(receipt)

    posting.process_due_drafts(state)

    assert recovered["status"] == "posted"
    assert recovered["tweet_id"] == "12345"
    assert recovered["publish_outcome"] == "confirmed"
    assert state["publish_ledger"][recovered["event_id"]] == receipt
    assert "auto_approve_at" not in recovered
    if evidence == "legacy_clock":
        assert recovered["posted_at"] == at
    else:
        assert "posted_at" not in recovered
        assert recovered["undated_receipt_spacing_at"] == (now.isoformat() if evidence == "no_clock" else at)
        from src.state import _merge_draft_pair

        merged = _merge_draft_pair(recovered, stale_snapshot)
        assert "posted_at" not in merged
        assert merged["status"] == "posted" and merged["publish_outcome"] == "confirmed"
        assert merged["undated_receipt_spacing_at"] == recovered["undated_receipt_spacing_at"]
        guard_state = _state(merged)
        spacing_at = datetime.fromisoformat(merged["undated_receipt_spacing_at"])
        spacing = timedelta(hours=2)
        assert posting._automatic_spacing_hold(guard_state, spacing_at + spacing - timedelta(seconds=1), spacing)
        assert not posting._automatic_spacing_hold(guard_state, spacing_at + spacing, spacing)
        later = {**recovered, "undated_receipt_spacing_at": (spacing_at + timedelta(microseconds=1)).isoformat()}
        for first, second in ((recovered, later), (later, recovered)):
            assert _merge_draft_pair(first, second)["undated_receipt_spacing_at"] == later["undated_receipt_spacing_at"]
    assert alternate["status"] == "pending"
    posting.run_safety_pipeline.assert_not_called()
    external[0].write_state.assert_not_called()
    external[1].assert_not_called()


@pytest.mark.parametrize("retain_draft,receipt_id", [(False, "12345"), (True, "12345"), (False, 12345)])
def test_inverted_confirmation_preserves_receipt_and_spacing(external, monkeypatch, retain_draft, receipt_id):
    from freezegun import freeze_time

    attempt = datetime(2026, 12, 9, 2, tzinfo=UTC)
    now = attempt + timedelta(minutes=1)
    monkeypatch.setattr(posting, "_utc_now", lambda: now)
    monkeypatch.setattr(posting, "_utc_now_iso", lambda: now.isoformat())
    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
    recovered = _draft("auto", suffix="previous")
    recovered.update(publish_outcome="submitted", autoship_attempted=True)
    next_draft = _draft("auto", suffix="next", temperature=41)
    bot_state = _state(next_draft)
    if retain_draft:
        bot_state["drafts"].insert(0, recovered)
    receipt = {**draft_identity(recovered), "intent_id": "retained-invented-id",
        "phase": "confirmed", "tweet_id": receipt_id, "at": attempt.isoformat(),
        "confirmed_at": (attempt - timedelta(hours=5)).isoformat()}
    bot_state["publish_ledger"][recovered["event_id"]] = deepcopy(receipt)
    next_before = deepcopy(next_draft)

    with freeze_time(now):
        posting.process_due_drafts(bot_state)

    assert next_draft == next_before
    assert bot_state["publish_ledger"][recovered["event_id"]] == receipt
    posting.run_safety_pipeline.assert_not_called()
    external[0].write_state.assert_not_called()
    external[1].assert_not_called()
    upper_bound = attempt + posting._SEND_JOB_TIMEOUT
    if retain_draft:
        assert recovered["status"] == "posted" and recovered["tweet_id"] == "12345"
        assert "posted_at" not in recovered
        assert recovered["undated_receipt_spacing_at"] == attempt.isoformat()
    spacing = timedelta(hours=2)
    assert posting._automatic_spacing_hold(bot_state, upper_bound + spacing - timedelta(microseconds=1), spacing)
    assert not posting._automatic_spacing_hold(bot_state, upper_bound + spacing, spacing)

    now = upper_bound + spacing
    with freeze_time(now):
        posting.process_due_drafts(bot_state)
    external[1].assert_called_once()
    assert next_draft["status"] == "posted"
    assert bot_state["publish_ledger"][recovered["event_id"]] == receipt


def test_inverted_confirmation_reserves_capacity_once_without_crediting_the_wrong_day(external, monkeypatch):
    now = datetime(2026, 12, 9, 14, tzinfo=UTC)
    monkeypatch.setattr(posting, "_utc_now", lambda: now)
    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
    next_draft = _draft("auto")
    bot_state = _state(next_draft)
    known = {f"confirmed-{index}": {"phase": "confirmed", "tweet_id": str(index),
        "confirmed_at": (now - timedelta(hours=7)).isoformat()} for index in range(1, 6)}
    bad = {"phase": "confirmed", "intent_id": "invented-confirmed-id", "tweet_id": "721",
           "at": "2026-12-09T00:00:01Z", "confirmed_at": "2026-12-08T23:59:59Z"}
    duplicate = {**bad, "tweet_id": "0721"}
    bot_state["publish_ledger"] = {**known, "earlier": {**bad, "attempt_conflicts": [duplicate]}}
    assert posting._automatic_confirmed_slots_remaining(bot_state, now) == 1
    wrong_day = datetime(2026, 12, 8, 23, 59, 59, tzinfo=UTC)
    assert posting._automatic_confirmed_slots_remaining(bot_state, wrong_day) == 6
    posting.process_due_drafts(bot_state)
    assert next_draft["status"] == "pending"
    posting.run_safety_pipeline.assert_not_called()
    external[1].assert_not_called()
    external[0].write_state.assert_not_called()

    # Aliases and a valid copy each describe the same receipt.
    bot_state["publish_ledger"].pop("confirmed-5")
    assert not posting._automatic_daily_cap_reached(bot_state, now)
    bot_state["publish_ledger"]["confirmed-5"] = known["confirmed-5"]
    # The same receipt already accounted for by a valid copy uses one slot.
    bot_state["publish_ledger"].pop("confirmed-5")
    bot_state["publish_ledger"]["valid-counterpart"] = {
        **bad, "confirmed_at": "2026-12-09T03:00:01Z",
    }
    assert not posting._automatic_daily_cap_reached(bot_state, now)
    assert not posting._automatic_daily_cap_reached(bot_state, now + timedelta(days=1))


def test_sender_memory_uses_frozen_submitted_text_even_if_object_changes(external):
    draft = _draft()
    original = deepcopy(draft)
    state = _state(draft)

    def send(text, **kwargs):
        draft["text"] = "An unrelated edit during the network call."
        return {"id": "sent_original"}

    external[1].side_effect = send
    assert posting.post_approved(draft, state) == "posted"
    row = state["publish_ledger"][draft["event_id"]]
    assert row["text"] == original["text"]
    assert row["text_sha256"] == draft_identity(original)["text_sha256"]
    assert state["memory"]["shipped_tweets"][0]["tweet_text"] == original["text"]
    assert draft["status"] != "posted"


def test_appended_url_does_not_inherit_checks_for_original_text():
    original = "Bavi is forecast to approach the coast."
    draft = {
        "id": "url_append", "text": original + "\nhttps://example.test/advisory",
        "review_context": model_review_context(original),
    }
    initialize_revision(draft)
    assert not review_is_current(draft)


def test_explicit_ad_hoc_text_path_is_refused(external, monkeypatch):
    monkeypatch.delenv("DRAFT_ID", raising=False)
    monkeypatch.delenv("PUBLISH_INTENT_ID", raising=False)
    monkeypatch.setenv("TWEET_TEXT", "  Ad hoc manual text.  ")
    posting.run_manual_tweet(deepcopy(DEFAULT_STATE))
    external[1].assert_not_called()


def test_success_receipt_merges_with_submitted_state_as_one_attempt(external):
    from src.state import _merge_publish_ledger

    draft = _draft()
    state = _state(draft)
    submitted = {}

    def write(incoming, **kwargs):
        submitted.update(deepcopy(incoming["publish_ledger"]))
        return True

    external[0].write_state.side_effect = write
    assert posting.post_approved(draft, state) == "posted"
    merged = _merge_publish_ledger(submitted, state["publish_ledger"])
    row = merged[draft["event_id"]]
    assert row["at"] == submitted[draft["event_id"]]["at"]
    assert row["confirmed_at"] == draft["posted_at"]
    assert row["phase"] == "confirmed"
    assert not row.get("attempt_conflicts")
    assert not has_unresolved_publish(draft, {"publish_ledger": merged})


def test_manual_daily_cap_refusal_does_not_create_unknown_attempt(external, monkeypatch):
    draft = _draft()
    monkeypatch.setenv("DRAFT_ID", draft["id"])
    monkeypatch.setenv("TWEET_TEXT", draft["text"])
    monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
    external[0].check_daily_cap.return_value = False
    state = _state(draft)
    posting.run_manual_tweet(state)
    assert not draft.get("last_publish_attempt_at")
    assert not has_unresolved_publish(draft, state)
    external[1].assert_not_called()


def test_human_reviewed_revision_records_text_without_old_model_claims():
    from src.two_bot.memory import record_published_draft

    draft = _draft()
    two_bot = draft["review_context"]["two_bot"]
    two_bot["angle_chosen"] = "old model interpretation"
    two_bot["fact_check"]["extracted_claims"] = [{"kind": "peer_comparison", "text": "old comparison"}]
    record_human_review(draft)
    draft.update(status="posted", tweet_id="human_text")
    state = _state(draft)
    assert record_published_draft(state, draft)
    assert state["memory"]["shipped_tweets"][0]["tweet_text"] == draft["text"]
    assert state["memory"]["used_peer_comparisons"] == []
    assert state["memory"]["used_framings"] == []


def test_live_model_drift_overrules_saved_runtime_report_before_transport(external, monkeypatch):
    from src.editorial.policy import current_editorial_policy
    from src.two_bot import writer
    storage, send = external
    draft = _draft()
    state = _state(draft)
    state["run_history"] = [{"runtime_inventory": {"editorial_policy": current_editorial_policy()}}]
    monkeypatch.setattr(writer, "WRITER_MODEL", writer.WRITER_MODEL + "-changed")
    assert posting.post_approved(draft, state) == "failed"
    send.assert_not_called()
    storage.write_state.assert_not_called()


def test_policy_change_during_intent_write_stops_transport(external, monkeypatch):
    from src.two_bot import writer
    storage, send = external
    draft = _draft()
    state = _state(draft)
    def persisted(*args, **kwargs):
        monkeypatch.setattr(writer, "WRITER_MODEL", writer.WRITER_MODEL + "-changed")
        return True
    storage.write_state.side_effect = persisted
    assert posting.post_approved(draft, state) == "failed"
    send.assert_not_called()
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "not_sent"
    assert draft["publish_outcome"] == "not_sent"


@pytest.mark.parametrize("attachment", [None, False, {}, {"schema_version": 1}])
@pytest.mark.parametrize("mode", ["manual", "auto"])
def test_generic_attachment_cannot_be_silently_sent_as_text_only(external, attachment, mode):
    storage, send = external
    draft = _draft(mode)
    draft["media_attachment"] = attachment
    # Even a coherently rebound text decision is no joint media permission.
    draft["review_binding"].update(draft_identity(draft))
    draft["approval_binding"].update(draft_identity(draft))
    assert posting.post_approved(draft, {"drafts": [draft], "publish_ledger": {}}) == "failed"
    storage.write_state.assert_not_called()
    send.assert_not_called()


@pytest.mark.parametrize("safety_pass", [False, True])
def test_delegated_manual_review_keeps_required_final_safety_and_x_receipt(external, monkeypatch, safety_pass):
    from src.editorial.revisions import record_delegated_review
    draft = _draft()
    record_delegated_review(draft, authorization_sha256="a" * 64, review_receipt_sha256="b" * 64)
    authorize_draft(draft, "manual", "delegated-intent")
    draft["status"] = "approved"
    monkeypatch.setenv("DRAFT_ID", draft["id"])
    monkeypatch.setenv("TWEET_TEXT", draft["text"])
    monkeypatch.setenv("PUBLISH_INTENT_ID", "delegated-intent")
    posting.run_safety_pipeline.return_value = (safety_pass, None if safety_pass else "synthetic safety hold")
    state = _state(draft)
    posting.run_manual_tweet(state)
    posting.run_safety_pipeline.assert_called_once_with(draft["text"])
    assert external[1].call_count == int(safety_pass)
    posting.post_to_bluesky.assert_not_called()
    if safety_pass:
        assert draft["tweet_id"] == "tweet_current" and draft["status"] == "posted"
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    else:
        assert draft["status"] == "pending" and not draft.get("approval_binding")
        assert not state["publish_ledger"]


@pytest.mark.parametrize(("pacing", "expected"), [
    ("spacing", "spacing_deferred"), ("possible_create", "spacing_deferred"),
    ("daily_cap", "daily_cap_deferred"), ("split_cap", "daily_cap_deferred"), ("legacy_cap", "daily_cap_deferred"),
    ("legacy_cap_primary", "daily_cap_deferred"), ("legacy_cap_nested", "daily_cap_deferred"),
    ("legacy_cap_midnight_return", None),
    ("counter_hold", "daily_cap_deferred"), ("counter_send", None), ("clear", None),
])
def test_newly_retained_delivery_rechecks_pacing_before_intent(external, monkeypatch, capsys, pacing, expected):
    from freezegun import freeze_time
    from src import state as storage

    now = datetime(2026, 12, 9, 14, tzinfo=UTC)
    monkeypatch.setattr(posting, "_utc_now", lambda: now)
    monkeypatch.setattr(posting, "_utc_now_iso", lambda: now.isoformat())
    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
    monkeypatch.setattr(posting, "state", storage)
    monkeypatch.setattr(storage, "_configured_backend", lambda: "gist")
    draft = _draft("auto")
    queue = _state(draft)
    other = _draft("auto", suffix="later", temperature=41)
    queue["drafts"].append(other)
    # A previously resolved attempt is kept if eligibility changes at re-read.
    prior = {"phase": "not_sent", "intent_id": "previous-attempt", "tweet_id": None}
    queue["publish_ledger"][draft["event_id"]] = prior
    loaded = deepcopy(queue)
    count = {"daily_cap": 6, "split_cap": 5, "legacy_cap": 5, "legacy_cap_primary": 4, "legacy_cap_nested": 4,
             "legacy_cap_midnight_return": 5, "counter_hold": 0, "counter_send": 0}.get(pacing, 1)
    for index in range(1, count + 1):
        clock = now - (timedelta(minutes=1) if pacing == "spacing" else timedelta(hours=3))
        loaded["publish_ledger"][f"other-{index}"] = {
            "phase": "confirmed", "tweet_id": str(index), "confirmed_at": clock.isoformat(),
        }
    if pacing == "possible_create":
        loaded["publish_ledger"]["possible"] = {"phase": "submitted", "at": (now - timedelta(minutes=1)).isoformat()}
    if pacing == "split_cap":
        queue["publish_ledger"]["other-6"] = {
            "phase": "confirmed", "tweet_id": "6", "confirmed_at": (now - timedelta(hours=3)).isoformat(),
        }
    if pacing.startswith("legacy_cap"):
        _legacy_receipt(loaded)
        posted = loaded["drafts"][-1]
        posted["posted_at"] = "2026-12-09T01:00:00.010Z"
        posted["last_publish_attempt_at"] = "2026-12-09T01:00:00Z"
        event = posted["event_id"]
        loaded["publish_ledger"][event]["at"] = "2026-12-09T00:59:59Z"
        if pacing == "legacy_cap_midnight_return":
            loaded["publish_ledger"][event]["at"] = "2026-12-08T23:59:50Z"
            posted["last_publish_attempt_at"] = "2026-12-08T23:59:59Z"
            posted["posted_at"] = "2026-12-09T00:00:00Z"
        if pacing in ("legacy_cap_primary", "legacy_cap_nested"):
            clock = "2026-12-09T00:30:00Z" if pacing == "legacy_cap_primary" else "2026-12-09T02:30:00Z"
            queue["publish_ledger"][event] = {"phase": "confirmed", "tweet_id": "5", "intent_id": "different-intent",
                                             "at": clock, "confirmed_at": clock}
            merged = storage._merge_publish_ledger(loaded["publish_ledger"], queue["publish_ledger"])[event]
            assert "attempt_conflicts" in merged
            assert (merged["tweet_id"] == "0006") is (pacing == "legacy_cap_primary")
    day = now.date().isoformat()
    if pacing in ("counter_hold", "counter_send"):
        value = 6 if pacing == "counter_hold" else 5
        loaded["daily_tweet_count"] = {day: value}
        queue["daily_tweet_count"] = {day: value - 1}
    before = deepcopy(queue)
    read = MagicMock(return_value=loaded)
    patch = MagicMock(return_value=True)
    monkeypatch.setattr(storage, "_read_gist_state", read)
    monkeypatch.setattr(storage, "_write_gist_state", patch)
    _, transport = external

    if expected is None:
        # Keep only the original draft due for the positive case.
        other["auto_approve_at"] = (now + timedelta(hours=4)).isoformat()
        loaded["drafts"][1]["auto_approve_at"] = other["auto_approve_at"]

    with freeze_time(now):
        posting.process_due_drafts(queue)

    read.assert_called_once()
    posting.run_safety_pipeline.assert_called_once()
    if expected is None:
        patch.assert_called_once()
        assert patch.call_args.args[0]["publish_ledger"][draft["event_id"]]["phase"] == "submitted"
        transport.assert_called_once()
        assert _automatic_outcome(capsys)["confirmed_current_revision"] == "1"
    else:
        patch.assert_not_called()
        transport.assert_not_called()
        assert queue["drafts"] == before["drafts"] and queue["publish_ledger"] == before["publish_ledger"]
        assert _automatic_outcome(capsys)[expected] == "2"

    if pacing in ("counter_hold", "counter_send"):
        if pacing == "counter_send":
            intent_snapshot = patch.call_args.args[0]
            assert intent_snapshot["daily_tweet_count"] == {day: 5}
            read.return_value = intent_snapshot
        # The ordinary CLI saves the outcome using the caller's state.
        assert storage.write_state(queue)
        saved = patch.call_args.args[0]
        assert saved["daily_tweet_count"] == {day: 6}
        with freeze_time(now):
            assert posting._automatic_daily_cap_reached(saved, now)
