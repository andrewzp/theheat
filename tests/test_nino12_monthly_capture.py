from subprocess import CompletedProcess, TimeoutExpired

import pytest

from datetime import date

from src.data import nino12_monthly_capture as source
from tests.nino12_fixtures import archive

ARCHIVE = archive(date(2026, 11, 1))


def reply(raw, status=b"200", mime=b"text/plain", url=source.SOURCE.encode(), encoding=b""):
    return b"\n".join((raw, status, mime, url, encoding, b""))


def capture_fixture(monkeypatch, output, *, code=0, version=b"curl 8.7.1 "):
    calls = []
    monkeypatch.setattr(source.shutil, "which", lambda name: "/opt/test/bin/curl" if name == "curl" else None)

    def run(args, *, env, capture_output, timeout: int, check=False):
        assert env == {"LC_ALL": "C"} and capture_output
        assert args[:2] == ["/opt/test/bin/curl", "--disable"]
        if args[2:] == ["--version"]:
            assert check and timeout == 2
            return CompletedProcess(args, 0, version)
        assert args[-1] == source.SOURCE and not check and timeout == 17
        assert calls[-1] == "source_http_get"
        assert "--location" not in args and "--retry" not in args and "--http1.1" in args
        assert args[args.index("--max-filesize") + 1] == str(source.MAX_BYTES)
        assert args[args.index("--max-time") + 1] == "15"
        calls.append("sent")
        if code is None:
            raise TimeoutExpired(args, 17)
        return CompletedProcess(args, code, output)

    def consume(stage, *, join):
        assert not join
        calls.append(stage)

    monkeypatch.setattr(source.subprocess, "run", run)
    monkeypatch.setattr(source, "consume", consume)
    return calls


@pytest.mark.parametrize(("output", "code", "reason"), [
    (reply(ARCHIVE, b"302"), 0, "nino12_source_response_refused"),
    (reply(ARCHIVE, mime=b"text/html"), 0, "nino12_source_media_type_refused"),
    (reply(ARCHIVE, encoding=b"gzip"), 0, "nino12_source_encoding_refused"),
    (reply(ARCHIVE, url=b"https://example.invalid/table"), 0, "nino12_source_response_refused"),
    (reply(ARCHIVE, b"429"), 0, "nino12_source_response_refused"),
    (reply(b""), 0, "nino12_source_size_refused"),
    (reply(b"x" * (source.MAX_BYTES + 1)), 0, "nino12_source_size_refused"),
    (reply(b"partial"), 18, "nino12_transport_unavailable"),
    (b"", 63, "nino12_source_size_refused"),
    (b"", 28, "nino12_source_timeout"),
    (b"", None, "nino12_source_timeout"),
], ids=["redirect", "html", "encoded", "wrong-url", "rate-limit", "empty", "oversize",
        "truncated", "curl-size-limit", "curl-timeout", "outer-timeout"])
def test_refusals_use_one_counted_transfer(monkeypatch, output, code, reason):
    calls = capture_fixture(monkeypatch, output, code=code)
    with pytest.raises(source.SourceCaptureError, match=f"^{reason}$"):
        source.capture_monthly_table()
    assert calls == ["source_http_get", "sent"]


def test_old_curl_does_not_transfer(monkeypatch):
    calls = capture_fixture(monkeypatch, b"", version=b"curl 8.3.0 ")
    with pytest.raises(source.SourceCaptureError, match="^nino12_curl_requires_8_4$"):
        source.capture_monthly_table()
    assert not calls
