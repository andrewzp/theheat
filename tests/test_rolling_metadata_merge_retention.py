"""Invented rolling metadata through real state merge/persistence; no live I/O."""
from copy import deepcopy
from datetime import UTC, datetime, timedelta, timezone
import json

from freezegun import freeze_time
import pytest

from src import state
from tests import live_content_harness as h

NOW = datetime(2026, 7, 1, 12, tzinfo=UTC)
WINDOWS = [("candidates_log", "date", 7), ("coverage_log", "date", 21), ("news_events", "window_end", 7)]


def row(label, field, value):
    return {"event_id": label, "kind": label, "headline": label, "window_start": "2026-06-01", field: value}


def snapshot():
    value = state._fresh_state()
    for key, field, days in WINDOWS:
        cutoff = (NOW - timedelta(days=days)).date()
        value[key] = [row("expired", field, (cutoff - timedelta(days=1)).isoformat()),
                      row("boundary", field, cutoff.isoformat()), row("current", field, NOW.date().isoformat())]
    value["run_history"] = [{"id": "invented-completed", "mode": "alerts", "status": "success",
                             "started_at": "2026-07-01T11:55:00Z", "ended_at": "2026-07-01T12:00:00Z"}]
    value["drafts"] = [{"id": "invented-pending", "status": "pending", "text": "Invented retained text",
                         "review_context": {"retained": "evidence"}}]
    value["publish_ledger"] = {"held": {"phase": "unknown", "attempt": "invented-no-resend"}}
    value["last_hot10"] = {"keep": ["all", "bytes", 0, False, None]}
    return value


def ids(rows):
    return [r["event_id"] for r in rows]


@pytest.mark.parametrize("key,field,days", WINDOWS)
def test_real_gist_merge_cannot_restore_expired_rows_from_a_stale_snapshot(monkeypatch, key, field, days):
    current = snapshot()
    incoming = deepcopy(current)
    # The existing producer has already pruned its local rolling list.
    incoming[key] = incoming[key][1:]
    transport = h.Transport(gist={"state.json": json.dumps(current)})
    transport.install(monkeypatch.setattr)
    monkeypatch.setenv("THEHEAT_STATE_BACKEND", "gist")
    monkeypatch.setenv("THEHEAT_GIST_WRITE_ROUTE", "legacy")
    monkeypatch.setattr(state, "GIST_ID", h.GIST_ID)
    monkeypatch.setattr(state, "GITHUB_TOKEN", "invented-no-access")
    with freeze_time(NOW):
        assert state.write_state(incoming)
        first = json.loads(transport.gist["state.json"])
        assert ids(first[key]) == ["boundary", "current"]
        stale = deepcopy(current)
        stale[key].append(row("concurrent", field, NOW.date().isoformat()))
        assert state.write_state(json.loads(json.dumps(stale)))
    saved = json.loads(transport.gist["state.json"])
    assert ids(saved[key]) == ["boundary", "current", "concurrent"]
    assert transport.gist_patches == 2 and transport.x_posts == []
    assert saved["publish_ledger"] == current["publish_ledger"]
    assert saved["drafts"] == current["drafts"]
    assert saved["last_hot10"] == current["last_hot10"]
    assert ids(current[key]) == ["expired", "boundary", "current"]


@pytest.mark.parametrize("key,field,days", WINDOWS)
def test_an_empty_completed_cycle_expires_metadata_at_the_existing_inclusive_window(key, field, days):
    value = snapshot()
    state.prune_state(value, NOW)
    assert ids(value[key]) == ["boundary", "current"]
    # A stale merge must apply the same completed-run watermark afterwards.
    with freeze_time(NOW):
        saved = state._prepare_merged_write(snapshot(), value)
    assert ids(saved[key]) == ["boundary", "current"]


@pytest.mark.parametrize("key,field,days", WINDOWS)
def test_unknown_malformed_and_future_dates_are_not_size_trimmed(key, field, days):
    value = snapshot()
    extra = [row("missing", field, None), row("malformed", field, "2026-02-30"),
             row("noncanonical", field, "20260101"), row("future", field, "2099-01-01"),
             row("wrong_type", field, False)]
    value[key] += deepcopy(extra)
    state.prune_state(value, NOW)
    assert value[key][2:] == extra
    assert ids(value[key])[:2] == ["boundary", "current"]


@pytest.mark.parametrize("clock", [None, "broken", "2026-07-01T12:00:00", "2099-01-01T00:00:00Z"])
def test_no_valid_completed_clock_preserves_a_historical_import(clock):
    value = snapshot()
    value["run_history"] = [] if clock is None else [{"id": "unusable", "status": "success",
        "started_at": "2026-07-01T11:55:00Z", "ended_at": clock}]
    with freeze_time(NOW):
        merged = state._prepare_merged_write(value, deepcopy(value))
    for key, _, _ in WINDOWS:
        assert merged[key] == value[key]


def test_historical_restore_uses_its_completion_clock_not_todays_wall_clock():
    value = snapshot()
    with freeze_time(NOW + timedelta(days=90)):
        merged = state._prepare_merged_write(value, deepcopy(value))
    for key, _, _ in WINDOWS:
        assert ids(merged[key]) == ["boundary", "current"]


def test_only_the_three_rolling_namespaces_and_existing_revision_counter_change():
    current = snapshot()
    incoming = deepcopy(current)
    with freeze_time(NOW):
        baseline = state._merge_state(current, incoming)
        saved = state._prepare_merged_write(current, incoming)
    for key in set(saved) | set(baseline):
        if key not in {"candidates_log", "coverage_log", "news_events", "_state_rev"}:
            assert saved[key] == baseline[key], key
    assert saved["_state_rev"] == 1


def test_a_contradictory_or_configuration_only_run_cannot_supply_a_pruning_clock():
    value = snapshot()
    value["run_history"][0]["started_at"] = "2026-07-02T00:00:00Z"
    value["run_history"].append({**snapshot()["run_history"][0], "id": "configuration",
                                  "configuration_only": True})
    with freeze_time(NOW):
        merged = state._prepare_merged_write(value, deepcopy(value))
    for key, _, _ in WINDOWS:
        assert merged[key] == value[key]


@pytest.mark.parametrize(("records_key", "recent_key"), [
    ("snow_daily_swe_gain_records", "snow_recent_by_station"),
    ("precip_daily_records", "precip_recent_by_city"),
])
def test_real_merge_keeps_daily_record_expiry_and_a_concurrent_newer_record(monkeypatch, records_key, recent_key):
    current = snapshot()
    cutoff = NOW.date() - timedelta(days=state.RECENT_RECORD_TTL_DAYS)
    expired_day = (cutoff - timedelta(days=1)).isoformat()
    current[recent_key] = {
        "invented:dormant": [{"date": expired_day, "mm": 20.0}],
        "invented:boundary": [{"date": cutoff.isoformat(), "mm": 20.0}],
        "invented:recovered": [{"date": expired_day, "mm": 20.0}],
        "invented:active": [{"date": "2026-06-28", "mm": 23.0}],
        "invented:future": [{"date": "2099-06-28", "mm": 23.0}],
        "invented:recent-record": [{"date": expired_day, "mm": 20.0}],
        "invented:concurrent-record": [{"date": expired_day, "mm": 20.0}],
    }
    expired_year = {"mm": 80.0, "year": 2015, "date": "2015-06-28"}
    dormant_record = {"mm": 20, "year": 2026, "date": expired_day}
    live_record = {"mm": 23.0, "year": 2026, "date": "2026-06-28"}
    current[records_key] = {
        "invented:dormant:04-01": dormant_record,
        "invented:boundary:06-28": live_record,
        "invented:recovered:06-28": live_record,
        "invented:active:06-28": expired_year,
        "invented:future:06-28": live_record,
        "invented:recent-record:06-28": live_record,
        "invented:recent-record:04-01": dormant_record,
        "invented:concurrent-record:06-28": expired_year,
        "invented:concurrent-record:04-01": dormant_record,
        "invented:opaque:06-28": {"mm": 8, "date": "unknown", "year": 2015},
    }
    incoming = deepcopy(current)
    state.prune_state(incoming, NOW)
    incoming[recent_key]["invented:recovered"] = [{"date": "2026-06-28", "mm": 23.0}]
    incoming[records_key]["invented:active:06-28"] = dict(live_record)
    incoming[records_key]["invented:concurrent-record:06-28"] = dict(live_record)
    transport = h.Transport(gist={"state.json": json.dumps(current)})
    transport.install(monkeypatch.setattr)
    monkeypatch.setenv("THEHEAT_STATE_BACKEND", "gist")
    monkeypatch.setenv("THEHEAT_GIST_WRITE_ROUTE", "legacy")
    monkeypatch.setattr(state, "GIST_ID", h.GIST_ID)
    monkeypatch.setattr(state, "GITHUB_TOKEN", "invented-no-access")
    with freeze_time(NOW):
        assert state.write_state(incoming)
        assert state.write_state(deepcopy(current))  # A stale writer still has both expired rows.
    saved = json.loads(transport.gist["state.json"])
    assert "invented:dormant" not in saved[recent_key]
    assert "invented:dormant:04-01" not in saved[records_key]
    assert saved[recent_key]["invented:boundary"] == current[recent_key]["invented:boundary"]
    assert saved[recent_key]["invented:recovered"][-1]["date"] == "2026-06-28"
    assert saved[records_key]["invented:recovered:06-28"] == live_record
    assert saved[records_key]["invented:active:06-28"] == live_record
    assert saved[records_key]["invented:future:06-28"] == live_record
    for location in ("invented:recent-record", "invented:concurrent-record"):
        assert saved[recent_key][location] == current[recent_key][location]
        assert saved[records_key][f"{location}:04-01"] == dormant_record
        assert saved[records_key][f"{location}:06-28"] == live_record
    assert saved[records_key]["invented:opaque:06-28"] == current[records_key]["invented:opaque:06-28"]
    assert saved["drafts"] == current["drafts"]
    assert saved["publish_ledger"] == current["publish_ledger"]
    assert transport.gist_patches == 2 and transport.x_posts == []


def test_daily_record_recency_requires_a_completed_clock_and_complete_dated_history():
    value = snapshot()
    value["snow_recent_by_station"] = {
        "older": [{"date": "2025-01-01", "mm": 2}],
        "uncertain": [{"date": "2025-01-01", "mm": 2}, {"date": "unresolved", "mm": 2}],
    }
    value["snow_daily_swe_gain_records"] = {
        f"{name}:01-01": {"year": 2025, "date": "2025-01-01", "mm": 2}
        for name in value["snow_recent_by_station"]
    }
    with freeze_time(NOW):
        saved = state._prepare_merged_write(value, deepcopy(value))
        assert set(saved["snow_daily_swe_gain_records"]) == {"uncertain:01-01"}
        value["run_history"] = []
        restored = state._prepare_merged_write(value, deepcopy(value))
    assert restored["snow_daily_swe_gain_records"] == value["snow_daily_swe_gain_records"]
    assert restored["snow_recent_by_station"] == value["snow_recent_by_station"]


def synthesis_snapshot():
    value = snapshot()
    value["run_history"][0]["sources"] = [
        {"source": "synthesis_fire_drought_heat", "status": "success"},
    ]
    rows = [
        {"event_id": "expired", "at": "2026-06-17T11:54:59.999999Z"},
        {"event_id": "boundary", "at": "2026-06-17T07:55:00-04:00"},
        {"event_id": "inside", "at": "2026-06-17T11:55:01Z"},
        {"event_id": "fresh", "at": "2026-06-30T12:00:00Z"},
        {"event_id": "future", "at": "2099-01-01T12:00:00Z"},
        {"event_id": "ambiguous", "at": "2026-05-01T12:00:00"},
        {"event_id": "malformed", "at": "2026-02-30T12:00:00Z"},
        {"event_id": "not_timestamp", "at": False},
    ]
    value["synthesis_components"] = {
        bucket: {"Invented": deepcopy(rows)}
        for bucket in ("fires", "heats", "corals", "sst_anomalies", "unrecognized")
    }
    value["synthesis_components"]["drought_snapshot"] = {
        "updated_at": "2025-01-01T00:00:00Z", "entries": [],
    }
    return value


def test_gist_merge_keeps_synthesis_expiry_without_losing_recent_or_undated_rows(monkeypatch):
    from src.orchestrator.sources import synthesis

    current = synthesis_snapshot()
    incoming = deepcopy(current)
    run = incoming["run_history"][0]
    run["sources"] = []
    monkeypatch.setattr(synthesis.synthesis, "detect_fire_drought_heat", lambda _state: [])
    monkeypatch.setattr(synthesis.synthesis, "detect_marine_compound", lambda *_args, **_kwargs: [])
    with freeze_time(run["started_at"]):
        synthesis.run_synthesis(incoming, run)
    assert [source["status"] for source in run["sources"]] == ["success"]
    for bucket in ("fires", "heats", "corals", "sst_anomalies"):
        assert ids(incoming["synthesis_components"][bucket]["Invented"]) == [
            "boundary", "inside", "fresh", "future", "ambiguous", "malformed", "not_timestamp",
        ]
    transport = h.Transport(gist={"state.json": json.dumps(current)})
    transport.install(monkeypatch.setattr)
    monkeypatch.setenv("THEHEAT_STATE_BACKEND", "gist")
    monkeypatch.setenv("THEHEAT_GIST_WRITE_ROUTE", "legacy")
    monkeypatch.setattr(state, "GIST_ID", h.GIST_ID)
    monkeypatch.setattr(state, "GITHUB_TOKEN", "invented-no-access")
    with freeze_time(NOW):
        assert state.write_state(incoming)
        first = json.loads(transport.gist["state.json"])
        stale = deepcopy(current)
        stale["synthesis_components"]["fires"]["Invented"].append(
            {"event_id": "concurrent", "at": "2026-07-01T11:59:00Z"},
        )
        assert state.write_state(stale)
    saved = json.loads(transport.gist["state.json"])
    for bucket in ("fires", "heats", "corals", "sst_anomalies"):
        expected = incoming["synthesis_components"][bucket]["Invented"]
        assert first["synthesis_components"][bucket]["Invented"] == expected
        assert saved["synthesis_components"][bucket]["Invented"][:len(expected)] == expected
    assert ids(saved["synthesis_components"]["fires"]["Invented"])[-1] == "concurrent"
    for bucket in ("drought_snapshot", "unrecognized"):
        assert saved["synthesis_components"][bucket] == current["synthesis_components"][bucket]
    assert saved["publish_ledger"] == current["publish_ledger"]
    assert saved["drafts"] == current["drafts"]
    assert transport.gist_patches == 2 and transport.x_posts == []


@pytest.mark.parametrize("change", [
    {"mode": "auto_publish_due"}, {"configuration_only": True},
    {"configuration_only": 1}, {"configuration_only": "true"},
    {"collection_paused": True}, {"collection_paused": "true"},
    {"status": "running"}, {"status": "failed"}, {"ended_at": "2099-01-01T00:00:00Z"},
    {"started_at": "2026-07-01T14:00:00Z"},
    {"started_at": "2026-07-01X11:55:00Z"}, {"ended_at": "2026-07-01X12:00:00Z"},
    {"sources": [{"source": "synthesis_fire_drought_heat", "status": "failed"}]},
    {"sources": [{"source": "synthesis_fire_drought_heat", "status": status}
                 for status in ("success", "failed")]},
    {"sources": [{"source": "gpm_imerg", "status": "success"}]},
])
def test_unproven_synthesis_run_cannot_expire_existing_components(change):
    value = synthesis_snapshot()
    value["run_history"][0].update(change)
    with freeze_time(NOW):
        merged = state._prepare_merged_write(value, deepcopy(value))
    assert merged["synthesis_components"] == value["synthesis_components"]


def test_synthesis_selects_only_dated_operational_components_using_the_same_clock():
    value = synthesis_snapshot()
    actual = state.get_synthesis_components(value, kind="fire", region="Invented", since="2026-06-17T11:55:00Z")
    assert ids(actual) == ["boundary", "inside", "fresh", "future"]


@pytest.mark.parametrize("invalid", [True, 123, {"bad": "clock"}, "unresolved"])
def test_unresolved_synthesis_rows_survive_a_same_id_expiry_and_do_not_block_new_evidence(monkeypatch, invalid):
    current = synthesis_snapshot()
    unresolved = {"event_id": "same", "at": invalid}
    expired = {"event_id": "same", "at": "2026-05-01T00:00:00Z"}
    current["synthesis_components"]["fires"]["Invented"] = [unresolved]
    incoming = deepcopy(current)
    incoming["synthesis_components"]["fires"]["Invented"] = [expired]
    transport = h.Transport(gist={"state.json": json.dumps(current)})
    transport.install(monkeypatch.setattr)
    monkeypatch.setenv("THEHEAT_STATE_BACKEND", "gist")
    monkeypatch.setenv("THEHEAT_GIST_WRITE_ROUTE", "legacy")
    monkeypatch.setattr(state, "GIST_ID", h.GIST_ID)
    monkeypatch.setattr(state, "GITHUB_TOKEN", "invented-no-access")
    with freeze_time(NOW):
        assert state.write_state(incoming)
        saved = json.loads(transport.gist["state.json"])
        assert saved["synthesis_components"]["fires"]["Invented"] == [unresolved]
        state.record_synthesis_component(saved, kind="fire", region="Invented", event_id="same",
                                         timestamp="2026-07-01T11:59:00Z")
        assert state.write_state(saved)
        assert state.write_state(current)
    final = json.loads(transport.gist["state.json"])
    rows = final["synthesis_components"]["fires"]["Invented"]
    assert len(rows) == 2 and unresolved in rows
    assert state.get_synthesis_components(final, kind="fire", region="Invented",
                                           since="2026-07-01T00:00:00Z") == [
        {"event_id": "same", "at": "2026-07-01T11:59:00Z"},
    ]
    assert final["drafts"] == current["drafts"]
    assert final["publish_ledger"] == current["publish_ledger"]


@pytest.mark.parametrize("change", [
    {"configuration_only": 1}, {"configuration_only": "true"},
    {"collection_paused": True}, {"collection_paused": "true"},
    {"started_at": "2026-07-01X11:55:00Z"}, {"ended_at": "2026-07-01X12:00:00Z"},
])
def test_ambiguous_run_cannot_expire_saved_weather_history(change):
    current = snapshot()
    current["run_history"][0].update(change)
    current["snow_recent_by_station"] = {"old": [{"date": "2025-01-01", "mm": 2}]}
    current["snow_daily_swe_gain_records"] = {"old:01-01": {"year": 2025, "date": "2025-01-01", "mm": 2}}
    with freeze_time(NOW):
        result = state._prepare_merged_write(current, deepcopy(current))
    assert result["snow_recent_by_station"] == current["snow_recent_by_station"]
    assert result["snow_daily_swe_gain_records"] == current["snow_daily_swe_gain_records"]
    for key, _, _ in WINDOWS:
        assert result[key] == current[key]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("conflict", ["synthesis", "pause"])
def test_conflicting_completed_run_stays_ineligible_after_later_merges(reverse, conflict):
    success = synthesis_snapshot()
    other = deepcopy(success)
    run = other["run_history"][0]
    if conflict == "synthesis":
        run["sources"][0]["status"] = "failed"
    else:
        run["collection_paused"] = True
    current, incoming = (other, success) if reverse else (success, other)
    with freeze_time(NOW):
        saved = state._prepare_merged_write(current, incoming)
        assert saved["run_history"][0]["retention_conflict"] is True
        remerged = state._prepare_merged_write(saved, success)
        assert remerged["run_history"][0]["retention_conflict"] is True
    assert saved["synthesis_components"] == remerged["synthesis_components"] == success["synthesis_components"]
    for key, _, _ in WINDOWS:
        assert saved[key] == remerged[key] == success[key]
    assert saved["drafts"] == remerged["drafts"] == success["drafts"]
    assert saved["publish_ledger"] == remerged["publish_ledger"] == success["publish_ledger"]


def test_earlier_in_progress_run_can_receive_normal_completion_evidence():
    completed = synthesis_snapshot()
    started = deepcopy(completed)
    started["run_history"][0].update(status="in_progress", ended_at=None, sources=[])
    with freeze_time(NOW):
        saved = state._prepare_merged_write(started, completed)
    assert "retention_conflict" not in saved["run_history"][0]
    assert "expired" not in ids(saved["synthesis_components"]["fires"]["Invented"])


@pytest.mark.parametrize("status", ["success", "partial_failure", "failed"])
def test_completed_failed_or_partial_collection_still_maintains_metadata(status):
    value = snapshot()
    value["run_history"][0]["status"] = status
    with freeze_time(NOW):
        merged = state._prepare_merged_write(value, deepcopy(value))
    assert ids(merged["candidates_log"]) == ["boundary", "current"]


@pytest.mark.parametrize("status", ["in_progress", None])
def test_uncompleted_status_conveys_no_maintenance_clock(status):
    value = snapshot()
    value["run_history"][0]["status"] = status
    with freeze_time(NOW):
        merged = state._prepare_merged_write(value, deepcopy(value))
    assert merged["candidates_log"] == value["candidates_log"]


def test_latest_current_completion_wins_over_a_stale_writers_clock():
    current, stale = snapshot(), snapshot()
    stale["run_history"][0].update(id="older", started_at="2026-06-29T11:00:00Z",
                                    ended_at="2026-06-29T12:00:00Z")
    with freeze_time(NOW):
        merged = state._prepare_merged_write(current, stale)
    assert ids(merged["candidates_log"]) == ["boundary", "current"]


def test_supplied_completion_clock_uses_utc_day_across_timezone_boundary():
    value = snapshot()
    local = datetime(2026, 6, 30, 23, 30, tzinfo=timezone(timedelta(hours=-2)))
    state.prune_state(value, local)
    assert ids(value["candidates_log"]) == ["boundary", "current"]


def test_real_empty_finalize_path_expires_metadata_without_a_new_candidate():
    value = snapshot()
    with freeze_time(NOW):
        state.finalize_run(value, {"id": "empty", "mode": "auto_publish_due",
                                  "started_at": "2026-07-01T11:59:59Z", "sources": []})
    for key, _, _ in WINDOWS:
        assert ids(value[key]) == ["boundary", "current"]


def test_stale_draft_guard_still_refuses_before_any_patch(monkeypatch):
    value = snapshot()
    transport = h.Transport(gist={"state.json": json.dumps(value)})
    transport.install(monkeypatch.setattr)
    monkeypatch.setenv("THEHEAT_STATE_BACKEND", "gist")
    monkeypatch.setenv("THEHEAT_GIST_WRITE_ROUTE", "legacy")
    monkeypatch.setattr(state, "GIST_ID", h.GIST_ID)
    monkeypatch.setattr(state, "GITHUB_TOKEN", "invented-no-access")
    stale = {**value["drafts"][0], "text": "Different invented decision"}
    with freeze_time(NOW):
        assert state.write_state(value, expected_draft=stale) is False
    assert transport.gist_patches == 0
    assert json.loads(transport.gist["state.json"]) == value


@pytest.mark.parametrize("day,expired", [(1, set()), (8, set()),
    (9, {"candidates_log", "news_events"}), (22, {"candidates_log", "news_events"})])
def test_minimum_calendar_dates_preserve_the_full_inclusive_windows(day, expired):
    value = snapshot()
    value["run_history"][0].update(started_at=f"0001-01-{day:02}T00:00:00Z",
                                    ended_at=f"0001-01-{day:02}T12:00:00Z")
    for key, field, _ in WINDOWS:
        value[key] = [{**row("earliest", field, "0001-01-01"), "window_start": "0001-01-01"}]
    with freeze_time(NOW):
        merged = state._prepare_merged_write(value, deepcopy(value))
    for key, _, _ in WINDOWS:
        assert merged[key] == ([] if key in expired else value[key])


def test_minimum_date_archive_persists_through_real_gist_write_without_overflow(monkeypatch):
    value = snapshot()
    value["run_history"][0].update(started_at="0001-01-01T00:00:00Z", ended_at="0001-01-01T12:00:00Z")
    transport = h.Transport(gist={"state.json": json.dumps(value)})
    transport.install(monkeypatch.setattr)
    monkeypatch.setenv("THEHEAT_STATE_BACKEND", "gist")
    monkeypatch.setenv("THEHEAT_GIST_WRITE_ROUTE", "legacy")
    monkeypatch.setattr(state, "GIST_ID", h.GIST_ID)
    monkeypatch.setattr(state, "GITHUB_TOKEN", "invented-no-access")
    with freeze_time(NOW):
        assert state.write_state(value)
    assert transport.gist_patches == 1
    saved = json.loads(transport.gist["state.json"])
    for key, _, _ in WINDOWS:
        assert saved[key] == value[key]
