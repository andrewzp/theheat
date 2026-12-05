"""One actual Gist native recipe and manual image sender with invented transports."""
from copy import deepcopy
from datetime import datetime, timedelta
from hashlib import sha256

from freezegun import freeze_time
import pytest

from src.dashboard_preview.delivered_renderer import _profiles, matches_delivered_descriptor
from src.data import c3s_daily_record as daily
from src.editorial import revisions
from src.media import c3s_daily_graphic_adapter as c3s, gist_hazard_media, gist_media
from src.media.gist_hazard_media import C3S_DAILY
from src.orchestrator import posting
from tests.gist_hazard_helpers import CLOCKS, family_bundle, saved_state
from tests.test_gist_temperature_posting import fake_transport as fake_transport

NOW = datetime.fromisoformat(CLOCKS["c3s"][0])


def prepare(monkeypatch):
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    state = saved_state("c3s")
    draft = state["drafts"][0]
    bundle = draft["review_context"]["two_bot"]["bundle"]
    graphic = gist_media.prepare_media(bundle)
    return state, draft, graphic, bundle


def test_native_chart_uses_same_periods_for_bar_labels_and_alt(monkeypatch):
    _, draft, graphic, bundle = prepare(monkeypatch)
    assert graphic["kind"] == C3S_DAILY
    assert graphic["png"] == gist_media.prepare_media(bundle)["png"]
    assert "4 days, Nov 27–30, 2026" in graphic["delivery_text"]
    assert "2 days, Nov 22–23, 2026" in graphic["delivery_text"]
    assert "2°C" in graphic["delivery_text"] and "1850–1900" in graphic["delivery_text"]
    assert "Copernicus" in graphic["delivery_text"]
    assert "TheHeat calculated both streaks" in graphic["delivery_text"]
    assert "https://creativecommons.org/licenses/by/4.0/" in graphic["delivery_text"]
    revisions.invalidate_media_attachment(draft, graphic["descriptor"], at=CLOCKS["c3s"][0])
    assert gist_media.media_for_draft(draft, now=NOW) == (graphic["png"], graphic["delivery_text"])
    forged = deepcopy(draft)
    forged["text"] = draft["text"].replace("4 straight", "7 straight")
    with pytest.raises(ValueError, match="caption"):
        gist_media.media_for_draft(forged, now=NOW)
    expiry = datetime.fromisoformat(bundle["raw_signal_dump"]["finding"]["issued_at"]) + timedelta(hours=36)
    with pytest.raises(ValueError, match="review window"):
        gist_media.recheck_before_upload(draft, now=expiry)


@pytest.mark.parametrize("archive_changed", [False, True])
def test_manual_sender_uses_exact_reviewed_png_alt_and_copy(monkeypatch, fake_transport, archive_changed):
    state, draft, graphic, bundle = prepare(monkeypatch)
    with freeze_time(NOW):
        revisions.invalidate_media_attachment(draft, graphic["descriptor"], at=CLOCKS["c3s"][0])
        revisions.record_joint_media_review(draft)
        revisions.authorize_draft(draft, "manual", "invented-c3s-graphic-intent")
        draft.update(status="approved", approval_mode="manual", publish_intent_id="invented-c3s-graphic-intent")
        assert revisions.approval_is_current(draft, "manual")
        finding = bundle["raw_signal_dump"]["finding"]
        downloaded = iter((finding, None if archive_changed else finding))
        monkeypatch.setattr(daily, "fetch_report", lambda: next(downloaded))
        monkeypatch.setenv("DRAFT_ID", draft["id"])
        monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
        monkeypatch.setenv("THEHEAT_SENDER_TEXT_SOURCE", "state")
        posting.run_manual_tweet(state)
        assert next(downloaded, "finished") == "finished"
        row = state["publish_ledger"][draft["event_id"]]
        if archive_changed:
            assert fake_transport.calls == []
            assert row["phase"] == "not_sent" and draft["status"] == "pending"
            assert draft["post_error"] == "Copernicus daily record needs fresh source review: c3s_daily_archive_changed"
        else:
            assert fake_transport.calls == [
                ("upload", graphic["png"], "hot10.png"),
                ("alt", "98765", graphic["delivery_text"]),
                ("create", draft["text"], {"media_ids": ["98765"]}),
            ]
            assert row["phase"] == "confirmed" and row["tweet_id"] == "invented-x-receipt"
            assert row["delivery_identity"]["png_sha256"] == sha256(graphic["png"]).hexdigest()
            posting.run_manual_tweet(state)
            assert len(fake_transport.calls) == 3


def test_changed_finding_or_renderer_cannot_reuse_saved_media(monkeypatch):
    _, _, graphic, _ = prepare(monkeypatch)
    changed = family_bundle("c3s")
    changed["raw_signal_dump"]["finding"]["response_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="source binding"):
        gist_media.validate_descriptor(graphic["descriptor"], changed)
    descriptor = deepcopy(graphic["descriptor"])
    descriptor["renderer"]["files"]["src/media/c3s_daily_graphic_adapter.py"] = "0" * 64
    with pytest.raises(ValueError, match="render profile"):
        gist_media.validate_descriptor(descriptor, family_bundle("c3s"))


@pytest.mark.parametrize("read_count", [1, 2])
@pytest.mark.parametrize("delay", ["source_read", "local_preflight"])
def test_text_sender_stops_at_archive_expiry(monkeypatch, fake_transport, read_count, delay):
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    state = saved_state("c3s")
    draft = state["drafts"][0]
    finding = draft["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["finding"]
    expiry = datetime.fromisoformat(finding["issued_at"]) + daily.WINDOW
    reads = 0
    with freeze_time(expiry - timedelta(seconds=1)) as clock:
        revisions.record_human_review(draft)
        revisions.authorize_draft(draft, "manual", "invented-c3s-text-intent")
        draft.update(status="approved", approval_mode="manual", publish_intent_id="invented-c3s-text-intent")
        monkeypatch.setenv("DRAFT_ID", draft["id"])
        monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
        monkeypatch.setenv("THEHEAT_SENDER_TEXT_SOURCE", "state")

        def fetch_across_cutoff():
            nonlocal reads
            reads += 1
            current = {**finding, "retrieved_at": posting._utc_now().isoformat()}
            if delay == "source_read" and reads == read_count:
                clock.tick(timedelta(seconds=1))
            return current

        monkeypatch.setattr(daily, "fetch_report", fetch_across_cutoff)
        if delay == "local_preflight":
            approval_is_current = posting.approval_is_current

            def delayed_approval(*args, **kwargs):
                result = approval_is_current(*args, **kwargs)
                if reads == read_count and posting._utc_now() < expiry:
                    clock.tick(timedelta(seconds=1))
                return result

            monkeypatch.setattr(posting, "approval_is_current", delayed_approval)
        posting.run_manual_tweet(state)

    assert reads == read_count
    assert fake_transport.safety.call_count == read_count - 1
    assert fake_transport.calls == []
    assert draft["status"] == "pending"
    assert draft["post_error"] == "Copernicus daily record needs fresh source review: c3s_daily_retained_finding_invalid"
    if read_count == 1:
        assert state["publish_ledger"] == {} and not fake_transport.persisted
    else:
        assert state["publish_ledger"][draft["event_id"]]["phase"] == "not_sent"


def test_prior_copernicus_recipe_reconstructs_only_with_the_retained_profile():
    bundle = family_bundle("c3s")
    prior = gist_hazard_media.prepare_prior_c3s_media(bundle)
    assert sha256(prior["png"]).hexdigest() == "e18bd7ba9c75079bdc19a8b7fcfa04b20b396612c139816d417e9c33b4308f78"
    assert prior["delivery_text"].endswith("Source: Copernicus C3S / ECMWF.")
    rebuilt = prior["descriptor"]
    assert not matches_delivered_descriptor(rebuilt, rebuilt, required_profile=c3s.PRIOR_PROFILE)
    saved = deepcopy(rebuilt)
    profile = next(row for row in _profiles()["profiles"] if row["commit"] == c3s.PRIOR_PROFILE)
    saved["renderer"]["files"].update(profile["files"])
    assert matches_delivered_descriptor(saved, rebuilt, required_profile=c3s.PRIOR_PROFILE)
    with pytest.raises(ValueError, match="preview and review again"):
        gist_media.validate_descriptor(saved, bundle)
    saved["image"]["png_sha256"] = "0" * 64
    assert not matches_delivered_descriptor(saved, rebuilt, required_profile=c3s.PRIOR_PROFILE)
    current = gist_media.prepare_media(bundle)["descriptor"]
    mixed = deepcopy(current)
    mixed["renderer"]["files"].update(profile["files"])
    assert not matches_delivered_descriptor(mixed, current)
