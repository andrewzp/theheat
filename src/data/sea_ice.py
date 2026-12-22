"""NSIDC Sea Ice Index — daily Arctic and Antarctic sea ice extent.

Free CSV download, no auth required. Updated daily.
Source: National Snow and Ice Data Center (NSIDC)
Dataset: G02135
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import UTC, date, datetime
from hashlib import sha256
import io
from math import isfinite

import requests

from src.data._freshness import assert_freshness
from src.data._http import fetch_with_cache_revalidation
from src.data._witness import with_witness
from src.data.source_status import SourceFetchError

# NSIDC bumped these CSVs from v3.0 to v4.0 sometime in early 2026; the v3.0
# paths now 404. Schema unchanged (Year, Month, Day, Extent, Missing, Source Data)
# with two header rows — confirmed via curl before this change.
ARCTIC_URL = "https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/N_seaice_extent_daily_v4.0.csv"
ANTARCTIC_URL = "https://noaadata.apps.nsidc.org/NOAA/G02135/south/daily/data/S_seaice_extent_daily_v4.0.csv"
_SEA_ICE_REVALIDATION_CACHE: dict[str, tuple[str, str]] = {}
_NSIDC_COLUMNS = ("Year", "Month", "Day", "Extent", "Missing", "Source Data")
# Use the continuous daily era. The earlier part of G02135 has alternate-day
# observations and a documented satellite gap across the winter of 1987–88.
NSIDC_DAILY_START = date(1989, 1, 1)


@dataclass(frozen=True)
class SeaIceCapture:
    source_url: str
    source_product: str
    parsed_csv_sha256: str
    hemisphere: str
    current_date: str
    current_extent: float
    previous_date: str
    previous_extent: float
    prior_same_date_samples: int


@dataclass
class SeaIceReading:
    hemisphere: str  # "Arctic" or "Antarctic"
    extent_million_km2: float
    date: str
    event_id: str
    source_leg: str | None = None  # witness leg that served (R-00); None = primary
    capture: SeaIceCapture | None = None


@dataclass
class SeaIceRecord:
    hemisphere: str
    extent_million_km2: float
    date: str
    record_type: str  # "lowest" or "highest"
    previous_extent: float
    previous_year: int
    event_id: str
    source_leg: str | None = None  # witness leg that served; None = primary
    capture: SeaIceCapture | None = None
    prior_same_date_samples: int | None = None


from src.data import sea_ice_witness  # noqa: E402  # imported after dataclasses to avoid cycles


def fetch_sea_ice(
    hemisphere: str = "Arctic",
    *,
    strict: bool = False,
) -> list[SeaIceReading]:
    """Fetch sea ice extent data for a hemisphere."""
    try:
        return with_witness(
            lambda: _fetch_sea_ice_primary(hemisphere=hemisphere, strict=True),
            lambda: sea_ice_witness.fetch_osi_saf_sea_ice(hemisphere=hemisphere, strict=True),
            source_key=f"sea_ice_{hemisphere.lower()}",
            leg_label=sea_ice_witness.OSI_SAF_LEG,
        )
    except (requests.RequestException, SourceFetchError) as exc:
        if strict:
            if isinstance(exc, SourceFetchError):
                raise
            raise SourceFetchError(f"Sea ice fetch failed for {hemisphere}: {exc}") from exc
        return []


def _fetch_sea_ice_primary(
    hemisphere: str = "Arctic",
    *,
    strict: bool = False,
) -> list[SeaIceReading]:
    """Fetch primary NSIDC sea-ice extent data for a hemisphere."""
    url = ARCTIC_URL if hemisphere == "Arctic" else ANTARCTIC_URL

    try:
        resp = fetch_with_cache_revalidation(
            url,
            cache=_SEA_ICE_REVALIDATION_CACHE,
            timeout=30,
            attempts=3,
            backoff_base=1.0,
        )

        readings: list[SeaIceReading] = []
        complete_dates: set[str] = set()
        csv_text = resp.text
        reader = csv.reader(io.StringIO(csv_text), strict=True)
        columns = tuple(field.strip() for field in next(reader, ()))
        units = [field.strip() for field in next(reader, ())]
        valid_capture = (
            hemisphere in {"Arctic", "Antarctic"} and resp.url == url
            and columns == _NSIDC_COLUMNS and len(units) == len(_NSIDC_COLUMNS)
            and units[3] == "10^6 sq km" and units[4] == "10^6 sq km"
        )

        for row in reader:
            if not row:
                continue
            if len(row) < 4:
                valid_capture = False
                continue
            try:
                year, month, day = (int(field.strip()) for field in row[:3])
                reading_date = date(year, month, day).isoformat()
                extent = float(row[3].strip())
            except ValueError:
                valid_capture = False
                continue
            if not isfinite(extent) or extent <= 0:
                valid_capture = False
                continue
            if readings and reading_date <= readings[-1].date:
                valid_capture = False
            event_id = f"sea_ice_{hemisphere.lower()}_{reading_date}"
            reading = SeaIceReading(
                hemisphere=hemisphere,
                extent_million_km2=extent,
                date=reading_date,
                event_id=event_id,
            )
            readings.append(reading)
            if len(row) != len(_NSIDC_COLUMNS):
                valid_capture = False
                continue
            try:
                missing_extent = float(row[4].strip())
            except ValueError:
                valid_capture = False
                continue
            if not isfinite(missing_extent) or missing_extent < 0:
                valid_capture = False
            elif missing_extent == 0:
                complete_dates.add(reading_date)

    except (requests.RequestException, csv.Error) as exc:
        if strict:
            raise SourceFetchError(f"Sea ice fetch failed for {hemisphere}: {exc}") from exc
        return []
    if readings:
        assert_freshness(readings[-1].date, "sea_ice", max_age_days=5)
        if valid_capture:
            _bind_nsidc_comparison(readings, complete_dates, url, csv_text)
    return readings


def _bind_nsidc_comparison(
    readings: list[SeaIceReading], complete_dates: set[str], url: str, csv_text: str,
) -> None:
    """Retain the exact comparison of a complete, ordered daily archive."""
    latest = readings[-1]
    observed = date.fromisoformat(latest.date)
    if not NSIDC_DAILY_START <= observed < datetime.now(UTC).date():
        return
    daily_start = NSIDC_DAILY_START.isoformat()
    daily_dates = sum(row.date >= daily_start for row in readings)
    if daily_dates != (observed - NSIDC_DAILY_START).days + 1:
        return
    month_and_day = latest.date[4:]
    comparison_rows = [row for row in readings if row.date[4:] == month_and_day]
    if any(row.date not in complete_dates for row in comparison_rows):
        return
    record = detect_record_low(readings)
    if record is None or record.previous_year < NSIDC_DAILY_START.year:
        return
    latest.capture = SeaIceCapture(
        source_url=url,
        source_product=f"nsidc.g02135_{latest.hemisphere.lower()}_daily",
        parsed_csv_sha256=sha256(csv_text.encode("utf-8")).hexdigest(),
        hemisphere=latest.hemisphere,
        current_date=latest.date,
        current_extent=latest.extent_million_km2,
        previous_date=f"{record.previous_year:04d}{month_and_day}",
        previous_extent=record.previous_extent,
        prior_same_date_samples=len(comparison_rows) - 1,
    )


def nsidc_record_capture(record: SeaIceRecord) -> SeaIceCapture | None:
    """Confirm the outgoing record still matches the parsed source comparison."""
    capture = record.capture
    if capture is None or record.source_leg is not None or record.hemisphere not in {"Arctic", "Antarctic"}:
        return None
    hemisphere = record.hemisphere.lower()
    expected_url = ARCTIC_URL if record.hemisphere == "Arctic" else ANTARCTIC_URL
    if (
        capture.source_url != expected_url or capture.source_product != f"nsidc.g02135_{hemisphere}_daily"
        or capture.hemisphere != record.hemisphere or capture.current_date != record.date
        or capture.current_extent != record.extent_million_km2
        or capture.previous_date != f"{record.previous_year:04d}{record.date[4:]}"
        or capture.previous_extent != record.previous_extent
        or capture.prior_same_date_samples != record.prior_same_date_samples
        or record.record_type != "lowest" or record.event_id != f"sea_ice_record_{hemisphere}_{record.date}"
    ):
        return None
    return capture


def detect_record_low(readings: list[SeaIceReading]) -> SeaIceRecord | None:
    """Check if the most recent reading is a record low for that calendar day.

    Compares the latest reading against all readings for the same
    month/day across all years in the dataset.
    """
    if not readings:
        return None

    latest = readings[-1]
    latest_date = datetime.strptime(latest.date, "%Y-%m-%d")
    target_month = latest_date.month
    target_day = latest_date.day

    # Find all readings for the same calendar day
    same_day_readings = []
    for r in readings:
        try:
            d = datetime.strptime(r.date, "%Y-%m-%d")
            if d.month == target_month and d.day == target_day and d.year != latest_date.year:
                same_day_readings.append(r)
        except ValueError:
            continue

    if not same_day_readings:
        return None

    # Find the previous record low
    prev_lowest = min(same_day_readings, key=lambda r: r.extent_million_km2)

    if latest.extent_million_km2 < prev_lowest.extent_million_km2:
        capture = latest.capture
        if capture is not None and any(
            reading.source_leg is not None or reading.hemisphere != latest.hemisphere
            or (reading.capture is not None and reading.capture is not capture)
            for reading in same_day_readings
        ):
            capture = None
        prev_year = int(prev_lowest.date.split("-")[0])
        record = SeaIceRecord(
            hemisphere=latest.hemisphere,
            extent_million_km2=latest.extent_million_km2,
            date=latest.date,
            record_type="lowest",
            previous_extent=prev_lowest.extent_million_km2,
            previous_year=prev_year,
            event_id=f"sea_ice_record_{latest.hemisphere.lower()}_{latest.date}",
            source_leg=latest.source_leg,
            capture=capture,
            prior_same_date_samples=len(same_day_readings) if capture is not None else None,
        )
        record.capture = nsidc_record_capture(record)
        if record.capture is None:
            record.prior_same_date_samples = None
        return record

    return None
