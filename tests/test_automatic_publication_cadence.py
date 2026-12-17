"""Offline pacing guards through the existing automatic posting entry points."""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

from freezegun import freeze_time
import pytest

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
