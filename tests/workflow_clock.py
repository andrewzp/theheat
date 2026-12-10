"""Ticking midday clocks for invented multi-process positive workflows only.

Real elapsed clocks and timers are preserved. Production modules receive no
clock hook; the fixture and its explicitly configured children share wall time.
"""
from contextlib import contextmanager
import atexit
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from datetime import UTC, datetime, timedelta
import time

from freezegun import api, freeze_time
import pytest

ELAPSED_CLOCKS = ("monotonic", "monotonic_ns", "perf_counter", "perf_counter_ns")


def midday_metadata():
    target = datetime.now(UTC).replace(hour=12, minute=0, second=0, microsecond=0)
    return {"fixed_at": target.isoformat(), "real_epoch": api.real_time()}


@contextmanager
def ticking_workflow_clock(metadata):
    target = datetime.fromisoformat(metadata["fixed_at"])
    target += timedelta(seconds=api.real_time() - metadata["real_epoch"])
    elapsed = {name: getattr(time, name) for name in ELAPSED_CLOCKS}
    freezer = freeze_time(target, tick=True)
    freezer.start()
    try:
        for name, clock in elapsed.items():
            setattr(time, name, clock)
        # Freezegun also rewrites the alias captured by subprocess at import.
        # Its real deadlines must use the same preserved elapsed clock.
        setattr(subprocess, "_time", elapsed["monotonic"])
        yield
    finally:
        freezer.stop()
        # A surrounding calendar canary also deliberately preserves these.
        for name, clock in elapsed.items():
            setattr(time, name, clock)
        setattr(subprocess, "_time", elapsed["monotonic"])


def start_child_clock(metadata):
    """Called only by credentialless, invented test workers."""
    context = ticking_workflow_clock(metadata)
    context.__enter__()
    # Close before interpreter module teardown, including stderr-merged workers.
    atexit.register(context.__exit__, None, None, None)
    return context


def current_clock_metadata():
    return {"fixed_at": datetime.now(UTC).isoformat(), "real_epoch": api.real_time()}


def clocked_python(*args):
    """Use the parent's shifted calendar in an explicitly launched test child."""
    if not os.environ.get("THEHEAT_TIME_TRAVEL_DAYS"):
        return [sys.executable, *args]
    runner = """
import json, runpy, sys
from tests.workflow_clock import start_child_clock
start_child_clock(json.loads(sys.argv[1]))
sys.argv = sys.argv[2:]
if sys.argv[0] == "-m":
    sys.argv.pop(0)
    runpy.run_module(sys.argv[0], run_name="__main__", alter_sys=True)
else:
    runpy.run_path(sys.argv[0], run_name="__main__")
"""
    return [sys.executable, "-c", runner, json.dumps(current_clock_metadata()), *args]


def install_clocked_python(bindir: Path):
    """Run the exact shell step while giving its Python script the fixture time."""
    entry = bindir / "python"
    entry.write_text(f'#!/bin/sh\nexec {shlex.join(clocked_python())} "$@"\n')
    entry.chmod(0o755)


@pytest.fixture
def positive_workflow_clock():
    metadata = midday_metadata()
    with ticking_workflow_clock(metadata):
        yield metadata
