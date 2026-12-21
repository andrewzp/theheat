"""Invented Seattle station bulletins exercise the actual completed-day gate."""

from datetime import UTC, datetime
from decimal import Decimal
import json

import pytest

from src.data import nws_completed_snow as snow

ISSUED = "2026-02-12T09:22:00Z"
PRESENT = datetime(2026, 2, 12, 16, tzinfo=UTC)
ID = "12345678-1234-4234-9234-1234567890ab"
URL = f"https://api.weather.gov/products/{ID}"
METADATA = {"id": ID, "@id": URL, "issuanceTime": ISSUED,
            "wmoCollectiveId": "CDUS46", "issuingOffice": "KSEW", "productCode": "CLI"}
BODY = """
000
CDUS46 KSEW 120922
CLISEA
CLIMATE REPORT
NATIONAL WEATHER SERVICE SEATTLE
122 AM PST THU FEB 12 2026
...................................
...THE SEATTLE-TACOMA WA AIRPORT CLIMATE SUMMARY FOR FEBRUARY 11 2026...
CLIMATE NORMAL PERIOD 1991 TO 2020
CLIMATE RECORD PERIOD 1960 TO 2026
TEMPERATURE (F)
YESTERDAY
PRECIPITATION (IN)
YESTERDAY        1.25 34.0 1998
SNOWFALL (IN)
YESTERDAY        6.2 R         2.3  1995                   0.0
MONTH TO DATE    9.5
SINCE OCT 1      9.5
SINCE JUL 1      9.5
SNOW DEPTH       5
DEGREE DAYS
HEATING
YESTERDAY 29
$$
"""


def source(body=BODY, *, metadata=METADATA, rows=None):
    product = json.dumps({**metadata, "productText": body}).encode()
    index = json.dumps({"@graph": rows if rows is not None else [METADATA]}).encode()
    return product, index


def test_completed_snow_distinguishes_amount_from_depth_precipitation_and_month_total():
    report = snow.qualify(*source(), now=PRESENT)
    assert (report.inches, report.prior_inches, report.prior_year) == (Decimal("6.2"), Decimal("2.3"), 1995)
    assert report.day.isoformat() == "2026-02-11" and report.record_period_start_year == 1960
    assert report.source_url == URL and len(report.anchors) == 6


@pytest.mark.parametrize(
    ("initial", "mutated", "code"),
    [
        ("CLIMATE NORMAL PERIOD", "VALID TODAY AS OF 0500 PM LOCAL TIME.\nCLIMATE NORMAL PERIOD", "incomplete_day"),
        ("6.2 R", "6.2", "row_invalid"),
        ("6.2 R", "2.3 R", "record_unqualified"),
        ("6.2 R", "3.7 R", "record_unqualified"),
        ("2.3  1995", "2.3  2026", "comparator_invalid"),
        ("2.3  1995", "2.3  1959", "comparator_invalid"),
        ("CLISEA", "CLIOLM", "product_invalid"),
        ("THU FEB 12", "WED FEB 12", "product_invalid"),
        ("TACOMA WA AIRPORT", "TACOMA WA CITY", "station_invalid"),
        ("SNOWFALL (IN)", "SNOWFALL (CM)", "table_invalid"),
        ("6.2 R         2.3  1995", "6.2 R         2.3  1995\nTODAY        6.1 R         2.3  1995", "table_invalid"),
        ("SNOW DEPTH", "SNOWFALL (IN)\nSNOW DEPTH", "table_invalid"),
    ],
)
def test_wrong_source_clock_scope_or_comparator_holds(initial, mutated, code):
    with pytest.raises(snow.SnowReportHeld, match=f"^nws_snow_{code}$"):
        snow.qualify(*source(BODY.replace(initial, mutated)), now=PRESENT)


def test_older_report_cannot_win_after_a_newer_correction_even_if_unavailable():
    later = {**METADATA, "id": ID.replace("ab", "ac"), "@id": URL.replace("ab", "ac"),
             "issuanceTime": "2026-02-12T09:23:00Z"}
    with pytest.raises(snow.SnowReportHeld, match="^nws_snow_product_superseded$"):
        snow.qualify(*source(rows=[METADATA, later]), now=PRESENT)
    with pytest.raises(snow.SnowReportHeld, match="^nws_snow_latest_ambiguous$"):
        snow.qualify(*source(rows=[METADATA, {**later, "issuanceTime": ISSUED}]), now=PRESENT)


def test_exact_product_id_and_fresh_source_are_required():
    with pytest.raises(snow.SnowReportHeld, match="^nws_snow_product_invalid$"):
        snow.qualify(*source(metadata={**METADATA, "@id": f"{URL}?alternate=1"}), now=PRESENT)
    for moment in (datetime(2026, 2, 13, 16, tzinfo=UTC), datetime(2026, 2, 12, 8, tzinfo=UTC)):
        with pytest.raises(snow.SnowReportHeld, match="^nws_snow_product_stale$"):
            snow.qualify(*source(), now=moment)


def test_source_reader_uses_two_fixed_public_reads_and_one_deadline(monkeypatch):
    product, index = source()
    calls = []

    def fetch(url, **options):
        snow.http._validate(url, options["media_type"], options["limit"], None)
        calls.append((url, options["deadline"]))
        return {snow.http.NWS_SEATTLE_DAILY_INDEX: index, URL: product}[url]

    monkeypatch.setattr(snow.http, "fetch_page", fetch)
    assert snow.read_current(lambda: PRESENT).inches == Decimal("6.2")
    assert calls == [(snow.http.NWS_SEATTLE_DAILY_INDEX, calls[0][1]), (URL, calls[0][1])]
    calls.clear()
    with pytest.raises(snow.SnowReportHeld, match="^nws_snow_product_stale$"):
        snow.read_current(lambda: datetime(2026, 2, 13, 16, tzinfo=UTC))
    assert [url for url, _ in calls] == [snow.http.NWS_SEATTLE_DAILY_INDEX]


def test_source_reader_refuses_an_ambiguous_latest_index_before_the_second_read(monkeypatch):
    calls = []
    another = {**METADATA, "id": ID.replace("ab", "ac"), "@id": URL.replace("ab", "ac")}
    _, index = source(rows=[METADATA, another])

    def fetch(url, **options):
        calls.append(url)
        return index

    monkeypatch.setattr(snow.http, "fetch_page", fetch)
    with pytest.raises(snow.SnowReportHeld, match="^nws_snow_latest_ambiguous$"):
        snow.read_current(lambda: PRESENT)
    assert calls == [snow.http.NWS_SEATTLE_DAILY_INDEX]


def test_snow_depth_or_another_subsection_cannot_supply_the_snowfall_record():
    body = BODY.replace("SNOWFALL (IN)\n", "SNOWFALL (IN)\nSNOW DEPTH (IN)\n")
    with pytest.raises(snow.SnowReportHeld, match="^nws_snow_table_invalid$"):
        snow.qualify(*source(body), now=PRESENT)


def test_february_29_record_requires_a_previous_year_with_february_29():
    metadata = {**METADATA, "issuanceTime": "2028-03-01T09:22:00Z"}
    body = (BODY.replace("120922", "010922").replace("THU FEB 12 2026", "WED MAR 1 2028")
            .replace("FEBRUARY 11 2026", "FEBRUARY 29 2028").replace("TO 2026", "TO 2028"))
    moment = datetime(2028, 3, 1, 16, tzinfo=UTC)
    with pytest.raises(snow.SnowReportHeld, match="^nws_snow_comparator_invalid$"):
        snow.qualify(*source(body, metadata=metadata, rows=[metadata]), now=moment)
    report = snow.qualify(*source(body.replace("1995", "1996"), metadata=metadata, rows=[metadata]), now=moment)
    assert report.prior_year == 1996
