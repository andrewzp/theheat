"""Draft deduplication helpers."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from datetime import datetime, timedelta
from typing import Any
from src.data.places import draft_place_id

from src.orchestrator.common import _parse_iso_utc, _utc_now



def observed_report_delivery_held(state: Mapping[str, Any], kind: str, event_id: str) -> bool:
    """Match the source event to retained delivery evidence before paying to write."""
    from src.data.coastal_observed import KIND as COASTAL
    from src.data.rainfall_observed import KIND as RAINFALL
    from src.editorial.revisions import has_observed_report_delivery_record

    if kind not in (COASTAL, RAINFALL) or not isinstance(event_id, str) or not (identity := event_id.strip()):
        return False
    if has_observed_report_delivery_record(state, kind, identity):
        return True
    ledger = state.get("publish_ledger", {})
    posted = state.get("posted_events", [])
    histories = (ledger if isinstance(ledger, dict) else (), posted if isinstance(posted, list) else ())
    # The existing sender recognizes legacy whitespace aliases. A matching
    # key is delivery evidence even when its draft has left retention.
    return any(isinstance(key, str) and key.strip() == identity for keys in histories for key in keys)


def _same_place(draft: dict, city: str, place_id: str, resolved_place_id: str | None) -> bool:
    if not place_id and draft.get("city") != city:
        return False
    existing = resolved_place_id if resolved_place_id is not None else draft_place_id(draft)
    return existing == place_id


def _same_day_already_posted(drafts: list[dict], city: str, tweet_date: str, *, place_id: str = "", resolved_place_ids: tuple[str, ...] | None = None) -> bool:
    """True if a posted draft exists for this (city, tweet_date) tuple."""
    if not city or not tweet_date:
        return False
    for i, d in enumerate(drafts):
        if (
            _same_place(d, city, place_id, resolved_place_ids[i] if resolved_place_ids is not None else None)
            and d.get("tweet_date") == tweet_date
            and d.get("status") == "posted"
        ):
            return True
    return False


def _same_day_pending_matches(
    drafts: list[dict], city: str, tweet_date: str, *, place_id: str = "", resolved_place_ids: tuple[str, ...] | None = None
) -> Iterator[tuple[int, dict]]:
    if not city or not tweet_date:
        return
    for i, d in enumerate(drafts):
        if (
            _same_place(d, city, place_id, resolved_place_ids[i] if resolved_place_ids is not None else None)
            and d.get("tweet_date") == tweet_date
            and d.get("status") == "pending"
        ):
            yield i, d


def _same_day_pending_collision(
    drafts: list[dict], city: str, tweet_date: str, *, place_id: str = "", resolved_place_ids: tuple[str, ...] | None = None
) -> tuple[int, dict] | None:
    """Return the first pending same-place/day match, if any."""
    return next(_same_day_pending_matches(
        drafts, city, tweet_date, place_id=place_id, resolved_place_ids=resolved_place_ids
    ), None)


def _posted_city_within_days(drafts: list[dict], city: str, days: int, *, place_id: str = "", at: datetime | None = None, resolved_place_ids: tuple[str, ...] | None = None) -> bool:
    """True if any posted draft for this city exists within the last N days."""
    if not city:
        return False
    if at is not None and (at.tzinfo is None or at.utcoffset() != timedelta(0)):
        raise ValueError("aware_utc_clock_required")
    cutoff = (at if at is not None else _utc_now()) - timedelta(days=days)
    for i, d in enumerate(drafts):
        if not _same_place(d, city, place_id, resolved_place_ids[i] if resolved_place_ids is not None else None):
            continue
        if d.get("status") != "posted":
            continue
        ts = _parse_iso_utc(
            d.get("posted_at") or d.get("updated_at") or d.get("created_at")
        )
        if ts and ts >= cutoff:
            return True
    return False


__all__ = [
    "_posted_city_within_days",
    "_same_day_already_posted",
    "_same_day_pending_collision",
]
