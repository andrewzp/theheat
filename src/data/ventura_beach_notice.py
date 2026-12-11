"""Qualified copy context for one exact retained official county notice."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from hashlib import sha256


URL = "https://rma.venturacounty.gov/ocean-water-quality-monitoring-report-beach-closures/"
PUBLISHER = "Ventura County Environmental Health Division"


@dataclass(frozen=True)
class BeachNotice:
    source_date: date
    published_at: datetime
    modified_at: datetime


# Claim scope comes from the visible December 1 notice. The precise clocks
# are article metadata. Neither provides a clock for flooding or closure.
# Revising this case requires reviewing the new body, even on the same date.
_VERIFIED_NOTICES = {
    "77c0a9634ed92f77b0431decbf297af9e6fff1b9b3b74f2b2cdb9a4d3e274d42": BeachNotice(
        source_date=date(2026, 12, 1),
        published_at=datetime(2026, 12, 2, 1, 0, 58, tzinfo=UTC),
        modified_at=datetime(2026, 12, 2, 1, 4, 22, tzinfo=UTC),
    ),
}


def qualified_notice(raw: bytes) -> BeachNotice:
    notice = _VERIFIED_NOTICES.get(sha256(raw).hexdigest())
    if notice is None:
        raise ValueError("county_notice_unqualified")
    return notice
