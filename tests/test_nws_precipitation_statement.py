"""Observed NWS rain and exact image delivery using invented provider responses."""

import base64
import json
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from src.data import _bulletin_http as http, nws_precipitation_statement as pns
from src.data.source_product_contracts import ECCC_PUBLIC_SCHEMA, product_contract_document
from src.editorial import nws_rain_story as story
from src.editorial.revisions import approval_is_current, revoke_approval
from src.media import nws_rain_card as card
from src.orchestrator.sources.nws_precipitation_statement import run_nws_precipitation_statement
from src.posting.outbox_outcome import delivery_identity
from tests import live_content_harness as h
from tests.test_rainfall_grid_pipeline import (
    NOW, collect, enabled, grid_world, ordinary_grid_world, send,  # noqa: F401
)

ID = "11111111-1111-4111-8111-111111111111"
OTHER_ID = "22222222-2222-4222-8222-222222222222"
ISSUE = NOW - timedelta(hours=1)
DISPLAY = """...Pine County...
Stone Harbor         14.78 Inch   28.77N/82.56W
Rainford             13.94 Inch   28.78N/82.58W
Alder Hill           13.49 Inch   28.80N/82.59W
"""
CSV = """11/16/2026,0830 AM,FL,Pine,Stone Harbor,,,28.770,-82.560,RAIN,14.78,Inch,COCORAHS,Storm total rainfall,
11/16/2026,0825 AM,FL,Pine,Rainford,,,28.780,-82.580,RAIN,13.94,Inch,CWOP,Storm total rainfall,
11/16/2026,0850 AM,FL,Pine,Alder Hill,,,28.800,-82.590,RAIN,13.49,Inch,HADS,Storm total rainfall,
"""


def metadata(ident=ID, issue=ISSUE):
    return {"id": ident, "@id": f"{http.NWS_PRODUCTS}/{ident}", "issuanceTime": issue.isoformat(),
            "issuingOffice": "KTBW", "wmoCollectiveId": "NOUS42", "productCode": "PNS"}


def statement(*, display=DISPLAY, csv=CSV, ident=ID, issue=ISSUE, subject=None):
    subject = subject or ("...STORM PRECIPITATION REPORTS FROM\n"
                          "7 AM EST NOV 13TH THROUGH 7 AM EST NOV 16TH...")
    text = (f"999\nNOUS42 KTBW {issue:%d%H%M}\nPNSTBW\n\nPublic Information Statement\n"
            f"{subject}\n\n{display}\n**METADATA**\n{csv}\n"
            "Observations are collected from a variety of sources\n")
    return json.dumps({**metadata(ident, issue), "productText": text}).encode()


def parse(payload):
    return pns.parse_statement(payload, product_id=ID, issued_at=ISSUE)


def test_report_retains_three_separate_gauge_clocks_and_scope():
    report = parse(statement())
    assert [g.inches for g in report.gauges] == ["14.78", "13.94", "13.49"]
    assert [g.observed_at[11:16] for g in report.gauges] == ["13:30", "13:25", "13:50"]
    bundle = story.build_bundle(report)
    assert story.body(report) == (
        "A gauge near Stone Harbor, Florida, reported 14.78 inches of rain in the Nov 13–16 storm. "
        "Two nearby gauges reached at least 13 inches, the NWS reports."
    )
    assert story.claims_hold(story.body(report), bundle) is None
    assert story.claims_hold(story.body(report).replace("reported", "smashed a record with"), bundle)
    png, alt = card.render(bundle.to_dict())
    assert png.startswith(b"\x89PNG\r\n\x1a\n") and report.url in alt
    assert all(label in alt for label in ("14.78", "13.94", "13.49", "from zero"))


@pytest.mark.parametrize("case", ["conflict", "weaker_conflict", "single_network", "same_point", "missing_witness",
                                  "newer_row", "separate_county", "wrong_site", "reused_witness", "contradictory_display",
                                  "prewindow", "issue_id", "invalid_window"])
def test_report_rejects_ambiguous_or_weak_evidence(case):
    source = {
        "conflict": lambda: statement(csv=CSV + CSV.splitlines(True)[0].replace("14.78", "14.79")),
        "weaker_conflict": lambda: statement(csv=CSV + CSV.splitlines(True)[0].replace("14.78", "8.11")),
        "single_network": lambda: statement(csv=CSV.replace("CWOP", "HADS").replace("COCORAHS", "HADS")),
        "same_point": lambda: statement(csv=CSV.replace("28.780,-82.580", "28.770,-82.560")),
        "missing_witness": lambda: statement(display=DISPLAY.replace("13.94", "12.01")),
        "newer_row": lambda: statement(csv=CSV.replace("0825 AM", "1201 PM")),
        "separate_county": lambda: statement(csv=CSV.replace("Pine,Rainford", "Fir,Rainford")),
        "contradictory_display": lambda: statement(display=DISPLAY + DISPLAY.splitlines(True)[1].replace("14.78", "8.11")),
        "wrong_site": lambda: statement(csv=CSV.replace("Stone Harbor", "False City")),
        "reused_witness": lambda: statement(
            display=DISPLAY.split("Rainford")[0],
            csv=CSV.replace("13.94", "14.78").replace("13.49", "14.78")
                   .replace("Rainford", "Stone Harbor").replace("Alder Hill", "Stone Harbor")
                   .replace("28.780,-82.580", "28.774,-82.564").replace("28.800,-82.590", "28.766,-82.556"),
        ),
        "prewindow": lambda: statement(csv=CSV.replace("11/16/2026,0830", "11/13/2026,0600")),
        "issue_id": lambda: statement(ident=OTHER_ID),
        "invalid_window": lambda: statement(subject="...STORM PRECIPITATION REPORTS FROM\n7 AM EST NOV 1 THROUGH 7 AM EST NOV 16..."),
    }
    with pytest.raises(pns.StatementHeld):
        parse(source[case]())


def test_fixed_index_skips_known_unrelated_product_and_holds_unqualified_correction(monkeypatch):
    newer = ISSUE + timedelta(minutes=1)
    known = statement(ident=OTHER_ID, issue=newer, subject="...NOAA WEATHER RADIO TRANSMITTER OUTAGE...")
    corrected = statement(ident=OTHER_ID, issue=newer, csv=CSV.replace("14.78", "9.24"))
    requests = []
    response = known

    def fetch(url, **options):
        requests.append((url, options))
        if url == http.NWS_PRODUCTS:
            assert options["params"]["type"] == "PNS" and options["params"]["location"] == "TBW"
            return json.dumps({"@graph": [metadata(), metadata(OTHER_ID, newer)]}).encode()
        return response if url.endswith(OTHER_ID) else statement()

    monkeypatch.setattr(http, "fetch_page", fetch)
    assert pns.fetch_statement(lambda: NOW).product_id == ID
    assert [url for url, _ in requests] == [http.NWS_PRODUCTS, f"{http.NWS_PRODUCTS}/{OTHER_ID}",
                                             f"{http.NWS_PRODUCTS}/{ID}"]
    assert len({opt["deadline"] for _, opt in requests}) == 1
    requests.clear()
    response = corrected
    with pytest.raises(pns.StatementHeld, match="below_editorial_gate"):
        pns.fetch_statement(lambda: NOW)
    assert len(requests) == 2


@pytest.mark.parametrize("case", ["foreign_host", "detail_query", "wrong_issuer", "unknown_filter"])
def test_transport_refuses_requests_outside_fixed_product_scope(case):
    url = http.NWS_PRODUCTS
    params = {"type": "PNS", "location": "TBW", "limit": "4",
              "start": "2026-11-16T00:00:00Z", "end": "2026-11-16T17:00:00Z"}
    if case == "foreign_host":
        url = f"https://invalid.example/products/{ID}"
    elif case == "detail_query":
        url = f"{url}/{ID}?lookup=true"
        params = None
    elif case == "wrong_issuer":
        params["location"] = "OTHER"
    else:
        params["search"] = "unbounded"
    with pytest.raises(http.BulletinReadError, match="response"):
        http._validate(url, "application/geo+json", 16384, params)


def test_display_can_shorten_bearing_but_keeps_locality_and_offset():
    report = parse(statement(display=DISPLAY.replace("Stone Harbor", "1 S Stone Harbor"),
                             csv=CSV.replace("Stone Harbor", "1 SSE Stone Harbor")))
    assert report.gauges[0].locality == "Stone Harbor"


def test_previous_source_inventory_is_byte_compatible():
    earlier = product_contract_document(schema=ECCC_PUBLIC_SCHEMA)
    current = product_contract_document()
    assert earlier["contracts_sha256"] == "c8bc4e1ef5f5262bdddaf630344277cc360dbe98d8f46031ced4c0851e34a08a"
    assert "nws_precipitation_statement" not in json.dumps(earlier)
    assert "nws_precipitation_statement" in json.dumps(current)


@pytest.mark.parametrize("case", ["published", "source_changed", "graphic_missing", "off_during_upload",
                                  "manual", "before_writer", "render_unavailable", "source_changed_after_upload",
                                  "approval_revoked_after_alt", "route_off_during_final_read"])
def test_scheduled_collector_and_image_sender(monkeypatch, ordinary_grid_world, case):  # noqa: F811
    transport, state, _, models, module = ordinary_grid_world
    for key, value in {"THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_PORTFOLIO_SELECTION": "0",
                       "THEHEAT_CONCURRENT_SOURCES": "1" if case == "published" else "0",
                       "THEHEAT_WRITER_SAMPLES": "2", story.FLAG: "1"}.items():
        monkeypatch.setenv(key, value)
    if case == "manual":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setattr(module, "run_nws_precipitation_statement", run_nws_precipitation_statement)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *args: None)
    monkeypatch.setattr(http, "_request_page", http._request_inprocess)
    report = parse(statement())
    bundle = story.build_bundle(report)
    text = story.body(report)
    png, alt = card.render(bundle.to_dict())
    delivery = delivery_identity(text, png, alt)
    models.copies[story.KIND] = text
    source_reads, media_calls = [], []
    current = statement()
    original_send = transport.send

    def send_fixture(adapter, request, **options):
        nonlocal current
        url = urlsplit(request.url)
        if (case == "route_off_during_final_read" and media_calls == ["upload", "metadata"]
                and request.method == "GET" and request.url == f"https://api.github.com/gists/{h.GIST_ID}"):
            monkeypatch.setenv(story.FLAG, "0")
        if url.hostname == "api.weather.gov" and url.path.startswith("/products"):
            assert request.method == "GET"
            if url.path == "/products":
                assert parse_qs(url.query)["location"] == ["TBW"]
                return h._reply(request, 200, json.dumps({"@graph": [metadata()]}).encode(),
                                {"content-type": "application/geo+json"})
            assert not url.query and url.path == f"/products/{ID}"
            source_reads.append(url.path)
            if case == "before_writer" and len(source_reads) >= 2:
                return h._reply(request, 200, statement(display=DISPLAY + "\n"),
                                {"content-type": "application/geo+json"})
            return h._reply(request, 200, current, {"content-type": "application/geo+json"})
        if request.url in ("https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE):
            phase = url.path.rsplit("/", 1)[1]
            media_calls.append(phase)
            row = json.loads(transport.gist["state.json"])["publish_ledger"][bundle.event_id]
            assert row["phase"] == "submitted" and row["delivery_identity"] == delivery
            data = json.loads(request.body)
            if phase == "upload":
                assert data["media_category"] == "tweet_image"
                assert base64.b64decode(data["media"], validate=True) == png
                if case == "off_during_upload":
                    monkeypatch.setenv(story.FLAG, "0")
                if case == "source_changed_after_upload":
                    current = statement(display=DISPLAY.replace("14.78", "14.79"), csv=CSV.replace("14.78", "14.79"))
                return h._reply(request, 200, json.dumps({"data": {"id": "98765", "size": len(png)}}).encode())
            if phase == "metadata":
                assert data == {"id": "98765", "metadata": {"alt_text": {"text": alt}}}
                if case == "approval_revoked_after_alt":
                    stored = json.loads(transport.gist["state.json"])
                    revoke_approval(stored["drafts"][0])
                    transport.gist["state.json"] = json.dumps(stored)
                return h._reply(request, 200, b'{"data":{"id":"98765"}}')
            assert data == {"text": text, "media": {"media_ids": ["98765"]}}
        return original_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", send_fixture)
    if case == "render_unavailable":
        def refuse_graphic(_bundle):
            raise ValueError("invented graphic unavailable")
        monkeypatch.setattr(card, "render", refuse_graphic)
    assert collect(ordinary_grid_world) is state
    if case in {"manual", "before_writer", "render_unavailable"}:
        assert not state["drafts"] and not models.stages() and not media_calls
        assert len(source_reads) == (0 if case == "manual" else 2)
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    [draft] = state["drafts"]
    assert draft["text"] == text and approval_is_current(draft, "auto")
    assert draft["review_context"][card.RECIPE] == card.prepare(bundle.to_dict(), text)
    assert not media_calls
    if case == "graphic_missing":
        draft["review_context"].pop(card.RECIPE)
    if case == "source_changed":
        current = statement(display=DISPLAY.replace("14.78", "14.79"), csv=CSV.replace("14.78", "14.79"))
    send(monkeypatch, ordinary_grid_world)
    row = state.get("publish_ledger", {}).get(bundle.event_id, {})
    if case in {"source_changed", "graphic_missing"}:
        assert not media_calls and not transport.x_posts and draft["status"] == "pending"
    elif case in {"off_during_upload", "source_changed_after_upload", "approval_revoked_after_alt",
                  "route_off_during_final_read"}:
        assert media_calls == (["upload"] if case == "off_during_upload" else ["upload", "metadata"])
        assert not transport.x_posts and draft["status"] == "pending"
        assert row["phase"] == "not_sent" and row["delivery_outcome"]["proof"] == "create_not_attempted"
        if case != "off_during_upload":
            assert len(source_reads) == 6
    else:
        assert media_calls == ["upload", "metadata", "tweets"], (draft.get("post_error"), source_reads, row.get("phase"))
        assert row["phase"] == "confirmed" and row["delivery_identity"] == delivery
        assert draft["status"] == "posted"
        send(monkeypatch, ordinary_grid_world, at=NOW + timedelta(minutes=5))
        assert media_calls == ["upload", "metadata", "tweets"], (draft.get("post_error"), source_reads, row.get("phase"))
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
