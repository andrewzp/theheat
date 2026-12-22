"""One GWIS observation through ordinary collection, checked copy and the X fixture."""

import base64
from datetime import timedelta
from hashlib import sha256
import json
from urllib.parse import urlsplit

from freezegun import freeze_time
import pytest

from src.data import _bulletin_http, gwis_wildfire_area as area
from src.editorial import gwis_wildfire_story as story, observed_scope as scope
from src.editorial.revisions import approval_is_current, revoke_approval
from src.media import gwis_wildfire_card as card
from src.orchestrator.sources.gwis_wildfire import run_gwis_wildfire
from src.posting.outbox_outcome import delivery_identity
from tests import live_content_harness as h
from tests.test_gwis_wildfire_area import NOW, capture  # noqa: F401
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401


@pytest.mark.parametrize("case", [
    "published", "default_off", "manual", "critic_off", "wrong_copy", "changed_before_writer",
    "changed_before_sender", "changed_during_upload", "revoked_after_alt", "route_disabled_during_upload",
    "saved_policy_denied", "recent_receipt_during_alt", "pending_other_create_during_alt",
    "daily_cap_during_alt", "nested_unresolved_during_alt", "older_same_event_during_alt",
    "alias_receipt_during_alt", "older_no_send_during_alt",
    "missing_graphic", "retained_episode", "relabelled_source",
])
def test_ordinary_wildfire_schedule(monkeypatch, ordinary_grid_world, capture, case):  # noqa: F811
    _exercise(monkeypatch, ordinary_grid_world, tuple(json.dumps(item).encode() for item in capture), NOW, case)


def _exercise(monkeypatch, world, capture_bytes, now, case):
    transport, state, run, models, module = world
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_PORTFOLIO_SELECTION": "0",
        "THEHEAT_CONCURRENT_SOURCES": "1" if case == "published" else "0", "THEHEAT_WRITER_SAMPLES": "2",
        "THEHEAT_CRITIC_ENABLED": "0" if case == "critic_off" else "1",
    }.items():
        monkeypatch.setenv(key, value)
    if case == "default_off":
        monkeypatch.delenv(scope.GWIS_FLAG, raising=False)
    else:
        monkeypatch.setenv(scope.GWIS_FLAG, "1")
    if case == "manual":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setattr(module, "run_gwis_wildfire", run_gwis_wildfire)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *args: None)

    search, detail, geometry = capture_bytes
    selected = area.select_search(search, now=now)
    pages = {area.GWIS_SEARCH: search, selected.detail_url: detail, selected.map_url: geometry}
    estimate = area.qualify_current(search, read=pages.__getitem__, now=lambda: now)
    event = estimate.episode
    bundle = story.build_bundle(estimate)
    copy = story.body(estimate)
    text = f"{copy}\n{event.report_url}"
    png, alt = card.render(bundle.to_dict())
    assert str(round(estimate.area_km2)) in alt and "431 square kilometres" in alt
    assert story.GDACS_CREDIT in alt and event.report_url in alt
    assert story.claims_hold(text.replace("area larger than Barbados", "record-setting area"), bundle)
    assert story.claims_hold(text.replace("Copernicus estimates", "officials confirmed"), bundle)
    models.copies[story.KIND] = copy if case != "wrong_copy" else copy.replace("affected", "destroyed")
    delivery = delivery_identity(text, png, alt)

    # Same reported scalar but a different map. Shift the polygon fractionally
    # within the original centroid extent so geometry remains independently valid.
    update = json.loads(geometry)
    for feature in update["features"]:
        if feature["properties"].get("Class") == "Poly_area":
            for ring in feature["geometry"]["coordinates"]:
                for point in ring:
                    point[0] += 0.0001
    edited_map = json.dumps(update).encode()
    calls, media_calls = [], []
    cadence_holds = {
        "recent_receipt_during_alt": "spacing_deferred",
        "pending_other_create_during_alt": "uncertain_delivery_deferred",
        "daily_cap_during_alt": "daily_cadence_deferred",
        "nested_unresolved_during_alt": "uncertain_delivery_deferred",
    }
    deferred = cadence_holds.get(case)
    delivery_conflict = case in {"older_same_event_during_alt", "alias_receipt_during_alt"}

    def respond_to_read(url, remaining, *, media_type, limit, params):
        assert url in pages and 0 < remaining <= area.COLLECTION_SECONDS
        assert media_type == "application/geo+json" and limit == area.MAX_RESPONSE_BYTES
        calls.append(url)
        if case == "changed_before_writer" and calls.count(event.map_url) > 1:
            return edited_map
        return pages[url]

    monkeypatch.setattr(_bulletin_http, "_request_page", respond_to_read)
    real_send = transport.send

    def respond_to_x(adapter, request, **options):
        if request.url in {"https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE}:
            phase = urlsplit(request.url).path.rsplit("/", 1)[1]
            media_calls.append(phase)
            retained = json.loads(transport.gist["state.json"])
            row = retained["publish_ledger"][bundle.event_id]
            assert row["phase"] == "submitted" and row["delivery_identity"] == delivery
            payload = json.loads(request.body)
            if phase == "upload":
                assert base64.b64decode(payload["media"], validate=True) == png
                if case == "changed_during_upload":
                    pages[event.map_url] = edited_map
                if case == "route_disabled_during_upload":
                    monkeypatch.setenv(scope.GWIS_FLAG, "0")
                return h._reply(request, 200, json.dumps({"data": {"id": "98765", "size": len(png)}}).encode())
            if phase == "metadata":
                assert payload == {"id": "98765", "metadata": {"alt_text": {"text": alt}}}
                if case == "revoked_after_alt":
                    revoke_approval(retained["drafts"][0])
                elif case == "saved_policy_denied":
                    retained["drafts"][0]["approval_policy"]["can_auto_approve"] = False
                elif case == "recent_receipt_during_alt" and media_calls.count("metadata") == 1:
                    retained["publish_ledger"]["other"] = {
                        "phase": "confirmed", "tweet_id": "123456", "at": row["at"],
                    }
                elif case == "daily_cap_during_alt":
                    for hour in range(2, 8):
                        retained["publish_ledger"][f"other-{hour}"] = {
                            "phase": "confirmed", "tweet_id": str(100 + hour),
                            "at": (now - timedelta(hours=hour)).isoformat(),
                        }
                elif case == "pending_other_create_during_alt":
                    retained["publish_ledger"]["other"] = {
                        "phase": "submitted", "intent_id": "other-send", "at": row["at"],
                    }
                elif case == "nested_unresolved_during_alt":
                    retained["publish_ledger"]["other"] = {
                        "phase": "not_sent", "attempt_conflicts": [{
                            "phase": "unknown", "intent_id": "earlier-send", "at": now.isoformat(),
                        }],
                    }
                elif case in {"older_same_event_during_alt", "older_no_send_during_alt"}:
                    row["attempt_conflicts"] = [{
                        "phase": "unknown" if delivery_conflict else "not_sent",
                        "intent_id": "earlier-send", "at": (now - timedelta(hours=2)).isoformat(),
                    }]
                elif case == "alias_receipt_during_alt":
                    retained["publish_ledger"][retained["drafts"][0]["id"]] = {
                        "phase": "confirmed", "tweet_id": "123456", "at": (now - timedelta(hours=2)).isoformat(),
                    }
                if deferred or delivery_conflict or case in {
                    "revoked_after_alt", "saved_policy_denied", "older_no_send_during_alt",
                }:
                    transport.gist["state.json"] = json.dumps(retained)
                return h._reply(request, 200, b'{"data":{"id":"98765"}}')
            assert payload == {"text": text, "media": {"media_ids": ["98765"]}}
        return real_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", respond_to_x)
    run["started_at"] = now.isoformat()
    with freeze_time(now, tick=True):
        assert module.run_alerts(state, run) is state
    if case in {"default_off", "manual"}:
        assert calls == [] and not state["drafts"] and not models.stages()
        return
    if case in {"changed_before_writer", "critic_off"}:
        assert not state["drafts"] and not models.stages() and not media_calls
        expected = ["gwis_map_topology_changed", "gwis_critic_required"][case == "critic_off"]
        assert expected in str(state.get("suppressions"))
        return
    if case == "wrong_copy":
        assert "writer" in models.stages() and "critic" not in models.stages()
        assert not state["drafts"] and not media_calls
        return

    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    [draft] = state["drafts"]
    assert draft["text"] == text and approval_is_current(draft, "auto")
    retained_bundle = draft["review_context"]["two_bot"]["bundle"]
    assert story.validate_bundle(retained_bundle).topology_sha256 == estimate.topology_sha256
    assert draft["review_context"][card.RECIPE] == card.prepare(retained_bundle, text)
    if case == "retained_episode":
        recent = now + timedelta(minutes=2)
        before = len(calls)
        latest = json.loads(search)
        for feature in latest["features"]:
            if feature["properties"]["eventid"] == event.event:
                feature["properties"]["episodeid"] += 1
        pages[area.GWIS_SEARCH] = json.dumps(latest).encode()
        later_run = {**run, "id": "next-wildfire-run", "started_at": recent.isoformat(), "sources": []}
        with freeze_time(recent, tick=True):
            module.run_alerts(state, later_run)
        assert calls[before:] == [area.GWIS_SEARCH]
        assert len(state["drafts"]) == 1 and models.stages() == ["writer", "safety", "fact_check", "critic"]
        return
    if case == "changed_before_sender":
        pages[event.map_url] = edited_map
    if case == "missing_graphic":
        draft["review_context"].pop(card.RECIPE)
    if case == "relabelled_source":
        draft["type"] = "hot10"
    schedule = draft.get("auto_approve_at"), draft.get("auto_approve_requested_at")
    send(monkeypatch, world, at=now + timedelta(minutes=2))
    row = state.get("publish_ledger", {}).get(event.event_id, {})
    if case in {"published", "older_no_send_during_alt"}:
        assert media_calls == ["upload", "metadata", "tweets"], draft.get("post_error")
        assert row["phase"] == "confirmed" and draft["status"] == "posted"
        send(monkeypatch, world, at=now + timedelta(minutes=5))
        assert media_calls == ["upload", "metadata", "tweets"]
    else:
        assert not transport.x_posts and draft["status"] == "pending"
        if deferred:
            assert media_calls == ["upload", "metadata"]
            assert row["phase"] == "not_sent" and row["delivery_outcome"]["proof"] == "create_not_attempted"
            assert deferred in draft["post_error"] and approval_is_current(draft, "auto")
            assert (draft.get("auto_approve_at"), draft.get("auto_approve_requested_at")) == schedule
            if case == "recent_receipt_during_alt":
                from src import state as storage

                assert storage.write_state(state)
                restored = storage.read_state()
                assert restored["publish_ledger"]["other"]["tweet_id"] == "123456"
                assert restored["publish_ledger"][event.event_id]["phase"] == "not_sent"
                resumed = (transport, restored, run, models, module)
                send(monkeypatch, resumed, at=now + timedelta(minutes=30))
                assert media_calls == ["upload", "metadata"]
                send(monkeypatch, resumed, at=now + timedelta(minutes=63))
                assert media_calls == ["upload", "metadata", "upload", "metadata", "tweets"]
                assert restored["publish_ledger"][event.event_id]["phase"] == "confirmed"
        elif delivery_conflict or case in {
            "changed_during_upload", "revoked_after_alt", "route_disabled_during_upload", "saved_policy_denied",
        }:
            if delivery_conflict:
                from src import state as storage
                from src.editorial.revisions import has_unresolved_publish

                assert not approval_is_current(draft, "auto") and draft.get("approval_mode") == "manual"
                assert storage.write_state(state)
                restored = storage.read_state()
                assert has_unresolved_publish(restored["drafts"][0], restored)
            assert row["phase"] == "not_sent" and row["delivery_outcome"]["proof"] == "create_not_attempted"
            assert media_calls == (["upload"] if case == "route_disabled_during_upload" else ["upload", "metadata"])
        else:
            assert not media_calls


def test_gwis_registry_extends_the_prior_public_document_without_rewriting_it():
    from src.data.source_product_contracts import ASUNCION_CONTRACT_SCHEMA, GWIS_CONTRACT_SCHEMA, product_contract_document

    old = product_contract_document(schema=ASUNCION_CONTRACT_SCHEMA)
    rendered = json.dumps(old, sort_keys=True, separators=(",", ":")).encode()
    assert sha256(rendered).hexdigest() == "f5c854599597df60264818eccdcf545dc281f6f158f8143bb295661b09444946"
    new = product_contract_document(schema=GWIS_CONTRACT_SCHEMA)
    assert [row for row in new["products"] if row["source_id"] != story.SOURCE] == old["products"]
    assert [row for row in new["adapters"] if row["source_id"] != story.SOURCE] == old["adapters"]
    [product] = [row for row in new["products"] if row["source_id"] == story.SOURCE]
    assert product["upstream"] == scope.GWIS_PRODUCT and product["data_kind"] == "satellite_derived"
    assert not product["claim_permission_granted"]
