"""Invented NOAA bytes → actual checks/arming/Gist sender; no live model or X."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
from urllib.parse import parse_qs, urlsplit

from freezegun import freeze_time
import pytest

from src.data import coastal_observed as source
from src.data import water_levels as wl
from src.editorial import revisions
from src.orchestrator import posting, triage
from src.orchestrator.candidate_budget import CandidateBudget
from src.orchestrator.sources import co_ops
from src.orchestrator.suppression import _suppression_context
from src.orchestrator.triage_queue import _drain_and_write_triage_queue
from src.two_bot import fact_check, pipeline
from src.two_bot.fact_check import fact_check as required_fact_check
from src.two_bot.types import MemorySlice
from src.two_bot.writer import write_tweet
from src.voice import safety
from tests import live_content_harness as h
from tests.nhc_advisory_pipeline_helpers import stage_fakes
from tests.test_coastal_observed_provenance import NOW, STATION, payloads

COPY = "Invented Gauge stood 2.1 m above the predicted tide at 07:24 UTC on 13 Nov, NOAA’s preliminary reading shows."
PANAMA_CITY = next(station for station in wl.STATIONS if station[0] == "8729108")


class Transport(h.Transport):
    """Real query/HTTP/parser seams; the supplied bytes are explicitly invented."""

    def __init__(self):
        super().__init__()
        self.station = STATION
        self.observed, self.predicted = payloads()
        self.coastal_calls = []
        self.failure = None
        self.before_reply = None
        self.intents_at_send = []

    def send(self, adapter, request, **options):
        parts = urlsplit(request.url)
        if f"{parts.scheme}://{parts.netloc}{parts.path}" != wl.COOPS_URL:
            if request.url == h.X_CREATE:
                saved = json.loads(self.gist["state.json"])
                self.intents_at_send.append(deepcopy(saved["publish_ledger"]))
            return super().send(adapter, request, **options)
        assert request.method == "GET"
        query = {k: v[0] for k, v in parse_qs(parts.query).items()}
        self.coastal_calls.append(query)
        assert query["station"] == self.station[0]
        assert (query["datum"], query["time_zone"], query["units"]) == ("MLLW", "gmt", "metric")
        if self.before_reply:
            self.before_reply()
        if self.failure:
            return h._reply(request, self.failure, b'{"error":"invented source outage"}')
        key, payload = (("data", self.observed) if query["product"] == "water_level"
                        else ("predictions", self.predicted))
        body = deepcopy(payload)
        lo, hi = query["begin_date"], query["end_date"]
        body[key] = [row for row in body[key] if lo <= row["t"].replace("-", "") <= hi]
        return h._reply(request, 200, json.dumps(body).encode())


@pytest.fixture
def world(monkeypatch, fresh_state):
    for key, value in {
        "ANTHROPIC_API_KEY": "invented-no-access", "GEMINI_API_KEY": "invented-no-access",
        "THEHEAT_OBSERVED_WEATHER_ONLY": "1", "THEHEAT_CRITIC_ENABLED": "1",
        "THEHEAT_CRITIC_REVISE_ENABLED": "0", "THEHEAT_WRITER_SAMPLES": "1",
        "THEHEAT_TRIAGE_ENABLED": "0", "THEHEAT_REFILL_ENABLED": "0",
        "THEHEAT_MAX_DRAFTS_PER_CYCLE": "1", "THEHEAT_AUTOMATIC_SELECTION_ONLY": "1",
        "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED": "1", "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1",
        "THEHEAT_AUTOMATIC_PUBLICATION_EPOCH": "invented-observed-epoch",
        "THEHEAT_PRODUCTION_PAUSED": "0", "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(wl, "STATIONS", [STATION])
    monkeypatch.setattr(safety, "GEMINI_API_KEY", "invented-no-access")
    transport = Transport()
    transport.install(monkeypatch.setattr)
    called = []
    stages = stage_fakes(called, copy=COPY)
    monkeypatch.setattr(pipeline.writer, "write_tweet", stages[0])
    monkeypatch.setattr(pipeline, "run_safety_pipeline", safety.run_safety_pipeline)
    monkeypatch.setattr(safety, "check_llm", stages[1])
    monkeypatch.setattr(pipeline.fact_check, "fact_check", stages[2])
    monkeypatch.setattr(pipeline.critic, "critic_review", stages[3])
    run = {"id": "invented-coastal-auto", "mode": "alerts", "sources": []}
    return transport, fresh_state, run, called, stages


def collect(world, *, now=NOW):
    transport, state, run, called, stages = world
    with freeze_time(now):
        co_ops.run_water_levels(state, run)
    return state["_triage_queue"][0].bundle


def test_coastal_checker_distinguishes_a_tide_reference_from_future_weather(world):
    bundle = collect(world)
    unchanged = bundle.to_dict()
    text = COPY + "\n" + source.citation(STATION[0])
    with freeze_time(NOW):
        assert fact_check.local_rejection(text, [], bundle, world[1]) is None
    request = fact_check.prepare_request(text, bundle, verification_date=NOW.date())
    contents = request["contents"]
    assert contents.count("COASTAL GAUGE CHECK") == 1
    assert "same gauge, time and datum" in contents
    assert "reference for a completed gauge reading" in contents
    assert "observed_m minus predicted_tide_m" in contents
    assert "future water levels" in contents
    assert "TWEET DRAFT:\n" + text + "\n" in contents
    assert bundle.to_dict() == unchanged


def test_expiry_during_safety_is_a_local_recheck_not_a_model_verdict(world, monkeypatch, capsys):
    bundle = collect(world)
    _, state, _, called, stages = world
    expires = datetime.fromisoformat(bundle.when) + source.MAX_AGE

    def no_fact_provider(*args, **kwargs):
        pytest.fail("An expired coastal sample reached the factual-check provider")

    with freeze_time(NOW) as clock:
        def delayed_safety(*args, **kwargs):
            verdict = stages[1](*args, **kwargs)
            clock.move_to(expires + timedelta(seconds=1))
            return verdict

        monkeypatch.setattr(safety, "check_llm", delayed_safety)
        monkeypatch.setattr(fact_check, "fact_check", required_fact_check)
        monkeypatch.setattr(fact_check, "_call_gemini", no_fact_provider)
        outcome = {}
        assert pipeline.generate_draft(bundle, state, result_out=outcome) is None

    assert called == ["writer", "safety"]
    assert outcome["kill_stage"] == "fact_check"
    packet = outcome["rejected_candidate"]
    assert packet["status"] == "retained"
    assert packet["verdict"]["check_path"] == "local_precheck"
    assert packet["verdict"]["failures"] == ["coastal_text_source_invalid"]
    log = capsys.readouterr().out
    assert "check_path=local_precheck" in log and "local_check_phase=after_safety" in log
    assert "local_rules=coastal_text_source_invalid" in log
    assert "rejection_kind=local_deterministic" in log and COPY not in log


def drain(world, *, now=NOW):
    _, state, run, _, _ = world
    budget = CandidateBudget(operation="alerts", limit=1)
    with freeze_time(now, tick=True):
        _drain_and_write_triage_queue(state, run, candidate_budget=budget)
    return budget


def sender(monkeypatch, world, *, at=NOW + timedelta(minutes=2)):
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


@pytest.mark.parametrize("retained", [
    "expired", "expired_prelude", "manual", "unknown", "changed_bundle", "manual_run", "publication_paused",
])
def test_expired_automatic_coast_frees_the_pending_slot_for_a_new_observation(monkeypatch, world, retained):
    transport, state, _, called, _ = world
    collect(world)
    assert drain(world).attempts == 1
    previous, = state["drafts"]
    assert previous["status"] == "pending" and previous["approval_binding"]["mode"] == "auto"
    if retained == "manual":
        revisions.revoke_approval(previous)
    elif retained == "unknown":
        state["publish_ledger"][previous["event_id"]] = {"phase": "submitted"}
    elif retained == "changed_bundle":
        previous["review_context"]["two_bot"]["bundle"]["when"] = NOW.isoformat()
    before = deepcopy(previous)
    held_ledger = deepcopy(state.get("publish_ledger", {}))

    if retained != "manual_run":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
        monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0")
    if retained == "publication_paused":
        monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "0")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PENDING_TYPE_CAP", "1")
    tomorrow = NOW + timedelta(days=1)
    if retained == "expired_prelude":
        sender(monkeypatch, world, at=tomorrow)
        assert previous["status"] == "rejected"
        assert transport.x_posts == [] and state["publish_ledger"] == held_ledger
    for payload, key in ((transport.observed, "data"), (transport.predicted, "predictions")):
        for row in payload[key]:
            row["t"] = row["t"].replace("2026-11-13", "2026-11-14")
    stages = stage_fakes(called, copy=COPY.replace("13 Nov", "14 Nov"))
    monkeypatch.setattr(pipeline.writer, "write_tweet", stages[0])
    called.clear()
    fresh = collect(world, now=tomorrow)
    assert fresh.event_id != previous["event_id"]
    budget = drain(world, now=tomorrow)

    if not retained.startswith("expired"):
        assert previous == before
        assert state["publish_ledger"] == held_ledger
        assert state["drafts"] == [previous] and budget.attempts == 0 and called == []
        return

    assert previous["status"] == "rejected"
    assert previous["rejected_reason"] == "coastal_source_window_elapsed"
    assert previous["text"] == before["text"]
    assert previous["review_context"] == before["review_context"]
    assert "approval_binding" not in previous
    assert state["publish_ledger"] == held_ledger
    assert budget.attempts == 1 and called == ["writer", "safety", "fact_check", "critic"]
    current = next(draft for draft in state["drafts"] if draft["event_id"] == fresh.event_id)
    sender(monkeypatch, world, at=tomorrow + timedelta(minutes=2))
    assert current["status"] == "posted" and len(transport.x_posts) == 1
    assert previous["event_id"] not in transport.intents_at_send[0]
    assert state["publish_ledger"][current["event_id"]]["phase"] == "confirmed"
    saved = json.loads(transport.gist["state.json"])
    persisted = next(draft for draft in saved["drafts"] if draft["id"] == previous["id"])
    assert persisted["status"] == "rejected" and persisted["review_context"] == before["review_context"]


@pytest.mark.parametrize("change", [
    "exact_boundary", "intent", "binding_intent", "ambiguous_event", "ambiguous_draft",
    "alias_receipt", "confirmed", "receipt_field", "human_review", "publish_request", "changed_checks",
    "normalized_ledger_alias", "padded_ledger_alias", "normalized_sibling_event", "normalized_sibling_draft",
    "padded_station_day_ledger", "padded_station_day_posted", "padded_station_day_draft",
    "due_outside_window", "retired_epoch",
])
def test_expired_coast_cleanup_preserves_unproven_or_attempted_state(world, change):
    transport, state, _, called, _ = world
    bundle = collect(world)
    drain(world)
    draft, = state["drafts"]
    at = datetime.fromisoformat(bundle.when) + source.MAX_AGE + timedelta(seconds=1)
    if change == "exact_boundary":
        at -= timedelta(seconds=1)
    elif change == "intent":
        draft["publish_intent_id"] = "potential-send"
    elif change == "binding_intent":
        draft["approval_binding"]["publish_intent_id"] = "potential-send"
    elif change == "ambiguous_event":
        state["drafts"].append({**draft, "id": "other-draft", "tweet_id": "123"})
    elif change == "ambiguous_draft":
        state["drafts"].append({**draft, "event_id": "other-event"})
    elif change == "alias_receipt":
        state["publish_ledger"][f"surge_major_{STATION[0]}_{bundle.when[:10]}"] = {"phase": "unknown"}
    elif change == "confirmed":
        state["posted_events"].append(draft["event_id"])
    elif change == "receipt_field":
        draft["tweet_id"] = None
    elif change == "human_review":
        draft["review_binding"]["kind"] = "human"
    elif change == "publish_request":
        draft["publish_requested_at"] = NOW.isoformat()
    elif change == "changed_checks":
        draft["review_context"]["two_bot"]["fact_check"]["passed"] = False
    elif change == "normalized_ledger_alias":
        state["publish_ledger"][draft["id"]] = {"phase": "not_sent"}
        draft["id"] = " " + draft["id"] + " "
    elif change == "padded_ledger_alias":
        state["publish_ledger"][" " + draft["event_id"] + " "] = {"phase": "not_sent"}
    elif change == "normalized_sibling_event":
        state["drafts"].append({**draft, "id": "another-draft", "event_id": " " + draft["event_id"],
                                "publish_intent_id": "sibling-attempt"})
    elif change == "normalized_sibling_draft":
        state["drafts"].append({**draft, "id": draft["id"] + " ", "event_id": "another-event",
                                "publish_intent_id": "sibling-attempt"})
    elif change == "padded_station_day_ledger":
        state["publish_ledger"][f" surge_major_{STATION[0]}_{bundle.when[:10]} "] = {"phase": "unknown"}
    elif change == "padded_station_day_posted":
        state["posted_events"].append(f" surge_notable_{STATION[0]}_{bundle.when[:10]} ")
    elif change == "padded_station_day_draft":
        state["drafts"].append({"id": f" surge_major_{STATION[0]}_{bundle.when[:10]} ", "status": "pending"})
    elif change == "due_outside_window":
        draft["auto_approve_at"] = at.isoformat()
    elif change == "retired_epoch":
        state["publication_control"] = {"retired_epochs": [draft["approval_binding"]["publication_epoch"]]}
    prior, calls = deepcopy(state), list(called)
    requests = len(transport.coastal_calls)
    assert triage.apply_coastal_expired_auto_pending_sweep(state, now=at) == 0
    assert state == prior and called == calls
    assert len(transport.coastal_calls) == requests and transport.x_posts == []


def test_expired_coast_stays_in_manual_review_after_autoship_rollback(monkeypatch, world):
    transport, state, _, _, _ = world
    collect(world)
    assert drain(world).attempts == 1
    draft, = state["drafts"]
    assert draft["approval_binding"]["mode"] == "auto"
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "0")
    sender(monkeypatch, world, at=NOW + timedelta(days=1))
    assert draft["status"] == "pending" and draft["approval_mode"] == "manual"
    assert "approval_binding" not in draft and "rejected_reason" not in draft
    assert transport.x_posts == [] and state["publish_ledger"] == {}


def test_engagement_deferral_past_the_gauge_window_holds_before_an_exact_reread(monkeypatch, world):
    transport, state, _, called, _ = world
    monkeypatch.setenv("THEHEAT_ENGAGEMENT_WINDOW_ENABLED", "1")
    for reports in (transport.observed["data"], transport.predicted["predictions"]):
        for row in reports:
            row["t"] = row["t"].replace(" 07:", " 06:")
    collect(world)

    assert drain(world).attempts == 0
    assert state["drafts"] == [] and called == [] and len(transport.coastal_calls) == 4
    [hold] = [row for row in state["suppressions"] if row["stage"] == "coastal_source"]
    assert hold["reasons"] == ["pre-writer: coastal_source_insufficient_window"]


@pytest.mark.parametrize(("scenario", "expected_writes"), [
    ("confirmed_too_late", 0), ("confirmed_at_boundary", 1),
    ("possible_create", 0), ("upload_stopped", 1), ("confirmation_during_reread", 0),
])
def test_delivery_spacing_must_leave_time_to_send_coastal_story(monkeypatch, world, scenario, expected_writes):
    transport, state, run, called, _ = world
    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
    bundle = collect(world)
    deadline = datetime.fromisoformat(bundle.when) + source.MAX_AGE
    retained_at = deadline - timedelta(hours=2)
    if scenario != "confirmed_at_boundary":
        retained_at += timedelta(seconds=1)
    if scenario in {"possible_create", "upload_stopped"}:
        prior = {"phase": "unknown", "at": retained_at.isoformat(),
                 "delivery_outcome": {"stage": "create" if scenario == "possible_create" else "upload"}}
    else:
        prior = {"phase": "confirmed", "tweet_id": "1234", "confirmed_at": retained_at.isoformat()}
    if scenario == "confirmation_during_reread":
        transport.before_reply = lambda: state["publish_ledger"].update({"earlier-event": prior})
    else:
        state["publish_ledger"]["earlier-event"] = prior

    with _suppression_context(state, source="alerts", run_id=run["id"]):
        budget = drain(world, now=deadline - timedelta(minutes=30))
    assert budget.attempts == len(state["drafts"]) == expected_writes
    assert called == (["writer", "safety", "fact_check", "critic"] if expected_writes else [])
    assert len(transport.coastal_calls) == (8 if expected_writes else 6 if scenario == "confirmation_during_reread" else 4)
    assert transport.x_posts == []
    if not expected_writes:
        [hold] = [row for row in state["suppressions"] if row["stage"] == "coastal_source"]
        assert "coastal_spacing_exceeds_source_window" in hold["reasons"][0]


@pytest.mark.parametrize("flag", ["THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED"])
def test_manual_coastal_copy_can_be_drafted_while_source_is_current(monkeypatch, world, flag):
    transport, state, _, called, _ = world
    monkeypatch.setenv(flag, "0")
    monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0")
    collect(world)

    assert drain(world, now=NOW.replace(hour=13, minute=23, second=30)).attempts == 1
    assert called == ["writer", "safety", "fact_check", "critic"]
    [draft] = state["drafts"]
    assert "auto_approve_at" not in draft and "approval_binding" not in draft
    assert len(transport.coastal_calls) == 8 and transport.x_posts == []


def test_older_unknown_attempt_blocks_direct_generation_before_source_reread(world):
    transport, state, _, called, _ = world
    bundle = collect(world)
    alias = bundle.event_id.replace("coastal_report_", "surge_notable_")
    state["publish_ledger"][alias] = {"phase": "unknown"}
    result = {}
    with freeze_time(NOW):
        assert pipeline.generate_draft(bundle, state, result_out=result) is None
    assert result["kill_stage"] == "coastal_source"
    assert result["kill_reason"] == "coastal_legacy_station_day_held"
    assert result["writer_started"] is False
    assert called == [] and len(transport.coastal_calls) == 4


def test_unknown_attempt_visible_during_source_reread_holds_before_writer(world):
    transport, state, _, called, _ = world
    bundle = collect(world)
    alias = bundle.event_id.replace("coastal_report_", "surge_major_")

    def import_history_during_reread():
        if len(transport.coastal_calls) == 6:
            state["publish_ledger"][alias] = {"phase": "unknown"}

    transport.before_reply = import_history_during_reread
    result = {}
    with freeze_time(NOW):
        assert pipeline.generate_draft(bundle, state, result_out=result) is None
    assert result["kill_stage"] == "coastal_source"
    assert result["kill_reason"] == "coastal_legacy_station_day_held"
    assert result["writer_started"] is False
    assert called == [] and len(transport.coastal_calls) == 6


def test_qualified_coastal_writer_leads_with_difference_above_predicted_tide(world, monkeypatch):
    bundle = collect(world)
    prompts = []

    def invented_writer(prompt):
        prompts.append(prompt)
        return json.dumps({
            "tweet": COPY, "kill_reason": None, "angle_chosen": "tide_difference",
            "era_anchor_used": None, "peer_comparison_used": None, "reasoning": "Invented response.",
        })

    monkeypatch.setattr(pipeline.writer, "_call_writer_provider", invented_writer)
    with freeze_time(NOW):
        result = write_tweet(bundle, MemorySlice())
        assert result.tweet == COPY and result.initial_response
        assert source.claim_failures(COPY + "\n" + source.citation(STATION[0]), bundle, now=NOW) == []
    assert len(prompts) == 1
    lead = "Lead with how far the named gauge read above the predicted tide"
    assert lead in prompts[0]
    guidance = prompts[0].partition(lead)[2].split("\n\n", 1)[0]
    assert "Leave out the absolute gauge height and the MLLW datum label" in guidance
    assert "difference_m" in guidance and "difference_ft_rounded" in guidance
    assert "preserve preliminary status when present" in guidance
    assert "sample_clock_utc" in guidance and "sample_date_utc" in guidance


def test_actual_observation_pipeline_arms_sends_once_and_retains_exact_source(monkeypatch, world):
    transport, state, run, called, _ = world
    bundle = collect(world)
    assert bundle.signal_kind == source.KIND and bundle.when == "2026-11-13T07:24:00Z"
    assert run["sources"][0]["promoted"] == 1
    assert len(transport.coastal_calls) == 4  # discovery pair, then exact-point pair
    before = deepcopy(bundle.to_dict())
    drain(world)
    assert called == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    assert len(state["drafts"]) == 1
    draft = state["drafts"][0]
    assert len(draft["text"]) <= 200 and draft["text"] == COPY + "\n" + source.citation(STATION[0])
    assert draft["review_binding"]["kind"] == "model"
    assert draft["approval_binding"]["mode"] == "auto" and draft["auto_approve_at"]
    assert draft["review_context"]["two_bot"]["bundle"] == before
    assert len(transport.coastal_calls) == 8  # before writer and before admission
    sender(monkeypatch, world)
    assert transport.x_posts == [draft["text"]]
    assert draft["status"] == "posted" and draft["tweet_id"] == "invented-x-1"
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    assert transport.gist_patches == 1  # The normal caller saves the final outcome later.
    assert transport.intents_at_send[0][draft["event_id"]]["phase"] == "submitted"
    sender(monkeypatch, world, at=NOW + timedelta(minutes=4))
    assert len(transport.x_posts) == 1
    with freeze_time(NOW + timedelta(minutes=4)):
        co_ops.run_water_levels(state, run)
    assert not state.get("_triage_queue") and len(called) == 5  # one final safety check only


@pytest.mark.parametrize("change", ["changed-value", "404", "qc", "wrong-station", "newer-sample"])
def test_source_change_before_writer_never_buys_a_draft(world, change):
    transport, state, _, called, _ = world
    collect(world)
    if change == "changed-value":
        transport.observed["data"][-1]["v"] = "3.2"
    elif change == "404":
        transport.failure = 404
    elif change == "qc":
        transport.observed["data"][-1]["f"] = "0,1,0,0"
    elif change == "wrong-station":
        transport.observed["metadata"]["id"] = "wrong"
    else:
        # Original point disappears. A newer observation cannot replace its proof.
        transport.observed["data"][-1]["t"] = "2026-11-13 07:30"
    drain(world)
    assert called == [] and state["drafts"] == []


def test_correction_after_checks_blocks_admission_without_rerunning_models(monkeypatch, world):
    transport, state, _, called, stages = world
    collect(world)
    def critic(*args, **kwargs):
        result = stages[3](*args, **kwargs)
        transport.observed["data"][-1]["v"] = "3.2"
        return result
    monkeypatch.setattr(pipeline.critic, "critic_review", critic)
    drain(world)
    assert called == ["writer", "safety", "fact_check", "critic"]
    assert state["drafts"] == [] and transport.x_posts == []


@pytest.mark.parametrize("change", ["corrected", "404", "expired", "mode-off", "pause", "epoch"])
def test_changed_or_ineligible_queued_draft_does_not_buy_final_safety_or_send(monkeypatch, world, change):
    transport, state, _, called, _ = world
    collect(world)
    drain(world)
    assert len(state["drafts"]) == 1
    at = NOW + timedelta(minutes=2)
    if change == "corrected":
        transport.observed["data"][-1]["v"] = "3.2"
    elif change == "404":
        transport.failure = 404
    elif change == "expired":
        at = NOW + timedelta(hours=6)
    else:
        monkeypatch.setenv({"mode-off": "THEHEAT_OBSERVED_WEATHER_ONLY",
                            "pause": "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED",
                            "epoch": "THEHEAT_AUTOMATIC_PUBLICATION_EPOCH"}[change],
                           "different-epoch" if change == "epoch" else "0")
    sender(monkeypatch, world, at=at)
    assert transport.x_posts == [] and len(called) == 4
    assert state["drafts"][0]["status"] != "posted"


def test_unknown_x_delivery_is_never_resent(monkeypatch, world):
    transport, state, _, _, _ = world
    collect(world)
    drain(world)
    transport.x_failure = "create_lost"
    sender(monkeypatch, world)
    assert len(transport.x_posts) == 1 and state["drafts"][0]["status"] != "posted"
    transport.x_failure = None
    sender(monkeypatch, world, at=NOW + timedelta(minutes=4))
    assert len(transport.x_posts) == 1


@pytest.mark.parametrize("kind", ["draft", "posted", "unknown"])
def test_legacy_station_day_identity_blocks_new_automatic_nomination(world, kind):
    transport, state, run, called, _ = world
    old = "surge_major_8518750_2026-11-13"
    if kind == "draft":
        state["drafts"].append({"event_id": old, "status": "pending"})
    elif kind == "posted":
        state["posted_events"].append(old)
    else:
        state["publish_ledger"][old] = {"phase": "unknown"}
    with freeze_time(NOW):
        co_ops.run_water_levels(state, run)
    assert not state.get("_triage_queue") and called == []
    assert len(transport.coastal_calls) == 2  # aliases held before new source acquisition


@pytest.mark.parametrize("change,reason", [
    ("preliminary", "coastal_preliminary_label_missing"),
    ("clock", "coastal_clock_label_missing"), ("date", "coastal_date_label_missing"),
    ("station", "coastal_station_label_missing"), ("flood", "coastal_unsupported_impact_or_record"),
    ("comparison", "coastal_comparison_label_missing"),
])
def test_unsupported_copy_cannot_reuse_checked_source(world, change, reason):
    bundle = collect(world)
    text = COPY.replace({"preliminary": "preliminary ", "clock": "07:24 UTC", "date": "13 Nov",
                         "station": "Invented Gauge", "comparison": "predicted tide", "flood": "stood"}[change],
                        "flooded" if change == "flood" else "removed")
    with freeze_time(NOW):
        assert source.claim_failures(text, bundle) == [reason]


def test_static_expiry_holds_before_source_refresh_and_paid_selection(world):
    transport, state, run, called, _ = world
    collect(world)
    count = len(transport.coastal_calls)
    with freeze_time(NOW + timedelta(hours=6)):
        _drain_and_write_triage_queue(state, run, candidate_budget=CandidateBudget(operation="alerts", limit=1))
    assert called == [] and state["drafts"] == [] and len(transport.coastal_calls) == count
    assert any(row.get("stage") == "coastal_source" for row in state.get("suppressions", []))


@pytest.mark.parametrize("old,new", [
    ("2.1 m", "21 m"),
    ("2.1 m", "2.1 to 3.1 m"),
    ("2.1 m", "exactly 7 feet"),
    ("predicted tide", "predicted tide (21 cm)"),
    ("predicted tide", "predicted tide (21 millimetres)"),
    ("predicted tide", "predicted tide (21 inches)"),
    ("predicted tide", "predicted tide (21 in)"),
    ("2.1 m", "2.1 cm"),
    ("07:24 UTC", "07:24 UTC or 08:24 UTC"),
    ("07:24 UTC", "07:24 UTC (07:24 EST)"),
    ("07:24 UTC", "07:24 UTC (UTC−5)"),
    ("07:24 UTC", "07:24 UTC (EST)"),
    ("13 Nov", "13 Nov or 14 Nov"),
    ("13 Nov", "Thursday, 13 Nov"),
])
def test_conflicting_coastal_copy_stops_before_downstream_paid_checks(monkeypatch, world, old, new):
    transport, state, _, called, _ = world
    body = COPY.replace(old, new)
    monkeypatch.setattr(pipeline.writer, "write_tweet", stage_fakes(called, copy=body)[0])
    collect(world)
    assert drain(world).attempts == 1
    assert called == ["writer"]
    assert state["drafts"] == [] and transport.x_posts == []


@pytest.mark.parametrize("place,checked", [
    ("Panama City, Panama", False),
    ("Unlike Panama City, Florida, Panama City, Panama", False),
    ("Florida’s Panama City, Panama", False),
    ("Florida’s Panama City gauge", True),
    ("Panama City in Florida", True),
])
def test_automatic_coastal_copy_uses_the_roster_location(monkeypatch, world, place, checked):
    transport, state, _, called, _ = world
    station_id = "8729108"
    transport.station = PANAMA_CITY
    monkeypatch.setattr(wl, "STATIONS", [transport.station])
    transport.observed["metadata"]["id"] = station_id
    body = COPY.replace("Invented Gauge", place)
    monkeypatch.setattr(pipeline.writer, "write_tweet", stage_fakes(called, copy=body)[0])
    bundle = collect(world)
    assert drain(world).attempts == 1
    if not checked:
        assert called == ["writer"]
        assert state["drafts"] == [] and transport.x_posts == []
        return
    assert called == ["writer", "safety", "fact_check", "critic"]
    expected = "Panama City, Florida"
    assert expected in pipeline.writer.build_writer_user_prompt(bundle, MemorySlice())
    assert expected in fact_check.prepare_request(body, bundle, verification_date=NOW.date())["contents"]
    sender(monkeypatch, world)
    assert transport.x_posts == [body + "\n" + source.citation(station_id)]


@pytest.mark.parametrize("old,new,hold", [
    ("2.1 m", "21 m", "coastal_residual_amount_conflict"),
    ("predicted tide", "predicted tide (21 cm)", "coastal_residual_amount_conflict"),
    ("07:24 UTC", "07:24 UTC (07:24 EST)", "coastal_clock_label_conflict"),
    ("07:24 UTC", "07:24 UTC (UTC−5)", "coastal_clock_label_conflict"),
    ("07:24 UTC", "07:24 UTC (EST)", "coastal_clock_label_conflict"),
])
def test_due_sender_rechecks_coastal_copy_despite_an_exact_invented_approval(monkeypatch, world, old, new, hold):
    transport, state, _, called, _ = world
    collect(world)
    drain(world)
    draft, = state["drafts"]
    due = draft["auto_approve_at"]
    draft["text"] = draft["text"].replace(old, new)
    draft["review_context"]["two_bot"]["reviewed_text_sha256"] = revisions.text_hash(draft["text"])
    with freeze_time(NOW):
        revisions.record_model_review(draft)
        revisions.authorize_draft(draft, "auto")
        draft["auto_approve_at"] = due
        assert revisions.approval_is_current(draft, "auto")
    before_reads = len(transport.coastal_calls)
    sender(monkeypatch, world)
    assert len(transport.coastal_calls) == before_reads
    assert called == ["writer", "safety", "fact_check", "critic"]
    assert draft["post_error"].endswith(": " + hold)
    assert transport.x_posts == [] and not state.get("publish_ledger")


def test_failed_critic_never_gains_automatic_authority(monkeypatch, world):
    from src.two_bot.types import CriticResult
    _, state, _, called, _ = world
    collect(world)
    monkeypatch.setattr(pipeline.critic, "critic_review", lambda *_a, **_kw: CriticResult(False, "held", "offline refusal"))
    drain(world)
    assert not state["drafts"] or not state["drafts"][0].get("auto_approve_at")
    assert called[:3] == ["writer", "safety", "fact_check"]


def test_faithful_overlong_copy_is_never_shortened_into_automatic_authority(monkeypatch, world):
    from src.two_bot.types import WriterResult
    _, state, _, _, _ = world
    collect(world)
    overlong = COPY + " This is an explicitly invented additional sentence that must not buy an automatic length waiver."
    monkeypatch.setattr(pipeline.writer, "write_tweet", lambda *_a, **_kw: WriterResult(
        overlong, None, "observed_comparison", None, None, "offline length case"))
    drain(world)
    assert not state["drafts"] or not state["drafts"][0].get("auto_approve_at")
    if state["drafts"]:
        assert overlong in state["drafts"][0]["text"]


@pytest.mark.parametrize("change", ["kind", "identity", "metric", "url", "query", "hash"])
def test_retained_contract_tampering_never_reaches_paid_selection(world, change):
    transport, state, _, called, _ = world
    bundle = collect(world)
    if change == "kind":
        bundle.signal_kind = "absolute_extreme"
    elif change == "identity":
        bundle.event_id = "coastal_report_0000000_2026-11-13"
    elif change == "metric":
        bundle.headline_metric["value"] = 50
    elif change == "url":
        next(f for f in bundle.current_facts if f["label"] == "public_source_url")["value"] = "https://example.test"
    elif change == "query":
        bundle.raw_signal_dump["evidence"]["source_requests"]["observation_query"] += "&station=0000000"
    else:
        bundle.raw_signal_dump["evidence"]["observed_response_sha256"] = "not-a-hash"
    before = len(transport.coastal_calls)
    drain(world)
    assert called == [] and state["drafts"] == []
    assert len(transport.coastal_calls) == before


def test_expiry_during_actual_source_read_cannot_reuse_entry_clock(world):
    transport, _, _, _, _ = world
    bundle = collect(world)
    with freeze_time(NOW) as clock:
        transport.before_reply = lambda: clock.tick(timedelta(hours=3))
        assert source.current_bundle_hold(bundle, live=True) is not None


def test_source_change_after_durable_intent_still_prevents_x(monkeypatch, world):
    transport, state, _, called, _ = world
    collect(world)
    drain(world)
    def correct_after_intent():
        if transport.gist_patches:
            transport.observed["data"][-1]["v"] = "3.2"
    transport.before_reply = correct_after_intent
    sender(monkeypatch, world)
    assert transport.x_posts == [] and len(called) == 5
    draft = state["drafts"][0]
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "not_sent"


def test_autoship_off_cannot_fall_through_to_policy_only_sending(monkeypatch, world):
    transport, state, _, _, _ = world
    monkeypatch.setenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "0")
    monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0")
    collect(world)
    drain(world)
    assert len(state["drafts"]) == 1
    assert not state["drafts"][0].get("auto_approve_at")
    sender(monkeypatch, world)
    assert transport.x_posts == []


@pytest.mark.parametrize("boundary", ["admission", "queued", "after-intent"])
@pytest.mark.parametrize("evidence", ["posted", "unknown", "pending"])
def test_legacy_station_day_arrival_at_each_boundary_prevents_send(monkeypatch, world, boundary, evidence):
    transport, state, _, called, stages = world
    collect(world)
    def arrive():
        old = "surge_major_8518750_2026-11-13"
        if evidence == "posted":
            state["posted_events"].append(old)
        elif evidence == "unknown":
            state["publish_ledger"][old] = {"phase": "unknown", "at": "invented"}
        else:
            state["drafts"].append({"event_id": old, "status": "pending"})
    if boundary == "admission":
        def critic(*args, **kwargs):
            result = stages[3](*args, **kwargs)
            arrive()
            return result
        monkeypatch.setattr(pipeline.critic, "critic_review", critic)
    drain(world)
    if boundary == "admission":
        assert not any(d.get("type") == source.KIND for d in state["drafts"])
    else:
        assert len(state["drafts"]) == 1
        if boundary == "queued":
            arrive()
        else:
            transport.before_reply = lambda: arrive() if transport.gist_patches else None
        sender(monkeypatch, world)
        assert len(called) == (4 if boundary == "queued" else 5)
    assert transport.x_posts == []


def test_new_family_always_uses_one_sample_and_disables_revision(monkeypatch, world):
    _, _, _, called, stages = world
    monkeypatch.setenv("THEHEAT_WRITER_SAMPLES", "3")
    monkeypatch.setenv("THEHEAT_CRITIC_REVISE_ENABLED", "1")
    requested = []
    original = pipeline._writer_sample_slate
    def slate(bundle, memory, samples):
        requested.append(samples)
        assert samples == 1, "the offline trial must not enter an unbudgeted slate"
        return original(bundle, memory, samples)
    monkeypatch.setattr(pipeline, "_writer_sample_slate", slate)
    collect(world)
    drain(world)
    assert called == ["writer", "safety", "fact_check", "critic"]
    assert requested == [1]
    assert stages[3].call_args.kwargs["allow_revise"] is False
