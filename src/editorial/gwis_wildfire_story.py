"""The scheduled wildfire claim is a current, attributed GWIS area estimate."""

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
import os

from src.data import gwis_wildfire_area as area
from src.editorial import observed_scope as scope
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

SOURCE = "gwis_wildfire_area"
KIND = scope.GWIS_KIND
AUTO_DELAY = timedelta(minutes=1)
BARBADOS_KM2 = 431
BARBADOS_SOURCE = "https://data.un.org/legacy/en/iso/bb.html"
GWIS_CREDIT = "Copernicus Global Wildfire Information System"
GDACS_CREDIT = "Global Disaster Awareness and Coordination System, GDACS"
is_family = scope.is_gwis_wildfire


def enabled() -> bool:
    return (scope.enabled() and os.environ.get(scope.GWIS_FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def place(estimate: area.AreaEstimate) -> str:
    labels = ["the " + name if code == "CAF" else name for _, code, name in estimate.episode.countries]
    if len(labels) == 1:
        return labels[0]
    if len(labels) == 2:
        return " and ".join(labels)
    return ", ".join(labels[:-1]) + ", and " + labels[-1]


def build_bundle(estimate: area.AreaEstimate) -> StoryBundle:
    witness = area.evidence(estimate)
    estimate = area.restore(witness)
    event = estimate.episode
    return StoryBundle(
        signal_kind=KIND, event_id=event.event_id, where=place(estimate),
        when=event.latest_detection_day.date().isoformat(),
        headline_metric={"label": "estimated_wildfire_affected_area_km2", "value": float(estimate.area_km2), "unit": "km²"},
        current_facts=[
            {"label": "source", "value": GWIS_CREDIT},
            {"label": "distribution_source", "value": GDACS_CREDIT},
            {"label": "latest_detection_utc_day", "value": event.latest_detection_day.date().isoformat()},
            {"label": "source_update_utc", "value": event.updated_at.isoformat()},
            {"label": "countries_listed_for_affected_area", "value": [x[2] for x in event.countries]},
            {"label": "public_source_url", "value": event.report_url},
        ],
        historical_context={"comparison": "Barbados surface area", "surface_area_km2": BARBADOS_KM2,
                            "source_url": BARBADOS_SOURCE},
        raw_signal_dump={"report_schema": scope.GWIS_SCHEMA, "source_product": scope.GWIS_PRODUCT,
                         "evidence_type": "satellite_affected_area_estimate", "evidence": witness},
    )


def validate_bundle(bundle: object) -> area.AreaEstimate:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    if not isinstance(payload, dict):
        raise area.GwisAreaHeld("gwis_story_evidence_invalid")
    raw = payload.get("raw_signal_dump")
    estimate = area.restore(raw.get("evidence") if isinstance(raw, dict) else None)
    if fingerprint(build_bundle(estimate).to_dict()) != fingerprint(payload):
        raise area.GwisAreaHeld("gwis_bundle_changed")
    return estimate


def body(estimate: area.AreaEstimate) -> str:
    return f"Wildfires affected an area larger than Barbados in {place(estimate)}, Copernicus estimates."


def claims_hold(text: str, bundle: StoryBundle | dict, *, require_source: bool = False) -> str | None:
    try:
        estimate = validate_bundle(bundle)
        expected = body(estimate)
        if text == f"{expected}\n{estimate.episode.report_url}" or (not require_source and text == expected):
            return None
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return "gwis_story_evidence_invalid"
    return "gwis_copy_outside_area_estimate"


def retained_events(drafts: Iterable[dict]) -> set[str]:
    return {draft["event_id"] for draft in drafts if isinstance(draft.get("event_id"), str)
            and draft.get("status") in {"pending", "approved", "posted"}}


def nomination_hold(bundle: StoryBundle, drafts: Iterable[dict]) -> str | None:
    if bundle.event_id in retained_events(drafts):
        return "gwis_event_already_retained"
    return None


def _fresh(estimate: area.AreaEstimate, now: datetime, delay: timedelta) -> bool:
    from src.editorial.approval import autoship_max_age_hours

    episode = estimate.episode
    return (now >= estimate.captured_at
            and now + delay - episode.updated_at <= area.MAX_UPDATE_AGE
            and now + delay - episode.latest_detection_day <= min(
                area.MAX_DETECTION_DAY_AGE, timedelta(hours=autoship_max_age_hours()),
            ))


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "gwis_route_disabled"
    try:
        estimate = validate_bundle(bundle)
        if not _fresh(estimate, now(), minimum_delay):
            return "gwis_source_stale_or_future"
        if automatic_text_hold(f"{body(estimate)}\n{estimate.episode.report_url}"):
            return "gwis_copy_unqualified"
        if live:
            area.recheck(estimate, now)
        if not enabled():
            return "gwis_route_disabled"
        if not _fresh(estimate, now(), minimum_delay):
            return "gwis_source_stale_or_future"
    except area.GwisAreaHeld as exc:
        return str(exc)
    except (TypeError, ValueError, KeyError, OverflowError, RecursionError):
        return "gwis_story_evidence_invalid"
    return None


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool = False,
               prior_drafts: Iterable[dict] = ()) -> str | None:
    context = draft.get("review_context")
    checks = context.get("two_bot") if isinstance(context, dict) else None
    bundle = checks.get("bundle") if isinstance(checks, dict) else None
    if not is_family({"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}) and not is_family(bundle):
        return None
    if (not isinstance(bundle, dict) or draft.get("type") != KIND or bundle.get("signal_kind") != KIND
            or draft.get("event_id") != bundle.get("event_id")):
        return "gwis_draft_identity_changed"
    if any(row.get("event_id") == draft["event_id"] and row.get("status") in {"pending", "approved", "posted"}
           and (not draft.get("id") or row.get("id") != draft["id"]) for row in prior_drafts):
        return "gwis_event_already_retained"
    return (claims_hold(draft.get("text", ""), bundle, require_source=True)
            or source_hold(bundle, now=now, live=live))
