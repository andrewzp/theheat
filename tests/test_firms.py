"""Tests for NASA FIRMS fire detection data."""

from datetime import UTC, date, datetime
import csv
import io
import pytest

from tests.fire_source_fixtures import firms_row
from unittest.mock import patch

import responses

from src.data.firms import (
    FireEvent,
    fetch_fires,
    reverse_geocode_simple,
)

FIRMS_CSV_HEADER = ",".join(firms_row()) + "\n"


class _SourceClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 6, 13, 12, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _source_clock(monkeypatch):
    monkeypatch.setattr("src.data.firms.datetime", _SourceClock)


def _firms_csv(rows, product="VIIRS_NOAA21_NRT"):
    """Complete invented wire rows at the explicit fixture collection clock."""
    output = io.StringIO()
    base = firms_row(product, when=_SourceClock.now())
    writer = csv.DictWriter(output, fieldnames=list(base))
    writer.writeheader()
    for lat, lon, confidence, frp in csv.reader(io.StringIO(rows)):
        writer.writerow({**base, "latitude": lat, "longitude": lon, "confidence": confidence, "frp": frp})
    return output.getvalue()


class TestFetchFires:
    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_happy_path_returns_filtered_fires(self):
        csv_body = (
            _firms_csv('34.05,-118.25,h,350.0\n40.71,-74.01,h,500.0\n')
        )
        responses.add(
            responses.GET,
            "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key/VIIRS_NOAA21_NRT/world/1",
            body=csv_body,
            status=200,
        )
        fires = fetch_fires()
        assert len(fires) == 2
        assert all(isinstance(f, FireEvent) for f in fires)
        assert fires[0].confidence == 95
        assert fires[1].frp == 500.0

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_confidence_below_threshold_excluded(self):
        csv_body = (
            _firms_csv('34.05,-118.25,l,150.0\n')  # confidence too low
        )
        responses.add(
            responses.GET,
            "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key/VIIRS_NOAA21_NRT/world/1",
            body=csv_body,
            status=200,
        )
        fires = fetch_fires(confidence_min=80)
        assert len(fires) == 0

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_frp_below_threshold_excluded(self):
        csv_body = (
            _firms_csv('34.05,-118.25,h,10.0\n40.71,-74.01,h,200.0\n')   # also below new 250 default
        )
        responses.add(
            responses.GET,
            "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key/VIIRS_NOAA21_NRT/world/1",
            body=csv_body,
            status=200,
        )
        # Default frp_min is 250 MW (Apr 2026: raised from 100 to cut noise).
        assert fetch_fires() == []
        # Explicit low threshold still honors the older behavior.
        assert len(fetch_fires(frp_min=100.0)) == 1

    def test_no_api_key_returns_empty(self):
        with patch("src.data.firms.FIRMS_API_KEY", ""):
            fires = fetch_fires()
            assert fires == []

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_api_error_returns_empty(self):
        for _ in range(3):
            responses.add(
                responses.GET,
                "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key/VIIRS_NOAA21_NRT/world/1",
                status=500,
            )
        fires = fetch_fires()
        assert fires == []

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_transient_5xx_retries_then_returns_fires(self):
        csv_body = _firms_csv('34.05,-118.25,h,350.0\n')
        url = "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key/VIIRS_NOAA21_NRT/world/1"
        responses.add(responses.GET, url, status=502)
        responses.add(responses.GET, url, body=csv_body, status=200)

        fires = fetch_fires()

        assert len(fires) == 1
        assert len(responses.calls) == 2

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_viirs_letter_confidence_parsed(self):
        """VIIRS_NOAA21_NRT uses categorical l/n/h confidence, not percentages.

        The old parser did int("h") and silently dropped every VIIRS row,
        which is why production fire detection returned 0 all day. Regression
        guard: make sure 'h' survives the confidence gate and 'l' does not.
        """
        csv_body = (
            _firms_csv('34.05,-118.25,h,400.0\n40.71,-74.01,n,350.0\n1.0,1.0,l,600.0\n')          # low → 30
        )
        responses.add(
            responses.GET,
            "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key/VIIRS_NOAA21_NRT/world/1",
            body=csv_body,
            status=200,
        )
        fires = fetch_fires()
        assert len(fires) == 1
        assert fires[0].confidence == 95

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_malformed_csv_rows_skipped(self):
        csv_body = (
            _firms_csv('34.05,-118.25,NOT_A_NUMBER,400.0\n40.71,-74.01,h,350.0\n')  # valid row
        )
        responses.add(
            responses.GET,
            "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key/VIIRS_NOAA21_NRT/world/1",
            body=csv_body,
            status=200,
        )
        fires = fetch_fires()
        assert len(fires) == 1
        assert fires[0].confidence == 95

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_fire_event_id_format(self):
        csv_body = (
            _firms_csv('34.05,-118.25,h,350.0\n')
        )
        responses.add(
            responses.GET,
            "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key/VIIRS_NOAA21_NRT/world/1",
            body=csv_body,
            status=200,
        )
        fires = fetch_fires()
        assert len(fires) == 1
        assert fires[0].event_id.startswith("fire_34.05_-118.25_")


@pytest.mark.parametrize(("lat", "lon", "region", "country"), [
    (-26.0, 28.0, "near Johannesburg", "South Africa"),
    (-19.8, 29.2, "near Bulawayo", "Zimbabwe"),
    (6.5, 20.5, "Central African Rep.", "Central African Rep."),
    (40.0, -4.0, "near Madrid", "Spain"),
    (39.65, -7.9, "near Lisbon, Portugal", "Unknown"),
    (-43.4, 172.4, "near Christchurch", "New Zealand"),
    (62.0, 129.0, "near Yakutsk", "Russia"),
    (64.9, -147.8, "near Fairbanks", "US"),
    (34.05, -118.25, "near Los Angeles", "US"),
    (48.86, 2.35, "near Paris", "France"),
    (49.0, -100.0, "49.0N, 100.0W", "Unknown"),
    (43.9424, 12.4578, "43.9N, 12.5E", "Unknown"),
    (41.9029, 12.4534, "near Rome, Italy", "Unknown"),
    (-60.0, -30.0, "60.0S, 30.0W", "Unknown"),
])
def test_fire_location_uses_map_country_or_explicit_proximity(lat, lon, region, country):
    assert reverse_geocode_simple(lat, lon) == (region, country)


def test_missing_map_keeps_city_country_out_of_detection_country(monkeypatch):
    def unavailable(*args):
        raise OSError("no map")
    monkeypatch.setattr("src.data.firms.country_at", unavailable)
    assert reverse_geocode_simple(-26.0, 28.0) == ("near Johannesburg, South Africa", "Unknown")


def test_verified_country_can_work_without_a_nearby_city(monkeypatch):
    monkeypatch.setattr("src.data.firms._nearest_city", lambda *args: None)
    assert reverse_geocode_simple(40.0, -4.0) == ("Spain", "Spain")


from pathlib import Path  # noqa: E402

from src.two_bot.intern import build_fire_bundle  # noqa: E402

HMS_URL_BASE = "https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Fire_Points/Text"
FIRMS_PRIMARY_URL = (
    "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key/VIIRS_NOAA21_NRT/world/1"
)
HMS_HEADER = "        Lon,        Lat, YearDay, Time, Satellite, Method, Ecosystem, FRP\n"


@pytest.mark.parametrize(("wire", "label", "country", "wrong"), [
    ("-26.0,28.0,h,620", "near Johannesburg", "South Africa", "Zambia"),
    ("43.9424,12.4578,h,620", "43.9N, 12.5E", "Unknown", "Italy"),
])
@responses.activate
def test_mapped_fire_country_reaches_the_real_writer_bundle(monkeypatch, wire, label, country, wrong):
    monkeypatch.setattr("src.data.firms.FIRMS_API_KEY", "test_key")
    responses.add(responses.GET, FIRMS_PRIMARY_URL, body=_firms_csv(wire), status=200)

    fire, = fetch_fires(strict=True)
    bundle = build_fire_bundle(fire)
    assert bundle.where == label
    assert bundle.headline_metric["value"] == 620.0
    assert bundle.raw_signal_dump["country"] == country
    assert {"label": "country", "value": country} in bundle.current_facts
    assert wrong not in str(bundle.to_dict())
    assert len(responses.calls) == 1


def _hms_url(today=None):
    today = today or date(2026, 6, 13)
    return f"{HMS_URL_BASE}/{today:%Y}/{today:%m}/hms_fire{today:%Y%m%d}.txt"


class TestNoaaHmsWitness:
    """R-02: NOAA HMS independent fire witness for firms.

    HMS fires ONLY when the primary FIRMS fetch fails (with_witness). It is an
    alternate host with a North American selection box, graded observed_alt_host.
    """

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_primary_healthy_skips_hms(self):
        # HMS URL intentionally NOT registered: if the witness fired, `responses`
        # would raise on the unregistered URL. Healthy primary -> no source_leg.
        responses.add(
            responses.GET, FIRMS_PRIMARY_URL,
            body=_firms_csv('34.05,-118.25,h,350.0\n'), status=200,
        )
        fires = fetch_fires()
        assert len(fires) == 1
        assert fires[0].source_leg is None

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_hms_parses_fixture(self):
        for _ in range(3):
            responses.add(responses.GET, FIRMS_PRIMARY_URL, status=503)
        fixture = (Path(__file__).parent / "fixtures" / "hms_fire_sample.txt").read_text()
        responses.add(responses.GET, _hms_url(), body=fixture, status=200)
        fires = fetch_fires()  # default frp_min=250
        # Fixture has 2 N.America rows >=250 MW; one <250, one -999, one outside NA.
        assert len(fires) == 2
        assert all(f.source_leg == "noaa_hms" for f in fires)
        assert all(f.confidence == 80 for f in fires)
        assert {round(f.frp) for f in fires} == {389, 520}

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_hms_empty_outside_north_america(self):
        for _ in range(3):
            responses.add(responses.GET, FIRMS_PRIMARY_URL, status=503)
        body = HMS_HEADER + " 130.000000, -25.000000, 2026164, 0203, HIMAWARI, NGFS, 15, 600.000\n"
        responses.add(responses.GET, _hms_url(), body=body, status=200)
        # High FRP but in Australia -> HMS has no coverage there -> nothing.
        assert fetch_fires() == []

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_frp_negative_treated_missing(self):
        for _ in range(3):
            responses.add(responses.GET, FIRMS_PRIMARY_URL, status=503)
        body = (
            HMS_HEADER
            + "-100.000000, 40.000000, 2026164, 0202, GOES-EAST, NGFS, 10, -999.000\n"
            + "-118.250000, 34.050000, 2026164, 0201, GOES-WEST, NGFS, 22, 400.000\n"
        )
        responses.add(responses.GET, _hms_url(), body=body, status=200)
        fires = fetch_fires()
        assert len(fires) == 1  # -999 row dropped as missing, not treated as 0
        assert round(fires[0].frp) == 400

    def test_firms_hms_observed_alt_host_grade(self):
        fire = FireEvent(
            lat=34.05, lon=-118.25, confidence=80, frp=520.0,
            nearest_city="California", country="US", event_id="fire_x",
            source_leg="noaa_hms",
        )
        bundle = build_fire_bundle(fire)
        grades = [f for f in bundle.current_facts if f.get("label") == "evidence_grade"]
        assert grades == [{"label": "evidence_grade", "value": "observed_alt_host"}]

    def test_firms_primary_fire_has_no_grade(self):
        fire = FireEvent(
            lat=34.05, lon=-118.25, confidence=90, frp=520.0,
            nearest_city="California", country="US", event_id="fire_y",
        )
        bundle = build_fire_bundle(fire)
        assert not any(f.get("label") == "evidence_grade" for f in bundle.current_facts)


FIRMS_BASE = "https://firms.modaps.eosdis.nasa.gov/api/area/csv/test_key"


class TestFirmsProductChain:
    """R-06: same-host product chain NOAA21→NOAA20→MODIS.

    Distinct source products — a non-first product records source_leg
    (degraded) but NO evidence_grade. Product-gap insurance; NOT a host-outage fix.
    """

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_primary_product_unchanged_when_healthy(self):
        responses.add(responses.GET, f"{FIRMS_BASE}/VIIRS_NOAA21_NRT/world/1",
                      body=_firms_csv('34.05,-118.25,h,400.0\n'), status=200)
        fires = fetch_fires()
        assert len(fires) == 1
        assert fires[0].source_leg is None  # requested product; exact receipt retains provenance

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_product_chain_advances_on_empty(self):
        # NOAA21 reachable but empty (no qualifying fires) -> advance to NOAA20.
        responses.add(responses.GET, f"{FIRMS_BASE}/VIIRS_NOAA21_NRT/world/1",
                      body=FIRMS_CSV_HEADER, status=200)
        responses.add(responses.GET, f"{FIRMS_BASE}/VIIRS_NOAA20_NRT/world/1",
                      body=_firms_csv('34.05,-118.25,h,500.0\n', product="VIIRS_NOAA20_NRT"), status=200)
        fires = fetch_fires()
        assert len(fires) == 1
        assert fires[0].source_leg == "VIIRS_NOAA20_NRT"

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_product_chain_records_leg_no_grade(self):
        responses.add(responses.GET, f"{FIRMS_BASE}/VIIRS_NOAA21_NRT/world/1",
                      body=FIRMS_CSV_HEADER, status=200)
        responses.add(responses.GET, f"{FIRMS_BASE}/VIIRS_NOAA20_NRT/world/1",
                      body=_firms_csv('34.05,-118.25,h,500.0\n', product="VIIRS_NOAA20_NRT"), status=200)
        fires = fetch_fires()
        bundle = build_fire_bundle(fires[0])
        # Same-provider alternative product -> NO evidence_grade (unlike HMS).
        assert not any(f.get("label") == "evidence_grade" for f in bundle.current_facts)

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_product_chain_advances_on_product_failure(self):
        # NOAA21 fails outright (500x3 retries) -> NOAA20 serves the gap.
        for _ in range(3):
            responses.add(responses.GET, f"{FIRMS_BASE}/VIIRS_NOAA21_NRT/world/1", status=500)
        responses.add(responses.GET, f"{FIRMS_BASE}/VIIRS_NOAA20_NRT/world/1",
                      body=_firms_csv('34.05,-118.25,h,500.0\n', product="VIIRS_NOAA20_NRT"), status=200)
        fires = fetch_fires()
        assert len(fires) == 1
        assert fires[0].source_leg == "VIIRS_NOAA20_NRT"

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_all_products_empty_returns_empty_no_hms(self):
        # Every product reachable but empty (FIRMS up, no fires) -> [] WITHOUT
        # invoking the independent HMS witness (HMS URL left unregistered).
        for product in ("VIIRS_NOAA21_NRT", "VIIRS_NOAA20_NRT", "MODIS_NRT"):
            responses.add(responses.GET, f"{FIRMS_BASE}/{product}/world/1",
                          body=FIRMS_CSV_HEADER, status=200)
        assert fetch_fires() == []

    @responses.activate
    @patch("src.data.firms.FIRMS_API_KEY", "test_key")
    def test_firms_invalid_map_key_does_not_call_hms(self):
        # Bad credentials are our-side/auth failures. The independent HMS witness
        # must not mask them as "degraded served via noaa_hms".
        for _ in range(3):
            responses.add(
                responses.GET,
                f"{FIRMS_BASE}/VIIRS_NOAA21_NRT/world/1",
                status=401,
                body="Unauthorized",
            )

        import pytest
        from src.data.source_status import SourceFetchError

        with pytest.raises(SourceFetchError, match="HTTP 401"):
            fetch_fires(strict=True)
