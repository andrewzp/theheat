"""Invented INA data, pinned clock, and no external requests."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import json

import pytest

from src.data import ina_river as ina
from src.editorial import ina_river_story as story
from src.two_bot.evidence_contract import audit_story_bundle
from src.two_bot.scientific_claims import scientific_claim_failures
from src.two_bot.source_links import format_source_link

NOW = datetime(2026, 11, 16, 16, tzinfo=UTC)


def ina_response(observed_at, *, prior=5.31, latest=7.64):
    observations = [
        (observed_at - timedelta(days=7 - offset), round(prior + (latest - prior) * offset / 7, 2))
        for offset in range(8)
    ]
    return {
        "id": 55, "tipo": "puntual",
        "estacion": {"id": 55, "nombre": "Puerto Pilcomayo", "pais": "Argentina", "rio": "PARAGUAY",
                     "propietario": "PNA", "tabla": "alturas_prefe", "public": True, "real": True,
                     "nivel_evacuacion": 6.0},
        "unidades": {"id": 11, "abrev": "m"}, "var": {"id": 2}, "procedimiento": {"id": 1},
        "observaciones": [
            {"id": position, "series_id": 55, "timestart": at.isoformat(), "timeend": at.isoformat(),
             "timeupdate": (at + timedelta(minutes=10)).isoformat(), "tipo": "puntual", "unit_id": None, "valor": value}
            for position, (at, value) in enumerate(observations, start=1)
        ],
    }


def parse(payload, *, now=NOW):
    return ina.parse_series(json.dumps(payload).encode(), now=now,
                            start=now - ina.EPISODE_LOOKBACK, end=now)


def test_exact_observed_scope_copy_dates_and_link():
    at = NOW - timedelta(hours=7)
    response = ina_response(at)
    response["observaciones"].reverse()
    reading = parse(response)
    assert reading.weekly_change_m == Decimal("2.33")
    assert reading.exceedance_m == Decimal("1.64")
    bundle = story.build_bundle(reading)
    assert audit_story_bundle(bundle).prompt_ready
    text = "The Paraguay River rose 2.33 m in a week at Puerto Pilcomayo, Argentina, reaching 1.64 m above the evacuation threshold on Nov 16."
    assert story.expected_body(bundle) == text
    linked = format_source_link(text, bundle)
    assert linked == text + "\n" + ina.PUBLIC_CITATION
    assert len(linked) <= 200
    assert not scientific_claim_failures(linked, bundle)
    for untethered in ("Record flooding at Puerto Pilcomayo killed 12 people.",
                       linked.replace("1.64 m above", "1.64 m deep above"), linked.replace("Nov 16", "today")):
        assert "ina_copy_outside_supported_claim" in scientific_claim_failures(untethered, bundle)


@pytest.mark.parametrize(("section", "key", "value", "reason"), [
    ("estacion", "id", 57, "ina_station_identity_changed"),
    ("estacion", "public", False, "ina_station_identity_changed"),
    ("estacion", "nivel_evacuacion", None, "ina_invalid_height"),
    ("unidades", "abrev", "ft", "ina_unit_changed"),
    ("procedimiento", "id", 2, "ina_station_identity_changed"),
    ("var", "id", 3, "ina_station_identity_changed"),
])
def test_station_metadata_never_borrows_a_different_product(section, key, value, reason):
    response = ina_response(NOW - timedelta(hours=1))
    response[section][key] = value
    with pytest.raises(ina.INASourceHeld, match=reason):
        parse(response)


def test_missing_conflicting_or_out_of_window_rows_hold():
    response = ina_response(NOW - timedelta(hours=1))
    stamp = response["observaciones"][-1]
    response["observaciones"].append({**stamp, "valor": 8.4})
    with pytest.raises(ina.INASourceHeld, match="ina_conflicting_observations"):
        parse(response)
    response["observaciones"] = [stamp]
    with pytest.raises(ina.INASourceHeld, match="ina_weekly_comparison_missing"):
        parse(response)
    for date, reason in ((NOW - timedelta(hours=37), "ina_observation_stale_or_missing"),
                         (NOW + timedelta(minutes=1), "ina_observation_time_invalid")):
        with pytest.raises(ina.INASourceHeld, match=reason):
            parse(ina_response(date))


def follow_up(series, *, height_m):
    observation = series["observaciones"][-1]
    at = datetime.fromisoformat(observation["timestart"]) + timedelta(days=1)
    series["observaciones"].append({
        **observation, "id": observation["id"] + 1, "timestart": at.isoformat(), "timeend": at.isoformat(),
        "timeupdate": (at + timedelta(minutes=10)).isoformat(), "valor": height_m,
    })


def test_rise_after_a_below_threshold_reading_gets_a_new_episode():
    response = ina_response(NOW - timedelta(hours=1))
    first = story.build_bundle(parse(response))
    posted = {"type": story.KIND, "status": "posted", "event_id": first.event_id,
              "review_context": {"two_bot": {"bundle": first.to_dict()}}}
    follow_up(response, height_m=8.2)
    second = story.build_bundle(parse(response, now=NOW + timedelta(days=1)))
    assert first.when != second.when and first.event_id == second.event_id
    follow_up(response, height_m=5.8)
    follow_up(response, height_m=8.4)
    third = story.build_bundle(parse(response, now=NOW + timedelta(days=3)))
    assert third.event_id != first.event_id
    assert story.episode_history_hold(third, [posted]) is None


def test_crossing_revision_does_not_reopen_a_previously_reported_flood():
    response = ina_response(NOW - timedelta(hours=1))
    first = story.build_bundle(parse(response))
    posted = {"type": story.KIND, "status": "posted", "event_id": first.event_id,
              "review_context": {"two_bot": {"bundle": first.to_dict()}}}
    follow_up(response, height_m=8.2)
    data = response["observaciones"]
    # Provider corrected the gauge point before the previously reported peak.
    # The corrected boundary gives a different key but lacks a later reset.
    data[-3]["valor"] = 5.9
    corrected = story.build_bundle(parse(response, now=NOW + timedelta(days=1)))
    assert corrected.event_id != first.event_id
    assert story.episode_history_hold(corrected, [posted]) == "ina_prior_episode_not_reset"


@pytest.mark.parametrize("scenario", ["no_observed_reset", "gap_in_above_threshold_sequence"])
def test_ambiguous_flood_episode_does_not_become_a_new_story(scenario):
    response = ina_response(NOW - timedelta(hours=1), prior=6.3 if scenario == "no_observed_reset" else 5.31)
    if scenario == "gap_in_above_threshold_sequence":
        del response["observaciones"][-2]
    with pytest.raises(ina.INASourceHeld, match="ina_episode_boundary_unresolved"):
        story.build_bundle(parse(response))


def test_warrants_are_rederived_and_rechecked(monkeypatch):
    monkeypatch.setenv(story.FLAG, "1")
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    at = NOW - timedelta(hours=2)
    data = ina_response(at)
    reading = parse(data)
    bundle = story.build_bundle(reading)
    draft = {"type": story.KIND, "event_id": bundle.event_id,
             "review_context": {"two_bot": {"bundle": bundle.to_dict()}},
             "text": format_source_link(story.expected_body(bundle), bundle)}
    monkeypatch.setattr(ina, "fetch_series", lambda clock, *, anchor: reading)
    assert story.draft_hold(draft, now=lambda: NOW, live=True) is None
    assert story.draft_hold({**draft, "type": "river_flood"}, now=lambda: NOW) == "ina_draft_identity_changed"
    unlinked = {**draft, "text": story.expected_body(bundle)}
    assert story.draft_hold(unlinked, now=lambda: NOW) == "ina_source_citation_required"
    assert story.draft_hold(draft, now=lambda: at + ina.MAX_AGE + timedelta(seconds=1)) == "ina_observation_stale_or_missing"
    data["estacion"]["nivel_evacuacion"] = 6.1
    changed = parse(data)
    monkeypatch.setattr(ina, "fetch_series", lambda clock, *, anchor: changed)
    assert story.draft_hold(draft, now=lambda: NOW, live=True) == "ina_observation_or_threshold_changed"
    monkeypatch.delenv(story.FLAG)
    assert story.draft_hold(draft, now=lambda: NOW) == "ina_observed_route_disabled"
