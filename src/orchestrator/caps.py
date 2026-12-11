"""Draft caps and annual-count helpers for orchestrator sources."""

from __future__ import annotations

import os
from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING, cast

from src.state_schema import BotState

if TYPE_CHECKING:
    from src.data.open_meteo import ExtremeSignalBundle


MAX_DRAFTS = 200
CITY_COOLDOWN_DAYS = 3
ELITE_COPY_SCORE = 95

CO2_ANNUAL_CAP = 12
CH4_ANNUAL_CAP = 12
CORAL_DHW_ANNUAL_CAP = 16
ICE_ANNUAL_CAP = 8
SNOW_ANNUAL_CAP = 8
SST_ANOM_ANNUAL_CAP = 10

_DEFAULT_DRAFTS_TARGET_PER_CYCLE = 3
GHCN_INDIVIDUALS_PER_COUNTRY = 2


def select_individual_station_bundles(
    bundles: list["ExtremeSignalBundle"], *, max_per_country: int | None = None,
    rank_key: Callable[["ExtremeSignalBundle"], int] | None = None,
) -> list["ExtremeSignalBundle"]:
    """Apply the existing GHCN individual cap AFTER scientific clustering.

    Moved from ghcn._dedup_by_metro without changing its ranking weights.
    Forecast city bundles pass through; final triage and spending caps still
    apply to the resulting complete event candidates.
    Live automatic selection can rank by the already-qualified story score.
    """
    limit = GHCN_INDIVIDUALS_PER_COUNTRY if max_per_country is None else max_per_country

    def rank(bundle: "ExtremeSignalBundle") -> int:
        return (
            100 * bool(bundle.all_time_high or bundle.all_time_low)
            + 10 * bool(bundle.monthly_high or bundle.monthly_low)
            + 8 * bool(bundle.absolute_extreme)
            + 5 * bool(bundle.calendar_date_high or bundle.calendar_date_low)
            + 2 * bool(bundle.anomaly_hot or bundle.anomaly_cold)
        )

    by_country: dict[str, list["ExtremeSignalBundle"]] = {}
    for bundle in bundles:
        if bundle.station_id:
            by_country.setdefault(bundle.country or "UNKNOWN", []).append(bundle)
    key = rank_key if rank_key is not None else rank
    selected = [
        bundle for group in by_country.values()
        for bundle in sorted(group, key=key, reverse=True)[:max(0, limit)]
    ]
    return selected + [bundle for bundle in bundles if not bundle.station_id]


def refill_enabled() -> bool:
    """True only when THEHEAT_REFILL_ENABLED is explicitly truthy (Phase C).

    Default OFF — the drain attempts the top survivors once (legacy). When ON, the
    drain becomes a generate-and-select loop that keeps attempting ranked distinct
    candidates until it reaches the per-cycle target.
    """
    raw = os.environ.get("THEHEAT_REFILL_ENABLED", "").strip().lower()
    return raw in {"1", "true", "on", "yes"}


def drafts_target_per_cycle() -> int:
    """Successful-draft target per cycle (THEHEAT_DRAFTS_TARGET_PER_CYCLE, default 3).

    Default = the historical MAX_DRAFTS_PER_CYCLE so flipping refill on with the
    default target preserves the current ~3-per-cycle ceiling. This is also the
    cycle-cap prune ceiling under refill — a single knob (codex must-fix #1).
    """
    raw = os.environ.get("THEHEAT_DRAFTS_TARGET_PER_CYCLE", "")
    try:
        return max(1, int(raw)) if raw else _DEFAULT_DRAFTS_TARGET_PER_CYCLE
    except (TypeError, ValueError):
        return _DEFAULT_DRAFTS_TARGET_PER_CYCLE


def refill_max_attempts(target: int) -> int:
    """Attempt ceiling for the refill loop (THEHEAT_REFILL_MAX_ATTEMPTS, default 2*N).

    Bounds LLM spend on thin-supply days where most candidates fail.
    """
    raw = os.environ.get("THEHEAT_REFILL_MAX_ATTEMPTS", "")
    try:
        return max(target, int(raw)) if raw else max(1, 2 * target)
    except (TypeError, ValueError):
        return max(1, 2 * target)


# Admit-time annual-cap re-check (codex must-fix #3) is done per-candidate via the
# source's own ``annual_cap_check`` closure on TriageCandidateBundle — NOT a static
# legacy_type→cap map, which can't represent event-date-keyed caps (SST anomaly) or
# one type spanning multiple counters (climate-index NAO/AO/PDO).


_ANNUAL_CAP_LABELS = {
    "co2_annual_count": "co2",
    "ch4_annual_count": "ch4",
    "coral_dhw_annual_count": "coral_dhw",
    "ice_annual_count": "ice_mass",
    "snow_annual_count": "snow",
    "sst_anom_annual_count": "sst_anom",
}


def annual_cap_reached(bot_state: BotState, count_key: str, cap: int) -> bool:
    return _annual_cap_reached_for_year(
        bot_state,
        count_key,
        cap,
        str(date.today().year),
    )


def increment_annual_count(bot_state: BotState, count_key: str) -> None:
    year_key = str(date.today().year)
    state_dict = cast(dict, bot_state)
    counts = state_dict.setdefault(count_key, {})
    counts[year_key] = counts.get(year_key, 0) + 1


def _annual_cap_reached_for_year(
    bot_state: BotState,
    count_key: str,
    cap: int,
    year_key: str,
) -> bool:
    state_dict = cast(dict, bot_state)
    count = state_dict.get(count_key, {}).get(year_key, 0)
    if count >= cap:
        label = _ANNUAL_CAP_LABELS.get(count_key, count_key.removesuffix("_annual_count"))
        print(f"[{label}] Annual cap reached ({count}/{cap} for {year_key}), skipping")
        return True
    return False


def _co2_annual_cap_reached(bot_state: BotState, cap: int = CO2_ANNUAL_CAP) -> bool:
    """True if we've already drafted CO2_ANNUAL_CAP CO2 tweets this calendar year."""
    return annual_cap_reached(bot_state, "co2_annual_count", cap)


def _increment_co2_annual_count(bot_state: BotState) -> None:
    increment_annual_count(bot_state, "co2_annual_count")


def _ch4_annual_cap_reached(bot_state: BotState, cap: int = CH4_ANNUAL_CAP) -> bool:
    return annual_cap_reached(bot_state, "ch4_annual_count", cap)


def _coral_dhw_annual_cap_reached(
    bot_state: BotState,
    cap: int = CORAL_DHW_ANNUAL_CAP,
) -> bool:
    return annual_cap_reached(bot_state, "coral_dhw_annual_count", cap)


def _ice_annual_cap_reached(bot_state: BotState, cap: int = ICE_ANNUAL_CAP) -> bool:
    """True if we've already drafted ICE_ANNUAL_CAP ice-mass tweets this year."""
    return annual_cap_reached(bot_state, "ice_annual_count", cap)


def _increment_ice_annual_count(bot_state: BotState) -> None:
    increment_annual_count(bot_state, "ice_annual_count")


def _snow_annual_cap_reached(bot_state: BotState, cap: int = SNOW_ANNUAL_CAP) -> bool:
    return annual_cap_reached(bot_state, "snow_annual_count", cap)


def _increment_snow_annual_count(bot_state: BotState) -> None:
    increment_annual_count(bot_state, "snow_annual_count")


def _sst_anom_annual_cap_reached(
    bot_state: BotState,
    reading_date: str,
    cap: int = SST_ANOM_ANNUAL_CAP,
) -> bool:
    """True if regional SST anomaly drafts hit the cap for the reading year."""
    return _annual_cap_reached_for_year(
        bot_state,
        "sst_anom_annual_count",
        cap,
        reading_date[:4],
    )


__all__ = [
    "CH4_ANNUAL_CAP",
    "CITY_COOLDOWN_DAYS",
    "CO2_ANNUAL_CAP",
    "CORAL_DHW_ANNUAL_CAP",
    "ELITE_COPY_SCORE",
    "ICE_ANNUAL_CAP",
    "MAX_DRAFTS",
    "SNOW_ANNUAL_CAP",
    "SST_ANOM_ANNUAL_CAP",
    "drafts_target_per_cycle",
    "refill_enabled",
    "refill_max_attempts",
    "_ch4_annual_cap_reached",
    "_co2_annual_cap_reached",
    "_coral_dhw_annual_cap_reached",
    "_ice_annual_cap_reached",
    "_increment_co2_annual_count",
    "_increment_ice_annual_count",
    "_increment_snow_annual_count",
    "_snow_annual_cap_reached",
    "_sst_anom_annual_cap_reached",
    "annual_cap_reached",
    "increment_annual_count",
]
