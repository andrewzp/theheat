"""Invented NASA bytes → ordinary collection/checks/Gist/X fixture only."""
from copy import deepcopy
from datetime import timedelta
from importlib import import_module
import json

from freezegun import freeze_time
import pytest

from src.data import gpm_imerg as gpm, rainfall_observed as report
from src.orchestrator import posting
from src.two_bot import pipeline
from src.voice import safety
from tests import live_content_harness as h
from tests.nhc_advisory_pipeline_helpers import stage_fakes
from tests.test_gpm_imerg import _make_grid_bytes
from tests.test_rainfall_observed_report import NOW, TEXT


class Transport(h.Transport):
    def __init__(self, row):
        super().__init__()
        self.row = row
        self.rows = [row]
        self.amount = 180.5
        self.amounts_by_city = {}
        self.failure = None
        self.on_request = None
        self.calls = []
        self.intents_at_send = []

    def send(self, adapter, request, **options):
        if not request.url.startswith(gpm.DATAPOOL_BASE):
            if request.url == h.X_CREATE:
                self.intents_at_send.append(deepcopy(json.loads(self.gist["state.json"])["publish_ledger"]))
            return super().send(adapter, request, **options)
        assert request.method == "GET"
        assert request.url == gpm.DATAPOOL_BASE + "/" + gpm._imerg_relpath("late", NOW.date() - timedelta(days=1))
        self.calls.append(request.url)
        if self.on_request:
            self.on_request(len(self.calls))
        if self.failure:
            return h._reply(request, self.failure, b"invented unavailable NASA file")
        cells = {(0, gpm._lon_index(float(row["lon"])), gpm._lat_index(float(row["lat"]))):
                 self.amounts_by_city.get(row["city"], self.amount)
                 for row in self.rows}
        return h._reply(request, 200, _make_grid_bytes(cells))


@pytest.fixture
def world(monkeypatch, fresh_state):
    for key, value in {
        "ANTHROPIC_API_KEY": "invented-no-access", "GEMINI_API_KEY": "invented-no-access",
        "EARTHDATA_TOKEN": "invented-no-access", report.ENABLE_FLAG: "1",
        "THEHEAT_GPM_SOURCE": "datapool", "THEHEAT_OBSERVED_WEATHER_ONLY": "1",
        "THEHEAT_CRITIC_ENABLED": "1", "THEHEAT_CRITIC_REVISE_ENABLED": "0",
        "THEHEAT_WRITER_SAMPLES": "1", "THEHEAT_REFILL_ENABLED": "0",
        "THEHEAT_MAX_DRAFTS_PER_CYCLE": "1", "THEHEAT_AUTOMATIC_SELECTION_ONLY": "0",
        "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED": "1", "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1",
        "THEHEAT_AUTOMATIC_PUBLICATION_EPOCH": "invented-rainfall-epoch", "THEHEAT_PRODUCTION_PAUSED": "0",
        "GITHUB_EVENT_NAME": "schedule", "GITHUB_REF": "refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)
    row = next(x for x in gpm.load_cities() if x["city"] == "Paris" and x["country"] == "France")
    transport = Transport(row)
    transport.install(monkeypatch.setattr)
    monkeypatch.setattr(safety, "GEMINI_API_KEY", "invented-no-access")
    called = []
    stages = stage_fakes(called, copy=TEXT.split("\n")[0])
    monkeypatch.setattr(pipeline.writer, "write_tweet", stages[0])
    monkeypatch.setattr(pipeline, "run_safety_pipeline", safety.run_safety_pipeline)
    monkeypatch.setattr(safety, "check_llm", stages[1])
    monkeypatch.setattr(pipeline.fact_check, "fact_check", stages[2])
    monkeypatch.setattr(pipeline.critic, "critic_review", stages[3])
    module = import_module("src.orchestrator.run_alerts")
    kept = {"run_alerts", "run_gpm_imerg", "run_stage1_then_synthesis"}
    for name in vars(module):
        if name.startswith("run_") and name not in kept:
            monkeypatch.setattr(module, name, lambda *a, **kw: None)
    monkeypatch.setattr(module, "_process_cyclone_source", lambda *a, **kw: None)
    monkeypatch.setattr(module.open_meteo, "load_cities", lambda: transport.rows)
    return transport, fresh_state, {"id": "invented-ordinary-rainfall", "mode": "alerts", "sources": []}, called, stages, module


def collect(world):
    _, state, run, _, _, module = world
    with freeze_time(NOW, tick=True):
        return module.run_alerts(state, run)


def send(monkeypatch, world, at=NOW + timedelta(minutes=2)):
    from src.posting import twitter
    transport, state, _, _, _, _ = world
    transport.gist = {"state.json": json.dumps(state)}
    monkeypatch.setattr("src.state.GIST_ID", h.GIST_ID)
    monkeypatch.setattr("src.state.GITHUB_TOKEN", "invented-no-access")
    for key in ("API_KEY", "API_SECRET", "ACCESS_TOKEN", "ACCESS_SECRET"):
        monkeypatch.setattr(twitter, key, "invented-no-access")
    monkeypatch.setattr(posting, "run_safety_pipeline", safety.run_safety_pipeline)
    with freeze_time(at, tick=True):
        posting.process_due_drafts(state, {"sources": []})


@pytest.mark.parametrize("concurrent", [False, True])
@pytest.mark.parametrize("triage", [False, True])
def test_real_ordinary_modes_check_save_and_send_once(monkeypatch, world, concurrent, triage):
    transport, state, run, called, _, _ = world
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if concurrent else "0")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1" if triage else "0")
    assert collect(world) is state
    assert called == ["writer", "safety", "fact_check", "critic"], json.dumps(state.get("suppressions"), ensure_ascii=False)
    assert len(state["drafts"]) == 1
    draft = state["drafts"][0]
    assert draft["text"] == TEXT and len(draft["text"]) <= 200
    assert draft["type"] == report.KIND
    assert draft["approval_binding"]["mode"] == "auto"
    assert draft["review_binding"]["kind"] == "model"
    assert len(transport.calls) == 3
    send(monkeypatch, world)
    assert draft["status"] == "posted" and draft["tweet_id"] == "invented-x-1"
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    assert transport.intents_at_send[0][draft["event_id"]]["phase"] == "submitted"
    send(monkeypatch, world, NOW + timedelta(minutes=4))
    assert transport.x_posts == [TEXT]


@pytest.mark.parametrize("delivery,seconds_past_boundary,expected_writes", [
    ("confirmed", 1, 0), ("confirmed", 0, 1), ("confirmed_during_reread", 1, 0),
    ("unknown_create", 1, 0), ("unknown_upload", 1, 1),
])
def test_ordinary_rainfall_writes_only_if_spacing_fits_source_window(
    monkeypatch, world, delivery, seconds_past_boundary, expected_writes,
):
    from src.orchestrator import triage

    transport, state, run, called, stages, module = world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    ranked = []
    select = triage.select_survivors

    def observe_selection(bot_state, candidates, **kwargs):
        ranked.extend(candidate.legacy_type for candidate in candidates)
        return select(bot_state, candidates, **kwargs)

    monkeypatch.setattr(triage, "select_survivors", observe_selection)
    # Before the next IMERG daily file is due, the previous file expires at 12 UTC.
    cutoff = NOW.replace(hour=0) + report.MAX_AGE
    seen = (cutoff - timedelta(hours=2) + timedelta(seconds=seconds_past_boundary)).isoformat()
    if delivery.startswith("confirmed"):
        attempt = {"phase": "confirmed", "tweet_id": "123", "confirmed_at": seen}
    else:
        attempt = {"phase": "unknown", "at": seen,
                   "delivery_outcome": {"stage": delivery.split("_", 1)[1]}}

    def retain_delivery():
        state["publish_ledger"]["invented-unrelated-recent-delivery"] = attempt

    if delivery == "confirmed_during_reread":
        def after_request(number):
            if number == 2:
                retain_delivery()

        transport.on_request = after_request
    else:
        retain_delivery()

    with freeze_time(cutoff - timedelta(minutes=30), tick=True):
        assert module.run_alerts(state, run) is state

    assert stages[0].call_count == expected_writes
    assert not transport.x_posts
    assert len(state["drafts"]) == expected_writes
    assert ranked == ([report.KIND] if expected_writes or delivery == "confirmed_during_reread" else [])
    assert state["publish_ledger"] == {"invented-unrelated-recent-delivery": attempt}
    assert called == (["writer", "safety", "fact_check", "critic"] if expected_writes else [])
    if not expected_writes:
        assert len(transport.calls) == (2 if delivery == "confirmed_during_reread" else 1)
        assert any("rainfall_spacing_exceeds_source_window" in reason
                   for row in state["suppressions"] for reason in row["reasons"])


@pytest.mark.parametrize("route", ["ranked", "refill", "unranked"])
@pytest.mark.parametrize("reverse_input", [False, True])
def test_imerg_nomination_order_reaches_the_only_writer_slot(monkeypatch, world, route, reverse_input):
    from itertools import count

    transport, state, run, called, _, _ = world
    second = next(row for row in gpm.load_cities() if row["city"] == "Lyon" and row["country"] == "France")
    transport.rows = [transport.row, second]
    if reverse_input:
        transport.rows.reverse()
    transport.amounts_by_city = {"Paris": 305.2, "Lyon": 180.5}
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "0" if route == "unranked" else "1")
    monkeypatch.setenv("THEHEAT_REFILL_ENABLED", "1" if route == "refill" else "0")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    # Distinct enqueue clocks reproduce the inversion without timing dependence.
    ticks = count(1)
    monkeypatch.setattr("src.orchestrator.triage_queue._utc_now_iso",
                        lambda: (NOW + timedelta(microseconds=next(ticks))).isoformat())
    text = TEXT.replace("180.5", "305.2")
    writer = stage_fakes(called, copy=text.split("\n")[0])[0]
    monkeypatch.setattr(pipeline.writer, "write_tweet", writer)

    assert collect(world) is state

    nomination = next(row for row in run["sources"] if row["source"] == "gpm_imerg")
    details = nomination["details"]["rainfall_observed_report"]
    if route == "refill":
        assert details["reason"] == "rainfall_report_one_sample_required"
        assert details["queued"] == 0
        writer.assert_not_called()
        assert called == [] and state["drafts"] == [] and transport.x_posts == []
        return
    assert details["queued"] == 2
    writer.assert_called_once()
    selected = writer.call_args.args[0]
    assert selected.headline_metric["value"] == 305.2
    assert called == ["writer", "safety", "fact_check", "critic"]
    draft, = state["drafts"]
    assert draft["text"] == text and draft["approval_binding"]["mode"] == "auto"
    assert transport.x_posts == []


@pytest.mark.parametrize("arrival", ["before_nomination", "before_ranking", "during_reread"])
@pytest.mark.parametrize("recorded_day", ["current", "previous"])
@pytest.mark.parametrize("history_kind", ["legacy_point", "archived_grid"])
def test_imerg_point_day_history_survives_nomination_and_source_reread(
    monkeypatch, world, arrival, recorded_day, history_kind,
):
    from src.data import places, rainfall_grid

    transport, state, run, called, _, module = world
    paris = transport.row
    lyon = next(row for row in gpm.load_cities() if row["city"] == "Lyon" and row["country"] == "France")
    transport.rows = [paris, lyon]
    transport.amounts_by_city = {"Paris": 305.2, "Lyon": 180.5}
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    key = places.event_location_key(paris["city"], paris["country"], paris["lat"], paris["lon"])
    report_day = NOW.date() - timedelta(days=1)
    history_day = report_day - timedelta(days=int(recorded_day == "previous"))
    if history_kind == "archived_grid":
        column, row = gpm._lon_index(float(paris["lon"])), gpm._lat_index(float(paris["lat"]))
        alias = f" {rainfall_grid.EVENT_PREFIX}{column}_{row}_{history_day.isoformat()} "
        reason = "rainfall_same_cell_day_held"
    else:
        alias = f" gpm_precip_record_{key}_{history_day.isoformat()} "
        reason = "rainfall_legacy_point_day_held"
    record = {"phase": "unknown"}

    def retain_history():
        assert alias not in state["publish_ledger"]
        state["publish_ledger"][alias] = record.copy()

    if arrival == "before_nomination":
        retain_history()
    elif arrival == "before_ranking":
        run_source = module.run_gpm_imerg

        def collect_with_late_history(*args, **kwargs):
            run_source(*args, **kwargs)
            retain_history()

        monkeypatch.setattr(module, "run_gpm_imerg", collect_with_late_history)
    else:
        def after_request(number):
            if number == 2:
                retain_history()

        transport.on_request = after_request

    held = recorded_day == "current"
    peer_selected = held and arrival != "during_reread"
    text = TEXT.replace("Paris", "Lyon") if peer_selected else TEXT.replace("180.5", "305.2")
    writer = stage_fakes(called, copy=text.split("\n")[0])[0]
    monkeypatch.setattr(pipeline.writer, "write_tweet", writer)

    assert collect(world) is state
    nomination = next(row for row in run["sources"] if row["source"] == "gpm_imerg")
    early = held and arrival == "before_nomination"
    assert nomination["details"]["rainfall_observed_report"]["queued"] == (1 if early else 2)
    assert state["publish_ledger"] == {alias: record}
    assert transport.x_posts == []
    if held and arrival == "during_reread":
        writer.assert_not_called()
        assert len(transport.calls) == 2 and state["drafts"] == [] and called == []
    else:
        writer.assert_called_once()
        assert called == ["writer", "safety", "fact_check", "critic"]
        assert [draft["text"] for draft in state["drafts"]] == [text]
    matching_holds = [
        row for row in state["suppressions"]
        if any(reason in note for note in row["reasons"])
    ]
    assert len(matching_holds) == int(held and not early)


@pytest.mark.parametrize("same_day", [True, False])
def test_due_point_report_checks_later_grid_delivery_history(monkeypatch, world, same_day):
    from src.data import rainfall_grid

    transport, state, _, called, _, _ = world
    collect(world)
    draft, = state["drafts"]
    reading = transport.row
    column, row = gpm._lon_index(float(reading["lon"])), gpm._lat_index(float(reading["lat"]))
    report_day = NOW.date() - timedelta(days=1 if same_day else 2)
    prior_grid_id = f"{rainfall_grid.EVENT_PREFIX}{column}_{row}_{report_day.isoformat()}"
    state["posted_events"].append(prior_grid_id)
    calls_before_send = list(called)

    send(monkeypatch, world)

    if same_day:
        assert transport.x_posts == []
        assert draft.get("tweet_id") is None
        assert prior_grid_id in state["posted_events"]
        assert called == calls_before_send
    else:
        assert transport.x_posts == [TEXT]
        assert draft["status"] == "posted"


@pytest.mark.parametrize("outcome", ["not_sent", "unknown"])
def test_ordinary_rainfall_reuses_only_a_definitely_unsent_pending_slot(monkeypatch, world, outcome):
    transport, state, _, called, _, _ = world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    monkeypatch.setenv("THEHEAT_PENDING_TYPE_CAP", "1")
    monkeypatch.setenv("THEHEAT_PENDING_TTL_DAYS", "7")
    old = {
        "id": "invented-older-rainfall",
        "event_id": "invented-older-cell",
        "type": report.KIND,
        "status": "pending",
        "created_at": (NOW - timedelta(days=8)).isoformat(),
        "publish_outcome": outcome,
    }
    state["drafts"] = [deepcopy(old)]
    assert collect(world) is state
    if outcome == "unknown":
        assert state["drafts"] == [old]
        assert called == [] and transport.x_posts == []
        return
    retired, draft = state["drafts"]
    assert retired["id"] == old["id"] and retired["status"] == "rejected"
    assert called == ["writer", "safety", "fact_check", "critic"]
    assert draft["type"] == report.KIND and draft["approval_binding"]["mode"] == "auto"
    send(monkeypatch, world)
    assert draft["status"] == "posted" and transport.x_posts == [TEXT]


@pytest.mark.parametrize("history", [None, "ledger", "ledger-alias", "posted-alias", "draft-alias"])
def test_point_report_expiry_preserves_all_source_evidence(world, history):
    from src.orchestrator.triage import apply_rainfall_expired_auto_pending_sweep

    transport, state, _run, called, _stages, _module = world
    collect(world)
    [draft] = state["drafts"]
    bundle = draft["review_context"]["two_bot"]["bundle"]
    reading = bundle["raw_signal_dump"]["evidence"]["reading"]
    legacy = reading["event_id"]
    if history == "ledger":
        state["publish_ledger"][legacy] = {"phase": "unknown"}
    elif history == "ledger-alias":
        state["publish_ledger"][f" {legacy} "] = {"phase": "unknown"}
    elif history == "posted-alias":
        state["posted_events"].append(f" {legacy.replace('gpm_imerg_', 'gpm_precip_record_', 1)} ")
    elif history == "draft-alias":
        state["drafts"].append({"id": "legacy-point", "event_id": f" {legacy} ", "status": "pending"})
    before, calls = deepcopy(state), list(transport.calls)
    checks = list(called)
    assert apply_rainfall_expired_auto_pending_sweep(state, now=NOW + timedelta(days=1)) == int(history is None)
    if history is not None:
        assert state == before
    else:
        original, = before["drafts"]
        assert draft["status"] == "rejected"
        assert draft["rejected_reason"] == "rainfall_source_window_elapsed"
        assert draft["review_context"] == original["review_context"] and draft["text"] == original["text"]
        assert draft["review_binding"] == original["review_binding"] and "approval_binding" not in draft
        assert draft["decision_revision"] == original["decision_revision"] + 1
    assert transport.calls == calls and called == checks and transport.x_posts == []


@pytest.mark.parametrize("trigger", ["scheduled", "verified-catchup", "automatic-only"])
@pytest.mark.parametrize("disabled", [None, "THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED"])
@pytest.mark.parametrize("profile", ["gust", "contrast"])
def test_bare_airport_report_leaves_the_automatic_writer_attempt_for_observed_rainfall(
    monkeypatch, world, trigger, disabled, profile,
):
    from src.data import awc_gust as gust, awc_observed as awc
    from src.orchestrator.sources.awc_observed import run_awc_observed
    from src.two_bot import multisignal
    from tests import test_awc_gust as gust_fixture
    from tests import test_awc_observed_automatic as contrast_fixture

    transport, state, run, called, _, module = world
    airport_transport = gust_fixture.Transport() if profile == "gust" else contrast_fixture.Transport()
    at = NOW - timedelta(minutes=15)
    for row in airport_transport.rows:
        row[0] = row[0].replace("151200Z", at.strftime("%d%H%MZ"))
        row[2] = at.isoformat()
    rainfall_send = transport.send

    def send_fixture(adapter, request, **options):
        if request.url in {awc.METARS_URL, awc.STATIONS_URL}:
            return airport_transport.send(adapter, request, **options)
        return rainfall_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", send_fixture)
    monkeypatch.setattr(module, "run_awc_observed", run_awc_observed)
    monkeypatch.setenv(gust.ENABLE_FLAG, "1" if profile == "gust" else "0")
    monkeypatch.setenv(awc.ENABLE_FLAG, "1" if profile == "contrast" else "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_MULTISIGNAL_CONTEXT", "1")
    enrichment_batches = []
    attach = multisignal.attach_related_signals

    def capture_enrichment(queue):
        enrichment_batches.append([candidate.legacy_type for candidate in queue])
        return attach(queue)

    monkeypatch.setattr(multisignal, "attach_related_signals", capture_enrichment)
    if trigger != "scheduled":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
        monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "1")
    monkeypatch.setenv("THEHEAT_VERIFIED_AUTOMATIC_CATCHUP", "true" if trigger == "verified-catchup" else "false")
    if disabled:
        monkeypatch.setenv(disabled, "0")
    assert collect(world) is state

    airport = next(row for row in run["sources"] if row["source"] == "awc_observed")
    assert airport["observed"] == 1 and airport["promoted"] == 0
    holds = airport["details"].get("editorial_holds", [airport["details"].get("editorial_hold")])
    assert holds == [f"awc_{profile}_reader_context_unavailable"]
    assert len(airport_transport.awc_calls) == 2
    kind = gust.KIND if profile == "gust" else awc.KIND
    assert all(kind not in batch for batch in enrichment_batches)
    if disabled:
        assert called == [] and state["drafts"] == [] and transport.x_posts == []
        return
    # Point rainfall has its own source-bound context and never enters this pass.
    assert enrichment_batches == [[]]
    assert called == ["writer", "safety", "fact_check", "critic"]
    draft, = state["drafts"]
    assert draft["type"] == report.KIND and draft["approval_binding"]["mode"] == "auto"
    send(monkeypatch, world)
    assert draft["status"] == "posted" and transport.x_posts == [TEXT]


@pytest.mark.parametrize("triage", [False, True])
def test_three_qualified_points_never_buy_a_replacement_after_paid_failure(monkeypatch, world, triage):
    transport, state, _, called, _, _ = world
    transport.rows = [next(row for row in gpm.load_cities() if row["city"] == name)
                      for name in ("Paris", "Tokyo", "London")]
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1" if triage else "0")
    # This explicit writer failure consumes the operation's single attempt.
    # The lower-level model fixture still goes through the provider boundary.
    original = pipeline.writer.write_tweet
    def failed(*args, **kwargs):
        from src.two_bot.types import WriterResult
        original(*args, **kwargs)
        return WriterResult(None, "invented style refusal", "", None, None, "offline fixture")
    monkeypatch.setattr(pipeline.writer, "write_tweet", failed)
    collect(world)
    assert called == ["writer"]
    assert state["drafts"] == [] and transport.x_posts == []


@pytest.mark.parametrize("boundary", ["before-writer", "before-admission", "before-send"])
def test_actual_source_change_refuses_at_each_consequential_boundary(monkeypatch, world, boundary):
    transport, state, _, called, _, _ = world
    if boundary == "before-writer":
        transport.on_request = lambda n: setattr(transport, "amount", 181) if n == 2 else None
    elif boundary == "before-admission":
        transport.on_request = lambda n: setattr(transport, "amount", 181) if n == 3 else None
    collect(world)
    if boundary == "before-send":
        assert len(state["drafts"]) == 1
        transport.amount = 181
        send(monkeypatch, world)
        assert state["drafts"][0]["status"] != "posted"
    else:
        assert state["drafts"] == []
    assert called == ([] if boundary == "before-writer" else ["writer", "safety", "fact_check", "critic"])
    assert transport.x_posts == []


@pytest.mark.parametrize("stage", ["safety", "fact_check", "critic"])
def test_required_model_refusal_never_saves_or_sends(monkeypatch, world, stage):
    from src.two_bot.types import CriticResult, FactCheckResult
    transport, state, _, called, stages, _ = world
    index = {"safety": 1, "fact_check": 2, "critic": 3}[stage]
    def refuse(*args, **kwargs):
        stages[index](*args, **kwargs)
        return ((False, "invented required safety refusal") if stage == "safety" else
                FactCheckResult(False, ["invented unsupported claim"], "offline") if stage == "fact_check" else
                CriticResult(False, "weak_signal", "offline"))
    target, name = ((safety, "check_llm") if stage == "safety" else
                    (pipeline.fact_check, "fact_check") if stage == "fact_check" else
                    (pipeline.critic, "critic_review"))
    monkeypatch.setattr(target, name, refuse)
    collect(world)
    assert stage in called and called.count("writer") == 1
    assert state["drafts"] == [] and transport.x_posts == []


@pytest.mark.parametrize("change", ["text", "kind", "event", "flag", "checks", "expired", "unknown-send"])
def test_stale_edited_or_unapproved_draft_never_sends(monkeypatch, world, change):
    transport, state, _, _, _, _ = world
    collect(world)
    draft, = state["drafts"]
    at = NOW + timedelta(minutes=2)
    if change == "text":
        draft["text"] = draft["text"].replace("180.5", "190")
    elif change == "kind":
        draft["type"] = "all_time_high"
    elif change == "event":
        draft["event_id"] = "foreign-rainfall-event"
    elif change == "flag":
        monkeypatch.setenv(report.ENABLE_FLAG, "0")
    elif change == "checks":
        draft.pop("review_binding")
    elif change == "expired":
        at = NOW + timedelta(hours=21)
    else:
        state["publish_ledger"][draft["event_id"]] = {"phase": "submitted", "submitted_at": NOW.isoformat()}
    send(monkeypatch, world, at)
    assert transport.x_posts == [] and draft["status"] != "posted"


def test_retired_release_epoch_stops_before_any_writer_attempt(world):
    transport, state, _, called, _, _ = world
    state["publication_control"] = {"retired_epochs": ["invented-rainfall-epoch"]}
    collect(world)
    assert called == [] and state["drafts"] == [] and transport.x_posts == []


@pytest.mark.parametrize("boundary", ["before-writer", "before-admission"])
def test_retirement_after_nomination_never_buys_manual_copy_or_saves_it(monkeypatch, world, boundary):
    transport, state, _, called, stages, module = world
    def retire():
        state["publication_control"] = {"retired_epochs": ["invented-rainfall-epoch"]}
    if boundary == "before-writer":
        real = module._drain_and_write_triage_queue
        def drain(*args, **kwargs):
            retire()
            return real(*args, **kwargs)
        monkeypatch.setattr(module, "_drain_and_write_triage_queue", drain)
    else:
        def critic(*args, **kwargs):
            result = stages[3](*args, **kwargs)
            retire()
            return result
        monkeypatch.setattr(pipeline.critic, "critic_review", critic)
    collect(world)
    assert called == ([] if boundary == "before-writer" else ["writer", "safety", "fact_check", "critic"])
    assert state["drafts"] == [] and transport.x_posts == []


@pytest.mark.parametrize("flag", [report.ENABLE_FLAG, "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED",
                                 "THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "THEHEAT_CRITIC_ENABLED"])
def test_ordinary_disabled_profile_does_not_buy_manual_only_copy(monkeypatch, world, flag):
    transport, state, _, called, _, _ = world
    monkeypatch.setenv(flag, "0")
    collect(world)
    assert called == [] and state["drafts"] == [] and transport.x_posts == []


@pytest.mark.parametrize("country_named", [False, True])
def test_country_context_is_real_before_automatic_admission(monkeypatch, world, country_named):
    transport, state, _, called, _, _ = world
    transport.rows = [next(row for row in gpm.load_cities() if row["city"] == "Ahmedabad")]
    place = "Ahmedabad, India" if country_named else "Ahmedabad"
    body = TEXT.split("\n")[0].replace("Paris, France", place)
    monkeypatch.setattr(pipeline.writer, "write_tweet", stage_fakes(called, copy=body)[0])
    collect(world)
    if country_named:
        draft, = state["drafts"]
        assert called == ["writer", "safety", "fact_check", "critic"]
        assert draft["approval_binding"]["mode"] == "auto"
        assert draft["text"] == body + "\n" + report.SOURCE_URL
    else:
        assert called == ["writer"] and state["drafts"] == []
    assert transport.x_posts == []
