"""Invented transport and source windows through ordinary IMERG callers."""
from copy import deepcopy
from datetime import UTC, date, datetime, time
import io
import re

from freezegun import freeze_time
import h5py
import pytest
import requests
import responses

from dashboard.tests.fixtures.rainfall_grid_hold_producer import ENV
from src import state
from src.data import gpm_imerg as gpm
from src.orchestrator.sources.gpm_imerg import run_gpm_imerg
from tests.test_rainfall_grid_pipeline import nasa_frame


PRIOR_DAY = date(2026, 11, 29)
NEW_DAY = date(2026, 11, 30)
GRID_URL = re.compile(re.escape(gpm.DATAPOOL_BASE) + "/.*")
POINT_URL = re.compile(r"https://gpm1[.]gesdisc[.]eosdis[.]nasa[.]gov/.*")


def _requested_day(request):
    return date.fromisoformat(re.search(r"3IMERG[.]([0-9]{8})-", request.url)[1])


def _frame(day):
    payload = io.BytesIO(nasa_frame())
    with h5py.File(payload, "r+") as frame:
        frame["time"][0] = datetime.combine(day, time.min, UTC).timestamp()
    return payload.getvalue()


@pytest.fixture
def only_imerg(monkeypatch):
    for name, value in {
        **ENV, "THEHEAT_TRIAGE_ENABLED": "1", "GPM_IMERG_MAX_CITIES": "3",
        "GPM_IMERG_MAX_WORKERS": "1", "GPM_IMERG_RETRY_BACKOFF_S": "0",
        "GPM_IMERG_MAX_LOOKBACK_DAYS": "1",
    }.items():
        monkeypatch.setenv(name, value)
    city_keys = {("Paris", "France"), ("Berlin", "Germany"), ("London", "UK")}
    return [row for row in gpm.load_cities() if (row["city"], row["country"]) in city_keys]


@pytest.mark.parametrize(("at", "file_day", "queued"), [
    ("2026-12-01T02:01:00Z", PRIOR_DAY, True),
    ("2026-12-01T12:00:01Z", PRIOR_DAY, False),
    ("2026-12-01T13:59:59Z", PRIOR_DAY, False),
    ("2026-12-01T14:00:00Z", NEW_DAY, True),
])
def test_daily_default_selects_mature_source_day_and_keeps_freshness(only_imerg, at, file_day, queued):
    payload = _frame(file_day)
    calls = []

    def grid_reply(request):
        day = _requested_day(request)
        calls.append(("datapool", day))
        if day == file_day:
            return 200, {}, payload
        return 200, {"Content-Type": "text/html"}, "<html>invented non-grid reply</html>"

    def point_reply(request):
        calls.append(("opendap", _requested_day(request)))
        raise requests.ConnectTimeout("Invented unreachable point source")

    bot = deepcopy(state.DEFAULT_STATE)
    run = {"id": "invented-late-window", "mode": "alerts", "started_at": at}
    with responses.RequestsMock(assert_all_requests_are_fired=False) as http, freeze_time(at):
        http.add_callback(responses.GET, GRID_URL, callback=grid_reply)
        http.add_callback(responses.GET, POINT_URL, callback=point_reply)
        run_gpm_imerg(bot, run, only_imerg)
    assert calls == [("datapool", file_day)]
    [source] = run["sources"]
    assert source["status"] == "success"
    assert source["observed"] == len(only_imerg)
    assert bool(bot.get("_triage_queue", [])) is queued
    if queued:
        [candidate] = bot["_triage_queue"]
        assert candidate.bundle.event_id.endswith(file_day.isoformat())
    assert bot["drafts"] == []


def test_fallback_keeps_first_mature_day_when_the_utc_clock_crosses_boundary(only_imerg):
    calls = []
    with responses.RequestsMock() as http, freeze_time("2026-12-01T13:59:59Z") as clock:
        def grid_reply(request):
            calls.append(("datapool", _requested_day(request)))
            clock.tick(2)
            return 503, {}, "invented grid outage"

        def point_reply(request):
            calls.append(("opendap", _requested_day(request)))
            return 200, {}, "precipitation[0][0][0], 120"

        http.add_callback(responses.GET, GRID_URL, callback=grid_reply)
        http.add_callback(responses.GET, POINT_URL, callback=point_reply)
        rows = gpm.fetch_daily_precip(only_imerg, strict=True, max_workers=1)
    assert calls == [("datapool", PRIOR_DAY)] + [("opendap", PRIOR_DAY)] * (len(only_imerg) + 1)
    assert len(rows) == len(only_imerg)
    assert {row.date for row in rows} == {PRIOR_DAY.isoformat()}


def test_missing_older_frames_keep_the_existing_bounded_walkback(only_imerg):
    calls = []

    def missing(request):
        calls.append((request.url.startswith(gpm.DATAPOOL_BASE), _requested_day(request)))
        return 404, {}, ""

    with responses.RequestsMock() as http, freeze_time("2026-12-01T02:01:00Z"):
        http.add_callback(responses.GET, GRID_URL, callback=missing)
        http.add_callback(responses.GET, POINT_URL, callback=missing)
        assert gpm.fetch_daily_precip(only_imerg, max_workers=1) == []
    assert calls[:4] == [(True, PRIOR_DAY), (True, date(2026, 11, 28)),
                        (False, PRIOR_DAY), (False, date(2026, 11, 28))]
    assert calls[4:] == [(False, date(2026, 11, 28))] * len(only_imerg)


@pytest.mark.parametrize(("product", "target"), [("late", NEW_DAY), ("final", None)])
def test_explicit_late_and_default_final_keep_the_prior_request_contract(only_imerg, product, target):
    calls = []

    def grid_reply(request):
        calls.append(_requested_day(request))
        return 200, {}, _frame(NEW_DAY)

    with responses.RequestsMock() as http, freeze_time("2026-12-01T02:01:00Z"):
        http.add_callback(responses.GET, GRID_URL, callback=grid_reply)
        rows = gpm.fetch_daily_precip(only_imerg, target_date=target, product=product, strict=True)
    assert calls == [NEW_DAY]
    assert len(rows) == len(only_imerg)
    assert {row.date for row in rows} == {NEW_DAY.isoformat()}
    assert {row.source_product for row in rows} == {product}


def test_final_fallback_keeps_existing_yesterday_lookup_across_midnight(only_imerg):
    calls = []
    with responses.RequestsMock() as http, freeze_time("2026-12-31T23:59:59Z") as clock:
        def grid_reply(request):
            calls.append(("datapool", _requested_day(request)))
            clock.tick(2)
            return 503, {}, "invented Final grid outage"

        def point_reply(request):
            calls.append(("opendap", _requested_day(request)))
            return 200, {}, "precipitation[0][0][0], 20"

        http.add_callback(responses.GET, GRID_URL, callback=grid_reply)
        http.add_callback(responses.GET, POINT_URL, callback=point_reply)
        rows = gpm.fetch_daily_precip(only_imerg, product="final", strict=True, max_workers=1)
    assert calls == [("datapool", date(2026, 12, 30))] + [
        ("opendap", date(2026, 12, 31)),
    ] * (len(only_imerg) + 1)
    assert {row.date for row in rows} == {"2026-12-31"}
