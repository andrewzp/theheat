"""Offline pacing guards through the existing automatic posting entry points."""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

from freezegun import freeze_time
import pytest

from src import state as persisted_state
from src.orchestrator import posting
from tests.revision_helpers import bind_reviewed_draft

NOW = datetime(2026, 11, 17, 4, tzinfo=UTC)  # 23:00 Eastern on November 16.


def queued():
    return bind_reviewed_draft({
        "id": "invented-due",
        "text": "Invented due draft",
        "status": "pending",
        "auto_approve_at": (NOW - timedelta(minutes=1)).isoformat(),
        "approval_policy": {"mode": "armed_auto", "can_auto_approve": True},
    })


def receipt(index, *, at):
    return {"phase": "confirmed", "tweet_id": str(1010 + index), "confirmed_at": at.isoformat()}


@pytest.fixture
def stopped_network(monkeypatch):
    monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_EPOCH", "offline-cadence-check")
    monkeypatch.delenv("THEHEAT_MIN_TWEET_SPACING_MIN", raising=False)
    safety = Mock(return_value=(True, None))
    send = Mock(return_value="posted")
    monkeypatch.setattr(posting, "run_safety_pipeline", safety)
    monkeypatch.setattr(posting, "post_approved", send)
    return safety, send


@pytest.mark.parametrize("source", ["draft", "ledger"])
@pytest.mark.parametrize("recent", [timedelta(minutes=30), timedelta(minutes=59, seconds=59),
                                     timedelta(minutes=60)])
def test_due_sender_requires_at_least_one_hour_since_any_confirmed_receipt(
    monkeypatch, stopped_network, source, recent, capsys,
):
    safety, send = stopped_network
    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "15")
    at = NOW - recent
    with freeze_time(NOW):
        due = queued()
        state = {"drafts": [due], "publish_ledger": {}}
        if source == "draft":
            state["drafts"].insert(0, {"id": "old", "status": "posted", "tweet_id": "171",
                                        "posted_at": at.isoformat()})
        else:
            state["publish_ledger"]["earlier"] = receipt(1, at=at)
        approval = due["approval_binding"].copy()
        schedule = due["auto_approve_at"]
        posting.process_due_drafts(state)
    if recent < timedelta(hours=1):
        assert "spacing_deferred=1" in capsys.readouterr().out
        safety.assert_not_called()
        send.assert_not_called()
        assert due["status"] == "pending" and due["approval_binding"] == approval
        assert due["auto_approve_at"] == schedule
    else:
        safety.assert_called_once()
        send.assert_called_once()


def test_six_unique_receipts_defer_until_the_next_eastern_day(stopped_network, capsys):
    safety, send = stopped_network
    with freeze_time(NOW):
        due = queued()
        ledger = {str(i): receipt(i, at=NOW - timedelta(hours=i)) for i in range(1, 7)}
        # A legacy draft can be another retained view of the same X receipt.
        old = {"id": "old", "status": "posted", "tweet_id": ledger["1"]["tweet_id"],
               "posted_at": ledger["1"]["confirmed_at"]}
        state = {"drafts": [old, due], "publish_ledger": ledger}
        approval = due["approval_binding"].copy()
        posting.process_due_drafts(state)
        assert "daily_cadence_deferred=1" in capsys.readouterr().out
        assert due["status"] == "pending" and due["approval_binding"] == approval
        safety.assert_not_called()
        send.assert_not_called()
    with freeze_time(NOW + timedelta(hours=1)):
        # Midnight Eastern opens the next day without moving the queued draft.
        posting.process_due_drafts(state)
    safety.assert_called_once()
    send.assert_called_once()
    assert due["status"] == "posted"


def test_same_receipt_counted_once_across_store_views(stopped_network):
    _, send = stopped_network
    with freeze_time(NOW):
        due = queued()
        ledger = {str(i): receipt(i, at=NOW - timedelta(hours=i)) for i in range(1, 6)}
        posted = [{"id": f"old-{key}", "status": "posted", "tweet_id": row["tweet_id"],
                   "posted_at": row["confirmed_at"]} for key, row in ledger.items()]
        state = {"drafts": [*posted, due], "publish_ledger": ledger}
        posting.process_due_drafts(state)
    send.assert_called_once()


def test_direct_automatic_sender_defers_before_durable_intent(monkeypatch):
    monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_EPOCH", "offline-cadence-check")
    transport, write = Mock(), Mock()
    monkeypatch.setattr(posting, "post_tweet", transport)
    monkeypatch.setattr(posting.state, "write_state", write)
    with freeze_time(NOW):
        due = queued()
        state = {"drafts": [due], "publish_ledger": {"older": receipt(1, at=NOW - timedelta(minutes=30))}}
        assert posting.post_approved(due, state) == "spacing_deferred"
    assert due["status"] == "pending" and set(state["publish_ledger"]) == {"older"}
    write.assert_not_called()
    transport.assert_not_called()



def test_merge_retains_conflicting_receipts_for_the_eastern_cap(stopped_network):
    safety, send = stopped_network
    with freeze_time(NOW):
        due = queued()
        ledger = {str(i): receipt(i, at=NOW - timedelta(hours=i)) for i in range(1, 6)}
        merged = persisted_state._merge_publish_ledger(ledger, {"1": receipt(6, at=NOW - timedelta(hours=6))})
        # The unmodified Gist merge keeps one primary per event. Prove both
        # event-1 receipts and all six distinct account receipts remain.
        assert set(merged) == {"1", "2", "3", "4", "5"}
        event_one = [merged["1"], *merged["1"]["attempt_conflicts"]]
        assert {row["tweet_id"] for row in event_one} == {"1011", "1016"}
        receipt_ids = {attempt["tweet_id"] for row in merged.values()
                       for attempt in (row, *row.get("attempt_conflicts", []))}
        assert receipt_ids == {"1011", "1012", "1013", "1014", "1015", "1016"}
        state = {"drafts": [due], "publish_ledger": merged}
        posting.process_due_drafts(state)
    assert due["status"] == "pending"
    safety.assert_not_called()
    send.assert_not_called()


def test_recent_attempt_wins_over_earlier_confirmation_for_spacing(stopped_network):
    _, send = stopped_network
    with freeze_time(NOW):
        due = queued()
        earlier = receipt(1, at=NOW - timedelta(hours=2))
        earlier["at"] = (NOW - timedelta(minutes=10)).isoformat()
        posting.process_due_drafts({"drafts": [due], "publish_ledger": {"prior": earlier}})
    send.assert_not_called()


def test_unconfirmed_create_defers_next_draft_without_rearming_the_first(monkeypatch, capsys):
    monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_EPOCH", "offline-cadence-check")
    safety = Mock(return_value=(True, None))
    transport = Mock(side_effect=[None, {"id": "would-have-created"}])
    monkeypatch.setattr(posting, "run_safety_pipeline", safety)
    monkeypatch.setattr(posting, "post_tweet", transport)
    monkeypatch.setattr(posting.state, "write_state", Mock(return_value=True))
    with freeze_time(NOW):
        first, second = queued(), queued()
        first.update(id="invented-first", event_id="invented-event-first")
        second.update(id="invented-second", event_id="invented-event-second")
        bind_reviewed_draft(first)
        bind_reviewed_draft(second)
        current_approval = second["approval_binding"].copy()
        state = {"drafts": [first, second], "publish_ledger": {}}
        posting.process_due_drafts(state)
    assert "uncertain_delivery_deferred=1" in capsys.readouterr().out
    transport.assert_called_once()
    safety.assert_called_once()
    assert state["publish_ledger"]["invented-event-first"]["phase"] == "unknown"
    assert "delivery_observed_at" in state["publish_ledger"]["invented-event-first"]
    assert second["status"] == "pending" and second["approval_binding"] == current_approval


@pytest.mark.parametrize("phase,reason,expected", [
    ("unknown", "alt_response_missing", None),
    ("unknown", "create_response_missing", "uncertain_delivery_deferred"),
    ("submitted", None, "uncertain_delivery_deferred"),
    ("not_sent", "create_rate_limit_response", None),
])
def test_possible_create_guard_checks_transport_evidence(phase, reason, expected):
    with freeze_time(NOW):
        row = {"phase": phase, "at": (NOW - timedelta(minutes=30)).isoformat()}
        if reason:
            proof = "complete_create_rate_limit_response" if phase == "not_sent" else None
            row["delivery_outcome"] = {"status": phase, "stage": reason.split("_")[0],
                                       "reason": reason, "proof": proof, "media_state": None}
        state = {"drafts": [], "publish_ledger": {"previous": row}}
        assert posting._automatic_cadence_deferral(state, NOW) == expected



def test_malformed_no_send_claim_cannot_override_recent_attempt_evidence():
    with freeze_time(NOW):
        malformed = {"phase": "not_sent", "at": (NOW - timedelta(minutes=10)).isoformat(),
                     "delivery_outcome": {"stage": "create", "proof": "unverified"}}
        state = {"drafts": [], "publish_ledger": {"previous": malformed}}
        assert posting._automatic_cadence_deferral(state, NOW) == "uncertain_delivery_deferred"



@pytest.mark.parametrize("legacy_id,should_defer", [(1016, True), ("0001012", False)])
def test_eastern_cap_canonicalizes_legacy_numeric_receipt_ids(stopped_network, legacy_id, should_defer):
    _, send = stopped_network
    with freeze_time(NOW):
        due = queued()
        ledger = {str(i): receipt(i, at=NOW - timedelta(hours=i)) for i in range(1, 6)}
        legacy = receipt(6, at=NOW - timedelta(hours=6))
        legacy["tweet_id"] = legacy_id
        ledger["legacy"] = legacy
        posting.process_due_drafts({"drafts": [due], "publish_ledger": ledger})
    if should_defer:
        send.assert_not_called()
    else:
        send.assert_called_once()



@pytest.mark.parametrize("case", ["inverted_across_midnight", "possible_create", "already_reconciled"])
def test_daily_room_accounts_for_possible_creates_without_double_counting(case):
    with freeze_time(NOW):
        ledger = {str(i): receipt(i, at=NOW - timedelta(hours=i)) for i in range(1, 6)}
        earlier = {"phase": "unknown", "intent_id": "invented-possible-call",
                   "at": (NOW - timedelta(hours=2)).isoformat()}
        if case == "inverted_across_midnight":
            earlier.update(receipt(6, at=NOW - timedelta(days=1)))
        elif case == "already_reconciled":
            ledger["2"].update(intent_id=earlier["intent_id"], at=earlier["at"])
        ledger["earlier"] = earlier
        state = {"drafts": [], "publish_ledger": ledger}
        expected = None if case == "already_reconciled" else "daily_cadence_deferred"
        assert posting._automatic_cadence_deferral(state, NOW) == expected
        # Neither an old receipt nor a previous day's possible create
        # consumes a slot after midnight in the publishing timezone.
        assert posting._automatic_cadence_deferral(state, NOW + timedelta(hours=1)) is None
