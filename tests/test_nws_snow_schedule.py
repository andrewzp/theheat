"""Invented NWS reports through ordinary collection, required checks, and chart delivery."""

import base64
from datetime import timedelta
import json
from urllib.parse import urlsplit

from freezegun import freeze_time
import pytest

from src.data import _bulletin_http as http, nws_completed_snow as snow
from src.editorial import nws_snow_story as story
from src.editorial.revisions import approval_is_current, revoke_approval
from src.media import nws_snow_card as card
from src.orchestrator.sources.nws_snow_records import run_nws_snow_records
from src.posting.outbox_outcome import delivery_identity
from tests import live_content_harness as h
from tests.test_nws_completed_snow import BODY, PRESENT, URL, source
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401


@pytest.mark.parametrize("case", [
    "published", "default_off", "manual", "changed_before_writer", "changed_before_sender",
    "changed_during_upload", "revoked_after_alt", "disabled_during_upload", "missing_graphic",
])
def test_scheduled_report_uses_one_writer_and_sends_bound_image(monkeypatch, ordinary_grid_world, case):  # noqa: F811
    transport, state, run, models, module = ordinary_grid_world
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_PORTFOLIO_SELECTION": "0",
        "THEHEAT_CONCURRENT_SOURCES": "1" if case == "published" else "0",
        "THEHEAT_WRITER_SAMPLES": "2",
    }.items():
        monkeypatch.setenv(key, value)
    if case != "default_off":
        monkeypatch.setenv(story.FLAG, "1")
    else:
        monkeypatch.delenv(story.FLAG, raising=False)
    if case == "manual":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setattr(module, "run_nws_snow_records", run_nws_snow_records)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *args: None)
    monkeypatch.setattr(http, "_request_page", http._request_inprocess)
    run["started_at"] = PRESENT.isoformat()

    product, index = source()
    record = snow.qualify(product, index, now=PRESENT)
    bundle = story.build_bundle(record)
    text = story.body(record)
    png, alt = card.render(bundle.to_dict())
    assert "2.3 inches" in alt and record.source_url in alt
    assert story.claims_hold(text.replace("3.9 inches", "4 inches"), bundle)
    delivery = delivery_identity(text, png, alt)
    models.copies[story.KIND] = text
    revised, _ = source(BODY.replace("6.2 R", "6.5 R"))
    calls, media_calls = [], []
    real_send = transport.send

    def send_fixture(adapter, request, **options):
        nonlocal product
        if request.url == http.NWS_SEATTLE_DAILY_INDEX:
            calls.append("index")
            return h._reply(request, 200, index, {"content-type": "application/ld+json"})
        if request.url == URL:
            calls.append("report")
            if case == "changed_before_writer" and calls.count("report") > 1:
                product = revised
            return h._reply(request, 200, product, {"content-type": "application/ld+json"})
        if request.url in {"https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE}:
            phase = urlsplit(request.url).path.rsplit("/", 1)[1]
            media_calls.append(phase)
            retained = json.loads(transport.gist["state.json"])
            submitted = retained["publish_ledger"][bundle.event_id]
            assert submitted["phase"] == "submitted" and submitted["delivery_identity"] == delivery
            payload = json.loads(request.body)
            if phase == "upload":
                assert base64.b64decode(payload["media"], validate=True) == png
                if case == "changed_during_upload":
                    product = revised
                if case == "disabled_during_upload":
                    monkeypatch.setenv(story.FLAG, "0")
                return h._reply(request, 200, json.dumps({"data": {"id": "98765", "size": len(png)}}).encode())
            if phase == "metadata":
                assert payload == {"id": "98765", "metadata": {"alt_text": {"text": alt}}}
                if case == "revoked_after_alt":
                    revoke_approval(retained["drafts"][0])
                    transport.gist["state.json"] = json.dumps(retained)
                return h._reply(request, 200, b'{"data":{"id":"98765"}}')
            assert payload == {"text": text, "media": {"media_ids": ["98765"]}}
        return real_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", send_fixture)
    with freeze_time(PRESENT, tick=True):
        assert module.run_alerts(state, run) is state
    if case in {"default_off", "manual", "changed_before_writer"}:
        assert not state["drafts"] and not models.stages() and not media_calls
        assert calls == (["index", "report"] * 2 if case == "changed_before_writer" else [])
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    [draft] = state["drafts"]
    assert draft["text"] == text and approval_is_current(draft, "auto")
    assert draft["review_context"][card.RECIPE] == card.prepare(bundle.to_dict(), text)
    if case == "changed_before_sender":
        product = revised
    if case == "missing_graphic":
        draft["review_context"].pop(card.RECIPE)
    send(monkeypatch, ordinary_grid_world, at=PRESENT + timedelta(minutes=2))
    row = state.get("publish_ledger", {}).get(bundle.event_id, {})
    if case == "published":
        assert media_calls == ["upload", "metadata", "tweets"], draft.get("post_error")
        assert row["phase"] == "confirmed" and draft["status"] == "posted"
        send(monkeypatch, ordinary_grid_world, at=PRESENT + timedelta(minutes=5))
        assert media_calls == ["upload", "metadata", "tweets"]
    else:
        assert not transport.x_posts and draft["status"] == "pending"
        if case in {"changed_during_upload", "revoked_after_alt", "disabled_during_upload"}:
            assert row["phase"] == "not_sent" and row["delivery_outcome"]["proof"] == "create_not_attempted"
            assert media_calls == (["upload"] if case == "disabled_during_upload" else ["upload", "metadata"])
        else:
            assert not media_calls
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]


def test_source_contract_preserves_the_released_inventory():
    from hashlib import sha256

    from src.data.source_product_contracts import JMA_SNOW_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, product_contract_document

    previous = product_contract_document(schema=JMA_SNOW_CONTRACT_SCHEMA)
    serial = json.dumps(previous, sort_keys=True, separators=(",", ":")).encode()
    assert sha256(serial).hexdigest() == "53806573565e0087510c4e4652d681829d2f9cd51222108a176a66b778b43efb"
    current = product_contract_document(schema=NWS_SNOW_CONTRACT_SCHEMA)
    assert [row for row in current["adapters"] if row["source_id"] != story.SOURCE] == previous["adapters"]
    assert [row for row in current["products"] if row["source_id"] != story.SOURCE] == previous["products"]
    [new] = [row for row in current["products"] if row["source_id"] == story.SOURCE]
    assert new["data_kind"] == "official_event_report" and not new["claim_permission_granted"]
