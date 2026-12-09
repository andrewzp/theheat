"""Retain a verified CWA Taipei December heat streak for local report review."""
from __future__ import annotations

import argparse
import base64
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
import gzip
from hashlib import sha256
import json
import re
import sys
from uuid import UUID
from zoneinfo import ZoneInfo
import zlib

from src.commands.preview_ingress import safe_environment, strict_json
from src.commands.schema import CommandError, utc_datetime, utc_text
from src.data.cwa_capture import CATALOG, FILE_HOST, GATEWAY_HOST, MAX_SOURCE, PRODUCT, CwaCaptureError, capture_public
from src.evaluation.file_boundary import FileBoundaryError, read_regular
from src.storage.postgres_projection import ProjectionError
from src.storage.retained_reports import MAX_ARTIFACT, ReportError, RetainedReportSession, TIME_KEYS, require, sha

LICENSE = "https://data.gov.tw/en/license"
PUBLISHER = "Taiwan Central Weather Administration"
STATION = "466920"
ZONE = ZoneInfo("Asia/Taipei")
ARCHIVE = dict(version=1, encoding="gzip-base64", catalog=CATALOG, product=PRODUCT, license=LICENSE)
REVIEW_LIMIT = "Local review cutoff: "
CLAIM_ID = "taipei-december-highs"


def _capture(raw: bytes, receipt: dict) -> datetime:
    require(type(receipt) is dict and receipt.get("catalog_url") == CATALOG
            and receipt.get("download_product") == PRODUCT and type(receipt.get("catalog_http")) is int
            and receipt["catalog_http"] == 200
            and "failure" not in receipt, "cwa_capture_origin")
    requests = receipt.get("requests")
    if type(requests) is not list or len(requests) != 2 or any(type(row) is not dict for row in requests):
        raise ReportError("cwa_capture_origin")
    first, final = requests
    require(all(type(row.get("status")) is int for row in requests)
            and (first.get("host"), first.get("status")) == (GATEWAY_HOST, 302)
            and (final.get("host"), final.get("status")) == (FILE_HOST, 200),
            "cwa_capture_origin")
    require(0 < len(raw) <= MAX_SOURCE and type(receipt.get("body_bytes")) is int
            and len(raw) == receipt["body_bytes"]
            and sha256(raw).hexdigest() == sha(receipt.get("body_sha256")), "cwa_capture_bytes")
    captured = datetime.fromisoformat(receipt["completed_utc"])
    require(captured.utcoffset() == timedelta(0), "cwa_capture_clock")
    return captured


def _taipei_window(raw: bytes) -> tuple[datetime, date, str, list[tuple[date, str]]]:
    try:
        root = strict_json(raw)["cwaopendata"]
        require(tuple(root[k] for k in ("@xmlns", "datasetID", "dataItemID", "status", "scope")) ==
                ("urn:cwa:gov:tw:cwacommon:0.1", "S0001", "S0001-01000", "Actual", "Public")
                and root["msgType"] in {"Issue", "Update"}, "cwa_product_changed")
        block = root["resources"]["resource"]
        metadata = block["metadata"]
        require(metadata["resourceID"] == "S0001-01000-003"
                and metadata["resourceName"] == "中央氣象署氣候觀測_逐時_多要素氣象資料", "cwa_product_changed")
        stats = metadata["statistics"]
        temperature = stats["weatherElement"]
        require(stats["statisticalPeriods"]["statisticalPeriod"]["periodTagName"] == "daily"
                and (temperature["tagName"], temperature["units"]) == ("AirTemperature", "˚C")
                and any(item["methodTagName"] == "Maximum" for item in temperature["statisticalMethods"]["statisticalMethod"]),
                "cwa_daily_maximum_contract")
        issued = datetime.fromisoformat(root["sent"])
        first = datetime.fromisoformat(metadata["temporal"]["startTime"])
        end = datetime.fromisoformat(metadata["temporal"]["endTime"])
        require(all(value.utcoffset() == timedelta(hours=8) for value in (issued, first, end))
                and end.time() == time(0) and first < end <= issued and end.date() == issued.date(),
                "cwa_publisher_window")
        locations = block["data"]["surfaceObs"]["location"]
        require(type(locations) is list and 1 <= len(locations) <= 128, "cwa_station_inventory")
        stations = {row["station"]["StationID"]: row for row in locations}
        require(len(locations) == len(stations) and STATION in stations, "cwa_station_inventory")
        station = stations[STATION]
        require(station["station"]["StationName"] == "臺北" and station["station"]["StationNameEN"] == "Taipei",
                "cwa_station_identity")
        rows = station["stationObsStatistics"]["AirTemperature"]["daily"]
        days = (end.date() - first.date()).days
        require(type(rows) is list and 28 <= days <= 32 and len(rows) == days, "cwa_daily_window_incomplete")
        maxima = {}
        for row in rows:
            day, high = date.fromisoformat(row["Date"]), row["Maximum"]
            require(row["Date"] == day.isoformat() and day not in maxima, "cwa_daily_date_conflict")
            require(type(high) is str and re.fullmatch(r"-?[0-9]{1,2}\.[0-9]", high) is not None
                    and -10 < float(high) < 50, "cwa_taipei_temperature")
            maxima[day] = high
        require(sorted(maxima) == [first.date() + timedelta(days=i) for i in range(days)], "cwa_daily_window_incomplete")
    except ReportError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ReportError("cwa_daily_product_unreadable") from exc

    last_day = end.date() - timedelta(days=1)
    day = last_day
    streak = []
    while day.month == 12 and day in maxima and float(maxima[day]) > 30:
        streak.append((day, maxima[day]))
        day -= timedelta(days=1)
    # A longer streak might extend before a retained December window.
    if len(streak) < 4 or (day.month == 12 and day not in maxima):
        streak = []
    return issued, last_day, maxima[last_day], list(reversed(streak))


def _encode_capture(raw: bytes, captured: datetime) -> bytes:
    value = dict(ARCHIVE, source_bytes=len(raw), source_sha256=sha256(raw).hexdigest(), captured_at=utc_text(captured),
                 compressed_base64=base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii"))
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def recover_capture(packet: bytes) -> bytes:
    """Recover a local capture with a bounded single gzip member and exact digest."""
    require(0 < len(packet) <= MAX_ARTIFACT, "cwa_archive_bound")
    try:
        value = strict_json(packet)
        fields = ARCHIVE.keys() | {"source_bytes", "source_sha256", "captured_at", "compressed_base64"}
        require(type(value) is dict and set(value) == fields and type(value.get("version")) is int
                and all(value[key] == item for key, item in ARCHIVE.items()), "cwa_archive_identity")
        length = value["source_bytes"]
        require(type(length) is int and 0 < length <= MAX_SOURCE, "cwa_archive_bound")
        utc_datetime(value["captured_at"])
        decoder = zlib.decompressobj(wbits=31)
        raw = decoder.decompress(base64.b64decode(value["compressed_base64"], validate=True), max_length=length + 1)
        require(len(raw) == length and decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data,
                "cwa_archive_length")
        require(sha256(raw).hexdigest() == sha(value["source_sha256"]), "cwa_archive_bytes")
        return raw
    except ReportError:
        raise
    except (zlib.error, ValueError, TypeError, KeyError) as exc:
        raise ReportError("cwa_archive_unreadable") from exc


def _retained_cutoff(prior: dict) -> datetime:
    require(prior["source_url"] == CATALOG and prior["publisher"] == PUBLISHER and len(prior["claims"]) == 1
            and prior["claims"][0]["claim_id"] == CLAIM_ID and prior["limits"]
            and prior["limits"][-1].startswith(REVIEW_LIMIT), "cwa_predecessor_identity")
    return utc_datetime(prior["limits"][-1].removeprefix(REVIEW_LIMIT))


def _reread(session: RetainedReportSession, lineage: str, raw: bytes, expected_head: str | None, operation_id: str,
            *, start: datetime, expires: datetime, clock: Callable[[], datetime]) -> dict | None:
    try:
        receipt, prior = session.read_current(lineage)
    except ReportError as error:
        if str(error) != "report_not_found":
            raise
        require(expected_head is None, "report_head_changed")
        return None
    retained_cutoff = _retained_cutoff(prior)
    cutoff = min(expires, retained_cutoff)
    _, _, current_archive = session.read_artifact(prior["artifact_refs"][0])
    if recover_capture(current_archive) != raw:
        require(receipt.canonical_sha256 == expected_head, "report_head_changed")
        return None
    result = dict(lineage_id=lineage, report_sha256=receipt.canonical_sha256, status="unchanged")
    if expected_head is not None and expected_head != receipt.canonical_sha256:
        require(prior["previous_report_sha256"] == expected_head, "report_head_changed")
        require(expires == retained_cutoff, "report_operation_conflict")
        # Let the existing operation journal verify the exact prior inputs.
        # An unrelated operation still hits the head fence before any append.
        result = session.retain_revision(prior, expected_head=expected_head, operation_id=operation_id)
        require(result["report_sha256"] == receipt.canonical_sha256, "report_operation_conflict")
    finish = clock()
    require(finish >= start, "cwa_capture_clock")
    reference = None
    if finish < cutoff and not prior["claims"][0]["holds"]:
        reference = dict(lineage_id=lineage, report_sha256=receipt.canonical_sha256,
                         episode_reference=None, review_until=utc_text(cutoff))
    return result | dict(current_report=reference)


def retain(authority, raw: bytes, receipt: dict, *, expected_head: str | None, operation_id: str, review_until: str,
           clock: Callable[[], datetime], reread_current: bool = False) -> dict:
    """Admit one bounded source edition as evidence for review by the local operator."""
    safe_environment()
    require(authority.environment == "local", "cwa_review_local_only")
    require(str(UUID(operation_id)) == operation_id, "cwa_operation_id")
    if expected_head is not None:
        sha(expected_head)
    captured = _capture(raw, receipt)
    issued, observed_day, latest_high, streak = _taipei_window(raw)
    lineage = f"cwa:taipei-december-highs:{observed_day}"
    expires = min(datetime.combine(issued.date() + timedelta(days=1), time.min, tzinfo=ZONE), utc_datetime(review_until))
    start = clock()
    require(issued <= captured <= start < expires, "cwa_capture_stale_or_future")
    session = RetainedReportSession(authority.projections)
    if reread_current:
        unchanged = _reread(session, lineage, raw, expected_head, operation_id, start=start, expires=expires, clock=clock)
        if unchanged is not None:
            return unchanged
    require(bool(streak) or expected_head is not None, "cwa_no_complete_december_streak")
    archive = _encode_capture(raw, captured)
    require(recover_capture(archive) == raw, "cwa_archive_round_trip")

    source_meta = dict(source_url=CATALOG, retrieved_at=utc_text(captured))
    original = session.retain_artifact(archive, declared_sha256=sha256(archive).hexdigest(),
        metadata=dict(source_meta, media_type="application/json", original_artifact_id=None, extraction=None))
    readings = streak or [(observed_day, latest_high)]
    excerpt = "\n".join(f"Taipei {STATION} | {day} | daily maximum {high} °C" for day, high in readings)
    text = excerpt.encode()
    extracted = session.retain_artifact(text, declared_sha256=sha256(text).hexdigest(),
        metadata=dict(source_meta, media_type="text/plain", original_artifact_id=original.snapshot_id,
                      extraction=dict(method="CWA calendar-day maximum from verified lossless capture",
                                      version="1", section=f"{readings[0][0]} to {observed_day}")))

    def calendar(day: date) -> dict:
        return dict(original=day.isoformat(), date=day.isoformat(), utc=None, precision="calendar", timezone=ZONE.key)

    times = dict.fromkeys(TIME_KEYS) | dict(event_start=calendar(readings[0][0]), event_end=calendar(observed_day),
        issued_at=dict(original=issued.isoformat(), date=None, utc=utc_text(issued), precision="instant", timezone=ZONE.key))
    summary = (f"{len(streak)} consecutive completed December days above 30°C at Taipei station {STATION}" if streak
               else f"Latest completed Taipei station maximum: {latest_high}°C. The previous streak is withdrawn.")
    quantity = (dict(value=len(streak), unit="days", operator="derived", scope="period_total") if streak
                else dict(value=latest_high, unit="°C", operator="reported", scope="unknown"))
    claim = dict(claim_id=CLAIM_ID, kind="source_reported_observation",
        summary=summary,
        anchors=[dict(artifact_id=extracted.snapshot_id, content_sha256=sha256(text).hexdigest(),
                      start=0, end=len(text), text=excerpt)],
        original_language="en", translation=dict(text=None, status="not_needed", decision_ref=None),
        source_review=dict(status="pending", decision_ref=None), attribution=PUBLISHER, times=times,
        quantity=quantity,
        geography=dict(reported_scope=f"Taipei station {STATION}, Taiwan", role="reported_footprint",
                       map_marker=None, geometry=None), identity_reference=None,
        holds=[] if streak else ["cwa_previous_streak_withdrawn"])
    document = dict(schema_version=1, lineage_id=lineage, previous_report_sha256=expected_head,
        publisher=PUBLISHER, source_url=CATALOG, hazards=["heat"], original_language="zh-TW",
        artifact_refs=[original.snapshot_id, extracted.snapshot_id], upstream_lineage_refs=[], claims=[claim],
        limits=["The CWA source covers completed local calendar days at this station.",
                f"Publisher data credited under Taiwan's Open Government Data License 1.0: {LICENSE}",
                REVIEW_LIMIT + utc_text(expires)],
        captured_at=utc_text(captured), reference_review=dict(candidate_id=None,
            adjudication="pending_human_and_source_review", benchmark_eligible=False, importance=None,
            detection_deadline=None, bot_match="not_evaluated"), legacy_metadata=None)

    def before_append():
        # This runs after the repository locks and matches the predecessor.
        # Exact operation retries return before this callback.
        if expected_head is not None:
            _, prior = session.read_current(lineage, expected_head)
            require(expires <= _retained_cutoff(prior), "cwa_review_deadline_extended")
            previous = utc_datetime(prior["claims"][0]["times"]["issued_at"]["utc"])
            require(previous < issued, "cwa_publisher_edition_not_newer")
        require(start <= clock() < expires, "cwa_capture_stale_or_future")

    result = session.retain_revision(document, expected_head=expected_head, operation_id=operation_id,
                                     require_newer_capture=True, _before_append=before_append)
    reference = dict(lineage_id=lineage, report_sha256=result["report_sha256"], episode_reference=None,
                     review_until=utc_text(expires)) if streak else None
    return result | dict(current_report=reference)


def main() -> int:
    from src.commands.postgres_authority import PostgresCommandAuthority

    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("socket-directory", "database", "user", "operation-id", "review-until"):
        parser.add_argument("--" + option, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source", help="Use a retained official source file with --receipt")
    mode.add_argument("--fetch-current", action="store_true", help="Retrieve the official public file once")
    parser.add_argument("--receipt")
    parser.add_argument("--database-port", type=int, required=True)
    parser.add_argument("--expected-head")
    args = parser.parse_args()
    if args.fetch_current == bool(args.receipt):
        parser.error("--source requires --receipt; --fetch-current obtains its own receipt")
    try:
        safe_environment()
        require(str(UUID(args.operation_id)) == args.operation_id, "cwa_operation_id")
        if args.expected_head is not None:
            sha(args.expected_head)
        def clock() -> datetime:
            return datetime.now(UTC)

        require(clock() < utc_datetime(args.review_until), "cwa_capture_stale_or_future")
        authority = PostgresCommandAuthority(socket_directory=args.socket_directory, database=args.database,
                                             port=args.database_port, user=args.user, environment="local")
        if args.fetch_current:
            raw, receipt = capture_public(clock=clock)
        else:
            raw = read_regular(args.source, MAX_SOURCE)
            receipt = strict_json(read_regular(args.receipt, 8192))
        result = retain(authority, raw, receipt, expected_head=args.expected_head, operation_id=args.operation_id,
                        review_until=args.review_until, clock=clock, reread_current=args.fetch_current)
        if args.fetch_current:
            result["capture"] = receipt
    except (ReportError, ProjectionError, FileBoundaryError, CommandError, CwaCaptureError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError):
        print("cwa_taipei_review_refused", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
