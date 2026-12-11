"""Run the ordinary discovery path with supplied, offline response bytes."""
from datetime import date, datetime, timedelta
from functools import lru_cache
from importlib import import_module

import pytest

from src import state
from src.data import hko_daily_capture as hko
from src.data.bounded_http import Response, TransportOutcome, TransportStop
from tests.test_hko_daily_comparison import RETRIEVED, observed


def test_routine_comparison_fetches_climatology_on_the_open_data_host():
    requests = []

    def fetch(url):
        requests.append(url)
        return Response(url, url, 200, {"content-type": "application/json"}, observed(), len(observed()))

    with pytest.raises(hko.CaptureHold):
        hko.capture_current(clock=lambda: RETRIEVED, get=fetch)
    assert len(requests) == 2
    assert requests[1].startswith("https://data.weather.gov.hk/")
    assert "dataType=CLMMAXT" in requests[1]


@lru_cache
def open_maxima(high="21.0", station="Hong Kong Observatory"):
    first, last = date(1990, 12, 30), date(2021, 1, 2)
    rows = ["日最高氣溫(攝氏度) - 天文台", f"Daily Maximum Temperature (°C) at the {station}",
            "年/Year,月/Month,日/Day,數值/Value,數據完整性/data Completeness"]
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        rows.append(f"{day.year},{day.month},{day.day},{high},C")
    return "\n".join(rows).encode()


def test_open_archive_centers_the_baseline_including_adjacent_years_and_leap_day():
    archive = open_maxima().replace(b"1990,12,30,21.0,C", b"1990,12,30,36.0,C")
    assert str(hko.open_daily_maximum(archive, date(2027, 1, 1))) == "21.1"
    assert str(hko.open_daily_maximum(archive, date(2028, 2, 29))) == "21.0"
    for incomplete in (archive.replace(b"2020,2,29,21.0,C\n", b""),
                       archive.replace(b"2020,2,29,21.0,C\n", b"2020,2,29,21.0,C\n" * 2),
                       archive.replace(b"2020,2,29,21.0,C\n", b"2020,2,29,21.0,#\n")):
        with pytest.raises(hko.CaptureHold, match="^hko_archive_incomplete$"):
            hko.open_daily_maximum(incomplete, date(2026, 12, 7))


@pytest.fixture
def capture(monkeypatch):
    responses = []
    calls = []

    class Transport:
        def __init__(self, limits, *, allowed_origins):
            assert limits.max_requests == 2 and limits.deadline_seconds == 12
            assert limits.max_retries == limits.max_redirects == 0
            assert allowed_origins == (hko.OBSERVED_ORIGIN,)

        def get(self, url):
            calls.append(url)
            body, mime, replacement = responses.pop(0)
            if isinstance(body, BaseException):
                raise body
            return Response(url, replacement or url, 200, {"content-type": mime}, body, len(body))

    monkeypatch.setattr(hko, "BoundedTransport", Transport)
    return responses, calls


@pytest.mark.parametrize("concurrent", ["0", "1"])
@pytest.mark.parametrize("enabled", ["0", "1", "true"])
def test_ordinary_run_saves_observation_for_review_without_joining_the_writer_slate(monkeypatch, capture, concurrent, enabled):
    module = import_module("src.orchestrator.run_alerts")
    source = import_module("src.orchestrator.sources.hko_daily_comparison")
    kept = {"run_alerts", "run_hko_daily_comparison", "run_stage1_then_synthesis"}
    for name in vars(module):
        if name.startswith("run_") and name not in kept:
            monkeypatch.setattr(module, name, lambda *args, **kwargs: None)
    monkeypatch.setattr(module, "_process_cyclone_source", lambda *args, **kwargs: None)
    monkeypatch.setattr(module.open_meteo, "load_cities", lambda: [])
    monkeypatch.setattr(source, "_utc_now", lambda: RETRIEVED)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setenv(hko.FLAG, enabled)
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", concurrent)
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    responses, calls = capture
    responses.extend([(observed(), "application/json", None), (open_maxima(), "text/csv; charset=UTF-8", None)])
    bot_state = state._fresh_state()
    run = {"id": "invented-hko-ordinary", "mode": "alerts"}

    assert module.run_alerts(bot_state, run) is bot_state
    rows = [row for row in run["sources"] if row["source"] == hko.SOURCE_KEY]
    assert bot_state["drafts"] == [] and not bot_state.get("publish_ledger")
    cost, = run["operation_costs"]
    assert cost["candidate_attempts"]["used"] == cost["requests"]["total"] == 0
    if enabled != "1":
        assert rows == calls == []
        return
    assert calls == [hko.DAILY_URL + "20261207", hko.OPEN_MAXIMA_URL]
    row, = rows
    assert row["status"] == "success" and row["observed"] == 1
    assert row["promoted"] == row["writer_attempted"] == row["drafted"] == 0
    comparison = row["details"]["hko_daily_comparison"]
    assert comparison["status"] == "available_for_review" and comparison["difference_c"] == "4.2"
    assert comparison["baseline"] == hko.OPEN_BASELINE
    assert comparison["bulletin_at"] == "2026-12-07T16:15:00Z"
    assert comparison["review_until"] == "2026-12-09T04:15:00Z"
    assert bot_state["source_health"][hko.SOURCE_KEY]["runs"][-1]["status"] == "success"


@pytest.mark.parametrize(("body", "mime", "replacement", "reason"), [
    (b"<html>Data unavailable</html>", "text/html", None, "hko_observation_response_unqualified"),
    (b"<html>Data unavailable</html>", "application/json", None, "hko_observation_payload_unqualified"),
    (observed(), "application/json", "https://example.test/", "hko_observation_response_unqualified"),
    (b" " * (hko.OBSERVATION_BYTES + 1), "application/json", None, "hko_observation_response_size"),
    (observed(BulletinDate="20261207"), "application/json", None, "hko_daily_observation_date"),
    (TransportOutcome("rate_limited", status=429), "", None, "hko_observation_rate_limited"),
    (TransportStop("deadline"), "", None, "hko_observation_deadline"),
], ids=("html", "disguised-html", "redirect", "oversize", "wrong-day", "rate-limit", "deadline"))
def test_unqualified_observation_refuses_before_reading_reference(capture, body, mime, replacement, reason):
    responses, calls = capture
    responses.append((body, mime, replacement))
    with pytest.raises(hko.CaptureHold, match=f"^{reason}$"):
        hko.capture_current(clock=lambda: RETRIEVED)
    assert calls == [hko.DAILY_URL + "20261207"]


def test_month_boundary_uses_the_completed_day_normal_and_preserves_rollover_clock(capture):
    responses, calls = capture
    now = datetime.fromisoformat("2026-12-31T16:45:00Z")
    body = observed(ReportTimeInfoDate="20261231", BulletinDate="20270101", HKOReadingsMinTemp="20.9")
    responses.extend([(body, "application/json", None), (open_maxima(), "text/csv", None)])
    comparison = hko.capture_current(clock=lambda: now)
    assert calls == [hko.DAILY_URL + "20261231", hko.OPEN_MAXIMA_URL]
    assert comparison.review_evidence()["status"] == "no_warm_low_comparison"

    midnight = datetime.fromisoformat("2026-12-08T16:00:00Z")
    responses.extend([(observed(), "application/json", None), (open_maxima(), "text/csv", None)])
    clock = iter([midnight - timedelta(seconds=2), midnight - timedelta(seconds=1), midnight])
    with pytest.raises(hko.CaptureHold, match="^hko_capture_clock$"):
        hko.capture_current(clock=lambda: next(clock))


def test_reference_cannot_substitute_another_station_or_report_a_healthy_empty_day(capture, monkeypatch):
    source = import_module("src.orchestrator.sources.hko_daily_comparison")
    monkeypatch.setenv(hko.FLAG, "1")
    monkeypatch.setattr(source, "_utc_now", lambda: RETRIEVED)
    responses, calls = capture
    responses.extend([(observed(), "application/json", None), (
        open_maxima(station="Another station"), "text/csv", None)])
    bot_state, run = state._fresh_state(), {}
    source.run_hko_daily_comparison(bot_state, run)
    row, = run["sources"]
    assert len(calls) == 2
    assert (row["status"], row["note"]) == ("degraded", "hko_archive_station")
    assert row["observed"] == row["promoted"] == row["writer_attempted"] == row["drafted"] == 0
    assert "details" not in row
