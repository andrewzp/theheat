"""Invented point responses: coordinate arrays must never become rainfall."""

from copy import deepcopy
from datetime import date
import re
from types import SimpleNamespace

from freezegun import freeze_time
import pytest
import responses
from requests import Request

from dashboard.tests.fixtures.rainfall_grid_hold_producer import ENV
from src import state
from src.data import gpm_imerg as gpm
from src.orchestrator.sources.gpm_imerg import run_gpm_imerg


@pytest.mark.parametrize("label", ["precipitation.lat[0]", "precipitation.lon[0]",
                                  "precipitation.time[0]", "precipitationCal[0][0][0]"])
def test_coordinate_or_other_variable_is_not_the_requested_precipitation(label: str) -> None:
    assert gpm._parse_ascii_value(f"{label}, 34.05\n") is None


@pytest.mark.parametrize("coordinate_first", [True, False])
def test_real_point_fetch_uses_the_data_scalar_not_its_coordinate(
    monkeypatch: pytest.MonkeyPatch, coordinate_first: bool,
) -> None:
    lines = ["precipitation.lat[0], 34.05", "precipitation[0][0][0], 12.5"]
    if not coordinate_first:
        lines.reverse()
    monkeypatch.setattr(gpm, "fetch_with_retry", lambda *a, **k: SimpleNamespace(text="\n".join(lines)))
    assert gpm._fetch_city_precip(lat=34.05, lon=-118.24, target_date=date(2026, 11, 1),
                                  product="late", headers={}) == 12.5


@pytest.mark.parametrize("raw", ["12.5", "1.25e1", "1.25E+01;"])
def test_exact_scalar_and_its_same_name_grid_member_are_supported(raw: str) -> None:
    assert gpm._parse_ascii_value(f"precipitation[0][0][0], {raw}") == 12.5
    assert gpm._parse_ascii_value(f"precipitation.precipitation[0][0][0], {raw}") == 12.5


def test_coordinate_annotated_grid_response_selects_the_data_array(monkeypatch: pytest.MonkeyPatch) -> None:
    # Invented values in the coordinate-labelled form documented in OPenDAP's
    # Quick Start. Grid maps can precede the requested array data.
    body = "\n".join([
        "Dataset: invented.nc4",
        "precipitation.lat, 34.05",
        "precipitation.lon, -118.25",
        "precipitation.precipitation[precipitation.time=123][precipitation.lon=-118.25], 12.5",
    ])
    monkeypatch.setattr(gpm, "fetch_with_retry", lambda *a, **k: SimpleNamespace(text=body))
    assert gpm._fetch_city_precip(lat=34.05, lon=-118.24, target_date=date(2026, 11, 1),
                                  product="late", headers={}) == 12.5


@pytest.mark.parametrize("selectors", ["[lat=34][lat=35]", "[time=1e999][lon=-118]"])
def test_invalid_coordinate_selectors_are_not_a_point(selectors: str) -> None:
    assert gpm._parse_ascii_value(f"precipitation.precipitation{selectors}, 12.5") is None


@pytest.mark.parametrize("second", ["12.5", "99.0", "not-a-number"])
def test_multiple_or_malformed_target_rows_are_not_a_single_point(second: str) -> None:
    body = f"precipitation[0][0][0], 12.5\nprecipitation[0][0][1], {second}"
    assert gpm._parse_ascii_value(body) is None


@pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "12.5, 99.0", "2_00"])
def test_nonfinite_or_multi_value_target_is_not_a_scalar(raw: str) -> None:
    assert gpm._parse_ascii_value(f"precipitation[0][0][0], {raw}") is None


def test_coordinate_only_point_fetch_returns_no_reading(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gpm, "fetch_with_retry", lambda *a, **k: SimpleNamespace(
        text="precipitation.lat[0], 34.05\nprecipitation.lon[0], -118.24"))
    assert gpm._fetch_city_precip(lat=34.05, lon=-118.24, target_date=date(2026, 11, 1),
                                  product="late", headers={}) is None


@pytest.mark.parametrize("body", [
    "lat[0], 35.05\nprecipitation[0][0][0], 200",
    "precipitation.lon, -118.15\nprecipitation[0][0][0], 200",
    "precipitation.precipitation[precipitation.lat=35.05][precipitation.lon=-118.25], 200",
    "lon[0], -118.25\nprecipitation.precipitation[lat=34.05][lon=-118.15], 200",
    "precipitation.lat[0], NaN\nprecipitation[0][0][0], 200",
    "lat, 34.05, 35.05\nprecipitation[0][0][0], 200",
    "precipitation.lon[bad], -118.15\nprecipitation[0][0][0], 200",
    "precipitation[0][0][0], 200\nprecipitation.precipitation[lat=NaN][lon=-118.15], 90",
    "lat, 3_4.05\nprecipitation[0][0][0], 200",
    "lat, \u0663\u0664.05\nprecipitation[0][0][0], 200",
    "precipitation.precipitation[lat=35.05]\nprecipitation[0][0][0], 200",
])
def test_disagreeing_provider_point_coordinates_do_not_become_rainfall(
    monkeypatch: pytest.MonkeyPatch, body: str,
) -> None:
    monkeypatch.setattr(gpm, "fetch_with_retry", lambda *a, **k: SimpleNamespace(text=body))
    assert gpm._fetch_city_precip(lat=34.05, lon=-118.24, target_date=date(2026, 11, 1),
                                  product="late", headers={}) is None


def test_all_present_coordinate_forms_can_agree_at_grid_precision(monkeypatch):
    body = ("Dataset: invented.nc4\nFloat32 lat[lat=1800];\nprecipitationCal[bad], 175\n"
            "lat[0], 34.049999\nprecipitation.lon, -118.250008\n"
            "precipitation.precipitation[lat=34.05][lon=-118.25], 200\n"
            "precipitation.lat[0], 34.05")
    monkeypatch.setattr(gpm, "fetch_with_retry", lambda *a, **k: SimpleNamespace(text=body))
    assert gpm._fetch_city_precip(lat=34.05, lon=-118.24, target_date=date(2026, 11, 1),
                                  product="late", headers={}) == 200


def test_actual_collector_holds_wrong_grid_cell_before_history_and_queue(monkeypatch):
    for name, value in {**ENV, "THEHEAT_GPM_SOURCE": "opendap", "THEHEAT_TRIAGE_ENABLED": "1",
                        "GPM_IMERG_MAX_CITIES": "2", "GPM_IMERG_MAX_WORKERS": "1"}.items():
        monkeypatch.setenv(name, value)
    day = date(2026, 11, 1)
    monkeypatch.setattr(gpm, "_default_start_date", lambda: day)
    cities = {row["city"]: row for row in gpm.load_cities()
              if (row["city"], row["country"]) in {("Paris", "France"), ("Berlin", "Germany")}}
    paris, berlin = cities["Paris"], cities["Berlin"]

    def request_pattern(lat, lon):
        url = gpm._ascii_subset_url(lat=lat, lon=lon, target_date=day, product="late",
                                    variable="precipitation")
        # DAP constraints are bare expressions. The HTTP fake's ordinary
        # query-parameter matching drops them and can swap the two responses.
        encoded_url = Request("GET", url).prepare().url
        assert encoded_url is not None
        return re.compile(rf"^{re.escape(encoded_url)}$")

    bot = deepcopy(state.DEFAULT_STATE)
    run = {"id": "invented-point-binding", "started_at": "2026-11-02T05:59:00Z"}
    with responses.RequestsMock() as transport, freeze_time("2026-11-02T06:00:00Z"):
        transport.get(request_pattern(gpm._PROBE_REFERENCE_LAT, gpm._PROBE_REFERENCE_LON),
                      body="precipitation[0][0][0], 0")
        transport.get(request_pattern(float(paris["lat"]), float(paris["lon"])),
                      body="precipitation.lat[0], 49.85\nprecipitation[0][0][0], 200")
        transport.get(request_pattern(float(berlin["lat"]), float(berlin["lon"])),
                      body="precipitation[0][0][0], 190")
        run_gpm_imerg(bot, run, [paris, berlin])
        assert len(transport.calls) == 3

    rainfall, = run["sources"]
    assert (rainfall["status"], rainfall["observed"], rainfall["promoted"]) == ("success", 1, 1)
    assert len(bot["precip_recent_by_city"]) == 1
    [valid] = bot.get("_triage_queue", [])
    assert valid.bundle.country == "DE"
    assert valid.bundle.headline_metric["value"] == 190
    assert bot["drafts"] == []
