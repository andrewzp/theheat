"""Content and current-source gates for an observed INA river story."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from decimal import Decimal
import os
import re
from typing import Any

from src.data import ina_river as ina
from src.editorial.observed_scope import INA_EVENT_PREFIX as EVENT_PREFIX, INA_FLAG as FLAG
from src.editorial.observed_scope import INA_KIND as KIND, INA_SCHEMA as SCHEMA
from src.editorial.observed_scope import enabled as observed_enabled
from src.editorial.observed_scope import is_ina_river as is_family
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

SOURCE = "ina_river"
AUTO_DELAY = timedelta(minutes=1)
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def enabled() -> bool:
    return os.environ.get(FLAG) == "1" and observed_enabled()


def _compact_point(point: ina.INAPoint) -> dict:
    return {"id": point.observation_id, "timestart": point.observed_at.isoformat(),
            "timeupdate": point.revised_at.isoformat(), "height_m": str(point.gauge_height_m)}


def _evidence(series: ina.INASeries) -> dict:
    episode = series.episode
    return {"prior": _compact_point(series.prior), "current": _compact_point(series.current),
            "evacuation_level_m": str(series.evacuation_level_m), "retrieved_at": series.retrieved_at.isoformat(),
            "response_sha256": series.response_sha256,
            "episode": ({"last_below": _compact_point(episode.last_below),
                         "first_at_or_above": _compact_point(episode.first_at_or_above)} if episode else None)}


def _read_number(value: Any) -> Decimal:
    if not isinstance(value, str) or re.fullmatch(r"-?\d{1,3}(?:\.\d{1,3})?", value) is None:
        raise ina.INASourceHeld("ina_invalid_height")
    return ina._number(Decimal(value))


def _read_point(row: Any, *, now: datetime) -> ina.INAPoint:
    point = ina._object(row)
    return ina._point({
        "id": point.get("id"), "timestart": point.get("timestart"), "timeend": point.get("timestart"),
        "timeupdate": point.get("timeupdate"), "valor": _read_number(point.get("height_m")),
        "series_id": ina.SERIES_ID, "tipo": "puntual", "unit_id": ina.METER_UNIT_ID,
    }, now=now)


def _read_evidence(evidence: Any) -> ina.INASeries:
    evidence = ina._object(evidence)
    captured = ina._time(evidence.get("retrieved_at"))
    digest = evidence.get("response_sha256")
    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        raise ina.INASourceHeld("ina_invalid_capture_digest")
    prior = _read_point(evidence.get("prior"), now=captured)
    latest = _read_point(evidence.get("current"), now=captured)
    threshold = _read_number(evidence.get("evacuation_level_m"))
    if (latest.observed_at - prior.observed_at != ina.COMPARISON_SPAN
            or captured - latest.observed_at > ina.MAX_AGE
            or prior.observation_id == latest.observation_id):
        raise ina.INASourceHeld("ina_weekly_comparison_invalid")
    if (threshold <= 0 or latest.gauge_height_m - threshold < ina.MIN_EXCEEDANCE_M
            or latest.gauge_height_m <= prior.gauge_height_m):
        raise ina.INASourceHeld("ina_below_editorial_gate")
    episode = evidence.get("episode")
    if not isinstance(episode, dict):
        raise ina.INASourceHeld("ina_episode_boundary_unresolved")
    below = _read_point(episode.get("last_below"), now=captured)
    first = _read_point(episode.get("first_at_or_above"), now=captured)
    if (not timedelta(0) < first.observed_at - below.observed_at <= ina.MAX_SAMPLE_GAP
            or not latest.observed_at - ina.EPISODE_LOOKBACK <= below.observed_at < first.observed_at <= latest.observed_at
            or not below.gauge_height_m < threshold <= first.gauge_height_m
            or below.observation_id == first.observation_id
            or below.observed_at < prior.observed_at < first.observed_at
            or (prior.gauge_height_m < threshold and prior.observed_at > below.observed_at)):
        raise ina.INASourceHeld("ina_episode_boundary_changed")
    for identified in (below, first):
        for endpoint in (prior, latest):
            same_identity = (identified.observed_at == endpoint.observed_at
                             or identified.observation_id == endpoint.observation_id)
            if same_identity and identified != endpoint:
                raise ina.INASourceHeld("ina_conflicting_observations")
    reading = ina.INASeries(threshold, (prior, latest), captured, digest, ina.INAThresholdEpisode(below, first))
    if _evidence(reading) != evidence:
        raise ina.INASourceHeld("ina_evidence_changed")
    return reading


def _quantity(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _body(series: ina.INASeries) -> str:
    local = series.current.observed_at.astimezone(ina.STATION_CLOCK)
    date = f"{_MONTHS[local.month - 1]} {local.day}"
    return (f"The Paraguay River rose {_quantity(series.weekly_change_m)} m in a week at Puerto Pilcomayo, Argentina, "
            f"reaching {_quantity(series.exceedance_m)} m above the evacuation threshold on {date}.")


def _bundle(series: ina.INASeries, evidence: dict) -> StoryBundle:
    observed = series.current.observed_at
    assert series.episode is not None  # _read_evidence qualified the boundary.
    first = series.episode.first_at_or_above.observed_at
    return StoryBundle(
        signal_kind=KIND, where=f"{ina.STATION}, {ina.COUNTRY}", when=observed.isoformat(),
        event_id=f"{EVENT_PREFIX}{first:%Y%m%dT%H%M%S%fZ}",
        headline_metric={"label": "above_evacuation_threshold_m", "value": float(series.exceedance_m), "unit": "m"},
        current_facts=[
            {"label": "river", "value": ina.RIVER},
            {"label": "gauge_name", "value": ina.STATION},
            {"label": "observed_height_m", "value": float(series.current.gauge_height_m)},
            {"label": "evacuation_threshold_m", "value": float(series.evacuation_level_m)},
            {"label": "one_week_earlier_height_m", "value": float(series.prior.gauge_height_m)},
            {"label": "one_week_rise_m", "value": float(series.weekly_change_m)},
            {"label": "observation_time", "value": observed.isoformat()},
            {"label": "prior_observation_time", "value": series.prior.observed_at.isoformat()},
            {"label": "first_observed_at_or_above_threshold", "value": first.isoformat()},
            {"label": "source_name", "value": "Instituto Nacional del Agua / Prefectura Naval Argentina"},
            {"label": "public_source_url", "value": ina.PUBLIC_CITATION},
        ],
        historical_context={"scope": "Same gauge, exactly seven days apart. "
                            "Evacuation threshold is a gauge comparison, not impact, inundation depth or a record."},
        raw_signal_dump={"report_schema": SCHEMA, "source_url": ina.URL, "evidence": evidence},
    )


def build_bundle(series: ina.INASeries) -> StoryBundle:
    evidence = _evidence(series)
    return _bundle(_read_evidence(evidence), evidence)


def validate_bundle(value: StoryBundle | dict) -> ina.INASeries:
    payload = value if isinstance(value, dict) else value.to_dict()
    raw = ina._object(payload.get("raw_signal_dump"))
    evidence = ina._object(raw.get("evidence"))
    reading = _read_evidence(evidence)
    if fingerprint(_bundle(reading, evidence).to_dict()) != fingerprint(payload):
        raise ina.INASourceHeld("ina_bundle_changed")
    return reading


def expected_body(bundle: StoryBundle | dict) -> str:
    return _body(validate_bundle(bundle))


def claims_hold(text: str, bundle: StoryBundle | dict) -> str | None:
    # One compact, independently rederived claim. All existing paid safety,
    # factual and editorial checks still run on the unchanged resulting copy.
    try:
        reading = validate_bundle(bundle)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "ina_source_invalid"
    expected = _body(reading)
    if text.strip() not in (expected, f"{expected} {ina.PUBLIC_CITATION}", f"{expected}\n{ina.PUBLIC_CITATION}"):
        return "ina_copy_outside_supported_claim"
    return None


def bundle_failures(bundle: StoryBundle) -> list[str]:
    if not is_family(bundle):
        return []
    try:
        validate_bundle(bundle)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return ["ina_source_invalid"]
    return []


def episode_history_hold(
    bundle: StoryBundle | dict, drafts: Iterable[dict],
) -> str | None:
    """A corrected historical crossing cannot turn last day's flood into a new one."""
    if not is_family(bundle):
        return None
    incoming = bundle if isinstance(bundle, dict) else bundle.to_dict()
    try:
        series = validate_bundle(incoming)
        assert series.episode is not None
        reset = series.episode.last_below
        for draft in drafts:
            if (draft.get("type") != KIND or draft.get("status") not in {"pending", "posted"}
                    or draft.get("event_id") == incoming.get("event_id")):
                continue  # The normal draft and publication identity gates own exact repeats.
            previous = validate_bundle(draft["review_context"]["two_bot"]["bundle"])
            if (reset.observed_at <= previous.current.observed_at
                    or reset.gauge_height_m >= previous.evacuation_level_m):
                return "ina_prior_episode_not_reset"
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError, RecursionError):
        return "ina_episode_history_unavailable"
    return None


def source_hold(
    bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
    minimum_delay: timedelta = timedelta(),
) -> str | None:
    if not is_family(bundle):
        return None
    if not enabled():
        return "ina_observed_route_disabled"
    try:
        series = validate_bundle(bundle)
        clock = ina._clock(now())
        at = series.current.observed_at
        if clock < series.retrieved_at or clock + minimum_delay - at > ina.MAX_AGE:
            return "ina_observation_stale_or_missing"
        if live:
            fresh = ina.fetch_series(now, anchor=at)
            if (fresh.evacuation_level_m, fresh.prior, fresh.current, fresh.episode) != (
                    series.evacuation_level_m, series.prior, series.current, series.episode):
                return "ina_observation_or_threshold_changed"
    except ina.INASourceHeld as exc:
        return str(exc)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "ina_source_invalid"
    return None


def draft_hold(
    draft: dict, *, now: Callable[[], datetime], live: bool = False, prior_drafts: Iterable[dict] = (),
) -> str | None:
    context = draft.get("review_context")
    checks = context.get("two_bot") if isinstance(context, dict) else None
    bundle = checks.get("bundle") if isinstance(checks, dict) else None
    outer = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
    if not is_family(outer) and not (isinstance(bundle, dict) and is_family(bundle)):
        return None
    if (not isinstance(bundle, dict) or draft.get("type") != KIND or bundle.get("signal_kind") != KIND
            or draft.get("event_id") != bundle.get("event_id") or not isinstance(draft.get("text"), str)):
        return "ina_draft_identity_changed"
    if reason := episode_history_hold(bundle, prior_drafts):
        return reason
    if reason := source_hold(bundle, now=now, live=live):
        return reason
    if not draft["text"].strip().endswith((" " + ina.PUBLIC_CITATION, "\n" + ina.PUBLIC_CITATION)):
        return "ina_source_citation_required"
    return claims_hold(draft["text"], bundle)
