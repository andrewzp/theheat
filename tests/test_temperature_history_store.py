"""Packed ERA5 history can be read without creating or normalizing packed bytes."""

from base64 import b64decode, b64encode
from hashlib import sha256
import json
import zlib

import pytest

from src.data.temperature_history_store import MAX_ROW_BYTES, expand_temperature_history
from src.evaluation.correction_candidates import source_findings
from src.state import _merge_state, _prepare_merged_write


PLAIN = {"kind": "baseline_revision", "changes": {"calendar_max": {"before": 30.5, "after": 31}}, "station": "Cádiz"}
FINDING = {"kind": "affected_claim", "claim": {"tweet_id": "invented"}, "reason": "baseline_changed"}


def pack(raw=None, *, level=9):
    raw = json.dumps(PLAIN, ensure_ascii=False).encode() if raw is None else raw
    return {
        "kind": "baseline_revision",
        "encoding": "era5-baseline-deflate-v1",
        "bytes": len(raw),
        "sha256": sha256(raw).hexdigest(),
        "data": b64encode(zlib.compress(raw, level=level)).decode(),
    }


def merge(left, right):
    return _merge_state({"temperature_history": left}, {"temperature_history": right})["temperature_history"]


def test_state_union_deduplicates_equivalent_formats_and_keeps_real_conflicts():
    packed, other_encoding = pack(), pack(level=0)
    changed = {**PLAIN, "changes": {"calendar_max": {"before": 30.5, "after": 32}}}
    left = {"revision": PLAIN, "finding": FINDING}
    right = {"revision": packed, f"revision:conflict:{'0' * 64}": changed}
    merged = merge(left, right)
    assert merged == merge(right, left)
    assert len(merged) == 3
    assert packed in merged.values()
    assert changed in merged.values()
    assert expand_temperature_history(merged) == merge(left, {**right, "revision": PLAIN})
    assert source_findings({"temperature_history": merged}) == source_findings({"temperature_history": left})
    assert source_findings({"temperature_history": merged})["review_only_findings"][0]["status"] == "no_confirmed_post"
    stable = min((packed, other_encoding), key=lambda row: row["data"])
    assert merge({"revision": packed}, {"revision": other_encoding}) == {"revision": stable}
    assert merge({"revision": other_encoding}, {"revision": packed}) == {"revision": stable}


def test_persisted_revision_format_wins_after_a_compaction_or_restore():
    compact, alternate = pack(), pack(level=0)
    different = {**PLAIN, "changes": {"calendar_max": {"before": 30.5, "after": 32}}}
    conflict = f"revision:conflict:{'0' * 64}"
    for current, stale in ((PLAIN, compact), (compact, PLAIN), (compact, alternate)):
        saved = _prepare_merged_write(
            {"temperature_history": {"revision": current}},
            {"temperature_history": {"revision": stale, conflict: different}},
        )["temperature_history"]
        assert len(saved) == 2
        assert current in saved.values()
        assert different in saved.values()


@pytest.mark.parametrize("payload", [
    b'\xef\xbb\xbf{"kind":"baseline_revision"}',
    b'{"kind":"baseline_revision","label":"\xff"}',
    b'{"kind":"baseline_revision","a":0,"a":1}',
    b'{"kind":"baseline_revision","a":9007199254740993}',
    b'{"kind":"baseline_revision","a":1e999}',
    b'{"kind":"baseline_revision","a":"\\ud800"}',
    b'{"kind":"affected_claim"}',
    b'{"kind":"baseline_revision","encoding":"other"}',
    b'{"kind":"baseline_revision","a":' + b'[' * 65 + b'0' + b']' * 65 + b'}',
])
def test_malformed_packed_payload_holds_merge_and_review(payload):
    history = {"revision": pack(payload)}
    with pytest.raises(ValueError, match="Invalid packed temperature baseline"):
        merge(history, {})
    with pytest.raises(ValueError, match="Invalid packed temperature baseline"):
        source_findings({"temperature_history": history})


def test_invalid_envelopes_and_incomplete_streams_hold_merge():
    packed = pack()
    compressed = b64decode(packed["data"])
    for changes in (
        {"encoding": "era5-baseline-deflate-v2"},
        {"extra": True},
        {"bytes": MAX_ROW_BYTES + 1},
        {"sha256": "0" * 64},
        {"data": packed["data"] + "\n"},
        {"data": b64encode(compressed + b"trailer").decode()},
        {"data": b64encode(compressed[:-1]).decode()},
    ):
        with pytest.raises(ValueError, match="packed temperature baseline"):
            merge({"revision": {**packed, **changes}}, {"revision": PLAIN})


def test_unchanged_large_history_does_not_charge_its_own_bytes_twice():
    history = {}
    for number in range(42):
        raw = json.dumps({"kind": "baseline_revision", "station": number, "table": "x" * 200_000}).encode()
        history[str(number)] = pack(raw)
    retained = dict(list(history.items())[:26])
    retained["0"]["bytes"] = float(retained["0"]["bytes"])
    assert merge(retained, retained) == retained
    assert len(expand_temperature_history(merge(retained, retained))) == 26
    with pytest.raises(ValueError, match="merge budget"):
        merge(history, {})
    repeated = {str(number): history["0"] for number in range(42)}
    with pytest.raises(ValueError, match="merge budget"):
        merge(repeated, {})
    with pytest.raises(ValueError, match="merge budget"):
        expand_temperature_history(repeated)
