"""Local seasonal-record fences using an invented bulletin and station series."""
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from src.commands import hko_autumn_generation as hko
from src.editorial.revisions import fingerprint
from src.media.evidence_graphic import validate_graphic
from src.media.hko_autumn_graphic import graphic_spec
from src.two_bot.fact_check import local_rejection
from src.two_bot.source_links import format_source_link


URL = "https://www.info.gov.hk/gia/general/202612/02/P2026120200001.htm"
CURRENT = (b"<p>The monthly mean temperature of 26.1 degrees, currently available.</p>"
           b"<p>Hong Kong experienced the warmest autumn on record from September to November 2026. "
           b"The mean temperature of 26.1 degrees, mean minimum temperature</p>"
           b"<p>Ends/Wednesday, December 2, 2026</p><p>Issued at HKT 15:30</p>")
PAST = (b"<p>Hong Kong experienced the warmest autumn on record from September to November 2024. "
        b"The mean temperature of 25.5 degrees and mean minimum temperature</p>")
NOW = datetime(2026, 12, 2, 11, tzinfo=UTC)


@pytest.fixture(scope="module")
def archive():
    rows = ["Invented sample", "Daily Mean Temperature (°C) at the Hong Kong Observatory",
            "年/Year,月/Month,日/Day,數值/Value,數據完整性/data Completeness"]
    for year in range(1884, 2027):
        if year in range(1940, 1947):
            continue
        start = date(year, 9, 1)
        count = 61 if year == 2026 else 91
        value = {2024: "25.5", 2026: "26.1"}.get(year, "24.0")
        for offset in range(count):
            day = start + timedelta(days=offset)
            rows.append(f"{year},{day.month},{day.day},{value},C")
    rows.extend(["*** 沒有數據/unavailable", "# 數據不完整/data incomplete", "C 數據完整/data Complete"])
    return ("\n".join(rows) + "\n").encode()


def observe(archive, **changes):
    return hko.observation(**(dict(issue_url=URL, current_report=CURRENT, old_report=PAST,
        archive=archive, captured=NOW, report_hash="a"*64) | changes))


def test_report_uses_station_season_and_exact_archive_comparison(archive):
    bundle, window, history = observe(archive)
    assert bundle.when == "2026-11-30" and bundle.country == "HK"
    assert bundle.headline_metric == {"label": "reported_autumn_mean_temperature", "value": 26.1, "unit": "°C"}
    assert window == datetime(2026, 12, 3, 19, 30, tzinfo=UTC)
    assert len(history) == 135 and history[2024] == 255 * 91
    assert 1940 not in history and 2026 not in history
    copy = "Hong Kong's warmest autumn on record averaged 26.1°C in September–November, beating 2024’s 25.5°C, HKO says."
    linked = format_source_link(copy, bundle)
    assert linked == f"{copy}\n{URL}" and local_rejection(linked, [], bundle, {}) is None
    assert hko.copy_hold(linked.replace("September–November", "September–November 2026"), bundle) is None
    assert hko.copy_hold(linked.replace("beating 2024’s", "exceeding the 2024 mark of"), bundle) is None
    for bad in (linked.replace("beating", "tying"), linked.replace("2024", "2025"),
                linked.replace("beating", "matching rather than beating"),
                linked.replace(", HKO says.", ", a record that still stands, HKO says."),
                linked.replace("beating", "failing to beat"), linked.replace("beating", "nearly beating"),
                "In 2024, " + linked.replace("2024’s", "the previous"),
                linked.replace("26.1°C", "25.5°C"), linked.replace("September–November", "November"),
                linked.replace("HKO says.", "HKO says. https://example.invalid/r")):
        assert hko.copy_hold(bad, bundle) == "hko_autumn_copy_scope"


def complete_november_archive(archive, *, overrides=None, omit=()):
    prefix, marker, legend = archive.partition("*** 沒有數據/unavailable".encode())
    assert marker
    rows = "".join(f"2026,11,{day},{(overrides or {}).get(day, '26.1')},C\n"
                   for day in range(1, 31) if day not in omit)
    return prefix + rows.encode() + marker + legend


def test_open_archive_rollover_reproduces_the_retained_season_without_the_html_table(archive):
    complete = complete_november_archive(archive)
    assert observe(complete, archive_captured=NOW) == observe(archive)
    with pytest.raises(ValueError, match="hko_open_november_clock"):
        observe(complete)


def test_open_archive_rollover_holds_partial_or_wrong_observations(archive):
    for partial in (complete_november_archive(archive, omit=(9,)), complete_november_archive(archive, omit=(30,))):
        with pytest.raises(ValueError, match="hko_archive_currentness"):
            observe(partial)
    with pytest.raises(ValueError, match="hko_open_november_mean"):
        observe(complete_november_archive(archive, overrides=dict.fromkeys(range(1, 31), "28.1")),
                archive_captured=NOW)
    with pytest.raises(ValueError, match="hko_open_november_clock"):
        observe(complete_november_archive(archive), archive_captured=datetime(2026, 11, 30, 15, tzinfo=UTC))


def test_open_archive_rollover_holds_same_mean_with_disagreeing_daily_table(archive):
    matching = complete_november_archive(archive)
    assert observe(matching, november_table=november_table(), archive_captured=NOW) == observe(
        matching, archive_captured=NOW)
    conflict = complete_november_archive(archive, overrides={1: "26.0", 2: "26.2"})
    with pytest.raises(ValueError, match="hko_open_november_disagreement"):
        observe(conflict, november_table=november_table(), archive_captured=NOW)


@pytest.mark.parametrize("overrides,code", [
    ({"issue_url": URL.replace("12/02/P20261202", "12/03/P20261203")}, "hko_report_clock"),
    ({"current_report": CURRENT.replace(b'26.1 degrees, mean', b'26.3 degrees, mean')}, "hko_report_comparison"),
    ({"old_report": PAST.replace(b"2024", b"2025")}, "hko_archive_comparison"),
    ({"captured": datetime(2026, 12, 2, 6, tzinfo=UTC)}, "hko_report_clock"),
])
def test_clock_and_unmatched_comparison_refuse(archive, overrides, code):
    with pytest.raises(ValueError, match=code):
        observe(archive, **overrides)


def test_missing_and_duplicate_daily_values_refuse(archive):
    row = b"2025,10,1,24.0,C\n"
    assert row in archive
    with pytest.raises(ValueError, match="hko_archive_gap_changed"):
        observe(archive.replace(row, b""))
    with pytest.raises(ValueError, match="hko_archive_date"):
        observe(archive.replace(row, row * 2))


def test_local_chart_uses_the_same_season_record_and_complete_archive(archive):
    bundle, _, history = observe(archive)
    chart = graphic_spec(bundle, history)
    evidence = validate_graphic(chart["template"], chart["evidence"],
                                expected_evidence_sha256=chart["expected_evidence_sha256"])
    assert evidence["current_mean_c"] == "26.1" and evidence["previous_mean_c"] == "25.5"
    assert evidence["previous_year"] == 2024 and len(evidence["complete_seasons"]) == 135
    assert "complete_seasons" not in bundle.to_dict()["raw_signal_dump"]["evidence"]
    for field, value in (
        ("previous_year", 2025),
        ("current_mean_c", "25.5"),
        ("complete_seasons", evidence["complete_seasons"][1:]),
        ("complete_seasons", [*evidence["complete_seasons"], [2026, 261 * 91]]),
    ):
        changed = deepcopy(evidence)
        changed[field] = value
        with pytest.raises(ValueError, match="Invalid Observatory autumn chart evidence"):
            validate_graphic(chart["template"], changed, expected_evidence_sha256=fingerprint(changed))


def november_table() -> bytes:
    return (
        '<table summary="This table lists summary of meteorological observations in Hong Kong for November, 2026">'
        '<tr><th id="date">Date<br>November</th><th id="tt" colspan="3">Air Temperature</th></tr>'
        '<tr><th id="tma">Maximum<br>(deg. C)</th><th id="tme">Mean<br>(deg. C)</th>'
        '<th id="tmi">Minimum<br>(deg. C)</th></tr>'
        + "".join(f'<tr><td id="d{day}">{day}</td><td headers="tma d32">28.0</td>'
                  '<td headers="tme d32">26.1</td><td headers="tmi d32">25.0</td></tr>'
                  for day in range(1, 31))
        + '<tr><td id="d32">Mean/Total</td><td headers="tme d32">26.1</td></tr>'
          '<tr><td>Normal*</td></tr>'
          '<tr><td headers="place">Hong &nbsp; Kong &nbsp; Observatory</td></tr></table>'
    ).encode()


def test_november_daily_table_confirms_observation_without_changing_bundle(archive):
    first = november_table()
    second = first.split(b"<tr>", 1)[0] + b'<tr><th id="vi">Visibility</th></tr></tr></table>'
    assert observe(archive, november_table=first + second) == observe(archive)
    with pytest.raises(ValueError, match="hko_november_table_shape"):
        observe(archive, november_table=first + first)


@pytest.mark.parametrize("old,new,reason", [
    (b'November, 2026', b'November, 2025', "shape"),
    (b'<td id="d30">30</td>', b'<td id="d29">29</td>', "days"),
    (b'headers="tme d32">26.1', b'headers="dp d32">26.1', "columns"),
    (b'Air Temperature', b'Soil Temperature', "columns"),
    (b'Minimum<br>(deg. C)', b'Minimum<br>(deg. F)', "columns"),
    (b'headers="tmi d32">25.0', b'headers="tmi d32">27.0', "range"),
    (b'headers="tme d32">26.1', b'headers="tme d32">28.0', "mean"),
    (b'Hong &nbsp; Kong &nbsp; Observatory', b'Hong Kong Airport', "station"),
    (b'<td id="d32">Mean/Total</td><td headers="tme d32">26.1</td>', b'', "mean"),
])
def test_november_daily_table_refuses_inconsistent_observation(old, new, reason):
    changed = november_table().replace(old, new, 1)
    with pytest.raises(ValueError, match=f"hko_november_table_{reason}"):
        hko._november_daily(changed, 2026, Decimal("26.1"))
