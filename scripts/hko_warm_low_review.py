#!/usr/bin/env python3
"""Choose one date-qualified HKO warm-night comparison from local captures."""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.commands.hko_daily_generation import _unique_json, completed_day_low, normal_maxima  # noqa: E402
from src.commands.schema import utc_datetime, utc_text  # noqa: E402
from src.evaluation.file_boundary import read_regular  # noqa: E402

_DAILY = "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=RYES&lang=en&date="
_NORMALS = "https://www.weather.gov.hk/en/cis/normal/1991_2020/dnormal"
_CAPTURES_MAX = 8
_REVIEW_WINDOW = timedelta(hours=36)


def _capture(ref: dict, *, url: str, limit: int) -> bytes:
    if ref.get("url") != url:
        raise ValueError("hko_review_capture_url")
    raw = read_regular(ref["path"], limit)
    if sha256(raw).hexdigest() != ref.get("sha256"):
        raise ValueError("hko_review_capture_digest")
    return raw


def select_review(rows: list[dict], *, as_of: datetime) -> dict:
    """Select the largest supported excess over the normal high, with a newer-date tie-break."""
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
                prepared.append((observed, observed_at, normals))
            if not prepared:
                raise ValueError("hko_review_capture_after_as_of")
            evidence_ids = {(sha256(raw).hexdigest(), sha256(normals).hexdigest()) for raw, _, normals in prepared}
            if len(evidence_ids) != 1:
                raise ValueError("hko_review_conflicting_day")
            observed, retrieved, normals = min(prepared, key=lambda capture: capture[1])
            low, issued = completed_day_low(observed, day=day, retrieved_at=retrieved)
            published = normal_maxima(normals, day.month)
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
            [(observed_sha, normals_sha)] = evidence_ids
            result.update(status="available_for_review", bulletin_at=utc_text(issued),
                review_until=utc_text(issued + _REVIEW_WINDOW), observed_low_c=str(low),
                normal_daily_max_c=str(high), difference_c=str(low - high),
                observed_source={"url": observed_url, "sha256": observed_sha},
                normal_source={"url": normals_url, "sha256": normals_sha})
        cases.append(result)

    eligible = [row for row in cases if row["status"] == "available_for_review"]
    selected = max(eligible, key=lambda row: (Decimal(row["difference_c"]), row["day"]), default=None)
    return {"selected": selected, "days": cases, "as_of": utc_text(as_of), "purpose": "comparison_for_editorial_review",
            "generation_authorized": False, "publication_authorized": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture_manifest", help="Local JSON list of dated observation and normals file references")
    parser.add_argument("--as-of", required=True)
    args = parser.parse_args()
    try:
        rows = json.loads(read_regular(args.capture_manifest, 64 * 1024), object_pairs_hook=_unique_json)
        result = select_review(rows, as_of=utc_datetime(args.as_of))
    except (ValueError, OSError, KeyError, TypeError):
        print(json.dumps({"refused": "hko_review_packet_shape"}))
        # The command emits only a fixed refusal code.
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
