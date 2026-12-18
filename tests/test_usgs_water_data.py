"""Invented USGS v1 documents through the normal river collector."""

from importlib import import_module
from datetime import datetime, UTC
from decimal import Decimal
from hashlib import sha256
import json

import pytest
import responses

from src.data import usgs_water_data as usgs
from src.data.source_status import SourceFetchError


LATEST = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/latest-continuous/items"
SERIES = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/time-series-metadata/items"
NOW = datetime(2026, 12, 1, 21, 20, tzinfo=UTC)


def _feature(identity, **properties):
    return {"type": "Feature", "id": identity, "geometry": None, "properties": properties}


def _page(*features):
    return {"type": "FeatureCollection", "features": list(features),
            "numberMatched": len(features), "numberReturned": len(features), "links": []}


def _series(site, series):
    return _feature(series, monitoring_location_id=f"USGS-{site}", parameter_code="00065",
                    unit_of_measure="ft", computation_identifier="Instantaneous",
                    computation_period_identifier="Points")


def _reading(site, series, identity, *, time, value="35.45", status="Provisional"):
    return _feature(identity, monitoring_location_id=f"USGS-{site}", time_series_id=series,
                    parameter_code="00065", unit_of_measure="ft", approval_status=status,
                    qualifier=None, time=time, value=value)


@responses.activate
def test_normal_river_runner_reaches_bounded_v1_gauge_reads_without_flood_assumption(monkeypatch, fresh_state):
    from freezegun import freeze_time

    runner = import_module("src.orchestrator.sources.river_gauges")
    monkeypatch.setenv("THEHEAT_USGS_WATER_DATA_V1", "1")
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    monkeypatch.setattr(runner.river_gauges, "MAJOR_STATIONS", [
        ("07010000", "Invented River", "Invented Reach"),
        ("07374000", "Invented River", "Invented Lower Reach"),
    ])
    responses.get(SERIES, json=_page(_series("07010000", "series-a"), _series("07374000", "series-b")))
    responses.get(LATEST, json=_page(
        _reading("07010000", "series-a", "obs-a", time="2026-12-01T21:05:00Z"),
        _reading("07374000", "not-series-b", "obs-b", time="2026-12-01T21:05:00Z"),
    ))
    run = {"id": "invented-usgs-v1", "sources": []}
    with freeze_time("2026-12-01T21:20:00Z"):
        runner.run_river_gauges(fresh_state, run)

    assert [call.request.url.split("?")[0] for call in responses.calls] == [SERIES, LATEST]
    for call in responses.calls:
        assert call.request.params["filter"] == (
            "monitoring_location_id IN ('USGS-07010000','USGS-07374000') AND parameter_code = '00065'"
        )
        assert "Authorization" not in call.request.headers
    [record] = run["sources"]
    assert record["source"] == "river_gauges" and record["status"] == "degraded"
    assert record["observed"] == 1 and record["promoted"] == record["drafted"] == 0
    assert record["details"] == {"product": "usgs_nwis.wdfn_latest_continuous",
        "stations_requested": 2, "qualified_gauge_readings": 1,
        "provisional_gauge_readings": 1, "station_holds": {"observation_series_mismatch": 1},
        "comparison_hold": "nwps_stage_reference_unverified"}
    assert not fresh_state.get("_triage_queue") and not fresh_state.get("drafts")


def test_v1_inventory_lists_the_same_observing_source_without_granting_comparison():
    from src.data import source_product_contracts as contracts

    original = "river_gauges.usgs_gauge_height"
    migrated = "river_gauges.usgs_v1_gage_height"
    legs = contracts.legs_by_id()
    assert legs[migrated].upstream == usgs.PRODUCT
    assert legs[migrated].status == "conditional" and not legs[migrated].claim_permissions
    assert contracts.max_independent_source_count([original, migrated]) == 1


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("older_series", ["series-a", "retired-series"])
@responses.activate
def test_exact_series_and_latest_time_win_independent_of_response_order(reverse, older_series):
    active = _series("07010000", "series-a")
    older = _reading("07010000", older_series, "older-high", time="2026-11-25T21:01:00Z")
    newest = _reading("07010000", "series-a", "newest-low", time="2026-12-01T16:05:00-05:00", value="24.875")
    candidates = [older, newest, newest]
    series_body = json.dumps(_page(_series("07010000", "retired-series"), active, active)).encode()
    observations_body = json.dumps(_page(*(reversed(candidates) if reverse else candidates))).encode()
    responses.get(SERIES, body=series_body)
    responses.get(LATEST, body=observations_body)
    result = usgs.fetch_latest_gage_heights(["07010000"], clock=lambda: NOW)
    assert not result.holds
    [reading] = result.readings
    assert reading.station_id == "07010000" and reading.series_id == "series-a"
    assert reading.observation_id == "newest-low" and reading.height_ft == Decimal("24.875")
    assert reading.observed_at == datetime(2026, 12, 1, 21, 5, tzinfo=UTC)
    assert reading.approval_status == "Provisional" and result.retrieved_at == NOW
    assert result.series_sha256 == sha256(series_body).hexdigest()
    assert result.observations_sha256 == sha256(observations_body).hexdigest()


@pytest.mark.parametrize("mode,reason", [
    ("different-series-tied", "observation_conflict"), ("equal-time-conflict", "observation_conflict"),
    ("reused-feature", "observation_identity_conflict"), ("newer-series-unbound", "observation_series_mismatch"),
    ("qualified-older-only", "observation_quality_unverified"), ("missing-qualifier", "observation_quality_unverified"),
    ("wrong-units", "observation_series_mismatch"), ("wrong-parameter", "observation_series_mismatch"),
    ("metadata-mismatch", "station_series_unqualified"), ("shifted-metadata-id", "station_series_unqualified"),
    ("date-only", "observation_invalid_timestamp"), ("future", "observation_future_timestamp"),
    ("old", "observation_stale"), ("submicrosecond", "observation_precision_unsupported"),
])
@responses.activate
def test_station_hold_preserves_only_the_verified_peer(mode, reason):
    metadata = _series("07010000", "series-a")
    reading = _reading("07010000", "series-a", "newest", time="2026-12-01T21:05:00Z")
    peer = _reading("07374000", "series-b", "peer", time="2026-12-01T21:09:00Z", status="Approved")
    rows = [reading, peer]
    other_metadata = []
    if mode == "different-series-tied":
        other_metadata.append(_series("07010000", "other"))
        rows.append(_reading("07010000", "other", "other-obs", time="2026-12-01T21:05:00Z"))
    elif mode == "equal-time-conflict":
        rows.append(_reading("07010000", "series-a", "other-obs", time="2026-12-01T21:05:00Z", value="25"))
    elif mode == "reused-feature":
        rows.append(_reading("07010000", "series-a", "newest", time="2026-12-01T21:04:00Z", value="25"))
    elif mode == "newer-series-unbound":
        rows.append(_reading("07010000", "other", "unbound", time="2026-12-01T21:06:00Z", value="25"))
    elif mode == "qualified-older-only":
        reading["properties"]["qualifier"] = ["ICE"]
        rows.append(_reading("07010000", "series-a", "older", time="2026-12-01T21:04:00Z"))
    elif mode == "missing-qualifier":
        reading["properties"].pop("qualifier")
    elif mode == "wrong-units":
        reading["properties"]["unit_of_measure"] = "m"
    elif mode == "wrong-parameter":
        reading["properties"]["parameter_code"] = "00060"
    elif mode == "metadata-mismatch":
        metadata["properties"]["computation_identifier"] = "Mean"
    elif mode == "shifted-metadata-id":
        metadata["properties"]["id"] = "foreign"
    else:
        reading["properties"]["time"] = {
            "date-only": "2026-12-01", "future": "2026-12-02T00:00:00Z",
            "old": "2026-11-27T01:00:00Z", "submicrosecond": "2026-12-01T21:05:00.0000001Z",
        }[mode]
    responses.get(SERIES, json=_page(metadata, _series("07374000", "series-b"), *other_metadata))
    responses.get(LATEST, json=_page(*rows))
    result = usgs.fetch_latest_gage_heights(["07374000", "07010000"], clock=lambda: NOW)
    assert result.holds == {"07010000": reason}
    assert [(row.station_id, row.approval_status) for row in result.readings] == [("07374000", "Approved")]


@pytest.mark.parametrize("failure", ["link", "truncated", "unknown-count", "duplicate-key", "redirect", "foreign"])
@responses.activate
def test_incomplete_or_unbound_first_page_cannot_start_observation_request(failure):
    page = _page(_series("07010000", "series-a"))
    if failure == "link":
        page["links"] = [{"rel": "next", "href": LATEST}]
    elif failure == "truncated":
        page["numberMatched"] = 2
    elif failure == "unknown-count":
        page["numberMatched"] = None
    elif failure == "foreign":
        page = _page(_series("07374000", "series-a"))
    if failure == "redirect":
        responses.get(SERIES, status=302, headers={"Location": LATEST})
    elif failure == "duplicate-key":
        responses.get(SERIES, body='{"type":"FeatureCollection","features":[{}],"features":[],'
                      '"links":[],"numberMatched":0,"numberReturned":0}')
    else:
        responses.get(SERIES, json=page)
    with pytest.raises(SourceFetchError):
        usgs.fetch_latest_gage_heights(["07010000"], clock=lambda: NOW)
    assert len(responses.calls) == 1


@pytest.mark.parametrize("status", [401, 429, 503])
@responses.activate
def test_v1_read_failure_never_falls_back_to_legacy_or_model(status, monkeypatch, fresh_state):
    from src.orchestrator.sources.river_gauges import run_river_gauges

    monkeypatch.setenv("THEHEAT_USGS_WATER_DATA_V1", "1")
    responses.get(SERIES, status=status)
    run = {"id": "invented-usgs-outage", "sources": []}
    run_river_gauges(fresh_state, run)
    assert [call.request.url.split("?")[0] for call in responses.calls] == [SERIES]
    [record] = run["sources"]
    assert record["status"] == "failed" and record["promoted"] == record["drafted"] == 0
    assert str(status) in record["error"]


@responses.activate
def test_response_body_bound_and_unknown_requested_stations_require_no_followup(monkeypatch):
    monkeypatch.setattr(usgs, "MAX_DOCUMENT_BYTES", 128)
    responses.get(SERIES, body=" " * 129)
    with pytest.raises(SourceFetchError, match="station request is invalid"):
        usgs.fetch_latest_gage_heights(["07010000' AND 1=1"], clock=lambda: NOW)
    assert not responses.calls
    with pytest.raises(SourceFetchError, match="byte bound"):
        usgs.fetch_latest_gage_heights(["07010000"], clock=lambda: NOW)
    assert len(responses.calls) == 1
