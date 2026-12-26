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
SEPARATE_CLUSTER = ((-4, -4, 190.5, 48), (-5, -4, 161.25, 48), (-4, -5, 150, 48))
BODY = ("Brazil: NASA satellites estimate 190.5 mm of water-equivalent precipitation in one grid cell "
        "and at least 150 mm in each of 2 adjacent cells in 24h on 15 Nov UTC.")


def scan_result(payload):
    result = {}
    with freeze_time(NOW):
        gpm_imerg._subset_grid(payload, [], resolved_date=(NOW - timedelta(days=1)).date(),
                               product="late", discovery_out=result)
    return result


def discover(payload):
    return scan_result(payload)["rows"]


def test_isolated_peak_does_not_hide_context_in_its_own_tile():
    data = scan_result(nasa_frame(amount=260, neighbors=SEPARATE_CLUSTER))
    [story] = data["rows"]
    assert story["schema"] == rainfall_grid.CONTEXT_SCHEMA and story["mm_per_day"] == 190.5
    assert [neighbor["mm"] for neighbor in story["neighbors"]] == [161.25, 150.0]
    [legacy] = data["isolated_peak_witnesses"]
    assert legacy["schema"] == rainfall_grid.SCHEMA and legacy["mm_per_day"] == 260.0
    assert legacy["source_file_sha256"] == story["source_file_sha256"]
    assert data["diagnostics"]["qualifying_tiles"] == 1
    assert data["diagnostics"]["isolated_peak_replaced_tiles"] == 1


@pytest.mark.parametrize("amount,winner", [(192, 192), (205, 205), (190.5, 190.5)])
def test_contextual_lead_uses_largest_qualified_cluster_and_stable_cell_tie(amount, winner):
    competing = ((-2, -2, amount, 48), (-3, -2, 165, 48), (-2, -3, 170, 48))
    [story] = discover(nasa_frame(amount=260, neighbors=SEPARATE_CLUSTER + competing))
    assert story["schema"] == rainfall_grid.CONTEXT_SCHEMA and story["mm_per_day"] == winner
    if amount == 190.5:
        assert [neighbor["mm"] for neighbor in story["neighbors"]] == [161.25, 150.0]


def test_higher_neighbor_cannot_make_a_lower_cell_eligible_for_the_context_claim():
    data = scan_result(nasa_frame(amount=260, neighbors=((-1, 0, 190.5, 48), (-2, 0, 161.25, 48))))
    [story] = data["rows"]
    assert story["schema"] == rainfall_grid.SCHEMA and story["mm_per_day"] == 260.0
    assert not data.get("isolated_peak_witnesses")


def test_existing_isolated_peak_keeps_its_exact_live_evidence(grid_world):  # noqa: F811
    transport, state, run, cities = grid_world
    transport.payload = nasa_frame(amount=260, neighbors=SEPARATE_CLUSTER)
    result = scan_result(transport.payload)
    [point] = result["isolated_peak_witnesses"]
    prior = rainfall_grid.build_bundle(point, now=NOW)
    with freeze_time(NOW):
        collector.run_gpm_imerg(state, run, cities)
        assert rainfall_observed.current_bundle_hold(prior, live=True, now=lambda: NOW) is None
        transport.payload = nasa_frame(amount=260, neighbors=((-4, -4, 197, 48), *SEPARATE_CLUSTER[1:]))
        assert rainfall_observed.current_bundle_hold(prior, live=True, now=lambda: NOW) == "rainfall_current_source_changed"
    [new] = state["_triage_queue"]
    assert new.bundle.raw_signal_dump["report_schema"] == rainfall_grid.CONTEXT_SCHEMA
    assert new.event_id != prior.event_id
    assert len(transport.nasa_calls) == 3
    [source] = [s for s in run["sources"] if s["source"] == "gpm_imerg"]
    discovery = source["details"]["rainfall_grid_discovery"]
    assert "rows" not in discovery and "isolated_peak_witnesses" not in discovery


def test_displaced_peak_and_new_lead_cannot_repeat_the_same_tile_of_one_frame():
    scanned = scan_result(nasa_frame(amount=260, neighbors=SEPARATE_CLUSTER))
    [point] = scanned["isolated_peak_witnesses"]
    [context] = scanned["rows"]
    point, context = (rainfall_grid.build_bundle(row, now=NOW) for row in (point, context))
    for earlier, proposed in ((point, context), (context, point)):
        saved = {"drafts": [{"event_id": earlier.event_id, "status": "posted",
                            "review_context": {"two_bot": {"bundle": earlier.to_dict()}}}]}
        assert rainfall_observed.legacy_point_day_hold(proposed, saved) == "rainfall_same_grid_frame_tile_held"


@pytest.mark.parametrize("retained", ["posted_events", "publish_ledger"])
def test_displaced_peak_identity_alone_holds_new_nomination_in_its_frame(grid_world, retained):  # noqa: F811
    transport, state, run, cities = grid_world
    transport.payload = nasa_frame(amount=260, neighbors=SEPARATE_CLUSTER)
    [peak] = scan_result(transport.payload)["isolated_peak_witnesses"]
    event_id = rainfall_grid.build_bundle(peak, now=NOW).event_id
    state[retained] = [event_id] if retained == "posted_events" else {event_id: {"phase": "submitted"}}
    with freeze_time(NOW):
        collector.run_gpm_imerg(state, run, cities)
    assert not state.get("_triage_queue")
    [source] = [row for row in run["sources"] if row["source"] == "gpm_imerg"]
    counts = source["details"]["rainfall_observed_report"]["nomination"]
    assert counts["grid"]["history_held_rows"] == 1 and counts["joint"]["nominated_events"] == 0


@pytest.mark.parametrize("city_already_posted", [False, True])
def test_displaced_city_alias_is_held_without_losing_prior_publication(city_already_posted):
    from tests.test_rainfall_grid_nomination import _inland_reading

    reading = _inland_reading()
    [example] = discover(nasa_frame(neighbors=NEIGHBORS))
    point = rainfall_grid.point_evidence(example)
    point.update(column=gpm_imerg._lon_index(reading.lon), row=gpm_imerg._lat_index(reading.lat),
                 mm_per_day=reading.mm_total)
    context = dict(example, column=1326, row=746, mm_per_day=170,
                   neighbors=[{"column": 1325, "row": 746, "mm": 155, "valid_half_hours": 48},
                              {"column": 1326, "row": 745, "mm": 160, "valid_half_hours": 48}])
    old = rainfall_observed.build_bundle(rainfall_observed.evidence_for(reading, now=NOW), now=NOW)
    state = {"posted_events": [old.event_id]} if city_already_posted else {}
    counts: dict = {}
    nominated = rainfall_observed.nominate([reading], state, now=NOW, diagnostics_out=counts,
                                          grid_evidence=[context], isolated_peak_witnesses=[point])
    if city_already_posted:
        assert not nominated and counts["grid"]["history_held_rows"] == 1
    else:
        [winner] = nominated
        assert winner.raw_signal_dump["evidence"] == context
        assert counts["city"]["qualification_holds"] == {"rainfall_isolated_peak_replaced": 1}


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


@pytest.mark.parametrize("scenario", ["complete", "within_tile", "before_writer", "before_save", "before_send", "copy_changed",
                                      "critic_declines"])
def test_same_frame_context_reaches_real_checks_and_keeps_existing_call_limit(
    monkeypatch, ordinary_grid_world, scenario,  # noqa: F811
):
    transport, state, _, models, _ = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_WRITER_SAMPLES", "1")
    transport.payload = (nasa_frame(amount=260, neighbors=SEPARATE_CLUSTER) if scenario == "within_tile"
                         else nasa_frame(secondary=220, neighbors=NEIGHBORS))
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


@pytest.mark.parametrize(("mode", "changed"), [("legacy", "source"), ("triage", "pending")])
def test_repeated_exact_context_rejection_yields_the_writer_slot(
    ordinary_grid_world, monkeypatch, mode, changed,  # noqa: F811
):
    from src.two_bot import negative_cache

    transport, state, run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "0" if mode == "legacy" else "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_WRITER_SAMPLES", "1")
    transport.payload = nasa_frame(neighbors=NEIGHBORS)
    models.copies[rainfall_grid.KIND] = BODY
    models.critic = {"verdict": "KILL", "kill_reason": "missing_qualifier",
                     "revise_instruction": None, "selected_index": None}

    def cycle(minute):
        run.update(id=f"invented-grid-{minute}", sources=[])
        with freeze_time(NOW + timedelta(minutes=minute), tick=True):
            module.run_alerts(state, run)

    cycle(0)
    cycle(1)
    assert models.stages().count("writer") == models.stages().count("critic") == 2
    [row] = state["writer_negative_cache"].values()
    assert (row["stage"], row["scope"], row["code"], row["kills"]) == (
        "critic", "rainfall_copy", "missing_qualifier", 2,
    )
    [evidence] = discover(transport.payload)
    packet = rainfall_grid.build_bundle(evidence, now=NOW)
    current = NOW + timedelta(minutes=2)
    assert negative_cache.should_skip(state, packet.event_id, packet, now=current) is None
    assert negative_cache.should_skip(state, packet.event_id, packet, now=current, synchronous_critic=True)
    previous = len(models.requests)
    cycle(2)
    assert len(models.requests) == previous
    assert any(entry.get("stage") == "negative_cache" for entry in state["suppressions"])
    assert not state["drafts"] and not transport.x_posts

    if changed == "source":
        # Changed measurement bytes keep the lead, copy and event ID identical.
        transport.payload = nasa_frame(neighbors=((-1, 0, 162.25, 48), NEIGHBORS[1]))
    else:
        state["drafts"] = [{"event_id": "invented_other", "status": "pending",
                            "created_at": NOW.isoformat(), "text": "Another invented story."}]
    cycle(3)
    assert models.stages().count("writer") == models.stages().count("critic") == 3
    assert sorted(row["kills"] for row in state["writer_negative_cache"].values()) == [1, 2]
