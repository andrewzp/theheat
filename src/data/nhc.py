"""National Hurricane Center active tropical-cyclone advisories."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
import hashlib
from html.parser import HTMLParser
import json
import re
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

import requests

from src.data._freshness import assert_freshness, newest_freshness_date
from src.data._http import fetch_with_retry
from src.data.cyclone_wind import (
    CycloneWindAnalysis,
    capture_wind_analysis,
    resolve_analysis_time,
    wind_instant,
)
from src.data.cyclones import (
    BasinRecordEvent,
    CycloneAdvisory,
    ForecastPoint,
    LandfallEvent,
    RapidIntensificationEvent,
    TierCrossingEvent,
    detect_basin_records,
    detect_landfalls,
    detect_rapid_intensification,
    detect_tier_crossings,
    parse_coordinate,
    parse_int,
    parse_nhc_forecast_advisory,
)
from src.data.source_status import SourceFetchError, assert_response_schema

NHC_CURRENT_STORMS_URL = "https://www.nhc.noaa.gov/CurrentStorms.json"
NHC_BASE_URL = "https://www.nhc.noaa.gov/"


_TCM_ID = re.compile(
    r"^[^\n]*\bFORECAST/ADVISORY NUMBER[ \t]+([0-9]{1,4}[A-Z]?)\b[^\n]*\r?\n"
    r"NWS (?:NATIONAL HURRICANE CENTER MIAMI FL|CENTRAL PACIFIC HURRICANE CENTER HONOLULU HI)"
    r"[ \t]+((?:AL|EP|CP)[0-9]{6})[ \t]*\r?\n([0-9]{4} UTC [A-Z]{3} [A-Z]{3} [0-9]{1,2} [0-9]{4})[ \t]*\r?$",
    re.MULTILINE,
)
_TCM_CURRENT_POSITION = re.compile(
    r"^[ \t]*[A-Z][A-Z -]* CENTER LOCATED NEAR [0-9.]+[NS][ \t]+[0-9.]+[EW]"
    r"[ \t]+AT ([0-9]{2}/[0-9]{4}Z)[ \t]*\r?$",
    re.MULTILINE,
)
_TCM_CURRENT_WIND = re.compile(
    r"^[ \t]*MAX SUSTAINED WINDS[ \t]+([0-9]{1,3}) KT WITH GUSTS TO[ \t]+[0-9]{1,3} KT\.[ \t]*\r?$",
    re.MULTILINE,
)
_TCM_FORECAST = re.compile(r"^[ \t]*FORECAST VALID[ \t]", re.MULTILINE)


def _tcm_wind_analysis(advisory: CycloneAdvisory, text: str, url: str,
                       forecast: dict) -> CycloneWindAnalysis | None:
    """Read only the present TCM block when the storm, version and value match."""
    forecast_start = _TCM_FORECAST.search(text)
    if forecast_start is None:
        return None
    current = text[:forecast_start.start()]
    identities = _TCM_ID.findall(current)
    times = _TCM_CURRENT_POSITION.findall(current)
    winds = _TCM_CURRENT_WIND.findall(current)
    if len(identities) != 1 or len(times) != 1 or len(winds) != 1:
        return None
    number, storm_id, issue_text = identities[0]
    if (storm_id != advisory.storm_id.upper() or number.lstrip("0") != advisory.advisory_number.lstrip("0").upper()
            or _advisory_number(forecast.get("advNum"), allow_integer=True).lstrip("0") != number.lstrip("0")
            or int(winds[0]) != advisory.wind_kt):
        return None
    try:
        issue = datetime.strptime(issue_text, "%H%M UTC %a %b %d %Y").replace(tzinfo=UTC)
    except ValueError:
        return None
    if issue != wind_instant(advisory.issued_at) or issue != wind_instant(_issue_time(forecast.get("issuance"))):
        return None
    analyzed = resolve_analysis_time(times[0], issue)
    if analyzed is None:
        return None
    return capture_wind_analysis(advisory, analyzed=analyzed, url=url, analysis_text=current)


def fetch_active_cyclones(*, strict: bool = False, retention_observer=None) -> list[CycloneAdvisory]:
    """Fetch active NHC Atlantic and East Pacific storm advisories."""

    fetched_advisories: list[CycloneAdvisory] = []
    try:
        response = fetch_with_retry(
            NHC_CURRENT_STORMS_URL,
            headers={
                "User-Agent": "(theheat-bot, contact@theheat.app)",
                "Accept": "application/json",
            },
            timeout=30,
        )
        payload = response.json()
        assert_response_schema(payload, ("activeStorms",), "NHC CurrentStorms")

        advisories = []
        for raw in payload.get("activeStorms") or []:
            if not isinstance(raw, dict):
                continue
            advisory = (_parse_active_storm(raw) if retention_observer is None else
                        _parse_active_storm(raw, retention_observer=retention_observer))
            if advisory is not None:
                advisories.append(advisory)
        fetched_advisories = advisories
    except (requests.RequestException, ValueError, KeyError, TypeError, SourceFetchError) as exc:
        if strict:
            raise SourceFetchError(f"NHC fetch failed: {exc}") from exc
        return []
    if fetched_advisories and (
        newest_date := newest_freshness_date([advisory.issued_at for advisory in fetched_advisories])
    ):
        assert_freshness(newest_date, "nhc", max_age_days=2)
    return fetched_advisories


def _parse_active_storm(raw: dict[str, Any], *, retention_observer=None) -> CycloneAdvisory | None:
    storm_id = str(_first_present(
        raw,
        "id",
        "stormId",
        "storm_id",
        "stormKey",
        "binNumber",
        default="",
    ) or "").strip()
    name = str(_first_present(raw, "name", "stormName", "storm_name", default="") or "").strip()
    if not storm_id and not name:
        return None

    wind = parse_int(_first_present(
        raw,
        "intensity",
        "wind",
        "wind_kt",
        "maxWind",
        "max_wind_kt",
        "maxSustainedWind",
        "max_sustained_wind_kt",
    ))
    if wind is None:
        return None

    pressure = parse_int(_first_present(
        raw,
        "pressure",
        "pressure_mb",
        "minPressure",
        "centralPressure",
        "central_pressure_mb",
    ))
    lat = parse_coordinate(_first_present(raw, "latitudeNumeric", "lat", "latitude"))
    lon = parse_coordinate(_first_present(raw, "longitudeNumeric", "lon", "longitude"))
    basin = str(_first_present(raw, "basin", "region", default=_basin_from_storm_id(storm_id)) or "")
    public_value = _first_present(
        raw,
        "publicAdvisory",
        "publicAdvisoryUrl",
        "public_advisory",
        "public_advisory_url",
        "advisoryUrl",
        default=None,
    )
    public = public_value if isinstance(public_value, dict) else {}
    public_advisory_url = _normalize_url(public.get("url") if public else public_value)
    # CurrentStorms identifies the public product inside its own object. Do not
    # stringify that object, or borrow a forecast product's number/update time.
    advisory_number = _advisory_number(public.get("advNum")) or next((
        value for key in ("advisoryNumber", "advisory_number", "advNum", "number")
        if (value := _advisory_number(raw.get(key), allow_integer=True))
    ), "")
    # Storm measurements retain their issue time even when the public product
    # differs. Its issuance is only a fallback; fileUpdateTime is never validity.
    issued_at = next((
        value for key in ("lastUpdate", "last_update", "advisoryTime", "issued_at", "pubDate")
        if (value := _issue_time(raw.get(key)))
    ), "") or _issue_time(public.get("issuance"))
    # A source row without an issue instant cannot support a current event.
    # In particular, do not let downstream date-only fallbacks make it fresh.
    if not issued_at:
        return None
    advisory_text = _fetch_advisory_text(public_advisory_url)

    # Land-threat leg (#375): the Forecast/Advisory (TCM) product carries the
    # official forecast track. Key verified against NHC_JSON_Sample.json:
    # forecastAdvisory -> {advNum, issuance, fileUpdateTime, url}. A missing
    # key, non-dict shape, or failed fetch all degrade to no forecast points —
    # the storm still parses; the land-threat signal simply cannot fire.
    forecast_points: tuple[ForecastPoint, ...] = ()
    tcm_obj = raw.get("forecastAdvisory")
    tcm_url = ""
    tcm_text = ""
    acquisition: dict = {}
    if isinstance(tcm_obj, dict):
        tcm_url = _normalize_url(tcm_obj.get("url"))
        tcm_text = (_fetch_advisory_text(tcm_url) if retention_observer is None else
                    _fetch_advisory_text(tcm_url, acquisition=acquisition))
        if tcm_text:
            forecast_points = parse_nhc_forecast_advisory(tcm_text)

    advisory = CycloneAdvisory(
        source="nhc",
        storm_id=storm_id or name,
        storm_name=name or storm_id,
        basin=basin or _basin_from_storm_id(storm_id),
        advisory_number=advisory_number,
        issued_at=issued_at,
        wind_kt=wind,
        pressure_mb=pressure,
        lat=lat,
        lon=lon,
        classification=str(_first_present(raw, "classification", "status", default="") or ""),
        public_advisory_url=public_advisory_url,
        advisory_text=advisory_text,
        forecast_points=forecast_points,
    )

    if isinstance(tcm_obj, dict) and tcm_text:
        analysis = _tcm_wind_analysis(advisory, tcm_text, tcm_url, tcm_obj)
        if analysis is not None:
            advisory = replace(advisory, wind_analysis=analysis)

    if retention_observer is not None:
        # Canonical parsed JSON row, not raw wire bytes. Do not infer product
        # issuance/number/completeness from the current storm or truncated text.
        from dataclasses import asdict
        def digest(value):
            return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                allow_nan=False, separators=(",", ":")).encode()).hexdigest()
        forecast = tcm_obj if isinstance(tcm_obj, dict) else {}
        retention_observer(advisory, {
            "source_row_sha256": digest(raw),
            "forecast_product_url": tcm_url or None,
            "forecast_issued_at_original": _issue_time(forecast.get("issuance")) or None,
            "forecast_advisory_number": _advisory_number(forecast.get("advNum")) or None,
            "forecast_text_complete": acquisition.get("complete"),
            "forecast_points_sha256": digest([asdict(point) for point in forecast_points]),
        })
    return advisory


def _first_present(raw: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in raw and raw[key] not in (None, ""):
            return raw[key]
    return default


def _advisory_number(value: Any, *, allow_integer: bool = False) -> str:
    if allow_integer and type(value) is int:
        value = str(value)
    if not isinstance(value, str):
        return ""
    value = value.strip()
    return value if len(value) <= 32 and re.fullmatch(r"[0-9]+[A-Za-z]?", value) else ""


def _issue_time(value: Any) -> str:
    if not isinstance(value, str) or len(value) > 80:
        return ""
    value = value.strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", value):
        return ""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return ""
    # Do not turn a bare date or an unspecified timezone into an issue instant.
    return value if parsed.tzinfo is not None and parsed.utcoffset() is not None else ""


def _normalize_url(value: Any) -> str:
    if not isinstance(value, str) or len(value) > 2048:
        return ""
    try:
        value.encode("utf-8")
    except UnicodeError:
        return ""
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        return ""
    value = value.strip()
    decoded = unquote(value)
    if not value or value.startswith("///") or any(
        c.isspace() or ord(c) < 32 or ord(c) == 127 or c in "\\{}[]<>\"'"
        for c in decoded
    ):
        return ""
    try:
        original = urlsplit(value)
        if original.scheme and (original.scheme not in {"http", "https"} or not original.netloc):
            return ""
        url = urljoin(NHC_BASE_URL, value)
        parsed = urlsplit(url)
        if (parsed.scheme not in {"http", "https"}
                or parsed.hostname not in {"www.nhc.noaa.gov", "nhc.noaa.gov"}
                or parsed.username is not None or parsed.password is not None
                or parsed.port not in (None, 443 if parsed.scheme == "https" else 80)):
            return ""
    except ValueError:
        return ""
    return url


class _AdvisoryProductParser(HTMLParser):
    """Recover one closed pre with text/inert links; surrounding HTML is not evidence."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.has_markup = False
        self.product_count = 0
        self.in_product = False
        self.in_anchor = False
        self.closed_product = False
        self.invalid_product = False
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.has_markup = True
        if self.in_product:
            # NHC embeds ordinary links in its text product. Preserve their
            # visible text, never their URL/attributes or hidden/active markup.
            if (tag == "a" and not self.in_anchor and len(attrs) <= 1
                    and all(name == "href" for name, _ in attrs)):
                self.in_anchor = True
            else:
                self.invalid_product = True
        if tag == "pre":
            self.product_count += 1
            self.in_product = True

    def handle_endtag(self, tag: str) -> None:
        self.has_markup = True
        if tag == "pre":
            if not self.in_product or self.in_anchor:
                self.invalid_product = True
            self.in_product = False
            self.closed_product = True
        elif tag == "a" and self.in_product:
            if not self.in_anchor:
                self.invalid_product = True
            self.in_anchor = False
        elif self.in_product:
            self.invalid_product = True

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.has_markup = True
        if tag == "pre" or self.in_product:
            self.invalid_product = True

    def handle_data(self, data: str) -> None:
        if self.in_product:
            self.parts.append(data)

    def handle_comment(self, data: str) -> None:
        self.has_markup = True
        if self.in_product:
            self.invalid_product = True

    def handle_decl(self, decl: str) -> None:
        self.handle_comment(decl)

    handle_pi = handle_comment
    unknown_decl = handle_comment


def _extract_advisory_product(text: str) -> str:
    """Keep plain text, or exactly one unambiguous complete HTML text product.

    HTMLParser decodes character references once and preserves preformatted line
    structure. It does not execute scripts or fetch linked resources. A recovered
    product is still subject to the caller's text limit and scientific checks.
    """
    parser = _AdvisoryProductParser()
    try:
        parser.feed(text)
        if re.match(r"</?pre(?:[\s/]|$)", parser.rawdata, re.IGNORECASE):
            return ""
        parser.close()
    except (ValueError, AssertionError):
        return ""
    # Also recognize unfinished markup that HTMLParser left as ordinary data.
    if not parser.has_markup and not re.search(r"<[A-Za-z!/?]", text):
        return text if text.strip() else ""
    if (parser.product_count != 1 or not parser.closed_product
            or parser.in_product or parser.invalid_product):
        return ""
    product = "".join(parser.parts)
    return product if product.strip() else ""


def _fetch_advisory_text(url: str, *, acquisition: dict | None = None) -> str:
    if not url:
        return ""
    try:
        response = fetch_with_retry(
            url,
            headers={"User-Agent": "(theheat-bot, contact@theheat.app)"},
            timeout=15,
            attempts=2,
        )
        text = _extract_advisory_product(response.text)
        if acquisition is not None:
            # Completeness concerns the recovered product, not surrounding HTML.
            # Neither recovery nor completeness certifies identity or truth.
            acquisition["complete"] = bool(text) and len(text) <= 8000
        return text[:8000]
    except requests.RequestException:
        return ""


def _basin_from_storm_id(storm_id: str) -> str:
    upper = storm_id.upper()
    if upper.startswith("AL"):
        return "Atlantic"
    if upper.startswith("EP"):
        return "East Pacific"
    if upper.startswith("CP"):
        return "Central Pacific"
    return "NHC basin"


__all__ = [
    "BasinRecordEvent",
    "CycloneAdvisory",
    "LandfallEvent",
    "RapidIntensificationEvent",
    "TierCrossingEvent",
    "detect_basin_records",
    "detect_landfalls",
    "detect_rapid_intensification",
    "detect_tier_crossings",
    "fetch_active_cyclones",
]
