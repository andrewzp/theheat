"""Read citywide observed rain and named overflows in São Paulo CGE bulletins.

The rainfall cutoff, monthly comparator and attributed impacts are separate
facts. This reader takes retained HTML and performs no network or model calls.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from html import unescape
from html.parser import HTMLParser
import json
import os
import re
import subprocess
import sys
from time import monotonic
from zoneinfo import ZoneInfo

import requests

from src.two_bot.call_inventory import consume

DAY_INDEX_URL = "https://www4.cgesp.org/v3/noticias.jsp"
ARTICLE_URL = f"{DAY_INDEX_URL}?id="
LOCAL_TZ = ZoneInfo("America/Sao_Paulo")
MAX_BYTES = 160 * 1024
MAX_CARDS = 12
MAX_WATERWAYS = 16
READ_SECONDS = 8
MAX_AGE = timedelta(hours=30)
_CARD = '<div class="noticia">'
_END = '<div class="barra-compartilhamento">'
_HEADER = re.compile(
    r'\s*<a href="noticias\.jsp\?id=(?P<id>[1-9][0-9]{0,7})">\s*'
    r'<h1>(?P<title>[^<]+)</h1>\s*<h2>(?P<date>[0-9]{2}/[0-9]{2}/[0-9]{4}) '
    r'(?P<time>[0-9]{2}:[0-9]{2}) - (?P<weekday>[A-Za-záçÁÇ-]+)</h2>\s*</a>'
)
_MONTHS = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)
_WEEKDAYS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
# The daily-area number and comparator must come from the same exact passage.
_NUMBER = r"(?:0|[1-9][0-9]{0,2}),[0-9]"
_RAIN = re.compile(
    rf"Conforme dados do CGE da Prefeitura de São Paulo, a cidade acumulou (?P<rain>{_NUMBER})\s*mm "
    rf"de média de chuva até às (?P<hour>[0-9]{{1,2}})h\. O mês já acumulou (?P<month_total>{_NUMBER})\s*mm, "
    rf"este valor é (?P<percent>{_NUMBER})% (?P<direction>acima|abaixo) da média de (?P<month>[a-zç]+) "
    rf"que é de (?P<normal>{_NUMBER})\s*mm\.",
    re.IGNORECASE,
)
_REGION_DAY = re.compile(
    r"A capital paulista registrou nest[ae] (?P<weekday>[a-zçá-]+) "
    r"\((?P<day>[0-9]{1,2})\) os seguintes valores por região:", re.IGNORECASE,
)
_OVERFLOW = re.compile(
    r"Transbordamento do (?P<kind>Córrego|Rio) (?P<name>[^;,–—]+?)"
    r"(?=\s+-\s+|[,;–—]|$)", re.IGNORECASE,
)
_LOCATION_SUFFIX = re.compile(r"\s+ponto\b", re.IGNORECASE)
_UNCONFIRMED = re.compile(
    r"\b(?:não|poss[ií]vel|possibilidade|imin[eê]ncia|risco|previs[aã]o|suspeita|pode|podem|deve|provável|"
    r"descartad[oa]|cancelad[oa]|anulad[oa]|negad[oa]|sem registro)\b",
    re.IGNORECASE,
)

_RETRACTION = re.compile(r"\b(?:errata|correção|corrigid[oa]|retificação|desconsiderar|sem efeito)\b", re.IGNORECASE)
_FORECAST_HEADING = re.compile(r"^(?:previs[aã]o|tend[eê]ncia|prognóstico|risco)\b.{0,120}:$", re.IGNORECASE)
_PRIOR_DAY = re.compile(r"\b(?:ontem|anteontem|dia anterior|dia passado)\b", re.IGNORECASE)
_WEEKDAY_REF = re.compile(rf"\b({'|'.join(_WEEKDAYS)})\b(?: +\(([0-9]{{1,2}})\))?", re.IGNORECASE)
_DAY_REF = re.compile(r"\bdia +([0-9]{1,2})\b", re.IGNORECASE)
_HIDDEN_STYLE = re.compile(r"(?:display:none|visibility:(?:hidden|collapse)|opacity:0(?:[;!]|$))", re.IGNORECASE)


class BulletinHeld(ValueError):
    """The bulletin cannot establish a fresh, scoped event."""


@dataclass(frozen=True)
class FloodBulletin:
    article_id: int
    issued_at: datetime
    observed_through: datetime
    citywide_mm: Decimal
    monthly_normal_mm: Decimal
    confirmed_waterways: tuple[str, ...]
    article_sha256: str

    @property
    def source_url(self) -> str:
        return f"{ARTICLE_URL}{self.article_id}"

    @property
    def usual_month_percent(self) -> int:
        return round(100 * self.citywide_mm / self.monthly_normal_mm)


def _directly_hidden(attrs: dict[str, str | None]) -> bool:
    style = "".join((attrs.get("style") or "").split())
    classes = set((attrs.get("class") or "").casefold().split())
    return ("hidden" in attrs or (attrs.get("aria-hidden") or "").casefold() == "true"
            or bool(_HIDDEN_STYLE.search(style))
            or not classes.isdisjoint({"hidden", "d-none", "visually-hidden", "sr-only"}))


class _ArticleMarkers(HTMLParser):
    """Ignore article-looking markup in comments, scripts and templates."""

    def __init__(self) -> None:
        super().__init__()
        self.markers: list[str] = []
        self._hidden: list[str] = []
        self._divs: list[tuple[str | None, bool]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"template", "noscript"}:
            self._hidden.append(tag)
        if not self._hidden and tag == "div":
            values = dict(attrs)
            name = values.get("class")
            parent, hidden_parent = self._divs[-1] if self._divs else (None, False)
            hidden = hidden_parent or _directly_hidden(values)
            if name == "barra-compartilhamento" and parent != "noticia":
                raise BulletinHeld("cge_unrecognized_article")
            if not hidden and name in {"noticia", "barra-compartilhamento"}:
                self.markers.append(self.get_starttag_text() or "")
            self._divs.append((name, hidden))

    def handle_endtag(self, tag: str) -> None:
        if self._hidden and tag == self._hidden[-1]:
            self._hidden.pop()
        elif not self._hidden and tag == "div" and self._divs:
            self._divs.pop()


class _Paragraphs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[str] = []
        self._text: list[str] = []

    def _finish_block(self) -> None:
        text = " ".join("".join(self._text).split())
        if text:
            self.blocks.append(text)
        self._text.clear()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "iframe", "noscript", "template", "div"} or _directly_hidden(dict(attrs)):
            raise BulletinHeld("cge_unexpected_article_markup")
        if tag in {"br", "p", "li"}:
            self._finish_block()

    def handle_endtag(self, tag: str) -> None:
        if tag in {"p", "li"}:
            self._finish_block()

    def handle_data(self, data: str) -> None:
        self._text.append(data)

    def close(self) -> None:
        super().close()
        self._finish_block()


def _parse_latest_card(
    body: bytes, local_day: date, now: datetime,
) -> tuple[int, datetime, str, list[str]]:
    if not 0 < len(body) <= MAX_BYTES:
        raise BulletinHeld("cge_read_limit")
    try:
        document = body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BulletinHeld("cge_invalid_text") from exc
    cards = document.split(_CARD)[1:]
    if not 0 < len(cards) <= MAX_CARDS:
        raise BulletinHeld("cge_unrecognized_day_index")
    boundary = _ArticleMarkers()
    boundary.feed(document)
    boundary.close()
    if document.count(_END) != len(cards) or boundary.markers != [_CARD, _END] * len(cards):
        raise BulletinHeld("cge_unrecognized_day_index")
    articles: dict[int, tuple[datetime, str, str]] = {}
    for card in cards:
        header = _HEADER.match(card)
        content_end = card.find(_END)
        if header is None or content_end <= header.end():
            raise BulletinHeld("cge_unrecognized_article")
        article_id = int(header["id"])
        if article_id in articles:
            raise BulletinHeld("cge_duplicate_article")
        try:
            local_issue = datetime.strptime(f'{header["date"]} {header["time"]}', "%d/%m/%Y %H:%M")
        except ValueError as exc:
            raise BulletinHeld("cge_invalid_issue") from exc
        issued_at = local_issue.replace(tzinfo=LOCAL_TZ)
        if (issued_at.date() != local_day or issued_at > now
                or header["weekday"].casefold() != _WEEKDAYS[issued_at.weekday()]):
            raise BulletinHeld("cge_invalid_issue")
        title = " ".join(unescape(header["title"]).split())
        articles[article_id] = issued_at, title, card[header.end():content_end]

    article_id, (issued_at, title, html) = max(articles.items(), key=lambda item: item[1][0])
    if sum(at == issued_at for at, _, _ in articles.values()) != 1:
        raise BulletinHeld("cge_conflicting_latest_articles")
    paragraphs = _Paragraphs()
    paragraphs.feed(html)
    paragraphs.close()
    return article_id, issued_at, title, paragraphs.blocks


def _confirmed_waterways(blocks: list[str]) -> tuple[str, ...]:
    names: dict[str, str] = {}
    for block in blocks:
        match = _OVERFLOW.match(block)
        if match is None or _UNCONFIRMED.search(block):
            continue
        name = _LOCATION_SUFFIX.split(match["name"].strip(), maxsplit=1)[0]
        if 1 <= len(name) <= 60 and all(c.isalpha() or c in " '-" for c in name):
            names.setdefault(name.casefold(), f'{match["kind"].capitalize()} {name}')

    # Treat a named denial or forecast for the same waterway as ambiguous.
    if any(
        _UNCONFIRMED.search(block)
        and re.search(rf"\b(?:rio|córrego) {re.escape(name)}\b", block, re.IGNORECASE)
        for name in names
        for block in blocks
    ):
        raise BulletinHeld("cge_conflicting_overflow")
    return tuple(names[key] for key in sorted(names))


def _observation_blocks(blocks: list[str], local_day: date) -> list[str]:
    if any(_PRIOR_DAY.search(block) for block in blocks):
        raise BulletinHeld("cge_observation_date_changed")
    section_end = next((index for index, block in enumerate(blocks) if _FORECAST_HEADING.match(block)), len(blocks))
    observed = blocks[:section_end]
    for block in observed:
        if any(
            weekday.casefold() != _WEEKDAYS[local_day.weekday()] or day and int(day) != local_day.day
            for weekday, day in _WEEKDAY_REF.findall(block)
        ) or any(int(day) != local_day.day for day in _DAY_REF.findall(block)):
            raise BulletinHeld("cge_observation_date_changed")
    return observed


def parse_latest_bulletin(body: bytes, *, local_day: date, now: datetime) -> FloodBulletin:
    """Qualify the newest issue only. A newer refusal cannot revive an older report."""
    if now.utcoffset() is None:
        raise BulletinHeld("cge_invalid_clock")
    article_id, issued_at, title, blocks = _parse_latest_card(body, local_day, now)
    if any(_RETRACTION.search(text) for text in (title, *blocks)):
        raise BulletinHeld("cge_correction_requires_review")
    observed = _observation_blocks(blocks, local_day)
    passages = [(index, match) for index, block in enumerate(observed) if (match := _RAIN.fullmatch(block))]
    date_checks = [(index, match) for index, block in enumerate(observed) if (match := _REGION_DAY.match(block))]
    if len(passages) != 1 or len(date_checks) != 1 or passages[0][0] + 1 != date_checks[0][0]:
        raise BulletinHeld("cge_missing_scoped_observation")
    rain, stamp = passages[0][1], date_checks[0][1]
    if (rain["month"].casefold() != _MONTHS[local_day.month - 1]
            or stamp["weekday"].casefold() != _WEEKDAYS[local_day.weekday()]
            or int(stamp["day"]) != local_day.day):
        raise BulletinHeld("cge_observation_date_changed")
    try:
        cutoff = datetime.combine(local_day, time(int(rain["hour"]), tzinfo=LOCAL_TZ))
    except ValueError as exc:
        raise BulletinHeld("cge_invalid_cutoff") from exc
    if cutoff > issued_at or now - cutoff > MAX_AGE:
        raise BulletinHeld("cge_observation_stale_or_future")
    citywide, monthly_total, normal, stated_percent = (
        Decimal(rain[key].replace(",", ".")) for key in ("rain", "month_total", "normal", "percent")
    )
    signed_percent = stated_percent if rain["direction"].casefold() == "acima" else -stated_percent
    if (normal <= 0 or monthly_total < citywide
            or abs(100 * (monthly_total - normal) / normal - signed_percent) > Decimal("0.15")):
        raise BulletinHeld("cge_inconsistent_comparison")
    waterways = _confirmed_waterways(observed)
    if not 2 <= len(waterways) <= MAX_WATERWAYS or 3 * citywide < normal:
        raise BulletinHeld("cge_below_editorial_gate")
    # Hash the edition, including the exact parsed article paragraphs, rather
    # than variable navigation and sharing controls surrounding the article.
    identity = json.dumps([article_id, issued_at.isoformat(), title, blocks], ensure_ascii=False, separators=(",", ":"))
    return FloodBulletin(article_id, issued_at, cutoff, citywide, normal, waterways,
                         sha256(identity.encode("utf-8")).hexdigest())


_READ_FAILURES = {2: "cge_unexpected_source_response", 3: "cge_read_limit", 4: "cge_source_unavailable"}


def _request_url(selector: str) -> str:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", selector):
        return f"{DAY_INDEX_URL}?data={selector}"
    if re.fullmatch(r"[1-9][0-9]{0,7}", selector):
        return f"{ARTICLE_URL}{selector}"
    raise BulletinHeld("cge_unexpected_source_response")


def _check_response(response: requests.Response, *_args, **_kwargs) -> requests.Response:
    # Requests can read a redirect body even with allow_redirects=False.
    media_type = response.headers.get("Content-Type", "").split(";")[0].strip().casefold()
    encoding = response.headers.get("Content-Encoding", "identity").casefold()
    if response.status_code != 200 or media_type != "text/html" or encoding != "identity":
        response.close()
        raise BulletinHeld("cge_unexpected_source_response")
    length = response.headers.get("Content-Length")
    if length is not None and (not re.fullmatch(r"[0-9]{1,9}", length) or int(length) > MAX_BYTES):
        response.close()
        raise BulletinHeld("cge_read_limit")
    return response


def _request_inprocess(selector: str, timeout: float) -> bytes:
    url = _request_url(selector)
    try:
        with requests.Session() as session:
            session.trust_env = False
            with session.get(url, headers={"Accept": "text/html", "Accept-Encoding": "identity",
                                          "User-Agent": "(theheat-bot, contact@theheat.app)"},
                             timeout=timeout, allow_redirects=False, stream=True,
                             hooks={"response": _check_response}) as response:
                body = response.raw.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise BulletinHeld("cge_read_limit")
                length = response.headers.get("Content-Length")
                if not body or length is not None and len(body) != int(length):
                    raise BulletinHeld("cge_unexpected_source_response")
                return body
    except requests.RequestException as exc:
        raise BulletinHeld("cge_source_unavailable") from exc


def _read_child() -> int:
    try:
        sys.stdout.buffer.write(_request_inprocess(sys.argv[2], READ_SECONDS))
    except BulletinHeld as exc:
        return next((status for status, reason in _READ_FAILURES.items() if reason == str(exc)), 4)
    except (OSError, ValueError, IndexError):
        return 4
    return 0


def _request_page(selector: str, remaining: float) -> bytes:
    """The owned read process bounds DNS, TLS and slow bodies together."""
    root = str(Path(__file__).resolve().parents[2])
    command = [
        sys.executable, "-I", "-c",
        "import sys;sys.path.insert(0,sys.argv[1]);from src.data.cge_flood_bulletin import _read_child;sys.exit(_read_child())",
        root, selector,
    ]
    clean_env = {"PATH": os.defpath, "LANG": "C", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1",
                 "PYTHON_DOTENV_DISABLED": "1"}
    try:
        child = subprocess.run(command, env=clean_env, cwd=root, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=remaining, check=False)
    except subprocess.TimeoutExpired:
        raise BulletinHeld("cge_read_limit") from None
    except OSError:
        raise BulletinHeld("cge_source_unavailable") from None
    if child.returncode:
        raise BulletinHeld(_READ_FAILURES.get(child.returncode, "cge_source_unavailable"))
    return child.stdout


def _fetch_page(selector: str, *, deadline: float) -> bytes:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise BulletinHeld("cge_read_limit")
    _request_url(selector)
    consume("source_http_get")
    body = _request_page(selector, remaining)
    if not 0 < len(body) <= MAX_BYTES or monotonic() > deadline:
        raise BulletinHeld("cge_read_limit")
    return body


def fetch_completed_bulletin(now: Callable[[], datetime], *, local_day: date | None = None) -> FloodBulletin:
    """Verify the latest report for one completed local day across two fixed-host reads."""
    before = now()
    if before.utcoffset() is None:
        raise BulletinHeld("cge_invalid_clock")
    today = before.astimezone(LOCAL_TZ).date()
    day = local_day if local_day is not None else today - timedelta(days=1)
    if not 1 <= (today - day).days <= 2:
        raise BulletinHeld("cge_observation_stale_or_future")
    deadline = monotonic() + READ_SECONDS
    index = _fetch_page(day.isoformat(), deadline=deadline)
    picked = parse_latest_bulletin(index, local_day=day, now=before)
    detail = _fetch_page(str(picked.article_id), deadline=deadline)
    after = now()
    if after.utcoffset() is None or after < before:
        raise BulletinHeld("cge_invalid_clock")
    current = parse_latest_bulletin(detail, local_day=day, now=after)
    if current != picked:
        raise BulletinHeld("cge_source_changed")
    return current
