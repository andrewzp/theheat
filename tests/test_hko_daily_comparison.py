from datetime import date, datetime
from decimal import Decimal
import json

import pytest

from src.commands.hko_daily_generation import daily_comparison

DAY = date(2026, 12, 7)
RETRIEVED = datetime.fromisoformat("2026-12-07T16:30:00Z")
DATE_ROW = "<tr><td>7-Dec</td><td>1015</td><td>21.0</td><td>19.0</td><td>17.0</td>" + "<td>0</td>" * 5 + "</tr>"
NORMALS = (
    "<p>the 30 years from 1991 to 2020 for the 5-day period centred on the day specified</p>"
    '<table title="This table lists Daily Normals of the meteorological elements for Hong Kong, December 1991-2020">'
    '<tr><th id="date" rowspan="2">Date</th><th id="press" rowspan="2">Pressure</th>'
    '<th id="temp" colspan="3">Air Temperature</th></tr>'
    '<tr><th id="tmax">Mean Maximum (deg. C)</th>'
    '<th id="tmean">Mean (deg. C)</th><th id="tmin">Mean Minimum (deg. C)</th></tr>'
    + DATE_ROW + '<tr><td>Observed at</td><td colspan="9">Hong Kong Observatory</td></tr></table>'
)
OBSERVATION = {
    "ReportTimeInfoDate": "20261207", "BulletinDate": "20261208", "BulletinTime": "0015",
    "NoteDesc3": "The data displayed is provisional. Only limited data validation has been carried out.",
    "HKOReadingsMinTemp": "25.2", "HKOReadingsMaxTemp": "26.1", "OtherSiteReadingsMinTemp": "48.1",
}


def observed(**overrides):
    return json.dumps(OBSERVATION | overrides).encode()


def test_exact_station_date_compares_completed_low_to_mean_daily_maximum():
    low, maximum = daily_comparison(observed(), NORMALS.encode(), day=DAY, retrieved_at=RETRIEVED)
    assert (low, maximum, low - maximum) == (Decimal("25.2"), Decimal("21.0"), Decimal("4.2"))


@pytest.mark.parametrize(("values", "error"), [
    (dict(ReportTimeInfoDate="20261206"), "hko_daily_observation_date"),
    (dict(BulletinDate="20261207"), "hko_daily_observation_date"),
    (dict(BulletinTime="0100"), "hko_daily_observation_clock"),
    (dict(NoteDesc3="Estimated"), "hko_daily_observation_quality"),
    (dict(HKOReadingsMaxTemp="24.0"), "hko_daily_observation_order"),
    (dict(HKOReadingsMinTemp="NaN"), "hko_daily_temperature_shape"),
])
def test_observation_controls_hold_different_days_and_noncomparable_readings(values, error):
    with pytest.raises(ValueError, match=error):
        daily_comparison(observed(**values), NORMALS.encode(), day=DAY, retrieved_at=RETRIEVED)


@pytest.mark.parametrize(("table", "error"), [
    (NORMALS.replace("Hong Kong Observatory", "Another Observatory"), "hko_daily_normal_station"),
    (NORMALS.replace("Mean Maximum", "Mean Minimum"), "hko_daily_normal_columns"),
    (NORMALS.replace(DATE_ROW, DATE_ROW * 2), "hko_daily_normal_date"),
    (NORMALS.replace("<td>21.0", '<td colspan="2">21.0'), "hko_daily_normal_date"),
    (NORMALS.replace(DATE_ROW, DATE_ROW.replace("7-Dec", "6-Dec").replace("<td>1015", '<td rowspan="2">1015')
                     + DATE_ROW), "hko_daily_normal_date"),
    (NORMALS.replace("the 30 years from 1991 to 2020", "the 30 years from 1981 to 2010"), "hko_daily_normal_period"),
])
def test_normal_controls_hold_other_stations_columns_or_baselines(table, error):
    with pytest.raises(ValueError, match=error):
        daily_comparison(observed(), table.encode(), day=DAY, retrieved_at=RETRIEVED)


def test_duplicate_or_error_response_cannot_supply_observation():
    competing = observed().replace(b'"HKOReadingsMinTemp": "25.2"', b'"HKOReadingsMinTemp":"12.0","HKOReadingsMinTemp":"25.2"')
    with pytest.raises(ValueError, match="hko_daily_observation_ambiguous"):
        daily_comparison(competing, NORMALS.encode(), day=DAY, retrieved_at=RETRIEVED)
    with pytest.raises(json.JSONDecodeError):
        daily_comparison(b"<html>Data unavailable.</html>", NORMALS.encode(), day=DAY, retrieved_at=RETRIEVED)
