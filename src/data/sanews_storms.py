"""Discover dated South African storm reports for editorial follow-up."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html import unescape
import re
from time import monotonic
from xml.etree import ElementTree

from src.data._bulletin_http import (
    BulletinReadError, SANEWS_ARTICLE, SANEWS_FEED, SANEWS_HOST, SANEWS_INDEX, fetch_page,
)

_SOUTH_AFRICA = timezone(timedelta(hours=2))
_MAX_AGE = timedelta(hours=48)
_PAGES = 3
_ARTICLES = 3
_READ_SECONDS = 20
_INDEX_SECONDS = 7
_LISTED = re.compile(re.escape(SANEWS_HOST) + r"/(?:south-africa|features-south-africa)/[a-z0-9]+(?:-[a-z0-9]+){0,32}")
_CANONICAL = re.compile(r'<link rel="canonical" href="([^"]+)"')
_SHORTLINK = re.compile(r'<link rel="shortlink" href="([^"]+)"')
_PUBLISHED = re.compile(r'<meta property="article:published_time" content="([^"]+)"')
_MODIFIED = re.compile(r'<meta property="article:modified_time" content="([^"]+)"')
_HEADLINE = re.compile(r'<h2\b[^>]*>\s*<a href="([^"]+)" rel="bookmark"><span>(.*?)</span>', re.S)
_PAGE_MARKER = re.compile(r'<a href="\?page=(\d+)" title="Current page" aria-current="page">')
_DAY = re.compile(r'<time datetime="(\d{4}-\d{2}-\d{2})T12:00:00Z">([^<>]+)</time>')
_INDEX_ROW = re.compile(r'<div class="views-row"><article\b[^>]*>(.*?)</article>', re.S)
_ARTICLE = re.compile(r'<article class="node node-detail[^"]*">(.*?)</article>', re.S)
_BODY = re.compile(r"<div>(<p>.*?</p>)\s*</div>\s*$", re.S)
_PARAGRAPH = re.compile(r"<p>(.*?)</p>", re.S)
_FEED_STAMP = re.compile(r'<time datetime="([^"]+)"')
_WEATHER = re.compile(r"\b(?:thunderstorms?|storms?|flood(?:s|ed|ing|waters)?|rain(?:fall|storms?|s)?)\b", re.I)
_LIGHTNING_HEADLINE = re.compile(
    r"\b(?:lightning(?: strikes?)? (?:kills?|killed|injures?|injured|claim(?:s|ed)? [^.!?]{1,40}\blives)"
    r"|(?:killed|injured) (?:by (?:an? )?lightning|in (?:an? )?lightning strike))\b", re.I,
)
_PEOPLE = r"\b(?:people|persons?|men|man|women|woman|children|child|teenagers?|residents?|players?)\b"
_LIGHTNING_IMPACT = re.compile(
    rf"\blightning(?: strikes?)? (?:killed|injured) [^.!?]{{0,40}}{_PEOPLE}"
    rf"|{_PEOPLE}[^.!?]{{0,40}}\b(?:killed|injured) by (?:an? )?lightning\b", re.I,
)
_LIGHTNING_HOLD = re.compile(
    r"\b(?:nobody|nothing|zero|suspected|possibly|could|would|last week|"
    r"(?:may|might) (?:have|be|kill|injure))\b", re.I,
)
_LIGHTNING_FORECAST = re.compile(
    r"\blightning(?: strikes?)? (?:is |are )?(?:expected|possible|likely|in the forecast)\b", re.I,
)
_FORECAST = re.compile(
    r"\b(?:ahead of|forecast(?:s|ed)?|predicted|expected to|"
    r"(?:will|may|could) (?:hit|return|bring|affect|reach|intensify))\b",
    re.I,
)
_AFTERMATH = re.compile(r"\b(?:damage[d]?|after|following|relief|affected|displaced)\b", re.I)
_TITLE = re.compile(r"<title>(.*?) \| SAnews</title>", re.S)
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")
_UNCERTAIN_IMPACT = re.compile(r"\b(?:no|not|none|never|without|unconfirmed|denied|whether|if|might)\b", re.I)
_OLDER_IMPACT = re.compile(r"\b(?:last (?:year|month)|years? ago|historical(?:ly)?)\b", re.I)
_PAST_IMPACT = re.compile(
    r"\b(?:were (?:affected|damaged|destroyed|evacuated|displaced)|"
    r"damaged (?:homes|houses|roads|infrastructure)|"
    r"flooded (?:homes|houses|roads)|"
    r"relief to (?:communities|households|residents) affected|"
    r"claimed .{1,30} lives)\b",
    re.I,
)


class ReportHeld(ValueError):
    """A provider response cannot support a source lead."""


@dataclass(frozen=True)
class Listing:
    url: str
    title: str
    day: date


@dataclass(frozen=True)
class FeedEntry:
    listing: Listing
    item_id: str
    published: datetime
    description: str


@dataclass(frozen=True)
class StormLead:
    url: str
    item_id: str
    published: str
    modified: str
    body_sha256: str
    decision: str


@dataclass(frozen=True)
class Discovery:
    index_entries: int
    rss_entries: int
    reports: tuple[StormLead, ...]
    held: tuple[str, ...]
    deferred: int


def _only(pattern: re.Pattern[str], text: str, reason: str) -> str:
    matches = pattern.findall(text)
    if len(matches) != 1:
        raise ReportHeld(reason)
    return matches[0]


def _plain(markup: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def _lightning_casualty_title(title: str) -> bool:
    return bool(_LIGHTNING_HEADLINE.search(title) and not (
        _UNCERTAIN_IMPACT.search(title) or _OLDER_IMPACT.search(title) or _LIGHTNING_HOLD.search(title)
    ))


def _listing(url: str, title: str, day: date) -> Listing:
    title = _plain(title)
    if len(url) > 240 or not _LISTED.fullmatch(url) or not 0 < len(title) <= 220:
        raise ReportHeld("sanews_listing_identity")
    return Listing(url, title, day)


def _stamp(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() not in {timedelta(), _SOUTH_AFRICA.utcoffset(None)}:
        raise ReportHeld("sanews_clock")
    return stamp.astimezone(timezone.utc)


def _field(item: ElementTree.Element, name: str) -> str:
    fields = item.findall(name)
    if len(fields) != 1 or len(fields[0]) or fields[0].text is None:
        raise ReportHeld("sanews_feed_item")
    return fields[0].text


def parse_feed(raw: bytes, now: datetime) -> tuple[FeedEntry, ...]:
    if not 0 < len(raw) <= 100_000 or re.search(rb"<!\s*(?:doctype|entity)|\x00", raw, re.I):
        raise ReportHeld("sanews_feed_boundary")
    root = ElementTree.fromstring(raw)
    channels = root.findall("channel")
    if root.tag != "rss" or len(channels) != 1 or _field(channels[0], "link") != f"{SANEWS_HOST}/":
        raise ReportHeld("sanews_feed_origin")
    rows = channels[0].findall("item")
    if not 1 <= len(rows) <= 10:
        raise ReportHeld("sanews_feed_size")
    result = []
    for row in rows:
        identifier = re.fullmatch(r"([1-9][0-9]{0,8}) at " + re.escape(SANEWS_HOST), _field(row, "guid"))
        stamp = parsedate_to_datetime(_field(row, "pubDate"))
        if identifier is None or stamp.utcoffset() != timedelta() or stamp > now:
            raise ReportHeld("sanews_feed_revision")
        listing = _listing(_field(row, "link"), _field(row, "title"), stamp.astimezone(_SOUTH_AFRICA).date())
        result.append(FeedEntry(listing, identifier[1], stamp, _field(row, "description")))
    if (len({row.listing.url for row in result}) != len(result)
            or len({row.item_id for row in result}) != len(result)
            or result != sorted(result, key=lambda row: row.published, reverse=True)):
        raise ReportHeld("sanews_feed_order")
    return tuple(result)


def parse_index(raw: bytes, page: int, local_today: date) -> tuple[Listing, ...]:
    if not 0 < len(raw) <= 80_000 or b"\x00" in raw:
        raise ReportHeld("sanews_index_boundary")
    body = raw.decode()
    if (_only(_CANONICAL, body, "sanews_index_identity") != SANEWS_INDEX
            or _only(_PAGE_MARKER, body, "sanews_index_identity") != str(page)):
        raise ReportHeld("sanews_index_identity")
    if page + 1 < _PAGES and f'<a href="?page={page + 1}" title="Go to page {page + 2}">' not in body:
        raise ReportHeld("sanews_index_next")
    rows = _INDEX_ROW.findall(body)
    if len(rows) != 15:
        raise ReportHeld("sanews_index_size")
    result = []
    for row in rows:
        heads, dates = _HEADLINE.findall(row), _DAY.findall(row)
        if len(heads) != 1 or len(dates) != 1:
            raise ReportHeld("sanews_index_item")
        day = date.fromisoformat(dates[0][0])
        if datetime.strptime(dates[0][1], "%d %b %Y").date() != day or day > local_today:
            raise ReportHeld("sanews_index_date")
        path, title = heads[0]
        result.append(_listing(SANEWS_HOST + path, title, day))
    return tuple(result)


def _read_index(deadline: float, now: Callable[[], datetime], feed: tuple[FeedEntry, ...]) -> tuple[Listing, ...]:
    def read(page: int) -> tuple[Listing, ...]:
        suffix = f"?page={page}" if page else ""
        raw = fetch_page(SANEWS_INDEX + suffix, deadline=deadline, media_type="text/html", limit=80_000)
        return parse_index(raw, page, now().astimezone(_SOUTH_AFRICA).date())

    pages = tuple(read(page) for page in range(_PAGES))
    if pages[0] != read(0):
        raise ReportHeld("sanews_index_changed")
    combined = tuple(item for page in pages for item in page)
    if len({row.url for row in combined}) != len(combined) or combined != tuple(
        sorted(combined, key=lambda row: row.day, reverse=True)
    ):
        raise ReportHeld("sanews_index_order")
    if combined[:len(feed)] != tuple(item.listing for item in feed):
        raise ReportHeld("sanews_feed_index_disagree")
    return combined


def _read_article(raw: bytes, listing: Listing, feed: FeedEntry | None, now: datetime) -> StormLead:
    if not 0 < len(raw) <= 96_000 or b"\x00" in raw:
        raise ReportHeld("sanews_article_boundary")
    text = raw.decode()
    canonical = _only(_CANONICAL, text, "sanews_article_identity")
    short = _only(_SHORTLINK, text, "sanews_article_identity")
    identifier = re.fullmatch(re.escape(SANEWS_HOST) + r"/node/([1-9][0-9]{0,8})", short)
    title = _only(_TITLE, text, "sanews_article_title")
    if canonical != listing.url or identifier is None or _plain(title) != listing.title:
        raise ReportHeld("sanews_article_identity")
    published = _stamp(_only(_PUBLISHED, text, "sanews_article_clock"))
    modified = _stamp(_only(_MODIFIED, text, "sanews_article_clock"))
    if (not now - _MAX_AGE <= published <= modified <= now
            or published.astimezone(_SOUTH_AFRICA).date() != listing.day):
        raise ReportHeld("sanews_article_recency")
    enclosing = _only(_ARTICLE, text, "sanews_article_body")
    story, share, _ = enclosing.partition('<div class="share-icons')
    if not share:
        raise ReportHeld("sanews_article_body")
    paragraphs = tuple(map(_plain, _PARAGRAPH.findall(_only(_BODY, story.rstrip(), "sanews_article_body"))))
    if not any(paragraphs):
        raise ReportHeld("sanews_article_body")
    if feed is not None:
        feed_story, split, _ = feed.description.partition("<span><span>")
        feed_time = _stamp(_only(_FEED_STAMP, feed.description, "sanews_feed_article_disagree"))
        if (not split or feed.item_id != identifier[1] or published != feed.published or feed_time != published
                or _plain(_only(_BODY, feed_story.rstrip(), "sanews_feed_article_disagree")) != " ".join(filter(None, paragraphs))):
            raise ReportHeld("sanews_feed_article_disagree")
    sentences = [sentence for paragraph in paragraphs for sentence in _SENTENCE_BREAK.split(paragraph)]
    decision = "no_clear_observed_impact"
    if (_FORECAST.search(listing.title)
            or any(_FORECAST.search(sentence) or _LIGHTNING_FORECAST.search(sentence) for sentence in sentences)):
        decision = "forecast_or_mixed"
    elif any(((_WEATHER.search(sentence) and _PAST_IMPACT.search(sentence))
              or (_LIGHTNING_IMPACT.search(sentence) and not _LIGHTNING_HOLD.search(sentence)))
             and not (_UNCERTAIN_IMPACT.search(sentence) or _OLDER_IMPACT.search(sentence))
             for sentence in sentences):
        decision = "reported_impact_lead"
    return StormLead(canonical, identifier[1], published.isoformat(), modified.isoformat(), sha256(raw).hexdigest(), decision)


def discover(now: Callable[[], datetime]) -> Discovery:
    """Use a single budget for eight fixed public reads, with no retries."""
    deadline = monotonic() + _READ_SECONDS
    held: list[str] = []
    try:
        raw = fetch_page(SANEWS_FEED, deadline=deadline, media_type="application/rss+xml", limit=100_000)
        feed = parse_feed(raw, now())
    except (ElementTree.ParseError, ValueError, OverflowError, LookupError) as exc:
        if isinstance(exc, ReportHeld):
            raise
        raise ReportHeld("sanews_feed_unavailable" if isinstance(exc, BulletinReadError) else "sanews_feed_format") from None
    if feed[0].published < now() - _MAX_AGE:
        raise ReportHeld("sanews_feed_stale")
    index_entries = 0
    try:
        listings = _read_index(min(deadline, monotonic() + _INDEX_SECONDS), now, feed)
        index_entries = len(listings)
    except ValueError as exc:
        held.append(str(exc) if isinstance(exc, ReportHeld) else "sanews_index_unavailable")
        listings = tuple(entry.listing for entry in feed)
    fresh_day = (now() - _MAX_AGE).astimezone(_SOUTH_AFRICA).date()
    candidates = [listing for listing in listings if listing.day >= fresh_day
                  and (_WEATHER.search(listing.title) or _lightning_casualty_title(listing.title))
                  and SANEWS_ARTICLE.fullmatch(listing.url)]
    # The highest priority goes to headlines with a clear aftermath cue.
    candidates.sort(
        key=lambda item: (bool(_AFTERMATH.search(item.title) or _lightning_casualty_title(item.title)),
                          not bool(_FORECAST.search(item.title))),
        reverse=True,
    )
    entries = {entry.listing.url: entry for entry in feed}
    rss_urls_by_id = {entry.item_id: entry.listing.url for entry in feed}
    reports: list[StormLead] = []
    ambiguous: set[str] = set()
    for listing in candidates[:_ARTICLES]:
        try:
            raw = fetch_page(listing.url, deadline=deadline, media_type="text/html", limit=96_000)
            lead = _read_article(raw, listing, entries.get(listing.url), now())
            if (rss_urls_by_id.get(lead.item_id, lead.url) != lead.url
                    or any(report.item_id == lead.item_id for report in reports)):
                ambiguous.add(lead.item_id)
            reports.append(lead)
        except ValueError as exc:
            held.append(str(exc) if isinstance(exc, ReportHeld) else "sanews_article_unavailable")
    if ambiguous:
        held.append("sanews_article_alias")
    return Discovery(index_entries, len(feed), tuple(lead for lead in reports if lead.item_id not in ambiguous),
                     tuple(held), max(0, len(candidates) - _ARTICLES))
