"""Bind a substantial JMA snowfall record to one scoped story."""

from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
import os
import re

from src.data import jma_snow as snow
from src.editorial import observed_scope as scope
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

FLAG = scope.JMA_SNOW_FLAG
KIND = scope.JMA_SNOW_KIND
PREFIX = scope.JMA_SNOW_PREFIX
SOURCE = "jma_snow_records"
AUTO_DELAY = timedelta(minutes=1)
MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December")
is_family = scope.is_jma_snow


def enabled() -> bool:
    return (scope.enabled() and os.environ.get(FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def event_id(record: snow.Record) -> str:
    # Adjacent roll-up days often describe the same snow. Publish at most one
    # comparison for a station and calendar month in this narrowly scoped lane.
    return f"{PREFIX}{record.station_id}_{record.report_day:%Y%m}"


def _retained(record: snow.Record) -> dict:
    payload = {**vars(record), "report_day": record.report_day.isoformat(),
               "ended_at": record.ended_at.isoformat(), "previous_day": record.previous_day.isoformat()}
    if type(record.window_hours) is int and record.window_hours == 24:
        del payload["window_hours"]  # Preserve the established 24-hour claim bytes.
    return payload


def _decode(value: object) -> snow.Record:
    if not isinstance(value, dict):
        raise snow.SnowHeld("jma_snow_evidence_invalid")
    try:
        record = snow.Record(**{**value, "report_day": date.fromisoformat(value["report_day"]),
                                "ended_at": datetime.fromisoformat(value["ended_at"]),
                                "previous_day": date.fromisoformat(value["previous_day"])})
        if (not snow.valid_window(record.window_hours)
                or not snow._STATION_ID.fullmatch(record.station_id) or not snow._ENGLISH_NAME.fullmatch(record.station_name)
                or not all(re.fullmatch(r"[0-9a-f]{64}", field)
                           for field in (record.bulletin_sha256, record.catalog_sha256))
                or not snow.record_qualifies(record.report_day, record.ended_at, record.snowfall_cm,
                                             record.previous_cm, record.previous_day, record.since_year)
                or _retained(record) != value):
            raise snow.SnowHeld("jma_snow_evidence_invalid")
    except (TypeError, KeyError, ValueError, OverflowError) as exc:
        raise snow.SnowHeld("jma_snow_evidence_invalid") from exc
    return record


def build_bundle(record: snow.Record) -> StoryBundle:
    raw = _retained(record)
    _decode(raw)
    hours = record.window_hours
    schema, product = ((scope.JMA_SNOW_SCHEMA, scope.JMA_SNOW_PRODUCT) if hours == 24
                       else (scope.JMA_SNOW_72H_SCHEMA, scope.JMA_SNOW_72H_PRODUCT))
    return StoryBundle(
        signal_kind=KIND, country="JP", where=f"{record.station_name}, Japan",
        when=record.ended_at.isoformat(), event_id=event_id(record),
        headline_metric={"label": f"station_rolling_{hours}h_snowfall", "value": record.snowfall_cm, "unit": "cm"},
        current_facts=[
            {"label": f"observed_{hours}h_ended_jst", "value": record.ended_at.isoformat()},
            {"label": "bulletin_calendar_day_jst", "value": record.report_day.isoformat()},
            {"label": "public_source_url", "value": record.url},
        ],
        historical_context={
            "scope": f"Same-station {hours}-hour snowfall for this calendar month before the current winter",
            "prior_record_cm": record.previous_cm,
            "prior_record_date": record.previous_day.isoformat(),
            "series_started": record.since_year,
        },
        raw_signal_dump={"report_schema": schema, "source_product": product, "evidence": raw},
    )


def validate_bundle(bundle: object) -> snow.Record:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    if not isinstance(raw, dict):
        raise snow.SnowHeld("jma_snow_bundle_invalid")
    record = _decode(raw.get("evidence"))
    if fingerprint(payload) != fingerprint(build_bundle(record).to_dict()):
        raise snow.SnowHeld("jma_snow_bundle_changed")
    return record


def body(record: snow.Record) -> str:
    month = MONTH_NAMES[record.report_day.month - 1]
    return (f"{record.station_name}, Japan, got {record.snowfall_cm} cm of snow in {record.window_hours} hours, "
            f"{record.snowfall_cm - record.previous_cm} cm above its best {month} mark before this winter, JMA reports.")


def claims_hold(text: str, bundle: StoryBundle | dict) -> str | None:
    try:
        return None if text == body(validate_bundle(bundle)) else "jma_snow_copy_outside_supported_claim"
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "jma_snow_bundle_invalid"


def episode_hold(bundle: StoryBundle | dict, prior_drafts: Iterable[dict]) -> str | None:
    try:
        record = validate_bundle(bundle)
        for draft in prior_drafts:
            if (draft.get("status") not in ("pending", "approved", "posted")
                    or draft.get("event_id") == event_id(record)
                    or not is_family({"signal_kind": draft.get("type"), "event_id": draft.get("event_id")})):
                continue
            earlier = validate_bundle(draft["review_context"]["two_bot"]["bundle"])
            start = max(earlier.ended_at - timedelta(hours=earlier.window_hours),
                        record.ended_at - timedelta(hours=record.window_hours))
            if start < min(earlier.ended_at, record.ended_at):
                return "jma_snow_overlapping_observation"
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "jma_snow_episode_history_unavailable"
    return None


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "jma_snow_route_disabled"
    try:
        record = validate_bundle(bundle)
        moment = now()
        if (moment.utcoffset() is None or not timedelta() <= moment - record.ended_at
                or moment + minimum_delay - record.ended_at > snow.MAX_AGE
                or record.report_day >= moment.astimezone(snow.LOCAL).date()):
            return "jma_snow_expired_or_incomplete"
        if len(body(record)) > 200 or automatic_text_hold(body(record)):
            return "jma_snow_copy_unqualified"
        if live and record not in snow.fetch_records(record.report_day, now(), window_hours=record.window_hours):
            return "jma_snow_source_changed"
        if not enabled():
            return "jma_snow_route_disabled"
        if not timedelta() <= now() + minimum_delay - record.ended_at <= snow.MAX_AGE:
            return "jma_snow_expired_or_incomplete"
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        return str(exc) if isinstance(exc, snow.SnowHeld) else "jma_snow_bundle_invalid"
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
        return "jma_snow_draft_identity_changed"
    return (claims_hold(draft.get("text", ""), bundle) or episode_hold(bundle, prior_drafts)
            or source_hold(bundle, now=now, live=live))
