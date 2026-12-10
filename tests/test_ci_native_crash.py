"""Pure CI observer facades: no kernel changes, debugger or crash execution."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import types
from typing import Any

import pytest
import yaml

from scripts import ci_native_crash as observer
from scripts import ci_wait_diagnostic


@pytest.fixture
def facade(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    environment_file = root / "environment"
    calls = []
    state = {"pattern": "|/invented/collector --option $(literal)",
             "setup_error": False, "restore_error": False, "debugger_timeout": False,
             "limit": (0, observer.resource.RLIM_INFINITY)}
    original_read = Path.read_text

    def read(path, *args, **kwargs):
        if str(path) == "/proc/sys/kernel/core_pattern":
            pattern = state["pattern"]
            assert isinstance(pattern, str)
            return pattern + "\n"
        return original_read(path, *args, **kwargs)

    def run(command, **kwargs):
        calls.append((command, kwargs))
        if command[0] == "sudo":
            restoring = command[-1].startswith("kernel.core_pattern=|")
            state["pattern"] = command[-1].partition("=")[2]
            if state["restore_error"] if restoring else state["setup_error"]:
                raise subprocess.TimeoutExpired(command, 10)
            return subprocess.CompletedProcess(command, 0)
        if state["debugger_timeout"]:
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])
        return subprocess.CompletedProcess(command, 0, stdout=(
            b"Unfiltered argument=INVENTED_PRIVATE_VALUE\nOBSERVED_SIGNAL 11\n"
            b"FRAME 0 0 dump_frame\nFRAME 0 1 _Py_DumpASCII\n"
            b"FRAME 16 0 forbidden_thread\nFRAME 0 32 forbidden_depth\n"
            b"FRAME 0 2 argument=INVENTED_PRIVATE_VALUE\n"), stderr=b"private error")

    monkeypatch.setattr(Path, "read_text", read)
    monkeypatch.setattr(observer.shutil, "which", lambda x: "/invented/" + x)
    monkeypatch.setattr(observer.resource, "getrlimit", lambda _: state["limit"])
    monkeypatch.setattr(observer.resource, "setrlimit", lambda *args: calls.append(("limit", args)))
    monkeypatch.setattr(observer.subprocess, "run", run)
    monkeypatch.setattr(observer.subprocess, "Popen", lambda *a, **k: pytest.fail("test subprocess"))
    monkeypatch.setattr(observer.sys, "platform", "linux")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.delenv("PYTEST_PLUGINS", raising=False)
    monkeypatch.setenv("THEHEAT_CI_SAFE_DIAGNOSTIC", "1")
    monkeypatch.setattr(ci_wait_diagnostic, "SafeWaitPlugin", lambda config: object())

    def prepare():
        observer.prepare(root, environment_file)
        directory = Path(environment_file.read_text().splitlines()[0].partition("=")[2])
        monkeypatch.setenv("THEHEAT_CI_CORE_DIR", str(directory))
        return directory

    config = types.SimpleNamespace(getoption=lambda name: {
        "--ci-partition": "postgres", "--ci-postgres-shard": "8"}[name],
        pluginmanager=types.SimpleNamespace(register=lambda *_: None))
    return root, environment_file, calls, state, prepare, config


def rows(capsys):
    lines = capsys.readouterr().out.splitlines()
    assert all(line.startswith(observer.PREFIX) for line in lines)
    assert "INVENTED_PRIVATE_VALUE" not in "\n".join(lines)
    return [json.loads(line[len(observer.PREFIX):]) for line in lines]


def test_uncertain_kernel_write_already_has_restoration_information(facade, monkeypatch, capsys):
    root, environment_file, calls, state, prepare, _ = facade
    state["setup_error"] = True
    with pytest.raises(subprocess.TimeoutExpired):
        prepare()
    directory = Path(environment_file.read_text().splitlines()[0].partition("=")[2])
    assert directory.stat().st_mode & 0o777 == 0o700
    assert observer.finish(directory, "skipped") == 0
    assert state["pattern"] == "|/invented/collector --option $(literal)"
    assert len([command for command, _ in calls if isinstance(command, list)]) == 2
    assert not directory.exists()
    assert rows(capsys)[-1]["test_outcome"] == "skipped"


def test_plugin_records_only_the_real_interpreter_before_any_test(facade, capsys):
    _, _, calls, _, prepare, config = facade
    directory = prepare()
    observer.pytest_configure(config)
    identity = observer._read(directory / "interpreter.json")
    assert identity == {"pid": observer.os.getpid(), "executable": str(Path(sys.executable).resolve())}
    assert (directory / "interpreter.json").stat().st_mode & 0o777 == 0o600
    assert [value for name, value in calls if name == "limit"] == [
        (observer.resource.RLIMIT_CORE, (observer.CORE_LIMIT, observer.resource.RLIM_INFINITY))]
    assert observer.finish(directory, "success") == 0
    assert not directory.exists()
    assert rows(capsys)[-1]["test_outcome"] == "success"


def test_missing_debugger_refuses_before_network_or_kernel_change(facade, monkeypatch):
    root, environment, calls, _, prepare, _ = facade
    monkeypatch.setattr(observer.shutil, "which", lambda _: None)
    with pytest.raises(ValueError, match="debugger_unavailable"):
        prepare()
    assert calls == [] and not environment.exists() and not list(root.glob("theheat-native-*"))


def test_prepare_preserves_existing_plugins_and_exports_only_to_pg2(facade, monkeypatch, capsys):
    _, environment, _, _, prepare, _ = facade
    monkeypatch.setenv("PYTEST_PLUGINS", "invented_existing")
    directory = prepare()
    assert environment.read_text().splitlines() == [
        f"THEHEAT_CI_CORE_DIR={directory}",
        "PYTEST_PLUGINS=invented_existing,scripts.ci_native_crash",
    ]
    assert observer.finish(directory, "skipped") == 0
    rows(capsys)


@pytest.mark.parametrize("outcome", ["success", "cancelled", "skipped"])
def test_nonfailure_never_invokes_debugger_and_removes_all_private_cores(facade, capsys, outcome):
    _, _, calls, _, prepare, config = facade
    directory = prepare()
    observer.pytest_configure(config)
    (directory / f"core.{observer.os.getpid()}").write_bytes(b"invented, not a core")
    (directory / "core.9999").write_bytes(b"unrelated invented core")
    assert observer.finish(directory, outcome) == 0
    assert not any(command[0] == "/invented/gdb" for command, _ in calls if isinstance(command, list))
    assert not directory.exists()
    assert rows(capsys)[-1] == {"status": "finished", "test_outcome": outcome, "cleanup_failed": False}


def test_only_owned_pid_core_is_observed_once_with_no_private_output(facade, capsys):
    _, _, calls, _, prepare, config = facade
    directory = prepare()
    observer.pytest_configure(config)
    owned = directory / f"core.{observer.os.getpid()}"
    owned.write_bytes(b"invented, not a core")
    (directory / "core.9999").write_bytes(b"unrelated")
    assert observer.finish(directory, "failure") == 0
    gdb_calls = [(command, kwargs) for command, kwargs in calls if isinstance(command, list) and command[0] == "/invented/gdb"]
    assert len(gdb_calls) == 1
    command, kwargs = gdb_calls[0]
    assert command[command.index("--core") + 1] == str(owned)
    assert command[command.index("--se") + 1] == str(Path(sys.executable).resolve())
    assert "--nx" in command and "--nh" in command
    assert command.count("set auto-load off") == command.count("set debuginfod enabled off") == 1
    assert kwargs["timeout"] == 30
    emitted = rows(capsys)
    assert emitted[1]["records"] == ["OBSERVED_SIGNAL 11", "FRAME 0 0 dump_frame", "FRAME 0 1 _Py_DumpASCII"]
    assert not directory.exists()


@pytest.mark.parametrize("kind", ["missing", "timeout", "symlink", "hardlink"])
def test_unavailable_or_unsafe_native_evidence_is_explicit_and_not_a_test_pass(facade, capsys, kind):
    root, _, _, state, prepare, config = facade
    directory = prepare()
    observer.pytest_configure(config)
    core = directory / f"core.{observer.os.getpid()}"
    if kind != "missing":
        if kind == "symlink":
            outside = root / "unrelated"
            outside.write_bytes(b"preserve")
            core.symlink_to(outside)
        else:
            core.write_bytes(b"invented")
        if kind == "hardlink":
            observer.os.link(core, directory / "core.other")
        if kind == "timeout":
            state["debugger_timeout"] = True
    assert observer.finish(directory, "failure") == 0
    emitted = rows(capsys)
    assert emitted[1]["status"] == {"missing": "core_unavailable", "timeout": "debugger_timed_out", "symlink": "core_refused", "hardlink": "core_refused"}[kind]
    assert emitted[-1]["test_outcome"] == "failure"
    assert not directory.exists()
    if kind == "symlink":
        assert outside.read_bytes() == b"preserve"


def test_restoration_failure_removes_memory_and_refuses_clean_observer_status(facade, capsys):
    _, _, _, state, prepare, _ = facade
    directory = prepare()
    (directory / "core.9999").write_bytes(b"invented")
    state["restore_error"] = True
    assert observer.finish(directory, "success") == 2
    assert directory.exists() and list(directory.iterdir()) == []
    assert rows(capsys)[-1]["cleanup_failed"] is True


@pytest.mark.parametrize("field,value", [("--ci-partition", "core"), ("--ci-postgres-shard", "3")])
def test_plugin_cannot_run_in_other_jobs(facade, capsys, field, value):
    _, _, _, _, prepare, _ = facade
    directory = prepare()
    config = types.SimpleNamespace(getoption=lambda name: value if name == field else {"--ci-partition": "postgres", "--ci-postgres-shard": "2"}[name])
    observer.pytest_configure(config)
    assert not (directory / "interpreter.json").exists()
    assert observer.finish(directory, "skipped") == 0
    rows(capsys)


def test_inherited_nested_pytest_cannot_replace_the_parent_identity(facade, monkeypatch, capsys):
    _, _, calls, _, prepare, config = facade
    directory = prepare()
    observer.pytest_configure(config)
    original = (directory / "interpreter.json").read_bytes()
    monkeypatch.setattr(observer.os, "getpid", lambda: 987654321)
    observer.pytest_configure(config)
    assert (directory / "interpreter.json").read_bytes() == original
    assert sum(name == "limit" for name, _ in calls) == 1
    assert observer.finish(directory, "success") == 0
    rows(capsys)


def test_zero_hard_limit_is_refused_before_recording_a_test_identity(facade, capsys):
    _, _, _, state, prepare, config = facade
    directory = prepare()
    state["limit"] = (0, 0)
    with pytest.raises(RuntimeError, match="core_limit_unavailable"):
        observer.pytest_configure(config)
    assert not (directory / "interpreter.json").exists()
    assert observer.finish(directory, "failure") == 0
    rows(capsys)


@pytest.mark.parametrize("change", ["pid", "executable"])
def test_changed_interpreter_identity_refuses_debugger_but_still_restores(facade, capsys, change):
    _, _, calls, state, prepare, config = facade
    directory = prepare()
    observer.pytest_configure(config)
    identity = directory / "interpreter.json"
    value = json.loads(identity.read_text())
    value[change] = True if change == "pid" else "/invented/another-python"
    identity.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="interpreter_refused"):
        observer.finish(directory, "failure")
    assert not any(command[0] == "/invented/gdb" for command, _ in calls if isinstance(command, list))
    assert state["pattern"].startswith("|/invented/")
    assert not directory.exists()
    rows(capsys)


def test_private_metadata_symlinks_and_linked_directories_are_refused(facade, capsys):
    root, _, _, _, prepare, _ = facade
    directory = prepare()
    linked = root / "linked"
    linked.symlink_to(directory, target_is_directory=True)
    with pytest.raises(ValueError, match="private_directory_refused"):
        observer.finish(linked, "failure")
    linked.unlink()
    linked.symlink_to(directory / "restore.json")
    with pytest.raises(OSError):
        observer._read(linked)
    assert observer.finish(directory, "skipped") == 0
    rows(capsys)


def test_debugger_program_bounds_every_field_without_arguments(monkeypatch, capsys):
    class Frame:
        def name(self):
            return "private\nFRAME 0 0 injection"

        def older(self):
            return self

    class Thread:
        def switch(self):
            pass

    fake = types.SimpleNamespace(
        selected_inferior=lambda: types.SimpleNamespace(threads=lambda: [Thread()] * 20),
        newest_frame=Frame, parse_and_eval=lambda expression: 11 if expression == "$_siginfo.si_signo" else pytest.fail(expression),
    )
    monkeypatch.setitem(sys.modules, "gdb", fake)
    program = observer.GDB_PROGRAM.split("python\n", 1)[1].rsplit("\nend", 1)[0]
    exec(program, {})
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 514 and lines[:2] == ["OBSERVED_SIGNAL 11", "FAULTING_THREAD unavailable"]
    assert lines[-1] == "FRAME 15 31 unknown"
    assert all(line.endswith("unknown") for line in lines[2:])


def test_log_grammar_refuses_values_addresses_paths_and_partial_records():
    data = b"FRAME 0 0 okay\nFRAME 0 1 token=private\nFRAME 0 2 /tmp/path\n0xdeadbeef\n"
    assert observer._debugger_frames(data) == ["FRAME 0 0 okay"]
    assert observer._debugger_frames(b"FRAME 0 0 partial") == []
    assert len(observer._debugger_frames(b"FRAME 0 0 okay\n" * 10000)) == 514


def test_ci_guard_prevents_any_local_replay(monkeypatch, capsys):
    monkeypatch.setattr(observer.sys, "platform", "darwin")
    monkeypatch.setattr(observer, "prepare", lambda *args: pytest.fail("local native preparation"))
    assert observer.main() == 2
    assert rows(capsys) == [{"status": "ci_only"}]


def test_original_suite_string_and_matrix_remain_exact():
    workflow = yaml.safe_load((Path(__file__).resolve().parents[1] / ".github/workflows/bot.yml").read_text())
    job = workflow["jobs"]["test-partition"]
    assert job["timeout-minutes"] == 45
    assert len(job["strategy"]["matrix"]["include"]) == 15
    suite = next(step for step in job["steps"] if step.get("run", "").startswith("python -m pytest tests/ -v "))
    assert suite["run"] == 'python -m pytest tests/ -v -m "not voice_replay" --ci-partition=${{ matrix.partition }} --ci-postgres-shard=${{ matrix.postgres-shard }} --ci-core-shard=${{ matrix.core-shard || \'all\' }} --ci-critical-first --maxfail=1 --durations=20 -o faulthandler_timeout=${{ matrix.partition == \'postgres\' && (matrix.postgres-shard == \'1\' || matrix.postgres-shard == \'2\' || matrix.postgres-shard == \'5\' || matrix.postgres-shard == \'8\') && \'0\' || \'300\' }}'
    assert "continue-on-error" not in suite
    assert suite["env"] == {"THEHEAT_TEST_POSTGRES": "1", "THEHEAT_POSTGRES_BINDIR": "/usr/lib/postgresql/17/bin", "THEHEAT_CI_SAFE_DIAGNOSTIC": "${{ matrix.partition == 'postgres' && (matrix.postgres-shard == '1' || matrix.postgres-shard == '8') && '1' || '0' }}"}
    prepare = next(step for step in job["steps"] if step.get("name") == "Prepare private PG1/PG2/PG5/PG8 crash evidence")
    assert prepare["if"] == "matrix.partition == 'postgres' && (matrix.postgres-shard == '1' || matrix.postgres-shard == '2' || matrix.postgres-shard == '5' || matrix.postgres-shard == '8')"
    assert prepare["timeout-minutes"] == 3
    packages = next(step for step in job["steps"] if step.get("name") == "Install PostgreSQL 17 contract-test binaries")
    assert packages["env"] == {"THEHEAT_CI_INSTALL_GDB": "${{ " + prepare["if"] + " && '1' || '0' }}"}
    assert job["steps"].index(packages) < job["steps"].index(prepare)
    cleanup = next(step for step in job["steps"] if step.get("name") == "Observe and remove private PG1/PG2/PG5/PG8 crash evidence")
    assert cleanup["if"] == "always() && matrix.partition == 'postgres' && (matrix.postgres-shard == '1' || matrix.postgres-shard == '2' || matrix.postgres-shard == '5' || matrix.postgres-shard == '8') && env.THEHEAT_CI_CORE_DIR != ''"
    assert cleanup["timeout-minutes"] == 2
    assert cleanup["env"]["THEHEAT_CI_TEST_OUTCOME"] == "${{ steps.offline-suite.outcome }}"
    assert workflow["jobs"]["test"]["needs"] == ["test-partition", "test-dashboard"]


@pytest.mark.parametrize("outcome", ["success", "failure"])
@pytest.mark.parametrize("shard", ["1", "2", "5", "8"])
def test_selected_shard_records_its_owned_interpreter_and_keeps_outcome(facade, capsys, monkeypatch, outcome, shard):
    _, _, calls, _, prepare, _ = facade
    directory = prepare()
    registered = []
    replacement = object()
    monkeypatch.setenv("THEHEAT_CI_SAFE_DIAGNOSTIC", "1" if shard in {"1", "8"} else "0")
    monkeypatch.setattr(ci_wait_diagnostic, "SafeWaitPlugin", lambda config: replacement)
    config = types.SimpleNamespace(getoption=lambda name: {
        "--ci-partition": "postgres", "--ci-postgres-shard": shard}[name],
        getini=lambda name: 0,
        pluginmanager=types.SimpleNamespace(register=lambda *args: registered.append(args)))
    observer.pytest_configure(config)
    identity = observer._read(directory / "interpreter.json")
    assert identity == {"pid": observer.os.getpid(), "executable": str(Path(sys.executable).resolve())}
    assert registered == ([(replacement, "theheat-safe-wait-diagnostic")] if shard in {"1", "8"} else [])
    (directory / f"core.{identity['pid']}").write_bytes(b"invented, not a core")
    assert observer.finish(directory, outcome) == 0
    debugger = [command for command, _ in calls if isinstance(command, list)
                and command[0] == "/invented/gdb"]
    assert len(debugger) == (1 if outcome == "failure" else 0)
    assert not directory.exists()
    assert rows(capsys)[-1] == {"status": "finished", "test_outcome": outcome, "cleanup_failed": False}


@pytest.mark.parametrize("shard", ["1", "8"])
def test_native_job_cannot_disable_the_required_replacement(facade, capsys, monkeypatch, shard):
    _, _, _, _, prepare, _ = facade
    directory = prepare()
    monkeypatch.delenv("THEHEAT_CI_SAFE_DIAGNOSTIC", raising=False)
    config = types.SimpleNamespace(getoption=lambda name: {
        "--ci-partition": "postgres", "--ci-postgres-shard": shard}[name])
    with pytest.raises(ValueError, match="required_safe_diagnostic_missing"):
        observer.pytest_configure(config)
    assert observer.finish(directory, "failure") == 0
    assert rows(capsys)[-1]["test_outcome"] == "failure"


@pytest.mark.parametrize(("thread_witness", "native_timeout", "error"), [
    ("1", 0, "thread_diagnostic"),
    ("0", 300, "unsafe_native_timer_still_enabled"),
])
@pytest.mark.parametrize("shard", ["2", "5"])
def test_threadless_shard_refuses_both_in_process_diagnostic_timers(
    facade, capsys, monkeypatch, shard, thread_witness, native_timeout, error,
):
    _, _, _, _, prepare, _ = facade
    directory = prepare()
    monkeypatch.setenv("THEHEAT_CI_SAFE_DIAGNOSTIC", thread_witness)
    config = types.SimpleNamespace(getoption=lambda name: {
        "--ci-partition": "postgres", "--ci-postgres-shard": shard}[name],
        getini=lambda name: native_timeout,
        pluginmanager=types.SimpleNamespace(register=lambda *_: pytest.fail("threadless shard registered a diagnostic thread")))
    match = f"pg{shard}_thread_diagnostic_refused" if error == "thread_diagnostic" else error
    with pytest.raises(ValueError, match=match):
        observer.pytest_configure(config)
    assert observer.finish(directory, "failure") == 0
    assert rows(capsys)[-1]["test_outcome"] == "failure"


@pytest.mark.parametrize("shard", ["1", "8"])
def test_nested_native_job_never_installs_a_second_timer(facade, capsys, monkeypatch, shard):
    _, _, _, _, prepare, config = facade
    directory = prepare()
    config.getoption = lambda name: {"--ci-partition": "postgres", "--ci-postgres-shard": shard}[name]
    observer.pytest_configure(config)  # Parent identity and its only diagnostic.
    assert (directory / "interpreter.json").is_file()
    monkeypatch.setattr(ci_wait_diagnostic, "SafeWaitPlugin", lambda config: pytest.fail("nested timer"))
    nested = types.SimpleNamespace(getoption=lambda name: {
        "--ci-partition": "postgres", "--ci-postgres-shard": shard}[name])
    observer.pytest_configure(nested)
    assert observer.finish(directory, "success") == 0
    rows(capsys)


@pytest.mark.parametrize("shard", ["0", "3", "4", "6", "7", "9", "10", "11", "all"])
def test_unselected_postgres_shards_cannot_record_a_crash_identity(facade, capsys, shard):
    _, _, calls, _, prepare, _ = facade
    directory = prepare()
    config = types.SimpleNamespace(getoption=lambda name: {
        "--ci-partition": "postgres", "--ci-postgres-shard": shard}[name])
    observer.pytest_configure(config)
    assert not (directory / "interpreter.json").exists()
    assert not any(name == "limit" for name, _ in calls)
    assert observer.finish(directory, "skipped") == 0
    assert not directory.exists()
    assert rows(capsys)[-1]["test_outcome"] == "skipped"


@pytest.mark.parametrize("selected", [0, 2, 15, 16, None, "unavailable"])
def test_gdb_program_preserves_initial_faulting_thread_before_switching(monkeypatch, capsys, selected):
    """Execute only the observer's Python against invented GDB objects, never GDB/core/native code."""
    calls = []
    active = [selected]

    class Thread:
        def __init__(self, index):
            self.index = index
        def switch(self):
            calls.append(("switch", self.index))
            active[0] = self.index

    threads = [Thread(i) for i in range(17)]
    def selected_thread():
        calls.append(("selected", active[0]))
        if selected == "unavailable":
            raise ValueError("INVENTED_PRIVATE_VALUE")
        return None if selected is None else threads[selected]

    gdb: Any = types.ModuleType("gdb")
    gdb.selected_thread = selected_thread
    gdb.selected_inferior = lambda: types.SimpleNamespace(threads=lambda: threads)
    gdb.parse_and_eval = lambda expression: 11
    gdb.newest_frame = lambda: types.SimpleNamespace(name=lambda: "invented_frame", older=lambda: None)
    monkeypatch.setitem(sys.modules, "gdb", gdb)
    program = observer.GDB_PROGRAM.split("\npython\n", 1)[1].rsplit("\nend", 1)[0]
    exec(compile(program, "invented-observer", "exec"), {})
    raw = capsys.readouterr().out
    expected = "unavailable" if selected in (None, 16, "unavailable") else str(selected)
    assert f"FAULTING_THREAD {expected}" in raw.splitlines()
    assert calls[0] == ("selected", selected)
    assert [call for call in calls if call[0] == "switch"] == [("switch", i) for i in range(16)]
    assert "INVENTED_PRIVATE_VALUE" not in raw
    records = observer._debugger_frames(raw.encode())
    assert records == raw.splitlines() and len(records) == 18


def test_faulting_thread_record_is_closed_bounded_and_never_leaks_raw_debugger_output():
    accepted = ["FAULTING_THREAD 0", "FAULTING_THREAD 15", "FAULTING_THREAD unavailable"]
    rejected = ["FAULTING_THREAD -1", "FAULTING_THREAD 16", "FAULTING_THREAD 00", "FAULTING_THREAD 0 private",
                "FAULTING_THREAD 0xDEADBEEF", "FAULTING_THREAD /private/core", "FAULTING_THREAD unavailable private"]
    assert observer._debugger_frames(("\n".join([*accepted, *rejected]) + "\n").encode()) == accepted
    assert observer._debugger_frames(b"FAULTING_THREAD 1") == []
    full = ["OBSERVED_SIGNAL 11", "FAULTING_THREAD 15", *[
        f"FRAME {thread} {depth} function" for thread in range(16) for depth in range(32)]]
    assert len(full) == 514
    assert observer._debugger_frames(("\n".join(full + ["FRAME 0 0 excess"]) + "\n").encode()) == full
