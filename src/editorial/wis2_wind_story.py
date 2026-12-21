"""Bind a measured multi-station coastal wind story to one exact UTC hour."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from math import isfinite
import os
import re

from src.data import _bulletin_http as http, wis2_french_synop as source
from src.editorial import observed_scope as scope
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.revisions import fingerprint, recorded_no_send
from src.two_bot.types import StoryBundle

KIND = scope.WIS2_KIND
SOURCE = source.SOURCE
AUTO_DELAY = timedelta(minutes=1)
EPISODE_WINDOW = timedelta(hours=18)
SOURCE_URL = "https://registry.opendata.aws/wis2-global-cache/"
PRODUCT_DOC = ("https://wis2-gdc.weather.gc.ca/collections/wis2-discovery-metadata/items/"
               "urn:wmo:md:fr-meteofrance:synop-hourly")
is_family = scope.is_wis2_french


def enabled() -> bool:
    return (scope.enabled() and os.environ.get(source.FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def event_id(hour: datetime) -> str:
    return f"{scope.WIS2_PREFIX}{hour:%Y%m%dT%H}"


def _retained(capture: source.Capture) -> list[dict]:
    return [{**vars(row), "observed_at": row.observed_at.isoformat()} for row in capture.observations]


def _restore(rows: object) -> source.Capture:
    if not isinstance(rows, list) or len(rows) != len(source.STATIONS) or not all(isinstance(row, dict) for row in rows):
        raise source.SynopHold("wis2_complete_station_group_required")
    restored: list[source.Gust] = []
    for station, raw in zip(source.STATIONS, rows, strict=True):
        row = source.Gust(**{**raw, "observed_at": datetime.fromisoformat(raw["observed_at"])})
        hour = row.observed_at
        expected_url = f"{http.WIS2_BUCKET}{http.WIS2_FRENCH_PREFIX}{station}_{hour:%Y%m%dT%H0000}.bufr4"
        if (row.station_id != station or row.url != expected_url or hour.utcoffset() != timedelta()
                or hour != hour.replace(minute=0, second=0, microsecond=0)
                or not re.fullmatch(r"[0-9a-f]{64}", row.digest)
                or not all(type(value) in (int, float) and isfinite(value)
                           for value in (row.gust10_mps, row.gust60_mps))
                or not 0 <= row.gust10_mps <= row.gust60_mps <= 100):
            raise source.SynopHold("wis2_station_evidence_invalid")
        restored.append(row)
    capture = source.Capture(restored[0].observed_at, tuple(restored), {})
    if _retained(capture) != rows:
        raise source.SynopHold("wis2_station_evidence_invalid")
    return capture


def build_bundle(capture: source.Capture) -> StoryBundle:
    rows = _retained(capture)
    if capture.holds or _restore(rows) != capture:
        raise source.SynopHold("wis2_complete_station_group_required")
    qualified, span = source.cluster(capture, capture.observed_at)
    if not qualified:
        raise source.SynopHold("wis2_coastal_gusts_below_story_gate")
    hour = capture.observed_at
    return StoryBundle(
        signal_kind=KIND, event_id=event_id(hour), where="France’s Atlantic coast", country="FR",
        when=hour.isoformat(),
        headline_metric={"label": "peak_gust_at_named_stations_in_one_hour",
                         "value": round(max(row.gust60_mps for row in qualified) * 3.6), "unit": "km/h"},
        current_facts=[
            {"label": "public_source_url", "value": SOURCE_URL},
            {"label": "publisher", "value": "Météo-France"},
            {"label": "source_product_url", "value": PRODUCT_DOC},
            {"label": "hour_ended_utc", "value": hour.isoformat()},
            {"label": "stations_with_one_hour_gust_at_least_90_kmh", "value": [
                source.STATIONS[row.station_id][0] for row in qualified
            ]},
            {"label": "station_span_km_rounded", "value": round(span / 10) * 10},
        ],
        raw_signal_dump={"report_schema": scope.WIS2_SCHEMA, "source_product": scope.WIS2_PRODUCT,
                         "evidence_type": "observed_station_one_hour_wind_gust", "evidence": {"observations": rows}},
    )


def validate_bundle(bundle: object) -> source.Capture:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    evidence = raw.get("evidence") if isinstance(raw, dict) else None
    capture = _restore(evidence.get("observations") if isinstance(evidence, dict) else None)
    if fingerprint(build_bundle(capture).to_dict()) != fingerprint(payload):
        raise source.SynopHold("wis2_station_bundle_changed")
    return capture


def body(capture: source.Capture) -> str:
    supported, span = source.cluster(capture, capture.observed_at)
    return (f"Gusts hit at least 90 km/h at {len(supported)} stations spanning about {round(span / 10) * 10} km "
            "on France’s Atlantic coast in one hour, Météo-France reports.")


def claims_hold(text: str, bundle: StoryBundle | dict, *, require_source: bool = False) -> str | None:
    try:
        expected = body(validate_bundle(bundle))
        if text == f"{expected}\n{SOURCE_URL}" or (not require_source and text == expected):
            return None
    except (TypeError, ValueError, KeyError, OverflowError, RecursionError):
        return "wis2_station_evidence_invalid"
    return "wis2_copy_outside_supported_gusts"


def _possibly_sent(row: object) -> bool:
    if not recorded_no_send(row) or not isinstance(row, dict):
        return True
    conflicts = row.get("attempt_conflicts", [])
    return not isinstance(conflicts, list) or any(_possibly_sent(other) for other in conflicts)


def _within_episode(key: object, hour: datetime) -> bool:
    if not isinstance(key, str) or not key.strip().startswith(scope.WIS2_PREFIX):
        return False
    encoded_hour = key.strip().removeprefix(scope.WIS2_PREFIX)
    observed = datetime.strptime(encoded_hour, "%Y%m%dT%H").replace(tzinfo=UTC)
    if observed.strftime("%Y%m%dT%H") != encoded_hour:
        raise ValueError("invalid_coastal_episode_id")
    return abs(observed - hour) < EPISODE_WINDOW


def episode_hold(bundle: StoryBundle | dict, state: Mapping, *, own_id: str | None = None) -> str | None:
    try:
        capture = validate_bundle(bundle)
        hour = capture.observed_at
        retained = "wis2_coastal_wind_episode_already_retained"
        for prior in state.get("drafts", []):
            if (not is_family({"signal_kind": prior.get("type"), "event_id": prior.get("event_id")})
                    or prior.get("status") not in ("pending", "approved", "posted")
                    or (own_id is not None and prior.get("id") == own_id)):
                continue
            current = validate_bundle(prior["review_context"]["two_bot"]["bundle"])
            if abs(current.observed_at - hour) < EPISODE_WINDOW:
                return retained
        if any(_within_episode(key, hour) for key in state.get("posted_events", [])):
            return retained
        ledger = state.get("publish_ledger", {})
        if not isinstance(ledger, dict):
            return "wis2_episode_evidence_unavailable"
        own_event = event_id(hour) if own_id is not None else None
        if any(_within_episode(key, hour) and key != own_event and _possibly_sent(row)
               for key, row in ledger.items()):
            return retained
    except (TypeError, ValueError, KeyError, OverflowError, RecursionError):
        return "wis2_episode_evidence_unavailable"
    return None


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "wis2_wind_route_disabled"
    def fresh(at: datetime, observed: datetime) -> bool:
        from src.editorial.approval import autoship_max_age_hours

        if at.utcoffset() is None:
            return False
        ceiling = min(source.MAX_CLOCK_AGE, timedelta(hours=autoship_max_age_hours()))
        return source.SETTLE <= at - observed <= ceiling - minimum_delay

    try:
        capture = validate_bundle(bundle)
        before = now()
        if not fresh(before, capture.observed_at):
            return "wis2_weather_hour_stale_or_incomplete"
        if automatic_text_hold(f"{body(capture)}\n{SOURCE_URL}"):
            return "wis2_copy_unqualified"
        if live and source.fetch_hour(before, hour=capture.observed_at) != capture:
            return "wis2_station_source_changed"
        if not enabled():
            return "wis2_wind_route_disabled"
        if not fresh(now(), capture.observed_at):
            return "wis2_weather_hour_stale_or_incomplete"
    except source.SynopHold as exc:
        return str(exc)
    except (TypeError, ValueError, KeyError, OverflowError, RecursionError):
        return "wis2_station_evidence_invalid"
    return None


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool = False,
               bot_state: Mapping | None = None) -> str | None:
    context = draft.get("review_context")
    checks = context.get("two_bot") if isinstance(context, dict) else None
    bundle = checks.get("bundle") if isinstance(checks, dict) else None
    if not is_family({"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}) and not is_family(bundle):
        return None
    if (not isinstance(bundle, dict) or draft.get("type") != KIND or bundle.get("signal_kind") != KIND
            or draft.get("event_id") != bundle.get("event_id")):
        return "wis2_draft_identity_changed"
    return (claims_hold(draft.get("text", ""), bundle, require_source=True)
            or episode_hold(bundle, bot_state or {}, own_id=draft.get("id"))
            or source_hold(bundle, now=now, live=live,
                           minimum_delay=timedelta() if draft.get("id") else AUTO_DELAY))
