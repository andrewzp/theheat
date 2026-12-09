"""Bounded retrieval of the Taiwanese government catalog's C-B0024-001 file."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from hashlib import sha256
from html.parser import HTMLParser
import re
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from src.commands.schema import utc_text
from src.data.bounded_http import BoundedTransport, Limits, TransportOutcome, TransportStop

CATALOG_HOST = "data.gov.tw"
CATALOG = f"https://{CATALOG_HOST}/dataset/9206"
PRODUCT = "C-B0024-001"
PRODUCT_PATH = f"/fileapi/v1/opendataapi/{PRODUCT}"
GATEWAY_HOST = "opendata.cwa.gov.tw"
FILE_HOST = "cwaopendata.s3.ap-northeast-1.amazonaws.com"
MAX_SOURCE = 16 * 1024 * 1024
CATALOG_LIMIT = 512 * 1024
DEADLINE_SECONDS = 24


class CwaCaptureError(ValueError):
    """Classified source failure without the public or signed access query."""


class _ProductLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get("href")
        if tag != "a" or not href or len(href) > 512 or any(not c.isascii() or not c.isprintable() or c.isspace() for c in href):
            return
        try:
            url = urlsplit(href)
            if (url.scheme, url.netloc, url.path, url.fragment) != ("https", GATEWAY_HOST, PRODUCT_PATH, ""):
                return
            query = parse_qs(url.query, strict_parsing=True, max_num_fields=2)
        except ValueError:
            return
        tokens = query.get("Authorization", [])
        if (set(query) == {"Authorization", "format"} and query.get("format") == ["JSON"]
                and len(tokens) == 1 and re.fullmatch(r"[A-Za-z0-9-]{1,96}", tokens[0])):
            self.links.add(href)


def _provider_redirect(status: int, current: str, target: str) -> bool:
    if status != 302 or urlsplit(current).netloc != GATEWAY_HOST:
        return False
    destination = urlsplit(target)
    return (destination.scheme == "https" and destination.netloc == FILE_HOST and not destination.fragment
            and all(char.isascii() and char.isprintable() and not char.isspace() for char in target))


def capture_public(*, clock: Callable[[], datetime]) -> tuple[bytes, dict]:
    """Use the official catalog link and one approved file-service redirect."""
    start = clock()
    deadline = monotonic() + DEADLINE_SECONDS
    catalog = BoundedTransport(
        Limits(max_requests=1, max_transfer_bytes=CATALOG_LIMIT + 32768, max_decoded_bytes=CATALOG_LIMIT,
               deadline_seconds=DEADLINE_SECONDS, max_retries=0, max_redirects=0, max_response_bytes=CATALOG_LIMIT),
        allowed_origins=(f"https://{CATALOG_HOST}",), deadline_at=deadline)
    try:
        index = catalog.get(CATALOG)
        if (index.status != 200 or index.final_url != CATALOG or
                index.headers.get("content-type", "").partition(";")[0].lower().strip() != "text/html"):
            raise CwaCaptureError("cwa_catalog_response")
        links = _ProductLinks()
        links.feed(index.body.decode("utf-8"))
        links.close()
        if len(links.links) != 1:
            raise CwaCaptureError("cwa_catalog_product_link")
        target, = links.links
        source = BoundedTransport(
            Limits(max_requests=2, max_transfer_bytes=MAX_SOURCE + 65536, max_decoded_bytes=MAX_SOURCE,
                   deadline_seconds=DEADLINE_SECONDS, max_retries=0, max_redirects=1, max_response_bytes=MAX_SOURCE),
            allowed_origins=(f"https://{GATEWAY_HOST}", f"https://{FILE_HOST}"), deadline_at=deadline)
        response = source.get(target, redirect_policy=_provider_redirect)
    except TransportStop as stop:
        raise CwaCaptureError(f"cwa_capture_{stop.reason}") from None
    except TransportOutcome as outcome:
        raise CwaCaptureError(f"cwa_capture_{outcome.outcome}") from None
    except UnicodeError:
        raise CwaCaptureError("cwa_catalog_encoding") from None
    trail = [(urlsplit(entry["url"]).hostname, entry["status"]) for entry in source.log]
    mime = response.headers.get("content-type", "").partition(";")[0].lower().strip()
    if (response.url != target or trail != [(GATEWAY_HOST, 302), (FILE_HOST, 200)]
            or urlsplit(response.final_url).hostname != FILE_HOST or response.status != 200
            or mime not in {"binary/octet-stream", "application/octet-stream", "application/json"}
            or response.headers.get("content-encoding", "identity").lower() != "identity"
            or not 0 < len(response.body) <= MAX_SOURCE):
        raise CwaCaptureError("cwa_file_response")
    end = clock()
    if end < start:
        raise CwaCaptureError("cwa_capture_clock")
    receipt = dict(catalog_url=CATALOG, download_product=PRODUCT, catalog_http=200,
                   catalog_sha256=sha256(index.body).hexdigest(), body_bytes=len(response.body),
                   body_sha256=sha256(response.body).hexdigest(), completed_utc=utc_text(end),
                   requests=[dict(host=host, status=status) for host, status in trail])
    return response.body, receipt
