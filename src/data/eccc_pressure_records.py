"""Bind an observed Newfoundland pressure record to its official ECCC bulletin."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import re
from zoneinfo import ZoneInfo

from src.data import eccc_daily_records as archive

PRODUCT: archive.ArchiveProduct = "AWCN16"
LOCAL_CLOCK = ZoneInfo("America/St_Johns")
_MONTHS = (
    "JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST",
    "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER",
)
_WEEKDAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
_STATION = r"[A-Z][A-Z0-9 .'/()\-]{0,59}"
_RECORD_OPENING = "THE STORM SET A NEW MONTHLY RECORD FOR THE LOWEST BAROMETRIC PRESSURE"
_RECORD = re.compile(
    rf"(?:ADDITIONALLY, )?{_RECORD_OPENING} MEASURED ON LAND IN NEWFOUNDLAND AND LABRADOR "
    rf"DURING (?P<month>[A-Z]+)\. THE MINIMUM PRESSURE OF (?P<current>[0-9]{{3,4}}\.[0-9]) MB "
    rf"AT (?P<station>{_STATION}) ON (?P<weekday>[A-Z]+) BROKE THE PREVIOUS (?P=month) RECORD "
    rf"FOR THE PROVINCE OF (?P<prior>[0-9]{{3,4}}\.[0-9]) MB MEASURED AT "
    rf"(?P<prior_station>{_STATION}) ON (?P=month) (?P<prior_day>[0-9]{{1,2}}), "
    rf"(?P<prior_year>[0-9]{{4}})\."
)
_DISCLOSURE = (
    "PLEASE NOTE THAT THIS SUMMARY MAY CONTAIN PRELIMINARY OR UNOFFICIAL INFORMATION "
    "AND DOES NOT CONSTITUTE A COMPLETE OR FINAL REPORT."
)
_REVISED_BULLETIN = re.compile(
    r"\b(?:CORRECTION|CORRECTED|REVISED|WITHDRAWN|RETRACTED|CANCELLED|INVALIDATED|ERRATUM|SUPERSEDED)\b"
)


@dataclass(frozen=True)
class PressureRecord:
    bulletin: archive.BulletinRef
    retrieved_at: datetime
    response_sha256: str
    observed_on: date
    station: str
    current_hpa: Decimal
    prior_on: date
    prior_station: str
    prior_hpa: Decimal

    @property
    def change_hpa(self) -> Decimal:
        return self.prior_hpa - self.current_hpa


def validate_record(record: PressureRecord) -> None:
    """Apply the same temporal, geographic and numerical bounds to retained data."""
    issue = archive._utc(record.bulletin.issued_at)
    archive._archive_name(record.bulletin.url, issue, PRODUCT)
    if not timedelta(0) <= archive._utc(record.retrieved_at) - issue <= archive.MAX_AGE:
        raise archive.SummaryHeld("eccc_no_current_issue")
    local_day = issue.astimezone(LOCAL_CLOCK).date()
    if (not 0 <= (local_day - record.observed_on).days <= 2 or record.prior_on.month != record.observed_on.month
            or not 1800 <= record.prior_on.year or record.prior_on >= record.observed_on):
        raise archive.SummaryHeld("eccc_pressure_record_dates_invalid")
    if not all(re.fullmatch(_STATION, station) for station in (record.station, record.prior_station)):
        raise archive.SummaryHeld("eccc_pressure_station_invalid")
    if not 850 <= record.current_hpa < record.prior_hpa <= 1050:
        raise archive.SummaryHeld("eccc_pressure_record_values_invalid")
    if not re.fullmatch(r"[a-f0-9]{64}", record.response_sha256):
        raise archive.SummaryHeld("eccc_pressure_source_digest_invalid")


def _record_dates(report: re.Match[str], local: datetime) -> tuple[date, date]:
    try:
        weekday = _WEEKDAYS.index(report["weekday"])
        month = _MONTHS.index(report["month"]) + 1
        reported = local.date()
        age = (reported.weekday() - weekday) % 7
        observed = reported - timedelta(days=age)
        if age <= 2 and observed.month == month:
            return observed, date(int(report["prior_year"]), month, int(report["prior_day"]))
    except ValueError:
        pass
    raise archive.SummaryHeld("eccc_pressure_record_dates_invalid")


def parse_bulletin(body: bytes, bulletin: archive.BulletinRef, *, now: datetime) -> PressureRecord:
    """Accept the issuer's explicit monthly minimum on land at the named stations."""
    now, issue = archive._utc(now), archive._utc(bulletin.issued_at)
    archive._archive_name(bulletin.url, issue, PRODUCT)
    if not timedelta() <= now - issue <= archive.MAX_AGE:
        raise archive.SummaryHeld("eccc_no_current_issue")
    if not 0 < len(body) <= archive.MAX_BYTES:
        raise archive.SummaryHeld("eccc_read_limit")
    try:
        lines = [line.strip() for line in body.decode("ascii").splitlines()]
    except UnicodeDecodeError as exc:
        raise archive.SummaryHeld("eccc_bulletin_invalid_text") from exc

    local = issue.astimezone(LOCAL_CLOCK)
    meridiem = "P.M." if local.hour >= 12 else "A.M."
    local_clock = f"{local.hour % 12 or 12}:{local.minute:02d} {meridiem} {local.tzname()}"
    local_day = f"{_WEEKDAYS[local.weekday()]} {local.day} {_MONTHS[local.month - 1]} {local.year}"
    if lines[:5] != [
        f"{PRODUCT} {archive.OFFICE} {issue:%d%H%M}", "WEATHER SUMMARY", "FOR NEWFOUNDLAND",
        "ISSUED BY ENVIRONMENT CANADA", f"AT {local_clock} {local_day}.",
    ]:
        raise archive.SummaryHeld("eccc_pressure_issue_changed")

    blocks = [" ".join(part.split()) for part in "\n".join(lines[5:]).strip().split("\n\n") if part.strip()]
    if (len(blocks) < 4 or blocks[0] != "DISCUSSION." or blocks[-2:] != [_DISCLOSURE, "END/NLWO"]
            or blocks.count("END/NLWO") != 1):
        raise archive.SummaryHeld("eccc_pressure_summary_incomplete")
    if any(_REVISED_BULLETIN.search(block) for block in blocks[1:-2]):
        raise archive.SummaryHeld("eccc_pressure_summary_revised")
    records = [block for block in blocks[1:-2] if "PRESSURE" in block and "RECORD" in block]
    if not records:
        raise archive.SummaryHeld("eccc_pressure_no_record_reported")
    match = _RECORD.fullmatch(records[0]) if len(records) == 1 else None
    if not match:
        raise archive.SummaryHeld("eccc_pressure_record_unconfirmed")
    observed_on, prior_on = _record_dates(match, local)
    current, prior = Decimal(match["current"]), Decimal(match["prior"])
    record = PressureRecord(
        bulletin=bulletin, retrieved_at=now, response_sha256=sha256(body).hexdigest(),
        observed_on=observed_on, station=match["station"], current_hpa=current,
        prior_on=prior_on, prior_station=match["prior_station"], prior_hpa=prior,
    )
    validate_record(record)
    return record


def fetch_record(now: Callable[[], datetime]) -> PressureRecord:
    body, bulletin, after = archive.fetch_archive_bulletin(now, product=PRODUCT)
    return parse_bulletin(body, bulletin, now=after)
