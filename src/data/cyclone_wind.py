"""Bound current wind analyses and evidence for an intensification interval."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import re
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from src.data.cyclones import CycloneAdvisory

RI_THRESHOLD_KT_24H = 30
_MIN_WINDOW = timedelta(hours=18)
_MAX_WINDOW = timedelta(hours=24)
_ANALYSIS_AGE = timedelta(hours=12)
_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})")
_ANALYSIS_TOKEN = re.compile(r"([0-9]{2})/?([0-9]{2})([0-9]{2})Z")
_STORM_IDS = {"nhc": re.compile(r"(?:AL|EP|CP)[0-9]{6}"), "jtwc": re.compile(r"[0-9]{2}[A-Z]")}


@dataclass(frozen=True)
class CycloneWindAnalysis:
    source: str
    storm_id: str
    advisory_number: str
    issued_at: str
    analyzed_at: str
    wind_kt: int
    product_url: str
    analysis_sha256: str


_FIELDS = {field.name for field in fields(CycloneWindAnalysis)}


def wind_instant(value: Any) -> datetime | None:
    if not isinstance(value, str) or not _ISO.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
    except (ValueError, OverflowError):
        return None


def resolve_analysis_time(token: str, issued_at: datetime) -> datetime | None:
    """Resolve the explicit current day and clock against the full issue date."""
    match = _ANALYSIS_TOKEN.fullmatch(token)
    if match is None:
        return None
    day, hour, minute = map(int, match.groups())
    for offset in range(min(2, issued_at.toordinal())):
        anchor = issued_at - timedelta(days=offset)
        if anchor.day != day:
            continue
        try:
            value = anchor.replace(hour=hour, minute=minute, second=0, microsecond=0)
        except ValueError:
            return None
        if timedelta(0) <= issued_at - value <= _ANALYSIS_AGE:
            return value
    return None


def wind_product_url(source: str, storm_id: str, advisory_number: str, url: str) -> bool:
    if len(url) > 2048 or not re.fullmatch(r"https://[A-Za-z0-9./_-]+", url):
        return False
    parsed = urlsplit(url)
    path = parsed.path.lower()
    if source == "nhc" and parsed.hostname in {"www.nhc.noaa.gov", "nhc.noaa.gov"}:
        storm = storm_id.lower()
        product = {"al": "miatcmat", "ep": "miatcmep", "cp": "hfotcmcp"}[storm[:2]]
        if re.fullmatch(rf"/text/{product}[1-5]\.shtml", path):
            return True
        directory = f"/archive/{storm[-4:]}/{storm[:4]}/{storm}.fstadv."
        return path == f"{directory}{advisory_number.lower().zfill(3)}.shtml"
    if source == "jtwc" and parsed.hostname == "www.metoc.navy.mil":
        basin = {"W": "wp", "S": "sh", "P": "sh", "A": "io", "B": "io",
                 "E": "ep", "C": "cp", "L": "al"}.get(storm_id[-1])
        return basin is not None and bool(re.fullmatch(
            rf"/jtwc/products/{basin}{storm_id[:2]}[0-9]{{2}}web\.txt", path))
    return False


def decode_wind_analysis(value: Any) -> CycloneWindAnalysis | None:
    if not isinstance(value, dict) or value.keys() != _FIELDS:
        return None
    if any(not isinstance(value[key], str) for key in _FIELDS - {"wind_kt"}):
        return None
    issued = wind_instant(value["issued_at"])
    analyzed = wind_instant(value["analyzed_at"])
    storm = _STORM_IDS.get(value["source"])
    if (issued is None or analyzed is None or not timedelta(0) <= issued - analyzed <= _ANALYSIS_AGE
            or analyzed.second != 0 or analyzed.microsecond != 0
            or storm is None or not storm.fullmatch(value["storm_id"])
            or not re.fullmatch(r"[0-9]{1,4}[A-Z]?", value["advisory_number"])
            or type(value["wind_kt"]) is not int or not 0 < value["wind_kt"] <= 250
            or not wind_product_url(value["source"], value["storm_id"], value["advisory_number"], value["product_url"])
            or not re.fullmatch(r"[a-f0-9]{64}", value["analysis_sha256"])):
        return None
    return CycloneWindAnalysis(**value)


def matches_advisory(analysis: CycloneWindAnalysis, advisory: CycloneAdvisory) -> bool:
    return (decode_wind_analysis(asdict(analysis)) is not None
            and analysis.source == advisory.source and analysis.storm_id == advisory.storm_id.upper()
            and analysis.advisory_number == advisory.advisory_number.lstrip("0").upper()
            and type(advisory.wind_kt) is int and analysis.wind_kt == advisory.wind_kt
            and wind_instant(analysis.issued_at) == wind_instant(advisory.issued_at))


def capture_wind_analysis(advisory: CycloneAdvisory, *, analyzed: datetime, url: str,
                          analysis_text: str) -> CycloneWindAnalysis | None:
    issued = wind_instant(advisory.issued_at)
    if issued is None or not analysis_text or len(analysis_text) > 8000:
        return None
    try:
        fingerprint = sha256(analysis_text.encode("utf-8")).hexdigest()
    except UnicodeError:
        return None
    candidate = CycloneWindAnalysis(
        source=advisory.source, storm_id=advisory.storm_id.upper(),
        advisory_number=advisory.advisory_number.lstrip("0").upper(),
        issued_at=issued.isoformat(), analyzed_at=analyzed.isoformat(),
        wind_kt=advisory.wind_kt, product_url=url,
        analysis_sha256=fingerprint,
    )
    return decode_wind_analysis(asdict(candidate))


def rapid_wind_window(previous: CycloneWindAnalysis, current: CycloneWindAnalysis) -> int | None:
    """Return the exact elapsed minutes for a comparable qualifying pair."""
    left = wind_instant(previous.analyzed_at)
    right = wind_instant(current.analyzed_at)
    prior_issue = wind_instant(previous.issued_at)
    current_issue = wind_instant(current.issued_at)
    if (left is None or right is None or prior_issue is None or current_issue is None
            or not prior_issue < current_issue
            or (previous.source, previous.storm_id) != (current.source, current.storm_id)
            or previous.advisory_number == current.advisory_number
            or current.wind_kt - previous.wind_kt < RI_THRESHOLD_KT_24H):
        return None
    elapsed = right - left
    if _MIN_WINDOW <= elapsed <= _MAX_WINDOW and elapsed.total_seconds() % 60 == 0:
        return int(elapsed.total_seconds()) // 60
    return None


def verified_wind_window(raw: Any) -> tuple[CycloneWindAnalysis, CycloneWindAnalysis, int] | None:
    if not isinstance(raw, dict):
        return None
    previous = decode_wind_analysis(raw.get("previous_wind_analysis"))
    current = decode_wind_analysis(raw.get("current_wind_analysis"))
    storm = raw.get("storm_id")
    number = raw.get("advisory_number")
    if (previous is None or current is None or not isinstance(storm, str) or not isinstance(number, str)
            or (current.source, current.storm_id, current.advisory_number) != (
                raw.get("source"), storm.upper(), number.lstrip("0").upper())
            or wind_instant(current.issued_at) != wind_instant(raw.get("issued_at"))
            or any(type(raw.get(key)) is not int for key in (
                "current_wind_kt", "previous_wind_kt", "delta_kt_24h"))
            or (current.wind_kt, previous.wind_kt, current.wind_kt - previous.wind_kt) != (
                raw.get("current_wind_kt"), raw.get("previous_wind_kt"), raw.get("delta_kt_24h"))):
        return None
    minutes = rapid_wind_window(previous, current)
    return (previous, current, minutes) if minutes is not None else None


def retained_wind_analysis(key: str, issued_at: str, wind_kt: int, value: Any) -> CycloneWindAnalysis | None:
    analysis = decode_wind_analysis(value)
    if (analysis is not None and f"{analysis.source}:{analysis.storm_id.lower()}" == key
            and wind_instant(issued_at) == wind_instant(analysis.issued_at)
            and type(wind_kt) is int and wind_kt == analysis.wind_kt):
        return analysis
    return None
