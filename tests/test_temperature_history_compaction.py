"""Offline capacity recovery must preserve exact unrelated state and rollback."""

from hashlib import sha256
import json
import stat

import pytest

from src.commands import prepare_temperature_history_compaction as command
from src.data.temperature_evidence import ARCHIVE_PRODUCT
from src.data.temperature_history_store import expand_temperature_history


def baseline(source=ARCHIVE_PRODUCT):
    return (b'{ "kind": "baseline_revision", "source_product":"' + source.encode()
            + b'","name":"\xc3\x89vora", "temperature": 3.000, "text":' + json.dumps("ice " * 400).encode() + b"}")


def snapshot():
    # Raw numeric and Unicode spellings outside the intended revision are evidence.
    return (b'\n {"drafts": [{"text":"Retained copy","facts":[1.0000,1e-01]}], "temperature_history" : {'
            b'"original" : ' + baseline() + b', "other":' + baseline("other-provider")
            + b', "observation": {"kind":"observation_revision","value":2.1500}}, "publish_ledger":{"id":"17"}}\n')


def prepare(raw, mode, receipt=None):
    return command.prepare(raw, expected_sha256=sha256(raw).hexdigest(), mode=mode, receipt=receipt)


def test_only_era5_baseline_bytes_are_replaced_and_restore_is_exact():
    original = snapshot()
    compact, receipt = prepare(original, "compact")
    assert receipt["changed_rows"] == 1 and receipt["output_bytes"] < len(original)
    assert receipt["fits_dashboard_edit_limit"]
    assert b'"facts":[1.0000,1e-01]' in compact
    assert b'"kind":"observation_revision","value":2.1500' in compact
    assert baseline("other-provider") in compact
    assert expand_temperature_history(json.loads(compact)["temperature_history"]) == json.loads(original)["temperature_history"]
    assert prepare(compact, "compact")[0] == compact
    assert prepare(compact, "restore", receipt)[0] == original

    updated = compact.replace(b"Retained copy", b"Later checked copy").replace(b'"id":"17"', b'"id":"18"')
    assert prepare(updated, "restore", receipt)[0] == original.replace(b"Retained copy", b"Later checked copy").replace(
        b'"id":"17"', b'"id":"18"',
    )


def test_absent_savings_does_not_change_a_small_baseline():
    original = b'{"temperature_history":{"short":{"kind":"baseline_revision","source_product":"' + ARCHIVE_PRODUCT.encode() + b'"}}}'
    result, receipt = prepare(original, "compact")
    assert receipt["changed_rows"] == 0 and result == original


def test_local_compaction_can_recover_a_state_already_over_the_edit_limit():
    original = snapshot().replace(b"ice " * 400, b"ice " * 40000, 1).replace(
        b"Retained copy", b"D" * (command.EDIT_MAX_BYTES - 150_000), 1,
    )
    assert len(original) > command.EDIT_MAX_BYTES
    compact, receipt = prepare(original, "compact")
    assert receipt["fits_dashboard_edit_limit"] and receipt["changed_rows"] == 1
    restored, undo = prepare(compact, "restore", receipt)
    assert restored == original and not undo["fits_dashboard_edit_limit"]


def test_rollback_leaves_preexisting_envelopes_and_later_changes_exact():
    legacy = command._pack(baseline("other-provider"))
    original = snapshot().replace(baseline("other-provider"), legacy)
    compact, receipt = prepare(original, "compact")
    assert list(receipt["rollback_rows"]) == ["original"]
    assert receipt["packed_rows_remaining"] == 2
    updated = compact.replace(b"Retained copy", b"Later copy")
    restored, undo = prepare(updated, "restore", receipt)
    assert restored == original.replace(b"Retained copy", b"Later copy")
    assert undo["packed_rows_remaining"] == 1 and undo["unmatched_rollback_rows"] == 0

    # A subsequently replaced envelope under the same key cannot be rolled back.
    before = command._pack(baseline())
    after = command._pack(baseline().replace(b"3.000", b"4.000"))
    updated = updated.replace(before, after)
    kept, undo = prepare(updated, "restore", receipt)
    assert kept == updated and undo["unmatched_rollback_rows"] == 1 and undo["packed_rows_remaining"] == 2
    with pytest.raises(ValueError, match="compaction receipt"):
        prepare(compact, "restore")


@pytest.mark.parametrize("raw", [
    b'{"temperature_history":{},"temperature_history":{}}',
    b'{"temperature_history":{"first":{},"first":{}}}',
    b'{"temperature_history":{"first":{"kind":"baseline_revision","encoding":"era5-baseline-deflate-v2"}}}',
    b'{"temperature_history":{},"drafts":[{"x":NaN}]}',
    b'{"temperature_history":{}} trailing',
])
def test_invalid_state_refuses_without_output(raw):
    with pytest.raises(ValueError):
        prepare(raw, "compact")


def test_command_uses_exact_digest_and_writes_a_private_rollback_bundle(monkeypatch, tmp_path, capsys):
    directory = tmp_path.resolve()
    source = directory / "input.json"
    target = directory / "backup"
    original = snapshot()
    source.write_bytes(original)
    args = ["prepare_temperature_history_compaction", "compact", "--input", str(source),
            "--output", str(target), "--sha256"]
    monkeypatch.setattr("sys.argv", [*args, "0" * 64])
    assert command.main() == 1 and not target.exists()
    capsys.readouterr()
    monkeypatch.setattr("sys.argv", [*args, sha256(original).hexdigest()])
    assert command.main() == 0
    printed = json.loads(capsys.readouterr().out)
    receipt = json.loads((target / "receipt.json").read_bytes())
    assert printed == {key: value for key, value in receipt.items() if key != "rollback_rows"}
    assert list(receipt["rollback_rows"]) == ["original"]
    assert (target / "original-state.json").read_bytes() == original == source.read_bytes()
    compact = (target / "state.json").read_bytes()
    assert sha256(compact).hexdigest() == printed["output_sha256"]
    assert stat.S_IMODE(target.stat().st_mode) == 0o700
    assert all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in target.iterdir())
    assert command.main() == 1  # an existing backup is never replaced
    assert (target / "state.json").read_bytes() == compact
    assert b"Retained copy" not in capsys.readouterr().err.encode()
