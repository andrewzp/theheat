"""Ordinary observed JMA intake with bounded transport and no paid or posting calls."""
import csv
from datetime import UTC, date, datetime, timedelta
from importlib import import_module
from io import StringIO
from unittest.mock import Mock

import pytest

from src.data import jma_completed_highs as jma
from src.data.bounded_http import Response

DAY = date(2026, 12, 8)
NOW = datetime.fromisoformat("2026-12-09T01:00:00Z")


def capture(*, second_id="60003", second_value="24.5", second_quality="8", second_record="12", day=DAY, marked=True):
    previous = (day - timedelta(days=1)).day
    labels = [
        "観測所番号", "都道府県", "地点", "国際地点番号", "観測時刻(年)", "観測時刻(月)", "観測時刻(日)",
        "観測時刻(時)", "観測時刻(分)", f"{day.day}日の最高気温(℃)", f"{day.day}日の最高気温の品質情報",
        f"{day.day}日の最高気温起時（時）", f"{day.day}日の最高気温起時（分）",
        f"{day.day}日の最高気温起時の品質情報", "平年差（℃）", "前日差（℃）", "該当旬（月）", "該当旬（旬）",
        "極値更新", "10年未満での極値更新", "今年最高", *[f"unused {index}" for index in range(21, 31)],
        f"{previous}日までの{day.month}月の1位の値", f"{previous}日までの{day.month}月の1位の値の品質情報",
        f"{previous}日までの{day.month}月の1位の値の起日（年）",
        f"{previous}日までの{day.month}月の1位の値の起日（月）",
        f"{previous}日までの{day.month}月の1位の値の起日（日）", "統計開始年",
    ]
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(labels)
    for identifier, value, grade, record_type in (
        ("60001", "27.7", "8", str(day.month)), (second_id, second_value, second_quality, second_record),
        ("60002", "24.2", "5", str(day.month)),
    ):
        writer.writerow([identifier, "試験県", "試験", "", f"{day.year:04}", f"{day.month:02}", f"{day.day:02}", "", "",
                         value, grade, "13", "39", "8", "", "", "", "", record_type if marked else "", "0", "", *[""] * 10,
                         "24.5", "8", "2024", f"{day.month:02}", "10", "1979"])
    return stream.getvalue().encode("cp932")


def test_qualified_exceedance_tie_and_held_case_keep_scopes_distinct():
    review = jma.parse(capture(), day=DAY)
    assert (review["station_rows"], review["normal_observations"], review["records_broken"],
            review["records_tied"], review["held_marked_records"]) == (3, 2, 1, 1, 1)
    leader = review["leader"]
    assert (leader["station_id"], leader["high_c"], leader["prior_high_c"], leader["difference_c"]) == (
        "60001", "27.7", "24.5", "3.2",
    )


@pytest.mark.parametrize(("raw", "reason"), [
    (capture(second_id="60001"), "station_conflict"),
    (capture()[:-2], "size_or_truncation"),
    (capture(day=DAY - timedelta(days=1)), "header"),
    (capture(second_value="23.9"), "record_disagreement"),
    (capture(second_record="11"), "record_period"),
    (capture().replace(b",2026,12,08,,,24.5", b",2025,12,08,,,24.5", 1), "row_or_day"),
], ids=("duplicate", "truncated", "wrong_header", "not_a_record", "wrong_month", "wrong_year"))
def test_mismatched_or_incomplete_file_cannot_supply_observed_records(raw, reason):
    with pytest.raises(jma.CaptureHold, match=f"jma_daily_highs_{reason}"):
        jma.parse(raw, day=DAY)


def test_jma_capture_uses_exact_local_day_and_refuses_a_crossing_or_redirect():
    expected = "https://www.data.jma.go.jp/stats/data/mdrr/tem_rct/alltable/mxtemsadext1208.csv"
    data = capture()
    response = Response(expected, expected, 200, {"content-type": "text/csv; charset=Shift_JIS"}, data, len(data))
    transport = Mock(return_value=response)
    body, evidence = jma.capture_current(clock=lambda: NOW, get=transport)
    transport.assert_called_once_with(expected)
    assert body == data and evidence["day"] == DAY.isoformat()
    times = iter((datetime.fromisoformat("2026-12-09T14:59:59Z"), datetime.fromisoformat("2026-12-09T15:00:00Z")))
    with pytest.raises(jma.CaptureHold, match="capture_clock"):
        jma.capture_current(clock=lambda: next(times), get=transport)
    with pytest.raises(jma.CaptureHold, match="unqualified_response"):
        jma.capture_current(clock=lambda: NOW, get=lambda _: Response(expected, expected + "?other", 200,
            {"content-type": "text/csv"}, data, len(data)))


@pytest.mark.parametrize("concurrent", [False, True])
def test_ordinary_alerts_retains_source_review_and_never_queues_it(monkeypatch, fresh_state, concurrent):
    from src.commands.schema import utc_text
    from src.orchestrator.sources import jma_completed_highs as runner

    alerts = import_module("src.orchestrator.run_alerts")
    retained = []
    available = True
    revised = False
    now = NOW

    class Transport:
        def __init__(self, limits, *, allowed_origins):
            assert limits.max_requests == 1 and limits.max_redirects == limits.max_retries == 0
            assert allowed_origins == (jma.ORIGIN,)

        def get(self, url):
            retained.append(url)
            assert url == jma.source_url(DAY)
            raw = capture(second_value="24.6" if revised else "24.5")
            return Response(url, url, 200 if available else 503, {"content-type": "text/csv"}, raw, len(raw))

    for name in vars(alerts):
        if name.startswith("run_") and name not in {"run_alerts", "run_jma_completed_highs", "run_stage1_then_synthesis"}:
            monkeypatch.setattr(alerts, name, lambda *args, **kwargs: None)
    monkeypatch.setattr(alerts, "_process_cyclone_source", lambda *args, **kwargs: None)
    monkeypatch.setattr(alerts.open_meteo, "load_cities", list)
    monkeypatch.setattr(runner, "_utc_now", lambda: now)
    monkeypatch.setattr(jma, "BoundedTransport", Transport)
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if concurrent else "0")
    monkeypatch.delenv(jma.FLAG, raising=False)
    run = {"sources": [], "id": "jma-off", "mode": "alerts"}
    assert alerts.run_alerts(fresh_state, run) is fresh_state
    assert not retained and not any(row["source"] == jma.SOURCE_KEY for row in run["sources"])
    monkeypatch.setenv(jma.FLAG, "1")
    run = {"sources": [], "id": "jma-on", "mode": "alerts"}
    assert alerts.run_alerts(fresh_state, run) is fresh_state
    [row] = [row for row in run["sources"] if row["source"] == jma.SOURCE_KEY]
    assert retained == [jma.source_url(DAY)]
    assert row["observed"] == 2 and row["status"] == "success"
    assert row["promoted"] == row["writer_attempted"] == row["drafted"] == 0
    assert row["details"][jma.SOURCE_KEY]["leader"]["station_id"] == "60001"
    assert fresh_state["drafts"] == [] and not fresh_state.get("publish_ledger")

    def collect(run_id):
        run = {"sources": [], "id": run_id, "mode": "alerts", "started_at": utc_text(now)}
        alerts.run_alerts(fresh_state, run)
        run.update(ended_at=utc_text(now), status="success")
        fresh_state.setdefault("run_history", []).insert(0, run)
        return [row for row in run["sources"] if row["source"] == jma.SOURCE_KEY]

    # Carry the first run's exact receipt into the next ordinary collection.
    run.update(started_at=utc_text(NOW), ended_at=utc_text(NOW), status="success")
    fresh_state["run_history"] = [run]
    now = datetime(2026, 12, 9, 4, 9, 59, tzinfo=UTC)
    assert not collect("same-update")
    assert len(retained) == 1

    # The next published update opens a fresh source read. A transient
    # failure does not make later runs skip that whole update.
    now = datetime(2026, 12, 9, 4, 10, tzinfo=UTC)
    available = False
    assert collect("next-update-failed")[0]["status"] == "degraded"
    now += timedelta(hours=1)
    available = True
    revised = True
    [recovered] = collect("next-update-recovered")
    assert recovered["status"] == "success"
    prior, later = row["details"][jma.SOURCE_KEY], recovered["details"][jma.SOURCE_KEY]
    assert prior["sha256"] != later["sha256"]
    assert (prior["records_broken"], later["records_broken"]) == (1, 2)
    now += timedelta(hours=1)
    assert not collect("recovered-already")
    assert len(retained) == 3
    assert fresh_state["drafts"] == [] and not fresh_state.get("publish_ledger")


def test_collector_waits_for_the_first_completed_japan_edition(monkeypatch, fresh_state):
    from src.orchestrator.sources import jma_completed_highs as runner

    monkeypatch.setenv(jma.FLAG, "1")
    monkeypatch.setattr(runner, "_utc_now", lambda: datetime(2026, 12, 8, 16, 9, 59, tzinfo=UTC))
    capture_current = Mock(side_effect=jma.CaptureHold("unavailable"))
    monkeypatch.setattr(jma, "capture_current", capture_current)
    run = {"sources": []}
    runner.run_jma_completed_highs(fresh_state, run)
    capture_current.assert_not_called()
    assert run["sources"] == []


def test_completed_quiet_capture_satisfies_the_current_refresh_window(monkeypatch, fresh_state):
    from src.commands.schema import utc_text
    from src.orchestrator.sources import jma_completed_highs as runner

    url = jma.source_url(DAY)
    data = capture(marked=False)
    capture_current = Mock(return_value=jma.capture_current(clock=lambda: NOW, get=lambda *_: Response(
        url, url, 200, {"content-type": "text/csv"}, data, len(data),
    )))
    monkeypatch.setenv(jma.FLAG, "1")
    monkeypatch.setattr(runner, "_utc_now", lambda: NOW)
    monkeypatch.setattr(jma, "capture_current", capture_current)
    run = {"id": "quiet", "mode": "alerts", "started_at": utc_text(NOW), "sources": []}
    runner.run_jma_completed_highs(fresh_state, run)
    row = run["sources"][0]
    assert row["status"] == "success" and row["observed"] == 2
    assert row["details"][jma.SOURCE_KEY]["records_broken"] == 0
    fresh_state["run_history"] = [dict(run, ended_at=utc_text(NOW))]
    monkeypatch.setattr(runner, "_utc_now", lambda: NOW + timedelta(minutes=30))
    next_run = {"sources": []}
    runner.run_jma_completed_highs(fresh_state, next_run)
    capture_current.assert_called_once()
    assert next_run["sources"] == []


@pytest.mark.parametrize("changed", [
    "future_end", "prior_window", "sender_only", "conflict", "legacy", "malformed_success", "leader_difference", "cap_changed",
])
def test_unproven_saved_capture_does_not_consume_refresh_window(monkeypatch, fresh_state, changed):
    from src.orchestrator.sources import jma_completed_highs as runner

    url = jma.source_url(DAY)
    data = capture()
    captured = datetime(2026, 12, 9, 4, 12, tzinfo=UTC)
    now = datetime(2026, 12, 9, 4, 14, tzinfo=UTC)
    _, receipt = jma.capture_current(clock=lambda: captured, get=lambda *_: Response(
        url, url, 200, {"content-type": "text/csv"}, data, len(data),
    ))
    source = {"source": jma.SOURCE_KEY, "status": "success", "observed": receipt["normal_observations"],
              "promoted": 0, "writer_attempted": 0, "drafted": 0, "details": {
        jma.SOURCE_KEY: receipt, "jma_fetch_started_at": "2026-12-09T04:11:00Z",
    }}
    run = {"id": "capture", "mode": "alerts", "started_at": "2026-12-09T04:00:00Z",
           "ended_at": "2026-12-09T04:13:00Z", "sources": [source]}
    if changed == "future_end":
        run["ended_at"] = "2026-12-09T04:15:00Z"
    elif changed == "prior_window":
        source["details"]["jma_fetch_started_at"] = "2026-12-09T04:09:59Z"
    elif changed == "sender_only":
        run["mode"] = "auto_publish_due"
    elif changed == "conflict":
        run["retention_conflict"] = True
    elif changed == "malformed_success":
        source["details"][jma.SOURCE_KEY] = {**receipt, "leader": None}
    elif changed == "leader_difference":
        receipt["leader"]["difference_c"] = "0.0"
    elif changed == "cap_changed":
        source["writer_attempted"] = 1
    else:
        del source["details"]["jma_fetch_started_at"]
    fresh_state["run_history"] = [run]
    monkeypatch.setenv(jma.FLAG, "1")
    monkeypatch.setattr(runner, "_utc_now", lambda: now)
    capture_current = Mock(return_value=(data, receipt))
    monkeypatch.setattr(jma, "capture_current", capture_current)
    next_run = {"sources": []}
    runner.run_jma_completed_highs(fresh_state, next_run)
    capture_current.assert_called_once()
    assert next_run["sources"][0]["status"] == "success"
