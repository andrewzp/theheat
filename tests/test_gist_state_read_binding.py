"""Both ordinary Gist read and bot save use one exact, complete raw state."""

import json
from unittest.mock import Mock

import pytest
import requests

from src import state

GIST = "a" * 32
REVISION = "b" * 40
RAW_URL = f"https://gist.githubusercontent.com/example-owner/{GIST}/raw/{REVISION}/state.json"
PAYLOAD = ('{"drafts":[{"id":"existing","text":"Observed 17 °C","status":"pending"}],'
           '"publish_ledger":{},"fire_complex_tiers":{}}').encode()


@pytest.fixture
def store(monkeypatch):
    metadata = {
        "id": GIST, "owner": {"login": "Example-Owner"}, "public": True,
        "files": {"state.json": {"filename": "state.json", "truncated": True,
                                 "raw_url": RAW_URL, "size": len(PAYLOAD), "content": '{"drafts":[]}'}},
    }
    calls = []
    response = requests.Response()
    response.status_code = 200
    response._content = PAYLOAD
    response._content_consumed = True
    api = Mock(status_code=200)
    api.json.return_value = metadata

    def get(url, **options):
        calls.append((url, options))
        if url.startswith("https://api.github.com/gists/"):
            return api
        return response

    session = Mock()
    session.__enter__ = Mock(return_value=session)
    session.__exit__ = Mock(return_value=False)
    session.get.side_effect = get
    monkeypatch.setattr(state.requests, "Session", Mock(return_value=session))
    monkeypatch.setattr(state.requests, "get", get)
    monkeypatch.setattr(state.requests, "patch", Mock())
    for key, value in (("GIST_ID", GIST), ("GITHUB_TOKEN", "invented"),
                       ("STATE_BACKEND", "gist"), ("DB_PATH", "")):
        monkeypatch.setattr(state, key, value)
    return metadata, response, calls, session


def test_normal_read_requests_exact_complete_utf8_without_raw_credentials(store):
    _metadata, _response, calls, session = store
    result = state.read_state()
    assert result["drafts"] == [{"id": "existing", "text": "Observed 17 °C", "status": "pending"}]
    assert calls[0][1]["headers"]["Authorization"] == "token invented"
    raw, options = calls[1]
    assert raw == RAW_URL
    assert "Authorization" not in options["headers"]
    assert options["allow_redirects"] is False and session.trust_env is False


def test_ordinary_bot_merge_keeps_drafts_from_the_bound_raw_state(store):
    assert state.write_state(state._fresh_state())
    state.requests.patch.assert_called_once()
    written = state.requests.patch.call_args.kwargs["json"]["files"]["state.json"]["content"]
    [retained] = json.loads(written)["drafts"]
    assert retained["id"] == "existing" and retained["text"] == "Observed 17 °C"


@pytest.mark.parametrize("defect", ["short_inline", "foreign_id", "wrong_filename"])
def test_contradictory_inline_metadata_cannot_reach_an_ordinary_patch(store, defect):
    metadata, _response, calls, _session = store
    entry = metadata["files"]["state.json"]
    entry.update(truncated=False, content=PAYLOAD.decode())
    if defect == "short_inline":
        entry["content"] = '{"drafts":[],"publish_ledger":{}}'
    elif defect == "foreign_id":
        metadata["id"] = "c" * 32
    else:
        entry["filename"] = "other.json"
    assert not state.write_state(state._fresh_state())
    assert len(calls) == 1
    state.requests.patch.assert_not_called()


def test_matching_inline_byte_count_preserves_the_saved_draft(store):
    metadata, _response, calls, _session = store
    metadata["files"]["state.json"].update(truncated=False, content=PAYLOAD.decode())
    assert state.write_state(state._fresh_state())
    assert len(calls) == 1
    written = state.requests.patch.call_args.kwargs["json"]["files"]["state.json"]["content"]
    assert json.loads(written)["drafts"][0]["text"] == "Observed 17 °C"


def test_legacy_gist_id_and_equivalent_raw_filename_still_read(store, monkeypatch):
    metadata, _response, calls, _session = store
    short_id = "abcde1234"
    expected = RAW_URL.replace(GIST, short_id).replace(".com/", ".com:443/").replace("/state.json", "/%73tate.json")
    metadata["id"] = short_id
    metadata["files"]["state.json"]["raw_url"] = expected
    monkeypatch.setattr(state, "GIST_ID", short_id)
    assert state.read_state()["drafts"][0]["id"] == "existing"
    assert calls[-1][0] == expected


@pytest.mark.parametrize("file_truncated", [False, True], ids=["inline", "raw"])
def test_incomplete_inventory_cannot_make_an_omitted_route_authorize_a_write(store, file_truncated):
    metadata, _response, calls, _session = store
    metadata["truncated"] = True
    entry = metadata["files"]["state.json"]
    entry["truncated"] = file_truncated
    entry["content"] = PAYLOAD.decode()
    assert not state.write_state(state._fresh_state())
    assert len(calls) == 1
    state.requests.patch.assert_not_called()


@pytest.mark.parametrize("problem", ["foreign_id", "foreign_owner", "missing_revision",
                                     "invalid_flag", "redirect", "partial", "short_json",
                                     "extra_bytes", "invalid_utf8"])
def test_bad_raw_state_cannot_reach_an_ordinary_patch(store, problem):
    metadata, response, calls, _session = store
    entry = metadata["files"]["state.json"]
    if problem == "foreign_id":
        metadata["id"] = "c" * 32
    elif problem == "foreign_owner":
        entry["raw_url"] = RAW_URL.replace("example-owner", "other-owner")
    elif problem == "missing_revision":
        entry["raw_url"] = RAW_URL.replace(REVISION + "/", "")
    elif problem == "invalid_flag":
        entry["truncated"] = "true"
    elif problem == "redirect":
        response.status_code = 302
    elif problem == "partial":
        response.status_code = 206
    elif problem == "short_json":
        response._content = json.dumps({"drafts": []}).encode()
    elif problem == "extra_bytes":
        response._content = PAYLOAD + b" "
    else:
        response._content = PAYLOAD.replace(b"17", b"\xfe7")
    with pytest.raises(state.StateReadError):
        state.read_state()
    assert not state.write_state(state._fresh_state())
    state.requests.patch.assert_not_called()
    if problem in {"foreign_id", "foreign_owner", "missing_revision", "invalid_flag"}:
        assert len(calls) == 2
