"""Build the small South Pacific JTWC comparison from a retained NOAA CSV."""

import argparse
import csv
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re


SOURCE_URL = "https://www.ncei.noaa.gov/products/international-best-track-archive"
FIRST_YEAR = 1980
ARCHIVE_LIMIT = 64 * 1024 * 1024
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "ibtracs-south-pacific-jtwc.json"
_FIELDS = {
    "SID", "ISO_TIME", "BASIN", "TRACK_TYPE", "NATURE", "USA_AGENCY", "IFLAG",
    "USA_WIND", "USA_LAT", "USA_LON",
}


def comparison(body: bytes, *, last_year: int) -> dict:
    if not 0 < len(body) <= ARCHIVE_LIMIT or not FIRST_YEAR <= last_year <= 2100:
        raise ValueError("ibtracs_archive_bounds")
    rows = csv.DictReader(StringIO(body.decode("utf-8"), newline=""))
    if rows.fieldnames is None or len(set(rows.fieldnames)) != len(rows.fieldnames) or not _FIELDS <= set(rows.fieldnames):
        raise ValueError("ibtracs_archive_columns")
    units = next(rows, None)
    if units is None or (units["USA_WIND"], units["USA_LAT"], units["USA_LON"]) != ("kts", "degrees_north", "degrees_east"):
        raise ValueError("ibtracs_archive_units")
    by_month: dict[int, dict[str, int]] = {month: {} for month in range(1, 13)}
    for row in rows:
        if None in row or any(row[column] is None for column in _FIELDS):
            raise ValueError("ibtracs_archive_record")
        iso = row["ISO_TIME"]
        year = iso[:4]
        if (not year.isdecimal() or not FIRST_YEAR <= int(year) <= last_year
                or (row["BASIN"], row["TRACK_TYPE"], row["NATURE"], row["USA_AGENCY"])
                != ("SP", "main", "TS", "jtwc_sh") or row["IFLAG"][:1] not in ("O", "V")
                or not row["USA_WIND"].isdecimal() or int(row["USA_WIND"]) < 35
                or not row["USA_LAT"].strip() or not row["USA_LON"].strip()):
            continue
        clock = datetime.strptime(iso, "%Y-%m-%d %H:%M:%S")
        sid = row["SID"]
        latitude, longitude = Decimal(row["USA_LAT"]), Decimal(row["USA_LON"])
        tenths = longitude * 10
        if (not re.fullmatch(r"[0-9]{7}[NS][0-9]{5}", sid) or not latitude.is_finite()
                or not longitude.is_finite() or not -90 <= latitude < 0 or not -180 <= longitude <= 180
                or tenths != tenths.to_integral_value()):
            raise ValueError("ibtracs_archive_position")
        east = int(tenths) % 3600
        positions = by_month[clock.month]
        positions[sid] = max(positions.get(sid, 0), east)

    return {
        "source_url": SOURCE_URL, "archive_sha256": sha256(body).hexdigest(),
        "format": "ibtracs-sp-jtwc-decimal-longitude-v1", "first_year": FIRST_YEAR, "last_year": last_year,
        "months": [sorted(by_month[month].values()) for month in range(1, 13)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--last-year", type=int, default=2025)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with args.csv.open("rb") as source:
        result = comparison(source.read(ARCHIVE_LIMIT + 1), last_year=args.last_year)
    data = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if args.check:
        if OUTPUT.read_text() != data:
            raise SystemExit("South Pacific cyclone comparison changed")
    else:
        OUTPUT.write_text(data)


if __name__ == "__main__":
    main()
