"""Ordinary ECCC image delivery through the existing OAuth1 wire, wholly offline."""

import base64
import json

import pytest

from src.data import eccc_daily_records
from src.editorial import eccc_area_story as story
from src.editorial.revisions import approval_is_current, draft_identity
from src.media import eccc_area_card as card
from src.posting.outbox_outcome import delivery_identity
from tests import live_content_harness as h
from tests.test_eccc_daily_records import public_page
from tests.test_rainfall_grid_pipeline import (
    NOW, _eccc_case, collect, enabled, grid_world, ordinary_grid_world, send,
)


@pytest.mark.parametrize("scenario", ("confirmed", "flag_off", "tampered", "render_changed", "upload_refused",
                                      "create_lost", "old_text", "disabled_after_intent", "source_changed",
                                      "disabled_during_upload", "disabled_during_alt",
                                      "source_changed_during_alt", "policy_denied_during_alt"))
def test_scheduled_image_keeps_exact_recipe_and_uses_real_sender(
    monkeypatch, ordinary_grid_world, scenario,  # noqa: F811 — imported pytest fixture
):
    from src.data import _bulletin_http
    from src.orchestrator.sources.eccc_daily_records import run_eccc_daily_records

    transport, state, _, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "0")
    monkeypatch.setenv(story.FLAG, "1")
    monkeypatch.setenv(card.FLAG, "0" if scenario == "old_text" else "1")
    monkeypatch.setattr(module, "run_eccc_daily_records", run_eccc_daily_records)
    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)
    _, _, payload = _eccc_case(NOW)
    bundle = story.build_bundle(eccc_daily_records.parse_public_summary(public_page(payload), now=NOW))
    text = story.expected_body(bundle)
    png, alt = card.render(bundle.to_dict())
    assert eccc_daily_records.ECCC_SUMMARY_URL in text and eccc_daily_records.ECCC_SUMMARY_URL in alt
    delivery = delivery_identity(text, png, alt)
    models.copies[story.KIND] = text
    calls = []
    media_id = "98765"
    nasa_send = transport.send

    def send_sources(adapter, request, **options):
        nonlocal payload
        if request.url == eccc_daily_records.ECCC_SUMMARY_URL:
            return h._reply(request, 200, public_page(payload), {"content-type": "text/html"})
        if request.url in ("https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE):
            assert request.method == "POST"
            phase = request.url.rsplit("/", 1)[1]
            calls.append(phase)
            current_gist = json.loads(transport.gist["state.json"])
            row = current_gist["publish_ledger"][bundle.event_id]
            assert row["phase"] == "submitted" and row["text"] == text
            body = json.loads(request.body)
            if scenario == "old_text":
                assert body == {"text": text} and phase not in ("upload", "metadata")
            else:
                assert row["delivery_identity"] == delivery
                if phase == "upload":
                    assert body["media_category"] == "tweet_image"
                    assert base64.b64decode(body["media"], validate=True) == png
                    if scenario == "disabled_during_upload":
                        monkeypatch.setenv(story.FLAG, "0")
                    return h._reply(request, 403, b'{}') if scenario == "upload_refused" else h._reply(
                        request, 200, json.dumps({"data": {"id": media_id, "size": len(png)}}).encode(),
                    )
                if phase == "metadata":
                    assert body == {"id": media_id, "metadata": {"alt_text": {"text": alt}}}
                    if scenario == "disabled_during_alt":
                        monkeypatch.setenv(card.FLAG, "0")
                    if scenario == "source_changed_during_alt":
                        payload = payload.replace(b"10.1", b"10.2")
                    if scenario == "policy_denied_during_alt":
                        current_gist["drafts"][0]["approval_policy"]["can_auto_approve"] = False
                        transport.gist["state.json"] = json.dumps(current_gist)
                    return h._reply(request, 200, json.dumps({"data": {"id": media_id}}).encode())
                assert body == {"text": text, "media": {"media_ids": [media_id]}}
        return nasa_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", send_sources)
    assert collect(ordinary_grid_world) is state
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    assert not calls
    [draft] = state["drafts"]
    assert approval_is_current(draft, "auto")
    assert draft["review_binding"]["kind"] == "model"
    assert "media_attachment" not in draft  # Existing operator media remains a separate authority.
    if scenario == "old_text":
        assert not card.has_recipe(draft)
        monkeypatch.setenv(card.FLAG, "1")
    else:
        context = draft["review_context"]
        assert context[card.RECIPE] == card.prepare(context["two_bot"]["bundle"], text)
    if scenario == "flag_off":
        monkeypatch.setenv(card.FLAG, "0")
    if scenario == "tampered":
        before = draft_identity(draft)
        draft["review_context"][card.RECIPE]["png_sha256"] = "0" * 64
        assert draft_identity(draft) != before and not approval_is_current(draft, "auto")
    if scenario == "render_changed":
        monkeypatch.setattr(card, "render", lambda _bundle: (png + b"invalid revision", alt))
    if scenario == "create_lost":
        transport.x_failure = "create_lost"
    if scenario == "disabled_after_intent":
        original_write = __import__("src.state", fromlist=["write_state"]).write_state

        def stop_after_intent(saved_state, **options):
            wrote = original_write(saved_state, **options)
            row = saved_state["publish_ledger"].get(bundle.event_id, {})
            if row.get("phase") == "submitted":
                assert row["delivery_identity"] == delivery and wrote
                monkeypatch.setenv(card.FLAG, "0")
            return wrote

        monkeypatch.setattr("src.state.write_state", stop_after_intent)

    if scenario == "source_changed":
        payload = payload.replace(b"10.1", b"10.2")
    send(monkeypatch, ordinary_grid_world)
    row = state.get("publish_ledger", {}).get(bundle.event_id, {})
    if scenario in ("flag_off", "tampered", "render_changed", "disabled_after_intent", "source_changed"):
        assert not calls and draft["status"] == "pending"
        assert row.get("phase") in (None, "not_sent")
        if scenario == "disabled_after_intent":
            assert row["phase"] == "not_sent"
        if scenario == "source_changed":
            assert "eccc_source_changed" in draft["post_error"]
        return
    if scenario in ("disabled_during_upload", "disabled_during_alt", "source_changed_during_alt", "policy_denied_during_alt"):
        assert calls == (["upload"] if scenario == "disabled_during_upload" else ["upload", "metadata"])
        assert not transport.x_posts and draft["status"] == "pending" and not approval_is_current(draft, "auto")
        assert row["phase"] == "not_sent"
        assert row["delivery_outcome"]["proof"] == "create_not_attempted"
        assert row["delivery_outcome"]["media_state"] == "uploaded_unattached"
        from src.posting.outbox_outcome import retry_permitted
        assert retry_permitted(row)
        conflicting = {**row, "delivery_outcome": {**row["delivery_outcome"], "media_state": "uploaded"}}
        assert not retry_permitted(conflicting)
        return
    if scenario == "upload_refused":
        assert calls == ["upload"] and not transport.x_posts
        assert row["phase"] == "not_sent" and row["delivery_outcome"]["media_state"] == "upload_rejected"
        return
    if scenario == "create_lost":
        assert calls == ["upload", "metadata", "tweets"] and row["phase"] == "unknown"
    else:
        assert calls == (["tweets"] if scenario == "old_text" else ["upload", "metadata", "tweets"])
        assert row["phase"] == "confirmed"
        if scenario == "confirmed":
            assert row["delivery_outcome"]["media_state"] == "uploaded"
            assert row["delivery_identity"] == delivery
    observed = calls.copy()
    send(monkeypatch, ordinary_grid_world, at=NOW.replace(minute=5))
    assert calls == observed
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
