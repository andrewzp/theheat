"""Bind one observed Reno phase to its current source, copy and episode."""

from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timedelta
import os
import re

from src.data import arpae_reno as river
from src.editorial import observed_scope as scope
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

KIND = scope.ARPAE_RENO_KIND
SOURCE = "arpae_reno_flood"
AUTO_DELAY = timedelta(minutes=1)
is_family = scope.is_arpae_reno


def enabled() -> bool:
    return (scope.enabled() and os.environ.get(scope.ARPAE_RENO_FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def scheduled_drafting_allowed(bot_state: Mapping | None) -> bool:
    from src.editorial.approval import autoship_on_critic_pass_enabled
    from src.editorial.publication import automatic_publication_policy

    return (enabled() and autoship_on_critic_pass_enabled()
            and automatic_publication_policy(bot_state)["enabled"])


def event_id(phase: river.Phase) -> str:
    return f"{scope.ARPAE_RENO_PREFIX}{river.STATION_CODE}_{phase.start:%Y%m%dT%H%MZ}"


def reading_stamp(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def _retained(phase: river.Phase) -> dict:
    return {
        "below_before_at": reading_stamp(phase.points[0].at),
        "quarter_hour_heights_cm": [row.cm for row in phase.points],
        "latest": [reading_stamp(phase.latest.at), phase.latest.cm],
        "retrieved_at": phase.retrieved_at.isoformat(),
        "catalogue_sha256": phase.catalogue_sha256,
        "sensors_sha256": phase.sensors_sha256,
        "series_sha256": phase.series_sha256,
    }


def _cm(value: object) -> int:
    if type(value) is not int or not -2000 <= value <= 4000:
        raise river.RenoHeld("reno_invalid_retained_height")
    return value


def _decode(value: object) -> river.Phase:
    if not isinstance(value, dict):
        raise river.RenoHeld("reno_bundle_invalid")
    try:
        start = river.parse_time(value["below_before_at"])
        heights = value["quarter_hour_heights_cm"]
        latest_at, latest_cm = value["latest"]
        retrieved_at = river.utc(datetime.fromisoformat(value["retrieved_at"]))
        if not isinstance(heights, list) or not 3 <= len(heights) <= river.MAX_ROWS:
            raise ValueError
        hashes = [value[key] for key in ("catalogue_sha256", "sensors_sha256", "series_sha256")]
        if not all(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) for digest in hashes):
            raise ValueError
        points = tuple(river.Reading(start + i * river.STEP, _cm(cm)) for i, cm in enumerate(heights))
        latest = river.Reading(river.parse_time(latest_at), _cm(latest_cm))
        river.qualify_warrant(points, latest, retrieved_at)
        phase = river.Phase(points, latest, retrieved_at, hashes[0], hashes[1], hashes[2])
        if _retained(phase) == value:
            return phase
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        pass
    raise river.RenoHeld("reno_bundle_invalid")


def build_bundle(phase: river.Phase) -> StoryBundle:
    retained = _retained(phase)
    phase = _decode(retained)
    return StoryBundle(
        signal_kind=KIND, country="IT", where="Gandazzolo near Bologna, Italy",
        when=phase.receded.isoformat(), event_id=event_id(phase),
        headline_metric={"label": "peak_observed_gauge_excess", "value": phase.peak_cm - river.THRESHOLD_CM, "unit": "cm"},
        current_facts=[
            {"label": "river", "value": "Reno"},
            {"label": "gauge_id", "value": river.STATION_CODE},
            {"label": "local_second_threshold_cm_above_datum", "value": river.THRESHOLD_CM},
            {"label": "observed_at_or_above_span_minutes", "value": int(phase.span.total_seconds()) // 60},
            {"label": "first_sample_below_at_utc", "value": reading_stamp(phase.receded)},
            {"label": "public_source_url", "value": river.SOURCE_URL},
            {"label": "open_data_catalogue_url", "value": river.CATALOGUE_URL},
            {"label": "source_licence_url", "value": river.LICENSE_URL},
        ],
        historical_context={"scope": "Same gauge and datum. A sampled span, with no exact crossing time, record or impact claim."},
        raw_signal_dump={"report_schema": scope.ARPAE_RENO_SCHEMA, "source_product": scope.ARPAE_RENO_PRODUCT,
                         "evidence": retained},
    )


def validate_bundle(bundle: object) -> river.Phase:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    phase = _decode(raw.get("evidence") if isinstance(raw, dict) else None)
    if fingerprint(payload) != fingerprint(build_bundle(phase).to_dict()):
        raise river.RenoHeld("reno_bundle_changed")
    return phase


def span_label(phase: river.Phase) -> str:
    hours, minutes = divmod(int(phase.span.total_seconds()) // 60, 60)
    return f"{hours} hours {minutes} minutes" if minutes else f"{hours} hours"


def body(phase: river.Phase) -> str:
    return (f"Near Bologna, Italy’s Reno River logged {span_label(phase)} of readings at or above its second "
            f"flood threshold, peaking {phase.peak_cm - river.THRESHOLD_CM} cm above it, Arpae data show.")


def claims_hold(text: object, bundle: StoryBundle | dict, *, require_source: bool = False) -> str | None:
    try:
        claim = body(validate_bundle(bundle))
        if text == f"{claim}\n{river.SOURCE_URL}" or not require_source and text == claim:
            return None
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "reno_bundle_invalid"
    return "reno_copy_outside_supported_claim"


def episode_hold(bundle: StoryBundle | dict, prior_drafts: Iterable[dict]) -> str | None:
    try:
        phase = validate_bundle(bundle)
        for draft in prior_drafts:
            if (draft.get("status") not in ("pending", "approved", "posted")
                    or draft.get("event_id") == event_id(phase)
                    or not is_family({"signal_kind": draft.get("type"), "event_id": draft.get("event_id")})):
                continue
            earlier = validate_bundle(draft["review_context"]["two_bot"]["bundle"])
            if phase.points[0].at < earlier.receded:
                return "reno_episode_already_retained"
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "reno_episode_history_unavailable"
    return None


def _fresh(phase: river.Phase, now: datetime, delay: timedelta) -> bool:
    now = river.utc(now)
    return phase.retrieved_at <= now and now + delay - phase.receded <= river.MAX_AGE


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "reno_route_disabled"
    try:
        phase = validate_bundle(bundle)
        if automatic_text_hold(f"{body(phase)}\n{river.SOURCE_URL}"):
            return "reno_copy_unqualified"
        if not _fresh(phase, now(), minimum_delay):
            return "reno_stale_or_future"
        current = river.fetch_phase(now) if live else phase
        if (current.points != phase.points or current.latest.at < phase.latest.at
                or current.latest.at == phase.latest.at and current.latest != phase.latest):
            return "reno_source_changed"
        if not _fresh(current, now(), minimum_delay):
            return "reno_stale_or_future"
        if not enabled():
            return "reno_route_disabled"
    except river.RenoHeld as exc:
        return str(exc)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "reno_bundle_invalid"
    return None


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool = False,
               prior_drafts: Iterable[dict] = ()) -> str | None:
    context = draft.get("review_context")
    two_bot = context.get("two_bot") if isinstance(context, dict) else None
    bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
    if not is_family({"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}) and not is_family(bundle):
        return None
    if (draft.get("type") != KIND or not isinstance(bundle, dict) or bundle.get("signal_kind") != KIND
            or draft.get("event_id") != bundle.get("event_id")):
        return "reno_draft_identity_changed"
    return (claims_hold(draft.get("text"), bundle, require_source=True) or episode_hold(bundle, prior_drafts)
            or source_hold(bundle, now=now, live=live))
