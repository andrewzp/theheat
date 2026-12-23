"""Exercise the ordinary tornado route with invented reports and transport."""

import base64
from copy import deepcopy
import csv
from datetime import UTC, datetime, timedelta
from io import StringIO
import json
from urllib.parse import urlencode, urlsplit

from freezegun import freeze_time
import pytest

from src.data import _bulletin_http as http, spc_tornado as source
from src.editorial import observed_scope, spc_tornado_story as story
from src.editorial.revisions import approval_is_current
from src.media import scheduled_card, spc_tornado_card as card
from src.orchestrator.sources.spc_observed_tornado import run_spc_observed_tornado
from src.posting.outbox_outcome import delivery_identity
from src.two_bot.evidence_contract import audit_story_bundle
from tests import live_content_harness as h
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401

NOW = datetime(2026, 8, 10, 5, tzinfo=UTC)
DAY = source.day_for(NOW)


def encode(value):
    return json.dumps(value).encode()


def reports(*, withdrawn=False):
    output = StringIO(newline="")
    csv.writer(output).writerows([
        ["Time", "F_Scale", "Location", "County", "State", "Lat", "Lon", "Comments"],
        ["0030", "UNK", "2 S Testville", "Example", "TX", "31.02", "-97.02",
         "Photos and videos of significant damage to structures south of Testville posted to social media. (LCH)"
         if not withdrawn else "Trees reported down. (LCH)"],
        ["0037", "UNK", "2 E Testville", "Example", "TX", "31.04", "-96.99", "Tornado on the ground. (LCH)"],
        ["Time", "Speed", "Location", "County", "State", "Lat", "Lon", "Comments"],
        ["Time", "Size", "Location", "County", "State", "Lat", "Lon", "Comments"],
    ])
    return output.getvalue().encode()


def feature(digit="a", *, tracking="0038", sent="00:25", area="Example, TX", tag="OBSERVED"):
    identity = f"urn:oid:2.49.0.1.840.0.{digit * 40}.001.1"
    url = f"{http.NWS_ALERT_ARCHIVE}/{identity}"
    clock = f"2026-08-10T{sent}:00+00:00"
    return {"id": url, "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [[[-98, 30], [-96, 30], [-96, 32], [-98, 32], [-98, 30]]]},
            "properties": {"@id": url, "id": identity, "event": "Tornado Warning", "category": "Met", "status": "Actual",
                           "sender": "w-nws.webmaster@noaa.gov", "messageType": "Update", "areaDesc": area,
                           "sent": clock, "effective": clock, "expires": "2026-08-10T01:00:00+00:00",
                           "parameters": {"VTEC": [f"/O.CON.KLCH.TO.W.{tracking}.000000T0000Z-260810T0100Z/"],
                                          "tornadoDetection": [tag]}}}


def record(*features):
    damage, ground = source.parse_reports(reports(), DAY)
    return source.qualify(DAY, ground, damage, tuple(source._extract(row) for row in features or (feature(),)))


@pytest.mark.parametrize("features, reason", [
    ([feature(area="Other, TX")], "spc_episode_not_supported"),
    ([feature(sent="00:35")], "spc_episode_not_supported"),
    ([feature(), feature("b", sent="00:35", area="Other, TX")], "spc_episode_not_supported"),
    ([feature(), feature("b", sent="00:35", tag="RADAR INDICATED")], "spc_episode_not_supported"),
    ([feature(), feature("b", tracking="0039")], "spc_warning_track_ambiguous"),
    ([feature(), feature("b")], "spc_warning_edition_ambiguous"),
])
def test_warning_controls(features, reason):
    with pytest.raises(source.TornadoHeld, match=reason):
        record(*features)


def test_spc_day_and_retained_claim():
    assert DAY.isoformat() == "2026-08-09"
    case = record(feature(), feature("b", sent="00:35"))
    assert case.damage.at.isoformat() == "2026-08-10T00:30:00+00:00"
    assert case.damage_warning.url != case.ground_warning.url
    assert source.restore(source.retain(case)) == case
    bundle = story.build_bundle(case)
    assert audit_story_bundle(bundle).prompt_ready
    text = f"{story.body(case)}\n{story.report_link(case)}"
    assert not story.claims_hold(text, bundle, require_source=True)
    assert story.claims_hold(text.replace("Preliminary", "Final"), bundle, require_source=True)
    assert story.claims_hold(text.replace("significant", "EF4"), bundle, require_source=True)
    modified = deepcopy(bundle.to_dict())
    modified["where"] = "Testville, Louisiana"
    assert story.claims_hold(text, modified, require_source=True)
    assert not [row for row in source.parse_reports(reports(withdrawn=True), DAY) if row.kind == "damage"]
    png, alt = card.render(bundle.to_dict())
    assert png.startswith(b"\x89PNG") and "at 00:30 UTC" in alt and "estimated" not in alt
    assert card.render(bundle.to_dict()) == (png, alt)
    with pytest.raises(ValueError, match="scheduled_graphic_identity_conflict"):
        scheduled_card.select({"type": story.KIND}, "auto")


def test_cancel_and_vtec_expiry_cannot_resurrect_an_older_edition():
    cancelled = feature("b", sent="00:35")
    cancelled["properties"]["messageType"] = "Cancel"
    expiring = feature("c", sent="00:35")
    expiring["properties"]["parameters"]["VTEC"][0] = "/O.CON.KLCH.TO.W.0038.000000T0000Z-260810T0036Z/"
    for replacement in (cancelled, expiring):
        with pytest.raises(source.TornadoHeld, match="spc_episode_not_supported"):
            record(feature(), replacement)
    assert record(feature(), feature("b", area="Other, TX")).ground.place == "Testville"


def test_damage_reports_must_name_the_same_place():
    raw = reports()
    unrelated = raw.replace(b"south of Testville", b"from a previous storm near Elsewhere")
    wrong_place = raw.replace(b"south of Testville", b"south of Elsewhere")
    for evidence in (unrelated, wrong_place):
        assert [item.kind for item in source.parse_reports(evidence, DAY)] == ["ground"]
    estimated = raw.replace(b"posted to social media. (LCH)", b"posted to social media. Time estimated. (LCH)")
    damage, ground = source.parse_reports(estimated, DAY)
    case = source.qualify(DAY, ground, damage, (source._extract(feature()),))
    assert damage.estimated and "estimated 00:30 UTC" in card.render(story.build_bundle(case).to_dict())[1]


def test_dedup_finds_other_editions_of_prior_tornado_warning():
    from src.media.published_radar import source_envelope

    prior = feature("c", sent="00:05")
    props = prior["properties"]
    props["parameters"]["tornadoDamageThreat"] = ["CATASTROPHIC"]
    envelope = source_envelope(prior, "2026-08-10T00:06:00Z")
    prior_event = f"nws_{props['id']}"
    earlier = {
        "signal_kind": "severe_weather", "event_id": prior_event, "when": "2026-08-10T00:05:00Z",
        "raw_signal_dump": {
            "source_evidence": envelope,
            "provenance": {key: envelope[key] for key in ("source_url", "source_alert_id", "feature_sha256")},
        },
    }
    draft = {"type": "severe_weather", "event_id": prior_event, "status": "posted",
             "review_context": {"two_bot": {"bundle": earlier}}}
    assert story.episode_hold(story.build_bundle(record()), [draft]) == "spc_warning_already_retained"


@pytest.mark.parametrize("variant", ["two_pages", "foreign", "wrong_range", "repeat", "conflict"])
def test_warning_archive_pagination(monkeypatch, variant):
    calls = []
    first = feature()
    second = feature("b", sent="00:35")
    damage, ground = source.parse_reports(reports(), DAY)

    def fetch(url, **kwargs):
        if url == source.report_url(DAY):
            return reports()
        params = kwargs["params"]
        calls.append(params)
        base = {key: item for key, item in params.items() if key != "cursor"}
        if variant == "wrong_range":
            base["area"] = "LA"
        next_page = f"{url}?{urlencode({**base, 'cursor': 'T2Zmc2V0'})}"
        if variant == "foreign":
            next_page = next_page.replace("api.weather.gov", "example.org")
        if "cursor" not in params or variant == "repeat":
            return encode({"type": "FeatureCollection", "features": [first], "pagination": {"next": next_page}})
        if variant == "conflict":
            second["id"] = first["id"]
            second["properties"]["id"] = first["properties"]["id"]
            second["properties"]["@id"] = first["properties"]["@id"]
        return encode({"type": "FeatureCollection", "features": [second]})

    monkeypatch.setattr(http, "fetch_page", fetch)
    if variant == "two_pages":
        case = source.read_case(lambda: NOW)
        assert case and case.damage == damage and case.ground == ground
        assert case.damage_warning.url == first["id"] and case.ground_warning.url == second["id"]
    else:
        with pytest.raises(source.TornadoHeld, match="spc_warning_"):
            source.read_case(lambda: NOW)
    assert len(calls) == (1 if variant in ("foreign", "wrong_range") else 2)


@pytest.mark.parametrize("variant", [
    "serial", "concurrent", "default_off", "manual", "publication_paused", "no_damage",
    "revised_before_writer", "revised_before_sender", "revised_during_upload", "missing_chart",
])
def test_ordinary_tornado_from_collection_to_x(monkeypatch, ordinary_grid_world, variant):  # noqa: F811
    transport, state, run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if variant == "concurrent" else "0")
    monkeypatch.setenv(observed_scope.SPC_TORNADO_FLAG, "0" if variant == "default_off" else "1")
    if variant == "manual":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    if variant == "publication_paused":
        monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "0")
    monkeypatch.setattr(module, "run_spc_observed_tornado", run_spc_observed_tornado)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *args: None)
    run["started_at"] = NOW.isoformat()

    case = record()
    bundle = story.build_bundle(case)
    text = f"{story.body(case)}\n{story.report_link(case)}"
    png, alt = card.render(bundle.to_dict())
    models.copies[story.KIND] = story.body(case)
    reads, media_calls = [], []
    changed = variant == "no_damage"

    def get(url, timeout, *, media_type, limit, params):
        nonlocal changed
        assert timeout > 0
        if url in {source.report_url(DAY), source.report_url(DAY - timedelta(days=1))}:
            assert media_type == "text/csv" and params is None
            if variant == "revised_before_writer" and url in reads:
                changed = True
            reads.append(url)
            return reports(withdrawn=changed)
        assert url == http.NWS_ALERT_ARCHIVE and media_type == "application/geo+json"
        reads.append(url)
        return encode({"type": "FeatureCollection", "features": [feature()]})

    monkeypatch.setattr(http, "_request_page", get)
    real_send = transport.send

    def respond(adapter, request, **options):
        nonlocal changed
        if request.url in {"https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE}:
            step = urlsplit(request.url).path.rsplit("/", 1)[1]
            media_calls.append(step)
            envelope = json.loads(transport.gist["state.json"])["publish_ledger"][bundle.event_id]
            assert envelope["phase"] == "submitted"
            assert envelope["delivery_identity"] == delivery_identity(text, png, alt)
            value = json.loads(request.body)
            if step == "upload":
                assert base64.b64decode(value["media"], validate=True) == png
                if variant == "revised_during_upload":
                    changed = True
                return h._reply(request, 200, encode({"data": {"id": "98765", "size": len(png)}}))
            if step == "metadata":
                assert value == {"id": "98765", "metadata": {"alt_text": {"text": alt}}}
                return h._reply(request, 200, b'{"data":{"id":"98765"}}')
            assert value == {"text": text, "media": {"media_ids": ["98765"]}}
        return real_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", respond)
    with freeze_time(NOW, tick=True):
        assert module.run_alerts(state, run) is state
    if variant in {"default_off", "manual", "publication_paused", "no_damage", "revised_before_writer"}:
        assert not state["drafts"] and not models.stages() and not media_calls
        if variant in {"default_off", "manual", "publication_paused"}:
            assert not reads
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], (
        state.get("suppressions"), [(item["source"], item.get("note")) for item in run["sources"]])
    [draft] = state["drafts"]
    assert draft["text"] == text and approval_is_current(draft, "auto")
    assert draft["review_context"][card.RECIPE] == card.prepare(bundle.to_dict(), text)
    if variant == "revised_before_sender":
        changed = True
    if variant == "missing_chart":
        draft["review_context"].pop(card.RECIPE)
    at = NOW + timedelta(minutes=2)
    send(monkeypatch, ordinary_grid_world, at=at)
    outcome = state.get("publish_ledger", {}).get(bundle.event_id, {})
    if variant in {"serial", "concurrent"}:
        assert media_calls == ["upload", "metadata", "tweets"], draft.get("post_error")
        assert outcome["phase"] == "confirmed" and draft["status"] == "posted"
        send(monkeypatch, ordinary_grid_world, at=at + timedelta(minutes=1))
        assert media_calls == ["upload", "metadata", "tweets"]
    else:
        assert not transport.x_posts
        if variant == "revised_during_upload":
            assert media_calls == ["upload", "metadata"]
            assert outcome["phase"] == "not_sent" and outcome["delivery_outcome"]["proof"] == "create_not_attempted"
        else:
            assert not media_calls
