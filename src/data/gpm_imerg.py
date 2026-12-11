"""NASA GPM IMERG daily precipitation point checks.

Operational daily reads use the IMERG Late daily product so the bot can smoke
recent data. The Final product remains the archive reference, but it lags by
months and is not suitable for "today" checks.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, MutableMapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from src.two_bot.call_inventory import submit_in_context
from dataclasses import dataclass
from src.data import places
from datetime import date, datetime, timedelta, timezone
import base64
import functools
import hashlib
import io
import json
import math
import os
import re
import threading
from typing import Any
from urllib.parse import urlsplit

import requests

from src.credentials import decode_jwt_exp
from src.data._freshness import assert_freshness
from src.data._http import fetch_with_retry
from src.data._s3credentials import get_s3_credentials
from src.data._witness import source_leg_of, tag_source_leg, with_witness
from src.data.source_status import SourceFetchError, SourceSkipped

# Open-Meteo independent precip witness (R-03). No auth; an independent model
# family (ICON/GFS/ECMWF) that covers a full GESDISC outage the S-12 gpm grid
# chain (one provider family) cannot. Model-framed -> evidence_grade model_fallback.
_OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
_OPEN_METEO_ENSEMBLE_URL = "https://ensemble-api.open-meteo.com/v1/ensemble"
_OPEN_METEO_MODELS = ("icon_seamless", "gfs_seamless", "ecmwf_ifs025")
# Multi-model agreement gate: a city's reading is emitted only if >=3 models'
# ensemble means land within tolerance of the deterministic forecast. NWP daily
# precip and satellite IMERG diverge wildly in convection — the filter is the
# honesty guard, do not loosen it.
_OPEN_METEO_AGREEMENT_MIN_MODELS = 3
_OPEN_METEO_AGREEMENT_REL_TOL = 0.25
_OPEN_METEO_AGREEMENT_ABS_TOL_MM = 2.0

LATE_OPENDAP_BASE = "https://gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/GPM_3IMERGDL.07"
FINAL_OPENDAP_BASE = "https://gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/GPM_3IMERGDF.07"

# Alternate fetch paths that download the full daily grid once and subset every
# city locally — one request per run instead of 75 per-city OPeNDAP subsets.
# The legacy OPeNDAP host (gpm1.gesdisc) is the one that intermittently
# ConnectTimeouts under load; both alternates live on different hosts.
#   - data-pool: an authenticated HTTPS GET of the .nc4 file (no AWS deps)
#   - s3:        a direct GetObject from the GES DISC cumulus bucket
DATAPOOL_BASE = "https://data.gesdisc.earthdata.nasa.gov/data/GPM_L3"
S3_BUCKET = "gesdisc-cumulus-prod-protected"
S3_PREFIX = "GPM_L3"
S3_REGION = "us-west-2"

GRID_STEP_DEGREES = 0.1
LON_CELLS = 3600
LAT_CELLS = 1800
FILL_VALUE = -9999.0
# Observation only: these are existing local scanner/clock/geography refusals.
# Retain no exception prose, provider content, file paths or unknown future code.
GRID_DISCOVERY_HOLD_CODES = frozenset({
    "rainfall_completed_window_expired", "rainfall_grid_attribute_invalid",
    "rainfall_grid_axes_invalid", "rainfall_grid_dataset_ambiguous", "rainfall_grid_dataset_invalid",
    "rainfall_grid_packed_data_unsupported", "rainfall_grid_product_invalid",
    "rainfall_grid_time_invalid", "rainfall_grid_units_invalid", "rainfall_grid_clock_invalid",
    "rainfall_grid_geography_unavailable", "rainfall_grid_geography_identity_changed",
    "rainfall_grid_geography_invalid",
})
DEFAULT_RECORD_MARGIN_MM = 20.0
DEFAULT_CITY_LIMIT = 75
# Per-city remote requests remain bounded even when the local grid scans all cities.
MAX_NETWORK_CITIES = 75
DEFAULT_MAX_WORKERS = 8
PRECIP_HISTORY_DAYS = 10
STRICT_REPEATED_FAILURE_LIMIT = 3
# NASA GES DISC OPeNDAP service is intermittently slow under load — it
# generates `.nc4.ascii` subsets on-the-fly per request and that work can
# routinely take 30-55s. The bot's prior 30s hard timeout was too aggressive
# and produced a 13% success rate on the source-health dashboard. 60s catches
# the long tail without false-positive stalls; env var lets us tune if NASA's
# behavior shifts.
DEFAULT_REQUEST_TIMEOUT_S = 60.0
DEFAULT_RETRY_BACKOFF_S = 10.0
# NASA's 3IMERGDL target is 14 hours after the UTC data day closes.
# The target does not guarantee publication. Keep the existing bounded walkback.
LATE_DAILY_RELEASE_DELAY = timedelta(hours=14)
DEFAULT_MAX_LOOKBACK_DAYS = 5
# Reference point for the date-availability probe — any valid grid cell works;
# we only care whether the file exists (200 vs 404), not the precip value.
_PROBE_REFERENCE_LAT = 0.0
_PROBE_REFERENCE_LON = 0.0

# Fetch source, selectable via THEHEAT_GPM_SOURCE. "opendap" is the proven
# legacy per-city path and the default; "datapool"/"s3" download the whole grid
# once and subset locally. An unknown/empty value degrades to "opendap" so a
# misconfigured var can never make the source worse than today.
DEFAULT_GPM_SOURCE = "opendap"
_GPM_SOURCES = frozenset({"opendap", "datapool", "s3"})


class _GridNotFound(Exception):
    """The candidate is absent (HTTP404 / S3 NoSuchKey). Walk back a date.

    Access refusal, including S3403, is not evidence of an unpublished date.
    """


class _GridTransient(Exception):
    """A transient grid-fetch failure (5xx, timeout, connection, auth). Not a
    date-availability signal — stop walking back."""

    def __init__(self, message: str, *, diagnostic: str = "transient") -> None:
        super().__init__(message)
        self.diagnostic = diagnostic


class _GridParseError(Exception):
    """The downloaded grid could not be opened/parsed into city readings."""

    def __init__(self, message: str, *, diagnostic: str = "parse_error") -> None:
        super().__init__(message)
        self.diagnostic = diagnostic


class _GridFetchUnavailable(Exception):
    """The grid path could not deliver readings; the caller falls back to the
    legacy OPeNDAP per-city path so gpm is never worse than before."""


class _GridFrameHeld(_GridFetchUnavailable):
    """A downloaded frame supplied an explicit local qualification hold."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


class GridRecheckAccessRefused(SourceFetchError):
    """Every configured grid leg attempted by this reread refused access."""


@dataclass(frozen=True)
class CityPrecipReading:
    city: str
    country: str
    lat: float
    lon: float
    date: str
    mm_total: float
    source_product: str
    event_id: str
    source_leg: str | None = None  # witness leg that served (R-00); None = primary


@dataclass(frozen=True)
class PrecipExtremeEvent:
    kind: str
    location: str
    country: str
    date: str
    mm_total: float
    period_days: int
    deviation_from_record_mm: float | None
    previous_record_mm: float | None
    previous_record_year: int | None
    lat: float
    lon: float
    city_count: int | None
    sample_cities: list[str]
    event_id: str
    source_leg: str | None = None  # witness leg that served (R-03); None = primary
    # Static trigger for threshold-crossing kinds (multi_day_accumulation).
    # DISTINCT from previous_record_mm on purpose: a trigger threshold is not
    # an archive record, and presenting one as the other is a false-record
    # claim no downstream gate can catch (#372 — the tweet matches the
    # bundle, so BUNDLE_FACT passes). Record fields stay None for these.
    alert_threshold_mm: float | None = None
    product_code: str | None = None


# Actual rainfall-opportunity trace (P09a/P19). Observation only: it records what
# the existing selection and fetch paths chose, attempted and returned, and never
# requests data, changes selection or turns missing capture into a pass.
TRACE_SCHEMA = "theheat.rainfall-opportunity-trace/v1"
POPULATION_SCHEMA = "theheat.rainfall-population/v1"
POPULATION_BASIS = "canonical_qualified_identity_keys_v1"
MAX_TRACE_POPULATION = 4096
MAX_TRACE_CANDIDATES = 32
_GRID_TRACE_LEGS = {"datapool": "imerg_late_grid_datapool", "s3": "imerg_late_grid_s3"}
_RUN_ID = re.compile(r"[A-Za-z0-9_.:-]{1,80}\Z")


def _identity_sha256(keys: Sequence[str]) -> str:
    return hashlib.sha256(json.dumps(list(keys), separators=(",", ":")).encode()).hexdigest()


def opportunity_population(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Canonical qualified watchlist identities that a detached trace audit binds."""
    keys = [places.event_location_key(row["city"], row["country"], row["lat"], row["lon"])
            for row in _qualified_watchlist(rows, canonical_order=True)]
    return {"schema": POPULATION_SCHEMA, "basis": POPULATION_BASIS, "count": len(keys),
            "sha256": _identity_sha256(keys), "members": keys}


def _reading_key(reading: CityPrecipReading) -> str:
    """Identity embedded by the fetch path itself: gpm_imerg_<key>_<date>."""
    prefix, suffix = "gpm_imerg_", "_" + reading.date
    if not (reading.event_id.startswith(prefix) and reading.event_id.endswith(suffix)):
        raise ValueError("unexpected reading identity")
    return reading.event_id[len(prefix):-len(suffix)]


def _observed(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            with self._lock:
                method(self, *args, **kwargs)
        except Exception:  # noqa: BLE001 - a capture defect must never change collection
            self._capture_error = True
    return wrapper


class RainfallOpportunityTrace:
    """Bounded record of one run's rainfall selection, attempts and readings."""

    def __init__(self, *, run_id: str | None = None) -> None:
        self._lock = threading.Lock()
        self._capture_error = False
        self._run_id = run_id if isinstance(run_id, str) and _RUN_ID.fullmatch(run_id) else None
        self._doc: dict[str, Any] | None = None
        self._keys: list[str] | None = None
        self._legs: list[dict[str, Any]] = []
        self._finished = False

    def _leg(self, name: str, semantics: str) -> dict[str, Any]:
        for entry in self._legs:
            if entry["leg"] == name:
                return entry
        entry = {"leg": name, "population_semantics": semantics, "outcome": "not_finished"}
        self._legs.append(entry)
        return entry

    @_observed
    def begin(self, rows, *, today: date, product: str, max_cities, max_workers, target_date) -> None:
        population: dict[str, Any] = {"basis": POPULATION_BASIS, "count": None, "sha256": None,
                                      "within_trace_bound": False}
        if rows is not None:
            canonical = opportunity_population(rows)
            population.update(count=canonical["count"], sha256=canonical["sha256"],
                              within_trace_bound=canonical["count"] <= MAX_TRACE_POPULATION)
            self._keys = canonical["members"]
        self._doc = {
            "selection_date_utc": today.isoformat(),
            "requested_target_date": target_date.isoformat() if target_date is not None else None,
            "product": product,
            "configured": {"max_cities": max_cities if type(max_cities) is int else None,
                           "max_workers": max_workers if type(max_workers) is int else None},
            "population": population,
            "primary_gate": None,
        }

    @_observed
    def gate(self, code: str) -> None:
        if self._doc is not None:
            self._doc["primary_gate"] = code

    @_observed
    def grid_begin(self, source: str, *, start_date: date | None, max_lookback: int | None) -> None:
        entry = self._leg(_GRID_TRACE_LEGS[source], "whole_population_one_download")
        entry.update(walkback_start_date=start_date.isoformat() if start_date else None,
                     max_lookback_days=max_lookback, candidates=[], candidates_omitted=0, downloads=0,
                     data_date=None, inspection="not_reached")

    @_observed
    def grid_candidate(self, source: str, candidate: date, outcome: str) -> None:
        # The scalar counts every attempt; the retained list is bounded and its
        # omissions are counted, so a long walkback never falsifies the request count.
        entry = self._leg(_GRID_TRACE_LEGS[source], "whole_population_one_download")
        entry["downloads"] += 1
        if len(entry["candidates"]) < MAX_TRACE_CANDIDATES:
            entry["candidates"].append({"date": candidate.isoformat(), "outcome": outcome})
        else:
            entry["candidates_omitted"] += 1

    @_observed
    def grid_inspected(self, source: str, resolved: date, readings: Sequence[CityPrecipReading]) -> None:
        entry = self._leg(_GRID_TRACE_LEGS[source], "whole_population_one_download")
        entry.update(data_date=resolved.isoformat(), inspection="completed", readings=len(readings))
        keys = self._keys
        if keys is not None and len(keys) <= MAX_TRACE_POPULATION:
            index = {key: position for position, key in enumerate(keys)}
            bits = bytearray((len(keys) + 7) // 8)
            for reading in readings:
                position = index[_reading_key(reading)]
                bits[position // 8] |= 1 << (position % 8)
            entry["reading_bitmap"] = base64.b64encode(bytes(bits)).decode()
            entry["missing_values"] = len(keys) - len(readings)

    @_observed
    def leg_result(self, leg: str, outcome: str, reason: str | None = None) -> None:
        entry = next(item for item in self._legs if item["leg"] == leg)
        entry["outcome"] = outcome
        if reason is not None:
            entry["reason"] = reason

    @_observed
    def probe(self, candidate: date, outcome: str, *, start_date: date, max_lookback: int) -> None:
        entry = self._leg("imerg_late_opendap", "bounded_rotating_window")
        probes = entry.setdefault("date_probes", [])
        entry["date_probe_calls"] = entry.get("date_probe_calls", 0) + 1
        entry.setdefault("date_probes_omitted", 0)
        if len(probes) < MAX_TRACE_CANDIDATES:
            probes.append({"date": candidate.isoformat(), "outcome": outcome})
        else:
            entry["date_probes_omitted"] += 1
        entry.update(walkback_start_date=start_date.isoformat(), max_lookback_days=max_lookback)

    @_observed
    def window(self, leg: str, selected: Sequence[Mapping[str, Any]], *, scan_date: date, max_cities,
               data_date: date) -> None:
        keys = [places.event_location_key(row["city"], row["country"], row["lat"], row["lon"]) for row in selected]
        entry = self._leg(leg, "bounded_rotating_window")
        entry.update(scan_date=scan_date.isoformat(), max_cities=max_cities if type(max_cities) is int else None,
                     window_size=len(keys), selection_sha256=_identity_sha256(keys), data_date=data_date.isoformat(),
                     dispositions=["n"] * len(keys), failure_signatures={})

    @_observed
    def stale(self, leg: str, data_date: date) -> None:
        semantics = "whole_population_one_download" if leg in _GRID_TRACE_LEGS.values() else "bounded_rotating_window"
        entry = self._leg(leg, semantics)
        entry.update(data_date=data_date.isoformat(), outcome="stale_data_date")

    @_observed
    def member(self, leg: str, index: int, code: str, exc: Exception | None = None) -> None:
        entry = next(item for item in self._legs if item["leg"] == leg)
        entry["dispositions"][index] = code
        if exc is not None:
            signatures = entry["failure_signatures"]
            signature = _failure_signature(exc)
            signature = signature if signature in signatures or len(signatures) < 8 else "other"
            signatures[signature] = signatures.get(signature, 0) + 1

    @_observed
    def finish(self, outcome: str, readings: Sequence[CityPrecipReading] | None = None,
               exc: BaseException | None = None) -> None:
        if self._doc is None:
            return
        serving = None
        if readings:
            served = [item["leg"] for item in self._legs if item["outcome"] == "served"]
            serving = "open_meteo_witness" if source_leg_of(readings) == "open_meteo" else (served[-1] if served else None)
        self._doc.update(outcome=outcome, serving_leg=serving, readings=len(readings or ()),
                         failure_class=type(exc).__name__ if exc is not None else None)
        self._finished = True

    def export(self) -> dict[str, Any]:
        """A detached, bounded copy; incomplete capture is labelled, never truncated."""
        reasons: list[str] = []
        with self._lock:
            doc = json.loads(json.dumps(self._doc)) if self._doc is not None else None
            legs = json.loads(json.dumps(self._legs))
            capture_error = self._capture_error
            finished = self._finished
        if doc is None:
            return {"schema": TRACE_SCHEMA, "source_id": "gpm_imerg", "run_id": self._run_id,
                    "trace_status": "incomplete", "incomplete_reasons": ["capture_not_started"]}
        population = doc["population"]
        if population["count"] is None:
            reasons.append("population_not_captured")
        elif not population["within_trace_bound"]:
            reasons.append("population_exceeds_trace_bound")
        counts = {"grid_downloads": 0, "opendap_date_probes": 0, "opendap_point_calls": 0,
                  "witness_point_calls": 0}
        low = high = 0
        unmeasured: list[str] = []
        for entry in legs:
            if entry.get("candidates_omitted"):
                reasons.append("grid_candidates_exceed_trace_bound")
            if entry.get("date_probes_omitted"):
                reasons.append("date_probes_exceed_trace_bound")
            if "dispositions" in entry:
                started = sum(code != "n" for code in entry["dispositions"])
                pending = sum(code == "s" for code in entry["dispositions"])
                entry["dispositions"] = "".join("p" if code == "s" else code for code in entry["dispositions"])
                entry["member_calls"] = started
                entry["in_flight_at_export"] = pending
                if pending:
                    reasons.append("in_flight_at_export")
            if entry["leg"] in _GRID_TRACE_LEGS.values():
                downloads = entry.get("downloads", 0)
                counts["grid_downloads"] += downloads
                if entry["leg"] == "imerg_late_grid_datapool":
                    low += downloads
                    high += downloads
                elif downloads:
                    unmeasured.append("s3_credential_and_object_requests")
                if entry["inspection"] == "completed" and "reading_bitmap" not in entry:
                    reasons.append("grid_membership_not_captured")
            elif entry["leg"] == "imerg_late_opendap":
                probes = entry.get("date_probe_calls", 0)
                calls = entry.get("member_calls", 0)
                counts["opendap_date_probes"] += probes
                counts["opendap_point_calls"] += calls
                low += probes + calls
                high += probes + 2 * calls
            elif entry["leg"] == "open_meteo_witness":
                calls = entry.get("member_calls", 0)
                counts["witness_point_calls"] += calls
                low += calls
                high += 6 * calls
        if low:
            # The HTTP client follows redirects; those requests are not counted,
            # so ``max`` bounds the counted components only.
            unmeasured.append("redirects_not_counted")
        if capture_error:
            reasons.append("capture_error")
        if not finished:
            reasons.append("not_finished")
        return {
            "schema": TRACE_SCHEMA, "source_id": "gpm_imerg", "run_id": self._run_id, **doc, "legs": legs,
            "request_counts": {**counts, "http_requests": {"min": low, "max": high,
                                                           "unmeasured_components": sorted(set(unmeasured))}},
            "cost": {"amount": None, "status": "unattributed"},
            "trace_status": "incomplete" if reasons else "complete",
            "incomplete_reasons": sorted(set(reasons)),
        }


def load_cities(cities_path: str = "data/cities.csv") -> list[dict[str, str]]:
    return places.load_cities(cities_path)


def _qualified_watchlist(
    rows: Iterable[Mapping[str, Any]], *, canonical_order: bool = False,
) -> list[dict[str, Any]]:
    """Keep distinct valid sampling identities; bad rows cannot dark the grid."""
    valid: list[tuple[str, dict[str, Any]]] = []
    for row in rows:
        try:
            city, country = row["city"], row["country"]
            if not all(isinstance(value, str) and value.strip() for value in (city, country)):
                continue
            if isinstance(row["lat"], bool) or isinstance(row["lon"], bool):
                continue
            # Registry lookup may fill absent coordinates; raw sampling rows
            # must qualify their own explicit point before reserving a key.
            places.sampling_point_id(row["lat"], row["lon"])
            key = places.event_location_key(city, country, row["lat"], row["lon"])
            valid.append((key, dict(row)))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    if canonical_order:
        # Sort before deduplication so equivalent identities with different
        # labels/coordinate representations choose the same sampling point.
        valid.sort(key=lambda item: (
            item[0], item[1]["city"], item[1]["country"],
            float(item[1]["lat"]), float(item[1]["lon"]),
        ))
    qualified: list[dict[str, Any]] = []
    seen: set[str] = set()
    for key, row in valid:
        if key not in seen:
            seen.add(key)
            qualified.append(row)
    return qualified


def _network_watchlist(
    rows: Iterable[Mapping[str, Any]], max_cities: int | None, *, scan_date: date | None = None,
    selection: list[Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Rotate a bounded canonical window once per UTC date, independent of CSV order.

    A stable N-city list with a positive K-city bound covers every identity in
    any ceil(N/K) consecutive daily attempts. Skipped runs, failed retrievals
    and population changes do not establish that actual observations recur.
    """
    # None no longer removes the remote budget. Full local grid coverage does
    # not authorize an unbounded fallback fan-out when the grid source fails.
    if max_cities is not None and (type(max_cities) is not int or max_cities < 0):
        raise ValueError("max_cities must be a nonnegative integer or None")
    limit = min(max_cities if max_cities is not None else DEFAULT_CITY_LIMIT, MAX_NETWORK_CITIES)
    scan_date = scan_date if scan_date is not None else datetime.now(timezone.utc).date()
    if type(scan_date) is not date:
        raise ValueError("scan_date must be a UTC calendar date")
    qualified = _qualified_watchlist(rows, canonical_order=True)
    if selection is not None:
        chosen = _qualified_watchlist(selection, canonical_order=False)
        if len(chosen) != len(selection) or len(chosen) > limit or any(row not in qualified for row in chosen):
            raise ValueError("rainfall_network_selection_invalid")
        return chosen
    count = len(qualified)
    if not count or not limit:
        return []
    if count <= limit:
        return qualified
    start = (scan_date.toordinal() * limit) % count
    return [qualified[(start + offset) % count] for offset in range(limit)]


def fetch_daily_precip(
    cities: list[Mapping[str, Any]] | None = None,
    *,
    target_date: date | None = None,
    product: str = "late",
    max_cities: int | None = DEFAULT_CITY_LIMIT,
    max_workers: int | None = DEFAULT_MAX_WORKERS,
    strict: bool = False,
    today: date | None = None,
    trace: RainfallOpportunityTrace | None = None,
    network_selection: list[Mapping[str, Any]] | None = None,
    access_backoff: Mapping[str, Any] | None = None,
    discovery_out: dict | None = None,
) -> list[CityPrecipReading]:
    """Fetch point daily precipitation for monitored cities (R-03 chained).

    Tries the primary GESDISC-family path first; on a primary fetch failure
    (NOT a deliberate skip — missing EARTHDATA_TOKEN propagates ``SourceSkipped``
    and never substitutes), falls through to the Open-Meteo model witness, whose
    readings are tagged ``source_leg="open_meteo"`` and later graded
    ``model_fallback``. Downloaded grids inspect the entire qualified watchlist;
    ``max_cities`` caps only per-city network paths, up to MAX_NETWORK_CITIES.
    Observed-only editorial scope keeps the NASA paths but never requests the
    forecast witness; primary failures retain their ordinary failure handling.
    Return shape is unchanged.
    """
    # One sampling date for both legs even if the primary crosses midnight or
    # walks back to an older available grid. No durable cursor or extra request.
    today = today if today is not None else datetime.now(timezone.utc).date()
    # A trace is passed on only when supplied, so untraced call shapes are unchanged.
    observe: dict[str, Any] = {} if trace is None else {"trace": trace}
    if network_selection is not None:
        observe["network_selection"] = network_selection
    if trace is not None:
        trace.begin(cities, today=today, product=product, max_cities=max_cities,
                    max_workers=max_workers, target_date=target_date)

    primary_extra: dict[str, Any] = {"access_backoff": access_backoff} if access_backoff else {}
    if discovery_out is not None:
        discovery_out.clear()
        primary_extra["discovery_out"] = discovery_out

    def primary() -> list[CityPrecipReading]:
        return _fetch_daily_precip_primary(
            cities,
            target_date=target_date,
            product=product,
            max_cities=max_cities,
            max_workers=max_workers,
            strict=strict,
            today=today,
            **observe,
            **primary_extra,
        )

    def witness() -> list[CityPrecipReading]:
        return _fetch_precip_open_meteo(cities, max_cities=max_cities, today=today, **observe)

    from src.editorial.observed_scope import enabled as observed_only_enabled

    try:
        readings = primary() if observed_only_enabled() else with_witness(
            primary, witness, source_key="gpm_imerg", leg_label="open_meteo"
        )
    except SourceSkipped as exc:
        if discovery_out is not None:
            discovery_out.clear()
        if trace is not None:
            trace.finish("skipped", exc=exc)
        raise
    except (SourceFetchError, requests.RequestException) as exc:
        if discovery_out is not None:
            discovery_out.clear()
        if trace is not None:
            trace.finish("failed", exc=exc)
        if strict:
            raise SourceFetchError(f"GPM IMERG fetch failed: {exc}") from exc
        return []
    if trace is not None:
        served = "witness_served" if source_leg_of(readings) == "open_meteo" else "primary_served"
        trace.finish(served if readings else "empty", readings)
    if discovery_out is not None and source_leg_of(readings) == "open_meteo":
        discovery_out.clear()
    return readings


def _fetch_daily_precip_primary(
    cities: list[Mapping[str, Any]] | None = None,
    *,
    target_date: date | None = None,
    product: str = "late",
    max_cities: int | None = DEFAULT_CITY_LIMIT,
    max_workers: int | None = DEFAULT_MAX_WORKERS,
    strict: bool = False,
    today: date | None = None,
    trace: RainfallOpportunityTrace | None = None,
    network_selection: list[Mapping[str, Any]] | None = None,
    access_backoff: Mapping[str, Any] | None = None,
    discovery_out: dict | None = None,
    grid_only: bool = False,
) -> list[CityPrecipReading]:
    """Primary GESDISC-family daily precip fetch (grid chain then OPeNDAP).

    Grid results retain input order; bounded remote results retain the canonical
    daily selection order regardless of worker completion order. Missing credentials
    skip in non-strict mode; strict mode raises so smoke tests can fail loud.
    An exact completed-day grid reread requires a grid frame. Point readings
    cannot verify its retained cell evidence.
    """

    if grid_only and (cities != [] or target_date is None or discovery_out is None or not strict):
        raise ValueError("grid reread requires a strict exact-date frame request")
    observe: dict[str, Any] = {} if trace is None else {"trace": trace}
    if discovery_out is not None:
        discovery_out.clear()
        observe["discovery_out"] = discovery_out
    token = os.environ.get("EARTHDATA_TOKEN", "")
    if not token:
        print("[gpm_imerg] EARTHDATA_TOKEN not configured — skipping")
        if trace is not None:
            trace.gate("credential_not_configured")
        if strict:
            raise SourceSkipped("EARTHDATA_TOKEN is not configured")
        return []

    # Introspection is only an early refusal, never authentication proof. An
    # opaque/future-dated token still needs the real endpoint to establish access.
    expiry = decode_jwt_exp(token)
    if expiry is not None and expiry <= datetime.now(timezone.utc):
        if trace is not None:
            trace.gate("credential_expired")
        raise SourceFetchError(
            f"EARTHDATA_TOKEN expired at {expiry.isoformat()}; renew the credential before GPM collection"
        )
    # A refused credential is retried only on the bounded schedule in
    # src.data.source_access; until then no request is sent.
    if access_backoff:
        if trace is not None:
            trace.gate("credential_refused_backoff")
        raise SourceFetchError(
            "Earthdata refused this credential at "
            f"{access_backoff.get('refused_at')}; next attempt after {access_backoff.get('next_attempt_after')} "
            "unless the credential is renewed (no request sent)"
        )

    # Grid sources download the daily file once and subset locally. On any
    # failure they raise _GridFetchUnavailable and we fall through to the next
    # configured grid source, then finally the legacy OPeNDAP per-city path, so
    # alternate feeds can never regress gpm.
    lookup_start = _default_start_date() if target_date is None and product.lower() == "late" else None
    source = _gpm_source()
    grid_chain = _gpm_grid_source_chain(source)
    all_grid_legs_refused = bool(grid_chain)
    frame_holds: set[str] = set()
    for chain_index, grid_source in enumerate(grid_chain, start=1):
        try:
            readings = _fetch_daily_precip_grid(
                grid_source,
                cities,
                target_date=target_date,
                lookup_start=lookup_start,
                product=product,
                max_cities=max_cities,
                token=token,
                today=today,
                **observe,
            )
            print(
                f"[gpm] grid source {grid_source} served "
                f"(chain position {chain_index})",
                flush=True,
            )
            return readings
        except _GridFetchUnavailable as exc:
            if grid_only:
                failure = exc.__cause__
                all_grid_legs_refused &= isinstance(failure, _GridTransient) and failure.diagnostic == "http_access_refused"
                if isinstance(exc, _GridFrameHeld):
                    frame_holds.add(exc.code)
                elif isinstance(failure, _GridParseError):
                    frame_holds.add("rainfall_grid_frame_unqualified")
                continue
            next_path = grid_chain[chain_index] if chain_index < len(grid_chain) else "opendap"
            print(
                f"[gpm_imerg] {grid_source} grid path unavailable ({exc}); "
                f"falling back to {next_path}",
                flush=True,
            )

    if grid_only:
        if frame_holds:
            from src.data.rainfall_grid import GridHeld

            code = next(iter(frame_holds)) if len(frame_holds) == 1 else "rainfall_grid_frame_unqualified"
            raise GridHeld(code)
        if all_grid_legs_refused:
            raise GridRecheckAccessRefused("NASA grid reread access refused")
        raise SourceFetchError("NASA grid reread unavailable")

    headers = {"Authorization": f"Bearer {token}"}
    # A point-only fallback cannot qualify a retained full-grid cell proof.
    observe.pop("discovery_out", None)
    if discovery_out is not None:
        discovery_out.clear()
    if target_date is not None:
        requested_date = target_date
    else:
        # Late keeps the grid path's starting day across its UTC cutoff.
        # Final keeps its existing per-leg host-calendar lookup.
        requested_date = _resolve_available_date(
            start_date=lookup_start or date.today() - timedelta(days=1),
            product=product,
            headers=headers,
            max_lookback=_max_lookback_days(),
            **observe,
        )
    try:
        assert_freshness(requested_date, "gpm_imerg", max_age_days=6, today=today)
    except SourceFetchError:
        if trace is not None:
            trace.stale("imerg_late_opendap", requested_date)
        raise
    rows = cities if cities is not None else load_cities()
    selected = _network_watchlist(rows, max_cities, scan_date=today, selection=network_selection)
    if trace is not None:
        trace.window("imerg_late_opendap", selected, scan_date=today, max_cities=max_cities, data_date=requested_date)
    readings_by_index: list[CityPrecipReading | None] = [None] * len(selected)
    failures = 0
    first_failure_detail: str | None = None
    failure_counts: dict[str, int] = {}
    worker_count = _bounded_worker_count(max_workers, len(selected))

    def fetch_one(index: int, city: Mapping[str, Any]) -> tuple[int, CityPrecipReading | None]:
        if trace is not None:
            trace.member("imerg_late_opendap", index, "s")
        city_name = str(city["city"])
        country = str(city["country"])
        lat = float(city["lat"])
        lon = float(city["lon"])
        mm_total = _fetch_city_precip(
            lat=lat,
            lon=lon,
            target_date=requested_date,
            product=product,
            headers=headers,
        )
        if mm_total is None:
            if trace is not None:
                trace.member("imerg_late_opendap", index, "u")
            return index, None
        if trace is not None:
            trace.member("imerg_late_opendap", index, "r")
        city_key = places.event_location_key(city_name, country, city["lat"], city["lon"])
        date_key = requested_date.isoformat()
        return index, CityPrecipReading(
            city=city_name,
            country=country,
            lat=lat,
            lon=lon,
            date=date_key,
            mm_total=mm_total,
            source_product=product,
            event_id=f"gpm_imerg_{city_key}_{date_key}",
        )

    def handle_failure(exc: Exception) -> None:
        nonlocal failures, first_failure_detail
        failures += 1
        failure_signature = _failure_signature(exc)
        failure_counts[failure_signature] = failure_counts.get(failure_signature, 0) + 1
        if first_failure_detail is None:
            first_failure_detail = _diagnose_city_failure(exc)
            print(
                f"[gpm_imerg] first per-city failure: {first_failure_detail}",
                flush=True,
            )
        if strict and cities is not None and len(selected) == 1:
            raise SourceFetchError(
                f"GPM IMERG city fetch failed: {first_failure_detail}"
            ) from exc
        if strict and _is_auth_failure(exc):
            raise SourceFetchError(
                f"GPM IMERG city fetch failed after {failures} failed: "
                f"{first_failure_detail}"
            ) from exc
        if strict and failure_counts[failure_signature] >= STRICT_REPEATED_FAILURE_LIMIT:
            raise SourceFetchError(
                f"GPM IMERG fetch hit {failure_counts[failure_signature]} "
                f"repeated {failure_signature} failures for "
                f"{requested_date.isoformat()}; first error: "
                f"{first_failure_detail}"
            ) from exc

    # Strict mode probes the first few cities serially so broken auth or a
    # provider-wide outage fails fast before the scheduled job fans out.
    probe_count = min(len(selected), STRICT_REPEATED_FAILURE_LIMIT) if strict else 0
    for index, city in enumerate(selected[:probe_count]):
        try:
            idx, reading = fetch_one(index, city)
        except (KeyError, TypeError, ValueError, requests.RequestException) as exc:
            if trace is not None:
                trace.member("imerg_late_opendap", index, "f", exc)
            handle_failure(exc)
            continue
        readings_by_index[idx] = reading

    remaining = list(enumerate(selected[probe_count:], start=probe_count))
    if worker_count <= 1:
        for index, city in remaining:
            try:
                idx, reading = fetch_one(index, city)
            except (KeyError, TypeError, ValueError, requests.RequestException) as exc:
                if trace is not None:
                    trace.member("imerg_late_opendap", index, "f", exc)
                handle_failure(exc)
                continue
            readings_by_index[idx] = reading
    elif remaining:
        executor = ThreadPoolExecutor(max_workers=min(worker_count, len(remaining)))
        try:
            futures = {
                submit_in_context(executor, fetch_one, index, city): index
                for index, city in remaining
            }
            for future in as_completed(futures):
                try:
                    idx, reading = future.result()
                except (KeyError, TypeError, ValueError, requests.RequestException) as exc:
                    if trace is not None:
                        trace.member("imerg_late_opendap", futures[future], "f", exc)
                    handle_failure(exc)
                    continue
                readings_by_index[idx] = reading
        finally:
            # Once we've decided to fail (handle_failure raised), don't block on
            # the rest of the doomed fan-out. A plain `with ThreadPoolExecutor()`
            # exits via shutdown(wait=True), which runs every queued city fetch
            # to completion — so an intermittent NASA outage burned ~28 min
            # finishing all 75 doomed fetches after the strict failure limit
            # already tripped. Cancel pending futures and don't wait on in-flight
            # ones; the source fails immediately and the orphaned fetches die on
            # their own timeout. On the success path nothing is pending, so this
            # is a no-op.
            executor.shutdown(wait=False, cancel_futures=True)

    readings = [reading for reading in readings_by_index if reading is not None]
    if trace is not None:
        trace.leg_result("imerg_late_opendap", "served" if readings else "no_readings")
    if strict and not readings:
        detail = (
            f"; first error: {first_failure_detail}"
            if first_failure_detail
            else ""
        )
        raise SourceFetchError(
            f"GPM IMERG fetch returned no city readings for {requested_date.isoformat()} "
            f"({failures} failed){detail}"
        )
    return readings


def _bounded_worker_count(max_workers: int | None, selected_count: int) -> int:
    if selected_count <= 1:
        return 1
    if max_workers is None:
        return min(DEFAULT_MAX_WORKERS, selected_count)
    try:
        value = int(max_workers)
    except (TypeError, ValueError):
        return min(DEFAULT_MAX_WORKERS, selected_count)
    return min(max(value, 1), selected_count)


def _diagnose_city_failure(exc: Exception) -> str:
    """Short diagnostic for a per-city fetch failure: HTTP status + URL for
    HTTPError, exception type + message otherwise. The 2026-05-13 GPM-IMERG
    lane shipped (PR #116) and silently failed for 4 days with a "638 failed"
    summary that masked whether the cause was auth (401), endpoint drift
    (404), or NASA outage (5xx/Timeout). Surfacing the first failure's
    status + URL converts blind failure into one-line diagnosis.
    """
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return f"HTTP {exc.response.status_code} from {exc.response.url}"
    return f"{type(exc).__name__}: {exc}"


def _http_status(exc: Exception) -> int | None:
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return exc.response.status_code
    return None


def _is_auth_failure(exc: Exception) -> bool:
    return _http_status(exc) in {401, 403}


def _failure_signature(exc: Exception) -> str:
    status = _http_status(exc)
    if status is not None:
        return f"HTTP {status}"
    return type(exc).__name__


def _open_meteo_precip_with_agreement(lat: float, lon: float) -> float | None:
    """Return yesterday's deterministic precip (mm) for a point ONLY if the
    multi-model ensemble agrees; else None (omit the city).

    Agreement = at least ``_OPEN_METEO_AGREEMENT_MIN_MODELS`` of the requested
    models' ensemble means land within ``max(25%, 2mm)`` of the deterministic
    forecast. NWP daily precip vs satellite IMERG diverge hugely in convection;
    this filter is the honesty guard for a model-fallback reading."""
    forecast = fetch_with_retry(
        f"{_OPEN_METEO_FORECAST_URL}?latitude={lat}&longitude={lon}"
        "&daily=precipitation_sum&past_days=1&forecast_days=0&timezone=UTC",
        timeout=30,
    ).json()
    series = (forecast.get("daily") or {}).get("precipitation_sum") or []
    if not series or series[0] is None:
        return None
    forecast_mm = float(series[0])

    ensemble = fetch_with_retry(
        f"{_OPEN_METEO_ENSEMBLE_URL}?latitude={lat}&longitude={lon}"
        "&daily=precipitation_sum&past_days=1&forecast_days=0"
        f"&models={','.join(_OPEN_METEO_MODELS)}",
        timeout=30,
    ).json()
    daily = ensemble.get("daily") or {}
    tolerance = max(
        _OPEN_METEO_AGREEMENT_REL_TOL * forecast_mm, _OPEN_METEO_AGREEMENT_ABS_TOL_MM
    )
    models_in_agreement = 0
    for model in _OPEN_METEO_MODELS:
        member_values = [
            float(arr[0])
            for key, arr in daily.items()
            if key != "time"
            and model in key
            and isinstance(arr, list)
            and arr
            and arr[0] is not None
        ]
        if not member_values:
            continue
        model_mean = sum(member_values) / len(member_values)
        if abs(model_mean - forecast_mm) <= tolerance:
            models_in_agreement += 1
    if models_in_agreement >= _OPEN_METEO_AGREEMENT_MIN_MODELS:
        return forecast_mm
    return None


def _fetch_precip_open_meteo(
    cities: list[Mapping[str, Any]] | None = None,
    *,
    max_cities: int | None = DEFAULT_CITY_LIMIT,
    today: date | None = None,
    trace: RainfallOpportunityTrace | None = None,
    network_selection: list[Mapping[str, Any]] | None = None,
) -> list[CityPrecipReading]:
    """Open-Meteo independent precip witness (R-03).

    Builds the SAME ``CityPrecipReading`` shape the primary returns, tagged
    ``source_leg="open_meteo"``, for the cities gpm scans — but only for cities
    where the ensemble agrees with the forecast (else the city is omitted). The
    event_id mirrors the primary so dedup is consistent. The detector still does
    the thresholding; this only supplies the daily readings."""
    rows = cities if cities is not None else load_cities()
    today = today if today is not None else datetime.now(timezone.utc).date()
    selected = _network_watchlist(rows, max_cities, scan_date=today, selection=network_selection)
    target_date = today - timedelta(days=1)
    date_key = target_date.isoformat()
    readings: list[CityPrecipReading] = []
    if trace is not None:
        trace.window("open_meteo_witness", selected, scan_date=today, max_cities=max_cities, data_date=target_date)
    for index, city in enumerate(selected):
        city_name = str(city["city"])
        country = str(city["country"])
        lat = float(city["lat"])
        lon = float(city["lon"])
        if trace is None:
            mm_total = _open_meteo_precip_with_agreement(lat, lon)
        else:
            trace.member("open_meteo_witness", index, "s")
            try:
                mm_total = _open_meteo_precip_with_agreement(lat, lon)
            except Exception as exc:
                trace.member("open_meteo_witness", index, "f", exc)
                trace.leg_result("open_meteo_witness", "failed")
                raise
            trace.member("open_meteo_witness", index, "o" if mm_total is None else "r")
        if mm_total is None:
            continue
        readings.append(CityPrecipReading(
            city=city_name,
            country=country,
            lat=lat,
            lon=lon,
            date=date_key,
            mm_total=mm_total,
            source_product="open_meteo",
            event_id=f"gpm_imerg_{places.event_location_key(city_name, country, city["lat"], city["lon"])}_{date_key}",
        ))
    try:
        assert_freshness(date_key, "gpm_imerg", max_age_days=6, today=today)
    except SourceFetchError:
        if trace is not None:
            trace.stale("open_meteo_witness", target_date)
        raise
    if trace is not None:
        trace.leg_result("open_meteo_witness", "served" if readings else "no_readings")
    return tag_source_leg(readings, "open_meteo")


def detect_precip_records(
    readings: list[CityPrecipReading],
    state: Mapping[str, Any] | None = None,
    *,
    record_margin_mm: float = DEFAULT_RECORD_MARGIN_MM,
    min_country_records: int = 10,
) -> list[PrecipExtremeEvent]:
    tracking = state or {}
    events: list[PrecipExtremeEvent] = []
    daily_records = tracking.get("precip_daily_records", {})
    if not isinstance(daily_records, Mapping):
        daily_records = {}

    for reading in readings:
        key = _daily_record_key(reading)
        previous = daily_records.get(key)
        previous_mm = _record_mm(previous)
        if previous_mm is not None and reading.mm_total >= previous_mm + record_margin_mm:
            events.append(PrecipExtremeEvent(
                kind="daily_record",
                location=reading.city,
                country=reading.country,
                date=reading.date,
                mm_total=reading.mm_total,
                period_days=1,
                deviation_from_record_mm=reading.mm_total - previous_mm,
                previous_record_mm=previous_mm,
                previous_record_year=_record_year(previous),
                lat=reading.lat,
                lon=reading.lon,
                city_count=None,
                sample_cities=[],
                event_id="gpm_precip_record_"
                f"{places.event_location_key(reading.city, reading.country, reading.lat, reading.lon)}_{reading.date}",
                source_leg=reading.source_leg,
                product_code=reading.source_product.lower(),
            ))

    events.extend(_detect_rolling_accumulations(readings, tracking))
    events.extend(_detect_country_events(events, min_country_records=min_country_records))
    return events


def update_precip_tracking(
    state: MutableMapping[str, Any],
    readings: Iterable[CityPrecipReading],
    *,
    max_history_days: int = PRECIP_HISTORY_DAYS,
) -> None:
    daily = state.setdefault("precip_daily_records", {})
    recent = state.setdefault("precip_recent_by_city", {})
    for reading in readings:
        daily_key = _daily_record_key(reading)
        current = daily.get(daily_key) if isinstance(daily, MutableMapping) else None
        current_mm = _record_mm(current)
        if current_mm is None or reading.mm_total > current_mm:
            daily[daily_key] = {
                "mm": reading.mm_total,
                "year": int(reading.date[:4]),
                "date": reading.date,
            }

        city_key = _city_key(reading)
        rows = recent.setdefault(city_key, [])
        if not isinstance(rows, list):
            rows = []
            recent[city_key] = rows
        rows = [row for row in rows if isinstance(row, Mapping) and row.get("date") != reading.date]
        rows.append({"date": reading.date, "mm": reading.mm_total})
        rows.sort(key=lambda row: str(row.get("date") or ""))
        recent[city_key] = rows[-max_history_days:]


def _request_timeout_s() -> float:
    """Per-request OPeNDAP timeout. Configurable via GPM_IMERG_TIMEOUT_S."""
    raw = os.environ.get("GPM_IMERG_TIMEOUT_S")
    if not raw:
        return DEFAULT_REQUEST_TIMEOUT_S
    try:
        value = float(raw)
    except ValueError:
        return DEFAULT_REQUEST_TIMEOUT_S
    return value if value > 0 else DEFAULT_REQUEST_TIMEOUT_S


def _retry_backoff_s() -> float:
    """Sleep between retry attempts. Configurable via GPM_IMERG_RETRY_BACKOFF_S.

    Tests set this to 0 to avoid real-time sleeps.
    """
    raw = os.environ.get("GPM_IMERG_RETRY_BACKOFF_S")
    if not raw:
        return DEFAULT_RETRY_BACKOFF_S
    try:
        value = float(raw)
    except ValueError:
        return DEFAULT_RETRY_BACKOFF_S
    return value if value >= 0 else DEFAULT_RETRY_BACKOFF_S


def _default_start_date() -> date:
    """First completed UTC day old enough for the Late daily lookup."""
    cutoff = datetime.now(timezone.utc) - LATE_DAILY_RELEASE_DELAY
    return cutoff.date() - timedelta(days=1)


def _max_lookback_days() -> int:
    """How many days to walk back probing for a published file.

    Configurable via GPM_IMERG_MAX_LOOKBACK_DAYS (tests bound it; ops can widen
    it if NASA's publish latency grows).
    """
    raw = os.environ.get("GPM_IMERG_MAX_LOOKBACK_DAYS")
    if not raw:
        return DEFAULT_MAX_LOOKBACK_DAYS
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_MAX_LOOKBACK_DAYS
    return value if value >= 0 else DEFAULT_MAX_LOOKBACK_DAYS


def _resolve_available_date(
    *,
    start_date: date,
    product: str,
    headers: Mapping[str, str],
    max_lookback: int,
    trace: RainfallOpportunityTrace | None = None,
) -> date:
    """Find the most recent date whose IMERG file is actually published.

    The Late daily product lags 1-2 days, so the default "yesterday" request is
    frequently a 404 — NASA has not posted it yet. That 404 is (correctly) not
    retried, so historically it silently failed the entire source. Probe one
    reference point per candidate date and step back until a file exists:

      - HTTP 200  -> published; use this date.
      - HTTP 404  -> not yet published; try the day before.
      - anything else (5xx, timeout, connection error) -> NOT a date-availability
        signal, so stop and use the current candidate; the per-city fetches retry
        and surface transient outages exactly as before.

    Walks back at most ``max_lookback`` days, then returns the oldest candidate
    (per-city fetches then fail as they did pre-fix — safe degradation, never
    worse than the old fixed-"yesterday" behavior).
    """
    timeout_s = _request_timeout_s()
    request_headers = dict(headers)
    oldest_candidate = start_date
    for offset in range(max(max_lookback, 0) + 1):
        candidate = start_date - timedelta(days=offset)
        oldest_candidate = candidate
        url = _ascii_subset_url(
            lat=_PROBE_REFERENCE_LAT,
            lon=_PROBE_REFERENCE_LON,
            target_date=candidate,
            product=product,
            variable="precipitation",
        )
        observed = {"start_date": start_date, "max_lookback": max_lookback}
        try:
            # bare-get: migrated in S-09 with GPM source-chain retry semantics.
            resp = requests.get(url, headers=request_headers, timeout=timeout_s)
            resp.raise_for_status()
            if trace is not None:
                trace.probe(candidate, "published", **observed)
            return candidate
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status == 404:
                if trace is not None:
                    trace.probe(candidate, "not_found", **observed)
                continue
            if trace is not None:
                trace.probe(candidate, "error_stopped_walkback", **observed)
            return candidate
        except requests.RequestException:
            if trace is not None:
                trace.probe(candidate, "error_stopped_walkback", **observed)
            return candidate
    return oldest_candidate


def _fetch_city_precip(
    *,
    lat: float,
    lon: float,
    target_date: date,
    product: str,
    headers: Mapping[str, str],
) -> float | None:
    """Fetch one city's daily precip from GPM IMERG OPeNDAP.

    Retries ONCE on transient errors (read timeout, connection error, 5xx).
    Persistent errors (4xx auth, 404, validation) raise immediately so the
    strict-mode probe can fail fast on real outages without burning retry
    budget on guaranteed failures.
    """
    from src.data.rainfall_grid import coordinates

    variable = "precipitation"
    url = _ascii_subset_url(
        lat=lat,
        lon=lon,
        target_date=target_date,
        product=product,
        variable=variable,
    )
    timeout_s = _request_timeout_s()
    request_headers = dict(headers)
    resp = fetch_with_retry(
        url,
        headers=request_headers,
        timeout=timeout_s,
        attempts=2,
        backoff_base=_retry_backoff_s(),
    )
    expected_cell = coordinates(_lon_index(lon), _lat_index(lat))
    value = _parse_ascii_value(resp.text, variable, expected_cell=expected_cell)
    if value is None or value <= FILL_VALUE:
        return None
    return max(value, 0.0)


def _gpm_source() -> str:
    """Resolve the configured fetch source from THEHEAT_GPM_SOURCE.

    Unknown or empty values fall back to the legacy OPeNDAP path, so a typo or a
    half-rolled-out repo var degrades safely instead of breaking the source.
    """
    raw = (os.environ.get("THEHEAT_GPM_SOURCE") or "").strip().lower()
    return raw if raw in _GPM_SOURCES else DEFAULT_GPM_SOURCE


def _gpm_grid_source_chain(source: str) -> tuple[str, ...]:
    if source == "s3":
        return ("s3", "datapool")
    if source == "datapool":
        # NASA direct S3 requires same-region AWS execution. HTTPS failure
        # cannot grant that capability to our ordinary GitHub-hosted runner.
        # Deliberate S3 selection remains available for a qualified deployment.
        return ("datapool",)
    return ()


def _imerg_collection(product: str) -> str:
    product_key = product.lower()
    if product_key == "final":
        return "GPM_3IMERGDF.07"
    if product_key == "late":
        return "GPM_3IMERGDL.07"
    raise ValueError(f"unknown GPM IMERG product: {product}")


def _imerg_filename(product: str, target_date: date) -> str:
    """The daily IMERG .nc4 filename, shared by the OPeNDAP, data-pool, and S3
    paths so the three can never drift on version letter or time suffix."""
    product_key = product.lower()
    if product_key == "final":
        return f"3B-DAY.MS.MRG.3IMERG.{target_date:%Y%m%d}-S000000-E235959.V07B.nc4"
    if product_key == "late":
        return f"3B-DAY-L.MS.MRG.3IMERG.{target_date:%Y%m%d}-S000000-E235959.V07C.nc4"
    raise ValueError(f"unknown GPM IMERG product: {product}")


def _imerg_relpath(product: str, target_date: date) -> str:
    """``<collection>/<YYYY>/<MM>/<filename>`` — the path segment under the
    shared ``GPM_L3`` root used to build both S3 keys and data-pool URLs."""
    return (
        f"{_imerg_collection(product)}/{target_date:%Y}/{target_date:%m}/"
        f"{_imerg_filename(product, target_date)}"
    )


def _ascii_subset_url(
    *,
    lat: float,
    lon: float,
    target_date: date,
    product: str,
    variable: str,
) -> str:
    product_key = product.lower()
    if product_key == "final":
        base = FINAL_OPENDAP_BASE
    elif product_key == "late":
        base = LATE_OPENDAP_BASE
    else:
        raise ValueError(f"unknown GPM IMERG product: {product}")
    filename = _imerg_filename(product, target_date)

    lon_index = _lon_index(lon)
    lat_index = _lat_index(lat)
    subset = (
        f"{variable}[0:1:0][{lon_index}:1:{lon_index}][{lat_index}:1:{lat_index}],"
        f"lat[{lat_index}:1:{lat_index}],lon[{lon_index}:1:{lon_index}]"
    )
    return f"{base}/{target_date:%Y}/{target_date:%m}/{filename}.ascii?{subset}"


def _parse_ascii_value(
    text: str, variable: str = "precipitation", *,
    expected_cell: tuple[float, float] | None = None,
) -> float | None:
    """Read one named data scalar, never an axis whose name contains the variable.

    A DAP grid may label its array ``precipitation.precipitation`` and its
    coordinates ``precipitation.lat``. Grid array selectors can name coordinate
    values (``[precipitation.time=123][precipitation.lon=-118.25]``) rather than
    integer offsets. Substring matching confuses data and coordinate fields.
    Multiple target rows or a non-scalar/non-finite value are not a point read.
    When the response names a spatial coordinate, it must match the requested
    cell center. Scalar-only responses retain their existing interpretation.
    """
    name = re.escape(variable)
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
    target = rf"(?:{name}\.)?{name}"
    spatial_map = rf"(?:{name}\.)?(lat|lon)"
    axis = rf"(?:{name}\.)?(?:time|lon|lat)={number}"
    label_pattern = re.compile(rf"{target}(?:(?:\[\d+\]){{0,3}}|(?:\[{axis}\]){{1,3}})", re.ASCII)
    map_pattern = re.compile(rf"{spatial_map}(?:\[\d+\])?", re.ASCII)
    target_start = re.compile(rf"{target}(?=\s*\[|$)")
    map_start = re.compile(rf"{spatial_map}(?=\s*\[|$)")
    numeric_pattern = re.compile(number, re.ASCII)
    expected = {} if expected_cell is None else {"lat": expected_cell[0], "lon": expected_cell[1]}

    def scalar(raw: str) -> float | None:
        raw = raw.strip().removesuffix(";").rstrip()
        if not numeric_pattern.fullmatch(raw):
            return None
        value = float(raw)
        return value if math.isfinite(value) else None

    def matches_coordinate(axis_name: str, raw: str) -> bool:
        if axis_name not in expected:
            return True
        value = scalar(raw)
        return value is not None and abs(value - expected[axis_name]) < .0001

    value: float | None = None
    for line in text.splitlines():
        label, separator, raw = line.strip().partition(",")
        label = label.strip()
        if expected and (map_match := map_start.match(label)):
            if not separator or not map_pattern.fullmatch(label) or not matches_coordinate(map_match[1], raw):
                return None
            continue
        if not separator:
            if "=" in label and target_start.match(label):
                return None
            continue
        if not label_pattern.fullmatch(label):
            # A malformed row for the requested value must not disappear just
            # because a well-formed competing row is also present.
            if target_start.match(label):
                return None
            continue
        selectors = re.findall(r"\[([^\[\]]+)\]", label)
        named = [selector.removeprefix(f"{variable}.").split("=", 1)
                 for selector in selectors if "=" in selector]
        if (len({key for key, _ in named}) != len(named)
                or any(not math.isfinite(float(number)) or not matches_coordinate(key, number)
                       for key, number in named)):
            return None
        if value is not None:
            return None
        value = scalar(raw)
        if value is None:
            return None
    return value


def _fetch_daily_precip_grid(
    source: str,
    cities: list[Mapping[str, Any]] | None,
    *,
    target_date: date | None,
    lookup_start: date | None,
    product: str,
    max_cities: int | None,
    token: str,
    today: date | None = None,
    trace: RainfallOpportunityTrace | None = None,
    discovery_out: dict | None = None,
) -> list[CityPrecipReading]:
    """Download the daily IMERG grid once (via ``source``) and subset every
    qualified monitored city locally, independent of the per-city network cap.
    Raises _GridFetchUnavailable on grid failure so the caller can fall back
    to the bounded OPeNDAP per-city path.
    """
    rows = cities if cities is not None else load_cities()
    selected = _qualified_watchlist(rows)
    observe: dict[str, Any] = {} if trace is None else {"trace": trace}
    leg = _GRID_TRACE_LEGS.get(source, "")
    discovered: dict = {}
    try:
        if target_date is not None:
            resolved_date = target_date
            if trace is not None:
                trace.grid_begin(source, start_date=None, max_lookback=None)
            try:
                grid_bytes = _fetch_grid_bytes(
                    source, target_date=resolved_date, product=product, token=token
                )
            except (_GridNotFound, _GridTransient) as exc:
                if trace is not None:
                    trace.grid_candidate(source, resolved_date, _grid_outcome(exc))
                raise
            if trace is not None:
                trace.grid_candidate(source, resolved_date, "downloaded")
        else:
            resolved_date, grid_bytes = _fetch_grid_with_walkback(
                source,
                start_date=lookup_start or date.today() - timedelta(days=1),
                product=product,
                token=token,
                max_lookback=_max_lookback_days(),
                **observe,
            )
        readings = _subset_grid(
            grid_bytes, selected, resolved_date=resolved_date, product=product,
            **({"discovery_out": discovered} if discovery_out is not None else {}),
        )
    except (_GridNotFound, _GridTransient, _GridParseError) as exc:
        if trace is not None:
            trace.leg_result(leg, "unavailable", _grid_failure_reason(exc))
        raise _GridFetchUnavailable(str(exc)) from exc
    if trace is not None:
        trace.grid_inspected(source, resolved_date, readings)
    if not readings and discovered.get("status") != "qualified":
        if trace is not None:
            trace.leg_result(leg, "unavailable", "zero_readings")
        message = f"0 city readings parsed from {source} grid for {resolved_date.isoformat()}"
        if discovered.get("status") == "held":
            raise _GridFrameHeld(message, discovered.get("hold_code", "rainfall_grid_frame_unqualified"))
        raise _GridFetchUnavailable(message)
    try:
        assert_freshness(resolved_date, "gpm_imerg", max_age_days=6, today=today)
    except SourceFetchError:
        if trace is not None:
            trace.stale(leg, resolved_date)
        raise
    if trace is not None:
        trace.leg_result(leg, "served")
    if discovery_out is not None:
        discovery_out.update(discovered)
    return readings


def _grid_outcome(exc: Exception) -> str:
    """Fixed trace label for a grid failure class; never its message."""
    if isinstance(exc, _GridNotFound):
        return "not_found"
    if isinstance(exc, _GridTransient):
        return "transient"
    return "parse_error"


def _grid_failure_reason(exc: Exception) -> str:
    """Finite observation labels; candidate counts retain their coarse outcomes.

    Incident/backoff policy deliberately keeps its existing broad classifications.
    A refusal is not proof of an expired token; an HTML prefix is not proof of a
    login page or a migrated endpoint.
    """
    if isinstance(exc, _GridTransient) and exc.diagnostic == "http_access_refused":
        return "http_access_refused"
    if isinstance(exc, _GridParseError) and exc.diagnostic in {
        "html_payload", "unrecognized_payload", "hdf_payload_unreadable"
    }:
        return exc.diagnostic
    return _grid_outcome(exc)


def _unreadable_grid_reason(payload: bytes) -> str:
    """Classify already-read bytes only AFTER h5py refused the container.

    HDF5 signatures may follow a user block (0,512,1024,2048,...); arbitrary
    user-block content must not be mistaken for an HTML response. These labels
    do not validate a file or distinguish truncation from other HDF failures.
    """
    signature = b"\x89HDF\r\n\x1a\n"
    offset = 0
    while offset + len(signature) <= len(payload):
        if payload[offset:offset + len(signature)] == signature:
            return "hdf_payload_unreadable"
        offset = 512 if offset == 0 else offset * 2
    # Bound the prefix work and never retain or print any of it.
    prefix = payload[:256].removeprefix(b"\xef\xbb\xbf").lstrip().lower()
    if re.match(rb"(?:<!doctype\s+html(?:\s|>)|<html(?:\s|>))", prefix):
        return "html_payload"
    return "unrecognized_payload"


def _fetch_grid_with_walkback(
    source: str,
    *,
    start_date: date,
    product: str,
    token: str,
    max_lookback: int,
    trace: RainfallOpportunityTrace | None = None,
) -> tuple[date, bytes]:
    """Walk back from ``start_date`` downloading the first published grid.

    The Late product lags 1-2 days, so the most recent file is usually
    yesterday's. A not-found candidate steps back; a transient error stops the
    walk (it is not a date-availability signal) and propagates so we fall back
    rather than masking an outage as 'no data'.
    """
    oldest_probed: date | None = None
    if trace is not None:
        trace.grid_begin(source, start_date=start_date, max_lookback=max_lookback)
    for offset in range(max(max_lookback, 0) + 1):
        candidate = start_date - timedelta(days=offset)
        oldest_probed = candidate
        try:
            grid = _fetch_grid_bytes(
                source, target_date=candidate, product=product, token=token
            )
        except _GridNotFound:
            if trace is not None:
                trace.grid_candidate(source, candidate, "not_found")
            continue
        except _GridTransient:
            if trace is not None:
                trace.grid_candidate(source, candidate, "transient")
            raise
        if trace is not None:
            trace.grid_candidate(source, candidate, "downloaded")
        return candidate, grid
    raise _GridNotFound(
        f"no published {source} grid within {max(max_lookback, 0) + 1} days back "
        f"from {start_date.isoformat()}"
        + (f" (oldest probed {oldest_probed.isoformat()})" if oldest_probed else "")
    )


def _fetch_grid_bytes(
    source: str, *, target_date: date, product: str, token: str
) -> bytes:
    if source == "datapool":
        return _fetch_grid_bytes_datapool(
            target_date=target_date, product=product, token=token
        )
    if source == "s3":
        return _fetch_grid_bytes_s3(
            target_date=target_date, product=product, token=token
        )
    raise ValueError(f"grid fetch not supported for source: {source}")


def _datapool_response_context(resp: requests.Response) -> str:
    """Fixed metadata labels only; no body, URL, header value or account proof."""
    status = media = destination = redirects = "unknown"
    # Real requests responses store these as ordinary attributes. Do not invoke
    # arbitrary adapter properties merely to produce optional diagnostics.
    if type(resp) is not requests.Response:
        return f"status={status} media={media} destination={destination} redirects={redirects}"
    fields = vars(resp)
    code = fields.get("status_code")
    if type(code) is int and 100 <= code <= 599:
        status = str(code)
    headers = fields.get("headers")
    if headers is not None and type(headers) in (dict, requests.structures.CaseInsensitiveDict):
        try:
            value = headers.get("Content-Type", headers.get("content-type"))
            if "Content-Type" not in headers and "content-type" not in headers:
                media = "missing"
            elif type(value) is str and len(value) <= 256 and not re.search(r"[\x00-\x08\x0a-\x1f\x7f]", value):
                mime = value.partition(";")[0].strip(" \t").lower()
                media = {"text/html": "html", "application/x-netcdf": "netcdf",
                         "application/netcdf": "netcdf", "application/x-hdf5": "hdf",
                         "application/x-hdf": "hdf", "application/octet-stream": "octet_stream"}.get(mime, "other")
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
    url = fields.get("url")
    if type(url) is str and 0 < len(url) <= 4096 and not re.search(r"[\x00-\x20\x7f]", url):
        try:
            parts = urlsplit(url)
            destination = ({"data.gesdisc.earthdata.nasa.gov": "datapool",
                            "gpm1.gesdisc.eosdis.nasa.gov": "opendap",
                            "urs.earthdata.nasa.gov": "earthdata_login"}.get(parts.hostname or "", "other")
                           if parts.scheme == "https" and "@" not in parts.netloc and parts.port in (None, 443) else "other")
        except (TypeError, ValueError, UnicodeError):
            pass
    history = fields.get("history")
    if type(history) is list and len(history) <= 30:
        redirects = str(len(history))
    return f"status={status} media={media} destination={destination} redirects={redirects}"


class _DatapoolSession(requests.Session):
    """Own the configured token; never discover netrc or proxy credentials."""

    def __init__(self) -> None:
        super().__init__()
        self.trust_env = False


def _fetch_grid_bytes_datapool(*, target_date: date, product: str, token: str) -> bytes:
    """GET the daily .nc4 from the GES DISC data pool (authenticated HTTPS).

    This host (data.gesdisc.earthdata.nasa.gov) is distinct from the overloaded
    gpm1.gesdisc OPeNDAP host, so it escapes the per-cell subset-compute load
    with no AWS dependency.
    """
    url = f"{DATAPOOL_BASE}/{_imerg_relpath(product, target_date)}"
    timeout_s = _request_timeout_s()
    try:
        # Preserve the existing request/status path without ambient auth lookup.
        with _DatapoolSession() as session:
            resp = session.get(
                url, headers={"Authorization": f"Bearer {token}"}, timeout=timeout_s
            )
    except (requests.ConnectionError, requests.Timeout) as exc:
        raise _GridTransient(f"datapool connection error: {exc}") from exc
    try:
        print(f"[gpm_imerg] datapool response context: {_datapool_response_context(resp)}")
    except Exception:
        # Optional metadata or log failure must not change request outcomes.
        pass
    if resp.status_code == 404:
        raise _GridNotFound(f"datapool 404 for {url}")
    if resp.status_code in (401, 403):
        raise _GridTransient(f"datapool auth error HTTP {resp.status_code} for {url}",
                             diagnostic="http_access_refused")
    if resp.status_code >= 500:
        raise _GridTransient(f"datapool HTTP {resp.status_code} for {url}")
    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        raise _GridTransient(f"datapool HTTP error: {exc}") from exc
    return resp.content


def _fetch_grid_bytes_s3(*, target_date: date, product: str, token: str) -> bytes:
    """GetObject the daily .nc4 from the GES DISC cumulus S3 bucket using
    temporary credentials minted from the Earthdata token.

    boto3 is imported lazily so a missing dependency degrades to the fallback
    chain rather than breaking module import or the default OPeNDAP path.
    """
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError as exc:  # pragma: no cover - exercised only without boto3
        raise _GridTransient(f"boto3 not installed: {exc}") from exc

    try:
        creds = get_s3_credentials(token)
    except (requests.RequestException, ValueError) as exc:
        raise _GridTransient(f"s3 credential mint failed: {exc}") from exc

    key = f"{S3_PREFIX}/{_imerg_relpath(product, target_date)}"
    client = boto3.client(
        "s3",
        region_name=S3_REGION,
        aws_access_key_id=creds.access_key_id,
        aws_secret_access_key=creds.secret_access_key,
        aws_session_token=creds.session_token,
    )
    try:
        response = client.get_object(Bucket=S3_BUCKET, Key=key)
        return bytes(response["Body"].read())
    except ClientError as exc:
        meta = getattr(exc, "response", {}) or {}
        status = meta.get("ResponseMetadata", {}).get("HTTPStatusCode")
        code = str(meta.get("Error", {}).get("Code", ""))
        # Permission/region denial is not evidence of an unpublished date.
        # A missing bucket also cannot be repaired by trying yesterday's key.
        if status in (401, 403) or code in {"403", "AccessDenied", "ExpiredToken", "InvalidAccessKeyId"}:
            raise _GridTransient("s3 credential or region access failure; date probing stopped") from exc
        if code in {"404", "NoSuchKey"} or (status == 404 and code in {"", "NotFound"}):
            raise _GridNotFound(f"s3 {code or status} for {key}") from exc
        raise _GridTransient(f"s3 ClientError {code or status} for {key}") from exc
    except BotoCoreError as exc:
        raise _GridTransient(f"s3 BotoCoreError: {exc}") from exc


def _subset_grid(
    grid_bytes: bytes,
    cities: Sequence[Mapping[str, Any]],
    *,
    resolved_date: date,
    product: str,
    discovery_out: dict | None = None,
) -> list[CityPrecipReading]:
    """Parse a daily IMERG grid and extract each city's precip via the same
    lat/lon index math the OPeNDAP path uses. Fill-value cells become skips,
    exactly as the per-city path returns None for them.
    """
    try:
        import h5py
    except ImportError as exc:  # pragma: no cover - exercised only without h5py
        raise _GridParseError(f"h5py not installed: {exc}") from exc

    try:
        with h5py.File(io.BytesIO(grid_bytes), "r") as handle:
            dataset = _find_precip_dataset(handle)
            # Bound allocation before materialization, including malformed
            # sparse/compressed inputs. Existing valid numeric city frames keep
            # their extraction behavior and do not require new discovery fields.
            if (dataset.shape != (1, LON_CELLS, LAT_CELLS)
                    or dataset.dtype.kind not in "fiu" or dataset.dtype.itemsize > 8
                    or dataset.is_virtual or dataset.external):
                raise _GridParseError("unexpected precipitation grid shape or numeric dtype")
            grid = dataset[...]
            if discovery_out is not None:
                from src.data import rainfall_grid, rainfall_grid_scan
                try:
                    result = rainfall_grid_scan.scan(handle, dataset, grid, grid_bytes,
                                                     day=resolved_date, product=product)
                except (rainfall_grid.GridHeld, OSError, ValueError, TypeError, KeyError) as exc:
                    # A minimal/legacy city frame can still serve registered
                    # points; missing proof cannot nominate a new grid report.
                    result = {"schema": "theheat.imerg-grid-discovery/v1", "status": "held",
                              "reason": "rainfall_grid_frame_unqualified", "rows": []}
                    if (type(exc) is rainfall_grid.GridHeld and len(exc.args) == 1
                            and type(exc.args[0]) is str and exc.args[0] in GRID_DISCOVERY_HOLD_CODES):
                        result["hold_code"] = exc.args[0]
                discovery_out.update(result)
    except OSError as exc:
        reason = _unreadable_grid_reason(grid_bytes)
        raise _GridParseError(f"could not open IMERG grid: {reason}", diagnostic=reason) from exc

    if grid.shape != (1, LON_CELLS, LAT_CELLS):
        raise _GridParseError(
            f"unexpected precipitation grid shape {tuple(grid.shape)}; "
            f"expected (1, {LON_CELLS}, {LAT_CELLS})"
        )

    date_key = resolved_date.isoformat()
    readings: list[CityPrecipReading] = []
    for city in _qualified_watchlist(cities):
        try:
            city_name = str(city["city"])
            country = str(city["country"])
            lat = float(city["lat"])
            lon = float(city["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        value = float(grid[0, _lon_index(lon), _lat_index(lat)])
        if not math.isfinite(value) or value < 0:
            continue
        readings.append(
            CityPrecipReading(
                city=city_name,
                country=country,
                lat=lat,
                lon=lon,
                date=date_key,
                mm_total=value,
                source_product=product,
                event_id=f"gpm_imerg_{places.event_location_key(city_name, country, city["lat"], city["lon"])}_{date_key}",
            )
        )
    return readings


def _find_precip_dataset(handle: Any) -> Any:
    """Locate the ``precipitation`` dataset whether the file keeps it at the root
    or under a ``Grid`` group (IMERG HDF5 layout has varied across products)."""
    import h5py

    for path in ("precipitation", "Grid/precipitation"):
        # HDF links may name files outside these downloaded bytes. Refuse
        # before resolving/materializing them, including a linked parent group.
        parts = path.split("/")
        for length in range(1, len(parts) + 1):
            link = handle.get("/".join(parts[:length]), getlink=True)
            if link is not None and not isinstance(link, h5py.HardLink):
                raise _GridParseError("linked precipitation dataset is not retained in this grid")
        node = handle.get(path)
        if isinstance(node, h5py.Dataset):
            return node

    found: list[Any] = []

    def _visit(name: str, obj: Any) -> None:
        if isinstance(obj, h5py.Dataset) and name.rsplit("/", 1)[-1] == "precipitation":
            found.append(obj)

    handle.visititems(_visit)
    if found:
        return found[0]
    raise _GridParseError("no 'precipitation' dataset found in IMERG grid")


def _lon_index(lon: float) -> int:
    normalized = ((lon + 180.0) % 360.0) - 180.0
    index = int(round((normalized + 179.95) / GRID_STEP_DEGREES))
    return min(max(index, 0), LON_CELLS - 1)


def _lat_index(lat: float) -> int:
    index = int(round((lat + 89.95) / GRID_STEP_DEGREES))
    return min(max(index, 0), LAT_CELLS - 1)


def _accumulation_day(value: object) -> date | None:
    if not isinstance(value, str) or len(value) != 10:
        return None
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return None
    return day if day.isoformat() == value else None


def _accumulation_amount(value: object) -> int | float | None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    try:
        finite = math.isfinite(value)
    except OverflowError:
        return None
    return value if finite and value >= 0 else None


def _detect_rolling_accumulations(
    readings: list[CityPrecipReading],
    state: Mapping[str, Any],
) -> list[PrecipExtremeEvent]:
    recent_by_city = state.get("precip_recent_by_city", {})
    if not isinstance(recent_by_city, Mapping):
        recent_by_city = {}

    endpoints: dict[tuple[str, date], tuple[CityPrecipReading, int | float | None]] = {}
    for reading in readings:
        end = _accumulation_day(reading.date)
        if end is None:
            continue
        endpoint_key = (_city_key(reading), end)
        current = _accumulation_amount(reading.mm_total)
        if prior := endpoints.get(endpoint_key):
            first_reading, prior_amount = prior
            if reading != first_reading or current != prior_amount:
                endpoints[endpoint_key] = first_reading, None
        else:
            endpoints[endpoint_key] = reading, current

    events: list[PrecipExtremeEvent] = []
    thresholds = {3: 150.0, 7: 300.0}
    for (city_key, end), (reading, current) in endpoints.items():
        if current is None:
            continue
        prior_rows = recent_by_city.get(city_key, [])
        if not isinstance(prior_rows, (list, tuple)):
            continue
        days: dict[date, int | float | None] = {end: current}
        for row in prior_rows:
            if not isinstance(row, Mapping):
                continue
            day = _accumulation_day(row.get("date"))
            # A fallback may serve an older day than a previous run. A
            # retained reading for its same endpoint must agree.
            if day is None or day > end:
                continue
            amount = _accumulation_amount(row.get("mm"))
            # A day with unusable or conflicting amounts stays unknown even
            # if subsequent rows repeat one of the original amounts.
            days[day] = amount if day not in days or days[day] == amount else None
        for period_days, threshold_mm in thresholds.items():
            first = end.toordinal() - period_days + 1
            if first < 1:
                continue
            window = [amount for ordinal in range(first, end.toordinal() + 1)
                      if (amount := days.get(date.fromordinal(ordinal))) is not None]
            if len(window) != period_days:
                continue
            total = sum(float(amount) for amount in window)
            if not math.isfinite(total) or total < threshold_mm:
                continue
            # Repeated-value guard (#372): withhold identical rounded daily
            # totals in a potentially extreme window pending source verification.
            if len({round(amount, 2) for amount in window}) == 1:
                print(
                    f"[gpm] accumulation withheld: {reading.country}:{reading.city} "
                    f"has repeated rounded estimates over {period_days} days; source verification required"
                )
                continue
            events.append(PrecipExtremeEvent(
                kind="multi_day_accumulation",
                location=reading.city,
                country=reading.country,
                date=reading.date,
                mm_total=total,
                period_days=period_days,
                # A threshold crossing is NOT a record: record fields stay
                # None so the writer can never mint "above the previous 7-day
                # record of 300.0 mm" from a static trigger (#372). The
                # threshold rides its own field.
                deviation_from_record_mm=None,
                previous_record_mm=None,
                previous_record_year=None,
                alert_threshold_mm=threshold_mm,
                lat=reading.lat,
                lon=reading.lon,
                city_count=None,
                sample_cities=[],
                event_id=f"gpm_precip_{period_days}d_"
                f"{places.event_location_key(reading.city, reading.country, reading.lat, reading.lon)}_{reading.date}",
                source_leg=reading.source_leg,
                product_code=reading.source_product.lower(),
            ))
    return events


def _detect_country_events(
    events: list[PrecipExtremeEvent],
    *,
    min_country_records: int,
) -> list[PrecipExtremeEvent]:
    by_country_day: dict[tuple[str, str], list[PrecipExtremeEvent]] = {}
    products_by_country_day: dict[tuple[str, str], set[tuple[str | None, str | None]]] = {}
    seen_place_days: set[tuple[str, str]] = set()
    for event in events:
        if event.kind == "daily_record" and event.country:
            country_day = (places.country_key(event.country), event.date)
            products_by_country_day.setdefault(country_day, set()).add((event.product_code, event.source_leg))
            place = places.resolve_place(event.location, event.country, event.lat, event.lon)["place_id"]
            place_day = (place, event.date)
            if place_day in seen_place_days:
                continue
            seen_place_days.add(place_day)
            by_country_day.setdefault(country_day, []).append(event)

    country_events: list[PrecipExtremeEvent] = []
    for (country, day), group in by_country_day.items():
        if len(group) < min_country_records or len(products_by_country_day[(country, day)]) != 1:
            continue
        leader = max(group, key=lambda event: event.mm_total)
        sample_cities = [event.location for event in group[:12]]
        country_events.append(PrecipExtremeEvent(
            kind="country_precip_event",
            location=leader.country,
            country=leader.country,
            date=day,
            mm_total=max(event.mm_total for event in group),
            period_days=1,
            deviation_from_record_mm=None,
            previous_record_mm=None,
            previous_record_year=None,
            lat=leader.lat,
            lon=leader.lon,
            city_count=len(group),
            sample_cities=sample_cities,
            event_id=f"gpm_precip_country_{_safe_key(country)}_{day}",
            source_leg=leader.source_leg,
            product_code=leader.product_code,
        ))
    return country_events


def _record_mm(record: object) -> float | None:
    if not isinstance(record, Mapping):
        return None
    raw = record.get("mm")
    if isinstance(raw, (int, float)):
        return float(raw)
    return None


def _record_year(record: object) -> int | None:
    if not isinstance(record, Mapping):
        return None
    raw = record.get("year")
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and raw.isdigit():
        return int(raw)
    return None


def _city_key(reading: CityPrecipReading) -> str:
    return f"precip:{reading.source_product}:" + places.event_location_key(reading.city, reading.country, reading.lat, reading.lon)


def _daily_record_key(reading: CityPrecipReading) -> str:
    month_day = reading.date[5:]
    return f"{_city_key(reading)}:{month_day}"


def _safe_key(value: str) -> str:
    key = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return key or "unknown"
