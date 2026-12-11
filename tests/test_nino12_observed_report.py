from copy import deepcopy
from datetime import UTC, date, datetime
from hashlib import sha256
from unittest.mock import Mock

from freezegun import freeze_time
import pytest

from src.commands.schema import utc_text
from src.data import nino12_monthly_capture
from src.editorial import nino12_monthly_story as nino12
from src.orchestrator.draft_save import save_draft
from src.orchestrator.observed_report import run_observed_report
from src.state import DEFAULT_STATE
from src.two_bot import pipeline
from src.two_bot.bundle_capture import capture_bundle
from tests import live_content_harness
from tests.nhc_advisory_pipeline_helpers import stage_fakes
from tests.nino12_fixtures import archive

NOW = datetime(2026, 12, 3, 12, 30, tzinfo=UTC)
MONTH = date(2026, 11, 1)
COPY = ("The sea off Peru and Ecuador ran 2.30°C (4.1°F) above normal in November 2026, "
        "the largest monthly departure in NOAA’s series since 1982.")


@pytest.fixture(autouse=True)
def report_context(monkeypatch):
    live_content_harness.trap_network(monkeypatch.setattr)
    for name, value in {
        "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main", "GITHUB_RUN_ATTEMPT": "1",
        "THEHEAT_OBSERVED_REPORT_MONTH": "nino12:2026-11", "THEHEAT_OBSERVED_WEATHER_ONLY": "1",
        "THEHEAT_CRITIC_ENABLED": "1", "THEHEAT_PRODUCTION_PAUSED": "0",
        "THEHEAT_AUTOMATIC_SELECTION_ONLY": "0", "THEHEAT_REFILL_ENABLED": "0",
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_MAX_DRAFTS_PER_CYCLE": "1",
        "THEHEAT_WRITER_SAMPLES": "3", "THEHEAT_CRITIC_REVISE_ENABLED": "1",
        "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED": "1", "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1",
        "THEHEAT_AUTOMATIC_PUBLICATION_EPOCH": "invented-nino12-epoch",
        "ANTHROPIC_API_KEY": "invented-no-access", "GEMINI_API_KEY": "invented-no-access",
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr("src.voice.safety.GEMINI_API_KEY", "invented-no-access")


def capture(raw):
    return nino12_monthly_capture.Capture(raw, utc_text(NOW))


def run(state, *, mode="observed_report"):
    audit = {"mode": mode, "id": "invented-noaa-report", "sources": []}
    with freeze_time(NOW):
        run_observed_report(state, audit)
    assert audit["sources"][0]["source"] == nino12.SOURCE_KEY
    return audit


@pytest.mark.parametrize("phase", ["unchanged", "before_writer", "before_save"])
def test_report_nomination_runs_normal_selection_and_checked_pending_save(monkeypatch, phase):
    current = archive(MONTH)
    revised = current.replace(b" 2.30 ", b" 1.00 ")
    before_writer = revised if phase == "before_writer" else current
    before_save = revised if phase == "before_save" else current
    source = Mock(side_effect=[capture(row) for row in (current, before_writer, before_save)])
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", source)
    names = []
    for owner, attribute, function in zip(
        (pipeline.writer, pipeline, pipeline.fact_check, pipeline.critic),
        ("write_tweet", "run_safety_pipeline", "fact_check", "critic_review"),
        stage_fakes(names, copy=COPY), strict=True,
    ):
        monkeypatch.setattr(owner, attribute, function)
    state = deepcopy(DEFAULT_STATE)
    unrelated = {"id": "older-pending-c3s", "event_id": "older-month", "status": "pending",
                 "type": "monthly_climate_report", "text": "Earlier C3S report.",
                 "created_at": "2026-10-01T00:00:00Z"}
    state["drafts"] = [deepcopy(unrelated)]
    first = run(state)
    assert state["drafts"][0] == unrelated
    assert source.call_count == (2 if phase == "before_writer" else 3)
    assert names == ([] if phase == "before_writer" else ["writer", "safety", "fact_check", "critic"])
    assert state["publish_ledger"] == {}
    if phase == "unchanged":
        [draft] = state["drafts"][1:]
        saved = draft["review_context"]["two_bot"]["bundle"]["raw_signal_dump"]["evidence"]
        assert draft["text"] == COPY and draft["status"] == "pending"
        assert not draft.get("approval_binding") and not draft.get("auto_approve_at")
        assert draft["approval_policy"]["mode"] == "manual_only"
        assert saved["report_sha256"] is None and saved["table_sha256"] == sha256(current).hexdigest()
        assert first["sources"][0]["drafted"] == 1
        source.side_effect = [capture(current)]
        run(state)
        assert state["drafts"][0] == unrelated
        assert source.call_count == 4 and len(state["drafts"]) == 2 and len(names) == 4
    else:
        assert state["drafts"] == [unrelated]
        assert first["sources"][0]["drafted"] == 0


@pytest.mark.parametrize(("key", "value", "mode", "reason"), [
    ("GITHUB_EVENT_NAME", "schedule", "observed_report", "nino12_explicit_report_run_required"),
    ("GITHUB_REF", "refs/heads/other", "observed_report", "nino12_explicit_report_run_required"),
    ("GITHUB_RUN_ATTEMPT", "2", "observed_report", "nino12_explicit_report_run_required"),
    ("THEHEAT_AUTOMATIC_SELECTION_ONLY", "1", "observed_report", "nino12_explicit_report_run_required"),
    ("THEHEAT_PRODUCTION_PAUSED", "1", "observed_report", "nino12_generation_paused"),
    ("THEHEAT_CRITIC_ENABLED", "0", "observed_report", "nino12_observed_mode_and_critic_required"),
    ("THEHEAT_OBSERVED_REPORT_MONTH", "nino12:2026-10", "observed_report", "nino12_nomination_not_current"),
    ("THEHEAT_OBSERVED_REPORT_MONTH", "nino12:2026-11", "alerts", "nino12_explicit_report_run_required"),
    ("THEHEAT_MAX_DRAFTS_PER_CYCLE", "0", "observed_report", "nino12_report_held"),
])
def test_nomination_refusals_read_nothing(monkeypatch, key, value, mode, reason):
    monkeypatch.setenv(key, value)
    source = Mock()
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", source)
    state = deepcopy(DEFAULT_STATE)
    audit = run(state, mode=mode)
    assert state["drafts"] == []
    assert audit["sources"][0]["error"] == reason
    source.assert_not_called()


@pytest.mark.parametrize("incomplete", [True, False])
def test_incomplete_table_differs_from_complete_non_record(monkeypatch, incomplete):
    raw = archive(date(2026, 10, 1)) if incomplete else archive(MONTH).replace(b" 2.30 ", b" 1.00 ")
    source = Mock(return_value=capture(raw))
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", source)
    state = deepcopy(DEFAULT_STATE)
    audit = run(state)
    assert audit["sources"][0]["status"] == ("failed" if incomplete else "success")
    if incomplete:
        assert audit["sources"][0]["error"] == "nino12_monthly_period_unavailable"
    assert state["drafts"] == []
    source.assert_called_once()


def test_nomination_changes_after_acquisition_stop_the_writer(monkeypatch):
    def acquire():
        monkeypatch.setenv("THEHEAT_OBSERVED_REPORT_MONTH", "2026-11")
        return capture(archive(MONTH))

    fetch = Mock(side_effect=acquire)
    writer = Mock()
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", fetch)
    monkeypatch.setattr(pipeline.writer, "write_tweet", writer)
    state = deepcopy(DEFAULT_STATE)
    run(state)
    assert state["drafts"] == []
    fetch.assert_called_once()
    writer.assert_not_called()


@pytest.mark.parametrize("mode", [None, "alerts"])
def test_report_input_alone_cannot_reach_the_writer_or_save_boundary(monkeypatch, mode):
    nomination = "nino12:2026-11"
    bundle = nino12._bundle_from_table(archive(MONTH), f"{nino12.LINEAGE_PREFIX}2026-11",
                                       captured_at=utc_text(NOW), month=MONTH)
    assert bundle is not None and nino12.expected_copy(bundle) == COPY
    blocked = Mock(side_effect=AssertionError("source or model call outside the explicit report"))
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", blocked)
    monkeypatch.setattr(pipeline.writer, "write_tweet", blocked)
    before = deepcopy(DEFAULT_STATE)
    state, flags = deepcopy(before), {}
    with freeze_time(NOW), nino12.report_invocation(nomination, mode):
        assert pipeline.generate_draft(bundle, state, result_out=flags) is None
        assert flags["writer_started"] is False and flags["kill_reason"] == "nino12_explicit_report_run_required"
        assert not save_draft(COPY, state, bundle.signal_kind, bundle.event_id,
                              review_context={"two_bot": {"bundle": capture_bundle(bundle).payload()}})
    assert state == before
    blocked.assert_not_called()


@pytest.mark.parametrize(("timing", "evidence", "source_reads", "may_draft"), [
    ("retained", "confirmed", 1, False),
    ("retained", "padded", 1, False),
    ("retained", "padded_conflicting_clock", 1, False),
    ("retained", "conflicting", 1, False),
    ("writer_reread", "unknown", 2, False),
    ("save_reread", "confirmed", 3, False),
    ("retained", "not_sent", 3, True),
    ("retained", "padded_not_sent", 3, True),
    ("retained", "other_month", 3, True),
])
def test_report_cannot_rebuy_a_published_or_unresolved_record(
    monkeypatch, timing, evidence, source_reads, may_draft,
):
    current = archive(MONTH)
    state = deepcopy(DEFAULT_STATE)
    event = f"{nino12.LINEAGE_PREFIX}{MONTH:%Y-%m}"
    key = f" {event} " if evidence.startswith("padded") else event
    if evidence == "other_month":
        key = f"{nino12.LINEAGE_PREFIX}2026-10"
    if evidence == "unknown":
        row = {"phase": "unknown", "intent_id": "invented-possible-send"}
    elif evidence == "conflicting":
        row = {"phase": "not_sent", "attempt_conflicts": [{"phase": "submitted"}]}
    elif evidence in ("not_sent", "padded_not_sent", "padded_conflicting_clock"):
        row = {"phase": "not_sent", "intent_id": "invented-refused-before-egress"}
        if evidence == "padded_conflicting_clock":
            row["confirmed_at"] = utc_text(NOW)
    else:
        row = {"phase": "confirmed", "tweet_id": "12345", "confirmed_at": utc_text(NOW)}
    original_reads = 0

    def put_evidence():
        state["publish_ledger"][key] = deepcopy(row)

    def fetch():
        nonlocal original_reads
        original_reads += 1
        if (timing, original_reads) in (("writer_reread", 2), ("save_reread", 3)):
            put_evidence()
        return capture(current)

    if timing == "retained":
        put_evidence()
    monkeypatch.setattr(nino12_monthly_capture, "capture_monthly_table", fetch)
    stages = []
    for owner, attribute, fake in zip(
        (pipeline.writer, pipeline, pipeline.fact_check, pipeline.critic),
        ("write_tweet", "run_safety_pipeline", "fact_check", "critic_review"),
        stage_fakes(stages, copy=COPY), strict=True,
    ):
        monkeypatch.setattr(owner, attribute, fake)

    audit = run(state)

    assert bool(state["drafts"]) == may_draft
    assert state["publish_ledger"] == {key: row}
    assert original_reads == source_reads
    assert stages == (["writer", "safety", "fact_check", "critic"] if may_draft or timing == "save_reread" else [])
    assert audit["sources"][0]["drafted"] == int(may_draft)
    if not may_draft and timing == "retained":
        assert audit["sources"][0]["details"]["admission_hold"] == "nino12_event_retained_or_unresolved"
