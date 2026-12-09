"""State management via pluggable durable backends."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from hashlib import sha256
import json
import os
import re
from datetime import UTC, date, datetime, timedelta
from typing import Any, Callable, cast
from urllib.parse import unquote
from uuid import uuid4

import requests

from src.state_schema import (
    BotState,
    NIFC_TIER_TRACKING_UNAVAILABLE,
    CoverageRecord,  # noqa: F401 — re-exported for callers
    CycloneWindObservation,
    DroughtSnapshot,
    MemoryState,
    OceanSSTStreak,
    RecordStreakEntry,
    SourceHealth,
    SourceHealthRun,
    SynthesisComponents,
)
from src.storage import sqlite_store
from src.data.metric_history import merge_metric_rows
from src.two_bot.json_utils import json_default
from src.two_bot.usage_observations import merge_observations
from src.editorial.publication import automatic_approval_allowed, merge_publication_control
from src.data.temperature_history_store import merge_temperature_history
from src.editorial.revisions import decision_revision, draft_identity, fingerprint, has_unresolved_publish, merge_passive_maps, passive_comparison_value, normalize_passive_snapshots

GIST_ID = os.environ.get("GIST_ID", "")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
STATE_FILENAME = "state.json"
ALERTS_CATCHUP_FILENAME = "scheduled-alerts-catchup.json"
STATE_BACKEND = os.environ.get("THEHEAT_STATE_BACKEND", "").lower()
DB_PATH = os.environ.get("THEHEAT_DB_PATH", "")
MAX_DRAFTS = 200
MAX_SHIPPED_TWEETS = 200
MAX_SUPPRESSIONS = 100
STATE_SIZE_WARNING_BYTES = 800_000
SOURCE_HEALTH_MAX_RUNS = 10
COVERAGE_WINDOW_DAYS = 21
RECENT_RECORD_TTL_DAYS = 90
RECORD_STORE_RETENTION_YEARS = 10
SYNTHESIS_COMPONENT_RETENTION_DAYS = 14
REJECTED_DRAFT_RETENTION_DAYS = 30
REJECTED_DRAFT_GUARDRAIL_COUNT = 10
_DRAFT_CAP_PROTECTED_STATUSES = {"pending", "approved", "posted"}
_TIER_TOUCH_SEPARATOR = "::"
_GIST_WRITE_ACK: ContextVar[str | None] = ContextVar("gist_write_ack", default=None)
_TIER_TTLS_DAYS = {
    "fire_complex_tiers": 90,
    "cyclone_tiers": 30,
    "cyclone_land_threat_pairs": 30,
    "heat_records_cluster_fired": 30,
    "flood_activation_tiers": 60,
}


DEFAULT_STATE: BotState = {
    "publication_control": {},
    "temperature_history": {},
    "last_hot10": {"date": None, "cities": []},
    "streaks": {},
    "posted_events": [],
    "daily_tweet_count": {},
    # Running count of CO2 tweets per calendar year, keyed by "YYYY".
    # Enforced by _co2_annual_cap_reached() in main.py (cap: 12/year).
    "co2_annual_count": {},
    # Atmospheric methane milestone state (Lane 08). Count is keyed by
    # calendar year; last_milestone dedupes the NOAA monthly series.
    "ch4_annual_count": {},
    "ch4_last_milestone": None,
    # Monthly climate-mode indices (Lane 14). Counts are keyed by calendar
    # year; last_phase records the newest observed sign so state/debug views
    # can show the current regime even when no draft fires.
    "nao_annual_count": {},
    "ao_annual_count": {},
    "pdo_annual_count": {},
    "nao_last_phase": None,
    "ao_last_phase": None,
    "pdo_last_phase": None,
    # Antarctic ozone hole annual peak state. Keyed by year string.
    "ozone_hole_last_peak": {},
    "ozone_hole_annual_count": {},
    # Air quality tier dedup. Updated only after a draft succeeds.
    "air_quality_pm25_tiers": {},
    "air_quality_dust_tiers": {},
    "drafts": [],
    "run_history": [],
    "coverage_log": [],  # rolling per-surfaced-event geography for the coverage watch
    # Newsworthiness lane (Bet A phase 0, flag-gated): what the world reports.
    "news_events": [],
    # Rolling {event_id, category, type, city, where, date} for every enqueued
    # candidate — the news-gap watch's "what did we detect?" side. There is no
    # other durable candidate registry (suppressions hold near-misses only).
    "candidates_log": [],
    "errors": [],
    # Suppressed signals: events the bot observed but the editorial gate killed
    # before they could become drafts. Populated by _record_suppression() in
    # main.py when score.total < score.threshold and the gap is small enough
    # to be interesting (configurable near-miss filter).
    "suppressions": [],
    "memory": {
        "ongoing_events": [],
        "used_era_anchors": [],
        "used_peer_comparisons": [],
        "used_framings": [],
        "shipped_tweets": [],
    },
    # Tracks the hottest/coldest reading we've seen for each city across
    # the full history we have access to (Open-Meteo archive, ~1940 onward).
    # Used for "hottest since X year" detection.
    "city_all_time_max": {},  # {city: {"temp_c": float, "year": int}}
    "city_all_time_min": {},  # {city: {"temp_c": float, "year": int}}
    # Monthly extremes. Structure: {city: {"1": {...}, "2": {...}, ...}}
    "city_monthly_max": {},
    "city_monthly_min": {},
    # Record-breaking streaks: consecutive days a city has broken its daily record.
    "record_streaks": {},  # {city_or_station_id: {"days": int, "last_date": "YYYY-MM-DD", "start_date": "YYYY-MM-DD"}}
    # Consecutive fetch failures per data source (reset on success).
    # Used to fire a structural alert when a source goes silent for 3+ cycles.
    "data_source_failures": {},  # {source_key: consecutive_failure_count}
    # Rolling 7-day source-health counters keyed by run source.
    # Populated from alert run telemetry so every source row gets a durable
    # health observation, not just the last 20-run dashboard window.
    "source_health": {},
    # Derived expiry per tracked credential (dashboard counter). Holds only the
    # expiry date, never the token; recomputed each run from the environment.
    "credential_expiry": {},
    # Compact last-good readings for slow-moving sources. Each entry is a
    # derived detector input, never raw fetched rows.
    "last_good_readings": {},
    # Durable publish intent ledger, keyed by event_id. Written before posting
    # so an interrupted publish pass can avoid immediately re-posting a draft.
    "publish_ledger": {},
    # Public engagement metrics for posted X tweets, keyed by tweet_id.
    "tweet_metrics": {},
    # Per-day LLM usage ledger (economics P0.6): day → "stage|model" →
    # {calls, in, cached_in, cache_write, out, usd}. Pruned to
    # usage_ledger.LLM_USAGE_RETENTION_DAYS days — single-digit KB (#390).
    "llm_usage": {},
    "llm_usage_observations": {},
    "writer_negative_cache": {},
    # Monotonic state revision used to detect and re-merge gist write conflicts.
    "_state_rev": 0,
    # Global ocean SST archive-high streak. Two-field state:
    # seeded flips True after first observation (enables silent bootstrap);
    # last_milestone_fired tracks which milestone we last tweeted so
    # same-day re-runs don't double-fire.
    "ocean_sst_streak": {
        "seeded": False,
        "last_milestone_fired": None,
    },
    # GRACE-FO ice mass loss (Lane 2). See docs/conductor-lanes/02-ice-events.md.
    # Worst single-month mass-delta per region. `gt` is month-over-month
    # change in gigatons (negative = loss). More-negative = new record.
    "ice_mass_max_loss": {},  # {region: {"gt": float, "month": "YYYY-MM"}}
    # Last fired cumulative-loss milestone per region (negative threshold).
    # Next milestone fires at this value minus MILESTONE_STEP_GT.
    "ice_mass_last_milestone": {},  # {region: float}
    # Latest month we've successfully processed per region. Prevents re-eval
    # of the same month within a publication cycle.
    "ice_mass_last_seen": {},  # {region: "YYYY-MM"}
    # Running count of ice_mass tweets per calendar year (cap: 8/year).
    "ice_annual_count": {},  # {year_str: int}
    # GPM IMERG precipitation state. Daily records are keyed by
    # country:city:MM-DD. Recent rows are keyed by country:city.
    "precip_daily_records": {},
    "precip_recent_by_city": {},
    # NSIDC Snow Today state. Daily gain records are keyed by station:MM-DD.
    # Seasonal records and recent rows are keyed by station.
    "snow_daily_swe_gain_records": {},
    "snow_recent_by_station": {},
    "snow_annual_count": {},
    "seasonal_snow_records": {},
    # Per-complex tier dedup for fire footprint (GWIS). Integer index into
    # TIERS_HECTARES. Prevents re-tweeting the same fire at every update;
    # only tier upgrades trigger a new draft.
    "fire_complex_tiers": {},
    # Per-reef DHW threshold dedup. Values are the highest tweeted
    # threshold in °C-weeks (4, 8, or 12).
    "coral_dhw_last_tier": {},
    # Running count of coral-bleaching DHW tweets per calendar year
    # (cap: 16/year).
    "coral_dhw_annual_count": {},
    # Regional SST anomaly tier dedup. Keyed as "{YYYY}/{slug}" so lagged
    # CRW readings rotate annually by the reading date, not the cron date.
    "sst_anom_last_tier": {},
    # Running count of regional SST anomaly tweets per reading calendar year.
    "sst_anom_annual_count": {},
    # Reanalysis regional-anomaly onset guard. Keyed by region slug; value is the
    # window_start ISO date of the last attempted event, so a sustained spell does
    # not re-enter the writer pipeline every day. Written at attempt time (§D).
    "reganom_last_fired": {},  # {region_slug: "YYYY-MM-DD"}
    # Per-storm NHC/JTWC Saffir-Simpson tier dedup. Keys include source
    # (e.g. "nhc:al012026") so basin identifiers cannot collide.
    "cyclone_tiers": {},
    # Rolling per-storm wind observations retained for rapid-intensification
    # detection across scheduled runs.
    "cyclone_wind_history": {},
    # Visibility counter only; no cap yet.
    "cyclone_annual_count": {},
    # One-shot land-threat dedup (#375): tracking_key -> drafted landmass
    # slugs. A (storm, landmass) pair drafts exactly once, ever; recorded
    # only on draft SUCCESS (the fire_complex_tiers callback pattern).
    "cyclone_land_threat_pairs": {},
    # Per-cluster/date dedup for the heat records-cluster class (#414):
    # event_id -> signal_date. Recorded only on draft SUCCESS (a killed draft
    # retries next cycle); TTL-pruned. The generic posted_events guard only
    # sees per-event ids, so this map is consulted explicitly in detection.
    "heat_records_cluster_fired": {},
    # Per-Copernicus EMS activation severity dedup for global flood events.
    "flood_activation_tiers": {},
    # Flat sidecar timestamps for tier TTL pruning. Tier dict values stay bare
    # ints/strings for backwards compatibility; keys are "{tier_dict}::{id}".
    "tier_touch_ts": {},
    # Visibility counter only; no cap yet.
    "flood_annual_count": {},
    # ISO date of last fire-footprint (NIFC) poll. Used as a once-per-day gate.
    "fire_footprint_last_run": None,
    # Cross-source synthesis layer (src/editorial/synthesis.py).
    "synthesis_components": {
        "fires": {},              # {state: [{event_id, frp, region, at}]}
        "heats": {},              # {state: [{event_id, kind, city, value_c, at}]}
        "drought_snapshot": None, # {updated_at, entries: [...]}
    },
    # {rule_name: {region: last_fired_at_iso}}
    "synthesis_cooldown": {},
}


class StateReadError(RuntimeError):
    """Raised when a configured durable backend cannot be read safely."""


def _fresh_state() -> BotState:
    """Return an isolated copy of the default state."""
    return deepcopy(DEFAULT_STATE)


def get_memory(state: BotState) -> MemoryState:
    """Return state memory, backfilled with the current first-build schema."""

    default_memory = deepcopy(DEFAULT_STATE["memory"])
    current = state.setdefault("memory", {})
    if not isinstance(current, dict):
        current = {}
        state["memory"] = current
    # Iteration uses runtime keys; widen to plain dict so TypedDict's
    # literal-key restriction on setdefault doesn't apply during backfill.
    current_writeable: dict = cast(dict, current)
    for key, value in default_memory.items():
        current_writeable.setdefault(key, value)
    return current


def set_memory(state: BotState, memory: MemoryState | dict) -> BotState:
    """Replace state memory after backfilling the first-build schema."""

    state["memory"] = cast(MemoryState, deepcopy(memory) if isinstance(memory, dict) else {})
    get_memory(state)
    return state


def _normalize_state(state: BotState | dict | None) -> BotState:
    """Ensure all expected top-level keys exist in the state payload."""
    normalized: BotState = _fresh_state()
    if isinstance(state, dict):
        normalized.update(cast(BotState, state))
    get_memory(normalized)
    return normalized


def _headers():
    return {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
    }


def _configured_backend() -> str:
    state_backend = os.environ.get("THEHEAT_STATE_BACKEND", STATE_BACKEND).strip().lower()
    db_path = os.environ.get("THEHEAT_DB_PATH", DB_PATH)
    if state_backend in {"gist", "sqlite"}:
        return state_backend
    if state_backend:
        raise StateReadError(f"Unsupported state backend: {state_backend!r}; use gist or sqlite")
    return "sqlite" if db_path else "gist"


def _parse_state_timestamp(value: str | None) -> datetime:
    fallback = datetime.fromtimestamp(0, UTC)
    if not value:
        return fallback
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return fallback
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _utc_iso(moment: datetime | None = None) -> str:
    when = moment or datetime.now(UTC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return when.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _coerce_utc_datetime(value: datetime | date | str) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=UTC)
    return _parse_state_timestamp(str(value))


def _merge_ordered_unique(current: list, incoming: list, max_items: int | None = None) -> list:
    merged = []
    seen = set()
    for item in [*(current or []), *(incoming or [])]:
        if item in seen:
            continue
        seen.add(item)
        merged.append(item)
    if max_items is not None and len(merged) > max_items:
        return merged[-max_items:]
    return merged


def _draft_status_rank(draft: dict) -> int:
    return {
        "posted": 4,
        "approved": 3,
        "rejected": 2,
        "pending": 1,
    }.get(draft.get("status") or "", 0)


def _draft_recency_key(draft: dict) -> tuple[datetime, int]:
    return (
        _parse_state_timestamp(
            draft.get("updated_at")
            or draft.get("posted_at")
            or draft.get("approved_at")
            or draft.get("created_at")
        ),
        _draft_status_rank(draft),
    )


def _draft_retention_timestamp(draft: dict) -> datetime:
    parsed = _parse_state_timestamp(draft.get("created_at"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _draft_attempt_protected(draft: dict) -> bool:
    return bool(
        draft.get("publish_intent_id")
        or draft.get("revision_conflicts")
        or draft.get("publish_outcome") in {"submitted", "unknown"}
        or (
            (draft.get("autoship_attempted") or draft.get("last_publish_attempt_at"))
            and draft.get("publish_outcome") not in {"not_sent", "confirmed"}
        )
    )


def _unique_snapshots(rows: list) -> list[dict]:
    by_fingerprint = {fingerprint(row): deepcopy(row) for row in rows if isinstance(row, dict)}
    return [by_fingerprint[key] for key in sorted(by_fingerprint)]


def _revision_snapshot(draft: dict) -> dict:
    return deepcopy({key: value for key, value in draft.items() if key not in {"revision_history", "revision_conflicts"}})


def _merge_draft_pair(current: dict, incoming: dict) -> dict:
    """Reconcile observed snapshots; this is not an atomic Gist write guard."""
    current_identity, incoming_identity = draft_identity(current), draft_identity(incoming)
    current_key = (current_identity["content_revision"], decision_revision(current), *_draft_recency_key(current), fingerprint(current_identity))
    incoming_key = (incoming_identity["content_revision"], decision_revision(incoming), *_draft_recency_key(incoming), fingerprint(incoming_identity))
    winner, loser = (incoming, current) if incoming_key >= current_key else (current, incoming)
    out = deepcopy(winner)
    if "writer_observations" in current or "writer_observations" in incoming:
        out["writer_observations"] = merge_passive_maps(*(row["writer_observations"] for row in (current, incoming) if "writer_observations" in row))
    same_identity = current_identity == incoming_identity
    histories = [*current.get("revision_history", []), *incoming.get("revision_history", [])]
    if not same_identity or current.get("review_binding") != incoming.get("review_binding") or current.get("approval_binding") != incoming.get("approval_binding"):
        histories.append(_revision_snapshot(loser))
    if histories:
        out["revision_history"] = _unique_snapshots(histories)
    winning_revision = draft_identity(winner)["content_revision"]
    conflicts = [
        row for draft in (current, incoming)
        if draft_identity(draft)["content_revision"] == winning_revision
        for row in draft.get("revision_conflicts", [])
    ]
    if not same_identity and current_identity["content_revision"] == incoming_identity["content_revision"]:
        conflicts.extend([_revision_snapshot(current), _revision_snapshot(incoming)])
    if same_identity and decision_revision(current) == decision_revision(incoming) and current.get("approval_binding") != incoming.get("approval_binding"):
        conflicts.extend([_revision_snapshot(current), _revision_snapshot(incoming)])
    if conflicts:
        out["revision_conflicts"] = _unique_snapshots(conflicts)
        out.pop("approval_binding", None)
        out.pop("auto_approve_at", None)
        out.pop("autoship_on_critic_pass", None)
    # A losing row can contain a real platform attempt or receipt. Content and
    # publication evidence must not compete in the timestamp winner selection.
    if same_identity and loser.get("tweet_id"):
        for key in ("tweet_id", "posted_at", "last_publish_attempt_at"):
            if loser.get(key):
                out[key] = deepcopy(loser[key])
        if winner.get("tweet_id") not in (None, "", loser["tweet_id"]):
            out.pop("undated_receipt_spacing_at", None)
        losing_clock = _retention_timestamp(loser.get("undated_receipt_spacing_at"))
        winning_clock = _retention_timestamp(out.get("undated_receipt_spacing_at"))
        if losing_clock is not None and (winning_clock is None or losing_clock > winning_clock):
            out["undated_receipt_spacing_at"] = loser["undated_receipt_spacing_at"]
        out["status"] = "posted"
        out["publish_outcome"] = "confirmed"
    elif not same_identity and (loser.get("tweet_id") or _draft_attempt_protected(loser)):
        # Queue authorization alone can be revoked by an edit. Platform evidence
        # cannot; keep its full original-text snapshot and block this revision.
        if loser.get("tweet_id") or loser.get("autoship_attempted") or loser.get("last_publish_attempt_at") or loser.get("publish_outcome") in {"submitted", "unknown"}:
            out["autoship_attempted"] = True
            out["publish_outcome"] = "unknown"
            out["post_error"] = "Publication evidence exists for a different draft revision; reconciliation required."
            if loser.get("last_publish_attempt_at"):
                out["last_publish_attempt_at"] = loser["last_publish_attempt_at"]
    elif same_identity and _draft_attempt_protected(loser):
        # Only a terminal result for the same attempt can supersede uncertainty.
        same_attempt = loser.get("last_publish_attempt_at") == out.get("last_publish_attempt_at")
        if not (same_attempt and out.get("publish_outcome") in {"not_sent", "confirmed"}):
            if loser.get("autoship_attempted") or loser.get("last_publish_attempt_at") or loser.get("publish_outcome") in {"submitted", "unknown"}:
                out["autoship_attempted"] = True
                out["publish_outcome"] = "unknown"
                if loser.get("last_publish_attempt_at"):
                    out["last_publish_attempt_at"] = loser["last_publish_attempt_at"]
    return out


def _enforce_draft_cap(drafts: list[dict], max_items: int) -> list[dict]:
    if len(drafts) <= max_items:
        return drafts

    protected = [
        draft for draft in drafts
        if draft.get("status") in _DRAFT_CAP_PROTECTED_STATUSES or _draft_attempt_protected(draft)
    ]
    if len(protected) >= max_items:
        return protected

    slots = max_items - len(protected)
    cap_candidates = [
        draft for draft in drafts
        if draft.get("status") not in _DRAFT_CAP_PROTECTED_STATUSES and not _draft_attempt_protected(draft)
    ]
    capped_candidates = cap_candidates[-slots:] if slots > 0 else []
    keep_ids = {id(draft) for draft in [*protected, *capped_candidates]}
    return [draft for draft in drafts if id(draft) in keep_ids]


def _trim_drafts(state: BotState, max_items: int, *, now: datetime | None = None) -> None:
    cutoff = (now or datetime.now(UTC)) - timedelta(days=REJECTED_DRAFT_RETENTION_DAYS)
    retained = []
    expired_rejected = []
    for draft in state.get("drafts", []):
        if draft.get("status") == "rejected" and not _draft_attempt_protected(draft) and _draft_retention_timestamp(draft) < cutoff:
            expired_rejected.append(draft)
            continue
        retained.append(draft)

    if not retained and expired_rejected:
        expired_rejected.sort(key=_draft_retention_timestamp)
        retained = expired_rejected[-REJECTED_DRAFT_GUARDRAIL_COUNT:]

    state["drafts"] = _enforce_draft_cap(retained, max_items)


def trim_drafts(state: BotState) -> None:
    """Trim durable drafts in place.

    Policy:
    - all pending and approved drafts are kept indefinitely for human review/delivery
    - all posted drafts are kept indefinitely for audit trail
    - unresolved publication attempts and revision conflicts are kept indefinitely
    - rejected drafts older than 30 days by created_at are dropped
    - if every draft would be dropped, keep the newest 10 rejected drafts
      as a guardrail for state/audit continuity
    - after time-trim, enforce the 200-cap against unprotected drafts only
    """

    _trim_drafts(state, MAX_DRAFTS)


def _merge_drafts(current: list[dict], incoming: list[dict], max_items: int = MAX_DRAFTS, *, now: datetime | None = None) -> list[dict]:
    merged: dict[str, dict] = {}
    anonymous: list[dict] = []

    for draft in [*(current or []), *(incoming or [])]:
        # Identity uses the durable JSON representation (dates and other source
        # scalar values are serialized by the existing state writer contract).
        draft_copy = json.loads(json.dumps(draft, default=json_default))
        draft_copy = normalize_passive_snapshots(draft_copy)
        draft_id = draft_copy.get("id")
        if not draft_id:
            anonymous.append(draft_copy)
            continue
        existing = merged.get(draft_id)
        merged[draft_id] = draft_copy if existing is None else _merge_draft_pair(existing, draft_copy)

    ordered = list(merged.values()) + anonymous
    ordered.sort(
        key=lambda draft: (
            _parse_state_timestamp(draft.get("created_at") or draft.get("updated_at")),
            _parse_state_timestamp(draft.get("updated_at") or draft.get("created_at")),
        )
    )
    state: BotState = {"drafts": ordered}
    _trim_drafts(state, max_items, now=now)
    return state["drafts"]


_COMPLETED_RUN_STATUSES = ("success", "partial_failure", "failed")


def _run_excludes_retention(run: dict) -> bool:
    return any(run.get(key, False) is not False for key in ("configuration_only", "collection_paused"))


def _synthesis_run_outcome(run: dict) -> bool | None:
    sources = run.get("sources")
    if not isinstance(sources, list):
        return None
    stages = [source.get("status") for source in sources if isinstance(source, dict)
              and source.get("source") == "synthesis_fire_drought_heat"]
    return (stages == ["success"] and run.get("status") != "failed") if stages else None


def _run_retention_conflict(current: dict, incoming: dict) -> bool:
    if any(run.get("retention_conflict", False) is not False for run in (current, incoming)):
        return True
    from scripts.alerts_lane_catchup import ALERT_MODES, collection_clock

    # The recovery reader uses both incomplete and completed collector clocks.
    current_mode, incoming_mode = current.get("mode"), incoming.get("mode")
    exclusions_differ = _run_excludes_retention(current) != _run_excludes_retention(incoming)
    if current_mode in ALERT_MODES or incoming_mode in ALERT_MODES:
        if current_mode != incoming_mode or exclusions_differ:
            return True
        if current.get("started_at") != incoming.get("started_at"):
            try:
                if collection_clock(current) != collection_clock(incoming):
                    return True
            except (ValueError, OverflowError):
                return True
    if any(run.get("status") not in _COMPLETED_RUN_STATUSES for run in (current, incoming)):
        return False
    if exclusions_differ:
        return True
    earlier, later = _synthesis_run_outcome(current), _synthesis_run_outcome(incoming)
    return earlier is not None and later is not None and earlier != later


def retain_run_history(ordered: list[dict], max_items: int = 20) -> list[dict]:
    """Keep the latest collection evidence inside the existing run-history limit."""
    recent = ordered[:max_items]
    if len(ordered) <= max_items or max_items < 2:
        return recent
    from scripts.alerts_lane_catchup import collection_clock

    now = datetime.now(UTC)
    newest: tuple[datetime, int] | None = None
    uncertain: int | None = None
    future_skip: tuple[datetime, int] | None = None
    for index, run in enumerate(ordered):
        try:
            clock = collection_clock(run)
        except (ValueError, OverflowError):
            if uncertain is None:
                uncertain = index
            continue
        if clock is None:
            continue
        started, skipped = clock
        if skipped:
            if started > now and (future_skip is None or started > future_skip[0]):
                future_skip = (started, index)
        elif newest is None or started > newest[0]:
            newest = (started, index)

    # Preserve the actual clock and the presence of ambiguity independently.
    # Dropping a contradiction on a sender-only save must not arm catch-up.
    required = set()
    if uncertain is not None:
        required.add(uncertain)
    elif future_skip is not None:
        required.add(future_skip[1])
    if newest is not None:
        required.add(newest[1])
    if all(index < max_items for index in required):
        return recent
    keep = set(required)
    for index in range(max_items):
        if len(keep) == max_items:
            break
        keep.add(index)
    return [ordered[index] for index in sorted(keep)]


def _merge_run_history(current: list[dict], incoming: list[dict], max_items: int = 20) -> list[dict]:
    from scripts.alerts_lane_catchup import ALERT_MODES

    merged: dict[str, dict] = {}
    anonymous: list[dict] = []
    for run in [*(current or []), *(incoming or [])]:
        run_copy = deepcopy(run)
        run_id = run_copy.get("id")
        if not run_id:
            anonymous.append(run_copy)
            continue
        existing = merged.get(run_id)
        if existing is None:
            merged[run_id] = run_copy
            continue
        existing_key = (
            _parse_state_timestamp(existing.get("ended_at") or existing.get("started_at")),
            len(existing.get("sources", [])),
        )
        candidate_key = (
            _parse_state_timestamp(run_copy.get("ended_at") or run_copy.get("started_at")),
            len(run_copy.get("sources", [])),
        )
        selected = run_copy if candidate_key >= existing_key else existing
        # Preserve the chosen run detail and retain conflicting expiry evidence
        # through later saves, even when they carry just one copy of this run.
        if _run_retention_conflict(existing, run_copy):
            existing_collector = existing.get("mode") in ALERT_MODES
            incoming_collector = run_copy.get("mode") in ALERT_MODES
            if existing_collector != incoming_collector:
                # A sender-only row cannot carry visible collector uncertainty.
                selected = existing if existing_collector else run_copy
            selected["retention_conflict"] = True
        merged[run_id] = selected

    ordered = list(merged.values()) + anonymous
    ordered.sort(
        key=lambda run: _parse_state_timestamp(run.get("started_at") or run.get("ended_at")),
        reverse=True,
    )
    return retain_run_history(ordered, max_items)


def _merge_coverage_log(current: list[dict], incoming: list[dict]) -> list[dict]:
    """Merge two coverage_log lists, deduplicating on event_id.

    Records without an event_id (anonymous) are appended without dedup.
    The merged list preserves the last-writer value for each event_id.
    """
    by_id: dict[str, dict] = {}
    anonymous: list[dict] = []
    for rec in [*(current or []), *(incoming or [])]:
        rec_id = rec.get("event_id")
        if not rec_id:
            anonymous.append(dict(rec))
        else:
            by_id[rec_id] = dict(rec)
    return [*by_id.values(), *anonymous]


def _news_event_key(ev: dict) -> tuple:
    return (
        str(ev.get("kind") or ""),
        str(ev.get("headline") or ""),
        str(ev.get("window_start") or ""),
    )


def _merge_news_events(current: list[dict], incoming: list[dict]) -> list[dict]:
    """Dedup on (kind, headline, window_start); last writer wins."""
    by_key: dict[tuple, dict] = {}
    for rec in [*(current or []), *(incoming or [])]:
        if isinstance(rec, dict):
            by_key[_news_event_key(rec)] = dict(rec)
    return list(by_key.values())


def _retain_latest_state_size(errors: list[dict]) -> list[dict]:
    """Keep one size measurement so repeated saves cannot crowd out failures."""
    warnings = [index for index, error in enumerate(errors) if error.get("source") == "state_size"]
    if len(warnings) < 2:
        return errors
    latest = max(warnings, key=lambda index: _parse_state_timestamp(errors[index].get("ts")))
    return [error for index, error in enumerate(errors) if error.get("source") != "state_size" or index == latest]


def _merge_errors(current: list[dict], incoming: list[dict], max_items: int = 50) -> list[dict]:
    merged = []
    seen = set()
    for error in [*(current or []), *(incoming or [])]:
        key = (error.get("source"), error.get("ts"), error.get("msg"))
        if key in seen:
            continue
        seen.add(key)
        merged.append(deepcopy(error))
    merged.sort(key=lambda error: _parse_state_timestamp(error.get("ts")))
    return _retain_latest_state_size(merged)[-max_items:]


def _merge_suppressions(current: list[dict], incoming: list[dict], max_items: int = MAX_SUPPRESSIONS) -> list[dict]:
    """Merge suppression records. Dedupe by id (latest ts wins), then trim."""
    merged: dict[str, dict] = {}
    anonymous: list[dict] = []
    for supp in [*(current or []), *(incoming or [])]:
        supp_copy = deepcopy(supp)
        supp_id = supp_copy.get("id")
        if not supp_id:
            anonymous.append(supp_copy)
            continue
        existing = merged.get(supp_id)
        if existing is None:
            merged[supp_id] = supp_copy
            continue
        if _parse_state_timestamp(supp_copy.get("ts")) >= _parse_state_timestamp(existing.get("ts")):
            merged[supp_id] = supp_copy

    ordered = list(merged.values()) + anonymous
    ordered.sort(key=lambda supp: _parse_state_timestamp(supp.get("ts")))
    return ordered[-max_items:]


def _merge_memory(current: MemoryState | None, incoming: MemoryState | None) -> MemoryState:
    base: MemoryState = deepcopy(DEFAULT_STATE["memory"])
    if isinstance(current, dict):
        base.update(deepcopy(current))
    next_memory: MemoryState = deepcopy(DEFAULT_STATE["memory"])
    if isinstance(incoming, dict):
        next_memory.update(deepcopy(incoming))

    merged: MemoryState = deepcopy(DEFAULT_STATE["memory"])
    merged["used_era_anchors"] = _merge_ordered_unique(
        base.get("used_era_anchors", []),
        next_memory.get("used_era_anchors", []),
    )
    merged["used_peer_comparisons"] = _merge_ordered_unique(
        base.get("used_peer_comparisons", []),
        next_memory.get("used_peer_comparisons", []),
    )
    merged["used_framings"] = _merge_ordered_unique(
        base.get("used_framings", []),
        next_memory.get("used_framings", []),
    )

    tweets = []
    seen_tweets = set()
    for row in [*(base.get("shipped_tweets", []) or []), *(next_memory.get("shipped_tweets", []) or [])]:
        if not isinstance(row, dict):
            continue
        key = (
            row.get("tweet_text"),
            row.get("signal_kind"),
            row.get("event_id"),
            row.get("shipped_at"),
        )
        if key in seen_tweets:
            continue
        seen_tweets.add(key)
        tweets.append(deepcopy(row))
    tweets.sort(key=lambda row: _parse_state_timestamp(row.get("shipped_at")))
    merged["shipped_tweets"] = tweets[-MAX_SHIPPED_TWEETS:]

    events: dict[str, dict] = {}
    anonymous: list[dict] = []
    for row in [*(base.get("ongoing_events", []) or []), *(next_memory.get("ongoing_events", []) or [])]:
        if not isinstance(row, dict):
            continue
        event_id = row.get("event_id")
        if not event_id:
            anonymous.append(deepcopy(row))
            continue
        existing = events.get(event_id)
        if existing is None:
            events[event_id] = deepcopy(row)
            continue
        existing["first_seen"] = min(
            existing.get("first_seen") or row.get("first_seen") or "",
            row.get("first_seen") or existing.get("first_seen") or "",
        ) or None
        existing["last_seen"] = max(
            existing.get("last_seen") or row.get("last_seen") or "",
            row.get("last_seen") or existing.get("last_seen") or "",
        ) or None
        existing["days_running"] = max(
            int(existing.get("days_running") or 0),
            int(row.get("days_running") or 0),
        )
        for field in ("region", "country", "signal_kind"):
            existing[field] = row.get(field) or existing.get(field)
    merged["ongoing_events"] = list(events.values()) + anonymous
    return merged


def _merge_cyclone_wind_history(
    current: dict[str, list[CycloneWindObservation]] | None,
    incoming: dict[str, list[CycloneWindObservation]] | None,
    max_items: int = 16,
) -> dict[str, list[CycloneWindObservation]]:
    """Merge retained cyclone wind observations by storm and timestamp."""

    merged: dict[str, list[CycloneWindObservation]] = {}
    for storm_id in set(list((current or {}).keys()) + list((incoming or {}).keys())):
        by_time: dict[str, CycloneWindObservation] = {}
        for row in [*((current or {}).get(storm_id) or []), *((incoming or {}).get(storm_id) or [])]:
            if not isinstance(row, dict):
                continue
            issued_at = str(row.get("issued_at") or "")
            if not issued_at:
                continue
            try:
                wind_kt = int(row.get("wind_kt", 0))
            except (TypeError, ValueError):
                continue
            by_time[issued_at] = {"issued_at": issued_at, "wind_kt": wind_kt}
        rows = list(by_time.values())
        rows.sort(key=lambda row: _parse_state_timestamp(row.get("issued_at")))
        merged[storm_id] = rows[-max_items:]
    return merged


def _merge_land_threat_pairs(
    ours: dict[str, list[str]], theirs: dict[str, list[str]]
) -> dict[str, list[str]]:
    """Per-storm union of drafted landmass slugs — a pair recorded by either
    concurrent run stays recorded (one-shot dedup must never regress).

    Known + accepted (codex #388 r1 P2): merging against a STALE backend
    copy can transiently resurrect a TTL-pruned pair. The failure direction
    is suppression (the pair reads as already-drafted), never a duplicate
    draft, and the next prune re-deletes it — the union deliberately favors
    the one-shot guarantee over prune latency.
    """
    merged: dict[str, list[str]] = {}
    for key in set(ours or {}) | set(theirs or {}):
        merged[key] = sorted(
            set((ours or {}).get(key, [])) | set((theirs or {}).get(key, []))
        )
    return merged


_FLOOD_SEVERITY_ORDER = {
    "Minor": 0,
    "Moderate": 1,
    "Major": 2,
    "Extreme": 3,
}


def _max_flood_severity(a: str | None, b: str | None) -> str:
    a_label = str(a or "")
    b_label = str(b or "")
    return (
        a_label
        if _FLOOD_SEVERITY_ORDER.get(a_label, -1) >= _FLOOD_SEVERITY_ORDER.get(b_label, -1)
        else b_label
    )


def _merge_max_mm_records(a: dict | None, b: dict | None) -> dict:
    """Merge keyed mm records, preserving the highest observed value."""

    merged: dict = {}
    for key in set(list((a or {}).keys()) + list((b or {}).keys())):
        a_record = (a or {}).get(key)
        b_record = (b or {}).get(key)
        if not isinstance(a_record, dict):
            if isinstance(b_record, dict):
                merged[key] = deepcopy(b_record)
            continue
        if not isinstance(b_record, dict):
            merged[key] = deepcopy(a_record)
            continue
        a_mm = _record_mm_value(a_record)
        b_mm = _record_mm_value(b_record)
        merged[key] = deepcopy(a_record if a_mm >= b_mm else b_record)
    return merged


def _record_mm_value(record: dict) -> float:
    try:
        return float(record.get("mm") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _merge_recent_mm_rows(a: dict | None, b: dict | None, *, max_items: int = 10) -> dict:
    """Merge recent measurement rows by date for each keyed location."""

    merged: dict = {}
    for key in set(list((a or {}).keys()) + list((b or {}).keys())):
        by_date: dict[str, dict] = {}
        for row in [*((a or {}).get(key) or []), *((b or {}).get(key) or [])]:
            if not isinstance(row, dict):
                continue
            row_date = str(row.get("date") or "")
            if not row_date:
                continue
            by_date[row_date] = deepcopy(row)
        rows = list(by_date.values())
        rows.sort(key=lambda row: str(row.get("date") or ""))
        merged[key] = rows[-max_items:]
    return merged


def _pick_newer_city_tier(a: dict | None, b: dict | None) -> dict | None:
    """Reconcile two per-city air-quality tier records ``{"tier", "date"}``.

    Keeps the more recent observation (later ``date``); on the same date keeps the
    higher tier. Matches the _should_emit_tier dedup rule (re-emit only on a newer
    date or a higher tier), so a concurrent merge never re-opens a covered tier.
    """
    if not a:
        return b
    if not b:
        return a
    a_date, b_date = str(a.get("date", "")), str(b.get("date", ""))
    if a_date != b_date:
        return a if a_date > b_date else b
    return a if int(a.get("tier", 0)) >= int(b.get("tier", 0)) else b


# ---------------------------------------------------------------------------
# Declarative merge strategies. Each strategy is a callable (base, next) -> merged
# wired to a state key in MERGE_SPEC (defined after the merge helpers, below).
# Replaces the former 314-line imperative _merge_state. See
# docs/superpowers/specs/2026-06-09-merge-spec-design.md for the full key->strategy
# mapping and the equivalence contract (byte-identical on schema-valid state).
# ---------------------------------------------------------------------------


def _strat_take_incoming(base: Any, nxt: Any) -> Any:
    """Replace with the incoming value (detection fns only write on change)."""
    return deepcopy(nxt)


def merge_daily_tweet_counts(base: Any, nxt: Any) -> dict[str, int]:
    """Keep the larger valid count when two saved observations overlap."""
    merged = {**deepcopy(base or {}), **deepcopy(nxt or {})}
    for day, previous in (base or {}).items():
        incoming = merged[day]
        if type(previous) is int and previous >= 0 and (type(incoming) is not int or incoming < previous):
            merged[day] = previous
    return merged


def _attempt_rows(row: Any) -> tuple[list[dict], list[dict]]:
    """Separate normal attempts from opaque evidence that cannot be reconciled.

    Malformed subtrees remain verbatim inside attempt_conflicts. They must never
    participate in receipt/phase winner selection, which could erase uncertainty.
    """
    clean, malformed = [], []
    pending = [normalize_passive_snapshots(row)]
    while pending:
        attempt = pending.pop()
        if not isinstance(attempt, dict):
            malformed.append({"phase": "unknown", "attempt_conflicts": [deepcopy(attempt)]})
            continue
        conflicts = attempt.get("attempt_conflicts", [])
        if (not isinstance(conflicts, list) or any(not isinstance(child, dict) for child in conflicts)
                or (attempt.get("phase") == "not_sent" and attempt.get("confirmed_at") not in (None, ""))):
            malformed.append(deepcopy(attempt))
            continue
        container_only = (
            set(attempt) == {"preserved_evidence_only", "attempt_conflicts"}
            and attempt["preserved_evidence_only"] is True
        )
        if not container_only:
            clean.append({key: deepcopy(value) for key, value in attempt.items() if key != "attempt_conflicts"})
        pending.extend(conflicts)
    return clean, malformed


def _attempt_delivery_payload(row: dict) -> dict:
    # Preserve every legacy tie-break/key byte, excluding only passive context.
    return {key: value for key, value in row.items() if key != "publication_observations"}


def _attempt_rank(row: dict) -> int:
    if row.get("tweet_id"):
        return 4
    return {"confirmed": 4, "not_sent": 3, "unknown": 2, "submitted": 1}.get(str(row.get("phase") or ""), 0)


def _merge_publish_ledger(base: Any, nxt: Any) -> dict:
    """Keep terminal receipts and distinct attempts independently of draft edits."""
    base = base if isinstance(base, dict) else {}
    nxt = nxt if isinstance(nxt, dict) else {}
    merged = {}
    for event_id in sorted(set(base) | set(nxt)):
        attempts: dict[str, dict] = {}
        clean, malformed = [], []
        for ledger in (base, nxt):
            if event_id in ledger:
                rows, opaque = _attempt_rows(ledger[event_id])
                clean.extend(rows)
                malformed.extend(opaque)
        for row in clean:
            if "publication_observations" in row:
                row["publication_observations"] = merge_passive_maps(row["publication_observations"])
            identity = {key: row.get(key) for key in ("intent_id", "at", "content_revision", "text_sha256", "evidence_sha256", "text")}
            # Missing intent IDs cannot prove two phase observations refer to
            # the same platform call. Retain distinct legacy evidence instead.
            identified = isinstance(row.get("intent_id"), str) and bool(row["intent_id"])
            key = fingerprint(identity if identified else {"unidentified_attempt": _attempt_delivery_payload(row)})
            existing = attempts.get(key)
            if existing is None:
                attempts[key] = deepcopy(row)
            elif existing.get("tweet_id") and row.get("tweet_id") and existing["tweet_id"] != row["tweet_id"]:
                alternate_key = fingerprint(_attempt_delivery_payload(row))
                alternate = attempts.get(alternate_key)
                attempts[alternate_key] = deepcopy(row)
                if alternate is not None and ("publication_observations" in alternate or "publication_observations" in row):
                    attempts[alternate_key]["publication_observations"] = merge_passive_maps(*(item["publication_observations"] for item in (alternate, row) if "publication_observations" in item))
            else:
                winner, loser = (row, existing) if _attempt_rank(row) >= _attempt_rank(existing) else (existing, row)
                attempts[key] = {**deepcopy(loser), **deepcopy(winner)}
                if "publication_observations" in loser or "publication_observations" in winner:
                    attempts[key]["publication_observations"] = merge_passive_maps(*(item["publication_observations"] for item in (loser, winner) if "publication_observations" in item))
        rows = list(attempts.values())
        rows.sort(key=lambda row: (bool(row.get("tweet_id")), _parse_state_timestamp(row.get("at")), _attempt_rank(row), fingerprint(_attempt_delivery_payload(row))))
        # This is a container for unreadable evidence, not a fabricated attempt.
        primary = rows.pop() if rows else {"preserved_evidence_only": True}
        if rows or malformed:
            primary["attempt_conflicts"] = sorted(_unique_snapshots([*rows, *malformed]), key=lambda row: fingerprint(_attempt_delivery_payload(row)))
        merged[event_id] = primary
    return merged


def _strat_max_int(base: Any, nxt: Any) -> int:
    """Scalar integer max for monotonic revision counters."""
    try:
        base_i = int(base)
    except (TypeError, ValueError):
        base_i = 0
    try:
        nxt_i = int(nxt)
    except (TypeError, ValueError):
        nxt_i = 0
    return max(base_i, nxt_i)


def _strat_ordered_unique(max_items: int) -> Callable[..., Any]:
    """Order-preserving union with a tail cap (e.g. posted_events)."""

    def merge(base: Any, nxt: Any) -> list:
        return _merge_ordered_unique(base or [], nxt or [], max_items=max_items)

    return merge


def _strat_max_by_key(floor: Any) -> Callable[..., Any]:
    """Per-key raw max over the key union; an absent key defaults to ``floor``.

    Raw comparison (no int()/str() coercion) keeps the stored value's type and
    reproduces the current per-key loops exactly on schema-valid state. ``floor``
    is the per-side default for an absent key, applied by membership — never
    ``value or floor`` (which would collapse a legitimate 0 tier to a -1 floor).
    """

    def merge(base: Any, nxt: Any) -> dict:
        base = base or {}
        nxt = nxt or {}
        out: dict = {}
        for key in sorted(set(base) | set(nxt)):  # sorted: deterministic merged-dict bytes
            a = base[key] if key in base else floor
            b = nxt[key] if key in nxt else floor
            out[key] = a if a >= b else b
        return out

    return merge


def _merge_fire_complex_tiers(base: Any, nxt: Any) -> Any:
    """Never turn corrupt tracking into a fresh empty map during persistence."""
    if type(base) is not dict or type(nxt) is not dict:
        if type(base) is type(nxt) and base == nxt:
            return deepcopy(base)
        raise ValueError("nifc_tier_tracking_unmergeable")
    return _strat_max_by_key(-1)(base, nxt)


def _strat_reduce_by_key(reducer: Callable[[Any, Any], Any]) -> Callable[..., Any]:
    """Per-key reduce over the key union via ``reducer(base_v, next_v)``.

    The reducer receives ``None`` for an absent side and may be asymmetric. The
    chosen value is deepcopied so a returned dict never aliases an input snapshot.
    """

    def merge(base: Any, nxt: Any) -> dict:
        base = base or {}
        nxt = nxt or {}
        out: dict = {}
        for key in sorted(set(base) | set(nxt)):  # sorted: deterministic merged-dict bytes
            out[key] = deepcopy(reducer(base.get(key), nxt.get(key)))
        return out

    return merge


def _keep_min_gt(a: dict | None, b: dict | None) -> dict | None:
    """ice_mass_max_loss reducer: keep the more-negative gt (worst loss); ties keep a."""
    if a is None:
        return b
    if b is None:
        return a
    return a if a.get("gt", 0.0) <= b.get("gt", 0.0) else b


def _present_min(a: Any, b: Any) -> Any:
    """ice_mass_last_milestone reducer: take the present side, else the minimum."""
    if a is None:
        return b
    if b is None:
        return a
    return min(a, b)


def _merge_ch4_last_milestone(base: Any, nxt: Any) -> Any:
    """One-sided: take the present value unchanged. Both present: max of the ints."""
    if base is None:
        return nxt
    if nxt is None:
        return base
    return max(int(base), int(nxt))


def _merge_fire_footprint_last_run(base: Any, nxt: Any) -> str | None:
    """Daily-gate ISO date: keep the later string; an empty result collapses to None."""
    return max(base or "", nxt or "") or None


def _merge_data_source_failures(base: Any, nxt: Any) -> dict:
    """Per-provider consecutive-failure streak. Incoming (this cycle) is authoritative:
    a 0 clears the streak; a non-zero takes the max with the persisted value so a stale
    concurrent run can't shorten a real outage; a source untouched this cycle keeps its
    persisted streak.
    """
    base = base or {}
    nxt = nxt or {}
    out: dict = {}
    for src in sorted(set(base) | set(nxt)):  # sorted: deterministic merged-dict bytes
        if src in nxt:
            n = int(nxt.get(src, 0))
            out[src] = 0 if n == 0 else max(n, int(base.get(src, 0)))
        else:
            out[src] = int(base.get(src, 0))
    return out


def _merge_last_good(base: Any, nxt: Any) -> dict:
    """Per-source last-good cache merge: keep newest captured_at."""

    base = base if isinstance(base, dict) else {}
    nxt = nxt if isinstance(nxt, dict) else {}
    out: dict = {}
    for source in sorted(set(base) | set(nxt)):
        a = base.get(source)
        b = nxt.get(source)
        if not isinstance(a, dict):
            out[source] = deepcopy(b)
            continue
        if not isinstance(b, dict):
            out[source] = deepcopy(a)
            continue
        a_ts = _parse_state_timestamp(str(a.get("captured_at") or ""))
        b_ts = _parse_state_timestamp(str(b.get("captured_at") or ""))
        out[source] = deepcopy(a if a_ts >= b_ts else b)
    return out


def _merge_llm_usage(base: Any, nxt: Any) -> dict:
    """Merge the day-keyed LLM usage ledger (economics P0.6).

    Per (day, "stage|model", counter): element-wise MAX. Counters increase
    monotonically within a day for any single writer lineage, so serialized
    bot cycles merge exactly (max == the newer snapshot), and a STALE overlay
    from a concurrent state writer that recorded no usage (e.g. the
    reject-all-drafts operator tool — its own concurrency group) can no
    longer roll a day bucket backwards (codex P1). Two writers that both
    ADDED usage from one base undercount by the smaller increment — bounded,
    never a complete account total. Coverage witnesses retain detectable
    contradictions; they do not reconstruct concurrent increments. Union of days + newest-N
    prune HERE, not only at drain: a plain overlay merge resurrects
    drain-pruned days on every write (codex P1 — reproduced as 45→46 days).
    """
    from src.two_bot.usage_ledger import (
        LLM_USAGE_RETENTION_DAYS,
        _is_valid_day_key,
        _valid_agg,
        _COVERAGE_FIELDS,
        coverage_fields_valid,
    )
    from src.two_bot.usage_coverage import coverage_evidence, union_evidence

    base_d = base if isinstance(base, dict) else {}
    nxt_d = nxt if isinstance(nxt, dict) else {}
    merged: dict = {}
    for day in set(base_d) | set(nxt_d):
        # Corrupt day keys are dropped, not merged — canonical-date validated,
        # since shape-valid junk ("9999-99-00") sorts above real days and a
        # lexicographic prune would evict them (codex r2/r3 P2).
        if not _is_valid_day_key(day):
            continue
        b_day = base_d.get(day)
        n_day = nxt_d.get(day)
        b_day = b_day if isinstance(b_day, dict) else {}
        n_day = n_day if isinstance(n_day, dict) else {}
        day_out: dict = {}
        for key in set(b_day) | set(n_day):
            raw_rows = [value if isinstance(value, dict) else {} for value in (b_day.get(key), n_day.get(key))]
            evidence = union_evidence(*(coverage_evidence(value) for value in raw_rows))
            b_agg = _valid_agg(deepcopy(b_day.get(key, {})))
            n_agg = _valid_agg(deepcopy(n_day.get(key, {})))
            out = {
                field: max(b_agg[field], n_agg[field])
                for field in ("calls", "in", "cached_in", "cache_write", "out")
            }
            out["usd"] = max(b_agg["usd"], n_agg["usd"])
            coverage = [agg for agg in (b_agg, n_agg) if any(field in agg for field in _COVERAGE_FIELDS)]
            if coverage:
                valid = [agg for agg in coverage if coverage_fields_valid(agg)]
                for field in _COVERAGE_FIELDS:
                    out[field] = max((agg[field] for agg in valid), default=0)
            out.update(evidence)
            day_out[key] = out
        merged[day] = day_out
    for day in sorted(merged.keys())[:-LLM_USAGE_RETENTION_DAYS]:
        del merged[day]
    return merged


def _merge_writer_negative_cache(base: Any, nxt: Any) -> dict:
    from src.two_bot.negative_cache import merge_entries
    return merge_entries(base, nxt)


def _merge_tweet_metrics(base: Any, nxt: Any) -> dict:
    """Keep latest projection and every append-only metric observation."""

    base = base if isinstance(base, dict) else {}
    nxt = nxt if isinstance(nxt, dict) else {}
    out: dict = {}
    for tweet_id in sorted(set(base) | set(nxt)):
        a = base.get(tweet_id)
        b = nxt.get(tweet_id)
        if not isinstance(a, dict):
            out[tweet_id] = deepcopy(b)
            continue
        if not isinstance(b, dict):
            out[tweet_id] = deepcopy(a)
            continue
        out[tweet_id] = merge_metric_rows(a, b)
    return out


def _merge_state(
    current: BotState | dict | None, incoming: BotState | dict | None, *,
    preserve_saved_temperature_representation: bool = False,
) -> BotState:
    """Reconcile two state snapshots key-by-key via MERGE_SPEC.

    Every DEFAULT_STATE key has exactly one strategy (enforced by
    test_merge_spec_covers_exactly_default_state), so a newly added key can never
    silently reset on write. Strategies are independent (no cross-key reads), so
    MERGE_SPEC iteration order does not affect the result.
    """
    base = _normalize_state(current)
    nxt = _normalize_state(incoming)
    merged: dict = cast(dict, _fresh_state())
    for key, strategy in MERGE_SPEC.items():
        if key == "temperature_history" and preserve_saved_temperature_representation:
            merged[key] = merge_temperature_history(
                base.get(key), nxt.get(key), preserve_saved_representation=True,
            )
        else:
            merged[key] = strategy(base.get(key), nxt.get(key))
    return cast(BotState, merged)


def _row_date(row: dict) -> date | None:
    value = row.get("date") if isinstance(row, dict) else None
    if not value:
        return None
    return _parse_state_timestamp(str(value)).date()


def _newest_row_date(rows: Any) -> date | None:
    if not isinstance(rows, list):
        return None
    dates: list[date] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        row_dt = _row_date(row)
        if row_dt is not None:
            dates.append(row_dt)
    return max(dates) if dates else None


def _record_year_from_payload(record: Any) -> int | None:
    if not isinstance(record, dict):
        return None
    raw_year: Any = record.get("year")
    try:
        return int(raw_year)
    except (TypeError, ValueError):
        record_date = _row_date(record)
        return record_date.year if record_date is not None else None


def _prune_recent_mm_rows(state: BotState, key: str, cutoff: date) -> set[str]:
    state_dict = cast(dict, state)
    recent = cast(dict, state_dict.setdefault(key, {}))
    active: set[str] = set()
    for location_key in sorted(list(recent.keys())):
        newest = _newest_row_date(recent.get(location_key))
        if newest is None or newest < cutoff:
            del recent[location_key]
            continue
        active.add(str(location_key))
    return active


def _prune_daily_mm_records(
    state: BotState,
    *,
    records_key: str,
    recent_key: str,
    now_dt: datetime,
) -> None:
    active_locations = _prune_recent_mm_rows(
        state,
        recent_key,
        (now_dt - timedelta(days=RECENT_RECORD_TTL_DAYS)).date(),
    )
    state_dict = cast(dict, state)
    records = cast(dict, state_dict.setdefault(records_key, {}))
    min_year = now_dt.year - RECORD_STORE_RETENTION_YEARS
    for record_key in sorted(list(records.keys())):
        record = records.get(record_key)
        if not isinstance(record, dict):
            del records[record_key]
            continue
        year = _record_year_from_payload(record)
        if year is not None and year < min_year:
            del records[record_key]
            continue
        location_key = str(record_key).rsplit(":", 1)[0]
        if location_key not in active_locations:
            del records[record_key]


def _cap_shipped_tweets(rows: Any) -> list[dict]:
    tweets = [deepcopy(row) for row in (rows or []) if isinstance(row, dict)]
    tweets.sort(key=lambda row: _parse_state_timestamp(row.get("shipped_at")))
    return tweets[-MAX_SHIPPED_TWEETS:]


def _tier_touch_key(store_key: str, item_key: str) -> str:
    return f"{store_key}{_TIER_TOUCH_SEPARATOR}{item_key}"


def _split_tier_touch_key(touch_key: str) -> tuple[str, str] | None:
    if _TIER_TOUCH_SEPARATOR not in touch_key:
        return None
    store_key, item_key = touch_key.split(_TIER_TOUCH_SEPARATOR, 1)
    return store_key, item_key


def _touch_tier(state: BotState, store_key: str, item_key: str, *, now: datetime | None = None) -> None:
    touches = cast(dict, state.setdefault("tier_touch_ts", {}))
    touches[_tier_touch_key(store_key, item_key)] = _utc_iso(now)


def _prune_tier_store(state: BotState, store_key: str, ttl_days: int, now_dt: datetime) -> None:
    state_dict = cast(dict, state)
    tiers = cast(dict, state_dict.setdefault(store_key, {}))
    if type(tiers) is not dict:
        return  # Preserve malformed tracking; it cannot authorize a new draft.
    touches = cast(dict, state.setdefault("tier_touch_ts", {}))
    cutoff = now_dt - timedelta(days=ttl_days)
    now_iso = _utc_iso(now_dt)

    for item_key in sorted(list(tiers.keys())):
        if store_key == "fire_complex_tiers" and item_key == NIFC_TIER_TRACKING_UNAVAILABLE:
            continue  # An unknown-history hold cannot become fresh by aging out.
        touch_key = _tier_touch_key(store_key, str(item_key))
        touched_at = touches.get(touch_key)
        if not touched_at:
            touches[touch_key] = now_iso
            continue
        if _parse_state_timestamp(str(touched_at)) < cutoff:
            del tiers[item_key]
            touches.pop(touch_key, None)

    for touch_key in sorted(list(touches.keys())):
        split = _split_tier_touch_key(str(touch_key))
        if split is None:
            continue
        touch_store, item_key = split
        if touch_store == store_key and item_key not in tiers:
            del touches[touch_key]


def _prune_year_keyed_dict(values: Any, min_year: int) -> dict:
    if not isinstance(values, dict):
        return {}
    pruned = {}
    for key, value in sorted(values.items()):
        try:
            year = int(str(key))
        except ValueError:
            pruned[key] = value
            continue
        if year >= min_year:
            pruned[key] = value
    return pruned


def _prune_rolling_metadata(bot_state: BotState, clock: datetime) -> None:
    """Expire only dated visibility rows under their existing rolling windows.

    Unknown, malformed and future rows are preserved, not size-trimmed. Source
    evidence embedded in drafts, publication/attempt records and accounting are
    separate namespaces and never visited here.
    """
    document = cast(dict, bot_state)
    for key, field, days in (("candidates_log", "date", CANDIDATES_WINDOW_DAYS),
                             ("coverage_log", "date", COVERAGE_WINDOW_DAYS),
                             ("news_events", "window_end", NEWS_WINDOW_DAYS)):
        rows = document.get(key)
        if not isinstance(rows, list):
            continue
        # An archive can have a valid year-one clock. A cutoff before the
        # representable calendar expires nothing, rather than breaking a save.
        cutoff = date.fromordinal(max(1, clock.date().toordinal() - days))
        retained = []
        for row in rows:
            stamp = _canonical_day(row.get(field)) if isinstance(row, dict) else None
            if stamp is None or stamp >= cutoff:
                retained.append(row)
        document[key] = retained


def _canonical_day(value: Any) -> date | None:
    if not isinstance(value, str) or len(value) != 10:
        return None
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return None
    return day if day.isoformat() == value else None


def _dated_mm_row(value: Any) -> date | None:
    if not isinstance(value, dict):
        return None
    amount = value.get("mm")
    if not isinstance(amount, (float, int)) or isinstance(amount, bool) or not 0 <= amount < float("inf"):
        return None
    return _canonical_day(value.get("date"))


def _daily_mm_record_date(record_key: str, value: Any) -> date | None:
    observed = _dated_mm_row(value)
    if (observed is None or type(value.get("year")) is not int or value["year"] != observed.year
            or record_key.rsplit(":", 1)[-1] != observed.isoformat()[5:]):
        return None
    return observed


def _prune_merged_daily_mm_records(current: BotState | dict, incoming: BotState, merged: BotState, clock: datetime) -> None:
    """Keep the existing daily mm retention from being undone by a merged save."""
    day = clock.date()
    prior_payload, next_payload = cast(dict, current), cast(dict, incoming)
    cutoff = date.fromordinal(max(1, day.toordinal() - RECENT_RECORD_TTL_DAYS))
    min_year = day.year - RECORD_STORE_RETENTION_YEARS
    for records_key, recent_key in (("snow_daily_swe_gain_records", "snow_recent_by_station"),
                                    ("precip_daily_records", "precip_recent_by_city")):
        recent: dict = cast(dict, merged).get(recent_key, {})
        dormant = set()
        for location in recent:
            histories = [(value.get(recent_key) or {}).get(location, []) for value in (prior_payload, next_payload)]
            if any(not isinstance(rows, list) for rows in histories):
                continue
            dates = [_dated_mm_row(row) for rows in histories for row in rows]
            # Absence or an unusable clock is not evidence of dormancy.
            if dates and all(stamp is not None and stamp < cutoff for stamp in dates):
                dormant.add(location)
        previous = prior_payload.get(records_key) or {}
        proposed = next_payload.get(records_key) or {}
        # A fresh daily record can be ahead of its recent-history list or
        # hidden by a higher historical maximum. Both inputs can veto dormancy.
        for source in (previous, proposed):
            for key, value in source.items():
                location = key.rpartition(":")[0]
                if location in dormant:
                    observed = _daily_mm_record_date(key, value)
                    if observed is not None and cutoff <= observed <= day:
                        dormant.discard(location)
        for location in dormant:
            del recent[location]
        records: dict = cast(dict, merged).get(records_key, {})

        def expired(record_key: str, value: Any) -> bool:
            location = record_key.rpartition(":")[0]
            observed = _daily_mm_record_date(record_key, value)
            return bool(location and observed is not None and observed <= day
                        and (observed.year < min_year or (location in dormant and observed < cutoff)))

        for key, selected in list(records.items()):
            if not expired(key, selected):
                continue
            # The expired maximum may have hidden a lower, retained concurrent
            # record. Compare the two original rows using the existing ranking.
            older, newer = previous.get(key), proposed.get(key)
            keep = _merge_max_mm_records({key: None if expired(key, older) else older},
                                         {key: None if expired(key, newer) else newer})
            if key in keep:
                records[key] = keep[key]
            else:
                del records[key]


def _rolling_retention_clocks(bot_state: BotState) -> tuple[datetime | None, datetime | None]:
    """Use retained run clocks for general and synthesis-specific expiry.

    Reapplying this watermark prevents a stale writer from resurrecting rows
    that an ordinary completed cycle expired. With no valid completed run,
    imports/restores retain their original metadata. Future or contradictory
    run clocks cannot confer pruning authority.
    """
    rows = bot_state.get("run_history")
    if not isinstance(rows, list):
        return None, None
    completion = synthesis_start = None
    wall_clock = datetime.now(UTC)
    for row in rows:
        if (not isinstance(row, dict) or _run_excludes_retention(row)
                or row.get("retention_conflict", False) is not False
                or row.get("status") not in _COMPLETED_RUN_STATUSES):
            continue
        start = _retention_timestamp(row.get("started_at"))
        end = _retention_timestamp(row.get("ended_at"))
        if start is None or end is None or not start <= end <= wall_clock:
            continue
        completion = end if completion is None else max(completion, end)
        if row.get("mode") in ("alerts", "both") and _synthesis_run_outcome(row) is True:
            # The synthesis runner expires its components before marking that
            # stage successful. Its run start is a conservative cutoff anchor.
            synthesis_start = start if synthesis_start is None else max(synthesis_start, start)
    return completion, synthesis_start


def prune_state(bot_state: BotState, now: datetime | date | str) -> BotState:
    """Prune unbounded durable state in place at the end of a run."""

    now_dt = _coerce_utc_datetime(now)
    _prune_rolling_metadata(bot_state, now_dt)
    _prune_daily_mm_records(
        bot_state,
        records_key="snow_daily_swe_gain_records",
        recent_key="snow_recent_by_station",
        now_dt=now_dt,
    )
    _prune_daily_mm_records(
        bot_state,
        records_key="precip_daily_records",
        recent_key="precip_recent_by_city",
        now_dt=now_dt,
    )

    memory = get_memory(bot_state)
    memory["shipped_tweets"] = _cap_shipped_tweets(memory.get("shipped_tweets"))

    for store_key, ttl_days in _TIER_TTLS_DAYS.items():
        _prune_tier_store(bot_state, store_key, ttl_days, now_dt)

    min_year = now_dt.year - 1
    for key in sorted(DEFAULT_STATE):
        if key.endswith("_annual_count"):
            cast(dict, bot_state)[key] = _prune_year_keyed_dict(bot_state.get(key), min_year)
    bot_state["ozone_hole_last_peak"] = _prune_year_keyed_dict(
        bot_state.get("ozone_hole_last_peak"),
        min_year,
    )
    return bot_state


def _merge_synthesis_event_list(
    a: list[dict] | None, b: list[dict] | None
) -> list[dict]:
    """Union of two synthesis event lists, deduped by event_id.

    For an event with a usable clock, keep its latest dated row. A row
    with an unresolved clock is retained separately and exact repeats
    of it collapse. Unkeyed rows retain the existing append behavior.
    """
    merged: dict[tuple[str, str], tuple[dict, datetime | None]] = {}
    anonymous: list[dict] = []
    for entry in [*(a or []), *(b or [])]:
        eid = entry.get("event_id") if isinstance(entry, dict) else None
        if not isinstance(eid, str) or not eid:
            anonymous.append(deepcopy(entry))
            continue
        stamp = _retention_timestamp(entry.get("at"))
        if stamp is None:
            key = ("unresolved", json.dumps(entry, sort_keys=True, separators=(",", ":"), default=json_default))
        else:
            key = ("dated", eid)
        existing = merged.get(key)
        if existing is None or (stamp is not None and existing[1] is not None and stamp >= existing[1]):
            merged[key] = (deepcopy(entry), stamp)
    return [entry for entry, _ in merged.values()] + anonymous


def _merge_synthesis_components(
    base: SynthesisComponents | None, incoming: SynthesisComponents | None
) -> SynthesisComponents:
    """Merge synthesis_components preserving cross-run evidence.

    - ``fires`` and ``heats`` are per-state lists of events. Dedup by
      event_id and union; keep the later ``at`` on collision so a stale
      concurrent run doesn't clobber a newer one.
    - ``drought_snapshot`` is a single dict refreshed on each USDM poll.
      Take the one with the later ``updated_at``.
    """
    b: dict = cast(dict, base or {})
    n: dict = cast(dict, incoming or {})
    merged: dict = {"fires": {}, "heats": {}, "drought_snapshot": None}

    def _merge_bucket(
        b_bucket: dict[str, list[dict]], n_bucket: dict[str, list[dict]]
    ) -> dict[str, list[dict]]:
        result: dict[str, list[dict]] = {}
        for key in set(list(b_bucket.keys()) + list(n_bucket.keys())):
            result[key] = _merge_synthesis_event_list(b_bucket.get(key), n_bucket.get(key))
        return result

    event_bucket_keys = (
        set(b.keys())
        | set(n.keys())
        | {"fires", "heats"}
    ) - {"drought_snapshot"}
    for bucket_key in sorted(event_bucket_keys):
        b_bucket_raw = b.get(bucket_key)
        n_bucket_raw = n.get(bucket_key)
        b_bucket = (
            cast(dict[str, list[dict]], b_bucket_raw)
            if isinstance(b_bucket_raw, dict)
            else {}
        )
        n_bucket = (
            cast(dict[str, list[dict]], n_bucket_raw)
            if isinstance(n_bucket_raw, dict)
            else {}
        )
        merged[bucket_key] = _merge_bucket(b_bucket, n_bucket)

    b_snap = b.get("drought_snapshot")
    n_snap = n.get("drought_snapshot")
    if b_snap is None and n_snap is None:
        merged["drought_snapshot"] = None
    elif b_snap is None:
        merged["drought_snapshot"] = deepcopy(n_snap)
    elif n_snap is None:
        merged["drought_snapshot"] = deepcopy(b_snap)
    else:
        b_at = _parse_state_timestamp(b_snap.get("updated_at"))
        n_at = _parse_state_timestamp(n_snap.get("updated_at"))
        merged["drought_snapshot"] = deepcopy(
            n_snap if n_at >= b_at else b_snap
        )
    return cast(SynthesisComponents, merged)


def _merge_ozone_hole_last_peak(current: dict | None, incoming: dict | None) -> dict:
    merged = deepcopy(current or {})
    for year, payload in (incoming or {}).items():
        if not isinstance(payload, dict):
            continue
        existing = merged.get(year)
        if not isinstance(existing, dict):
            merged[year] = deepcopy(payload)
            continue
        existing_area = _safe_float(existing.get("area_million_km2"))
        incoming_area = _safe_float(payload.get("area_million_km2"))
        if incoming_area >= existing_area:
            merged[year] = deepcopy(payload)
    return merged


def _safe_float(value: object) -> float:
    try:
        return float(cast(Any, value))
    except (TypeError, ValueError):
        return float("-inf")


def _merge_synthesis_cooldown(
    base: dict[str, dict[str, str]] | None,
    incoming: dict[str, dict[str, str]] | None,
) -> dict[str, dict[str, str]]:
    """Per-rule per-region cooldown. Keep the later fired-at timestamp."""
    b = base or {}
    n = incoming or {}
    merged: dict[str, dict[str, str]] = {}
    for rule in set(list(b.keys()) + list(n.keys())):
        b_rule = b.get(rule) or {}
        n_rule = n.get(rule) or {}
        rule_merged: dict[str, str] = {}
        for region in set(list(b_rule.keys()) + list(n_rule.keys())):
            a_ts = b_rule.get(region, "")
            c_ts = n_rule.get(region, "")
            rule_merged[region] = (
                a_ts
                if _parse_state_timestamp(a_ts) >= _parse_state_timestamp(c_ts)
                else c_ts
            )
        merged[rule] = rule_merged
    return merged


def _consume_gist_request() -> None:
    """Declared hosting call (unknown price, never free): counted per physical request.

    State I/O is not joined to an operation's paid request rows; its outcome
    belongs to the existing read/write error handling.
    """
    from src.two_bot.call_inventory import consume
    consume("gist_state", join=False)


def reserve_scheduled_alerts_catchup(*, window: timedelta, history: dict[str, Any] | None = None) -> bool:
    """Reserve one extra collector under the existing non-cancelling bot workflow lock."""
    from scripts.alerts_lane_catchup import catchup_due, decode_history
    from src.commands import gist_route

    repository = os.environ.get("GITHUB_REPOSITORY", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    budget = {
        "THEHEAT_TRIAGE_ENABLED": "1",
        "THEHEAT_MAX_DRAFTS_PER_CYCLE": "1",
        "THEHEAT_WRITER_SAMPLES": "1",
        "THEHEAT_REFILL_ENABLED": "0",
        "THEHEAT_CRITIC_REVISE_ENABLED": "0",
    }
    if (os.environ.get("THEHEAT_SCHEDULED_ALERTS_CATCHUP") != "1"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("GITHUB_WORKFLOW_REF") != f"{repository}/.github/workflows/bot.yml@refs/heads/main"
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
            or not re.fullmatch(r"[1-9][0-9]{0,19}", run_id)
            or not re.fullmatch(r"[0-9a-fA-F]{1,64}", GIST_ID) or not GITHUB_TOKEN
            or any(os.environ.get(key) != value for key, value in budget.items())
            or window <= timedelta(0)):
        return False

    expires = None
    event = os.environ.get("GITHUB_EVENT_NAME")
    if event == "workflow_dispatch":
        from scripts.automatic_catchup_provenance import MAX_PARENT_AGE, _time, context_eligible

        if (not context_eligible(os.environ) or os.environ.get("THEHEAT_VERIFIED_AUTOMATIC_CATCHUP") != "true"
                or history is None):
            return False
        try:
            expires = _time(os.environ.get("THEHEAT_AUTOMATIC_CATCHUP_VALID_UNTIL"))
            now = datetime.now(UTC)
            if not timedelta(0) <= expires - now <= MAX_PARENT_AGE:
                return False
            if not catchup_due(history, now=now, max_age=window):
                return False
        except (ValueError, OverflowError, RecursionError):
            return False
    elif event != "schedule" or history is not None:
        return False

    url = f"https://api.github.com/gists/{GIST_ID}"
    writer = "scheduled_alerts_catchup"
    verified_raw: tuple[tuple[object, object, object], dict[str, Any]] | None = None

    def read(*, expected_receipt: dict | None = None) -> tuple[dict, dict[str, Any]]:
        nonlocal verified_raw
        _consume_gist_request()
        response = requests.get(url, headers={**_headers(), "Cache-Control": "no-cache"}, timeout=5, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError("gist read refused")
        gist = response.json()
        # Public readability does not grant write authority. The existing
        # production Gist is public; bind its exact identity and keep the
        # authenticated writer/receipt checks for either known visibility.
        if (not isinstance(gist, dict) or gist.get("id") != GIST_ID or type(gist.get("public")) is not bool
                or gist.get("truncated", False) is not False or not isinstance(gist.get("files"), dict)):
            raise ValueError("gist identity refused")
        files = gist["files"]
        gist_route.check_writer(gist_route.record_from_files(files), writer=writer)
        metadata = files.get(ALERTS_CATCHUP_FILENAME)
        if not isinstance(metadata, dict) or metadata.get("truncated") is not False:
            raise ValueError("catch-up receipt missing or incomplete")
        content = metadata.get("content")
        if not isinstance(content, str) or len(content) > 512:
            raise ValueError("catch-up receipt unreadable")
        receipt = json.loads(content)
        if (not isinstance(receipt, dict)
                or set(receipt) != {"schema_version", "repository", "run_id", "reserved_at"}
                or type(receipt["schema_version"]) is not int or receipt["schema_version"] != 1
                or receipt["repository"] != repository
                or json.dumps(receipt, sort_keys=True, separators=(",", ":")) != content):
            raise ValueError("catch-up receipt invalid")
        if expected_receipt is not None and receipt != expected_receipt:
            raise ValueError("catch-up receipt was not confirmed")
        saved = files.get(STATE_FILENAME)
        if (not isinstance(saved, dict) or saved.get("filename") != STATE_FILENAME
                or type(saved.get("truncated")) is not bool):
            raise StateReadError("catch-up state inventory missing or incomplete")
        if not saved["truncated"]:
            return receipt, decode_history(_inline_gist_state_text(saved, require_size=True))

        owner = gist.get("owner")
        login = owner.get("login") if isinstance(owner, dict) else None
        raw_identity = (login, saved.get("raw_url"), saved.get("size"))
        # Within this reservation only, reuse bytes we already verified for
        # the same immutable URL, owner and exact advertised byte count.
        if verified_raw is not None and type(saved.get("size")) is int and raw_identity == verified_raw[0]:
            return receipt, verified_raw[1]
        saved_history = decode_history(_read_raw_gist_state(gist, saved))
        verified_raw = (raw_identity, saved_history)
        return receipt, saved_history

    try:
        if _configured_backend() != "gist":
            return False
        previous, saved_history = read()
        now = datetime.now(UTC)
        if expires is not None and now > expires:
            return False
        if not catchup_due(saved_history, now=now, max_age=window):
            return False
        if previous["run_id"] is not None or previous["reserved_at"] is not None:
            prior_run = previous["run_id"]
            prior_time = previous["reserved_at"]
            if (not isinstance(prior_run, str) or not re.fullmatch(r"[1-9][0-9]{0,19}", prior_run)
                    or not isinstance(prior_time, str)):
                return False
            reserved_at = datetime.fromisoformat(prior_time)
            if reserved_at.utcoffset() != timedelta(0) or reserved_at > now or prior_run == run_id or now - reserved_at < window:
                return False
        receipt = {"schema_version": 1, "repository": repository, "run_id": run_id, "reserved_at": now.isoformat()}
        _consume_gist_request()
        response = requests.patch(
            url, headers=_headers(), timeout=5, allow_redirects=False,
            json={"files": {ALERTS_CATCHUP_FILENAME: {"content": json.dumps(receipt, sort_keys=True, separators=(",", ":"))}}},
        )
        if response.status_code != 200:
            return False
        _, current_history = read(expected_receipt=receipt)
        confirmed_at = datetime.now(UTC)
        return ((expires is None or confirmed_at <= expires)
                and catchup_due(current_history, now=confirmed_at, max_age=window))
    except (requests.RequestException, ValueError, TypeError, OverflowError, RecursionError,
            StateReadError, gist_route.RouteRefused):
        return False


def _decode_gist_state_json(content: str) -> dict:
    """Preserve legacy parsing, but never discard ambiguity in readable warrants.

    Object pairs are examined before json.loads can pick a duplicate winner.
    This deliberately raises StateReadError even for a non-strict read: an
    ambiguous authority must not turn into fresh state that a caller can write.
    """
    duplicate = readable = False
    reserved = {"wire_profile", "calendar_table", "same_document_baseline", "full_baseline_sha256"}

    def pairs(items):
        nonlocal duplicate, readable
        result = {}
        for key, value in items:
            duplicate |= key in result
            readable |= key in reserved or (key == "schema_version" and isinstance(value, str)
                                            and value.startswith("theheat-ghcn-"))
            result[key] = value
        return result

    value = json.loads(content, object_pairs_hook=pairs)
    if duplicate and readable:
        raise StateReadError("Gist state contains ambiguous readable station evidence")
    return value


def _inline_gist_state_text(file_meta: dict, *, require_size: bool = False) -> str:
    content = file_meta.get("content")
    if not isinstance(content, str) or file_meta.get("filename", STATE_FILENAME) != STATE_FILENAME:
        raise StateReadError("Gist inline state file metadata is invalid")
    if require_size or "size" in file_meta:
        size = file_meta.get("size")
        try:
            matches = type(size) is int and len(content.encode("utf-8")) == size
        except UnicodeError:
            matches = False
        if not matches:
            raise StateReadError("Gist inline state does not match the advertised length")
    return content


def _read_raw_gist_state(gist: dict, file_meta: dict) -> str:
    """Read the exact revision advertised by the configured Gist."""
    owner = gist.get("owner")
    login = owner.get("login") if isinstance(owner, dict) else None
    raw_url = file_meta.get("raw_url")
    size = file_meta.get("size")
    match = re.fullmatch(
        r"https://gist\.githubusercontent\.com(?::443)?/([A-Za-z0-9-]{1,39})/"
        r"([a-f0-9]{5,40})/raw/[a-f0-9]{40}/([A-Za-z0-9%.]{1,30})",
        raw_url,
    ) if isinstance(raw_url, str) else None
    if (not match or not isinstance(login, str) or match[1].lower() != login.lower()
            or match[2] != GIST_ID or gist.get("id") != GIST_ID or unquote(match[3]) != STATE_FILENAME
            or file_meta.get("filename") != STATE_FILENAME or type(size) is not int or not 0 < size < 2**53):
        raise StateReadError("Gist raw state metadata does not match the configured state file")
    _consume_gist_request()
    try:
        with requests.Session() as session:
            # The raw file is a different origin. The token belongs to the
            # metadata API; a fresh session also excludes netrc credentials.
            session.trust_env = False
            with session.get(match[0], headers={"Cache-Control": "no-cache"}, timeout=30,
                             stream=True, allow_redirects=False) as response:
                if response.status_code != 200:
                    raise StateReadError("Gist raw state returned an incomplete or unavailable file")
                body = bytearray()
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    if len(body) + len(chunk) > size:
                        raise StateReadError("Gist raw state length does not match its metadata")
                    body.extend(chunk)
                if len(body) != size:
                    raise StateReadError("Gist raw state length does not match its metadata")
                return body.decode("utf-8")
    except (requests.RequestException, UnicodeError):
        raise StateReadError("Gist raw state could not be read as complete UTF-8") from None


@contextmanager
def gist_write_evidence() -> Iterator[None]:
    """Keep the last acknowledged payload digest only for this bot invocation."""
    token = _GIST_WRITE_ACK.set("")
    try:
        yield
    finally:
        _GIST_WRITE_ACK.reset(token)


def _gist_payload_digest(content: str) -> str:
    return sha256(f"{GIST_ID}\0{content}".encode("utf-8", errors="surrogatepass")).hexdigest()


def _read_gist_state(*, strict: bool = False, route_sink: list | None = None,
                     prior_ack_match: list[bool] | None = None) -> BotState:
    """Read state.json; ``route_sink`` (P00c) receives the route-file map from the same GET.

    Keep an absent filename distinct from a present but unreadable entry.
    """
    if not GIST_ID and not GITHUB_TOKEN:
        return _fresh_state()
    if not GIST_ID or not GITHUB_TOKEN:
        if strict:
            raise StateReadError("Gist backend requires both GIST_ID and GITHUB_TOKEN")
        return _fresh_state()

    try:
        _consume_gist_request()
        resp = requests.get(
            f"https://api.github.com/gists/{GIST_ID}",
            headers=_headers(),
            timeout=15,
        )
        resp.raise_for_status()
        gist = resp.json()
        if (not isinstance(gist, dict) or gist.get("truncated", False) is not False
                or gist.get("id", GIST_ID) != GIST_ID or not isinstance(gist.get("files"), dict)):
            raise StateReadError("Gist state file inventory is incomplete or does not match")
        file_meta = gist["files"][STATE_FILENAME]
        if not isinstance(file_meta, dict):
            raise StateReadError("Gist state file metadata is invalid")
        # GitHub Gists REST API truncates the inline ``content`` field at
        # ~900 KB. When that happens the API sets ``truncated: true`` and
        # exposes the full payload at ``raw_url``. Reading ``content``
        # directly would feed a cut-off JSON tail to json.loads and crash
        # every scheduled run until the state shrank back below the
        # threshold. Observed in production 2026-05-13 (three alerts runs
        # failed at 11:03, 13:34, 14:47 UTC with state.json = 928 KB).
        truncated = file_meta.get("truncated", False)
        if type(truncated) is not bool:
            raise StateReadError("Gist state truncation flag is invalid")
        content = _read_raw_gist_state(gist, file_meta) if truncated else _inline_gist_state_text(file_meta)
        decoded = _decode_gist_state_json(content)
        if type(decoded) is not dict:
            raise StateReadError("Gist state root must be a JSON object")
        normalized = _normalize_state(decoded)
        if "fire_complex_tiers" not in decoded:
            # Stored absence is not the explicit initialized empty map. Keep
            # this distinction in the existing map through ordinary merges;
            # do not reinterpret partial in-process merge inputs as Gist reads.
            normalized["fire_complex_tiers"] = {NIFC_TIER_TRACKING_UNAVAILABLE: 0}
        if route_sink is not None:
            from src.commands.gist_route import ROUTE_FILENAME
            files = gist["files"]
            route_sink.append({ROUTE_FILENAME: files[ROUTE_FILENAME]} if ROUTE_FILENAME in files else {})
        if prior_ack_match is not None:
            acknowledged = _GIST_WRITE_ACK.get()
            prior_ack_match.append(bool(acknowledged and acknowledged == _gist_payload_digest(content)))
        return normalized
    except requests.RequestException as exc:
        if strict:
            raise StateReadError(f"Failed to read gist state: {exc}") from exc
    except KeyError as exc:
        if strict:
            raise StateReadError(f"Gist is missing {STATE_FILENAME}") from exc
    except json.JSONDecodeError as exc:
        if strict:
            raise StateReadError(f"{STATE_FILENAME} is not valid JSON") from exc
    return _fresh_state()


def _write_gist_state(state: BotState) -> bool:
    if not GIST_ID or not GITHUB_TOKEN:
        return False

    try:
        normalized = _normalize_state(state)
        payload = json.dumps(normalized, separators=(",", ":"), default=json_default)
        if len(payload) > STATE_SIZE_WARNING_BYTES:
            warning = (
                f"[state] WARNING size {len(payload)}B approaching gist inline cliff"
            )
            print(warning)
            log_error(normalized, "state_size", warning)
            payload = json.dumps(normalized, separators=(",", ":"), default=json_default)
        _consume_gist_request()
        resp = requests.patch(
            f"https://api.github.com/gists/{GIST_ID}",
            headers=_headers(),
            json={
                "files": {
                    STATE_FILENAME: {
                        # Minified, not indent=2: pretty-printing added ~35% size
                        # and pushed prod past the ~928 KB inline-content
                        # truncation cliff on 2026-05-13. Reads handle either form.
                        "content": payload
                    }
                }
            },
            timeout=15,
        )
        resp.raise_for_status()
        if _GIST_WRITE_ACK.get() is not None:
            _GIST_WRITE_ACK.set(_gist_payload_digest(payload))
        return True
    except (requests.RequestException, TypeError, ValueError) as exc:
        # Request/error text can contain URLs or source content. Expose only
        # the failure class and HTTP status, never payloads or credentials.
        status = getattr(getattr(exc, "response", None), "status_code", None)
        status_note = f", HTTP {status}" if type(status) is int and 100 <= status <= 599 else ""
        print(f"[state] Gist write failed ({type(exc).__name__}{status_note})")
        return False


def _read_sqlite_state() -> BotState:
    if not DB_PATH:
        raise StateReadError("SQLite backend selected but THEHEAT_DB_PATH is not set")
    try:
        if sqlite_store.is_empty(DB_PATH) and (GIST_ID or GITHUB_TOKEN):
            gist_state = _read_gist_state(strict=True)
            if not sqlite_store.write_state(DB_PATH, cast(dict, gist_state)):
                raise StateReadError("Failed to bootstrap SQLite from configured Gist; refusing empty state")
        return _normalize_state(sqlite_store.read_state(DB_PATH, cast(dict, DEFAULT_STATE)))
    except Exception as exc:
        raise StateReadError(f"Failed to read SQLite state store: {exc}") from exc


def read_state(*, gist_writer: str | None = None) -> BotState:
    """Read state and optionally check the saved Gist route before writer work."""
    if _configured_backend() == "sqlite":
        return _read_sqlite_state()
    if gist_writer is None:
        return _read_gist_state(strict=True)
    from src.commands import gist_route

    route_files: list[dict] = []
    current = _read_gist_state(strict=True, route_sink=route_files)
    record = gist_route.record_from_files(route_files[0] if route_files else {})
    gist_route.check_writer(record, writer=gist_writer)
    return current


def _state_rev_value(snapshot: BotState | dict | None) -> int:
    if not isinstance(snapshot, dict):
        return 0
    try:
        return int(snapshot.get("_state_rev") or 0)
    except (TypeError, ValueError):
        return 0


def _prepare_merged_write(
    current: BotState | dict,
    normalized: BotState,
    *,
    log_conflict: bool = False,
    matches_prior_ack: bool = False,
) -> BotState:
    current_rev = _state_rev_value(current)
    incoming_rev = _state_rev_value(normalized)
    if log_conflict and current_rev != incoming_rev:
        if matches_prior_ack:
            print("[state] re-merged the exact state acknowledged earlier in this run")
        else:
            print("[state] write conflict re-merged")
    merged = _merge_state(current, normalized, preserve_saved_temperature_representation=True)
    maintenance_clock, synthesis_clock = _rolling_retention_clocks(merged)
    if maintenance_clock is not None:
        _prune_rolling_metadata(merged, maintenance_clock)
        _prune_merged_daily_mm_records(current, normalized, merged, maintenance_clock)
    if synthesis_clock is not None:
        prune_stale_synthesis_components(merged, now=synthesis_clock)
    merged["_state_rev"] = max(current_rev, incoming_rev) + 1
    return merged


def _passive_guard_payload(value: Any) -> Any:
    """Encode only prospective passive fields, retaining exact guard semantics.

    All values at these namespaces are typed, including ordinary objects that
    resemble an unavailable-data envelope. Presence/type/raw keys stay distinct.
    Ordinary decision, source, content and attempt fields are never rewritten.
    """
    out = deepcopy(value)
    if not isinstance(out, dict):
        return out
    for key in ("writer_observations", "publication_observations"):
        if key in out:
            out[key] = passive_comparison_value(out[key])
    review = out.get("review_context")
    two = review.get("two_bot") if isinstance(review, dict) else None
    if isinstance(two, dict) and "accepted_writer_observation" in two:
        two["accepted_writer_observation"] = passive_comparison_value(two["accepted_writer_observation"])
    for key in ("revision_history", "revision_conflicts", "attempt_conflicts"):
        if isinstance(out.get(key), list):
            out[key] = [_passive_guard_payload(row) for row in out[key]]
    if "published_revision" in out:
        out["published_revision"] = _passive_guard_payload(out["published_revision"])
    return out


def _expected_draft_matches(current: BotState | dict, expected: dict | None, expected_publish_ledger: dict | None) -> bool:
    if expected is None:
        return True
    if (expected.get("approval_binding") or {}).get("mode") == "auto" and not automatic_approval_allowed(expected, current):
        return False
    draft = next((row for row in current.get("drafts", []) if row.get("id") == expected.get("id")), None)
    event_id = str(expected.get("event_id") or expected.get("id") or "").strip()
    ledger_row = current.get("publish_ledger", {}).get(event_id)
    return (
        draft is not None
        and event_id not in (current.get("posted_events") or [])
        and not has_unresolved_publish(draft, current)
        and fingerprint(_passive_guard_payload(draft)) == fingerprint(_passive_guard_payload(json.loads(json.dumps(expected, default=json_default))))
        and fingerprint(_passive_guard_payload(ledger_row)) == fingerprint(_passive_guard_payload(expected_publish_ledger))
    )


def write_state(
    state: BotState, *, expected_draft: dict | None = None, expected_publish_ledger: dict | None = None,
    before_write: Callable[[BotState], bool] | None = None,
) -> bool:
    """Merge a snapshot; optionally reject an observed stale publishing decision.

    The expected row must be captured before publication markers are mutated.
    A caller's precondition can inspect the same read before the merge is saved.
    This checks the latest read, not an atomic compare-and-swap on the Gist.
    """
    # Economics P0.6: fold any buffered per-call LLM usage into the state
    # about to be written. Structural (not call-site-dependent): EVERY
    # state-writing process persists its own spend; never raises; a second
    # write in the same run drains an empty buffer. Dryruns and replay
    # suites never call write_state, so their spend deliberately stays out
    # of state (Console + workflow logs cover them).
    from src.two_bot import usage_ledger as _usage_ledger

    _usage_ledger.drain_into_state(state)
    normalized = _normalize_state(state)
    if _configured_backend() == "sqlite":
        if not DB_PATH:
            return False
        try:
            current: BotState | dict = _read_sqlite_state()
        except Exception:
            return False
        if not _expected_draft_matches(current, expected_draft, expected_publish_ledger):
            return False
        try:
            if before_write is not None and not before_write(cast(BotState, current)):
                return False
            return sqlite_store.write_state(
                DB_PATH, cast(dict, _prepare_merged_write(current, normalized))
            )
        except (TypeError, ValueError):
            return False
    route_sink: list = []
    prior_ack_match: list[bool] = []
    try:
        current = _read_gist_state(strict=True, route_sink=route_sink, prior_ack_match=prior_ack_match)
    except StateReadError:
        return False
    # P00c: in route mode only a serialized-group job (marker, current generation) may PATCH.
    from src.commands import gist_route
    try:
        record = gist_route.record_from_files(route_sink[0] if route_sink else {})
        gist_route.check_writer(record, writer="bot_state")
    except gist_route.RouteRefused as refused:
        print(gist_route.refusal_line("bot_state", refused.code))
        return False
    if not _expected_draft_matches(current, expected_draft, expected_publish_ledger):
        return False
    try:
        if before_write is not None and not before_write(current):
            return False
        merged = _prepare_merged_write(current, normalized, log_conflict=True,
                                       matches_prior_ack=any(prior_ack_match))
        return _write_gist_state(merged)
    except (TypeError, ValueError):
        return False


def is_duplicate(state: BotState, event_id: str) -> bool:
    return event_id in state.get("posted_events", [])


def record_event(state: BotState, event_id: str) -> BotState:
    state.setdefault("posted_events", []).append(event_id)
    # Keep only last 500 events to prevent unbounded growth
    if len(state["posted_events"]) > 500:
        state["posted_events"] = state["posted_events"][-500:]
    return state


def get_daily_count(state: BotState) -> int:
    today = date.today().isoformat()
    return state.get("daily_tweet_count", {}).get(today, 0)


def increment_daily_count(state: BotState) -> BotState:
    today = date.today().isoformat()
    counts = state.setdefault("daily_tweet_count", {})
    counts[today] = counts.get(today, 0) + 1
    # Clean up old days
    for d in list(counts.keys()):
        if d != today:
            del counts[d]
    return state


def check_daily_cap(state: BotState, cap: int = 10) -> bool:
    return get_daily_count(state) < cap


def update_record_streak(
    state: BotState,
    city: str,
    today_temp_c: float,
    event_date: date | None = None,
) -> BotState:
    """Update the record-breaking streak for a city.

    Called when a city has broken its daily calendar-date record.
    If the city already has a streak AND yesterday was also a record day,
    extend it. Otherwise start a new streak.
    """
    today = event_date or date.today()
    updated_at = date.today().isoformat()
    streaks = state.setdefault("record_streaks", {})
    entry = streaks.get(city)

    if entry:
        try:
            last = date.fromisoformat(entry.get("last_date", ""))
            gap = (today - last).days
        except (ValueError, TypeError):
            gap = None
        if gap == 1:
            entry["days"] = int(entry.get("days", 0)) + 1
            entry["last_date"] = today.isoformat()
            entry["peak_temp_c"] = max(float(entry.get("peak_temp_c", -273.15)), today_temp_c)
            entry["updated_at"] = updated_at
        elif gap == 0:
            # Same day re-entry (multi-run day) — no change
            entry["peak_temp_c"] = max(float(entry.get("peak_temp_c", -273.15)), today_temp_c)
            entry["updated_at"] = updated_at
        else:
            # Gap > 1 day → streak broken, reset
            entry["days"] = 1
            entry["start_date"] = today.isoformat()
            entry["last_date"] = today.isoformat()
            entry["peak_temp_c"] = today_temp_c
            entry["updated_at"] = updated_at
    else:
        streaks[city] = {
            "days": 1,
            "start_date": today.isoformat(),
            "last_date": today.isoformat(),
            "peak_temp_c": today_temp_c,
            "updated_at": updated_at,
        }

    return state


def get_record_streak(state: BotState, city: str) -> RecordStreakEntry | None:
    """Return current streak info for a city, or None if no active streak."""
    streaks = state.get("record_streaks", {})
    return streaks.get(city)


def prune_stale_record_streaks(state: BotState, max_gap_days: int = 2) -> BotState:
    """Remove streaks that haven't been updated in more than max_gap_days.

    Called at the end of each alert cycle to prevent unbounded growth
    and to reset streaks that have silently lapsed.
    """
    today = date.today()
    streaks = state.setdefault("record_streaks", {})
    stale = []
    for city, entry in streaks.items():
        try:
            prune_anchor = entry.get("updated_at") or entry.get("last_date", "")
            last = date.fromisoformat(prune_anchor)
            if (today - last).days > max_gap_days:
                stale.append(city)
        except (ValueError, TypeError):
            stale.append(city)
    for city in stale:
        del streaks[city]
    return state


def update_ocean_sst_streak(state: BotState, streak: OceanSSTStreak | dict) -> BotState:
    """Replace the stored ocean SST streak state.

    Idempotent: callers always pass the full two-field dict
    ({seeded: bool, last_milestone_fired: int | None}) computed from the
    most recent observation. No incremental mutation.
    """
    state["ocean_sst_streak"] = {
        "seeded": bool(streak.get("seeded", False)),
        "last_milestone_fired": streak.get("last_milestone_fired"),
    }
    return state


def update_streaks(state: BotState, hot10_cities: list[str]) -> BotState:
    today = date.today().isoformat()
    streaks = state.setdefault("streaks", {})

    for city in hot10_cities:
        if city in streaks and streaks[city]["last_seen"] >= today:
            continue
        if city in streaks:
            prev = datetime.fromisoformat(streaks[city]["last_seen"]).date()
            current = date.today()
            gap = (current - prev).days
            if gap <= 1:
                streaks[city]["consecutive_days"] += 1
            else:
                streaks[city]["consecutive_days"] = 1
            streaks[city]["last_seen"] = today
        else:
            streaks[city] = {"consecutive_days": 1, "last_seen": today}

    for city in list(streaks.keys()):
        if city not in hot10_cities:
            prev = datetime.fromisoformat(streaks[city]["last_seen"]).date()
            if (date.today() - prev).days > 1:
                del streaks[city]

    return state


def log_error(state: BotState, source: str, msg: str) -> BotState:
    errors = state.setdefault("errors", [])
    errors.append({
        "source": source,
        "ts": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "msg": str(msg)[:200],
    })
    retained = _retain_latest_state_size(errors)
    if len(retained) > 50 or retained is not errors:
        state["errors"] = retained[-50:]
    return state


def init_run(mode: str) -> dict:
    """Create an in-memory run record."""
    started_at = datetime.now(UTC)
    run_id = f"run_{mode}_{started_at.strftime('%Y%m%dT%H%M%SZ')}_{uuid4().hex}"
    return {
        "id": run_id,
        "mode": mode,
        "status": "running",
        "started_at": started_at.isoformat().replace("+00:00", "Z"),
        "sources": [],
    }


def add_source_run(
    run: dict,
    *,
    source: str,
    status: str,
    duration_ms: int = 0,
    observed: int = 0,
    promoted: int = 0,
    triaged_in: int = 0,
    triaged_out: int = 0,
    writer_attempted: int = 0,
    drafted: int = 0,
    error: str | None = None,
    note: str | None = None,
    details: dict | None = None,
    error_class: str | None = None,
    breaker: bool = False,
) -> dict:
    """Append a source-level result to an in-progress run record.

    ``details`` is an optional structured payload for dashboard drill-down.
    Conventional keys (best-effort, source-specific):
      - ``pipeline_metrics``: dict of stage counts (e.g. for the GHCN path:
        stations_active, stations_with_obs, stations_checked, raw_signals,
        bundles_after_dedup, country_records).
      - ``events``: list of per-event decision rows
        ({event_id, kind, decision, score, reason, station_id?, ...}).
      - ``fetch_meta``: dict of input metadata (urls, byte counts, lookback).
    The schema is intentionally loose — sources add what's useful for them.
    """
    entry = {
        "source": source,
        "status": status,
        "duration_ms": duration_ms,
        "observed": observed,
        "promoted": promoted,
        "triaged_in": triaged_in,
        "triaged_out": triaged_out,
        "writer_attempted": writer_attempted,
        "drafted": drafted,
        "error": error,
        "note": note,
    }
    if error_class:
        entry["error_class"] = error_class
    if breaker:
        entry["breaker"] = True
    if details:
        entry["details"] = details
    run.setdefault("sources", []).append(entry)
    return run


SOURCE_HEALTH_WINDOW_DAYS = 7
_SOURCE_HEALTH_COUNTERS = ("success", "degraded", "failed", "skipped")
_SOURCE_HEALTH_METRICS = (
    "duration_ms",
    "observed",
    "promoted",
    "triaged_in",
    "triaged_out",
    "writer_attempted",
    "drafted",
)


def _nonnegative_int(value: Any) -> int | None:
    try:
        return max(int(value), 0)
    except (TypeError, ValueError):
        return None


def _source_health_metric(metric: str, value: Any) -> int | None:
    if metric == "observed":
        return value if type(value) is int and value >= 0 else None
    return _nonnegative_int(value)


def _source_health_status(status: str) -> str:
    if status == "partial_failure":
        return "degraded"
    if status in _SOURCE_HEALTH_COUNTERS:
        return status
    return "failed"


def _format_state_timestamp(value: datetime | str | None = None) -> str:
    if isinstance(value, str):
        parsed = _parse_state_timestamp(value)
    elif isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.now(UTC)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _empty_source_health() -> SourceHealth:
    return {
        "success": 0,
        "degraded": 0,
        "failed": 0,
        "skipped": 0,
        "total_duration_ms": 0,
        "avg_duration_ms": None,
        "max_duration_ms": 0,
        "total_observed": 0,
        "total_promoted": 0,
        "total_triaged_in": 0,
        "total_triaged_out": 0,
        "total_writer_attempted": 0,
        "total_drafted": 0,
        "last_success_ts": None,
        "last_error": None,
        "last_error_ts": None,
        "runs": [],
    }


def _source_health_window_cutoff(runs: list[SourceHealthRun]) -> datetime:
    latest: datetime | None = None
    for run in runs:
        parsed = _parse_state_timestamp(run.get("ts"))
        if latest is None or parsed > latest:
            latest = parsed
    if latest is None:
        latest = datetime.now(UTC)
    return latest - timedelta(days=SOURCE_HEALTH_WINDOW_DAYS)


def _metrics_opportunity_day(value: Any) -> str | None:
    if type(value) is not str or len(value) != 10:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return value if parsed.isoformat() == value else None


def _rebuild_source_health(runs: list[SourceHealthRun]) -> SourceHealth:
    health = _empty_source_health()
    cutoff = _source_health_window_cutoff(runs)
    seen: dict[tuple, SourceHealthRun] = {}
    ordered: list[SourceHealthRun] = []
    for run in sorted(runs, key=lambda row: _parse_state_timestamp(row.get("ts"))):
        ts = _format_state_timestamp(run.get("ts"))
        if _parse_state_timestamp(ts) < cutoff:
            continue
        status = _source_health_status(str(run.get("status") or "failed"))
        error = run.get("error")
        error_text = str(error) if error else None
        error_class = run.get("error_class")
        error_class_text = str(error_class) if error_class else None
        has_day = "metrics_opportunity_day_utc" in run
        day = _metrics_opportunity_day(run.get("metrics_opportunity_day_utc")) if has_day else None
        key = (ts, status, error_text, error_class_text, has_day, day)
        if key in seen:
            previous = seen[key]
            if previous.get("observed") != _source_health_metric("observed", run.get("observed")):
                previous.pop("observed", None)
            continue
        entry: SourceHealthRun = {"ts": ts, "status": status}
        if has_day:
            # Preserve an invalid explicit day as an unverifiable sentinel,
            # never reinterpret it as a legacy completion-day allowance.
            entry["metrics_opportunity_day_utc"] = day
        if error_text:
            entry["error"] = error_text
        if error_class_text:
            entry["error_class"] = error_class_text
        entry_writeable = cast(dict, entry)
        for metric in _SOURCE_HEALTH_METRICS:
            raw_value = run.get(metric)
            value = _source_health_metric(metric, raw_value)
            if value is None or (value == 0 and metric != "observed"):
                continue
            entry_writeable[metric] = value
        seen[key] = entry
        ordered.append(entry)

    ordered = ordered[-SOURCE_HEALTH_MAX_RUNS:]
    duration_values: list[int] = []
    for entry in ordered:
        status = str(entry.get("status") or "failed")
        error_text = entry.get("error")
        entry_writeable = cast(dict, entry)
        health_counts = cast(dict, health)
        health_counts[status] = int(health_counts.get(status, 0)) + 1
        for metric in _SOURCE_HEALTH_METRICS:
            if metric not in entry_writeable:
                continue
            value = int(entry_writeable[metric])
            if metric == "duration_ms":
                health["total_duration_ms"] = int(health.get("total_duration_ms") or 0) + value
                health["max_duration_ms"] = max(int(health.get("max_duration_ms") or 0), value)
                duration_values.append(value)
            else:
                health_key = f"total_{metric}"
                health_counts[health_key] = int(health_counts.get(health_key, 0)) + value
        if status == "success":
            health["last_success_ts"] = entry.get("ts")
        elif status in {"degraded", "failed"} and error_text:
            health["last_error"] = error_text
            health["last_error_ts"] = entry.get("ts")
    if duration_values:
        health["avg_duration_ms"] = round(sum(duration_values) / len(duration_values))
    health["runs"] = ordered
    return health


def record_source_health(
    state: BotState,
    source: str,
    status: str,
    error: str | None = None,
    *,
    timestamp: datetime | str | None = None,
    metrics: dict | None = None,
    error_class: str | None = None,
    metrics_opportunity_day_utc: str | None = None,
) -> None:
    """Append a source-health observation and keep a rolling 7-day summary."""
    if not source:
        return
    health_map = state.setdefault("source_health", {})
    health_writeable: dict = cast(dict, health_map)
    existing = health_writeable.get(source) or {}
    runs = list(existing.get("runs") or [])
    run: SourceHealthRun = {
        "ts": _format_state_timestamp(timestamp),
        "status": _source_health_status(status),
    }
    if metrics_opportunity_day_utc is not None:
        day = _metrics_opportunity_day(metrics_opportunity_day_utc)
        if day is None:
            raise ValueError("invalid_metrics_opportunity_day")
        run["metrics_opportunity_day_utc"] = day
    if error:
        run["error"] = str(error)
    if error_class is not None:
        run["error_class"] = str(error_class)
    run_writeable = cast(dict, run)
    for metric in _SOURCE_HEALTH_METRICS:
        if metrics is None or metric not in metrics:
            continue
        value = metrics.get(metric)
        coerced = _source_health_metric(metric, value)
        if coerced is None:
            continue
        run_writeable[metric] = coerced
    runs.append(run)
    health_writeable[source] = _rebuild_source_health(runs)


def _merge_source_health(
    current: dict[str, SourceHealth] | None,
    incoming: dict[str, SourceHealth] | None,
) -> dict[str, SourceHealth]:
    merged: dict[str, SourceHealth] = {}
    for source in set(list((current or {}).keys()) + list((incoming or {}).keys())):
        runs: list[SourceHealthRun] = []
        for health in ((current or {}).get(source), (incoming or {}).get(source)):
            if not isinstance(health, dict):
                continue
            for run in health.get("runs") or []:
                if isinstance(run, dict):
                    runs.append(run)
        merged[source] = _rebuild_source_health(runs)
    return merged


# ---------------------------------------------------------------------------
# MERGE_SPEC: the single source of truth for how each state key is reconciled on
# write. Defined here, after every merge helper it references. The contract test
# test_merge_spec_covers_exactly_default_state asserts set(MERGE_SPEC) ==
# set(DEFAULT_STATE), so coverage is total by construction — a new DEFAULT_STATE
# key with no strategy fails at collection instead of silently resetting on write.
# ---------------------------------------------------------------------------

MERGE_SPEC: dict[str, Callable[..., Any]] = {
    "publication_control": merge_publication_control,
    "temperature_history": merge_temperature_history,
    "last_hot10": _strat_take_incoming,
    "streaks": _strat_take_incoming,
    "posted_events": _strat_ordered_unique(500),
    "daily_tweet_count": merge_daily_tweet_counts,
    "co2_annual_count": _strat_max_by_key(0),
    "ch4_annual_count": _strat_max_by_key(0),
    "ch4_last_milestone": _merge_ch4_last_milestone,
    "nao_annual_count": _strat_max_by_key(0),
    "ao_annual_count": _strat_max_by_key(0),
    "pdo_annual_count": _strat_max_by_key(0),
    "ozone_hole_annual_count": _strat_max_by_key(0),
    "nao_last_phase": _strat_take_incoming,
    "ao_last_phase": _strat_take_incoming,
    "pdo_last_phase": _strat_take_incoming,
    "ozone_hole_last_peak": _merge_ozone_hole_last_peak,
    "drafts": _merge_drafts,
    "run_history": _merge_run_history,
    "errors": _merge_errors,
    "suppressions": _merge_suppressions,
    "memory": _merge_memory,
    "city_all_time_max": _strat_take_incoming,
    "city_all_time_min": _strat_take_incoming,
    "city_monthly_max": _strat_take_incoming,
    "city_monthly_min": _strat_take_incoming,
    "record_streaks": _strat_take_incoming,
    "source_health": _merge_source_health,
    "credential_expiry": _strat_take_incoming,
    "last_good_readings": _merge_last_good,
    "publish_ledger": _merge_publish_ledger,
    "tweet_metrics": _merge_tweet_metrics,
    "llm_usage": _merge_llm_usage,
    "llm_usage_observations": merge_observations,
    "writer_negative_cache": _merge_writer_negative_cache,
    "_state_rev": _strat_max_int,
    "ocean_sst_streak": _strat_take_incoming,
    "ice_mass_max_loss": _strat_reduce_by_key(_keep_min_gt),
    "ice_mass_last_milestone": _strat_reduce_by_key(_present_min),
    "ice_mass_last_seen": _strat_max_by_key(""),
    "ice_annual_count": _strat_max_by_key(0),
    "precip_daily_records": _merge_max_mm_records,
    "precip_recent_by_city": _merge_recent_mm_rows,
    "snow_daily_swe_gain_records": _merge_max_mm_records,
    "snow_recent_by_station": _merge_recent_mm_rows,
    "snow_annual_count": _strat_max_by_key(0),
    "seasonal_snow_records": _merge_max_mm_records,
    "fire_complex_tiers": _merge_fire_complex_tiers,
    "coral_dhw_last_tier": _strat_max_by_key(0),
    "coral_dhw_annual_count": _strat_max_by_key(0),
    "air_quality_pm25_tiers": _strat_reduce_by_key(_pick_newer_city_tier),
    "air_quality_dust_tiers": _strat_reduce_by_key(_pick_newer_city_tier),
    "data_source_failures": _merge_data_source_failures,
    "sst_anom_last_tier": _strat_max_by_key(0),
    "sst_anom_annual_count": _strat_max_by_key(0),
    "reganom_last_fired": _strat_max_by_key(""),
    "cyclone_tiers": _strat_max_by_key(-1),
    "cyclone_wind_history": _merge_cyclone_wind_history,
    "cyclone_annual_count": _strat_max_by_key(0),
    "cyclone_land_threat_pairs": _merge_land_threat_pairs,
    # event_id -> date; key-union so a cluster fired by either concurrent run
    # stays deduped (max on the shared date value is a no-op).
    "heat_records_cluster_fired": _strat_max_by_key(""),
    "flood_activation_tiers": _strat_reduce_by_key(_max_flood_severity),
    "tier_touch_ts": _strat_max_by_key(""),
    "flood_annual_count": _strat_max_by_key(0),
    "fire_footprint_last_run": _merge_fire_footprint_last_run,
    "synthesis_components": _merge_synthesis_components,
    "synthesis_cooldown": _merge_synthesis_cooldown,
    "coverage_log": _merge_coverage_log,
    "news_events": _merge_news_events,
    # Same contract as coverage_log: dedup on event_id, last writer wins.
    "candidates_log": _merge_coverage_log,
}


NEWS_WINDOW_DAYS = 7
CANDIDATES_WINDOW_DAYS = 7


def record_news_events(
    state: BotState,
    events: list[dict],
    *,
    now: datetime | None = None,
) -> None:
    """Replace-and-prune the rolling news_events window. Never raises."""
    try:
        now = now or datetime.now(UTC)
        cutoff = (now - timedelta(days=NEWS_WINDOW_DAYS)).date().isoformat()
        # A window_end may not sit meaningfully in the future (tomorrow at most,
        # for timezone slack) — a malformed/far-future value would otherwise
        # make an event immortal against the prune (codex P2).
        horizon = (now + timedelta(days=1)).date().isoformat()

        def _in_window(ev: dict) -> bool:
            end = str(ev.get("window_end") or "")
            return cutoff <= end <= horizon

        stamped = [
            {**ev, "retrieved_at": now.isoformat().replace("+00:00", "Z")}
            for ev in events
            if isinstance(ev, dict) and _in_window(ev)
        ]
        existing = [
            e for e in (state.get("news_events") or [])
            if isinstance(e, dict) and _in_window(e)
        ]
        state["news_events"] = _merge_news_events(existing, stamped)
    except Exception as exc:  # noqa: BLE001 — recording must never break a cycle
        print(f"[state] record_news_events failed: {exc}")


def record_candidate_observation(
    state: BotState,
    *,
    event_id: str,
    category: str,
    legacy_type: str,
    city: str,
    where: str,
    now: datetime | None = None,
) -> None:
    """Append one enqueued-candidate record; dedup on event_id; prune window.

    Mirrors record_coverage_observation's contract: never raises.
    """
    try:
        now = now or datetime.now(UTC)
        log = state.setdefault("candidates_log", [])
        log[:] = [r for r in log if r.get("event_id") != event_id]
        log.append({
            "event_id": event_id,
            "category": category or "",
            "type": legacy_type or "",
            "city": city or "",
            "where": where or "",
            "date": now.date().isoformat(),
        })
        cutoff = (now - timedelta(days=CANDIDATES_WINDOW_DAYS)).date().isoformat()
        state["candidates_log"] = [
            r for r in log if str(r.get("date") or "") >= cutoff
        ]
    except Exception as exc:  # noqa: BLE001 — recording must never break a cycle
        print(f"[state] record_candidate_observation failed: {exc}")


def record_coverage_observation(
    state: BotState,
    *,
    cls: str,
    event_id: str,
    country: str | None,
    when: "str | date | None",
    now: datetime | None = None,
) -> None:
    """Append one surfaced-event geography record; dedup on event_id; prune window.

    Never raises — bad inputs (None country, unparseable date) degrade gracefully.
    Consumes src.coverage.resolve_continent to fill the continent field.
    """
    try:
        from src.coverage import resolve_continent

        now = now or datetime.now(UTC)
        if isinstance(when, date) and not isinstance(when, datetime):
            date_str = when.isoformat()
        elif isinstance(when, str) and when:
            date_str = when[:10]
        else:
            date_str = now.date().isoformat()
        log = state.setdefault("coverage_log", [])
        log[:] = [r for r in log if r.get("event_id") != event_id]
        log.append(
            {
                "cls": cls,
                "event_id": event_id,
                "country": country or "",
                "continent": resolve_continent(country),
                "date": date_str,
            }
        )
        cutoff = (now - timedelta(days=COVERAGE_WINDOW_DAYS)).date().isoformat()
        state["coverage_log"] = [r for r in log if str(r.get("date") or "") >= cutoff]
    except Exception:
        pass


def update_fire_complex_tier(state: BotState, complex_id: str, tier: int) -> BotState:
    """Record the highest successfully SAVED draft tier for this tracking key.

    Takes max in this loaded state; this is not distributed fencing on Gist.
    """
    tiers = state.setdefault("fire_complex_tiers", {})
    current = int(tiers.get(complex_id, -1))
    if tier > current:
        tiers[complex_id] = int(tier)
        _touch_tier(state, "fire_complex_tiers", complex_id)
    return state


def record_heat_records_cluster(state: BotState, event_id: str, when: str) -> BotState:
    """Record that a heat records-cluster (#414) has drafted, for per-cluster/date
    dedup. ``event_id`` is ``heat_records_cluster_{date}_{signature}``; ``when`` is
    the signal date (stored as the value, informational). Called only from
    on_draft_success — a killed draft leaves it unrecorded and retries next cycle.
    TTL-pruned via the tier sidecar (see _TIER_TTLS_DAYS)."""
    fired = state.setdefault("heat_records_cluster_fired", {})
    if event_id not in fired:
        fired[event_id] = when
        _touch_tier(state, "heat_records_cluster_fired", event_id)
    return state


def record_land_threat_pair(state: BotState, tracking_key: str, landmass_slug: str) -> BotState:
    """Record that a (storm, landmass) land-threat pair has drafted (#375).

    Sorted-deduped list per storm so concurrent runs merge losslessly
    (see _merge_land_threat_pairs). Called only from on_draft_success —
    a killed draft leaves the pair unrecorded and retries next advisory.
    """
    pairs = state.setdefault("cyclone_land_threat_pairs", {})
    slugs = set(pairs.get(tracking_key, []))
    if landmass_slug not in slugs:
        slugs.add(landmass_slug)
        pairs[tracking_key] = sorted(slugs)
        _touch_tier(state, "cyclone_land_threat_pairs", tracking_key)
    return state


def update_coral_dhw_tier(state: BotState, region_id: str, tier: int) -> BotState:
    """Record the highest DHW threshold that has produced a draft."""

    tiers = state.setdefault("coral_dhw_last_tier", {})
    current = int(tiers.get(region_id, 0))
    if tier > current:
        tiers[region_id] = int(tier)
    return state


def increment_coral_dhw_annual_count(state: BotState) -> BotState:
    """Track annual coral-bleaching DHW draft volume."""

    year = str(date.today().year)
    counts = state.setdefault("coral_dhw_annual_count", {})
    counts[year] = int(counts.get(year, 0)) + 1
    return state


def update_sst_anom_tier(
    state: BotState,
    region_slug: str,
    tier: int,
    reading_date: str,
) -> BotState:
    """Record the highest regional SST anomaly tier fired in a reading year."""

    year = reading_date[:4]
    key = f"{year}/{region_slug}"
    tiers = state.setdefault("sst_anom_last_tier", {})
    current = int(tiers.get(key, 0))
    if tier > current:
        tiers[key] = int(tier)
    return state


def increment_sst_anom_annual_count(state: BotState, reading_date: str) -> BotState:
    """Track regional SST anomaly draft volume by the CRW reading year."""

    year = reading_date[:4]
    counts = state.setdefault("sst_anom_annual_count", {})
    counts[year] = int(counts.get(year, 0)) + 1
    return state


def set_reganom_last_fired(state: BotState, region_slug: str, window_start: str) -> BotState:
    """Record the onset guard for a reanalysis regional-anomaly region (§D).

    Monotonic max over the ISO window_start, so an older window never clobbers a
    newer one (and a re-attempt of the same ongoing spell is a no-op). Written at
    attempt time in the runner so killed drafts still suppress same-window re-tries.
    """
    fired = state.setdefault("reganom_last_fired", {})
    if window_start > fired.get(region_slug, ""):
        fired[region_slug] = window_start
    return state


def update_ch4_last_milestone(state: BotState, milestone: int) -> BotState:
    """Record the highest methane milestone that has produced a draft."""

    current = state.get("ch4_last_milestone")
    if current is None or milestone > int(current):
        state["ch4_last_milestone"] = int(milestone)
    return state


def increment_ch4_annual_count(state: BotState) -> BotState:
    """Track annual methane milestone draft volume."""

    year = str(date.today().year)
    counts = state.setdefault("ch4_annual_count", {})
    counts[year] = int(counts.get(year, 0)) + 1
    return state


def increment_oscillation_annual_count(state: BotState, index_name: str) -> BotState:
    """Track NAO/AO/PDO draft volume against per-index annual caps."""

    key = f"{index_name.lower()}_annual_count"
    year = str(date.today().year)
    counts = cast(dict, state).setdefault(key, {})
    counts[year] = int(counts.get(year, 0)) + 1
    return state


def update_oscillation_last_phase(
    state: BotState,
    index_name: str,
    phase: str,
) -> BotState:
    """Store the latest observed NAO/AO/PDO phase."""

    cast(dict, state)[f"{index_name.lower()}_last_phase"] = phase
    return state


def record_ozone_hole_peak(state: BotState, event) -> BotState:
    """Persist the latest annual Antarctic ozone hole peak payload."""

    peaks = state.setdefault("ozone_hole_last_peak", {})
    peaks[str(event.year)] = {
        "peak_date": event.peak_date,
        "area_million_km2": event.area_million_km2,
        "previous_year": event.previous_year,
        "previous_area_million_km2": event.previous_area_million_km2,
        "record_year": event.record_year,
        "record_area_million_km2": event.record_area_million_km2,
    }
    return state


def increment_ozone_hole_annual_count(state: BotState) -> BotState:
    """Track annual ozone-hole draft volume."""

    year = str(date.today().year)
    counts = state.setdefault("ozone_hole_annual_count", {})
    counts[year] = int(counts.get(year, 0)) + 1
    return state


def update_cyclone_tier(state: BotState, storm_id: str, tier: int) -> BotState:
    """Record the highest cyclone tier that has produced a draft."""

    tiers = state.setdefault("cyclone_tiers", {})
    current = int(tiers.get(storm_id, -1))
    if tier > current:
        tiers[storm_id] = int(tier)
        _touch_tier(state, "cyclone_tiers", storm_id)
    return state


def record_cyclone_wind_observation(
    state: BotState,
    storm_id: str,
    issued_at: str,
    wind_kt: int,
    *,
    max_items: int = 16,
) -> BotState:
    """Retain a small wind history for rapid-intensification detection."""

    if not storm_id or not issued_at:
        return state
    history = state.setdefault("cyclone_wind_history", {})
    rows = [
        row for row in history.get(storm_id, [])
        if isinstance(row, dict) and row.get("issued_at") != issued_at
    ]
    rows.append({"issued_at": issued_at, "wind_kt": int(wind_kt)})
    rows.sort(key=lambda row: _parse_state_timestamp(row.get("issued_at")))
    history[storm_id] = rows[-max_items:]
    return state


def increment_cyclone_annual_count(state: BotState) -> BotState:
    """Track cyclone draft volume for visibility without enforcing a cap."""

    year = str(date.today().year)
    counts = state.setdefault("cyclone_annual_count", {})
    counts[year] = int(counts.get(year, 0)) + 1
    return state


def update_flood_activation_tier(state: BotState, activation_id: str, severity: str) -> BotState:
    """Record the highest Copernicus EMS flood severity that produced a draft."""

    tiers = state.setdefault("flood_activation_tiers", {})
    current = str(tiers.get(activation_id, ""))
    if _max_flood_severity(current, severity) == severity:
        tiers[activation_id] = severity
        _touch_tier(state, "flood_activation_tiers", activation_id)
    return state


def increment_flood_annual_count(state: BotState) -> BotState:
    """Track global-flood draft volume for visibility without enforcing a cap."""

    year = str(date.today().year)
    counts = state.setdefault("flood_annual_count", {})
    counts[year] = int(counts.get(year, 0)) + 1
    return state


def finalize_run(state: BotState, run: dict, status: str = "success", max_runs: int = 20) -> BotState:
    """Persist a completed run into state history."""
    completed = deepcopy(run)
    completed["status"] = status
    completed["ended_at"] = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    completed["source_count"] = len(completed.get("sources", []))
    completed["failure_count"] = sum(
        1 for source in completed.get("sources", [])
        if source.get("status") == "failed"
    )
    completed["drafted_count"] = sum(
        source.get("drafted", 0) for source in completed.get("sources", [])
    )

    history = state.setdefault("run_history", [])
    history.insert(0, completed)
    if len(history) > max_runs:
        state["run_history"] = retain_run_history(history, max_runs)
    prune_state(state, datetime.now(UTC))
    return state


_SYNTHESIS_COMPONENT_BUCKET_BY_KIND = {
    "fire": "fires",
    "heat": "heats",
    "coral": "corals",
    "sst_anomaly": "sst_anomalies",
}


def _synthesis_bucket_key(kind: str) -> str:
    return _SYNTHESIS_COMPONENT_BUCKET_BY_KIND.get(kind, "heats")


def record_synthesis_component(
    state: BotState,
    *,
    kind: str,
    region: str,
    event_id: str,
    metadata: dict | None = None,
    timestamp: str | None = None,
) -> BotState:
    bucket_key = _synthesis_bucket_key(kind)
    state.setdefault("synthesis_components", {
        "fires": {}, "heats": {}, "drought_snapshot": None
    })
    # Cast to plain dict for runtime-keyed setdefault; SynthesisComponents
    # restricts keys to literals which doesn't match the conditional above.
    components_writeable: dict = cast(dict, state["synthesis_components"])
    bucket = components_writeable.setdefault(bucket_key, {}).setdefault(region, [])
    if any(isinstance(entry, dict) and entry.get("event_id") == event_id
           and _retention_timestamp(entry.get("at")) is not None for entry in bucket):
        return state
    entry = {
        "event_id": event_id,
        "at": timestamp or datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    }
    if metadata:
        for k, v in metadata.items():
            entry[k] = v
    bucket.append(entry)
    return state


def get_synthesis_components(
    state: BotState, *, kind: str, region: str, since: str | None = None,
) -> list[dict]:
    bucket_key = _synthesis_bucket_key(kind)
    components: dict = cast(dict, state.get("synthesis_components") or {})
    entries = (components.get(bucket_key) or {}).get(region) or []
    if since is None:
        return list(entries)
    cutoff = _retention_timestamp(since)
    if cutoff is None:
        return []
    return [entry for entry in entries if isinstance(entry, dict)
            and (at := _retention_timestamp(entry.get("at"))) is not None and at >= cutoff]


def record_synthesis_drought_snapshot(state: BotState, updates) -> BotState:
    entries = []
    for u in updates or []:
        if hasattr(u, "state"):
            entries.append({
                "state": u.state,
                "d3_pct": float(getattr(u, "d3_pct", 0) or 0),
                "d4_pct": float(getattr(u, "d4_pct", 0) or 0),
                "total_drought_pct": float(getattr(u, "total_drought_pct", 0) or 0),
            })
        elif isinstance(u, dict):
            entries.append({
                "state": u.get("state", ""),
                "d3_pct": float(u.get("d3_pct", 0) or 0),
                "d4_pct": float(u.get("d4_pct", 0) or 0),
                "total_drought_pct": float(u.get("total_drought_pct", 0) or 0),
            })
    components = state.setdefault("synthesis_components", {
        "fires": {}, "heats": {}, "drought_snapshot": None
    })
    components["drought_snapshot"] = {
        "updated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "entries": entries,
    }
    return state


def get_synthesis_drought_snapshot(state: BotState) -> DroughtSnapshot | None:
    components = state.get("synthesis_components") or {}
    return components.get("drought_snapshot")


def is_synthesis_on_cooldown(
    state: BotState, rule_name: str, region: str, days: int = 14,
) -> bool:
    cooldowns = (state.get("synthesis_cooldown") or {}).get(rule_name) or {}
    last_fired = cooldowns.get(region)
    if not last_fired:
        return False
    try:
        last_dt = datetime.fromisoformat(last_fired.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    if last_dt.tzinfo is None:
        last_dt = last_dt.replace(tzinfo=UTC)
    else:
        last_dt = last_dt.astimezone(UTC)
    return (datetime.now(UTC) - last_dt) < timedelta(days=days)


def record_synthesis_fired(
    state: BotState, rule_name: str, region: str, timestamp: str | None = None,
) -> BotState:
    cooldowns = state.setdefault("synthesis_cooldown", {})
    per_rule = cooldowns.setdefault(rule_name, {})
    per_rule[region] = (
        timestamp or datetime.now(UTC).isoformat().replace("+00:00", "Z")
    )
    return state


_RETENTION_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def _retention_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not _RETENTION_TIMESTAMP.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value).astimezone(UTC)
    except (ValueError, OverflowError):
        return None


def prune_stale_synthesis_components(
    state: BotState, ttl_days: int = SYNTHESIS_COMPONENT_RETENTION_DAYS, *, now: datetime | None = None,
) -> BotState:
    """Expire only dated components from supported rolling synthesis buckets."""
    state.setdefault("synthesis_components", {
        "fires": {}, "heats": {}, "drought_snapshot": None
    })
    try:
        cutoff = (now or datetime.now(UTC)) - timedelta(days=ttl_days)
        if cutoff.utcoffset() is None:
            return state
    except OverflowError:
        return state
    components: dict = cast(dict, state["synthesis_components"])
    for key in _SYNTHESIS_COMPONENT_BUCKET_BY_KIND.values():
        bucket = components.get(key)
        if not isinstance(bucket, dict):
            continue
        for region, rows in list(bucket.items()):
            if not isinstance(rows, list) or not rows:
                continue
            retained = [row for row in rows if not isinstance(row, dict)
                        or (at := _retention_timestamp(row.get("at"))) is None or at >= cutoff]
            if retained:
                bucket[region] = retained
            else:
                del bucket[region]
    return state


# ---------------------------------------------------------------------------
# Data-source failure tracking
# ---------------------------------------------------------------------------


def increment_data_source_failure(state: BotState, source: str) -> int:
    """Increment and return the consecutive failure count for ``source``."""
    failures = state.setdefault("data_source_failures", {})
    failures[source] = failures.get(source, 0) + 1
    return failures[source]


def reset_data_source_failure(state: BotState, source: str) -> None:
    """Reset the consecutive failure count for ``source`` to 0 on success."""
    state.setdefault("data_source_failures", {})[source] = 0


def get_data_source_failure_count(state: BotState, source: str) -> int:
    """Return current consecutive failure count for ``source`` (0 if unknown)."""
    return state.get("data_source_failures", {}).get(source, 0)
