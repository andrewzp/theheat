"""Exercise the ordinary collector with invented WIS2 reads and no paid work."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import sys
import base64
import json
from urllib.parse import urlsplit
from types import SimpleNamespace
from io import BytesIO

from freezegun import freeze_time
import pytest
import requests

from tests.live_content_harness import _reply, trap_network

from src.data import _bulletin_http as http, wis2_french_synop as synop
from src.orchestrator.sources.wis2_french_synop import run_wis2_french_synop
from src.editorial import wis2_wind_story as story
from src.media import wis2_wind_card as card
from tests import live_content_harness as h
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401

NOW = datetime(2026, 8, 9, 22, 29, tzinfo=UTC)
HOUR = NOW.replace(minute=0)
ETAG = '"' + "0123456789abcdef" * 2 + '"'
BUFR = b"BUFR" + (24).to_bytes(3, "big") + bytes(13) + b"7777"


def listing(params, *, status):
    prefix = params["prefix"]
    one = ("<Contents><Key>" + prefix + ".bufr4</Key>"
           f"<LastModified>2026-08-09T22:05:00Z</LastModified><ETag>{ETAG}</ETag><Size>24</Size></Contents>")
    two = one.replace(".bufr4", ".123456")
    objects = {"empty": "", "revision": one + two}.get(status, one)
    rows = objects.count("<Contents>")
    return (f'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
            f'<Name>wis2globalcache</Name><Prefix>{prefix}</Prefix><KeyCount>{rows}</KeyCount>'
            f'<MaxKeys>3</MaxKeys><IsTruncated>{"true" if status == "truncated" else "false"}</IsTruncated>'
            f'{objects}</ListBucketResult>').encode()


@pytest.mark.parametrize("scenario", [
    "off", "manual", "clean", "strong", "revision", "incomplete", "altered",
    "changed_during_alt", "copy_changed", "repeated", "critic_off",
    "older_than_autoship", "age_crosses_during_alt", "past_receipt_without_draft",
    "past_receipt_during_alt", "past_no_send_during_alt",
])
@pytest.mark.parametrize("concurrent", [False, True])
def test_real_alerts_run_records_only_qualified_observations(monkeypatch, ordinary_grid_world, concurrent, scenario):  # noqa: F811
    transport, state, run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", str(int(concurrent)))
    monkeypatch.setenv("THEHEAT_CRITIC_ENABLED", "0" if scenario == "critic_off" else "1")
    monkeypatch.setenv("THEHEAT_WRITER_SAMPLES", "3")
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv(synop.FLAG, "0" if scenario == "off" else "1")
    if scenario == "manual":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *args: None)
    monkeypatch.setattr(module, "run_wis2_french_synop", run_wis2_french_synop)
    monkeypatch.setitem(sys.modules, "eccodes", SimpleNamespace(CodesInternalError=RuntimeError))
    requests = []
    media_calls = []
    changed = False
    refusal_before_writer = {"older_than_autoship", "past_receipt_without_draft"}
    story_cases = {
        *refusal_before_writer, "strong", "changed_during_alt", "copy_changed", "repeated", "critic_off",
        "age_crosses_during_alt", "past_receipt_during_alt", "past_no_send_during_alt",
    }
    draft_cases = story_cases - {"copy_changed", "critic_off"} - refusal_before_writer
    older_event = story.event_id(HOUR - timedelta(hours=2))
    older_receipt = {"phase": "confirmed", "tweet_id": "12345", "at": (NOW - timedelta(hours=2)).isoformat()}
    if scenario in {"older_than_autoship", "age_crosses_during_alt"}:
        monkeypatch.setenv("THEHEAT_AUTOSHIP_MAX_AGE_H", "1")
    if scenario == "past_receipt_without_draft":
        state["publish_ledger"] = {older_event: older_receipt}

    def read(url, remaining, *, media_type, limit, params):
        assert 0 < remaining <= synop.COLLECTION_SECONDS
        requests.append((url, params))
        if media_type == "application/xml":
            station = params["prefix"].split("-")[-1].split("_")[0]
            status = {"revision": "revision", "incomplete": "truncated"}.get(scenario, "clean")
            return listing(params, status=status if station == "07600" else "clean")
        assert params == {"etag": ETAG}
        return BUFR[:-1] if scenario == "altered" and "07600" in url else BUFR

    def decode(ec, message, station, hour, url):
        assert message == BUFR and hour == HOUR
        severity = 28.0 if scenario in story_cases else 15.0
        return synop.Gust(station, hour, 10.0, severity, url, ("b" if changed else "a") * 64)

    urls = [f"{http.WIS2_BUCKET}{http.WIS2_FRENCH_PREFIX}{station}_{HOUR:%Y%m%dT%H0000}.bufr4"
            for station in synop.STATIONS]
    if scenario in story_cases:
        observations = tuple(decode(None, BUFR, station, HOUR, url)
                             for station, url in zip(synop.STATIONS, urls, strict=True))
        capture = synop.Capture(HOUR, observations, {})
        new = story.build_bundle(capture).to_dict()
        text = story.body(capture)
        models.copies[story.KIND] = text if scenario != "copy_changed" else text.replace("90 km/h", "190 km/h")
        png, alt = card.render(new)
        assert round(max(r.gust60_mps for r in capture.observations) * 3.6) == 101
        assert "100.8 km/h" in alt and "hour ending 22:00 UTC" in alt
        assert story.claims_hold(text.replace("90 km/h", "190 km/h"), new)

    real_send = transport.send

    def platform_fixture(adapter, request, **options):
        nonlocal changed
        if request.url in {"https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE}:
            phase = urlsplit(request.url).path.rsplit("/", 1)[1]
            media_calls.append(phase)
            payload = json.loads(request.body)
            if phase == "upload":
                assert base64.b64decode(payload["media"], validate=True) == png
                return h._reply(request, 200, json.dumps({"data": {"id": "98765", "size": len(png)}}).encode())
            if phase == "metadata":
                assert payload == {"id": "98765", "metadata": {"alt_text": {"text": alt}}}
                changed = scenario == "changed_during_alt"
                if scenario == "age_crosses_during_alt":
                    monkeypatch.setattr("src.orchestrator.posting._utc_now", lambda: HOUR + timedelta(minutes=61))
                if scenario in {"past_receipt_during_alt", "past_no_send_during_alt"}:
                    latest = json.loads(transport.gist["state.json"])
                    latest["publish_ledger"][older_event] = (older_receipt if scenario == "past_receipt_during_alt"
                                                            else {"phase": "not_sent", "at": older_receipt["at"]})
                    transport.gist["state.json"] = json.dumps(latest)
                return h._reply(request, 200, b'{"data":{"id":"98765"}}')
            assert payload == {"text": f"{text}\n{story.SOURCE_URL}", "media": {"media_ids": ["98765"]}}
        return real_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", platform_fixture)
    monkeypatch.setattr(http, "_request_page", read)
    monkeypatch.setattr(synop, "_decode", decode)
    clock = HOUR + timedelta(minutes=69) if scenario == "older_than_autoship" else NOW
    run["started_at"] = clock.isoformat()
    with freeze_time(clock, tick=True):
        module.run_alerts(state, run)
    rows = [row for row in run["sources"] if row["source"] == synop.SOURCE]
    if scenario in {"off", "manual"}:
        assert rows == [] and requests == []
        return
    row, = rows
    if scenario not in story_cases:
        assert not models.stages() and not state["drafts"]
        assert row["promoted"] == row["writer_attempted"] == row["drafted"] == 0
        details = row["details"]
        if scenario == "clean":
            assert row["status"] == "success" and row["observed"] == 5
            assert len(requests) == 10
            assert not details["qualified_cluster"]
        else:
            assert row["status"] == "degraded" and row["observed"] == 4
            assert details["station_holds"] == {
                "07600": "object_size_changed" if scenario == "altered" else "ambiguous_object_revision"
            }
            assert len(requests) == (10 if scenario == "altered" else 9)
        return
    if scenario in refusal_before_writer:
        assert not state["drafts"] and not models.stages()
        assert row["details"]["qualified_cluster"]
        assert row["note"] == ("wis2_weather_hour_stale_or_incomplete" if scenario == "older_than_autoship"
                               else "wis2_coastal_wind_episode_already_retained")
        return
    if scenario not in draft_cases:
        assert not state["drafts"]
        assert models.stages() == ([] if scenario == "critic_off" else ["writer"]), (row, state.get("suppressions"))
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], (row, state.get("suppressions"))
    draft, = state["drafts"]
    assert draft["text"] == f"{text}\n{story.SOURCE_URL}"
    assert draft["review_context"][card.RECIPE] == card.prepare(new, draft["text"])
    if scenario == "repeated":
        with freeze_time(NOW + timedelta(minutes=5), tick=True):
            module.run_alerts(state, run)
        assert len(state["drafts"]) == 1 and models.stages() == ["writer", "safety", "fact_check", "critic"]
        return
    send_clock = HOUR + timedelta(minutes=59) if scenario == "age_crosses_during_alt" else NOW + timedelta(minutes=2)
    send(monkeypatch, ordinary_grid_world, at=send_clock)
    outcome = state["publish_ledger"][draft["event_id"]]
    if scenario in {"changed_during_alt", "age_crosses_during_alt", "past_receipt_during_alt"}:
        assert not transport.x_posts and draft["status"] == "pending"
        assert media_calls == ["upload", "metadata"]
        assert outcome["phase"] == "not_sent" and outcome["delivery_outcome"]["proof"] == "create_not_attempted"
    else:
        assert transport.x_posts == [draft["text"]]
        assert media_calls == ["upload", "metadata", "tweets"]
        assert outcome["phase"] == "confirmed" and draft["tweet_id"] == "invented-x-1"


def test_gust_cluster_requires_three_separated_observations_in_the_same_fresh_hour():
    values = tuple(synop.Gust(station, HOUR, 20, 30, "", "0" * 64) for station in synop.STATIONS)
    initial = synop.Capture(HOUR, values, {})
    assert synop.cluster(initial, NOW)[1] >= 620
    assert synop.cluster(initial, HOUR + timedelta(minutes=91)) == ((), 0)
    assert synop.cluster(replace(initial, observations=(values[0], values[0], values[-1])), NOW) == ((), 0)
    stale = replace(values[0], observed_at=HOUR - timedelta(hours=1))
    assert synop.cluster(replace(initial, observations=(stale, *values[1:])), NOW) == ((), 0)
    assert synop.cluster(replace(initial, observations=values[:2]), NOW) == ((), 0)


def test_episode_history_keeps_posted_events_and_nested_uncertainty_after_draft_pruning():
    observations = tuple(synop.Gust(
        station, HOUR, 20, 30, f"{http.WIS2_BUCKET}{http.WIS2_FRENCH_PREFIX}{station}_{HOUR:%Y%m%dT%H0000}.bufr4",
        "0" * 64,
    ) for station in synop.STATIONS)
    bundle = story.build_bundle(synop.Capture(HOUR, observations, {}))
    recent = story.event_id(HOUR - timedelta(hours=2))
    stale = story.event_id(HOUR - timedelta(hours=18))
    hold = "wis2_coastal_wind_episode_already_retained"
    assert story.episode_hold(bundle, {"posted_events": [recent]}) == hold
    assert story.episode_hold(bundle, {"posted_events": [stale]}) is None
    no_send = {"phase": "not_sent"}
    assert story.episode_hold(bundle, {"publish_ledger": {recent: no_send}}) is None
    assert story.episode_hold(bundle, {"publish_ledger": {recent: {
        **no_send, "attempt_conflicts": [{"phase": "unknown"}],
    }}}) == hold


def test_weather_fetch_limits_urls_and_does_not_reach_source_without_decoder(monkeypatch):
    key = http.WIS2_FRENCH_PREFIX + "07100_20260809T220000"
    url = http.WIS2_BUCKET + key + ".bufr4"
    params = {"list-type": "2", "prefix": key, "max-keys": "3"}
    http._validate(http.WIS2_BUCKET, "application/xml", 8192, params)
    http._validate(url, "application/octet-stream", 2048, {"etag": ETAG})
    for name, mime, limit, query in (
        (http.WIS2_BUCKET, "application/xml", 8192, {**params, "max-keys": "100"}),
        (http.WIS2_BUCKET, "application/xml", 8192, {**params, "prefix": key.replace("07100", "07002")}),
        (url + "?x=1", "application/octet-stream", 2048, {"etag": ETAG}),
        (url, "application/octet-stream", 2049, {"etag": ETAG}),
        (url, "application/octet-stream", 2048, None),
        (url, "application/octet-stream", 2048, {"etag": "not-a-validator"}),
    ):
        with pytest.raises(http.BulletinReadError):
            http._validate(name, mime, limit, query)
    monkeypatch.setitem(sys.modules, "eccodes", None)
    monkeypatch.setattr(http, "fetch_page", lambda *args, **kwargs: pytest.fail("unexpected source call"))
    with pytest.raises(synop.SynopHold, match="weather_decoder_unavailable"):
        synop.fetch_hour(NOW)

@pytest.mark.parametrize(("response_status", "changed"), [(200, False), (200, True), (412, True)])
def test_cache_download_requires_the_listed_object_version(monkeypatch, response_status, changed):
    key = http.WIS2_FRENCH_PREFIX + "07100_20260809T220000"
    url = http.WIS2_BUCKET + key + ".bufr4"
    calls = []

    def send(_adapter, request, **_options):
        calls.append(request.url)
        assert request.headers["If-Match"] == ETAG
        etag = ETAG.replace("1", "2") if changed else ETAG
        response = _reply(request, response_status, b"", {
            "content-type": "application/octet-stream", "ETag": etag, "Content-Length": str(len(BUFR)),
        })
        response.raw = BytesIO(BUFR)
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    trap_network(monkeypatch.setattr)
    if changed:
        with pytest.raises(http.BulletinReadError, match="response"):
            http._request_inprocess(url, 1, media_type="application/octet-stream", limit=2048, params={"etag": ETAG})
    else:
        assert http._request_inprocess(url, 1, media_type="application/octet-stream", limit=2048,
                                       params={"etag": ETAG}) == BUFR
    assert calls == [url]


def test_bufr_update_sequence_does_not_reach_the_decoder_unpack():
    fields = {"edition": 4, "numberOfSubsets": 1, "dataCategory": 0,
              "bufrHeaderCentre": 85, "updateSequenceNumber": 1}
    released = []
    decoder = SimpleNamespace(codes_new_from_message=lambda _: "frame", codes_get=lambda _handle, key: fields[key],
                              codes_release=released.append)
    with pytest.raises(synop.SynopHold, match="revised_weather_message"):
        synop._decode(decoder, BUFR, "07100", HOUR, "unused")
    assert released == ["frame"]
