"""The hourly slot collects alerts when GitHub skipped the alert slots, and only then.

Exercises scripts/alerts_lane_catchup.py directly and through the real bot.yml mode step
(bash, with an offline stand-in for `gh gist view` serving an invented state copy).
"""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

from freezegun import freeze_time
import pytest
import yaml

from tests.workflow_clock import install_clocked_python

ROOT = Path(__file__).resolve().parents[1]
from scripts import alerts_lane_catchup as catchup
from src.state import _merge_run_history, finalize_run, init_run

NOW = datetime(2026, 11, 4, 15, 41, tzinfo=timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def _state(*runs: tuple[str, datetime, str]) -> dict:
    return {"run_history": [{"mode": mode, "started_at": _iso(at), "status": status} for mode, at, status in runs]}


def _run(state, tmp_path, *, max_age=None):
    path = tmp_path / "state.json"
    path.write_text(json.dumps(state) if not isinstance(state, str) else state)
    argv = [str(path)] + ([f"--max-age-minutes={max_age}"] if max_age is not None else [])
    return catchup.main(argv, now=NOW)


def test_stale_lane_after_skipped_slots_collects(tmp_path):
    # 4 November: last alerts run 04:00, then only hourly sender runs fired.
    state = _state(("auto_publish_due", NOW - timedelta(minutes=5), "success"),
                   ("auto_publish_due", NOW - timedelta(hours=9), "partial_failure"),
                   ("alerts", NOW - timedelta(hours=11, minutes=41), "partial_failure"))
    assert _run(state, tmp_path) == 0


def test_fresh_lane_keeps_the_hourly_role(tmp_path):
    state = _state(("alerts", NOW - timedelta(minutes=30), "success"))
    assert _run(state, tmp_path) == 1


def test_window_boundary_and_delayed_slot_tolerance(tmp_path):
    # Exactly at the window: fresh. One minute past: collect. The default window exceeds the
    # 4 h cadence by 45 min, so a slot delayed ~30 min does not also trigger a catch-up.
    assert _run(_state(("alerts", NOW - timedelta(minutes=285), "success")), tmp_path) == 1
    assert _run(_state(("alerts", NOW - timedelta(minutes=286), "success")), tmp_path) == 0
    assert _run(_state(("alerts", NOW - timedelta(hours=4, minutes=30), "success")), tmp_path) == 1


def test_both_mode_and_failed_collection_runs_still_reset_the_clock(tmp_path):
    # Measured from the newest STARTED alerts/both run whatever its outcome: a failing source
    # run cannot make every hourly slot a collection run (no cost runaway).
    assert _run(_state(("both", NOW - timedelta(hours=1), "success")), tmp_path) == 1
    assert _run(_state(("alerts", NOW - timedelta(hours=1), "failed")), tmp_path) == 1
    assert _run(_state(("leaderboard", NOW - timedelta(hours=1), "success")), tmp_path) == 2


def test_two_collections_started_on_the_same_clock_are_saved_separately(tmp_path):
    with freeze_time(NOW - timedelta(hours=9)):
        first, second = init_run("alerts"), init_run("alerts")
        earlier = finalize_run({}, first)["run_history"]
    with freeze_time(NOW - timedelta(hours=9) + timedelta(microseconds=1)):
        later = finalize_run({}, second)["run_history"]
    assert first["started_at"] == second["started_at"]
    assert first["id"] != second["id"]
    merged = _merge_run_history(earlier, later)
    assert len(merged) == 2
    assert {row["id"] for row in merged} == {first["id"], second["id"]}
    assert _run({"run_history": merged}, tmp_path) == 0


@pytest.mark.parametrize("variant", ["changed_start", "running", "missing_status", "sender_copy", "paused_copy"])
def test_conflicting_legacy_run_starts_cannot_decide_recovery(tmp_path, variant):
    boundary = NOW.replace(microsecond=500_000)
    original_start = boundary - timedelta(minutes=285, microseconds=1)
    current = {"id": "run_alerts_20261104T105600Z", "mode": "alerts", "status": "success",
               "started_at": _iso(original_start), "ended_at": _iso(original_start + timedelta(minutes=1)), "sources": []}
    other = {**current, "started_at": _iso(original_start + timedelta(microseconds=1))}
    if variant == "running":
        other["status"] = "running"
    elif variant == "missing_status":
        other.pop("status")
    elif variant == "sender_copy":
        other["mode"] = "auto_publish_due"
    elif variant == "paused_copy":
        other = {**current, "status": "running", "collection_paused": True}
    equivalent = {**current, "started_at": original_start.astimezone(timezone(timedelta(hours=-5))).isoformat()}

    with freeze_time(boundary):
        for first, second in ((current, other), (other, current)):
            retained = _merge_run_history([first], [second])
            assert len(retained) == 1 and retained[0].get("retention_conflict") is True
            assert retained[0]["mode"] == "alerts"
            assert _merge_run_history(retained, [second])[0].get("retention_conflict") is True
            state = tmp_path / "conflict.json"
            state.write_text(json.dumps({"run_history": retained}))
            assert catchup.main([str(state)], now=boundary) == 2
        retained = _merge_run_history([current], [equivalent])
        assert "retention_conflict" not in retained[0]
        assert catchup.catchup_due({"run_history": retained}, now=boundary, max_age=timedelta(minutes=285))


def test_no_collection_history_keeps_sender_role(tmp_path):
    assert _run({"run_history": []}, tmp_path) == 2


@pytest.mark.parametrize("age,expected", [(timedelta(hours=1), 1), (timedelta(hours=9), 0)])
def test_completed_month_report_is_known_but_does_not_refresh_alerts_clock(tmp_path, age, expected):
    history = _state(("alerts", NOW-age, "success"), ("observed_report", NOW, "success"))
    assert _run(history, tmp_path) == expected


@pytest.mark.parametrize("flag", ["configuration_only", "collection_paused"])
def test_explicit_noncollection_does_not_reset_the_catchup_clock(tmp_path, flag):
    old = _state(("alerts", NOW - timedelta(hours=9), "partial_failure"))
    recent = _state(("both", NOW - timedelta(minutes=10), "success"))["run_history"][0]
    recent[flag] = True
    old["run_history"].append(recent)
    assert _run(old, tmp_path) == 0
    assert _run({"run_history": [recent]}, tmp_path) == 2


@pytest.mark.parametrize("extra", [
    {"collection_paused": "false"},
    {"configuration_only": 0},
    {"configuration_only": True, "sources": [{"source": "gpm_imerg", "status": "success"}]},
    {"collection_paused": True, "sources": {}},
])
def test_ambiguous_noncollection_evidence_cannot_enable_catchup(tmp_path, extra):
    old = _state(("alerts", NOW - timedelta(hours=9), "partial_failure"))
    old["run_history"][0].update(extra)
    assert _run(old, tmp_path) == 2


def test_completed_month_report_alone_does_not_prove_alerts_history(tmp_path):
    assert _run(_state(("observed_report", NOW, "success")), tmp_path) == 2


@pytest.mark.parametrize("path", ["finalize", "merge"])
@pytest.mark.parametrize("newer_mode", ["auto_publish_due", "configuration_only"])
@pytest.mark.parametrize("retention_conflict,decision", [(False, 0), (True, 2)])
def test_bounded_state_history_keeps_the_last_collection_clock(
    tmp_path, path, newer_mode, retention_conflict, decision,
):
    earlier = _state(("alerts", NOW - timedelta(hours=11), "partial_failure"))["run_history"][0]
    earlier["id"] = "invented-older-collector"
    earlier["retention_conflict"] = retention_conflict
    snapshot = {"run_history": [earlier]}
    newer = []
    for minute in range(40, 0, -2):
        row = _state(("auto_publish_due", NOW - timedelta(minutes=minute), "success"))["run_history"][0]
        row["id"] = f"invented-newer-{minute}"
        if newer_mode == "configuration_only":
            row.update(mode="both", configuration_only=True)
        newer.append(row)

    with freeze_time(NOW):
        if path == "merge":
            snapshot["run_history"] = _merge_run_history(snapshot["run_history"], newer)
        else:
            for row in newer:
                finalize_run(snapshot, row)
    assert len(snapshot["run_history"]) == 20
    assert snapshot["run_history"][-1] == earlier
    assert [row["id"] for row in snapshot["run_history"][:-1]] == [row["id"] for row in newer[:0:-1]]
    assert _run(snapshot, tmp_path) == decision


def test_sender_only_saves_preserve_both_the_clock_and_an_older_contradiction(tmp_path):
    older, newest = _state(
        ("alerts", NOW - timedelta(hours=12), "failed"),
        ("alerts", NOW - timedelta(hours=11), "success"),
    )["run_history"]
    older.update(id="conflicting", retention_conflict=True)
    newest["id"] = "unambiguous"
    ticks = [
        {**row, "id": f"sender-{index}"}
        for index, row in enumerate(_state(*(
            ("auto_publish_due", NOW - timedelta(minutes=minute), "success")
            for minute in range(1, 21)
        ))["run_history"])
    ]
    with freeze_time(NOW):
        histories = [
            _merge_run_history(ticks, [newest, older]),
            _merge_run_history(ticks[:-1], [newest, older]),
            _merge_run_history(ticks, [newest, {**older, "mode": "local_source_result"}]),
            _merge_run_history(ticks, [
                newest, {**older, "retention_conflict": False, "started_at": older["started_at"].replace("T", " ")},
            ]),
        ]
    assert [len(history) for history in histories] == [20] * 4
    assert all(history[-2] == newest for history in histories)
    assert histories[0][-1] == older
    assert histories[1][-1] == older
    assert histories[2][-1]["mode"] == "local_source_result"
    assert " " in histories[3][-1]["started_at"]
    assert [_run({"run_history": history}, tmp_path) for history in histories] == [2] * 4


def test_out_of_order_finalization_keeps_the_latest_clock(tmp_path):
    history = _state(*(
        ("auto_publish_due", NOW - timedelta(minutes=minute), "success")
        for minute in range(1, 20)
    ))["run_history"]
    old, current = _state(
        ("alerts", NOW - timedelta(hours=11), "success"),
        ("alerts", NOW - timedelta(hours=2), "success"),
    )["run_history"]
    snapshot = {"run_history": [*history, current]}
    with freeze_time(NOW):
        finalize_run(snapshot, old)
    assert len(snapshot["run_history"]) == 20
    assert current in snapshot["run_history"]
    assert _run(snapshot, tmp_path) == 1


def test_future_run_cannot_displace_permanent_collection_conflict():
    future, conflicting = _state(
        ("alerts", NOW + timedelta(hours=1), "success"),
        ("alerts", NOW - timedelta(hours=11), "failed"),
    )["run_history"]
    future["id"] = "future"
    conflicting.update(id="conflicting", retention_conflict=True)
    ticks = _state(*(
        ("auto_publish_due", NOW - timedelta(minutes=minute), "success")
        for minute in range(1, 21)
    ))["run_history"]
    with freeze_time(NOW):
        history = _merge_run_history(ticks, [future, conflicting])
    assert future in history and conflicting in history
    for offset in (timedelta(), timedelta(hours=12)):
        with pytest.raises(ValueError):
            catchup.catchup_due({"run_history": history}, now=NOW + offset, max_age=timedelta(hours=5))


@pytest.mark.parametrize("bad", ["not json", "[]", json.dumps({"drafts": []}),
                                 json.dumps({"run_history": "oops"})])
def test_unreadable_state_never_escalates(tmp_path, bad):
    assert _run(bad, tmp_path) == 2


def test_missing_file_and_invalid_window_never_escalate(tmp_path):
    assert catchup.main([str(tmp_path / "absent.json")], now=NOW) == 2
    assert _run(_state(), tmp_path, max_age=0) == 2


@pytest.mark.parametrize("row", ["x", {"mode": "alrets"}, {"mode": "alerts", "started_at": "garbage"},
                                {"mode": "both", "started_at": "2026-11-03T14:00:00"},
                                {"mode": "alerts", "started_at": "2026-11-04T16:00:00Z"}])
def test_unknown_history_keeps_sender_even_with_older_valid_alert(tmp_path, row):
    state = _state(("alerts", NOW - timedelta(hours=12), "success"))
    state["run_history"].append(row)
    assert _run(state, tmp_path) == 2


# --- through the real bot.yml mode step ------------------------------------------------------

def _mode_step():
    workflow = yaml.load((ROOT / ".github/workflows/bot.yml").read_text(), Loader=yaml.BaseLoader)
    return next(step for step in workflow["jobs"]["run"]["steps"] if step.get("id") == "mode")


def _select(tmp_path, *, schedule, gist_id="invented-gist", state=None, gh_fails=False,
            enabled="1", attempt="1", ref="refs/heads/main", event="schedule", gist_timeout=False):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    served = tmp_path / "served-state.json"
    if state is not None:
        served.write_text(state if isinstance(state, str) else json.dumps(state))
    gh = bin_dir / "gh"
    # Offline stand-in: only `gh gist view <id> -f state.json` is answered.
    gh.write_text("#!/bin/bash\ntouch \"$RUNNER_TEMP/gist-queried\"\n"
                  + ("exit 1\n" if gh_fails else
                     f'[ "$1 $2 $3 $4 $5" = "gist view {gist_id} -f state.json" ] || exit 9\ncat "{served}"\n'))
    gh.chmod(0o755)
    timeout = bin_dir / "timeout"
    timeout.write_text('#!/bin/bash\n[[ "$1 $2 $3" == "-k 1s 8s" ]] || exit 99\n'
                       '[[ "${FIXTURE_TIMEOUT:-0}" != 1 ]] || exit 124\nshift 3\nexec "$@"\n')
    timeout.chmod(0o755)
    (bin_dir / "python").unlink(missing_ok=True)
    install_clocked_python(bin_dir)
    step = _mode_step()
    script = step["run"].replace("${{ github.event.schedule }}", schedule)
    output = tmp_path / "github-output"
    output.unlink(missing_ok=True)
    env = {"GITHUB_OUTPUT": str(output), "RUNNER_TEMP": str(tmp_path), "PATH": f"{bin_dir}:/usr/bin:/bin",
           "GITHUB_EVENT_NAME": event, "GITHUB_RUN_ATTEMPT": attempt, "GITHUB_REF": ref,
           "THEHEAT_SCHEDULED_ALERTS_CATCHUP": enabled, "FIXTURE_TIMEOUT": "1" if gist_timeout else "0"}
    # Resolve the real workflow's mode input binding instead of inserting it in shell source.
    for key, expression in step["env"].items():
        if expression == "${{ inputs.mode }}":
            env[key] = "alerts" if event == "workflow_dispatch" else ""
    if gist_id:
        env["GIST_ID"] = gist_id
    subprocess.run(["/bin/bash", "-e", "-c", script], env=env, cwd=ROOT, check=True, timeout=30)
    assert not list(tmp_path.glob("theheat-alerts-state.*"))
    return output.read_text()


def _now_state(hours_since_alerts):
    now = datetime.now(timezone.utc)
    return _state(("alerts", now - timedelta(hours=hours_since_alerts), "success"))


@pytest.mark.parametrize("condition", ["duplicate history", "duplicate start", "nonfinite", "nested"])
def test_ambiguous_history_keeps_the_existing_sender(tmp_path, condition):
    stale = json.dumps(_now_state(9))
    newer = json.dumps(_now_state(1))
    if condition == "duplicate history":
        saved = newer[:-1] + "," + stale[1:]
    elif condition == "duplicate start":
        recent = _now_state(1)["run_history"][0]["started_at"]
        saved = stale.replace('"started_at":', f'"started_at":"{recent}","started_at":', 1)
    elif condition == "nonfinite":
        saved = '{"invalid":1e9999,' + stale[1:]
    else:
        saved = '{"nested":' + "[" * 10000 + "0" + "]" * 10000 + "," + stale[1:]
    assert _select(tmp_path, schedule="41 * * * *", state=saved) == "mode=auto_publish_due\n"
    assert _run(saved, tmp_path) == 2


def test_real_step_hourly_slot_collects_when_the_lane_is_stale(tmp_path):
    assert _select(tmp_path, schedule="41 * * * *", state=_now_state(11.7)) == "catchup=1\nmode=alerts\n"
    assert (tmp_path / "gist-queried").is_file()


@pytest.mark.parametrize("flag", ["configuration_only", "collection_paused"])
def test_real_hourly_step_preserves_recovery_opportunity_after_noncollection(tmp_path, flag):
    state = _now_state(9)
    state["run_history"].append({**_now_state(1)["run_history"][0], flag: True})
    assert _select(tmp_path, schedule="41 * * * *", state=state) == "catchup=1\nmode=alerts\n"


def test_real_step_hourly_slot_stays_sender_when_fresh(tmp_path):
    assert _select(tmp_path, schedule="41 * * * *", state=_now_state(1)) == "mode=auto_publish_due\n"


@pytest.mark.parametrize("context", [{"enabled": "0"}, {"enabled": ""}, {"attempt": "2"},
                                    {"attempt": ""}, {"ref": "refs/tags/main"}, {"ref": "refs/heads/other"}])
def test_real_step_unsafe_hourly_context_keeps_sender_without_gist_read(tmp_path, context):
    assert _select(tmp_path, schedule="41 * * * *", state=_now_state(12), **context) == "mode=auto_publish_due\n"
    assert not (tmp_path / "gist-queried").exists()


def test_real_step_manual_input_keeps_original_mode_without_gist_read(tmp_path):
    assert _select(tmp_path, schedule="41 * * * *", event="workflow_dispatch", state=_now_state(12)) == "mode=alerts\n"
    assert not (tmp_path / "gist-queried").exists()


@pytest.mark.parametrize("case", ["no_gist_id", "gh_fails", "bad_state", "timeout"])
def test_real_step_any_read_failure_keeps_the_sender_role(tmp_path, case):
    kwargs = {"no_gist_id": {"gist_id": "", "state": _now_state(20)},
              "gh_fails": {"gh_fails": True},
              "bad_state": {"state": ["not", "a", "state"]},
              "timeout": {"gist_timeout": True, "state": _now_state(20)}}[case]
    assert _select(tmp_path, schedule="41 * * * *", **kwargs) == "mode=auto_publish_due\n"


@pytest.mark.parametrize("schedule,expected", [("11 12 * * *", "both"), ("11 0,4,8,16,20 * * *", "alerts")])
def test_real_step_other_slots_never_read_state(tmp_path, schedule, expected):
    # The stand-in gh would fail; the alert/leaderboard slots must not consult it at all.
    assert _select(tmp_path, schedule=schedule, gh_fails=True) == f"mode={expected}\n"
    assert not (tmp_path / "gist-queried").exists()


def test_step_exposes_state_credentials_only_on_eligible_hourly_schedules():
    env = _mode_step()["env"]
    assert env["THEHEAT_SCHEDULED_ALERTS_CATCHUP"] == "${{ vars.THEHEAT_SCHEDULED_ALERTS_CATCHUP || '0' }}"
    for name in ("GIST_ID", "GH_TOKEN"):
        assert env[name].startswith("${{ github.event_name == 'schedule' && (github.event.schedule == '41 * * * *'")
        assert "|| github.event.schedule == '11 1,2,3,5,6,7,9,10,11,13,14,15,17,18,19,21,22,23 * * *')" in env[name]
        assert "github.ref == 'refs/heads/main' && github.run_attempt == '1'" in env[name]
        assert "vars.THEHEAT_SCHEDULED_ALERTS_CATCHUP == '1'" in env[name]
    assert os.path.exists(ROOT / "scripts/alerts_lane_catchup.py")
