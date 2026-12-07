"""O1: a failed or untrustworthy triage selection holds with zero writer calls.

Real drain, real source boundary, real pipeline; only model stages are explicit
offline stubs behind the real provider boundary (tests/operation_budget_helpers).
"""
from __future__ import annotations

import pytest

from src.orchestrator import triage_queue
from tests.operation_budget_helpers import Spies, enqueue_fires, fresh_state


@pytest.fixture
def triage(monkeypatch):
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    for name in ("THEHEAT_MAX_DRAFTS_PER_CYCLE", "THEHEAT_REFILL_ENABLED", "THEHEAT_FUNNEL_TELEMETRY"):
        monkeypatch.delenv(name, raising=False)
    return Spies().install(monkeypatch)


def _run(state, current_run=None):
    current_run = {"id": "run-o1", "sources": []} if current_run is None else current_run
    return triage_queue._drain_and_write_triage_queue(state, current_run), current_run


def _held(state, current_run, note):
    row = next(row for row in current_run["sources"] if row["source"] == "triage")
    assert row["status"] == "partial_failure" and row["note"].startswith(note), row
    assert row["writer_attempted"] == 0 and row["drafted"] == 0
    assert row["details"]["writer_attempts"] == 0 and row["details"]["held"] >= 1
    errors = [s for s in state["suppressions"] if s.get("stage") == "triage_error"]
    assert len(errors) == 1 and errors[0]["source"] == "triage"
    health = state["source_health"]["triage"]
    assert health.get("degraded", 0) + health.get("failed", 0) >= 1
    return row


def test_successful_ranked_selection_writes_one_candidate_through_every_check(triage, monkeypatch):
    monkeypatch.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1")
    state = fresh_state()
    ids = enqueue_fires(state, 3)
    drafted, run = _run(state)
    (chosen,) = triage.writer_events()  # One distinct candidate: the highest-ranked survivor.
    assert drafted == 1 and chosen in ids
    assert [stage for stage, _ in triage.calls] == ["writer", "safety", "fact_check", "critic"]
    (draft,) = state["drafts"]
    assert draft["event_id"] == chosen and draft["status"] == "pending"
    assert "approval_binding" not in draft  # Pending review; nothing is approved.
    assert not [row for row in run["sources"] if row["source"] == "triage"]  # Success needs no hold row.


def test_selector_exception_holds_with_zero_writer_calls(triage, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("invented selector outage")
    monkeypatch.setattr("src.orchestrator.triage.select_survivors", boom)
    state = fresh_state()
    enqueue_fires(state, 3)
    drafted, run = _run(state)
    assert drafted == 0 and triage.calls == [] and state["drafts"] == []
    row = _held(state, run, "selector_unavailable")
    assert "invented selector outage" in row["error"] and row["details"]["held"] == 3
    assert "invented selector outage" in state["source_health"]["triage"]["last_error"]
    assert "_triage_queue" not in state


def _not_from_slate(state, queue, **kwargs):
    from copy import copy
    return [copy(queue[0])]  # An equal-looking object the drain never queued.


@pytest.mark.parametrize("selector,code", [
    (lambda state, queue, **kwargs: None, "selector_result_not_list"),
    (lambda state, queue, **kwargs: {"survivors": queue[:1]}, "selector_result_not_list"),
    (lambda state, queue, **kwargs: ["invented"], "selector_out_of_slate"),
    (_not_from_slate, "selector_out_of_slate"),
    (lambda state, queue, **kwargs: [queue[0], queue[0]], "selector_duplicate_candidate"),
    (lambda state, queue, **kwargs: list(queue), "selector_over_cap"),
], ids=["none", "mapping", "foreign", "copy", "duplicate", "over-cap"])
def test_untrustworthy_selection_holds_with_zero_writer_calls(triage, monkeypatch, selector, code):
    monkeypatch.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "2")
    monkeypatch.setattr("src.orchestrator.triage.select_survivors", selector)
    state = fresh_state()
    enqueue_fires(state, 3)
    drafted, run = _run(state)
    assert drafted == 0 and triage.calls == [] and state["drafts"] == []
    assert _held(state, run, "selector_invalid")["error"] == code


def test_refill_ranking_failure_also_holds(triage, monkeypatch):
    monkeypatch.setenv("THEHEAT_REFILL_ENABLED", "1")
    monkeypatch.setattr("src.orchestrator.triage.select_survivors",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("invented refill ranking outage")))
    state = fresh_state()
    enqueue_fires(state, 3)
    drafted, run = _run(state)
    assert drafted == 0 and triage.calls == []
    _held(state, run, "selector_unavailable")


def test_explicit_legacy_mode_still_writes_every_candidate(triage, monkeypatch):
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "0")
    state = fresh_state()
    ids = enqueue_fires(state, 3)
    drafted, run = _run(state)
    assert drafted == 3 and triage.writer_events() == ids  # Queue order, no selector.
    assert [d["status"] for d in state["drafts"]] == ["pending"] * 3


def test_existing_draft_does_not_take_only_ranked_slot(triage, monkeypatch):
    from freezegun import freeze_time

    monkeypatch.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1")
    state = fresh_state()
    with freeze_time("2026-11-03T21:00:00Z"):
        already_drafted, eligible = enqueue_fires(state, 2)
        state["drafts"].append({"event_id": already_drafted, "type": "fire", "status": "pending"})
        drafted, _run_row = _run(state)
    assert drafted == 1
    assert triage.writer_events() == [eligible]
    assert any(row["event_id"] == already_drafted and row["stage"] == "duplicate_draft"
               for row in state["suppressions"])


def test_refunded_repeat_does_not_take_only_ranked_slot(triage, monkeypatch):
    from freezegun import freeze_time

    from src.orchestrator.candidate_budget import CandidateBudget

    monkeypatch.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1")
    state = fresh_state()
    with freeze_time("2026-11-03T21:00:00Z"):
        repeat, eligible = enqueue_fires(state, 2)
        budget = CandidateBudget.for_operation("alerts")
        key = budget.key_for(state["_triage_queue"][0])
        assert budget.reserve(key)
        budget.settle(key, writer_started=False)
        assert budget.remaining == 1
        run = {"id": "run-o1-repeat", "sources": []}
        drafted = triage_queue._drain_and_write_triage_queue(state, run, candidate_budget=budget)
    assert drafted == 1
    assert triage.writer_events() == [eligible]
    assert (budget.attempts, budget.refused_before_writer) == (1, 1)
    assert any(row["event_id"] == repeat and row["stage"] == "duplicate_draft"
               for row in state["suppressions"])


@pytest.mark.parametrize("refill", [False, True])
@pytest.mark.parametrize("stage", [None, "writer", "safety"])
def test_source_counter_recovers_only_a_joined_writer_attempt(triage, monkeypatch, refill, stage):
    from freezegun import freeze_time

    from src.orchestrator import common
    from src.orchestrator.candidate_budget import CandidateBudget
    from src.two_bot.call_inventory import operation_scope
    from src.two_bot.trial_budget import provider_call

    monkeypatch.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1")
    monkeypatch.setenv("THEHEAT_REFILL_ENABLED", "1" if refill else "0")
    state = fresh_state()
    sends = []

    def lost_reply(**_kwargs):
        sends.append(stage)
        raise TimeoutError("invented provider outcome unknown")

    def try_draft(bundle, state, score, *, result_out, **_kwargs):
        if stage is not None:
            with pytest.raises(TimeoutError):
                provider_call(stage, "anthropic" if stage == "writer" else "google",
                              {"model": "invented"}, lost_reply)
        # Exercise a pipeline report that misses a real dispatch. This is
        # deliberately inconsistent when the call inventory has a ticket.
        result_out.update(writer_started=False, kill_stage="writer", kill_reason="invented stop")
        return False

    monkeypatch.setattr(common, "_try_two_bot_draft", try_draft)
    with freeze_time("2026-11-03T21:00:00Z"), operation_scope("alerts"):
        enqueue_fires(state, 1)
        source = state["_triage_queue"][0].source
        rows = [{"source": source, "writer_attempted": 0, "drafted": 0}]
        run = {"id": "run-attempt-source", "sources": rows}
        budget = CandidateBudget.for_operation("alerts")
        assert triage_queue._drain_and_write_triage_queue(state, run, candidate_budget=budget) == 0
    used = int(stage is not None)
    assert sends == ([] if stage is None else [stage]) and triage.calls == []
    assert (budget.attempts, budget.refused_before_writer, budget.joined_requests) == (used, 1 - used, used)
    assert rows[0]["writer_attempted"] == int(stage == "writer")
    assert not state["drafts"] and rows[0]["drafted"] == 0
