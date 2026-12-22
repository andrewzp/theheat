"""Ordinary writer and sender checks for a source-bound state flood report."""

import base64
from dataclasses import replace
from datetime import timedelta
from email.utils import format_datetime
from io import BytesIO
import json

from PIL import Image

import pytest

from src import state as state_module
from src.data import _bulletin_http, mato_grosso_flood as source
from src.editorial import mato_grosso_flood_story as story
from src.editorial.automatic_text import automatic_text_hold
from src.media import mato_grosso_flood_card as card
from src.orchestrator.sources.mato_grosso_flood import run_mato_grosso_flood
from src.posting.outbox_outcome import delivery_identity
from src.two_bot.scientific_claims import scientific_claim_failures
from tests import live_content_harness as h
from tests.test_rainfall_grid_pipeline import (
    NOW, collect, enabled, grid_world, ordinary_grid_world, send,  # noqa: F401 — pytest fixtures
)

ID = 73168
URL = f"{source.MATO_GROSSO_HOST}/tempestade-danos-em-municipios/"


def case(now=NOW, *, article_id=ID, url=URL):
    issue = now - timedelta(hours=3)
    day = issue.astimezone(source.LOCAL_TZ).strftime("%d/%m/%Y")
    rss = (
        f"<rss><channel><link>{source.MATO_GROSSO_HOST}</link><item>"
        f"<title>Chuvas atingem municípios após temporal</title><link>{url}</link>"
        f"<category>Operação El Niño</category><pubDate>{format_datetime(issue)}</pubDate>"
        f"<guid>{source.MATO_GROSSO_HOST}/?p={article_id}</guid></item></channel></rss>"
    ).encode()
    page = (
        f'<html><head><link rel="canonical" href="{url}"></head><body>'
        f'<article class="article-content post-{article_id} status-publish">'
        f'<div class="article-meta"><span>Publicado em {day}</span></div>'
        f'<div class="entry-content" id="article-body-{article_id}">'
        '<p>Com danos registrados em cerca de 65 municípios, 38 deles com decretos de situação de emergência '
        'ou calamidade pública, Mato Grosso do Sul enfrenta um período de chuvas intensas.</p>'
        '</div></article></body></html>'
    ).encode()
    return rss, page


@pytest.mark.parametrize("scenario", [
    "confirmed", "before_writer", "before_save", "before_send", "disabled", "redirect",
    "withdrawn_after_intent", "one_sample", "concurrent", "wrong_copy", "body_edited_before_send",
    "changed_during_upload", "missing_graphic", "changed_graphic", "other_recipe", "render_failure",
    "neighbor_during_upload",
])
def test_state_report_uses_ordinary_checks_and_sender(monkeypatch, ordinary_grid_world, scenario):  # noqa: F811
    transport, state, run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if scenario == "concurrent" else "0")
    monkeypatch.setenv(story.FLAG, "0" if scenario == "disabled" else "1")
    monkeypatch.setattr(module, "run_mato_grosso_flood", run_mato_grosso_flood)
    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)
    if scenario == "one_sample":
        monkeypatch.setenv("THEHEAT_WRITER_SAMPLES", "3")
    rss, page = case()
    report = source.parse_report(source.newest_report(rss, NOW), page)
    bundle = story.build_bundle(report)
    text = story.expected_text(bundle)
    models.copies[story.KIND] = text.replace("about 65", "about 66") if scenario == "wrong_copy" else text
    source_reads, media_calls = [], []
    media_png, alt_text = b"", ""
    previous = transport.send

    def source_send(adapter, request, **kwargs):
        nonlocal media_png, alt_text
        if request.url == "https://api.x.com/2/media/upload":
            media_calls.append("upload")
            media_png = base64.b64decode(json.loads(request.body)["media"], validate=True)
            return h._reply(request, 200, json.dumps({"data": {"id": "98765", "size": len(media_png)}}).encode())
        if request.url == "https://api.x.com/2/media/metadata":
            media_calls.append("metadata")
            metadata = json.loads(request.body)
            assert metadata["id"] == "98765"
            alt_text = metadata["metadata"]["alt_text"]["text"]
            if scenario == "neighbor_during_upload":
                latest = json.loads(transport.gist["state.json"])
                neighbor = story.build_bundle(replace(report, entry=replace(report.entry, article_id=ID + 1)))
                latest["drafts"].append({
                    "id": "fixture-neighbor", "type": story.KIND, "status": "pending", "event_id": neighbor.event_id,
                    "review_context": {"two_bot": {"bundle": neighbor.to_dict()}},
                })
                transport.gist["state.json"] = json.dumps(latest)
            return h._reply(request, 200, b'{"data":{"id":"98765"}}')
        if request.url == h.X_CREATE:
            media_calls.append("tweets")
            assert json.loads(request.body) == {"text": text, "media": {"media_ids": ["98765"]}}
        if request.url not in {source.MATO_GROSSO_FEED, URL}:
            return previous(adapter, request, **kwargs)
        source_reads.append(request.url)
        assert request.method == "GET"
        if request.url == source.MATO_GROSSO_FEED:
            if scenario == "redirect":
                return h._reply(request, 302, b"", {"location": "https://example.invalid"})
            return h._reply(request, 200, rss, {"content-type": "application/rss+xml"})
        selected = {"before_writer": 4, "before_save": 6, "before_send": 8}.get(scenario)
        changed = len(source_reads) == selected or (scenario == "changed_during_upload" and "upload" in media_calls)
        body = page.replace(b"38 deles", b"39 deles") if changed else page
        if scenario == "body_edited_before_send" and len(source_reads) == 8:
            body = page.replace(b"</div></article>", b"<p>Relatos locais foram revisados.</p></div></article>")
        return h._reply(request, 200, body, {"content-type": "text/html; charset=UTF-8"})

    if scenario == "render_failure":
        def refuse_graphic(_bundle):
            raise ValueError("fixture renderer unavailable")

        monkeypatch.setattr(card, "render", refuse_graphic)
    monkeypatch.setattr(transport, "send", source_send)
    collect(ordinary_grid_world)
    assert not transport.x_posts
    if scenario in {"before_writer", "render_failure"}:
        assert not models.stages() and not state["drafts"]
        assert source_reads == [source.MATO_GROSSO_FEED, URL] * 2
        return
    if scenario == "wrong_copy":
        assert models.stages() == ["writer"] and not state["drafts"]
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    if scenario == "before_save":
        assert not state["drafts"]
        assert source_reads == [source.MATO_GROSSO_FEED, URL] * 3
        return
    [draft] = state["drafts"]
    if scenario in {"disabled", "redirect"}:
        assert draft["type"] == "satellite_precipitation_report"
        assert source_reads == ([] if scenario == "disabled" else [source.MATO_GROSSO_FEED])
        return
    assert draft["text"] == text
    assert draft["approval_binding"]["mode"] == "auto" and draft["review_binding"]["kind"] == "model"
    assert source_reads == [source.MATO_GROSSO_FEED, URL] * 3
    assert any(row.get("details", {}).get("event_id") == bundle.event_id for row in run["sources"])
    if scenario == "withdrawn_after_intent":
        write_state = state_module.write_state

        def withdraw_on_intent(value, **kwargs):
            saved = write_state(value, **kwargs)
            if value["publish_ledger"].get(bundle.event_id, {}).get("phase") == "submitted":
                assert saved
                monkeypatch.setenv(story.FLAG, "0")
            return saved

        monkeypatch.setattr(state_module, "write_state", withdraw_on_intent)
    if scenario == "missing_graphic":
        draft["review_context"].pop(card.RECIPE)
    if scenario == "changed_graphic":
        recipe = draft["review_context"][card.RECIPE]
        recipe["png_sha256"] = "f" * 64
    if scenario == "other_recipe":
        draft["review_context"]["gwis_automatic_wildfire_graphic"] = {}
    send(monkeypatch, ordinary_grid_world)
    if scenario in {"changed_during_upload", "neighbor_during_upload"}:
        assert media_calls == ["upload", "metadata"]
        refused = state["publish_ledger"][bundle.event_id]
        assert refused["phase"] == "not_sent" and refused["delivery_outcome"]["proof"] == "create_not_attempted"
        assert not transport.x_posts and draft["status"] == "pending"
        return
    if scenario in {"missing_graphic", "changed_graphic", "other_recipe"}:
        assert not media_calls and not transport.x_posts and draft["status"] == "pending"
        return
    if scenario in {"before_send", "withdrawn_after_intent", "body_edited_before_send"}:
        assert not transport.x_posts and draft["status"] == "pending"
        expected_hold = "mato_observed_route_disabled" if scenario == "withdrawn_after_intent" else "mato_source_changed"
        assert expected_hold in draft["post_error"]
        return
    assert media_calls == ["upload", "metadata", "tweets"]
    assert media_png.startswith(b"\x89PNG\r\n\x1a\n")
    assert "about 65 of 79" in alt_text and "38 of those" in alt_text and report.source_link in alt_text
    assert draft["status"] == "posted"
    entry = state["publish_ledger"][bundle.event_id]
    assert entry["phase"] == "confirmed" and entry["delivery_identity"] == delivery_identity(text, media_png, alt_text)
    send(monkeypatch, ordinary_grid_world, at=NOW + timedelta(minutes=5))
    assert transport.x_posts == [text]


def test_chart_uses_one_denominator_and_local_issue_date():
    published = NOW.replace(hour=2)
    for affected, declared in ((25, 25), (75, 40), (79, 79)):
        report = source.Report(source.FeedEntry(ID, URL, published), affected, declared, "a" * 64)
        bundle = story.build_bundle(report).to_dict()
        png, alt = card.render(bundle)
        with Image.open(BytesIO(png)) as image:
            assert image.size == (1200, 1500)
            for row, count, color in ((759, affected, (255, 209, 116)), (1062, declared, (255, 161, 137))):
                end = 70 + round(1060 * count / 79)
                assert image.getpixel((end, row)) == color
                if count < 79:
                    assert image.getpixel((end + 1, row)) == (58, 80, 105)
        assert f"about {affected} of 79" in alt and f"{declared} of those" in alt
        assert f"{published.astimezone(source.LOCAL_TZ):%d %B %Y}" in alt
        text = story.expected_text(bundle)
        with pytest.raises(ValueError, match="mato_graphic_copy_changed"):
            card.prepare(bundle, text.replace("of 79", "of 78"))


@pytest.mark.parametrize(("old", "new", "code"), [
    ("danos registrados", "danos previstos", "mato_observed_impact_unavailable"),
    ("38 deles", "74 deles", "mato_impact_below_gate_or_inconsistent"),
    ('<p>Com danos', '<p hidden>Com danos', "mato_observed_impact_unavailable"),
    ('id="article-body-73168"', 'id="article-body-73167"', "mato_observed_impact_unavailable"),
    ("Publicado em ", "Previsto em ", "mato_report_day_changed"),
    ("</div></article>", "<p>Correção: balanço revisado.</p></div></article>", "mato_report_correction"),
    ("</div></article>", "<h2>Correção</h2><p>Balanço revisado.</p></div></article>", "mato_report_correction"),
    ("</div></article>", "<p>Atualização: balanço revisado.</p></div></article>", "mato_report_correction"),
    (URL, "https://example.com/other/", "mato_report_identity_changed"),
])
def test_report_requires_exact_published_body(old, new, code):
    rss, page = case()
    assert old.encode() in page
    with pytest.raises(source.ReportHeld, match=code):
        source.parse_report(source.newest_report(rss, NOW), page.replace(old.encode(), new.encode(), 1))


def test_truncated_response_cannot_reuse_valid_lead():
    rss, page = case()
    entry = source.newest_report(rss, NOW)
    cut_at = page.index(b"</p>") + len(b"</p>")
    with pytest.raises(source.ReportHeld, match="mato_report_incomplete"):
        source.parse_report(entry, page[:cut_at])


def test_feed_holds_a_corrected_title():
    rss, _ = case()
    with pytest.raises(source.ReportHeld, match="mato_report_correction"):
        source.newest_report(rss.replace(b"<title>", b"<title>Atualiza\xc3\xa7\xc3\xa3o: "), NOW)


def test_source_refuses_future_and_stale_dates():
    future, _ = case(NOW + timedelta(hours=5))
    stale, _ = case(NOW - timedelta(days=2))
    with pytest.raises(source.ReportHeld, match="mato_feed_clock_invalid"):
        source.newest_report(future, NOW)
    with pytest.raises(source.ReportHeld, match="mato_no_recent_report"):
        source.newest_report(stale, NOW)


def test_claims_and_neighboring_article_keep_one_episode():
    rss, page = case()
    report = source.parse_report(source.newest_report(rss, NOW), page)
    bundle = story.build_bundle(report)
    old = {"type": story.KIND, "status": "posted", "event_id": bundle.event_id,
           "review_context": {"two_bot": {"bundle": bundle.to_dict()}}}
    second_at = NOW + timedelta(days=1)
    rss, page = case(second_at, article_id=ID + 1, url=URL.replace("tempestade", "chuva"))
    second = story.build_bundle(source.parse_report(source.newest_report(rss, second_at), page))
    assert story.episode_hold(second, [old]) == "mato_recent_statewide_flood"
    assert "mato_copy_outside_supported_claim" in scientific_claim_failures(
        story.expected_text(bundle).replace("about 65", "exactly 65"), bundle,
    )


def test_statewide_context_keeps_the_damage_estimate_separate_from_the_decrees():
    rss, page = case()
    report = source.parse_report(source.newest_report(rss, NOW), page)
    bundle = story.build_bundle(report)
    copy = story.expected_text(bundle)
    assert copy == (
        "Brazil's Mato Grosso do Sul reports heavy rain damage in about 65 of 79 municipalities, "
        "including 38 under emergency or disaster declarations. "
        f"{report.source_link}"
    )
    facts = {fact["label"]: fact["value"] for fact in bundle.current_facts}
    assert facts["total_municipalities_in_state"] == 79
    assert facts["municipality_count_source_url"] == "https://www.turismo.ms.gov.br/conheca-mato-grosso-do-sul/"
    assert not scientific_claim_failures(copy, bundle)
    assert story.claims_hold(copy.replace("65 of 79", "65 of 80"), bundle)
    assert story.claims_hold(copy.replace("38 under", "38 additional municipalities under"), bundle)
    changed = bundle.to_dict()
    [denominator] = [fact for fact in changed["current_facts"] if fact["label"] == "total_municipalities_in_state"]
    denominator["value"] = 80
    assert story.claims_hold(copy, changed) == "mato_bundle_invalid"
    longest_source_link = replace(report, entry=replace(report.entry, article_id=999_999_999))
    assert automatic_text_hold(story.expected_text(story.build_bundle(longest_source_link))) is None
