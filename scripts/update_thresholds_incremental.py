#!/usr/bin/env python3
"""Incrementally update station thresholds from superghcnd_diff.

superghcnd_diff is NOAA's daily update feed: tar.gz snapshots containing
insert/update/delete CSV members for records that changed between two dates.
It is typically much smaller than the 3.44 GB full archive.

This script:
  1. Reads the last-synced watermark from the DB (meta table).
  2. Fetches superghcnd_diff files for all dates since the watermark.
  3. Parses TMAX/TMIN insert/update/delete records.
  4. Recomputes stations touched by update/delete rows and incrementally patches
     insert-only stations.
  5. Persists updated thresholds back to the DB.
  6. Updates the watermark.

This runs weekly from .github/workflows/refresh-thresholds.yml. The bot itself
uses the recent diff window directly so it can detect records before the weekly
cache refresh folds them into the threshold DB.

Usage:
  python -m scripts.update_thresholds_incremental [--db PATH] [--days N] [--dry-run]

  --days N   Look back N days (default: 12 — a full week, 4-day lag and buffer).
  --recovery-interval START:END   Use an exact listed NOAA snapshot edge, in
    chronological order from the saved watermark (repeat for each edge).
    Use --dry-run to examine the plan. Writes require a private --resume-dir.
"""

from __future__ import annotations

import argparse
from collections import deque
from collections.abc import Generator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import ExitStack, closing
import gzip
from hashlib import sha256
import io
import sqlite3
import sys
import tarfile
import time
import zlib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data.ghcn_db import (
    DEFAULT_DB_PATH,
    get_meta,
    load_thresholds,
    open_db,
    set_meta,
    upsert_thresholds,
)
from src.data.ghcn_format import (
    DailyObs,
    StationThresholds,
    compute_thresholds,
    parse_dly_bytes,
    parse_superghcnd_diff_records_bytes,
    update_thresholds_with_obs,
)
from scripts.threshold_artifacts import ArtifactError, pending_diff_dates
from scripts.threshold_refresh_checkpoint import RefreshCheckpoint, baseline_identity, lock_baseline, open_checkpoint

BASE_URL = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/superghcnd"
STATION_DLY_URL = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/{station_id}.dly"
META_WATERMARK_KEY = "last_diff_date"
FULL_STATION_WORKERS = 4


def _consume_acquisition() -> None:
    """Declared periodic acquisition call: counted before egress, price unknown."""
    from src.two_bot.call_inventory import consume
    consume("threshold_acquisition", join=False)


def _fetch_diff(start: date, end: date, timeout: int = 120) -> bytes | None:
    """Fetch exactly the source interval requested, without alternate predecessors.

    NOAA diffs describe changes between the two snapshot dates in their names.
    An absent calendar-day endpoint may be covered by a later multi-day interval.
    Only a 404 permits that bounded search; transport errors are not missing dates.
    """
    if not 0 < (end - start).days <= 31:
        raise ArtifactError("invalid_threshold_diff_interval")
    url = f"{BASE_URL}/superghcnd_diff_{start:%Y%m%d}_to_{end:%Y%m%d}.tar.gz"
    _consume_acquisition()
    resp = requests.get(url, timeout=timeout, allow_redirects=False)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    if resp.status_code != 200:
        raise ArtifactError("unexpected_threshold_diff_response")
    return resp.content


def _complete_recovery_archive(payload: bytes) -> bool:
    """Require an intact gzip stream and the tar terminator after the final member."""
    # Two zero blocks can cross a 20-block record boundary and leave another
    # 19 blocks of padding after them.
    max_trailer_size = tarfile.RECORDSIZE + tarfile.BLOCKSIZE
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(payload)) as stream, tarfile.open(fileobj=stream, mode="r:") as archive:
            for _ in archive:
                pass
            # tarfile accepts some broken later headers as the end of the archive.
            # Verify the zero records at the offset where the next header belongs.
            stream.seek(archive.offset)
            trailer = stream.read(max_trailer_size + 1)
    except (EOFError, OSError, tarfile.TarError, zlib.error):
        return False
    return (
        2 * tarfile.BLOCKSIZE <= len(trailer) <= max_trailer_size
        and len(trailer) % tarfile.BLOCKSIZE == 0
        and not trailer.strip(b"\x00")
    )


def _fetch_station_thresholds(station_id: str, *, through: date, timeout: int = 120):
    """Recompute from full .dly observations through the connected watermark."""
    url = STATION_DLY_URL.format(station_id=station_id)
    _consume_acquisition()
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    observations = parse_dly_bytes(resp.content)
    if any(row.station_id != station_id for row in observations):
        raise ArtifactError("threshold_station_archive_identity_mismatch")
    return compute_thresholds(observations, before=through + timedelta(days=1),
                              source_revision=sha256(resp.content).hexdigest())


def _recompute_stations(station_ids: set[str], *, through: date) -> Generator[StationThresholds | None, None, None]:
    """Fetch a bounded window in parallel; yield in stable station order."""
    from src.two_bot.call_inventory import submit_in_context

    remaining = iter(sorted(station_ids))
    pending: deque[Future[StationThresholds | None]] = deque()
    with ThreadPoolExecutor(max_workers=FULL_STATION_WORKERS) as executor:
        try:
            for _ in range(FULL_STATION_WORKERS):
                station_id = next(remaining, None)
                if station_id is None:
                    break
                pending.append(submit_in_context(executor, _fetch_station_thresholds, station_id, through=through))
            while pending:
                yield pending.popleft().result()
                # Drain already-submitted work in order, without extending the
                # window after an observable refusal later in that window.
                if any(future.done() and (future.exception() is not None or future.result() is None)
                       for future in pending):
                    continue
                station_id = next(remaining, None)
                if station_id is not None:
                    pending.append(submit_in_context(executor, _fetch_station_thresholds, station_id, through=through))
        finally:
            for future in pending:
                future.cancel()


def _resolve_new_watermark(
    *,
    successful_intervals: list[tuple[date, date]],
    current_watermark: date | None,
) -> date | None:
    """Advance only over an exact chain of source snapshot intervals."""
    if current_watermark is None:
        return current_watermark
    latest_contiguous = current_watermark
    for start, end in successful_intervals:
        if end <= current_watermark:
            continue
        if start == latest_contiguous and end > start:
            latest_contiguous = end
            continue
        break
    return latest_contiguous


def _read_baseline(path: Path) -> tuple[str | None, frozenset[str]]:
    """Read without the schema creation/migration side effects of open_db."""
    if not path.is_file() or path.is_symlink():
        raise ArtifactError("threshold_database_unavailable")
    for suffix in ("-wal", "-journal"):
        journal = Path(str(path) + suffix)
        if journal.exists() and journal.stat().st_size:
            raise ArtifactError("threshold_database_uncheckpointed")
    with closing(
        sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as conn:
        conn.execute("PRAGMA query_only=ON")
        watermark = get_meta(conn, META_WATERMARK_KEY)
        rows = conn.execute("SELECT station_id FROM stations WHERE is_active = 1").fetchall()
    return watermark, frozenset(r[0] for r in rows)


def _parse_recovery_interval(value: str) -> tuple[date, date]:
    try:
        start, end = (date.fromisoformat(part) for part in value.split(":"))
        if value == f"{start.isoformat()}:{end.isoformat()}":
            return start, end
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected YYYY-MM-DD:YYYY-MM-DD")


def _validate_recovery_chain(
    intervals: list[tuple[date, date]], watermark: date, eligible: list[date],
) -> None:
    cursor = watermark
    for start, end in intervals:
        if start != cursor or end <= start or end not in eligible:
            raise ArtifactError("threshold_recovery_chain_outside_baseline_window")
        cursor = end


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Incremental GHCN threshold update via superghcnd_diff."
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument(
        "--days", type=int, default=12, help="Number of days to look back (default: 12)"
    )
    parser.add_argument(
        "--lag-days",
        type=int,
        default=4,
        help="Leave this many recent diff snapshot days out of the cache so the bot can detect them live",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--resume-dir", type=Path, help="Private checkpoint directory for an interrupted refresh")
    parser.add_argument(
        "--recovery-interval", action="append", type=_parse_recovery_interval, default=[],
        metavar="START:END", help="Exact NOAA diff pair from the saved watermark (repeat for each edge)",
    )
    args = parser.parse_args(argv)
    if args.resume_dir is not None and args.dry_run:
        parser.error("--resume-dir requires a writable refresh")
    if args.recovery_interval and args.lag_days < 4:
        parser.error("--recovery-interval requires at least the four-day lag")
    if args.recovery_interval and not (args.dry_run or args.resume_dir):
        parser.error("--recovery-interval requires --resume-dir for writes")

    if not args.db.exists():
        print(
            f"ERROR: {args.db} not found. Run build_station_thresholds.py first.", file=sys.stderr
        )
        return 1

    print("=== GHCN-Daily incremental threshold update ===")
    print(f"DB:    {args.db}")
    print(f"Days:  last {args.days} days")
    print(f"Lag:   {args.lag_days} days (recent diffs left for hot-path detection)")

    with ExitStack() as ownership:
        try:
            ownership.enter_context(lock_baseline(args.db))
        except (ArtifactError, OSError) as error:
            label = str(error) if isinstance(error, ArtifactError) else "threshold_database_unavailable"
            print(f"ERROR: {label}", file=sys.stderr)
            return 1
        return _locked_update(args)


def _locked_update(args: argparse.Namespace) -> int:
    # 1. Validate lineage before any schema or threshold writes.
    today = datetime.now(timezone.utc).date()
    try:
        expected_digest = baseline_identity(args.db) if args.resume_dir is not None else None
        watermark_str, active_ids = _read_baseline(args.db)
        dates_to_fetch = pending_diff_dates(
            watermark_str,
            days=args.days,
            lag_days=args.lag_days,
            today=today,
        )
        if args.recovery_interval:
            assert watermark_str is not None
            _validate_recovery_chain(args.recovery_interval, date.fromisoformat(watermark_str), dates_to_fetch)
    except (ArtifactError, sqlite3.Error, OSError) as error:
        label = str(error) if isinstance(error, ArtifactError) else "threshold_database_unavailable"
        print(f"ERROR: {label}", file=sys.stderr)
        return 1
    # A successful plan requires an exact nonempty checkpoint.
    assert watermark_str is not None
    watermark = date.fromisoformat(watermark_str)
    if args.resume_dir is None:
        return _update(args, watermark, active_ids, dates_to_fetch)
    assert expected_digest is not None
    recovery_scope = tuple((start.isoformat(), end.isoformat()) for start, end in args.recovery_interval)
    try:
        with open_checkpoint(args.resume_dir, args.db, today=today, days=args.days,
                             lag_days=args.lag_days, updater=Path(__file__), expected_digest=expected_digest,
                             recovery_intervals=recovery_scope) as checkpoint:
            if checkpoint.today > today:
                raise ArtifactError("threshold_checkpoint_future_date")
            frozen_dates = pending_diff_dates(watermark_str, days=args.days, lag_days=args.lag_days,
                                              today=checkpoint.today)
            if args.recovery_interval:
                _validate_recovery_chain(args.recovery_interval, watermark, frozen_dates)
            return _update(args, watermark, active_ids, frozen_dates, checkpoint)
    except (sqlite3.Error, OSError, ValueError) as error:
        label = str(error) if isinstance(error, ArtifactError) else "threshold_checkpoint_unavailable"
        print(f"ERROR: {label}", file=sys.stderr)
        return 1


def _update(args: argparse.Namespace, watermark: date, active_ids: frozenset[str],
            dates_to_fetch: list[date], checkpoint: RefreshCheckpoint | None = None) -> int:
    print(f"Active stations: {len(active_ids):,}")
    print(f"Watermark:       {watermark}")
    if not dates_to_fetch:
        print("No pending diff dates; baseline is already at the lag cutoff.")
        return 0

    # 2. Fetch and parse diff files
    # Accumulate obs per station across all diff files
    new_obs_by_station: dict[str, list[DailyObs]] = {}
    recompute_station_ids: set[str] = set()
    successful_intervals: list[tuple[date, date]] = []
    cursor = watermark

    endpoints = [end for _, end in args.recovery_interval] if args.recovery_interval else dates_to_fetch
    for d in endpoints:
        content = _fetch_diff(cursor, d) if checkpoint is None else checkpoint.diff(cursor, d, _fetch_diff)
        if content is None:
            if args.recovery_interval:
                print(f"ERROR: Recovery interval {cursor} to {d} is missing; no update applied.", file=sys.stderr)
                return 1
            # Probe later endpoints from the SAME predecessor, never silently
            # choose a later start that would skip unprocessed changes.
            continue
        if not content:
            print(f"ERROR: Diff interval ending {d} is empty; no update applied.", file=sys.stderr)
            return 1

        if args.recovery_interval:
            if not _complete_recovery_archive(content):
                print(f"ERROR: Recovery interval {cursor} to {d} is not a complete NOAA archive; no update applied.",
                      file=sys.stderr)
                return 1
            diagnostics: dict[str, bool] = {}
            records = parse_superghcnd_diff_records_bytes(content, diagnostics_out=diagnostics)
            if not diagnostics.get("recognized_archive"):
                print(f"ERROR: Recovery interval {cursor} to {d} is not a NOAA archive; no update applied.",
                      file=sys.stderr)
                return 1
        else:
            records = parse_superghcnd_diff_records_bytes(content)
        relevant_records = [r for r in records if r.station_id in active_ids]
        successful_intervals.append((cursor, d))
        cursor = d

        for r in relevant_records:
            if r.action in {"update", "delete"}:
                recompute_station_ids.add(r.station_id)
                continue
            obs = r.to_daily_obs()
            if obs is not None:
                new_obs_by_station.setdefault(obs.station_id, []).append(obs)

        kb = len(content) / 1024
        print(
            f"  {d}: {len(records):,} diff rows total, "
            f"{len(relevant_records):,} for active stations ({kb:.0f} KB)",
            flush=True,
        )

    new_watermark = _resolve_new_watermark(
        successful_intervals=successful_intervals,
        current_watermark=watermark,
    )
    if new_watermark is None or new_watermark == watermark:
        print("ERROR: No connected diff interval available; no update applied.", file=sys.stderr)
        return 1
    if new_watermark < dates_to_fetch[-1]:
        print(
            f"WARNING: Only a verified prefix through {new_watermark} is available; "
            f"coverage through {dates_to_fetch[-1]} remains incomplete.",
            file=sys.stderr,
        )

    if not new_obs_by_station and not recompute_station_ids:
        print("No new observations to process.")
        if not args.dry_run:
            connection = open_db(args.db) if checkpoint is None else closing(sqlite3.connect(args.db))
            with connection as conn:
                if checkpoint is not None:
                    checkpoint.bind_plan(cutoff=new_watermark, stations=set())
                    conn.execute("BEGIN IMMEDIATE")
                    checkpoint.verify_baseline(args.db)
                set_meta(conn, META_WATERMARK_KEY, new_watermark.isoformat())
                conn.commit()
        return 0

    print(f"\n{len(new_obs_by_station):,} stations have insert-only obs to integrate")
    print(f"{len(recompute_station_ids):,} stations need full recompute after update/delete diffs")

    if args.dry_run:
        print("[dry-run] Skipping DB writes.")
        return 0

    # 3. Load existing thresholds, update, write back
    t0 = time.monotonic()
    updated_count = 0
    new_station_count = 0

    if checkpoint is not None:
        # Include insert-only stations that have no comparator to patch. Capture
        # all full archives before making any changes to the working baseline.
        with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as baseline:
            recompute_station_ids.update(
                station for station in new_obs_by_station
                if baseline.execute("SELECT 1 FROM thresholds WHERE station_id = ? LIMIT 1",
                                    (station,)).fetchone() is None
            )
        checkpoint.bind_plan(cutoff=new_watermark, stations=recompute_station_ids)
        remaining = {station for station in recompute_station_ids if checkpoint.completed(station) is None}
        print(f"  {len(recompute_station_ids) - len(remaining):,} full station results already verified", flush=True)
        try:
            with closing(_recompute_stations(remaining, through=new_watermark)) as recomputes:
                for i, (station, result) in enumerate(zip(sorted(remaining), recomputes, strict=True), 1):
                    if result is None or result.station_id != station:
                        raise ArtifactError("threshold_checkpoint_station_result_invalid")
                    checkpoint.save(result, new_watermark)
                    if i % 50 == 0:
                        print(f"  {i:,}/{len(remaining):,} remaining full station results saved", flush=True)
        except requests.RequestException:
            print("ERROR: Station fetch interrupted; completed results are retained.", file=sys.stderr)
            return 1

    connection = open_db(args.db) if checkpoint is None else closing(sqlite3.connect(args.db))
    with connection as conn:
        if checkpoint is not None:
            conn.execute("BEGIN IMMEDIATE")
            checkpoint.verify_baseline(args.db)
        try:
            results = (_recompute_stations(recompute_station_ids, through=new_watermark) if checkpoint is None
                       else (checkpoint.completed(station) for station in sorted(recompute_station_ids)))
            with closing(results) as recomputes:
                for i, thresholds in enumerate(recomputes, 1):
                    if thresholds is None:
                        print("ERROR: Station recompute returned no usable thresholds.", file=sys.stderr)
                        return 1
                    upsert_thresholds(conn, thresholds)
                    updated_count += 1
                    if i % 50 == 0:
                        if checkpoint is None:
                            conn.commit()
                        print(
                            f"  {i:,}/{len(recompute_station_ids):,} full recomputes processed ...",
                            flush=True,
                        )
        except requests.RequestException as error:
            print(f"ERROR: Failed to fetch full station archive: {error}", file=sys.stderr)
            return 1

        for i, (station_id, obs_list) in enumerate(new_obs_by_station.items(), 1):
            if station_id in recompute_station_ids:
                continue
            existing = load_thresholds(conn, station_id)
            if existing is None:
                t = _fetch_station_thresholds(station_id, through=new_watermark)
                if t is None:
                    print("ERROR: New station returned no usable thresholds.", file=sys.stderr)
                    return 1
                upsert_thresholds(conn, t)
                new_station_count += 1
            else:
                changed = update_thresholds_with_obs(existing, obs_list)
                if changed:
                    upsert_thresholds(conn, existing)
                    updated_count += 1

            if i % 200 == 0:
                if checkpoint is None:
                    conn.commit()
                print(f"  {i:,}/{len(new_obs_by_station):,} processed ...", flush=True)

        set_meta(conn, META_WATERMARK_KEY, new_watermark.isoformat())
        conn.commit()

    elapsed = time.monotonic() - t0
    print(f"\n✓ {updated_count:,} stations updated, {new_station_count} new in {elapsed:.1f}s")
    print(f"  Watermark advanced to {new_watermark}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
