"""Bounded catch-up reservation on invented Gist transport and the real workflow shell."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import requests
import yaml

from scripts import alerts_lane_catchup, automatic_catchup_provenance as proof
from src import state
from src.commands import gist_route

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "invented/theheat"
GIST_ID = "123abc"
NOW = datetime(2026, 11, 4, 19, 41, tzinfo=UTC)
BUDGET = {"THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_MAX_DRAFTS_PER_CYCLE": "1", "THEHEAT_WRITER_SAMPLES": "1",
          "THEHEAT_REFILL_ENABLED": "0", "THEHEAT_CRITIC_REVISE_ENABLED": "0"}


def _receipt(run_id=None, reserved_at=None):
    return {
        "truncated": False,
        "content": json.dumps({"schema_version": 1, "repository": REPOSITORY, "run_id": run_id,
                               "reserved_at": reserved_at}, sort_keys=True, separators=(",", ":")),
    }


def _saved_history(content=None):
    if content is None:
        content = json.dumps({"run_history": [
            {"mode": "alerts", "started_at": (NOW - timedelta(hours=7)).isoformat()},
        ]})
    return {"filename": state.STATE_FILENAME, "truncated": False,
            "size": len(content.encode("utf-8")), "content": content}


@pytest.fixture(params=[False, True], ids=["private", "public"])
def gist(monkeypatch, request):
    for name, value in {
        "GITHUB_REPOSITORY": REPOSITORY, "GITHUB_RUN_ID": "123", "GITHUB_EVENT_NAME": "schedule",
        "GITHUB_RUN_ATTEMPT": "1", "GITHUB_REF": "refs/heads/main", "THEHEAT_STATE_BACKEND": "gist",
        "GITHUB_WORKFLOW_REF": f"{REPOSITORY}/.github/workflows/bot.yml@refs/heads/main",
        "THEHEAT_SCHEDULED_ALERTS_CATCHUP": "1", gist_route.ROUTE_ENV: "", gist_route.MARKER_ENV: "",
        **BUDGET,
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(state, "GIST_ID", GIST_ID)
    monkeypatch.setattr(state, "GITHUB_TOKEN", "invented-token")

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz is UTC
            return NOW

    monkeypatch.setattr(state, "datetime", Clock)
    data = {"id": GIST_ID, "public": request.param, "files": {
        state.ALERTS_CATCHUP_FILENAME: _receipt(), state.STATE_FILENAME: _saved_history(),
    }}
    transport = SimpleNamespace(data=data, calls=[], lost_patch_response=False, stale_readback=False)

    def check_request(url, headers, timeout, allow_redirects):
        assert url == f"https://api.github.com/gists/{GIST_ID}"
        assert headers["Authorization"] == "token invented-token"
        assert timeout == 5 and allow_redirects is False

    def get(url, *, headers, timeout, allow_redirects):
        check_request(url, headers, timeout, allow_redirects)
        assert headers["Cache-Control"] == "no-cache"
        transport.calls.append("GET")
        snapshot = deepcopy(data)
        if transport.stale_readback and "PATCH" in transport.calls:
            snapshot["files"][state.ALERTS_CATCHUP_FILENAME] = _receipt()
        return SimpleNamespace(status_code=200, json=lambda: snapshot)

    def patch(url, *, headers, timeout, allow_redirects, json):
        check_request(url, headers, timeout, allow_redirects)
        assert set(json) == {"files"} and set(json["files"]) == {state.ALERTS_CATCHUP_FILENAME}
        transport.calls.append("PATCH")
        data["files"][state.ALERTS_CATCHUP_FILENAME] = {"truncated": False, **json["files"][state.ALERTS_CATCHUP_FILENAME]}
        if transport.lost_patch_response:
            raise requests.Timeout("invented response loss after persistence")
        return SimpleNamespace(status_code=200)

    monkeypatch.setattr(state.requests, "get", get)
    monkeypatch.setattr(state.requests, "patch", patch)
    return transport


def test_interrupted_collector_still_consumes_one_extra_slot(gist, monkeypatch):
    assert alerts_lane_catchup.main(["--reserve"]) == 0
    assert gist.calls == ["GET", "PATCH", "GET"]
    assert gist.data["files"][state.STATE_FILENAME] == _saved_history()
    assert gist.data["files"][state.ALERTS_CATCHUP_FILENAME] == _receipt("123", NOW.isoformat())
    # The collector dies before saving a run history entry. The next run still holds.
    monkeypatch.setenv("GITHUB_RUN_ID", "124")
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls == ["GET", "PATCH", "GET", "GET"]


@pytest.mark.parametrize("condition", ["newer", "duplicate", "short-content", "missing"])
def test_scheduled_reservation_refuses_if_saved_history_no_longer_allows_collection(gist, condition):
    files = gist.data["files"]
    if condition == "newer":
        files[state.STATE_FILENAME] = _saved_history(
            json.dumps({"run_history": [
                {"mode": "both", "started_at": (NOW - timedelta(hours=1)).isoformat()},
            ]}),
        )
    elif condition == "duplicate":
        files[state.STATE_FILENAME] = _saved_history(
            _saved_history()["content"].replace('"run_history":', '"run_history": [],"run_history":', 1),
        )
    elif condition == "short-content":
        files[state.STATE_FILENAME]["size"] += 1
    else:
        files.pop(state.STATE_FILENAME)
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls == ["GET"]
    assert files[state.ALERTS_CATCHUP_FILENAME] == _receipt()


@pytest.mark.parametrize("condition", ["newer", "incomplete", "still-stale"])
def test_receipt_readback_also_respects_latest_collection_history(gist, monkeypatch, condition):
    original_patch = state.requests.patch

    def patch_then_change_history(*args, **kwargs):
        response = original_patch(*args, **kwargs)
        files = gist.data["files"]
        if condition == "incomplete":
            files[state.STATE_FILENAME]["size"] += 1
        else:
            age = timedelta(minutes=20) if condition == "newer" else timedelta(hours=6)
            files[state.STATE_FILENAME] = _saved_history(json.dumps({"run_history": [
                {"mode": "both", "started_at": (NOW - age).isoformat()},
            ]}))
        return response

    monkeypatch.setattr(state.requests, "patch", patch_then_change_history)
    assert alerts_lane_catchup.main(["--reserve"]) == (0 if condition == "still-stale" else 2)
    assert gist.calls == ["GET", "PATCH", "GET"]
    assert gist.data["files"][state.ALERTS_CATCHUP_FILENAME] == _receipt("123", NOW.isoformat())


def test_receipt_readback_does_not_reuse_a_superseded_raw_file(gist, monkeypatch):
    old_url = f"https://gist.githubusercontent.com/invented/{GIST_ID}/raw/{'b' * 40}/state.json"
    current_url = old_url.replace("b" * 40, "c" * 40)
    old = _saved_history()["content"].encode()
    current = json.dumps({"run_history": [
        {"mode": "alerts", "started_at": (NOW - timedelta(minutes=20)).isoformat()},
    ]}).encode()
    # Identical length isolates revision identity from the existing byte count check.
    assert len(old) == len(current)
    gist.data["owner"] = {"login": "invented"}
    gist.data["files"][state.STATE_FILENAME].update(truncated=True, raw_url=old_url, content="")

    session = MagicMock()
    session.__enter__.return_value = session
    urls = []

    def get(url, **kwargs):
        urls.append(url)
        response = requests.Response()
        response.status_code = 200
        response._content = {old_url: old, current_url: current}[url]
        response._content_consumed = True
        context = MagicMock()
        context.__enter__.return_value = response
        return context

    session.get.side_effect = get
    monkeypatch.setattr(state.requests, "Session", lambda: session)
    original_patch = state.requests.patch

    def patch_then_advance_revision(*args, **kwargs):
        response = original_patch(*args, **kwargs)
        gist.data["files"][state.STATE_FILENAME]["raw_url"] = current_url
        return response

    monkeypatch.setattr(state.requests, "patch", patch_then_advance_revision)
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls == ["GET", "PATCH", "GET"]
    assert urls == [old_url, current_url]


@pytest.mark.parametrize("case", ["complete", "short", "foreign"])
def test_truncated_saved_history_requires_the_exact_raw_file_before_reserving(gist, monkeypatch, case):
    raw_url = f"https://gist.githubusercontent.com/invented/{GIST_ID}/raw/{'b' * 40}/state.json"
    raw = _saved_history()["content"].encode("utf-8")
    gist.data["owner"] = {"login": "invented"}
    gist.data["files"][state.STATE_FILENAME].update(
        truncated=True, raw_url=raw_url.replace("/invented/", "/foreign/") if case == "foreign" else raw_url,
        content='{"run_history":[]}', size=len(raw) + (1 if case == "short" else 0),
    )
    response = requests.Response()
    response.status_code = 200
    response._content = raw
    response._content_consumed = True
    session = MagicMock()
    session.__enter__.return_value = session
    session.get.return_value.__enter__.return_value = response
    monkeypatch.setattr(state.requests, "Session", lambda: session)
    assert alerts_lane_catchup.main(["--reserve"]) == (0 if case == "complete" else 2)
    assert gist.calls == (["GET", "PATCH", "GET"] if case == "complete" else ["GET"])
    if case == "foreign":
        session.get.assert_not_called()
    else:
        session.get.assert_called_once_with(raw_url, headers={"Cache-Control": "no-cache"}, timeout=30,
                                            stream=True, allow_redirects=False)
        assert session.trust_env is False


def test_readable_gist_without_write_token_cannot_reserve(gist, monkeypatch):
    monkeypatch.setattr(state, "GITHUB_TOKEN", "")
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls == []


def test_rejected_authenticated_write_never_grants_reservation(gist, monkeypatch):
    def denied(*args, **kwargs):
        gist.calls.append("PATCH")
        return SimpleNamespace(status_code=403)
    monkeypatch.setattr(state.requests, "patch", denied)
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls == ["GET", "PATCH"]
    assert gist.data["files"][state.ALERTS_CATCHUP_FILENAME] == _receipt()
    assert gist.data["files"][state.STATE_FILENAME] == _saved_history()


@pytest.mark.parametrize("failure", ["lost_patch_response", "stale_readback"])
def test_uncertain_reservation_never_permits_collection(gist, monkeypatch, failure):
    setattr(gist, failure, True)
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls.count("PATCH") == 1
    assert len(gist.calls) == (2 if failure == "lost_patch_response" else 3)
    setattr(gist, failure, False)
    monkeypatch.setenv("GITHUB_RUN_ID", "124")
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls.count("PATCH") == 1


@pytest.mark.parametrize("failure", ["missing", "public_wrong_gist", "unknown_visibility", "nonboolean_visibility", "wrong_gist", "wrong_repo", "truncated", "truncated_gist",
                                     "duplicate", "future", "naive"])
def test_missing_or_unknown_reservation_refuses_without_writing(gist, failure):
    files = gist.data["files"]
    record = files[state.ALERTS_CATCHUP_FILENAME]
    if failure == "missing":
        files.pop(state.ALERTS_CATCHUP_FILENAME)
    elif failure == "public_wrong_gist":
        gist.data["public"] = True
        gist.data["id"] = "other"
    elif failure == "unknown_visibility":
        gist.data.pop("public")
    elif failure == "nonboolean_visibility":
        gist.data["public"] = "false"
    elif failure == "wrong_gist":
        gist.data["id"] = "other"
    elif failure == "wrong_repo":
        record["content"] = record["content"].replace(REPOSITORY, "other/theheat")
    elif failure == "truncated":
        record["truncated"] = True
    elif failure == "truncated_gist":
        gist.data["truncated"] = True
    elif failure == "duplicate":
        record["content"] = record["content"].replace('"run_id":null', '"run_id":"777","run_id":null')
    elif failure == "future":
        files[state.ALERTS_CATCHUP_FILENAME] = _receipt("122", (NOW + timedelta(seconds=1)).isoformat())
    else:
        files[state.ALERTS_CATCHUP_FILENAME] = _receipt("122", NOW.replace(tzinfo=None).isoformat())
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls == ["GET"]


@pytest.mark.parametrize("name,value", [
    ("THEHEAT_SCHEDULED_ALERTS_CATCHUP", "0"), ("GITHUB_RUN_ATTEMPT", "2"),
    ("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/tags/main"),
    ("GITHUB_WORKFLOW_REF", f"{REPOSITORY}/.github/workflows/other.yml@refs/heads/main"),
    ("THEHEAT_STATE_BACKEND", "sqlite"),
])
def test_wrong_run_context_never_contacts_gist(gist, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls == []


@pytest.mark.parametrize("setting", BUDGET)
def test_extra_collection_requires_the_single_candidate_budget(gist, monkeypatch, setting):
    monkeypatch.setenv(setting, "0" if BUDGET[setting] == "1" else "1")
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls == []


@pytest.mark.parametrize("run_id,age_seconds,expected", [("122", 17099, 2), ("122", 17100, 0), ("123", 17100, 2)])
def test_reservation_window_and_run_identity(gist, run_id, age_seconds, expected):
    gist.data["files"][state.ALERTS_CATCHUP_FILENAME] = _receipt(run_id, (NOW - timedelta(seconds=age_seconds)).isoformat())
    assert alerts_lane_catchup.main(["--reserve"]) == expected
    assert gist.calls == (["GET", "PATCH", "GET"] if expected == 0 else ["GET"])


def test_reservation_obeys_serialized_route_writer_fence(gist, monkeypatch):
    monkeypatch.setenv(gist_route.ROUTE_ENV, "serialized")
    assert alerts_lane_catchup.main(["--reserve"]) == 2
    assert gist.calls == ["GET"]
    monkeypatch.setenv(gist_route.MARKER_ENV, "123:run")
    assert alerts_lane_catchup.main(["--reserve"]) == 0
    assert gist.calls == ["GET", "GET", "PATCH", "GET"]


@pytest.fixture
def sentinel(monkeypatch, gist, tmp_path):
    gist.data["files"][state.ALERTS_CATCHUP_FILENAME]["content"] = (
        gist.data["files"][state.ALERTS_CATCHUP_FILENAME]["content"].replace(REPOSITORY, proof.REPOSITORY))
    for key, value in {"GITHUB_REPOSITORY": proof.REPOSITORY, "GITHUB_WORKFLOW_REF": proof.BOT_WORKFLOW,
                       "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_ACTOR": "github-actions[bot]",
                       "GITHUB_TRIGGERING_ACTOR": "github-actions[bot]", "GITHUB_SHA": "a" * 40,
                       "REQUESTED_MODE": "alerts", "THEHEAT_AUTOMATIC_SELECTION_ONLY": "1",
                       "THEHEAT_AUTOMATIC_CATCHUP_RUN_ID": "122", "THEHEAT_VERIFIED_AUTOMATIC_CATCHUP": "true",
                       "THEHEAT_AUTOMATIC_CATCHUP_VALID_UNTIL": (NOW + timedelta(minutes=3)).isoformat()}.items():
        monkeypatch.setenv(key, value)
    history = tmp_path / "history.json"
    history.write_text(json.dumps({"run_history": [{"mode": "alerts", "started_at": (NOW - timedelta(hours=5)).isoformat()}]}))
    return gist, history


@pytest.mark.parametrize("age,expected", [(286, 0), (285, 2), (30, 2), (-1, 2)])
def test_marked_child_reserves_only_when_locked_history_is_stale(sentinel, age, expected):  # noqa: F811
    gist, history = sentinel
    history.write_text(json.dumps({"run_history": [{"mode": "both", "started_at": (NOW - timedelta(minutes=age)).isoformat()}]}))
    assert alerts_lane_catchup.main(["--reserve", "--reserve-state", str(history)]) == expected
    assert gist.calls == (["GET", "PATCH", "GET"] if expected == 0 else [])


def test_marked_child_holds_when_a_newer_collector_is_saved_before_reservation(sentinel):  # noqa: F811
    gist, history = sentinel
    gist.data["files"][state.STATE_FILENAME] = _saved_history(json.dumps({"run_history": [
        {"mode": "alerts", "started_at": (NOW - timedelta(minutes=25)).isoformat()},
    ]}))
    assert alerts_lane_catchup.main(["--reserve", "--reserve-state", str(history)]) == 2
    assert gist.calls == ["GET"]


@pytest.mark.parametrize("condition", [
    "unverified", "raw_mode", "wrong_parent", "expired", "unbounded", "missing", "corrupt", "duplicate", "nan", "overflow",
])
def test_marked_child_holds_before_any_reservation_write(sentinel, condition, monkeypatch):  # noqa: F811
    gist, history = sentinel
    if condition == "unverified":
        monkeypatch.setenv("THEHEAT_VERIFIED_AUTOMATIC_CATCHUP", "false")
    elif condition == "raw_mode":
        monkeypatch.setenv("THEHEAT_AUTOMATIC_SELECTION_ONLY", "0")
    elif condition == "wrong_parent":
        monkeypatch.setenv("THEHEAT_AUTOMATIC_CATCHUP_RUN_ID", "123")
    elif condition in {"expired", "unbounded"}:
        end = NOW + (timedelta(seconds=-1) if condition == "expired" else timedelta(hours=2))
        monkeypatch.setenv("THEHEAT_AUTOMATIC_CATCHUP_VALID_UNTIL", end.isoformat())
    elif condition == "missing":
        history.unlink()
    elif condition == "duplicate":
        history.write_text(history.read_text().replace('"run_history":', '"run_history": [],"run_history":', 1))
    elif condition in {"nan", "overflow"}:
        number = "NaN" if condition == "nan" else "1e9999"
        history.write_text(history.read_text().replace('"run_history":', f'"broken": {number}, "run_history":', 1))
    else:
        history.write_text('{"run_history": [}')
    assert alerts_lane_catchup.main(["--reserve", "--reserve-state", str(history)]) == 2
    assert not gist.calls


@pytest.mark.parametrize("expire_after_patch", [False, True])
def test_proof_expiring_during_reservation_never_permits_collection(sentinel, expire_after_patch, monkeypatch):  # noqa: F811
    gist, history = sentinel
    late = NOW + timedelta(minutes=4)
    clocks = iter((NOW, NOW, late) if expire_after_patch else (NOW, late))

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz is UTC
            return next(clocks)

    monkeypatch.setattr(state, "datetime", Clock)
    assert alerts_lane_catchup.main(["--reserve", "--reserve-state", str(history)]) == 2
    assert gist.calls == (["GET", "PATCH", "GET"] if expire_after_patch else ["GET"])


@pytest.mark.parametrize("marked,verified,readable,sets_confirmation", [
    (False, False, False, False), (True, False, True, False),
    (True, True, False, False), (True, True, True, True),
])
def test_actual_workflow_route_rechecks_a_proven_sentinel_child(tmp_path, marked, verified, readable, sets_confirmation):
    workflow = yaml.load((ROOT / ".github/workflows/bot.yml").read_text(), Loader=yaml.BaseLoader)
    jobs = workflow["jobs"]
    steps = {item["name"]: item for item in jobs["run"]["steps"] if "name" in item}
    condition = "inputs.automatic_catchup_run_id == ''"
    required = "needs.automatic-catchup-proof.outputs.eligible == 'true'"
    for job in ("run", "commands-before", "commands-after"):
        assert "automatic-catchup-proof" in jobs[job]["needs"]
        assert condition in jobs[job]["if"] and required in jobs[job]["if"] and "!cancelled()" in jobs[job]["if"]
    assert "steps.mode.outputs.sentinel_catchup != '1'" in steps["Service hourly sender before catch-up"]["if"]
    gate = "steps.mode.outputs.catchup != '1' || steps.catchup-reservation.outputs.confirmed == '1'"
    for step in ("Restore station thresholds cache", "Validate or download checksum-bound station thresholds",
                 "Run bot", "Service due drafts after scheduled collection"):
        assert gate in steps[step]["if"]

    output = tmp_path / "github-output"
    timeout = tmp_path / "timeout"
    timeout.write_text("#!/bin/bash\nshift 3\nexec \"$@\"\n")
    timeout.chmod(0o755)
    gh = tmp_path / "gh"
    gh.write_text('#!/bin/bash\n[[ "$*" == "gist view 123abc -f state.json" && "$GH_TOKEN" == "invented-token" ]] || exit 99\n'
                  '[[ "$READABLE" == 1 ]] || exit 1\nprintf "%s\\n" \'{"run_history": []}\'\n')
    gh.chmod(0o755)
    python = tmp_path / "python"
    python.write_text('#!/bin/bash\n[[ "$1 $2 $3 $4" == "-m scripts.alerts_lane_catchup --reserve --reserve-state"'
                      ' && "$(<"$5")" == \'{"run_history": []}\' ]] || exit 99\necho "read locked history"\n')
    python.chmod(0o755)
    env = {"PATH": str(tmp_path) + ":/usr/bin:/bin", "GITHUB_OUTPUT": str(output), "RUNNER_TEMP": str(tmp_path),
           "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main", "REQUESTED_MODE": "alerts",
           "THEHEAT_AUTOMATIC_SELECTION_ONLY": "1", "THEHEAT_AUTOMATIC_CATCHUP_RUN_ID": "122" if marked else "",
           "THEHEAT_VERIFIED_AUTOMATIC_CATCHUP": str(verified).lower(),
           "GIST_ID": "123abc", "GITHUB_TOKEN": "invented-token", "THEHEAT_SCHEDULED_ALERTS_CATCHUP": "1",
           "THEHEAT_SENTINEL_CATCHUP": "1", "READABLE": str(int(readable))}
    mode = steps["Determine mode"]["run"].replace("${{ github.event.schedule }}", "")
    routed = subprocess.run(["/bin/bash", "-e", "-c", mode], env=env, capture_output=True, text=True, timeout=5)
    if marked and not verified:
        assert routed.returncode == 2 and not output.exists()
        return
    assert routed.returncode == 0
    assert output.read_text().splitlines() == (
        ["catchup=1", "sentinel_catchup=1", "mode=alerts"] if marked else ["mode=alerts"])
    if marked:
        output.write_text("")
        reserved = subprocess.run(["/bin/bash", "-e", "-c", steps["Reserve additional catch-up"]["run"]],
                                  env=env, capture_output=True, text=True, timeout=5)
        assert reserved.returncode == 0
        assert output.read_text() == ("confirmed=1\n" if sets_confirmation else "")
        assert ("read locked history" in reserved.stdout) == sets_confirmation
        assert not list(tmp_path.glob("theheat-sentinel-state.*"))


@pytest.mark.parametrize("sender,reservation,collector,expected,exit_code", [
    (0, 0, 0, ["auto_publish_due", "reserve", "alerts"], 0),
    (0, 2, 0, ["auto_publish_due", "reserve"], 0),
    (0, 124, 0, ["auto_publish_due", "reserve"], 0),
    (1, 0, 0, ["auto_publish_due"], 1),
    (0, 0, 1, ["auto_publish_due", "reserve", "alerts"], 1),
])
def test_real_run_step_sends_first_and_collects_only_after_reservation(tmp_path, sender, reservation, collector, expected, exit_code):
    workflow = yaml.load((ROOT / ".github/workflows/bot.yml").read_text(), Loader=yaml.BaseLoader)
    steps = workflow["jobs"]["run"]["steps"]
    by_name = {item["name"]: item for item in steps if "name" in item}
    due = by_name["Service hourly sender before catch-up"]
    reserve = by_name["Reserve additional catch-up"]
    cache = by_name["Restore station thresholds cache"]
    verify = by_name["Validate or download checksum-bound station thresholds"]
    bot = by_name["Run bot"]
    indices = [steps.index(item) for item in (due, reserve, cache, verify, bot)]
    assert indices == sorted(indices) and len(set(indices)) == len(indices)
    assert due["env"] == bot["env"]
    assert all(reserve["env"][name] == bot["env"][name] for name in BUDGET)
    assert due["if"] == "steps.mode.outputs.catchup == '1' && steps.mode.outputs.sentinel_catchup != '1'"
    assert reserve["if"] == "steps.mode.outputs.catchup == '1'"
    gate = "steps.mode.outputs.catchup != '1' || steps.catchup-reservation.outputs.confirmed == '1'"
    assert all(gate in item["if"] for item in (cache, verify, bot))
    assert "continue-on-error" not in due and "continue-on-error" not in reserve
    bot_script = (bot["run"].replace("${{ steps.mode.outputs.mode }}", "alerts")
                  .replace("${{ steps.mode.outputs.catchup }}", "1"))
    script = due["run"] + "\n" + reserve["run"] + '\nif [[ "$(<"$GITHUB_OUTPUT")" == confirmed=1 ]]; then\n' + bot_script + "\nfi\n"
    python = tmp_path / "python"
    python.write_text('#!/bin/bash\ncase "$2 $3" in\n'
                      '  "src.main auto_publish_due") echo auto_publish_due; exit "$SENDER";;\n'
                      '  "scripts.alerts_lane_catchup --reserve") [[ "$THEHEAT_SCHEDULED_ALERTS_CATCHUP" == 1 ]] || exit 99; echo reserve; exit "$RESERVATION";;\n'
                      '  "src.main alerts") echo alerts; exit "$COLLECTOR";;\n'
                      '  *) exit 99;;\nesac\n')
    python.chmod(0o755)
    timeout = tmp_path / "timeout"
    timeout.write_text('#!/bin/bash\n[[ "$1 $2 $3" == "-k 1s 20s" ]] || exit 99\nshift 3\nexec "$@"\n')
    timeout.chmod(0o755)
    output = tmp_path / "output"
    output.touch()
    result = subprocess.run(["/bin/bash", "-e", "-o", "pipefail", "-c", script],
                            env={"PATH": str(tmp_path), "SENDER": str(sender), "RESERVATION": str(reservation),
                                 "COLLECTOR": str(collector), "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED": "0",
                                 "THEHEAT_SCHEDULED_ALERTS_CATCHUP": "1", "GITHUB_OUTPUT": str(output)},
                            capture_output=True, text=True, timeout=5, check=False)
    assert result.stdout.splitlines() == expected and result.returncode == exit_code
