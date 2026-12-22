"""The actual station producer, writer admission and guarded media transport."""
from base64 import b64decode
from copy import deepcopy
from datetime import UTC, datetime
import json

from freezegun import freeze_time
import pytest

from src.data import _http
from src.editorial.revisions import approval_is_current
from src.media import ghcn_record_card as card
from src.orchestrator import common, posting, triage_queue
from src.orchestrator.candidate_budget import CandidateBudget
from tests import live_content_harness as h
from tests.test_ghcn_publication_currentness import ArchiveResponse
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send, verified_sentinel  # noqa: F401
from tests.test_station_country_cap_eligibility import NOW, run_source, supply_inputs  # noqa: F401


@pytest.mark.parametrize("supply_inputs", [{"daily_only": True, "countries": ["CA"] * 9}], indirect=True)
@pytest.mark.parametrize("scenario", [
    "complete", "text_off", "legacy_without_recipe", "bad_renderer", "no_critic",
    "changed_render", "changed_archive_after_alt", "switch_off_after_alt", "new_recent_receipt",
    "revoked_after_alt", "age_crosses_after_alt", "verified_catchup_send",
    "new_creation_clock_after_alt", "native_date_stale", "native_date_stale_after_alt",
])
def test_scheduled_temperature_record_uses_exact_chart_and_live_final_guards(
    monkeypatch, supply_inputs, ordinary_grid_world, scenario,  # noqa: F811
):
    transport, state, _run, models, _module = ordinary_grid_world
    for name, value in {
        card.FLAG: "0" if scenario in {"text_off", "legacy_without_recipe"} else "1",
        "THEHEAT_OBSERVED_WEATHER_ONLY": "1", "THEHEAT_CRITIC_ENABLED": "0" if scenario == "no_critic" else "1",
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_PORTFOLIO_SELECTION": "0",
        "THEHEAT_WRITER_SAMPLES": "3" if scenario == "complete" else "1",
    }.items():
        monkeypatch.setenv(name, value)

    station = supply_inputs["stations"][0]
    sid = station["station_id"]
    archive = supply_inputs["_fetch_archive_fn"](sid)
    run = run_source(monkeypatch, {**supply_inputs, "stations": [station]}, state, provider="both_global")
    selected, = state["_triage_queue"]
    assert selected.legacy_type == "record"
    text = (f"{selected.city} reached 39.9°C on 16 November, a record for 16 November "
            "in the available GHCN archive through 2026-11-15.")
    models.copy = text
    budget = CandidateBudget("invented-ghcn-graphic", 1)
    if scenario == "bad_renderer":
        def broken_renderer(_bundle):
            raise ValueError("invented unrenderable chart")
        monkeypatch.setattr(card, "render", broken_renderer)

    result = {}
    draft_candidate = common._try_two_bot_draft

    def observe_result(*args, **kwargs):
        output = draft_candidate(*args, **kwargs)
        result.update(kwargs["result_out"])
        return output

    monkeypatch.setattr(common, "_try_two_bot_draft", observe_result)
    with freeze_time(NOW, tick=True):
        count = triage_queue._drain_and_write_triage_queue(state, run, candidate_budget=budget)
    if scenario in {"bad_renderer", "no_critic"}:
        assert count == budget.attempts == 0
        assert not models.stages() and not state["drafts"] and not transport.x_posts
        reason = "ghcn_graphic_unavailable" if scenario == "bad_renderer" else "ghcn_graphic_critic_required"
        assert result["kill_stage"] == "ghcn_graphic" and result["kill_reason"] == reason
        return

    assert count == budget.attempts == 1
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    draft, = state["drafts"]
    assert draft["text"] == text and approval_is_current(draft, "auto")
    assert "media_attachment" not in draft
    context = draft["review_context"]
    if scenario in {"text_off", "legacy_without_recipe"}:
        assert not card.has_recipe(draft)
        if scenario == "legacy_without_recipe":
            monkeypatch.setenv(card.FLAG, "1")
    else:
        recipe = context[card.RECIPE]
        prepared = card.render(context["two_bot"]["bundle"])
        assert recipe["descriptor"] == prepared["descriptor"]
        assert recipe["descriptor"]["valid_date"] == "2026-11-16"
        assert "39.9°C" in recipe["descriptor"]["alt_text"] and "28.0°C" in recipe["descriptor"]["alt_text"]
        if scenario == "changed_render":
            def revised_renderer(_bundle):
                return {**prepared, "png": prepared["png"] + b"different bytes"}
            monkeypatch.setattr(card, "render", revised_renderer)

    calls, archive_reads = [], []
    current_archive = archive
    original_send = transport.send
    sent_at = datetime(2026, 11, 17, 11, 35, tzinfo=UTC)
    if scenario in {"native_date_stale", "native_date_stale_after_alt"}:
        monkeypatch.setenv("THEHEAT_AUTOSHIP_MAX_AGE_H", "144")
        sent_at = datetime(2026, 11, 21 if scenario == "native_date_stale" else 20, 11, 35, tzinfo=UTC)
    final_safety_calls = []
    original_final_safety = posting.run_safety_pipeline

    def final_safety(candidate_text):
        final_safety_calls.append(candidate_text)
        return original_final_safety(candidate_text)

    monkeypatch.setattr(posting, "run_safety_pipeline", final_safety)

    def fetch(url, **options):
        assert url.endswith(f"/{sid}.dly") and options["attempts"] == 1
        archive_reads.append(url)
        return ArchiveResponse(current_archive, url)

    def platform_fixture(adapter, request, **options):
        nonlocal current_archive
        if request.url in {"https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE}:
            phase = request.url.rsplit("/", 1)[1]
            calls.append(phase)
            latest = json.loads(transport.gist["state.json"])
            row = latest["publish_ledger"][draft["event_id"]]
            assert row["phase"] == "submitted"
            payload = json.loads(request.body)
            if scenario == "text_off":
                assert phase == "tweets" and payload == {"text": text}
            else:
                assert row["delivery_identity"]["png_sha256"] == recipe["png_sha256"]
                if phase == "upload":
                    assert b64decode(payload["media"], validate=True) == prepared["png"]
                    return h._reply(request, 200, json.dumps({"data": {
                        "id": "98765", "size": len(prepared["png"]),
                    }}).encode())
                if phase == "metadata":
                    assert payload == {"id": "98765", "metadata": {"alt_text": {"text": recipe["descriptor"]["alt_text"]}}}
                    if scenario == "changed_archive_after_alt":
                        current_archive += b"\n"
                    if scenario == "switch_off_after_alt":
                        monkeypatch.setenv(card.FLAG, "0")
                    if scenario == "revoked_after_alt":
                        latest["drafts"][0].pop("approval_binding")
                    if scenario == "age_crosses_after_alt":
                        monkeypatch.setattr("src.orchestrator.posting._utc_now",
                                            lambda: datetime(2026, 11, 17, 12, 5, tzinfo=UTC))
                    if scenario == "native_date_stale_after_alt":
                        monkeypatch.setattr("src.orchestrator.posting._utc_now",
                                            lambda: datetime(2026, 11, 21, 0, 0, tzinfo=UTC))
                    if scenario == "new_creation_clock_after_alt":
                        latest["drafts"][0]["created_at"] = sent_at.isoformat()
                    if scenario == "new_recent_receipt":
                        latest["publish_ledger"]["other"] = {
                            "phase": "confirmed", "at": sent_at.isoformat(), "tweet_id": "12345",
                        }
                    transport.gist["state.json"] = json.dumps(latest)
                    return h._reply(request, 200, b'{"data":{"id":"98765"}}')
                assert payload == {"text": text, "media": {"media_ids": ["98765"]}}
        return original_send(adapter, request, **options)

    monkeypatch.setattr(_http, "fetch_with_retry", fetch)
    monkeypatch.setattr(transport, "send", platform_fixture)
    if scenario == "verified_catchup_send":
        verified_sentinel(monkeypatch)
    send(monkeypatch, ordinary_grid_world, at=sent_at)
    delivery = state.get("publish_ledger", {}).get(draft["event_id"], {})
    if scenario in {"legacy_without_recipe", "changed_render", "native_date_stale"}:
        assert not calls and not transport.x_posts
        if scenario != "changed_render":
            assert not final_safety_calls
        assert draft["status"] == "pending" and delivery.get("phase") in (None, "not_sent")
    elif scenario in {"complete", "text_off", "verified_catchup_send"}:
        assert calls == (["tweets"] if scenario == "text_off" else ["upload", "metadata", "tweets"])
        assert len(archive_reads) == (2 if scenario == "text_off" else 3)
        assert transport.x_posts == [text]
        assert draft["tweet_id"] == "invented-x-1" and delivery["phase"] == "confirmed"
        send(monkeypatch, ordinary_grid_world, at=sent_at)
        assert transport.x_posts == [text]
    else:
        assert calls == ["upload", "metadata"] and not transport.x_posts and draft["status"] == "pending"
        assert delivery["phase"] == "not_sent" and delivery["delivery_outcome"]["proof"] == "create_not_attempted"
        if scenario == "new_recent_receipt":
            assert approval_is_current(draft, "auto")


def test_scheduled_temperature_card_refuses_operator_dispatch_and_pause(monkeypatch):
    monkeypatch.setenv(card.FLAG, "1")
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    verified_sentinel(monkeypatch)
    assert card.enabled()
    monkeypatch.setenv("GITHUB_TRIGGERING_ACTOR", "invented-human")
    assert not card.enabled()
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    assert card.enabled()
    monkeypatch.setenv("THEHEAT_PRODUCTION_PAUSED", "1")
    assert not card.enabled()
