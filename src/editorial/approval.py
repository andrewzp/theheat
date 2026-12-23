from __future__ import annotations

"""Approval policy heuristics for draft review and auto-publish windows."""

import os
from dataclasses import dataclass

from src.editorial.observed_scope import enabled, FORECAST_KINDS, MESSAGE


# Phase B — decouple the ship gate. A HARD, explicit tweet_type allowlist for
# auto-shipping on a critic PASS — NOT inferred from policy mode / can_auto_approve
# (the default policy returns suggested_auto + can_auto_approve=True for ANY unknown
# type, and suggested_auto also covers country records / ozone / ice mass / generic
# synthesis_*).
#
# The set is governed by one principle: **auto-ship verifiable RECORDS; keep
# anomalies and human-impact events in manual review.** Records are factual,
# archive-/dataset-backed, low human-harm, and low-volume, so a critic PASS is
# sufficient confidence to post unattended (still on a guarded, delayed window) —
# and leaving them to die in an unwatched manual queue is the failure this fixes.
#   - leaderboard + global atmospheric milestones: hot10, co2_milestone, ch4_milestone
#   - station/all-time + monthly temperature records: all_time_high/low, monthly_high/low
#   - ocean SST streak record: marine_heatwave (single well-known dataset, low-harm)
# Calendar-day record/record_low may use this path only with the positive full
# observed GHCN calendar warrant at selection, arming and publication. Other
# products/legacy record labels gain no automatic route. Existing candidate,
# review-delay, publication and source limits still apply.
# DELIBERATELY EXCLUDED (stay manual): regional_anomaly + anomaly_* +
# absolute_extreme (interpretive framing / bare-region honesty risk); country_high/low
# (national records — rare but elite enough to keep a human polish window); and every
# human-impact type (fire, cyclone_*, coral_bleaching, dust, air_quality, wet_bulb,
# synthesis_*). cyclone_land_threat (#375) is manual by the cyclone_ prefix rule
# below — a FORECAST-tense event must always cross a human before posting.
# The THEHEAT_AUTOSHIP_ON_CRITIC_PASS flag and the critic remain the
# kill-switches; flag OFF is byte-for-byte the manual behavior.
AUTOSHIP_ALLOWLIST: frozenset[str] = frozenset({
    "monthly_climate_report", "observed_metar_contrast", "satellite_precipitation_report",
    "spc_observed_tornado_damage",
    "arpae_observed_reno_flood",
    "ina_observed_river", "eccc_area_heat_records", "cge_observed_city_flood", "nws_observed_rain_statement",
    "jma_observed_snow_record", "nws_observed_snow_record", "asuncion_observed_river",
    "gwis_observed_wildfire_area", "wis2_observed_coastal_wind", "mato_grosso_observed_flood",
    "hot10", "co2_milestone", "ch4_milestone",
    "all_time_high", "all_time_low",
    "monthly_high", "monthly_low",
    "record", "record_low",
    "marine_heatwave",
})

AIRPORT_READER_CONTEXT_HOLDS = {
    "observed_metar_contrast": "awc_contrast_reader_context_unavailable",
    "observed_metar_gust": "awc_gust_reader_context_unavailable",
}

def routine_airport_hold(kind: str, *, mode: str | None = None) -> str | None:
    """Apply the reader-context hold to scheduled and generic automatic selection."""
    if (os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            or os.environ.get("THEHEAT_VERIFIED_AUTOMATIC_CATCHUP") == "true"
            or (mode in ("alerts", "both") and os.environ.get("THEHEAT_AUTOMATIC_SELECTION_ONLY") == "1")):
        return AIRPORT_READER_CONTEXT_HOLDS.get(kind)
    return None

_DEFAULT_AUTOSHIP_MAX_AGE_H = 36


def autoship_on_critic_pass_enabled() -> bool:
    """True only when THEHEAT_AUTOSHIP_ON_CRITIC_PASS is explicitly truthy.

    Default OFF. This is the live-posting switch — flag OFF is byte-for-byte the
    current behavior, and flipping it back to 0 (repo variable, no deploy) stops
    auto-shipping immediately, including drafts already marked in the queue.
    """
    raw = os.environ.get("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "").strip().lower()
    return raw in {"1", "true", "on", "yes"}


def autoship_max_age_hours() -> int:
    """Freshness ceiling for auto-shipping (THEHEAT_AUTOSHIP_MAX_AGE_H, default 36).

    A draft older than this baked its real-time framing too long ago to post
    unattended — it is handed back to manual review (kills the staleness spiral).
    """
    try:
        return max(1, int(os.environ.get("THEHEAT_AUTOSHIP_MAX_AGE_H", str(_DEFAULT_AUTOSHIP_MAX_AGE_H))))
    except (TypeError, ValueError):
        return _DEFAULT_AUTOSHIP_MAX_AGE_H


@dataclass(frozen=True)
class ApprovalPolicy:
    key: str
    mode: str
    recommended_delay_minutes: int | None
    can_auto_approve: bool
    reason: str

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "mode": self.mode,
            "recommended_delay_minutes": self.recommended_delay_minutes,
            "can_auto_approve": self.can_auto_approve,
            "reason": self.reason,
        }


def _candidate_total(candidate_score: dict | None) -> int:
    if not isinstance(candidate_score, dict):
        return 0
    total = candidate_score.get("total", 0)
    return int(total) if isinstance(total, (int, float)) else 0


def recommend_approval_policy(
    tweet_type: str,
    *,
    signal_total: int,
    candidate_score: dict | None = None,
) -> ApprovalPolicy:
    """Return the editorial auto-approval posture for a draft."""
    if enabled() and tweet_type in FORECAST_KINDS:
        return ApprovalPolicy(key="observed_weather_only", mode="manual_only",
                              recommended_delay_minutes=None, can_auto_approve=False,
                              reason=MESSAGE)
    if enabled() and tweet_type == "monthly_climate_report":
        return ApprovalPolicy(key="nominated_observed_report", mode="armed_auto",
            recommended_delay_minutes=1, can_auto_approve=True,
            reason="One explicitly nominated completed-month official finding; required model checks and a current-source reread still apply.")
    if tweet_type == "nino12_monthly_sst_record":
        return ApprovalPolicy(key="nino12_monthly_manual", mode="manual_only",
                              recommended_delay_minutes=None, can_auto_approve=False,
                              reason="Review the completed-month record and its previous NOAA series high.")
    if tweet_type == "observed_river_stage":
        from src.editorial.observed_scope import ASTOR_AUTO_DELAY_MINUTES, astor_automatic_enabled

        armed = astor_automatic_enabled() and autoship_on_critic_pass_enabled()
        return ApprovalPolicy(key="nwps_astor_crossing", mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=ASTOR_AUTO_DELAY_MINUTES if armed else None, can_auto_approve=armed,
            reason="Exact new Astor flood crossing with USGS and NOAA evidence, current checks and a source-owned chart.")
    if tweet_type == "coastal_observed_report":
        return ApprovalPolicy(key="coastal_observed_point", mode="manual_only",
            recommended_delay_minutes=None, can_auto_approve=False,
            reason="Automatic coastal stories require independently checked water levels and supported significance.")
    if tweet_type == "wis2_observed_coastal_wind":
        try:
            from src.editorial.wis2_wind_story import enabled as wis2_enabled

            armed = wis2_enabled() and autoship_on_critic_pass_enabled()
        except ImportError:
            # The sealed preview package omits this live reader.
            armed = False
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="Current observed coastal gusts from several stations, with required checks and a same-hour chart.")
    if tweet_type == "gwis_observed_wildfire_area":
        from src.editorial.gwis_wildfire_story import enabled as gwis_enabled

        armed = gwis_enabled() and autoship_on_critic_pass_enabled()
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="Current, attributed GWIS affected-area estimate with required checks and an area comparison chart.")
    if tweet_type == "spc_observed_tornado_damage":
        try:
            from src.editorial.spc_tornado_story import enabled as spc_enabled

            armed = spc_enabled() and autoship_on_critic_pass_enabled()
        except ImportError:
            armed = False
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="Observed tornado, preliminary damage, current source recheck and a bound timeline.")
    if tweet_type == "arpae_observed_reno_flood":
        try:
            from src.editorial import arpae_reno_story

            armed = arpae_reno_story.enabled() and autoship_on_critic_pass_enabled()
        except ImportError:
            armed = False  # Sealed preview has no live transport.
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="Observed Reno River threshold phase with a current gauge recheck and original chart.")
    if tweet_type == "asuncion_observed_river":
        from src.editorial.asuncion_river_story import enabled as asuncion_enabled

        armed = asuncion_enabled() and autoship_on_critic_pass_enabled()
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="New observed disaster-level episode at the Asunción gauge, with a current source and bound chart.")
    if tweet_type == "ina_observed_river":
        from src.editorial.observed_scope import INA_FLAG

        armed = enabled() and os.environ.get(INA_FLAG) == "1" and autoship_on_critic_pass_enabled()
        return ApprovalPolicy(key="ina_observed_gauge", mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="Same-gauge observed river change with the local evacuation threshold and a current-source reread.")
    if tweet_type == "mato_grosso_observed_flood":
        from src.editorial.mato_grosso_flood_story import enabled as mato_enabled

        armed = mato_enabled() and autoship_on_critic_pass_enabled()
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="Official statewide rain damage with a dated source and a current-source reread.")
    if tweet_type in ("eccc_area_heat_records", "cge_observed_city_flood"):
        from src.editorial.observed_scope import CGE_FLAG, ECCC_FLAG

        if tweet_type == "eccc_area_heat_records":
            flag = ECCC_FLAG
            reason = "Attributed observed daily area records with a historical comparison and a current-source reread."
        else:
            flag = CGE_FLAG
            reason = "Confirmed city overflows and scoped rainfall with a current municipal bulletin."
        armed = enabled() and os.environ.get(flag) == "1" and autoship_on_critic_pass_enabled()
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed, reason=reason)
    if tweet_type == "eccc_observed_pressure_record":
        try:
            from src.editorial.eccc_pressure_story import automatic_enabled

            armed = automatic_enabled()
        except ImportError:
            armed = False  # Sealed graphics preview does not include the live reader.
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="A current observed provincial land-pressure record with the original source revision.")
    if tweet_type == "cyclone_south_pacific_rarity":
        from src.editorial import jtwc_position_story

        armed = jtwc_position_story.enabled()
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="Current JTWC position with same-agency historical tracks and exact revision checks.")
    if tweet_type in {"jma_observed_snow_record", "nws_observed_snow_record"}:
        from src.editorial import jma_snow_story, nws_snow_story

        snow = jma_snow_story if tweet_type == jma_snow_story.KIND else nws_snow_story
        armed = snow.enabled() and autoship_on_critic_pass_enabled()
        reason = ("Observed 24-hour snowfall with a same-station historical comparison and source-owned chart."
                  if snow is jma_snow_story else
                  "Completed local calendar-day snowfall with a same-station date record and source-owned chart.")
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed, reason=reason)
    if tweet_type == "nws_observed_rain_statement":
        from src.editorial.nws_rain_story import enabled as nws_rain_enabled

        armed = nws_rain_enabled() and autoship_on_critic_pass_enabled()
        return ApprovalPolicy(key=tweet_type, mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="Separate nearby gauges in a current NWS statement, with required checks and its bound chart.")
    if tweet_type == "observed_metar_gust":
        return ApprovalPolicy(key="observed_airport_gust", mode="manual_only",
            recommended_delay_minutes=None, can_auto_approve=False,
            reason="A single airport gust needs supported context about rarity, scale or impact before it earns a story.")
    if tweet_type == "observed_metar_contrast":
        from src.data.awc_observed import enabled as awc_enabled
        armed = enabled() and awc_enabled() and autoship_on_critic_pass_enabled() and not routine_airport_hold(tweet_type)
        return ApprovalPolicy(key="observed_airport_pair", mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="Explicitly requested comparisons need exact-point rereads and all required checks. Routine runs require additional reader context.")
    if tweet_type == "satellite_precipitation_report":
        from src.data.rainfall_observed import settings_hold
        armed = settings_hold() is None
        return ApprovalPolicy(key="daily_satellite_rainfall_point", mode="armed_auto" if armed else "manual_only",
            recommended_delay_minutes=1 if armed else None, can_auto_approve=armed,
            reason="One completed-day satellite estimate; exact product/point/window, all required checks and current-source rereads remain mandatory.")
    copy_total = _candidate_total(candidate_score)
    is_strong = signal_total >= 72 and copy_total >= 72
    is_good = signal_total >= 66 and copy_total >= 68

    if tweet_type in ("official_warning", "nhc_advisory", "severe_weather"):
        from src.editorial.warning_automatic import approval_policy_fields
        warning_auto = approval_policy_fields(tweet_type)
        if warning_auto is not None:
            # Opt-in, default-off typed warning TEXT. Arming and every send still need the
            # family's current-source owner plus the episode and qualified-copy rules.
            return ApprovalPolicy(**warning_auto)

    if tweet_type == "official_warning":
        return ApprovalPolicy(key="official_warning_manual", mode="manual_only",
            recommended_delay_minutes=None, can_auto_approve=False,
            reason="An attributed prospective warning requires manual source review.")

    if tweet_type == "nhc_advisory":
        return ApprovalPolicy(key="nhc_advisory_manual", mode="manual_only",
            recommended_delay_minutes=None, can_auto_approve=False,
            reason="An attributed NHC forecast advisory requires manual source review.")

    if tweet_type == "hot10":
        if is_good:
            return ApprovalPolicy(
                key="hot10_fast_lane",
                mode="armed_auto",
                recommended_delay_minutes=20,
                can_auto_approve=True,
                reason="Recurring low-sensitivity leaderboard with strong signal and copy.",
            )
        return ApprovalPolicy(
            key="hot10_review",
            mode="suggested_auto",
            recommended_delay_minutes=30,
            can_auto_approve=True,
            reason="Hot 10 is usually safe to queue, but weaker copy should get a quick look first.",
        )

    if tweet_type == "co2_milestone":
        if is_strong:
            return ApprovalPolicy(
                key="co2_auto_window",
                mode="armed_auto",
                recommended_delay_minutes=45,
                can_auto_approve=True,
                reason="High-confidence atmospheric signal with low human-harm risk.",
            )
        return ApprovalPolicy(
            key="co2_review",
            mode="suggested_auto",
            recommended_delay_minutes=90,
            can_auto_approve=True,
            reason="CO2 drafts are safe to auto-queue, but middling copy should wait for review.",
        )

    if tweet_type == "ch4_milestone":
        if is_strong:
            return ApprovalPolicy(
                key="ch4_auto_window",
                mode="armed_auto",
                recommended_delay_minutes=45,
                can_auto_approve=True,
                reason="High-confidence atmospheric methane signal with low human-harm risk.",
            )
        return ApprovalPolicy(
            key="ch4_review",
            mode="suggested_auto",
            recommended_delay_minutes=90,
            can_auto_approve=True,
            reason="Methane drafts are safe to auto-queue, but middling copy should wait for review.",
        )

    if tweet_type == "oscillation_transition":
        return ApprovalPolicy(
            key="oscillation_transition_auto_window",
            mode="armed_auto",
            recommended_delay_minutes=60,
            can_auto_approve=True,
            reason="High-confidence NOAA monthly climate-mode phase shift with low blast radius.",
        )

    if tweet_type in {"oscillation_extreme", "oscillation_alignment"}:
        return ApprovalPolicy(
            key="oscillation_review",
            mode="suggested_auto",
            recommended_delay_minutes=90,
            can_auto_approve=True,
            reason="Low-sensitivity climate-mode signal, but long-cycle framing benefits from review.",
        )

    if tweet_type == "ozone_hole_peak":
        return ApprovalPolicy(
            key="ozone_hole_review",
            mode="suggested_auto",
            recommended_delay_minutes=120,
            can_auto_approve=True,
            reason="Annual NASA ozone-hole recovery signal. Review window keeps the framing measured.",
        )

    if tweet_type in {"country_high", "country_low"}:
        # The biggest story the pipeline produces — but rare enough to keep
        # a human-aware review window. Suggested-auto, longer delay.
        return ApprovalPolicy(
            key="country_record_review",
            mode="suggested_auto",
            recommended_delay_minutes=120,
            can_auto_approve=True,
            reason="Country-level archive record — rare, elite signal. Review window gives the human a chance to polish the framing.",
        )

    if tweet_type == "ice_mass_record":
        return ApprovalPolicy(
            key="ice_mass_review",
            mode="suggested_auto",
            recommended_delay_minutes=105,
            can_auto_approve=True,
            reason="GRACE ice-mass milestone — rare, elite signal. Mid-length review window for framing polish.",
        )

    if tweet_type in {"record", "record_low", "sea_ice_record", "enso", "extreme_wave"}:
        return ApprovalPolicy(
            key="editorial_hold",
            mode="suggested_auto",
            recommended_delay_minutes=90 if tweet_type.startswith("record") else 120,
            can_auto_approve=True,
            reason="Low-sensitivity climate/weather signal that benefits from a slower editorial timer.",
        )

    if tweet_type == "regional_sst_anomaly":
        return ApprovalPolicy(
            key="regional_sst_anomaly_manual",
            mode="manual_only",
            recommended_delay_minutes=None,
            can_auto_approve=False,
            reason=(
                "New per-region SST anomaly signal from NOAA CRW gridded data. "
                "Verify basin, area-weighted anomaly magnitude, and grid freshness "
                "before posting."
            ),
        )

    if tweet_type == "marine_heatwave":
        return ApprovalPolicy(
            key="marine_heatwave_review",
            mode="suggested_auto",
            recommended_delay_minutes=90,
            can_auto_approve=True,
            reason=(
                "Ocean-SST streak signal — low human-harm risk, high accuracy "
                "from a single well-known dataset. Short review window lets a "
                "human polish framing before auto-post."
            ),
        )

    if tweet_type in ("air_quality_hazard", "dust_event"):
        from src.data.air_quality_current import AUTO_DELAY_MINUTES, auto_text_enabled
        if auto_text_enabled(tweet_type):
            # Opt-in, default-off forecast TEXT. Arming and every send still need the
            # per-source current/episode/text-only eligibility in air_quality_current.
            return ApprovalPolicy(
                key="pm25_forecast_auto_text" if tweet_type == "air_quality_hazard" else "dust_forecast_auto_text",
                mode="armed_auto",
                recommended_delay_minutes=AUTO_DELAY_MINUTES,
                can_auto_approve=True,
                reason="Opt-in current model-forecast text; a live source re-read gates arming and sending.",
            )

    if (
        tweet_type in {
            "fire",
            "fire_footprint",
            "reported_fire_incident_size",
            "severe_weather",
            "global_disaster",
            "usgs_earthquake",
            "global_flood",
            "storm_surge",
            "river_flood",
            "drought",
            "coral_bleaching",
            "precipitation_extreme",
            "snow_extreme",
            "seasonal_snow_record",
            "air_quality_hazard",
            "dust_event",
            "absolute_extreme",
            "wet_bulb_extreme",
            "regional_anomaly",
            "heat_records_cluster",
            "synthesis_marine_compound",
        }
        or tweet_type.startswith("cyclone_")
    ):
        return ApprovalPolicy(
            key="manual_only",
            mode="manual_only",
            recommended_delay_minutes=None,
            can_auto_approve=False,
            reason="Potential human-impact event. Keep explicit human approval in the loop.",
        )

    if tweet_type.startswith("synthesis_"):
        return ApprovalPolicy(
            key="synthesis_review",
            mode="suggested_auto",
            recommended_delay_minutes=120,
            can_auto_approve=True,
            reason="Cross-source synthesis claim — factually brittle by nature. Keep a 120-minute review window so a human can verify the framing before auto-post.",
        )

    return ApprovalPolicy(
        key="default_review",
        mode="suggested_auto",
        recommended_delay_minutes=120,
        can_auto_approve=True,
        reason="No explicit policy matched, so default to a conservative review window.",
    )
