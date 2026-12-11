"""Check whether a retained alerts or both run is old enough for catch-up.

Exit 0 means a verified start is older than the configured window. Exit 1
keeps the sender role because the retained start is recent. Exit 2 keeps that
role because the evidence is unknown. A failed collection still resets the
clock. Explicit configuration-only and collection-paused rows do not.
Interrupted runs that never save a receipt are outside this evidence.
"""
from __future__ import annotations

import argparse
from collections.abc import Mapping
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.automatic_catchup_provenance import _constant, _float, _pairs, _time  # noqa: E402

DEFAULT_MAX_AGE_MINUTES = 285
ALERT_MODES = ("alerts", "both")
RUN_MODES = (*ALERT_MODES, "leaderboard", "manual_tweet", "auto_publish_due", "observed_report", "metar_report")


def decode_history(content: str) -> dict[str, Any]:
    state = json.loads(content, object_pairs_hook=_pairs, parse_constant=_constant, parse_float=_float)
    if not isinstance(state, dict):
        raise ValueError("state is not an object")
    return state


def collection_was_skipped(run: Mapping[str, Any]) -> bool:
    """A saved noncollection marker must agree with the retained evidence."""
    if run.get("retention_conflict", False) is not False:
        raise ValueError("conflicting saved collector run")
    flags = (run.get("configuration_only", False), run.get("collection_paused", False))
    if any(type(flag) is not bool for flag in flags):
        raise ValueError("ambiguous collection flags")
    if not any(flags):
        return False
    source_rows = (run.get("sources", []), run.get("late_source_evidence", []))
    counts = (run.get("source_count", 0), run.get("failure_count", 0), run.get("drafted_count", 0))
    if (any(not isinstance(rows, list) or rows for rows in source_rows)
            or any(type(count) is not int or count != 0 for count in counts)):
        raise ValueError("conflicting noncollection source evidence")
    return True


def collection_clock(run: Mapping[str, Any]) -> tuple[datetime, bool] | None:
    if not isinstance(run, Mapping) or run.get("mode") not in RUN_MODES:
        raise ValueError("unknown run mode")
    if run.get("mode") not in ALERT_MODES:
        return None
    return _time(run.get("started_at")), collection_was_skipped(run)


def collection_start(run: Mapping[str, Any], *, now: datetime) -> datetime | None:
    clock = collection_clock(run)
    if clock is None:
        return None
    started, skipped = clock
    if started > now:
        raise ValueError("invalid alerts start")
    return None if skipped else started


def catchup_due(state: dict[str, Any], *, now: datetime, max_age: timedelta) -> bool:
    history = state.get("run_history")
    if not isinstance(history, list):
        raise ValueError("state has no run_history list")
    newest: datetime | None = None
    for run in history:
        started = collection_start(run, now=now)
        if started is not None and (newest is None or started > newest):
            newest = started
    if newest is None:
        raise ValueError("no retained alerts start")
    return now - newest > max_age


def main(argv: list[str] | None = None, *, now: datetime | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("state", type=Path, nargs="?")
    parser.add_argument("--reserve", action="store_true")
    parser.add_argument("--reserve-state", type=Path)
    parser.add_argument("--max-age-minutes", type=int, default=DEFAULT_MAX_AGE_MINUTES)
    args = parser.parse_args(argv)
    if args.reserve:
        if args.state is not None or args.max_age_minutes != DEFAULT_MAX_AGE_MINUTES:
            parser.error("reservation uses the fixed catch-up window")
        from src.state import reserve_scheduled_alerts_catchup

        try:
            history = decode_history(args.reserve_state.read_text(encoding="utf-8")) if args.reserve_state else None
        except (OSError, ValueError, RecursionError):
            print("alerts-lane catch-up: reservation history unavailable")
            return 2

        reserved = reserve_scheduled_alerts_catchup(window=timedelta(minutes=DEFAULT_MAX_AGE_MINUTES), history=history)
        print(f"alerts-lane catch-up: reservation {'confirmed' if reserved else 'held'}")
        return 0 if reserved else 2
    if args.reserve_state is not None:
        parser.error("--reserve-state requires --reserve")
    if args.state is None:
        parser.error("a retained state file is required")
    if args.max_age_minutes < 1:
        print("alerts-lane catch-up: invalid window; keeping hourly role", file=sys.stderr)
        return 2
    try:
        state = decode_history(args.state.read_text(encoding="utf-8"))
        due = catchup_due(state, now=now or datetime.now(timezone.utc),
                          max_age=timedelta(minutes=args.max_age_minutes))
    except (OSError, ValueError, OverflowError, RecursionError) as error:
        print(f"alerts-lane catch-up: state unreadable ({type(error).__name__}); keeping hourly role", file=sys.stderr)
        return 2
    print(f"alerts-lane catch-up: retained alerts/both history {'is stale' if due else 'is recent'}")
    return 0 if due else 1


if __name__ == "__main__":
    raise SystemExit(main())
