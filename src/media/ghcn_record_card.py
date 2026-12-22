"""Exact station comparator for the ordinary GHCN automatic sender."""
from __future__ import annotations

from collections import ChainMap
from collections.abc import Callable
from datetime import datetime
import os

from src.data import ghcn_publication
from src.editorial import observed_scope
from src.posting.outbox_outcome import delivery_identity
from src.two_bot.types import StoryBundle

FLAG = "THEHEAT_GHCN_AUTOMATIC_GRAPHIC"
RECIPE = "ghcn_automatic_graphic"
KIND = "ghcn-scheduled-station-comparator-v1"


def enabled() -> bool:
    if (os.environ.get(FLAG) != "1" or not observed_scope.enabled()
            or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("THEHEAT_PRODUCTION_PAUSED") == "1"):
        return False
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        return True
    if os.environ.get("THEHEAT_VERIFIED_AUTOMATIC_CATCHUP") != "true":
        return False
    from scripts.automatic_catchup_provenance import context_eligible

    # This marker is set by the workflow only after verified sentinel provenance.
    return context_eligible(ChainMap({"REQUESTED_MODE": "alerts"}, os.environ))


def has_recipe(draft: dict) -> bool:
    context = draft.get("review_context")
    return isinstance(context, dict) and RECIPE in context


def candidate(bundle: StoryBundle) -> bool:
    return (bundle.signal_kind in ghcn_publication._SIGNALS
            and ghcn_publication._family({"event_id": bundle.event_id}, bundle.to_dict()))


def applies(draft: dict) -> bool:
    return ghcn_publication._family(draft, ghcn_publication._payload(draft))


def render(bundle: dict) -> dict:
    from src.media.gist_temperature_media import prepare_media

    return prepare_media(bundle)


def require_source_date(descriptor: dict, *, now: Callable[[], datetime]) -> None:
    from src.media.gist_temperature_media import recheck_before_upload

    recheck_before_upload({"media_attachment": descriptor}, now=now())


def _render_draft(draft: dict, *, now: Callable[[], datetime]) -> tuple[dict, bytes, str]:
    if "media_attachment" in draft or not applies(draft):
        raise ValueError("ghcn_graphic_target_invalid")
    source_hold = ghcn_publication.current_draft_hold(draft, now=now)
    if source_hold:
        raise ValueError(source_hold)
    bundle = draft["review_context"]["two_bot"]["bundle"]
    prepared = render(bundle)
    descriptor = prepared["descriptor"]
    require_source_date(descriptor, now=now)
    png, alt = prepared["png"], descriptor["alt_text"]
    return {"kind": KIND, "descriptor": descriptor, **delivery_identity(draft["text"], png, alt)}, png, alt


def prepare(draft: dict, *, now: Callable[[], datetime]) -> dict:
    return _render_draft(draft, now=now)[0]


def hold(draft: dict, *, now: Callable[[], datetime], live: bool = False) -> str | None:
    if not enabled() or not applies(draft) or not has_recipe(draft) or "media_attachment" in draft:
        return "ghcn_graphic_authority_unavailable"
    def freshness_hold() -> str | None:
        try:
            require_source_date(draft["review_context"][RECIPE]["descriptor"], now=now)
        except (KeyError, TypeError, ValueError, OverflowError):
            return "ghcn_graphic_source_date_stale_or_invalid"
        return ghcn_publication.calendar_timing_hold(draft, now=now)

    timing_hold = freshness_hold()
    if timing_hold is not None or not live:
        return timing_hold
    return ghcn_publication.current_draft_hold(draft, now=now, live=True) or freshness_hold()


def for_scheduled_send(draft: dict, mode: str | None) -> tuple[bytes, str]:
    from src.orchestrator.common import _utc_now

    if mode != "auto" or hold(draft, now=_utc_now):
        raise ValueError("ghcn_graphic_authority_unavailable")
    recipe, png, alt = _render_draft(draft, now=_utc_now)
    if recipe != draft["review_context"][RECIPE]:
        raise ValueError("ghcn_graphic_recipe_changed")
    return png, alt
