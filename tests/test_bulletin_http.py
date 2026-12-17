from io import BytesIO
import json
import subprocess
import sys

import pytest
import requests

from src.data import _bulletin_http, cge_flood_bulletin, eccc_daily_records
from tests.live_content_harness import _reply, trap_network

CGE_DAY = f"{cge_flood_bulletin.DAY_INDEX_URL}?data=2026-12-16"
ECCC_ARCHIVE = ("https://dd.weather.gc.ca/20261216/WXO-DD/bulletins/alphanumeric/20261216"
                "/AW/CWHX/07/AWCN14_CWHX_160742___7")


@pytest.mark.parametrize(("url", "media_type", "limit"), [
    (CGE_DAY, "text/html", cge_flood_bulletin.MAX_BYTES),
    (ECCC_ARCHIVE, "text/plain", eccc_daily_records.MAX_BYTES),
])
def test_refuses_redirect_before_body_or_redirect_destination(monkeypatch, url, media_type, limit):
    urls = []
    reads = []

    class CountReads(BytesIO):
        def read(self, count=-1):
            data = super().read(count)
            reads.append(len(data))
            return data

    def adapter_send(_adapter, request, **_options):
        urls.append(request.url)
        assert "authorization" not in request.headers
        response = _reply(request, 302, b"", {"content-type": media_type, "location": "https://example.invalid/"})
        response.raw = CountReads(b"x" * (limit + 8192))
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", adapter_send)
    trap_network(monkeypatch.setattr)
    with pytest.raises(_bulletin_http.BulletinReadError, match="response"):
        _bulletin_http._request_inprocess(url, 1.0, media_type=media_type, limit=limit, params=None)
    assert urls == [url]
    assert reads == []


def test_owned_read_process_expires_without_inheriting_proxy(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://example.invalid")
    run = subprocess.run

    def slow_owned_process(command, **kwargs):
        assert json.loads(command[-1])[:2] == [CGE_DAY, 0.2]
        assert kwargs["timeout"] == 0.2 and "HTTP_PROXY" not in kwargs["env"]
        return run([sys.executable, "-I", "-c", "import time;time.sleep(10)"], **kwargs)

    monkeypatch.setattr(subprocess, "run", slow_owned_process)
    with pytest.raises(_bulletin_http.BulletinReadError, match="limit"):
        _bulletin_http._request_page(
            CGE_DAY, 0.2, media_type="text/html", limit=cge_flood_bulletin.MAX_BYTES, params=None,
        )


@pytest.mark.parametrize("url", [CGE_DAY + "&extra=1", ECCC_ARCHIVE + "?other=1", "https://example.invalid/"])
def test_unqualified_paths_refuse_before_transport(monkeypatch, url):
    trap_network(monkeypatch.setattr)
    with pytest.raises(_bulletin_http.BulletinReadError, match="response"):
        _bulletin_http._request_inprocess(url, 1.0, media_type="text/html", limit=10, params=None)


def test_source_call_counts_without_an_interrupted_model_operation(monkeypatch):
    from time import monotonic

    from src.two_bot.call_inventory import operation_cost_row, operation_scope, runtime_counts

    monkeypatch.setattr(_bulletin_http, "_request_page", lambda *_args, **_kwargs: b"retained bulletin")
    before = runtime_counts().get("source_http_get", 0)
    with operation_scope("alerts") as joined:
        assert _bulletin_http.fetch_page(CGE_DAY, deadline=monotonic() + 5,
                                        media_type="text/html", limit=100) == b"retained bulletin"
    assert runtime_counts()["source_http_get"] == before + 1
    report = operation_cost_row("alerts", join=joined)
    assert report["requests"]["interrupted"] == 0 and not report["actual_cost_known"]
    assert "source_http_get" not in report["requests"]["by_stage"]
