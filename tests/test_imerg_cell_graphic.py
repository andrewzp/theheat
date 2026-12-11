"""Invented source to PNG, joint review and exact fake-X delivery for one cell."""
import base64
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from io import BytesIO
import json
import os
import subprocess
import sys

from freezegun import freeze_time
from PIL import Image
import pytest

from src.data import gpm_imerg, rainfall_grid, rainfall_observed
from src.dashboard_preview.preview import build_preview
from src.dashboard_preview.reader import Budget
from src.editorial import revisions
from src.editorial.policy import current_editorial_policy
from src.media import gist_media
from src.media.gist_hazard_media import MediaWithheld
from src.state import DEFAULT_STATE
from tests.gist_hazard_helpers import CLOCKS, family_bundle, saved_state
from tests.gist_media_helpers import install_fake_x
from tests.test_gist_hazard_journey import ROOT, ROUTE_JOURNEY, node_binary
from tests.test_rainfall_observed_report import enabled, reading  # noqa: F401

NOW = datetime.fromisoformat(CLOCKS["imerg"][0])


def test_precipitation_png_and_alt_bind_one_exact_cell_without_fetch(monkeypatch):
    def unavailable(*_args, **_kwargs):
        pytest.fail("preview attempted a live source request")

    monkeypatch.setattr(gpm_imerg, "_fetch_daily_precip_primary", unavailable)
    bundle = family_bundle("imerg")
    prepared = gist_media.prepare_media(bundle)
    assert prepared == gist_media.prepare_media(bundle)
    assert prepared["kind"] == "gist_imerg_daily_cell_v1"
    assert "190.5 mm liquid-water-equivalent precipitation in one 0.1° cell in Brazil" in prepared["delivery_text"]
    assert "10.05° S · 50.05° W" in prepared["delivery_text"]
    assert "2026-11-15T00:00:00Z to 2026-11-16T00:00:00Z" in prepared["full_text"]
    assert "Retrieval time is unavailable" in prepared["full_text"]
    assert sha256(prepared["png"]).hexdigest() == prepared["descriptor"]["image"]["png_sha256"]
    with Image.open(BytesIO(prepared["png"])) as image:
        # This cell has no land outline in the closest crop. The actual map must
        # still have a recognisable reference outside the filled marker and ring.
        assert sum(pixel == (128, 155, 176) for pixel in image.crop((65, 591, 1136, 1130)).get_flattened_data()) >= 280
    draft = {"review_context": {"two_bot": {"bundle": bundle}}, "media_attachment": prepared["descriptor"]}
    assert gist_media.media_for_draft(draft, now=NOW) == (prepared["png"], prepared["delivery_text"])
    end = datetime.fromisoformat(bundle["when"])
    gist_media.recheck_before_upload(draft, now=end + rainfall_grid.MAX_AGE)
    with pytest.raises(MediaWithheld, match="36 hours"):
        gist_media.recheck_before_upload(draft, now=end + rainfall_grid.MAX_AGE + timedelta(microseconds=1))
    with pytest.raises(MediaWithheld, match="has not ended"):
        gist_media.recheck_before_upload(draft, now=end - timedelta(microseconds=1))


@pytest.mark.parametrize("change", ["amount", "coordinates", "window", "slots", "profile", "synthetic"])
def test_exact_recipe_refuses_changed_data_and_synthetic_media(change):
    bundle = family_bundle("imerg")
    prepared = gist_media.prepare_media(bundle, synthetic=change == "synthetic")
    descriptor = prepared["descriptor"]
    raw = bundle["raw_signal_dump"]
    if change == "amount":
        raw["evidence"]["mm_per_day"] = 999
    elif change == "coordinates":
        raw["rainfall_window"]["footprint"]["center"][0] += .1
    elif change == "window":
        raw["rainfall_window"]["accumulation_start"] = "2026-11-14T00:00:00Z"
    elif change == "slots":
        raw["evidence"]["valid_half_hours"] = 47
    elif change == "profile":
        descriptor["renderer"]["files"]["src/media/imerg_graphic_adapter.py"] = "a" * 64
    with pytest.raises(MediaWithheld):
        gist_media.validate_descriptor(descriptor, bundle)
    if change in {"amount", "coordinates", "window", "slots"}:
        with pytest.raises(MediaWithheld, match="rainfall_"):
            gist_media.prepare_media(bundle)


def test_named_point_product_cannot_become_a_grid_image(reading):  # noqa: F811
    bundle = rainfall_observed.build_bundle(rainfall_observed.evidence_for(reading, now=NOW), now=NOW).to_dict()
    with pytest.raises(MediaWithheld, match="unsupported source"):
        gist_media.prepare_media(bundle)


def test_rainfall_graphic_still_requires_ordinary_human_joint_review():
    draft = saved_state("imerg")["drafts"][0]
    bundle = draft["review_context"]["two_bot"]["bundle"]
    policy = current_editorial_policy()
    with freeze_time(NOW):
        revisions.invalidate_media_attachment(draft, gist_media.prepare_media(bundle)["descriptor"], at=NOW.isoformat())
        unchanged = deepcopy(draft)
        with pytest.raises(ValueError, match="ordinary human joint review"):
            revisions.record_delegated_joint_media_review(draft, authorization_sha256="a" * 64,
                                                         review_receipt_sha256="b" * 64, policy=policy)
        assert draft == unchanged
        revisions.record_joint_media_review(draft, policy=policy)
    assert revisions.review_is_current(draft, policy=policy)


def test_dashboard_and_sender_deliver_reviewed_cell_exactly(tmp_path, monkeypatch, enabled):  # noqa: F811
    out = tmp_path / "invented-imerg-route.json"
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "LC_ALL": "C", "LANG": "C",
           "NETRC": "/dev/null", "NO_PROXY": "*", "no_proxy": "*", "THEHEAT_TEST_PYTHON": sys.executable}
    policy = current_editorial_policy()
    ran = subprocess.run([node_binary(), "--input-type=module", "-e", ROUTE_JOURNEY, "imerg",
                          str(out), json.dumps(policy)], cwd=ROOT / "dashboard", env=env,
                         capture_output=True, text=True, timeout=300)
    assert ran.returncode == 0, ran.stderr[-4000:]
    route = json.loads(out.read_text())
    assert route["browser_ok"] is True
    assert [(step["name"], step["status"]) for step in route["steps"]] == [
        ("attach", 200), ("attach_repeat", 200), ("text_only_review", 409), ("joint_review", 200),
        ("auto_approve", 409), ("approve", 200)]
    assert route["steps"][1]["revision_unchanged"] is True
    assert route["steps"][3]["review_kind"] == "human_media"
    assert len(route["dispatches"]) == 1
    assert "png_base64" not in route["raw_state"]
    state = {**deepcopy(DEFAULT_STATE), **json.loads(route["raw_state"])}
    draft = next(item for item in state["drafts"] if item["id"] == route["primary"])
    assert revisions.approval_is_current(draft, "manual", policy=policy)
    bundle = draft["review_context"]["two_bot"]["bundle"]
    assert rainfall_observed.claim_failures(draft["text"], bundle, now=NOW) == []
    observed = []

    def source_read(cities, *, target_date, discovery_out, **options):
        assert cities == [] and target_date.isoformat() == "2026-11-15" and options["product"] == "late"
        observed.append(target_date)
        discovery_out["rows"] = [deepcopy(bundle["raw_signal_dump"]["evidence"])]
        return []

    monkeypatch.setattr(gpm_imerg, "_fetch_daily_precip_primary", source_read)
    sender = install_fake_x(monkeypatch)
    inputs = route["dispatches"][0]["inputs"]
    assert inputs == {"mode": "manual_tweet", "text_source": "state", "draft_id": draft["id"],
                      "publish_intent_id": draft["publish_intent_id"]}
    monkeypatch.setenv("DRAFT_ID", inputs["draft_id"])
    monkeypatch.setenv("PUBLISH_INTENT_ID", inputs["publish_intent_id"])
    monkeypatch.setenv("THEHEAT_SENDER_TEXT_SOURCE", inputs["text_source"])
    monkeypatch.delenv("TWEET_TEXT", raising=False)
    with freeze_time(datetime.fromtimestamp(route["clock"] / 1000, UTC)):
        sender.posting.run_manual_tweet(state)
        sender.posting.run_manual_tweet(state)
    assert observed
    assert [call[0] for call in sender.calls] == ["upload", "alt", "create"]
    preview = route["preview"]
    assert sender.calls[0][1] == base64.b64decode(preview["png_base64"])
    assert sender.calls[1][2] == preview["delivery_text"]
    assert sender.calls[2] == ("create", draft["text"], {"media_ids": ["98765"]})
    assert sender.safety.call_count == 1
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    request = {"draft_id": draft["id"], "format": "png", "delivered": True,
               "expected_policy_source_sha256": preview["policy_source_sha256"],
               "expected_preview_runtime_sha256": preview["preview_runtime_sha256"],
               "expected_revision": {**revisions.draft_identity(draft),
                                     "decision_revision": revisions.decision_revision(draft)}}
    with freeze_time(NOW + timedelta(days=5)):
        historical = json.loads(build_preview(request, policy_sha=preview["policy_source_sha256"],
                                              runtime_sha=preview["preview_runtime_sha256"],
                                              read_state=lambda: state, budget=Budget()))
    assert historical["schema_version"] == 6 and historical["attachment"] is False
    assert historical["delivered"]["tweet_id"] == "invented-x-receipt"
    assert historical["png_base64"] == preview["png_base64"]
    assert historical["delivery_text"] == preview["delivery_text"]


def test_sealed_runtime_recreates_exact_cell_bytes_from_embedded_assets(tmp_path):
    from tests.test_graphic_runtime_resources import app, fresh

    bundle = family_bundle("imerg")
    prepared = gist_media.prepare_media(bundle)
    packet = tmp_path / "invented-imerg.json"
    packet.write_text(json.dumps(bundle))
    result = fresh(r'''
import runpy
from hashlib import sha256
from pathlib import Path
loaded = runpy.run_path(sys.argv[1])
assert loaded["PreviewHandler"] is not loaded["UnavailableHandler"]
from src.media import gist_media
rendered = gist_media.prepare_media(json.loads(Path(sys.argv[2]).read_text()))
assert "src.data.gpm_imerg" not in sys.modules
print(json.dumps({"png": sha256(rendered["png"]).hexdigest(), "alt": rendered["delivery_text"],
                  "modules": [m.__file__ for n, m in sys.modules.items() if n.startswith("src.") and m.__file__]}))
''', app(tmp_path), packet)
    assert result["png"] == prepared["descriptor"]["image"]["png_sha256"]
    assert result["alt"] == prepared["delivery_text"]
    assert result["modules"]
    assert all(path.startswith(str(tmp_path / "graphic-runtime.zip") + "/") for path in result["modules"])
