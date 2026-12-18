"""Produce the IMERG card and prove its exact X wire receipt using invented data."""

import base64
from copy import deepcopy
from datetime import timedelta
from io import BytesIO
import json

from freezegun import freeze_time
from PIL import Image
import pytest

from src.data import rainfall_grid
from src.editorial.revisions import approval_is_current
from src.media import imerg_grid_card as card
from src.posting.outbox_outcome import delivery_identity
from tests import live_content_harness as h
from tests.test_rainfall_grid_context import BODY, NEIGHBORS, SEPARATE_CLUSTER, discover
from tests.test_rainfall_grid_pipeline import (
    COPY, NOW, collect, enabled, grid_world, nasa_frame, ordinary_grid_world, send, verified_sentinel,  # noqa: F401
)

UPLOAD = "https://api.x.com/2/media/upload"
DESCRIPTION = "https://api.x.com/2/media/metadata"
MEDIA_ID = "98765"


def fixture_bundle():
    [evidence] = discover(nasa_frame(neighbors=NEIGHBORS))
    return rainfall_grid.build_bundle(evidence, now=NOW).to_dict()


def test_map_uses_the_nasa_day_selected_readings_and_north_up_grid():
    bundle = fixture_bundle()
    png, alt = card.render(bundle, now=NOW)
    assert card.render(deepcopy(bundle), now=NOW) == (png, alt)
    assert "15 Nov 2026 UTC" in alt and "water-equivalent" in alt
    assert "190.5 mm" in alt and "west cell 161.2 mm" in alt and "south cell 150 mm" in alt
    assert rainfall_grid.SOURCE_URL in alt
    image = Image.open(BytesIO(png))
    assert image.size == (1200, 1500)
    # Relative to the center, west is left and south is down.
    assert image.getpixel((290, 760)) == (119, 211, 231)
    assert image.getpixel((510, 966)) == (119, 211, 231)
    assert image.getpixel((510, 558)) == (16, 27, 43)
    assert image.getpixel((720, 770)) == (16, 27, 43)
    with pytest.raises(rainfall_grid.GridHeld, match="window_expired"):
        card.render(bundle, now=NOW + timedelta(days=2))


@pytest.mark.parametrize("scenario", ["confirmed", "context_below_peak", "sentinel_sender", "flag_off", "one_cell", "withdrawn", "source_changed",
                                      "recipe_changed", "renderer_changed", "render_unavailable", "withdrawn_during_description",
                                      "approval_revoked_in_store", "text_edited_during_description",
                                      "source_changed_during_description", "source_expires_during_description"])
def test_ordinary_imerg_image_follows_the_existing_approved_post_path(monkeypatch, ordinary_grid_world, scenario):  # noqa: F811
    transport, state, _, models, _ = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv(card.FLAG, "0" if scenario == "flag_off" else "1")
    transport.payload = nasa_frame() if scenario == "one_cell" else nasa_frame(neighbors=NEIGHBORS)
    text = COPY + "\n" + rainfall_grid.SOURCE_URL if scenario == "one_cell" else BODY + "\n" + rainfall_grid.SOURCE_URL
    models.copies[rainfall_grid.KIND] = COPY if scenario == "one_cell" else BODY

    if scenario == "context_below_peak":
        transport.payload = nasa_frame(amount=260, neighbors=SEPARATE_CLUSTER)
        [evidence] = discover(transport.payload)
        bundle = rainfall_grid.build_bundle(evidence, now=NOW).to_dict()
    else:
        bundle = fixture_bundle()
    png, alt = card.render(bundle, now=NOW)
    expected = delivery_identity(text, png, alt)
    phases = []
    original_send = transport.send

    def route(adapter, request, **options):
        if request.method == "POST" and request.url in {UPLOAD, DESCRIPTION, h.X_CREATE}:
            phase = request.url.rsplit("/", 1)[1]
            phases.append(phase)
            body = json.loads(request.body)
            if scenario in {"flag_off", "one_cell"}:
                assert phase == "tweets" and body == {"text": text}
            else:
                ledger = json.loads(transport.gist["state.json"])["publish_ledger"][bundle["event_id"]]
                assert ledger["phase"] == "submitted" and ledger["delivery_identity"] == expected
                if phase == "upload":
                    assert body["media_category"] == "tweet_image"
                    assert base64.b64decode(body["media"], validate=True) == png
                    return h._reply(request, 200, json.dumps({"data": {"id": MEDIA_ID, "size": len(png)}}).encode())
                if phase == "metadata":
                    assert body == {"id": MEDIA_ID, "metadata": {"alt_text": {"text": alt}}}
                    if scenario == "withdrawn_during_description":
                        monkeypatch.setenv(card.FLAG, "0")
                    elif scenario == "approval_revoked_in_store":
                        stored = json.loads(transport.gist["state.json"])
                        stored["drafts"][0].pop("approval_binding")
                        transport.gist["state.json"] = json.dumps(stored)
                    elif scenario == "text_edited_during_description":
                        state["drafts"][0]["text"] += " Edited after approval."
                    elif scenario == "source_changed_during_description":
                        transport.payload = nasa_frame(neighbors=((-1, 0, 162.25, 48), NEIGHBORS[1]))
                    elif scenario == "source_expires_during_description":
                        monkeypatch.setattr("src.orchestrator.posting._utc_now", lambda: NOW + timedelta(days=2))
                    return h._reply(request, 200, json.dumps({"data": {"id": MEDIA_ID}}).encode())
                assert body == {"text": text, "media": {"media_ids": [MEDIA_ID]}}
        return original_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", route)
    if scenario == "render_unavailable":
        def unavailable(*args, **kwargs):
            raise OSError("invented local renderer unavailable")

        monkeypatch.setattr(card, "render", unavailable)

    assert collect(ordinary_grid_world) is state
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    assert phases == [] and len(transport.nasa_calls) == 3
    [draft] = state["drafts"]
    assert draft["text"] == text and draft["review_binding"]["kind"] == "model"
    if scenario == "render_unavailable":
        assert draft["automatic_source_hold"] == "imerg_graphic_unavailable"
        assert "auto_approve_at" not in draft and not card.has_recipe(draft)
        send(monkeypatch, ordinary_grid_world)
        assert not phases
        return

    assert approval_is_current(draft, "auto")
    if scenario not in {"flag_off", "one_cell"}:
        assert draft["review_context"][card.RECIPE] == card.prepare(bundle, text, now=NOW)
    else:
        assert not card.has_recipe(draft)
    if scenario == "flag_off":
        # A saved text-only report never acquires an image at the sender.
        monkeypatch.setenv(card.FLAG, "1")
    if scenario == "sentinel_sender":
        verified_sentinel(monkeypatch)
        assert not card.admission_enabled()
    if scenario == "withdrawn":
        monkeypatch.setenv(card.FLAG, "0")
    if scenario == "source_changed":
        transport.payload = nasa_frame(neighbors=((-1, 0, 162.25, 48), NEIGHBORS[1]))
    if scenario == "recipe_changed":
        draft["review_context"][card.RECIPE]["png_sha256"] = "0" * 64
        assert not approval_is_current(draft, "auto")
    if scenario == "renderer_changed":
        monkeypatch.setattr(card, "render", lambda *_a, **_kw: (png + b"changed", alt))
    send(monkeypatch, ordinary_grid_world)
    record = state.get("publish_ledger", {}).get(draft["event_id"], {})
    image_sent = scenario in {"confirmed", "context_below_peak", "sentinel_sender"}
    if image_sent or scenario in {"flag_off", "one_cell"}:
        assert transport.x_posts == [text] and record["phase"] == "confirmed"
        assert len(transport.nasa_calls) == (6 if image_sent else 5)
        if image_sent:
            assert phases == ["upload", "metadata", "tweets"]
            assert record["delivery_identity"] == expected
        else:
            assert phases == ["tweets"]
        send(monkeypatch, ordinary_grid_world, at=NOW + timedelta(minutes=3))
        assert transport.x_posts == [text]
    elif scenario in {"withdrawn_during_description", "approval_revoked_in_store", "text_edited_during_description",
                      "source_changed_during_description", "source_expires_during_description"}:
        assert phases == ["upload", "metadata"] and not transport.x_posts
        assert record["phase"] == "not_sent"
        assert record["delivery_outcome"]["media_state"] == "uploaded_unattached"
    else:
        assert not phases and not transport.x_posts and draft["status"] == "pending"
        assert record.get("phase") in (None, "not_sent")


def test_graphic_recipe_refuses_an_unrelated_or_relabelled_bundle():
    from src.media import scheduled_card

    bundle = fixture_bundle()
    with freeze_time(NOW):
        recipe = card.prepare(bundle, BODY + "\n" + rainfall_grid.SOURCE_URL)
        with pytest.raises(ValueError, match="identity_conflict"):
            scheduled_card.select({"review_context": {card.RECIPE: recipe, "eccc_automatic_graphic": {}}})
        with pytest.raises(ValueError, match="copy_changed"):
            card.prepare(bundle, "Misleading regional total.")
        bundle["country"] = "AQ"
        with pytest.raises(rainfall_grid.GridHeld, match="bundle_changed"):
            card.render(bundle)
