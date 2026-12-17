"""The confirmed receipt's older recipe remains an inspection-only artifact."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess

import pytest

from src.dashboard_preview.errors import PreviewError
from src.dashboard_preview.preview import build_preview
from src.dashboard_preview.reader import Budget
from src.editorial import revisions
from src.media import gist_media
from src.media.gist_hazard_media import MediaWithheld
from tests.gist_hazard_helpers import CLOCKS, saved_state
from tests.test_gist_hazard_journey import ROOT, node_binary
from tests.test_nwps_major_forecasts import journey  # noqa: F401
from tests.test_nwps_retained_preview import saved_capture  # noqa: F401

PROFILES = json.loads((ROOT / "dashboard/lib/delivered-renderer-profiles.json").read_text())
CANVAS = "src/media/gist_hazard_media.py"
REVISIONS = "src/editorial/revisions.py"
MANIFEST = json.loads((ROOT / "dashboard/lib/graphic-runtime-manifest.json").read_text())


def render(state, draft, *, delivered=False, store=None):
    policy, runtime = MANIFEST["identity"]["policy_source_sha256"], MANIFEST["runtime_sha256"]
    request = {"draft_id": draft["id"], "format": "png", "expected_policy_source_sha256": policy,
               "expected_preview_runtime_sha256": runtime,
               "expected_revision": {**revisions.draft_identity(draft),
                                     "decision_revision": revisions.decision_revision(draft)}}
    if delivered:
        request["delivered"] = True
    value = json.loads(build_preview(request, policy_sha=policy, runtime_sha=runtime,
                                     read_state=lambda: state, budget=Budget(), store=store))
    return request, value


def set_receipt(state, draft, at):
    state["publish_ledger"][draft["event_id"]] = {
        **revisions.draft_identity(draft), "phase": "confirmed", "tweet_id": "invented_old_recipe",
        "at": at, "confirmed_at": at, "text": draft["text"],
    }
    draft["status"] = "posted"


@pytest.mark.parametrize("change", [
    "pins", "mixed_profiles", "codec", "png", "alt", "source", "receipt", "conflicting_receipt", "conflicting_phase", "draft_receipt_conflict",
])
def test_confirmation_never_grants_an_unverified_older_recipe(change):
    state = saved_state("pm25")
    draft = state["drafts"][0]
    bundle = draft["review_context"]["two_bot"]["bundle"]
    attached = gist_media.prepare_media(bundle)["descriptor"]
    pins = attached["renderer"]["files"]
    files = PROFILES["profiles"][0]["files"]
    pins.update({path: files[path] for path in files if path in pins})
    if change == "pins":
        pins[CANVAS] = "a" * 64
    elif change == "mixed_profiles":
        assert pins[REVISIONS] != PROFILES["current"][REVISIONS]
        pins[REVISIONS] = PROFILES["current"][REVISIONS]
    elif change == "codec":
        pins["src/media/canonical_png.py"] = "a" * 64
    elif change == "png":
        attached["image"]["png_sha256"] = "a" * 64
    elif change == "alt":
        attached["description"]["full_sha256"] = "a" * 64
    elif change == "source":
        attached["source"]["evidence_sha256"] = "a" * 64
    draft["media_attachment"] = attached
    set_receipt(state, draft, CLOCKS["pm25"][0])
    want = "media_hold"
    if change == "receipt":
        state["publish_ledger"][draft["event_id"]]["phase"] = "submitted"
        want = "draft_unavailable"
    if change == "conflicting_receipt":
        receipt = state["publish_ledger"][draft["event_id"]]
        receipt["attempt_conflicts"] = [{**receipt, "tweet_id": "another_invented_recipe_id"}]
        want = "draft_unavailable"
    if change == "conflicting_phase":
        receipt = state["publish_ledger"][draft["event_id"]]
        receipt["attempt_conflicts"] = [{**receipt, "phase": "submitted"}]
        want = "draft_unavailable"
    if change == "draft_receipt_conflict":
        draft["tweet_id"] = "another_invented_recipe_id"
        want = "draft_unavailable"
    with pytest.raises(PreviewError) as error:
        render(state, draft, delivered=True)
    assert error.value.code == want


def test_older_river_delivered_image_rebuilds_without_relaxing_the_attachment_guard(saved_capture, tmp_path):  # noqa: F811
    state, _, store, _ = saved_capture
    draft = state["drafts"][0]
    _, first = render(state, draft, store=store)
    descriptor = deepcopy(first["media_descriptor"])
    descriptor["binding"]["canvas_sha256"] = PROFILES["profiles"][0]["files"][CANVAS]
    draft["media_attachment"] = descriptor
    set_receipt(state, draft, draft["created_at"])
    before = deepcopy(state)
    request, delivered = render(state, draft, delivered=True, store=store)
    assert delivered["media_descriptor"] == descriptor
    assert delivered["png_base64"] == first["png_base64"]
    assert delivered["delivery_text"] == first["delivery_text"]
    assert delivered["publication_approved"] is delivered["attachment"] is False
    assert state == before
    with pytest.raises(MediaWithheld, match="renderer changed"):
        gist_media.validate_descriptor(descriptor, draft["review_context"]["two_bot"]["bundle"],
                                       review_context=draft["review_context"])

    output = tmp_path / "history.json"
    output.write_text(json.dumps({"request": request, "value": delivered}))
    program = """
import fs from "node:fs"; import assert from "node:assert/strict";
import {validateGraphicResponse, validRiverMediaShape} from "./dashboard/lib/graphic-preview.js";
import manifest from "./dashboard/lib/graphic-runtime-manifest.json" with {type:"json"};
const {request,value}=JSON.parse(fs.readFileSync(process.argv[1]));
assert.equal(await validateGraphicResponse(value,request,manifest),value);
assert.equal(validRiverMediaShape(value.media_descriptor,manifest),false);
"""
    result = subprocess.run([node_binary(), "--input-type=module", "-e", program, str(output)],
                            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("recipe", ["34ceddf0", "fc249318", "c7a2623d", "e853b2ed"])
def test_previous_pm25_recipe_is_reproducible_for_inspection_only(tmp_path, recipe):
    state = saved_state("pm25")
    draft = state["drafts"][0]
    bundle = draft["review_context"]["two_bot"]["bundle"]
    _, active = render(state, draft)
    prior = deepcopy(active["media_descriptor"])
    pins = prior["renderer"]["files"]
    profile = next(item for item in PROFILES["profiles"] if item["commit"] == recipe)
    pins.update({path: value for path, value in profile["files"].items() if path in pins})
    assert prior != active["media_descriptor"]
    draft["media_attachment"] = prior
    set_receipt(state, draft, CLOCKS["pm25"][0])
    before = deepcopy(state)
    request, rendered = render(state, draft, delivered=True)
    assert rendered["media_descriptor"] == prior
    assert rendered["png_base64"] == active["png_base64"]
    assert rendered["delivery_text"] == active["delivery_text"]
    assert rendered["publication_approved"] is rendered["attachment"] is False
    assert state == before
    with pytest.raises(MediaWithheld, match="render profile changed"):
        gist_media.validate_descriptor(prior, bundle)

    output = tmp_path / "pm25-receipt.json"
    output.write_text(json.dumps({"request": request, "rendered": rendered}))
    code = """
import fs from "node:fs"; import assert from "node:assert/strict";
import {validateGraphicResponse} from "./dashboard/lib/graphic-preview.js";
import manifest from "./dashboard/lib/graphic-runtime-manifest.json" with {type:"json"};
const {request,rendered}=JSON.parse(fs.readFileSync(process.argv[1]));
assert.equal(await validateGraphicResponse(rendered,request,manifest),rendered);
const {delivered,...attachable}=rendered, {delivered:saved,...ordinary}=request;
await assert.rejects(() => validateGraphicResponse({...attachable,schema_version:4,
  posting_window:{status:"current",code:null,reason:null,checked_at:delivered.confirmed_at}},ordinary,manifest));
"""
    result = subprocess.run([node_binary(), "--input-type=module", "-e", code, str(output)],
                            cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
