from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from src.commands.schema import utc_text
from src.dashboard_preview.errors import PreviewError
from src.dashboard_preview.preview import build_preview
from src.dashboard_preview.reader import Budget
from src.editorial import nino12_monthly_story as story
from src.editorial.policy import current_editorial_policy
from src.editorial.revisions import decision_revision, draft_identity, fingerprint, initialize_revision, text_hash
from src.media import gist_media
from src.media.gist_hazard_media import MediaWithheld
from src.two_bot.bundle_capture import capture_bundle
from tests.nino12_fixtures import archive
from tests.test_nino12_observed_report import MONTH, NOW

ROOT = Path(__file__).resolve().parents[1]


def saved_nomination(raw=None):
    raw = archive(MONTH) if raw is None else raw
    bundle = story._bundle_from_table(raw, f"{story.LINEAGE_PREFIX}{MONTH:%Y-%m}",
                                     captured_at=utc_text(NOW), month=MONTH)
    assert bundle is not None
    copy = story.expected_copy(bundle)
    assert copy is not None
    saved = capture_bundle(bundle).payload()
    policy = current_editorial_policy()
    assert policy is not None
    policy["flags"]["observed_weather_only"] = True
    draft = {"id": "invented-saved-noaa", "event_id": bundle.event_id, "type": bundle.signal_kind, "status": "pending",
             "content_revision": 1, "text": copy, "review_context": {"two_bot": {
                 "bundle": saved, "reviewed_bundle_sha256": fingerprint(saved), "reviewed_text_sha256": text_hash(copy),
                 "reviewed_policy_sha256": fingerprint(policy),
                 "fact_check": {"passed": True}, "critic": {"passed": True, "verdict": "PASS"}}}}
    initialize_revision(draft, at=utc_text(NOW), policy=policy)
    assert draft["review_binding"]["kind"] == "model"
    return {"drafts": [draft]}


def preview_request(state):
    manifest = json.loads((ROOT / "dashboard/lib/graphic-runtime-manifest.json").read_text())
    draft = state["drafts"][0]
    return {"format": "png", "draft_id": draft["id"], "expected_revision": {**draft_identity(draft), "decision_revision": decision_revision(draft)},
            "expected_policy_source_sha256": manifest["identity"]["policy_source_sha256"],
            "expected_preview_runtime_sha256": manifest["runtime_sha256"]}


def preview(state, request, **options):
    return build_preview(request, policy_sha=request["expected_policy_source_sha256"],
                         runtime_sha=request["expected_preview_runtime_sha256"], budget=Budget(),
                         **{"read_state": lambda: state, **options})


@pytest.mark.parametrize("change", ["copy", "retained_report", "product", "prior_departure", "mixed"])
def test_noaa_workbench_refuses_unqualified_or_mixed_requests(change, monkeypatch):
    state = saved_nomination()
    draft = state["drafts"][0]
    evidence = draft["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["evidence"]
    if change == "copy":
        draft["text"] += " Ocean conditions are worsening."
    elif change == "retained_report":
        evidence["report_sha256"] = "a" * 64
    elif change == "product":
        evidence["source_product"] = "other"
    elif change == "prior_departure":
        draft["review_context"]["two_bot"]["bundle"]["historical_context"]["previous_departure_c"] = 1.1
    elif change == "mixed":
        draft["review_context"]["two_bot"]["bundle"]["signal_kind"] = "regional_sst_anomaly"
    request = preview_request(state)
    if change == "mixed":
        request["format"] = "png"
        request["retained_input_sha256"] = "a" * 64
        monkeypatch.setattr("src.media.gist_media.prepare_media", lambda *_a, **_k: pytest.fail("unqualified store access"))
    monkeypatch.setattr("src.dashboard_preview.preview.render_svg", lambda **_: pytest.fail("unqualified render"))
    with pytest.raises(PreviewError) as error:
        preview(state, request)
    assert error.value.code == "graphic_unavailable"


def test_noaa_source_change_during_render_withholds_the_png():
    before = saved_nomination()
    after = deepcopy(before)
    evidence = after["drafts"][0]["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["evidence"]
    evidence["table_sha256"] = "f" * 64
    reads = iter([before, after])
    with pytest.raises(PreviewError) as error:
        preview(before, preview_request(before), read_state=lambda: next(reads))
    assert error.value.code == "stale_preview"


def test_sealed_runtime_renders_without_the_local_report_or_model_packages(tmp_path):
    state = saved_nomination()
    fixture = tmp_path / "preview-input.json"
    request = preview_request(state)
    fixture.write_text(json.dumps({"state": state, "request": request}))
    code = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from src.dashboard_preview.preview import build_preview
from src.dashboard_preview.reader import Budget
value = json.loads(Path(sys.argv[2]).read_bytes())
r = value["request"]
result = json.loads(build_preview(r, policy_sha=r["expected_policy_source_sha256"],
    runtime_sha=r["expected_preview_runtime_sha256"], read_state=lambda: value["state"], budget=Budget()))
details = result["media_descriptor"]
assert details["template"] == "nino12_monthly_comparator" and not result["attachment"]
assert "src.storage.retained_reports" not in sys.modules and "src.two_bot.pipeline" not in sys.modules
"""
    result = subprocess.run([sys.executable, "-I", "-c", code, str(ROOT / "dashboard/graphic-runtime.zip"),
                             str(fixture)], check=False, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("revision_pin", [
    # NOAA preview stage 83aa7397 and reviewed release 83e769fd.
    "ad1f6c4b45be9573aef270ae06524ea331913ae9d4dcf14f5ecb2201e95615be",
    "5f1bb2b7d94b36d446abb1e012391499f3eaf7c454881078df7df0b2dc287944",
])
def test_previous_noaa_recipe_is_readable_only_with_an_exact_receipt(tmp_path, revision_pin):
    state = saved_nomination()
    draft = state["drafts"][0]
    draft["created_at"] = utc_text(NOW)
    active = json.loads(preview(state, preview_request(state)))
    previous = deepcopy(active["media_descriptor"])
    # The two historical renderers differ only in the pinned revision code.
    previous["renderer"]["files"].update({
        "src/editorial/revisions.py": revision_pin,
        "src/media/gist_hazard_media.py": "cf4d4a7dbd8511cb6aab3d710bc24a5e4368e883221462173932161e0887973c",
        "src/media/gist_media.py": "a2c5d96287386c15ecce4811e6244a30a1947f72b00927bb1add6870b0ac97f0",
    })
    with pytest.raises(MediaWithheld, match="render profile changed"):
        gist_media.validate_descriptor(previous, draft["review_context"]["two_bot"]["bundle"])

    draft.update(status="posted", tweet_id="invented_noaa_receipt", media_attachment=previous)
    state["publish_ledger"] = {draft["event_id"]: {
        **draft_identity(draft), "phase": "confirmed", "tweet_id": draft["tweet_id"], "confirmed_at": utc_text(NOW),
    }}
    before = deepcopy(state)
    request = {**preview_request(state), "delivered": True}
    delivered = json.loads(preview(state, request))
    assert delivered["media_descriptor"] == previous
    for key in ("png_base64", "delivery_text", "expanded_description", "source_context"):
        assert delivered[key] == active[key]
    assert not delivered["attachment"] and not delivered["publication_approved"]
    assert state == before

    payload = tmp_path / "previous-noaa.json"
    payload.write_text(json.dumps({"request": request, "delivered": delivered}))
    code = """
import fs from "node:fs"; import assert from "node:assert/strict";
import {validateGraphicResponse} from "./dashboard/lib/graphic-preview.js";
import manifest from "./dashboard/lib/graphic-runtime-manifest.json" with {type:"json"};
const {request,delivered}=JSON.parse(fs.readFileSync(process.argv[1]));
assert.equal(await validateGraphicResponse(delivered,request,manifest),delivered);
const {delivered:receipt,...ordinary}=delivered, {delivered:old,...attachment}=request;
await assert.rejects(() => validateGraphicResponse({...ordinary,schema_version:4,
  posting_window:{status:"current",code:null,reason:null,checked_at:receipt.confirmed_at}},attachment,manifest));
"""
    result = subprocess.run(["node", "--input-type=module", "-e", code, str(payload)], cwd=ROOT,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
