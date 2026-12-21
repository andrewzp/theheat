"""Invented NASA-shaped bytes through the real rainfall collector and queue.

No live weather, model or platform access. The first counterexample also runs
unchanged against the accepted base: the peak is outside its city sampling list.
"""
from copy import deepcopy
from datetime import datetime, timedelta
from importlib import import_module
import io
import json

from freezegun import freeze_time
import h5py
import numpy as np
import pytest

from src.data import gpm_imerg as gpm
from src.orchestrator.sources import gpm_imerg as source
from tests import live_content_harness as h
from tests.test_rainfall_observed_report import NOW, enabled  # noqa: F401

PEAK_LON, PEAK_LAT = -50.05, -10.05  # Invented cell inside Brazil; not a city lookup.
COPY = ("Brazil: 190.5 mm of water-equivalent precipitation in 24 hours on 15 Nov "
        "in one grid cell, NASA satellites estimate.")


def nasa_frame(*, amount=190.5, count=48, secondary=None, neighbors=()):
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
        for dx, dy, mm, slots in neighbors:
            position = (0, point[1] + dx, point[2] + dy)
            values[position], counts[position] = mm, slots
        if secondary is not None:
            values[0, gpm._lon_index(-54.05), gpm._lat_index(-12.05)] = secondary
        longitude = handle.create_dataset("lon", data=(-179.95 + np.arange(gpm.LON_CELLS) * .1).astype("f4"))
        latitude = handle.create_dataset("lat", data=(-89.95 + np.arange(gpm.LAT_CELLS) * .1).astype("f4"))
        longitude.attrs["units"], latitude.attrs["units"] = "degrees_east", "degrees_north"
        day = NOW.replace(hour=0) - timedelta(days=1)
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


def collect(world):
    _transport, state, run, _models, module = world
    with freeze_time(NOW, tick=True):
        return module.run_alerts(state, run)


def verified_sentinel(monkeypatch):
    for key, value in {
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_REPOSITORY": "andrewzp/theheat",
        "GITHUB_WORKFLOW_REF": "andrewzp/theheat/.github/workflows/bot.yml@refs/heads/main",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_ACTOR": "github-actions[bot]",
        "GITHUB_TRIGGERING_ACTOR": "github-actions[bot]",
        "GITHUB_RUN_ID": "200",
        "GITHUB_SHA": "a" * 40,
        "THEHEAT_AUTOMATIC_CATCHUP_RUN_ID": "100",
        "THEHEAT_AUTOMATIC_SELECTION_ONLY": "1",
        "THEHEAT_VERIFIED_AUTOMATIC_CATCHUP": "true",
    }.items():
        monkeypatch.setenv(key, value)


@pytest.mark.parametrize(("key", "value"), [
    ("THEHEAT_VERIFIED_AUTOMATIC_CATCHUP", "false"),
    ("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0"),
    ("GITHUB_ACTOR", "invented-operator"),
    ("GITHUB_TRIGGERING_ACTOR", "invented-operator"),
    ("GITHUB_RUN_ATTEMPT", "2"),
    ("GITHUB_REF", "refs/heads/not-main"),
    ("GITHUB_WORKFLOW_REF", "andrewzp/theheat/.github/workflows/other.yml@refs/heads/main"),
])
def test_sentinel_story_ranking_requires_verified_runner_context(monkeypatch, key, value):
    from src.orchestrator.triage_queue import _verified_sentinel_story_ranking

    verified_sentinel(monkeypatch)
    run = {"mode": "alerts"}
    assert _verified_sentinel_story_ranking(run)
    assert not _verified_sentinel_story_ranking({"mode": "both"})
    monkeypatch.setenv(key, value)
    assert not _verified_sentinel_story_ranking(run)


@pytest.mark.parametrize(("scenario", "runner"), [
    *((case, "schedule") for case in ("alternate", "changed", "lone", "expired", "unbound", "other_reason", "manual")),
    ("alternate", "sentinel"),
])
def test_scheduled_grid_selection_uses_exact_critic_history_as_a_preference(
    monkeypatch, ordinary_grid_world, scenario, runner,
):
    if runner == "sentinel":
        verified_sentinel(monkeypatch)

    from src.state import MAX_SUPPRESSIONS
    from src.voice import safety

    transport, state, run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    transport.payload = nasa_frame(secondary=None if scenario == "lone" else 186.5)
    writer_reply = models.writer_json

    def reply(request):
        reference = next(line.split(": ", 1)[1] for line in request["messages"][0]["content"].splitlines()
                         if line.startswith("observed_rainfall_compact_reference: "))
        models.copy = json.loads(reference)["body"]
        return writer_reply(request)

    monkeypatch.setattr(models, "writer_json", reply)
    models.critic.update(verdict="KILL", kill_reason="weak_signal")
    assert collect(ordinary_grid_world) is state
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    prior_rows = [row for row in state["suppressions"] if row["stage"] == "critic"]
    assert len(prior_rows) == 1, [(row["stage"], row["reasons"]) for row in state["suppressions"]]
    [prior] = prior_rows
    assert prior["run_id"] == run["id"]
    archived = deepcopy(prior)
    assert archived["rejected_candidate"]["verdict"]["kill_reason"] == "weak_signal"
    if scenario == "unbound":
        prior["rejected_candidate"]["text_sha256"] = "0" * 64
    if scenario == "other_reason":
        prior["rejected_candidate"]["verdict"]["kill_reason"] = "unnecessary_prose"
    if scenario == "changed":
        transport.payload = nasa_frame(amount=195, secondary=191.5)
    if scenario == "manual":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    if scenario == "expired":
        prior["ts"] = (NOW - timedelta(hours=12)).isoformat()

    def flush_old_suppressions(bot_state, _run):
        # Source diagnostics can fill the ledger before ranking begins.
        fillers = [{"stage": "score_gate", "event_id": f"invented-hold-{index}"} for index in range(MAX_SUPPRESSIONS)]
        bot_state["suppressions"] = fillers

    monkeypatch.setattr(module, "run_newsworthiness", flush_old_suppressions)
    models.critic.update(verdict="PASS", kill_reason=None)
    models.requests.clear()
    transport.nasa_calls.clear()
    # A scheduled collector starts with a fresh process-local safety cache.
    safety._SAFETY_CACHE.clear()
    at = NOW + timedelta(minutes=1)
    with freeze_time(at, tick=True):
        second = {"id": "invented-second-collection", "mode": "alerts", "started_at": at.isoformat(), "sources": []}
        assert module.run_alerts(state, second) is state
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    [draft] = state["drafts"]
    assert (draft["event_id"] != archived["event_id"]) == (scenario == "alternate")
    displaced = [row for row in state["suppressions"] if "unchanged_rainfall_rejection" in row.get("reasons", [])]
    assert bool(displaced) == (scenario == "alternate")
    assert transport.x_posts == []


@pytest.mark.parametrize(("outcome", "runner"), [
    ("qualified", "schedule"), ("stale", "schedule"), ("critic_kill", "schedule"),
    ("qualified", "sentinel"),
    ("coastal_manual", "schedule"), ("coastal_manual", "sentinel"),
])
def test_ordinary_single_slot_prefers_a_current_event_with_context(monkeypatch, ordinary_grid_world, outcome, runner):
    if runner == "sentinel":
        verified_sentinel(monkeypatch)
    from src.data import coastal_observed, water_levels
    from src.orchestrator import triage_queue
    from src.orchestrator.sources import co_ops
    from tests.test_coastal_observed_automatic import COPY as COASTAL_COPY, Transport as CoastalTransport
    from tests.test_coastal_observed_provenance import NOW as COASTAL_NOW, STATION

    # The ranking cases need a hypothetical eligible comparator. Exercise
    # the real automatic coast hold in the separate unpatched cases below.
    if outcome != "coastal_manual":
        may_arm = triage_queue._automatic_type_may_arm
        monkeypatch.setattr(
            triage_queue, "_automatic_type_may_arm",
            lambda kind, score, *, mode=None: kind == coastal_observed.KIND or may_arm(kind, score, mode=mode),
        )

    transport, state, run, models, module = ordinary_grid_world
    gauge = CoastalTransport()
    gauge.observed["data"][-1]["v"] = "1.700"
    gauge_clock = NOW - (timedelta(hours=7) if outcome == "stale" else timedelta(0))
    for rows in (gauge.observed["data"], gauge.predicted["predictions"]):
        for row in rows:
            shifted = datetime.fromisoformat(row["t"]) + (gauge_clock - COASTAL_NOW)
            row["t"] = shifted.strftime("%Y-%m-%d %H:%M")
    coastal_copy = COASTAL_COPY.replace("2.1 m", "0.7 m").replace(
        "07:24 UTC on 13 Nov", "16:54 UTC on 16 Nov")
    models.copies[coastal_observed.KIND] = coastal_copy
    if outcome == "critic_kill":
        models.critic.update(verdict="KILL", kill_reason="weak_signal")
    nasa_send = transport.send

    def send_sources(adapter, request, **options):
        if request.url.startswith(water_levels.COOPS_URL + "?"):
            return gauge.send(adapter, request, **options)
        return nasa_send(adapter, request, **options)

    def collect_gauge(*args, **kwargs):
        with freeze_time(gauge_clock):
            return co_ops.run_water_levels(*args, **kwargs)

    monkeypatch.setattr(transport, "send", send_sources)
    monkeypatch.setattr(module, "run_water_levels", collect_gauge)
    monkeypatch.setattr(water_levels, "STATIONS", [STATION])
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")

    assert collect(ordinary_grid_world) is state
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    assert transport.x_posts == [] and state.get("publish_ledger", {}) == {}
    if outcome in {"stale", "coastal_manual"}:
        [draft] = state["drafts"]
        assert draft["text"] == COPY + "\n" + gpm_public_url()
        assert len(transport.nasa_calls) == 3
        assert not any("standalone_rainfall_cell_fallback" in row["reasons"] for row in state["suppressions"])
        assert draft["approval_binding"]["mode"] == "auto"
        if outcome == "coastal_manual":
            [policy_hold] = [row for row in state["suppressions"] if row["stage"] == "automatic_policy"]
            assert policy_hold["event_id"].startswith("coastal_report_")
            assert policy_hold["reasons"] == ["pre-writer: type_has_no_automatic_arming_route"]
    else:
        assert len(transport.nasa_calls) == 1
        [displaced] = [row for row in state["suppressions"]
                       if "standalone_rainfall_cell_fallback" in row["reasons"]]
        assert displaced["reasons"] == ["global_cap=1", "standalone_rainfall_cell_fallback"]
        assert displaced["score_total"] == 81
        if outcome == "critic_kill":
            assert state["drafts"] == []
        else:
            [draft] = state["drafts"]
            assert draft["text"] == coastal_copy + "\n" + coastal_observed.citation(STATION[0])
            assert draft["status"] == "pending" and draft["review_binding"]["kind"] == "model"
            assert draft["approval_policy"]["mode"] == "manual_only" and not draft.get("approval_binding")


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


@pytest.mark.parametrize("scenario", ["clean", "changed_before_send", "disabled"])
@pytest.mark.parametrize("concurrent", [False, True])
def test_observed_river_competes_and_rechecks_before_fixture_x(monkeypatch, ordinary_grid_world, scenario, concurrent):
    from src.data import ina_river as ina
    from src.editorial import ina_river_story as story
    from src.orchestrator.sources.river_gauges import run_ina_river
    from tests.test_ina_river import follow_up, ina_response, parse

    transport, state, _, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if concurrent else "0")
    monkeypatch.setenv(story.FLAG, "0" if scenario == "disabled" else "1")
    monkeypatch.setattr(module, "run_ina_river", run_ina_river)
    response = ina_response(NOW - timedelta(hours=3))
    body = story.expected_body(story.build_bundle(parse(response, now=NOW)))
    models.copies[story.KIND] = body
    requests = []
    nasa_send = transport.send

    def send_sources(adapter, request, **options):
        if request.url.startswith(ina.URL + "?"):
            assert request.method == "GET"
            requests.append(request.url)
            return h._reply(request, 200, json.dumps(response).encode())
        return nasa_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", send_sources)
    assert collect(ordinary_grid_world) is state
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    [draft] = state["drafts"]
    if scenario == "disabled":
        assert draft["type"] == "satellite_precipitation_report" and not requests
        return
    assert draft["text"] == body + "\n" + ina.PUBLIC_CITATION
    assert draft["approval_binding"]["mode"] == "auto"
    assert draft["review_binding"]["kind"] == "model"
    assert len(requests) == 3  # Collection plus exact prewriter and admission rechecks.
    assert len(transport.nasa_calls) == 1  # The grid cell never enters the paid path.
    assert transport.x_posts == []
    if scenario == "changed_before_send":
        response["estacion"]["nivel_evacuacion"] = 6.1
        send(monkeypatch, ordinary_grid_world)
        assert transport.x_posts == []
        assert draft["status"] == "pending"
        return
    send(monkeypatch, ordinary_grid_world)
    assert draft["status"] == "posted"
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    send(monkeypatch, ordinary_grid_world, at=NOW + timedelta(minutes=4))
    assert transport.x_posts == [draft["text"]]
    follow_up(response, height_m=8.2)
    next_run = {"sources": []}
    with freeze_time(NOW + timedelta(days=1)):
        run_ina_river(state, next_run)
    row = next(row for row in next_run["sources"] if row["source"] == story.SOURCE)
    assert row["promoted"] == 0 and state.get("_triage_queue", []) == []
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]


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


def _eccc_case(when):
    from datetime import timezone

    from src.data import eccc_daily_records
    from tests.test_eccc_daily_records import BODY

    issued = when.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)
    local = issued.astimezone(eccc_daily_records.STATION_CLOCK)
    am_pm = "A.M." if local.hour < 12 else "P.M."
    stamp = (f"AT {local.hour % 12 or 12}:{local.minute:02d} {am_pm} {local.tzname()} "
             f"{local:%A} {local.day} {local:%B %Y}.").upper()
    observed = local.date() - timedelta(days=1)
    day = f"{observed:%B} {observed.day}, {observed:%Y}".upper()
    name = f"AWCN14_CWHX_{issued:%d%H%M}___7"
    url = f"https://dd.weather.gc.ca/{issued:%Y%m%d}/WXO-DD/bulletins/alphanumeric/{issued:%Y%m%d}/AW/CWHX/{issued:%H}/{name}"
    identity = f"{issued:%Y%m%d}.AW.CWHX.{issued:%H}.{name}"
    index = {"type": "FeatureCollection", "numberMatched": 1, "numberReturned": 1, "features": [
        {"type": "Feature", "id": identity, "properties": {
            "identifier": identity, "url": url, "datetime": f"{issued:%Y-%m-%dT%H:%M}",
            "type": "AW", "ttaaii": "AWCN14", "issuer_code": "CWHX",
        }}
    ]}
    extra = (b"LAKE EAST AREA (LAKE EAST NORTH)\nNEW RECORD OF 9.2\n"
             b"OLD RECORD OF 7.7 SET IN 2006\nRECORDS IN THIS AREA HAVE BEEN KEPT SINCE 1956\n\n")
    payload = (BODY.replace(b"160742", f"{issued:%d%H%M}".encode(), 1)
               .replace(b"AT 3:42 A.M. AST WEDNESDAY 16 DECEMBER 2026.", stamp.encode(), 1)
               .replace(b"DECEMBER 15, 2026", day.encode(), 1)
               .replace(b"NOTE: THE", extra + b"NOTE: THE", 1))
    return url, index, payload


@pytest.mark.parametrize("scenario", ["clean", "before_writer", "before_save", "before_send", "hidden_before_send", "disabled", "withdrawn"])
def test_area_bulletin_ordinary_writer_and_sender_keep_source_identity(monkeypatch, ordinary_grid_world, scenario):
    from src.data import eccc_daily_records
    from src.editorial import eccc_area_story as story
    from src.data import _bulletin_http
    from src.orchestrator.sources.eccc_daily_records import run_eccc_daily_records

    transport, state, _, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if scenario == "clean" else "0")
    if scenario == "clean":
        monkeypatch.setenv("THEHEAT_WRITER_SAMPLES", "2")
    monkeypatch.setenv(story.FLAG, "0" if scenario == "disabled" else "1")
    monkeypatch.setattr(module, "run_eccc_daily_records", run_eccc_daily_records)
    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)
    from tests.test_eccc_daily_records import public_page

    _, _, payload = _eccc_case(NOW)
    summary = eccc_daily_records.parse_public_summary(public_page(payload), now=NOW)
    bundle = story.build_bundle(summary)
    body = story.expected_body(bundle)
    assert body == ("3 daily records fell Nov. 15 — Pine Bay area hit 10.1°C, 2.8°C over 1960’s mark.\n"
                    "Weather summary for New Brunswick, Environment Canada\n"
                    + eccc_daily_records.ECCC_SUMMARY_URL)
    assert len(body) <= 200
    models.copies[story.KIND] = body
    source_reads = []
    nasa_send = transport.send

    def send_sources(adapter, request, **options):
        if request.url == eccc_daily_records.ECCC_SUMMARY_URL:
            source_reads.append("summary")
            assert request.method == "GET"
            if (scenario == "before_writer" and len(source_reads) >= 2
                    or scenario == "before_save" and len(source_reads) >= 3
                    or scenario == "before_send" and len(source_reads) >= 4):
                return h._reply(request, 200, public_page(payload.replace(b"10.1", b"10.2")),
                                {"content-type": "text/html"})
            if scenario == "hidden_before_send" and len(source_reads) >= 4:
                hidden = public_page(payload).replace(b'<section id="NB">', b'<section id="NB" hidden>')
                return h._reply(request, 200, hidden, {"content-type": "text/html"})
            if scenario == "withdrawn" and len(source_reads) >= 5:
                monkeypatch.setenv(story.FLAG, "0")
            return h._reply(request, 200, public_page(payload), {"content-type": "text/html"})
        return nasa_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", send_sources)
    assert collect(ordinary_grid_world) is state
    assert transport.x_posts == []
    if scenario == "before_writer":
        assert state["drafts"] == [] and models.stages() == []
        assert source_reads == ["summary"] * 2
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    if scenario == "before_save":
        assert state["drafts"] == []
        assert source_reads == ["summary"] * 3
        return
    [draft] = state["drafts"]
    if scenario == "disabled":
        assert draft["type"] == "satellite_precipitation_report" and not source_reads
        return
    assert draft["approval_binding"]["mode"] == "auto"
    assert draft["review_binding"]["kind"] == "model"
    assert draft["text"] == body
    assert draft["tweet_date"] == bundle.when == "2026-11-15"
    assert draft["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["evidence"]["bulletin_url"] == eccc_daily_records.ECCC_SUMMARY_URL
    assert source_reads == ["summary"] * 3
    assert len(transport.nasa_calls) == 1
    send(monkeypatch, ordinary_grid_world)
    if scenario in ("before_send", "hidden_before_send", "withdrawn"):
        assert draft["status"] == "pending" and transport.x_posts == []
        expected_hold = {"before_send": "eccc_source_changed",
                         "hidden_before_send": "eccc_public_summary_markup_changed",
                         "withdrawn": "eccc_observed_route_disabled"}[scenario]
        assert expected_hold in draft["post_error"]
        if scenario == "withdrawn":
            assert state["publish_ledger"][draft["event_id"]]["phase"] == "not_sent"
        return
    assert draft["status"] == "posted"
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    send(monkeypatch, ordinary_grid_world, at=NOW + timedelta(minutes=4))
    assert transport.x_posts == [body]
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]


def test_area_bundle_refuses_relabel_and_next_day_repeat():
    from src.data import eccc_daily_records
    from src.editorial import eccc_area_story as story
    from src.two_bot.evidence_contract import audit_story_bundle
    from src.two_bot.scientific_claims import scientific_claim_failures

    def candidate(when):
        _, index, payload = _eccc_case(when)
        ref = eccc_daily_records.current_reference(json.dumps(index).encode(), now=when)
        return story.build_bundle(eccc_daily_records.parse_summary(payload, ref, now=when))

    bundle = candidate(NOW)
    assert audit_story_bundle(bundle).prompt_ready
    assert scientific_claim_failures(story.expected_body(bundle), bundle) == []
    assert "eccc_copy_outside_supported_claim" in scientific_claim_failures(
        story.expected_body(bundle).replace("daily heat", "all-time heat"), bundle,
    )
    previous = {"status": "posted", "type": story.KIND, "event_id": bundle.event_id,
                "review_context": {"two_bot": {"bundle": bundle.to_dict()}}}
    tomorrow = candidate(NOW + timedelta(days=1))
    for status in ("pending", "approved", "posted"):
        previous["status"] = status
        assert story.episode_hold(tomorrow, [previous]) == "eccc_recent_area_heat_story"
    assert story.episode_hold(candidate(NOW + timedelta(days=2)), [previous]) == "eccc_recent_area_heat_story"
    assert story.episode_hold(candidate(NOW + timedelta(days=3)), [previous]) is None
    tomorrow.signal_kind = "record"
    assert not audit_story_bundle(tomorrow).prompt_ready



def test_archived_area_draft_remains_readable_but_cannot_use_the_new_public_transport(monkeypatch):
    from src.data import eccc_daily_records
    from src.editorial import eccc_area_story as story

    _, index, payload = _eccc_case(NOW)
    ref = eccc_daily_records.current_reference(json.dumps(index).encode(), now=NOW)
    bundle = story.build_bundle(eccc_daily_records.parse_summary(payload, ref, now=NOW))
    assert story.validate_bundle(bundle).bulletin == ref
    monkeypatch.setattr(story, "enabled", lambda: True)
    assert story.source_hold(bundle, now=lambda: NOW, live=True) == "eccc_source_transport_changed"
