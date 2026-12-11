"""Invented warnings through real admission, selection and provider-attempt spies."""
from dataclasses import replace
from copy import deepcopy
import json
from datetime import UTC, datetime, timedelta

from freezegun import freeze_time
import pytest

from src.commands.schema import utc_text
from src.data.nws_alerts import SevereWeatherAlert
from src.media.published_radar import source_envelope
from src.orchestrator import funnel, nws_publication, triage_queue
from src.orchestrator.candidate_budget import CandidateBudget
from src.orchestrator.common import _review_context
from src.two_bot.intern import build_severe_weather_bundle
from tests import test_scheduled_automatic_preflight as scheduled
from tests.test_nws_alerts import _typhoon_feature

NOW = datetime(2026, 11, 5, 12, tzinfo=UTC)


@pytest.fixture
def world(monkeypatch):
    with freeze_time(NOW):
        spy = scheduled.world.__wrapped__(monkeypatch)
        monkeypatch.setenv("THEHEAT_NWS_WARNING_AUTO_TEXT", "1")
        monkeypatch.setattr(nws_publication, "_clock", lambda: NOW)
        yield spy


def add_warning(state, condition, *, at=NOW):
    source = _typhoon_feature()
    props = source["properties"]
    end = {"expired": -1, "short": 29, "exact": 30, "valid": 120,
           "future": 120, "forecast_onset": 120, "just_enough": 30, "event_short": 120, "issuance": 120}[condition]
    props["expires"] = (at + timedelta(minutes=end, microseconds=1 if condition == "just_enough" else 0)).isoformat()
    if condition == "future":
        props["sent"] = props["effective"] = props["onset"] = (at + timedelta(minutes=1)).isoformat()
    elif condition == "forecast_onset":
        props["onset"] = (at + timedelta(hours=4)).isoformat()
    elif condition == "event_short":
        props["ends"] = (at + timedelta(minutes=29)).isoformat()
    elif condition == "issuance":
        props["sent"] = props["effective"] = props["onset"] = (at - timedelta(hours=5, minutes=40)).isoformat()
    event_id = "nws_" + props["id"]
    bundle = build_severe_weather_bundle(SevereWeatherAlert(
        props["event"], props["areaDesc"], props["severity"], props["headline"], event_id,
        description=props["description"], source_evidence=source_envelope(source, utc_text(at))))
    score = replace(state["_triage_queue"][0].score, category="severe_weather", total=100)
    out = {}
    assert triage_queue._enqueue_story_candidate(state, bundle=bundle, score=score, source="nws_alerts",
        legacy_type="severe_weather", event_id=event_id, admission_out=out,
        review_context=_review_context(source="NWS", source_key="nws_alerts", headline="Invented warning", facts=[])), out
    return event_id


@pytest.mark.parametrize(("case", "reason"), [
    ("engagement", "nws_source_automatic_window_unavailable"),
    ("spacing", "nws_spacing_exceeds_source_window"),
    ("daily_cap", "nws_daily_cap_exceeds_source_window"),
    ("issuance", "nws_source_automatic_window_unavailable"),
])
def test_warning_cannot_take_the_writer_slot_when_the_existing_sender_cannot_deliver(world, monkeypatch, case, reason):
    at = NOW.replace(hour=6) if case == "engagement" else NOW
    with freeze_time(at):
        state, _ = scheduled.manual_slate()
        if case == "engagement":
            monkeypatch.setenv("THEHEAT_ENGAGEMENT_WINDOW_ENABLED", "1")
        elif case == "spacing":
            monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
            state["drafts"].append({"id": "invented-receipt", "status": "posted", "posted_at": utc_text(at)})
        elif case == "daily_cap":
            state["daily_tweet_count"][at.date().isoformat()] = 6
        warning = add_warning(state, "issuance" if case == "issuance" else "valid", at=at)
        eligible = scheduled.enqueue_automatic(state, world, monkeypatch)
        budget, record = CandidateBudget("invented", 1), scheduled.run()
        assert triage_queue._drain_and_write_triage_queue(state, record, candidate_budget=budget) == 1
    assert world.writer_events() == [eligible]
    assert not budget.seen("event:" + warning) and budget.attempts == 1
    assert [stage for stage, _ in world.calls] == ["writer", "safety", "fact_check", "critic"]
    selection = next(row for row in record["sources"] if row["source"] == "automatic_selection")
    assert selection["details"]["source_holds"] == {reason: 1}


@pytest.mark.parametrize("boundary", ["spacing_equal", "cap_resets"])
def test_warning_keeps_its_slot_if_spacing_or_cap_clears_before_expiry(world, monkeypatch, boundary):
    at = NOW.replace(hour=23, minute=20) if boundary == "cap_resets" else NOW
    with freeze_time(at):
        state, _ = scheduled.manual_slate()
        if boundary == "spacing_equal":
            monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
            state["drafts"].append({"id": "invented-receipt", "status": "posted",
                                    "posted_at": utc_text(at - timedelta(microseconds=1))})
        else:
            state["daily_tweet_count"][at.date().isoformat()] = 6
        warning = add_warning(state, "valid", at=at)
        scheduled.enqueue_automatic(state, world, monkeypatch)
        triage_queue._drain_and_write_triage_queue(state, scheduled.run(),
                                                  candidate_budget=CandidateBudget("invented", 1))
    assert world.writer_events() == [warning]


@pytest.mark.parametrize("timing", ["current", "late_critique", "late_approval"])
def test_checked_warning_arms_only_if_its_source_outlives_review(world, monkeypatch, timing):
    from src.orchestrator import draft_save
    from src.two_bot import pipeline

    state, _ = scheduled.manual_slate()
    warning = add_warning(state, "valid")
    with freeze_time(NOW) as timer:
        authorize = draft_save.authorize_draft

        def exact_warning(bundle, memory, **kwargs):
            result = world.writer(bundle, memory, **kwargs)
            return replace(result, tweet="Invented island is under a typhoon warning, the NWS says.")

        def later_critique(text, bundle, *args, **kwargs):
            result = world.critic(text, bundle, *args, **kwargs)
            if timing == "late_critique":
                timer.move_to(NOW + timedelta(minutes=100))
            elif timing == "late_approval":
                timer.move_to(NOW + timedelta(minutes=89))
            return result

        def advancing_clock(*args, **kwargs):
            if timing == "late_approval":
                timer.move_to(NOW + timedelta(minutes=91))
            return authorize(*args, **kwargs)

        monkeypatch.setattr(pipeline.writer, "write_tweet", exact_warning)
        monkeypatch.setattr(pipeline.critic, "critic_review", later_critique)
        monkeypatch.setattr(draft_save, "authorize_draft", advancing_clock)
        assert triage_queue._drain_and_write_triage_queue(
            state, scheduled.run(), candidate_budget=CandidateBudget("invented", 1),
        ) == 1, [(row.get("stage"), row.get("reasons")) for row in state["suppressions"]]

    [draft] = state["drafts"]
    assert draft["event_id"] == warning and draft["status"] == "pending"
    if timing != "current":
        assert draft["automatic_source_hold"] == "nws_source_automatic_window_unavailable"
        assert "auto_approve_at" not in draft and "approval_binding" not in draft
    else:
        assert draft["approval_binding"]["mode"] == "auto"
        assert draft["approval_mode"] == "policy_auto"
        assert draft["auto_approve_requested_at"] == draft["approval_binding"]["authorized_at"] == utc_text(NOW)
        assert draft["auto_approve_at"] == utc_text(NOW + timedelta(minutes=30))
        assert "automatic_source_hold" not in draft
    assert world.writer_events() == [warning]


@pytest.mark.parametrize("mode", ["triage", "legacy", "refill"])
@pytest.mark.parametrize("condition", ["expired", "short", "exact", "future", "event_short"])
def test_unusable_warning_cannot_take_only_writer_slot(world, monkeypatch, mode, condition):
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "0" if mode == "legacy" else "1")
    monkeypatch.setenv("THEHEAT_REFILL_ENABLED", "1" if mode == "refill" else "0")
    state, _ = scheduled.manual_slate()
    warning = add_warning(state, condition)
    ready = scheduled.enqueue_automatic(state, world, monkeypatch)
    record = scheduled.run()
    record["sources"].append({"source": "nws_alerts", "triaged_in": 0, "triaged_out": 0,
                              "writer_attempted": 0, "drafted": 0})
    budget, sink = CandidateBudget("invented-expiry", 1), funnel.new_funnel()
    assert triage_queue._drain_and_write_triage_queue(state, record, candidate_budget=budget, funnel_sink=sink) == 1
    assert world.writer_events() == [ready]
    assert [stage for stage, _ in world.calls] == ["writer", "safety", "fact_check", "critic"]
    assert not budget.seen("event:" + warning) and budget.attempts == 1
    assert sink["_slate_terminal"][warning] == "nws_source"
    row = next(x for x in record["sources"] if x["source"] == "nws_alerts")
    assert row["triaged_in"] == row["triaged_out"] == 1
    assert row["writer_attempted"] == row["drafted"] == 0


def test_all_unusable_has_no_writer_or_reservation(world):
    state, _ = scheduled.manual_slate()
    add_warning(state, "short")
    budget = CandidateBudget("invented-expiry", 1)
    assert triage_queue._drain_and_write_triage_queue(state, scheduled.run(), candidate_budget=budget) == 0
    assert world.calls == [] and budget.attempts == budget.held == 0 and state["drafts"] == []


@pytest.mark.parametrize("condition", ["valid", "forecast_onset", "just_enough"])
def test_current_warning_with_time_for_delay_stays_potential(world, monkeypatch, condition):
    state, _ = scheduled.manual_slate()
    warning = add_warning(state, condition)
    scheduled.enqueue_automatic(state, world, monkeypatch)
    triage_queue._drain_and_write_triage_queue(state, scheduled.run(), candidate_budget=CandidateBudget("invented", 1))
    assert world.writer_events() == [warning]  # Not a source/model/approval pass.


def test_operator_context_keeps_existing_generation(world, monkeypatch):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    state, _ = scheduled.manual_slate()
    warning = add_warning(state, "expired")
    scheduled.enqueue_automatic(state, world, monkeypatch)
    triage_queue._drain_and_write_triage_queue(state, scheduled.run(), candidate_budget=CandidateBudget("invented", 1))
    assert world.writer_events() == [warning]


def test_post_admission_envelope_tamper_cannot_exclude_valid_candidate(world, monkeypatch):
    state, _ = scheduled.manual_slate()
    warning = add_warning(state, "valid")
    state["_triage_queue"][-1].bundle.raw_signal_dump["source_evidence"]["feature_sha256"] = "0" * 64
    ready = scheduled.enqueue_automatic(state, world, monkeypatch)
    sink = funnel.new_funnel()
    assert triage_queue._drain_and_write_triage_queue(state, scheduled.run(),
        candidate_budget=CandidateBudget("invented", 1), funnel_sink=sink) == 1
    assert world.writer_events() == [ready] and sink["_slate_terminal"][warning] == "nws_source"


@pytest.mark.parametrize("change", ["candidate_id", "unrecognizable_payload"])
def test_changed_warning_identity_is_held_before_ranking(world, monkeypatch, change):
    state, _ = scheduled.manual_slate()
    add_warning(state, "valid")
    candidate = state["_triage_queue"][-1]
    if change == "candidate_id":
        state["_triage_queue"][-1] = replace(candidate, event_id="nws_invented-other")
    else:
        candidate.bundle.signal_kind = "invented_changed_kind"
        candidate.bundle.event_id = "invented-changed-id"
        candidate.bundle.raw_signal_dump = {}
    ready = scheduled.enqueue_automatic(state, world, monkeypatch)
    assert triage_queue._drain_and_write_triage_queue(state, scheduled.run(),
        candidate_budget=CandidateBudget("invented", 1)) == 1
    assert world.writer_events() == [ready]


def test_source_failure_is_fixed_code_without_private_exception_or_paid_fallback(world, monkeypatch):
    state, _ = scheduled.manual_slate()
    add_warning(state, "valid")
    ready = scheduled.enqueue_automatic(state, world, monkeypatch)
    marker = "invented-private-source-path-and-secret"
    def unavailable(*args, **kwargs):
        raise RuntimeError(marker)
    monkeypatch.setattr(nws_publication, "nws_generation_hold", unavailable)
    record = scheduled.run()
    assert triage_queue._drain_and_write_triage_queue(state, record, candidate_budget=CandidateBudget("invented", 1)) == 1
    assert world.writer_events() == [ready]
    row = next(r for r in record["sources"] if r["source"] == "automatic_selection")
    assert row["details"]["source_holds"] == {"nws_source_unverified": 1}
    assert marker not in json.dumps([state, record], default=str)


def test_source_diagnostics_do_not_inflate_source_observations(world, monkeypatch):
    state, _ = scheduled.manual_slate()
    add_warning(state, "short")
    scheduled.enqueue_automatic(state, world, monkeypatch)
    record = scheduled.run()
    triage_queue._drain_and_write_triage_queue(state, record, candidate_budget=CandidateBudget("invented", 1))
    row = next(r for r in record["sources"] if r["source"] == "automatic_selection")
    assert row["observed"] == row["promoted"] == 0
    assert row["details"] == {"policy_only": False, "candidate_count": 3, "potential_type_count": 2,
        "held_manual_types": 1, "held_types": {"fire": 1}, "source_ready_count": 1,
        "held_source_candidates": 1, "source_holds": {"nws_source_automatic_window_unavailable": 1}}


def test_non_nws_source_is_untouched(world, monkeypatch):
    state, _ = scheduled.manual_slate()
    ready = scheduled.enqueue_automatic(state, world, monkeypatch)
    def unexpected(*args, **kwargs):
        pytest.fail("Non-NWS candidate reached NWS guard")
    monkeypatch.setattr(nws_publication, "nws_generation_hold", unexpected)
    assert triage_queue._drain_and_write_triage_queue(state, scheduled.run(), candidate_budget=CandidateBudget("invented", 1)) == 1
    assert world.writer_events() == [ready]


def test_positive_preflight_grants_nothing_and_later_expiry_still_holds(world, monkeypatch):
    state, _ = scheduled.manual_slate()
    add_warning(state, "valid")
    payload = state["_triage_queue"][-1].bundle.to_dict()
    original = deepcopy(payload)
    assert nws_publication.nws_generation_hold(payload, now=NOW, publish_at=NOW + timedelta(minutes=30)) is None
    assert payload == original and "approval_binding" not in payload
    prototype = {"type": payload["signal_kind"], "event_id": payload["event_id"],
                 "review_context": {"two_bot": {"bundle": payload}}}
    monkeypatch.setattr(nws_publication, "_clock", lambda: NOW + timedelta(hours=3))
    assert nws_publication.current_nws_source(prototype, live=False) == "nws_source_expired_or_future"


@pytest.mark.parametrize("boundary", ["time", "spacing", "rerun", "refill"])
def test_warning_rechecks_the_delivery_window_after_ranking(world, monkeypatch, boundary):
    from src.orchestrator import triage

    for key, value in {
        "THEHEAT_POST_COLLECTION_SENDER": "1", "GITHUB_REPOSITORY": "andrewzp/theheat",
        "GITHUB_WORKFLOW_REF": "andrewzp/theheat/.github/workflows/bot.yml@refs/heads/main",
        "GITHUB_RUN_ATTEMPT": "2" if boundary == "rerun" else "1", "GITHUB_RUN_ID": "123",
        "THEHEAT_REFILL_ENABLED": "1" if boundary == "refill" else "0",
    }.items():
        monkeypatch.setenv(key, value)

    with freeze_time(NOW) as timer:
        state, _ = scheduled.manual_slate()
        warning = add_warning(state, "valid")
        other = scheduled.enqueue_automatic(state, world, monkeypatch)
        world.writer_kill.add(warning)
        select = triage.select_survivors
        rankings = 0

        def rank_then_cross_cutoff(*args, **kwargs):
            nonlocal rankings
            ranked = select(*args, **kwargs)
            rankings += 1
            if rankings == 1:
                assert ranked[0].event_id == warning
                if boundary == "spacing":
                    monkeypatch.setenv("THEHEAT_MIN_TWEET_SPACING_MIN", "120")
                    state["drafts"].append({"id": "invented-post", "status": "posted",
                                            "posted_at": utc_text(NOW)})
                else:
                    timer.move_to(NOW + timedelta(minutes=90))
            return ranked

        monkeypatch.setattr(triage, "select_survivors", rank_then_cross_cutoff)
        budget, sink, record = CandidateBudget("invented-post-ranking", 1), funnel.new_funnel(), scheduled.run()
        record["sources"].append({"source": "nws_alerts", "triaged_in": 0, "triaged_out": 0,
                                  "writer_attempted": 0, "drafted": 0})
        count = triage_queue._drain_and_write_triage_queue(
            state, record, candidate_budget=budget, funnel_sink=sink,
        )

    stages = [] if boundary == "rerun" else ["writer", "safety", "fact_check", "critic"]
    assert [stage for stage, _ in world.calls] == stages, world.calls
    assert world.writer_events() == ([] if boundary == "rerun" else [other])
    assert budget.attempts == count == (0 if boundary == "rerun" else 1)
    assert not budget.seen("event:" + warning) and sink["_slate_terminal"][warning] == "nws_source"
    assert rankings == (1 if boundary in {"rerun", "refill"} else 2)
    nws = next(row for row in record["sources"] if row["source"] == "nws_alerts")
    assert nws["writer_attempted"] == nws["drafted"] == 0
    reason = "nws_spacing_exceeds_source_window" if boundary == "spacing" else "nws_source_automatic_window_unavailable"
    assert any(row.get("event_id") == warning and row["stage"] == "nws_source"
               and row["reasons"] == [f"pre-writer: {reason}"] for row in state["suppressions"])
