"""Bounded public HTTPS reads for official weather bulletin feeds."""

from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic

import requests

from src.two_bot.call_inventory import consume

_CGE = re.compile(r"https://www4\.cgesp\.org/v3/noticias\.jsp\?(?:data=[0-9]{4}-[0-9]{2}-[0-9]{2}|id=[1-9][0-9]{0,7})")
GDACS_API = "https://www.gdacs.org/gdacsapi/api"
GWIS_SEARCH = f"{GDACS_API}/events/geteventlist/SEARCH"
_GWIS_DETAIL = re.compile(re.escape(GDACS_API) + r"/events/geteventdata\?eventtype=WF&eventid=[1-9][0-9]{0,9}")
_GWIS_MAP = re.compile(re.escape(GDACS_API) + r"/polygons/getgeometry\?eventtype=WF&eventid=[1-9][0-9]{0,9}&episodeid=[1-9][0-9]{0,9}")
_GWIS_FILTER = {"eventlist": "WF", "alertlevel": "red;orange;green", "pagesize": "30"}
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
NWS_PRODUCTS = "https://api.weather.gov/products"
NWS_ALERT_ARCHIVE = "https://api.weather.gov/alerts"
SPC_REPORTS = "https://www.spc.noaa.gov/climo/reports"
_SPC_DAILY_REPORTS = re.compile(re.escape(SPC_REPORTS) + r"/[0-9]{6}_rpts_filtered\.csv")
NWS_SEATTLE_DAILY_INDEX = f"{NWS_PRODUCTS}/types/CLI/locations/SEA"
_NWS_PRODUCT = re.compile(re.escape(NWS_PRODUCTS) + r"/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
_UTC_MINUTE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00Z")
ECCC_SUMMARY_URL = "https://weather.gc.ca/warnings/weathersummaries_e.html"
_GEOMET = "https://api.weather.gc.ca/collections/bulletins-realtime/items"
_DATAMART = re.compile(
    r"https://dd\.weather\.gc\.ca/[0-9]{8}/WXO-DD/bulletins/alphanumeric/[0-9]{8}/AW/CWHX/"
    r"[0-9]{2}/AWCN(?:14|16)_CWHX_[0-9]{6}___[0-9]{1,8}"
)
_ECCC_ARCHIVE_FILTERS = (
    "properties.ttaaii = 'AWCN14' AND properties.issuer_code = 'CWHX'",
    "properties.ttaaii = 'AWCN16' AND properties.issuer_code = 'CWHX'",
)
ARPAE_API = "https://simc.arpae.it/meteozen/rt_data"
ARPAE_RIVER_VARIABLE = "254,0,0/1,-,-,-/B13215"
ARPAE_RENO_STATION = "-/1162513,4467307/simnbo"
ARPAE_VARIABLES = f"{ARPAE_API}/variables"
ARPAE_RIVER_SENSORS = f"{ARPAE_API}/sensors/{ARPAE_RIVER_VARIABLE}"
ARPAE_RENO_SERIES = f"{ARPAE_API}/timeseries/{ARPAE_RENO_STATION}/{ARPAE_RIVER_VARIABLE}"
_ARPAE_WINDOW = re.compile(re.escape(ARPAE_RENO_SERIES) + rf"/({_ISO_DATE.pattern})/({_ISO_DATE.pattern})")
MATO_GROSSO_HOST = "https://agenciadenoticias.ms.gov.br"
MATO_GROSSO_FEED = f"{MATO_GROSSO_HOST}/feed/"
MATO_GROSSO_ARTICLE = re.compile(re.escape(MATO_GROSSO_HOST) + r"/[a-z0-9]+(?:-[a-z0-9]+){1,35}/")
SANEWS_HOST = "https://www.sanews.gov.za"
SANEWS_FEED = f"{SANEWS_HOST}/south-africa-news-stories.xml"
SANEWS_INDEX = f"{SANEWS_HOST}/south-africa"
SANEWS_ARTICLE = re.compile(re.escape(SANEWS_INDEX) + r"/[a-z0-9]+(?:-[a-z0-9]+){0,32}")
_READ_FAILURES = {2: "response", 3: "limit", 4: "unavailable"}
_MAX_BYTES = 160 * 1024
JTWC_ACTIVE_FEED = "https://www.metoc.navy.mil/jtwc/rss/jtwc.rss?layout=enhanced"
JTWC_SOUTHERN_WARNING = re.compile(r"https://www\.metoc\.navy\.mil/jtwc/products/sh[0-9]{4}web\.txt")
JMA_SNOW_BASE = "https://www.data.jma.go.jp/stats/data/mdrr/snc_rct/alltable"
JMA_STATION_CATALOG = "https://www.jma.go.jp/bosai/amedas/const/amedastable.json"
_JMA_SNOW_DAILY = re.compile(re.escape(JMA_SNOW_BASE) + r"/snd(?:24|72)h[0-9]{4}\.csv")


WIS2_BUCKET = "https://wis2globalcache.s3.us-east-1.amazonaws.com/"
WIS2_FRENCH_PREFIX = "data/fr-meteofrance/data/core/weather/surface-based-observations/synop/WIGOS_0-20000-0-"
_WIS2_FRENCH_KEY = re.escape(WIS2_FRENCH_PREFIX) + r"(?:07100|07203|07314|07503|07600)_[0-9]{8}T[0-9]{2}0000"
_WIS2_FRENCH_LIST = re.compile(_WIS2_FRENCH_KEY)
_WIS2_FRENCH_BUFR = re.compile(re.escape(WIS2_BUCKET) + _WIS2_FRENCH_KEY + r"\.bufr4")


class BulletinReadError(ValueError):
    """A fixed public read refused before returning qualified bytes."""


def _gwis_read(url: str, params: dict[str, str] | None) -> bool:
    if params is None:
        return bool(_GWIS_DETAIL.fullmatch(url) or _GWIS_MAP.fullmatch(url))
    if url != GWIS_SEARCH or set(params) != {*_GWIS_FILTER, "fromdate", "todate"}:
        return False
    if any(params.get(key) != expected for key, expected in _GWIS_FILTER.items()):
        return False
    start, end = params["fromdate"], params["todate"]
    if not (isinstance(start, str) and isinstance(end, str)
            and _ISO_DATE.fullmatch(start) and _ISO_DATE.fullmatch(end)):
        return False
    try:
        return (date.fromisoformat(end) - date.fromisoformat(start)).days == 4
    except ValueError:
        return False


def _validate(url: str, media_type: str, limit: int, params: dict[str, str] | None) -> None:
    if (params is None and media_type == "text/csv" and 0 < limit <= 128 * 1024
            and _SPC_DAILY_REPORTS.fullmatch(url)):
        return
    if (url == NWS_ALERT_ARCHIVE and media_type == "application/geo+json"
            and 0 < limit <= 256 * 1024 and isinstance(params, dict)
            and set(params) - {"cursor"} == {"status", "event", "area", "start", "end", "limit"}
            and (params["status"], params["event"], params["limit"]) == ("actual", "Tornado Warning", "40")
            and re.fullmatch(r"[A-Z]{2}", params["area"])
            and all(_UTC_MINUTE.fullmatch(params[key]) for key in ("start", "end"))
            and ("cursor" not in params or re.fullmatch(r"[A-Za-z0-9_+/=-]{1,512}", params["cursor"]))):
        try:
            if timedelta() < datetime.fromisoformat(params["end"]) - datetime.fromisoformat(params["start"]) <= timedelta(hours=2):
                return
        except ValueError:
            pass
    if params is None and (
        (media_type == "application/rss+xml" and url == JTWC_ACTIVE_FEED and 0 < limit <= 96 * 1024)
        or (media_type == "text/plain" and JTWC_SOUTHERN_WARNING.fullmatch(url) and 0 < limit <= 8192)
    ):
        return
    if params is None and (
        (media_type == "application/rss+xml" and url == MATO_GROSSO_FEED and 0 < limit <= 160 * 1024)
        or (media_type == "text/html" and len(url) <= 255 and MATO_GROSSO_ARTICLE.fullmatch(url)
            and 0 < limit <= 768 * 1024)
    ):
        return
    if params is None and (
        (media_type == "text/csv" and _JMA_SNOW_DAILY.fullmatch(url) and 0 < limit <= 80 * 1024)
        or (media_type == "application/json" and url == JMA_STATION_CATALOG and 0 < limit <= 240 * 1024)
    ):
        return
    if (url == WIS2_BUCKET and media_type == "application/xml" and 0 < limit <= 8192
            and isinstance(params, dict) and set(params) == {"list-type", "prefix", "max-keys"}
            and params["list-type"] == "2" and params["max-keys"] == "3"
            and isinstance(params["prefix"], str) and _WIS2_FRENCH_LIST.fullmatch(params["prefix"])):
        return
    if (media_type == "application/octet-stream" and 0 < limit <= 2048 and _WIS2_FRENCH_BUFR.fullmatch(url)
            and isinstance(params, dict) and set(params) == {"etag"}
            and isinstance(params["etag"], str) and re.fullmatch(r'"[0-9a-f]{32}"', params["etag"])):
        return
    if media_type == "application/json" and params is None:
        if ((url == ARPAE_VARIABLES and 0 < limit <= 48 * 1024)
                or (url == ARPAE_RIVER_SENSORS and 0 < limit <= 384 * 1024)):
            return
        window = _ARPAE_WINDOW.fullmatch(url)
        if window and 0 < limit <= 32 * 1024:
            try:
                if (date.fromisoformat(window[2]) - date.fromisoformat(window[1])).days == 4:
                    return
            except ValueError:
                pass
    if not 0 < limit <= _MAX_BYTES:
        raise BulletinReadError("limit")
    if params is None and (
        (url == SANEWS_FEED and media_type == "application/rss+xml" and limit <= 100_000)
        or (media_type == "text/html" and url in {SANEWS_INDEX, f"{SANEWS_INDEX}?page=1", f"{SANEWS_INDEX}?page=2"}
            and limit <= 80_000)
        or (media_type == "text/html" and len(url) <= 240 and SANEWS_ARTICLE.fullmatch(url)
            and limit <= 96_000)
    ):
        return
    if (media_type == "application/ld+json" and params is None
            and (url == NWS_SEATTLE_DAILY_INDEX or _NWS_PRODUCT.fullmatch(url))):
        return
    if (media_type == "text/html" and params is None and (url == ECCC_SUMMARY_URL or _CGE.fullmatch(url))
            or media_type == "text/plain" and params is None and _DATAMART.fullmatch(url)):
        return
    if (url == _GEOMET and media_type == "application/geo+json" and isinstance(params, dict)
            and set(params) == {"f", "datetime", "limit", "filter"} and params["f"] == "json"
            and params["filter"] in _ECCC_ARCHIVE_FILTERS
            and params["limit"] == "8" and re.fullmatch(r"[0-9TZ:/-]{41}", params["datetime"])):
        return
    if media_type == "application/geo+json":
        if _gwis_read(url, params):
            return
        if params is None and _NWS_PRODUCT.fullmatch(url):
            return
        if (url == NWS_PRODUCTS and isinstance(params, dict)
                and set(params) == {"type", "location", "limit", "start", "end"}
                and (params["type"], params["location"], params["limit"]) == ("PNS", "TBW", "4")
                and all(isinstance(params[key], str) and _UTC_MINUTE.fullmatch(params[key]) for key in ("start", "end"))):
            return
    raise BulletinReadError("response")


def _request_inprocess(url: str, timeout: float, *, media_type: str, limit: int,
                       params: dict[str, str] | None) -> bytes:
    _validate(url, media_type, limit, params)
    types = {media_type}
    headers = {"Accept": media_type, "Accept-Encoding": "identity", "User-Agent": "(theheat-bot, contact@theheat.app)"}
    etag = None
    if media_type == "application/octet-stream" and params is not None:
        types.add("binary/octet-stream")
        etag = headers["If-Match"] = params["etag"]
        params = None
    if media_type == "application/geo+json":
        types.add("application/json")
    if media_type == "text/plain":
        # Datamart omits this header on its fixed archive paths. The
        # downstream ASCII bulletin parser still verifies the exact product.
        types.add("")

    def check_headers(response: requests.Response, *_args, **_kwargs) -> requests.Response:
        # Requests may consume a redirect body to prepare response.next even
        # with redirects disabled. Refuse the status in the response hook.
        received = response.headers.get("Content-Type", "").split(";")[0].strip().casefold()
        encoding = response.headers.get("Content-Encoding", "identity").casefold()
        if (response.status_code != 200 or received not in types or encoding != "identity"
                or etag is not None and response.headers.get("ETag") != etag):
            response.close()
            raise BulletinReadError("response")
        length = response.headers.get("Content-Length")
        if length is not None and (not re.fullmatch(r"[0-9]{1,9}", length) or int(length) > limit):
            response.close()
            raise BulletinReadError("limit")
        return response

    try:
        with requests.Session() as session:
            session.trust_env = False
            with session.get(url, params=params, headers=headers, timeout=timeout, allow_redirects=False,
                             stream=True, hooks={"response": check_headers}) as response:
                body = response.raw.read(limit + 1)
                if len(body) > limit:
                    raise BulletinReadError("limit")
                length = response.headers.get("Content-Length")
                if not body or length is not None and len(body) != int(length):
                    raise BulletinReadError("response")
                return body
    except requests.RequestException as exc:
        raise BulletinReadError("unavailable") from exc


def _read_child() -> int:
    try:
        url, timeout, media_type, limit, params = json.loads(sys.argv[2])
        body = _request_inprocess(url, timeout, media_type=media_type, limit=limit, params=params)
        sys.stdout.buffer.write(body)
    except BulletinReadError as exc:
        return next((status for status, reason in _READ_FAILURES.items() if reason == str(exc)), 4)
    except (OSError, ValueError, IndexError, TypeError):
        return 4
    return 0


def _request_page(url: str, timeout: float, *, media_type: str, limit: int,
                  params: dict[str, str] | None) -> bytes:
    """The owned process bounds time spent on DNS, TLS, headers and bodies."""
    root = str(Path(__file__).resolve().parents[2])
    request = json.dumps([url, timeout, media_type, limit, params], allow_nan=False)
    command = [
        sys.executable, "-I", "-c",
        "import sys;sys.path.insert(0,sys.argv[1]);from src.data._bulletin_http import _read_child;sys.exit(_read_child())",
        root, request,
    ]
    clean_env = {"PATH": os.defpath, "LANG": "C", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1",
                 "PYTHON_DOTENV_DISABLED": "1"}
    try:
        child = subprocess.run(command, env=clean_env, cwd=root, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise BulletinReadError("limit") from None
    except OSError:
        raise BulletinReadError("unavailable") from None
    if child.returncode:
        raise BulletinReadError(_READ_FAILURES.get(child.returncode, "unavailable"))
    return child.stdout


def fetch_page(url: str, *, deadline: float, media_type: str, limit: int,
               params: dict[str, str] | None = None) -> bytes:
    """Use one source call from the caller's shared deadline."""
    _validate(url, media_type, limit, params)
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise BulletinReadError("limit")
    consume("source_http_get", join=False)
    body = _request_page(url, remaining, media_type=media_type, limit=limit, params=params)
    if not 0 < len(body) <= limit or monotonic() > deadline:
        raise BulletinReadError("limit")
    return body
