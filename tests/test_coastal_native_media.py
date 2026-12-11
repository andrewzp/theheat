"""Invented NOAA bytes through coastal image preparation, real routes and the fake X SDK."""
import base64
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from io import BytesIO
import json
import os
import subprocess
import sys

from freezegun import freeze_time
from PIL import Image
import pytest

from src.data import coastal_observed
from src.dashboard_preview.preview import build_preview
from src.dashboard_preview.reader import Budget
from src.editorial import revisions
from src.editorial.policy import current_editorial_policy
from src.media import coastal_graphic_adapter, gist_media, gist_hazard_media as hazard
from src.state import DEFAULT_STATE
from tests.gist_hazard_helpers import family_bundle, saved_state, TEXTS
from tests.gist_media_helpers import install_fake_x
from tests.test_coastal_observed_automatic import NOW, STATION, Transport
from tests.test_gist_hazard_journey import ROOT, ROUTE_JOURNEY, node_binary


def test_coastal_recipe_binds_the_exact_pair_and_expires():
    bundle = family_bundle("coastal")
    prepared = gist_media.prepare_media(bundle)
    assert prepared == gist_media.prepare_media(bundle)
    assert prepared["kind"] == hazard.COASTAL
    assert "3.100 m" in prepared["delivery_text"] and "1.000 m" in prepared["delivery_text"]
    assert "preliminary" in prepared["delivery_text"] and "2.100 m above" in prepared["delivery_text"]
    assert "07:24 UTC" in prepared["delivery_text"]
    image = Image.open(BytesIO(prepared["png"]))
    assert image.size == (1200, 1500)
    assert image.getpixel((500, 541)) != image.getpixel((500, 800))
    draft = saved_state("coastal", bundle=bundle)["drafts"][0]
    draft["media_attachment"] = prepared["descriptor"]
    assert gist_media.media_for_draft(draft, now=NOW) == (prepared["png"], prepared["delivery_text"])
    with pytest.raises(hazard.MediaWithheld, match="older than six hours"):
        gist_media.media_for_draft(draft, now=NOW + timedelta(hours=6))
    draft["text"] = TEXTS["coastal"].replace("2.1 m", "1.0 m")
    with pytest.raises(hazard.MediaWithheld, match="text does not match"):
        gist_media.media_for_draft(draft, now=NOW)


def test_coastal_preview_rejects_changed_observed_side_or_synthetic_approval():
    bundle = family_bundle("coastal")
    changed = deepcopy(bundle)
    changed["raw_signal_dump"]["evidence"]["predicted_tide_m"] = 2.0
    with pytest.raises(hazard.MediaWithheld, match="coastal_bundle_changed"):
        gist_media.prepare_media(changed)
    demo = gist_media.prepare_media(bundle, synthetic=True)
    assert "Synthetic" in demo["delivery_text"]
    with pytest.raises(hazard.MediaWithheld, match="demonstrations"):
        gist_media.validate_descriptor(demo["descriptor"], bundle)


def test_coastal_review_refuses_an_inconsistent_chart_context():
    bundle = family_bundle("coastal")
    descriptor = gist_media.prepare_media(bundle)["descriptor"]
    descriptor["source"]["evidence_sha256"] = "a" * 64
    with pytest.raises(hazard.MediaWithheld, match="source binding changed"):
        gist_media.validate_descriptor(descriptor, bundle)


def test_coastal_chart_requires_the_operators_own_joint_review():
    draft = saved_state("coastal")["drafts"][0]
    bundle = draft["review_context"]["two_bot"]["bundle"]
    policy = current_editorial_policy()
    with freeze_time(NOW):
        revisions.invalidate_media_attachment(draft, gist_media.prepare_media(bundle)["descriptor"], at=NOW.isoformat())
        before = deepcopy(draft)
        with pytest.raises(ValueError, match="ordinary human joint review"):
            revisions.record_delegated_joint_media_review(draft, authorization_sha256="a" * 64,
                                                         review_receipt_sha256="b" * 64, policy=policy)
        assert draft == before
        revisions.record_joint_media_review(draft, policy=policy)
        assert revisions.review_is_current(draft, policy=policy)
        draft["review_binding"].update(kind="delegated_media", delegation={"reviewer": "codex", "scope": "one_manual_post",
            "authorization_sha256": "a" * 64, "review_receipt_sha256": "b" * 64})
        assert not revisions.review_is_current(draft, policy=policy)


@pytest.mark.parametrize(("text", "difference", "expected"), [
    ("0 m above predicted tide", 0.5, False),
    ("1 m above predicted tide", 0.5, True),
    ("2.1 m above predicted tide", 2.15, False),
    ("2.2 m above predicted tide", 2.15, True),
    ("about 7 feet above predicted tide", 2.1, True),
    ("1–2.1 m above predicted tide", 2.1, False),
    ("1 – 2.1 m above predicted tide", 2.1, False),
    ("1 to 2.1 m above predicted tide", 2.1, False),
    ("up to about 2.1 m above predicted tide", 2.1, False),
    ("≥ about 2.1 m above predicted tide", 2.1, False),
    ("2.1 m above predicted tide, versus −4 m at the same gauge", 2.1, False),
    ("2.1 m above predicted tide and 2.1001 m above predicted tide", 2.1, False),
    ("2.1 m above predicted tide and .5 ft observed", 2.1, False),
    ("2.1 m above predicted tide, versus 40 cm elsewhere", 2.1, False),
])
def test_coastal_copy_requires_a_single_positive_rounded_residual(text, difference, expected):
    assert coastal_graphic_adapter.text_matches(text, difference) == expected


def test_coastal_preview_holds_if_printed_levels_do_not_subtract_to_residual(monkeypatch):
    transport = Transport()
    transport.observed["data"][-1]["v"] = "3.10049"
    transport.predicted["predictions"][0]["v"] = "1.00051"
    transport.install(monkeypatch.setattr)
    source = coastal_observed.fetch_point(STATION[0], "2026-11-13T07:24:00Z", now=NOW)
    bundle = coastal_observed.build_bundle(source, now=NOW).to_dict()
    assert bundle["headline_metric"]["value"] == 2.1
    with pytest.raises(hazard.MediaWithheld, match="displayed gauge and tide"):
        gist_media.prepare_media(bundle)


@pytest.mark.parametrize("source_changed", [False, True], ids=["qualified", "changed-reread"])
def test_real_coastal_joint_review_and_manual_sender_keep_a_single_exact_image(tmp_path, monkeypatch, source_changed):
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    out = tmp_path / "invented-coastal-route.json"
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "LC_ALL": "C", "LANG": "C",
           "NETRC": "/dev/null", "NO_PROXY": "*", "no_proxy": "*", "THEHEAT_TEST_PYTHON": sys.executable}
    run = subprocess.run([node_binary(), "--input-type=module", "-e", ROUTE_JOURNEY, "coastal",
                          str(out), json.dumps(current_editorial_policy())],
                         cwd=ROOT / "dashboard", env=env, capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, run.stderr[-4000:]
    route = json.loads(out.read_text())
    preview = route["preview"]
    assert route["browser_ok"] and preview["media_kind"] == hazard.COASTAL
    assert [(step["name"], step["status"]) for step in route["steps"]] == [
        ("attach", 200), ("attach_repeat", 200), ("text_only_review", 409), ("joint_review", 200),
        ("auto_approve", 409), ("approve", 200)]
    assert route["steps"][1]["revision_unchanged"]
    assert route["steps"][3]["review_kind"] == "human_media"
    [dispatch] = route["dispatches"]
    assert "png_base64" not in route["raw_state"]
    state = {**deepcopy(DEFAULT_STATE), **json.loads(route["raw_state"])}
    draft = next(row for row in state["drafts"] if row["id"] == route["primary"])
    assert draft["media_attachment"] == preview["media_descriptor"]
    assert revisions.approval_is_current(draft, "manual")
    transport = Transport()
    if source_changed:
        transport.predicted["predictions"][0]["v"] = "2.0"
    transport.install(monkeypatch.setattr)
    fake = install_fake_x(monkeypatch)
    assert dispatch["inputs"] == {
        "mode": "manual_tweet", "draft_id": draft["id"], "text_source": "state",
        "publish_intent_id": draft["publish_intent_id"],
    }
    monkeypatch.setenv("DRAFT_ID", draft["id"])
    monkeypatch.setenv("PUBLISH_INTENT_ID", draft["publish_intent_id"])
    monkeypatch.setenv("THEHEAT_SENDER_TEXT_SOURCE", "state")
    with freeze_time(datetime.fromtimestamp(route["clock"] / 1000, UTC)):
        fake.posting.run_manual_tweet(state)
        fake.posting.run_manual_tweet(state)
    assert transport.coastal_calls
    if source_changed:
        assert not fake.calls and not fake.persisted and not state["publish_ledger"]
        assert fake.safety.call_count == 0
        assert draft["status"] == "pending"
        return
    assert [call[0] for call in fake.calls] == ["upload", "alt", "create"]
    assert fake.calls[0][1] == base64.b64decode(preview["png_base64"])
    assert fake.calls[1][2] == preview["delivery_text"]
    assert fake.calls[2] == ("create", draft["text"], {"media_ids": ["98765"]})
    assert fake.safety.call_count == 1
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
