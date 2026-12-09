"""Bounded CWA catalog navigation, with no provider network in CI."""
from datetime import UTC, datetime
from hashlib import sha256
import json

import pytest

from src.data import cwa_capture as cwa
from src.data.bounded_http import Response, TransportOutcome

NOW = datetime(2030, 12, 9, 6, tzinfo=UTC)
LINK = f"https://{cwa.GATEWAY_HOST}{cwa.PRODUCT_PATH}?Authorization=CWA-PUBLIC-FIXTURE&format=JSON"
FILE = f"https://{cwa.FILE_HOST}/fixture.json?test-signature=INVENTED"
BODY = b'{"fixture":"observed numbers stay in the body"}'


def fixture_transports(monkeypatch, html, *, final=FILE, fail=None):
    sent = []
    allowed = []

    class Fake:
        def __init__(self, limits, *, allowed_origins, deadline_at):
            allowed.append((allowed_origins, limits.max_requests, limits.max_redirects, limits.max_retries, deadline_at))
            self.log = []

        def get(self, url, *, redirect_policy=None):
            sent.append(url)
            if len(sent) == 1:
                return Response(url, url, 200, {"content-type": "text/html; charset=utf-8"}, html, len(html))
            if fail:
                raise fail
            assert redirect_policy is not None
            self.log = [{"url": url, "status": 302}, {"url": final, "status": 200}]
            return Response(url, final, 200, {"content-type": "binary/octet-stream"}, BODY, len(BODY))

    monkeypatch.setattr(cwa, "BoundedTransport", Fake)
    return sent, allowed


def element(link):
    return f'<a href="{link.replace("&", "&amp;")}">Public JSON</a>'.encode()


def test_catalog_url_and_redirect_receipt(monkeypatch):
    requests, allowed = fixture_transports(monkeypatch, element(LINK))
    body, receipt = cwa.capture_public(clock=lambda: NOW)
    assert requests == [cwa.CATALOG, LINK] and body == BODY
    assert [leg[:4] for leg in allowed] == [
        ((f"https://{cwa.CATALOG_HOST}",), 1, 0, 0),
        ((f"https://{cwa.GATEWAY_HOST}", f"https://{cwa.FILE_HOST}"), 2, 1, 0),
    ]
    assert allowed[0][-1] == allowed[1][-1]  # One elapsed-time budget.
    assert receipt["body_sha256"] == sha256(BODY).hexdigest()
    assert receipt["requests"] == [{"host": cwa.GATEWAY_HOST, "status": 302}, {"host": cwa.FILE_HOST, "status": 200}]
    evidence = json.dumps(receipt)
    assert "Authorization" not in evidence and "test-signature" not in evidence and "CWA-PUBLIC-FIXTURE" not in evidence


@pytest.mark.parametrize("html", [
    element(LINK.replace(cwa.GATEWAY_HOST, "unrelated.example")),
    element(LINK.replace("C-B0024-001", "C-B0024-002")),
    element(LINK + "&extra=1"),
    element(LINK.replace("format=JSON", "format=XML")),
    element(LINK.replace("Authorization=", "Authorization=token%0D%0A")),
    element(LINK) + element(LINK.replace("-FIXTURE", "-SECOND")),
])
def test_unqualified_catalog_never_requests_provider(monkeypatch, html):
    requests, _ = fixture_transports(monkeypatch, html)
    with pytest.raises(cwa.CwaCaptureError, match="cwa_catalog_product_link"):
        cwa.capture_public(clock=lambda: NOW)
    assert requests == [cwa.CATALOG]


def test_refused_redirect_ends_capture(monkeypatch):
    requests, _ = fixture_transports(monkeypatch, element(LINK), fail=TransportOutcome("redirect_refused"))
    with pytest.raises(cwa.CwaCaptureError, match="cwa_capture_redirect_refused"):
        cwa.capture_public(clock=lambda: NOW)
    assert requests == [cwa.CATALOG, LINK]


def test_unexpected_final_origin_cannot_issue_a_receipt(monkeypatch):
    fixture_transports(monkeypatch, element(LINK), final=f"https://{cwa.GATEWAY_HOST}/different-product")
    with pytest.raises(cwa.CwaCaptureError, match="cwa_file_response"):
        cwa.capture_public(clock=lambda: NOW)


@pytest.mark.parametrize(("status", "location", "reason"), [
    (302, f"https://{cwa.GATEWAY_HOST}/different-product", "cwa_capture_redirect_refused"),
    (307, FILE, "cwa_capture_redirect_refused"),
    (302, "https://[malformed", "cwa_capture_redirect_refused"),
])
def test_redirect_is_rejected_before_a_second_provider_request(monkeypatch, status, location, reason):
    sent = []

    def exchange(transport, url):
        sent.append(url)
        if url == cwa.CATALOG:
            return 200, {"content-type": "text/html"}, element(LINK), 50
        transport.log.append(dict(url=url, status=status, transfer_bytes=0))
        return status, {"location": location}, b"", 0

    monkeypatch.setattr(cwa.BoundedTransport, "_exchange", exchange)
    with pytest.raises(cwa.CwaCaptureError, match=reason):
        cwa.capture_public(clock=lambda: NOW)
    assert sent == [cwa.CATALOG, LINK]
