"""CLI final persistence, using real finalization and no external providers."""
from copy import deepcopy
import json

import pytest
import requests

from src import state
from src.orchestrator import cli


def prepare(monkeypatch, outcomes, *, source_status="skipped"):
    initial = {"drafts": [], "run_history": [], "publish_ledger": {"old": {"tweet_id": "receipt-fixture"}}}
    monkeypatch.setattr("sys.argv", ["theheat", "auto_publish_due"])
    monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_ENABLED", "0")
    monkeypatch.setenv("THEHEAT_AUTOMATIC_PUBLICATION_EPOCH", "paused-test-fixture")
    monkeypatch.setattr(state, "read_state", lambda *, gist_writer: deepcopy(initial))
    monkeypatch.setattr(cli.runtime_inventory, "collect_runtime_inventory", lambda *args, **kwargs: {"git_sha": "fixture-sha", "mode": "auto_publish_due"})
    monkeypatch.setattr(cli.credentials, "collect_credential_expiry", lambda: {})
    monkeypatch.setattr(cli.usage_ledger, "drain_into_state", lambda value: 0)
    monkeypatch.setattr(cli.budget, "record_budget_health", lambda value: cli.budget.budget_status({}))
    attempts = []
    results = iter(outcomes)

    def write(value):
        attempts.append(deepcopy(value))
        return next(results)

    def dispatch(value, *, current_run):
        # Returning a replacement state must not lose the terminal report.
        updated = deepcopy(value)
        updated["drafts"] = [{"id": "offline-draft", "status": "pending", "text": "Synthetic retained text."}]
        current_run["sources"].append({"source": "offline", "status": source_status, "drafted": 1})
        return updated

    monkeypatch.setattr(state, "write_state", write)
    return {"auto_publish_due": dispatch}, attempts


@pytest.mark.parametrize("source_status,expected_status", [("skipped", "success"), ("partial_failure", "partial_failure")])
def test_one_final_write_contains_data_and_terminal_runtime(monkeypatch, source_status, expected_status):
    dispatchers, attempts = prepare(monkeypatch, [True], source_status=source_status)
    cli.main(dispatchers)
    assert len(attempts) == 1
    saved = attempts[0]
    assert saved["drafts"][0]["text"] == "Synthetic retained text."
    assert saved["publish_ledger"] == {"old": {"tweet_id": "receipt-fixture"}}
    assert saved["publication_control"]["enabled"] is False
    run = saved["run_history"][0]
    assert run["runtime_inventory"]["git_sha"] == "fixture-sha"
    assert run["status"] == expected_status and run["ended_at"]
    assert run["drafted_count"] == 1


def test_retry_uses_same_completed_report_without_duplicate_runs(monkeypatch, capsys):
    dispatchers, attempts = prepare(monkeypatch, [False, True])
    cli.main(dispatchers)
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert len(attempts[1]["run_history"]) == 1
    output = capsys.readouterr().out
    assert "retrying" in output and "State and run report saved" in output


def test_repeated_persistence_failure_cannot_report_workflow_success(monkeypatch, capsys):
    dispatchers, attempts = prepare(monkeypatch, [False, False])
    with pytest.raises(SystemExit) as error:
        cli.main(dispatchers)
    assert error.value.code == 1
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    output = capsys.readouterr().out
    assert "could not be confirmed saved" in output
    assert "Done" not in output and "State and run report saved" not in output


@pytest.mark.parametrize(("changed_remote", "initial_reply_lost"), [(False, False), (True, False), (False, True)])
def test_final_gist_save_identifies_only_a_prior_acknowledged_exact_payload(
    monkeypatch, capsys, changed_remote, initial_reply_lost,
):
    monkeypatch.setattr("sys.argv", ["theheat", "auto_publish_due"])
    monkeypatch.setenv("THEHEAT_STATE_BACKEND", "gist")
    monkeypatch.setenv("THEHEAT_GIST_WRITE_ROUTE", "legacy")
    monkeypatch.setattr(state, "GIST_ID", "fixture-gist")
    monkeypatch.setattr(state, "GITHUB_TOKEN", "fixture-credential-not-for-output")
    monkeypatch.setattr(cli.runtime_inventory, "collect_runtime_inventory", lambda *args, **kwargs: {})
    monkeypatch.setattr(cli.credentials, "collect_credential_expiry", lambda: {})
    remote = json.dumps({"_state_rev": 7})
    reads, writes = [], []

    def get(*args, **kwargs):
        reads.append(None)
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps({"id": "fixture-gist", "files": {"state.json": {"content": remote}}}).encode()
        return response

    def patch(*args, **kwargs):
        nonlocal remote
        remote = kwargs["json"]["files"]["state.json"]["content"]
        writes.append(json.loads(remote))
        if len(writes) == 1 and initial_reply_lost:
            raise requests.Timeout
        response = requests.Response()
        response.status_code = 200
        return response

    monkeypatch.setattr(state.requests, "get", get)
    monkeypatch.setattr(state.requests, "patch", patch)

    def dispatch(snapshot, *, current_run):
        nonlocal remote
        snapshot["publish_ledger"]["test-event"] = {"intent_id": "test-intent", "phase": "submitted",
            "text": "fixture text", "tweet_id": None, "at": "2026-12-08T01:00:00Z"}
        assert state.write_state(snapshot) is (not initial_reply_lost)
        if changed_remote:
            # Keep the revision number and change the saved bytes to cover an independent edit.
            updated = json.loads(remote)
            updated["posted_events"].append("other-fixture-event")
            remote = json.dumps(updated)
        final = snapshot["publish_ledger"]["test-event"]
        if not initial_reply_lost:
            final.update(phase="confirmed", tweet_id="12345", confirmed_at="2026-12-08T01:00:01Z")
        return snapshot

    cli.main({"auto_publish_due": dispatch})
    assert len(reads) == 3 and len(writes) == 2
    assert writes[-1]["_state_rev"] == 9
    assert writes[-1]["publish_ledger"]["test-event"]["tweet_id"] == (None if initial_reply_lost else "12345")
    assert ("other-fixture-event" in writes[-1]["posted_events"]) is changed_remote
    output = capsys.readouterr().out
    assert ("exact state acknowledged earlier in this run" in output) is (not changed_remote and not initial_reply_lost)
    assert ("write conflict re-merged" in output) is (changed_remote or initial_reply_lost)
    assert "State and run report saved" in output
    assert "fixture text" not in output and "fixture-credential-not-for-output" not in output


def test_gist_write_failure_diagnostic_excludes_sensitive_error_text(monkeypatch, capsys):
    monkeypatch.setattr(state, "GIST_ID", "fixture")
    monkeypatch.setattr(state, "GITHUB_TOKEN", "fixture-credential-not-for-output")
    response = requests.Response()
    response.status_code = 503

    def fail(*args, **kwargs):
        raise requests.HTTPError("private-draft-content and fixture-credential-not-for-output", response=response)

    monkeypatch.setattr(state.requests, "patch", fail)
    assert state._write_gist_state({}) is False
    output = capsys.readouterr().out
    assert "Gist write failed (HTTPError, HTTP 503)" in output
    assert "private-draft-content" not in output and "fixture-credential" not in output
