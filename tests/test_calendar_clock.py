"""Calendar checks cover the nonpaid suite without shifting elapsed time."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import subprocess
import sys
import time

import yaml


def test_calendar_workflow_keeps_both_horizons_and_every_ci_partition():
    path = Path(__file__).resolve().parents[1] / ".github/workflows/time-travel-canary.yml"
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    assert workflow["permissions"] == {"contents": "read"}
    assert workflow["on"] == {"schedule": [{"cron": "17 8 * * 1"}], "workflow_dispatch": {}}
    assert workflow["concurrency"] == {"group": "time-travel-canary", "cancel-in-progress": "false"}

    job = workflow["jobs"]["canary"]
    assert job["timeout-minutes"] == "45"
    assert job["strategy"]["fail-fast"] == "false"
    matrix = job["strategy"]["matrix"]
    assert matrix["days"] == ["30", "365"]
    suites = matrix["suite"]
    assert len(suites) == len({suite["name"] for suite in suites}) == 4
    assert {(suite["partition"], suite["core_shard"]) for suite in suites} == {
        ("core", "0"), ("core", "1"), ("postgres", "all"), ("media", "all"),
    }
    step = next(step for step in job["steps"] if step.get("name", "").startswith("Run the partition"))
    assert step["env"] == {
        "THEHEAT_TIME_TRAVEL_DAYS": "${{ matrix.days }}",
        "THEHEAT_CANARY_PARTITION": "${{ matrix.suite.partition }}",
        "THEHEAT_CANARY_CORE_SHARD": "${{ matrix.suite.core_shard }}",
    }
    assert step["run"] == (
        'python -m pytest -q -m "not voice_replay" '
        '--ci-partition="$THEHEAT_CANARY_PARTITION" '
        '--ci-core-shard="$THEHEAT_CANARY_CORE_SHARD" --durations=15'
    )


def test_calendar_shift_keeps_real_elapsed_clocks_across_processes():
    names = ("monotonic", "monotonic_ns", "perf_counter", "perf_counter_ns")
    before = {name: getattr(time, name)() for name in names}
    child = subprocess.run(
        [sys.executable, "-c", "import datetime,json,time; print(json.dumps({"
         "'wall':time.time(),'utc':datetime.datetime.now(datetime.timezone.utc).timestamp(),"
         "'clocks':{n:getattr(time,n)() for n in " + repr(names) + "}}))"],
        env={"PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"},
        capture_output=True, text=True, timeout=10, check=True,
    )
    after = {name: getattr(time, name)() for name in names}
    assert len(child.stdout) < 1024
    actual = json.loads(child.stdout)
    for name in names:
        assert before[name] <= actual["clocks"][name] <= after[name], name
    # The calendar must still move: restoring an elapsed clock cannot silently
    # disable the source-age/fixture-date canary.
    expected = int(os.environ.get("THEHEAT_TIME_TRAVEL_DAYS", "0")) * 86400
    tolerance = after["monotonic"] - before["monotonic"] + 1
    assert abs(time.time() - actual["wall"] - expected) <= tolerance
    assert abs(datetime.now(timezone.utc).timestamp() - actual["utc"] - expected) <= tolerance
