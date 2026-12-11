"""Ordinary alert orchestration and exact Taiwan evidence handoff."""
from copy import deepcopy
from datetime import timedelta
from importlib import import_module

import pytest

from src.commands.retain_cwa_taipei import bind_collected_evidence, collector_evidence
from src.commands.schema import utc_text
from src.data import cwa_capture as cwa
from src.orchestrator.sources import cwa_taipei_review as runner
from src.storage.retained_reports import ReportError
from tests.test_cwa_capture import LINK, element
from tests.test_postgres_retain_cwa_taipei import NOW, capture, daily, product


@pytest.mark.parametrize("concurrent", [False, True])
def test_ordinary_alerts_retains_review_only_receipt(monkeypatch, fresh_state, concurrent):
    alerts = import_module("src.orchestrator.run_alerts")
    now = NOW
    requests = []
    document = product()
    calls_fail = False
    original_capture = cwa.capture_public

    def exchange(transport, url):
        if url == cwa.CATALOG:
            return 200, {"content-type": "text/html"}, element(LINK), 0
        assert url == LINK
        transport.log.append(dict(url=url, status=302, transfer_bytes=0))
        return 302, {"location": "https://[invalid"}, b"", 0

    def acquire(*, clock):
        requests.append(clock())
        if calls_fail:
            return original_capture(clock=clock)
        return capture(document, utc_text(clock()))

    for name in vars(alerts):
        if name.startswith("run_") and name not in {"run_alerts", "run_cwa_taipei_review", "run_stage1_then_synthesis"}:
            monkeypatch.setattr(alerts, name, lambda *args, **kwargs: None)
    monkeypatch.setattr(alerts, "_process_cyclone_source", lambda *args, **kwargs: None)
    monkeypatch.setattr(alerts.open_meteo, "load_cities", list)
    monkeypatch.setattr(runner, "_utc_now", lambda: now)
    monkeypatch.setattr(cwa.BoundedTransport, "_exchange", exchange)
    monkeypatch.setattr(cwa, "capture_public", acquire)
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if concurrent else "0")
    monkeypatch.delenv(cwa.FLAG, raising=False)

    def collect(run_id, *, mode="alerts", persist=True):
        run = dict(sources=[], id=run_id, mode=mode, started_at=utc_text(now))
        assert alerts.run_alerts(fresh_state, run) is fresh_state
        run["ended_at"] = utc_text(now)
        if persist:
            fresh_state["run_history"].insert(0, run)
        return [row for row in run["sources"] if row["source"] == cwa.SOURCE_KEY]

    assert collect("off", persist=False) == [] and requests == []
    monkeypatch.setenv(cwa.FLAG, "1")
    now = NOW - timedelta(hours=2)
    assert collect("before-publication", persist=False) == [] and requests == []
    now = NOW
    row, = collect("published")
    assert row["observed"] == 1 and row["promoted"] == row["writer_attempted"] == row["drafted"] == 0
    expected = collector_evidence(row, now=now)
    assert expected["observation_day"] == "2030-12-08" and expected["streak_days"] == 4
    raw, latest = capture(document, utc_text(now + timedelta(minutes=5)))
    bind_collected_evidence(expected, raw, latest)
    assert collect("same-window", persist=False) == [] and len(requests) == 1
    now = NOW + timedelta(hours=5)
    daily(document)[-1]["Maximum"] = "29.9"
    document["cwaopendata"]["sent"] = "2030-12-09T18:55:00+08:00"
    correction, = collect("correction", mode="both")
    assert correction["details"][cwa.SOURCE_KEY]["status"] == "no_qualifying_streak"
    raw, revised = capture(document, utc_text(now))
    with pytest.raises(ReportError, match="cwa_collector_capture_changed"):
        bind_collected_evidence(expected, raw, revised)
    with pytest.raises(ReportError, match="cwa_collector_correction_head_required"):
        collector_evidence(correction, now=now)
    bind_collected_evidence(collector_evidence(correction, now=now, expected_head="a" * 64), raw, revised)
    assert collect("repeated-correction-window", persist=False) == [] and len(requests) == 2
    now += timedelta(days=1)
    calls_fail = True
    failure, = collect("failed")
    assert failure["status"] == "degraded" and cwa.SOURCE_KEY not in failure["details"]
    assert failure["note"] == "cwa_capture_redirect_refused"
    assert collect("same-failed-window", persist=False) == [] and len(requests) == 3
    assert not fresh_state["drafts"] and not fresh_state.get("publish_ledger")


def test_receipt_refuses_wrong_facts_and_stale_bounds():
    raw, receipt = capture(product(), utc_text(NOW))
    expected = cwa.review_evidence(raw, receipt)
    row = dict(source=cwa.SOURCE_KEY, status="success", observed=1, promoted=0, writer_attempted=0, drafted=0,
               details={cwa.SOURCE_KEY: expected})
    assert collector_evidence(row, now=NOW) == expected
    for changes in (dict(source="another_station"), dict(observed=0), dict(writer_attempted=1)):
        with pytest.raises(ReportError, match="cwa_collector_receipt_unqualified"):
            collector_evidence(row | changes, now=NOW)
    with pytest.raises(ReportError, match="cwa_collector_receipt_expired"):
        collector_evidence(row, now=NOW + timedelta(days=1))
    for changes, reason in (
        (dict(catalog_http=500), "cwa_capture_origin"),
        (dict(requests=[receipt["requests"][0], dict(host="unrelated.example", status=200)]), "cwa_capture_origin"),
        (dict(catalog_sha256="invalid"), "report_hash_invalid"),
    ):
        revised = expected | {"capture": receipt | changes}
        with pytest.raises(ReportError, match=reason):
            collector_evidence(row | {"details": {cwa.SOURCE_KEY: revised}}, now=NOW)
    changed = deepcopy(expected)
    changed["streak_days"] = 5
    with pytest.raises(ReportError, match="cwa_collector_evidence_changed"):
        bind_collected_evidence(changed, raw, receipt)
