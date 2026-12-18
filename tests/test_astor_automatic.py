"""Exact observed Astor crossing through draft checks, chart and X wire fixtures."""
import base64
from copy import deepcopy
from datetime import datetime, timedelta
from io import BytesIO
import json
from urllib.parse import urlsplit

from freezegun import freeze_time
from PIL import Image
import pytest

from src.data import nwps_observed_stage as story, river_gauges
from src.editorial.revisions import approval_is_current
from src.media import astor_river_card as card
from src.orchestrator import posting
from src.orchestrator.candidate_budget import CandidateBudget
from src.orchestrator.sources.river_gauges import run_river_gauges
from src.orchestrator.triage_queue import _drain_and_write_triage_queue
from src.posting.outbox_outcome import delivery_identity
from src.voice import safety
from tests import live_content_harness as h
from tests.test_nwps_observed_stage import NOW, STAMP, _status
from tests.test_usgs_water_data import LATEST, SERIES, _page, _reading, _series

STATION = "02236125"
POINT = datetime.fromisoformat(STAMP)
COPY = ("The St. Johns River reached major flood stage at Astor, Florida, on Dec 1, "
        "with a preliminary reading of 4.18 ft against a 4-ft threshold.")
CITATION = "https://water.noaa.gov/gauges/astf1"
UPLOAD = "https://api.x.com/2/media/upload"
DESCRIPTION = "https://api.x.com/2/media/metadata"
MEDIA_ID = "98765"


class Transport(h.Transport):
    def __init__(self):
        super().__init__()
        self.report = _status(STATION, height=4.18)
        self.report["lid"] = "ASTF1"
        self.report["flood"]["categories"] = {"minor": {"stage": 2.3}, "moderate": {"stage": 3}, "major": {"stage": 4}}
        self.hydrograph = {"primaryName": "Stage", "primaryUnits": "ft", "pedts": "HGIRG", "data": [
            {"validTime": (POINT - timedelta(hours=offset)).isoformat(), "primary": 3.25}
            for offset in range(26, 0, -1)
        ] + [{"validTime": STAMP, "primary": 4.18}]}
        self.media_calls = []
        self.expected_png = self.expected_alt = None
        self.update_during_description = None

    def send(self, adapter, request, **options):
        parts = urlsplit(request.url)
        url = f"{parts.scheme}://{parts.netloc}{parts.path}"
        if request.method == "GET" and url in {SERIES, LATEST, story._ASTOR_SERIES_URL,
                                                river_gauges.FLOOD_URL.format(site_id=STATION)}:
            assert "Authorization" not in request.headers
            payload = {
                SERIES: _page(_series(STATION, "invented-series")),
                LATEST: _page(_reading(STATION, "invented-series", "invented-point", time=STAMP, value="4.18")),
                story._ASTOR_SERIES_URL: self.hydrograph,
                river_gauges.FLOOD_URL.format(site_id=STATION): self.report,
            }[url]
            return h._reply(request, 200, json.dumps(payload).encode())
        if request.method == "POST" and request.url in {UPLOAD, DESCRIPTION, h.X_CREATE}:
            self.media_calls.append(request.url)
            body = json.loads(request.body)
            if url == UPLOAD:
                assert body["media_category"] == "tweet_image"
                assert base64.b64decode(body["media"], validate=True) == self.expected_png
                return h._reply(request, 200, json.dumps({"data": {"id": MEDIA_ID, "size": len(self.expected_png)}}).encode())
            if url == DESCRIPTION:
                assert body == {"id": MEDIA_ID, "metadata": {"alt_text": {"text": self.expected_alt}}}
                if self.update_during_description:
                    self.update_during_description()
                return h._reply(request, 200, json.dumps({"data": {"id": MEDIA_ID}}).encode())
            assert body == {"text": COPY + "\n" + CITATION, "media": {"media_ids": [MEDIA_ID]}}
        return super().send(adapter, request, **options)


@pytest.fixture
def world(monkeypatch, fresh_state):
    for key, value in {
        **h.MODEL_ENV,
        "THEHEAT_OBSERVED_WEATHER_ONLY": "1", "THEHEAT_USGS_WATER_DATA_V1": "0", story.FLAG: "0",
        story.ASTOR_AUTO_FLAG: "1", "GITHUB_EVENT_NAME": "schedule", "GITHUB_REF": "refs/heads/main",
        "THEHEAT_TRIAGE_ENABLED": "0", "THEHEAT_REFILL_ENABLED": "0", "THEHEAT_MAX_DRAFTS_PER_CYCLE": "1",
        "THEHEAT_AUTOMATIC_SELECTION_ONLY": "0", "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED": "1",
        "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1", "THEHEAT_AUTOMATIC_PUBLICATION_EPOCH": "invented-astor-epoch",
        "THEHEAT_PRODUCTION_PAUSED": "0",
    }.items():
        monkeypatch.setenv(key, value)
    transport = Transport()
    transport.install(monkeypatch.setattr)
    models = h.ModelScript(copy=COPY)
    models.install(monkeypatch.setattr)
    monkeypatch.setattr(safety, "GEMINI_API_KEY", h.INVENTED_TOKEN)
    monkeypatch.setattr(safety, "_SAFETY_CACHE", type(safety._SAFETY_CACHE)())
    monkeypatch.setattr(posting, "run_safety_pipeline", safety.run_safety_pipeline)
    return transport, fresh_state, models


def collect(world):
    _, state, _ = world
    run = {"id": "invented-astor", "mode": "alerts", "sources": []}
    with freeze_time(NOW, tick=True):
        run_river_gauges(state, run)
        used = _drain_and_write_triage_queue(state, run, candidate_budget=CandidateBudget(operation="alerts", limit=1))
    return used, run["sources"][0]


def send(monkeypatch, world, *, at=NOW + timedelta(minutes=2)):
    from src.posting import twitter

    transport, state, _ = world
    transport.gist = {"state.json": json.dumps(state)}
    monkeypatch.setattr("src.state.GIST_ID", h.GIST_ID)
    monkeypatch.setattr("src.state.GITHUB_TOKEN", h.INVENTED_TOKEN)
    for key in ("API_KEY", "API_SECRET", "ACCESS_TOKEN", "ACCESS_SECRET"):
        monkeypatch.setattr(twitter, key, h.INVENTED_TOKEN)
    with freeze_time(at, tick=True):
        posting.process_due_drafts(state, {"sources": []})


@pytest.mark.parametrize("case", ["confirmed", "changed_after_upload", "withdrawn_after_upload", "missing_recipe", "duplicate",
                                  "new_episode_in_store", "removed_marker_in_store", "no_longer_pending", "paused_after_upload", "policy_disabled_in_store"])
def test_crossing_reaches_checked_automatic_send_and_bound_graphic(monkeypatch, world, case, tmp_path):
    from src.two_bot.types import StoryBundle

    transport, state, models = world
    used, record = collect(world)
    assert used == record["promoted"] == 1
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    [draft] = state["drafts"]
    assert draft["text"] == COPY + "\n" + CITATION
    assert draft["event_id"] == "astor_major_stage_20261201T210500000000Z"
    assert draft["approval_mode"] == "auto" and approval_is_current(draft, "auto")
    bundle = StoryBundle(**draft["review_context"]["two_bot"]["bundle"])
    png, alt = card.render(bundle)
    assert Image.open(BytesIO(png)).size == (1200, 1500)
    assert "4.18 feet" in alt and "4 feet" in alt and "ASTF1" in alt
    assert card.render(deepcopy(bundle)) == (png, alt)
    transport.expected_png, transport.expected_alt = png, alt
    if case == "confirmed":
        (tmp_path / "invented-astor-chart.png").write_bytes(png)
    if case == "changed_after_upload":
        transport.update_during_description = lambda: transport.hydrograph["data"][1].update(primary=3.5)
    if case == "withdrawn_after_upload":
        transport.update_during_description = lambda: monkeypatch.setenv(story.ASTOR_AUTO_FLAG, "0")
    if case == "paused_after_upload":
        transport.update_during_description = lambda: monkeypatch.setenv("THEHEAT_PRODUCTION_PAUSED", "1")
    if case in {"new_episode_in_store", "removed_marker_in_store", "no_longer_pending", "policy_disabled_in_store"}:
        def change_persisted_state():
            stored = json.loads(transport.gist["state.json"])
            if case == "new_episode_in_store":
                stored["posted_events"].append("astor_major_stage_20261201T200500000000Z")
            elif case == "removed_marker_in_store":
                stored["drafts"][0].pop("autoship_on_critic_pass")
            elif case == "no_longer_pending":
                stored["drafts"][0]["status"] = "approved"
            else:
                stored["drafts"][0]["approval_policy"]["can_auto_approve"] = False
            transport.gist["state.json"] = json.dumps(stored)

        transport.update_during_description = change_persisted_state
    if case == "missing_recipe":
        draft["review_context"].pop(card.RECIPE)
    send(monkeypatch, world)
    receipt = state["publish_ledger"].get(draft["event_id"], {})
    if case in {"confirmed", "duplicate"}:
        assert transport.media_calls == [UPLOAD, DESCRIPTION, h.X_CREATE]
        assert receipt["phase"] == "confirmed"
        assert receipt["delivery_identity"] == delivery_identity(draft["text"], png, alt)
        if case == "duplicate":
            assert collect(world)[0] == 0
            assert models.stages().count("writer") == 1
            send(monkeypatch, world)
            assert transport.media_calls.count(h.X_CREATE) == 1
    elif case != "missing_recipe":
        assert transport.media_calls == [UPLOAD, DESCRIPTION]
        assert receipt["phase"] == "not_sent" and not transport.x_posts
        assert receipt["delivery_outcome"]["media_state"] == "uploaded_unattached"
    else:
        assert not receipt and not transport.media_calls


@pytest.mark.parametrize("scenario", ["ongoing", "interrupted_reset", "forecast", "no_gauge_agreement", "explicit_off", "manual_dispatch",
                                      "global_off", "autoship_off", "missing_epoch", "retired_epoch"])
def test_story_refuses_weak_or_unauthorized_inputs_before_writer(world, monkeypatch, scenario):
    transport, state, models = world
    if scenario == "global_off":
        monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "0")
    if scenario == "autoship_off":
        monkeypatch.setenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "0")
    if scenario == "missing_epoch":
        monkeypatch.delenv("THEHEAT_AUTOMATIC_PUBLICATION_EPOCH")
    if scenario == "retired_epoch":
        state["publication_control"] = {"retired_epochs": ["invented-astor-epoch"]}
    if scenario == "ongoing":
        for row in transport.hydrograph["data"][:-1]:
            row["primary"] = 4.1
    if scenario == "interrupted_reset":
        del transport.hydrograph["data"][10]
    if scenario == "forecast":
        transport.hydrograph["issuedTime"] = STAMP
    if scenario == "no_gauge_agreement":
        transport.hydrograph["data"][-1]["primary"] = 4.25
    if scenario == "explicit_off":
        monkeypatch.setenv(story.ASTOR_AUTO_FLAG, "0")
        monkeypatch.setenv("THEHEAT_USGS_WATER_DATA_V1", "1")
        monkeypatch.setenv(story.FLAG, "1")
    if scenario == "manual_dispatch":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
        monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "1")
        monkeypatch.setenv("THEHEAT_USGS_WATER_DATA_V1", "1")
        monkeypatch.setenv(story.FLAG, "1")
    assert collect(world)[0] == 0
    assert not state["drafts"] and not models.stages() and not transport.media_calls
