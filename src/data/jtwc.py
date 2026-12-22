"""Joint Typhoon Warning Center tropical-cyclone advisories."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html import unescape
import re
from time import monotonic
import xml.etree.ElementTree as ET

import requests

from src.data._freshness import assert_freshness, newest_freshness_date
from src.data._http import fetch_with_retry
from src.data._witness import tag_source_leg, with_witness
from src.data.cyclone_wind import capture_wind_analysis, matches_advisory, resolve_analysis_time, wind_instant
from src.data.cyclones import (
    BasinRecordEvent,
    CycloneAdvisory,
    LandfallEvent,
    RapidIntensificationEvent,
    TierCrossingEvent,
    detect_basin_records,
    detect_landfalls,
    detect_rapid_intensification,
    detect_tier_crossings,
    parse_coordinate,
    parse_int,
    parse_issued_at,
    parse_jtwc_forecast_sections,
)
from src.data.source_status import SourceFetchError

JTWC_RSS_URL = "https://www.metoc.navy.mil/jtwc/rss/jtwc.rss?layout=enhanced"
JTWC_PLAIN_RSS_URL = "https://www.metoc.navy.mil/jtwc/rss/jtwc.rss"
JTWC_PLAIN_RSS_LEG = "plain_rss"
_MAX_AGE_DAYS = 2
_WMO_HEADER = re.compile(r"^[ \t]*WT[A-Z]{2}\d{2}[ \t]+PGTW(?=[ \t\r\n]|$)(?:[ \t]+([^\s]+))?", re.MULTILINE)
_PRESENT_WIND = re.compile(r"^[ \t]*PRESENT WIND DISTRIBUTION[ \t]*:[ \t]*\r?$", re.IGNORECASE | re.MULTILINE)
_NONCURRENT_WIND_SECTION = re.compile(
    r"^[ \t]*(?:PREVIOUS|PRIOR|EXPECTED|PREDICTED|FORECAST)\b[^\r\n:]*:[ \t]*\r?$",
    re.IGNORECASE | re.MULTILINE,
)
_ANALYZED_WIND = re.compile(
    r"^[ \t]*MAX(?:IMUM)?[ \t]+SUSTAINED(?:[ \t]+SURFACE)?[ \t]+WINDS?[ \t]*"
    r"(?:-|ARE[ \t]+ESTIMATED[ \t]+AT)?[ \t]*([0-9]{1,3})[ \t]*(?:KNOTS|KTS?)"
    r"(?:[ \t]*,?[ \t]+GUSTS?[ \t]+(?:TO[ \t]+)?[0-9]{1,3}[ \t]*(?:KNOTS|KTS?))?"
    r"[ \t]*\.?[ \t]*\r?$",
    re.IGNORECASE | re.MULTILINE,
)


_WARNING_STORM = re.compile(
    r"^[ \t]*(?:(?P<subject>SUBJ/)|(?P<body>[0-9]{1,2}\.)[ \t]+)?"
    r"(?:TROPICAL[ \t]+)?(?:CYCLONE|DEPRESSION|STORM|TYPHOON|SUPER TYPHOON)[ \t]+"
    r"(?P<storm>[0-9]{2}[A-Z])[ \t]*\((?P<name>[^()\r\n]+)\)"
    r"[ \t]+WARNING[ \t]+NR[ \t]+(?P<number>[0-9]+)[ \t]*(?://)?[ \t]*\r?$",
    re.IGNORECASE | re.MULTILINE,
)
_WARNING_POSITION_TIME = re.compile(
    r"^[ \t]*WARNING POSITION:[ \t]*\r?\n[ \t]*([0-9]{6}Z)[ \t]+---[ \t]+NEAR\b[^\r\n]*\r?$",
    re.IGNORECASE | re.MULTILINE,
)
_WARNING_CENTER = re.compile(
    r"^[ \t]*WARNING POSITION:[ \t]*\r?\n[ \t]*(?P<time>[0-9]{6}Z)[ \t]+---[ \t]+"
    r"NEAR[ \t]+(?P<lat>[0-9]{1,2}\.[0-9][NS])[ \t]+(?P<lon>[0-9]{1,3}\.[0-9][EW])[ \t]*\r?$",
    re.IGNORECASE | re.MULTILINE,
)
_REPEAT_CENTER = re.compile(
    r"^[ \t]*REPEAT POSIT:[ \t]+([0-9]{1,2}\.[0-9][NS])[ \t]+"
    r"([0-9]{1,3}\.[0-9][EW])[ \t]*\r?$",
    re.IGNORECASE | re.MULTILINE,
)
_CENTER_ACCURACY = re.compile(r"^[ \t]*POSITION ACCURATE TO WITHIN ([0-9]{1,3}) NM[ \t]*\r?$", re.MULTILINE)
_SOUTH_PACIFIC = re.compile(r"^[ \t]*[0-9]{1,2} ACTIVE TROPICAL CYCLONES? IN SOUTHPAC[ \t]*\r?$", re.MULTILINE)
_ONE_MINUTE_WIND = re.compile(r"^[ \t]*MAX SUSTAINED WINDS BASED ON ONE-MINUTE AVERAGE[ \t]*\r?$", re.MULTILINE)
_DATED_REMARKS = re.compile(
    r"^[ \t]*REMARKS:[ \t]*\r?\n[ \t]*(?P<clock>[0-9]{6}Z)[ \t]+POSITION NEAR[^\r\n]+\r?\n"
    r"[ \t]*(?P<day>[0-9]{2})(?P<month>[A-Z]{3})(?P<year>[0-9]{2})\.",
    re.MULTILINE,
)
_MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
_RSS_WARNING_HEADING = re.compile(
    r"<b>\s*Tropical\s+(?:Cyclone|Storm|Depression)\s+(?P<storm>[0-9]{2}[A-Z])\s+"
    r"\((?P<name>[A-Za-z-]{2,24})\)\s+Warning\s+\#(?P<number>[0-9]{1,4})(?=\s|<)",
    re.IGNORECASE,
)
_RSS_WARNING_TIME = re.compile(r"\bIssued at\s+([0-9]{2}/[0-9]{4}Z)\b", re.IGNORECASE)


@dataclass(frozen=True)
class SouthernPacificCenter:
    lat: float
    lon: float
    accuracy_nm: int


def _warning_analysis(text: str) -> str:
    return re.split(r"\b(?:FORECASTS?\s*:|[0-9]{1,3}\s+HRS?,\s*VALID\s+AT\s*:)",
                    text, maxsplit=1, flags=re.IGNORECASE)[0]


def southern_warning_url(storm_id: str, issued: datetime) -> str:
    season = issued.year + int(issued.month >= 7)
    return f"https://www.metoc.navy.mil/jtwc/products/sh{storm_id[:2]}{season % 100:02}web.txt"


def southern_pacific_center(advisory: CycloneAdvisory) -> SouthernPacificCenter | None:
    """Bind the analyzed center and reported uncertainty to the exact wind bulletin."""
    evidence = advisory.wind_analysis
    if (advisory.source != "jtwc" or not advisory.storm_id.endswith("P") or evidence is None
            or evidence.product_url != advisory.public_advisory_url or not matches_advisory(evidence, advisory)):
        return None
    issue = wind_instant(evidence.issued_at)
    remarks = list(_DATED_REMARKS.finditer(advisory.advisory_text))
    if issue is None or len(remarks) != 1:
        return None
    [dated] = remarks
    product = southern_warning_url(advisory.storm_id, issue)
    if (evidence.product_url != product or dated["clock"] != f"{issue.day:02}{issue.hour:02}{issue.minute:02}Z"
            or dated["day"] != f"{issue.day:02}" or dated["month"] != _MONTHS[issue.month - 1]
            or dated["year"] != f"{issue.year % 100:02}"):
        return None
    analysis = _warning_analysis(advisory.advisory_text)
    if (not analysis or sha256(analysis.encode("utf-8")).hexdigest() != evidence.analysis_sha256
            or not re.match(r"^[ \t]*WTPS[0-9]{2}[ \t]+PGTW\b", analysis)
            or not _SOUTH_PACIFIC.search(analysis) or not _ONE_MINUTE_WIND.search(analysis)):
        return None
    wind = _PRESENT_WIND.search(analysis)
    centers = list(_WARNING_CENTER.finditer(analysis, 0, wind.start())) if wind else []
    if len(centers) != 1 or wind is None:
        return None
    [center] = centers
    repeats = _REPEAT_CENTER.findall(analysis, wind.end())
    accuracies = _CENTER_ACCURACY.findall(analysis, center.end(), wind.start())
    if (resolve_analysis_time(center["time"].upper(), issue) != wind_instant(evidence.analyzed_at)
            or repeats != [(center["lat"], center["lon"])] or len(accuracies) != 1):
        return None
    lat, lon = parse_coordinate(center["lat"]), parse_coordinate(center["lon"])
    accuracy = int(accuracies[0])
    if ((lat, lon) != (advisory.lat, advisory.lon) or lat is None or lon is None
            or not -60 <= lat < 0 or not -180 <= lon < 0 or not 0 < accuracy <= 300):
        return None
    return SouthernPacificCenter(lat, lon, accuracy)


def fetch_active_cyclones(*, strict: bool = False) -> list[CycloneAdvisory]:
    """Fetch active JTWC tropical warnings from the public RSS feed."""

    try:
        advisories = with_witness(
            lambda: _fetch_active_cyclones_from_rss(JTWC_RSS_URL),
            lambda: tag_source_leg(
                _fetch_active_cyclones_from_rss(JTWC_PLAIN_RSS_URL),
                JTWC_PLAIN_RSS_LEG,
            ),
            source_key="jtwc",
            leg_label=JTWC_PLAIN_RSS_LEG,
        )
        if advisories and (
            newest_date := newest_freshness_date([advisory.issued_at for advisory in advisories])
        ):
            assert_freshness(newest_date, "jtwc", max_age_days=_MAX_AGE_DAYS)
        return advisories
    except (requests.RequestException, SourceFetchError, ValueError, TypeError) as exc:
        if strict:
            if isinstance(exc, SourceFetchError):
                raise
            raise SourceFetchError(f"JTWC fetch failed: {exc}") from exc
        return []


def _fetch_active_cyclones_from_rss(url: str) -> list[CycloneAdvisory]:
    try:
        response = fetch_with_retry(
            url,
            headers={
                "User-Agent": "(theheat-bot, contact@theheat.app)",
                "Accept": "application/rss+xml, application/xml, text/xml",
            },
            timeout=30,
            attempts=1,
        )
        return parse_rss(response.text)
    except ET.ParseError as exc:
        raise SourceFetchError(f"JTWC RSS parse failed: {exc}") from exc


def parse_rss(xml_text: str) -> list[CycloneAdvisory]:
    root = ET.fromstring(xml_text)
    advisories: list[CycloneAdvisory] = []
    for item in root.findall(".//item"):
        title = _text(item, "title")
        description = _text(item, "description")
        link = _text(item, "link")
        pub_date = _text(item, "pubDate")
        if _is_no_active_item(title, description):
            continue
        product_links = _extract_links(description)
        warning_links = [
            product_link for product_link in product_links
            if _is_warning_product_link(product_link)
        ]
        if not warning_links and _looks_like_warning(title, description):
            warning_links = [link] if _is_warning_product_link(link) else []

        if not warning_links:
            if any(_is_companion_product_link(url) for url in (*product_links, link)):
                continue
            parsed = parse_warning_text(
                "\n".join(part for part in [title, description] if part),
                fallback_url=link,
                fallback_issued_at=pub_date,
            )
            if parsed is not None:
                advisories.append(parsed)
            continue

        for warning_url in warning_links:
            text = _fetch_product_text(warning_url)
            parsed = parse_warning_text(
                text or "\n".join(part for part in [title, description] if part),
                fallback_url=warning_url,
                fallback_issued_at=pub_date,
            )
            if parsed is not None:
                advisories.append(parsed)
    return advisories


def current_southern_warning(product_url: str) -> CycloneAdvisory | None:
    """Re-read one official warning only while it is listed in the active feed."""
    from src.data import _bulletin_http as http

    if not http.JTWC_SOUTHERN_WARNING.fullmatch(product_url):
        return None
    deadline = monotonic() + 12
    try:
        feed = http.fetch_page(http.JTWC_ACTIVE_FEED, deadline=deadline, media_type="application/rss+xml", limit=96 * 1024)
        matching = [
            item for item in ET.fromstring(feed).findall("./channel/item")
            if _text(item, "guid") == "SH-WARNINGS"
        ]
        if len(matching) != 1:
            return None
        description = _text(matching[0], "description")
        headings = list(_RSS_WARNING_HEADING.finditer(description))
        storm_id = product_url.rsplit("/", 1)[-1][2:4] + "P"
        if (sum(heading["storm"].upper() == storm_id for heading in headings) != 1
                or _extract_links(description).count(product_url) != 1):
            return None
        sections = zip(headings, [heading.start() for heading in headings[1:]] + [len(description)])
        listed = [(heading, _RSS_WARNING_TIME.findall(description[heading.end():end]))
                  for heading, end in sections if heading["storm"].upper() == storm_id
                  and product_url in _extract_links(description[heading.end():end])]
        if len(listed) != 1:
            return None
        heading, clocks = listed[0]
        warning = http.fetch_page(product_url, deadline=deadline, media_type="text/plain", limit=8192)
        advisory = parse_warning_text(warning.decode("ascii"), fallback_url=product_url,
                                      fallback_issued_at=_text(matching[0], "pubDate"))
        if advisory is None:
            return None
        issue = wind_instant(advisory.issued_at)
        if (issue is None or clocks != [f"{issue.day:02}/{issue.hour:02}{issue.minute:02}Z"]
                or heading["storm"].upper() != advisory.storm_id or heading["name"].title() != advisory.storm_name
                or heading["number"].lstrip("0") != advisory.advisory_number.lstrip("0")):
            return None
        return advisory
    except (http.BulletinReadError, ET.ParseError, UnicodeError):
        return None


def parse_warning_text(
    text: str,
    *,
    fallback_url: str = "",
    fallback_issued_at: str = "",
) -> CycloneAdvisory | None:
    clean = re.sub(r"(?m)^([ \t]*)\ufeff", r"\1", unescape(_strip_tags(text or "")))
    if not clean.strip():
        return None
    wmo_header = _WMO_HEADER.search(clean)
    issued_at = _warning_issued_at(wmo_header, clean, fallback_issued_at)
    if issued_at is None:
        return None
    header = re.search(
        r"(?:TROPICAL\s+)?(?:CYCLONE|DEPRESSION|STORM|TYPHOON|SUPER TYPHOON)\s+"
        r"([A-Z0-9]{2,4})\s*\(([^)]+)\)",
        clean,
        re.IGNORECASE,
    )
    storm_id = header.group(1).upper() if header else ""
    storm_name = header.group(2).title() if header else ""
    warning_match = re.search(r"WARNING\s+NR\s+(\d+)", clean, re.IGNORECASE)
    advisory_number = warning_match.group(1) if warning_match else ""
    # Translation and forecast winds are distinct from the analyzed maximum.
    analysis = _warning_analysis(clean)
    sections = _PRESENT_WIND.split(analysis)
    if wmo_header is not None or len(sections) > 1:
        # A full bulletin must explicitly introduce the current wind field.
        if len(sections) != 2:
            return None
        current = sections[1].lstrip("\r\n")
        if _ANALYZED_WIND.match(current) is None:
            return None
        analyzed_winds = {int(token) for token in _ANALYZED_WIND.findall(current)}
    else:
        # Older inline summaries have no WMO envelope or distribution section.
        if _NONCURRENT_WIND_SECTION.search(analysis):
            return None
        analyzed_winds = {int(token) for token in _ANALYZED_WIND.findall(analysis)}
    if len(analyzed_winds) != 1:
        return None
    wind = analyzed_winds.pop()
    pressure = parse_int(_regex_group(analysis, r"(?:MINIMUM\s+)?CENTRAL\s+PRESSURE\s*(?:IS)?\s*(\d+)\s*MB"))
    position = re.search(
        r"(?:LOCATED\s+)?NEAR\s+(\d+(?:\.\d+)?)([NS])\s+(\d+(?:\.\d+)?)([EW])",
        analysis,
        re.IGNORECASE,
    )
    lat = parse_coordinate("".join(position.group(1, 2))) if position else None
    lon = parse_coordinate("".join(position.group(3, 4))) if position else None
    if not storm_id:
        storm_id = _fallback_storm_id(clean, storm_name)
    if not storm_name:
        storm_name = storm_id or "JTWC storm"

    advisory = CycloneAdvisory(
        source="jtwc",
        storm_id=storm_id or storm_name,
        storm_name=storm_name,
        basin=_basin_from_storm_id(storm_id),
        advisory_number=advisory_number,
        issued_at=issued_at,
        wind_kt=wind,
        pressure_mb=pressure,
        lat=lat,
        lon=lon,
        classification=_classification_from_text(clean),
        public_advisory_url=fallback_url,
        advisory_text=clean[:8000],
        forecast_points=parse_jtwc_forecast_sections(clean),
    )

    positions = list(_WARNING_POSITION_TIME.finditer(sections[0]))
    issue = wind_instant(issued_at)
    if issue is not None and len(positions) == 1 and not _NONCURRENT_WIND_SECTION.search(analysis):
        preceding = sections[0][:positions[0].start()]
        identities = list(_WARNING_STORM.finditer(preceding))
        markers = [(bool(match.group("subject")), bool(match.group("body"))) for match in identities]
        # GENADMIN repeats the same warning in the subject and numbered body.
        # A plain legacy subject may appear once. All current identities must agree.
        if (len(_WMO_HEADER.findall(analysis)) != 1 or _WMO_HEADER.search(preceding) is None
                or markers not in ([(False, False)], [(True, False), (False, True)])
                or len(re.findall(r"WARNING\s+NR\s+\d+", analysis, re.IGNORECASE)) != len(identities)
                or any((match.group("storm").upper(), match.group("name").title(), match.group("number"))
                       != (storm_id, storm_name, advisory_number) for match in identities)):
            return advisory
        analyzed = resolve_analysis_time(positions[0].group(1), issue)
        if analyzed is not None:
            evidence = capture_wind_analysis(advisory, analyzed=analyzed, url=fallback_url, analysis_text=analysis)
            if evidence is not None:
                advisory = replace(advisory, wind_analysis=evidence)
    return advisory


def _warning_issued_at(header: re.Match[str] | None, text: str, rss_time: str) -> str | None:
    """Resolve an official warning's day and UTC clock, not the feed refresh."""
    if header is None:
        return rss_time or _regex_group(text, r"(\d{6}Z)\s+POSITION")
    token = header[1] or ""
    if not re.fullmatch(r"[0-9]{6}", token):
        return None
    reference = parse_issued_at(rss_time)
    if reference is None:
        try:
            reference = parsedate_to_datetime(rss_time)
        except (TypeError, ValueError, OverflowError, IndexError):
            return None
        if reference.tzinfo is None:
            return None
        reference = reference.astimezone(UTC)
    day, hour, minute = int(token[:2]), int(token[2:4]), int(token[4:])
    if hour > 23 or minute > 59:
        return None
    for offset in range(_MAX_AGE_DAYS + 1):
        if reference.toordinal() <= offset:
            break
        candidate = (reference - timedelta(days=offset)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if candidate.day == day and candidate <= reference:
            return candidate.isoformat().replace("+00:00", "Z")
    return None


def _text(item: ET.Element, tag: str) -> str:
    child = item.find(tag)
    return child.text.strip() if child is not None and child.text else ""


def _is_no_active_item(title: str, description: str) -> bool:
    haystack = f"{title} {description}".lower()
    return "no active tropical warnings" in haystack


def _looks_like_warning(title: str, description: str) -> bool:
    haystack = f"{title} {description}".lower()
    return "warning nr" in haystack or "max sustained" in haystack


def _extract_links(html: str) -> list[str]:
    return re.findall(r"""href=["']([^"']+)["']""", html or "", flags=re.IGNORECASE)


def _is_companion_product_link(url: str) -> bool:
    filename = url.lower().rsplit("/", 1)[-1]
    return re.fullmatch(r"[a-z]{2}\d{4}(?:prog|fix)\.txt", filename) is not None


def _is_warning_product_link(url: str) -> bool:
    lowered = url.lower()
    if not lowered.endswith(".txt"):
        return False
    filename = lowered.rsplit("/", 1)[-1]
    # Significant-weather outlooks are not active cyclone warnings.
    if filename.startswith(("abpw", "abio", "abio10", "abpw10")):
        return False
    # Prognostic reasoning and satellite fixes can contain winds and warning
    # numbers, but they do not supply a second current advisory.
    return not _is_companion_product_link(url)


def _fetch_product_text(url: str) -> str:
    if not url:
        return ""
    try:
        response = fetch_with_retry(
            url,
            headers={"User-Agent": "(theheat-bot, contact@theheat.app)"},
            timeout=20,
            attempts=2,
        )
        return response.text
    except requests.RequestException:
        return ""


def _strip_tags(value: str) -> str:
    return re.sub(r"<[^>]+>", " ", value)


def _regex_group(text: str, pattern: str) -> str:
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(1) if match else ""


def _fallback_storm_id(text: str, storm_name: str) -> str:
    if storm_name:
        return re.sub(r"[^A-Z0-9]+", "_", storm_name.upper()).strip("_")
    match = re.search(r"\b(\d{2}[A-Z])\b", text.upper())
    return match.group(1) if match else ""


def _classification_from_text(text: str) -> str:
    lowered = text.lower()
    if "super typhoon" in lowered:
        return "Super Typhoon"
    if "typhoon" in lowered:
        return "Typhoon"
    if "tropical storm" in lowered:
        return "Tropical Storm"
    if "tropical depression" in lowered:
        return "Tropical Depression"
    return "Tropical Cyclone"


def _basin_from_storm_id(storm_id: str) -> str:
    upper = (storm_id or "").upper()
    if upper.endswith("W"):
        return "Western Pacific"
    if upper.endswith("B") or upper.endswith("A"):
        return "North Indian Ocean"
    if upper.endswith("S") or upper.endswith("P"):
        return "Southern Hemisphere"
    if upper.endswith("C"):
        return "Central Pacific"
    if upper.endswith("E"):
        return "Eastern Pacific"
    return "JTWC basin"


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
    "parse_rss",
    "parse_warning_text",
]
