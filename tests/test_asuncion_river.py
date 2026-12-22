from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
import json
from unittest.mock import MagicMock

import pytest

from src.data import asuncion_river as river


NOW = datetime(2026, 12, 21, 14, tzinfo=UTC)
DAY = date(2026, 12, 21)
METADATA = {
    "@type": "Dataset", "identifier": river.STATION_CODE, "url": river.STATION_URL,
    "publisher": {"alternateName": "MADES"}, "license": river.LICENSE_URL,
    "distribution": [{"contentUrl": river.DATA_URL, "encodingFormat": "application/json"}],
    "variableMeasured": [{"name": "Nivel del agua", "unitText": "m"}],
}


def descriptor(metadata=None):
    return ('<script type="application/ld+json">' + json.dumps(METADATA if metadata is None else metadata)
            + '</script><span>Alerta: 4.5 m</span><span>Crítico: 5.5 m</span>'
            + '<span>Desastre: 8 m</span>').encode()


def payload(*, latest=DAY):
    start = (latest - date(1970, 1, 1)).days - 16
    return {
        "measurement_method": "manual", "has_q": False, "alert": 4.5, "critical": 5.5, "disaster": 8,
        "series_data": [[(start + index) * river.DAILY_LABEL_MS, value]
                        for index, value in enumerate([None, 5.0, 5.5, *([7.0] * 11), 8.01, 8.2, 8.4])],
    }


def parse(data=None, *, html=None, now=NOW):
    return river.parse_stage(descriptor() if html is None else html,
                             json.dumps(payload() if data is None else data).encode(), now=now)


def test_daily_stage_uses_local_date_without_claiming_an_observation_time():
    reading = parse(now=datetime(2026, 12, 22, 1, tzinfo=UTC))
    assert reading.latest == river.DailyStage(DAY, Decimal("8.4"))
    assert reading.rise_m == Decimal("2.9")
    assert reading.disaster_stage_m == Decimal("8")
    assert reading.crossing == (river.DailyStage(date(2026, 12, 18), Decimal("7")),
                                river.DailyStage(date(2026, 12, 19), Decimal("8.01")))
    assert len(reading.recent) == 15
    assert len(reading.data_sha256) == len(reading.metadata_sha256) == 64


@pytest.mark.parametrize("key,replacement", [
    ("identifier", "other-station"), ("license", ""), ("url", river.DATA_URL),
    ("variableMeasured", [{"name": "Nivel del agua", "unitText": "ft"}]),
    ("distribution", [{"contentUrl": "https://example.invalid/day", "encodingFormat": "application/json"}]),
])
def test_requires_exact_product(key, replacement):
    with pytest.raises(river.AsuncionSourceHeld, match="asuncion_product_changed"):
        parse(html=descriptor({**METADATA, key: replacement}))


@pytest.mark.parametrize("key,replacement,code", [
    ("measurement_method", "forecast", "asuncion_product_changed"),
    ("has_q", 0, "asuncion_product_changed"), ("disaster", 8.5, "asuncion_threshold_changed"),
])
def test_requires_observed_stage_with_matching_threshold(key, replacement, code):
    with pytest.raises(river.AsuncionSourceHeld, match=code):
        parse({**payload(), key: replacement})


@pytest.mark.parametrize("delta", [-2, 1])
def test_rejects_old_or_future_local_day(delta):
    with pytest.raises(river.AsuncionSourceHeld, match="asuncion_stale_or_future"):
        parse(payload(latest=DAY + timedelta(days=delta)))


@pytest.mark.parametrize("value,reason", [(None, "asuncion_recent_stage_missing"),
                                             ("8.4", "asuncion_invalid_stage"),
                                             (True, "asuncion_invalid_stage"),
                                             (float("inf"), "asuncion_invalid_stage")])
def test_unusable_recent_stage_cannot_supply_comparison(value, reason):
    data = payload()
    data["series_data"][-2][1] = value
    with pytest.raises(river.AsuncionSourceHeld, match=reason):
        parse(data)


def test_today_blank_keeps_the_last_complete_observed_day():
    data = payload(latest=DAY - timedelta(days=1))
    original = parse(data)
    pending = [data["series_data"][-1][0] + river.DAILY_LABEL_MS, None]
    data["series_data"].append(pending)

    observed = parse(data)
    assert observed.recent == original.recent
    assert observed.crossing == original.crossing
    assert observed.latest.day == DAY - timedelta(days=1)
    assert observed.data_sha256 != original.data_sha256

    pending[1] = 8.7
    assert parse(data).latest == river.DailyStage(DAY, Decimal("8.7"))


@pytest.mark.parametrize("latest,blank_days,reason", [
    (DAY, 1, "asuncion_stale_or_future"),
    (DAY - timedelta(days=2), 1, "asuncion_recent_stage_missing"),
    (DAY - timedelta(days=2), 2, "asuncion_recent_stage_missing"),
])
def test_missing_latest_reading_is_not_backfilled(latest, blank_days, reason):
    data = payload(latest=latest)
    for _ in range(blank_days):
        data["series_data"].append([data["series_data"][-1][0] + river.DAILY_LABEL_MS, None])
    with pytest.raises(river.AsuncionSourceHeld, match=reason):
        parse(data)


def test_missing_repeated_or_non_midnight_labels_are_refused():
    original = payload()
    rows = original["series_data"]
    for altered in (rows[:-4] + rows[-3:], rows[:-2] + rows[-3:],
                    rows[:-1] + [[rows[-1][0] + 1, rows[-1][1]]]):
        with pytest.raises(river.AsuncionSourceHeld, match="asuncion_(invalid_daily_label|missing_or_conflicting_date)"):
            parse({**original, "series_data": altered})


def test_existing_high_water_does_not_imply_a_new_crossing():
    data = payload()
    for row in data["series_data"][1:]:
        row[1] = 8.1
    assert parse(data).crossing is None


def test_asuncion_transport_stops_before_json_if_station_changes(monkeypatch):
    calls = MagicMock()
    response = calls.return_value.__enter__.return_value
    response.status_code = 200
    response.headers = {"Content-Type": "text/html; charset=UTF-8"}
    response.iter_content.return_value = [descriptor({**METADATA, "license": ""})]
    monkeypatch.setattr(river, "fetch_with_retry", calls)
    with pytest.raises(river.AsuncionSourceHeld, match="asuncion_product_changed"):
        river.fetch_stage(lambda: NOW)
    calls.assert_called_once_with(river.STATION_URL, headers={"Accept": "text/html"},
                                  timeout=10, attempts=1, allow_redirects=False, stream=True)


def test_fetch_keeps_single_requests_and_fails_invalid_response(monkeypatch):
    calls = MagicMock()
    response = calls.return_value.__enter__.return_value
    response.status_code = 302
    response.headers = {"Content-Type": "text/html"}
    monkeypatch.setattr(river, "fetch_with_retry", calls)
    with pytest.raises(river.AsuncionSourceHeld, match="asuncion_response_invalid"):
        river.fetch_stage(lambda: NOW)
    response.iter_content.assert_not_called()
    calls.assert_called_once()


def test_fetch_binds_descriptor_to_a_separate_daily_response(monkeypatch):
    replies = []
    for content_type, body in (("text/html", descriptor()), ("application/json", json.dumps(payload()).encode())):
        reply = MagicMock()
        response = reply.__enter__.return_value
        response.status_code = 200
        response.headers = {"Content-Type": content_type}
        response.iter_content.return_value = [body[:300], body[300:]]
        replies.append(reply)
    fetch = MagicMock(side_effect=replies)
    monkeypatch.setattr(river, "fetch_with_retry", fetch)
    assert river.fetch_stage(lambda: NOW) == parse()
    assert [request.args[0] for request in fetch.call_args_list] == [river.STATION_URL, river.DATA_URL]
    assert all(request.kwargs["attempts"] == 1 and request.kwargs["allow_redirects"] is False
               for request in fetch.call_args_list)
