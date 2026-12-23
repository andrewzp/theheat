"""Bind source, wording and publication scope for observed tornado damage."""

from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timedelta
import os

from src.data import spc_tornado as source
from src.editorial import observed_scope as scope
from src.editorial.automatic_text import automatic_text_hold
from src.editorial.newsworthiness import _US_STATE_NAMES
from src.editorial.revisions import fingerprint
from src.two_bot.types import StoryBundle

KIND = scope.SPC_TORNADO_KIND
SOURCE = "spc_observed_tornado"
AUTO_DELAY = timedelta(minutes=1)
is_family = scope.is_spc_tornado


def enabled() -> bool:
    return (scope.enabled() and os.environ.get(scope.SPC_TORNADO_FLAG) == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1")


def scheduled_drafting_allowed(bot_state: Mapping | None) -> bool:
    from src.editorial.approval import autoship_on_critic_pass_enabled
    from src.editorial.publication import automatic_publication_policy

    return (enabled() and autoship_on_critic_pass_enabled()
            and automatic_publication_policy(bot_state)["enabled"])


def event_id(case: source.Case) -> str:
    return f"{scope.SPC_TORNADO_PREFIX}{case.event_key}"


def place(case: source.Case) -> str:
    return f"{case.ground.place}, {_US_STATE_NAMES[case.ground.state]}"


def report_link(case: source.Case) -> str:
    return f"{source.http.SPC_REPORTS}/{case.day:%y%m%d}_rpts.html"


def body(case: source.Case) -> str:
    return (f"A tornado touched down near {place(case)}. Preliminary NWS reports describe "
            "significant damage to buildings.")


def build_bundle(case: source.Case) -> StoryBundle:
    evidence = source.retain(case)
    return StoryBundle(
        signal_kind=KIND, country="US", where=place(case), when=case.ground.at.isoformat(), event_id=event_id(case),
        headline_metric={"label": "observed_tornado", "value": "confirmed", "unit": ""},
        current_facts=[
            {"label": "county", "value": case.ground.county},
            {"label": "observed_tornado_report_utc", "value": case.ground.at.isoformat()},
            {"label": "damage_report_clock_utc", "value": case.damage.at.isoformat()},
            {"label": "damage_report_clock_estimated", "value": case.damage.estimated},
            {"label": "impact", "value": "Preliminary reports of significant damage to structures"},
            {"label": "public_source_url", "value": report_link(case)},
            {"label": "observed_warning_url", "value": case.ground_warning.url},
            {"label": "damage_report_warning_url", "value": case.damage_warning.url},
        ],
        historical_context={"scope": "Individual preliminary reports. No surveyed path, rating or damage tally."},
        raw_signal_dump={"report_schema": scope.SPC_TORNADO_SCHEMA, "source_product": scope.SPC_TORNADO_PRODUCT,
                         "evidence": evidence},
    )


def validate_bundle(bundle: object) -> source.Case:
    payload = bundle.to_dict() if isinstance(bundle, StoryBundle) else bundle
    try:
        if not isinstance(payload, dict):
            raise TypeError
        case = source.restore(payload["raw_signal_dump"]["evidence"])
        if fingerprint(payload) == fingerprint(build_bundle(case).to_dict()):
            return case
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        pass
    raise source.TornadoHeld("spc_bundle_invalid")


def claims_hold(text: object, bundle: StoryBundle | dict, *, require_source: bool = False) -> str | None:
    try:
        case = validate_bundle(bundle)
        claim = body(case)
        if text == f"{claim}\n{report_link(case)}" or (not require_source and text == claim):
            return None
    except source.TornadoHeld as exc:
        return str(exc)
    return "spc_copy_outside_supported_claim"


def episode_hold(bundle: StoryBundle | dict, prior_drafts: Iterable[dict]) -> str | None:
    try:
        case = validate_bundle(bundle)
        for draft in prior_drafts:
            if draft.get("status") not in ("pending", "approved", "posted") or draft.get("event_id") == event_id(case):
                continue
            identity = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
            if is_family(identity):
                earlier = validate_bundle(draft["review_context"]["two_bot"]["bundle"])
                if (earlier.ground.office == case.ground.office
                        and earlier.ground_warning.tracking == case.ground_warning.tracking
                        and abs(case.ground.at - earlier.ground.at) <= source.MAX_AGE):
                    return "spc_episode_already_retained"
            if draft.get("event_id") in {f"nws_{warning.evidence['id']}"
                                        for warning in (case.ground_warning, case.damage_warning)}:
                return "spc_warning_already_retained"
            if (draft.get("type") == "severe_weather" and source.same_warning_track(case, draft)):
                return "spc_warning_already_retained"
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return "spc_episode_history_unavailable"
    return None


def source_hold(bundle: StoryBundle | dict, *, now: Callable[[], datetime], live: bool = False,
                minimum_delay: timedelta = timedelta()) -> str | None:
    if not enabled():
        return "spc_route_disabled"
    try:
        case = validate_bundle(bundle)
        if automatic_text_hold(f"{body(case)}\n{report_link(case)}"):
            return "spc_copy_unqualified"
        clock = now()
        if (clock < max(case.ground.at, case.damage.at)
                or clock + minimum_delay - min(case.ground.at, case.damage.at) > source.MAX_AGE):
            return "spc_report_stale_or_future"
        if live and source.read_case(now, expected=case) != case:
            return "spc_source_changed"
        if now() + minimum_delay - min(case.ground.at, case.damage.at) > source.MAX_AGE:
            return "spc_report_stale_or_future"
        if not enabled():
            return "spc_route_disabled"
    except source.TornadoHeld as exc:
        return str(exc)
    return None


def draft_hold(draft: dict, *, now: Callable[[], datetime], live: bool = False,
               prior_drafts: Iterable[dict] = ()) -> str | None:
    context = draft.get("review_context")
    two_bot = context.get("two_bot") if isinstance(context, dict) else None
    bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
    identity = {"signal_kind": draft.get("type"), "event_id": draft.get("event_id")}
    if not is_family(identity) and not is_family(bundle):
        return None
    if (draft.get("type") != KIND or not isinstance(bundle, dict) or bundle.get("signal_kind") != KIND
            or draft.get("event_id") != bundle.get("event_id")):
        return "spc_draft_identity_changed"
    return (claims_hold(draft.get("text"), bundle, require_source=True) or episode_hold(bundle, prior_drafts)
            or source_hold(bundle, now=now, live=live))
