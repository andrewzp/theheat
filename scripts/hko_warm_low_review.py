#!/usr/bin/env python3
"""Choose one date-qualified HKO warm-night comparison from local captures."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.commands.hko_daily_generation import _unique_json, completed_day_low, normal_maxima  # noqa: E402
from src.commands.preview_ingress import safe_environment  # noqa: E402
from src.commands.schema import utc_datetime, utc_text  # noqa: E402
from src.evaluation.file_boundary import read_regular  # noqa: E402
from src.storage.retained_reports import TIME_KEYS, RetainedReportSession, require, sha  # noqa: E402

_DAILY = "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=RYES&lang=en&date="
_NORMALS = "https://www.weather.gov.hk/en/cis/normal/1991_2020/dnormal"
_CAPTURES_MAX = 8
_REVIEW_WINDOW = timedelta(hours=36)
_STATION = "Hong Kong Observatory"
_ZONE = ZoneInfo("Asia/Hong_Kong")


def _capture(ref: dict, *, url: str, limit: int) -> bytes:
    if ref.get("url") != url:
        raise ValueError("hko_review_capture_url")
    raw = read_regular(ref["path"], limit)
    if sha256(raw).hexdigest() != ref.get("sha256"):
        raise ValueError("hko_review_capture_digest")
    return raw


@dataclass(frozen=True)
class _SourcePair:
    observed: bytes
    observed_at: datetime
    normals: bytes
    normals_at: datetime


def _select_review(rows: list[dict], *, as_of: datetime) -> tuple[dict, _SourcePair | None]:
    if type(rows) is not list or not 1 <= len(rows) <= _CAPTURES_MAX or as_of.tzinfo is None:
        raise ValueError("hko_review_packet_shape")

    groups: dict[date, list[dict]] = {}
    for row in rows:
        if type(row) is not dict or set(row) != {"day", "observed", "normals"} or type(row["day"]) is not str:
            raise ValueError("hko_review_packet_shape")
        day = date.fromisoformat(row["day"])
        if row["day"] != day.isoformat():
            raise ValueError("hko_review_packet_shape")
        groups.setdefault(day, []).append(row)

    cases = []
    sources = {}
    for day, revisions in sorted(groups.items()):
        result: dict[str, Any] = {"day": day.isoformat()}
        observed_url = f"{_DAILY}{day:%Y%m%d}"
        normals_url = f"{_NORMALS}{day.month:02d}.htm"
        try:
            prepared = []
            for candidate in revisions:
                obs_ref, normal_ref = candidate["observed"], candidate["normals"]
                observed_at = utc_datetime(obs_ref["retrieved_at"])
                normals_at = utc_datetime(normal_ref["retrieved_at"])
                if max(observed_at, normals_at) > as_of:
                    continue
                observed = _capture(obs_ref, url=observed_url, limit=64 * 1024)
                normals = _capture(normal_ref, url=normals_url, limit=256 * 1024)
                prepared.append(_SourcePair(observed, observed_at, normals, normals_at))
            if not prepared:
                raise ValueError("hko_review_capture_after_as_of")
            evidence_ids = {(sha256(pair.observed).hexdigest(), sha256(pair.normals).hexdigest()) for pair in prepared}
            if len(evidence_ids) != 1:
                raise ValueError("hko_review_conflicting_day")
            pair = min(prepared, key=lambda capture: (max(capture.observed_at, capture.normals_at),
                                                      capture.observed_at, capture.normals_at))
            low, issued = completed_day_low(pair.observed, day=day, retrieved_at=pair.observed_at)
            published = normal_maxima(pair.normals, day.month)
            if day.day not in published:
                raise ValueError("hko_daily_normal_date")
            high = published[day.day]
            if as_of >= issued + _REVIEW_WINDOW:
                raise ValueError("hko_review_expired")
            if low <= high:
                raise ValueError("hko_review_low_not_above_normal_high")
        except (ValueError, TypeError, AttributeError, OSError, KeyError, OverflowError) as exc:
            reason = str(exc)
            result.update(status="held", reason=reason if re.fullmatch(r"(?:hko|input|symlinked|not_a|path)_[a-z_]+",
                                                                       reason) else "hko_review_capture_unusable")
        else:
            sources[day.isoformat()] = pair
            [(observed_sha, normals_sha)] = evidence_ids
            result.update(status="available_for_review", bulletin_at=utc_text(issued),
                review_until=utc_text(issued + _REVIEW_WINDOW), observed_low_c=str(low),
                normal_daily_max_c=str(high), difference_c=str(low - high),
                observed_source={"url": observed_url, "sha256": observed_sha},
                normal_source={"url": normals_url, "sha256": normals_sha})
        cases.append(result)

    eligible = [row for row in cases if row["status"] == "available_for_review"]
    selected = max(eligible, key=lambda row: (Decimal(row["difference_c"]), row["day"]), default=None)
    result = {"selected": selected, "days": cases, "as_of": utc_text(as_of), "purpose": "comparison_for_editorial_review",
              "generation_authorized": False, "publication_authorized": False}
    return result, sources[selected["day"]] if selected is not None else None


def select_review(rows: list[dict], *, as_of: datetime) -> dict:
    """Select the largest supported excess over the normal high, with a newer-date tie-break."""
    return _select_review(rows, as_of=as_of)[0]


def retain_review(authority, rows: list[dict], *, expected_selection: tuple[str, str, str], expected_head: str | None,
                  operation_id: str, clock: Callable[[], datetime]) -> dict:
    """Retain the winning raw pair and one current comparison report in the local desk."""
    safe_environment()
    require(authority.environment == "local", "hko_review_local_only")
    require(str(UUID(operation_id)) == operation_id, "hko_review_operation_id")
    if expected_head is not None:
        sha(expected_head)
    selected_day, selected_observed, selected_normals = expected_selection
    require(date.fromisoformat(selected_day).isoformat() == selected_day, "hko_review_selection_changed")
    sha(selected_observed)
    sha(selected_normals)
    slate, pair = _select_review(rows, as_of=clock())
    winner = slate["selected"]
    require(winner is not None and pair is not None, "hko_review_no_selection")
    assert winner is not None and pair is not None
    require((winner["day"], winner["observed_source"]["sha256"], winner["normal_source"]["sha256"])
            == (selected_day, selected_observed, selected_normals), "hko_review_selection_changed")
    session = RetainedReportSession(authority.projections)
    refs: list[str] = []

    def anchor(source, raw, retrieved, media_type, line, method):
        metadata = dict(source_url=source["url"], retrieved_at=utc_text(retrieved))
        original = session.retain_artifact(raw, declared_sha256=source["sha256"], metadata=dict(
            metadata, media_type=media_type, original_artifact_id=None, extraction=None))
        excerpt = line.encode()
        checksum = sha256(excerpt).hexdigest()
        extracted = session.retain_artifact(excerpt, declared_sha256=checksum, metadata=dict(
            metadata, media_type="text/plain", original_artifact_id=original.snapshot_id,
            extraction=dict(method=method, version="1", section=winner["day"])))
        refs.extend((original.snapshot_id, extracted.snapshot_id))
        return dict(artifact_id=extracted.snapshot_id, content_sha256=checksum, start=0, end=len(excerpt), text=line)

    day = winner["day"]
    observed = anchor(winner["observed_source"], pair.observed, pair.observed_at, "application/json",
                      f'{day} · Observatory daily minimum: {winner["observed_low_c"]} °C',
                      "Date and Observatory minimum parsed from the retained RYES JSON")
    normal = anchor(winner["normal_source"], pair.normals, pair.normals_at, "text/html",
                    f'{day[5:]} · Normal daily maximum: {winner["normal_daily_max_c"]} °C',
                    "Station and calendar-day mean maximum parsed from the retained climate normals table")

    def instant(value):
        return dict(original=utc_datetime(value).astimezone(_ZONE).isoformat(),
                    utc=value, date=None, precision="instant", timezone=_ZONE.key)

    unknown_times = dict.fromkeys(TIME_KEYS)
    day_times = unknown_times | dict(event_end=dict(original=day, utc=None, date=day, precision="calendar", timezone=_ZONE.key))
    common: dict[str, Any] = dict(original_language="en", attribution=_STATION,
        geography=dict(reported_scope=_STATION, role="unknown", map_marker=None, geometry=None),
        translation=dict(text=None, status="not_needed", decision_ref=None),
        source_review=dict(status="pending", decision_ref=None), identity_reference=None, holds=[])
    claims = [
        dict(common, claim_id="observed-low", kind="source_reported_observation", summary="Provisional daily minimum",
             times=day_times | dict(issued_at=instant(winner["bulletin_at"])),
             anchors=[observed], quantity=dict(value=winner["observed_low_c"], unit="°C", operator="reported", scope="unknown")),
        dict(common, claim_id="normal-high", kind="unclassified", summary="Normal daily maximum for this calendar date",
             times=unknown_times,
             anchors=[normal], quantity=dict(value=winner["normal_daily_max_c"], unit="°C", operator="mean maximum", scope="unknown")),
        dict(common, claim_id="low-above-normal-high", kind="unclassified", summary="Daily low above the normal daytime high",
             times=day_times,
             anchors=[observed, normal], quantity=dict(value=winner["difference_c"], unit="°C", operator="difference", scope="unknown")),
    ]
    document = dict(schema_version=1, lineage_id=f"hko:warm-low:{day}", previous_report_sha256=expected_head,
        publisher=_STATION, source_url=winner["observed_source"]["url"], hazards=["temperature"],
        original_language="en", artifact_refs=refs, upstream_lineage_refs=[], claims=claims, legacy_metadata=None,
        captured_at=utc_text(max(pair.observed_at, pair.normals_at)),
        limits=["Provisional observation at one station.", "1991–2020 normal uses a five-day window centred on this date.",
                f'Current comparison review ends {winner["review_until"]}.'],
        reference_review=dict(candidate_id=None, adjudication="pending_human_and_source_review",
                              benchmark_eligible=False, importance=None, detection_deadline=None, bot_match="not_evaluated"))
    def freshness():
        require(utc_datetime(slate["as_of"]) <= clock() < utc_datetime(winner["review_until"]), "hko_review_expired")

    return session.retain_revision(document, expected_head=expected_head, operation_id=operation_id,
                                   _before_append=freshness)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture_manifest", help="Local JSON list of dated observation and normals file references")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--as-of")
    mode.add_argument("--retain-local", action="store_true")
    parser.add_argument("--socket-directory")
    parser.add_argument("--database")
    parser.add_argument("--database-port", type=int)
    parser.add_argument("--user")
    parser.add_argument("--operation-id")
    parser.add_argument("--expected-head")
    parser.add_argument("--expected-day")
    parser.add_argument("--observed-sha256")
    parser.add_argument("--normals-sha256")
    args = parser.parse_args()
    selection = (args.expected_day, args.observed_sha256, args.normals_sha256)
    target = (args.socket_directory, args.database, args.database_port, args.user, args.operation_id, *selection)
    try:
        rows = json.loads(read_regular(args.capture_manifest, 64 * 1024), object_pairs_hook=_unique_json)
        if args.retain_local:
            from datetime import UTC
            from src.commands.postgres_authority import PostgresCommandAuthority

            require(all(target), "hko_review_local_target_required")
            safe_environment()
            authority = PostgresCommandAuthority(socket_directory=args.socket_directory, database=args.database,
                                                 user=args.user, port=args.database_port, environment="local")
            result = retain_review(authority, rows, clock=lambda: datetime.now(UTC), operation_id=args.operation_id,
                                   expected_head=args.expected_head, expected_selection=selection)
        else:
            require(not any(target) and args.expected_head is None, "hko_review_selection_only")
            result = select_review(rows, as_of=utc_datetime(args.as_of))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        reason = str(exc)
        if (not re.fullmatch(r"(?:hko|report|input|symlinked|not_a|path)_[a-z_]{1,60}", reason)
                and reason not in {"ambient_credentials_refused", "production_preview_refused", "duplicate_json_key"}):
            reason = "hko_review_packet_shape"
        print(json.dumps({"refused": reason}))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
