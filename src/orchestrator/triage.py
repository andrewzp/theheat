"""Deterministic triage stage — ranks and caps candidate bundles before any LLM call.

Architecture (spec § 3):
    Phase 1: SOURCES build candidate bundles → _enqueue_candidate()
    Phase 2: TRIAGE (this module) → select_survivors()
    Phase 3: WRITE — only survivors reach _try_two_bot_draft()

Kill-switch: THEHEAT_TRIAGE_ENABLED env var. Default OFF for first PR.
When OFF, the drain step in common.py writes everything in queue order
(legacy behaviour). When ON, select_survivors() applies the full algorithm.

Per-category cap: THEHEAT_PER_CATEGORY_CAP env var. Default 2.
Global cap: MAX_DRAFTS_PER_CYCLE (imported from finalize, currently 3).
Per-country cap: THEHEAT_PER_COUNTRY_CAP env var. Default 0 = DISABLED
(flag-gated ship — see _per_country_cap()).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator
import csv
import os
import re
import secrets
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from src.data import open_meteo
from src.data.cyclones import event_key, saffir_simpson_category
from src.data.places import country_key
from src.editorial.format_spacing import is_context_comparison
from src.orchestrator.finalize import MAX_DRAFTS_PER_CYCLE
from src.orchestrator.suppression import _SUPPRESSIONS_LOCK
from src.state import MAX_SUPPRESSIONS
from src.two_bot.intern._shared import _US_COUNTRY_TOKENS

if TYPE_CHECKING:
    from src.two_bot.types import TriageCandidateBundle

PER_CATEGORY_TRIAGE_CAP_DEFAULT = 2
# Pending-queue diversity gate. The triage per-category cap bounds INPUT per
# cycle but the pending queue can still drift to monoculture over many cycles
# when one source produces continuously and others produce intermittently
# (the May 2026 coral_bleaching pile-up). This cap is the structural fix —
# no more than N drafts of any one `legacy_type` may sit in pending at once.
PENDING_TYPE_CAP_DEFAULT = 3
# Pending-queue TTL — drafts older than this auto-reject so the queue self-
# cleans rather than accumulating stale signals indefinitely. The default is
# the window for FAST point-in-time signals (a single day's record), where
# posting weeks late would falsely imply recency.
PENDING_TTL_DAYS_DEFAULT = 7
# Slow continuous signals (coral/DHW) stay editorially current for the duration
# of the heat-stress event — commonly weeks. A flat 7-day TTL was discarding
# still-valid coral drafts (it swept 3 good ones while the grading routine was
# down for 12 days in May 2026), so these types get a longer window. The
# per-type pending cap (PENDING_TYPE_CAP_DEFAULT) still bounds the queue, so the
# longer window can't reintroduce a monoculture pile-up. Earlier revisions set a
# flat 7d on the (wrong) assumption it matched the DHW window; the grading
# corpus showed it doesn't.
SLOW_PENDING_TYPES = frozenset({"coral_bleaching"})
PENDING_TTL_DAYS_SLOW_DEFAULT = 21


def _per_category_cap() -> int:
    """Read per-category cap from env, falling back to default."""
    raw = os.environ.get("THEHEAT_PER_CATEGORY_CAP", "")
    try:
        v = int(raw) if raw else PER_CATEGORY_TRIAGE_CAP_DEFAULT
        return max(v, 1)
    except (TypeError, ValueError):
        return PER_CATEGORY_TRIAGE_CAP_DEFAULT


# Geographic-spread cap (row 14 PR-B). Default 0 = DISABLED — a hot day in
# one country must not be able to fill the whole cycle, but this ships flag-
# gated: Andrew flips THEHEAT_PER_COUNTRY_CAP to 2 after watching a few
# cycles' spill logs. Unlike PER_CATEGORY_TRIAGE_CAP_DEFAULT (always >=1),
# 0 here is a real, meaningful value (disabled) rather than a floor.
PER_COUNTRY_TRIAGE_CAP_DEFAULT = 0


def _per_country_cap() -> int:
    """Read per-country cap from env, falling back to default (0=disabled).

    Mirrors _per_category_cap()'s env-read-at-call-time contract, but 0 is
    a legitimate value here (disabled), so this does NOT floor to 1 the way
    _per_category_cap() does.
    """
    raw = os.environ.get("THEHEAT_PER_COUNTRY_CAP", "")
    try:
        v = int(raw) if raw else PER_COUNTRY_TRIAGE_CAP_DEFAULT
        return max(v, 0)
    except (TypeError, ValueError):
        return PER_COUNTRY_TRIAGE_CAP_DEFAULT


# Lazily-built set of known-country strings (lowercased/stripped) used to
# validate the WHERE-fallback segment in _candidate_country_key(). Built
# from the repo's curated 638-city data/cities.csv (via open_meteo.load_cities())
# UNION _US_COUNTRY_TOKENS. None = not yet built.
#
# Deliberately NOT cached when the csv load comes back empty (0 countries
# from data/cities.csv, before the _US_COUNTRY_TOKENS union): production's
# curated 638-city csv is never legitimately empty, so an empty result only
# ever means a transient failure (missing file, race, or — in tests — a
# same-process monkeypatch of open_meteo.load_cities from an unrelated
# test that happened to be active the first time this ran). Memoizing that
# as permanent would silently and irrecoverably disable the where-fallback
# validation for the rest of the process. Retrying on empty costs one extra
# csv read at most per unlucky call — cheap next to correctness.
#
# Called as `open_meteo.load_cities()` (module attribute access, not a
# `from ... import load_cities` name snapshot) so it always resolves
# whatever `load_cities` currently is on the module — immune to being
# permanently pinned to a monkeypatched value from whatever test happens
# to be running the moment this module is first imported.
_KNOWN_COUNTRIES: set[str] | None = None


def _known_countries() -> set[str]:
    """Lazily load + cache the known-country set for WHERE-fallback validation.

    Degrades to an empty set if data/cities.csv can't be read (never let a
    missing/corrupt csv crash triage) — an empty set rejects every
    where-fallback segment, which just disables that fallback path while
    leaving bundle.country capping (the trusted path) fully functional. A
    result with zero csv-derived countries is treated as a failed load and
    is NOT cached (see module comment above) — only a real, non-empty load
    is memoized.
    """
    global _KNOWN_COUNTRIES
    if _KNOWN_COUNTRIES is None:
        try:
            cities = open_meteo.load_cities()
            csv_countries = {
                (c.get("country") or "").strip().lower()
                for c in cities
                if (c.get("country") or "").strip()
            }
        except (OSError, csv.Error, KeyError):
            csv_countries = set()
        if not csv_countries:
            return set() | _US_COUNTRY_TOKENS
        _KNOWN_COUNTRIES = csv_countries | _US_COUNTRY_TOKENS
    return _KNOWN_COUNTRIES


# The per-country cap is a same-country diversity NUDGE. Only signals that are
# scoped to exactly one country AND emit a reliably country-parseable `where`
# ("City, Country" / "Country" / "City, State, Country") take a cap key. This is
# a fail-OPEN allowlist: any signal NOT listed here (global indices, ocean/ice/
# reef basins, cyclones, multi-country summaries like hot10 / simultaneous_records,
# dynamic synthesis_* compounds, ambiguous-`where` signals like severe_weather /
# usgs_earthquake / storm_surge / river_flood, and any FUTURE signal_kind) returns
# "" and is never capped. Fail-open (under-cap) is correct for a soft nudge; a
# denylist here fails UNSAFE (a missed non-country signal false-keys) and cannot
# enumerate the dynamic signal_kinds, which is why this is an allowlist.
_SINGLE_COUNTRY_SIGNAL_PREFIXES = (
    "monthly_", "country_", "open_meteo_archive_", "anomaly_", "absolute_extreme_",
)
_SINGLE_COUNTRY_SIGNAL_KINDS = frozenset({
    "calendar_record", "calendar_record_low", "record_streak",
    "precipitation_extreme", "wet_bulb_extreme",
    "air_quality_hazard", "dust_event",
    "fire", "fire_footprint",
    "drought",
})


def _candidate_country_key(candidate: "TriageCandidateBundle") -> str:
    """Normalize a candidate's country into one cap-bucket key.

    Gates to "" (never capped) unless ``bundle.signal_kind`` is in the
    fail-open allowlist (_SINGLE_COUNTRY_SIGNAL_KINDS / the stable dynamic
    prefixes in _SINGLE_COUNTRY_SIGNAL_PREFIXES) — see the allowlist's own
    docstring-adjacent comment for why this is an allowlist and not a
    denylist. Everything not listed (global indices, ocean/ice/reef basins,
    cyclones, multi-country summaries like hot10/simultaneous_records,
    dynamic synthesis_* compounds, ambiguous-`where` signals, and any future
    signal_kind) short-circuits to "" here, BEFORE the trusted bundle.country
    path and the where-fallback below (codex r5 P1 — this replaces the prior
    denylist, which missed hot10 and the dynamic synthesis_* kinds).

    ``global_disaster`` (GDACS) and ``global_flood`` (Copernicus EMS) are
    disaster AGGREGATES whose country field can legitimately list multiple
    countries for one event (e.g. copernicus_ems.py's
    ``_countries_from_payload`` joins names as "India, Bangladesh"). The
    where-fallback below only ever takes the LAST comma-segment, so a
    multi-country aggregate would be over-capped under an arbitrary single
    country. They are deliberately excluded from the allowlist — same
    geographically-ambiguous class as ``river_flood`` — and fail OPEN
    (codex r6 P1).

    Prefers ``bundle.country`` (documented as a 2-letter code — see
    src/two_bot/types.py) when set; otherwise falls back to the last
    comma-segment of ``bundle.where`` (e.g. "Phoenix, Arizona, United
    States" -> "United States"), or to the whole ``bundle.where`` when it
    has no comma at all (e.g. "Kazakhstan" -> "Kazakhstan"; see the bare
    `where` note below). The result is lowercased/stripped, and US aliases
    are collapsed into one bucket via the existing _US_COUNTRY_TOKENS set
    — because `country` rides 2-letter codes ("US") while `where` carries
    full names ("United States"), and those must never split one country
    into two cap buckets.

    Non-US codes and country-label aliases share the canonical registry bucket.
    Unknown country labels remain explicit labels, never guessed countries.

    ``bundle.country``, when set, is TRUSTED as-is — it's documented as a
    real country code, so it is never run through the known-country check
    below. Only the WHERE-fallback segment is validated: a consumer's
    `where` string can carry non-country shapes, so the final comma-segment
    must be checked against a known-country set before it's trusted as a cap
    key.

    A bare `where` with no comma at all (e.g. "Kazakhstan") is also tried as
    a WHERE-fallback candidate — country-level record bundles emit exactly
    this shape (bare country name as `where`, empty `bundle.country`; see
    e.g. src/two_bot/intern/temperature.py's build_country_record_bundle and
    the country_precip_event path in src/two_bot/intern/precipitation.py).
    It goes through the SAME known-country validation as the comma-segment
    case below, so a bare non-country `where` still fails the check and
    returns "".

    Returns "" when no country can be determined (empty bundle.country AND
    empty `where`), OR when the WHERE-fallback candidate (the last
    comma-segment, or the whole `where` when it has no comma) fails the
    known-country check — callers must treat an empty key as NEVER capped
    (unknown/non-country geography must not be suppressed).

    KNOWN RESIDUAL EDGE (documented, not fixed here): a US record whose
    `where` is "City, Georgia" — i.e. the US STATE "Georgia" with the
    country segment omitted entirely — will still key to "georgia" (the
    country), because Georgia-the-US-state collides with Georgia-the-
    country in the known-countries check and there is no country segment
    to prefer instead. This requires the country field to be empty on a
    US-Georgia record, which is rare in practice, and it fails toward a
    minor OVER-cap on a diversity nudge that ships disabled by default —
    an acceptable trade next to the alternative of trying to special-case
    every US-state/country name collision here.
    """
    bundle = getattr(candidate, "bundle", None)
    sk = getattr(bundle, "signal_kind", "") or ""
    if sk not in _SINGLE_COUNTRY_SIGNAL_KINDS and not sk.startswith(_SINGLE_COUNTRY_SIGNAL_PREFIXES):
        return ""
    country = (getattr(bundle, "country", "") or "").strip()
    from_where = False
    if not country:
        where = (getattr(bundle, "where", "") or "").strip()
        if "," in where:
            country = where.rsplit(",", 1)[-1].strip()
            from_where = True
        elif where:
            country = where  # bare `where`: validated against known-countries below
            from_where = True
    if not country:
        return ""
    key = country.lower().strip()
    if key in _US_COUNTRY_TOKENS:
        return "united states"
    if from_where and key not in _known_countries():
        return ""
    return country_key(key).lower()


def _pending_type_cap() -> int:
    """Read pending-queue per-type cap from env, falling back to default."""
    raw = os.environ.get("THEHEAT_PENDING_TYPE_CAP", "")
    try:
        v = int(raw) if raw else PENDING_TYPE_CAP_DEFAULT
        return max(v, 1)
    except (TypeError, ValueError):
        return PENDING_TYPE_CAP_DEFAULT


def _pending_ttl_days() -> int:
    """Read pending-queue TTL (in days) from env, falling back to default."""
    raw = os.environ.get("THEHEAT_PENDING_TTL_DAYS", "")
    try:
        v = int(raw) if raw else PENDING_TTL_DAYS_DEFAULT
        return max(v, 1)
    except (TypeError, ValueError):
        return PENDING_TTL_DAYS_DEFAULT


def _pending_ttl_days_slow() -> int:
    """TTL (in days) for slow continuous signals; env-tunable, default 21."""
    raw = os.environ.get("THEHEAT_PENDING_TTL_DAYS_SLOW", "")
    try:
        v = int(raw) if raw else PENDING_TTL_DAYS_SLOW_DEFAULT
        return max(v, 1)
    except (TypeError, ValueError):
        return PENDING_TTL_DAYS_SLOW_DEFAULT


def _pending_ttl_days_for(draft_type: str) -> int:
    """Per-type TTL: slow continuous signals (coral/DHW) get the longer window,
    every other type the default. Keyed on the draft's ``type`` field."""
    if draft_type in SLOW_PENDING_TYPES:
        return _pending_ttl_days_slow()
    return _pending_ttl_days()


def _pending_count_for_type(bot_state: Any, draft_type: str) -> int:
    """Count drafts with status='pending' and matching legacy_type."""
    drafts = bot_state.get("drafts", []) or []
    return sum(
        1
        for d in drafts
        if isinstance(d, dict)
        and d.get("status") == "pending"
        and d.get("type") == draft_type
    )


def apply_awc_expired_pending_sweep(bot_state: Any, *, now: datetime | None = None) -> int:
    """Retire intact, unattempted airport pairs after their source window ends.

    Validate at the retained capture first: an invalid or unavailable packet is
    not proof of natural expiry. No current source read or new review occurs.
    Keep all content/history and any publication uncertainty for the operator.
    """
    from src.data import awc_observed as awc
    from src.editorial.revisions import revoke_approval

    clock = now if now is not None else datetime.now(UTC)
    if not isinstance(clock, datetime) or clock.utcoffset() != timedelta(0):
        raise ValueError("Expiry requires an aware UTC clock")
    ledger = bot_state.get("publish_ledger", {})
    # A malformed ledger cannot demonstrate that this draft was never sent.
    if not isinstance(ledger, dict):
        return 0
    retired = 0
    for draft in _pending_cleanup_candidates(bot_state):
        if draft.get("type") not in (awc.KIND, "observed_metar_gust"):
            continue
        try:
            if (not isinstance(draft.get("id"), str) or not draft["id"]
                    or not isinstance(draft.get("event_id"), str) or not draft["event_id"]
                    or draft["event_id"] in ledger or draft["id"] in ledger
                    or any(key in draft for key in (
                        "publish_outcome", "autoship_attempted", "last_publish_attempt_at",
                        "tweet_id", "posted_at", "published_revision", "publication_observations",
                        "attempt_conflicts", "revision_conflicts",
                    ))):
                continue
            context = draft.get("review_context")
            two = context.get("two_bot") if isinstance(context, dict) else None
            bundle = two.get("bundle") if isinstance(two, dict) else None
            if not isinstance(bundle, dict):
                continue
            raw = bundle.get("raw_signal_dump")
            evidence = raw.get("evidence") if isinstance(raw, dict) else None
            if (not isinstance(evidence, dict) or bundle["event_id"] != draft["event_id"]
                    or bundle.get("signal_kind") != draft.get("type")):
                continue
            if not isinstance(evidence.get("retrieved_at"), str):
                continue
            captured = datetime.fromisoformat(evidence["retrieved_at"].replace("Z", "+00:00"))
            if captured.utcoffset() != timedelta(0) or captured > clock:
                continue
            qualified = awc.validate_bundle(bundle, now=captured)
            target = datetime.fromisoformat(qualified["points"][0]["valid_time"].replace("Z", "+00:00"))
            if clock - target <= awc.MAX_AGE:
                continue
            revoke_approval(draft)
            draft.update(status="rejected", rejected_reason="awc_source_window_elapsed",
                         rejected_at=clock.isoformat().replace("+00:00", "Z"))
            retired += 1
        except (KeyError, TypeError, ValueError, OverflowError, UnicodeError):
            # Preserve malformed/contradictory evidence; do not infer staleness.
            continue
    return retired


def _pending_cleanup_candidates(bot_state: Any) -> Iterator[dict]:
    from src.editorial.revisions import has_pending_delivery_evidence

    drafts = bot_state.get("drafts", [])
    if not isinstance(drafts, list):
        return

    for draft in drafts:
        if (isinstance(draft, dict) and draft.get("status") == "pending"
                and not has_pending_delivery_evidence(draft, bot_state)):
            yield draft


def apply_rainfall_expired_auto_pending_sweep(bot_state: Any, *, now: datetime | None = None) -> int:
    """Retire an intact, unsent automatic estimate after its source day expires."""
    from src.data import rainfall_observed as rain

    def expired(bundle: dict, draft: dict, clock: datetime) -> bool:
        created = rain._time(draft["created_at"])
        requested = rain._time(draft["auto_approve_requested_at"])
        authorized = rain._time(draft["approval_binding"]["authorized_at"])
        due = rain._time(draft["auto_approve_at"])
        end = rain._time(bundle["when"])
        if not (created <= requested <= authorized <= due <= clock
                and due - end <= rain.MAX_AGE < clock - end):
            return False
        # Reopen the saved source binding at its original review window.
        rain.validate_bundle(bundle, now=created)
        return not rain.legacy_point_day_hold(bundle, bot_state)

    return _sweep_expired_auto_pending(
        bot_state, rain.KIND, "rainfall_source_window_elapsed", rain.settings_hold() is None, expired, now=now,
    )


def apply_coastal_expired_auto_pending_sweep(bot_state: Any, *, now: datetime | None = None) -> int:
    """Retire an intact, unsent automatic gauge report after its sample window."""
    from src.data import coastal_observed as coast
    from src.editorial.approval import autoship_on_critic_pass_enabled

    def expired(bundle: dict, draft: dict, clock: datetime) -> bool:
        captured = coast._time(bundle["raw_signal_dump"]["evidence"]["retrieved_at"])
        created = coast._time(draft["created_at"])
        requested = coast._time(draft["auto_approve_requested_at"])
        authorized = coast._time(draft["approval_binding"]["authorized_at"])
        due = coast._time(draft["auto_approve_at"])
        target = coast._time(bundle["when"])
        if not (captured <= created <= requested <= authorized <= due <= clock
                and due - target <= coast.MAX_AGE < clock - target):
            return False
        coast.validate_bundle(bundle, now=captured)
        return not coast.legacy_station_day_hold(bundle, bot_state)

    return _sweep_expired_auto_pending(
        bot_state, coast.KIND, "coastal_source_window_elapsed",
        coast.enabled() and autoship_on_critic_pass_enabled(), expired, now=now,
    )


def _sweep_expired_auto_pending(
    bot_state: Any, kind: str, reason: str, enabled: bool,
    source_window_elapsed: Callable[[dict, dict, datetime], bool], *, now: datetime | None,
) -> int:
    from src.editorial.publication import automatic_publication_policy
    from src.editorial.revisions import approval_is_current, revoke_approval

    clock = now if now is not None else datetime.now(UTC)
    if not isinstance(clock, datetime) or clock.utcoffset() != timedelta(0):
        raise ValueError("Expiry requires an aware UTC clock")
    if not enabled or os.environ.get("THEHEAT_PRODUCTION_PAUSED") == "1":
        return 0
    active_policy = automatic_publication_policy(bot_state)
    if not active_policy["enabled"]:
        return 0
    ledger, posted = bot_state.get("publish_ledger", {}), bot_state.get("posted_events", [])
    drafts = bot_state.get("drafts", [])
    if not isinstance(ledger, dict) or not isinstance(posted, list) or not isinstance(drafts, list):
        return 0
    # Match the sender's trimmed identities, including references stored under
    # an alternate spelling of the same draft or event key.
    identities: Counter[str] = Counter()
    for row in drafts:
        if isinstance(row, dict):
            identities.update({key.strip() for key in (row.get("event_id"), row.get("id")) if isinstance(key, str)})
    delivery_ids = {key.strip() for keys in (ledger, posted) for key in keys if isinstance(key, str)}
    retired = 0
    for draft in _pending_cleanup_candidates(bot_state):
        if draft.get("type") != kind:
            continue
        try:
            event, draft_id = draft["event_id"], draft["id"]
            if not isinstance(event, str) or not event.strip() or not isinstance(draft_id, str) or not draft_id.strip():
                continue
            event_key, draft_key = event.strip(), draft_id.strip()
            if (identities[event_key] != 1 or identities[draft_key] != 1
                    or event_key in delivery_ids or draft_key in delivery_ids
                    or any(field in draft for field in (
                        "publish_intent_id", "publish_requested_at", "approved_at", "publish_outcome",
                        "autoship_attempted", "last_publish_attempt_at", "post_error", "tweet_id", "posted_at",
                        "published_revision", "publication_observations", "attempt_conflicts", "revision_conflicts",
                    ))):
                continue
            approval, policy = draft.get("approval_binding"), draft.get("approval_policy")
            if (not isinstance(approval, dict) or approval.get("mode") != "auto"
                    or "publish_intent_id" in approval or approval.get("publication_epoch") != active_policy["epoch"]
                    or draft.get("approval_mode") != "auto" or draft.get("autoship_on_critic_pass") is not True
                    or not isinstance(policy, dict) or policy.get("mode") != "armed_auto"
                    or policy.get("can_auto_approve") is not True
                    or not approval_is_current(draft, "auto", policy=approval.get("editorial_policy"))):
                continue
            bundle = draft["review_context"]["two_bot"]["bundle"]
            if (bundle["event_id"] != event or bundle["signal_kind"] != kind
                    or not source_window_elapsed(bundle, draft, clock)):
                continue
            revoke_approval(draft)
            draft.update(status="rejected", rejected_reason=reason,
                         rejected_at=clock.isoformat().replace("+00:00", "Z"))
            retired += 1
        except (KeyError, TypeError, ValueError, OverflowError, UnicodeError):
            continue
    return retired


def apply_pending_ttl_sweep(
    bot_state: Any,
    *,
    now: datetime | None = None,
) -> int:
    """Reject definitely unsent pending drafts older than the configured TTL.

    Old drafts become structurally stale — their underlying data has drifted,
    the queue stops reflecting current reality, and they crowd out fresh
    signals via the per-type cap. Auto-rejecting them keeps the queue
    actionable. Operator can re-approve from the rejected pile if a signal
    still applies.

    Mutates ``bot_state["drafts"]`` in place. Returns the count of drafts
    newly rejected this call.
    """
    now = now if now is not None else datetime.now(UTC)
    if now.utcoffset() is None:
        return 0
    clock = now.astimezone(UTC)
    now_iso = clock.isoformat().replace("+00:00", "Z")
    rejected_count = 0
    for d in _pending_cleanup_candidates(bot_state):
        created_at = d.get("created_at")
        if not isinstance(created_at, str) or not created_at:
            continue
        try:
            created = datetime.fromisoformat(created_at)
        except (ValueError, OverflowError):
            continue
        # Per-type TTL: slow continuous signals (coral/DHW) get a longer window
        # than fast point-in-time records, so the cutoff is computed per draft.
        ttl_days = _pending_ttl_days_for(d.get("type") or "")
        if created.utcoffset() is None or created >= clock - timedelta(days=ttl_days):
            continue
        d["status"] = "rejected"
        d["rejected_reason"] = f"staleness_ttl_{ttl_days}d"
        d["rejected_at"] = now_iso
        rejected_count += 1
    return rejected_count


# Forecast-tense signal types: the tweet's claim is anchored to a FUTURE
# date (Open-Meteo forecast paths). Once that date has fully elapsed,
# posting would misstate an already-passed forecast as current — the exact
# class the daily-plan grader has flagged since 2026-07-01 (Basrah/Doha)
# but could never reject (no gist write path from its environment).
# Observed-record types are deliberately NOT here: a GHCN record's
# tweet_date is an observation date and may legitimately age in review.
FORECAST_TENSE_TYPES = frozenset({"absolute_extreme", "wet_bulb_extreme"})
# absolute_extreme is forecast-tense ONLY on the forecast path: GHCN emits
# an OBSERVED absolute_extreme (data_source="ghcn") whose tweet_date is an
# observation date that may legitimately age in review. The provenance
# marker has ridden review_context facts since the type shipped (#195):
# {"label": "Data source", "value": "forecast" | "ghcn"}. Types here sweep
# only on a POSITIVE forecast marker; unknown provenance never sweeps
# (fail-safe — the created_at TTL sweep still bounds those drafts at 7d).
# wet_bulb_extreme has no observed variant, so it sweeps on type alone.
PROVENANCE_CHECKED_TYPES = frozenset({"absolute_extreme"})
FORECAST_ELAPSED_GRACE_DAYS_DEFAULT = 1


def _forecast_elapsed_grace_days() -> int:
    raw = os.environ.get("THEHEAT_FORECAST_ELAPSED_GRACE_DAYS", "")
    try:
        return max(0, int(raw)) if raw else FORECAST_ELAPSED_GRACE_DAYS_DEFAULT
    except ValueError:
        return FORECAST_ELAPSED_GRACE_DAYS_DEFAULT


def _draft_has_forecast_provenance(d: dict) -> bool:
    """True when the draft's review_context positively marks the forecast path."""
    ctx = d.get("review_context")
    facts = ctx.get("facts") if isinstance(ctx, dict) else None
    if not isinstance(facts, list):
        return False
    for fact in facts:
        if not isinstance(fact, dict):
            continue
        if str(fact.get("label", "")).strip().lower() == "data source":
            return str(fact.get("value", "")).strip().lower() == "forecast"
    return False


def apply_forecast_elapsed_sweep(
    bot_state: Any,
    *,
    now: datetime | None = None,
) -> int:
    """Reject pending forecast-tense drafts whose forecast date has elapsed.

    Sibling of apply_pending_ttl_sweep: that sweep keys on created_at (age);
    this one keys on tweet_date (the claim's anchor). Provenance-aware for
    types with an observed variant (see PROVENANCE_CHECKED_TYPES).
    Recoverable — the operator can re-approve from the rejected pile.
    Mutates in place; returns the count newly rejected.
    """
    now = now if now is not None else datetime.now(UTC)
    if now.utcoffset() is None:
        return 0
    clock = now.astimezone(UTC)
    grace = _forecast_elapsed_grace_days()
    cutoff = (clock - timedelta(days=grace)).date()
    now_iso = clock.isoformat().replace("+00:00", "Z")
    rejected = 0
    for d in _pending_cleanup_candidates(bot_state):
        dtype = str(d.get("type") or "")
        if dtype not in FORECAST_TENSE_TYPES:
            continue
        if dtype in PROVENANCE_CHECKED_TYPES and not _draft_has_forecast_provenance(d):
            continue
        tweet_date = d.get("tweet_date")
        if not isinstance(tweet_date, str) or not tweet_date:
            continue
        try:
            forecast_day = date.fromisoformat(tweet_date)
        except ValueError:
            continue
        if forecast_day.isoformat() != tweet_date or forecast_day >= cutoff:
            continue
        d["status"] = "rejected"
        d["rejected_reason"] = f"forecast_elapsed_{tweet_date}"
        d["rejected_at"] = now_iso
        rejected += 1
    return rejected


def projected_pending_cleanup(bot_state: Any, *, now: datetime) -> list[dict]:
    """Project the normal sweeps for admission without changing saved state."""
    # The sweeps only change top-level draft fields. They retain the actual
    # ledger and posted history for the shared delivery check.
    drafts = [dict(row) for row in bot_state.get("drafts", [])]
    shadow = {**bot_state, "drafts": drafts}
    for sweep in (apply_awc_expired_pending_sweep, apply_pending_ttl_sweep, apply_forecast_elapsed_sweep):
        try:
            sweep(shadow, now=now)
        except (ValueError, TypeError, OverflowError):
            continue
    return drafts


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _jtwc_cap_review(candidate: "TriageCandidateBundle", selected_at: str) -> dict | None:
    """Keep the advisory identity for a reviewed cap omission; never requeue it."""
    bundle = candidate.bundle
    if (candidate.observed_jtwc_warning is not True or candidate.source != "jtwc"
            or candidate.legacy_type != "cyclone_tier_crossing"
            or bundle.signal_kind != "cyclone_tier_crossing"):
        return None
    event = bundle.raw_signal_dump
    if not isinstance(event, dict) or event.get("source") != "jtwc":
        return None
    storm, advisory = event.get("storm_id"), event.get("advisory_number")
    if (not isinstance(storm, str) or not re.fullmatch(r"[0-9]{2}[ABPSW]", storm)
            or not isinstance(advisory, str) or not re.fullmatch(r"[0-9]{1,4}", advisory)):
        return None
    before, after, wind = (event.get(key) for key in ("from_category", "to_category", "wind_kt"))
    if (type(before) is not int or type(after) is not int or type(wind) is not int
            or not 1 <= before < after <= 5 or not 0 < wind <= 250
            or saffir_simpson_category(wind) != after):
        return None
    expected = event_key("jtwc", "tier", storm, advisory, f"cat{after}")
    if candidate.event_id != expected or bundle.event_id != expected or event.get("event_id") != expected:
        return None
    issued = event.get("issued_at")
    if not isinstance(issued, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", issued):
        return None
    try:
        issue_clock = datetime.fromisoformat(issued)
        if issue_clock > datetime.fromisoformat(selected_at):
            return None
    except (ValueError, TypeError):
        return None
    prefix = {"A": "io", "B": "io", "P": "sh", "S": "sh", "W": "wp"}[storm[-1]]
    # JTWC names Southern Hemisphere seasons for the year they end in.
    season = issue_clock.year + (prefix == "sh" and issue_clock.month >= 7)
    url = event.get("public_advisory_url")
    if url != f"https://www.metoc.navy.mil/jtwc/products/{prefix}{storm[:2]}{season % 100:02d}web.txt":
        return None
    return dict(advisory_number=advisory, issued_at=issued, from_category=before,
                to_category=after, wind_kt=wind, url=url)


def _record_triage_suppression(
    bot_state: Any,
    candidate: "TriageCandidateBundle",
    *,
    cap: int,
    global_cap: int,
    reason: str,
    retained_rows: list[dict] | None = None,
    selection_at: str | None = None,
) -> None:
    """Record a triage-cap suppression in the bot_state suppression ledger.

    Sets kill_stage="triage_cap". ``reason`` distinguishes which gate spilled
    the candidate ("per_category_cap" vs "pending_type_cap" vs
    "per_country_cap" vs "global_cap") so dashboard attribution can tell
    apart "more coral than we promote per cron" from "more total signals
    than MAX_DRAFTS_PER_CYCLE allows" from "too many drafts from one
    country this cycle". All pin the relevant numeric limit into the
    reasons string for at-a-glance triage.
    """
    ts = selection_at if selection_at is not None else _utc_now_iso()
    rand = secrets.token_hex(4)
    score = candidate.score
    score_total = int(getattr(score, "total", 0) or 0)
    category = getattr(getattr(candidate, "bundle", None), "signal_kind", None) or ""
    threshold = int(getattr(score, "threshold", 0) or 0)

    if reason == "context_comparison_fallback":
        reasons_field = [f"global_cap={global_cap}", "context_comparison_fallback"]
    elif reason in {"global_cap", "global_cap_reviewable"}:
        reasons_field = [f"global_cap={global_cap}"]
    elif reason == "pending_type_cap":
        reasons_field = [f"pending_type_cap={_pending_type_cap()}"]
    elif reason == "per_country_cap":
        reasons_field = [f"per_country_cap={_per_country_cap()}"]
    elif reason == "candidate_budget":
        # The operation already spent its THEHEAT_MAX_DRAFTS_PER_CYCLE attempts.
        reasons_field = [f"candidate_budget={global_cap}"]
    else:
        reasons_field = [f"per_category_cap={cap}"]

    row = {
        "id": f"supp_{ts}_{rand}",
        "ts": ts,
        "run_id": None,
        "source": candidate.source,
        "stage": "triage_cap",  # "triage_cap" — candidate ranked out by per-category or global cap
        "event_id": candidate.event_id or None,
        "category": category,
        "score_total": score_total,
        "threshold": threshold,
        "per_category_cap": cap,
        "reasons": reasons_field,
        "summary": getattr(getattr(candidate, "bundle", None), "where", None) or candidate.city or None,
    }
    if reason == "global_cap_reviewable":
        review = _jtwc_cap_review(candidate, ts)
        if review is not None:
            row["cyclone_cap_review"] = review
    # Shared with suppression.py's writers (codex r2 P2): the cap trim
    # replaces the list object, so unsynchronized appends can drop rows.
    if retained_rows is not None:
        retained_rows.append(row)
    else:
        with _SUPPRESSIONS_LOCK:
            suppressions = bot_state.setdefault("suppressions", [])
            suppressions.append(row)
            if len(suppressions) > MAX_SUPPRESSIONS:
                bot_state["suppressions"] = suppressions[-MAX_SUPPRESSIONS:]
    from src.orchestrator import funnel as _funnel

    _funnel.record_kill(bot_state, "triage_cap")


def _record_deferred_spills(
    bot_state: Any, spills: list[tuple["TriageCandidateBundle", str]], *,
    prior_tail_id: str | None, global_cap: int, selection_at: str,
) -> None:
    if not spills:
        return
    rows: list[dict] = []
    cap = _per_category_cap()
    for candidate, reason in spills:
        _record_triage_suppression(bot_state, candidate, cap=cap, global_cap=global_cap, reason=reason,
                                  retained_rows=rows, selection_at=selection_at)
    with _SUPPRESSIONS_LOCK:
        retained = bot_state.setdefault("suppressions", [])
        # Caps describe the selection even when the dispatch result settles
        # which candidates to record. Keep that order in the list and on
        # reload, where the saved state sorts by timestamp.
        # A missing anchor means the old prefix already aged out of the cap.
        index = next((i + 1 for i, row in enumerate(retained) if prior_tail_id and row.get("id") == prior_tail_id), 0)
        bot_state["suppressions"] = (retained[:index] + rows + retained[index:])[-MAX_SUPPRESSIONS:]


def select_survivors(
    bot_state: Any,
    queue: "list[TriageCandidateBundle]",
    *,
    global_cap: int = MAX_DRAFTS_PER_CYCLE,
    refill: bool = False,
    deferred_spills: list[tuple["TriageCandidateBundle", str]] | None = None,
) -> "list[TriageCandidateBundle]":
    """Rank, apply per-category cap, apply global cap. Returns survivors
    in writer-call order. Records spilled candidates as kill_stage=
    'triage_cap' on bot_state.

    Eligible event formats precede bare airport comparisons. Within each
    class the key remains (score.total DESC, created_at DESC).
    Tiebreaker on created_at is intentionally DESC (more recent wins).

    cooldown_exempt=True is a city-cooldown bypass, NOT a triage-cap bypass.
    Elite signals can lose to even more elite signals.

    ``refill=True`` (Phase C): return the FULL ranked list without applying the
    per-category / pending-type / global caps and without recording triage_cap.
    The drain's generate-and-select loop owns the stop condition and applies the
    caps SUCCESS-aware (codex must-fix #2 — caps spent on selection here would
    stop the loop reaching deeper after failed writer attempts).

    With ``deferred_spills`` the caller records the final cap decisions after
    a source recheck. The selected candidates and all cap tests are identical.
    """
    if not queue:
        return []

    score_ranked = sorted(
        queue,
        key=lambda c: (
            int(getattr(c.score, "total", 0) or 0),
            c.created_at,  # ISO-8601 string sorts lexicographically = chronologically
        ),
        reverse=True,
    )
    # A format preference, not a recalibration of scientific/newsworthiness
    # scores. Stable partition preserves score/time order and exact ties.
    ranked = sorted(score_ranked, key=is_context_comparison)

    if refill:
        return ranked

    cap = _per_category_cap()
    pending_cap = _pending_type_cap()
    country_cap = _per_country_cap()
    by_category: dict[str, int] = {}
    # Cache per-type pending counts so we don't re-scan bot_state.drafts
    # for every candidate. Incremented for each survivor we admit so the
    # next candidate of the same type sees the post-admit count.
    pending_counts: dict[str, int] = {}
    by_country: dict[str, int] = {}
    survivors: list["TriageCandidateBundle"] = []
    # (candidate, reason) — reason is "per_category_cap", "pending_type_cap",
    # "per_country_cap", or "global_cap".
    spilled: list[tuple["TriageCandidateBundle", str]] = []

    for i, candidate in enumerate(ranked):
        category = getattr(getattr(candidate, "bundle", None), "signal_kind", "") or ""
        used = by_category.get(category, 0)
        if used >= cap:
            spilled.append((candidate, "per_category_cap"))
            continue
        # Pending-queue diversity gate: if the pending queue already holds
        # `pending_cap` drafts of this `legacy_type`, refuse to promote
        # another one. The candidate gets logged as `pending_type_cap` so
        # the dashboard can attribute the kill to queue concentration vs
        # cycle-cap vs global-cap.
        draft_type = getattr(candidate, "legacy_type", "") or ""
        if draft_type:
            if draft_type not in pending_counts:
                pending_counts[draft_type] = _pending_count_for_type(
                    bot_state, draft_type
                )
            if pending_counts[draft_type] >= pending_cap:
                spilled.append((candidate, "pending_type_cap"))
                continue
        # Geographic-spread cap (row 14 PR-B, flag-gated — default 0 =
        # disabled). country_cap == 0 short-circuits the whole check so the
        # default-off path never even computes a country key — the guard
        # is the `if country_cap > 0:` below, which _candidate_country_key()
        # is called INSIDE, not before. An empty country key is NEVER capped
        # (unknown geography must not be suppressed) — see
        # _candidate_country_key()'s docstring.
        if country_cap > 0:
            country = _candidate_country_key(candidate)
            if country:
                used_country = by_country.get(country, 0)
                if used_country >= country_cap:
                    spilled.append((candidate, "per_country_cap"))
                    continue
        else:
            country = ""
        if len(survivors) >= global_cap:
            # Global cap already hit — all remaining spill via the global gate.
            # Only the walked old-top comparison can prove displacement at
            # cap one: it passed every individual gate above and an event won.
            # Unexamined tail rows or larger-cap cases keep the generic reason.
            displaced = (global_cap == 1 and len(survivors) == 1
                         and candidate is score_ranked[0] and is_context_comparison(candidate)
                         and not is_context_comparison(survivors[0]))
            for offset, remaining in enumerate(ranked[i:]):
                reason = "global_cap"
                if offset == 0 and displaced:
                    reason = "context_comparison_fallback"
                elif offset == 0 and global_cap == 1:
                    # Only the row we actually walked cleared individual caps.
                    reason = "global_cap_reviewable"
                spilled.append((remaining, reason))
            break
        survivors.append(candidate)
        by_category[category] = used + 1
        if draft_type:
            # Account for the just-admitted survivor so consecutive same-type
            # candidates see the bumped count.
            pending_counts[draft_type] = pending_counts.get(draft_type, 0) + 1
        if country_cap > 0 and country:
            by_country[country] = by_country.get(country, 0) + 1

    if deferred_spills is not None:
        deferred_spills.extend(spilled)
    else:
        for candidate, reason in spilled:
            _record_triage_suppression(
                bot_state,
                candidate,
                cap=cap,
                global_cap=global_cap,
                reason=reason,
            )

    return survivors
