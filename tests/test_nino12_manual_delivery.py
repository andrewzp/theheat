from copy import deepcopy
from datetime import UTC, date, datetime
from unittest.mock import Mock

import pytest

from src.commands.schema import utc_text
from src.data import nino12_monthly_capture
from src.editorial.approval import AUTOSHIP_ALLOWLIST, recommend_approval_policy
from src.editorial import nino12_monthly_story as story
from src.editorial.revisions import approval_is_current
from src.orchestrator import posting
from src.state import DEFAULT_STATE
from src.two_bot.bundle_capture import capture_bundle
from tests.revision_helpers import bind_reviewed_draft
from tests.nino12_fixtures import archive
from tests.test_revision_posting import external  # noqa: F401

NOW = datetime(2026, 12, 3, 12, tzinfo=UTC)
CAPTURED = "2026-12-03T11:00:00Z"
LINEAGE = "noaa-cpc-nino12-monthly-oisst:2026-11"
INTENT = "invented-noaa-intent"


def source_draft(raw, **draft_fields):
    bundle = story._bundle_from_table(raw, LINEAGE, captured_at=CAPTURED, month=date(2026, 11, 1))
    assert bundle is not None
    draft = {"id": "invented-noaa", "event_id": LINEAGE, "type": story.KIND, "text": story.expected_copy(bundle),
             "created_at": utc_text(NOW), "updated_at": utc_text(NOW), "review_context": {
                 "two_bot": {"bundle": capture_bundle(bundle).payload()}}, **draft_fields}
    return bind_reviewed_draft(draft, "manual", INTENT)


def run_sender(monkeypatch, draft, *, clock=lambda: NOW):
    monkeypatch.setenv("THEHEAT_SENDER_TEXT_SOURCE", "state")
    monkeypatch.setenv("DRAFT_ID", draft["id"])
    monkeypatch.setenv("PUBLISH_INTENT_ID", INTENT)
    monkeypatch.delenv("TWEET_TEXT", raising=False)
    monkeypatch.setattr(posting, "_utc_now", clock)
    state = deepcopy(DEFAULT_STATE)
    state["drafts"] = [draft]
    return posting.run_manual_tweet(state, {"id": "invented-manual-run", "sources": []})


@pytest.mark.parametrize("changed_at", [None, "before_safety", "before_send"])
def test_approved_noaa_copy_uses_exact_source_before_safety_and_send(external, monkeypatch, capsys, changed_at):  # noqa: F811
    _, transport = external
    raw = archive(date(2026, 11, 1))
    changed = raw.replace(b" 2.30 ", b" 1.10 ")
    responses = [changed] if changed_at == "before_safety" else [raw, changed if changed_at else raw]
    fetch = Mock(side_effect=[nino12_monthly_capture.Capture(data, utc_text(NOW)) for data in responses])
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", fetch)
    draft = source_draft(raw)
    state = run_sender(monkeypatch, draft)
    assert draft["text"] not in capsys.readouterr().out
    assert fetch.call_count == len(responses)
    if changed_at == "before_safety":
        assert LINEAGE not in state["publish_ledger"]
        posting.run_safety_pipeline.assert_not_called()
        transport.assert_not_called()
    else:
        posting.run_safety_pipeline.assert_called_once_with(draft["text"])
        if changed_at:
            transport.assert_not_called()
            assert state["publish_ledger"][LINEAGE]["phase"] == "not_sent"
        else:
            transport.assert_called_once_with(draft["text"], media_png=None, alt_text=None)
            assert state["publish_ledger"][LINEAGE]["phase"] == "confirmed"
            assert draft["tweet_id"] == "tweet_current"
    if changed_at:
        assert draft["status"] == "pending"
        assert "nino12_current_source_changed" in draft["post_error"]
        assert not approval_is_current(draft, "manual")


@pytest.mark.parametrize("boundary", ["before_safety", "before_transport"])
def test_noaa_month_rollover_during_final_policy_check_stops_the_next_call(external, monkeypatch, boundary):  # noqa: F811
    _, transport = external
    raw = archive(date(2026, 11, 1))
    draft = source_draft(raw)
    clock = datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC)
    capture = nino12_monthly_capture.Capture(raw, utc_text(clock))
    fetch = Mock(return_value=capture)
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", fetch)
    expected_reads = 1 if boundary == "before_safety" else 2

    def check_policy(candidate, mode):
        nonlocal clock
        authorized = approval_is_current(candidate, mode)
        if fetch.call_count == expected_reads:
            clock = datetime(2027, 1, 1, tzinfo=UTC)
        return authorized

    monkeypatch.setattr(posting, "approval_is_current", check_policy)
    state = run_sender(monkeypatch, draft, clock=lambda: clock)
    assert fetch.call_count == expected_reads
    transport.assert_not_called()
    if boundary == "before_safety":
        posting.run_safety_pipeline.assert_not_called()
        assert LINEAGE not in state["publish_ledger"]
    else:
        posting.run_safety_pipeline.assert_called_once_with(draft["text"])
        assert state["publish_ledger"][LINEAGE]["phase"] == "not_sent"
    assert draft["status"] == "pending"
    assert "nino12_report_not_current" in draft["post_error"]
    assert not approval_is_current(draft, "manual")


def test_manual_policy_and_static_source_binding_require_exact_report(monkeypatch):
    raw = archive(date(2026, 11, 1))
    draft = source_draft(raw)
    policy = recommend_approval_policy(story.KIND, signal_total=100, candidate_score={"total": 100})
    assert policy.mode == "manual_only" and not policy.can_auto_approve and story.KIND not in AUTOSHIP_ALLOWLIST
    assert story.current_draft_hold(draft, live=False, clock=lambda: NOW) is None
    unavailable = Mock(side_effect=nino12_monthly_capture.SourceCaptureError("private detail"))
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", unavailable)
    assert story.current_draft_hold(draft, live=True, clock=lambda: NOW) == "nino12_current_source_unavailable"
    unavailable.assert_called_once()
    unavailable.reset_mock()
    for key, value, reason in (
        ("type", "other", "nino12_reviewed_claim_changed"),
        ("text", "An edited report.", "nino12_reviewed_claim_changed"),
        ("media_attachment", {}, "nino12_manual_text_review_required"),
        ("hot10_rows", [{"rank": 1}], "nino12_manual_text_review_required"),
        ("approval_binding", {"mode": "auto"}, "nino12_manual_text_review_required"),
        ("review_context", {}, "nino12_reviewed_claim_changed"),
    ):
        assert story.current_draft_hold({**draft, key: value}, live=True, clock=lambda: NOW) == reason
    assert story.current_draft_hold(draft, live=True, clock=lambda: datetime(2027, 1, 1, tzinfo=UTC)) == "nino12_report_not_current"
    unavailable.assert_not_called()


def test_approved_noaa_draft_with_legacy_card_stops_before_safety(external, monkeypatch):  # noqa: F811
    _, transport = external
    fetch = Mock()
    legacy_renderer = Mock()
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", fetch)
    monkeypatch.setattr(posting, "_hot10_media_for_draft", legacy_renderer)
    monkeypatch.setenv("THEHEAT_HOT10_CARD_ENABLED", "1")
    draft = source_draft(archive(date(2026, 11, 1)), hot10_rows=[{"rank": 1}])
    result = run_sender(monkeypatch, draft)
    assert "nino12_manual_text_review_required" in draft["post_error"]
    assert LINEAGE not in result["publish_ledger"]
    fetch.assert_not_called()
    legacy_renderer.assert_not_called()
    posting.run_safety_pipeline.assert_not_called()
    transport.assert_not_called()


def test_a_changed_historical_row_or_false_value_cannot_keep_approval(monkeypatch):
    raw = archive(date(2026, 11, 1))
    draft = source_draft(raw)
    historical_revision = raw.replace(b"1982 1 24.90 1.20", b"1982 1 24.90 0.20")
    assert historical_revision != raw
    captures = Mock(side_effect=[nino12_monthly_capture.Capture(data, utc_text(NOW)) for data in (historical_revision, raw)])
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", captures)
    assert story.current_draft_hold(draft, live=True, clock=lambda: NOW) == "nino12_current_source_changed"
    forged = deepcopy(draft)
    forged["review_context"]["two_bot"]["bundle"]["historical_context"]["previous_departure_c"] = 1.1
    assert story.current_draft_hold(forged, live=True, clock=lambda: NOW) == "nino12_current_source_changed"


def test_month_rollover_during_source_read_holds_exact_previous_table(monkeypatch):
    raw = archive(date(2026, 11, 1))
    draft = source_draft(raw)
    before = datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC)
    after = datetime(2027, 1, 1, tzinfo=UTC)
    capture = nino12_monthly_capture.Capture(raw, utc_text(before))
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", lambda: capture)
    ticks = iter((before, after))
    assert story.current_draft_hold(draft, live=True, clock=lambda: next(ticks)) == "nino12_report_not_current"
