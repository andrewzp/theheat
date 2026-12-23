"""Recognize source-owned image recipes without mixing posting authorities."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class ScheduledCard:
    enabled: Callable[[], bool]
    for_scheduled_send: Callable[[dict, str | None], tuple[bytes, str]]


def select(draft: dict, mode: str | None = None) -> ScheduledCard | None:
    from src.editorial.observed_scope import (
        ARPAE_RENO_KIND, ASUNCION_KIND, ECCC_PRESSURE_KIND, GWIS_KIND, JMA_SNOW_KIND, JTWC_POSITION_KIND, MATO_FLOOD_KIND,
        NWS_RAIN_KIND, NWS_SNOW_KIND, SPC_TORNADO_KIND, WIS2_KIND,
    )
    from src.data.nwps_observed_stage import ASTOR_EVENT_PREFIX
    from src.media import (
        arpae_reno_card, asuncion_river_card, astor_river_card, eccc_area_card, eccc_pressure_card, ghcn_record_card,
        gwis_wildfire_card,
        imerg_grid_card, jma_snow_card, jtwc_position_card, mato_grosso_flood_card, nws_rain_card, nws_snow_card,
        spc_tornado_card, wis2_wind_card,
    )

    eccc = eccc_area_card.has_recipe(draft)
    pressure = eccc_pressure_card.has_recipe(draft)
    jtwc_position = jtwc_position_card.has_recipe(draft)
    rain = nws_rain_card.has_recipe(draft)
    imerg = imerg_grid_card.has_recipe(draft)
    astor = astor_river_card.has_recipe(draft)
    snow = jma_snow_card.has_recipe(draft)
    tornado = spc_tornado_card.has_recipe(draft)
    reno = arpae_reno_card.has_recipe(draft)
    asuncion = asuncion_river_card.has_recipe(draft)
    gwis = gwis_wildfire_card.has_recipe(draft)
    mato = mato_grosso_flood_card.has_recipe(draft)
    wis2 = wis2_wind_card.has_recipe(draft)
    nws_snow = nws_snow_card.has_recipe(draft)
    ghcn = ghcn_record_card.has_recipe(draft)
    astor_event = str(draft.get("event_id", "")).startswith(ASTOR_EVENT_PREFIX)
    if (sum((eccc, pressure, jtwc_position, rain, imerg, astor, snow, nws_snow, reno, asuncion, gwis, mato, wis2, ghcn, tornado)) > 1
            or astor != astor_event
            or (mode == "auto" and ghcn_record_card.enabled() and ghcn_record_card.applies(draft) and not ghcn)
            or (pressure and draft.get("type") != ECCC_PRESSURE_KIND)
            or (jtwc_position and draft.get("type") != JTWC_POSITION_KIND)
            or (draft.get("type") == NWS_RAIN_KIND and not rain)
            or tornado != (draft.get("type") == SPC_TORNADO_KIND)
            or reno != (draft.get("type") == ARPAE_RENO_KIND)
            or asuncion != (draft.get("type") == ASUNCION_KIND)
            or gwis != (draft.get("type") == GWIS_KIND)
            or mato != (draft.get("type") == MATO_FLOOD_KIND)
            or wis2 != (draft.get("type") == WIS2_KIND)
            or snow != (draft.get("type") == JMA_SNOW_KIND)
            or nws_snow != (draft.get("type") == NWS_SNOW_KIND)):
        raise ValueError("scheduled_graphic_identity_conflict")
    if ghcn:
        return ScheduledCard(ghcn_record_card.enabled, ghcn_record_card.for_scheduled_send)
    if eccc:
        return ScheduledCard(eccc_area_card.enabled, eccc_area_card.for_scheduled_send)
    if pressure:
        return ScheduledCard(eccc_pressure_card.enabled, eccc_pressure_card.for_scheduled_send)
    if jtwc_position:
        return ScheduledCard(jtwc_position_card.enabled, jtwc_position_card.for_scheduled_send)
    if rain:
        return ScheduledCard(nws_rain_card.enabled, nws_rain_card.for_scheduled_send)
    if snow:
        return ScheduledCard(jma_snow_card.enabled, jma_snow_card.for_scheduled_send)
    if nws_snow:
        return ScheduledCard(nws_snow_card.enabled, nws_snow_card.for_scheduled_send)
    if imerg:
        return ScheduledCard(imerg_grid_card.enabled, imerg_grid_card.for_scheduled_send)
    if tornado:
        return ScheduledCard(spc_tornado_card.enabled, spc_tornado_card.for_scheduled_send)
    if reno:
        return ScheduledCard(arpae_reno_card.enabled, arpae_reno_card.for_scheduled_send)
    if asuncion:
        return ScheduledCard(asuncion_river_card.enabled, asuncion_river_card.for_scheduled_send)
    if wis2:
        return ScheduledCard(wis2_wind_card.enabled, wis2_wind_card.for_scheduled_send)
    if mato:
        return ScheduledCard(mato_grosso_flood_card.enabled, mato_grosso_flood_card.for_scheduled_send)
    if gwis:
        return ScheduledCard(gwis_wildfire_card.enabled, gwis_wildfire_card.for_scheduled_send)
    if astor:
        return ScheduledCard(astor_river_card.enabled, astor_river_card.for_scheduled_send)
    return None
