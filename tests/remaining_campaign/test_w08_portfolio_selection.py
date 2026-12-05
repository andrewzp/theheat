"""W08.3/08.4: the importance vector and portfolio planner on the ordinary triage drain.

Invented slates only; the writer dispatch is a recording fake (no model, no network).
``THEHEAT_PORTFOLIO_SELECTION`` is default off: off, the drain's selection is exactly
the legacy ``triage.select_survivors`` result. On, the same cap and the existing caps
apply; missing dimensions stay absent; a ranking failure buys no writer.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
from typing import cast

import pytest

from src.editorial import report_supply
from src.editorial.scoring._shared import EditorialScore
from src.orchestrator import common, funnel, portfolio_selection, triage
from src.state import DEFAULT_STATE
from src.state_schema import BotState
from src.two_bot.types import StoryBundle, TriageCandidateBundle
from tests.live_content_harness import trap_network

IMPACT = {"claim": "Invented: 40 homes evacuated in Ficta.", "value": 40, "source_name": "Invented Civil Agency",
          "url": "https://invented.example/notice", "as_of": "2026-10-29"}


def candidate(event_id, *, total=80, kind="flood", country="FX", complete=True, created="2026-10-29T06:00:00Z",
              places=2, rp=30.0, days=4.0, legacy_type="global_disaster"):
    raw = {"evidence_type": "official_event_report", "source_name": "Invented portfolio report"}
    if complete:
        raw.update(return_period_years=rp, duration_days=days)
    # This is a portfolio unit fixture, not a FIRMS thermal-source receipt. Its
    # synthetic signal kinds keep distinct category buckets; physical hazards
    # below still drive the real portfolio planner.
    bundle = StoryBundle(signal_kind=f"portfolio_fixture_{kind}", where=f"Ficta {event_id}", when="2026-10-29", event_id=event_id,
                         headline_metric={"label": "area", "value": 10},
                         current_facts=[{"label": "source_name", "value": "Invented portfolio report"}],
                         human_impact=[dict(IMPACT)] if complete else [], raw_signal_dump=raw, country=country)
    review = {"physical_episode": {"episode_id": f"ep1:{kind}:gdacs:{event_id}", "source_revision": "a" * 64,
                                   "hazard": kind, "evidence_type": "official_event_report",
                                   "material": {"places": [f"P{i}" for i in range(places)]},
                                   "eligibility": ["new_episode"]}}
    score = EditorialScore(category=kind, severity=80, novelty=80, timeliness=80, confidence=80, shareability=80,
                           sensitivity=0, total=total, threshold=60, reasons=[])
    return TriageCandidateBundle(bundle=bundle, score=score, event_id=event_id, source="gdacs", review_context=review,
                                 city="", tweet_date="2026-10-29", cooldown_exempt=False, legacy_type=legacy_type,
                                 created_at=created)


def slate():
    return [candidate("loud-incomplete", total=99, complete=False), candidate("rare-flood", total=70, rp=200.0),
            candidate("long-fire", total=75, kind="fire", days=9.0, country="EX"),
            candidate("small-flood", total=72, rp=6.0, days=2.0, places=1), candidate("quake", total=90, kind="earthquake")]


@pytest.fixture
def drain(monkeypatch):
    trap_network(monkeypatch.setattr)
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_REFILL_ENABLED", "0")
    monkeypatch.delenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", raising=False)
    monkeypatch.delenv(portfolio_selection.FLAG, raising=False)

    def run(queue, *, drafts=(), funnel_sink=None, dispatched_bundles=None):
        state: dict = deepcopy(dict(DEFAULT_STATE))
        state["_triage_queue"] = queue
        state["drafts"] = [dict(draft) for draft in drafts]
        written: list[str] = []

        def fake_try(bundle, bot_state, score, **kwargs):
            written.append(bundle.event_id)
            if dispatched_bundles is not None:
                dispatched_bundles.append(bundle)
            return True

        monkeypatch.setattr(common, "_try_two_bot_draft", fake_try)
        current_run = {"id": "invented-run-w08", "sources": []}
        common._drain_and_write_triage_queue(cast(BotState, state), current_run, funnel_sink=funnel_sink)
        return written, state, current_run
    run.patch = monkeypatch  # type: ignore[attr-defined]
    return run


def _legacy(queue):
    state = deepcopy(DEFAULT_STATE)
    return [c.event_id for c in triage.select_survivors(state, queue, global_cap=triage.MAX_DRAFTS_PER_CYCLE)]


def test_flag_off_selection_is_exactly_the_legacy_selector(drain):
    drain.patch.setattr(portfolio_selection, "select", lambda *a, **k: pytest.fail("portfolio must not run when off"))
    written, state, _ = drain(slate())
    assert written == _legacy(slate()) == ["loud-incomplete", "quake", "long-fire"]
    assert not any(s["stage"] == "portfolio_not_selected" for s in state["suppressions"])


def test_flag_on_ranks_complete_vectors_within_the_same_cap(drain):
    drain.patch.setenv(portfolio_selection.FLAG, "1")
    written, state, _ = drain(slate())
    assert len(written) <= triage.MAX_DRAFTS_PER_CYCLE  # the existing cap and budget are unchanged
    assert "loud-incomplete" not in written and written[0] == "rare-flood"
    misses = {s["event_id"]: s["reasons"][0] for s in state["suppressions"] if s["stage"] == "portfolio_not_selected"}
    # The loudest legacy score has no rarity/impact/persistence evidence: absent, not a low score.
    assert misses["loud-incomplete"].startswith("assessment_incomplete; absent dimensions: impact, rarity")
    assert set(misses) | set(written) == {c.event_id for c in slate()}


@pytest.mark.parametrize("refill", [False, True])
@pytest.mark.parametrize("same_episode", [False, True])
def test_pending_type_capacity_cannot_consume_the_only_portfolio_choice(drain, refill, same_episode):
    drain.patch.setenv(portfolio_selection.FLAG, "1")
    drain.patch.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1")
    drain.patch.setenv("THEHEAT_PENDING_TYPE_CAP", "1")
    drain.patch.setenv("THEHEAT_REFILL_ENABLED", str(int(refill)))
    capped = candidate("strong-but-capped", rp=200.0, days=10.0, places=12)
    eligible = candidate("qualified-and-open", rp=10.0, days=2.0, legacy_type="observed_flood_fixture")
    if same_episode:
        eligible.review_context["physical_episode"]["episode_id"] = capped.review_context["physical_episode"]["episode_id"]
    plan = portfolio_selection.plan([eligible, capped], allowance=1)
    assert [plan["candidates"][key].event_id for key in plan["selected"]] == [capped.event_id]
    pending = {"id": "already-pending", "status": "pending", "type": capped.legacy_type}

    report_sink = funnel.new_funnel()
    written, state, _ = drain([eligible, capped], drafts=[pending], funnel_sink=report_sink)

    assert written == [eligible.event_id]
    assert state["drafts"] == [pending]
    held = [row for row in state["suppressions"] if row["event_id"] == capped.event_id]
    assert len(held) == 1
    assert held[0]["stage"] == "triage_cap" and held[0]["reasons"] == ["pending_type_cap=1"]
    assert report_sink["_slate_terminal"] == {capped.event_id: "triage_cap", eligible.event_id: "drafted"}
    assert not any(row["event_id"] == eligible.event_id for row in state["suppressions"])


def test_pending_holds_do_not_relax_the_existing_input_pool_bound(drain):
    drain.patch.setenv(portfolio_selection.FLAG, "1")
    drain.patch.setenv("THEHEAT_PENDING_TYPE_CAP", "1")
    capped = [candidate(f"c{i:03d}") for i in range(129)]
    pending = {"id": "already-pending", "status": "pending", "type": capped[0].legacy_type}
    written, state, current_run = drain(capped, drafts=[pending])
    assert written == [] and state["drafts"] == [pending]
    assert any(row.get("error") == "portfolio_ranking_failed:portfolio_candidates_invalid"
               for row in current_run["sources"])


def test_every_pending_type_full_reports_the_cap_without_dispatching(drain):
    drain.patch.setenv(portfolio_selection.FLAG, "1")
    drain.patch.setenv("THEHEAT_PENDING_TYPE_CAP", "1")
    capped = candidate("capped")
    pending = {"id": "already-pending", "status": "pending", "type": capped.legacy_type}
    written, state, _ = drain([capped], drafts=[pending])
    assert written == [] and state["drafts"] == [pending]
    assert [(row["event_id"], row["reasons"]) for row in state["suppressions"]] == [
        (capped.event_id, ["pending_type_cap=1"]),
    ]


def test_missing_dimensions_stay_absent_and_there_is_no_regional_quota(drain):
    vector = report_supply.importance_vector(portfolio_selection.evidence_for(candidate("x", complete=False)))
    assert vector["impact"] is None and vector["rarity"] is None and vector["persistence"] is None
    assert all(v is None or v["score"] > 0 for v in vector.values())  # nothing became a zero
    drain.patch.setenv(portfolio_selection.FLAG, "1")
    same_place = [candidate(f"fx-{kind}", kind=kind, country="FX") for kind in ("flood", "fire", "earthquake")]
    written, _, _ = drain(same_place)
    assert sorted(written) == ["fx-earthquake", "fx-fire", "fx-flood"]  # one country fills the allowance: no quota
    # The existing per-category cap still binds the plan's choice (two floods of three are kept).
    floods = [candidate(f"fl-{i}", rp=30.0 + i) for i in range(3)]
    assert len(drain(floods)[0]) == triage._per_category_cap()


def test_ranking_failure_holds_the_slate_with_a_visible_reason(drain):
    drain.patch.setenv(portfolio_selection.FLAG, "1")
    oversized = [candidate(f"c{i:03d}") for i in range(129)]  # above the planner's bounded slate
    written, state, current_run = drain(oversized)
    assert written == []
    row = next(r for r in current_run["sources"] if r["source"] == "triage")
    assert row["status"] == "partial_failure" and "portfolio_ranking_failed" in row["note"]
    assert row["error"] == "portfolio_ranking_failed:portfolio_candidates_invalid"
    assert any(s["stage"] == "triage_error" for s in state["suppressions"])


def test_refill_drain_uses_the_portfolio_order_and_holds_on_failure(drain):
    drain.patch.setenv("THEHEAT_REFILL_ENABLED", "1")
    drain.patch.setenv(portfolio_selection.FLAG, "1")
    written, _, _ = drain(slate())
    assert written and written[0] == "rare-flood" and "loud-incomplete" not in written
    written, _, current_run = drain([candidate(f"c{i:03d}") for i in range(129)])
    assert written == [] and any(r.get("error", "").startswith("portfolio_ranking_failed")
                                 for r in current_run["sources"])


def test_plan_is_deterministic_and_reports_no_quota(drain):
    first = portfolio_selection.plan(slate(), allowance=3)
    second = portfolio_selection.plan(list(reversed(slate())), allowance=3)
    chosen = [[plan["candidates"][cid].event_id for cid in plan["selected"]] for plan in (first, second)]
    assert chosen[0] == chosen[1] and first["quota"] is None
    assert json.dumps(first["missing_dimensions"], sort_keys=True) == json.dumps(second["missing_dimensions"],
                                                                                 sort_keys=True)


def test_same_episode_angles_keep_their_identities_and_writer_choice_on_reorder(drain):
    drain.patch.setenv(portfolio_selection.FLAG, "1")
    drain.patch.setenv("THEHEAT_REFILL_ENABLED", "1")
    drain.patch.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1")
    first = candidate("same-flood")
    second = replace(first, bundle=replace(first.bundle, where="Ficta north"))
    peer = candidate("another-flood", rp=6.0)
    ordered = [first, peer, second]
    reordered = [second, first, peer]

    original = portfolio_selection.plan(ordered, allowance=1)
    shuffled = portfolio_selection.plan(reordered, allowance=1)
    assert original["selected"] == shuffled["selected"]
    assert original["plan_sha256"] == shuffled["plan_sha256"]
    assert original["dispositions"] == shuffled["dispositions"]
    assert {key: row.bundle.where for key, row in original["candidates"].items()} == {
        key: row.bundle.where for key, row in shuffled["candidates"].items()
    }
    assert "same_event_alternative" in original["dispositions"].values()

    selected = original["candidates"][original["selected"][0]].bundle
    for queue in (ordered, reordered):
        dispatched = []
        written, _, _ = drain(queue, dispatched_bundles=dispatched)
        assert written == [first.event_id]
        assert dispatched == [selected]


def test_same_bundle_with_different_retained_review_keeps_distinct_stable_angles():
    first = candidate("same-flood")
    second = replace(first, review_context=deepcopy(first.review_context))
    second.review_context["physical_episode"]["material"]["places"][0] = "Elsewhere"
    assert portfolio_selection.evidence_for(first) == portfolio_selection.evidence_for(second)
    original = portfolio_selection.plan([first, second], allowance=1)
    shuffled = portfolio_selection.plan([second, first], allowance=1)

    assert original["plan_sha256"] == shuffled["plan_sha256"]
    assert {key: row.review_context for key, row in original["candidates"].items()} == {
        key: row.review_context for key, row in shuffled["candidates"].items()
    }
    assert len(original["candidates"]) == 2


def test_equivalent_distinct_candidates_keep_two_angles_but_repeated_references_count_once():
    first = candidate("same-flood")
    second = deepcopy(first)
    original = portfolio_selection.plan([first, first, second], allowance=1)
    shuffled = portfolio_selection.plan([second, first, first], allowance=1)
    assert original["plan_sha256"] == shuffled["plan_sha256"]
    assert len(original["candidates"]) == 2
    assert sorted(original["dispositions"].values()) == ["same_event_alternative", "selected"]


def test_portfolio_packets_really_clear_the_existing_evidence_contract():
    from src.two_bot.evidence_contract import audit_story_bundle

    assert all(audit_story_bundle(row.bundle).prompt_ready for row in slate())
