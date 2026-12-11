"""Fixed daily archive, ordinary writer and private manual-review draft."""

from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
import json

from freezegun import freeze_time
import pytest

from src.data import c3s_daily_record as daily
from src.orchestrator.observed_report import run_observed_report
from src.state import DEFAULT_STATE
from src.two_bot import pipeline
from src.voice import safety
from tests.nhc_advisory_pipeline_helpers import stage_fakes


START = date(2026, 11, 21)
NOW = datetime(2026, 12, 3, 8, tzinfo=UTC)


def archive(*, record=True):
    rows = ["# Created: 2026-12-03 04:19 UTC", *daily._METADATA, daily.HEADER]
    for i in range(11):
        stamp = START + timedelta(days=i)
        high = i in {1, 2, 6, 7, 8, 9, 10} if record else i in {1, 2, 8, 9, 10}
        absolute, modern, delta = ("16.1", "1.1", "2.1") if high else ("16", "1", "2")
        status = "PRELIMINARY" if i == 10 else "FINAL"
        rows.append(f"{stamp},{absolute},15,{modern},1,{delta},{status}")
    return ("\n".join(rows) + "\n").encode()


@pytest.fixture
def daily_story(monkeypatch):
    monkeypatch.setattr(daily, "ARCHIVE_START", START)
    result = daily.parse_archive(archive(), captured=NOW)
    assert result is not None
    return result


def test_exact_threshold_preliminary_and_previous_record_are_distinct(daily_story):
    assert daily_story["first_day"] == "2026-11-27"
    assert daily_story["last_day"] == "2026-11-30"
    assert daily_story["previous_first_day"] == "2026-11-22"
    assert daily_story["previous_last_day"] == "2026-11-23"
    assert daily.parse_archive(archive(record=False), captured=NOW) is None
    retained = daily.build_bundle(daily_story)
    assert retained.headline_metric["value"] == 4
    assert daily.validate_bundle(retained, now=NOW) == daily_story


@pytest.mark.parametrize("quiet_days", [1, 2, 3])
def test_completed_record_uses_only_a_recent_finalized_close(daily_story, quiet_days):
    clock = NOW + timedelta(days=quiet_days - 1)
    rows = archive().decode().splitlines()[:-1]
    rows[0] = clock.strftime("# Created: %Y-%m-%d 04:19 UTC")
    last = date.fromisoformat(daily_story["last_day"])
    for i in range(1, quiet_days + 1):
        rows.append(f"{last + timedelta(days=i)},16,15,1,1,2,FINAL")
    result = daily.parse_archive(("\n".join(rows) + "\n").encode(), captured=clock)
    if quiet_days == 3:
        assert result is None
        return
    assert result is not None and result["last_day"] == daily_story["last_day"]
    assert result["finalized_through"] == str(last + timedelta(days=quiet_days))
    assert "finalized_through" not in daily_story
    bundle = daily.build_bundle(result)
    assert bundle.event_id == daily.build_bundle(daily_story).event_id
    assert daily.validate_bundle(bundle, now=clock) == result
    assert bundle.headline_metric["value"] == 4


def test_adjacent_finalized_periods_cannot_be_compared_as_separate_streaks(daily_story):
    adjacent = dict(daily_story, previous_first_day="2026-11-25", previous_last_day="2026-11-26")
    with pytest.raises(daily.ReportHeld, match="c3s_daily_retained_finding_invalid"):
        daily.validate_bundle(daily.build_bundle(adjacent), now=NOW)
    separated = dict(daily_story, previous_first_day="2026-11-24", previous_last_day="2026-11-25")
    assert daily.validate_bundle(daily.build_bundle(separated), now=NOW) == separated


@pytest.mark.parametrize(("before", "after"), [
    (b"2026-11-21,", b"2026-11-20,"),
    (b"2026-11-26,", b"2026-11-25,"),
    (b"FINAL\n2026-11-30", b"PRELIMINARY\n2026-11-30"),
    (b"16.1,15,1.1,1,2.1,", b"16.1,15,1.1,1,9.1,"),
    (b"16.1,15,1.1,1,2.1,", b"16.1,15,1.1,1,NaN,"),
    (b"2026-12-03 04:19", b"2026-12-04 04:19"),
    (b"# Units: degC", b"# Units: degF"),
])
def test_invalid_archive_never_supplies_a_record(daily_story, before, after):
    with pytest.raises(daily.ReportHeld):
        daily.parse_archive(archive().replace(before, after, 1), captured=NOW)


def copy(finding):
    return daily.copy_options(finding)[0]


def test_unbound_finding_with_same_hash_cannot_reuse_live_archive(daily_story, monkeypatch):
    monkeypatch.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
    monkeypatch.setattr(daily, "fetch_report", lambda: daily_story)
    edited_finding = dict(daily_story, first_day="2026-11-26")
    b = daily.build_bundle(edited_finding)
    assert daily.current_bundle_hold(b, clock=lambda: NOW, live=False) is None
    assert daily.current_bundle_hold(b, clock=lambda: NOW, live=True) == "c3s_daily_archive_changed"
    assert daily.current_bundle_hold(
        b, clock=lambda: NOW + timedelta(days=2), live=False,
    ) == "c3s_daily_retained_finding_invalid"


@pytest.fixture
def connected(monkeypatch, daily_story):
    for k, v in {
        "ANTHROPIC_API_KEY": "invented-no-access", "GEMINI_API_KEY": "invented-no-access",
        "THEHEAT_CRITIC_ENABLED": "1", "THEHEAT_CRITIC_REVISE_ENABLED": "1", "THEHEAT_WRITER_SAMPLES": "3",
        "THEHEAT_TRIAGE_ENABLED": "0", "THEHEAT_REFILL_ENABLED": "0",
        "THEHEAT_OBSERVED_REPORT_MONTH": daily.NOMINATION, "THEHEAT_OBSERVED_WEATHER_ONLY": "1",
        "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED": "1", "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1",
        "THEHEAT_AUTOMATIC_PUBLICATION_EPOCH": "invented-observed-epoch",
        "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main", "GITHUB_RUN_ATTEMPT": "1",
    }.items():
        monkeypatch.setenv(k, v)

    monkeypatch.setattr(safety, "GEMINI_API_KEY", "invented-no-access")
    monkeypatch.setattr(pipeline, "run_safety_pipeline", safety.run_safety_pipeline)
    # Only HTTPS is supplied. The real client inventory, parser, runner and
    # every promotion stage execute in the checkout with invented responses.
    reads = []
    bodies = [archive()] * 3

    class Response:
        status_code = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def iter_content(self, _size):
            yield bodies.pop(0)

        def raise_for_status(self):
            return None

    def download(session, url, **kwargs):
        assert session.trust_env is False
        assert url == daily.ARCHIVE
        assert kwargs["allow_redirects"] is False and kwargs["stream"] is True and kwargs["timeout"] == (5, 5)
        reads.append(url)
        return Response()

    monkeypatch.setattr("requests.Session.get", download)
    return reads, bodies


def models(monkeypatch, events, text):
    stages = stage_fakes(events, copy=text)
    monkeypatch.setattr(pipeline.writer, "write_tweet", stages[0])
    monkeypatch.setattr(safety, "check_llm", stages[1])
    monkeypatch.setattr(pipeline.fact_check, "fact_check", stages[2])
    monkeypatch.setattr(pipeline.critic, "critic_review", stages[3])


def run():
    state = deepcopy(DEFAULT_STATE)
    telemetry = {"id": "invented-daily-run", "mode": "observed_report", "sources": []}
    with freeze_time(NOW):
        run_observed_report(state, telemetry)
    return state, telemetry


def test_actual_writer_and_required_checks_save_one_manual_draft(monkeypatch, daily_story, connected):
    from src.orchestrator import posting

    reads, bodies = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    state, telemetry = run()
    assert seen == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    assert len(reads) == 3 and not bodies
    assert telemetry["sources"][0]["source"] == daily.KEY
    assert len(state["drafts"]) == 1
    draft = state["drafts"][0]
    assert draft["status"] == "pending" and draft["review_binding"]["kind"] == "model"
    assert draft["text"] == copy(daily_story) + "\n" + daily.LINK
    assert not draft.get("approval_binding") and not draft.get("auto_approve_at")
    assert draft["approval_policy"]["mode"] == "manual_only"
    assert draft["approval_policy"]["can_auto_approve"] is False

    # The existing sender refuses an automatic binding even with global
    # publication controls on. It also refuses obsolete copy before delivery.
    monkeypatch.setattr(posting, "_utc_now", lambda: NOW)
    changed = dict(draft, approval_binding={"mode": "auto"})
    assert posting._current_nws_source(changed, live=True) == "c3s_daily_manual_review_required"
    changed = dict(draft, text=draft["text"].replace("2°C", "3°C"))
    assert posting._current_nws_source(changed, live=True) == "c3s_daily_copy_scope"
    assert len(reads) == 3
    bodies.append(archive(record=False))
    with freeze_time(NOW):
        assert posting._current_nws_source(draft, live=True) == "c3s_daily_archive_changed"
    assert len(reads) == 4


@pytest.mark.parametrize(("recheck", "expected_events"), [
    (0, []),
    (1, []),
    (2, ["writer", "safety", "fact_check", "critic"]),
])
def test_updated_or_nonrecord_archive_stops_at_first_boundary(monkeypatch, daily_story, connected, recheck, expected_events):
    _, bodies = connected
    bodies[recheck] = archive(record=False)
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    state, _telemetry = run()
    assert not state["drafts"]
    assert seen == expected_events
    assert len(bodies) == 2 - recheck


@pytest.mark.parametrize("read_count", [2, 3])
@pytest.mark.parametrize("delay", ["source_read", "local_preflight"])
def test_expired_archive_stops_writer_or_save(monkeypatch, daily_story, connected, read_count, delay):
    from src.editorial import policy

    reads, _ = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    fetch = daily.fetch_report
    expiry = datetime.fromisoformat(daily_story["issued_at"]) + daily.WINDOW
    state = deepcopy(DEFAULT_STATE)

    with freeze_time(expiry - timedelta(seconds=1)) as clock:
        def fetch_across_cutoff():
            result = fetch()
            if delay == "source_read" and len(reads) == read_count:
                clock.tick(timedelta(seconds=1))
            return result

        monkeypatch.setattr(daily, "fetch_report", fetch_across_cutoff)
        if delay == "local_preflight":
            owner, method = ((pipeline.memory, "build_memory_slice") if read_count == 2
                             else (policy, "current_editorial_policy"))
            preflight = getattr(owner, method)

            def delayed_preflight(*args, **kwargs):
                result = preflight(*args, **kwargs)
                if len(reads) == read_count and datetime.now(UTC) < expiry:
                    clock.tick(timedelta(seconds=1))
                return result

            monkeypatch.setattr(owner, method, delayed_preflight)
        run_observed_report(state, {"id": "invented-expiry", "mode": "observed_report", "sources": []})

    assert len(reads) == read_count
    assert seen == ([] if read_count == 2 else ["writer", "safety", "fact_check", "critic"])
    assert not state["drafts"]


def test_wrong_copy_stops_before_safety_and_required_models(monkeypatch, daily_story, connected):
    seen = []
    models(monkeypatch, seen, copy(daily_story).replace("4 straight", "5 straight"))
    state, _telemetry = run()
    assert seen == ["writer"]
    assert not state["drafts"]


def test_nomination_respects_pause_before_any_source_io(monkeypatch, connected):
    reads, _bodies = connected
    monkeypatch.setenv("THEHEAT_PRODUCTION_PAUSED", "1")
    state, telemetry = run()
    assert not state["drafts"] and not reads
    assert telemetry["sources"][0]["error"] == "c3s_generation_paused"


@pytest.mark.parametrize(("key", "value"), [
    ("GITHUB_RUN_ATTEMPT", "2"),
    ("GITHUB_REF", "refs/heads/unreviewed"),
    ("GITHUB_EVENT_NAME", "schedule"),
    ("THEHEAT_AUTOMATIC_SELECTION_ONLY", "1"),
])
def test_daily_nomination_outside_first_manual_main_attempt_is_free(monkeypatch, daily_story, connected, key, value):
    reads, _bodies = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    monkeypatch.setenv(key, value)
    state, telemetry = run()
    assert reads == seen == state["drafts"] == []
    assert telemetry["sources"][0]["error"] == "c3s_daily_explicit_report_run_required"


@pytest.mark.parametrize("boundary", ["writer", "save"])
def test_direct_writer_or_save_without_report_invocation_are_free(monkeypatch, daily_story, connected, boundary):
    from src.orchestrator.draft_save import save_draft
    from src.two_bot.bundle_capture import capture_bundle

    reads, _bodies = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    bundle = daily.build_bundle(daily_story)
    state = deepcopy(DEFAULT_STATE)
    with freeze_time(NOW):
        if boundary == "writer":
            assert pipeline.generate_draft(bundle, state) is None
        else:
            assert not save_draft(f"{copy(daily_story)}\n{daily.LINK}", state, daily.KIND, bundle.event_id,
                                  review_context={"two_bot": {"bundle": capture_bundle(bundle).payload()}})
    assert reads == seen == state["drafts"] == []


@pytest.mark.parametrize("read_count", [2, 3])
def test_context_change_during_source_reread_holds_writer_or_save(monkeypatch, daily_story, connected, read_count):
    import requests

    reads, _bodies = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    download = requests.Session.get

    def retire_attempt(session, url, **options):
        response = download(session, url, **options)
        if len(reads) == read_count:
            monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
        return response

    monkeypatch.setattr(requests.Session, "get", retire_attempt)
    state, _telemetry = run()
    assert len(reads) == read_count and not state["drafts"]
    expected = [] if read_count == 2 else ["writer", "safety", "fact_check", "critic"]
    assert seen == expected


@pytest.mark.parametrize("history", ["confirmed", "unknown", "draft", "posted_event", "malformed"])
def test_existing_daily_event_history_blocks_a_new_report_before_the_writer(monkeypatch, daily_story, connected, history):
    reads, _bodies = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    state = deepcopy(DEFAULT_STATE)
    event = daily.build_bundle(daily_story).event_id
    if history == "draft":
        state["drafts"].append({"id": "retained-example", "event_id": event, "status": "pending"})
    elif history == "posted_event":
        state["posted_events"].append(event)
    elif history == "malformed":
        state["publish_ledger"][event] = None
    else:
        state["publish_ledger"][event] = {
            "phase": history, "tweet_id": "invented-existing-x" if history == "confirmed" else None,
        }
    original_drafts, original_ledger = deepcopy(state["drafts"]), deepcopy(state["publish_ledger"])
    telemetry = {"id": "invented-repeat", "mode": "observed_report", "sources": []}
    with freeze_time(NOW):
        run_observed_report(state, telemetry)
    assert len(reads) == 1 and seen == []
    assert state["drafts"] == original_drafts and state["publish_ledger"] == original_ledger
    source = telemetry["sources"][0]
    assert source["status"] == "success" and source["promoted"] == source["drafted"] == 0
    assert source["details"]["admission_hold"] == "c3s_daily_event_retained_or_unresolved"


@pytest.mark.parametrize("read_count", [2, 3])
def test_new_delivery_evidence_during_reread_holds_writer_or_save(monkeypatch, daily_story, connected, read_count):
    import requests

    reads, _bodies = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    state = deepcopy(DEFAULT_STATE)
    event = daily.build_bundle(daily_story).event_id
    entry = {"phase": "submitted", "intent_id": "invented-earlier-intent"}
    download = requests.Session.get

    def add_evidence(session, url, **options):
        response = download(session, url, **options)
        if len(reads) == read_count:
            state["publish_ledger"][event] = deepcopy(entry)
        return response

    monkeypatch.setattr(requests.Session, "get", add_evidence)
    with freeze_time(NOW):
        run_observed_report(state, {"id": "invented-reread", "mode": "observed_report", "sources": []})
    expected = [] if read_count == 2 else ["writer", "safety", "fact_check", "critic"]
    assert seen == expected and len(reads) == read_count
    assert not state["drafts"] and state["publish_ledger"][event] == entry


def test_explicitly_unsent_daily_event_without_a_retained_draft_can_be_nominated(monkeypatch, daily_story, connected):
    reads, _bodies = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    state = deepcopy(DEFAULT_STATE)
    event = daily.build_bundle(daily_story).event_id
    state["publish_ledger"][event] = {"phase": "not_sent", "tweet_id": None}
    with freeze_time(NOW):
        run_observed_report(state, {"id": "invented-unsent", "mode": "observed_report", "sources": []})
    assert len(reads) == 3 and seen == ["writer", "safety", "fact_check", "critic"]
    assert len(state["drafts"]) == 1 and state["drafts"][0]["event_id"] == event


def test_direct_daily_writer_checks_retained_delivery_before_rereading(monkeypatch, daily_story, connected):
    from src.editorial.observed_scope import report_invocation

    reads, _bodies = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    bundle = daily.build_bundle(daily_story)
    state = deepcopy(DEFAULT_STATE)
    state["publish_ledger"][bundle.event_id] = {"phase": "unknown", "intent_id": "invented-intent"}
    with freeze_time(NOW), report_invocation(daily.NOMINATION, "observed_report"):
        assert pipeline.generate_draft(bundle, state) is None
    assert not reads and not seen and not state["drafts"]


@pytest.mark.parametrize("updated_before_send", [False, True])
def test_checked_draft_goes_through_existing_manual_sender(monkeypatch, daily_story, connected, updated_before_send):
    from src.editorial.revisions import authorize_draft
    from src.orchestrator import posting
    from src.posting import twitter
    from tests import live_content_harness as h

    reads, bodies = connected
    seen = []
    models(monkeypatch, seen, copy(daily_story))
    state, _telemetry = run()
    draft, = state["drafts"]
    with freeze_time(NOW):
        authorize_draft(draft, "manual", "invented-daily-intent")
    draft.update(status="approved", publish_intent_id="invented-daily-intent")
    transport = h.Transport(gist={"state.json": json.dumps(state)}, now=lambda: NOW)
    transport.install(monkeypatch.setattr)
    monkeypatch.setattr("src.state.GIST_ID", h.GIST_ID)
    monkeypatch.setattr("src.state.GITHUB_TOKEN", "invented-no-access")
    for name in ("API_KEY", "API_SECRET", "ACCESS_TOKEN", "ACCESS_SECRET"):
        monkeypatch.setattr(twitter, name, "invented-no-access")
    monkeypatch.setattr(posting, "run_safety_pipeline", safety.run_safety_pipeline)
    monkeypatch.setenv("DRAFT_ID", draft["id"])
    monkeypatch.setenv("PUBLISH_INTENT_ID", "invented-daily-intent")
    monkeypatch.setenv("THEHEAT_SENDER_TEXT_SOURCE", "state")
    bodies.extend((archive(), archive(record=not updated_before_send)))
    with freeze_time(NOW):
        posting.run_manual_tweet(state)
        assert len(reads) == 5 and not bodies
        assert seen == ["writer", "safety", "fact_check", "critic", "safety"]
        if updated_before_send:
            assert not transport.x_posts
            assert draft["publish_outcome"] == "not_sent"
            assert draft["status"] == "pending"
            assert state["publish_ledger"][draft["event_id"]]["phase"] == "not_sent"
        else:
            assert transport.x_posts == [draft["text"]]
            assert draft["status"] == "posted" and draft["tweet_id"] == "invented-x-1"
            posting.run_manual_tweet(state)
            assert len(transport.x_posts) == 1 and len(reads) == 5
