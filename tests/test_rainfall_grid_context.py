"""Same-frame neighboring cells through existing IMERG collection and delivery."""

from copy import deepcopy
from datetime import timedelta
import json

from freezegun import freeze_time
import pytest

from src.data import gpm_imerg, rainfall_grid, rainfall_observed
from src.orchestrator.sources import gpm_imerg as collector
from tests.test_rainfall_grid_pipeline import (
    NOW, collect, enabled, grid_world, nasa_frame, ordinary_grid_world, send,  # noqa: F401
)

NEIGHBORS = ((-1, 0, 161.25, 48), (0, -1, 150, 48))
BODY = ("190.5 mm of water-equivalent precipitation in one grid cell in Brazil and at least 150 mm "
        "in 2 adjacent cells in 24h on 15 Nov UTC, NASA satellites estimate.")


def discover(payload):
    result = {}
    with freeze_time(NOW):
        gpm_imerg._subset_grid(payload, [], resolved_date=(NOW - timedelta(days=1)).date(),
                               product="late", discovery_out=result)
    return result["rows"]


@pytest.mark.parametrize("neighbors,context", [
    (NEIGHBORS, True),
    (((-1, 0, 161.25, 47), (0, -1, 150, 48)), False),
    (((-1, 0, 161.25, 48), (0, -1, 149.99, 48)), False),
    (((-1, -1, 161.25, 48), (0, -1, 150, 48)), False),
    (((1, 0, 161.25, 48), (0, -1, 150, 48)), False),
])
def test_context_uses_complete_side_neighbors_in_same_tile(neighbors, context):
    schema = rainfall_grid.CONTEXT_SCHEMA if context else rainfall_grid.SCHEMA
    # The external-edge case can add an ordinary row in the next tile.
    row = next(item for item in discover(nasa_frame(neighbors=neighbors)) if item["mm_per_day"] == 190.5)
    assert row["schema"] == schema
    if context:
        assert [cell["mm"] for cell in row["neighbors"]] == [161.25, 150.0]
        assert row["neighbors"][0]["column"] == row["column"] - 1
        assert row["neighbors"][1]["row"] == row["row"] - 1


@pytest.mark.parametrize("case", ["diagonal", "duplicate", "out_of_order", "incomplete", "weak", "higher"])
def test_retained_neighbors_recheck_the_exact_geometry_and_amounts(case):
    [proof] = discover(nasa_frame(neighbors=NEIGHBORS))
    evidence = deepcopy(proof)
    a, b = evidence["neighbors"]
    if case == "diagonal":
        a["row"] -= 1
    elif case == "duplicate":
        evidence["neighbors"] = [a, a]
    elif case == "out_of_order":
        evidence["neighbors"] = [b, a]
    elif case == "incomplete":
        a["valid_half_hours"] = 47
    elif case == "weak":
        b["mm"] = 149.99
    else:
        b["mm"] = 400
    with pytest.raises(rainfall_grid.GridHeld, match="neighbors_invalid"):
        rainfall_grid.build_bundle(evidence, now=NOW)


def test_original_point_keeps_its_exact_receipt_and_supported_scope(grid_world):  # noqa: F811
    transport, state, run, cities = grid_world
    transport.payload = nasa_frame(neighbors=NEIGHBORS)
    with freeze_time(NOW):
        collector.run_gpm_imerg(state, run, cities)
    assert len(transport.nasa_calls) == 1
    [candidate] = state["_triage_queue"]
    evidence = candidate.bundle.raw_signal_dump["evidence"]
    assert evidence["schema"] == rainfall_grid.CONTEXT_SCHEMA
    old = rainfall_grid.point_evidence(evidence)
    prior = rainfall_grid.build_bundle(old, now=NOW)
    assert prior.event_id == candidate.bundle.event_id
    with freeze_time(NOW):
        assert rainfall_observed.current_bundle_hold(prior, live=True, now=lambda: NOW) is None
    assert rainfall_observed.claim_failures(BODY + "\n" + rainfall_grid.SOURCE_URL, prior, now=NOW)


@pytest.mark.parametrize("previous_contextual", [True, False])
def test_changed_lead_cannot_repeat_an_already_reported_cell(previous_contextual):
    [source] = discover(nasa_frame(neighbors=NEIGHBORS))
    contextual = rainfall_grid.build_bundle(source, now=NOW)
    new_lead = source["neighbors"][0]
    point = rainfall_grid.point_evidence(source)
    point.update(column=new_lead["column"], row=new_lead["row"], mm_per_day=new_lead["mm"])
    single = rainfall_grid.build_bundle(point, now=NOW)
    old, proposed = (contextual, single) if previous_contextual else (single, contextual)
    prior = {"review_context": {"two_bot": {"bundle": old.to_dict()}}, "status": "posted"}
    assert old.event_id != proposed.event_id
    assert rainfall_observed.legacy_point_day_hold(proposed, {"drafts": [prior]}) == "rainfall_context_overlap_held"
    [inspected] = rainfall_observed.nominate([], {}, now=NOW, grid_evidence=[source])
    assert inspected.event_id == contextual.event_id


def test_existing_single_cell_route_can_serve_when_context_will_not_fit(monkeypatch):
    rows = discover(nasa_frame(neighbors=NEIGHBORS))
    monkeypatch.setattr(rainfall_observed, "_context_copy_over_budget", lambda *_: True)
    [result] = rainfall_observed.nominate([], {}, now=NOW, grid_evidence=rows)
    assert result.raw_signal_dump["report_schema"] == rainfall_grid.SCHEMA


@pytest.mark.parametrize("scenario", ["complete", "before_writer", "before_save", "before_send", "copy_changed",
                                      "critic_declines"])
def test_same_frame_context_reaches_real_checks_and_keeps_existing_call_limit(
    monkeypatch, ordinary_grid_world, scenario,  # noqa: F811
):
    transport, state, _, models, _ = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_WRITER_SAMPLES", "1")
    transport.payload = nasa_frame(secondary=220, neighbors=NEIGHBORS)
    revised = nasa_frame(secondary=220, neighbors=((-1, 0, 162.25, 48), NEIGHBORS[1]))
    models.copies[rainfall_grid.KIND] = BODY if scenario != "copy_changed" else BODY.replace("2 adjacent", "3 adjacent")
    if scenario == "critic_declines":
        models.critic = {"verdict": "KILL", "kill_reason": "weak_signal", "revise_instruction": None,
                         "selected_index": None}
    if scenario in {"before_writer", "before_save"}:
        at = 2 if scenario == "before_writer" else 3
        transport.on_request = lambda n: setattr(transport, "payload", revised) if n == at else None
    collect(ordinary_grid_world)
    assert transport.x_posts == []
    if scenario in {"before_writer", "before_save", "copy_changed", "critic_declines"}:
        expected = {"before_writer": [], "before_save": ["writer", "safety", "fact_check", "critic"],
                    "copy_changed": ["writer"], "critic_declines": ["writer", "safety", "fact_check", "critic"]}
        assert models.stages() == expected[scenario], state.get("suppressions")
        assert state["drafts"] == []
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    assert len(transport.nasa_calls) == 3
    request = next(request for stage, request in models.requests if stage == "writer")
    prompt = request["messages"][0]["content"]
    reference = next(line for line in prompt.splitlines() if line.startswith("observed_rainfall_compact_reference: "))
    assert json.loads(reference.split(": ", 1)[1])["body"] == BODY
    assert "Use this exact contextual body" in prompt
    assert "in 24 hours on <source_date_utc> UTC" not in prompt
    [draft] = state["drafts"]
    assert draft["text"] == BODY + "\n" + rainfall_grid.SOURCE_URL
    if scenario == "before_send":
        transport.payload = revised
    send(monkeypatch, ordinary_grid_world)
    if scenario == "before_send":
        assert not transport.x_posts and draft["status"] == "pending"
    else:
        assert len(transport.nasa_calls) == 5
        assert transport.x_posts == [draft["text"]]
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
