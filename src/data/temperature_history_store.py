"""Read both retained ERA5 baseline formats without creating packed records."""
from __future__ import annotations

from base64 import b64decode, b64encode
from copy import deepcopy
from hashlib import sha256
import json
from math import isfinite
import re
import zlib

from src.editorial.revisions import fingerprint

_PACKED = "era5-baseline-deflate-v1"
_PACKED_PREFIX = "era5-baseline-deflate-"
MAX_ROW_BYTES = 256 * 1024
MAX_MERGE_BYTES = 8 * 1024 * 1024
_MAX_SAFE_INTEGER = (1 << 53) - 1


def _encoding(value):
    return value.get("encoding") if isinstance(value, dict) else None


def _unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate packed baseline key")
    return result


def _portable_value(root):
    pending = [(root, 0)]
    while pending:
        value, depth = pending.pop()
        if depth > 64:
            raise ValueError("packed baseline is too deeply nested")
        if isinstance(value, dict):
            for key, item in value.items():
                key.encode("utf-8")
                pending.append((item, depth + 1))
        elif isinstance(value, list):
            pending.extend((item, depth + 1) for item in value)
        elif isinstance(value, str):
            value.encode("utf-8")
        elif type(value) is int and abs(value) > _MAX_SAFE_INTEGER:
            raise ValueError("unsafe packed baseline integer")
        elif type(value) is float and (not isfinite(value) or value.is_integer() and abs(value) > _MAX_SAFE_INTEGER):
            raise ValueError("unsafe packed baseline number")


def _packed_fields(value):
    if _encoding(value) != _PACKED or set(value) != {"kind", "encoding", "bytes", "sha256", "data"}:
        raise ValueError("Unsupported packed temperature baseline")
    size, digest, data = value["bytes"], value["sha256"], value["data"]
    if not (value["kind"] == "baseline_revision" and type(size) in (int, float)
            and 0 < size <= MAX_ROW_BYTES and int(size) == size
            and isinstance(digest, str) and re.fullmatch(r"[a-f0-9]{64}", digest)
            and isinstance(data, str) and 0 < len(data) <= 2 * MAX_ROW_BYTES):
        raise ValueError("Invalid packed temperature baseline envelope")
    return int(size), digest, data


def _decode_packed_row(size, digest, data):
    try:
        compressed = b64decode(data, validate=True)
        if b64encode(compressed).decode("ascii") != data:
            raise ValueError("noncanonical encoding")
        decoder = zlib.decompressobj()
        raw = decoder.decompress(compressed, size + 1)
        if (len(raw) != size or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
                or sha256(raw).hexdigest() != digest):
            raise ValueError("invalid compressed bytes or digest")
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        if not isinstance(value, dict) or value.get("kind") != "baseline_revision" or "encoding" in value:
            raise ValueError("invalid revision shape")
        _portable_value(value)
    except (ValueError, zlib.error, RecursionError) as exc:
        raise ValueError("Invalid packed temperature baseline payload") from exc
    return value, raw


def packed_baseline_bytes(value: dict, *, remaining: int) -> bytes:
    """Validate a retained envelope and recover its original JSON bytes."""
    size, digest, data = _packed_fields(value)
    if size > remaining:
        raise ValueError("Packed temperature baseline exceeds merge budget")
    _, raw = _decode_packed_row(size, digest, data)
    return raw


def _semantic_row(value, remaining, decoded_rows=None):
    encoding = _encoding(value)
    if not isinstance(encoding, str) or not encoding.startswith(_PACKED_PREFIX):
        return value, 0
    identity = _packed_fields(value)
    if decoded_rows is not None and identity in decoded_rows:
        return decoded_rows[identity], 0
    size = identity[0]
    if size > remaining:
        raise ValueError("Packed temperature baseline exceeds merge budget")
    value, _ = _decode_packed_row(*identity)
    if decoded_rows is not None:
        decoded_rows[identity] = value
    return value, size


def expand_temperature_history(history):
    """Return the exact logical rows for an archive reader or an offline restore."""
    remaining = MAX_MERGE_BYTES
    result = {}
    for key, value in history.items():
        decoded, size = _semantic_row(value, remaining)
        remaining -= size
        result[key] = deepcopy(decoded)
    return result


def merge_temperature_history(base, incoming, *, preserve_saved_representation: bool = False):
    """Union revisions by decoded evidence, optionally keeping the saved encoding."""
    remaining = MAX_MERGE_BYTES
    decoded_rows: dict = {}
    groups: dict = {}
    saved_revisions: set[tuple[str, str]] = set()
    for is_saved, source in ((True, {} if base is None else base), (False, {} if incoming is None else incoming)):
        if not isinstance(source, dict):
            raise ValueError("Malformed temperature revision history")
        for key, value in source.items():
            if not isinstance(key, str):
                raise ValueError("Malformed temperature revision history key")
            # Re-group reserved conflict keys before choosing a primary row.
            root = re.sub(r"(?::conflict:[0-9a-f]{64})+$", "", key)
            semantic, size = _semantic_row(value, remaining, decoded_rows)
            remaining -= size
            rows = groups.setdefault(root, {})
            digest = fingerprint(semantic)
            if preserve_saved_representation:
                # A stale snapshot cannot undo a format change visible in the latest read.
                identity = (root, digest)
                if is_saved:
                    saved_revisions.add(identity)
                elif identity in saved_revisions:
                    continue
            existing = rows.get(digest)
            if _encoding(existing) == _PACKED and (_encoding(value) != _PACKED or existing["data"] <= value["data"]):
                continue
            rows[digest] = value
    result: dict = {}
    # Count retained copies under distinct IDs as separate output rows.
    output_remaining = MAX_MERGE_BYTES
    for key, rows in groups.items():
        for index, revision_id in enumerate(sorted(rows)):
            target = key if index == 0 else f"{key}:conflict:{revision_id}"
            row = rows[revision_id]
            if _encoding(row) == _PACKED:
                output_remaining -= int(row["bytes"])
                if output_remaining < 0:
                    raise ValueError("Packed temperature baseline exceeds merge budget")
            result[target] = deepcopy(row)
    return result
