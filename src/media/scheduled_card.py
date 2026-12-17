"""Recognize source-owned image recipes without mixing posting authorities."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class ScheduledCard:
    enabled: Callable[[], bool]
    for_scheduled_send: Callable[[dict, str | None], tuple[bytes, str]]


def select(draft: dict) -> ScheduledCard | None:
    from src.editorial.observed_scope import NWS_RAIN_KIND
    from src.media import eccc_area_card, nws_rain_card

    eccc = eccc_area_card.has_recipe(draft)
    rain = nws_rain_card.has_recipe(draft)
    if (eccc and rain) or (draft.get("type") == NWS_RAIN_KIND and not rain):
        raise ValueError("scheduled_graphic_identity_conflict")
    if eccc:
        return ScheduledCard(eccc_area_card.enabled, eccc_area_card.for_scheduled_send)
    if rain:
        return ScheduledCard(nws_rain_card.enabled, nws_rain_card.for_scheduled_send)
    return None
