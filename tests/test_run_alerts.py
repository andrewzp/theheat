"""Run-alerts orchestration regressions."""

from __future__ import annotations

from copy import deepcopy

import pytest

from src.editorial.scoring._shared import EditorialScore
from src.state import DEFAULT_STATE
from src.two_bot.types import StoryBundle, TriageCandidateBundle


def _fresh_state() -> dict:
    return deepcopy(DEFAULT_STATE)


def _score(total: int = 80, category: str = "coral_bleaching") -> EditorialScore:
    return EditorialScore(
        category=category,
        severity=80,
        novelty=80,
        timeliness=80,
        confidence=80,
        shareability=80,
        sensitivity=0,
        total=total,
        threshold=60,
        reasons=[],
    )


def _bundle(
    signal_kind: str = "coral_bleaching",
    event_id: str = "evt_drain_credit",
) -> StoryBundle:
    return StoryBundle(
        signal_kind=signal_kind,
        where="Great Barrier Reef",
        when="2026-05-17",
        event_id=event_id,
        headline_metric={"label": "DHW", "value": 8},
        current_facts=[],
    )


def _candidate(
    *,
    source: str = "coral_dhw",
    event_id: str = "evt_drain_credit",
) -> TriageCandidateBundle:
    return TriageCandidateBundle(
        bundle=_bundle(event_id=event_id),
        score=_score(),
        event_id=event_id,
        source=source,
        review_context={},
        city="",
        tweet_date="2026-05-17",
        cooldown_exempt=False,
        legacy_type="coral_bleaching",
        created_at="2026-05-17T12:00:00Z",
    )


@pytest.mark.parametrize("case,counts", [
    ("empty", "queued=0 slots_used=0 pre_writer_returns=0 writer_dispatches=0 check_dispatches=0 drafts=0"),
    ("held", "queued=1 slots_used=0 pre_writer_returns=1 writer_dispatches=0 check_dispatches=0 drafts=0"),
    ("checked", "queued=1 slots_used=1 pre_writer_returns=0 writer_dispatches=1 check_dispatches=1 drafts=0"),
    ("saved", "queued=1 slots_used=1 pre_writer_returns=0 writer_dispatches=1 check_dispatches=0 drafts=1"),
    ("truncated", "queued=1 slots_used=1 pre_writer_returns=0 writer_dispatches=unknown check_dispatches=unknown drafts=0"),
])
def test_run_alerts_drafted_count_comes_from_drain_only(monkeypatch, capsys, case, counts):
    """Source runner return values must not inflate the final saved count."""
    import importlib

    from src.two_bot.trial_budget import provider_call

    alerts_mod = importlib.import_module("src.orchestrator.run_alerts")

    monkeypatch.setattr(alerts_mod.open_meteo, "load_cities", lambda: [])
    monkeypatch.setattr(alerts_mod, "cities_to_state_map", lambda cities: {})
    if case == "truncated":
        monkeypatch.setattr("src.two_bot.call_inventory.MAX_JOIN_ROWS", 1)

    for name in (
        "run_extreme_signals",
        "run_firms",
        "run_fire_footprint",
        "run_co2",
        "run_methane",
        "run_nws_alerts",
        "run_gdacs",
        "run_usgs_quakes",
        "run_copernicus_ems",
        "_process_cyclone_source",
        "run_sea_ice",
        "run_drought",
        "run_enso",
        "run_climate_indices",
        "run_ocean",
        "run_ocean_sst",
        "run_ocean_sst_anomaly",
        "run_air_quality",
        "run_coral_dhw",
        "run_water_levels",
        "run_river_gauges",
        "run_ice_mass",
        "run_gpm_imerg",
        "run_nsidc_snow",
        "run_ozone_hole",
        "run_reanalysis_anomaly",
        "run_synthesis",
    ):
        monkeypatch.setattr(alerts_mod, name, lambda *args, **kwargs: 1)

    def supply_fixture(state, *_):
        if case != "empty":
            state["_triage_queue"] = [_candidate(event_id="private editorial fixture")]
        return 5  # Source return values do not count as drafts.

    def drain(state, *_, candidate_budget, **_kwargs):
        candidates = state.pop("_triage_queue", [])
        if not candidates:
            return 0
        key = candidate_budget.key_for(candidates[0])
        assert candidate_budget.reserve(key)
        if case in {"checked", "saved", "truncated"}:
            provider_call("writer", "anthropic", {"model": "private model fixture"}, lambda **_: "fixture")
        if case in {"checked", "truncated"}:
            provider_call("critic", "google", {"model": "private model fixture"}, lambda **_: "fixture")
        candidate_budget.settle(key, writer_started=(case != "held"))
        return int(case == "saved")

    monkeypatch.setattr(alerts_mod, "run_gpm_imerg", supply_fixture)
    monkeypatch.setattr(alerts_mod, "_drain_and_write_triage_queue", drain)
    monkeypatch.setattr(
        alerts_mod,
        "_prune_weakest_cycle_drafts",
        lambda bot_state, drafts_before, current_run, drafted, **kwargs: drafted,
    )

    run = {"sources": []}
    alerts_mod.run_alerts(_fresh_state(), current_run=run)

    output = capsys.readouterr().out
    assert f"[alerts] Done. Saved {int(case == 'saved')} drafts." in output
    assert [line for line in output.splitlines() if line.startswith("[alerts] Draft flow:")] == [f"[alerts] Draft flow: {counts}"]
    assert "private editorial fixture" not in output and "private model fixture" not in output
    operation = next(row for row in run["operation_costs"] if row["operation"] == "alerts")
    assert operation["candidate_attempts"]["used"] == int(case in {"checked", "saved", "truncated"})


def test_source_run_gets_drafted_credit_after_drain(monkeypatch):
    """A saved drain survivor credits the originating source run."""
    from src.orchestrator import common

    bot_state = _fresh_state()
    bot_state["drafts"] = []
    bot_state["posted_events"] = []
    current_run = {
        "sources": [
            {
                "source": "coral_dhw",
                "status": "success",
                "observed": 1,
                "promoted": 1,
                "drafted": 0,
            }
        ]
    }
    bot_state["_triage_queue"] = [_candidate(source="coral_dhw")]

    def fake_generate_draft(bundle, state, result_out=None):
        return {
            "text": "Great Barrier Reef bleaching stress reached a notable tier today.",
            "two_bot_metadata": {"writer": "stubbed"},
        }

    def fake_try_two_bot_draft(bundle, state, score, **kwargs):
        from src.two_bot.pipeline import generate_draft

        draft = generate_draft(bundle, state, result_out={})
        if draft is None:
            return False
        return common.save_draft(
            draft["text"],
            state,
            kwargs["legacy_type"],
            kwargs["event_id"],
            score=score,
            review_context=kwargs["review_context"],
        )

    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "0")
    monkeypatch.setattr("src.two_bot.pipeline.generate_draft", fake_generate_draft)
    monkeypatch.setattr(common, "_try_two_bot_draft", fake_try_two_bot_draft)

    drafted = common._drain_and_write_triage_queue(bot_state, current_run)

    assert drafted == 1
    assert current_run["sources"][0]["drafted"] == 1


def test_nws_error_object_records_failure_without_drafting(monkeypatch):
    from unittest.mock import Mock
    from src.data import nws_alerts
    from src.orchestrator.sources import nws_alerts as runner

    response = Mock()
    response.json.return_value = {"status": 503, "detail": "invented private source detail"}
    get = Mock(return_value=response)
    monkeypatch.setattr(nws_alerts, "fetch_with_retry", get)

    def no_candidate(*args, **kwargs):
        raise AssertionError("Malformed collection must never reach scoring or drafting")

    monkeypatch.setattr(runner, "score_severe_weather", no_candidate)
    monkeypatch.setattr(runner, "_enqueue_story_candidate", no_candidate)
    bot_state = _fresh_state()
    drafts, ledger = deepcopy(bot_state["drafts"]), deepcopy(bot_state["publish_ledger"])
    current_run = {"sources": []}
    runner.run_nws_alerts(bot_state, current_run)
    source = current_run["sources"][-1]
    assert source["source"] == "nws_alerts" and source["status"] == "failed"
    assert source["observed"] == source["writer_attempted"] == source["drafted"] == 0
    assert "Invalid NWS alert feature collection" in source["error"]
    assert "invented private source detail" not in source["error"]
    assert bot_state["drafts"] == drafts and bot_state["publish_ledger"] == ledger
    assert get.call_count == 1


def test_nws_source_counts_response_products_before_rare_warning_selection(monkeypatch):
    from unittest.mock import Mock

    from src.data import nws_alerts
    from src.orchestrator.sources import nws_alerts as runner

    ordinary_warning = {"properties": {"event": "Gale Warning"}}
    response = Mock()
    response.json.return_value = {"features": [ordinary_warning, ordinary_warning]}
    get = Mock(return_value=response)
    monkeypatch.setattr(nws_alerts, "fetch_with_retry", get)
    enqueue = Mock()
    monkeypatch.setattr(runner, "_enqueue_story_candidate", enqueue)

    bot_state = _fresh_state()
    current_run = {"sources": []}
    runner.run_nws_alerts(bot_state, current_run)

    row = current_run["sources"][-1]
    assert row["status"] == "success"
    assert row["observed"] == row["promoted"] == 0
    assert row["details"]["nws_alert_admission"] == {"response_features": 2, "adapter_selected": 0}
    assert bot_state["source_health"]["nws_alerts"]["total_observed"] == 0
    enqueue.assert_not_called()
    get.assert_called_once()
