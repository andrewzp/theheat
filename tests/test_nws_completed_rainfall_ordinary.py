"""Invented NWS products through the shared alerts writer and X sender."""
from datetime import UTC, datetime, timedelta
from importlib import import_module
import json

from freezegun import freeze_time
import pytest

from src.commands.schema import utc_text
from src.data import nws_daily_climate as daily
from src.data import nws_completed_rainfall as source
from src.editorial.revisions import authorize_draft
from src.orchestrator import posting
from src.two_bot import pipeline
from src.voice import safety
from tests import live_content_harness as h
from tests.nhc_advisory_pipeline_helpers import stage_fakes
from tests.test_nws_daily_climate import PRODUCT, index_row, packet


NOW = datetime(2026, 9, 29, 16, tzinfo=UTC)
COPY = ("Camarillo Airport got 2.94 inches of rain Sep. 28, more than double the "
        "1.37-inch record for that day set in 1951, the NWS says.")


class Transport(h.Transport):
    def __init__(self, report):
        super().__init__()
        self.report = report
        self.url = json.loads(report)["@id"]
        self.calls = []
        self.replace_at = None
        self.replacement = packet(PRODUCT.replace("2.94R", "2.95R"))

    def send(self, adapter, request, **options):
        if request.url not in {daily._INDEX_URL, self.url}:
            return super().send(adapter, request, **options)
        assert request.method == "GET" and "Authorization" not in request.headers and options["proxies"] == {}
        self.calls.append(request.url)
        raw = self.report
        if self.replace_at is not None and self.calls.count(self.url) >= self.replace_at:
            raw = self.replacement
        return h._reply(request, 200, json.dumps({"@graph": [index_row(raw)]}).encode()
                        if request.url == daily._INDEX_URL else raw)


@pytest.fixture
def world(monkeypatch, fresh_state):
    for key, value in {
        "ANTHROPIC_API_KEY": "invented-no-access", "GEMINI_API_KEY": "invented-no-access",
        source.ENABLE_FLAG: "1", "THEHEAT_OBSERVED_WEATHER_ONLY": "1",
        "THEHEAT_CRITIC_ENABLED": "1", "THEHEAT_CRITIC_REVISE_ENABLED": "0",
        "THEHEAT_WRITER_SAMPLES": "1", "THEHEAT_REFILL_ENABLED": "0",
        "THEHEAT_MAX_DRAFTS_PER_CYCLE": "1", "THEHEAT_AUTOMATIC_SELECTION_ONLY": "0",
        "THEHEAT_GPM_OBSERVED_REPORT": "0", "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED": "1",
        "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1", "THEHEAT_AUTOMATIC_PUBLICATION_EPOCH": "invented-rainfall-record",
        "THEHEAT_PRODUCTION_PAUSED": "0", "GITHUB_EVENT_NAME": "schedule", "GITHUB_REF": "refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)
    transport = Transport(packet())
    transport.install(monkeypatch.setattr)
    monkeypatch.setattr(safety, "GEMINI_API_KEY", "invented-no-access")
    called = []
    stages = stage_fakes(called, copy=COPY)
    monkeypatch.setattr(pipeline.writer, "write_tweet", stages[0])
    monkeypatch.setattr(pipeline, "run_safety_pipeline", safety.run_safety_pipeline)
    monkeypatch.setattr(safety, "check_llm", stages[1])
    monkeypatch.setattr(pipeline.fact_check, "fact_check", stages[2])
    monkeypatch.setattr(pipeline.critic, "critic_review", stages[3])
    module = import_module("src.orchestrator.run_alerts")
    kept = {"run_alerts", "run_nws_completed_rainfall", "run_stage1_then_synthesis"}
    for name in vars(module):
        if name.startswith("run_") and name not in kept:
            monkeypatch.setattr(module, name, lambda *args, **kwargs: None)
    monkeypatch.setattr(module, "_process_cyclone_source", lambda *args, **kwargs: None)
    monkeypatch.setattr(module.open_meteo, "load_cities", list)
    return transport, fresh_state, {"id": "invented-nws-completed", "mode": "alerts", "sources": []}, called, module


def collect(world, at=NOW):
    _, state, run, _, module = world
    with freeze_time(at, tick=True):
        return module.run_alerts(state, run)


def send(monkeypatch, world, at=NOW + timedelta(minutes=2)):
    from src.posting import twitter

    transport, state, _, _, _ = world
    transport.gist = {"state.json": json.dumps(state)}
    monkeypatch.setattr("src.state.GIST_ID", h.GIST_ID)
    monkeypatch.setattr("src.state.GITHUB_TOKEN", "invented-no-access")
    for key in ("API_KEY", "API_SECRET", "ACCESS_TOKEN", "ACCESS_SECRET"):
        monkeypatch.setattr(twitter, key, "invented-no-access")
    monkeypatch.setattr(posting, "run_safety_pipeline", safety.run_safety_pipeline)
    with freeze_time(at, tick=True):
        posting.process_due_drafts(state, {"sources": []})


@pytest.mark.parametrize(("amount", "status", "note"), [
    ("T", "success", "Completed report has no marked record above twice its prior same-date value"),
    ("MM", "degraded", "nws_completed_rainfall_comparison_unavailable"),
    ("TR", "degraded", "nws_completed_rainfall_comparison_unavailable"),
])
def test_completed_trace_is_a_successful_run_without_a_candidate(world, amount, status, note):
    transport, state, run, called, _ = world
    transport.report = packet(PRODUCT.replace("2.94R", amount, 1))
    assert collect(world) is state
    [row] = [row for row in run["sources"] if row["source"] == source.SOURCE_KEY]
    assert (row["status"], row["note"]) == (status, note)
    assert transport.calls == [daily._INDEX_URL, transport.url]
    assert not called and not state["drafts"] and not transport.x_posts


@pytest.mark.parametrize("amount", ["T", "2.94", "2.94R"])
def test_future_receipt_cannot_count_as_a_healthy_source_run(world, monkeypatch, amount):
    transport, state, run, called, _ = world
    transport.report = packet(PRODUCT.replace("2.94R", amount, 1))
    read = daily._fetch_api_response

    def future_receipt(url):
        raw, _ = read(url)
        return raw, utc_text(NOW + timedelta(minutes=2))

    monkeypatch.setattr(daily, "_fetch_api_response", future_receipt)
    assert collect(world) is state
    [row] = [row for row in run["sources"] if row["source"] == source.SOURCE_KEY]
    assert (row["status"], row["note"]) == ("degraded", "nws_completed_rainfall_capture_clock")
    assert transport.calls == [daily._INDEX_URL, transport.url]
    assert not called and not state["drafts"] and not transport.x_posts


@pytest.mark.parametrize("concurrent", [False, True])
@pytest.mark.parametrize("triage", [False, True])
def test_ordinary_collector_through_confirmed_sender(monkeypatch, world, concurrent, triage):
    transport, state, run, called, _ = world
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if concurrent else "0")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1" if triage else "0")
    assert collect(world) is state
    assert called == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    assert len(state["drafts"]) == 1
    draft = state["drafts"][0]
    final = f"{COPY}\n{transport.url}"
    assert draft["type"] == source.KIND and draft["text"] == final and len(final) <= 200
    assert draft["approval_binding"]["mode"] == "auto"
    assert [row["promoted"] for row in run["sources"] if row["source"] == source.SOURCE_KEY] == [1]
    assert transport.calls == [daily._INDEX_URL, transport.url] * 3
    send(monkeypatch, world)
    assert draft["status"] == "posted" and draft["tweet_id"] == "invented-x-1"
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    send(monkeypatch, world, at=NOW + timedelta(minutes=4))
    assert transport.x_posts == [final]


@pytest.mark.parametrize("at", [2, 3, 4])
def test_revision_change_holds_before_writer_admission_or_send(monkeypatch, world, at):
    transport, state, _, called, _ = world
    transport.replace_at = at
    collect(world)
    if at == 4:
        assert len(state["drafts"]) == 1
        send(monkeypatch, world)
    else:
        assert state["drafts"] == []
    assert called.count("writer") == (0 if at == 2 else 1)
    assert transport.x_posts == []


@pytest.mark.parametrize("setting,value", [(source.ENABLE_FLAG, "0"),
    ("THEHEAT_MAX_DRAFTS_PER_CYCLE", "2"), ("THEHEAT_REFILL_ENABLED", "1"),
    ("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "0"), ("THEHEAT_PRODUCTION_PAUSED", "1")])
def test_disabled_profile_never_reads_or_generates(monkeypatch, world, setting, value):
    transport, state, _, called, _ = world
    monkeypatch.setenv(setting, value)
    collect(world)
    assert transport.calls == called == state["drafts"] == []


def test_qualified_but_modest_station_record_does_not_take_the_slot(world):
    transport, state, run, called, _ = world
    transport.report = packet(PRODUCT.replace("2.94R", "1.39R"))
    collect(world)
    assert transport.calls == [daily._INDEX_URL, transport.url]
    assert called == state["drafts"] == []
    assert next(row for row in run["sources"] if row["source"] == source.SOURCE_KEY)["status"] == "success"


def test_explicit_automatic_age_cap_applies_before_writer(monkeypatch, world):
    transport, state, run, called, _ = world
    monkeypatch.setenv("THEHEAT_AUTOSHIP_MAX_AGE_H", "4")
    collect(world)
    assert transport.calls == [daily._INDEX_URL, transport.url] and called == state["drafts"] == []
    row = next(row for row in run["sources"] if row["source"] == source.SOURCE_KEY)
    assert row["note"] == "nws_completed_rainfall_automatic_age_exceeded"


def test_retired_state_releases_no_source_or_model(world):
    transport, state, _, called, _ = world
    state["publication_control"] = {"retired_epochs": ["invented-rainfall-record"]}
    collect(world)
    assert transport.calls == called == state["drafts"] == []


@pytest.mark.parametrize("at", [2, 3])
@pytest.mark.parametrize("change", ["retired", "not_sent"])
def test_loaded_authority_change_during_source_reread_holds_draft(monkeypatch, world, at, change):
    transport, state, _, called, _ = world
    event_id = f"nws-lox-cli:cma:{daily.parse_capture(transport.report).day.isoformat()}"
    original_send = transport.send
    changed = []

    def intercepted(adapter, request, **options):
        reply = original_send(adapter, request, **options)
        if request.url == transport.url and transport.calls.count(transport.url) == at:
            if change == "retired":
                state["publication_control"] = {"retired_epochs": ["invented-rainfall-record"]}
            else:
                state.setdefault("publish_ledger", {})[event_id] = {"phase": "not_sent"}
            changed.append(change)
        return reply

    monkeypatch.setattr(transport, "send", intercepted)
    transport.install(monkeypatch.setattr)
    collect(world)
    assert changed == [change]
    assert called == ([] if at == 2 else ["writer", "safety", "fact_check", "critic"])
    assert not state["drafts"] and not transport.x_posts
    if change == "retired":
        assert state["publication_control"]["retired_epochs"] == ["invented-rainfall-record"]
    else:
        assert state["publish_ledger"][event_id]["phase"] == "not_sent"


def test_alternate_rainfall_holds_retained_non_send(world):
    from src.orchestrator.triage_queue import _alternate_pre_writer_hold

    _, state, run, called, module = world
    with freeze_time(NOW, tick=True):
        module.run_nws_completed_rainfall(state, run)
        candidate, = state["_triage_queue"]
        state.setdefault("publish_ledger", {})[candidate.event_id] = {"phase": "not_sent"}
        assert _alternate_pre_writer_hold(state, candidate) == (
            "nws_completed_rainfall_source", "nws_completed_rainfall_event_retained",
        )
    assert not called


def coastal_peer(monkeypatch, world, *, observation_hour=None):
    from src.data import water_levels
    from src.orchestrator.sources.co_ops import run_water_levels
    from tests.test_coastal_observed_automatic import COPY as COASTAL_COPY
    from tests.test_coastal_observed_automatic import STATION, Transport as CoastalTransport

    transport, _state, _run, _called, module = world
    monkeypatch.setattr(water_levels, "STATIONS", [STATION])
    monkeypatch.setattr(module, "run_water_levels", run_water_levels)
    coastal = CoastalTransport()
    hour = observation_hour or NOW.replace(hour=15)
    for product, rows in ((coastal.observed, "data"), (coastal.predicted, "predictions")):
        for row in product[rows]:
            row["t"] = row["t"].replace("2026-11-13 07:", hour.strftime("%Y-%m-%d %H:"))

    nws_send = transport.send

    def send_fixture(adapter, request, **options):
        route = coastal.send if request.url.startswith(water_levels.COOPS_URL) else nws_send
        return route(adapter, request, **options)

    monkeypatch.setattr(transport, "send", send_fixture)
    transport.install(monkeypatch.setattr)
    observed = (hour + timedelta(minutes=24)).strftime("%H:%M UTC on %d %b")
    return COASTAL_COPY.replace("07:24 UTC on 13 Nov", observed)


@pytest.mark.parametrize("triage", [False, True])
def test_retained_nws_candidate_leaves_only_writer_slot_for_coastal_report(monkeypatch, world, triage):
    transport, state, run, called, module = world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1" if triage else "0")
    writer, *_ = stage_fakes(called, copy=coastal_peer(monkeypatch, world))
    monkeypatch.setattr(pipeline.writer, "write_tweet", writer)
    nominate = module.run_nws_completed_rainfall

    def nominate_then_retain(*args, **kwargs):
        nominate(*args, **kwargs)
        candidate = next(row for row in state["_triage_queue"] if row.source == source.SOURCE_KEY)
        state["publish_ledger"][candidate.event_id] = {"phase": "not_sent"}
        # Reproduce both a legacy first-row selection and score-capped
        # selection with the ineligible NWS candidate ahead of the peer.
        queue = state["_triage_queue"]
        assert len(queue) == 2 and candidate.score.total > next(row.score.total for row in queue if row is not candidate)
        queue.remove(candidate)
        queue.insert(0, candidate)

    monkeypatch.setattr(module, "run_nws_completed_rainfall", nominate_then_retain)
    collect(world)
    assert called == ["writer", "safety", "fact_check", "critic"]
    draft, = state["drafts"]
    assert draft["type"] == "coastal_observed_report"
    rows = {row["source"]: row for row in run["sources"]}
    assert rows[source.SOURCE_KEY]["promoted"] == rows["water_levels"]["promoted"] == 1
    assert rows[source.SOURCE_KEY].get("writer_attempted", 0) == 0
    assert rows["water_levels"]["writer_attempted"] == 1
    assert transport.calls == [daily._INDEX_URL, transport.url]
    held, = (row for row in state["suppressions"] if row["source"] == source.SOURCE_KEY)
    assert held["stage"] == "nws_completed_rainfall_source"
    assert held["reasons"] == ["pre-writer: nws_completed_rainfall_event_retained"]
    assert not transport.x_posts
    send(monkeypatch, world)
    assert draft["tweet_id"] == "invented-x-1"
    assert transport.x_posts == [draft["text"]]


def scheduled_selection(monkeypatch, run_attempt="1"):
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_POST_COLLECTION_SENDER": "1",
        "THEHEAT_CONCURRENT_SOURCES": "0",
        "GITHUB_ACTOR": "github-actions[bot]", "GITHUB_TRIGGERING_ACTOR": "github-actions[bot]",
        "GITHUB_REPOSITORY": "andrewzp/theheat", "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": run_attempt,
        "GITHUB_WORKFLOW_REF": "andrewzp/theheat/.github/workflows/bot.yml@refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)


@pytest.mark.parametrize(("workflow", "change"), [
    ("schedule", None), ("recovery", None), ("schedule", "rerun"), ("schedule", "expired_peer"),
    ("schedule", "add_intent"), ("recovery", "remove_intent"),
])
def test_completed_rainfall_cutoff_keeps_one_current_alternate(monkeypatch, world, workflow, change):
    from src.orchestrator import triage

    transport, state, run, called, module = world
    scheduled_selection(monkeypatch)
    monkeypatch.setenv("THEHEAT_ENGAGEMENT_WINDOW_ENABLED", "0")
    if workflow == "recovery":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
        monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "1")
        monkeypatch.setenv("THEHEAT_VERIFIED_AUTOMATIC_CATCHUP", "true")
    cutoff = daily.parse_capture(transport.report).deadline
    started = cutoff - timedelta(minutes=6)
    coastal_hour = cutoff - timedelta(hours=1)
    peer_copy = coastal_peer(monkeypatch, world, observation_hour=coastal_hour)
    peer_writer, *_ = stage_fakes(called, copy=peer_copy)
    nws_writer = pipeline.writer.write_tweet

    def write(bundle, *args, **kwargs):
        writer = nws_writer if bundle.signal_kind == source.KIND else peer_writer
        return writer(bundle, *args, **kwargs)

    selected = []
    select = triage.select_survivors
    monkeypatch.setattr(pipeline.writer, "write_tweet", write)
    run["started_at"] = started.isoformat()
    with freeze_time(started) as clock:
        def move_after_selection(*args, **kwargs):
            choices = select(*args, **kwargs)
            selected.extend(row.legacy_type for row in choices)
            if selected == [source.KIND]:
                clock.move_to(cutoff - timedelta(seconds=30))
            elif change == "expired_peer":
                clock.move_to(coastal_hour + timedelta(hours=6, minutes=25))
            elif change == "rerun":
                monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
            elif change == "add_intent":
                monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "1")
            elif change == "remove_intent":
                monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0")
            return choices

        monkeypatch.setattr(triage, "select_survivors", move_after_selection)
        assert module.run_alerts(state, run) is state

    assert selected == [source.KIND, "coastal_observed_report"], (selected, state["suppressions"])
    rows = {row["source"]: row for row in run["sources"]}
    assert rows[source.SOURCE_KEY]["promoted"] == rows["water_levels"]["promoted"] == 1
    assert rows[source.SOURCE_KEY]["writer_attempted"] == 0
    assert rows["water_levels"]["writer_attempted"] == rows["water_levels"]["drafted"] == int(change is None)
    assert transport.calls == [daily._INDEX_URL, transport.url]
    assert transport.x_posts == []
    [held] = [row for row in state["suppressions"] if row["source"] == source.SOURCE_KEY]
    assert held["reasons"] == ["nws_completed_rainfall_window_closed"]
    if change is None:
        assert called == ["writer", "safety", "fact_check", "critic"]
        [draft] = state["drafts"]
        assert draft["type"] == "coastal_observed_report"
        send(monkeypatch, world, at=cutoff + timedelta(minutes=2))
        send(monkeypatch, world, at=cutoff + timedelta(minutes=4))
        assert transport.x_posts == [draft["text"]]
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    else:
        assert called == state["drafts"] == []
        [peer_hold] = [row for row in state["suppressions"] if row["source"] == "water_levels"]
        expected = "coastal_source_expired" if change == "expired_peer" else "source_alternate_context_changed"
        assert peer_hold["reasons"] == [f"pre-writer: {expected}"]


@pytest.mark.parametrize("visible", ["before_ranking", "after_reread", "changed_reread", "still_fits"])
def test_rainfall_post_spacing_only_spends_when_the_window_can_fit(monkeypatch, world, visible):
    transport, state, run, called, _ = world
    scheduled_selection(monkeypatch)
    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
    monkeypatch.setenv("THEHEAT_ENGAGEMENT_WINDOW_ENABLED", "0")
    cutoff = daily.parse_capture(transport.report).deadline
    started = cutoff - timedelta(minutes=6)
    coast_copy = coastal_peer(monkeypatch, world, observation_hour=cutoff - timedelta(hours=1))
    peer_writer, *_ = stage_fakes(called, copy=coast_copy)
    nws_writer = pipeline.writer.write_tweet

    def write(bundle, *args, **kwargs):
        selected = nws_writer if bundle.signal_kind == source.KIND else peer_writer
        return selected(bundle, *args, **kwargs)

    def retain_confirmation():
        previous = cutoff - timedelta(hours=2, seconds=int(visible == "still_fits"))
        state["publish_ledger"]["earlier-post"] = {
            "phase": "confirmed", "confirmed_at": previous.isoformat(), "tweet_id": "123456789",
        }

    if visible in {"after_reread", "changed_reread"}:
        if visible == "changed_reread":
            transport.replace_at = 2
        original_send = transport.send

        def record_during_reread(adapter, request, **options):
            response = original_send(adapter, request, **options)
            if request.url == transport.url and transport.calls.count(transport.url) == 2:
                retain_confirmation()
            return response

        monkeypatch.setattr(transport, "send", record_during_reread)
        transport.install(monkeypatch.setattr)
    else:
        retain_confirmation()
    monkeypatch.setattr(pipeline.writer, "write_tweet", write)
    run["started_at"] = started.isoformat()
    assert collect(world, at=started) is state
    rows = {row["source"]: row for row in run["sources"]}
    assert rows[source.SOURCE_KEY]["writer_attempted"] == int(visible == "still_fits")
    if visible == "changed_reread":
        assert rows["water_levels"]["writer_attempted"] == 0
        assert called == state["drafts"] == transport.x_posts == []
        [hold] = [row for row in state["suppressions"] if row["source"] == source.SOURCE_KEY]
        assert hold["reasons"] == ["nws_completed_rainfall_source_changed"]
        return
    assert rows["water_levels"]["writer_attempted"] == int(visible != "still_fits")
    assert called == ["writer", "safety", "fact_check", "critic"]
    assert not transport.x_posts
    [draft] = state["drafts"]
    if visible == "before_ranking":
        assert rows[source.SOURCE_KEY]["note"] == "nws_completed_rainfall_spacing_exceeds_source_window"
        assert rows[source.SOURCE_KEY]["promoted"] == 0
        assert transport.calls == [daily._INDEX_URL, transport.url]
    elif visible == "after_reread":
        [hold] = [row for row in state["suppressions"] if row["source"] == source.SOURCE_KEY]
        assert hold["reasons"] == ["nws_completed_rainfall_spacing_exceeds_source_window"]
        assert transport.calls == [daily._INDEX_URL, transport.url] * 2
    if visible == "still_fits":
        assert draft["type"] == source.KIND
        send(monkeypatch, world, at=cutoff - timedelta(seconds=1))
    else:
        assert draft["type"] == "coastal_observed_report"
        send(monkeypatch, world, at=cutoff + timedelta(minutes=2))
    assert transport.x_posts == [draft["text"]]
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"


@pytest.mark.parametrize("late_by", [0, 1])
def test_rainfall_spacing_uses_the_earlier_inclusive_automatic_age_limit(monkeypatch, world, late_by):
    transport, state, _, called, _ = world
    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
    monkeypatch.setenv("THEHEAT_AUTOSHIP_MAX_AGE_H", "8")
    with freeze_time(NOW):
        bundle, _ = source.capture_current()
        assert bundle is not None
        issue = daily.parse_capture(transport.report).issue
        state["publish_ledger"]["earlier-post"] = {
            "phase": "confirmed", "tweet_id": "123456789",
            "confirmed_at": (issue + timedelta(hours=6, seconds=late_by)).isoformat(),
        }
        hold = source.bundle_hold(bundle, clock=lambda: NOW, pending_delay=True, bot_state=state)
    assert hold == (source.SPACING_WINDOW_SHORT if late_by else None)
    assert not called and not transport.x_posts


@pytest.mark.parametrize(("day_slots", "crosses_utc_midnight", "expected_writes"), [
    (6, False, 0), (6, True, 1), (5, False, 1),
])
def test_rainfall_confirmed_daily_cap_respects_the_source_day(
    monkeypatch, world, day_slots, crosses_utc_midnight, expected_writes,
):
    transport, state, run, called, _ = world
    monkeypatch.setenv("THEHEAT_ENGAGEMENT_WINDOW_ENABLED", "0")
    cutoff = daily.parse_capture(transport.report).deadline
    start = cutoff - timedelta(hours=8 if crosses_utc_midnight else 1)
    run["started_at"] = start.isoformat()
    state["daily_tweet_count"] = {start.date().isoformat(): day_slots}
    if day_slots == 5:
        state["publish_ledger"]["possible-sixth"] = {
            "phase": "unknown", "at": (start - timedelta(hours=3)).isoformat(),
            "delivery_outcome": {"stage": "create"},
        }
    assert collect(world, at=start) is state
    row = next(item for item in run["sources"] if item["source"] == source.SOURCE_KEY)
    assert row["writer_attempted"] == row["drafted"] == expected_writes
    if not expected_writes:
        assert row["note"] == "nws_completed_rainfall_daily_cap_exceeds_source_window"
        assert not called and transport.calls == [daily._INDEX_URL, transport.url]
    else:
        assert called == ["writer", "safety", "fact_check", "critic"]
        [draft] = state["drafts"]
        send(monkeypatch, world, at=start + timedelta(minutes=2))
        assert draft["status"] == "pending" and transport.x_posts == []
        if crosses_utc_midnight:
            send(monkeypatch, world, at=cutoff - timedelta(hours=6))
            assert transport.x_posts == [draft["text"]]


@pytest.mark.parametrize(("failure", "product_read", "run_attempt", "uses_peer"), [
    (503, 2, "1", True), (429, 2, "1", True), ("index", 2, "1", True), (404, 2, "1", False),
    ("malformed", 2, "1", False), ("changed", 2, "1", False),
    (503, 2, "2", False), (503, 3, "1", False),
])
def test_completed_nws_reread_failure_preserves_only_the_unused_writer_slot(
    monkeypatch, world, failure, product_read, run_attempt, uses_peer,
):
    transport, state, run, called, _module = world
    scheduled_selection(monkeypatch, run_attempt)
    copy = coastal_peer(monkeypatch, world)
    peer_writer, *_ = stage_fakes(called, copy=copy)
    nws_writer = pipeline.writer.write_tweet

    def write(bundle, *args, **kwargs):
        writer = nws_writer if bundle.signal_kind == source.KIND else peer_writer
        return writer(bundle, *args, **kwargs)

    save_reply = transport.send

    def unavailable(adapter, request, **options):
        reply = save_reply(adapter, request, **options)
        if failure == "index" and request.url == daily._INDEX_URL and transport.calls.count(request.url) == 2:
            return h._reply(request, 503, b"invented index outage")
        if request.url == transport.url and transport.calls.count(transport.url) == product_read:
            if failure == "changed":
                return h._reply(request, 200, transport.replacement)
            if failure == "malformed":
                return h._reply(request, 200, b"{")
            return h._reply(request, failure, b"invented HTTP refusal")
        return reply

    monkeypatch.setattr(transport, "send", unavailable)
    transport.install(monkeypatch.setattr)
    monkeypatch.setattr(pipeline.writer, "write_tweet", write)
    collect(world)
    rows = {row["source"]: row for row in run["sources"]}
    nws, coastal = rows[source.SOURCE_KEY], rows["water_levels"]
    assert nws["promoted"] == coastal["promoted"] == 1
    assert nws.get("writer_attempted", 0) == int(product_read == 3)
    assert coastal.get("writer_attempted", 0) == coastal["drafted"] == int(uses_peer)
    assert len(transport.calls) == 2 * product_read - int(failure == "index") and not transport.x_posts
    assert called == (["writer", "safety", "fact_check", "critic"] if uses_peer or product_read == 3 else [])
    if uses_peer:
        [draft] = state["drafts"]
        assert draft["type"] == "coastal_observed_report"
        [hold] = [row for row in state["suppressions"] if row["source"] == source.SOURCE_KEY]
        assert hold["run_id"] == run["id"] and hold["reasons"] == ["nws_completed_rainfall_transport_unavailable"]
        send(monkeypatch, world)
        assert transport.x_posts == [draft["text"]]
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    else:
        assert state["drafts"] == []


@pytest.mark.parametrize("index_change", ["replacement", "changed_issue", "unread_newer", "changed_to_partial"])
def test_new_index_evidence_is_not_a_transport_alternate(monkeypatch, world, index_change):
    from tests.test_nws_daily_climate import PARTIAL_ID

    transport, state, run, called, _module = world
    scheduled_selection(monkeypatch)
    coast_copy = coastal_peer(monkeypatch, world)
    writer, *_ = stage_fakes(called, copy=coast_copy)
    monkeypatch.setattr(pipeline.writer, "write_tweet", writer)
    exact = index_row(transport.report)
    replacement = {**exact, "id": PARTIAL_ID, "@id": exact["@id"].replace(exact["id"], PARTIAL_ID)}
    moved = {**exact, "issuanceTime": "2026-09-29T09:51:00Z"}
    later_index = {
        "replacement": [replacement], "changed_issue": [moved],
        "unread_newer": [{**replacement, "issuanceTime": moved["issuanceTime"]}, exact],
        "changed_to_partial": [exact, {**replacement, "issuanceTime": "2026-09-29T08:01:00Z"}],
    }[index_change]
    send_fixture = transport.send
    network_calls = []

    def intercept(adapter, request, **options):
        network_calls.append(request.url)
        if request.url == daily._INDEX_URL and network_calls.count(request.url) == 2:
            return h._reply(request, 200, json.dumps({"@graph": later_index}).encode())
        if (index_change == "changed_to_partial" and request.url == transport.url
                and network_calls.count(request.url) == 2):
            partial = (PRODUCT.replace("SEPTEMBER 28", "SEPTEMBER 29").replace("YESTERDAY", "TODAY")
                       .replace("CLIMATE NORMAL", "VALID TODAY AS OF 0100 AM LOCAL TIME.\nCLIMATE NORMAL"))
            return h._reply(request, 200, packet(partial))
        if request.url == replacement["@id"] or request.url == transport.url and network_calls.count(request.url) == 2:
            return h._reply(request, 503, b"invented failure after index changed")
        return send_fixture(adapter, request, **options)

    monkeypatch.setattr(transport, "send", intercept)
    transport.install(monkeypatch.setattr)
    collect(world)
    assert state["drafts"] == called == transport.x_posts == []
    rows = {row["source"]: row for row in run["sources"]}
    assert rows[source.SOURCE_KEY]["promoted"] == rows["water_levels"]["promoted"] == 1
    [hold] = [row for row in state["suppressions"] if row["source"] == source.SOURCE_KEY]
    expected = "unavailable" if index_change == "unread_newer" else "source_changed"
    assert hold["reasons"] == [f"nws_completed_rainfall_{expected}"]
    assert network_calls.count(transport.url) == 1 + int(index_change == "changed_to_partial")
    assert network_calls.count(replacement["@id"]) == int(index_change == "unread_newer")


@pytest.mark.parametrize("retired", [False, True])
def test_manual_binding_cannot_send_automatic_only_source(monkeypatch, world, retired):
    transport, state, _, called, _ = world
    collect(world)
    draft, = state["drafts"]
    with freeze_time(NOW + timedelta(minutes=2), tick=True):
        authorize_draft(draft, "manual", "invented-manual-intent")
        draft.update(status="approved", publish_intent_id="invented-manual-intent")
        if retired:
            state["publication_control"] = {"retired_epochs": ["invented-rainfall-record"]}
        monkeypatch.setenv("DRAFT_ID", draft["id"])
        monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
        monkeypatch.setenv("THEHEAT_SENDER_TEXT_SOURCE", "state")
        monkeypatch.setenv("TWEET_TEXT", "")
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
        # Reproduce the missing pause environment of the general manual override.
        monkeypatch.delenv("THEHEAT_PRODUCTION_PAUSED", raising=False)
        posting.run_manual_tweet(state, {"sources": []})
    assert called == ["writer", "safety", "fact_check", "critic"] and len(transport.calls) == 6
    assert transport.x_posts == [] and "nws_completed_rainfall_automatic_text_only" in draft["post_error"]
