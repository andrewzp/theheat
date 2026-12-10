"""Invented NASA-shaped bytes through the real rainfall collector and queue.

No live weather, model or platform access. The first counterexample also runs
unchanged against the accepted base: the peak is outside its city sampling list.
"""
from copy import deepcopy
from datetime import timedelta
from importlib import import_module
import io
import json

from freezegun import freeze_time
import h5py
import numpy as np
import pytest

from src.data import rainfall_observed
from src.data import gpm_imerg as gpm
from src.orchestrator.sources import gpm_imerg as source
from tests import live_content_harness as h
from tests.test_rainfall_observed_report import NOW, enabled  # noqa: F401

PEAK_LON, PEAK_LAT = -50.05, -10.05  # Invented cell inside Brazil; not a city lookup.
COPY = ("Brazil: 190.5 mm of water-equivalent precipitation in 24 hours on 15 Nov "
        "in one grid cell, NASA satellites estimate.")


def nasa_frame(*, amount=190.5, count=48, now=NOW):
    buffer = io.BytesIO()
    shape = (1, gpm.LON_CELLS, gpm.LAT_CELLS)
    with h5py.File(buffer, "w") as handle:
        values = handle.create_dataset("precipitation", shape=shape, dtype="f4", fillvalue=0,
                                       chunks=(1, 100, 100), compression="gzip")
        values.attrs["units"] = "mm/day"
        counts = handle.create_dataset("precipitation_cnt", shape=shape, dtype="i1", fillvalue=48,
                                       chunks=(1, 100, 100), compression="gzip")
        point = (0, gpm._lon_index(PEAK_LON), gpm._lat_index(PEAK_LAT))
        values[point], counts[point] = amount, count
        longitude = handle.create_dataset("lon", data=(-179.95 + np.arange(gpm.LON_CELLS) * .1).astype("f4"))
        latitude = handle.create_dataset("lat", data=(-89.95 + np.arange(gpm.LAT_CELLS) * .1).astype("f4"))
        longitude.attrs["units"], latitude.attrs["units"] = "degrees_east", "degrees_north"
        day = now.replace(hour=0) - timedelta(days=1)
        time = handle.create_dataset("time", data=[day.timestamp()])
        time.attrs["units"] = "seconds since 1970-01-01 00:00:00 UTC"
        time.attrs["calendar"] = "gregorian"
    return buffer.getvalue()


class GridTransport(h.Transport):
    def __init__(self, payload):
        super().__init__()
        self.payload = payload
        self.nasa_calls = []
        self.on_request = None
        self.failure = None

    def send(self, _adapter, request, **_options):
        if request.url.startswith(gpm.DATAPOOL_BASE):
            assert request.method == "GET"
            self.nasa_calls.append(request.url)
            if self.on_request:
                self.on_request(len(self.nasa_calls))
            if self.failure:
                return h._reply(request, self.failure, b"invented unavailable NASA frame")
            return h._reply(request, 200, self.payload)
        return super().send(_adapter, request, **_options)


@pytest.fixture
def grid_world(enabled, fresh_state):  # noqa: F811
    enabled.setenv("EARTHDATA_TOKEN", "invented-no-access")
    enabled.setenv("THEHEAT_GPM_SOURCE", "datapool")
    transport = GridTransport(nasa_frame())
    transport.install(enabled.setattr)
    paris = next(r for r in gpm.load_cities() if r["city"] == "Paris" and r["country"] == "France")
    run = {"id": "invented-grid-discovery", "mode": "alerts", "started_at": NOW.isoformat(), "sources": []}
    return transport, fresh_state, run, [paris]


def test_actual_collector_discovers_qualified_cell_outside_supplied_city_list(grid_world):
    transport, state, run, cities = grid_world
    original = deepcopy(cities)
    with freeze_time(NOW):
        source.run_gpm_imerg(state, run, cities)
    assert cities == original
    assert len(transport.nasa_calls) == 1, "discovery must share the existing daily download"
    candidates = state.get("_triage_queue", [])
    assert len(candidates) == 1, "the unmonitored inland peak must enter the actual ordinary queue"
    candidate = candidates[0]
    assert candidate.bundle.country == "BR"
    assert candidate.bundle.headline_metric["value"] == 190.5
    assert "Paris" not in candidate.bundle.where


@pytest.mark.parametrize(("first_leg", "second_leg", "hold"), [
    ("refused", "refused", rainfall_observed.CURRENT_SOURCE_ACCESS_REFUSED),
    ("missing", "refused", rainfall_observed.CURRENT_SOURCE_UNAVAILABLE),
    ("refused", "timeout", rainfall_observed.CURRENT_SOURCE_UNAVAILABLE),
    ("refused", "available", None),
    ("refused", "changed", "rainfall_current_source_changed"),
    ("incomplete", "refused", "rainfall_grid_dataset_invalid"),
    ("incomplete", "available", None),
])
def test_grid_reread_distinguishes_access_from_other_outcomes(
    grid_world, monkeypatch, first_leg, second_leg, hold,
):
    transport, state, run, cities = grid_world
    with freeze_time(NOW):
        source.run_gpm_imerg(state, run, cities)
    [candidate] = state["_triage_queue"]
    frame = transport.payload
    changed_frame = nasa_frame(amount=190.6)
    buffer = io.BytesIO(frame)
    with h5py.File(buffer, "r+") as handle:
        del handle["precipitation_cnt"]
    incomplete_frame = buffer.getvalue()
    monkeypatch.setenv("THEHEAT_GPM_SOURCE", "s3")
    calls = []

    def fetch(leg, *, target_date, product, token):
        calls.append((leg, target_date, product, token))
        outcome = first_leg if leg == "s3" else second_leg
        if outcome == "refused":
            raise gpm._GridTransient("invented refusal", diagnostic="http_access_refused")
        if outcome == "timeout":
            raise gpm._GridTransient("invented timeout")
        if outcome == "missing":
            raise gpm._GridNotFound("invented missing frame")
        if outcome == "incomplete":
            return incomplete_frame
        return changed_frame if outcome == "changed" else frame

    monkeypatch.setattr(gpm, "_fetch_grid_bytes", fetch)
    with freeze_time(NOW):
        assert rainfall_observed.current_bundle_hold(candidate.bundle, live=True, now=NOW) == hold
    assert calls == [(leg, NOW.date() - timedelta(days=1), "late", "invented-no-access")
                     for leg in ("s3", "datapool")]
    assert len(transport.nasa_calls) == 1


@pytest.fixture
def ordinary_grid_world(grid_world, monkeypatch):
    from src.voice import safety

    transport, state, run, cities = grid_world
    for key, value in {**h.MODEL_ENV, "THEHEAT_AUTOMATIC_SELECTION_ONLY": "0",
                       "GITHUB_EVENT_NAME": "schedule", "GITHUB_REF": "refs/heads/main"}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(safety, "GEMINI_API_KEY", h.INVENTED_TOKEN)
    monkeypatch.setattr(safety, "_SAFETY_CACHE", type(safety._SAFETY_CACHE)())
    models = h.ModelScript(copy=COPY)
    models.install(monkeypatch.setattr)
    module = import_module("src.orchestrator.run_alerts")
    for name in vars(module):
        if name.startswith("run_") and name not in {"run_alerts", "run_gpm_imerg", "run_stage1_then_synthesis"}:
            monkeypatch.setattr(module, name, lambda *a, **kw: None)
    monkeypatch.setattr(module, "_process_cyclone_source", lambda *a, **kw: None)
    monkeypatch.setattr(module.open_meteo, "load_cities", lambda: cities)
    return transport, state, run, models, module


def collect(world, *, now=NOW):
    _transport, state, run, _models, module = world
    with freeze_time(now, tick=True):
        return module.run_alerts(state, run)


def send(monkeypatch, world, at=NOW + timedelta(minutes=2)):
    from src.orchestrator import posting
    from src.posting import twitter

    transport, state, _run, _models, _module = world
    transport.gist = {"state.json": json.dumps(state)}
    monkeypatch.setattr("src.state.GIST_ID", h.GIST_ID)
    monkeypatch.setattr("src.state.GITHUB_TOKEN", h.INVENTED_TOKEN)
    for key in ("API_KEY", "API_SECRET", "ACCESS_TOKEN", "ACCESS_SECRET"):
        monkeypatch.setattr(twitter, key, h.INVENTED_TOKEN)
    with freeze_time(at, tick=True):
        posting.process_due_drafts(state, {"sources": []})


@pytest.mark.parametrize("concurrent", [False, True])
@pytest.mark.parametrize("triage", [False, True])
def test_actual_grid_through_real_writer_checks_save_and_fixture_x(monkeypatch, ordinary_grid_world, concurrent, triage):
    transport, state, run, models, _module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if concurrent else "0")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1" if triage else "0")
    assert collect(ordinary_grid_world) is state
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    request = next(request for stage, request in models.requests if stage == "writer")
    actual_prompt = json.dumps(request["messages"])
    assert "Explicitly say 'one grid cell' within the supplied map region." in actual_prompt
    assert "Do not invent a nearby city or imply a region-wide total." in actual_prompt
    assert "Use 'near' before the place" not in actual_prompt
    assert "For this named-place report" not in actual_prompt
    assert "in 24 hours on <source_date_utc> UTC" in actual_prompt
    assert "use the source_date_utc value in current_facts" in actual_prompt
    assert "The when and accumulation_end values mark midnight after that day" in actual_prompt
    assert "Leave that next-day date out of the copy" in actual_prompt
    reference_line = next(line for line in request["messages"][0]["content"].splitlines()
                          if line.startswith("observed_rainfall_compact_reference: "))
    reference = json.loads(reference_line.split(": ", 1)[1])
    assert "over one grid cell in Brazil in 24 hours on 15 Nov UTC" in reference["body"]
    assert reference["body_scalars"] == len(reference["body"])
    assert len(reference["body"] + "\n" + gpm_public_url()) <= 200
    [draft] = state["drafts"]
    assert draft["text"] == COPY + "\n" + gpm_public_url()
    assert len(draft["text"]) <= 200
    assert draft["approval_binding"]["mode"] == "auto" and draft["review_binding"]["kind"] == "model"
    assert len(transport.nasa_calls) == 3  # Existing collection, prewriter and preadmission boundaries.
    row = next(row for row in run["sources"] if row["source"] == "gpm_imerg")
    assert row["details"]["rainfall_grid_discovery"]["diagnostics"]["qualifying_tiles"] == 1
    send(monkeypatch, ordinary_grid_world)
    assert draft["status"] == "posted" and draft["tweet_id"] == "invented-x-1"
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    send(monkeypatch, ordinary_grid_world, at=NOW + timedelta(minutes=4))
    assert transport.x_posts == [draft["text"]]


@pytest.mark.parametrize("over_budget", [False, True])
def test_writer_reply_from_a_request_with_a_fitting_reference(monkeypatch, ordinary_grid_world, over_budget):
    from src.editorial.automatic_text import OVER_CAP

    transport, state, _, models, _ = ordinary_grid_world
    writer_reply = models.writer_json

    def reply(request):
        line = next(line for line in request["messages"][0]["content"].splitlines()
                    if line.startswith("observed_rainfall_compact_reference: "))
        reference = json.loads(line.split(": ", 1)[1])
        if over_budget:
            models.copy = COPY.replace(
                "190.5 mm", "190.5 mm (about 7.5 inches)",
            ).replace(
                "in one grid cell", "over the entirety of one satellite 0.1-degree grid cell",
            ).removesuffix(".") + ", not a gauge measurement."
        else:
            models.copy = reference["body"]
        return writer_reply(request)

    monkeypatch.setattr(models, "writer_json", reply)
    assert collect(ordinary_grid_world) is state
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    [draft] = state["drafts"]
    expected = models.copy + "\n" + gpm_public_url()
    assert draft["text"] == expected
    assert (len(expected) > 200) == over_budget
    assert draft.get("automatic_text_hold") == (OVER_CAP if over_budget else None)
    assert ("auto_approve_at" in draft) != over_budget
    send(monkeypatch, ordinary_grid_world)
    assert transport.x_posts == ([] if over_budget else [expected])


def gpm_public_url():
    from src.data.rainfall_observed import SOURCE_URL
    return SOURCE_URL


@pytest.mark.parametrize(("selected_source", "stage"), [("water_levels", "fact_check"), ("gpm_imerg", "critic")])
def test_selected_refusal_survives_merging_the_next_suppression(
    monkeypatch, ordinary_grid_world, capsys, selected_source, stage,
):
    from dataclasses import replace
    from datetime import datetime

    from src.orchestrator.suppression import _record_downstream_suppression
    from src.state import MAX_SUPPRESSIONS, _merge_state
    from tests.test_triage import _candidate

    transport, state, run, models, module = ordinary_grid_world
    coastal_peer(monkeypatch, ordinary_grid_world)
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_POST_COLLECTION_SENDER": "1",
        "THEHEAT_CONCURRENT_SOURCES": "0",
        "GITHUB_ACTOR": "github-actions[bot]", "GITHUB_TRIGGERING_ACTOR": "github-actions[bot]",
        "GITHUB_REPOSITORY": "andrewzp/theheat", "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_WORKFLOW_REF": "andrewzp/theheat/.github/workflows/bot.yml@refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)
    critic_reason = "weak_signal: invented private explanation"
    if stage == "critic":
        models.critic.update(verdict="KILL", kill_reason=critic_reason)
    else:
        models.fact_passed = False

    def wide_slate(*args, **kwargs):
        source.run_gpm_imerg(*args, **kwargs)
        queue = state["_triage_queue"]
        index = next(i for i, row in enumerate(queue) if row.source == selected_source)
        selected = queue[index]
        queue[index] = replace(selected, score=replace(selected.score, total=100))
        # Below the real source candidates. These touch ranking only and make
        # no provider requests. Their timestamps remain in the ordinary window.
        for i in range(MAX_SUPPRESSIONS):
            row = _candidate(signal_kind="co2_milestone", total=61, source="co2",
                event_id=f"invented-slate-{i}", created_at=NOW.isoformat())
            row.bundle.when = NOW.isoformat()
            queue.append(replace(row, tweet_date=NOW.date().isoformat()))

    monkeypatch.setattr(module, "run_gpm_imerg", wide_slate)
    collect(ordinary_grid_world)

    check_stages = ["writer", "safety", "fact_check"]
    if stage == "critic":
        check_stages.append("critic")
    assert models.stages() == check_stages
    assert not state["drafts"] and not transport.x_posts and transport.gist_patches == 0
    suppressions = state["suppressions"]
    assert len(suppressions) == MAX_SUPPRESSIONS
    [refusal] = [row for row in suppressions if row["stage"] == stage]
    assert refusal["source"] == selected_source and refusal["run_id"] == run["id"]
    assert refusal["rejected_candidate"]["status"] == "retained"
    if stage == "critic":
        verdict = refusal["rejected_candidate"]["verdict"]
        assert verdict["kill_reason"] == critic_reason
        assert "response_sha256=" in verdict["response_diagnostic"]
        logs = capsys.readouterr().out
        assert "rejection_kind=weak_signal" in logs
        assert critic_reason not in logs
    else:
        assert len(refusal["model_diagnostics"]) == 1
    assert all(row["stage"] in {"triage_cap", stage} for row in suppressions)

    next_state = deepcopy(state)
    next_state["suppressions"] = []
    after_collection = max(datetime.fromisoformat(row["ts"]) for row in suppressions) + timedelta(seconds=1)
    with freeze_time(after_collection):
        _record_downstream_suppression(bot_state=next_state, source="co2", run_id="invented-next-run",
            event_id="invented-next-event", score=None, kill_stage="duplicate_draft",
            kill_reason="invented next observation", summary=None)
    merged = _merge_state(state, next_state)["suppressions"]
    assert len(merged) == MAX_SUPPRESSIONS
    assert merged[-1]["event_id"] == "invented-next-event"
    assert refusal in merged


def coastal_peer(monkeypatch, world):
    from src.data import water_levels
    from src.orchestrator.sources.co_ops import run_water_levels
    from tests.test_coastal_observed_automatic import STATION, Transport as CoastalTransport

    transport, _state, _run, models, module = world
    monkeypatch.setattr(water_levels, "STATIONS", [STATION])
    monkeypatch.setattr(module, "run_water_levels", run_water_levels)
    coastal = CoastalTransport()
    for report in (coastal.observed["data"], coastal.predicted["predictions"]):
        for row in report:
            row["t"] = row["t"].replace("2026-11-13 07:", "2026-11-16 16:")
    grid_send = transport.send

    def send_fixture(adapter, request, **options):
        callback = coastal.send if request.url.startswith(water_levels.COOPS_URL) else grid_send
        return callback(adapter, request, **options)

    monkeypatch.setattr(transport, "send", send_fixture)
    models.copies["coastal_observed_report"] = (
        "Invented Gauge stood 2.1 m above the predicted tide at 16:24 UTC on 16 Nov, NOAA’s preliminary reading shows."
    )
    return coastal


@pytest.mark.parametrize(("refusal_at", "workflow"), [
    (None, "schedule"), (2, "schedule"), (3, "schedule"), (2, "recovery"), (2, "operator"),
    (2, "rerun"), (2, "wide-slate"), (2, "incomplete-frame"), (2, "unreadable-frame"),
    (2, "late-duplicate"), (2, "late-unknown"), (2, "late-not-sent"),
], ids=["healthy", "before-writer", "after-checks", "verified-recovery", "operator", "rerun", "wide-slate",
        "incomplete-frame", "unreadable-frame", "late-duplicate", "late-unknown", "late-not-sent"])
def test_ordinary_grid_outage_leaves_only_the_unused_writer_slot_for_another_source(
    monkeypatch, ordinary_grid_world, refusal_at, workflow,
):
    from src.orchestrator.sources.co_ops import run_water_levels

    transport, state, run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_FUNNEL_TELEMETRY", "1")
    dispatch = workflow in {"recovery", "operator"}
    for key, value in {
        "GITHUB_EVENT_NAME": "workflow_dispatch" if dispatch else "schedule",
        "GITHUB_ACTOR": "github-actions[bot]", "GITHUB_TRIGGERING_ACTOR": "github-actions[bot]",
        "GITHUB_REPOSITORY": "andrewzp/theheat",
        "GITHUB_WORKFLOW_REF": "andrewzp/theheat/.github/workflows/bot.yml@refs/heads/main",
        "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2" if workflow == "rerun" else "1",
        "THEHEAT_AUTOMATIC_SELECTION_ONLY": "1" if dispatch else "0", "THEHEAT_POST_COLLECTION_SENDER": "1",
        "THEHEAT_VERIFIED_AUTOMATIC_CATCHUP": "true" if workflow == "recovery" else "false",
    }.items():
        monkeypatch.setenv(key, value)
    coastal = coastal_peer(monkeypatch, ordinary_grid_world)
    peer_events = []
    if workflow.startswith("late-"):
        def collect_peer(*args, **kwargs):
            run_water_levels(*args, **kwargs)
            peer_events.extend(row.event_id for row in state["_triage_queue"] if row.source == "water_levels")

        monkeypatch.setattr(module, "run_water_levels", collect_peer)
    if workflow == "wide-slate":
        from dataclasses import replace
        from src.state import MAX_SUPPRESSIONS

        def fill_slate(*args, **kwargs):
            run_water_levels(*args, **kwargs)
            queue = state["_triage_queue"]
            [candidate] = [row for row in queue if row.source == "water_levels"]
            # These invented rows exercise retention, never the paid writer.
            queue.extend(replace(candidate, event_id=f"invented-coastal-cap-{i}")
                         for i in range(MAX_SUPPRESSIONS))

        monkeypatch.setattr(module, "run_water_levels", fill_slate)
    frame_holds = {"incomplete-frame": "rainfall_grid_dataset_invalid",
                   "unreadable-frame": "rainfall_grid_frame_unqualified"}
    if workflow in frame_holds:
        if workflow == "incomplete-frame":
            buffer = io.BytesIO(transport.payload)
            with h5py.File(buffer, "r+") as handle:
                del handle["precipitation_cnt"]
            revised = buffer.getvalue()
        else:
            revised = b"Invented HTTP 200 body without a readable grid"
        transport.on_request = lambda count: setattr(transport, "payload", revised) if count == refusal_at else None
    else:
        def fail_selected_reread(count):
            if count == refusal_at:
                transport.failure = 401
                if workflow.startswith("late-"):
                    assert len(peer_events) == 1
                    if workflow == "late-duplicate":
                        state["posted_events"].append(peer_events[0])
                    else:
                        phase = "unknown" if workflow == "late-unknown" else "not_sent"
                        state["publish_ledger"][peer_events[0]] = {"phase": phase}

        transport.on_request = fail_selected_reread
    collect(ordinary_grid_world)

    gpm_row = next(row for row in run["sources"] if row["source"] == "gpm_imerg")
    coastal_row = next(row for row in run["sources"] if row["source"] == "water_levels")
    assert gpm_row["promoted"] == coastal_row["promoted"] == 1
    if workflow in frame_holds:
        assert models.stages() == [] and state["drafts"] == [] and transport.x_posts == []
        assert gpm_row["writer_attempted"] == coastal_row["writer_attempted"] == 0
        [hold] = [row for row in state["suppressions"] if row["source"] == "gpm_imerg"]
        assert hold["stage"] == "rainfall_source" and hold["reasons"] == [frame_holds[workflow]]
        assert len(transport.nasa_calls) == 2
        return
    if refusal_at == 2:
        [hold] = [row for row in state["suppressions"] if row["stage"] == "rainfall_source"]
        assert hold["reasons"][0] == "rainfall_current_source_access_refused"
        assert len(transport.nasa_calls) == 2
    assert transport.x_posts == [] and transport.gist_patches == 0
    if workflow.startswith("late-"):
        assert models.stages() == [] and state["drafts"] == []
        assert gpm_row["writer_attempted"] == coastal_row["writer_attempted"] == 0
        assert len(coastal.coastal_calls) == 4  # The now-duplicate peer was only nominated.
        [peer_hold] = [row for row in state["suppressions"] if row["source"] == "water_levels"]
        stage = "duplicate_posted" if workflow == "late-duplicate" else "publication_history"
        assert peer_hold["stage"] == stage
        return
    if workflow in {"operator", "rerun"}:
        assert models.stages() == [] and state["drafts"] == []
        assert gpm_row["writer_attempted"] == coastal_row["writer_attempted"] == 0
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    assert gpm_row["writer_attempted"] + coastal_row["writer_attempted"] == 1
    if refusal_at == 2:
        [draft] = state["drafts"]
        assert draft["type"] == "coastal_observed_report" and draft["approval_binding"]["mode"] == "auto"
        assert coastal_row["writer_attempted"] == coastal_row["drafted"] == 1
        assert gpm_row["writer_attempted"] == gpm_row["drafted"] == 0
        assert [row["stage"] for row in state["suppressions"] if row["source"] == "gpm_imerg"] == ["rainfall_source"]
        assert not [row for row in state["suppressions"] if row["source"] == "water_levels" and row["stage"] == "triage_cap"]
        send(monkeypatch, ordinary_grid_world)
        assert draft["status"] == "posted" and draft["tweet_id"] == "invented-x-1"
        assert transport.x_posts == [draft["text"]]
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    elif refusal_at == 3:
        assert state["drafts"] == []
        assert coastal_row["writer_attempted"] == coastal_row["drafted"] == 0
    else:
        [draft] = state["drafts"]
        assert draft["type"] == "satellite_precipitation_report"
        assert coastal_row["writer_attempted"] == coastal_row["drafted"] == 0


@pytest.mark.parametrize("timing", [
    "before-writer", "rate-limited", "after-checks", "changed", "wrong-station", "flagged",
    "missing", "rerun", "both-down",
])
def test_coastal_reread_outage_can_leave_the_unused_slot_for_rain(
    monkeypatch, ordinary_grid_world, timing,
):
    from dataclasses import replace

    transport, state, run, models, module = ordinary_grid_world
    coastal = coastal_peer(monkeypatch, ordinary_grid_world)
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_POST_COLLECTION_SENDER": "1",
        "GITHUB_ACTOR": "github-actions[bot]", "GITHUB_TRIGGERING_ACTOR": "github-actions[bot]",
        "GITHUB_REPOSITORY": "andrewzp/theheat", "GITHUB_RUN_ID": "123",
        "GITHUB_WORKFLOW_REF": "andrewzp/theheat/.github/workflows/bot.yml@refs/heads/main",
        "GITHUB_RUN_ATTEMPT": "2" if timing == "rerun" else "1",
    }.items():
        monkeypatch.setenv(key, value)
    original = module.run_water_levels

    def collect_first_choice(*args, **kwargs):
        original(*args, **kwargs)
        queue = state["_triage_queue"]
        index = next(i for i, entry in enumerate(queue) if entry.source == "water_levels")
        candidate = queue[index]
        queue[index] = replace(candidate, score=replace(candidate.score, total=100))

    monkeypatch.setattr(module, "run_water_levels", collect_first_choice)
    fail_at = 7 if timing == "after-checks" else 5

    def reread():
        if len(coastal.coastal_calls) == fail_at:
            if timing == "changed":
                coastal.observed["data"][-1]["v"] = "3.2"
            elif timing == "wrong-station":
                coastal.observed["metadata"]["id"] = "invented-other-gauge"
            elif timing == "flagged":
                coastal.observed["data"][-1]["f"] = "0,1,0,0"
            else:
                coastal.failure = {"rate-limited": 429, "missing": 404}.get(timing, 503)

    coastal.before_reply = reread
    if timing == "both-down":
        transport.on_request = lambda count: setattr(transport, "failure", 401) if count == 2 else None
    collect(ordinary_grid_world)
    sources = {row["source"]: row for row in run["sources"]}
    coastal_row, rainfall = sources["water_levels"], sources["gpm_imerg"]
    assert coastal_row["promoted"] == rainfall["promoted"] == 1
    assert not transport.x_posts
    if timing in {"before-writer", "rate-limited"}:
        assert coastal_row["writer_attempted"] == coastal_row["drafted"] == 0
        assert rainfall["writer_attempted"] == rainfall["drafted"] == 1
        assert models.stages() == ["writer", "safety", "fact_check", "critic"]
        [draft] = state["drafts"]
        assert draft["type"] == "satellite_precipitation_report"
        send(monkeypatch, ordinary_grid_world)
        assert draft["status"] == "posted" and transport.x_posts == [draft["text"]]
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    else:
        assert not state["drafts"] and rainfall["writer_attempted"] == 0
        assert coastal_row["writer_attempted"] == int(timing == "after-checks")
        assert len(transport.nasa_calls) == (2 if timing == "both-down" else 1)


@pytest.mark.parametrize("boundary", [
    "before_writer", "before_admission", "prepare_writer", "schedule_draft", "rerun",
    "expired_writer", "expired_admission", "expired_schedule",
    "spacing_confirmed", "spacing_possible_create", "spacing_rerun",
])
def test_review_window_crossing_does_not_waste_or_rebuy_writer_slot(
    monkeypatch, ordinary_grid_world, boundary,
):
    transport, state, run, models, module = ordinary_grid_world
    spacing_hold = boundary.startswith("spacing_")
    for key, value in {
        "THEHEAT_CONCURRENT_SOURCES": "0", "THEHEAT_TRIAGE_ENABLED": "1",
        "THEHEAT_MIN_TWEET_SPACING_MIN": "120",
        "THEHEAT_POST_COLLECTION_SENDER": "1", "GITHUB_ACTOR": "github-actions[bot]",
        "GITHUB_TRIGGERING_ACTOR": "github-actions[bot]", "GITHUB_REPOSITORY": "andrewzp/theheat",
        "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2" if boundary.endswith("rerun") else "1",
        "GITHUB_WORKFLOW_REF": "andrewzp/theheat/.github/workflows/bot.yml@refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)

    coastal = coastal_peer(monkeypatch, ordinary_grid_world)
    models.copies["coastal_observed_report"] = models.copies["coastal_observed_report"].replace(
        "16:24 UTC on 16 Nov", "11:24 UTC on 17 Nov"
    )
    for report in (coastal.observed["data"], coastal.predicted["predictions"]):
        for row in report:
            row["t"] = row["t"].replace("2026-11-16 16:", "2026-11-17 11:")
    expiry = NOW.replace(hour=0) + rainfall_observed.MAX_AGE
    before_request = expiry - timedelta(minutes=2)
    expired = boundary.startswith("expired_")
    during_request = expiry + timedelta(seconds=1 if expired else -30)
    before_writer = spacing_hold or boundary in {"before_writer", "prepare_writer", "rerun", "expired_writer"}
    cross_on_request = 2 if before_writer else 3
    run["started_at"] = before_request.isoformat()
    with freeze_time(before_request) as time:
        def move_during_read(count):
            if spacing_hold and count == cross_on_request:
                at = (expiry - timedelta(hours=2) + timedelta(seconds=1)).isoformat()
                possible = {"phase": "unknown", "at": at, "delivery_outcome": {"stage": "create"}}
                confirmed = {"phase": "confirmed", "tweet_id": "12345", "confirmed_at": at}
                state["publish_ledger"]["invented-earlier-delivery"] = (
                    possible if boundary == "spacing_possible_create" else confirmed
                )
            if boundary in {"before_writer", "before_admission", "rerun", "expired_writer", "expired_admission"} and count == cross_on_request:
                time.move_to(during_request)

        if boundary == "prepare_writer":
            from src.two_bot import memory
            original = memory.build_memory_slice

            def prepare_memory(state, bundle):
                if bundle.signal_kind == rainfall_observed.KIND and len(transport.nasa_calls) == 2:
                    time.move_to(during_request)
                return original(state, bundle)

            monkeypatch.setattr(memory, "build_memory_slice", prepare_memory)
        elif boundary in {"schedule_draft", "expired_schedule"}:
            from src.editorial import draft_admission
            original_admission = draft_admission.plan_draft_admission

            def plan_after_delay(*args, **kwargs):
                time.move_to(during_request)
                return original_admission(*args, **kwargs)

            monkeypatch.setattr(draft_admission, "plan_draft_admission", plan_after_delay)

        transport.on_request = move_during_read
        assert module.run_alerts(state, run) is state

    rows = {row["source"]: row for row in run["sources"]}
    assert rows["gpm_imerg"]["promoted"] == rows["water_levels"]["promoted"] == 1
    no_writer = boundary.endswith("rerun") or boundary == "expired_writer"
    assert models.stages() == ([] if no_writer else ["writer", "safety", "fact_check", "critic"])
    assert len(transport.nasa_calls) == cross_on_request
    assert transport.x_posts == [] and transport.gist_patches == 0
    assert rows["gpm_imerg"]["drafted"] == 0
    stage = "rainfall_source" if before_writer else "rainfall_save_source"
    [hold] = [row for row in state["suppressions"] if row["stage"] == stage]
    reason = "rainfall_completed_window_expired" if expired else "rainfall_source_insufficient_window"
    if spacing_hold:
        reason = "rainfall_spacing_exceeds_source_window"
    assert hold["run_id"] == run["id"] and hold["reasons"] == [reason]
    if no_writer:
        assert rows["gpm_imerg"]["writer_attempted"] == rows["water_levels"]["writer_attempted"] == 0
        assert state["drafts"] == []
    elif before_writer:
        assert rows["gpm_imerg"]["writer_attempted"] == 0
        assert rows["water_levels"]["writer_attempted"] == rows["water_levels"]["drafted"] == 1
        [draft] = state["drafts"]
        assert draft["type"] == "coastal_observed_report"
        send(monkeypatch, ordinary_grid_world, at=during_request + timedelta(minutes=2))
        assert draft["status"] == "posted" and transport.x_posts == [draft["text"]]
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    else:
        assert rows["gpm_imerg"]["writer_attempted"] == 1
        assert rows["water_levels"]["writer_attempted"] == rows["water_levels"]["drafted"] == 0
        assert state["drafts"] == []


@pytest.mark.parametrize("boundary", ["primary_reread", "alternate_ranking", "alternate_context", "annual_cap_during_reread"])
def test_rainfall_alternate_rechecks_at_reservation(monkeypatch, ordinary_grid_world, boundary):
    from dataclasses import replace
    from src.orchestrator import triage

    transport, state, run, models, module = ordinary_grid_world
    for key, value in {
        "THEHEAT_CONCURRENT_SOURCES": "0", "THEHEAT_TRIAGE_ENABLED": "1",
        "THEHEAT_POST_COLLECTION_SENDER": "1", "GITHUB_ACTOR": "github-actions[bot]",
        "GITHUB_TRIGGERING_ACTOR": "github-actions[bot]", "GITHUB_REPOSITORY": "andrewzp/theheat",
        "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_WORKFLOW_REF": "andrewzp/theheat/.github/workflows/bot.yml@refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)
    coastal = coastal_peer(monkeypatch, ordinary_grid_world)
    for report in (coastal.observed["data"], coastal.predicted["predictions"]):
        for row in report:
            row["t"] = row["t"].replace("2026-11-16 16:", "2026-11-17 11:")
    original = module.run_water_levels

    def collect_first_choice(*args, **kwargs):
        original(*args, **kwargs)
        queue = state["_triage_queue"]
        index = next(i for i, row in enumerate(queue) if row.source == "water_levels")
        row = queue[index]
        queue[index] = replace(row, score=replace(row.score, total=100))

    monkeypatch.setattr(module, "run_water_levels", collect_first_choice)
    annual_cap_reached = False
    if boundary == "annual_cap_during_reread":
        collect_grid = module.run_gpm_imerg

        def collect_alternate(*args, **kwargs):
            collect_grid(*args, **kwargs)
            queue = state["_triage_queue"]
            index = next(i for i, row in enumerate(queue) if row.source == "gpm_imerg")
            queue[index] = replace(queue[index], annual_cap_check=lambda: annual_cap_reached)

        monkeypatch.setattr(module, "run_gpm_imerg", collect_alternate)
    expiry = NOW.replace(hour=0) + rainfall_observed.MAX_AGE
    start = expiry - timedelta(minutes=2)
    run["started_at"] = start.isoformat()
    with freeze_time(start) as clock:
        def primary_reread():
            nonlocal annual_cap_reached
            if len(coastal.coastal_calls) == 5:
                coastal.failure = 503
                if boundary == "primary_reread":
                    clock.move_to(expiry - timedelta(seconds=30))
                elif boundary == "annual_cap_during_reread":
                    annual_cap_reached = True

        coastal.before_reply = primary_reread
        if boundary in {"alternate_ranking", "alternate_context"}:
            select = triage.select_survivors

            def late_ranking(state, candidates, **kwargs):
                result = select(state, candidates, **kwargs)
                if len(candidates) == 1 and candidates[0].source == "gpm_imerg":
                    if boundary == "alternate_context":
                        monkeypatch.setenv("THEHEAT_POST_COLLECTION_SENDER", "0")
                    else:
                        clock.move_to(expiry - timedelta(seconds=30))
                return result

            monkeypatch.setattr(triage, "select_survivors", late_ranking)
        assert module.run_alerts(state, run) is state

    assert len(transport.nasa_calls) == 1 and transport.x_posts == []
    assert models.stages() == [] and state["drafts"] == []
    [hold] = [row for row in state["suppressions"] if row["source"] == "gpm_imerg"]
    assert hold["run_id"] == run["id"]
    if boundary == "alternate_context":
        assert hold["stage"] == "automatic_policy"
        assert hold["reasons"] == ["pre-writer: source_alternate_context_changed"]
    elif boundary == "annual_cap_during_reread":
        assert hold["stage"] == "annual_cap"
        assert hold["reasons"] == ["pre-writer: annual_cap_reached"]
    else:
        assert hold["stage"] == "rainfall_source"
        assert hold["reasons"] == ["pre-writer: rainfall_source_insufficient_window"]


def test_configured_due_time_too_late_is_a_free_rainfall_selection_hold(monkeypatch, ordinary_grid_world):
    transport, state, run, models, _module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_ENGAGEMENT_WINDOW_ENABLED", "1")
    cutoff = NOW.replace(hour=0) + rainfall_observed.MAX_AGE
    now = cutoff - timedelta(hours=1, minutes=15)
    run["started_at"] = now.isoformat()
    assert collect(ordinary_grid_world, now=now) is state

    row = next(row for row in run["sources"] if row["source"] == "gpm_imerg")
    assert row["promoted"] == 1 and row["writer_attempted"] == row["drafted"] == 0
    [hold] = [row for row in state["suppressions"] if row["stage"] == "rainfall_source"]
    assert hold["reasons"] == ["pre-writer: rainfall_source_insufficient_window"]
    assert len(transport.nasa_calls) == 1
    assert models.stages() == [] and state["drafts"] == [] and transport.x_posts == []


@pytest.mark.parametrize(("delivery", "expected_writes"), [
    ("six_confirmed", 0), ("five_confirmed_and_possible_create", 1),
    ("five_confirmed_and_upload_refusal", 1), ("five_confirmed_and_duplicate", 1),
    ("sixth_receipt_visible_after_reread", 0),
])
def test_rainfall_daily_cap_must_leave_a_send_opportunity(ordinary_grid_world, delivery, expected_writes):
    transport, state, run, models, _module = ordinary_grid_world
    start = NOW.replace(hour=0) + rainfall_observed.MAX_AGE - timedelta(minutes=5)
    run["started_at"] = start.isoformat()
    retained_at = (start - timedelta(hours=3)).isoformat()
    state["daily_tweet_count"] = {start.date().isoformat(): 5}
    state["publish_ledger"]["last-slot"] = {
        "phase": "confirmed", "tweet_id": "1234", "confirmed_at": retained_at,
    }
    if delivery == "six_confirmed":
        state["daily_tweet_count"][start.date().isoformat()] = 6
    elif delivery == "sixth_receipt_visible_after_reread":
        def confirm_latest(count):
            if count == 2:
                state["daily_tweet_count"][start.date().isoformat()] = 6
        transport.on_request = confirm_latest
    elif delivery == "five_confirmed_and_duplicate":
        state["publish_ledger"]["other-event"] = {
            "phase": "confirmed", "tweet_id": "0001234", "confirmed_at": retained_at,
        }
    else:
        stage = "create" if delivery == "five_confirmed_and_possible_create" else "upload"
        state["publish_ledger"]["other-event"] = {
            "phase": "unknown", "at": retained_at, "delivery_outcome": {"stage": stage},
        }

    assert collect(ordinary_grid_world, now=start) is state
    row = next(row for row in run["sources"] if row["source"] == "gpm_imerg")
    assert row["promoted"] == 1
    assert row["writer_attempted"] == row["drafted"] == expected_writes
    assert len(state["drafts"]) == expected_writes and not transport.x_posts
    if expected_writes:
        assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    else:
        assert models.stages() == []
        [hold] = [row for row in state["suppressions"] if row["stage"] == "rainfall_source"]
        prefix = "" if delivery == "sixth_receipt_visible_after_reread" else "pre-writer: "
        assert hold["reasons"] == [f"{prefix}rainfall_daily_cap_exceeds_source_window"]


@pytest.mark.parametrize("boundary", [
    "writer_reread", "writer_preparation", "save_reread", "schedule_draft", "rerun", "changed_reading", "spacing_reread",
    "daily_cap", "daily_cap_reread",
])
def test_coastal_review_window_preserves_the_single_writer_slot(monkeypatch, ordinary_grid_world, boundary):
    from dataclasses import replace

    transport, state, run, models, module = ordinary_grid_world
    for key, value in {
        "THEHEAT_CONCURRENT_SOURCES": "0", "THEHEAT_TRIAGE_ENABLED": "1",
        "THEHEAT_MIN_TWEET_SPACING_MIN": "120",
        "THEHEAT_POST_COLLECTION_SENDER": "1", "GITHUB_ACTOR": "github-actions[bot]",
        "GITHUB_TRIGGERING_ACTOR": "github-actions[bot]", "GITHUB_REPOSITORY": "andrewzp/theheat",
        "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2" if boundary == "rerun" else "1",
        "GITHUB_WORKFLOW_REF": "andrewzp/theheat/.github/workflows/bot.yml@refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)

    coastal = coastal_peer(monkeypatch, ordinary_grid_world)
    collect_coastal = module.run_water_levels

    def nominate_coastal_first(*args, **kwargs):
        collect_coastal(*args, **kwargs)
        queue = state["_triage_queue"]
        index = next(i for i, row in enumerate(queue) if row.source == "water_levels")
        row = queue[index]
        queue[index] = replace(row, score=replace(row.score, total=100))

    monkeypatch.setattr(module, "run_water_levels", nominate_coastal_first)
    # The fixture's NOAA observation is at 16:24. At 22:23:30 it is still
    # current, but the earliest automatic review would fall after 22:24.
    start = NOW.replace(hour=22, minute=22)
    short_window = start + timedelta(seconds=90)
    run["started_at"] = start.isoformat()

    def fill_day():
        # The aggregate count is missing. Six distinct confirmed sends are retained.
        for index in range(6):
            confirmed = start - timedelta(hours=3 + 2 * index)
            state["publish_ledger"][f"prior-event-{index}"] = {
                "phase": "confirmed", "tweet_id": str(1000 + index), "confirmed_at": confirmed.isoformat(),
            }

    if boundary == "daily_cap":
        fill_day()
    with freeze_time(start) as clock:
        def reread():
            count = len(coastal.coastal_calls)
            if boundary == "daily_cap_reread" and count == 5:
                fill_day()
            if boundary == "spacing_reread" and count == 5:
                confirmed = start - timedelta(hours=2) + timedelta(minutes=2, seconds=1)
                state["publish_ledger"]["earlier-unrelated-event"] = {
                    "phase": "confirmed", "tweet_id": "1234", "confirmed_at": confirmed.isoformat(),
                }
            if ((boundary in {"writer_reread", "rerun", "changed_reading"} and count == 5)
                    or (boundary == "save_reread" and count == 7)):
                if boundary == "changed_reading":
                    coastal.observed["data"][-1]["v"] = "3.2"
                clock.move_to(short_window)

        coastal.before_reply = reread
        if boundary == "writer_preparation":
            from src.two_bot import memory
            build_memory = memory.build_memory_slice

            def prepare_memory(state, bundle):
                if bundle.signal_kind == "coastal_observed_report":
                    clock.move_to(short_window)
                return build_memory(state, bundle)

            monkeypatch.setattr(memory, "build_memory_slice", prepare_memory)
        elif boundary == "schedule_draft":
            from src.editorial import draft_admission
            plan_admission = draft_admission.plan_draft_admission

            def plan_after_delay(*args, **kwargs):
                clock.move_to(short_window)
                return plan_admission(*args, **kwargs)

            monkeypatch.setattr(draft_admission, "plan_draft_admission", plan_after_delay)

        assert module.run_alerts(state, run) is state

    sources = {row["source"]: row for row in run["sources"]}
    gauge, rain = sources["water_levels"], sources["gpm_imerg"]
    assert gauge["promoted"] == rain["promoted"] == 1
    assert not transport.x_posts and transport.gist_patches == 0
    assert gauge["drafted"] == 0
    if boundary in {"rerun", "changed_reading"}:
        assert models.stages() == [] and state["drafts"] == []
        assert gauge["writer_attempted"] == rain["writer_attempted"] == 0
    elif boundary in {"writer_reread", "writer_preparation", "spacing_reread", "daily_cap", "daily_cap_reread"}:
        assert gauge["writer_attempted"] == 0 and rain["writer_attempted"] == rain["drafted"] == 1
        assert models.stages() == ["writer", "safety", "fact_check", "critic"]
        [draft] = state["drafts"]
        assert draft["type"] == rainfall_observed.KIND
        if boundary.startswith("daily_cap"):
            send(monkeypatch, ordinary_grid_world, at=short_window + timedelta(minutes=2))
            assert draft["status"] == "pending" and transport.x_posts == []
            send(monkeypatch, ordinary_grid_world, at=(start + timedelta(days=1)).replace(hour=0, minute=1))
        else:
            send(monkeypatch, ordinary_grid_world, at=short_window + timedelta(minutes=2))
        assert draft["status"] == "posted" and transport.x_posts == [draft["text"]]
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    else:
        assert gauge["writer_attempted"] == 1 and rain["writer_attempted"] == 0
        assert models.stages() == ["writer", "safety", "fact_check", "critic"]
        assert state["drafts"] == []
    [hold] = [row for row in state["suppressions"] if row["stage"] in {"coastal_source", "coastal_save_source"}]
    assert hold["run_id"] == run["id"] and hold["event_id"].startswith("coastal_report_")
    expected_hold = {
        "changed_reading": "coastal_source_changed",
        "spacing_reread": "coastal_spacing_exceeds_source_window",
        "daily_cap": "pre-writer: coastal_daily_cap_exceeds_source_window",
        "daily_cap_reread": "coastal_daily_cap_exceeds_source_window",
    }.get(boundary, "coastal_source_insufficient_window")
    assert hold["reasons"] == [expected_hold]


@pytest.mark.parametrize("history", ["pending", "posted", "unknown", "other-day", "other-station"])
def test_coastal_history_known_before_ranking_leaves_the_writer_slot_available(
    monkeypatch, ordinary_grid_world, history,
):
    from dataclasses import replace

    transport, state, run, models, module = ordinary_grid_world
    coastal = coastal_peer(monkeypatch, ordinary_grid_world)
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    original = module.run_water_levels

    def collect_then_import_history(*args, **kwargs):
        original(*args, **kwargs)
        queue = state["_triage_queue"]
        index = next(i for i, entry in enumerate(queue) if entry.source == "water_levels")
        candidate = queue[index]
        queue[index] = replace(candidate, score=replace(candidate.score, total=100))
        alias = candidate.event_id.replace("coastal_report_", "surge_major_")
        if history == "pending":
            state["drafts"].append({"event_id": alias, "status": "pending"})
        elif history == "posted":
            state["posted_events"].append(alias)
        elif history == "unknown":
            state["publish_ledger"][alias] = {"phase": "unknown"}
        elif history == "other-day":
            state["publish_ledger"][alias.replace("2026-11-16", "2026-11-15")] = {"phase": "unknown"}
        else:
            state["publish_ledger"][alias.replace("8518750", "8665530")] = {"phase": "unknown"}

    monkeypatch.setattr(module, "run_water_levels", collect_then_import_history)
    collect(ordinary_grid_world)

    sources = {row["source"]: row for row in run["sources"]}
    assert sources["water_levels"]["promoted"] == sources["gpm_imerg"]["promoted"] == 1
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    assert not transport.x_posts
    if history in {"other-day", "other-station"}:
        assert sources["water_levels"]["writer_attempted"] == sources["water_levels"]["drafted"] == 1
        assert sources["gpm_imerg"]["writer_attempted"] == 0
        assert state["drafts"][0]["type"] == "coastal_observed_report"
        return
    assert sources["water_levels"].get("writer_attempted", 0) == sources["water_levels"]["drafted"] == 0
    assert sources["gpm_imerg"]["writer_attempted"] == sources["gpm_imerg"]["drafted"] == 1
    assert len(coastal.coastal_calls) == 4  # discovery and nomination only
    [refusal] = [row for row in state["suppressions"] if row["source"] == "water_levels"]
    assert refusal["stage"] == "coastal_legacy_station_day_held"
    assert refusal["reasons"] == ["pre-writer: coastal_legacy_station_day_held"]
    [draft] = [row for row in state["drafts"] if row.get("type") == "satellite_precipitation_report"]
    send(monkeypatch, ordinary_grid_world)
    assert draft["status"] == "posted" and transport.x_posts == [draft["text"]]
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"


@pytest.mark.parametrize("first", ["gpm_imerg", "water_levels"])
@pytest.mark.parametrize(("phase", "arrival", "history"), [
    ("unknown", "before_ranking", "ledger"), ("not_sent", "before_ranking", "ledger"),
    ("unknown", "source_reread", "ledger"), ("unknown", "save_reread", "ledger"),
    ("unknown", "before_ranking", "padded-ledger"), ("unknown", "source_reread", "padded-ledger"),
    ("unknown", "save_reread", "padded-ledger"), ("confirmed", "before_ranking", "padded-posted"),
])
def test_exact_delivery_record_holds_before_a_rainfall_or_coastal_writer(
    monkeypatch, ordinary_grid_world, first, phase, arrival, history,
):
    from dataclasses import replace

    transport, state, run, models, module = ordinary_grid_world
    coastal = coastal_peer(monkeypatch, ordinary_grid_world)
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    evidence = {"phase": phase}
    nominated = []

    def retain_delivery():
        [event] = nominated
        if history == "padded-posted":
            state["posted_events"].append(" " + event + " ")
        else:
            state["publish_ledger"][event if history == "ledger" else " " + event + " "] = evidence

    name = "run_gpm_imerg" if first == "gpm_imerg" else "run_water_levels"
    original = getattr(module, name)

    def collect_first(*args, **kwargs):
        original(*args, **kwargs)
        queue = state["_triage_queue"]
        index = next(i for i, row in enumerate(queue) if row.source == first)
        candidate = queue[index]
        queue[index] = replace(candidate, score=replace(candidate.score, total=100))
        nominated.append(candidate.event_id)
        if arrival == "before_ranking":
            retain_delivery()

    monkeypatch.setattr(module, name, collect_first)
    if arrival in {"source_reread", "save_reread"}:
        if first == "gpm_imerg":
            request = 2 if arrival == "source_reread" else 3
            transport.on_request = lambda count: retain_delivery() if count == request else None
        else:
            request = 5 if arrival == "source_reread" else 7
            coastal.before_reply = lambda: retain_delivery() if len(coastal.coastal_calls) == request else None

    collect(ordinary_grid_world)

    sources = {row["source"]: row for row in run["sources"]}
    [held_event] = nominated
    held = sources[first]
    assert sources["water_levels"]["promoted"] == sources["gpm_imerg"]["promoted"] == 1
    assert held["writer_attempted"] == int(arrival == "save_reread")
    assert held["drafted"] == 0
    if history == "padded-posted":
        assert " " + held_event + " " in state["posted_events"]
    else:
        assert state["publish_ledger"][held_event if history == "ledger" else " " + held_event + " "] == evidence
    assert not transport.x_posts and transport.gist_patches == 0
    if arrival == "save_reread":
        assert models.stages() == ["writer", "safety", "fact_check", "critic"] and state["drafts"] == []
        return
    [hold] = [row for row in state["suppressions"] if row["event_id"] == held_event]
    assert hold["stage"] == "publication_history" and hold["run_id"] == run["id"]
    if arrival == "source_reread":
        assert models.stages() == [] and state["drafts"] == []
        return
    other = "water_levels" if first == "gpm_imerg" else "gpm_imerg"
    assert sources[other]["writer_attempted"] == sources[other]["drafted"] == 1
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    [draft] = state["drafts"]
    assert draft["event_id"] != held_event
    send(monkeypatch, ordinary_grid_world)
    assert draft["status"] == "posted" and transport.x_posts == [draft["text"]]
    if history == "padded-posted":
        assert " " + held_event + " " in state["posted_events"]
    else:
        assert state["publish_ledger"][held_event if history == "ledger" else " " + held_event + " "] == evidence


@pytest.mark.parametrize("concurrent", [False, True])
@pytest.mark.parametrize("triage", [False, True])
@pytest.mark.parametrize("news_enabled", [False, True])
def test_multiple_same_region_reports_keep_canonical_evidence_with_context_enabled(
    monkeypatch, ordinary_grid_world, concurrent, triage, news_enabled,
):
    """Optional context must not invalidate two otherwise qualified source packets."""
    from src.data import rainfall_grid

    transport, state, _run, models, _module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_MULTISIGNAL_CONTEXT", "1")
    monkeypatch.setenv("THEHEAT_NEWSWORTHINESS_ENABLED", "1" if news_enabled else "0")
    monkeypatch.setenv("THEHEAT_NEWS_ENRICH_ENABLED", "1" if news_enabled else "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if concurrent else "0")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1" if triage else "0")
    buffer = io.BytesIO(transport.payload)
    with h5py.File(buffer, "r+") as handle:
        # Equal invented amounts keep either legitimate tie order compatible
        # with the one fixed model fixture; selection is not under test here.
        handle["precipitation"][0, 1300, 799] = 190.5
    transport.payload = buffer.getvalue()

    collect(ordinary_grid_world)

    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    [draft] = state["drafts"]
    saved = draft["review_context"]["two_bot"]["bundle"]
    assert "related_signals" not in saved and "human_impact" not in saved
    assert rainfall_grid.validate_bundle(saved, now=NOW) == saved["raw_signal_dump"]["evidence"]
    assert len(transport.nasa_calls) == 3
    assert draft["approval_binding"]["mode"] == "auto"
    send(monkeypatch, ordinary_grid_world)
    assert draft["status"] == "posted" and draft["tweet_id"] == "invented-x-1"
    send(monkeypatch, ordinary_grid_world, at=NOW + timedelta(minutes=4))
    assert transport.x_posts == [draft["text"]]


@pytest.mark.parametrize("field", ["related_signals", "human_impact", "headline_metric", "country"])
def test_context_is_not_stripped_to_repair_an_already_changed_rainfall_packet(
    monkeypatch, ordinary_grid_world, field,
):
    from src.two_bot.types import RelatedSignal

    transport, state, _run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_MULTISIGNAL_CONTEXT", "1")
    original = module.run_gpm_imerg
    observed = []

    def changed_source(bot_state, current_run, cities):
        result = original(bot_state, current_run, cities)
        [candidate] = bot_state["_triage_queue"]
        packet = candidate.bundle
        if field == "related_signals":
            packet.related_signals = [RelatedSignal("invented-other", "invented", "elsewhere", packet.when,
                                                  {"value": 1}, "BR")]
        elif field == "human_impact":
            packet.human_impact = [{"claim": "Invented unsupported impact"}]
        elif field == "headline_metric":
            packet.headline_metric["value"] += 1
        else:
            packet.country = "FR"
        observed.append(deepcopy(packet.to_dict()))
        return result

    monkeypatch.setattr(module, "run_gpm_imerg", changed_source)
    collect(ordinary_grid_world)
    assert observed and models.stages() == []
    assert state["drafts"] == [] and transport.x_posts == []
    assert any("rainfall_bundle_changed" in reason
               for row in state.get("suppressions", []) for reason in row.get("reasons", []))


@pytest.mark.parametrize("boundary", ["before-writer", "before-admission", "before-send"])
def test_changed_actual_source_bytes_refuse_at_each_existing_live_boundary(monkeypatch, ordinary_grid_world, boundary):
    transport, state, _run, models, _module = ordinary_grid_world
    if boundary != "before-send":
        at = 2 if boundary == "before-writer" else 3
        transport.on_request = lambda n: setattr(transport, "payload", nasa_frame(amount=191)) if n == at else None
    collect(ordinary_grid_world)
    if boundary == "before-send":
        [draft] = state["drafts"]
        transport.payload = nasa_frame(amount=191)
        send(monkeypatch, ordinary_grid_world)
        assert draft["status"] != "posted"
    else:
        assert state["drafts"] == []
    assert models.stages() == ([] if boundary == "before-writer" else ["writer", "safety", "fact_check", "critic"])
    assert transport.x_posts == []


@pytest.mark.parametrize("boundary", ["before-writer", "before-admission", "before-send"])
def test_same_value_but_changed_file_provenance_does_not_reuse_a_previous_verdict(monkeypatch, ordinary_grid_world, boundary):
    transport, state, _run, models, _module = ordinary_grid_world
    # Even unrelated metadata changes change the retained full-file identity;
    # a matching numeric value alone is insufficient evidence agreement.
    import h5py
    buffer = io.BytesIO(transport.payload)
    with h5py.File(buffer, "r+") as handle:
        handle.attrs["invented_revision"] = "changed"
    revised = buffer.getvalue()
    if boundary != "before-send":
        at = 2 if boundary == "before-writer" else 3
        transport.on_request = lambda n: setattr(transport, "payload", revised) if n == at else None
    collect(ordinary_grid_world)
    if boundary == "before-send":
        assert len(state["drafts"]) == 1
        transport.payload = revised
        send(monkeypatch, ordinary_grid_world)
        assert state["drafts"][0]["status"] != "posted"
    else:
        assert state["drafts"] == []
    assert transport.x_posts == []


@pytest.mark.parametrize("script,expected", [
    ({"writer_kill": "invented style decline"}, ["writer"]),
    ({"safety": "YES"}, ["writer", "safety"]),
    ({"safety": "MAYBE"}, ["writer", "safety"]),
    ({"fact_passed": False}, ["writer", "safety", "fact_check"]),
    ({"critic": {"verdict": "KILL", "kill_reason": "weak_signal", "revise_instruction": None,
                 "selected_index": None}}, ["writer", "safety", "fact_check", "critic"]),
])
@pytest.mark.parametrize("triage", [False, True])
def test_sdk_refusals_never_buy_a_replacement_or_send(monkeypatch, ordinary_grid_world, script, expected, triage):
    transport, state, _run, models, _module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1" if triage else "0")
    for name, value in script.items():
        setattr(models, name, value)
    # Three qualified source cells enter the same free slate; a paid kill
    # cannot lead to a replacement writer attempt, even with ranking disabled.
    buffer = io.BytesIO(transport.payload)
    with h5py.File(buffer, "r+") as handle:
        handle["precipitation"][0, 1289, 799] = 190.5
        handle["precipitation"][0, 1279, 799] = 190.5
    transport.payload = buffer.getvalue()
    collect(ordinary_grid_world)
    assert models.stages() == expected, state.get("suppressions")
    assert state["drafts"] == [] and transport.x_posts == []


@pytest.mark.parametrize("change", ["text", "event", "kind", "proof", "flag", "checks", "expired", "unknown-send"])
def test_changed_or_unknown_delivery_never_reaches_x(monkeypatch, ordinary_grid_world, change):
    transport, state, _run, _models, _module = ordinary_grid_world
    collect(ordinary_grid_world)
    [draft] = state["drafts"]
    at = NOW + timedelta(minutes=2)
    if change == "text":
        draft["text"] = draft["text"].replace("190.5", "191")
    elif change == "event":
        draft["event_id"] += "-changed"
    elif change == "kind":
        draft["type"] = "all_time_high"
    elif change == "proof":
        draft["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["evidence"]["row"] += 1
    elif change == "flag":
        monkeypatch.setenv("THEHEAT_GPM_OBSERVED_REPORT", "0")
    elif change == "checks":
        draft.pop("review_binding")
    elif change == "expired":
        at = NOW + timedelta(hours=20)
    else:
        state["publish_ledger"][draft["event_id"]] = {"phase": "submitted", "submitted_at": NOW.isoformat()}
    send(monkeypatch, ordinary_grid_world, at=at)
    assert transport.x_posts == [] and draft["status"] != "posted"


@pytest.mark.parametrize("prior", ["expired", "sender-first", "manual", "unresolved", "changed-source", "manual-run"])
def test_expired_automatic_rainfall_frees_capacity_for_fresh_evidence(monkeypatch, ordinary_grid_world, prior):
    from src.editorial.revisions import revoke_approval

    transport, state, run, models, _module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PENDING_TYPE_CAP", "1")
    collect(ordinary_grid_world)
    [previous] = state["drafts"]
    assert previous["approval_binding"]["mode"] == "auto"
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    if prior == "manual":
        revoke_approval(previous)
    elif prior == "unresolved":
        state["publish_ledger"][previous["event_id"]] = {"phase": "submitted"}
    elif prior == "changed-source":
        previous["review_context"]["two_bot"]["bundle"]["headline_metric"]["value"] += 1
    elif prior == "manual-run":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    old, ledger = deepcopy(previous), deepcopy(state["publish_ledger"])
    previous_reads = len(transport.nasa_calls)
    tomorrow = NOW + timedelta(days=1)

    if prior == "sender-first":
        send(monkeypatch, ordinary_grid_world, at=tomorrow)
        assert previous["status"] == "rejected"
        assert transport.x_posts == [] and state["publish_ledger"] == ledger
        assert len(transport.nasa_calls) == previous_reads

    transport.payload = nasa_frame(now=tomorrow)
    models.copy = COPY.replace("15 Nov", "16 Nov")
    models.requests.clear()
    run.update(id="invented-fresh-grid", started_at=tomorrow.isoformat(), sources=[])
    collect(ordinary_grid_world, now=tomorrow)

    row = next(row for row in run["sources"] if row["source"] == "gpm_imerg")
    assert row["promoted"] == 1
    if prior not in ("expired", "sender-first"):
        assert state["drafts"] == [old] and state["publish_ledger"] == ledger
        assert models.stages() == [] and transport.x_posts == []
        assert len(transport.nasa_calls) == previous_reads + 1 and row.get("drafted", 0) == 0
        assert any(row.get("reasons") == ["pending_type_cap=1"] for row in state["suppressions"])
        return

    assert len(transport.nasa_calls) == previous_reads + 3 and row["drafted"] == 1
    assert previous["status"] == "rejected"
    assert previous["rejected_reason"] == "rainfall_source_window_elapsed"
    assert "approval_binding" not in previous
    assert previous["text"] == old["text"] and previous["review_context"] == old["review_context"]
    assert state["publish_ledger"] == ledger
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    current = next(draft for draft in state["drafts"] if draft["event_id"] != previous["event_id"])
    send(monkeypatch, ordinary_grid_world, at=tomorrow + timedelta(minutes=2))
    assert current["status"] == "posted" and transport.x_posts == [current["text"]]


@pytest.mark.parametrize("change", [
    "boundary", "intent", "receipt", "event-conflict", "id-conflict", "same-cell-history", "checks",
    "receipt-alias", "posted-alias", "event-alias", "id-alias", "legacy-draft-id",
    "naive-created", "late-approval", "epoch", "no-autoship-marker", "post-error", "paused",
    "missing-due", "invalid-due", "future-due", "due-after-cutoff", "policy-off", "policy-manual", "late-request",
    "retired-epoch", "other-epoch",
])
def test_rainfall_expiry_preserves_unproven_or_current_rows(monkeypatch, ordinary_grid_world, change):
    from datetime import datetime
    from src.orchestrator.triage import apply_rainfall_expired_auto_pending_sweep

    transport, state, _run, models, _module = ordinary_grid_world
    collect(ordinary_grid_world)
    [draft] = state["drafts"]
    end = datetime.fromisoformat(draft["review_context"]["two_bot"]["bundle"]["when"])
    at = end + rainfall_observed.MAX_AGE + timedelta(seconds=1)
    if change == "boundary":
        at -= timedelta(seconds=1)
    elif change == "intent":
        draft["publish_intent_id"] = "invented-in-flight"
    elif change == "receipt":
        state["publish_ledger"][draft["id"]] = {"phase": "unknown"}
    elif change == "event-conflict":
        state["drafts"].append({**draft, "id": "duplicate-event"})
    elif change == "id-conflict":
        state["drafts"].append({**draft, "event_id": "duplicate-id"})
    elif change == "receipt-alias":
        state["publish_ledger"][f" {draft['id']} "] = {"phase": "unknown"}
    elif change == "posted-alias":
        state["posted_events"].append(f" {draft['event_id']} ")
    elif change == "event-alias":
        state["drafts"].append({**draft, "event_id": f" {draft['event_id']} ", "id": "duplicate-event"})
    elif change == "id-alias":
        state["drafts"].append({**draft, "event_id": "duplicate-id", "id": f" {draft['id']} "})
    elif change == "legacy-draft-id":
        state["drafts"].append({"id": f" {draft['event_id']} ", "status": "pending", "publish_outcome": "unknown"})
    elif change == "same-cell-history":
        prior = deepcopy(draft)
        prior["id"] = prior["event_id"] = "different-report"
        prior["review_context"]["two_bot"]["bundle"]["event_id"] = prior["event_id"]
        state["drafts"].append(prior)
    elif change == "checks":
        draft["review_context"]["two_bot"]["fact_check"]["passed"] = False
    elif change == "naive-created":
        draft["created_at"] = NOW.replace(tzinfo=None).isoformat()
    elif change == "late-approval":
        draft["approval_binding"]["authorized_at"] = at.isoformat()
    elif change == "epoch":
        draft["approval_binding"]["publication_epoch"] = " "
    elif change == "no-autoship-marker":
        draft.pop("autoship_on_critic_pass")
    elif change == "post-error":
        draft["post_error"] = "Invented uncertain prior result"
    elif change == "paused":
        monkeypatch.setenv("THEHEAT_PRODUCTION_PAUSED", "1")
    elif change == "missing-due":
        draft.pop("auto_approve_at")
    elif change == "invalid-due":
        draft["auto_approve_at"] = "expired"
    elif change == "future-due":
        draft["auto_approve_at"] = (at + timedelta(days=1)).isoformat()
    elif change == "due-after-cutoff":
        draft["auto_approve_at"] = at.isoformat()
    elif change == "policy-off":
        draft["approval_policy"]["can_auto_approve"] = False
    elif change == "policy-manual":
        draft["approval_policy"]["mode"] = "manual_only"
    elif change == "late-request":
        draft["auto_approve_requested_at"] = at.isoformat()
    elif change == "retired-epoch":
        state["publication_control"] = {"retired_epochs": [draft["approval_binding"]["publication_epoch"]]}
    elif change == "other-epoch":
        monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_EPOCH", "invented-replacement-epoch")

    before = deepcopy(state)
    calls, stages = len(transport.nasa_calls), models.stages()
    assert apply_rainfall_expired_auto_pending_sweep(state, now=at) == 0
    assert state == before and transport.x_posts == []
    assert len(transport.nasa_calls) == calls and models.stages() == stages


@pytest.mark.parametrize("count", [None, 47])
def test_incomplete_frame_spends_nothing_and_cannot_turn_into_a_manual_fallback(ordinary_grid_world, count):
    transport, state, _run, models, _module = ordinary_grid_world
    transport.payload = nasa_frame(count=47 if count is None else count)
    if count is None:
        buffer = io.BytesIO(transport.payload)
        with h5py.File(buffer, "r+") as handle:
            del handle["precipitation_cnt"]
        transport.payload = buffer.getvalue()
    collect(ordinary_grid_world)
    assert len(transport.nasa_calls) == 1
    assert models.stages() == [] and state["drafts"] == [] and transport.x_posts == []


def test_observed_only_refusal_does_not_call_forecast_witness_or_buy_copy(ordinary_grid_world):
    transport, state, _run, models, _module = ordinary_grid_world
    transport.failure = 403
    collect(ordinary_grid_world)
    assert models.stages() == [] and state["drafts"] == [] and transport.x_posts == []
    assert not transport.forecasts and not transport.air_quality
