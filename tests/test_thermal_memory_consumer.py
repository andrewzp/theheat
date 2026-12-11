"""Invented thermal observations through real source and publication-memory consumers."""
from copy import deepcopy
import csv
from datetime import UTC, datetime, timedelta
import io
import json

import pytest

from src.data import firms
from src.data.fire_footprint import FireComplex
from src.data.fire_source_contract import FIRMS_PUBLIC_URL, HMS_BASE, HMS_PRODUCT
from src.editorial import hazard_episodes
from src.orchestrator.sources import firms as runner
from src.state import DEFAULT_STATE
from src.two_bot.intern.fire import build_fire_bundle, build_fire_footprint_bundle
from src.two_bot.memory import (
    build_memory_slice, bundle_memory_snapshot, record_published_draft, record_shipped,
)
from src.two_bot.types import WriterResult
from src.two_bot.writer import build_writer_user_prompt
from tests.fire_source_fixtures import firms_row, hms_row
from tests.live_content_harness import trap_network


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    trap_network(monkeypatch.setattr)
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "0")
    monkeypatch.setenv(hazard_episodes.FLAG, "0")


def source_events(product="VIIRS_SNPP_NRT", *, points=None, when=None):
    instant = when or datetime.now(UTC)
    points = points or ([(35, -120), (40, -121)] if product == HMS_PRODUCT
                        else [(-25, 117), (-32, 126)])
    raw = []
    for lat, lon in points:
        row = hms_row(when=instant) if product == HMS_PRODUCT else firms_row(product, when=instant)
        row.update({"Lat" if product == HMS_PRODUCT else "latitude": str(lat),
                    "Lon" if product == HMS_PRODUCT else "longitude": str(lon)})
        raw.append(row)
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(raw[0]))
    writer.writeheader()
    writer.writerows(raw)
    rows = firms._qualified_rows(stream.getvalue(), product, instant)
    url = f"{HMS_BASE}/{instant:%Y/%m}/hms_fire{instant:%Y%m%d}.txt" if product == HMS_PRODUCT else FIRMS_PUBLIC_URL
    return [firms._event(row, url, leg="noaa_hms" if product == HMS_PRODUCT else None) for row in rows]


def remember(state, bundle):
    record_shipped(state, bundle, WriterResult(
        tweet="Earlier invented thermal observation; no current-incident authority.",
        kill_reason=None, angle_chosen="thermal_fixture", era_anchor_used=None,
        peer_comparison_used=None, reasoning="Explicit offline recorder input; no model or post."), [])


@pytest.mark.parametrize(("point", "place", "country", "wrong_country"), [
    ((-4.5, 34.0), "Tanzania", "Tanzania", "Kenya"),
    ((1.2, 32.6), "Uganda", "Uganda", "Kenya"),
    ((38.7, -9.1), "near Lisbon", "", "Spain"),
    ((10.5, -12.4), "near Conakry", "", "Mali"),
    ((-32.0, 126.0), "32.0S, 126.0E", "", "Australia"),
])
def test_actual_thermal_writer_gets_supported_location_from_source_coordinates(
    monkeypatch, point, place, country, wrong_country,
):
    [event] = source_events(points=[point])
    assert event.country == wrong_country
    receipt = deepcopy(event.acquisition_provenance)
    monkeypatch.setattr(runner, "_fetch_firms_with_attempts", lambda attempts: [event])
    state = deepcopy(DEFAULT_STATE)
    run = {"id": "invented-thermal-location-run", "sources": []}
    runner.run_firms(state, run)
    [candidate] = state["_triage_queue"]
    bundle = candidate.bundle
    assert run["sources"][-1]["promoted"] == 1
    assert bundle.where == place
    assert bundle.raw_signal_dump["country"] == country
    assert bundle.raw_signal_dump["acquisition_provenance"] == receipt
    assert bundle.event_id == candidate.event_id == event.event_id
    assert event.country == wrong_country
    assert candidate.review_context["headline"].count("near") <= 1
    assert bool([f for f in candidate.review_context["facts"] if f["label"] == "Country"]) == bool(country)
    remember(state, bundle)
    memory = build_memory_slice(state, bundle)
    assert bool(memory.recent_tweets_same_country) == bool(country)
    prompt = build_writer_user_prompt(bundle, memory)
    assert place in prompt and wrong_country not in prompt


def test_missing_pinned_map_preserves_reference_place_without_a_country_claim(monkeypatch):
    from src.data import rainfall_grid

    [event] = source_events(points=[(1.2, 32.6)])
    assert event.country == "Kenya"
    monkeypatch.setattr(runner, "_fetch_firms_with_attempts", lambda attempts: [event])

    def missing_map():
        raise rainfall_grid.GridHeld("rainfall_grid_geography_identity_changed")

    monkeypatch.setattr(rainfall_grid, "geography", missing_map)
    state = deepcopy(DEFAULT_STATE)
    run = {"id": "invented-thermal-missing-map", "sources": []}
    runner.run_firms(state, run)
    [candidate] = state["_triage_queue"]
    assert candidate.bundle.where == "near Nansana"
    assert not candidate.bundle.raw_signal_dump["country"]
    assert candidate.bundle.raw_signal_dump["acquisition_provenance"] == event.acquisition_provenance
    assert run["sources"][-1]["status"] == "success"


def test_coastal_thermal_prompt_omits_box_derived_valley_claims(monkeypatch):
    [event] = source_events(points=[(37.77, -122.42)])
    monkeypatch.setattr(runner, "_fetch_firms_with_attempts", lambda attempts: [event])
    state = deepcopy(DEFAULT_STATE)
    runner.run_firms(state, {"id": "invented-coastal-thermal", "sources": []})
    [candidate] = state["_triage_queue"]
    prompt = build_writer_user_prompt(candidate.bundle, build_memory_slice(state, candidate.bundle))
    assert "near San Francisco" in prompt
    assert "California Central Valley" not in prompt
    assert "local_topography_note" not in prompt and "climate_mechanism_note" not in prompt


def test_thermal_point_cannot_supply_us_state_synthesis_even_when_country_is_bound(monkeypatch):
    from src.editorial.synthesis import detect_fire_drought_heat
    from src.state import record_synthesis_component, record_synthesis_drought_snapshot

    [event] = source_events(points=[(35.22, -101.83)])
    monkeypatch.setattr(runner, "_fetch_firms_with_attempts", lambda attempts: [event])
    state = deepcopy(DEFAULT_STATE)
    runner.run_firms(state, {"id": "invented-state-border-thermal", "sources": []})
    [candidate] = state["_triage_queue"]
    assert candidate.bundle.raw_signal_dump["country"] == "United States"
    assert not state["synthesis_components"]["fires"]

    record_synthesis_drought_snapshot(state, [{"state": "Oklahoma", "d4_pct": 12}])
    record_synthesis_component(state, kind="heat", region="Oklahoma", event_id="invented-heat", metadata={"value_c": 41})
    for event_id in (event.event_id, event.event_id.removesuffix("_utc1")):
        record_synthesis_component(state, kind="fire", region="Oklahoma", event_id=event_id, metadata={"frp": event.frp})
    before = deepcopy(state["synthesis_components"])
    assert detect_fire_drought_heat(state) == []
    assert state["synthesis_components"] == before


@pytest.mark.parametrize(("point", "country", "admin1"), [
    ((39.0, -105.5), "United States", "CO"),
    ((1.2, 32.6), "Uganda", None),
])
def test_qualified_thermal_candidate_reaches_writer_without_unrelated_incident_context(monkeypatch, point, country, admin1):
    from src.orchestrator import common
    from src.two_bot.types import MemorySlice
    from tests.test_news_enrich import _news_event, _impact

    monkeypatch.setenv("THEHEAT_NEWSWORTHINESS_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_NEWS_ENRICH_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_MAX_DRAFTS_PER_CYCLE", "1")
    monkeypatch.setenv("THEHEAT_REFILL_ENABLED", "0")
    monkeypatch.delenv("THEHEAT_RETAINED_REPORT_PACKETS", raising=False)
    [event] = source_events(points=[point])
    monkeypatch.setattr(runner, "_fetch_firms_with_attempts", lambda attempts: [event])
    state = deepcopy(DEFAULT_STATE)
    state["news_events"] = [_news_event(country=country, admin1=admin1, name=None, impact=[_impact(
        claim="Invented unrelated evacuation count", source_name="Invented Incident Desk", value=331,
    )])]
    run = {"id": "invented-thermal-impact-overlap", "sources": []}
    runner.run_firms(state, run)
    [candidate] = state["_triage_queue"]
    initial_prompt = build_writer_user_prompt(candidate.bundle, MemorySlice())
    assert candidate.bundle.raw_signal_dump["country"] == country
    prompts = []
    def writer(bundle, *_args, **_kwargs):
        prompts.append(build_writer_user_prompt(bundle, MemorySlice()))
        return False

    monkeypatch.setattr(common, "_try_two_bot_draft", writer)
    common._drain_and_write_triage_queue(state, run)
    assert prompts == [initial_prompt]
    assert candidate.bundle.human_impact == []
    [firms_row] = [item for item in run["sources"] if item["source"] == "firms"]
    assert firms_row["writer_attempted"] == 1 and firms_row["drafted"] == 0


def test_exact_bundle_hash_does_not_join_an_unrelated_report_to_a_thermal_cell(monkeypatch, tmp_path):
    from hashlib import sha256
    from src.editorial import newsworthiness, report_supply
    from src.two_bot.bundle_capture import capture_bundle

    [event] = source_events(points=[(1.2, 32.6)])
    monkeypatch.setattr(runner, "_fetch_firms_with_attempts", lambda attempts: [event])
    state = deepcopy(DEFAULT_STATE)
    runner.run_firms(state, {"id": "invented-thermal-report-target", "sources": []})
    [candidate] = state["_triage_queue"]
    body = "The invented report records 331 evacuations in a separate incident."
    report = {"schema": report_supply.REPORT_SCHEMA, "retrieval_status": "full_text_retained",
              "retained_text": body, "retained_text_sha256": sha256(body.encode()).hexdigest(),
              "report_sha256": "a" * 64, "source_date": event.acquired_at,
              "source_name": "Invented Incident Desk", "url": "https://example.test/separate-incident",
              "claims": [{"claim_id": "evacuation", "quote": body, "attribution": "Invented Incident Desk",
                          "original_language": "en"}]}
    packet = {"target_event_id": candidate.event_id, "selected_claim_ids": ["evacuation"], "report": report,
              "bundle_sha256": sha256(capture_bundle(candidate.bundle).serialized.encode()).hexdigest()}
    (tmp_path / "exact-target.json").write_text(json.dumps(packet))
    monkeypatch.setenv(report_supply.PACKET_DIRECTORY_ENV, str(tmp_path))
    assert newsworthiness.attach_human_impact([candidate], []) == 0
    assert candidate.bundle.human_impact == []
    assert candidate.review_context["retained_report_holds"] == ["report_thermal_incident_unbound"]


@pytest.mark.parametrize("enabled", ["0", "1"])
@pytest.mark.parametrize("product", ["VIIRS_SNPP_NRT", "MODIS_NRT", HMS_PRODUCT])
def test_distinct_qualified_cells_in_one_real_geocoder_region_do_not_share_incident_memory(
    monkeypatch, enabled, product,
):
    monkeypatch.setenv(hazard_episodes.FLAG, enabled)
    # Both invented samples have an affirmative inland country tile.
    points = [(35, -119), (40, -121)] if product == HMS_PRODUCT else [(-25, 117), (-26, 120)]
    events = source_events(product, points=points)
    assert len(events) == 2 and events[0].event_id != events[1].event_id
    assert events[0].nearest_city == events[1].nearest_city
    assert events[0].country == events[1].country
    monkeypatch.setattr(runner, "_fetch_firms_with_attempts", lambda attempts: events)
    state = deepcopy(DEFAULT_STATE)
    run = {"id": "invented-thermal-memory-run", "sources": []}
    runner.run_firms(state, run)
    assert run["sources"][-1]["promoted"] == 2
    previous, current = state["_triage_queue"]
    remember(state, previous.bundle)
    memory = build_memory_slice(state, current.bundle)
    assert memory.ongoing_event is None
    assert memory.recent_tweets_same_event == []
    assert memory.source_report_series is None
    assert state["memory"]["ongoing_events"] == []
    assert memory.recent_tweets_same_country
    assert memory.shipped_tweet_texts == memory.recent_tweets_same_country
    assert memory.recent_categories == ["fire"]
    assert memory.used_framings == ["thermal_fixture"]
    prompt = build_writer_user_prompt(current.bundle, memory)
    assert '"ongoing_event": null' in prompt
    assert "days_running" not in prompt


@pytest.mark.parametrize("day_delta", [0, 1])
@pytest.mark.parametrize("product", ["VIIRS_SNPP_NRT", HMS_PRODUCT])
def test_exact_source_cell_or_next_day_does_not_prove_physical_continuity(day_delta, product):
    now = datetime.now(UTC)
    point = [(35, -120)] if product == HMS_PRODUCT else [(-25, 117)]
    before = build_fire_bundle(source_events(product, points=point, when=now - timedelta(days=day_delta))[0])
    current = build_fire_bundle(source_events(product, points=point, when=now)[0])
    state = deepcopy(DEFAULT_STATE)
    remember(state, before)
    memory = build_memory_slice(state, current, now=now)
    assert memory.ongoing_event is None and memory.recent_tweets_same_event == []
    assert memory.recent_tweets_same_country and memory.recent_categories == ["fire"]
    assert state["memory"]["ongoing_events"] == []


@pytest.mark.parametrize("same_id", [False, True])
def test_legacy_ongoing_rows_are_preserved_but_not_promoted_by_region_or_exact_id(same_id):
    first, second = [build_fire_bundle(event) for event in source_events()]
    state = deepcopy(DEFAULT_STATE)
    legacy = {"event_id": second.event_id if same_id else first.event_id,
              "signal_kind": "fire", "country": "AU", "region": second.where,
              "first_seen": "2026-01-01", "last_seen": "2026-01-05", "days_running": 5}
    state["memory"]["ongoing_events"] = [deepcopy(legacy)]
    memory = build_memory_slice(state, second)
    assert memory.ongoing_event is None and memory.recent_tweets_same_event == []
    assert state["memory"]["ongoing_events"] == [legacy]


def test_actual_snapshot_json_restore_records_general_publication_without_physical_duration():
    bundle = build_fire_bundle(source_events()[0])
    snapshot = json.loads(json.dumps(bundle_memory_snapshot(bundle)))
    state = deepcopy(DEFAULT_STATE)
    draft = {"text": "Invented retained publication, never sent.", "status": "posted",
             "tweet_id": "invented-offline-receipt", "event_id": bundle.event_id,
             "review_context": {"two_bot": {"signal_kind": "fire", "bundle": snapshot,
                                             "angle_chosen": "thermal_fixture"}}}
    assert record_published_draft(state, draft)
    assert not record_published_draft(state, draft)
    assert len(state["memory"]["shipped_tweets"]) == 1
    assert state["memory"]["ongoing_events"] == []
    assert build_memory_slice(state, bundle).recent_tweets_same_country == [draft["text"]]


def test_unresolved_physical_binding_still_refuses_before_any_thermal_fallback():
    bundle = build_fire_bundle(source_events()[0])
    bundle.raw_signal_dump["physical_episode"] = {"invented": "not a resolved binding"}
    state = deepcopy(DEFAULT_STATE)
    with pytest.raises(ValueError, match="resolved_episode_context_required"):
        build_memory_slice(state, bundle)
    with pytest.raises(ValueError):
        remember(state, bundle)


def test_unbound_perimeter_retains_exact_history_without_physical_authority():
    # A real perimeter builder, not a relabelled thermal packet. Its publication
    # ID retains history but does not supply a resolved physical episode.
    bundle = build_fire_footprint_bundle(FireComplex(
        complex_id="invented-perimeter", name="Invented perimeter", country="Canada",
        region="Alberta", hectares=12000, start_date=None, tier=0,
        event_id="fire_footprint_invented_1"))
    state = deepcopy(DEFAULT_STATE)
    remember(state, bundle)
    memory = build_memory_slice(state, bundle)
    assert memory.ongoing_event is None
    assert memory.recent_tweets_same_event == ["Earlier invented thermal observation; no current-incident authority."]
