"""Exercise source scope on invented search, current-event and map responses."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json

import pytest

from src.data import gwis_wildfire_area as gwis

NOW = datetime(2026, 8, 9, 18, tzinfo=UTC)
CURRENT = {
    "eventtype": "WF", "eventid": 123, "episodeid": 7, "source": "GWIS",
    "sourceid": "123456", "iscurrent": "true", "istemporary": "false",
    "affectedcountries": [
        {"iso2": "CF", "iso3": "CAF", "countryname": "Central African Republic"},
        {"iso2": "SS", "iso3": "SSD", "countryname": "South Sudan"},
    ],
    "country": "South Sudan, Central African Republic", "iso3": "SSD",
    "alertlevel": "Green", "fromdate": "2026-08-07T00:00:00",
    "todate": "2026-08-09T00:00:00", "datemodified": "2026-08-09T12:00:00",
    "severitydata": {"severity": 49250.5, "severityunit": "ha"},
    "url": {"details": "https://example.invalid/never-follow"},
}
OUTLINE = [[20, 5], [20.2, 5], [20.2, 5.2], [20, 5.2], [20, 5]]
COLLAPSED = [[20.05, 5.05], [20.06, 5.06], [20.06, 5.06], [20.05, 5.05]]


def _json(data):
    return json.dumps(data).encode()


def _feature(properties, geometry=None):
    return {"type": "Feature", "properties": properties, "geometry": geometry}


def _collection(*features):
    return {"type": "FeatureCollection", "features": features}


@pytest.fixture
def capture():
    point = {"type": "Point", "coordinates": [20.05, 5.05]}
    centroid = {**CURRENT, "Class": "Point_Centroid", "polygonlabel": "Centroid"}
    map_props = {**CURRENT, "Class": "Poly_area", "polygonlabel": "Affected Area",
                 "polygondate": CURRENT["datemodified"]}
    return deepcopy((
        _collection(_feature({**centroid, "sourceid": ""}, point)),
        _feature(centroid, point),
        _collection(_feature(centroid, point),
                    _feature(map_props, {"type": "Polygon", "coordinates": [OUTLINE, COLLAPSED]})),
    ))


def _qualify(capture, calls=None, now=lambda: NOW):
    search, detail, geometry = map(_json, capture)
    urls = {
        f"{gwis.API}/events/geteventdata?eventtype=WF&eventid=123": detail,
        f"{gwis.API}/polygons/getgeometry?eventtype=WF&eventid=123&episodeid=7": geometry,
    }

    def read(url):
        if calls is not None:
            calls.append(url)
        return urls[url]

    return gwis.qualify_current(search, read=read, now=now)


def test_qualifies_a_current_green_estimate_with_bounded_canonical_reads(capture):
    urls = []
    result = _qualify(capture, urls)
    assert result.episode.event_id == "gwis_wildfire_123"
    assert result.episode.revision == 7
    assert result.area_km2 == Decimal("492.505")
    assert result.omitted_collapsed_interiors == 1
    assert result.episode.latest_detection_day.isoformat() == "2026-08-09T00:00:00+00:00"
    assert result.episode.updated_at.isoformat() == "2026-08-09T12:00:00+00:00"
    assert result.episode.report_url == f"{gwis.ORIGIN}/report.aspx?eventid=123&episodeid=7&eventtype=WF"
    assert urls == [result.episode.detail_url, result.episode.map_url]
    assert (result.search_sha256, result.detail_sha256, result.map_sha256) == tuple(
        sha256(_json(item)).hexdigest() for item in capture
    )


@pytest.mark.parametrize("changed", [
    {"episodeid": 6}, {"sourceid": "456"}, {"fromdate": "2026-08-08T00:00:00"},
    {"datemodified": "2026-08-09T13:00:00"},
    {"affectedcountries": [CURRENT["affectedcountries"][1]], "country": "South Sudan"},
    {"severitydata": {"severity": 49500, "severityunit": "ha"}},
])
def test_changed_current_detail_holds_before_map(capture, changed):
    capture[0]["features"][0]["properties"]["sourceid"] = CURRENT["sourceid"]
    capture[1]["properties"].update(changed)
    calls = []
    with pytest.raises(gwis.GwisAreaHeld, match="gwis_current_detail_changed"):
        _qualify(capture, calls)
    assert len(calls) == 1


@pytest.mark.parametrize("changed, error", [
    ({"polygondate": "2026-08-09T11:00:00"}, "gwis_map_revision_disagreement"),
    ({"episodeid": 6}, "gwis_map_episode_disagreement"),
    ({"sourceid": "456"}, "gwis_map_episode_disagreement"),
    ({"Class": "Point_Exposure"}, "gwis_unqualified_map_feature"),
    ({"severitydata": {"severity": 49250.5, "severityunit": "km2"}}, "gwis_area_units"),
])
def test_relabelled_or_stale_map_holds_even_with_current_scalar(capture, changed, error):
    capture[2]["features"][1]["properties"].update(changed)
    with pytest.raises(gwis.GwisAreaHeld, match=error):
        _qualify(capture)


def test_point_only_and_duplicate_outline_are_refused(capture):
    centroid, outline = capture[2]["features"]
    capture[2]["features"] = (centroid,)
    with pytest.raises(gwis.GwisAreaHeld, match="gwis_current_map_required"):
        _qualify(capture)
    capture[2]["features"] = (outline, outline)
    with pytest.raises(gwis.GwisAreaHeld, match="gwis_current_map_required"):
        _qualify(capture)


@pytest.mark.parametrize("rings, error", [
    ([COLLAPSED], "gwis_invalid_map_topology"),
    ([OUTLINE[:-1]], "gwis_invalid_map_coordinates"),
    ([OUTLINE, [[27, 7], [27.01, 7], [27.01, 7.01], [27, 7.01], [27, 7]]],
     "gwis_invalid_map_topology"),
    ([OUTLINE, [[20.02, 5.02], [20.04, 5.04], [20.02, 5.04], [20.04, 5.02], [20.02, 5.02]]],
     "gwis_invalid_map_topology"),
    ([OUTLINE, [[20.02, 5.02], [20.18, 5.02], [20.18, 5.18], [20.02, 5.18], [20.02, 5.02]]],
     "gwis_map_area_disagreement"),
    ([OUTLINE, *([COLLAPSED] * gwis.MAX_RINGS)], "gwis_map_ring_limit"),
    ([[[x + 4, y] for x, y in OUTLINE]], "gwis_map_centroid_outside_extent"),
])
def test_map_shifts_and_invalid_topology_do_not_become_claims(capture, rings, error):
    capture[2]["features"][1]["geometry"]["coordinates"] = rings
    with pytest.raises(gwis.GwisAreaHeld, match=error):
        _qualify(capture)


@pytest.mark.parametrize("layer", ["search", "detail", "map", "map_geometry"])
def test_conflicting_coordinate_system_holds(capture, layer):
    search, detail, geometry = capture
    layers = {"search": search, "detail": detail, "map": geometry,
              "map_geometry": geometry["features"][1]["geometry"]}
    layers[layer]["crs"] = {"type": "name", "properties": {"name": "EPSG:3857"}}
    with pytest.raises(gwis.GwisAreaHeld, match="gwis_unsupported_crs"):
        _qualify(capture)


def test_primary_country_cannot_disagree_with_affected_country_list(capture):
    capture[1]["properties"].update(country="Brazil", iso3="BRA")
    calls = []
    with pytest.raises(gwis.GwisAreaHeld, match="gwis_conflicting_country_scope"):
        _qualify(capture, calls)
    assert len(calls) == 1


def test_clock_rollback_holds_before_second_read(capture):
    calls = []
    times = iter([NOW, NOW - timedelta(seconds=1)])
    with pytest.raises(gwis.GwisAreaHeld, match="gwis_invalid_clock"):
        _qualify(capture, calls, now=lambda: next(times))
    assert len(calls) == 1


def test_centroid_relabelled_as_another_location_is_refused(capture):
    capture[2]["features"][0]["geometry"] = {"type": "Point", "coordinates": [25, 5.1]}
    with pytest.raises(gwis.GwisAreaHeld, match="gwis_map_episode_disagreement"):
        _qualify(capture)


def test_source_changes_order_only_and_keeps_real_hole(capture):
    ring = [[20.02, 5.02], [20.04, 5.02], [20.04, 5.04], [20.02, 5.04], [20.02, 5.02]]
    capture[2]["features"][1]["geometry"]["coordinates"].append(ring)
    capture[1]["properties"]["affectedcountries"].reverse()
    with_hole = _qualify(capture)
    capture[2]["features"][1]["geometry"]["coordinates"].pop()
    assert _qualify(capture).topology_sha256 != with_hole.topology_sha256


@pytest.mark.parametrize("changed", [
    {"episodeid": 6}, {"istemporary": "true"}, {"iscurrent": "false"},
    {"severitydata": {"severity": 100, "severityunit": "ha"}},
    {"datemodified": "2026-08-09T18:01:00"},
])
def test_search_does_not_pick_a_winner_among_disagreeing_rows(capture, changed):
    search = capture[0]
    row = search["features"][0]
    disagreeing = deepcopy(row)
    disagreeing["properties"].update(changed)
    for a, b in [(row, disagreeing), (disagreeing, row)]:
        search["features"] = (a, b)
        assert gwis.select_search(_json(search), now=NOW) is None


def test_one_page_selection_is_stable_and_skips_already_retained_event(capture):
    search = capture[0]
    first = search["features"][0]
    other = deepcopy(first)
    other["properties"]["eventid"] = 999
    small = deepcopy(first)
    small["properties"].update(eventid=102, severitydata={"severity": 43100, "severityunit": "ha"})
    search["features"] = (other, small, first, deepcopy(first))
    assert gwis.select_search(_json(search), now=NOW).event_id == "gwis_wildfire_123"
    search["features"] = tuple(reversed(search["features"]))
    assert gwis.select_search(_json(search), now=NOW).event_id == "gwis_wildfire_123"
    assert gwis.select_search(_json(search), now=NOW, excluded_event_ids={"gwis_wildfire_123"}).event == 999
    assert gwis.qualify_current(
        _json(search), now=lambda: NOW, excluded_event_ids={"gwis_wildfire_999", "gwis_wildfire_123"},
        read=lambda url: pytest.fail(f"Unexpected read of {url}"),
    ) is None


@pytest.mark.parametrize("advance", [timedelta(hours=13), timedelta(days=2)])
def test_current_read_refuses_source_that_ages_out_while_joining(capture, advance):
    times = iter([NOW, NOW, NOW + advance])
    with pytest.raises(gwis.GwisAreaHeld, match="gwis_stale_or_conflicting_clocks"):
        _qualify(capture, now=lambda: next(times))


def test_duplicate_keys_nonfinite_and_oversize_are_refused():
    for raw, error in [(b'{"type":1,"type":2}', "gwis_duplicate_json_key"),
                       (b'{"type":NaN}', "gwis_nonfinite_json"),
                       (b" " * (gwis.MAX_RESPONSE_BYTES + 1), "gwis_payload_size")]:
        with pytest.raises(gwis.GwisAreaHeld, match=error):
            gwis.select_search(raw, now=NOW)


def test_hardened_transport_uses_one_capped_untokened_page_and_two_exact_reads(capture, monkeypatch):
    from src.data import _bulletin_http

    calls = []
    requests = iter(map(_json, capture))

    def request(url, remaining, *, media_type, limit, params):
        calls.append((url, remaining, media_type, limit, params))
        return next(requests)

    monkeypatch.setattr(_bulletin_http, "_request_page", request)
    result = gwis.fetch_current(lambda: NOW)
    assert result.area_km2 == Decimal("492.505")
    assert [call[0] for call in calls] == [_bulletin_http.GWIS_SEARCH, result.episode.detail_url, result.episode.map_url]
    assert all(call[2:4] == ("application/geo+json", gwis.MAX_RESPONSE_BYTES) for call in calls)
    assert calls[0][4] == {"eventlist": "WF", "alertlevel": "red;orange;green", "pagesize": "30",
                          "fromdate": "2026-08-06", "todate": "2026-08-10"}
    assert all(call[4] is None for call in calls[1:])
    assert 0 < calls[2][1] <= calls[1][1] <= calls[0][1] <= gwis.COLLECTION_SECONDS


def test_fetch_current_skips_prior_incident_after_one_read(capture, monkeypatch):
    calls = []

    def request(url, **kwargs):
        calls.append(url)
        return _json(capture[0])

    monkeypatch.setattr(gwis, "fetch_page", request)
    assert gwis.fetch_current(lambda: NOW, excluded_event_ids={"gwis_wildfire_123"}) is None
    assert calls == [gwis.GWIS_SEARCH]


@pytest.mark.parametrize("altered", [
    {"alertlevel": "red"}, {"pagesize": "31"}, {"eventlist": "WF;FL"},
    {"fromdate": "2026-04-01"}, {"todate": "2026-08-32"}, {"pagenumber": "2"},
])
def test_transport_refuses_scope_changes_before_request(monkeypatch, altered):
    from src.data import _bulletin_http

    monkeypatch.setattr(_bulletin_http, "_request_page", lambda *a, **k: pytest.fail("unexpected transport"))
    args = {"eventlist": "WF", "alertlevel": "red;orange;green", "pagesize": "30",
            "fromdate": "2026-08-06", "todate": "2026-08-10"}
    with pytest.raises(_bulletin_http.BulletinReadError, match="response"):
        _bulletin_http.fetch_page(gwis.GWIS_SEARCH, deadline=1, media_type="application/geo+json",
                                  limit=gwis.MAX_RESPONSE_BYTES, params={**args, **altered})


def test_expired_shared_deadline_prevents_map_request(capture, monkeypatch):
    from src.data import _bulletin_http

    calls = []
    timeline = iter((1.0, 1.2, 2.0, 2.1, 12.9, 13.1))

    def request(url, remaining, *, media_type, limit, params):
        calls.append(url)
        return _json(capture[len(calls) - 1])

    monkeypatch.setattr(gwis, "monotonic", lambda: next(timeline))
    monkeypatch.setattr(_bulletin_http, "monotonic", lambda: next(timeline))
    monkeypatch.setattr(_bulletin_http, "_request_page", request)
    with pytest.raises(gwis.GwisAreaHeld, match="gwis_source_read_limit"):
        gwis.fetch_current(lambda: NOW)
    assert len(calls) == 2
