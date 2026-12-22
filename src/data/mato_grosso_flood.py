"""Public Mato Grosso do Sul state flood assessments with exact report clocks."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html.parser import HTMLParser
import re
from time import monotonic
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from src.data._bulletin_http import (
    MATO_GROSSO_ARTICLE, MATO_GROSSO_FEED, MATO_GROSSO_HOST, BulletinReadError, fetch_page,
)

MAX_AGE = timedelta(hours=24)
LOCAL_TZ = ZoneInfo("America/Campo_Grande")
TOTAL_MUNICIPALITIES = 79
MUNICIPALITY_COUNT_SOURCE = "https://www.turismo.ms.gov.br/conheca-mato-grosso-do-sul/"
MAX_FEED_BYTES = 160 * 1024
MAX_ARTICLE_BYTES = 768 * 1024
_READ_SECONDS = 10
_MAX_ITEMS = 20
_FLOOD = re.compile(r"\b(?:chuvas?|enchentes?|inundaç(?:ão|ões))\b", re.IGNORECASE)
_REGIONAL = re.compile(r"\b(?:municípios?|cidades?)\b", re.IGNORECASE)
_GUID = re.compile(rf"{re.escape(MATO_GROSSO_HOST)}/\?p=([1-9][0-9]{{0,8}})")
_IMPACT = re.compile(
    r"^Com danos registrados em cerca de (?P<damage>[1-9][0-9]?) municípios, "
    r"(?P<emergency>[1-9][0-9]?) deles com decretos de situação de emergência ou calamidade pública, "
    r"Mato Grosso do Sul enfrenta um período de chuvas intensas\b"
)
_CORRECTION = re.compile(r"\b(?:errata|retificação|nota de correção|texto corrigido)\b|^(?:correção|atualização)\s*(?:[:–—-]|$)", re.IGNORECASE)
_ARTICLE_DAY = re.compile(r"^Publicado em ([0-9]{2}/[0-9]{2}/[0-9]{4})$")
_CONCEALED = re.compile(r"(?:display:none|visibility:hidden|opacity:0(?:;|$))", re.IGNORECASE)
_VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
                   "param", "source", "track", "wbr"})


class ReportHeld(ValueError):
    """The public source does not establish a qualified statewide report."""


@dataclass(frozen=True)
class FeedEntry:
    article_id: int
    url: str
    published_at: datetime


@dataclass(frozen=True)
class Report:
    entry: FeedEntry
    municipalities_affected: int
    municipalities_in_emergency: int
    body_sha256: str

    @property
    def source_link(self) -> str:
        return f"{MATO_GROSSO_HOST}/?p={self.entry.article_id}"


def _item_text(item: ElementTree.Element, name: str) -> str:
    matches = item.findall(name)
    if len(matches) != 1 or not matches[0].text or len(matches[0]):
        raise ReportHeld("mato_feed_identity_invalid")
    return matches[0].text.strip()


def newest_report(feed: bytes, now: datetime) -> FeedEntry:
    if (not 0 < len(feed) <= MAX_FEED_BYTES or now.utcoffset() is None
            or re.search(rb"<!\s*(?:doctype|entity)", feed, re.IGNORECASE) or b"\x00" in feed):
        raise ReportHeld("mato_feed_invalid")
    try:
        root = ElementTree.fromstring(feed)
    except ElementTree.ParseError as exc:
        raise ReportHeld("mato_feed_invalid") from exc
    channels = root.findall("channel")
    if root.tag != "rss" or len(channels) != 1:
        raise ReportHeld("mato_feed_invalid")
    channel = channels[0]
    if _item_text(channel, "link").rstrip("/") != MATO_GROSSO_HOST:
        raise ReportHeld("mato_feed_issuer_mismatch")
    items = channel.findall("item")
    if len(items) > _MAX_ITEMS:
        raise ReportHeld("mato_feed_limit")
    candidates: list[FeedEntry] = []
    seen_ids: set[int] = set()
    seen_urls: set[str] = set()
    for item in items:
        title = _item_text(item, "title")
        if _CORRECTION.search(title) and _FLOOD.search(title):
            raise ReportHeld("mato_report_correction")
        if (not _FLOOD.search(title) or not _REGIONAL.search(title)
                or not any(category.text == "Operação El Niño" for category in item.findall("category"))):
            continue
        url, guid = _item_text(item, "link"), _GUID.fullmatch(_item_text(item, "guid"))
        if guid is None or not MATO_GROSSO_ARTICLE.fullmatch(url):
            raise ReportHeld("mato_feed_identity_invalid")
        article_id = int(guid.group(1))
        if article_id in seen_ids or url in seen_urls:
            raise ReportHeld("mato_feed_identity_conflict")
        seen_ids.add(article_id)
        seen_urls.add(url)
        try:
            published = parsedate_to_datetime(_item_text(item, "pubDate"))
        except (ValueError, OverflowError) as exc:
            raise ReportHeld("mato_feed_clock_invalid") from exc
        if published.utcoffset() is None or published > now:
            raise ReportHeld("mato_feed_clock_invalid")
        if now - published <= MAX_AGE:
            candidates.append(FeedEntry(article_id, url, published.astimezone(timezone.utc)))
    if not candidates:
        raise ReportHeld("mato_no_recent_report")
    latest = max(item.published_at for item in candidates)
    matching = [item for item in candidates if item.published_at == latest]
    if len(matching) != 1:
        raise ReportHeld("mato_feed_identity_conflict")
    return matching[0]


class _Assessment(HTMLParser):
    def __init__(self, article_id: int) -> None:
        super().__init__(convert_charrefs=True)
        self.article_id = article_id
        self.stack: list[tuple[str, bool, str, str | None]] = []
        self.canonical: list[str | None] = []
        self.main_count = self.main_closed = 0
        self.body_count = self.body_closed = 0
        self.paragraphs: list[str] = []
        self.body_text: list[str] = []
        self.body_headings: list[str] = []
        self.dates: list[str] = []
        self.collect: list[str] | None = None
        self.capture_tag: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        fields = dict(attrs)
        classes = set((fields.get("class") or "").split())
        hidden = (bool(self.stack and self.stack[-1][1]) or tag in {"template", "noscript", "script", "style", "iframe"}
                  or "hidden" in fields or fields.get("aria-hidden") == "true"
                  or bool(classes & {"hidden", "d-none", "sr-only", "visually-hidden", "screen-reader-text"})
                  or bool(_CONCEALED.search("".join((fields.get("style") or "").split()))))
        scope = self.stack[-1][2] if self.stack else ""
        marker = None
        if not hidden and tag == "link" and fields.get("rel") == "canonical":
            self.canonical.append(fields.get("href"))
        elif not hidden and tag == "article" and {"article-content", f"post-{self.article_id}",
                                                  "status-publish"} <= classes:
            scope = marker = "main"
            self.main_count += 1
        elif not hidden and scope == "main" and tag == "div" and "article-meta" in classes:
            scope = "meta"
        elif (not hidden and scope == "main" and tag == "div" and "entry-content" in classes
              and fields.get("id") == f"article-body-{self.article_id}"):
            scope = marker = "body"
            self.body_count += 1
        if not hidden and self.collect is None and (
                (scope == "body" and tag in {"p", "h1", "h2", "h3", "h4", "h5", "h6"})
                or (scope == "meta" and tag == "span")):
            self.collect, self.capture_tag = [], tag
        if tag not in _VOID:
            self.stack.append((tag, hidden, scope, marker))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID:
            return
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                _, hidden, scope, marker = self.stack[index]
                if marker == "body":
                    self.body_closed += 1
                elif marker == "main":
                    self.main_closed += 1
                del self.stack[index:]
                if self.collect is not None and self.capture_tag == tag and not hidden:
                    content = " ".join("".join(self.collect).split())
                    if scope == "meta":
                        self.dates.append(content)
                    elif tag == "p":
                        self.paragraphs.append(content)
                    else:
                        self.body_headings.append(content)
                    self.collect, self.capture_tag = None, None
                return

    def handle_data(self, data: str) -> None:
        if self.stack and not self.stack[-1][1]:
            if self.stack[-1][2] == "body":
                self.body_text.append(data)
            if self.collect is not None:
                self.collect.append(data)


def parse_report(entry: FeedEntry, page: bytes) -> Report:
    if not 0 < len(page) <= MAX_ARTICLE_BYTES:
        raise ReportHeld("mato_report_limit")
    parser = _Assessment(entry.article_id)
    try:
        parser.feed(page.decode("utf-8"))
        parser.close()
    except UnicodeError as exc:
        raise ReportHeld("mato_report_text_invalid") from exc
    if parser.canonical != [entry.url] or parser.main_count != 1:
        raise ReportHeld("mato_report_identity_changed")
    if parser.body_count != 1 and parser.main_closed == 1:
        raise ReportHeld("mato_observed_impact_unavailable")
    if (parser.main_closed, parser.body_count, parser.body_closed) != (1, 1, 1):
        raise ReportHeld("mato_report_incomplete")
    dates = [match.group(1) for row in parser.dates if (match := _ARTICLE_DAY.fullmatch(row))]
    if dates != [entry.published_at.astimezone(LOCAL_TZ).strftime("%d/%m/%Y")]:
        raise ReportHeld("mato_report_day_changed")
    if any(_CORRECTION.search(row) for row in (*parser.paragraphs, *parser.body_headings)):
        raise ReportHeld("mato_report_correction")
    matches = [match for row in parser.paragraphs if (match := _IMPACT.match(row))]
    if len(matches) != 1 or not parser.paragraphs or _IMPACT.match(parser.paragraphs[0]) is None:
        raise ReportHeld("mato_observed_impact_unavailable")
    damage, emergency = (int(matches[0].group(name)) for name in ("damage", "emergency"))
    # Keep one statewide emergency-scale story in scope, with nested municipal counts.
    if not 25 <= emergency <= damage <= TOTAL_MUNICIPALITIES:
        raise ReportHeld("mato_impact_below_gate_or_inconsistent")
    visible_body = " ".join(" ".join(parser.body_text).split())
    return Report(entry, damage, emergency, sha256(visible_body.encode()).hexdigest())


def fetch_report(clock: Callable[[], datetime]) -> Report:
    deadline = monotonic() + _READ_SECONDS
    try:
        feed = fetch_page(MATO_GROSSO_FEED, deadline=deadline,
                          media_type="application/rss+xml", limit=MAX_FEED_BYTES)
        entry = newest_report(feed, clock())
        page = fetch_page(entry.url, deadline=deadline, media_type="text/html", limit=MAX_ARTICLE_BYTES)
    except BulletinReadError as exc:
        raise ReportHeld(f"mato_source_{exc}") from exc
    return parse_report(entry, page)
