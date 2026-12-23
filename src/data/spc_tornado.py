"""Join preliminary SPC reports to contemporaneous observed NWS warnings."""

from collections.abc import Callable
import csv
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from io import StringIO
import json
from math import isfinite
import re
from time import monotonic
from urllib.parse import parse_qsl, urlsplit

from src.data import _bulletin_http as http
from src.media.published_radar import RadarHold, contains, polygon

MAX_AGE = timedelta(hours=12)
PAIR_WINDOW = timedelta(minutes=25)
CSV_LIMIT = 128 * 1024
PAGE_LIMIT = 256 * 1024
_HEADER = ["Time", "F_Scale", "Location", "County", "State", "Lat", "Lon", "Comments"]
_FOLLOWING_HEADERS = [[_HEADER[0], name, *_HEADER[2:]] for name in ("Speed", "Size")]
_ID = re.compile(r"urn:oid:2\.49\.0\.1\.840\.0\.[a-f0-9]{40}\.[0-9]{3}\.[0-9]+")
_VTEC = re.compile(r"/O\.(NEW|CON|EXT|EXA|EXB|CAN|EXP)\.K([A-Z]{3})\.TO\.W\.(\d{4})\."
                   r"(\d{6}T\d{4}Z)-(\d{6}T\d{4}Z)/")
_PLACE = re.compile(r"(?:\d{1,2} (?:N|NNE|NE|ENE|E|ESE|SE|SSE|S|SSW|SW|WSW|W|WNW|NW|NNW) )?"
                    r"([A-Za-z][A-Za-z .'-]{0,37})")
_COUNTY = re.compile(r"[A-Za-z][A-Za-z .'-]{0,37}")
_GROUND = re.compile(r"(?:Confirmed )?tornado on the ground\.", re.IGNORECASE)
_ROAD = r"(?:[A-Z]{2} Highway|FM|County Road|State Route) [0-9]{1,5}"
_NEAR = r"(?:near|(?:to the )?(?:north|south|east|west|northeast|northwest|southeast|southwest) of)"


class TornadoHeld(ValueError):
    """The evidence does not support an automatic observed tornado claim."""


@dataclass(frozen=True)
class Report:
    at: datetime
    place: str
    county: str
    state: str
    office: str
    lat: float
    lon: float
    kind: str
    estimated: bool
    row: tuple[str, ...]


@dataclass(frozen=True)
class Warning:
    url: str
    office: str
    tracking: str
    sent: datetime
    effective: datetime
    expires: datetime
    areas: tuple[str, ...]
    observation: bool
    geometry: dict
    evidence: dict


@dataclass(frozen=True)
class Case:
    day: date
    ground: Report
    damage: Report
    ground_warning: Warning
    damage_warning: Warning

    @property
    def event_key(self) -> str:
        return f"{self.ground.at.year}_{self.ground.office}_{self.ground_warning.tracking}"


def day_for(clock: datetime) -> date:
    if clock.utcoffset() is None:
        raise TornadoHeld("spc_clock_invalid")
    return (clock.astimezone(UTC) - timedelta(hours=12)).date()


def report_url(day: date) -> str:
    return f"{http.SPC_REPORTS}/{day:%y%m%d}_rpts_filtered.csv"


def _report(day: date, fields: tuple[str, ...]) -> Report | None:
    stamp, _, location, county, state, lat, lon, comment = fields
    place = _PLACE.fullmatch(location)
    office = re.fullmatch(r"(.{1,230}) \(([A-Z]{3})\)", comment)
    if not (place and office and _COUNTY.fullmatch(county) and re.fullmatch(r"[A-Z]{2}", state)):
        return None
    note = office[1]
    damage = re.fullmatch(
        rf"(?:Numerous )?photos and videos of significant damage to structures {_NEAR} {re.escape(place[1])}"
        rf"(?: along {_ROAD}(?:\.\.\. {_ROAD})*(?:\.\.\. and {_ROAD})?)?"
        r" posted to social media\.(?P<estimate> Time estima(?:ted\.)?)?",
        note, re.IGNORECASE,
    )
    if _GROUND.fullmatch(note):
        kind = "ground"
    elif damage:
        kind = "damage"
    else:
        return None
    if not re.fullmatch(r"(?:[01]\d|2[0-3])[0-5]\d", stamp):
        return None
    latitude, longitude = float(lat), float(lon)
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180
            and isfinite(latitude) and isfinite(longitude)):
        return None
    hour, minute = int(stamp[:2]), int(stamp[2:])
    at = datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)
    if hour < 12:
        at += timedelta(days=1)
    return Report(at, place[1], county, state, office[2], latitude, longitude, kind,
                  bool(damage and damage["estimate"]), fields)


def parse_reports(raw: bytes, day: date) -> tuple[Report, ...]:
    if not 0 < len(raw) <= CSV_LIMIT:
        raise TornadoHeld("spc_csv_bound")
    try:
        rows = list(csv.reader(StringIO(raw.decode("utf-8-sig")), strict=True))
        next_header = [i for i, row in enumerate(rows) if row and row[0] == "Time"]
        if len(next_header) != 3 or next_header[0] != 0 or rows[0] != _HEADER:
            raise ValueError("headers")
        if [rows[i] for i in next_header[1:]] != _FOLLOWING_HEADERS:
            raise ValueError("section order")
        fields = rows[1:next_header[1]]
        if any(len(row) != len(_HEADER) for row in fields):
            raise ValueError("row shape")
        reports = set(report for row in fields if (report := _report(day, tuple(row))))
    except (ValueError, csv.Error) as exc:
        raise TornadoHeld("spc_csv_invalid") from exc
    return tuple(sorted(reports, key=lambda report: (report.at, report.row)))


def _clock(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("warning clock")
    return parsed.astimezone(UTC)


def _warning(evidence: dict) -> Warning:
    identity = evidence["id"]
    vtec = _VTEC.fullmatch(evidence["vtec"])
    issued, starts, expires = (_clock(evidence[key]) for key in ("sent", "effective", "expires"))
    names = tuple(value.strip() for value in evidence["area"].split(";"))
    if (not _ID.fullmatch(identity) or vtec is None or not starts < expires or issued >= expires
            or not names or any(not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{0,45}, [A-Z]{2}", value)
                                for value in names)
            or type(evidence["observed"]) is not bool):
        raise ValueError("warning identity")
    geometry = evidence["geometry"]
    polygon(geometry)
    if vtec[4] != "000000T0000Z":
        starts = max(starts, datetime.strptime(vtec[4], "%y%m%dT%H%MZ").replace(tzinfo=UTC))
    if vtec[5] != "000000T0000Z":
        expires = min(expires, datetime.strptime(vtec[5], "%y%m%dT%H%MZ").replace(tzinfo=UTC))
    return Warning(f"{http.NWS_ALERT_ARCHIVE}/{identity}", vtec[2], vtec[3], issued, starts, expires,
                   names, vtec[1] not in ("CAN", "EXP") and evidence["observed"], geometry, evidence)


def _extract(feature: dict) -> Warning:
    props = feature["properties"]
    identity = props["id"]
    metadata = props["parameters"]
    vtec, = metadata["VTEC"]
    url = f"{http.NWS_ALERT_ARCHIVE}/{identity}"
    if (feature["type"] != "Feature" or feature["id"] != url or props["@id"] != url
            or props["event"] != "Tornado Warning" or props["category"] != "Met" or props["status"] != "Actual"
            or props["messageType"] not in ("Alert", "Update", "Cancel")
            or props["sender"] != "w-nws.webmaster@noaa.gov"):
        raise ValueError("warning feature")
    return _warning({
        "id": identity, "vtec": vtec, "sent": props["sent"], "effective": props["effective"],
        "expires": props["expires"], "area": props["areaDesc"],
        "observed": props["messageType"] != "Cancel" and metadata.get("tornadoDetection") == ["OBSERVED"],
        "geometry": feature["geometry"],
    })


def _matching_warning(report: Report, warnings: tuple[Warning, ...]) -> Warning | None:
    # Select the latest edition before checking county, expiry or geometry.
    # Separate same-clock county messages can cancel one area and keep another.
    tracks: dict[str, list[Warning]] = {}
    for warning in warnings:
        if warning.office == report.office and warning.sent <= report.at:
            tracks.setdefault(warning.tracking, []).append(warning)
    matched = []
    for track in tracks.values():
        issued = max(warning.sent for warning in track)
        latest = [warning for warning in track if warning.sent == issued
                  and f"{report.county}, {report.state}".casefold() in {area.casefold() for area in warning.areas}]
        if len(latest) > 1:
            raise TornadoHeld("spc_warning_edition_ambiguous")
        if not latest:
            continue
        warning, = latest
        if warning.observation and warning.effective <= report.at < warning.expires:
            try:
                contains(warning.geometry, {"latitude": report.lat, "longitude": report.lon})
            except RadarHold as exc:
                if str(exc) not in ("radar_point_on_edge", "radar_point_outside_warning"):
                    raise
            else:
                matched.append(warning)
    if len(matched) > 1:
        raise TornadoHeld("spc_warning_track_ambiguous")
    return matched[0] if matched else None


def same_warning_track(case: Case, draft: dict) -> bool:
    from src.media.published_radar import source as retained_warning

    bundle = draft.get("review_context", {}).get("two_bot", {}).get("bundle", {})
    try:
        envelope, _, _ = retained_warning(bundle)
        prior = _extract(envelope["feature"])
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return False
    return ((prior.office, prior.tracking) == (case.ground.office, case.ground_warning.tracking)
            and abs(prior.sent - case.ground.at) <= MAX_AGE)


def _pair(ground: Report, damage: Report) -> bool:
    return (ground.kind == "ground" and damage.kind == "damage"
            and (ground.place, ground.county, ground.state, ground.office)
            == (damage.place, damage.county, damage.state, damage.office)
            and abs(ground.at - damage.at) <= PAIR_WINDOW
            and abs(ground.lat - damage.lat) <= 0.15 and abs(ground.lon - damage.lon) <= 0.15)


def qualify(day: date, ground: Report, damage: Report, warnings: tuple[Warning, ...]) -> Case:
    ground_warning = _matching_warning(ground, warnings)
    damage_warning = _matching_warning(damage, warnings)
    if not (_pair(ground, damage) and ground_warning and damage_warning
            and ground_warning.tracking == damage_warning.tracking):
        raise TornadoHeld("spc_episode_not_supported")
    return Case(day, ground, damage, ground_warning, damage_warning)


def retain(case: Case) -> dict:
    return {
        "day": case.day.isoformat(),
        "ground": list(case.ground.row), "damage": list(case.damage.row),
        "warnings": [warning.evidence for warning in
                     {case.ground_warning.url: case.ground_warning, case.damage_warning.url: case.damage_warning}.values()],
    }


def restore(evidence: dict) -> Case:
    try:
        day = date.fromisoformat(evidence["day"])
        reports = [_report(day, tuple(evidence[key])) for key in ("ground", "damage")]
        ground, damage = reports
        if ground is None or damage is None or len(evidence["warnings"]) not in (1, 2):
            raise ValueError("evidence shape")
        case = qualify(day, ground, damage, tuple(_warning(item) for item in evidence["warnings"]))
        if retain(case) == evidence:
            return case
    except (TypeError, AttributeError, KeyError, ValueError, OverflowError, RecursionError):
        pass
    raise TornadoHeld("spc_retained_evidence_invalid")


def _next_cursor(value: object, params: dict[str, str]) -> str:
    if not isinstance(value, str) or len(value) > 1600:
        raise TornadoHeld("spc_warning_cursor_invalid")
    link = urlsplit(value)
    if f"{link.scheme}://{link.netloc}{link.path}" != http.NWS_ALERT_ARCHIVE or link.fragment:
        raise TornadoHeld("spc_warning_cursor_invalid")
    entries = [(name.removesuffix("[0]"), item) for name, item in parse_qsl(
        link.query, keep_blank_values=True, strict_parsing=True, max_num_fields=8)]
    query = dict(entries)
    cursor = query.pop("cursor", None)
    if (len(entries) != len(query) + 1 or query != {key: item for key, item in params.items() if key != "cursor"}
            or not cursor or not re.fullmatch(r"[A-Za-z0-9_+/=-]{1,512}", cursor)):
        raise TornadoHeld("spc_warning_cursor_invalid")
    return cursor


def _warning_pages(ground: Report, damage: Report, deadline: float) -> tuple[Warning, ...]:
    first = min(ground.at, damage.at)
    last = max(ground.at, damage.at)
    params = {
        "status": "actual", "event": "Tornado Warning", "area": ground.state, "limit": "40",
        "start": (first - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:00Z"),
        "end": (last + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:00Z"),
    }
    found: dict[str, Warning] = {}
    used: set[str] = set()
    for _ in range(3):
        raw = http.fetch_page(http.NWS_ALERT_ARCHIVE, deadline=deadline, media_type="application/geo+json",
                              limit=PAGE_LIMIT, params=params)
        page = json.loads(raw)
        if page["type"] != "FeatureCollection" or not isinstance(page["features"], list) or len(page["features"]) > 40:
            raise ValueError("warning collection")
        for feature in page["features"]:
            warning = _extract(feature)
            if warning.url in found and found[warning.url] != warning:
                raise TornadoHeld("spc_warning_edition_conflict")
            found[warning.url] = warning
        pagination = page.get("pagination", {})
        if not isinstance(pagination, dict):
            raise ValueError("pagination")
        if "next" not in pagination:
            return tuple(found.values())
        cursor = _next_cursor(pagination["next"], params)
        if cursor in used:
            raise TornadoHeld("spc_warning_cursor_invalid")
        used.add(cursor)
        params = {**params, "cursor": cursor}
    raise TornadoHeld("spc_warning_incomplete")


def read_case(now: Callable[[], datetime], *, expected: Case | None = None) -> Case | None:
    clock = now()
    current_day = day_for(clock)
    days = (expected.day,) if expected else tuple(dict.fromkeys((current_day, day_for(clock - MAX_AGE))))
    deadline = monotonic() + 18
    unavailable = False
    try:
        for source_day in days:
            try:
                raw = http.fetch_page(report_url(source_day), deadline=deadline, media_type="text/csv", limit=CSV_LIMIT)
            except http.BulletinReadError:
                unavailable = True
                continue
            reports = [report for report in parse_reports(raw, source_day)
                       if timedelta() <= clock - report.at <= MAX_AGE]
            pairs = [(ground, damage) for ground in reports for damage in reports if _pair(ground, damage)]
            targets = [pair for pair in pairs if pair == (expected.ground, expected.damage)] if expected else pairs
            if not targets:
                continue
            ground, damage = targets[-1]
            if sum(1 for pair in pairs if pair[0] == ground or pair[1] == damage) != 1:
                raise TornadoHeld("spc_report_identity_ambiguous")
            case = qualify(source_day, ground, damage, _warning_pages(ground, damage, deadline))
            if now() - max(ground.at, damage.at) > MAX_AGE:
                raise TornadoHeld("spc_reports_stale")
            return case
    except TornadoHeld:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise TornadoHeld("spc_source_incomplete") from exc
    if unavailable:
        raise TornadoHeld("spc_report_unavailable")
    return None
