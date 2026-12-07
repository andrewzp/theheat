"""Invented activation through the real builder, evidence gate, drain and checks."""
from dataclasses import asdict, replace
from typing import Any

import pytest
import responses

from src.orchestrator import triage_queue
from src.orchestrator.sources import copernicus_ems as runner
from src.two_bot import pipeline
from src.two_bot.evidence_contract import audit_story_bundle
from src.two_bot.intern.disasters import build_global_flood_bundle
from src.two_bot.types import WriterResult
from tests.live_content_harness import trap_network
from tests.operation_budget_helpers import Spies, fresh_state
from tests.test_copernicus_ems import (
    DETAIL_URL,
    SUMMARY_URL,
    _activation,
    _detail_payload,
    _summary_payload,
    _summary_row,
)


def test_builder_exposes_the_exact_activation_url_as_primary_evidence():
    event = _activation()
    bundle = build_global_flood_bundle(event)
    facts = {row["label"]: row["value"] for row in bundle.current_facts}
    assert facts.get("source_url") == event.copernicus_url
    assert facts["copernicus_url"] == event.copernicus_url
    assert bundle.raw_signal_dump == asdict(event)  # No invented source receipt or numbers.
    assert audit_story_bundle(bundle).prompt_ready


@pytest.mark.parametrize("retained_binding", ["current", "legacy", "unbound"])
@responses.activate
def test_mapping_activation_does_not_rank_as_observed_flood_evidence(monkeypatch, retained_binding):
    from src.data.copernicus_ems import CopernicusFloodActivation
    from src.editorial import hazard_episodes, report_supply
    from src.orchestrator import portfolio_selection

    trap_network(monkeypatch.setattr)
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv(hazard_episodes.FLAG, "0" if retained_binding == "unbound" else "1")
    listing = _summary_row()
    responses.add(responses.GET, SUMMARY_URL, json=_summary_payload(results=[listing]))
    responses.add(responses.GET, DETAIL_URL, json=_detail_payload())
    state = fresh_state()
    run: dict[str, Any] = {"id": "invented-mapping-scope", "mode": "alerts", "sources": []}

    runner.run_copernicus_ems(state, run)
    (candidate,) = state["_triage_queue"]
    assert candidate.bundle.raw_signal_dump["affected_area_km2"] > 0
    if retained_binding != "unbound":
        binding = candidate.review_context["physical_episode"]
        assert binding["episode_id"] == "ep1:flood:copernicus_ems:" + listing["code"]
        if retained_binding == "legacy":
            binding["evidence_type"] = "satellite_derived"
            event = CopernicusFloodActivation(**candidate.bundle.raw_signal_dump)
            old_assertion = {**hazard_episodes.copernicus_assertion(event), "evidence_type": "satellite_derived"}
            binding["source_revision"] = hazard_episodes.source_revision(old_assertion)
        else:
            assert binding["evidence_type"] == "mapping_activation"
        runner.run_copernicus_ems(state, run)
        assert state["_triage_queue"] == [candidate]  # Same source still buys no second candidate.
        assert state["suppressions"][-1]["stage"] == "episode_repeat"

    before = candidate.bundle.to_dict()
    evidence = portfolio_selection.evidence_for(candidate)
    assert evidence["evidence_type"] == "mapping_activation" and evidence["headline"]
    assert "current" not in evidence and "affected_places" not in evidence
    vector = report_supply.importance_vector(evidence)
    assert vector["evidence_quality"]["score"] == 2
    for dimension in ("impact", "urgency", "spatial_scale", "persistence", "rarity"):
        assert vector[dimension] is None
    plan = portfolio_selection.plan([candidate], allowance=1)
    assert plan["status"] == "planned" and plan["selected"] == []
    assert candidate.bundle.to_dict() == before and not state["drafts"] and not state["publish_ledger"]
    if retained_binding == "legacy":
        assert "no_new_material_facts" in state["suppressions"][-1]["reasons"][0]


@pytest.mark.parametrize("url", ["", "not a URL", "javascript:alert(1)", "https://user:password@example.invalid"])
def test_unusable_activation_url_does_not_get_a_fabricated_source(url):
    bundle = build_global_flood_bundle(replace(_activation(), copernicus_url=url))
    audit = audit_story_bundle(bundle)
    assert not audit.prompt_ready
    assert "missing_provenance" in {issue.code for issue in audit.issues}


def test_actual_runner_reaches_every_check_and_stays_manual_pending(monkeypatch):
    trap_network(monkeypatch.setattr)
    spies = Spies().install(monkeypatch)
    for name, value in (("THEHEAT_TRIAGE_ENABLED", "1"), ("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1"),
                        ("THEHEAT_REFILL_ENABLED", "0"), ("THEHEAT_HAZARD_EPISODES", "0"),
                        ("THEHEAT_MULTISIGNAL_CONTEXT", "0"), ("THEHEAT_NEWS_ENRICH_ENABLED", "0"),
                        ("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "0")):
        monkeypatch.setenv(name, value)
    event = _activation()
    monkeypatch.setattr(runner, "_fetch_strict", lambda fetch: [event])  # Only acquisition is invented.

    def write(bundle, memory, **kwargs):
        spies._dispatch("writer", "anthropic", bundle.event_id)
        return WriterResult("Flood mapping has been activated for Colombia, Copernicus says.", None,
                            "named_entity", None, None, "Explicit offline model fixture.")

    monkeypatch.setattr(pipeline.writer, "write_tweet", write)
    state = fresh_state()
    run: dict[str, Any] = {"id": "invented-copernicus-admission", "sources": []}
    runner.run_copernicus_ems(state, run)
    assert len(state.get("_triage_queue", [])) == 1
    assert triage_queue._drain_and_write_triage_queue(state, run) == 1
    assert [stage for stage, _ in spies.calls] == ["writer", "safety", "fact_check", "critic"]
    (draft,) = state["drafts"]
    assert draft["event_id"] == event.event_id and draft["status"] == "pending"
    assert draft["approval_policy"]["mode"] == "manual_only"
    assert "approval_binding" not in draft
    assert state["flood_activation_tiers"][event.activation_id] == event.severity
    assert run["sources"][0]["drafted"] == 1


@pytest.mark.parametrize("invalid_detail", ["foreign_code", "missing_code", "multiple_results", "non_object"])
@responses.activate
def test_unbound_detail_holds_one_activation_and_preserves_the_valid_peer(monkeypatch, invalid_detail):
    for name, value in (("THEHEAT_TRIAGE_ENABLED", "1"), ("THEHEAT_HAZARD_EPISODES", "0")):
        monkeypatch.setenv(name, value)
    held, valid = "EMSR991", "EMSR992"
    bad = _detail_payload(held)
    bad["results"][0]["stats"]["Population [No.]"] = 300_000
    if invalid_detail == "foreign_code":
        bad["results"][0]["code"] = valid
    elif invalid_detail == "missing_code":
        del bad["results"][0]["code"]
    elif invalid_detail == "multiple_results":
        bad["results"].append(_detail_payload(valid)["results"][0])
        bad["count"] = 2
    else:
        bad["results"][0] = "a malformed activation detail"
    responses.add(responses.GET, SUMMARY_URL, json=_summary_payload(results=[_summary_row(held), _summary_row(valid)]))
    for code, payload in ((held, bad), (valid, _detail_payload(valid))):
        responses.add(responses.GET, DETAIL_URL, json=payload,
                      match=[responses.matchers.query_param_matcher({"code": code})])

    state = fresh_state()
    run: dict[str, Any] = {"id": "invented-flood-detail-binding", "sources": []}
    runner.run_copernicus_ems(state, run)

    assert [item.event_id for item in state["_triage_queue"]] == [f"copernicus_flood_{valid}_major"]
    row = run["sources"][0]
    assert (row["status"], row["observed"], row["promoted"], row["drafted"]) == ("degraded", 2, 1, 0)
    assert row["details"]["detail_identity_holds"] == 1
    assert len(responses.calls) == 3


@pytest.mark.parametrize(
    "mutations",
    [
        {"next": "https://example.invalid/next"},
        {"previous": "https://example.invalid/previous"},
        {"results": [], "next": "https://example.invalid/next"},
        {"results": [], "count": 1},
        {"results": None, "count": 0},
    ],
)
@responses.activate
def test_invalid_detail_envelope_holds_the_only_activation_without_fallback(mutations):
    code = "EMSR991"
    bad = _detail_payload(code)
    bad.update(mutations)
    responses.add(responses.GET, SUMMARY_URL, json=_summary_payload(results=[_summary_row(code)]))
    responses.add(responses.GET, DETAIL_URL, json=bad)
    state = fresh_state()
    run: dict[str, Any] = {"id": "invented-flood-detail-continuation", "sources": []}
    runner.run_copernicus_ems(state, run)
    assert not state.get("_triage_queue") and not state["drafts"]
    row = run["sources"][0]
    assert (row["status"], row["observed"], row["promoted"]) == ("degraded", 1, 0)
    assert row["details"]["detail_identity_holds"] == 1
    assert len(responses.calls) == 2


@responses.activate
def test_genuine_empty_detail_retains_summary_only_behavior():
    responses.add(responses.GET, SUMMARY_URL, json=_summary_payload(results=[_summary_row()]))
    responses.add(responses.GET, DETAIL_URL, json=_summary_payload())
    state = fresh_state()
    run: dict[str, Any] = {"id": "invented-empty-flood-detail", "sources": []}
    runner.run_copernicus_ems(state, run)
    assert not state.get("_triage_queue") and not state["drafts"]
    row = run["sources"][0]
    assert (row["status"], row["observed"], row["promoted"]) == ("success", 1, 0)
    assert not row.get("details")
    assert len(responses.calls) == 2
