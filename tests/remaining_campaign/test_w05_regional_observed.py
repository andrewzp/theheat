"""W05: national-service observed temperature through the real runner, admission, pipeline and review.

Every packet, station id and value is invented; no AEMET/IMD/SAWS bytes were
fetched. Registered places come from the checked-in place registry. Model stages
are offline fakes through the real provider boundary; the deterministic claim floor
inside the real pipeline still runs.
"""
from __future__ import annotations

from contextlib import redirect_stdout
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json

import pytest
from freezegun import freeze_time

from src.data import places, regional_observations as ro
from src.data.temperature_evidence import temperature_claim_failures
from src.editorial import revisions
from src.orchestrator.sources import regional_observed as runner
from src.orchestrator.triage_queue import _drain_and_write_triage_queue
from src.state import DEFAULT_STATE
from src.two_bot import pipeline
from tests.live_content_harness import trap_network
from tests.nhc_advisory_pipeline_helpers import stage_fakes

RETRIEVED = "2026-10-29T08:00:00Z"
DAY = "2026-10-28"
VALUE_COPY = ("A station at Madrid logged 47.3°C for its 28 October reporting day, AEMET data show, "
              "above the 42°C absolute band for its latitude.")
RECORD_COPY = "Madrid set a new record: 47.3°C, the hottest day ever measured there, AEMET data show."


def _packet(adapter: str, payload: str, stations: list[dict], *, access=True, contract=None, requested=None) -> dict:
    packet = {
        "schema": ro.PACKET_SCHEMA, "adapter": adapter, "retrieved_at": RETRIEVED,
        "access": {"arrangement": "invented_owner_key", "terms_reference": "invented terms note"} if access else None,
        "requested": {"date": DAY, "stations": requested or [s["station_id"] for s in stations]},
        "stations": stations, "payload": payload, "payload_sha256": hashlib.sha256(payload.encode()).hexdigest(),
    }
    if contract is not None:
        packet["schema_contract"] = contract
    return packet


def aemet_packet(**kw) -> dict:
    rows = [
        {"fecha": DAY, "indicativo": "9X01", "nombre": "MADRID", "provincia": "MADRID", "altitud": "667",
         "tmax": "47,3", "horatmax": "15:40", "tmin": "30,1", "horatmin": "06:10"},
        {"fecha": DAY, "indicativo": "9X02", "nombre": "MADRID", "provincia": "MADRID", "altitud": "690",
         "tmax": "46,0", "horatmax": "16:00", "tmin": "", "horatmin": ""},
        {"fecha": DAY, "indicativo": "9X03", "nombre": "MADRID", "provincia": "MADRID", "altitud": "650",
         "tmax": "", "horatmax": "", "tmin": "", "horatmin": ""},
    ]
    stations = [
        {"station_id": "9X01", "name": "Madrid", "country": "Spain", "lat": 40.42, "lon": -3.7, "elevation_m": 667},
        {"station_id": "9X02", "name": "Madrid", "country": "Spain", "lat": 40.45, "lon": -3.69, "elevation_m": 690},
        {"station_id": "9X03", "name": "Madrid", "country": "Spain", "lat": 40.41, "lon": -3.72, "elevation_m": 650},
    ]
    return _packet("aemet", json.dumps(rows), stations, **kw)


IMD_CONTRACT = {"version": "invented-imd-contract-1", "unit": "C",
                "field_map": {"station_id": "stn", "date": "obs_date", "tmax_c": "max_c", "qc_flag": "qc"}}


def imd_packet(**kw) -> dict:
    payload = "stn,obs_date,max_c,qc\nIN-F1,2026-10-28,51.2,\nIN-F2,2026-10-28,52.4,S\n"
    stations = [{"station_id": "IN-F1", "name": "Navapur Ficticio", "country": "India", "lat": 21.1, "lon": 73.8},
                {"station_id": "IN-F2", "name": "Kalpi Ficticio", "country": "India", "lat": 21.3, "lon": 74.1}]
    return _packet("imd", payload, stations, **kw)


def saws_packet(**kw) -> dict:
    payload = "id,date,tx\nZA-F1,2026-10-28,44.0\n"
    stations = [{"station_id": "ZA-F1", "name": "Vlakte Ficticio", "country": "South Africa", "lat": -28.1, "lon": 21.2}]
    return _packet("saws", payload, stations, **kw)


@pytest.fixture
def offline(monkeypatch):
    trap_network(monkeypatch.setattr)
    for name, value in (("ANTHROPIC_API_KEY", "invented-no-provider-access"),
                        ("GEMINI_API_KEY", "invented-no-provider-access"), ("THEHEAT_WRITER_SAMPLES", "1"),
                        ("THEHEAT_CRITIC_REVISE_ENABLED", "0"), ("THEHEAT_CRITIC_ENABLED", "1"),
                        ("THEHEAT_TRIAGE_ENABLED", "0")):
        monkeypatch.setenv(name, value)
    monkeypatch.setattr("src.voice.safety.GEMINI_API_KEY", "invented-no-provider-access")
    monkeypatch.delenv("THEHEAT_PRODUCTION_PAUSED", raising=False)
    # This fixture is also imported by the episode journey. Keep the invented
    # packet clock with the fixture so that consumer tests in either module
    # use it. Explicit boundary cases below retain production expiry checks.
    with freeze_time(RETRIEVED):
        yield monkeypatch


def _produce(patch, packets, *, copy=VALUE_COPY, state=None):
    sent: list[str] = []
    writer, safety, fact, critic = stage_fakes(sent, copy=copy)
    patch.setattr(pipeline.writer, "write_tweet", writer)
    patch.setattr(pipeline, "run_safety_pipeline", safety)
    patch.setattr(pipeline.fact_check, "fact_check", fact)
    patch.setattr(pipeline.critic, "critic_review", critic)
    state = deepcopy(DEFAULT_STATE) if state is None else state
    run: dict = {"id": "invented-run-w05", "started_at": RETRIEVED, "sources": []}
    with redirect_stdout(io.StringIO()):
        runner.run_regional_observed(state, run, packets)
        _drain_and_write_triage_queue(state, run)
    details = next(row["details"] for row in run["sources"] if row["source"] == "regional_observed")
    return state, run, details, sent


# --- 05.1 adapters and named holds -------------------------------------------------
def test_each_adapter_yields_typed_evidence_or_its_own_named_hold():
    parsed = ro.parse_packet(aemet_packet())
    assert parsed["denominators"] == {"requested_stations": 3, "returned_stations": 3, "qualified_station_days": 2}
    evidence = parsed["observations"][0]["evidence"]
    assert evidence["evidence_type"] == "observed" and evidence["source_product"] == "aemet-opendata-climatological-daily-v1"
    assert evidence["variables"]["TMAX"]["value_c"] == 47.3 and evidence["baseline"] is None
    assert {row["reason"] for row in parsed["exclusions"]} == {"missing_value"}
    with pytest.raises(ro.RegionalHold) as hold:
        ro.parse_packet(saws_packet(access=False))
    assert (hold.value.adapter, hold.value.code) == ("saws", "access_unavailable") and "SAWS" in hold.value.text
    with pytest.raises(ro.RegionalHold) as hold:
        ro.parse_packet(imd_packet())  # no owner schema contract
    assert (hold.value.adapter, hold.value.code) == ("imd", "schema_contract_unverified")
    imd = ro.parse_packet(imd_packet(contract=IMD_CONTRACT))
    assert imd["denominators"]["qualified_station_days"] == 1
    assert imd["exclusions"] == [{"station_id": "IN-F2", "valid_date": DAY, "variable": "TMAX", "reason": "qc_flagged"}]
    tampered = aemet_packet()
    tampered["payload"] = tampered["payload"].replace("47,3", "49,9")
    with pytest.raises(ro.RegionalHold) as hold:
        ro.parse_packet(tampered)
    assert hold.value.code == "payload_digest_mismatch"


# --- 05.2 station admission ---------------------------------------------------------
def test_station_joins_registered_point_but_never_falls_back_to_a_nearby_city(monkeypatch):
    exact = ro.admit_station([{"station_id": "9X01", "name": "Madrid", "country": "Spain", "lat": 40.42, "lon": -3.7}], DAY)
    assert exact["join"] == "registered_sampling_point" and exact["place"]["place_id"] == "pl0322"
    near = ro.admit_station([{"station_id": "9X02", "name": "Madrid", "country": "Spain", "lat": 40.45, "lon": -3.69}], DAY)
    assert near["join"] == "station_point_distinct_from_named_place" and near["place"]["place_id"].startswith("ux")
    moved = [{"station_id": "9X01", "name": "Madrid", "country": "Spain", "lat": 40.42, "lon": -3.7,
              "effective_to": "2026-01-01"},
             {"station_id": "9X01", "name": "Madrid", "country": "Spain", "lat": 40.43, "lon": -3.7,
              "effective_from": "2026-06-01"}]
    with pytest.raises(ValueError, match="station_relocation_period_unresolved"):
        ro.admit_station(moved, "2026-03-01")
    assert ro.admit_station(moved, DAY)["station_lat"] == 40.43
    twin = [{"place_id": f"plfict{i}", "city": "Villa Ficticia", "country": "Spain", "country_code": "ES",
             "lat": 39.0 + i, "lon": -2.0, "aliases": []} for i in (0, 1)]
    monkeypatch.setattr(places, "registry", lambda: tuple(twin))
    places.resolve_place.cache_clear()
    try:
        with pytest.raises(ValueError, match="ambiguous_station_place"):
            ro.admit_station([{"station_id": "V1", "name": "Villa Ficticia", "country": "Spain", "lat": 39.5,
                               "lon": -2.0}], DAY)
    finally:
        places.resolve_place.cache_clear()


# --- 05.3 time semantics ------------------------------------------------------------
def test_source_day_is_not_a_utc_day_and_currentness_follows_support():
    support = ro.time_support(DAY, RETRIEVED, max_lag_days=4)
    assert support["valid_start"] is None and support["valid_end"] is None and support["timezone"] is None
    assert support["currentness"] == "current" and support["reporting_interval_known"] is False
    assert ro.time_support("2026-10-20", RETRIEVED, max_lag_days=4)["currentness"] == "stale"
    assert ro.time_support("2026-10-30", RETRIEVED, max_lag_days=4)["currentness"] == "invalid_future_day"
    stale = ro.parse_packet(aemet_packet())["observations"][0]
    stale["evidence"] = {**stale["evidence"], "time_support": ro.time_support("2026-10-20", RETRIEVED, max_lag_days=4)}
    assert ro.build_candidate(stale) == (None, "time_support_stale")


def test_current_observation_still_expires_and_refuses_future_capture():
    observation = ro.parse_packet(aemet_packet())["observations"][0]
    day = datetime.fromisoformat(DAY).replace(tzinfo=timezone.utc)
    last_day = day + timedelta(days=ro.ADAPTERS["aemet"].max_lag_days, hours=23)
    bundle, reason = ro.build_candidate(observation, now=last_day)
    assert bundle is not None and reason is None
    assert ro.build_candidate(observation, now=last_day + timedelta(days=1)) == (None, "time_support_stale")
    before_capture = datetime.fromisoformat(RETRIEVED.replace("Z", "+00:00")) - timedelta(seconds=1)
    assert ro.build_candidate(observation, now=before_capture) == (None, "time_support_future_capture")


# --- 05.4 comparator warrant --------------------------------------------------------
def test_record_wording_needs_the_scoped_warrant_otherwise_value_only():
    observation = ro.parse_packet(aemet_packet())["observations"][0]
    warrant = ro.qualify_comparison(observation["evidence"], {"reconciled": True, "source_product": "ghcn"})
    assert warrant["claim_scope"] == "value_or_absolute_band_only"
    assert warrant["reasons"] == ["comparator_warrant_not_scoped_to_this_product"]
    bundle, reason = ro.build_candidate(observation, now=datetime.fromisoformat(RETRIEVED.replace("Z", "+00:00")))
    assert reason is None and bundle is not None
    assert temperature_claim_failures(RECORD_COPY, bundle)
    assert temperature_claim_failures(VALUE_COPY, bundle) == []
    facts = {row["label"]: row["value"] for row in bundle.current_facts}
    assert "no record" in facts["claim_limit"] and facts["source_station"] == "Madrid (9X01)"


# --- 05.5 multi-region production through admission ---------------------------------
def test_one_region_hold_does_not_stop_others_and_denominators_are_explicit(offline):
    state, run, details, _sent = _produce(offline, [aemet_packet(), imd_packet(), saws_packet(access=False)])
    regions = details["regional_observed"]["regions"]
    assert regions["aemet"]["status"] == "processed" and regions["aemet"]["candidates_admitted"] == 2
    assert (regions["aemet"]["requested_stations"], regions["aemet"]["returned_stations"],
            regions["aemet"]["qualified_station_days"]) == (3, 3, 2)
    assert regions["imd"]["hold"] == "schema_contract_unverified"
    assert regions["saws"]["hold"] == "access_unavailable" and regions["saws"]["owner_action"]
    entry = next(row for row in run["sources"] if row["source"] == "regional_observed")
    assert entry["status"] == "degraded" and entry["promoted"] == 2
    assert details["regional_observed"]["discovery_cap"] is None
    assert "not national" in details["regional_observed"]["scope"]


@pytest.mark.parametrize("conflict", [
    "changed-value", "inside-other-packet", "changed-station-metadata", "overlapping-metadata",
    "outside-product-country",
])
@pytest.mark.parametrize("reverse", [False, True])
def test_same_adapter_packet_conflict_cannot_spend_a_writer_on_that_station_day(offline, conflict, reverse):
    first = aemet_packet(requested=["9X01"])
    competing = deepcopy(first)
    row = json.loads(first["payload"])[0]
    if conflict == "outside-product-country":
        competing["stations"][0].update(name="Paris", country="France", lat=48.86, lon=2.35)
    elif conflict in ("changed-station-metadata", "overlapping-metadata"):
        changed = {**competing["stations"][0], "name": "Madrid distinto", "lat": 40.5}
        if conflict == "overlapping-metadata":
            competing["stations"].append(changed)
        else:
            competing["stations"][0] = changed
    else:
        contrary = {**row, "tmax": "35,1"}
        competing["payload"] = json.dumps([row, contrary] if conflict == "inside-other-packet" else [contrary])
        competing["payload_sha256"] = hashlib.sha256(competing["payload"].encode()).hexdigest()
    # An unrelated reporting day remains eligible even for the same station.
    peer = deepcopy(first)
    peer_day = "2026-10-29"
    peer["requested"]["date"] = peer_day
    peer["payload"] = peer["payload"].replace(DAY, peer_day)
    peer["payload_sha256"] = hashlib.sha256(peer["payload"].encode()).hexdigest()
    packets = [first, competing, peer]
    if reverse:
        packets.reverse()
    offline.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1")
    state, run, details, sent = _produce(offline, packets, copy=VALUE_COPY.replace("28 October", "29 October"))
    [draft] = state["drafts"]
    assert draft["tweet_date"] == peer_day
    assert sent == ["writer", "safety", "fact_check", "critic"]
    region = details["regional_observed"]["regions"]["aemet"]
    assert (region["requested_stations"], region["returned_stations"]) == (1, 1)
    assert (region["requested_station_days"], region["returned_station_days"]) == (2, 2)
    assert (region["qualified_station_days"], region["candidates_admitted"]) == (1, 1)
    assert region["exclusions"]["conflicting_station_day_across_packets"] == 1
    assert run["sources"][0]["promoted"] == 1


@pytest.mark.parametrize("reverse", [False, True])
def test_same_raw_row_with_disputed_quality_mapping_never_reaches_the_writer(offline, reverse):
    flagged = imd_packet(contract=deepcopy(IMD_CONTRACT), requested=["IN-F2"])
    unmapped = deepcopy(flagged)
    del unmapped["schema_contract"]["field_map"]["qc_flag"]
    packets = [flagged, unmapped, aemet_packet(requested=["9X01"])]
    if reverse:
        packets.reverse()
    offline.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1")
    state, run, details, sent = _produce(offline, packets)
    [draft] = state["drafts"]
    evidence = draft["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["evidence"]
    assert evidence["adapter"] == "aemet"
    assert sent == ["writer", "safety", "fact_check", "critic"]
    imd = details["regional_observed"]["regions"]["imd"]
    assert imd["returned_station_days"] == 1
    assert imd["qualified_station_days"] == imd["candidates_admitted"] == 0
    assert imd["exclusions"]["qc_flagged"] == 1
    assert imd["exclusions"]["conflicting_station_day_across_packets"] == 1
    assert run["sources"][0]["promoted"] == 1


@pytest.mark.parametrize("reverse", [False, True])
def test_overlapping_identical_station_row_and_held_packet_preserve_qualified_evidence(offline, reverse):
    first = aemet_packet(requested=["9X01"])
    second = deepcopy(first)
    second["access"]["arrangement"] = "invented alternative permitted access"
    rows = json.loads(first["payload"])
    second["payload"] = json.dumps(rows[:1])
    second["payload_sha256"] = hashlib.sha256(second["payload"].encode()).hexdigest()
    held = aemet_packet(requested=["9X01"], access=False)
    packets = [first, second, held]
    if reverse:
        packets.reverse()
    state, run, details, sent = _produce(offline, packets)
    [draft] = state["drafts"]
    assert sent == ["writer", "safety", "fact_check", "critic"]
    region = details["regional_observed"]["regions"]["aemet"]
    assert region["status"] == "processed" and region["packet_holds"] == {"access_unavailable": 1}
    assert region["requested_station_days"] == region["returned_station_days"] == 1
    assert region["qualified_station_days"] == region["candidates_admitted"] == 1
    assert region["exclusions"]["duplicate_station_day_across_packets"] == 1
    assert run["sources"][0]["observed"] == run["sources"][0]["promoted"] == 1
    # Keep the complete chosen observation, including its original packet SHA.
    retained = draft["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["evidence"]
    eligible = [ro.parse_packet(packet)["observations"][0]["evidence"] for packet in (first, second)]
    chosen = min(eligible, key=lambda evidence: evidence["revision_id"])
    assert retained["source_payload_sha256"] == chosen["source_payload_sha256"]
    assert retained["access_arrangement"] == chosen["access_arrangement"]


@pytest.mark.parametrize("reverse", [False, True])
def test_future_capture_does_not_conflict_with_current_station_day(offline, reverse):
    first = aemet_packet(requested=["9X01"])
    future = deepcopy(first)
    future["retrieved_at"] = "2026-10-29T08:00:01Z"
    future["payload"] = future["payload"].replace("47,3", "35,1")
    future["payload_sha256"] = hashlib.sha256(future["payload"].encode()).hexdigest()
    packets = [future, first] if reverse else [first, future]
    state, run, details, sent = _produce(offline, packets)
    assert len(state["drafts"]) == 1
    assert sent == ["writer", "safety", "fact_check", "critic"]
    region = details["regional_observed"]["regions"]["aemet"]
    assert region["exclusions"]["time_support_future_capture"] == 1
    assert not region["exclusions"].get("conflicting_station_day_across_packets")
    assert region["returned_station_days"] == region["qualified_station_days"] == 1
    assert run["sources"][0]["promoted"] == 1


def test_held_only_packet_summary_is_stable(offline):
    unavailable = aemet_packet(access=False)
    tampered = aemet_packet()
    tampered["payload_sha256"] = "0" * 64
    _, _, first, _ = _produce(offline, [tampered, unavailable])
    _, _, second, _ = _produce(offline, [unavailable, tampered])
    first_region = first["regional_observed"]["regions"]["aemet"]
    second_region = second["regional_observed"]["regions"]["aemet"]
    assert first_region == second_region
    assert first_region["packet_holds"] == {"access_unavailable": 1, "payload_digest_mismatch": 1}


def test_only_the_requested_station_and_day_reach_the_real_runner(offline):
    packet = aemet_packet(requested=["9X01", "9X03"])
    rows = json.loads(packet["payload"])
    rows[2].update(fecha="2026-10-27", tmax="51,0")
    packet["payload"] = json.dumps(rows)
    packet["payload_sha256"] = hashlib.sha256(packet["payload"].encode()).hexdigest()
    state, run, details, sent = _produce(offline, [packet])
    region = details["regional_observed"]["regions"]["aemet"]
    assert (region["requested_stations"], region["returned_stations"], region["qualified_station_days"]) == (2, 1, 1)
    assert region["exclusions"] == {"station_not_requested": 1, "reporting_day_not_requested": 1}
    assert run["sources"][0]["promoted"] == 1 and "writer" in sent, state.get("suppressions")
    [draft] = state["drafts"]
    assert {fact["label"]: fact["value"] for fact in draft["review_context"]["facts"]}["Source station"] == "Madrid (9X01)"


@pytest.mark.parametrize("crossing", ["selection", "writer", "save"])
def test_regional_daily_window_is_current_at_the_actual_use_boundary(offline, crossing):
    from src.editorial import draft_admission
    from src.orchestrator.candidate_budget import CandidateBudget
    from src.orchestrator.suppression import _suppression_context
    from src.two_bot import memory

    state = deepcopy(DEFAULT_STATE)
    run = {"id": "invented-regional-window", "mode": "alerts", "sources": []}
    early, late = "2026-11-01T23:59:59Z", "2026-11-02T00:00:00Z"
    current_packet = aemet_packet(requested=["9X01"])
    next_packet = deepcopy(current_packet)
    next_packet["requested"]["date"] = "2026-10-29"
    next_packet["payload"] = next_packet["payload"].replace(DAY, "2026-10-29")
    next_packet["payload_sha256"] = hashlib.sha256(next_packet["payload"].encode()).hexdigest()
    offline.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0")
    offline.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "0")
    called: list[str] = []
    write_old, safety, fact, critic = stage_fakes(called, copy=VALUE_COPY)
    write_new, _, _, _ = stage_fakes(called, copy=VALUE_COPY.replace("28 October", "29 October"))
    seen = []

    def write(bundle, *args, **kwargs):
        seen.append(bundle.when)
        writer = write_old if bundle.when == DAY else write_new
        return writer(bundle, *args, **kwargs)

    for obj, name, fun in [(pipeline.writer, "write_tweet", write),
                            (pipeline, "run_safety_pipeline", safety),
                            (pipeline.fact_check, "fact_check", fact),
                            (pipeline.critic, "critic_review", critic)]:
        offline.setattr(obj, name, fun)
    with freeze_time(early) as clock, _suppression_context(state, source="alerts", run_id=run["id"]):
        runner.run_regional_observed(state, run, [current_packet, next_packet] if crossing == "selection" else [current_packet])
        assert len(state["_triage_queue"]) == (2 if crossing == "selection" else 1)
        if crossing == "selection":
            clock.move_to(late)
        elif crossing == "writer":
            original = memory.build_memory_slice

            def move_for_writer(*args, **kwargs):
                clock.move_to(late)
                return original(*args, **kwargs)

            offline.setattr(memory, "build_memory_slice", move_for_writer)
        else:
            original = draft_admission.plan_draft_admission

            def move_for_save(*args, **kwargs):
                clock.move_to(late)
                return original(*args, **kwargs)

            offline.setattr(draft_admission, "plan_draft_admission", move_for_save)
        budget = CandidateBudget(operation="alerts", limit=1)
        _drain_and_write_triage_queue(state, run, candidate_budget=budget)
    if crossing == "selection":
        [draft] = state["drafts"]
        assert seen == ["2026-10-29"] and draft["status"] == "pending"
        assert called == ["writer", "safety", "fact_check", "critic"] and budget.attempts == 1
    elif crossing == "writer":
        assert not called and budget.attempts == 0 and not state["drafts"]
    else:
        assert called == ["writer", "safety", "fact_check", "critic"] and budget.attempts == 1
        assert state["drafts"] == []
    assert any("time_support_stale" in " ".join(row["reasons"]) for row in state["suppressions"])


def test_manual_sender_refuses_a_regional_observation_outside_its_source_window(offline):
    from src.orchestrator import posting

    state, _, _, _ = _produce(offline, [aemet_packet(requested=["9X01"])])
    [draft] = state["drafts"]
    revisions.record_human_review(draft)
    revisions.authorize_draft(draft, "manual", intent_id="invented-regional-intent")
    draft["status"] = "approved"
    offline.setenv("DRAFT_ID", draft["id"])
    offline.setenv("PUBLISH_INTENT_ID", "invented-regional-intent")
    offline.setenv("THEHEAT_SENDER_TEXT_SOURCE", "state")
    safety_calls = []
    offline.setattr(posting, "run_safety_pipeline", lambda *a: (safety_calls.append(a) is None, None))
    with freeze_time("2026-11-02T00:00:00Z"):
        posting.run_manual_tweet(state, {"sources": []})
    assert safety_calls == [] and state["publish_ledger"] == {}
    assert draft["status"] == "pending" and "time_support_stale" in draft["post_error"]


@pytest.mark.parametrize("replace_raw_kind", [False, True])
def test_regional_time_guard_refuses_hot_observation_relabelled_as_cold(offline, replace_raw_kind):
    state, _, _, _ = _produce(offline, [aemet_packet(requested=["9X01"])])
    [draft] = state["drafts"]
    assert ro.draft_time_hold(draft) is None
    bundle = draft["review_context"]["two_bot"]["bundle"]
    draft["type"] = bundle["signal_kind"] = "absolute_extreme_cold"
    if replace_raw_kind:
        bundle["raw_signal_dump"]["kind"] = "cold"
    assert ro.draft_time_hold(draft) == "time_support_unverified"


def test_regional_time_guard_accepts_the_producers_cold_identity(offline):
    packet = aemet_packet(requested=["9X01"])
    [row, *_] = json.loads(packet["payload"])
    row.update(tmax="", tmin="-35,1")
    packet["payload"] = json.dumps([row])
    packet["payload_sha256"] = hashlib.sha256(packet["payload"].encode()).hexdigest()
    [observation] = ro.parse_packet(packet)["observations"]
    bundle, reason = ro.build_candidate(observation)
    assert reason is None and bundle.signal_kind == "absolute_extreme_cold"
    assert ro.bundle_time_hold(bundle) is None


def test_a_foreign_station_cannot_use_the_aemet_product_label(offline):
    packet = aemet_packet(requested=["9X01"])
    packet["stations"][0].update(name="Paris", country="France", lat=48.86, lon=2.35)
    state, run, details, sent = _produce(offline, [packet])
    region = details["regional_observed"]["regions"]["aemet"]
    assert region["exclusions"]["station_outside_product_country"] == 1
    assert region["qualified_station_days"] == run["sources"][0]["promoted"] == 0
    assert not sent and not state["drafts"]


@pytest.mark.parametrize(("field", "bad_value"), [
    ("lon", None), ("lat", False), ("lat", {}), ("lat", 10**400),
    ("name", None), ("aliases", ["Madrid", {}]), ("effective_from", {}),
    ("effective_to", "invented invalid date"),
], ids=["missing-longitude", "boolean-latitude", "object-latitude", "coordinate-overflow",
        "missing-name", "malformed-alias", "malformed-start", "malformed-end"])
def test_invalid_station_metadata_holds_only_that_station_in_the_real_runner(offline, field, bad_value):
    packet = aemet_packet(requested=["9X01", "9X02"])
    bad = packet["stations"][1]
    if field == "lon" and bad_value is None:
        bad.pop(field)
    else:
        bad[field] = bad_value
    # Encounter the bad station before its valid peer.
    rows = json.loads(packet["payload"])
    packet["payload"] = json.dumps([rows[1], rows[0]])
    packet["payload_sha256"] = hashlib.sha256(packet["payload"].encode()).hexdigest()
    state, run, details, sent = _produce(offline, [packet])
    region = details["regional_observed"]["regions"]["aemet"]
    assert region["status"] == "processed"
    assert region["requested_stations"] == region["returned_stations"] == 2
    assert region["qualified_station_days"] == run["sources"][0]["promoted"] == 1
    assert region["exclusions"] == {"station_metadata_invalid": 1}
    assert sent == ["writer", "safety", "fact_check", "critic"]
    [draft] = state["drafts"]
    assert {fact["label"]: fact["value"] for fact in draft["review_context"]["facts"]}["Source station"] == "Madrid (9X01)"


def test_unindexable_station_metadata_does_not_suppress_a_valid_peer(offline):
    packet = aemet_packet(requested=["9X01", "9X02"])
    packet["stations"][1]["station_id"] = None
    state, run, details, sent = _produce(offline, [packet])
    region = details["regional_observed"]["regions"]["aemet"]
    assert region["status"] == "processed"
    assert region["qualified_station_days"] == run["sources"][0]["promoted"] == 1
    assert region["exclusions"] == {
        "station_metadata_invalid": 1, "station_metadata_missing": 1, "station_not_requested": 1,
    }
    assert sent == ["writer", "safety", "fact_check", "critic"]
    assert len(state["drafts"]) == 1

    packet["stations"] = [{"station_id": None}]
    state, run, details, sent = _produce(offline, [packet])
    region = details["regional_observed"]["regions"]["aemet"]
    assert (region["status"], region["hold"]) == ("held", "packet_shape")
    assert run["sources"][0]["promoted"] == 0 and not sent and not state["drafts"]


@pytest.mark.parametrize("daily_highs", [
    ("47,3", "47,3"), ("47,3", "50,1"), ("50,1", "47,3"), ("47,3", "50,1", "47,3"),
])
def test_duplicate_station_day_counts_once_and_conflicting_values_are_held(offline, daily_highs):
    packet = aemet_packet(requested=["9X01"])
    first = json.loads(packet["payload"])[0]
    packet["payload"] = json.dumps([{**first, "tmax": high} for high in daily_highs])
    packet["payload_sha256"] = hashlib.sha256(packet["payload"].encode()).hexdigest()
    state, run, details, sent = _produce(offline, [packet])
    region = details["regional_observed"]["regions"]["aemet"]
    identical = len(set(daily_highs)) == 1
    assert region["requested_stations"] == region["returned_stations"] == 1
    assert region["qualified_station_days"] == run["sources"][0]["promoted"] == int(identical)
    assert region["exclusions"] == {("duplicate_station_day" if identical else "conflicting_station_day"): 1}
    assert bool(sent) is identical and bool(state["drafts"]) is identical


@pytest.mark.parametrize("requested", [
    {"stations": ["9X01"]},
    {"date": "2026-10-32", "stations": ["9X01"]},
    {"date": "20261028", "stations": ["9X01"]},
    {"date": DAY, "stations": ["9X01", False]},
    {"date": DAY, "stations": []},
])
def test_unusable_request_scope_is_held(requested):
    packet = aemet_packet()
    packet["requested"] = requested
    with pytest.raises(ro.RegionalHold) as hold:
        ro.parse_packet(packet)
    assert hold.value.code == "packet_shape"


def test_flag_off_runner_does_nothing(offline):
    offline.delenv(runner.FLAG, raising=False)
    state = deepcopy(DEFAULT_STATE)
    run: dict = {"sources": []}
    runner.run_regional_observed(state, run)
    assert run["sources"] == []
    offline.setenv(runner.FLAG, "true")
    runner.run_regional_observed(state, run)
    assert run["sources"] == []


# --- 05.6 editorial consumption ------------------------------------------------------
def test_value_copy_reaches_a_reviewable_draft_and_source_change_invalidates_review(offline):
    state, _run, _details, sent = _produce(offline, [aemet_packet()])
    drafts = [d for d in state["drafts"] if (d.get("review_context") or {}).get("source_key") == "regional_observed"]
    assert drafts, state.get("suppressions")
    draft = drafts[0]
    facts = {row["label"]: row["value"] for row in draft["review_context"]["facts"]}
    assert facts["Claim scope"] == "value_or_absolute_band_only" and facts["Source reporting day"] == DAY
    bundle = draft["review_context"]["two_bot"]["bundle"]
    assert bundle["raw_signal_dump"]["evidence"]["comparison_warrant"]["claim_scope"] == "value_or_absolute_band_only"
    assert "writer" in sent
    # Saved claim reference: the operator links the quoted value to the retained station fact.
    from src.editorial import operator_claim_references as refs
    pointer = next(f"/current_facts/{i}" for i, row in enumerate(bundle["current_facts"])
                   if row["label"] == "source_station")
    quote = "47.3°C"
    start = draft["text"].index(quote)
    saved = refs.build_operator_claim_references(draft["text"], bundle, [
        {"claim": {"start": start, "end": start + len(quote), "text": quote}, "sources": [{"pointer": pointer}]}])
    draft["review_context"]["operator_claim_references"] = saved
    view = refs.project_operator_claim_references(draft)
    assert view["status"] == "saved" and view["source_label"].startswith("AEMET observed station")
    assert view["items"][0]["sources"][0]["fact"]["value"] == "Madrid (9X01)"
    # The native GHCN temperature graphic does not apply: no archive comparison, so it refuses.
    from src.media.temperature_graphic_adapter import temperature_graphic_spec
    candidate, _ = ro.build_candidate(ro.parse_packet(aemet_packet())["observations"][0])
    with pytest.raises(ValueError):
        temperature_graphic_spec("temperature_comparator", [candidate], expected_bundle_sha256=["0" * 64],
                                 synthetic=True)
    revisions.initialize_revision(draft)
    revisions.record_human_review(draft)
    assert revisions.review_is_current(draft)
    # A replaced/revised source packet is new evidence: the review binding no longer matches.
    replaced = deepcopy(draft)
    replaced["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["evidence"]["source_payload_sha256"] = "0" * 64
    assert not revisions.review_is_current(replaced)


def test_record_copy_is_refused_at_the_real_local_check(offline):
    state, _run, _details, sent = _produce(offline, [aemet_packet()], copy=RECORD_COPY)
    assert not [d for d in state["drafts"] if (d.get("review_context") or {}).get("source_key") == "regional_observed"]
    # The unregistered place is now refused before spend. The registered
    # candidate still reaches the real copy floor before safety/fact/critic.
    assert sent == ["writer"]
    assert any(row["stage"] == "unregistered_place" for row in state["suppressions"])
    for observation in ro.parse_packet(aemet_packet())["observations"]:
        bundle, _reason = ro.build_candidate(observation)
        rejected = pipeline.fact_check.local_rejection(RECORD_COPY, [], bundle, state)
        assert rejected is not None and "national-service observed value" in json.dumps(rejected.failures)
