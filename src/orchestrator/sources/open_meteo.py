"""Source runner for Open-Meteo and GHCN extreme signals."""

from __future__ import annotations

from copy import deepcopy
from collections.abc import Callable
from dataclasses import dataclass, replace
from contextlib import contextmanager
import threading

from src.storage.scientific_supply import ScientificSupplySession, SupplyError, detached_json, require

# ruff: noqa: F403,F405

from src.orchestrator.common import *
from src.orchestrator.signal_partition import is_us_location, partition_us_world
from src.data import open_meteo, places
from src.orchestrator import staging, world_cache
from src.orchestrator.staging import authority_current, defer_or_run
from src.orchestrator.caps import select_individual_station_bundles
from src.data.world_thresholds import CityThresholds, compute_city_thresholds, evaluate_city
from src.data.openmeteo_budget import OpenMeteoBudget, OpenMeteoSaturated
from src.two_bot.call_inventory import current_cancel_token


WORLD_WARM_BUDGET = 8
WORLD_CACHE_TTL_DAYS = 30
WORLD_LEADERBOARD_RESERVE = 120
WORLD_WARM_SECONDS = 90
WORLD_CONSOLIDATE_RESERVE_SECONDS = 5


class _WarmDeferred(OpenMeteoSaturated):
    """A local pacing or elapsed limit, rather than a provider refusal."""


class _ForecastRetryDeferred(Exception):
    """The current batch cannot retry inside the remaining quota window."""


def _records_cluster_enabled() -> bool:
    """Heat records-cluster class (#414). Default OFF — when off, the prepass is
    skipped and the same-day path is byte-identical to today."""
    return os.environ.get("THEHEAT_RECORDS_CLUSTER_ENABLED", "") == "1"


def _cluster_member_row(
    ev: RecordEvent | AllTimeRecord | MonthlyRecord, tier: str, date_iso: str
) -> dict:
    """One heat-record station row for #414 clustering, tagged with its tier."""
    return {
        "city": ev.city,
        "country": ev.country,
        "lat": ev.lat,
        "lon": ev.lon,
        "tier": tier,
        "event_id": ev.event_id,
        "temp_c": ev.new_temp_c,
        "old_record_c": ev.old_record_c,
        "old_record_year": ev.old_record_year,
        "margin_c": round(ev.new_temp_c - ev.old_record_c, 1),
        "signal_date": date_iso,
        "evidence": deepcopy(ev.evidence),
    }


def _records_cluster_member(
    bundle: open_meteo.ExtremeSignalBundle, date_iso: str
) -> dict | None:
    """The strongest-tier heat record for one city bundle, for #414 clustering.

    Tier priority all-time > monthly > daily mirrors the individual-draft cascade.
    This is what makes the class GLOBAL: world cities (evaluate_city) emit only
    monthly / all-time highs — never a calendar_date_high — so they enter the
    cluster through those tiers. Returns None when the bundle has no high record
    with usable coordinates.

    Every member carries three cross-cutting fields:
      - ``place_key`` — a TIER-AGNOSTIC station/location identity (the GHCN station
        id; empty for world cities, which fall back to city+coords in the signature).
        The cluster dedup signature keys on this, so a member upgrading monthly ->
        all-time between same-day runs does not re-hash and re-fire the same event.
      - ``cal_event_id`` — the id of THIS city's individual DAILY draft whenever the
        bundle has a calendar_date_high, regardless of the member's own tier. A fired
        cluster suppresses that daily draft, so no cluster member ever ALSO posts its
        weakest (daily) record individually; all-time/monthly members still keep
        their bigger individual draft (the double-coverage default).
      - ``observed`` — True for GHCN (an observed reading), False for Open-Meteo (a
        forecast "on pace" record); lets the writer be tense-honest.

    There is deliberately NO monthly "old record set this year" guard here. That
    guard is an individual-tweet nicety, but world monthly records legitimately
    carry ``old_record_year == the current year`` (the archive may include accepted
    reanalysis samples earlier this year), so guarding here would silently drop world monthly
    members and make the class US-only — the exact failure the tier rework fixes.
    """
    from src.data.temperature_evidence import finite
    from src.editorial.records_cluster import _coords
    from src.two_bot.evidence_contract import audit_story_bundle
    from src.two_bot.intern import (
        build_all_time_record_bundle, build_monthly_high_bundle, build_record_bundle,
    )

    # A run date is not a missing station/forecast valid date. Validate each
    # prospective member before it reaches the spatial detector or any count.
    if type(bundle.signal_date) is not date or bundle.signal_date.isoformat() != date_iso:
        return None
    observed = bool(bundle.station_id)
    ch = bundle.calendar_date_high
    cal_id = (
        ch.event_id
        if (isinstance(ch, RecordEvent) and ch.lat is not None and ch.lon is not None)
        else None
    )
    at = bundle.all_time_high
    mh = bundle.monthly_high
    ev: RecordEvent | AllTimeRecord | MonthlyRecord
    if isinstance(at, AllTimeRecord) and at.lat is not None and at.lon is not None:
        ev, tier = at, "all_time"
    elif isinstance(mh, MonthlyRecord) and mh.lat is not None and mh.lon is not None:
        ev, tier = mh, "monthly"
    elif isinstance(ch, RecordEvent) and ch.lat is not None and ch.lon is not None:
        ev, tier = ch, "daily"
    else:
        return None
    try:
        if (ev.kind != "high" or ev.signal_date != bundle.signal_date
            or ev.city != bundle.city or ev.country != bundle.country
            or not finite(ev.new_temp_c) or not finite(ev.old_record_c)
            or ev.new_temp_c <= ev.old_record_c
            or _coords({"lat": ev.lat, "lon": ev.lon}) is None):
            return None
        if observed:
            evidence = ev.evidence
            baseline = evidence.get("baseline") or {}
            if not ghcn.record_comparison_qualified(
                baseline, bundle.station_id, date_iso, "temperature_2m_max",
            ):
                return None
            reading = evidence.get("variables", {}).get("TMAX", {})
            scope = baseline["variables"]["temperature_2m_max"]
            if (evidence.get("evidence_type") != "observed"
                or evidence.get("source_product") != ghcn.GHCN_SOURCE_PRODUCT
                or evidence.get("station_id") != bundle.station_id
                or evidence.get("valid_date") != date_iso or evidence.get("unit") != "C"
                or reading.get("value_c") != ev.new_temp_c
                or not isinstance(reading.get("qflag"), str) or reading["qflag"].strip()
                or reading.get("source_payload_sha256") != baseline["source_payload_sha256"]
                or scope.get("years_with_samples", 0) < ghcn.MIN_ARCHIVE_YEARS
                or scope.get("verified_source_cutoff") != (bundle.signal_date - timedelta(days=1)).isoformat()):
                return None
            period = "calendar" if tier == "daily" else tier
            prior_day = scope["record_dates"][period]
            prior_value = scope["record_values_c"][period]
            if tier != "all_time":
                period_key = date_iso[5:7] if tier == "monthly" else date_iso[5:]
                prior_day, prior_value = prior_day[period_key], prior_value[period_key]
                if scope[f"{period}_years"].get(period_key, 0) < ghcn.MIN_ARCHIVE_YEARS:
                    return None
            if isinstance(ev, MonthlyRecord) and ev.month != bundle.signal_date.month:
                return None
            prior_date = date.fromisoformat(prior_day)
            if (not finite(prior_value) or ev.old_record_c != prior_value
                or ev.old_record_year != prior_date.year or prior_date >= bundle.signal_date
                or ev.new_temp_c <= prior_value + ghcn.RECORD_MARGIN_C
                or (tier == "monthly" and prior_date.month != bundle.signal_date.month)
                or (tier == "daily" and prior_date.strftime("%m-%d") != date_iso[5:])):
                return None
        source_name = "ghcn" if observed else "open_meteo"
        if isinstance(ev, AllTimeRecord):
            story = build_all_time_record_bundle(ev, source=source_name)
        elif isinstance(ev, MonthlyRecord):
            story = build_monthly_high_bundle(ev, source=source_name)
        else:
            story = build_record_bundle(ev, source=source_name)
        if not audit_story_bundle(story).prompt_ready:
            return None
        member = _cluster_member_row(ev, tier, date_iso)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return None
    member["place_key"] = bundle.station_id or places.event_location_key(bundle.city, bundle.country, member["lat"], member["lon"])
    member["observed"] = observed
    if cal_id is not None:
        member["cal_event_id"] = cal_id
    return member


def _fetch_city_archive(city: dict, *, reserve_attempt: Callable[[int], None], attempts: int,
                        deadline_at: float) -> dict | None:
    # Warming can precede a city's first forecast. This is a query bound only;
    # provider response dates define coverage and never become an observed date.
    valid_date = date.fromisoformat(city["_archive_valid_date"]) if city.get("_archive_valid_date") else date.today()
    return open_meteo.fetch_archive_daily(city["lat"], city["lon"], valid_date,
                                         reserve_attempt=reserve_attempt, attempts=attempts,
                                         deadline_at=deadline_at, clock=staging.now)


def _run_world_cached_half(world_cities: list[dict], metrics_out: dict, bot_state=None):
    """Cached-threshold world half, mirroring the GHCN/US model.

    Three phases under one shared ``OpenMeteoBudget`` (paced under Open-Meteo's
    600/min weight limit, with a reserve held back for the Hot 10 leaderboard),
    over a snapshot of the PRE-warm cache:

    1. **EVAL** (forecast endpoint, weight-cheap) — for every already-cached city,
       fetch a batched forecast and collect ``(city, forecast)`` only. No cache
       mutation, no signal evaluation. Gated on ``not eval_saturated`` ONLY.
    2. **WARM** (archive endpoint, request-count-limited) — refresh the
       ~``WORLD_WARM_BUDGET`` stalest/missing cities by pulling each 30-yr archive
       and recomputing thresholds into the cache. Gated on ``not warm_saturated``
       ONLY. Decoupling the two flags is what stops archive saturation from
       starving forecast evaluation (the original world-half bug).
    3. **CONSOLIDATE** (no network) — re-evaluate every pending city against the
       FRESHEST thresholds (warm-fresh if warmed this run, else the pre-existing
       cached entry), finalize ``om_bundles``/``all_readings``. A fresh archive can refute a
       stale-cache comparison; forecast activity never changes historical fields.

    A previously-missing city is warmed but not evaluated until the next run
    (bounded, intentional 1-run lag); a previously-cached city warmed this run is
    re-evaluated against its fresh archive in CONSOLIDATE (no lag). Populates
    ``metrics_out`` (incl. ``cached_count``/``coverage_ratio``/``warm_failures``/
    ``eval_saturated``/``warm_saturated``/``saturated`` and a classified
    ``status``) and returns ``(om_bundles, om_country)``.
    """
    today = date.today()
    iso = today.isoformat()
    cache = world_cache.migrate_cache(world_cache.read_cache())
    # True pre-warm entry count, on the SAME basis as the post-run cached_count below
    # (non-_meta keys). Do NOT trust _meta.cached_count: write_cache merges a fresh
    # remote read, so a prior run's _meta can lag the persisted entry set and mis-key
    # the steady-state-vs-bootstrap decision in classify_world_status.
    active_keys = {world_cache.world_key(c["city"], c["country"], c["lat"], c["lon"]) for c in world_cities}
    prev_cached = len(active_keys & set(cache))
    budget = OpenMeteoBudget(
        per_minute=600, per_hour=5000, per_day=10000,
        reserve=WORLD_LEADERBOARD_RESERVE, clock=staging.now, sleep=time.sleep,
    )
    eval_saturated = False
    warm_saturated = False
    warm_attempted = 0
    warm_failures = 0
    warm_attempt_reservations = 0
    warm_reserved_weight = 0
    warm_deferral = None
    warm_provider_saturated = False
    forecast_attempted = 0
    forecast_failures = 0

    # Snapshot eval targets + the stale set off the PRE-mutation cache. ``cached_cities``
    # is stable because EVAL never adds cache entries (only WARM does); ``stale`` must be
    # selected before warming. Forecast activity does not advance archive freshness.
    cached_cities, uncached_cities = [], []
    for city in world_cities:
        key = world_cache.world_key(city.get("city"), city.get("country"), city.get("lat"), city.get("lon"))
        if key in cache:
            cached_cities.append(city)
        else:
            uncached_cities.append(city)
    stale = world_cache.select_stale_cities(
        cache, world_cities, ttl_days=WORLD_CACHE_TTL_DAYS, budget=WORLD_WARM_BUDGET,
        today=iso, urgent_order=open_meteo.URGENT_WORLD_HEAT_CITIES,
    )

    # PHASE 1 — EVAL (forecast endpoint): fetch + collect ONLY. No cache mutation and no
    # signal evaluation here; records/anomalies/abs-extreme are detected in CONSOLIDATE
    # against post-warm thresholds. Gated on ``not eval_saturated`` ONLY, so archive
    # saturation in WARM can never starve forecast evaluation (the original defect).
    pending: list[tuple[dict, dict]] = []
    i = 0
    while i < len(cached_cities) and not eval_saturated:
        size = budget.forecast_batch_size(len(cached_cities) - i)
        if size <= 0:
            try:
                budget.wait_until_can_spend(1)
            except OpenMeteoSaturated:
                eval_saturated = True
                break
            continue
        batch = cached_cities[i:i + size]

        def reserve_forecast_attempt() -> None:
            # The first attempt fits the batch size selected above. A retry
            # can use remaining capacity, but cannot hold up the next batch.
            if not budget.can_spend(size):
                raise _ForecastRetryDeferred
            budget.spend(size)

        try:
            forecasts = open_meteo.fetch_forecasts_batch(batch, on_attempt=reserve_forecast_attempt)
        except _ForecastRetryDeferred:
            forecasts = {}
        except OpenMeteoSaturated:
            eval_saturated = True
            break
        for c in batch:
            forecast_attempted += 1
            fc = forecasts.get(world_cache.world_key(c["city"], c["country"], c["lat"], c["lon"]))
            if not fc or (fc.get("max_c") is None and fc.get("min_c") is None):
                forecast_failures += 1
                continue
            pending.append((c, fc))    # forecast carried into CONSOLIDATE (single carrier)
        i += size

    # Refresh candidates before routine warming, within the same existing cap.
    # A current forecast may nominate a source read but cannot alter the baseline.
    from src.data.world_thresholds import potential_record_variables, record_comparison_qualification
    refresh, seen_warm = [], set()
    for city, forecast in pending:
        key = world_cache.world_key(city["city"], city["country"], city["lat"], city["lon"])
        baseline = cache[key]["baseline"]
        if any(not record_comparison_qualification(baseline, date.fromisoformat(forecast["valid_date"]), var)[0]
               for var in potential_record_variables(forecast, cache[key])):
            refresh.append({**city, "_archive_valid_date": forecast["valid_date"]})
            seen_warm.add(key)
    metrics_out["record_refresh_candidates"] = len(refresh)
    bootstrap_after_first = bool(refresh and uncached_cities and WORLD_WARM_BUDGET > 1)
    if uncached_cities and WORLD_WARM_BUDGET > 1:
        # Keep the first record refresh. Reserve the next attempt for a missing
        # city so saturation cannot repeatedly spend the whole budget on cached cities.
        bootstrap, = world_cache.select_stale_cities(
            cache, uncached_cities, ttl_days=WORLD_CACHE_TTL_DAYS, budget=1,
            today=iso, urgent_order=open_meteo.URGENT_WORLD_HEAT_CITIES,
        )
        first_available = min(1, len(refresh))
        refresh.insert(first_available, bootstrap)
        seen_warm.add(world_cache.world_key(bootstrap["city"], bootstrap["country"], bootstrap["lat"], bootstrap["lon"]))
    stale = (refresh + [city for city in stale if world_cache.world_key(city["city"], city["country"], city["lat"], city["lon"]) not in seen_warm])[:WORLD_WARM_BUDGET]
    withheld = []

    # PHASE 2 — WARM (archive endpoint): refresh climatology for the stale/missing set.
    # Gated on ``not warm_saturated`` ONLY; CONSOLIDATE uses each complete fresh snapshot.

    warm_deadline = staging.now() + WORLD_WARM_SECONDS
    token = current_cancel_token()
    if token is not None and token.deadline is not None:
        warm_deadline = min(warm_deadline, token.deadline - WORLD_CONSOLIDATE_RESERVE_SECONDS)

    for index, c in enumerate(stale):
        city_attempts = 0

        def reserve_archive_attempt(weight: int) -> None:
            nonlocal city_attempts, warm_attempted, warm_attempt_reservations, warm_reserved_weight
            try:
                delay = budget.next_available_delay(weight)
            except OpenMeteoSaturated as exc:
                raise _WarmDeferred("quota") from exc
            if city_attempts and delay:
                raise _WarmDeferred("retry_pacing")
            if staging.now() + delay + open_meteo.ARCHIVE_REQUEST_TIMEOUT > warm_deadline:
                raise _WarmDeferred("elapsed")
            if delay:
                time.sleep(delay)
            if staging.now() + open_meteo.ARCHIVE_REQUEST_TIMEOUT > warm_deadline:
                raise _WarmDeferred("elapsed")
            if not budget.can_spend(weight):
                raise _WarmDeferred("quota")
            budget.spend(weight)
            if not city_attempts:
                warm_attempted += 1
            city_attempts += 1
            warm_attempt_reservations += 1
            warm_reserved_weight += weight

        try:
            # Give the uncached city the next available slot even if the first
            # record refresh hits a transient error.
            archive = _fetch_city_archive(c, reserve_attempt=reserve_archive_attempt,
                                          attempts=1 if index == 0 and bootstrap_after_first else 3,
                                          deadline_at=warm_deadline)
        except (_WarmDeferred, open_meteo.ArchiveRequestDeadline) as exc:
            warm_deferral = str(exc) if isinstance(exc, _WarmDeferred) else "request_deadline"
            warm_saturated = True
            if city_attempts:
                warm_failures += 1
            break
        except OpenMeteoSaturated:
            warm_provider_saturated = True
            warm_saturated = True
            break
        if not archive or not archive.get("time"):
            warm_failures += 1
            continue
        wk = world_cache.world_key(c["city"], c["country"], c["lat"], c["lon"])
        fresh = compute_city_thresholds(c["city"], archive, as_of=iso, country=c["country"], lat=c["lat"], lon=c["lon"]).to_dict()
        from src.data.world_temperature_history import record_baseline_revision
        record_baseline_revision(bot_state, wk, cache.get(wk), fresh)
        cache[wk] = fresh

    # PHASE 3 — CONSOLIDATE (no network): evaluate every pending city against the FRESHEST
    # available thresholds (warm-fresh if warmed this run, else the pre-existing cached
    # entry). Finalizing after WARM lets a fresh archive refute a stale-cache comparison
    # before it is emitted. Forecast values never enter the archive snapshot.
    all_readings = []
    om_bundles = []
    for c, fc in pending:
        name = c["city"]
        wk = world_cache.world_key(c["city"], c["country"], c["lat"], c["lon"])
        cur = cache.get(wk)
        if cur is None:                # defensive; eval-snapshot cities are always cached
            continue
        cached_t = CityThresholds.from_dict(cur)
        bundle = evaluate_city(
            name, c["country"], fc, cached_t,
            lat=float(c["lat"]), lon=float(c["lon"]),
        )
        for variable in potential_record_variables(fc, cur):
            eligible, reason = record_comparison_qualification(cur["baseline"], bundle.signal_date, variable)
            if not eligible:
                withheld.append({"sampling_key": wk, "city": name, "valid_date": fc["valid_date"], "variable": variable, "reason": reason, "archive_cutoff": cur["baseline"]["variables"][variable].get("cutoff")})
        abs_ev = open_meteo.detect_absolute_extreme(
            float(c["lat"]), float(c["lon"]), fc.get("max_c"), fc.get("min_c"),
            name, c["country"], signal_date=bundle.signal_date,
        )
        if abs_ev is not None:
            bundle.absolute_extreme = abs_ev
            open_meteo.attach_evidence(bundle, bundle.evidence)
        all_readings.append(bundle)    # ALWAYS append: country aggregation needs every reading
        if any([
            bundle.all_time_high, bundle.all_time_low, bundle.monthly_high,
            bundle.monthly_low, bundle.anomaly_hot, bundle.anomaly_cold,
            bundle.absolute_extreme, bundle.wet_bulb_extreme,
        ]):
            om_bundles.append(bundle)
    eligibility: dict[str, int] = {}
    for c in world_cities:
        co = places.country_key(c.get("country", ""))
        if co:
            eligibility[co] = eligibility.get(co, 0) + 1
    om_country = open_meteo.detect_country_records(
        all_readings, country_eligibility=eligibility,
    )

    cached_count = len(active_keys & set(cache))
    evaluated_ok = forecast_attempted - forecast_failures
    coverage_ratio = round(evaluated_ok / len(world_cities), 3) if world_cities else 1.0
    cache["_meta"].update({"cached_count": cached_count, "as_of": iso})
    # Serial: written now, exactly as before. A deadline-bearing staged worker
    # never PATCHes the Gist itself: the main thread writes this snapshot only
    # after promoting the worker, and an expired worker's write is dropped.
    defer_or_run("world_threshold_cache", world_cache.write_cache, cache)

    metrics_out.update({
        "record_comparisons_withheld": len(withheld), "withheld_record_candidates": withheld,
        "world_total": len(world_cities), "cached_count": cached_count,
        "identity_quarantined": cache["_meta"].get("quarantined_count", 0),
        "forecast_attempted": forecast_attempted, "forecast_failures": forecast_failures,
        "warm_attempted": warm_attempted, "warm_failures": warm_failures,
        "warm_attempt_reservations": warm_attempt_reservations, "warm_reserved_weight": warm_reserved_weight,
        "warm_deferral": warm_deferral, "warm_provider_saturated": warm_provider_saturated,
        "coverage_ratio": coverage_ratio,
        "eval_saturated": eval_saturated,
        "warm_saturated": warm_saturated,
        "saturated": eval_saturated or warm_saturated,   # backward-compatible OR
    })
    metrics_out["status"] = world_cache.classify_world_status(metrics_out, prev_cached_count=prev_cached)
    if withheld or (metrics_out["identity_quarantined"] and cached_count < len(active_keys)):
        metrics_out["status"] = "degraded"
    return om_bundles, om_country


def _scientific_prepass(bot_state: BotState, bundles: list, *, cap_individuals: bool = True):
    """Shared real qualification/clustering/cap path; no enqueue or health writes."""
    # Heat records-cluster (#414) PREPASS — must run BEFORE the per-bundle loop,
    # because that loop enqueues individual record drafts inline and a fired
    # cluster supersedes the constituent *daily* ones. Collect ONE member per
    # bundle at its strongest high tier (all-time > monthly > daily),
    # INDEPENDENTLY of the cascade winner. The class fires on record
    # SIGNIFICANCE (all-time/monthly), not a raw daily count — which is also
    # what makes it global: world cities enter only via monthly/all-time.
    # Flag OFF ⇒ empty sets, zero behavior change.
    records_cluster_suppressed_ids: set[str] = set()
    records_cluster_fired_dates: set[str] = set()
    records_cluster_candidates: list[tuple] = []
    preview_clusters: list[dict] = []
    if _records_cluster_enabled():
        from collections import defaultdict as _defaultdict

        from src.editorial.records_cluster import (
            cluster_record_stations,
            cluster_signature,
            cluster_tier_counts,
            is_significant_cluster,
            name_cluster,
        )
        from src.two_bot.intern import build_heat_records_cluster_bundle

        _rows_by_date: dict[str, list[dict]] = _defaultdict(list)
        for _b in bundles:
            _d = _b.signal_date.isoformat() if type(_b.signal_date) is date else ""
            _member = _records_cluster_member(_b, _d)
            if _member is not None:
                _rows_by_date[_d].append(_member)
        for _date_iso, _rows in _rows_by_date.items():
            for _cluster in cluster_record_stations(_rows):
                _tier_counts = cluster_tier_counts(_cluster)
                # Significance gate: a daily-only spatial burst is weather, not a
                # story. Only all-time/monthly weight fires the class — daily-
                # noise-proof, and world-tier-safe.
                if not is_significant_cluster(_tier_counts):
                    continue
                _cname = name_cluster(_cluster)
                _rc_event_id = (
                    f"heat_records_cluster_{_date_iso}_{cluster_signature(_cluster)}"
                )
                if _rc_event_id in bot_state.get("heat_records_cluster_fired", {}):
                    continue
                if state.is_duplicate(bot_state, _rc_event_id):
                    continue
                _rc_score = score_heat_records_cluster(
                    all_time_count=_tier_counts["all_time"],
                    monthly_count=_tier_counts["monthly"],
                    daily_count=_tier_counts["daily"],
                    country_count=_cname.country_count,
                    region_name=_cname.region_name,
                )
                if not _should_draft(_rc_score, _rc_event_id):
                    continue
                # Fires: supersede the flat lane for this date and suppress ONLY
                # the constituent *daily* drafts. All-time/monthly members keep
                # their bigger individual draft (double-coverage default — a
                # taste call surfaced to Andrew).
                _rc_bundle = build_heat_records_cluster_bundle(
                    _cluster, _cname, event_id=_rc_event_id, when=_date_iso,
                )
                from src.data.temperature_evidence import temperature_aggregate_failures
                if not temperature_aggregate_failures(_rc_bundle):
                    records_cluster_fired_dates.add(_date_iso)
                    records_cluster_suppressed_ids.update(
                        _r["cal_event_id"] for _r in _cluster if _r.get("cal_event_id")
                    )
                records_cluster_candidates.append(
                    (_rc_bundle, _rc_score, _rc_event_id, _cname, _tier_counts, _date_iso)
                )
                preview_clusters.append({
                    "event_id": _rc_event_id, "date": _date_iso, "significant": True,
                    "members": [{"station_id": row["place_key"],
                                 "evidence_revision": row["evidence"].get("revision_id")}
                                for row in _cluster],
                    "aggregate_hold_codes": temperature_aggregate_failures(_rc_bundle),
                })

    # Publication diversity must not remove the stations needed to detect
    # a regional event. Keep the historical individual cap here, after the
    # complete scientific supply has reached the cluster prepass.
    individual_bundles = select_individual_station_bundles(bundles) if cap_individuals else list(bundles)
    return (records_cluster_suppressed_ids, records_cluster_fired_dates,
            records_cluster_candidates, individual_bundles, preview_clusters)


_REPLAY_LOCK = threading.Lock()


@contextmanager
def _isolated_replay(session: ScientificSupplySession):
    session.validate(mode="replay")
    require(threading.current_thread() is threading.main_thread()
            and threading.active_count() == 1, "isolated_replay_process_required")
    require(_REPLAY_LOCK.acquire(blocking=False), "replay_already_active")
    try:
        yield
    finally:
        _REPLAY_LOCK.release()


def _bundle_keys(bundles):
    return [{"station_id": bundle.station_id,
             "signal_date": bundle.signal_date.isoformat() if bundle.signal_date is not None else None,
             "evidence_revision": bundle.evidence.get("revision_id")} for bundle in bundles]


def replay_retained_ghcn_supply(session: ScientificSupplySession, snapshot: dict, *, routing_mode="ghcn") -> dict:
    """Archival preview only. Never enters live runner loops or finalization."""
    require(type(session) is ScientificSupplySession, "explicit_supply_session_required")
    with _isolated_replay(session):
        result = {"schema_version": 1, "mode": "retained_replay", "supply_run_id": session.supply_run_id,
                  "source_acquisition": "not_attempted", "world_supply": "not_replayed",
                  "routing_mode": routing_mode, "publication_eligible": False}
        try:
            require(routing_mode in {"ghcn", "both"}, "invalid_replay_routing")
            require(type(snapshot) is dict and not {"_triage_queue", "_funnel_sink"}.intersection(snapshot),
                    "invalid_replay_snapshot")
            detached = detached_json(snapshot)
            initial_suppressions = len(detached.get("suppressions", []))
            receipt, bundles, countries, envelope = session.read()
            retained_keys = _bundle_keys(bundles)
            if routing_mode == "both":
                bundles, countries = partition_us_world(bundles, countries, [], [])
            # Scope both legacy and ContextVar suppression references to the copy.
            with _suppression_context(detached, source="retained_ghcn_replay", run_id=session.supply_run_id):
                _, _, _, individual, clusters = _scientific_prepass(detached, bundles)
            result.update(
                status="available", receipt_sha256=receipt.canonical_sha256,
                original_captured_at=envelope["captured_at"], original_source_outcome=envelope["source_outcome"],
                retained_bundle_keys=retained_keys, routed_bundle_keys=_bundle_keys(bundles),
                cluster_candidates=clusters, individual_bundle_keys=_bundle_keys(individual),
                # Text/summary fields and callbacks must not escape the preview.
                preview_suppressions=[{"stage": "score_gate", "reason": "score_below_threshold"}
                                      for row in detached.get("suppressions", [])[initial_suppressions:][-100:]
                                      if row.get("stage") == "score_gate"],
            )
            return detached_json(result)
        except (SupplyError, ValueError, TypeError, KeyError):
            return result | {"status": "unavailable", "error": "retained_supply_unavailable"}


def _verified_ghcn_signals(
    bot_state: BotState, metrics: dict, *,
    ghcn_supply: ScientificSupplySession | None = None,
    current_run: dict | None = None,
    publication_record_context: dict[str, dict] | None = None,
) -> tuple[list, list]:
    """Contain this source unless the invoking workflow verified its exact baseline.

    Direct invocations without that receipt also withhold GHCN. The receipt is
    artifact integrity only; the existing scientific eligibility gates still apply.
    """
    if ghcn_supply is not None:
        ghcn_supply.validate(mode="capture")
    outcome = os.environ.get("THEHEAT_GHCN_THRESHOLD_VERIFICATION", "unknown")
    if outcome not in {"success", "failure", "skipped", "cancelled"}:
        outcome = "unknown"
    metrics["threshold_verification"] = outcome
    result: tuple[list, list]
    if outcome != "success":
        metrics.update(status="failed", error="threshold_baseline_unavailable")
        print(f"[alerts] GHCN unavailable: threshold verification {outcome}")
        result = ([], [])
    else:
        try:
            collect_options: dict = {}
            if ghcn_supply is None:
                if os.environ.get("THEHEAT_GHCN_INCLUDE_CURRENT_SNAPSHOT") == "1":
                    collect_options["include_current_snapshot"] = True
                if publication_record_context is not None:
                    collect_options["publication_record_context"] = publication_record_context
            result = ghcn.check_extreme_signals_for_stations(metrics_out=metrics, bot_state=bot_state, **collect_options)
        except Exception:
            if publication_record_context is not None:
                publication_record_context.clear()
            metrics.update(status="failed", error="ghcn_fetch_failed")
            print("[alerts] GHCN unavailable: source fetch failed")
            result = ([], [])
        else:
            metrics["status"] = _classify_ghcn_source_status(metrics)
    if ghcn_supply is not None:
        if not authority_current():
            # An expired staged worker never starts a retained-supply write.
            metrics.update(status="failed", error="scientific_supply_unavailable", supply_retention="unavailable")
            return [], []
        try:
            receipt, bundles, countries, _ = ghcn_supply.capture(
                result[0], result[1], metrics, orchestrator_run_id=(current_run or {}).get("id"),
            )
            metrics.update(supply_retention="retained", supply_snapshot_id=receipt.snapshot_id,
                           supply_sha256=receipt.canonical_sha256)
            return bundles, countries
        except (SupplyError, ValueError, TypeError, KeyError):
            metrics.update(status="failed", error="scientific_supply_unavailable", supply_retention="unavailable")
            return [], []
    return result


@dataclass(frozen=True)
class IndividualSignalSelection:
    signal: AllTimeRecord | MonthlyRecord | AbsoluteExtremeEvent | AnomalyEvent | RecordEvent | None
    score: EditorialScore | None
    event_id: str | None
    headline: str
    facts: list
    legacy_type: str
    city: str
    counts: dict
    simultaneous: list


def _select_individual_signal(bot_state, bundle, records_cluster_suppressed_ids, city_elevations, *, observed_labels=False):
    """The existing priority cascade; caller owns suppression scope and effects."""
    signal_counts = dict.fromkeys(("all_time", "monthly", "absolute_extreme", "anomaly", "calendar"), 0)
    simultaneous_record_stations = []
    strongest_signal: AllTimeRecord | MonthlyRecord | AbsoluteExtremeEvent | AnomalyEvent | RecordEvent | None = None
    strongest_score: EditorialScore | None = None
    strongest_event_id: str | None = None
    strongest_headline = ""
    strongest_facts = []
    strongest_type = ""
    strongest_city = ""
    signal_year = (bundle.signal_date or date.today()).year
    # Default these so the bottom-of-loop event-log capture
    # works whether or not the if-cascade fires.

    if bundle.all_time_high:
        ev: AllTimeRecord = bundle.all_time_high
        if not state.is_duplicate(bot_state, ev.event_id):
            score = score_all_time_record(
                ev.new_temp_c, ev.old_record_c, ev.old_record_year,
                ev.years_of_data, kind="high",
            )
            if _should_draft(score, ev.event_id):
                strongest_signal = ev
                strongest_score = score
                strongest_event_id = ev.event_id
                strongest_type = "all_time_high"
                strongest_city = ev.city
                observed = observed_labels and ev.evidence.get("evidence_type") == "observed"
                strongest_headline = (
                    f"{ev.city}: observed high above its prior archive maximum"
                    if observed else f"{ev.city} on pace for its hottest in {ev.years_of_data}yr archive"
                )
                strongest_facts = [
                    _fact("Observed high" if observed else "Forecast high", _temp_pair_c(ev.new_temp_c)),
                    _fact("Prior archive max", _temp_pair_c(ev.old_record_c)),
                    _fact("Prior max year", ev.old_record_year),
                    _fact("Archive span", f"{ev.years_of_data} years"),
                    _fact("Country", ev.country),
                ]
                signal_counts["all_time"] += 1

    if strongest_signal is None and bundle.all_time_low:
        ev = bundle.all_time_low
        if not state.is_duplicate(bot_state, ev.event_id):
            score = score_all_time_record(
                ev.new_temp_c, ev.old_record_c, ev.old_record_year,
                ev.years_of_data, kind="low",
            )
            if _should_draft(score, ev.event_id):
                strongest_signal = ev
                strongest_score = score
                strongest_event_id = ev.event_id
                strongest_type = "all_time_low"
                strongest_city = ev.city
                strongest_headline = f"{ev.city} hit its coldest reading in {ev.years_of_data}yr archive"
                strongest_facts = [
                    _fact("Observed low", _temp_pair_c(ev.new_temp_c)),
                    _fact("Prior archive min", _temp_pair_c(ev.old_record_c)),
                    _fact("Prior min year", ev.old_record_year),
                    _fact("Archive span", f"{ev.years_of_data} years"),
                    _fact("Country", ev.country),
                ]
                signal_counts["all_time"] += 1

    if strongest_signal is None and bundle.monthly_high:
        ev_mh: MonthlyRecord = bundle.monthly_high
        # Suppress "hottest April ever - old record set in 2026"
        # tweets. When the prior record was set in the same year as
        # this reading, the "hottest ever" framing reads as nonsense.
        if (
            not state.is_duplicate(bot_state, ev_mh.event_id)
            and ev_mh.old_record_year != signal_year
        ):
            score = score_monthly_record(
                ev_mh.new_temp_c, ev_mh.old_record_c, ev_mh.old_record_year,
                ev_mh.month, ev_mh.years_of_data, kind="high",
            )
            if _should_draft(score, ev_mh.event_id):
                month_name = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][ev_mh.month]
                strongest_signal = ev_mh
                strongest_score = score
                strongest_event_id = ev_mh.event_id
                strongest_type = "monthly_high"
                strongest_city = ev_mh.city
                observed = observed_labels and ev_mh.evidence.get("evidence_type") == "observed"
                strongest_headline = (
                    f"{ev_mh.city}: observed high above its prior {month_name} maximum"
                    if observed else f"{ev_mh.city} on pace for hottest {month_name} on record"
                )
                strongest_facts = [
                    _fact("Observed high" if observed else "Forecast high", _temp_pair_c(ev_mh.new_temp_c)),
                    _fact(f"Prior {month_name} max", _temp_pair_c(ev_mh.old_record_c)),
                    _fact("Prior year", ev_mh.old_record_year),
                    _fact("Archive span", f"{ev_mh.years_of_data} years"),
                ]
                signal_counts["monthly"] += 1

    if strongest_signal is None and bundle.monthly_low:
        ev_ml: MonthlyRecord = bundle.monthly_low
        if (
            not state.is_duplicate(bot_state, ev_ml.event_id)
            and ev_ml.old_record_year != signal_year
        ):
            score = score_monthly_record(
                ev_ml.new_temp_c, ev_ml.old_record_c, ev_ml.old_record_year,
                ev_ml.month, ev_ml.years_of_data, kind="low",
            )
            if _should_draft(score, ev_ml.event_id):
                month_name = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][ev_ml.month]
                strongest_signal = ev_ml
                strongest_score = score
                strongest_event_id = ev_ml.event_id
                strongest_type = "monthly_low"
                strongest_city = ev_ml.city
                strongest_headline = f"{ev_ml.city} hit its coldest {month_name} reading on record"
                strongest_facts = [
                    _fact("Observed low", _temp_pair_c(ev_ml.new_temp_c)),
                    _fact(f"Prior {month_name} min", _temp_pair_c(ev_ml.old_record_c)),
                    _fact("Prior year", ev_ml.old_record_year),
                    _fact("Archive span", f"{ev_ml.years_of_data} years"),
                ]
                signal_counts["monthly"] += 1

    if strongest_signal is None and bundle.absolute_extreme:
        ev_ae: AbsoluteExtremeEvent = bundle.absolute_extreme
        if not state.is_duplicate(bot_state, ev_ae.event_id):
            score = score_absolute_extreme(
                ev_ae.today_temp_c,
                ev_ae.lat,
                ev_ae.band_label,
                ev_ae.threshold_c,
                kind=ev_ae.kind,
            )
            if _should_draft(score, ev_ae.event_id):
                strongest_signal = ev_ae
                strongest_score = score
                strongest_event_id = ev_ae.event_id
                strongest_type = "absolute_extreme"
                strongest_city = ev_ae.city
                strongest_headline = (
                    f"{ev_ae.city}: {ev_ae.today_temp_c:.1f}C "
                    f"({ev_ae.band_label} absolute extreme)"
                )
                strongest_facts = [
                    _fact("City", ev_ae.city),
                    _fact("Country", ev_ae.country),
                    _fact("Temperature", _temp_pair_c(ev_ae.today_temp_c)),
                    _fact("Latitude band", ev_ae.band_label),
                    _fact("Band threshold", _temp_pair_c(ev_ae.threshold_c)),
                    _fact("Kind", ev_ae.kind),
                    _fact("Data source", ev_ae.data_source),
                ]
                signal_counts["absolute_extreme"] += 1

    if strongest_signal is None and bundle.anomaly_hot:
        ev_ah: AnomalyEvent = bundle.anomaly_hot
        if not state.is_duplicate(bot_state, ev_ah.event_id):
            score = score_anomaly(
                ev_ah.today_temp_c, ev_ah.historical_mean_c, ev_ah.anomaly_c,
                kind="hot",
            )
            if _should_draft(score, ev_ah.event_id):
                strongest_signal = ev_ah
                strongest_score = score
                strongest_event_id = ev_ah.event_id
                strongest_type = "anomaly_hot"
                strongest_city = ev_ah.city
                strongest_headline = f"{ev_ah.city}: +{ev_ah.anomaly_c:.1f}C above normal"
                strongest_facts = [
                    _fact("Today", _temp_pair_c(ev_ah.today_temp_c)),
                    _fact("Historical mean", _temp_pair_c(ev_ah.historical_mean_c)),
                    _fact("Anomaly", f"+{ev_ah.anomaly_c:.1f}C"),
                ]
                signal_counts["anomaly"] += 1

    if strongest_signal is None and bundle.anomaly_cold:
        ev_ac: AnomalyEvent = bundle.anomaly_cold
        if not state.is_duplicate(bot_state, ev_ac.event_id):
            score = score_anomaly(
                ev_ac.today_temp_c, ev_ac.historical_mean_c, ev_ac.anomaly_c,
                kind="cold",
            )
            if _should_draft(score, ev_ac.event_id):
                strongest_signal = ev_ac
                strongest_score = score
                strongest_event_id = ev_ac.event_id
                strongest_type = "anomaly_cold"
                strongest_city = ev_ac.city
                strongest_headline = f"{ev_ac.city}: {ev_ac.anomaly_c:.1f}C below normal"
                strongest_facts = [
                    _fact("Observed low", _temp_pair_c(ev_ac.today_temp_c)),
                    _fact("Historical mean low", _temp_pair_c(ev_ac.historical_mean_c)),
                    _fact("Anomaly", f"{ev_ac.anomaly_c:.1f}C"),
                ]
                signal_counts["anomaly"] += 1

    if (
        strongest_signal is None
        and bundle.calendar_date_high
        # #414: a city inside a fired records-cluster has its individual
        # daily draft suppressed — the dome is the story (all-time/monthly
        # winners above are untouched; they keep their bigger draft).
        and bundle.calendar_date_high.event_id
        not in records_cluster_suppressed_ids
    ):
        ev_cdh: RecordEvent = bundle.calendar_date_high
        if not state.is_duplicate(bot_state, ev_cdh.event_id):
            score = score_record_event(
                ev_cdh.new_temp_c, ev_cdh.old_record_c, ev_cdh.old_record_year,
            )
            if _should_draft(score, ev_cdh.event_id):
                strongest_signal = ev_cdh
                strongest_score = score
                strongest_event_id = ev_cdh.event_id
                strongest_type = "record"
                strongest_city = ev_cdh.city
                observed = observed_labels and ev_cdh.evidence.get("evidence_type") == "observed"
                strongest_headline = (
                    f"{ev_cdh.city}: observed high challenges its calendar-day record"
                    if observed else f"{ev_cdh.city} is forecast to challenge a heat record"
                )
                strongest_facts = [
                    _fact("Observed high" if observed else "Forecast high", _temp_pair_c(ev_cdh.new_temp_c)),
                    _fact("Previous record", _temp_pair_c(ev_cdh.old_record_c)),
                    _fact("Old record year", ev_cdh.old_record_year),
                    _fact("Record gap", f"+{ev_cdh.new_temp_c - ev_cdh.old_record_c:.1f}C"),
                    _fact("Country", ev_cdh.country),
                ]
                signal_counts["calendar"] += 1
                # Track only heat records for the simultaneous-records
                # lane, preserving enough station detail for roll-call.
                simultaneous_record_stations.append({
                    "city": ev_cdh.city,
                    "country": ev_cdh.country,
                    "temp_c": ev_cdh.new_temp_c,
                    "kind": "high",
                    "old_record_c": ev_cdh.old_record_c,
                    "old_record_year": ev_cdh.old_record_year,
                    "margin_c": round(ev_cdh.new_temp_c - ev_cdh.old_record_c, 1),
                    "elevation_m": city_elevations.get((ev_cdh.city, ev_cdh.country)),
                    "signal_date": (bundle.signal_date or date.today()).isoformat(),
                    "event_id": ev_cdh.event_id,
                    "evidence": deepcopy(ev_cdh.evidence),
                })

    if strongest_signal is None and bundle.calendar_date_low:
        ev_cdl: RecordEvent = bundle.calendar_date_low
        if not state.is_duplicate(bot_state, ev_cdl.event_id):
            score = score_record_low_event(
                ev_cdl.new_temp_c, ev_cdl.old_record_c, ev_cdl.old_record_year,
            )
            if _should_draft(score, ev_cdl.event_id):
                strongest_signal = ev_cdl
                strongest_score = score
                strongest_event_id = ev_cdl.event_id
                strongest_type = "record_low"
                strongest_city = ev_cdl.city
                strongest_headline = f"{ev_cdl.city} hit a daily cold record"
                strongest_facts = [
                    _fact("Observed low", _temp_pair_c(ev_cdl.new_temp_c)),
                    _fact("Previous record low", _temp_pair_c(ev_cdl.old_record_c)),
                    _fact("Old record year", ev_cdl.old_record_year),
                    _fact("Record gap", f"{ev_cdl.new_temp_c - ev_cdl.old_record_c:.1f}C"),
                    _fact("Country", ev_cdl.country),
                ]
                signal_counts["calendar"] += 1

    return IndividualSignalSelection(strongest_signal, strongest_score, strongest_event_id,
        strongest_headline, strongest_facts, strongest_type, strongest_city, signal_counts, simultaneous_record_stations)


def _daily_station_selection_hold(bot_state, bundle, selection):
    """Keep one automatic story per observed GHCN station and source date."""
    day = bundle.signal_date
    station = bundle.station_id.casefold()
    direction = "high" if selection.legacy_type == "record" else "low"
    if (day is None or not isinstance(selection.event_id, str)
            or selection.event_id.casefold() != f"cal_{direction}_{station}_{day}"):
        return "station_observation_identity_changed"
    # Use the GHCN event keys even if a source revision has since removed
    # another comparator from this bundle. Ambiguous sends count as used.
    sibling_ids = {f"{kind}_{station}_{day}" for kind in (
        "all_time_high", "all_time_low", "cal_high", "cal_low", "anomaly_hot", "anomaly_cold",
        "absextreme_hot", "absextreme_cold",
    )}
    sibling_ids.update(f"{kind}_{station}_{day.month:02d}_{day}" for kind in ("monthly_high", "monthly_low"))
    used_ids = [*bot_state.get("posted_events", ()), *bot_state.get("publish_ledger", {}),
                *(draft.get("event_id") for draft in bot_state.get("drafts", ()))]
    if any(isinstance(event_id, str) and event_id.casefold() in sibling_ids for event_id in used_ids):
        return "station_observation_already_used"
    return None


def _prepare_live_station_candidates(
    bot_state, current_run, bundles, suppressed_ids, city_elevations, *,
    observed_labels, publication_record_context: dict[str, dict] | None = None,
):
    """Apply existing free gates before country diversity; final admission still rechecks.

    The complete scientific prepass has already run. This local plan neither
    queues candidates nor invokes success/consumption callbacks or a provider.
    Retained scientific replay keeps its original independent cap contract.
    """
    from src.editorial.observed_scope import story_hold
    from src.orchestrator.triage_queue import (
        _automatic_source_hold, _automatic_type_may_arm, _scheduled_automatic_drain,
    )
    from src.two_bot.evidence_contract import audit_story_bundle
    from src.two_bot.types import TriageCandidateBundle
    from src.two_bot.bundle_capture import BundleCaptureError, capture_bundle

    automatic_only = (os.environ.get("THEHEAT_AUTOMATIC_SELECTION_ONLY") == "1"
                      or _scheduled_automatic_drain(bot_state, current_run))
    eligible, prepared = [], {}
    holds: dict[str, int] = {}

    def hold(bundle, selection, stage, reason):
        holds[stage] = holds.get(stage, 0) + 1
        if selection.signal is not None:
            _record_downstream_suppression(
                bot_state=bot_state, source="open_meteo_extreme_signals",
                run_id=(_current_suppression_ctx() or {}).get("run_id"),
                event_id=selection.event_id, score=selection.score,
                kill_stage=stage, kill_reason=reason,
                summary=getattr(bundle, "city", None),
            )

    def preflight(bundle, selection):
        result: dict = {}
        signal = selection.signal
        if publication_record_context and isinstance(signal, (RecordEvent, MonthlyRecord, AllTimeRecord)):
            evidence = publication_record_context.get(signal.evidence.get("revision_id", ""))
            if evidence is not None:
                signal = replace(signal, evidence=evidence)
        packet = _two_bot_bundle_for_extreme_signal(
            selection.legacy_type, signal, result_out=result, source="ghcn",
        )
        if packet is None:
            hold(bundle, selection, result.get("kill_stage", "bundle_build"),
                 result.get("kill_reason", "Bundle build failed"))
            return None, False
        scope_hold = story_hold(packet)
        if scope_hold:
            hold(bundle, selection, "editorial_scope", scope_hold)
            return None, False
        audit = audit_story_bundle(packet)
        if not audit.prompt_ready:
            hold(bundle, selection, "evidence_contract", "; ".join(
                f"{issue.code} ({issue.field}): {issue.message}"
                for issue in audit.issues if issue.severity == "error"))
            return None, False
        from src.two_bot.ghcn_readable_warrant import WarrantError, prepare_bundle
        try:
            packet = prepare_bundle(packet)
            capture_bundle(packet)
        except (BundleCaptureError, WarrantError) as exc:
            hold(bundle, selection, "bundle_retention", str(exc))
            return None, False
        if automatic_only:
            # Use the drain's existing intent/type/source rules; this grants
            # neither a check nor an approval, and the drain repeats its fences.
            candidate = TriageCandidateBundle(
                bundle=packet, score=selection.score, event_id=selection.event_id,
                source="open_meteo_extreme_signals", review_context={},
                city=selection.city, tweet_date=(bundle.signal_date or date.today()).isoformat(),
                cooldown_exempt=False, legacy_type=selection.legacy_type,
                created_at=_utc_now_iso(),
            )
            if not _automatic_type_may_arm(selection.legacy_type, selection.score.total):
                hold(bundle, selection, "automatic_policy", "type_has_no_automatic_arming_route")
                return None, selection.legacy_type in {"anomaly_hot", "anomaly_cold", "absolute_extreme"}
            if selection.legacy_type in {"record", "record_low"}:
                if reason := _daily_station_selection_hold(bot_state, bundle, selection):
                    hold(bundle, selection, "station_observation", reason)
                    return None, False
            if reason := _automatic_source_hold(candidate):
                hold(bundle, selection, "automatic_source", reason)
                return None, False
        return packet, False

    for bundle in bundles:
        if not bundle.station_id:
            eligible.append(bundle)
            continue
        selection = _select_individual_signal(
            bot_state, bundle, suppressed_ids, city_elevations,
            observed_labels=observed_labels,
        )
        if selection.signal is None:
            hold(bundle, selection, "no_live_signal", "No unconsumed qualifying station signal")
            continue
        packet, may_use_daily = preflight(bundle, selection)
        if may_use_daily and (bundle.calendar_date_high or bundle.calendar_date_low):
            # Give the country cap only the comparator that can compete here.
            bundle = replace(bundle, all_time_high=None, all_time_low=None, monthly_high=None, monthly_low=None,
                             absolute_extreme=None, anomaly_hot=None, anomaly_cold=None)
            selection = _select_individual_signal(
                bot_state, bundle, suppressed_ids, city_elevations,
                observed_labels=observed_labels,
            )
            if selection.signal is None:
                continue
            packet, _ = preflight(bundle, selection)
        if packet is None:
            continue
        eligible.append(bundle)
        prepared[id(bundle)] = (selection, packet)

    selected = select_individual_station_bundles(eligible)
    cap_excluded = sum(bool(b.station_id) for b in eligible) - sum(bool(b.station_id) for b in selected)
    return selected, prepared, holds, cap_excluded


def run_extreme_signals(bot_state: BotState, current_run: dict | None, cities: list[dict], us_city_state_map: dict[str, str], city_elevations: dict[tuple[str, str], int], *, ghcn_supply: ScientificSupplySession | None = None) -> None:
    if ghcn_supply is not None:
        require(type(ghcn_supply) is ScientificSupplySession, "explicit_supply_session_required")
        ghcn_supply.validate(mode="capture")
    # 1. Extreme climate signals — dispatched by THEHEAT_SIGNALS_PROVIDER.
    # "open_meteo" (default): 638 curated cities via Open-Meteo archive API.
    # "ghcn": NOAA GHCN-Daily stations via superghcnd_diff + SQLite threshold cache.
    # Hot 10 leaderboard (run_leaderboard) always uses Open-Meteo regardless of this flag.
    _signals_provider = os.environ.get("THEHEAT_SIGNALS_PROVIDER", "open_meteo").lower()
    from src.editorial.observed_scope import enabled as observed_only_enabled
    observed_only = observed_only_enabled()
    global_stations = _signals_provider == "both_global"
    combined = _signals_provider in {"both", "both_global"}
    print(f"[alerts] Checking extreme climate signals (provider={_signals_provider})...")
    signals_start = time.perf_counter()
    signal_counts = {
        "all_time": 0,
        "monthly": 0,
        "absolute_extreme": 0,
        "wet_bulb": 0,
        "anomaly": 0,
        "calendar": 0,
        "streak": 0,
    }
    # Per-station data for the simultaneous_records signal. Richer than
    # just (city, country) so the roll-call format can surface temps,
    # margins, and elevations. See src/editorial/simultaneous_format.py
    # for the routing decision (flat summary vs. multi-station roll-call).
    simultaneous_record_stations: list[dict] = []
    ghcn_pipeline_metrics: dict = {}
    open_meteo_pipeline_metrics: dict = {}
    from src.orchestrator.triage_queue import _scheduled_automatic_drain

    publication_record_context: dict[str, dict] | None = (
        {} if observed_only and ghcn_supply is None and _scheduled_automatic_drain(bot_state, current_run) else None
    )
    # Per-bundle decision log for the dashboard drill-down. Each row records
    # which bundle was processed, what its strongest signal was (if any), and
    # whether it ended up as a draft, rejection, duplicate, or no-signal.
    ghcn_event_log: list[dict] = []
    try:
        if _signals_provider not in {"open_meteo", "ghcn", "both", "both_global"}:
            raise ValueError(
                "THEHEAT_SIGNALS_PROVIDER must be 'open_meteo', 'ghcn', 'both', or 'both_global', "
                f"got {_signals_provider!r}"
            )
        if observed_only and _signals_provider == "open_meteo":
            _record_source_run(
                current_run, bot_state, "open_meteo_extreme_signals", signals_start,
                status="skipped", observed=0, promoted=0, drafted=0,
                note="Forecast acquisition intentionally skipped: observed_weather_only",
                details={"provider": _signals_provider, "reason": "observed_weather_only",
                         "acquisition": "not_requested"},
            )
            return
        if _signals_provider == "ghcn":
            bundles, country_records = _verified_ghcn_signals(
                bot_state, ghcn_pipeline_metrics, ghcn_supply=ghcn_supply, current_run=current_run,
                publication_record_context=publication_record_context,
            )
        elif _signals_provider == "open_meteo":
            bundles, country_records = _check_city_extreme_signals(
                cities,
                open_meteo_pipeline_metrics,
            )
        else:
            # Both modes share the same source calls. The global mode retains
            # qualified non-US stations alongside the separate world forecast lane.
            ghcn_bundles, ghcn_country = _verified_ghcn_signals(
                bot_state, ghcn_pipeline_metrics, ghcn_supply=ghcn_supply, current_run=current_run,
                publication_record_context=publication_record_context,
            )
            # Open-Meteo only needs the non-US cities — the US comes from GHCN —
            # so skip the US city fetches entirely.
            world_cities = [c for c in cities if not is_us_location(c.get("country"))]
            if observed_only:
                om_bundles, om_country = [], []
                open_meteo_pipeline_metrics.update(
                    status="skipped", reason="observed_weather_only",
                    forecast_attempted=0, warm_attempted=0,
                )
            else:
                om_bundles, om_country = _run_world_cached_half(
                    world_cities, open_meteo_pipeline_metrics, bot_state=bot_state,
                )
            bundles, country_records = partition_us_world(
                ghcn_bundles, ghcn_country, om_bundles, om_country,
                global_stations=global_stations,
            )
        source_promoted = 0

        (records_cluster_suppressed_ids, records_cluster_fired_dates,
         records_cluster_candidates, individual_bundles, _) = _scientific_prepass(bot_state, bundles, cap_individuals=False)
        individual_bundles, prepared_stations, station_holds, cap_excluded = _prepare_live_station_candidates(
            bot_state, current_run, individual_bundles, records_cluster_suppressed_ids,
            city_elevations, observed_labels=global_stations, publication_record_context=publication_record_context,
        )
        if publication_record_context is not None:
            ghcn_pipeline_metrics["narrowed_record_contexts"] = len(publication_record_context)
        ghcn_pipeline_metrics["individual_station_candidates"] = sum(bool(b.station_id) for b in individual_bundles)
        ghcn_pipeline_metrics["individual_station_cap_excluded"] = cap_excluded
        ghcn_pipeline_metrics["individual_station_preflight_holds"] = station_holds
        for bundle in individual_bundles:
            # Process signals in descending order of priority:
            # all-time > monthly > absolute-extreme > anomaly > calendar-date.
            # The strongest signal wins — we don't draft multiple tweets for the same city.

            prepared = prepared_stations.get(id(bundle))
            selected = prepared[0] if prepared is not None else _select_individual_signal(
                bot_state, bundle, records_cluster_suppressed_ids, city_elevations,
                observed_labels=global_stations and bool(bundle.station_id),
            )
            strongest_signal, strongest_score, strongest_event_id = selected.signal, selected.score, selected.event_id
            strongest_headline, strongest_facts = selected.headline, selected.facts
            strongest_type, strongest_city = selected.legacy_type, selected.city
            candidate_queued = False
            for count_key, delta in selected.counts.items():
                signal_counts[count_key] += delta
            simultaneous_record_stations.extend(selected.simultaneous)

            if strongest_signal:
                # If strongest_signal is set, the cascade above always set
                # strongest_event_id alongside it — narrow for downstream calls
                # that accept only str.
                assert strongest_event_id is not None
                # Record synthesis component as soon as editorial gate passes:
                syn_state = us_city_state_map.get(strongest_city)
                if syn_state and strongest_type in {
                    "all_time_high", "monthly_high", "anomaly_hot", "record",
                }:
                    value_c = getattr(strongest_signal, "new_temp_c", None)
                    if value_c is None:
                        value_c = getattr(strongest_signal, "today_temp_c", 0.0)
                    # Compute an anomaly figure the synthesis scorer can use.
                    # anomaly_hot events expose a true anomaly; record events
                    # carry an implicit margin over their prior archive-high,
                    # which is a reasonable proxy. Unknown → 0 (scorer clamps
                    # with abs()+min() so zero contributes nothing).
                    anomaly_c = getattr(strongest_signal, "anomaly_c", None)
                    if anomaly_c is None:
                        old_record_c = getattr(strongest_signal, "old_record_c", None)
                        if old_record_c is not None and value_c is not None:
                            anomaly_c = max(float(value_c) - float(old_record_c), 0.0)
                    kind_map = {
                        "all_time_high": "all_time",
                        "monthly_high": "monthly",
                        "anomaly_hot": "anomaly",
                        "record": "calendar",
                    }
                    state.record_synthesis_component(
                        bot_state,
                        kind="heat",
                        region=syn_state,
                        event_id=strongest_event_id,
                        metadata={
                            "kind": kind_map.get(strongest_type, "record"),
                            "city": strongest_city,
                            "value_c": float(value_c or 0),
                            "anomaly_c": (
                                float(anomaly_c) if anomaly_c is not None else None
                            ),
                            "evidence": deepcopy(strongest_signal.evidence),
                        },
                    )
                _signal_source_label = (
                    f"NOAA GHCN-Daily (station {bundle.station_id})"
                    if bundle.station_id
                    else "Open-Meteo forecast + archive"
                )
                review_context = _review_context(
                    source=_signal_source_label,
                    source_key="open_meteo_extreme_signals",
                    headline=strongest_headline,
                    current_run=current_run,
                    facts=strongest_facts,
                )
                # Elite signals bypass the city cooldown. Non-elite signals
                # (calendar-date, monthly, modest anomalies) apply it so a
                # single city heatwave doesn't monopolize the feed.
                elite = strongest_type in ("all_time_high", "all_time_low")
                if strongest_type in ("anomaly_hot", "anomaly_cold"):
                    anomaly_magnitude = abs(
                        getattr(strongest_signal, "anomaly_c", 0) or 0
                    )
                    if anomaly_magnitude >= 18:
                        elite = True

                # Route through the two-bot pipeline. User directive
                # 2026-05-04: the cheap model never writes audience-
                # facing prose. If a future signal type is added that
                # doesn't have a bundle builder, we DROP the signal
                # rather than fall through to voice gen — a missed
                # tweet is better than a Gemini-Flash-written tweet.
                bundle_result: dict = {}
                two_bot_bundle = prepared[1] if prepared is not None else _two_bot_bundle_for_extreme_signal(
                    strongest_type,
                    strongest_signal,
                    result_out=bundle_result,
                    source="ghcn" if bundle.station_id else "open_meteo",
                )
                if two_bot_bundle is None:
                    print(
                        f"[two_bot.dispatch] No bundle builder for "
                        f"extreme-signal type {strongest_type!r}; "
                        f"dropping {strongest_event_id}"
                    )
                    ctx = _current_suppression_ctx()
                    if ctx is not None:
                        _record_downstream_suppression(
                            bot_state=ctx["bot_state"],
                            source=ctx.get("source"),
                            run_id=ctx.get("run_id"),
                            event_id=strongest_event_id,
                            score=strongest_score,
                            kill_stage=bundle_result.get("kill_stage", "bundle_build"),
                            kill_reason=bundle_result.get(
                                "kill_reason", "Bundle build failed"
                            ),
                            summary=strongest_city or strongest_headline or None,
                        )
                    continue

                candidate_queued = _enqueue_story_candidate(
                    bot_state,
                    bundle=two_bot_bundle,
                    score=strongest_score,
                    source="open_meteo_extreme_signals",
                    legacy_type=strongest_type,
                    event_id=strongest_event_id,
                    review_context=review_context,
                    city=strongest_city,
                    tweet_date=(bundle.signal_date or date.today()).isoformat(),
                    cooldown_exempt=elite,
                )
                source_promoted += int(candidate_queued)

                _hot = strongest_type in (
                    "all_time_high", "monthly_high", "record", "anomaly_hot"
                ) or (
                    strongest_type == "absolute_extreme"
                    and getattr(strongest_signal, "kind", "") == "hot"
                )
                if candidate_queued and _hot:
                    state.record_coverage_observation(
                        bot_state,
                        cls="heat",
                        event_id=strongest_event_id,
                        country=bundle.country,
                        when=bundle.signal_date,
                    )

                if candidate_queued:
                    # Streak tracking — update on any calendar-date high record.
                    # Key: station_id on GHCN path; city name on Open-Meteo path.
                    # Old city-name entries prune naturally via prune_stale_record_streaks.
                    # World (both-mode) cities come from evaluate_city, which emits no calendar_date_high; this lane is US/GHCN-only.
                    if strongest_type == "record" and bundle.calendar_date_high:
                        ev_cd = bundle.calendar_date_high
                        streak_key = bundle.station_id if bundle.station_id else places.event_location_key(bundle.city, bundle.country, ev_cd.lat, ev_cd.lon)
                        state.update_record_streak(
                            bot_state,
                            streak_key,
                            ev_cd.new_temp_c,
                            event_date=bundle.signal_date,
                        )
                        streak = state.get_record_streak(bot_state, streak_key)
                        if streak and streak.get("days", 0) >= 3:
                            streak_event_id = f"streak_{streak_key.replace(' ', '_')}_{streak['last_date']}"
                            if not state.is_duplicate(bot_state, streak_event_id):
                                streak_score = score_record_streak(
                                    streak["days"], streak.get("peak_temp_c", ev_cd.new_temp_c),
                                )
                                if _should_draft(streak_score, streak_event_id):
                                    from src.data.open_meteo import RecordStreakEvent
                                    from src.two_bot.intern import build_record_streak_bundle
                                    streak_event = RecordStreakEvent(
                                        city=ev_cd.city,
                                        country=ev_cd.country,
                                        consecutive_days=streak["days"],
                                        start_date=streak["start_date"],
                                        peak_temp_c=streak.get("peak_temp_c", ev_cd.new_temp_c),
                                        event_id=streak_event_id,
                                        signal_date=bundle.signal_date,
                                    )
                                    streak_bundle = build_record_streak_bundle(streak_event)
                                    streak_ctx = _review_context(
                                        source="state.record_streaks",
                                        source_key="record_streak",
                                        headline=f"{ev_cd.city}: {streak['days']} consecutive daily records",
                                        current_run=current_run,
                                        facts=[
                                            _fact("Consecutive days", streak["days"]),
                                            _fact("Streak start", streak["start_date"]),
                                            _fact("Peak temp", _temp_pair_c(streak.get("peak_temp_c", ev_cd.new_temp_c))),
                                        ],
                                    )
                                    if _enqueue_story_candidate(
                                        bot_state,
                                        bundle=streak_bundle,
                                        score=streak_score,
                                        source="open_meteo_extreme_signals",
                                        legacy_type="record_streak",
                                        event_id=streak_event_id,
                                        review_context=streak_ctx,
                                        city=ev_cd.city,
                                        tweet_date=(bundle.signal_date or date.today()).isoformat(),
                                        cooldown_exempt=True,
                                    ):
                                        signal_counts["streak"] += 1
                                        source_promoted += 1
                                        state.record_coverage_observation(
                                            bot_state,
                                            cls="heat",
                                            event_id=streak_event_id,
                                            country=ev_cd.country,
                                            when=bundle.signal_date,
                                        )

            # Append a per-bundle row to the dashboard event log. Captured
            # for every bundle iterated regardless of decision so the UI can
            # show "X considered, Y drafted, Z rejected, W no-signal".
            # Only the GHCN provider exposes station_id; rows from the
            # Open-Meteo provider get an empty station_id and the city instead.
            if _signals_provider == "ghcn" or combined:
                if strongest_event_id and not candidate_queued:
                    decision = "rejected"
                elif candidate_queued:
                    decision = "queued_for_triage"
                else:
                    decision = "no_qualifying_signal"
                ghcn_event_log.append({
                    "station_id": bundle.station_id,
                    "station_name": bundle.station_name,
                    "country": bundle.country,
                    "city": bundle.city,
                    "signal_date": (
                        bundle.signal_date.isoformat() if bundle.signal_date else None
                    ),
                    "decision": decision,
                    "type": strongest_type or None,
                    "event_id": strongest_event_id,
                    "score": (
                        round(strongest_score.total, 2) if strongest_score else None
                    ),
                    "today_max_c": bundle.today_max_c,
                    "today_min_c": bundle.today_min_c,
                })

        if os.environ.get("THEHEAT_WETBULB_ENABLED", "1") == "1":
            from src.two_bot.intern import build_wet_bulb_bundle

            for bundle in bundles:
                wb_ev: WetBulbEvent | None = bundle.wet_bulb_extreme
                if wb_ev is None:
                    continue
                if state.is_duplicate(bot_state, wb_ev.event_id):
                    continue
                wb_score = score_wet_bulb_extreme(wb_ev.daily_max_tw_c, wb_ev.tier)
                if not _should_draft(wb_score, wb_ev.event_id):
                    continue
                wb_bundle = build_wet_bulb_bundle(wb_ev)
                wb_headline = (
                    f"{wb_ev.city}: forecast wet-bulb max {wb_ev.daily_max_tw_c:.1f}C "
                    f"(tier {wb_ev.tier})"
                )
                wb_ctx = _review_context(
                    source="Open-Meteo daily (wet_bulb_temperature_2m_max)",
                    source_key="wetbulb_extreme",
                    headline=wb_headline,
                    current_run=current_run,
                    facts=[
                        _fact("City", wb_ev.city),
                        _fact("Country", wb_ev.country),
                        _fact("Daily-max TW (forecast)", f"{wb_ev.daily_max_tw_c:.1f}C"),
                        _fact("Tier", str(wb_ev.tier)),
                        _fact("Tier threshold", f">={wb_ev.tier_threshold_c:.0f}C TW"),
                        _fact(
                            "Archive max TW",
                            (
                                f"{wb_ev.archive_max_tw_c:.1f}C ({wb_ev.archive_max_year})"
                                if wb_ev.archive_max_tw_c is not None
                                else "n/a"
                            ),
                        ),
                    ],
                )
                if _enqueue_story_candidate(
                    bot_state,
                    bundle=wb_bundle,
                    score=wb_score,
                    source="open_meteo_extreme_signals",
                    legacy_type="wet_bulb_extreme",
                    event_id=wb_ev.event_id,
                    review_context=wb_ctx,
                    city=wb_ev.city,
                    tweet_date=(wb_ev.signal_date or date.today()).isoformat(),
                    cooldown_exempt=(wb_ev.tier >= 3),
                ):
                    signal_counts["wet_bulb"] += 1
                    source_promoted += 1

        # Simultaneous records detection — fire one summary signal if many cities broke records.
        # Two formats available; flat summary is the default. Roll-call (per-station list with
        # elevations) fires only when the cluster shape qualifies — same country with a
        # meaningful elevation spread. See src/editorial/simultaneous_format.py.
        if combined:
            _simultaneous_source = "NOAA GHCN-Daily + Open-Meteo"
        elif _signals_provider == "ghcn":
            _simultaneous_source = "NOAA GHCN-Daily"
        else:
            _simultaneous_source = "open_meteo_extreme_signals"

        # #414: enqueue the fired records-cluster candidates from the prepass. Each
        # records its per-cluster/date dedup key only on draft SUCCESS (a killed
        # draft retries next cycle). Empty when the flag is OFF.
        for (
            _rc_bundle, _rc_score, _rc_event_id, _rc_name, _rc_tiers, _rc_date,
        ) in records_cluster_candidates:
            def _rc_on_success(_bs=bot_state, _eid=_rc_event_id, _w=_rc_date) -> None:
                state.record_heat_records_cluster(_bs, _eid, _w)

            _rc_region = (
                _rc_name.region_name
                or ", ".join(_rc_name.lead_countries)
                or "multiple regions"
            )
            _rc_tier_summary = ", ".join(
                f"{_rc_tiers[_t]} {_t.replace('_', '-')}"
                for _t in ("all_time", "monthly", "daily")
                if _rc_tiers[_t]
            )
            _rc_ctx = _review_context(
                source=_simultaneous_source,
                source_key="heat_records_cluster",
                headline=(
                    f"{_rc_name.city_count} cities setting heat records "
                    f"across {_rc_region}"
                ),
                current_run=current_run,
                facts=[
                    _fact("Cities", _rc_name.city_count),
                    _fact("Records", _rc_tier_summary),
                    _fact("Region", _rc_name.region_name or "none (countries only)"),
                    _fact("Countries", ", ".join(_rc_name.lead_countries)),
                    _fact("Continents", ", ".join(_rc_name.continents) or "omitted"),
                ],
            )
            if _enqueue_story_candidate(
                bot_state,
                bundle=_rc_bundle,
                score=_rc_score,
                source="open_meteo_extreme_signals",
                legacy_type="heat_records_cluster",
                event_id=_rc_event_id,
                review_context=_rc_ctx,
                tweet_date=_rc_date,
                on_draft_success=_rc_on_success,
            ):
                source_promoted += 1

        simultaneous_groups: dict[str, list[dict]] = {}
        for station_row in simultaneous_record_stations:
            sim_date = station_row.get("signal_date") or date.today().isoformat()
            simultaneous_groups.setdefault(sim_date, []).append(station_row)
        for today_iso, simultaneous_group in simultaneous_groups.items():
            # #414: a fired records-cluster supersedes the flat count for its date.
            if today_iso in records_cluster_fired_dates:
                continue
            if len(simultaneous_group) < 5:
                continue
            sim_event_id = f"simultaneous_records_{today_iso}"
            if not state.is_duplicate(bot_state, sim_event_id):
                city_names = [s["city"] for s in simultaneous_group]
                sim_score = score_simultaneous_records(len(city_names), city_names)
                if _should_draft(sim_score, sim_event_id):
                    from src.two_bot.intern import build_simultaneous_records_bundle
                    roll_call_subset = select_roll_call_subset(simultaneous_group)
                    if roll_call_subset:
                        rc_country = roll_call_subset[0].get("country", "")
                        rc_elevs = [
                            s["elevation_m"] for s in roll_call_subset
                            if s.get("elevation_m") is not None
                        ]
                        rc_facts = [
                            _fact("Format", "roll-call"),
                            _fact("Country", rc_country),
                            _fact("Stations in subset", len(roll_call_subset)),
                            _fact("Total simultaneous", len(simultaneous_group)),
                        ]
                        if rc_elevs:
                            rc_facts.append(
                                _fact(
                                    "Elevation range",
                                    f"{min(rc_elevs)}m to {max(rc_elevs)}m",
                                )
                            )
                        sim_ctx = _review_context(
                            source=_simultaneous_source,
                            source_key="simultaneous_records",
                            headline=(
                                f"{len(roll_call_subset)} stations across {rc_country} "
                                f"broke records (multi-altitude)"
                            ),
                            current_run=current_run,
                            facts=rc_facts,
                        )
                        sim_stations = roll_call_subset
                    else:
                        sim_ctx = _review_context(
                            source=_simultaneous_source,
                            source_key="simultaneous_records",
                            headline=f"{len(city_names)} cities broke records on same day",
                            current_run=current_run,
                            facts=[
                                _fact("Format", "flat summary"),
                                _fact("City count", len(city_names)),
                                _fact("Sample cities", ", ".join(city_names[:5])),
                            ],
                        )
                        sim_stations = simultaneous_group
                    sim_bundle = build_simultaneous_records_bundle(
                        sim_stations, event_id=sim_event_id, when=today_iso,
                    )
                    _enqueue_story_candidate(
                        bot_state,
                        bundle=sim_bundle,
                        score=sim_score,
                        source="open_meteo_extreme_signals",
                        legacy_type="simultaneous_records",
                        event_id=sim_event_id,
                        review_context=sim_ctx,
                    )

        # Country-level records — the biggest story our pipeline produces.
        # Aggregates across every sampled city in a country; fires when
        # today's peak beats the archive-wide peak anywhere in the country.
        country_count = 0
        for cr in country_records:
            if state.is_duplicate(bot_state, cr.event_id):
                continue
            score = score_country_record(
                cr.new_temp_c, cr.old_record_c, cr.old_record_year,
                kind=cr.kind, cities_sampled=cr.cities_sampled,
                years_of_data=cr.years_of_data,
            )
            if not _should_draft(score, cr.event_id):
                continue
            source_promoted += 1
            descriptor = "hottest" if cr.kind == "high" else "coldest"
            if _signals_provider == "ghcn" or combined and is_us_location(cr.country):
                country_source_label = "NOAA GHCN-Daily station aggregate"
            else:
                country_source_label = "Open-Meteo archive (country-wide aggregate)"
            cr_ctx = _review_context(
                source=country_source_label,
                source_key="country_record",
                headline=f"{cr.country}: {descriptor} reading in {cr.years_of_data}-yr archive",
                current_run=current_run,
                facts=[
                    _fact("Country", cr.country),
                    _fact("Peak city today", cr.peak_city),
                    _fact("Peak temp today", _temp_pair_c(cr.new_temp_c)),
                    _fact("Prior archive peak", _temp_pair_c(cr.old_record_c)),
                    _fact("Prior peak city", cr.old_record_city),
                    _fact("Prior peak year", cr.old_record_year),
                    _fact("Cities aggregated", cr.cities_sampled),
                ],
            )
            # Country records: ported to two-bot writer (Sonnet) on
            # 2026-05-03. Country records are also not subject to
            # per-city cooldown — no single city "owns" this story.
            from src.two_bot.intern import build_country_record_bundle
            cr_bundle = build_country_record_bundle(cr)
            syn_state = us_city_state_map.get(cr.peak_city)

            def _on_success(
                _bs: BotState = bot_state,
                _country_record = cr,
                _syn_state: str | None = syn_state,
            ) -> None:
                if _country_record.kind == "high" and _syn_state:
                    state.record_synthesis_component(
                        _bs,
                        kind="heat",
                        region=_syn_state,
                        event_id=_country_record.event_id,
                        metadata={
                            "kind": "all_time",
                            "city": _country_record.peak_city,
                            "value_c": float(_country_record.new_temp_c or 0),
                        },
                    )

            if _enqueue_story_candidate(
                bot_state,
                bundle=cr_bundle,
                score=score,
                source="open_meteo_extreme_signals",
                legacy_type=f"country_{cr.kind}",
                event_id=cr.event_id,
                review_context=cr_ctx,
                tweet_date=(cr.signal_date or date.today()).isoformat(),
                on_draft_success=_on_success,
            ):
                country_count += 1
                if cr.kind == "high":
                    state.record_coverage_observation(
                        bot_state,
                        cls="heat",
                        event_id=cr.event_id,
                        country=cr.country,
                        when=cr.signal_date,
                    )

        total_observed = sum(signal_counts.values()) + country_count
        # Build a structured note. For GHCN: surface the funnel
        # (active -> with-obs -> checked -> raw_signals -> bundles -> queued)
        # so the dashboard can render pipeline visibility.
        signal_breakdown = (
            f"all_time:{signal_counts['all_time']} monthly:{signal_counts['monthly']} "
            f"absolute_extreme:{signal_counts['absolute_extreme']} "
            f"wet_bulb:{signal_counts['wet_bulb']} "
            f"anomaly:{signal_counts['anomaly']} calendar:{signal_counts['calendar']} "
            f"streak:{signal_counts['streak']} country:{country_count}"
        )
        source_status = "success"
        details: dict | None = None
        diff_note = (
            f"diffs:{ghcn_pipeline_metrics.get('diff_dates_fetched', '-')}/"
            f"{ghcn_pipeline_metrics.get('diff_dates_attempted', '-')} "
            f"diff_missing:{ghcn_pipeline_metrics.get('diff_dates_missing', '-')}"
        )
        if combined:
            ghcn_funnel = (
                f"status:{ghcn_pipeline_metrics['status']} "
                f"verification:{ghcn_pipeline_metrics['threshold_verification']} "
                f"error:{ghcn_pipeline_metrics.get('error', 'none')} "
                f"active:{ghcn_pipeline_metrics.get('stations_active', '-')} "
                f"obs:{ghcn_pipeline_metrics.get('stations_with_obs', '-')} "
                f"checked:{ghcn_pipeline_metrics.get('stations_checked', '-')} "
                f"bundles:{ghcn_pipeline_metrics.get('bundles_after_dedup', '-')} {diff_note}"
            )
            m = open_meteo_pipeline_metrics
            note = (
                f"provider:{_signals_provider} ghcn[{ghcn_funnel}] "
                f"world[cached:{m.get('cached_count', 0)}/{m.get('world_total', 0)} "
                f"identity_quarantine:{m.get('identity_quarantined', 0)} "
                f"record_withheld:{m.get('record_comparisons_withheld', 0)} "
                f"cov:{m.get('coverage_ratio', 0)} fc_fail:{m.get('forecast_failures', 0)} "
                f"warm:{m.get('warm_attempted', 0)}/{m.get('warm_failures', 0)}f "
                f"esat:{m.get('eval_saturated', False)} sat:{m.get('saturated', False)}] | {signal_breakdown}"
            )
            source_status = m.get("status", "success")
            if ghcn_pipeline_metrics["status"] != "success":
                source_status = (
                    "failed" if source_status == "failed" and ghcn_pipeline_metrics["status"] == "failed"
                    else "degraded"
                )
            details = {
                "provider": _signals_provider,
                "ghcn_pipeline_metrics": dict(ghcn_pipeline_metrics),
                "open_meteo_pipeline_metrics": dict(open_meteo_pipeline_metrics),
                "events": ghcn_event_log[:200],
            }
            if observed_only:
                # An editorial skip is neither a world-source outage nor proof
                # that the selected station leg successfully served any data.
                source_status = ghcn_pipeline_metrics["status"]
                note = (f"provider:{_signals_provider} ghcn[{ghcn_funnel}] "
                        f"world[skipped:observed_weather_only] | {signal_breakdown}")
                details["selected_acquisition_provider"] = "ghcn"
        elif _signals_provider == "ghcn" and ghcn_pipeline_metrics:
            source_status = ghcn_pipeline_metrics["status"]
            funnel = (
                f"verification:{ghcn_pipeline_metrics['threshold_verification']} "
                f"error:{ghcn_pipeline_metrics.get('error', 'none')} "
                f"stations_active:{ghcn_pipeline_metrics.get('stations_active', '-')} "
                f"stations_with_obs:{ghcn_pipeline_metrics.get('stations_with_obs', '-')} "
                f"checked:{ghcn_pipeline_metrics.get('stations_checked', '-')} "
                f"raw_signals:{ghcn_pipeline_metrics.get('raw_signals', '-')} "
                f"bundles:{ghcn_pipeline_metrics.get('bundles_after_dedup', '-')} "
                f"{diff_note} "
                f"queued:{source_promoted}"
            )
            note = f"provider:ghcn {funnel} | {signal_breakdown}"
            details = {
                "provider": "ghcn",
                "pipeline_metrics": dict(ghcn_pipeline_metrics),
                # Cap the events list so a single noisy cycle (thousands of
                # raw signals dedup-survived to dozens of bundles) doesn't
                # bloat the run record.
                "events": ghcn_event_log[:200],
            }
        else:
            city_failures = int(open_meteo_pipeline_metrics.get("city_fetch_failures", 0) or 0)
            city_readings = int(open_meteo_pipeline_metrics.get("city_readings", 0) or 0)
            if city_failures and city_readings:
                source_status = "degraded"
            elif city_failures and not city_readings:
                source_status = "failed"
            withheld_count = open_meteo_pipeline_metrics.get("record_comparisons_withheld", 0)
            if withheld_count and source_status != "failed":
                source_status = "degraded"
            note = f"provider:{_signals_provider} {signal_breakdown} record_withheld:{withheld_count}"
            if open_meteo_pipeline_metrics:
                details = {
                    "provider": "open_meteo",
                    "pipeline_metrics": dict(open_meteo_pipeline_metrics),
                }
        verification_gaps = sum(int(ghcn_pipeline_metrics.get(key, 0) or 0) for key in (
            "archive_verification_exhausted", "archive_verification_failed", "baseline_cutoff_gaps", "tracked_stations_unscanned"))
        if verification_gaps:
            source_status = "degraded" if source_status != "failed" else source_status
            note += f" | source_archive_verification_gaps:{verification_gaps}"
        # Prune stale streaks only after a non-failed source cycle; a total
        # fetch failure should not erase continuity state.
        if source_status != "failed" and ghcn_pipeline_metrics.get("status") != "failed":
            state.prune_stale_record_streaks(bot_state)
        if source_status == "failed":
            fail_count = state.increment_data_source_failure(bot_state, _signals_provider)
            try:
                if fail_count >= 3:
                    print(
                        f"[alerts] STRUCTURAL ALERT: {_signals_provider} "
                        f"has failed {fail_count} consecutive cycles"
                    )
            except TypeError:
                pass
        else:
            state.reset_data_source_failure(bot_state, _signals_provider)
        _record_source_run(
            current_run, bot_state, "open_meteo_extreme_signals", signals_start,
            status=source_status, observed=total_observed,
            promoted=source_promoted, drafted=0,
            note=note, details=details,
        )
    except Exception as e:
        print(f"[alerts] Extreme signals error: {e}")
        fail_count = state.increment_data_source_failure(bot_state, _signals_provider)
        try:
            if fail_count >= 3:
                print(f"[alerts] STRUCTURAL ALERT: {_signals_provider} has failed {fail_count} consecutive cycles")
        except TypeError:
            pass  # mock or unexpected return type — skip the alert
        state.log_error(bot_state, "open_meteo_extreme_signals", str(e))
        _record_source_run(
            current_run, bot_state, "open_meteo_extreme_signals", signals_start,
            status="failed", error=str(e),
        )
    return
