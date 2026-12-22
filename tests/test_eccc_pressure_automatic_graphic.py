"""Exercise the observed-pressure image through the ordinary offline X sender."""

import base64
from datetime import timedelta
import json

import pytest
from freezegun import freeze_time

from src.data import _bulletin_http, eccc_daily_records as archive, eccc_pressure_records as pressure
from src.editorial import eccc_pressure_story as story
from src.editorial.revisions import approval_is_current
from src.media import eccc_pressure_card as card
from src.orchestrator.sources import eccc_pressure_records as runner
from src.posting.outbox_outcome import delivery_identity
from tests import live_content_harness as h
from tests.test_eccc_pressure_records import BODY, NOW, REF, ROW, URL, _index
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401


@pytest.mark.parametrize("scenario", [
    "confirmed", "text_bound", "flag_withdrawn_after_alt", "bulletin_changed_after_alt",
    "approval_withdrawn_after_upload", "bulletin_changed_after_upload",
    "tampered_recipe", "renderer_changed", "invalid_chart_before_write",
])
def test_pressure_image_keeps_the_exact_png_and_evidence(
    ordinary_grid_world, monkeypatch, scenario,  # noqa: F811
):
    transport, state, run, models, module = ordinary_grid_world
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_PORTFOLIO_SELECTION": "0",
        "THEHEAT_CONCURRENT_SOURCES": "0", "THEHEAT_OBSERVED_WEATHER_ONLY": "1",
        "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1", story.FLAG: "1", story.AUTO_FLAG: "1",
        card.FLAG: "0" if scenario == "text_bound" else "1",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *_args: None)
    monkeypatch.setattr(module, "run_eccc_pressure_records", runner.run_eccc_pressure_records)
    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)
    bundle = story.build_bundle(pressure.parse_bulletin(BODY, REF, now=NOW))
    text = story.expected_text(bundle)
    png, alt = card.render(bundle.to_dict())
    assert "945.2 hPa on 15 Dec 2026" in alt and "951.8 hPa record on 4 Dec 1998" in alt
    assert "6.6 hPa below" in alt and "on land in Newfoundland and Labrador" in alt
    assert "preliminary 16 Dec 2026 bulletin at 16:30 UTC" in alt and alt.endswith(URL)
    identity = delivery_identity(text, png, alt)
    models.copies[story.KIND] = text
    original_send = transport.send
    media_id = "98765"
    calls = []
    payload = BODY

    def official_source_and_sender(adapter, request, **options):
        nonlocal payload
        if request.url.startswith(archive.INDEX_URL + "?"):
            return h._reply(request, 200, _index(ROW), {"content-type": "application/geo+json"})
        if request.url == URL:
            return h._reply(request, 200, payload, {"content-type": "text/plain"})
        if request.url in ("https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE):
            stage = request.url.rsplit("/", 1)[1]
            calls.append(stage)
            body = json.loads(request.body)
            persisted = json.loads(transport.gist["state.json"])
            saved = persisted["publish_ledger"][bundle.event_id]
            assert saved["phase"] == "submitted" and saved["text"] == text
            if scenario == "text_bound":
                assert stage == "tweets" and body == {"text": text}
            else:
                assert saved["delivery_identity"] == identity
                if stage == "upload":
                    assert body["media_category"] == "tweet_image"
                    assert base64.b64decode(body["media"], validate=True) == png
                    if scenario == "approval_withdrawn_after_upload":
                        persisted["drafts"][0].pop("approval_binding")
                        transport.gist["state.json"] = json.dumps(persisted)
                    if scenario == "bulletin_changed_after_upload":
                        payload = BODY.replace(b"945.2 MB", b"945.3 MB")
                    return h._reply(request, 200, json.dumps({"data": {"id": media_id, "size": len(png)}}).encode())
                if stage == "metadata":
                    assert body == {"id": media_id, "metadata": {"alt_text": {"text": alt}}}
                    if scenario == "flag_withdrawn_after_alt":
                        monkeypatch.setenv(card.FLAG, "0")
                    if scenario == "bulletin_changed_after_alt":
                        payload = BODY.replace(b"945.2 MB", b"945.3 MB")
                    return h._reply(request, 200, json.dumps({"data": {"id": media_id}}).encode())
                assert body == {"text": text, "media": {"media_ids": [media_id]}}
        return original_send(adapter, request, **options)

    def invalid_chart(_bundle):
        raise ValueError("invented invalid layout")

    monkeypatch.setattr(transport, "send", official_source_and_sender)
    if scenario == "invalid_chart_before_write":
        monkeypatch.setattr(card, "render", invalid_chart)
    run["started_at"] = NOW.isoformat()
    with freeze_time(NOW, tick=True):
        assert module.run_alerts(state, run) is state
    assert not calls
    if scenario == "invalid_chart_before_write":
        assert not models.stages() and not state["drafts"]
        assert "eccc_pressure_graphic_unavailable" in str(state["suppressions"])
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    [draft] = state["drafts"]
    assert approval_is_current(draft, "auto")
    if scenario == "text_bound":
        assert not card.has_recipe(draft)
        monkeypatch.setenv(card.FLAG, "1")
    else:
        retained = draft["review_context"]["two_bot"]["bundle"]
        assert draft["review_context"][card.RECIPE] == card.prepare(retained, text)
    if scenario == "tampered_recipe":
        draft["review_context"][card.RECIPE]["alt_text_sha256"] = "0" * 64
        assert not approval_is_current(draft, "auto")
    if scenario == "renderer_changed":
        monkeypatch.setattr(card, "render", lambda _bundle: (png + b"x", alt))

    due = NOW + timedelta(minutes=3)
    send(monkeypatch, ordinary_grid_world, at=due)
    if scenario in ("confirmed", "text_bound"):
        assert calls == (["upload", "metadata", "tweets"] if scenario == "confirmed" else ["tweets"])
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
        assert transport.x_posts == [text] and draft["status"] == "posted"
        send(monkeypatch, ordinary_grid_world, at=due + timedelta(minutes=1))
        assert transport.x_posts == [text]
    elif scenario.endswith(("_after_upload", "_after_alt")):
        row = state["publish_ledger"][draft["event_id"]]
        expected = ["upload"] if scenario.endswith("_after_upload") else ["upload", "metadata"]
        assert calls == expected and not transport.x_posts and draft["status"] == "pending"
        assert row["phase"] == "not_sent"
        assert row["delivery_outcome"]["proof"] == "create_not_attempted"
        assert row["delivery_outcome"]["media_state"] == "uploaded_unattached"
    else:
        assert not calls and not transport.x_posts and draft["status"] == "pending"
