"""Source-bound text for a statewide Mato Grosso do Sul flood assessment."""
from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta, timezone
import os
import re

from src.data import mato_grosso_flood as source
from src.data._bulletin_http import MATO_GROSSO_ARTICLE
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.observed_scope import (
    MATO_FLOOD_FLAG as FLAG,
    MATO_FLOOD_KIND as KIND,
    MATO_FLOOD_PREFIX as PREFIX,
    MATO_FLOOD_PRODUCT as PRODUCT,
    MATO_FLOOD_SCHEMA as SCHEMA,
    enabled as observed_only,
    is_mato_grosso_flood as is_family,
)
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

SOURCE = "mato_grosso_flood"
AUTO_DELAY = timedelta(minutes=1)
_EPISODE_WINDOW = timedelta(days=3)
_DIGEST = re.compile(r"[0-9a-f]{64}")


def enabled() -> bool:
    return observed_only() and os.environ.get(FLAG) == "1"


def _retained(report: source.Report) -> dict:
    return {
        "article_id": report.entry.article_id,
        "url": report.entry.url,
        "published_at": report.entry.published_at.isoformat(),
        "municipalities_affected": report.municipalities_affected,
        "municipalities_in_emergency": report.municipalities_in_emergency,
        "body_sha256": report.body_sha256,
    }


def _decode(raw: object) -> source.Report:
    if not isinstance(raw, dict):
        raise source.ReportHeld("mato_retained_evidence_missing")
    ident, url, day, affected, emergency, digest = (
        raw.get("article_id"), raw.get("url"), raw.get("published_at"), raw.get("municipalities_affected"),
        raw.get("municipalities_in_emergency"), raw.get("body_sha256"),
    )
    if (type(ident) is not int or not 1 <= ident <= 999_999_999 or not isinstance(url, str)
            or not MATO_GROSSO_ARTICLE.fullmatch(url) or not isinstance(day, str) or len(day) != 25
            or type(affected) is not int or type(emergency) is not int
            or not 25 <= emergency <= affected <= source.TOTAL_MUNICIPALITIES
            or not isinstance(digest, str) or not _DIGEST.fullmatch(digest)):
        raise source.ReportHeld("mato_retained_evidence_invalid")
    published = datetime.fromisoformat(day)
    if published.utcoffset() != timedelta(0):
        raise source.ReportHeld("mato_retained_clock_invalid")
    report = source.Report(source.FeedEntry(ident, url, published.astimezone(timezone.utc)),
                           affected, emergency, digest)
    if _retained(report) != raw:
        raise source.ReportHeld("mato_retained_evidence_changed")
    return report


def event_id(report: source.Report) -> str:
    return f"{PREFIX}{report.entry.article_id}"


def build_bundle(report: source.Report) -> StoryBundle:
    evidence = _retained(report)
    _decode(evidence)
    facts = {
        "approximately_municipalities_with_damage": report.municipalities_affected,
        "municipalities_with_emergency_or_calamity_decrees": report.municipalities_in_emergency,
        "total_municipalities_in_state": source.TOTAL_MUNICIPALITIES,
        "municipality_count_source_url": source.MUNICIPALITY_COUNT_SOURCE,
        "report_published_at": report.entry.published_at.isoformat(),
        "official_source": "Mato Grosso do Sul state government",
        "public_source_url": report.source_link,
        "canonical_report_url": report.entry.url,
    }
    return StoryBundle(
        signal_kind=KIND, where="Mato Grosso do Sul, Brazil", country="BR",
        when=report.entry.published_at.isoformat(), event_id=event_id(report),
        headline_metric={"label": "municipalities_with_emergency_or_calamity_decrees",
                         "value": report.municipalities_in_emergency, "unit": "municipalities"},
        current_facts=[{"label": key, "value": value} for key, value in facts.items()],
        historical_context={"scope": "One dated state government damage assessment. The municipality counts overlap. "
                                    "The publication clock is not the onset time."},
        raw_signal_dump={"report_schema": SCHEMA, "source_product": PRODUCT, "evidence": evidence},
    )


def validate_bundle(bundle: object) -> source.Report:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    if not isinstance(raw, dict):
        raise source.ReportHeld("mato_retained_evidence_missing")
    report = _decode(raw.get("evidence"))
    if fingerprint(payload) != fingerprint(build_bundle(report).to_dict()):
        raise source.ReportHeld("mato_bundle_changed")
    return report


def _text(report: source.Report) -> str:
    return ("Brazil's Mato Grosso do Sul reports heavy rain damage in "
            f"about {report.municipalities_affected} of {source.TOTAL_MUNICIPALITIES} municipalities, "
            f"including {report.municipalities_in_emergency} under emergency or disaster declarations. "
            f"{report.source_link}")


def expected_text(bundle: StoryBundle | dict) -> str:
    return _text(validate_bundle(bundle))


def claims_hold(text: str, bundle: StoryBundle | dict) -> str | None:
    try:
        return None if text == expected_text(bundle) else "mato_copy_outside_supported_claim"
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "mato_bundle_invalid"


def episode_hold(bundle: StoryBundle | dict, drafts: Iterable[dict]) -> str | None:
    try:
        report = validate_bundle(bundle)
        for draft in drafts:
            if draft.get("status") not in {"pending", "approved", "posted"} or draft.get("event_id") == event_id(report):
                continue
            outer = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
            context = draft.get("review_context")
            checks = context.get("two_bot") if isinstance(context, dict) else None
            inner = checks.get("bundle") if isinstance(checks, dict) else None
            if is_family(outer) or is_family(inner):
                prior = validate_bundle(inner)
                if abs(report.entry.published_at - prior.entry.published_at) <= _EPISODE_WINDOW:
                    return "mato_recent_statewide_flood"
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "mato_episode_history_unavailable"
    return None


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "mato_observed_route_disabled"
    try:
        report = validate_bundle(bundle)
        current = now()
        published = report.entry.published_at
        if (current.utcoffset() is None or current < published
                or current + minimum_delay - published > source.MAX_AGE):
            return "mato_report_stale_or_future"
        if automatic_text_hold(_text(report)):
            return "mato_supported_copy_exceeds_cap"
        if live:
            if source.fetch_report(now) != report:
                return "mato_source_changed"
            if now() + minimum_delay - published > source.MAX_AGE:
                return "mato_report_stale_or_future"
        if not enabled():
            return "mato_observed_route_disabled"
    except source.ReportHeld as hold:
        return str(hold)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "mato_bundle_invalid"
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
        return "mato_draft_identity_changed"
    return (claims_hold(draft["text"], bundle) or episode_hold(bundle, prior_drafts)
            or source_hold(bundle, now=now, live=live))
