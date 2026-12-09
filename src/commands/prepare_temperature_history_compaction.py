"""Prepare or reverse an ERA5 history compaction of an exact saved state file offline."""

from __future__ import annotations

import argparse
from base64 import b64encode
from hashlib import sha256
import json
import re
import sys
import zlib

from src.data.temperature_evidence import ARCHIVE_PRODUCT
from src.data.temperature_history_store import (
    MAX_MERGE_BYTES, MAX_ROW_BYTES, _PACKED, _PACKED_PREFIX, _portable_value, _unique_object, packed_baseline_bytes,
)
from src.evaluation.file_boundary import read_regular, write_private_directory


MAX_STATE_BYTES = 16 * 1024 * 1024
EDIT_MAX_BYTES = 8 * 1024 * 1024
SCHEMA = "theheat.temperature-history-compaction/v1"


def _json_constant(token):
    raise ValueError("Non-JSON constant")


_JSON = json.JSONDecoder(object_pairs_hook=_unique_object, parse_constant=_json_constant)


def _skip_space(text: str, index: int) -> int:
    while index < len(text) and text[index] in " \t\r\n":
        index += 1
    return index


def _members(text: str, index: int):
    """Yield value spans of an object in a document already validated by _JSON."""
    index = _skip_space(text, index + 1)
    while text[index] != "}":
        key, index = _JSON.raw_decode(text, index)
        start = _skip_space(text, _skip_space(text, index) + 1)
        value, end = _JSON.raw_decode(text, start)
        yield key, value, start, end
        index = _skip_space(text, end)
        if text[index] == "}":
            return
        index = _skip_space(text, index + 1)


def _pack(raw: bytes) -> bytes:
    inner = dict(kind="baseline_revision", encoding=_PACKED, bytes=len(raw), sha256=sha256(raw).hexdigest(),
                 data=b64encode(zlib.compress(raw, 9)).decode("ascii"))
    return json.dumps(inner, separators=(",", ":")).encode()


def _envelope_id(value: dict) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _rewrite(raw: bytes, *, rollback: dict[str, str] | None):
    if len(raw) > MAX_STATE_BYTES:
        raise ValueError("State file too large")
    text = raw.decode("utf-8")
    state = _JSON.decode(text)
    if not isinstance(state, dict) or not isinstance(state.get("temperature_history"), dict):
        raise ValueError("Missing temperature history")
    _portable_value(state)
    start = next(item[2] for item in _members(text, _skip_space(text, 0)) if item[0] == "temperature_history")
    rows = list(_members(text, start))

    expanded: dict[str, bytes] = {}
    remaining = MAX_MERGE_BYTES
    for key, row, _, _ in rows:
        if isinstance(row, dict) and isinstance(row.get("encoding"), str) and row["encoding"].startswith(_PACKED_PREFIX):
            original = packed_baseline_bytes(row, remaining=remaining)
            remaining -= len(original)
            expanded[key] = original

    chunks: list[bytes] = []
    position = 0
    changed: dict[str, str] = {}
    for key, row, start, end in rows:
        if rollback is not None:
            replacement = expanded.get(key)
            if replacement is None or rollback.get(key) != _envelope_id(row):
                continue
            if _JSON.decode(replacement.decode("utf-8")).get("source_product") != ARCHIVE_PRODUCT:
                raise ValueError("Rollback selected a different source product")
            identity = rollback[key]
        elif (not isinstance(row, dict) or row.get("kind") != "baseline_revision"
              or row.get("source_product") != ARCHIVE_PRODUCT or "encoding" in row):
            continue
        else:
            original = text[start:end].encode("utf-8")
            if len(original) > min(MAX_ROW_BYTES, remaining):
                continue
            replacement = _pack(original)
            if len(replacement) >= len(original):
                continue
            remaining -= len(original)
            identity = _envelope_id(_JSON.decode(replacement.decode()))
        chunks.extend((text[position:start].encode("utf-8"), replacement))
        position, changed[key] = end, identity
    chunks.append(text[position:].encode("utf-8"))
    revised = b"".join(chunks)
    if len(revised) > MAX_STATE_BYTES:
        raise ValueError("Output file too large")
    remaining_packed = len(expanded) + (len(changed) if rollback is None else -len(changed))
    return revised, changed, remaining_packed


def prepare(raw: bytes, *, expected_sha256: str, mode: str, receipt: dict | None = None) -> tuple[bytes, dict]:
    if sha256(raw).hexdigest() != expected_sha256 or mode not in ("compact", "restore"):
        raise ValueError("Input or mode changed")
    rollback = None
    if mode == "restore":
        if not isinstance(receipt, dict) or receipt.get("schema") != SCHEMA or receipt.get("mode") != "compact":
            raise ValueError("A compaction receipt is required")
        rollback = receipt.get("rollback_rows")
        if not isinstance(rollback, dict) or any(
            not isinstance(key, str) or not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
            for key, value in rollback.items()
        ):
            raise ValueError("Invalid compaction receipt")
    output, changed, packed_remaining = _rewrite(raw, rollback=rollback)
    if mode == "compact":
        restored, reversed_rows, _ = _rewrite(output, rollback=changed)
        if restored != raw or reversed_rows != changed:
            raise ValueError("Compaction did not round-trip")
    return output, dict(schema=SCHEMA, mode=mode, input_sha256=expected_sha256, output_sha256=sha256(output).hexdigest(),
                        input_bytes=len(raw), output_bytes=len(output), changed_rows=len(changed),
                        packed_rows_remaining=packed_remaining,
                        unmatched_rollback_rows=0 if rollback is None else len(rollback) - len(changed),
                        fits_dashboard_edit_limit=len(output) <= EDIT_MAX_BYTES,
                        rollback_rows=changed if mode == "compact" else {})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("compact", "restore"))
    parser.add_argument("--input", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--receipt", help="Private compaction receipt required for restore")
    args = parser.parse_args()
    try:
        raw = read_regular(args.input, MAX_STATE_BYTES)
        prior = _JSON.decode(read_regular(args.receipt, MAX_STATE_BYTES).decode("utf-8")) if args.receipt else None
        output, report = prepare(raw, expected_sha256=args.sha256, mode=args.mode, receipt=prior)
        receipt = json.dumps(report, indent=2).encode() + b"\n"
        write_private_directory(args.output, {"original-state.json": raw, "state.json": output, "receipt.json": receipt})
    except (OSError, ValueError, RecursionError):
        print("temperature_history_compaction_refused", file=sys.stderr)
        return 1
    print(json.dumps({key: value for key, value in report.items() if key != "rollback_rows"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
