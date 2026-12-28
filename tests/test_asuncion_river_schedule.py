"""Invented daily stages through the real collector, checks and automatic sender."""

import base64
from dataclasses import replace
from datetime import timedelta
import json
from urllib.parse import urlsplit

from freezegun import freeze_time
import pytest

from src.data import asuncion_river as river
from src.editorial import asuncion_river_story as story, observed_scope
from src.editorial.revisions import approval_is_current, revoke_approval
from src.media import asuncion_river_card as card
from src.orchestrator.sources.asuncion_gauge import run_asuncion_river
from src.posting.outbox_outcome import delivery_identity
from tests import live_content_harness as h
from tests.test_asuncion_record_milestone import RECORD_CLOCK, higher_milestone_payload, milestone_payload
from tests.test_asuncion_river import DAY, NOW, descriptor, payload
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401


SAVED_INTENT_CHANGES = {
    "revision": ("content_revision", 100),
    "attempt_time": ("at", "2026-08-09T19:00:00+00:00"),
    "submitted_text": ("text", "Invented replacement"),
    "text_hash": ("text_sha256", "f" * 64),
    "evidence_hash": ("evidence_sha256", "f" * 64),
}
AFTER_ALT_CHANGES = {*SAVED_INTENT_CHANGES, "policy_denied", "status_replaced",
                     "draft_attempt_time", "schedule_moved", "policy_mode_manual",
                     "policy_removed", "policy_without_auto_request"}


@pytest.mark.parametrize("case", [
    *sorted(AFTER_ALT_CHANGES), "published", "default_off", "manual", "changed_before_writer", "changed_before_sender",
    "changed_during_upload", "revoked_after_alt", "disabled_during_upload", "missing_graphic", "pending_next_reading",
    "blank_today", "today_reported_during_upload", "historical_milestone", "historical_revision_during_upload",
    "historical_peak_exceeded", "historical_peak_revision_during_upload",
])
def test_scheduled_gauge_uses_one_writer_and_one_bound_image(monkeypatch, ordinary_grid_world, case):  # noqa: F811
    transport, state, run, models, module = ordinary_grid_world
    peak_exceedance = case in {"historical_peak_exceeded", "historical_peak_revision_during_upload"}
    historical = peak_exceedance or case in {"historical_milestone", "historical_revision_during_upload"}
    clock = RECORD_CLOCK + timedelta(days=6) if peak_exceedance else RECORD_CLOCK if historical else NOW
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_PORTFOLIO_SELECTION": "0",
        "THEHEAT_CONCURRENT_SOURCES": "1" if case == "published" else "0",
        "THEHEAT_WRITER_SAMPLES": "2",
    }.items():
        monkeypatch.setenv(key, value)
    if case == "default_off":
        monkeypatch.delenv(observed_scope.ASUNCION_FLAG, raising=False)
    else:
        monkeypatch.setenv(observed_scope.ASUNCION_FLAG, "1")
    if case == "manual":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setattr(module, "run_asuncion_river", run_asuncion_river)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *args: None)
    run["started_at"] = clock.isoformat()

    html = descriptor()
    blank_today = case in {"blank_today", "today_reported_during_upload"}
    anchor = DAY - timedelta(days=1) if blank_today or case == "pending_next_reading" else DAY
    data = higher_milestone_payload() if peak_exceedance else milestone_payload() if historical else payload(latest=anchor)
    if case == "pending_next_reading":
        data["series_data"][-3][1] = 7.95
    if blank_today:
        data["series_data"].append([data["series_data"][-1][0] + river.DAILY_LABEL_MS, None])
    raw = json.dumps(data).encode()
    record = river.parse_stage(html, raw, now=clock)
    bundle = story.build_bundle(record)
    candidate = story.body(record)
    text = f"{candidate}\n{river.STATION_URL}"
    png, alt = card.render(bundle.to_dict())
    assert river.STATION_URL in alt and "CC BY 4.0" in alt
    if historical:
        if peak_exceedance:
            assert "from 5.5 to 9.23 metres" in alt and "22 cm above that high" in alt
            assert story.claims_hold(text.replace("22 cm", "23 cm"), bundle)
        else:
            assert "from 5.5 to 8.68 metres" in alt and "highest observed since that year" in alt
            assert story.claims_hold(text.replace("since 1983", "since 1905"), bundle)
        assert "9.01 metre" in alt and river.HISTORICAL_ARCHIVE_URL in alt
        data["series_data"][90][1] = 5.6  # A changed older stage leaves the headline metrics intact.
    else:
        assert "from 5.5 to 8.4 metres" in alt and "8 metres" in alt
        assert story.claims_hold(text.replace("2.9 m in two weeks", "2.9 m in one week"), bundle)
        assert story.claims_hold(text.replace("8.4 m", "8.4 m deep"), bundle)
        data["series_data"][-1][1] = 8.6
    delivery = delivery_identity(text, png, alt)
    models.copies[story.KIND] = candidate
    revised = json.dumps(data).encode()
    calls, media_calls = [], []
    real_send = transport.send

    def respond(adapter, request, **options):
        nonlocal raw
        if request.url == river.STATION_URL:
            assert request.method == "GET"
            calls.append("station")
            return h._reply(request, 200, html, {"content-type": "text/html"})
        if request.url == river.DATA_URL:
            assert request.method == "GET"
            calls.append("stage")
            if case == "changed_before_writer" and calls.count("stage") > 1:
                raw = revised
            return h._reply(request, 200, raw, {"content-type": "application/json"})
        if request.url in {"https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE}:
            phase = urlsplit(request.url).path.rsplit("/", 1)[1]
            media_calls.append(phase)
            retained = json.loads(transport.gist["state.json"])
            submitted = retained["publish_ledger"][bundle.event_id]
            assert submitted["phase"] == "submitted" and submitted["delivery_identity"] == delivery
            body = json.loads(request.body)
            if phase == "upload":
                assert base64.b64decode(body["media"], validate=True) == png
                if case in {"changed_during_upload", "today_reported_during_upload",
                            "historical_revision_during_upload", "historical_peak_revision_during_upload"}:
                    raw = revised
                if case == "disabled_during_upload":
                    monkeypatch.setenv(observed_scope.ASUNCION_FLAG, "0")
                return h._reply(request, 200, json.dumps({"data": {"id": "98765", "size": len(png)}}).encode())
            if phase == "metadata":
                assert body == {"id": "98765", "metadata": {"alt_text": {"text": alt}}}
                if case == "revoked_after_alt":
                    revoke_approval(retained["drafts"][0])
                elif case in SAVED_INTENT_CHANGES:
                    key, value = SAVED_INTENT_CHANGES[case]
                    submitted[key] = value
                elif case == "policy_denied":
                    retained["drafts"][0]["approval_policy"]["can_auto_approve"] = False
                elif case == "policy_mode_manual":
                    retained["drafts"][0]["approval_policy"]["mode"] = "manual_only"
                elif case == "policy_removed":
                    retained["drafts"][0].pop("approval_policy")
                elif case == "policy_without_auto_request":
                    retained["drafts"][0]["approval_policy"]["mode"] = "suggested_auto"
                    retained["drafts"][0]["approval_mode"] = "manual"
                elif case == "status_replaced":
                    retained["drafts"][0]["status"] = "approved"
                elif case == "draft_attempt_time":
                    retained["drafts"][0]["last_publish_attempt_at"] = "2026-08-09T19:00:00+00:00"
                elif case == "schedule_moved":
                    retained["drafts"][0]["auto_approve_at"] = (clock + timedelta(hours=1)).isoformat()
                if case == "revoked_after_alt" or case in AFTER_ALT_CHANGES:
                    transport.gist["state.json"] = json.dumps(retained)
                return h._reply(request, 200, b'{"data":{"id":"98765"}}')
            assert body == {"text": text, "media": {"media_ids": ["98765"]}}
        return real_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", respond)
    with freeze_time(clock, tick=True):
        assert module.run_alerts(state, run) is state
    if case in {"default_off", "manual", "changed_before_writer"}:
        assert not state["drafts"] and not models.stages() and not media_calls
        assert calls == (["station", "stage"] * 2 if case == "changed_before_writer" else [])
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    [draft] = state["drafts"]
    assert draft["text"] == text and approval_is_current(draft, "auto")
    retained_bundle = draft["review_context"]["two_bot"]["bundle"]
    retained_stage = story.validate_bundle(retained_bundle)
    assert clock <= retained_stage.retrieved_at < clock + timedelta(seconds=10)
    expected = story.build_bundle(replace(record, retrieved_at=retained_stage.retrieved_at)).to_dict()
    assert retained_bundle == expected
    assert draft["review_context"][card.RECIPE] == card.prepare(expected, text)
    if case == "pending_next_reading":
        data = json.loads(raw)
        data["series_data"].append([data["series_data"][-1][0] + river.DAILY_LABEL_MS, 8.7])
        raw = json.dumps(data).encode()
        later = clock + timedelta(hours=1)
        updated = story.build_bundle(river.parse_stage(html, raw, now=later))
        assert updated.event_id == bundle.event_id and updated.when != bundle.when
        later_run = {**run, "id": "next-invented-run", "started_at": later.isoformat(), "sources": []}
        with freeze_time(later, tick=True):
            module.run_alerts(state, later_run)
        assert "asuncion_episode_already_retained" in str(later_run["sources"])
        assert len(state["drafts"]) == 1 and not media_calls
        assert models.stages() == ["writer", "safety", "fact_check", "critic"]
        return
    if case == "changed_before_sender":
        raw = revised
    if case == "missing_graphic":
        draft["review_context"].pop(card.RECIPE)
    send(monkeypatch, ordinary_grid_world, at=clock + timedelta(minutes=2))
    row = state.get("publish_ledger", {}).get(bundle.event_id, {})
    if case in {"published", "blank_today", "historical_milestone", "historical_peak_exceeded"}:
        assert media_calls == ["upload", "metadata", "tweets"], draft.get("post_error")
        assert row["phase"] == "confirmed" and draft["status"] == "posted"
        send(monkeypatch, ordinary_grid_world, at=clock + timedelta(minutes=5))
        assert media_calls == ["upload", "metadata", "tweets"]
    else:
        assert not transport.x_posts and draft["status"] == "pending"
        if case in AFTER_ALT_CHANGES or case in {
            "changed_during_upload", "today_reported_during_upload", "revoked_after_alt", "disabled_during_upload",
            "historical_revision_during_upload", "historical_peak_revision_during_upload",
        }:
            assert row["phase"] == "not_sent" and row["delivery_outcome"]["proof"] == "create_not_attempted"
            assert media_calls == (["upload"] if case == "disabled_during_upload" else ["upload", "metadata"])
        else:
            assert not media_calls
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]



def test_asuncion_product_extends_the_registry_without_changing_the_release():
    from hashlib import sha256

    from src.data.source_product_contracts import ASUNCION_CONTRACT_SCHEMA, NWS_SNOW_CONTRACT_SCHEMA, product_contract_document

    previous = product_contract_document(schema=NWS_SNOW_CONTRACT_SCHEMA)
    encoded = json.dumps(previous, sort_keys=True, separators=(",", ":")).encode()
    assert sha256(encoded).hexdigest() == "c240fa9f2d96ed0369dc19f9dcc3fdd45e5c3ee496f494fed7480ade2d5aff99"
    current = product_contract_document(schema=ASUNCION_CONTRACT_SCHEMA)
    assert [row for row in current["adapters"] if row["source_id"] != story.SOURCE] == previous["adapters"]
    assert [row for row in current["products"] if row["source_id"] != story.SOURCE] == previous["products"]
    [product] = [row for row in current["products"] if row["source_id"] == story.SOURCE]
    assert product["upstream"] == observed_scope.ASUNCION_PRODUCT
    assert product["data_kind"] == "observed_station" and not product["claim_permission_granted"]



def test_native_graphic_names_both_years_when_the_comparison_spans_new_year():
    latest = DAY.replace(year=2027, month=1, day=2)
    now = NOW.replace(year=2027, month=1, day=2)
    record = river.parse_stage(descriptor(), json.dumps(payload(latest=latest)).encode(), now=now)
    _, alt = card.render(story.build_bundle(record).to_dict())
    assert "from Dec. 19, 2026 to Jan. 2, 2027" in alt
