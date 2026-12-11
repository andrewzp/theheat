"""Parse an explicitly unit-labeled NWS Los Angeles/Oxnard storm summary."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from hashlib import sha256
import re
from zoneinfo import ZoneInfo


_PACIFIC = ZoneInfo("America/Los_Angeles")
_WEEKDAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_ISSUE = re.compile(r"(\d{3,4}) (AM|PM) (PST|PDT) ([A-Z]{3}) ([A-Z]{3}) (\d{1,2}) (\d{4})")
_END = re.compile(r"FOR THIS EVENT THROUGH (\d{3,4}) (AM|PM) ([A-Z]+)(?: (?:MORNING|AFTERNOON|EVENING|NIGHT))?\.")
_UNITS = re.compile(r"THE FOLLOWING ARE (\d{1,2}) (DAY|HOUR) RAINFALL TOTALS IN INCHES")
_HEADER = re.compile(r"SRUS46 KLOX (\d{6})")
_GAUGE = re.compile(r"(?P<station>[A-Z][A-Z0-9 /&'()-]+) \((?:VTA|VENTURA) COUNTY\)\.{3,}\s*(?P<total>\d{1,2}\.\d{2}|T|M)")
_REGIONAL_GAUGE = re.compile(r"([A-Z][A-Z0-9 /&'()-]+) \(([A-Z]+) COUNTY\)\.{3,}\s*(\d{1,2}\.\d{2}|T|M)")
REGIONAL_THRESHOLD_INCHES = Decimal("8")
REGIONAL_COUNTIES = {"LA": "Los Angeles County", "VTA": "Ventura County"}
_TOP_AMOUNTS = ".TOP RAINFALL AMOUNTS FROM ALL LOCAL AREAS"
_MAX_BYTES = 64 * 1024
MAX_ISSUE_CLOCK_DIFFERENCE = timedelta(minutes=15)


@dataclass(frozen=True)
class GaugeTotal:
    station: str
    inches: Decimal
    source_line: str


@dataclass(frozen=True)
class RegionalGauge:
    station: str
    county: str
    inches: Decimal

    @property
    def label(self) -> str:
        return re.sub(r"\bFs\b", "FS", self.station.title())


@dataclass(frozen=True)
class PrecipitationSummary:
    source_sha256: str
    transmission_header: str
    transmitted_at: datetime
    printed_issue: str
    issued_at: datetime
    end_label: str
    through: datetime
    period_label: str
    units_line: str
    ventura_gauges: tuple[GaugeTotal, ...]


def report_labels(report: PrecipitationSummary) -> tuple[str, str, str]:
    """The source's local cutoff and stated duration, without a derived start time."""
    through = report.through.astimezone(_PACIFIC)
    date_label = f"{_MONTHS[through.month - 1].title()} {through.day}"
    clock = f"{through.hour % 12 or 12}"
    if through.minute:
        clock += f":{through.minute:02d}"
    meridiem = "a.m." if through.hour < 12 else "p.m."
    count, unit = report.period_label.split()
    period = f"{count} {unit if count == '1' else unit + 's'}"
    return period, f"{clock} {meridiem} {through.tzname()} on {date_label}", date_label


def regional_gauges(raw: bytes, report: PrecipitationSummary, lead_station: str) -> tuple[RegionalGauge, ...]:
    """Derive a two-county footprint from the exact issue's named top amounts."""
    if sha256(raw).hexdigest() != report.source_sha256:
        raise ValueError("nws_regional_rainfall_source")
    lines = [line.strip() for line in raw.decode("ascii").splitlines() if line.strip()]
    if lines[9] != _TOP_AMOUNTS:
        raise ValueError("nws_rainfall_scope")
    rows, identities = [], set()
    for line in lines[10:]:
        if line.startswith(".") or line == "$$":
            break
        match = _REGIONAL_GAUGE.fullmatch(line)
        if match is None:
            raise ValueError("nws_regional_rainfall_row")
        station, county, amount = match.groups()
        station = " ".join(station.split())
        county = "VTA" if county == "VENTURA" else county
        identity = (county, station)
        if identity in identities:
            raise ValueError("nws_regional_rainfall_duplicate")
        identities.add(identity)
        if county in REGIONAL_COUNTIES and amount not in {"T", "M"}:
            inches = Decimal(amount)
            if inches > REGIONAL_THRESHOLD_INCHES:
                rows.append(RegionalGauge(station, county, inches))
    else:
        raise ValueError("nws_rainfall_scope")
    rows.sort(key=lambda row: (-row.inches, row.station, row.county))
    if ({row.county for row in rows} != REGIONAL_COUNTIES.keys() or len(rows) > 10
            or rows[0].station != " ".join(lead_station.split()) or rows[0].county != "VTA"
            or rows[0].inches == rows[1].inches):
        raise ValueError("nws_regional_rainfall_scope")
    return tuple(rows)


def regional_caption(report: PrecipitationSummary, rows: tuple[RegionalGauge, ...]) -> str:
    period, _, date_label = report_labels(report)
    lead = rows[0]
    return (f"At least {len(rows)} gauges across Los Angeles and Ventura counties topped "
            f"{REGIONAL_THRESHOLD_INCHES} inches in {period}, led by {lead.inches} inches at "
            f"{lead.label}, preliminary NWS totals through {date_label} show.")


def regional_fact(rows: tuple[RegionalGauge, ...]) -> dict:
    return {
        "count_at_least": len(rows),
        "threshold_inches_exclusive": str(REGIONAL_THRESHOLD_INCHES),
        "scope": "Named gauges in the NWS top amounts table for Los Angeles and Ventura counties",
        "gauges": [{"station": row.label, "county": REGIONAL_COUNTIES[row.county], "inches": str(row.inches)}
                   for row in rows],
    }


def _clock(digits: str, period: str) -> time:
    hour, minute = divmod(int(digits), 100)
    if not 1 <= hour <= 12 or minute >= 60:
        raise ValueError("nws_rainfall_clock")
    return time(hour % 12 + (12 if period == "PM" else 0), minute)


def _local(day: date, value: time, *, zone_label: str | None = None) -> datetime:
    naive = datetime.combine(day, value)
    candidates = [naive.replace(tzinfo=_PACIFIC, fold=fold) for fold in (0, 1)]
    candidates = [candidate for candidate in candidates
                  if candidate.astimezone(UTC).astimezone(_PACIFIC).replace(tzinfo=None) == naive
                  and (zone_label is None or candidate.tzname() == zone_label)]
    utc = {candidate.astimezone(UTC) for candidate in candidates}
    if len(utc) != 1:
        raise ValueError("nws_rainfall_clock")
    return utc.pop()


def parse_lox_summary(raw: bytes) -> PrecipitationSummary:
    """Return the reported Ventura entries; leave the start, rank and QC open."""
    if not raw or len(raw) > _MAX_BYTES:
        raise ValueError("nws_rainfall_size")
    lines = [line.strip() for line in raw.decode("ascii").splitlines() if line.strip()]
    if len(lines) < 11 or not re.fullmatch(r"\d{3}", lines[0]) or lines[2:5] != [
        "RRMLOX", "PRECIPITATION SUMMARY", "NATIONAL WEATHER SERVICE LOS ANGELES/OXNARD CA",
    ] or lines[6] != "...PRELIMINARY PRECIPITATION TOTALS...":
        raise ValueError("nws_rainfall_product")
    header = _HEADER.fullmatch(lines[1])
    issue = _ISSUE.fullmatch(lines[5])
    end = _END.fullmatch(lines[8])
    units = _UNITS.fullmatch(lines[7])
    if not units or int(units[1]) <= 0:
        raise ValueError("nws_rainfall_units")
    if not header or not issue or not end:
        raise ValueError("nws_rainfall_clock")
    digits, period, zone_label, weekday, month, day, year = issue.groups()
    if month not in _MONTHS:
        raise ValueError("nws_rainfall_clock")
    local_day = date(int(year), _MONTHS.index(month) + 1, int(day))
    if not _WEEKDAYS[local_day.weekday()].startswith(weekday):
        raise ValueError("nws_rainfall_clock")
    issued_at = _local(local_day, _clock(digits, period), zone_label=zone_label)
    envelope = header[1]
    if envelope[:2] != issued_at.strftime("%d") or int(envelope[2:4]) > 23 or int(envelope[4:]) > 59:
        raise ValueError("nws_rainfall_clock")
    # The printed issue and WMO transmission minute can differ. Preserve both
    # and hold a header from a substantially different issue.
    sent = issued_at.replace(hour=int(envelope[2:4]), minute=int(envelope[4:]))
    if abs(sent - issued_at) > MAX_ISSUE_CLOCK_DIFFERENCE:
        raise ValueError("nws_rainfall_clock")
    digits, period, end_weekday = end.groups()
    if end_weekday not in _WEEKDAYS:
        raise ValueError("nws_rainfall_clock")
    days_before = (local_day.weekday() - _WEEKDAYS.index(end_weekday)) % 7
    through = _local(local_day - timedelta(days=days_before), _clock(digits, period))
    if not timedelta(0) <= issued_at - through < timedelta(days=1):
        raise ValueError("nws_rainfall_clock")

    if lines[9] != _TOP_AMOUNTS:
        raise ValueError("nws_rainfall_scope")
    gauges = {}
    for line in lines[10:]:
        if line.startswith(".") or line == "$$":
            break
        if not re.search(r"\((?:VTA|VENTURA) COUNTY\)", line):
            continue
        match = _GAUGE.fullmatch(line)
        if not match:
            raise ValueError("nws_rainfall_gauge")
        station, total = match["station"], match["total"]
        if station in gauges:
            raise ValueError("nws_rainfall_gauge")
        gauges[station] = GaugeTotal(station, Decimal(total), line) if total not in {"T", "M"} else None
    else:
        raise ValueError("nws_rainfall_scope")
    retained = tuple(gauge for gauge in gauges.values() if gauge is not None)
    if not retained:
        raise ValueError("nws_rainfall_scope")
    return PrecipitationSummary(sha256(raw).hexdigest(), lines[1], sent, lines[5], issued_at, lines[8], through,
                                f"{int(units[1])} {units[2].lower()}", lines[7], retained)
