"""Invented USGS observations and NOAA status through the real river collector."""

from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from importlib import import_module
from unittest.mock import Mock

from freezegun import freeze_time
import pytest
import responses

from src.data import river_gauges
from src.two_bot.evidence_contract import audit_story_bundle
from tests.test_usgs_water_data import LATEST, NOW, SERIES, _page, _reading, _series

SITE, PEER = "01111111", "02222222"
STAMP = "2026-12-01T21:05:00Z"


def _status(site=SITE, *, height=35.45):
    return {
        "usgsId": site,
        "lid": "TSTA1" if site == SITE else "TSTB1",
        "pedts": {"observed": "HGIRG", "forecast": "HGIFF"},
        "status": {
            "observed": {
                "primary": height, "primaryUnit": "ft", "validTime": STAMP, "floodCategory": "major",
            },
            "forecast": {
                "primary": 49, "primaryUnit": "ft", "validTime": STAMP, "floodCategory": "major",
            },
        },
        "flood": {
            "stageUnits": "ft",
            "categories": {"minor": {"stage": 25}, "moderate": {"stage": 30}, "major": {"stage": 35}},
            "impacts": [{"stage": 35, "statement": "Invented downstream flooding scenario"}],
        },
    }


def _collect(monkeypatch, state, *pairs, later=(), heights=None, use_real_roster=False):
    runner = import_module("src.orchestrator.sources.river_gauges")
    monkeypatch.setenv("THEHEAT_USGS_WATER_DATA_V1", "1")
    monkeypatch.setenv("THEHEAT_NWPS_OBSERVED_STAGE_REVIEW", "1")
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    if not use_real_roster:
        from src.data import nwps_observed_stage
        monkeypatch.setattr(nwps_observed_stage, "observed_stage_stations", lambda: tuple(river_gauges.MAJOR_STATIONS))
        monkeypatch.setattr(river_gauges, "MAJOR_STATIONS", [
            (site, f"Invented River {index}", f"Invented reach {index}") for index, (site, _) in enumerate(pairs)
        ])
    responses.get(SERIES, json=_page(*(_series(site, f"series-{site}") for site, _ in pairs)))
    responses.get(LATEST, json=_page(*(
        _reading(site, f"series-{site}", f"obs-{site}", time=STAMP, value=(heights or {}).get(site, "35.45"))
        for site, _ in pairs
    ), *later))
    for site, metadata in pairs:
        responses.get(river_gauges.FLOOD_URL.format(site_id=site), json=metadata)
    run = {"id": "invented-stage", "sources": []}
    with freeze_time(NOW):
        runner.run_river_gauges(state, run)
    return state.get("_triage_queue", []), run["sources"][0]


@responses.activate
def test_exact_noaa_status_and_usgs_point_reach_the_review_queue(monkeypatch, fresh_state):
    queue, record = _collect(monkeypatch, fresh_state, (SITE, _status()))
    [candidate] = queue
    assert record["promoted"] == 1
    bundle = candidate.bundle
    assert bundle.event_id == "flood_01111111_2026-12-01"
    assert bundle.when == "2026-12-01"
    assert bundle.headline_metric == {"label": "above_flood_stage_ft", "value": 10.45, "unit": "ft"}
    facts = {row["label"]: row["value"] for row in bundle.current_facts}
    assert facts["observed_flood_category"] == "major" and facts["usgs_data_status"] == "Provisional"
    assert facts["observed_stage_ft"] == 35.45 and facts["flood_stage_ft"] == 25
    assert "Invented downstream flooding scenario" not in str(bundle.to_dict())
    assert audit_story_bundle(bundle).prompt_ready
    assert len(responses.calls) == 3
    assert all("Authorization" not in call.request.headers for call in responses.calls)


@pytest.mark.parametrize(("path", "replace"), [
    (("usgsId",), PEER),
    (("lid",), "UNKNOWN"),
    (("pedts", "observed"), "HHIRG"),  # elevation, not local stage
    (("pedts", "observed"), "HGIFF"),  # forecast masquerading as the observation
    (("status", "observed"), None),
    (("status", "observed", "validTime"), "2026-12-01T21:00:00Z"),
    (("status", "observed", "primary"), 35.44),
    (("status", "observed", "primaryUnit"), "m"),
    (("status", "observed", "floodCategory"), "minor"),
    (("flood", "stageUnits"), "m"),
    (("flood", "categories", "minor", "stage"), 40),
])
@responses.activate
def test_incompatible_comparison_holds_only_its_station(monkeypatch, fresh_state, path, replace):
    invalid = _status()
    parent = invalid
    for key in path[:-1]:
        parent = parent[key]
    parent[path[-1]] = replace
    queue, record = _collect(monkeypatch, fresh_state, (SITE, invalid), (PEER, _status(PEER)))
    assert [row.event_id for row in queue] == ["flood_02222222_2026-12-01"]
    assert record["promoted"] == 1 and record["status"] == "degraded"
    assert len(responses.calls) == 4


@responses.activate
def test_latest_recession_cannot_reuse_the_older_crossing(monkeypatch, fresh_state):
    newer = _reading(SITE, f"series-{SITE}", "newest-low",
                     time="2026-12-01T21:15:00Z", value="24")
    queue, record = _collect(monkeypatch, fresh_state, (SITE, _status()), later=(newer,))
    assert not queue and record["promoted"] == 0
    assert record["details"]["comparison_holds"] == {"nwps_observation_disagrees": 1}


@responses.activate
def test_a_valid_nonflood_reading_is_healthy(monkeypatch, fresh_state):
    metadata = _status(height=24)
    metadata["status"]["observed"]["floodCategory"] = "no_flood"
    queue, record = _collect(monkeypatch, fresh_state, (SITE, metadata), heights={SITE: "24"})
    assert not queue and record["status"] == "success" and record["promoted"] == 0
    assert record["details"]["below_moderate_stage"] == 1
    assert record["details"]["comparison_holds"] == {}


@responses.activate
def test_moderate_stage_cannot_be_scored_as_major_based_on_excess_alone(monkeypatch, fresh_state):
    metadata = _status(height=34)
    metadata["status"]["observed"]["floodCategory"] = "moderate"
    queue, record = _collect(monkeypatch, fresh_state, (SITE, metadata), heights={SITE: "34"})
    [candidate] = queue
    assert record["promoted"] == 1 and candidate.bundle.headline_metric["value"] == 9
    assert "NOAA observed moderate flood stage at the gauge" in candidate.score.reasons
    assert all("major" not in reason for reason in candidate.score.reasons)


@responses.activate
def test_one_noaa_gauge_cannot_act_as_two_current_sites(monkeypatch, fresh_state):
    peer = _status(PEER, height=24)
    peer["lid"] = "TSTA1"
    peer["status"]["observed"]["floodCategory"] = "no_flood"
    queue, record = _collect(monkeypatch, fresh_state, (SITE, _status()), (PEER, peer), heights={PEER: "24"})
    assert not queue and record["promoted"] == 0
    assert record["details"]["comparison_holds"] == {"nwps_gauge_identity_conflict": 2}


@responses.activate
def test_writer_evidence_cannot_change_comparison_or_add_source_free_claims(monkeypatch, fresh_state):
    from src.data.nwps_observed_stage import CAPTURE_SHA, EVIDENCE_KEY
    from src.editorial.revisions import fingerprint

    queue, _record = _collect(monkeypatch, fresh_state, (SITE, _status()))
    [candidate] = queue
    for field, value in (
        ("headline_metric", {"label": "above_flood_stage_ft", "value": 45, "unit": "ft"}),
        ("when", "2026-12-02"), ("event_id", "flood_02222222_2026-12-01"),
        ("where", "Invented different gauge"),
        ("raw_signal_dump", {}),
        ("human_impact", [{"claim": "Roads washed away"}]),
    ):
        tampered = deepcopy(candidate.bundle)
        setattr(tampered, field, value)
        assert not audit_story_bundle(tampered).prompt_ready

    for mutate in (
        lambda evidence: evidence["usgs"].update(feature="foreign-revision"),
        lambda evidence: evidence["noaa"]["thresholds"].update(major="34"),
        lambda evidence: evidence["noaa"].update(impact="Roads washed away"),
    ):
        tampered = deepcopy(candidate.bundle)
        mutate(tampered.raw_signal_dump[EVIDENCE_KEY])
        assert not audit_story_bundle(tampered).prompt_ready
    tampered.raw_signal_dump[CAPTURE_SHA] = fingerprint(tampered.raw_signal_dump[EVIDENCE_KEY])
    assert not audit_story_bundle(tampered).prompt_ready


@responses.activate
def test_stage_comparison_stays_in_the_checked_synchronous_review_path(monkeypatch, fresh_state):
    from src.commands.schema import CommandError
    from src.editorial.policy import current_editorial_policy
    from src.editorial.revisions import fingerprint
    from src.two_bot import batch_contract, pipeline, sourced_generation, writer
    from src.two_bot.types import MemorySlice

    queue, _ = _collect(monkeypatch, fresh_state, (SITE, _status()))
    [candidate] = queue
    bundle = candidate.bundle
    writer_call = Mock(side_effect=AssertionError("unexpected shadow writer"))
    prompt = Mock(wraps=writer.build_writer_user_prompt)
    monkeypatch.setattr(writer, "write_tweet", writer_call)
    monkeypatch.setattr(writer, "build_writer_user_prompt", prompt)
    monkeypatch.setattr(writer, "WRITER_PROVIDER", "anthropic")
    with freeze_time(NOW):
        assert pipeline.generate_shadow_draft(bundle, fresh_state) is None
        writer_call.assert_not_called()
        with pytest.raises(CommandError) as held:
            sourced_generation.source_bundle(bundle.to_dict())
        assert held.value.code == "nwps_observed_stage_command_unsupported"
        memory = MemorySlice()
        with pytest.raises(batch_contract.BatchContractError, match="nwps_observed_stage_batch_unsupported"):
            batch_contract.prepare_batch_plan(
                bundle, memory, bundle_sha256=fingerprint(bundle.to_dict()), memory_sha256=fingerprint(memory.to_dict()),
                policy=current_editorial_policy(), job_id="invented-river-batch", publication_epoch="invented",
                created_at="2026-12-01T21:20:00Z", useful_until="2026-12-02T21:20:00Z", minimum_window_seconds=3600,
            )
        prompt.assert_not_called()


@responses.activate
def test_imported_river_evidence_cannot_save_or_enter_the_writer_under_another_type(monkeypatch, fresh_state):
    from src.orchestrator.draft_save import can_draft_candidate, save_draft
    from src.orchestrator.two_bot_dispatch import _try_two_bot_draft
    from src.two_bot import pipeline

    queue, _ = _collect(monkeypatch, fresh_state, (SITE, _status()))
    [candidate] = queue
    generation = Mock()
    monkeypatch.setattr(pipeline, "generate_draft", generation)
    candidate = replace(candidate, legacy_type="river_flood")
    context = {"two_bot": {"bundle": candidate.bundle.to_dict()}}
    with freeze_time(NOW):
        assert not save_draft("Invented uncited text about flooding.", fresh_state, "river_flood",
                              event_id=candidate.event_id, review_context=context)
        assert can_draft_candidate(fresh_state, candidate) == (False, "nwps_observed_stage_identity_changed")
        assert not _try_two_bot_draft(candidate.bundle, fresh_state, candidate.score, legacy_type="river_flood",
                                     event_id=candidate.event_id, review_context=context)
    generation.assert_not_called()
    assert not fresh_state["drafts"]


@pytest.mark.parametrize(("mode", "expected"), [
    ("current", ["writer", "safety", "fact_check", "critic"]),
    ("stale", []),
    ("no-critic", []),
    ("no-provisional-label", ["writer"]),
    ("negated-provisional-label", ["writer"]),
    ("failed-facts", ["writer", "safety", "fact_check"]),
])
@responses.activate
def test_observed_stage_drains_to_checks_and_read_only_draft(monkeypatch, fresh_state, mode, expected):
    from src.commands.reducer import reduce_command
    from src.commands.schema import CommandError
    from src.editorial.revisions import review_is_current
    from src.orchestrator.draft_save import can_draft_candidate
    from src.orchestrator.posting import _current_nws_source, _hold_nws_draft
    from src.orchestrator.suppression import _suppression_context
    from src.orchestrator.triage_queue import _drain_and_write_triage_queue
    from src.voice import safety
    from tests import live_content_harness as h
    from tests.test_command_authority import NOW as COMMAND_NOW, PUBLISHER, command

    h.trap_network(monkeypatch.setattr)
    queue, record = _collect(monkeypatch, fresh_state, (SITE, _status()))
    [candidate] = queue
    env = {**h.MODEL_ENV, "THEHEAT_TRIAGE_ENABLED": "0",
           "THEHEAT_MAX_DRAFTS_PER_CYCLE": "1", "THEHEAT_REFILL_ENABLED": "0",
           "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1", "THEHEAT_AUTOMATIC_SELECTION_ONLY": "0"}
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(safety, "GEMINI_API_KEY", h.INVENTED_TOKEN)
    monkeypatch.setattr(safety, "_SAFETY_CACHE", type(safety._SAFETY_CACHE)())
    if mode == "no-critic":
        monkeypatch.setenv("THEHEAT_CRITIC_ENABLED", "0")
    copy = "Invented River 0 was 10.45 ft above flood stage at Invented reach 0, putting it in NOAA's major flood category."
    if mode != "no-provisional-label":
        copy = copy.replace("reach 0,", "reach 0 in a provisional reading,")
    if mode == "negated-provisional-label":
        copy = copy.replace("in a provisional reading", "in what NOAA says is not a provisional reading")
    models = h.ModelScript(copy=copy, fact_passed=mode != "failed-facts")
    models.install(monkeypatch.setattr)
    run = {"id": "invented-stage", "mode": "alerts", "sources": [record]}
    with (freeze_time(NOW + timedelta(hours=7) if mode == "stale" else NOW),
          _suppression_context(fresh_state, source="river_gauges", run_id=run["id"])):
        if mode == "no-critic":
            assert can_draft_candidate(fresh_state, candidate) == (False, "nwps_observed_stage_critic_required")
        assert _drain_and_write_triage_queue(fresh_state, run) == int(mode == "current"), [
            (row.get("stage"), row.get("reasons")) for row in fresh_state["suppressions"]
        ]
    assert models.stages() == expected, fresh_state.get("suppressions")
    if mode != "current":
        assert not fresh_state.get("drafts")
        return

    [draft] = fresh_state["drafts"]
    assert draft["status"] == "pending" and draft["approval_policy"]["can_auto_approve"] is False
    assert draft["text"] == copy + "\nhttps://water.noaa.gov/gauges/tsta1"
    assert draft["review_context"]["two_bot"]["bundle"] == candidate.bundle.to_dict()
    assert review_is_current(draft) and "tweet_id" not in draft and not fresh_state.get("publish_ledger")
    assert _current_nws_source(draft, live=True, bot_state=fresh_state) == "nwps_observed_stage_review_only"
    held_draft = deepcopy(draft)
    _hold_nws_draft(held_draft, "nwps_observed_stage_review_only")
    assert held_draft["post_error"] == "This gauge comparison is available for review only."
    for action, payload in (
        ("approve_revision", {"reason": "Invented consent"}),
        ("schedule_revision", {"reason": "Invented consent", "publication_epoch": "invented", "delay_minutes": 10}),
    ):
        with pytest.raises(CommandError) as held:
            reduce_command(fresh_state, command(draft, action, payload, principal=PUBLISHER),
                           PUBLISHER, now=COMMAND_NOW)
        assert held.value.code == "nwps_observed_stage_review_only"
    assert len(responses.calls) == 3


@pytest.mark.parametrize("lid", ["ASTF1", "TSTB1"])
@responses.activate
def test_astor_in_official_stage_roster_reaches_checked_review(monkeypatch, fresh_state, lid):
    from src.orchestrator.triage_queue import _drain_and_write_triage_queue
    from src.voice import safety
    from tests import live_content_harness as h

    h.trap_network(monkeypatch.setattr)
    station = "02236125"
    report = _status(station, height=4.18)
    report["lid"] = lid
    report["flood"]["categories"] = {"minor": {"stage": 2.3}, "moderate": {"stage": 3}, "major": {"stage": 4}}
    queue, record = _collect(monkeypatch, fresh_state, (station, report),
                             heights={station: "4.18"}, use_real_roster=True)
    assert all(station != site for site, _river, _place in river_gauges.MAJOR_STATIONS)
    assert all("'USGS-02236125'" in call.request.params["filter"] for call in responses.calls[:2])
    assert len(responses.calls) == 3
    if lid != "ASTF1":
        assert not queue and record["promoted"] == 0
        assert record["details"]["comparison_holds"] == {"nwps_gauge_identity_mismatch": 1}
        return

    [candidate] = queue
    facts = {fact["label"]: fact["value"] for fact in candidate.bundle.current_facts}
    assert facts["major_flood_stage_ft"] == 4.0
    assert candidate.bundle.headline_metric["value"] == 1.88
    for key, value in {**h.MODEL_ENV, "THEHEAT_AUTOMATIC_SELECTION_ONLY": "0"}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(safety, "GEMINI_API_KEY", h.INVENTED_TOKEN)
    monkeypatch.setattr(safety, "_SAFETY_CACHE", type(safety._SAFETY_CACHE)())
    copy = ("The St. Johns River stood 1.88 ft above flood stage at Astor, FL, in a preliminary reading "
            "that put it in NOAA's major flood category.")
    models = h.ModelScript(copy=copy)
    models.install(monkeypatch.setattr)
    run = {"id": "invented-astor-stage", "mode": "alerts", "sources": [record]}
    with freeze_time(NOW):
        assert _drain_and_write_triage_queue(fresh_state, run) == 1
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    [draft] = fresh_state["drafts"]
    assert draft["text"] == copy + "\nhttps://water.noaa.gov/gauges/astf1"
    assert draft["status"] == "pending" and not draft["approval_policy"]["can_auto_approve"]
    assert not fresh_state.get("publish_ledger")
