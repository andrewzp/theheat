"""One invented JTWC bulletin through the scheduled writer, checks and X receipt."""

from datetime import timedelta
import json

from freezegun import freeze_time
import pytest

from src.data import _bulletin_http, cyclone_rarity, jtwc
from src.editorial import jtwc_position_story as story
from src.editorial.revisions import approval_is_current
from src.orchestrator import posting
from src.orchestrator.cyclones import _process_cyclone_source
from tests import live_content_harness as h
from tests.test_cyclone_south_pacific_rarity import NOW, PRODUCT, WARNING, advisory
from tests.test_rainfall_grid_pipeline import enabled, grid_world, ordinary_grid_world, send  # noqa: F401


_FEED = f"""<rss version="2.0"><channel><item>
<title>Current Southern Hemisphere Tropical Systems</title>
<description><![CDATA[<b>Tropical Cyclone  09P (Sample) Warning #02 <b><br>
<b>Issued at 22/2100Z<b><a href="{PRODUCT}">TC Warning Text</a>]]></description>
<guid>SH-WARNINGS</guid>
<pubDate>Tue, 22 Dec 2026 22:00:00 +0000</pubDate>
</item></channel></rss>"""


@pytest.mark.parametrize("scenario", [
    "confirmed", "unrelated_storm_in_feed", "repeat_draft", "off", "workflow_dispatch", "changed_before_writer",
    "feed_ahead_of_product", "same_storm_missing_link", "same_storm_conflicting_link", "copy_drift",
    "reference_removed_after_draft", "new_issue_after_intent", "new_issue_before_create", "withdrawn_before_create",
    "missing_history_before_create", "disabled_after_draft",
])
def test_current_cyclone_comparison_uses_ordinary_pipeline(ordinary_grid_world, monkeypatch, scenario):  # noqa: F811
    transport, state, run, models, module = ordinary_grid_world
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_PORTFOLIO_SELECTION": "0",
        "THEHEAT_CONCURRENT_SOURCES": "0", "THEHEAT_OBSERVED_WEATHER_ONLY": "1",
        "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1", "THEHEAT_WRITER_SAMPLES": "3",
        story.FLAG: "0" if scenario == "off" else "1",
        "GITHUB_EVENT_NAME": "workflow_dispatch" if scenario == "workflow_dispatch" else "schedule",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *_args: None)
    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)

    def only_jtwc(*args, source_key, **kwargs):
        if source_key == "jtwc":
            return _process_cyclone_source(*args, source_key=source_key, **kwargs)
        return None

    monkeypatch.setattr(module, "_process_cyclone_source", only_jtwc)
    bundle = story.build_bundle(cyclone_rarity.assess(advisory(), now=NOW))
    text = story.expected_text(bundle)
    assert text == ("Cyclone Sample had 55-knot winds and a center east of 150°W, JTWC estimates. In NOAA’s 1980–2025 "
                    "South Pacific sample, 3 of 49 December storms had centers there with winds of at least 35 knots.")
    models.copies[story.KIND] = text if scenario != "copy_drift" else text.replace("3 of 49", "2 of 49")
    original_send = transport.send
    source_reads = []
    submitted_reads = 0
    after_draft = False
    entered_sender = False
    original_post = posting.post_tweet

    def enter_sender(*args, **kwargs):
        nonlocal entered_sender
        entered_sender = True
        if scenario in {"withdrawn_before_create", "missing_history_before_create"}:
            persisted = json.loads(transport.gist["state.json"])
            if scenario == "withdrawn_before_create":
                persisted["drafts"][0].pop("approval_binding")
            else:
                persisted["cyclone_wind_history"] = None
            transport.gist["state.json"] = json.dumps(persisted)
        return original_post(*args, **kwargs)

    monkeypatch.setattr(posting, "post_tweet", enter_sender)

    def official_source_and_sender(adapter, request, **options):
        nonlocal submitted_reads
        if request.url == jtwc.JTWC_RSS_URL:
            document = _FEED
            if scenario == "reference_removed_after_draft" and after_draft:
                document = document.replace(PRODUCT, "https://www.metoc.navy.mil/jtwc/products/sh1027web.txt")
            if scenario == "feed_ahead_of_product" and source_reads:
                document = document.replace("Warning #02", "Warning #03")
            duplicate_cases = {"same_storm_missing_link", "same_storm_conflicting_link", "unrelated_storm_in_feed"}
            if scenario in duplicate_cases and source_reads:
                other = "10P (Other)" if scenario == "unrelated_storm_in_feed" else "09P (Sample)"
                other_heading = f"<b>Tropical Cyclone {other} Warning #03 </b><b>Issued at 22/2130Z</b>"
                if scenario != "same_storm_missing_link":
                    other_heading += '<a href="https://www.metoc.navy.mil/jtwc/products/sh1027web.txt">TC Warning Text</a>'
                document = document.replace("]]>", other_heading + "]]>")
            return h._reply(request, 200, document.encode(), {"content-type": "application/rss+xml"})
        if request.url == PRODUCT:
            source_reads.append(request.url)
            persisted = json.loads(transport.gist.get("state.json", "{}"))
            phase = persisted.get("publish_ledger", {}).get(bundle.event_id, {}).get("phase")
            submitted_reads += int(phase == "submitted")
            changed = (scenario == "changed_before_writer" and len(source_reads) != 1
                       or scenario == "new_issue_after_intent" and submitted_reads >= 1
                       or scenario == "new_issue_before_create" and entered_sender)
            body = WARNING.replace("055 KT", "050 KT").replace("002", "003") if changed else WARNING
            return h._reply(request, 200, body.encode(), {"content-type": "text/plain"})
        if request.url == h.X_CREATE:
            assert json.loads(request.body) == {"text": text}
        return original_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", official_source_and_sender)
    run["started_at"] = NOW.isoformat()
    with freeze_time(NOW, tick=True):
        assert module.run_alerts(state, run) is state
    assert not transport.x_posts
    if scenario in {"off", "workflow_dispatch", "changed_before_writer", "feed_ahead_of_product", "copy_drift",
                    "same_storm_missing_link", "same_storm_conflicting_link"}:
        assert models.stages() == (["writer"] if scenario == "copy_drift" else [])
        assert not state["drafts"]
        assert len(source_reads) == (1 if scenario in {"off", "workflow_dispatch", "same_storm_missing_link",
                                                       "same_storm_conflicting_link"} else 2)
        return

    assert models.stages() == ["writer", "safety", "fact_check", "critic"], json.dumps(state.get("suppressions"))
    [draft] = state["drafts"]
    assert approval_is_current(draft, "auto") and draft["text"] == text
    assert draft["event_id"] == bundle.event_id and len(source_reads) == 3
    if scenario == "repeat_draft":
        new_run = {"id": "invented-repeat", "mode": "alerts", "started_at": NOW.isoformat(), "sources": []}
        with freeze_time(NOW + timedelta(seconds=30), tick=True):
            module.run_alerts(state, new_run)
        assert state["drafts"] == [draft] and models.stages() == ["writer", "safety", "fact_check", "critic"]
        assert len(source_reads) == 4 and not transport.x_posts
        return
    after_draft = True
    if scenario == "disabled_after_draft":
        monkeypatch.setenv(story.FLAG, "0")
    due = NOW + timedelta(minutes=3)
    send(monkeypatch, ordinary_grid_world, at=due)
    if scenario in {"confirmed", "unrelated_storm_in_feed"}:
        assert transport.x_posts == [text]
        assert state["publish_ledger"][bundle.event_id]["phase"] == "confirmed"
        assert draft["status"] == "posted" and draft["tweet_id"]
        send(monkeypatch, ordinary_grid_world, at=due + timedelta(minutes=1))
        assert transport.x_posts == [text]
    else:
        assert not transport.x_posts and draft["status"] == "pending"
        if scenario in {"new_issue_after_intent", "new_issue_before_create", "withdrawn_before_create", "missing_history_before_create"}:
            receipt = state["publish_ledger"][bundle.event_id]
            assert receipt["phase"] == "not_sent"
        if scenario in {"new_issue_before_create", "withdrawn_before_create", "missing_history_before_create"}:
            assert receipt["delivery_outcome"]["proof"] == "no_egress"


def test_live_reread_requires_retained_revision_even_with_a_valid_bundle(monkeypatch):
    monkeypatch.setenv(story.FLAG, "1")
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "1")
    bundle = story.build_bundle(cyclone_rarity.assess(advisory(), now=NOW))
    assert story.source_hold(bundle, now=lambda: NOW, live=False) is None
    monkeypatch.setattr(jtwc, "current_southern_warning", lambda _url: pytest.fail("unexpected recheck"))
    assert story.source_hold(bundle, now=lambda: NOW, live=True, history=None) == "jtwc_position_revision_held"
