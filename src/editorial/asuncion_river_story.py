"""Qualify one observed Asunción flood episode for the scheduled story path."""

from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
import os
import re

from src.data import asuncion_river as river
from src.editorial import observed_scope as scope
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

KIND = scope.ASUNCION_KIND
SOURCE = "asuncion_river"
AUTO_DELAY = timedelta(minutes=1)
is_family = scope.is_asuncion_river
MONTHS = ("Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.")


def enabled() -> bool:
    return (scope.enabled() and os.environ.get(scope.ASUNCION_FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def label(day: date) -> str:
    return f"{MONTHS[day.month - 1]} {day.day}"


def quantity(value: Decimal) -> str:
    return f"{value.normalize():f}"


def _point(row: river.DailyStage) -> list[str]:
    return [row.day.isoformat(), quantity(row.metres)]


def _warrant(stage: river.AsuncionStage, *, include_milestone: bool = True) -> dict:
    value: dict = {"daily_stages": [_point(row) for row in stage.recent],
                   "disaster_stage_m": quantity(stage.disaster_stage_m),
                   "crossing": [_point(row) for row in stage.crossing] if stage.crossing else []}
    if include_milestone and stage.historical_milestone is not None:
        milestone = stage.historical_milestone
        value["historical_milestone"] = {
            "archive_sha256": river.HISTORICAL_ARCHIVE_SHA256,
            "first_higher": _point(milestone.first_higher),
            "previous_max": _point(milestone.previous_max),
            "series_sha256": milestone.series_sha256,
        }
        if milestone.historical_peak_crossing:
            value["historical_milestone"]["historical_peak_crossing"] = True
    return value


def _evidence(stage: river.AsuncionStage) -> dict:
    return {**_warrant(stage), "retrieved_at": stage.retrieved_at.isoformat(),
            "metadata_sha256": stage.metadata_sha256, "data_sha256": stage.data_sha256}


def _canonical_point(row: object) -> river.DailyStage:
    if not isinstance(row, list) or len(row) != 2:
        raise ValueError
    day, metres = row
    return river.DailyStage(date.fromisoformat(day), _metres(metres))


def _metres(value: str) -> Decimal:
    if not re.fullmatch(r"-?[0-9]{1,2}(?:\.[0-9]{1,3})?", value):
        raise ValueError
    return river._stage(Decimal(value))


def _fresh(stage: river.AsuncionStage, now: datetime, delay: timedelta) -> bool:
    local_at = (river._utc(now) + delay).astimezone(river.LOCAL_ZONE)
    return now >= stage.retrieved_at and 0 <= (local_at.date() - stage.latest.day).days <= 1


def earliest_possible_observation(stage: river.AsuncionStage) -> datetime:
    # Use the start of the local day only as a conservative age bound.
    # The publisher supplies a day, so there is no observed time of day in the claim.
    return datetime.combine(stage.latest.day, datetime.min.time(), river.LOCAL_ZONE).astimezone(UTC)


def _release_fresh(stage: river.AsuncionStage, now: datetime, delay: timedelta) -> bool:
    from src.editorial.approval import autoship_max_age_hours

    return (_fresh(stage, now, delay)
            and now + delay - earliest_possible_observation(stage) <= timedelta(hours=autoship_max_age_hours()))


def _decode_milestone(value: object, recent: tuple[river.DailyStage, ...],
                      flood_start: date) -> river.HistoricalMilestone:
    reason = "asuncion_historical_milestone_invalid"
    if (not isinstance(value, dict) or value.get("archive_sha256") != river.HISTORICAL_ARCHIVE_SHA256
            or not re.fullmatch(r"[0-9a-f]{64}", value.get("series_sha256", ""))):
        raise river.AsuncionSourceHeld(reason)
    first = _canonical_point(value["first_higher"])
    previous = _canonical_point(value["previous_max"])
    historical_peak_crossing = value.get("historical_peak_crossing", False)
    if (type(historical_peak_crossing) is not bool
            or (historical_peak_crossing and previous.metres <= river.LATER_ARCHIVE_MAX_M)):
        raise river.AsuncionSourceHeld(reason)
    threshold = river.HISTORICAL_PEAK_M if historical_peak_crossing else river.LATER_ARCHIVE_MAX_M
    latest = recent[-1]
    by_day = {row.day: row for row in recent}
    observed_before = [row for row in recent[:-1] if row.day >= river.LIVE_COMPARISON_START]
    if (by_day.get(first.day) != first
            or not max(flood_start, river.LIVE_COMPARISON_START) <= first.day <= latest.day
            or not 0 <= (latest.day - first.day).days <= river.MILESTONE_MAX_DAYS
            or not threshold < first.metres <= latest.metres
            or not river.LIVE_COMPARISON_START <= previous.day < latest.day
            or previous.metres >= latest.metres
            or any(row.metres > previous.metres for row in observed_before)
            or any(row.metres > threshold for row in observed_before if row.day < first.day)
            or (previous.day in by_day and by_day[previous.day] != previous)
            or (previous.day < first.day and previous.metres > threshold)):
        raise river.AsuncionSourceHeld(reason)
    return river.HistoricalMilestone(first, previous, value["series_sha256"], historical_peak_crossing)


def _decode(value: object) -> river.AsuncionStage:
    try:
        if not isinstance(value, dict):
            raise ValueError
        observed = value["daily_stages"]
        if (not isinstance(observed, list) or len(observed) != river.COMPARISON_DAYS + 1
                or not all(re.fullmatch(r"[0-9a-f]{64}", value[key]) for key in ("metadata_sha256", "data_sha256"))):
            raise ValueError
        recent = tuple(_canonical_point(row) for row in observed)
        if any(b.day - a.day != timedelta(days=1) for a, b in zip(recent, recent[1:])):
            raise ValueError
        threshold = _metres(value["disaster_stage_m"])
        raw_crossing = value["crossing"]
        if not isinstance(raw_crossing, list) or len(raw_crossing) != 2:
            raise river.AsuncionSourceHeld("asuncion_new_disaster_stage_required")
        below, first = (_canonical_point(row) for row in raw_crossing)
        if (first.day - below.day != timedelta(days=1) or not 0 < threshold
                or not below.metres < threshold <= first.metres
                or recent[-1].metres <= threshold or recent[-1].metres <= recent[0].metres):
            raise river.AsuncionSourceHeld("asuncion_new_disaster_stage_required")
        by_day = {row.day: row for row in recent}
        if (by_day.get(below.day) != below or by_day.get(first.day) != first
                or any(row.metres < threshold for row in recent if row.day >= first.day)):
            raise river.AsuncionSourceHeld("asuncion_crossing_changed")
        milestone = (_decode_milestone(value["historical_milestone"], recent, first.day)
                     if "historical_milestone" in value else None)
        if milestone is None and not 0 <= (recent[-1].day - first.day).days <= 2:
            raise river.AsuncionSourceHeld("asuncion_new_disaster_stage_required")
        retrieved_at = river._utc(datetime.fromisoformat(value["retrieved_at"]))
        stage = river.AsuncionStage(retrieved_at, recent, threshold, (below, first),
                                    value["metadata_sha256"], value["data_sha256"], milestone)
        if _fresh(stage, retrieved_at, timedelta()) and _evidence(stage) == value:
            return stage
    except river.AsuncionSourceHeld:
        raise
    except (TypeError, KeyError, ValueError, OverflowError):
        pass
    raise river.AsuncionSourceHeld("asuncion_story_evidence_invalid")


def build_bundle(stage: river.AsuncionStage) -> StoryBundle:
    evidence = _evidence(stage)
    stage = _decode(evidence)
    assert stage.crossing is not None
    latest = stage.latest
    historical_context: dict = {
        "scope": "Same gauge, 14 local calendar days apart. Stage is relative to the gauge datum."
    }
    if stage.historical_milestone is not None:
        historical_context.update({
            "highest_since_year": river.HISTORICAL_PEAK_YEAR,
            "historical_crest_m": float(river.HISTORICAL_PEAK_M),
            "maximum_in_1984_to_2025_m": float(river.LATER_ARCHIVE_MAX_M),
            "historical_source_url": river.HISTORICAL_ARCHIVE_URL,
        })
    return StoryBundle(
        signal_kind=KIND, country="PY", where="Asunción, Paraguay", when=latest.day.isoformat(),
        event_id=f"{scope.ASUNCION_PREFIX}{stage.crossing[1].day.isoformat()}",
        headline_metric={"label": "observed_gauge_stage", "value": float(latest.metres), "unit": "m"},
        current_facts=[
            {"label": "river", "value": "Paraguay River"},
            {"label": "gage_id", "value": river.STATION_CODE},
            {"label": "observed_local_calendar_day", "value": latest.day.isoformat()},
            {"label": "local_disaster_threshold_m", "value": float(stage.disaster_stage_m)},
            {"label": "rise_in_fourteen_days_m", "value": float(stage.rise_m)},
            {"label": "public_source_url", "value": river.STATION_URL},
        ],
        historical_context=historical_context,
        raw_signal_dump={"report_schema": scope.ASUNCION_SCHEMA, "source_product": scope.ASUNCION_PRODUCT,
                         "evidence": evidence},
    )


def validate_bundle(bundle: object) -> river.AsuncionStage:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    raw = payload.get("raw_signal_dump") if isinstance(payload, dict) else None
    stage = _decode(raw.get("evidence") if isinstance(raw, dict) else None)
    if fingerprint(build_bundle(stage).to_dict()) != fingerprint(payload):
        raise river.AsuncionSourceHeld("asuncion_story_bundle_changed")
    return stage


def body(stage: river.AsuncionStage) -> str:
    if stage.historical_milestone is not None:
        difference_cm = (stage.latest.metres - river.HISTORICAL_PEAK_M) * 100
        if stage.historical_milestone.historical_peak_crossing:
            return (f"The Paraguay River reached {quantity(stage.latest.metres)} m at Asunción on "
                    f"{label(stage.latest.day)}, {quantity(difference_cm)} cm above the city’s 1983 flood mark.")
        reference = (
            f"{quantity(-difference_cm)} cm below that year's high" if difference_cm < 0 else
            f"{quantity(difference_cm)} cm above that year's high" if difference_cm > 0 else
            "matching that year's high"
        )
        return (f"The Paraguay River reached {quantity(stage.latest.metres)} m at Asunción on "
                f"{label(stage.latest.day)}, its highest since {river.HISTORICAL_PEAK_YEAR} and "
                f"{reference}, MADES and ANNP data show.")
    return (f"The Paraguay River rose {quantity(stage.rise_m)} m in two weeks at Asunción, reaching "
            f"{quantity(stage.latest.metres)} m on {label(stage.latest.day)}, above the city's "
            f"{quantity(stage.disaster_stage_m)} m disaster threshold, MADES reports.")


def claims_hold(text: str, bundle: StoryBundle | dict, *, require_source: bool = False) -> str | None:
    try:
        expected = body(validate_bundle(bundle))
        full = f"{expected}\n{river.STATION_URL}"
        if text == full or not require_source and text == expected:
            return None
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "asuncion_story_bundle_invalid"
    return "asuncion_copy_outside_supported_claim"


def episode_hold(bundle: StoryBundle | dict, drafts: Iterable[dict]) -> str | None:
    try:
        incoming = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
        stage = validate_bundle(incoming)
        assert stage.crossing is not None
        below, _ = stage.crossing
        for draft in drafts:
            outer = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
            if not is_family(outer) or draft.get("status") not in {"pending", "approved", "posted"}:
                continue
            if draft.get("event_id") == incoming["event_id"]:
                continue  # The normal dedup and sender ledger own the exact identity.
            older = validate_bundle(draft["review_context"]["two_bot"]["bundle"])
            if below.day <= older.latest.day or below.metres >= older.disaster_stage_m:
                return "asuncion_prior_episode_not_reset"
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "asuncion_episode_history_unavailable"
    return None


def nomination_hold(bundle: StoryBundle, drafts: list[dict]) -> str | None:
    if any(row.get("event_id") == bundle.event_id and row.get("status") in {"pending", "approved", "posted"}
           for row in drafts):
        return "asuncion_episode_already_retained"
    return episode_hold(bundle, drafts)


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "asuncion_route_disabled"
    try:
        stage = validate_bundle(bundle)
        if not _release_fresh(stage, now(), minimum_delay):
            return "asuncion_stale_or_future"
        if automatic_text_hold(f"{body(stage)}\n{river.STATION_URL}"):
            return "asuncion_copy_unqualified"
        if live:
            fresh = river.fetch_stage(now)
            if _warrant(fresh, include_milestone=stage.historical_milestone is not None) != _warrant(stage):
                return "asuncion_observation_or_threshold_changed"
        if not enabled():
            return "asuncion_route_disabled"
        if not _release_fresh(stage, now(), minimum_delay):
            return "asuncion_stale_or_future"
    except river.AsuncionSourceHeld as exc:
        return str(exc)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return "asuncion_story_bundle_invalid"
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
        return "asuncion_draft_identity_changed"
    return (claims_hold(draft.get("text", ""), bundle, require_source=True) or episode_hold(bundle, prior_drafts)
            or source_hold(bundle, now=now, live=live))
