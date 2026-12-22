"""Tests for NSIDC sea ice extent data."""

from dataclasses import replace
from datetime import date, timedelta
from hashlib import sha256

import pytest
import responses

from src.data.sea_ice import (
    ANTARCTIC_URL,
    ARCTIC_URL,
    SeaIceReading,
    SeaIceRecord,
    detect_record_low,
    fetch_sea_ice,
)

FRESH_DAY = date.today() - timedelta(days=1)
FRESH_ROW = f"{FRESH_DAY.year}, {FRESH_DAY.month:4d}, {FRESH_DAY.day:4d}"

SAMPLE_CSV = f"""Year, Month, Day, Extent, Missing, Source Data
 , , , in 10^6 sq km, ,
 1979,    1,    1,  13.234,       0, source
 1980,    1,    1,  13.100,       0, source
 2024,    1,    1,  12.800,       0, source
 {FRESH_ROW},  12.500,       0, source
"""

SAMPLE_CSV_NO_RECORD = f"""Year, Month, Day, Extent, Missing, Source Data
 , , , in 10^6 sq km, ,
 1979,    1,    1,  13.234,       0, source
 1980,    1,    1,  13.100,       0, source
 {FRESH_ROW},  13.300,       0, source
"""


CSV_HEADER = """Year,Month,Day,Extent,Missing,Source Data
YYYY,MM,DD,10^6 sq km,10^6 sq km,Product files
"""


def _complete_daily_csv(latest):
    start = date(1989, 1, 1)
    previous = latest.replace(year=2000)
    lines = [CSV_HEADER]
    for offset in range((latest - start).days + 1):
        day = start + timedelta(days=offset)
        amount = {previous: "12.600", latest: "12.450"}.get(day, "12.700")
        lines.append(f"{day.year},{day.month},{day.day},{amount},0.000,source grid\n")
    return "".join(lines), f"{previous.year},{previous.month},{previous.day},12.600,0.000,source grid\n"


@pytest.mark.parametrize("invalid_capture", [None, "units", "gap", "duplicate", "missing_day", "sparse"])
@responses.activate
def test_primary_record_keeps_source_through_scheduled_queue(fresh_state, monkeypatch, invalid_capture):
    from src.orchestrator.triage_queue import _automatic_type_may_arm
    from src.orchestrator.sources import sea_ice as runner

    class Monday(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 21)

    monkeypatch.setattr(runner, "date", Monday)
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    previous = FRESH_DAY.replace(year=2000)
    csv_body, previous_row = _complete_daily_csv(FRESH_DAY)
    if invalid_capture == "units":
        csv_body = csv_body.replace("10^6 sq km", "miles")
    if invalid_capture == "gap":
        csv_body = csv_body.replace(previous_row, previous_row.replace("0.000", "0.020"))
    if invalid_capture == "duplicate":
        csv_body += csv_body.splitlines()[-1] + "\n"
    if invalid_capture == "missing_day":
        csv_body = csv_body.replace(previous_row, "")
    if invalid_capture == "sparse":
        csv_body = CSV_HEADER + previous_row + csv_body.splitlines()[-1] + "\n"
    responses.get(ARCTIC_URL, body=csv_body)
    responses.get(ANTARCTIC_URL, body=CSV_HEADER)

    runner.run_sea_ice(fresh_state, {"sources": []})

    queue = fresh_state.get("_triage_queue", [])
    if invalid_capture:
        assert queue == []
        return
    assert len(queue) == 1
    candidate = queue[0]
    assert candidate.source == "sea_ice_arctic"
    assert candidate.bundle.when == FRESH_DAY.isoformat()
    assert candidate.bundle.raw_signal_dump["provenance"] == {
        "source_url": ARCTIC_URL,
        "source_product": "nsidc.g02135_arctic_daily",
        "parsed_csv_sha256": sha256(csv_body.encode("utf-8")).hexdigest(),
        "source_record_id": f"nsidc.g02135_arctic_daily:{FRESH_DAY.isoformat()}",
        "comparison_record_id": f"nsidc.g02135_arctic_daily:{previous.isoformat()}",
        "prior_same_date_samples": sum(
            int(row.split(",")[1]) == FRESH_DAY.month and int(row.split(",")[2]) == FRESH_DAY.day
            for row in csv_body.splitlines()[2:-1]
        ),
        "verified_comparison_start": "1989-01-01",
    }
    assert "since 1989" in candidate.bundle.historical_context["scope"]
    assert not _automatic_type_may_arm(candidate.legacy_type, candidate.score.total)


@pytest.mark.parametrize("mismatch", ["prior_edited", "prior_removed", "witness", "hemisphere", "value"])
@responses.activate
def test_record_cannot_borrow_or_relabel_its_source_comparison(mismatch):
    from src.two_bot.evidence_contract import audit_story_bundle
    from src.two_bot.intern import build_sea_ice_bundle

    csv_body, _ = _complete_daily_csv(FRESH_DAY)
    responses.get(ARCTIC_URL, body=csv_body)
    readings = fetch_sea_ice()
    assert readings[-1].capture is not None
    previous = FRESH_DAY.replace(year=2000).isoformat()
    index = next(index for index, reading in enumerate(readings) if reading.date == previous)
    if mismatch == "prior_edited":
        readings[index] = replace(readings[index], extent_million_km2=12.640)
    elif mismatch == "prior_removed":
        del readings[index]
    elif mismatch == "witness":
        readings[index] = replace(readings[index], source_leg="osi_saf")
    record = detect_record_low(readings)
    assert record is not None
    if mismatch == "hemisphere":
        record = replace(record, hemisphere="Antarctic")
    if mismatch == "value":
        record = replace(record, extent_million_km2=12.440)

    result = audit_story_bundle(build_sea_ice_bundle(record))
    assert {issue.code for issue in result.issues if issue.severity == "error"} == {"missing_provenance"}


class TestFetchSeaIce:
    @responses.activate
    def test_happy_path_arctic(self):
        responses.add(
            responses.GET,
            "https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/N_seaice_extent_daily_v4.0.csv",
            body=SAMPLE_CSV,
            status=200,
        )
        readings = fetch_sea_ice(hemisphere="Arctic")
        assert len(readings) == 4
        assert all(isinstance(r, SeaIceReading) for r in readings)
        assert readings[0].hemisphere == "Arctic"
        assert readings[0].extent_million_km2 == 13.234

    @responses.activate
    def test_happy_path_antarctic(self):
        responses.add(
            responses.GET,
            "https://noaadata.apps.nsidc.org/NOAA/G02135/south/daily/data/S_seaice_extent_daily_v4.0.csv",
            body=SAMPLE_CSV,
            status=200,
        )
        readings = fetch_sea_ice(hemisphere="Antarctic")
        assert len(readings) == 4
        assert readings[0].hemisphere == "Antarctic"

    @responses.activate
    def test_api_error_returns_empty(self):
        responses.add(
            responses.GET,
            "https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/N_seaice_extent_daily_v4.0.csv",
            status=500,
        )
        assert fetch_sea_ice(hemisphere="Arctic") == []

    @responses.activate
    def test_skips_invalid_rows(self):
        bad_csv = f"""Year, Month, Day, Extent, Missing, Source Data
 , , , in 10^6 sq km, ,
 1979,    1,    1,  13.234,       0, source
 bad,  row,  here
 {FRESH_ROW},  12.500,       0, source
"""
        responses.add(
            responses.GET,
            "https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/N_seaice_extent_daily_v4.0.csv",
            body=bad_csv,
            status=200,
        )
        readings = fetch_sea_ice(hemisphere="Arctic")
        assert len(readings) == 2


class TestDetectRecordLow:
    def test_detects_record_low(self):
        readings = [
            SeaIceReading("Arctic", 13.234, "1979-01-01", "sea_ice_arctic_1979-01-01"),
            SeaIceReading("Arctic", 13.100, "1980-01-01", "sea_ice_arctic_1980-01-01"),
            SeaIceReading("Arctic", 12.800, "2024-01-01", "sea_ice_arctic_2024-01-01"),
            SeaIceReading("Arctic", 12.500, "2025-01-01", "sea_ice_arctic_2025-01-01"),
        ]
        record = detect_record_low(readings)
        assert record is not None
        assert isinstance(record, SeaIceRecord)
        assert record.extent_million_km2 == 12.500
        assert record.previous_extent == 12.800
        assert record.previous_year == 2024
        assert record.record_type == "lowest"

    def test_no_record_when_not_lowest(self):
        readings = [
            SeaIceReading("Arctic", 13.234, "1979-01-01", "sea_ice_arctic_1979-01-01"),
            SeaIceReading("Arctic", 13.100, "1980-01-01", "sea_ice_arctic_1980-01-01"),
            SeaIceReading("Arctic", 13.300, "2025-01-01", "sea_ice_arctic_2025-01-01"),
        ]
        assert detect_record_low(readings) is None

    def test_empty_readings_returns_none(self):
        assert detect_record_low([]) is None

    def test_single_reading_returns_none(self):
        readings = [
            SeaIceReading("Arctic", 13.234, "2025-01-01", "sea_ice_arctic_2025-01-01"),
        ]
        assert detect_record_low(readings) is None
