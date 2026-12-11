from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256

import pytest

from src.data.nws_precipitation_summary import parse_lox_summary, regional_caption, regional_fact, regional_gauges


REPORT = b"""
123
SRUS46 KLOX 031823
RRMLOX

PRECIPITATION SUMMARY
NATIONAL WEATHER SERVICE LOS ANGELES/OXNARD CA
1020 AM PST THU DEC 03 2026

...PRELIMINARY PRECIPITATION TOTALS...
THE FOLLOWING ARE 2 DAY RAINFALL TOTALS IN INCHES
FOR THIS EVENT THROUGH 1000 AM THURSDAY MORNING.

.TOP RAINFALL AMOUNTS FROM ALL LOCAL AREAS
INVENTED HILLS (VTA COUNTY)...........11.41
OTHER GAUGE (LA COUNTY)...............7.99
INVENTED RANCH (VENTURA COUNTY).......6.20
TRACE STATION (VTA COUNTY)............T
MISSING STATION (VTA COUNTY)..........M

.VENTURA CO EAST
INVENTED HILLS........................11.41
"""


def test_report_binds_exact_units_window_scope_and_source_bytes():
    result = parse_lox_summary(REPORT)
    assert result.source_sha256 == sha256(REPORT).hexdigest()
    assert result.issued_at == datetime(2026, 12, 3, 18, 20, tzinfo=UTC)
    assert result.transmitted_at == datetime(2026, 12, 3, 18, 23, tzinfo=UTC)
    assert result.through == datetime(2026, 12, 3, 18, 0, tzinfo=UTC)
    assert result.transmission_header == "SRUS46 KLOX 031823"
    assert result.period_label == "2 day"
    assert result.units_line.endswith("IN INCHES")
    assert [(gauge.station, gauge.inches) for gauge in result.ventura_gauges] == [
        ("INVENTED HILLS", Decimal("11.41")), ("INVENTED RANCH", Decimal("6.20")),
    ]
    assert result.ventura_gauges[0].source_line.encode() in REPORT


REGIONAL_REPORT = REPORT.replace(b"7.99", b"8.20").replace(b"6.20", b"8.00")


def test_regional_counts_both_counties_and_excludes_equal_readings():
    report = parse_lox_summary(REGIONAL_REPORT)
    gauges = regional_gauges(REGIONAL_REPORT, report, "INVENTED HILLS")
    assert regional_fact(gauges) == {
        "count_at_least": 2, "threshold_inches_exclusive": "8",
        "scope": "Named gauges in the NWS top amounts table for Los Angeles and Ventura counties",
        "gauges": [
            dict(station="Invented Hills", county="Ventura County", inches="11.41"),
            dict(station="Other Gauge", county="Los Angeles County", inches="8.20"),
        ],
    }
    assert regional_caption(report, gauges) == (
        "At least 2 gauges across Los Angeles and Ventura counties topped 8 inches in 2 days, "
        "led by 11.41 inches at Invented Hills, preliminary NWS totals through Dec 3 show."
    )


@pytest.mark.parametrize(("raw", "lead", "code"), [
    (REPORT, "INVENTED HILLS", "scope"),
    (REGIONAL_REPORT, "INVENTED RANCH", "scope"),
    (REGIONAL_REPORT.replace(b"8.20", b"11.41"), "INVENTED HILLS", "scope"),
    (REGIONAL_REPORT.replace(b"8.20", b"malformed"), "INVENTED HILLS", "row"),
    (REGIONAL_REPORT.replace(b"8.20", b"8.20\nOTHER GAUGE (LA COUNTY)........9.14"),
     "INVENTED HILLS", "duplicate"),
    (REGIONAL_REPORT.replace(b"8.20", b"8.20\nOTHER  GAUGE  (LA COUNTY)........9.14"),
     "INVENTED HILLS", "duplicate"),
])
def test_regional_refuses_unrepresentative_conflicting_or_invalid_tables(raw, lead, code):
    with pytest.raises(ValueError, match=f"nws_regional_rainfall_{code}"):
        regional_gauges(raw, parse_lox_summary(raw), lead)
    with pytest.raises(ValueError, match="nws_regional_rainfall_source"):
        regional_gauges(REGIONAL_REPORT + b" ", parse_lox_summary(REGIONAL_REPORT), "INVENTED HILLS")


@pytest.mark.parametrize(("old", "new", "reason"), [
    (b" RAINFALL TOTALS IN INCHES", b" RAINFALL TOTALS", "units"),
    (b"IN INCHES", b"IN MILLIMETERS", "units"),
    (b"2 DAY", b"0 DAY", "units"),
    (b"RRMLOX", b"RRMVTU", "product"),
    (b"THU DEC 03 2026", b"FRI DEC 03 2026", "clock"),
    (b"PST", b"PDT", "clock"),
    (b"031823", b"021823", "clock"),
    (b"031823", b"030823", "clock"),
    (b"1000 AM THURSDAY", b"1100 AM THURSDAY", "clock"),
    (b"1000 AM THURSDAY", b"1000 AM WEDNESDAY", "clock"),
    (b"6.20", b"OH NO", "gauge"),
    (b"INVENTED RANCH", b"INVENTED HILLS", "gauge"),
    (b".TOP RAINFALL AMOUNTS FROM ALL LOCAL AREAS", b".VENTURA CO EAST", "scope"),
])
def test_ambiguous_units_scope_period_or_gauge_hold(old, new, reason):
    assert old in REPORT
    with pytest.raises(ValueError, match=f"nws_rainfall_{reason}"):
        parse_lox_summary(REPORT.replace(old, new))


def test_midnight_boundary_does_not_force_report_end_into_issue_day():
    report = (REPORT.replace(b"031823", b"041023")
              .replace(b"1020 AM PST THU DEC 03 2026", b"220 AM PST FRI DEC 04 2026")
              .replace(b"1000 AM THURSDAY MORNING", b"1100 PM THURSDAY EVENING"))
    result = parse_lox_summary(report)
    assert result.issued_at == datetime(2026, 12, 4, 10, 20, tzinfo=UTC)
    assert result.through == datetime(2026, 12, 4, 7, 0, tzinfo=UTC)


def test_size_is_bounded_before_parsing():
    with pytest.raises(ValueError, match="nws_rainfall_size"):
        parse_lox_summary(REPORT * 1000)


def test_incomplete_summary_never_confirms_a_partial_top_table():
    with pytest.raises(ValueError, match="nws_rainfall_scope"):
        parse_lox_summary(REPORT.split(b".VENTURA CO EAST")[0])
