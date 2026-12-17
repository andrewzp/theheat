"""Observed São Paulo floods from the municipality's scoped public bulletin."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from decimal import Decimal
import os
import re

from src.data import cge_flood_bulletin as cge
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.observed_scope import (
    CGE_FLAG as FLAG,
    CGE_KIND as KIND,
    CGE_PREFIX as PREFIX,
    CGE_PRODUCT as PRODUCT,
    CGE_SCHEMA as SCHEMA,
    enabled as observed_only,
    is_cge_flood as is_family,
)
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

SOURCE = "cge_flood_bulletin"
AUTO_DELAY = timedelta(minutes=1)
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December")


def enabled() -> bool:
    return observed_only() and os.environ.get(FLAG) == "1"


def _retained(report: cge.FloodBulletin) -> dict:
    return {
        "article_id": report.article_id, "edition_sha256": report.article_sha256,
        "issued_at": report.issued_at.isoformat(), "observed_through": report.observed_through.isoformat(),
        "citywide_mm": str(report.citywide_mm), "monthly_normal_mm": str(report.monthly_normal_mm),
        "confirmed_waterways": list(report.confirmed_waterways),
    }


def _depth(value: object) -> Decimal:
    if not isinstance(value, str) or re.fullmatch(r"(?:0|[1-9][0-9]{0,2})\.[0-9]", value) is None:
        raise cge.BulletinHeld("cge_retained_depth_invalid")
    return Decimal(value)


def _local(value: object) -> datetime:
    if not isinstance(value, str) or len(value) != 25:
        raise cge.BulletinHeld("cge_retained_time_invalid")
    moment = datetime.fromisoformat(value)
    if moment.utcoffset() is None:
        raise cge.BulletinHeld("cge_retained_time_invalid")
    return moment.astimezone(cge.LOCAL_TZ)


def _decode(retained: object) -> cge.FloodBulletin:
    if not isinstance(retained, dict):
        raise cge.BulletinHeld("cge_retained_evidence_missing")
    ident, digest, names = (retained.get(key) for key in ("article_id", "edition_sha256", "confirmed_waterways"))
    if (type(ident) is not int or not 1 <= ident <= 99_999_999 or not isinstance(digest, str)
            or re.fullmatch(r"[a-f0-9]{64}", digest) is None or not isinstance(names, list)
            or not 2 <= len(names) <= cge.MAX_WATERWAYS
            or not all(isinstance(name, str) and 1 <= len(name) <= 68
                       and any(name.startswith(prefix) for prefix in ("Rio ", "Córrego ", "rio ", "córrego "))
                       and all(char.isalpha() or char in " '-" for char in name) for name in names)):
        raise cge.BulletinHeld("cge_retained_identity_invalid")
    issue, cutoff = (_local(retained.get(key)) for key in ("issued_at", "observed_through"))
    rain, normal = (_depth(retained.get(key)) for key in ("citywide_mm", "monthly_normal_mm"))
    if (cutoff.minute or cutoff.second or issue.second or cutoff.date() != issue.date() or cutoff > issue
            or normal <= 0 or 3 * rain < normal or len({name.casefold() for name in names}) != len(names)):
        raise cge.BulletinHeld("cge_retained_comparison_invalid")
    report = cge.FloodBulletin(ident, issue, cutoff, rain, normal, tuple(names), digest)
    if _retained(report) != retained:
        raise cge.BulletinHeld("cge_retained_identity_changed")
    return report


def _event_id(report: cge.FloodBulletin) -> str:
    return f"{PREFIX}{report.observed_through:%Y%m%d}"


def build_bundle(report: cge.FloodBulletin) -> StoryBundle:
    retained = _retained(report)
    _decode(retained)
    count = len(report.confirmed_waterways)
    facts = {
        "citywide_precipitation_mm": float(report.citywide_mm),
        "observation_cutoff_local": report.observed_through.isoformat(),
        "usual_full_month_mm": float(report.monthly_normal_mm),
        "usual_full_month_percent": report.usual_month_percent,
        "confirmed_overflow_waterways": list(report.confirmed_waterways),
        "official_source": "São Paulo CGE",
        "public_source_url": report.source_url,
    }
    return StoryBundle(
        signal_kind=KIND, where="São Paulo, Brazil", country="BR",
        when=report.observed_through.isoformat(), event_id=_event_id(report),
        headline_metric={"label": "confirmed_overflows", "value": count, "unit": "waterways"},
        current_facts=[{"label": key, "value": value} for key, value in facts.items()],
        historical_context={
            "comparator": "The CGE citywide average for a full month of the same name.",
            "scope": "Rain through the stated local cutoff and named overflows in one municipal report.",
        },
        raw_signal_dump={"report_schema": SCHEMA, "source_product": PRODUCT, "evidence": retained},
    )


def validate_bundle(bundle: object) -> cge.FloodBulletin:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    if not isinstance(raw, dict):
        raise cge.BulletinHeld("cge_retained_evidence_missing")
    report = _decode(raw.get("evidence"))
    if fingerprint(payload) != fingerprint(build_bundle(report).to_dict()):
        raise cge.BulletinHeld("cge_bundle_changed")
    return report


def _body(report: cge.FloodBulletin) -> str:
    local = report.observed_through
    stamp = f"{_MONTHS[local.month - 1]} {local.day}"
    clock = f"{local.hour % 12 or 12} {'a.m.' if local.hour < 12 else 'p.m.'}"
    return (f"At least {len(report.confirmed_waterways)} waterways overflowed in São Paulo on {stamp}. "
            f"By {clock}, citywide rain reached {report.citywide_mm} mm, "
            f"{report.usual_month_percent}% of a typical {_MONTHS[local.month - 1]} total, the city reports.")


def expected_body(bundle: StoryBundle | dict) -> str:
    return _body(validate_bundle(bundle))


def claims_hold(text: str, bundle: StoryBundle | dict) -> str | None:
    try:
        return None if text == expected_body(bundle) else "cge_copy_outside_supported_claim"
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "cge_bundle_invalid"


def episode_hold(bundle: StoryBundle | dict, drafts: Iterable[dict]) -> str | None:
    try:
        report = validate_bundle(bundle)
        for draft in drafts:
            if draft.get("status") not in ("pending", "approved", "posted") or draft.get("event_id") == _event_id(report):
                continue
            outer = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
            if is_family(outer):
                prior = validate_bundle(draft["review_context"]["two_bot"]["bundle"])
                if abs(prior.observed_through.date() - report.observed_through.date()) <= timedelta(days=1):
                    return "cge_recent_city_flood"
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "cge_episode_history_unavailable"
    return None


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "cge_observed_route_disabled"
    try:
        report = validate_bundle(bundle)
        moment = now()
        if (moment.utcoffset() is None or moment < report.issued_at
                or moment.astimezone(cge.LOCAL_TZ).date() <= report.observed_through.date()
                or moment + minimum_delay - report.observed_through > cge.MAX_AGE):
            return "cge_observation_stale_or_future"
        if automatic_text_hold(_body(report)):
            return "cge_supported_copy_exceeds_cap"
        if live and cge.fetch_completed_bulletin(now, local_day=report.observed_through.date()) != report:
            return "cge_source_changed"
        if not enabled():
            return "cge_observed_route_disabled"
    except cge.BulletinHeld as hold:
        return str(hold)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "cge_bundle_invalid"
    return None


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool,
               prior_drafts: Iterable[dict] = ()) -> str | None:
    context = draft.get("review_context")
    checks = context.get("two_bot") if isinstance(context, dict) else None
    bundle = checks.get("bundle") if isinstance(checks, dict) else None
    outer = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
    if not (is_family(outer) or is_family(bundle)):
        return None
    if (not isinstance(bundle, dict) or draft.get("type") != KIND or bundle.get("signal_kind") != KIND
            or draft.get("event_id") != bundle.get("event_id") or not isinstance(draft.get("text"), str)):
        return "cge_draft_identity_changed"
    return (claims_hold(draft["text"], bundle) or episode_hold(bundle, prior_drafts)
            or source_hold(bundle, now=now, live=live))
