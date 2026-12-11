"""Invented WFIGS records through the actual parser, admission and manual writer.

No provenance/check/approval guard is replaced. HTTP and model replies are
explicit offline fixtures, never provider truth, quality or publication proof.
"""
from copy import deepcopy
from datetime import timedelta
import hashlib
import json
from urllib.parse import parse_qs, urlsplit

from freezegun import freeze_time
import pytest
import requests

from src.data import fire_footprint as source
from src.data.source_status import SourceFetchError
from src.editorial.approval import recommend_approval_policy
from src.orchestrator.sources import nifc
from src.orchestrator.triage_queue import _drain_and_write_triage_queue
from src.two_bot import pipeline
from src.two_bot.evidence_contract import audit_story_bundle
from src.two_bot.intern.fire import build_fire_footprint_bundle
from src.voice import safety
from tests.nhc_advisory_pipeline_helpers import stage_fakes
from tests.test_awc_observed import NOW
from tests.test_awc_observed_automatic import world as world

MODIFIED = NOW - timedelta(hours=18)
COPY = "NIFC lists Juniper Fire in Oregon at about 800,000 acres in its November 14 update."


def record(**changes):
    attrs = {
        "UniqueFireIdentifier": "2026-OR-EXAMPLE-001", "IrwinID": "{invented-incident-1}",
        "IncidentName": "Juniper Fire", "CpxName": "Different Umbrella Complex",
        "IsCpxChild": 0, "IncidentTypeCategory": "WF", "ActiveFireCandidate": 1,
        "IncidentSize": 800000.0, "POOState": "US-OR",
        "FireDiscoveryDateTime": int((NOW-timedelta(days=2)).timestamp()*1000),
        "ModifiedOnDateTime_dt": int(MODIFIED.timestamp()*1000),
    }
    attrs.update(changes)
    return {"attributes": attrs}


@pytest.fixture
def capture(monkeypatch):
    settings = {"payload": {"features": [record()]}, "calls": [], "wire": None}

    def fetch(url, **kwargs):
        settings["calls"].append((url, kwargs))
        response = requests.Response()
        response.status_code, response.url = 200, url
        response.headers["Content-Type"] = "application/json"
        response._content = json.dumps(settings["payload"]).encode()
        response.request = requests.Request("GET", url).prepare()
        settings["wire"] = response.content
        return response

    monkeypatch.setattr(source, "fetch_with_retry", fetch)
    return settings


def acquire(capture):
    with freeze_time(NOW):
        return source.fetch_active_fire_perimeters(strict=True)


def test_request_uses_documented_current_clock_field_without_redirects(capture):
    acquire(capture)
    url, options = capture["calls"][0]
    fields = parse_qs(urlsplit(url).query)["outFields"][0].split(",")
    assert "ModifiedOnDateTime_dt" in fields and "ModifiedOnDateTime" not in fields
    assert "TotalIncidentPersonnel" in fields
    assert options["allow_redirects"] is False
    assert len(capture["calls"]) == 1


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("changed", [{"TotalIncidentPersonnel": 900}, {"ActiveFireCandidate": 0}])
def test_conflicting_incident_rows_are_held_before_drafting(capture, reverse, changed):
    rows = [record(TotalIncidentPersonnel=670), record(**changed),
            record(UniqueFireIdentifier="2026-OR-EXAMPLE-002", TotalIncidentPersonnel=800)]
    capture["payload"]["features"] = rows[::-1] if reverse else rows
    metrics = {}
    with freeze_time(NOW):
        [other] = source.fetch_active_fire_perimeters(strict=True, metrics_out=metrics)
    assert other.complex_id == "2026-OR-EXAMPLE-002"
    assert metrics["held_rows"] == 1
    assert metrics["row_holds"]["conflicting_incident_rows"] == 1


@pytest.mark.parametrize("count", [None, 499, True, "670", 670.5, 2**31])
def test_unqualified_staffing_leaves_qualified_size_usable(capture, count):
    capture["payload"]["features"] = [record(TotalIncidentPersonnel=count)]
    [incident] = acquire(capture)
    bundle = build_fire_footprint_bundle(incident)
    assert source.report_personnel_fact(bundle, now=NOW) is None
    assert audit_story_bundle(bundle).prompt_ready


def test_identical_incident_rows_collapse_without_losing_qualified_context(capture):
    row = record(TotalIncidentPersonnel=670)
    capture["payload"]["features"] = [row, deepcopy(row)]
    [incident] = acquire(capture)
    assert source.report_personnel_fact(build_fire_footprint_bundle(incident), now=NOW)["value"] == 670


def test_older_capture_keeps_size_without_granting_staffing(capture):
    capture["payload"]["features"] = [record(TotalIncidentPersonnel=670)]
    [incident] = acquire(capture)
    incident.evidence["source_url"] = source._PREVIOUS_REPORT_URL
    bundle = build_fire_footprint_bundle(incident)
    assert audit_story_bundle(bundle).prompt_ready
    assert source.report_personnel_fact(bundle, now=NOW) is None


def test_staffing_must_keep_its_record_binding_and_measurement_clock(capture):
    capture["payload"]["features"] = [record(TotalIncidentPersonnel=670)]
    [incident] = acquire(capture)
    bundle = build_fire_footprint_bundle(incident)
    fact = source.report_personnel_fact(bundle, now=NOW)
    assert fact["as_of"] == MODIFIED.isoformat().replace("+00:00", "Z")
    assert source.report_personnel_fact(bundle, now=NOW + timedelta(days=5)) is None
    assert source.report_personnel_fact(bundle, now=NOW - timedelta(minutes=1)) is None
    bundle.human_impact = [json.loads(json.dumps(fact))]
    assert audit_story_bundle(bundle).prompt_ready
    bundle.human_impact[0]["value"] = 900
    assert not audit_story_bundle(bundle).prompt_ready


def test_generic_cached_staffing_cannot_bypass_the_report_binding(capture):
    [incident] = acquire(capture)
    bundle = build_fire_footprint_bundle(incident)
    bundle.human_impact = [{
        "claim": "900 personnel assigned", "value": 900, "source_name": "NIFC",
        "url": source.NIFC_QUERY_URL, "as_of": MODIFIED.isoformat(),
    }]
    assert not audit_story_bundle(bundle).prompt_ready


@pytest.mark.parametrize("value", ["670", 670], ids=["invalid", "unattached"])
def test_raw_staffing_does_not_leak_to_provider_requests_or_license_copy(capture, value):
    from src.two_bot import critic, fact_check, writer
    from src.two_bot.types import MemorySlice

    capture["payload"]["features"] = [record(TotalIncidentPersonnel=value)]
    [incident] = acquire(capture)
    bundle = build_fire_footprint_bundle(incident)
    prompts = [
        writer.build_writer_user_prompt(bundle, MemorySlice()),
        fact_check.prepare_request(COPY, bundle, verification_date=NOW.date())["contents"],
        critic.prepare_request(COPY, bundle, [], [])["contents"],
        critic.prepare_request(COPY, bundle, [], [], candidate_drafts=[COPY])["contents"],
    ]
    assert '"TotalIncidentPersonnel":' not in "\n".join(prompts)
    assert bundle.raw_signal_dump["evidence"]["source_record"]["TotalIncidentPersonnel"] == value
    rejected = fact_check.local_rejection("Oregon's Juniper Fire had 670 personnel assigned, NIFC reported.", [], bundle, {})
    assert rejected is not None and any("nifc_staffing" in check for check in rejected.failures)


@pytest.mark.parametrize("payload", [{"error": {"code": 400, "message": "Invented invalid field"}}, {}])
def test_service_error_or_missing_envelope_is_not_a_successful_empty_feed(capture, payload):
    capture["payload"] = payload
    with pytest.raises(SourceFetchError):
        acquire(capture)


def test_actual_parsed_capture_supplies_qualified_report_and_separate_clocks(capture):
    fc, = acquire(capture)
    with freeze_time(NOW+timedelta(days=1)):
        bundle = build_fire_footprint_bundle(fc)
    assert audit_story_bundle(bundle).prompt_ready
    assert bundle.when == MODIFIED.date().isoformat(), "A later view is not the report's measurement date"
    evidence = bundle.raw_signal_dump["evidence"]
    assert evidence["source_payload_sha256"] == hashlib.sha256(capture["wire"]).hexdigest()
    assert evidence["measurement_interval_known"] is False
    assert evidence["source_record"]["IncidentSize"] == 800000.0
    assert evidence["record_modified_at"].startswith(MODIFIED.date().isoformat())
    assert evidence["retrieved_at"].startswith(NOW.date().isoformat())
    assert bundle.country == "US"
    assert bundle.headline_metric == {"label": "reported_incident_area_acres", "value": 800000.0, "unit": "acres"}
    assert fc.name == "Juniper Fire", "An umbrella complex name cannot replace the named incident"


@pytest.mark.parametrize("stamp", [None, int((NOW+timedelta(days=1)).timestamp()*1000)])
def test_unknown_or_future_report_clock_cannot_borrow_discovery_or_retrieval(capture, stamp):
    capture["payload"] = {"features": [record(ModifiedOnDateTime_dt=stamp)]}
    assert acquire(capture) == []


def test_one_fresh_record_never_lends_freshness_to_an_old_incident(capture):
    old = record(UniqueFireIdentifier="old-incident", ModifiedOnDateTime_dt=int((NOW-timedelta(days=10)).timestamp()*1000))
    capture["payload"] = {"features": [old, record()]}
    rows = acquire(capture)
    assert [r.complex_id for r in rows] == ["2026-OR-EXAMPLE-001"]


@pytest.mark.parametrize("size", [float("inf"), float("nan"), -100.0, True])
def test_unusable_area_never_becomes_a_fire_candidate(capture, size):
    capture["payload"] = {"features": [record(IncidentSize=size)]}
    assert acquire(capture) == []


@pytest.mark.parametrize("state", ["CA-BC", "US-XX", None])
def test_unknown_or_foreign_region_never_becomes_an_assumed_us_incident(capture, state):
    capture["payload"] = {"features": [record(POOState=state)]}
    assert acquire(capture) == []


def test_packet_value_disagreement_is_held_by_the_real_builder_audit(capture):
    fc, = acquire(capture)
    fc.hectares += 50000
    with freeze_time(NOW):
        bundle = build_fire_footprint_bundle(fc)
    assert not audit_story_bundle(bundle).prompt_ready


def test_unnamed_incident_does_not_inherit_its_umbrella_name(capture):
    capture["payload"] = {"features": [record(IncidentName=None)]}
    fc, = acquire(capture)
    bundle = build_fire_footprint_bundle(fc)
    assert audit_story_bundle(bundle).prompt_ready
    assert next(f for f in bundle.current_facts if f["label"] == "incident_name")["value"] == "Unnamed incident"
    assert fc.name is None


def test_legacy_missing_clock_stays_missing_instead_of_becoming_today():
    fc = source.FireComplex("invented-legacy", "Invented fire", "US", "OR",
                            213000, None, 3, "fire_footprint_invented-legacy_tier3")
    with freeze_time(NOW + timedelta(days=1)):
        bundle = build_fire_footprint_bundle(fc)
    assert bundle.when == ""
    assert not audit_story_bundle(bundle).prompt_ready


@pytest.mark.parametrize("change", ["name", "date", "area", "origin", "record-value-rehashed"])
def test_source_packet_and_writing_facts_cannot_disagree_after_build(capture, change):
    fc, = acquire(capture)
    bundle = build_fire_footprint_bundle(fc)
    assert audit_story_bundle(bundle).prompt_ready
    if change == "name":
        next(f for f in bundle.current_facts if f["label"] == "incident_name")["value"] = "Different Umbrella Complex"
    elif change == "date":
        bundle.when = NOW.date().isoformat()
    elif change == "area":
        next(f for f in bundle.current_facts if f["label"] == "area_acres_approx")["value"] *= 2
    elif change == "origin":
        bundle.raw_signal_dump["evidence"]["source_url"] = "https://example.invalid/"
    else:
        packet = bundle.raw_signal_dump["evidence"]
        packet["source_record"]["IncidentSize"] *= 2
        packet["source_record_sha256"] = hashlib.sha256(json.dumps(
            packet["source_record"], sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode()).hexdigest()
    assert not audit_story_bundle(bundle).prompt_ready


def test_direct_report_policy_stays_manual_even_with_high_copy_scores():
    policy = recommend_approval_policy(source.KIND, signal_total=100, candidate_score={"total": 100})
    assert policy.mode == "manual_only" and not policy.can_auto_approve
    assert policy.recommended_delay_minutes is None


@pytest.mark.parametrize("own_count", [10, 620])
def test_a_below_floor_same_name_report_cannot_lend_staffing(monkeypatch, fresh_state, capture, own_count):
    from src.data import newsworthiness
    from src.editorial.newsworthiness import attach_human_impact

    other = record(UniqueFireIdentifier="2026-OR-EXAMPLE-002", IrwinID="{invented-incident-2}",
                   IncidentSize=22000, TotalIncidentPersonnel=700)
    capture["payload"]["features"] = [record(TotalIncidentPersonnel=own_count), other]

    def fetch_news(url, **_kwargs):
        reply = requests.Response()
        reply.status_code, reply.url = 200, url
        reply._content = json.dumps({"features": [other]}).encode()
        return reply

    monkeypatch.setattr(newsworthiness, "fetch_with_retry", fetch_news)
    with freeze_time(NOW, tick=True):
        fresh_state["news_events"] = newsworthiness._fetch_nifc_events(NOW)
        assert [item["value"] for item in fresh_state["news_events"][0]["impact"]] == [700, 22000]
        nifc.run_fire_footprint(fresh_state, {"id": "invented-same-name-floor", "sources": []})
        [candidate] = fresh_state["_triage_queue"]
        assert attach_human_impact([candidate], fresh_state["news_events"]) == int(own_count == 620)
    retained = candidate.bundle.raw_signal_dump["evidence"]["source_record"]
    assert retained["UniqueFireIdentifier"] == "2026-OR-EXAMPLE-001"
    assert [impact["value"] for impact in candidate.bundle.human_impact] == ([620] if own_count == 620 else [])
    assert len(capture["calls"]) == 1


def test_todays_generic_news_cannot_rescue_an_older_incident_crossing(monkeypatch, fresh_state, capture):
    from dataclasses import replace

    source_date = NOW - timedelta(days=4)
    capture["payload"]["features"] = [record(
        FireDiscoveryDateTime=int((source_date - timedelta(days=1)).timestamp() * 1000),
        ModifiedOnDateTime_dt=int(source_date.timestamp() * 1000),
    )]
    day = NOW.date().isoformat()
    fresh_state["news_events"] = [{
        "kind": "fire", "place": {"country": "US", "admin1": "OR", "name": "Juniper Fire"},
        "window_start": day, "window_end": day, "confidence": "verified",
        "impact": [{"claim": "700 personnel assigned", "value": 700, "source_name": "Invented",
                    "url": "https://example.test/news-report", "as_of": day}],
    }]
    for flag in ("THEHEAT_NEWSWORTHINESS_ENABLED", "THEHEAT_NEWS_BOOST_ENABLED"):
        monkeypatch.setenv(flag, "1")
    score = nifc.score_fire_footprint(hectares=800000 / 2.47105, tier=2, region="OR", has_name=True)
    monkeypatch.setattr(nifc, "score_fire_footprint", lambda **_kw: replace(score, total=71, threshold=72))
    with freeze_time(NOW, tick=True):
        [incident] = acquire(capture)
        assert build_fire_footprint_bundle(incident).when == source_date.date().isoformat()
        nifc.run_fire_footprint(fresh_state, {"id": "invented-qualified-older-incident", "sources": []})
    assert not fresh_state.get("_triage_queue")


@pytest.mark.parametrize("change", ["historical_context", "country"])
def test_changed_source_owned_context_stops_before_queue_and_paid_writer(monkeypatch, world, capture, change):
    transport, state, run, calls, _ = world
    monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    run.update(mode="alerts", id="invented-nifc-review-repair")
    stages = stage_fakes(calls, copy=COPY)
    monkeypatch.setattr(pipeline.writer, "write_tweet", stages[0])
    monkeypatch.setattr(safety, "check_llm", stages[1])
    monkeypatch.setattr(pipeline.fact_check, "fact_check", stages[2])
    monkeypatch.setattr(pipeline.critic, "critic_review", stages[3])
    original_admission = nifc._enqueue_story_candidate
    seen = []

    def changed_context(*args, **kwargs):
        bundle = kwargs["bundle"]
        assert audit_story_bundle(bundle).prompt_ready
        if change == "country":
            bundle.country = "CA"
        else:
            bundle.historical_context = {"previous_record_acres": 1000, "claim": "Largest fire in 100 years"}
        seen.append(audit_story_bundle(bundle).prompt_ready)
        return original_admission(*args, **kwargs)

    monkeypatch.setattr(nifc, "_enqueue_story_candidate", changed_context)
    with freeze_time(NOW, tick=True):
        nifc.run_fire_footprint(state, run)
        _drain_and_write_triage_queue(state, run)
    assert seen == [False], "Unsupported source identity/history must fail the real audit"
    assert calls == [] and state["drafts"] == [] and transport.x_posts == []
    assert state.get("_triage_queue", []) == []
    assert run["sources"][-1]["promoted"] == 0
    assert run["sources"][-1]["details"]["admission_holds"] == 1


@pytest.mark.parametrize("scheduled", [False, True], ids=["operator-manual-draft", "ordinary-automatic-hold"])
@pytest.mark.parametrize("staffing", [False, True], ids=["size-only", "same-row-staffing"])
def test_real_runner_admission_checks_and_save_keep_manual_only_policy(monkeypatch, world, capture, scheduled, staffing):
    transport, state, run, calls, _ = world
    monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule" if scheduled else "workflow_dispatch")
    run.update(mode="alerts", id="invented-nifc-report-run")
    copy = COPY
    if staffing:
        capture["payload"]["features"] = [record(TotalIncidentPersonnel=670)]
        monkeypatch.setenv("THEHEAT_NEWSWORTHINESS_ENABLED", "1")
        monkeypatch.setenv("THEHEAT_NEWS_ENRICH_ENABLED", "1")
        copy = "NIFC listed 670 personnel assigned to Oregon's Juniper Fire in its November 14 update."
    stages = stage_fakes(calls, copy=copy)
    monkeypatch.setattr(pipeline.writer, "write_tweet", stages[0])
    monkeypatch.setattr(safety, "check_llm", stages[1])
    monkeypatch.setattr(pipeline.fact_check, "fact_check", stages[2])
    monkeypatch.setattr(pipeline.critic, "critic_review", stages[3])
    with freeze_time(NOW, tick=True):
        nifc.run_fire_footprint(state, run)
        assert len(state.get("_triage_queue", [])) == 1
        assert run["sources"][-1]["promoted"] == 1
        _drain_and_write_triage_queue(state, run)
    assert transport.x_posts == []
    if scheduled:
        assert calls == [] and state["drafts"] == []
    else:
        assert calls == ["writer", "safety", "fact_check", "critic"]
        draft, = state["drafts"]
        assert draft["text"] == copy
        assert draft["status"] == "pending" and draft["approval_mode"] == "manual"
        assert not draft.get("approval_binding") and not draft.get("auto_publish_at")
        assert draft["review_binding"]["kind"] == "model"
        assert draft["review_context"]["two_bot"]["bundle"]["when"] == MODIFIED.date().isoformat()
        impact = draft["review_context"]["two_bot"].get("human_impact") or []
        if staffing:
            [fact] = impact
            assert fact["value"] == 670
            assert fact["as_of"] == MODIFIED.isoformat().replace("+00:00", "Z")
        else:
            assert not impact
        saved = deepcopy(state)
        with freeze_time(NOW, tick=True):
            nifc.run_fire_footprint(state, run)
        assert state["drafts"] == saved["drafts"]
        assert state.get("publish_ledger") == saved.get("publish_ledger")
        assert len(capture["calls"]) == 1 and len(calls) == 4


def test_failed_admission_is_not_reported_as_a_promotion(monkeypatch, fresh_state, capture):
    # The parsed record remains genuine to this invented capture. Deliberately
    # change its value before the builder; no audit is patched to make it pass.
    fc, = acquire(capture)
    fc.hectares += 50000
    monkeypatch.setattr(nifc, "_fetch_strict", lambda *args, **kwargs: [fc])
    run = {"sources": []}
    with freeze_time(NOW):
        nifc.run_fire_footprint(fresh_state, run)
    assert fresh_state.get("_triage_queue", []) == []
    assert run["sources"][-1]["promoted"] == 0
    assert run["sources"][-1]["status"] == "degraded"
    assert run["sources"][-1]["details"]["admission_holds"] == 1
