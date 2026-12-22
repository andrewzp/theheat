"""Source-owned South Pacific cyclone position and historical comparison."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
import os
import re

from src.data import cyclone_rarity as rarity, jtwc
from src.data.cyclone_wind import decode_wind_analysis, wind_instant
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.observed_scope import (
    JTWC_POSITION_KIND as KIND, JTWC_POSITION_PRODUCT as PRODUCT, JTWC_POSITION_SCHEMA as SCHEMA,
    enabled as observed_enabled, is_jtwc_position as is_family,
)
from src.editorial.revisions import fingerprint
from src.state_schema import CycloneWindObservation
from src.two_bot.types import StoryBundle

FLAG = "THEHEAT_JTWC_SOUTH_PACIFIC_AUTOMATIC_TEXT"
AUTO_DELAY = timedelta(minutes=1)
_MONTHS = "January February March April May June July August September October November December".split()
_INVALID = "jtwc_position_bundle_invalid"


def enabled() -> bool:
    from src.editorial.approval import autoship_on_critic_pass_enabled

    return (observed_enabled() and os.environ.get(FLAG) == "1" and autoship_on_critic_pass_enabled()
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule" and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def build_bundle(observation: rarity.ObservedCyclone) -> StoryBundle:
    wind, center, comparison = observation.wind, observation.center, observation.comparison
    return StoryBundle(
        signal_kind=KIND, event_id=rarity.event_id(observation), where="South Pacific", when=wind.analyzed_at,
        headline_metric={"label": "estimated_one_minute_sustained_wind", "value": wind.wind_kt, "unit": "knots"},
        current_facts=[
            {"label": "cyclone", "value": observation.name},
            {"label": "source", "value": "Joint Typhoon Warning Center"},
            {"label": "public_source_url", "value": wind.product_url},
            {"label": "analyzed_center", "value": asdict(center)},
        ],
        historical_context={
            "month_name": _MONTHS[comparison.month - 1], **asdict(comparison), "source_url": rarity.ARCHIVE_URL,
            "strictly_east_of_longitude_w": rarity.LONGITUDE_BOUNDARY_W, "minimum_wind_kt": rarity.MIN_WIND_KT,
            "scope": "Original JTWC positions in NOAA IBTrACS main tropical tracks; one count per storm and month.",
        },
        raw_signal_dump={"report_schema": SCHEMA, "source_product": PRODUCT, "evidence": {
            "name": observation.name, "wind": asdict(wind), "center": asdict(center),
        }},
    )


def validate_bundle(bundle: StoryBundle | dict) -> rarity.ObservedCyclone:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    evidence = raw.get("evidence") if isinstance(raw, dict) else None
    if not isinstance(evidence, dict) or set(evidence) != {"name", "wind", "center"}:
        raise ValueError(_INVALID)
    name, position = evidence["name"], evidence["center"]
    wind = decode_wind_analysis(evidence["wind"])
    if (not isinstance(name, str) or not re.fullmatch(r"[A-Z][A-Za-z-]{1,23}", name)
            or wind is None or wind.source != "jtwc" or not wind.storm_id.endswith("P")
            or wind.wind_kt < rarity.MIN_WIND_KT
            or not isinstance(position, dict) or set(position) != {"lat", "lon", "accuracy_nm"}):
        raise ValueError(_INVALID)
    lat, lon, accuracy = position["lat"], position["lon"], position["accuracy_nm"]
    analyzed, issued = wind_instant(wind.analyzed_at), wind_instant(wind.issued_at)
    if (type(lat) is not float or type(lon) is not float or type(accuracy) is not int
            or not -60 <= lat < 0 or not -180 <= lon < 0 or not 0 < accuracy <= 300
            or analyzed is None or issued is None):
        raise ValueError(_INVALID)
    center = jtwc.SouthernPacificCenter(lat, lon, accuracy)
    if wind.product_url != jtwc.southern_warning_url(wind.storm_id, issued) or not rarity.safely_east(center):
        raise ValueError(_INVALID)
    observation = rarity.ObservedCyclone(name, center, wind, rarity.month_comparison(analyzed.date()))
    if fingerprint(build_bundle(observation).to_dict()) != fingerprint(payload):
        raise ValueError(_INVALID)
    return observation


def expected_text(bundle: StoryBundle | dict) -> str:
    observation = validate_bundle(bundle)
    wind, compare = observation.wind, observation.comparison
    text = (f"Cyclone {observation.name} had {wind.wind_kt}-knot winds and a center east of {rarity.LONGITUDE_BOUNDARY_W}°W, "
            f"JTWC estimates. In NOAA’s {compare.first_year}–{compare.last_year} South Pacific sample, {compare.eastern_count} "
            f"of {compare.storm_count} {_MONTHS[compare.month - 1]} storms had centers there with winds of at least "
            f"{rarity.MIN_WIND_KT} knots.")
    if automatic_text_hold(text):
        raise ValueError("jtwc_position_copy_exceeds_cap")
    return text


def claims_hold(text: str, bundle: StoryBundle | dict) -> str | None:
    try:
        expected = expected_text(bundle)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return _INVALID
    return None if text == expected else "jtwc_position_copy_changed"


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool,
                history: dict[str, list[CycloneWindObservation]] | None = None,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "jtwc_position_route_disabled"
    try:
        original = validate_bundle(bundle)
        current = now()
        analyzed = wind_instant(original.wind.analyzed_at)
        issued = wind_instant(original.wind.issued_at)
        if (analyzed is None or issued is None or current.utcoffset() is None or issued > current
                or current.astimezone(UTC) + minimum_delay - analyzed > rarity.MAX_ANALYSIS_AGE):
            return "jtwc_current_position_expired"
        if (history is not None or live) and not rarity.retained_position(original.wind, history):
            return "jtwc_position_revision_held"
        if live:
            advisory = jtwc.current_southern_warning(original.wind.product_url)
            if advisory is None or rarity.assess(advisory, now=now() + minimum_delay) != original:
                return "jtwc_position_source_changed"
        return None if enabled() else "jtwc_position_route_disabled"
    except rarity.ComparisonHeld as exc:
        return str(exc)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return _INVALID


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool,
               history: dict[str, list[CycloneWindObservation]]) -> str | None:
    context = draft.get("review_context")
    checks = context.get("two_bot") if isinstance(context, dict) else None
    retained = checks.get("bundle") if isinstance(checks, dict) else None
    outer = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
    if not (is_family(outer) or is_family(retained)):
        return None
    if not isinstance(history, dict):
        return "jtwc_position_revision_held"
    approval = draft.get("approval_binding")
    if isinstance(approval, dict) and approval.get("mode") != "auto":
        return "jtwc_position_wrong_publication_route"
    if (not isinstance(retained, dict) or draft.get("type") != KIND or retained.get("signal_kind") != KIND
            or retained.get("event_id") != draft.get("event_id") or not isinstance(draft.get("text"), str)):
        return "jtwc_position_draft_identity_changed"
    return claims_hold(draft["text"], retained) or source_hold(retained, now=now, live=live, history=history)
