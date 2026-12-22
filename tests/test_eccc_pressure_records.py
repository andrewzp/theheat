"""Invented ECCC summaries exercise the archive and observation boundaries."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from urllib.parse import parse_qs, urlsplit

import pytest
import requests
from freezegun import freeze_time

from src.data import _bulletin_http, eccc_daily_records as archive, eccc_pressure_records as pressure
from tests.live_content_harness import _reply, trap_network
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401

ISSUED = datetime(2026, 12, 16, 16, 30, tzinfo=UTC)
NOW = ISSUED + timedelta(minutes=10)
NAME = "AWCN16_CWHX_161630___7"
URL = f"https://dd.weather.gc.ca/20261216/WXO-DD/bulletins/alphanumeric/20261216/AW/CWHX/16/{NAME}"
ID = f"20261216.AW.CWHX.16.{NAME}"
REF = archive.BulletinRef(URL, ISSUED)
ROW = {
    "type": "Feature", "id": ID,
    "properties": {
        "type": "AW", "ttaaii": "AWCN16", "issuer_code": "CWHX",
        "identifier": ID, "url": URL, "datetime": "2026-12-16T16:30",
    },
}
BODY = b"""AWCN16 CWHX 161630
WEATHER SUMMARY
FOR NEWFOUNDLAND
ISSUED BY ENVIRONMENT CANADA
AT 1:00 P.M. NST WEDNESDAY 16 DECEMBER 2026.

DISCUSSION.

THE STORM SET A NEW MONTHLY RECORD FOR THE LOWEST BAROMETRIC PRESSURE
MEASURED ON LAND IN NEWFOUNDLAND AND LABRADOR DURING DECEMBER.
THE MINIMUM PRESSURE OF 945.2 MB AT FICTIONAL COVE ON TUESDAY
BROKE THE PREVIOUS DECEMBER RECORD FOR THE PROVINCE OF 951.8 MB
MEASURED AT SAMPLE POINT ON DECEMBER 4, 1998.

PLEASE NOTE THAT THIS SUMMARY MAY CONTAIN PRELIMINARY OR UNOFFICIAL
INFORMATION AND DOES NOT CONSTITUTE A COMPLETE OR FINAL REPORT.

END/NLWO
"""


def _index(*rows):
    return json.dumps({
        "type": "FeatureCollection", "features": rows,
        "numberReturned": len(rows), "numberMatched": len(rows),
    }).encode()


def _local_transport(monkeypatch, payload, body=BODY):
    urls = []

    def adapter_send(_adapter, request, **_options):
        urls.append(request.url)
        assert "Authorization" not in request.headers
        if request.url.startswith(archive.INDEX_URL + "?"):
            return _reply(request, 200, payload, {"content-type": "application/geo+json"})
        assert request.url == URL
        return _reply(request, 200, body, {"content-type": "text/plain"})

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", adapter_send)
    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)
    trap_network(monkeypatch.setattr)
    return urls


def test_archive_transport_and_reader_keep_the_exact_scope_and_separate_stations(monkeypatch):
    urls = _local_transport(monkeypatch, _index(ROW))

    outcome = pressure.fetch_record(lambda: NOW)

    assert len(urls) == 2 and urls[1] == URL
    assert parse_qs(urlsplit(urls[0]).query) == {
        "f": ["json"], "limit": ["8"],
        "datetime": ["2026-12-15T10:40:00Z/2026-12-16T16:40:00Z"],
        "filter": ["properties.ttaaii = 'AWCN16' AND properties.issuer_code = 'CWHX'"],
    }
    assert outcome.bulletin == REF and outcome.retrieved_at == NOW
    assert outcome.response_sha256 == sha256(BODY).hexdigest()
    assert (outcome.observed_on, outcome.station, outcome.current_hpa) == (
        date(2026, 12, 15), "FICTIONAL COVE", Decimal("945.2")
    )
    assert (outcome.prior_on, outcome.prior_station, outcome.prior_hpa, outcome.change_hpa) == (
        date(1998, 12, 4), "SAMPLE POINT", Decimal("951.8"), Decimal("6.6")
    )


def test_conflicting_issue_and_wrong_product_stop_before_reading_body(monkeypatch):
    other_id, other_url = ID[:-1] + "8", URL[:-1] + "8"
    other = {**ROW, "id": other_id, "properties": {
        **ROW["properties"], "identifier": other_id, "url": other_url,
    }}
    urls = _local_transport(monkeypatch, _index(ROW, other))

    with pytest.raises(archive.SummaryHeld, match="eccc_conflicting_issues"):
        pressure.fetch_record(lambda: NOW)

    assert len(urls) == 1
    with pytest.raises(archive.SummaryHeld, match="eccc_index_product_changed"):
        archive.current_reference(_index(ROW), now=NOW)


@pytest.mark.parametrize(("old", "new", "reason"), [
    (b"1:00 P.M.", b"1:30 P.M.", "issue_changed"),
    (b"NST", b"NDT", "issue_changed"),
    (b"MEASURED ON LAND", b"MODELLED OFFSHORE", "record_unconfirmed"),
    (b"945.2 MB", b"945.2 INHG", "record_unconfirmed"),
    (b"945.2 MB", b"951.8 MB", "record_values_invalid"),
    (b"4, 1998", b"31, 2027", "record_dates_invalid"),
    (b"ON TUESDAY", b"ON THURSDAY", "record_dates_invalid"),
    (b"NEWFOUNDLAND AND LABRADOR", b"CANADA", "record_unconfirmed"),
    (b"END/NLWO", b"", "summary_incomplete"),
    (b"PLEASE NOTE", b"CORRECTION: THE ABOVE PRESSURE READING HAS BEEN WITHDRAWN.\n\nPLEASE NOTE", "summary_revised"),
])
def test_pressure_only_uses_a_current_source_certified_comparison(old, new, reason):
    with pytest.raises(archive.SummaryHeld, match=f"eccc_pressure_{reason}"):
        pressure.parse_bulletin(BODY.replace(old, new), REF, now=NOW)


def test_expired_issue_holds_and_different_product_url_cannot_supply_pressure():
    with pytest.raises(archive.SummaryHeld, match="eccc_no_current_issue"):
        pressure.parse_bulletin(BODY, REF, now=ISSUED + archive.MAX_AGE + timedelta(seconds=1))
    wrong_ref = archive.BulletinRef(URL.replace("AWCN16", "AWCN14"), ISSUED)
    with pytest.raises(archive.SummaryHeld, match="eccc_bulletin_url_changed"):
        pressure.parse_bulletin(BODY, wrong_ref, now=NOW)


def test_record_evidence_and_copy_keep_the_official_month_and_revision():
    from src.editorial import eccc_pressure_story as story
    from src.two_bot.evidence_contract import audit_story_bundle
    from src.two_bot.scientific_claims import scientific_claim_failures

    bundle = story.build_bundle(pressure.parse_bulletin(BODY, REF, now=NOW))
    assert audit_story_bundle(bundle).prompt_ready
    copy = story.expected_text(bundle)
    assert "945.2 hPa" in copy and "6.6 hPa below" in copy
    assert "old December low on land" in copy and copy.endswith(story.LICENCE_URL)
    assert not scientific_claim_failures(copy, bundle)
    assert "eccc_pressure_copy_outside_supported_claim" in scientific_claim_failures(
        copy.replace("December low", "all-time low"), bundle
    )
    bundle.historical_context["month"] = "January"
    assert not audit_story_bundle(bundle).prompt_ready


@pytest.mark.parametrize("scenario", [
    "confirmed", "disabled", "changed_source", "disabled_sender", "manual_collection",
    "changed_at_create", "disabled_at_create", "missing_approval_mode",
])
def test_ordinary_collection_and_sender_use_the_same_exact_revision(
    ordinary_grid_world, monkeypatch, scenario,  # noqa: F811
):
    from src.editorial import eccc_pressure_story as story
    from src.orchestrator.sources import eccc_pressure_records as runner
    from src.orchestrator.triage_queue import _automatic_type_may_arm

    transport, state, run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    monkeypatch.setenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "1")
    monkeypatch.setenv(story.FLAG, "0" if scenario == "disabled" else "1")
    monkeypatch.setenv(story.AUTO_FLAG, "0" if scenario in ("disabled", "manual_collection") else "1")
    if scenario == "manual_collection":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *_args: None)
    monkeypatch.setattr(module, "run_eccc_pressure_records", runner.run_eccc_pressure_records)
    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)
    record = pressure.parse_bulletin(BODY, REF, now=NOW)
    text = story.expected_text(story.build_bundle(record))
    models.copies[story.KIND] = text
    transport_send = transport.send
    reads = []
    payload = BODY

    def official_source(adapter, request, **options):
        if request.url.startswith(archive.INDEX_URL + "?"):
            reads.append("index")
            return _reply(request, 200, _index(ROW), {"content-type": "application/geo+json"})
        if request.url == URL:
            reads.append("bulletin")
            return _reply(request, 200, payload, {"content-type": "text/plain"})
        return transport_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", official_source)
    run["started_at"] = NOW.isoformat()
    with freeze_time(NOW, tick=True):
        assert module.run_alerts(state, run) is state

    assert not transport.x_posts
    expected_automatic = scenario not in ("disabled", "manual_collection")
    assert _automatic_type_may_arm(story.KIND, 100, mode="alerts") == expected_automatic
    if scenario == "disabled":
        assert not reads and not models.stages() and not state["drafts"]
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], [
        (row["stage"], row["reasons"]) for row in state.get("suppressions", [])
    ]
    assert reads == ["index", "bulletin"] * 3
    [draft] = state["drafts"]
    assert draft["text"] == text and draft["status"] == "pending"
    if not expected_automatic:
        assert draft["approval_policy"]["mode"] == "manual_only" and not draft.get("approval_binding")
        return
    assert draft["approval_policy"]["mode"] == "armed_auto"
    assert draft["approval_binding"]["mode"] == "auto"
    if scenario == "changed_source":
        payload = BODY.replace(b"945.2 MB", b"945.3 MB")
    if scenario in ("disabled_sender", "missing_approval_mode"):
        monkeypatch.setenv(story.AUTO_FLAG, "0")
    if scenario == "missing_approval_mode":
        draft.pop("approval_mode")
    if scenario in ("changed_at_create", "disabled_at_create"):
        from src.posting import twitter

        original_client = twitter._get_client

        def changed_authority():
            nonlocal payload
            if scenario == "changed_at_create":
                payload = BODY.replace(b"945.2 MB", b"945.3 MB")
            else:
                monkeypatch.setenv(story.AUTO_FLAG, "0")
            return original_client()

        monkeypatch.setattr(twitter, "_get_client", changed_authority)
    due = NOW + timedelta(minutes=3)
    send(monkeypatch, ordinary_grid_world, at=due)
    if scenario == "confirmed":
        assert transport.x_posts == [text] and draft["status"] == "posted"
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
        send(monkeypatch, ordinary_grid_world, at=due + timedelta(minutes=1))
        assert transport.x_posts == [text]
    else:
        assert not transport.x_posts and draft["status"] == "pending"
        reason = ("eccc_pressure_source_changed" if scenario.startswith("changed_")
                  else "eccc_pressure_automatic_route_disabled")
        assert reason in draft["post_error"]
        if scenario.endswith("_at_create"):
            outcome = state["publish_ledger"][draft["event_id"]]["delivery_outcome"]
            assert outcome["proof"] == "no_egress" and outcome["reason"] == "publication_authority_withdrawn"
