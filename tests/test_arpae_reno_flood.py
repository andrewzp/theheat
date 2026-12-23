"""The scheduled collector, required model calls and receipt with invented data."""

import base64
from copy import deepcopy
from datetime import UTC, datetime, timedelta
import json
from urllib.parse import urlsplit

from freezegun import freeze_time
import pytest

from src.data import arpae_reno as river
from src.data import _bulletin_http as http
from src.editorial import arpae_reno_story as story, observed_scope
from src.editorial.revisions import approval_is_current
from src.media import arpae_reno_card as card, scheduled_card
from src.orchestrator.sources.arpae_reno_flood import run_arpae_reno_flood
from src.posting.outbox_outcome import delivery_identity
from src.two_bot.evidence_contract import audit_story_bundle
from tests import live_content_harness as h
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401

NOW = datetime(2026, 8, 9, 20, 0, tzinfo=UTC)


def encode(value):
    return json.dumps(value).encode()


def catalogue():
    return [{"id": http.ARPAE_RIVER_VARIABLE, "bcode": "B13215", "trange_pind": 254,
             "trange_p1": 0, "trange_p2": 0, "level_t1": 1, "level_v1": None,
             "level_t2": None, "level_v2": None, "unit": "M"}]


def roster():
    return [{"station": http.ARPAE_RENO_STATION, "sensor": {
        "code": river.STATION_CODE, "geometry": {"type": "Point", "coordinates": [11.625126, 44.673065]},
        "basin": {"code": "0086", "name": "RENO"}, "subbasin": {"code": "0086", "name": "RENO"},
        "hydroinfo": {"hydro_zero": -1.02, "hydro_zero_validity_date": "1998-12-01T00:00:00Z",
                      "thresholds": [12.50, 14.80, 17.0]},
    }}]


def series():
    values = [14.79, *([14.8] * 129), 14.79, 14.65]
    values[60] = 15.68
    start = NOW - len(values) * river.STEP
    return [{"t": story.reading_stamp(start + i * river.STEP), "v": value} for i, value in enumerate(values)]


def record(rows=None, variables=None, sensors=None, now=NOW):
    return river.observed_phase(encode(series() if rows is None else rows), encode(catalogue() if variables is None else variables),
                                encode(roster() if sensors is None else sensors), now)


@pytest.mark.parametrize("case,reason", [
    ("missing", "discontinuous"), ("reordered", "discontinuous"), ("duplicate", "discontinuous"),
    ("future", "outside_window"), ("stale", "stale"), ("at_boundary", "no_recent"),
    ("shallow", "no_recent"), ("short", "no_recent"), ("no_onset", "onset"),
    ("no_value", "invalid_stage"), ("unit", "product_changed"), ("trange", "product_changed"),
    ("sibling", "station_changed"), ("basin", "station_changed"), ("threshold", "datum_changed"),
    ("datum", "datum_changed"), ("two_sensors", "metadata_invalid"),
])
def test_source_refuses_incomplete_or_wrong_same_station_evidence(case, reason):
    rows, variables, sensors, now = series(), catalogue(), roster(), NOW
    sensor = sensors[0]["sensor"]
    if case == "missing":
        del rows[38]
    elif case == "reordered":
        rows[3], rows[4] = rows[4], rows[3]
    elif case == "duplicate":
        rows[3] = rows[4]
    elif case == "future":
        now -= timedelta(minutes=20)
    elif case == "stale":
        now += timedelta(minutes=31)
    elif case == "at_boundary":
        rows[-1]["v"] = 14.8
    elif case == "shallow":
        rows[60]["v"] = 15.29
    elif case == "short":
        for row in rows[1:35]:
            row["v"] = 14.79
    elif case == "no_onset":
        rows[0]["v"] = 14.8
    elif case == "no_value":
        rows[10]["v"] = None
    elif case == "unit":
        variables[0]["unit"] = "M3/S"
    elif case == "trange":
        variables[0]["trange_p2"] = False
    elif case == "sibling":
        sensor["code"] = "13253"
    elif case == "basin":
        sensor["basin"]["name"] = "SAVENA"
    elif case == "threshold":
        sensor["hydroinfo"]["thresholds"][1] = 14
    elif case == "datum":
        sensor["hydroinfo"]["hydro_zero"] = 0
    else:
        sensors += deepcopy(sensors)
    with pytest.raises(river.RenoHeld, match=reason):
        record(rows, variables, sensors, now)


def test_transport_fixed_to_station_and_four_day_date_window():
    url = f"{http.ARPAE_RENO_SERIES}/2026-08-06/2026-08-10"
    http._validate(url, "application/json", 32 * 1024, None)
    for invalid in (url + "?tail=1", url.replace("4467307", "4467293"), url.replace("B13215", "B13216"),
                    url.replace("-10", "-11"), url.replace("-06", "-00"), url.replace("https:", "http:")):
        with pytest.raises(http.BulletinReadError):
            http._validate(invalid, "application/json", 32 * 1024, None)
    with pytest.raises(http.BulletinReadError):
        http._validate(url, "application/json", 32 * 1024 + 1, None)


def test_complete_phase_and_same_bytes_bind_derived_copy_and_chart():
    phase = record()
    assert phase.span == timedelta(hours=32)
    assert phase.peak_cm == 1568
    assert phase.latest.at == NOW - timedelta(minutes=15)
    assert phase.receded == NOW - timedelta(minutes=30)
    assert phase.points[1].cm == river.THRESHOLD_CM
    candidate = story.build_bundle(phase)
    bundle = candidate.to_dict()
    assert len(encode(bundle)) < 2500
    assert audit_story_bundle(candidate).prompt_ready
    assert story.validate_bundle(bundle) == phase
    text = f"{story.body(phase)}\n{river.SOURCE_URL}"
    assert not story.claims_hold(text, bundle, require_source=True)
    assert story.claims_hold(text.replace("88 cm", "88 metres"), bundle, require_source=True)
    assert story.claims_hold(text.replace("readings", "forecast"), bundle, require_source=True)
    png, alt = card.render(bundle)
    assert "32 hours" in alt and "15.68 m" in alt and "14.80 m" in alt and river.LICENSE_URL in alt
    assert card.render(bundle) == (png, alt)
    altered = deepcopy(bundle)
    altered["headline_metric"]["value"] = 101
    assert story.claims_hold(text, altered, require_source=True)
    with pytest.raises(ValueError, match="scheduled_graphic_identity_conflict"):
        scheduled_card.select({"type": story.KIND}, "auto")


@pytest.mark.parametrize("case", [
    "serial", "concurrent", "default_off", "manual", "publication_paused", "autoship_off", "empty", "changed_before_writer",
    "changed_before_sender", "changed_during_upload", "missing_chart", "current_later",
])
def test_real_scheduled_chain(monkeypatch, ordinary_grid_world, case):  # noqa: F811
    transport, state, run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if case == "concurrent" else "0")
    if case == "default_off":
        monkeypatch.delenv(observed_scope.ARPAE_RENO_FLAG, raising=False)
    else:
        monkeypatch.setenv(observed_scope.ARPAE_RENO_FLAG, "1")
    if case == "manual":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    if case == "publication_paused":
        monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "0")
    if case == "autoship_off":
        monkeypatch.setenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "0")
    monkeypatch.setattr(module, "run_arpae_reno_flood", run_arpae_reno_flood)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *args: None)
    run["started_at"] = NOW.isoformat()

    phase = record()
    bundle = story.build_bundle(phase)
    body = story.body(phase)
    text = f"{body}\n{river.SOURCE_URL}"
    png, alt = card.render(bundle.to_dict())
    models.copies[story.KIND] = body
    raw = series()
    if case == "empty":
        for item in raw:
            item["v"] = 14.65
    read_calls, media_calls = [], []
    revised = False

    def get(url, timeout, *, media_type, limit, params):
        nonlocal revised
        assert timeout > 0 and media_type == "application/json" and params is None
        if url == http.ARPAE_VARIABLES:
            read_calls.append("variables")
            return encode(catalogue())
        if url == http.ARPAE_RIVER_SENSORS:
            read_calls.append("sensors")
            rows = roster()
            if revised:
                rows[0]["sensor"]["hydroinfo"]["thresholds"][1] = 14.81
            return encode(rows)
        assert url == f"{http.ARPAE_RENO_SERIES}/2026-08-06/2026-08-10"
        if case == "changed_before_writer" and "series" in read_calls:
            revised = True
        read_calls.append("series")
        return encode(raw)

    monkeypatch.setattr(http, "_request_page", get)
    real_send = transport.send

    def respond(adapter, request, **options):
        nonlocal revised
        if request.url in {"https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE}:
            step = urlsplit(request.url).path.rsplit("/", 1)[1]
            media_calls.append(step)
            envelope = json.loads(transport.gist["state.json"])["publish_ledger"][bundle.event_id]
            assert envelope["phase"] == "submitted"
            assert envelope["delivery_identity"] == delivery_identity(text, png, alt)
            value = json.loads(request.body)
            if step == "upload":
                assert base64.b64decode(value["media"], validate=True) == png
                if case == "changed_during_upload":
                    revised = True
                return h._reply(request, 200, encode({"data": {"id": "98765", "size": len(png)}}))
            if step == "metadata":
                assert value == {"id": "98765", "metadata": {"alt_text": {"text": alt}}}
                return h._reply(request, 200, b'{"data":{"id":"98765"}}')
            assert value == {"text": text, "media": {"media_ids": ["98765"]}}
        return real_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", respond)
    with freeze_time(NOW, tick=True):
        assert module.run_alerts(state, run) is state
    if case in {"default_off", "manual", "publication_paused", "autoship_off", "empty", "changed_before_writer"}:
        assert not state["drafts"] and not models.stages() and not media_calls
        expected = {"empty": ["series"], "changed_before_writer": ["series", "variables", "sensors"] * 2}
        assert read_calls == expected.get(case, [])
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], (state.get("suppressions"), [(x["source"], x.get("note"), x.get("promoted")) for x in run["sources"]], read_calls)
    [draft] = state["drafts"]
    assert draft["text"] == text and approval_is_current(draft, "auto")
    retained = draft["review_context"]["two_bot"]["bundle"]
    assert draft["review_context"][card.RECIPE] == card.prepare(retained, text)
    if case == "changed_before_sender":
        revised = True
    if case == "missing_chart":
        draft["review_context"].pop(card.RECIPE)
    at = NOW + timedelta(minutes=2)
    if case == "current_later":
        at = NOW + timedelta(hours=1)
        raw += [{"t": story.reading_stamp(NOW + i * river.STEP), "v": 14.65} for i in range(5)]
    send(monkeypatch, ordinary_grid_world, at=at)
    row = state.get("publish_ledger", {}).get(bundle.event_id, {})
    if case in {"serial", "concurrent", "current_later"}:
        assert media_calls == ["upload", "metadata", "tweets"], draft.get("post_error")
        assert row["phase"] == "confirmed" and draft["status"] == "posted"
        send(monkeypatch, ordinary_grid_world, at=at + timedelta(minutes=1))
        assert media_calls == ["upload", "metadata", "tweets"]
    else:
        assert not transport.x_posts
        if case == "changed_during_upload":
            assert media_calls == ["upload", "metadata"]
            assert row["phase"] == "not_sent" and row["delivery_outcome"]["proof"] == "create_not_attempted"
        else:
            assert not media_calls
    expected_stages = ["writer", "safety", "fact_check", "critic"]
    if case == "current_later":
        expected_stages.append("safety")  # The sender refreshes safety after the short cache expires.
    assert models.stages() == expected_stages
