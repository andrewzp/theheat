"""Scheduled cyclone image uses the same observation as the text and X intent."""

import base64
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from io import BytesIO
import json

from freezegun import freeze_time
from PIL import Image
import pytest

from src.data import _bulletin_http, cyclone_rarity, jtwc
from src.editorial import jtwc_position_story as story
from src.editorial.revisions import approval_is_current
from src.media import jtwc_position_card as card
from src.orchestrator.cyclones import _process_cyclone_source
from src.posting.outbox_outcome import delivery_identity
from tests import live_content_harness as h
from tests.test_cyclone_south_pacific_rarity import NOW, PRODUCT, WARNING, advisory
from tests.test_jtwc_position_automatic import _FEED
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401


@pytest.mark.parametrize("month", [1, 2, 3, 4, 12])
def test_chart_contains_each_admitted_months_comparison_and_analysis_time(month):
    year_code = 27 if month == 12 else 26
    product = PRODUCT.replace("27web", f"{year_code}web")
    clock = datetime(2026, month, 22, 22, tzinfo=UTC)
    remarks = f"22{story._MONTHS[month - 1][:3].upper()}26"
    signal = advisory(WARNING.replace("22DEC26", remarks), url=product, rss=format_datetime(clock))
    observed = cyclone_rarity.assess(signal, now=clock)
    compare = observed.comparison
    png, alt = card.render(story.build_bundle(observed).to_dict())
    assert len(png) > 0 and f"{compare.eastern_count} of {compare.storm_count} centers" in alt
    assert f"22 {story._MONTHS[month - 1][:3]} 2026 at 18:00 UTC" in alt
    assert f"easternmost {story._MONTHS[month - 1]} center" in alt


@pytest.mark.parametrize("scenario", [
    "confirmed", "text_bound", "source_after_upload", "approval_after_upload", "source_after_metadata",
    "flag_after_metadata", "wrong_recipe", "changed_renderer", "invalid_chart_before_writer",
])
def test_position_chart_stays_bound_through_ordinary_x_sender(ordinary_grid_world, monkeypatch, scenario):  # noqa: F811
    transport, state, run, models, module = ordinary_grid_world
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_PORTFOLIO_SELECTION": "0",
        "THEHEAT_CONCURRENT_SOURCES": "0", "THEHEAT_OBSERVED_WEATHER_ONLY": "1",
        "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1", story.FLAG: "1",
        card.FLAG: "0" if scenario == "text_bound" else "1",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *_args: None)
    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)

    def only_jtwc(*args, source_key, **kwargs):
        if source_key == "jtwc":
            return _process_cyclone_source(*args, source_key=source_key, **kwargs)
        return None

    monkeypatch.setattr(module, "_process_cyclone_source", only_jtwc)
    bundle = story.build_bundle(cyclone_rarity.assess(advisory(), now=NOW))
    text = story.expected_text(bundle)
    png, alt = card.render(bundle.to_dict())
    with Image.open(BytesIO(png)) as rendered:
        assert rendered.size == (1200, 1500) and rendered.mode == "RGB"
    assert "11.6 degrees south, 148 degrees west" in alt and "22 Dec 2026 at 18:00 UTC" in alt
    assert "55 knots" in alt and "60 nautical miles" in alt and "3 of 49" in alt
    assert "east of 150 degrees west" in alt and "1980 to 2025" in alt and PRODUCT in alt
    assert "five-degree longitude bin" in alt
    identity = delivery_identity(text, png, alt)
    models.copies[story.KIND] = text
    original_send = transport.send
    media_id = "98765"
    calls = []
    source_present = True
    bulletin = WARNING

    def official_source_and_sender(adapter, request, **options):
        nonlocal source_present, bulletin
        if request.url == jtwc.JTWC_RSS_URL:
            document = _FEED if source_present else "<rss><channel></channel></rss>"
            return h._reply(request, 200, document.encode(), {"content-type": "application/rss+xml"})
        if request.url == PRODUCT:
            return h._reply(request, 200, bulletin.encode(), {"content-type": "text/plain"})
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
                    if scenario == "source_after_upload":
                        bulletin = WARNING.replace("055 KT", "050 KT")
                    if scenario == "approval_after_upload":
                        persisted["drafts"][0].pop("approval_binding")
                        transport.gist["state.json"] = json.dumps(persisted)
                    return h._reply(request, 200, json.dumps({"data": {"id": media_id, "size": len(png)}}).encode())
                if stage == "metadata":
                    assert body == {"id": media_id, "metadata": {"alt_text": {"text": alt}}}
                    if scenario == "source_after_metadata":
                        source_present = False
                    if scenario == "flag_after_metadata":
                        monkeypatch.setenv(card.FLAG, "0")
                    return h._reply(request, 200, json.dumps({"data": {"id": media_id}}).encode())
                assert body == {"text": text, "media": {"media_ids": [media_id]}}
        return original_send(adapter, request, **options)

    def invalid_chart(_bundle):
        raise ValueError("invented invalid chart")

    monkeypatch.setattr(transport, "send", official_source_and_sender)
    if scenario == "invalid_chart_before_writer":
        monkeypatch.setattr(card, "render", invalid_chart)
    run["started_at"] = NOW.isoformat()
    with freeze_time(NOW, tick=True):
        module.run_alerts(state, run)
    assert not calls
    if scenario == "invalid_chart_before_writer":
        assert not models.stages() and not state["drafts"]
        assert "jtwc_graphic_unavailable" in str(state["suppressions"])
        return

    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    [draft] = state["drafts"]
    assert approval_is_current(draft, "auto")
    if scenario == "text_bound":
        assert not card.has_recipe(draft)
        monkeypatch.setenv(card.FLAG, "1")
    else:
        assert draft["review_context"][card.RECIPE] == card.prepare(bundle.to_dict(), text)
    if scenario == "wrong_recipe":
        draft["review_context"][card.RECIPE]["alt_sha256"] = "0" * 64
        assert not approval_is_current(draft, "auto")
    if scenario == "changed_renderer":
        monkeypatch.setattr(card, "render", lambda _bundle: (png, alt + " Revised."))

    due = NOW + timedelta(minutes=3)
    send(monkeypatch, ordinary_grid_world, at=due)
    if scenario in {"confirmed", "text_bound"}:
        expected = ["upload", "metadata", "tweets"] if scenario == "confirmed" else ["tweets"]
        assert calls == expected and transport.x_posts == [text] and draft["status"] == "posted"
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
        send(monkeypatch, ordinary_grid_world, at=due + timedelta(minutes=1))
        assert calls == expected and transport.x_posts == [text]
    elif scenario.endswith(("_after_upload", "_after_metadata")):
        expected = ["upload"] if scenario.endswith("_after_upload") else ["upload", "metadata"]
        assert calls == expected and not transport.x_posts and draft["status"] == "pending"
        receipt = state["publish_ledger"][draft["event_id"]]
        assert receipt["phase"] == "not_sent"
        assert receipt["delivery_outcome"]["proof"] == "create_not_attempted"
        assert receipt["delivery_outcome"]["media_state"] == "uploaded_unattached"
    else:
        assert not calls and not transport.x_posts and draft["status"] == "pending"
