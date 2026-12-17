"""São Paulo source to confirmed fixture receipt through the ordinary path."""

from datetime import timedelta

import pytest

from src import state as state_module
from src.data import _bulletin_http, cge_flood_bulletin as cge
from src.editorial import cge_flood_story as story
from src.orchestrator.sources.cge_flood_bulletin import run_cge_flood_bulletin
from src.two_bot.scientific_claims import scientific_claim_failures
from tests import live_content_harness as h
from tests.test_cge_flood_bulletin import IMPACTS, OBSERVED, REGIONS, _card
from tests.test_rainfall_grid_pipeline import (
    NOW, collect, enabled, grid_world, ordinary_grid_world, send,  # noqa: F401 — pytest fixtures
)


def _case(now=NOW):
    local_day = now.astimezone(cge.LOCAL_TZ).date() - timedelta(days=1)
    weekday = cge._WEEKDAYS[local_day.weekday()]
    observed = OBSERVED.replace("dezembro", cge._MONTHS[local_day.month - 1])
    regions = REGIONS.replace("quarta-feira (16)", f"{weekday} ({local_day.day})")
    payload = _card(observed, regions, *IMPACTS, stamp=local_day.strftime("%d/%m/%Y"), weekday=weekday).encode()
    report = cge.parse_latest_bulletin(payload, local_day=local_day, now=now)
    return f"{cge.DAY_INDEX_URL}?data={local_day.isoformat()}", payload, report


@pytest.mark.parametrize("scenario", ["confirmed", "before_writer", "before_save", "before_send", "disabled", "redirect", "later_edition", "withdrawn", "multiple_samples", "revise"])
def test_sao_paulo_uses_ordinary_checks_and_sender(monkeypatch, ordinary_grid_world, scenario):  # noqa: F811
    transport, state, run, models, module = ordinary_grid_world
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv("THEHEAT_PORTFOLIO_SELECTION", "0")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if scenario == "confirmed" else "0")
    monkeypatch.setenv(story.FLAG, "0" if scenario == "disabled" else "1")
    monkeypatch.setattr(module, "run_cge_flood_bulletin", run_cge_flood_bulletin)
    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)
    if scenario == "multiple_samples":
        monkeypatch.setenv("THEHEAT_WRITER_SAMPLES", "2")
    if scenario == "revise":
        monkeypatch.setenv("THEHEAT_CRITIC_REVISE_ENABLED", "1")
        models.critic = {"verdict": "REVISE", "kill_reason": None, "revise_instruction": "Change the phrasing.",
                         "selected_index": None}
    index, payload, report = _case()
    bundle = story.build_bundle(report)
    copy = story.expected_body(bundle)
    assert "72.0 mm" in copy and "48% of a typical November total" in copy and len(copy) <= 200
    models.copies[story.KIND] = copy
    source_reads = []
    later_payload = payload.replace(b"id=100", b"id=101").replace(b"22:10", b"22:12")
    later_url = report.source_url.replace("id=100", "id=101")
    previous = transport.send
    headers = {"content-type": "text/html; charset=UTF-8"}

    def source_send(adapter, request, **kw):
        if request.url in (index, report.source_url, later_url):
            source_reads.append(request.url)
            assert request.method == "GET"
            if scenario == "redirect":
                return h._reply(request, 302, b"", {**headers, "location": "https://example.invalid"})
            if scenario == "later_edition" and len(source_reads) > 6:
                assert request.url in (index, later_url)
                return h._reply(request, 200, later_payload, headers)
            if request.url == report.source_url and (
                scenario == "before_writer" and len(source_reads) == 4
                or scenario == "before_save" and len(source_reads) == 6
                or scenario == "before_send" and len(source_reads) == 8
            ):
                return h._reply(request, 200, payload.replace(b"72,0mm", b"73,0mm"), headers)
            return h._reply(request, 200, payload, headers)
        return previous(adapter, request, **kw)

    monkeypatch.setattr(transport, "send", source_send)
    collect(ordinary_grid_world)
    assert not transport.x_posts
    if scenario == "before_writer":
        assert not models.stages() and not state["drafts"]
        assert source_reads == [index, report.source_url] * 2
        return
    if scenario == "revise":
        assert models.stages() == ["writer", "safety", "fact_check", "critic", "critic"]
        assert not state["drafts"]
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    if scenario == "before_save":
        assert not state["drafts"]
        assert source_reads == [index, report.source_url] * 3
        return
    [draft] = state["drafts"]
    if scenario in ("disabled", "redirect"):
        assert draft["type"] == "satellite_precipitation_report"
        assert source_reads == ([] if scenario == "disabled" else [index])
        return
    assert draft["text"] == copy
    assert draft["approval_binding"]["mode"] == "auto" and draft["review_binding"]["kind"] == "model"
    assert source_reads == [index, report.source_url] * 3
    assert any(row.get("details", {}).get("event_id") == bundle.event_id for row in run["sources"])
    if scenario == "withdrawn":
        write_state = state_module.write_state

        def withdraw_on_intent(value, **kw):
            saved = write_state(value, **kw)
            row = value["publish_ledger"].get(bundle.event_id, {})
            if row.get("phase") == "submitted":
                assert saved
                monkeypatch.setenv(story.FLAG, "0")
            return saved

        monkeypatch.setattr(state_module, "write_state", withdraw_on_intent)
    send(monkeypatch, ordinary_grid_world)
    if scenario in ("before_send", "later_edition", "withdrawn"):
        assert not transport.x_posts and draft["status"] == "pending"
        expected_hold = "cge_observed_route_disabled" if scenario == "withdrawn" else "cge_source_changed"
        assert expected_hold in draft["post_error"]
        return
    assert draft["status"] == "posted"
    assert state["publish_ledger"][draft["event_id"]]["phase"] == "confirmed"
    send(monkeypatch, ordinary_grid_world, at=NOW + timedelta(minutes=5))
    assert transport.x_posts == [copy]
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]


def test_editorial_contract_refuses_rewriting_and_neighboring_day_repeat():
    _, _, first = _case()
    _, _, second = _case(NOW + timedelta(days=1))
    bundle = story.build_bundle(first)
    body = story.expected_body(bundle)
    assert "cge_copy_outside_supported_claim" in scientific_claim_failures(
        body.replace("48%", "50%"), bundle,
    )
    draft = {"type": story.KIND, "status": "posted", "event_id": bundle.event_id,
             "review_context": {"two_bot": {"bundle": bundle.to_dict()}}}
    for status in ("pending", "approved", "posted"):
        draft["status"] = status
        assert story.episode_hold(story.build_bundle(second), [draft]) == "cge_recent_city_flood"
