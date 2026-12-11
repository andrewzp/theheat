"""Observed regional temperature from national-service packets (AEMET, IMD, SAWS).

No adapter here fetches anything. Each one parses an owner-supplied packet
(provider bytes plus the access/schema contract that came with them) into the
existing typed temperature evidence (``temperature_evidence``) or a hold named
for that adapter. Missing access for one service never means "global
unavailable", and no station value, archive or comparator is invented.

Rules kept here:

- Station admission joins the source station to the existing place registry.
  An ambiguous name/alias/point refuses; a station near a registered city is its
  own coordinate-specific point, never that city.
- The source calendar day stays the observation day. Without documented
  interval evidence it is not converted into a UTC midnight-to-midnight window;
  retrieval time is never observation time.
- QC-flagged, missing and unit-incompatible values are exclusions, recorded.
- A record claim needs the scoped GHCN comparator warrant
  (``ghcn.record_comparison_qualified``) for the same station/variable/date.
  National-service values otherwise permit value/absolute-band wording only.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
import csv
import hashlib
import io
import json
import math
import re
from typing import Any

from src.data import places
from src.data.temperature_evidence import fingerprint

PACKET_SCHEMA = "theheat.regional-observation-packet/v1"
EVIDENCE_DOMAIN = "temperature"
EVENT_PREFIX = "regional_observed_"
MAX_PAYLOAD_BYTES = 4 * 1024 * 1024
MAX_STATIONS = 512
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,31}\Z")
_AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z\Z")


@dataclass(frozen=True)
class AdapterSpec:
    adapter_id: str
    country_codes: tuple[str, ...]
    region: str
    source_product: str
    schema_status: str  # "provider_documented" or "owner_contract_required"
    access_hold: str
    owner_action: str
    max_lag_days: int


ADAPTERS: dict[str, AdapterSpec] = {
    "aemet": AdapterSpec(
        "aemet", ("ES",), "europe_spain", "aemet-opendata-climatological-daily-v1", "provider_documented",
        "AEMET OpenData access (API key and reuse terms) has not been supplied or qualified.",
        "Owner obtains an AEMET OpenData key under its reuse terms and supplies retained packets; Root wires "
        "the bounded retrieval.", 4),
    "imd": AdapterSpec(
        "imd", ("IN",), "south_asia_india", "imd-station-daily-v1", "owner_contract_required",
        "IMD station-data access and its column/QC/day-definition contract have not been supplied.",
        "Owner arranges IMD data supply and records its schema contract (field map, units, QC flags, day "
        "definition) with each packet.", 4),
    "saws": AdapterSpec(
        "saws", ("ZA",), "southern_africa_south_africa", "saws-station-daily-v1", "owner_contract_required",
        "SAWS station-data access and its column/QC/day-definition contract have not been supplied.",
        "Owner arranges SAWS data supply and records its schema contract with each packet.", 4),
}
# Provider-documented AEMET OpenData daily-climatology record fields.
AEMET_FIELDS = {"station_id": "indicativo", "station_name": "nombre", "date": "fecha",
                "tmax_c": "tmax", "tmin_c": "tmin", "tmax_time": "horatmax", "tmin_time": "horatmin"}
_CONTRACT_FIELDS = frozenset({"station_id", "date", "tmax_c"})
_OPTIONAL_CONTRACT_FIELDS = frozenset({"station_name", "tmin_c", "qc_flag", "tmax_time", "tmin_time"})


class RegionalHold(ValueError):
    """A named, per-adapter refusal with fixed public text."""

    def __init__(self, adapter: str, code: str, text: str):
        super().__init__(code)
        self.adapter, self.code, self.text = adapter, code, text

    def as_dict(self) -> dict[str, str]:
        return {"adapter": self.adapter, "hold": self.code, "text": self.text}


def _hold(spec: AdapterSpec, code: str, text: str | None = None) -> RegionalHold:
    return RegionalHold(spec.adapter_id, code, text or {
        "access_unavailable": spec.access_hold,
        "schema_contract_unverified": "No owner-supplied schema contract accompanies this packet.",
        "payload_digest_mismatch": "Packet bytes do not match their recorded digest.",
        "malformed_payload": "Packet bytes are not the declared provider product.",
        "packet_shape": "Packet does not follow the regional observation packet contract.",
    }[code])


def _number(value: Any) -> float | None:
    """Provider decimal (AEMET uses a decimal comma). Blank or 'Ip' style codes are missing."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) if math.isfinite(value) else None
    if type(value) is not str:
        return None
    text = value.strip().replace(",", ".")
    if not re.fullmatch(r"-?\d{1,3}(?:\.\d{1,2})?", text):
        return None
    return float(text)


def _records(spec: AdapterSpec, packet: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    payload = packet["payload"]
    if type(payload) is not str or len(payload.encode()) > MAX_PAYLOAD_BYTES:
        raise _hold(spec, "malformed_payload")
    if hashlib.sha256(payload.encode()).hexdigest() != packet.get("payload_sha256"):
        raise _hold(spec, "payload_digest_mismatch")
    if spec.schema_status == "provider_documented":
        try:
            rows = json.loads(payload)
        except ValueError:
            raise _hold(spec, "malformed_payload") from None
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise _hold(spec, "malformed_payload")
        return rows, AEMET_FIELDS
    contract = packet.get("schema_contract")
    if not isinstance(contract, dict) or type(contract.get("version")) is not str \
            or not isinstance(contract.get("field_map"), dict) or contract.get("unit") != "C":
        raise _hold(spec, "schema_contract_unverified")
    field_map = contract["field_map"]
    if not _CONTRACT_FIELDS <= set(field_map) or not set(field_map) <= _CONTRACT_FIELDS | _OPTIONAL_CONTRACT_FIELDS \
            or not all(type(v) is str and v for v in field_map.values()):
        raise _hold(spec, "schema_contract_unverified")
    try:
        reader = csv.DictReader(io.StringIO(payload), strict=True)
        rows = list(reader)
    except csv.Error:
        raise _hold(spec, "malformed_payload") from None
    if not reader.fieldnames or not set(field_map.values()) - {""} <= set(reader.fieldnames):
        raise _hold(spec, "malformed_payload")
    return rows, field_map


def _station_index(
    spec: AdapterSpec, packet: dict[str, Any], exclusions: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    stations = packet.get("stations")
    if not isinstance(stations, list) or not 1 <= len(stations) <= MAX_STATIONS:
        raise _hold(spec, "packet_shape")
    index: dict[str, list[dict[str, Any]]] = {}
    for meta in stations:
        sid = meta.get("station_id") if isinstance(meta, dict) else None
        if type(sid) is not str or not _ID.fullmatch(sid):
            exclusions.append({"station_id": None, "reason": "station_metadata_invalid"})
            continue
        index.setdefault(sid, []).append(meta)
    if not index:
        raise _hold(spec, "packet_shape")
    return index


def admit_station(meta_versions: list[dict[str, Any]], valid_date: str) -> dict[str, Any]:
    """Join one source station to place identity for its effective metadata period.

    Refusals: relocation period not covering the day, metadata versions that
    overlap, and name/alias matches to more than one registered place without an
    exact coordinate match. A non-matching point is its own place, never the city.
    """
    day = date.fromisoformat(valid_date)
    effective = []
    for meta in meta_versions:
        raw_start, raw_end = meta.get("effective_from"), meta.get("effective_to")
        try:
            start = date.min if raw_start in (None, "") else date.fromisoformat(raw_start)
            end = date.max if raw_end in (None, "") else date.fromisoformat(raw_end)
        except (TypeError, ValueError):
            raise ValueError("station_metadata_invalid") from None
        if end < start:
            raise ValueError("station_metadata_invalid")
        if start <= day <= end:
            effective.append(meta)
    if len(effective) != 1:
        raise ValueError("station_relocation_period_unresolved" if not effective else "station_metadata_overlap")
    meta = effective[0]
    name, country_name = meta.get("name"), meta.get("country")
    aliases = meta.get("aliases")
    if aliases is None:
        aliases = []
    if (not isinstance(name, str) or not name.strip()
            or not isinstance(country_name, str) or not country_name.strip()
            or not isinstance(aliases, (list, tuple))
            or not all(isinstance(alias, str) and alias.strip() for alias in aliases)):
        raise ValueError("station_metadata_invalid")
    try:
        raw_lat, raw_lon = meta["lat"], meta["lon"]
        if isinstance(raw_lat, bool) or isinstance(raw_lon, bool):
            raise ValueError("station_metadata_invalid")
        lat, lon = float(raw_lat), float(raw_lon)
        point = places.sampling_point_id(lat, lon)
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ValueError("station_metadata_invalid") from None
    country = places.country_key(country_name)
    names = {places.normalize(label) for label in (name, *aliases)}
    named = [row for row in places.registry()
             if row["country_code"] == country and any(places.normalize(a["city"]) in names for a in [row, *row["aliases"]])]
    exact = [row for row in named if point in {places.sampling_point_id(a["lat"], a["lon"]) for a in [row, *row["aliases"]]}]
    if len(exact) > 1 or (len(named) > 1 and not exact):
        raise ValueError("ambiguous_station_place")
    if exact:
        place = places.resolve_place(exact[0]["city"], exact[0]["country"], lat, lon, place_id=exact[0]["place_id"])
        join = "registered_sampling_point"
    else:
        # Coordinate-specific identity under the station's own name: no nearby-city fallback.
        place = places.resolve_place(name, country_name, lat, lon)
        join = "station_point_unregistered" if not named else "station_point_distinct_from_named_place"
    return {"station_id": meta["station_id"], "source_station_name": meta["name"], "station_lat": lat,
            "station_lon": lon, "elevation_m": meta.get("elevation_m"), "metadata_effective_from":
            meta.get("effective_from"), "place": place, "join": join}


def time_support(valid_date: str, retrieved_at: str, *, max_lag_days: int) -> dict[str, Any]:
    """Source-calendar day semantics; currentness from the actual supplied support."""
    day = date.fromisoformat(valid_date)
    retrieved = datetime.fromisoformat(retrieved_at.replace("Z", "+00:00")).astimezone(timezone.utc)
    lag = (retrieved.date() - day).days
    status = "invalid_future_day" if lag < 0 else "current" if lag <= max_lag_days else "stale"
    return {
        "valid_date": valid_date, "calendar": "source_reporting_day", "timezone": None,
        "valid_start": None, "valid_end": None, "reporting_interval_known": False,
        "retrieved_at": retrieved_at, "publication_lag_days": lag, "currentness": status,
        "limit": "Source reporting day; not an exact UTC day. Retrieval time is not observation time.",
    }


def parse_packet(packet: Any) -> dict[str, Any]:
    """One adapter packet → typed observations, exclusions and denominators, or a named hold."""
    if not isinstance(packet, dict) or packet.get("schema") != PACKET_SCHEMA or packet.get("adapter") not in ADAPTERS:
        raise RegionalHold("unknown", "packet_shape", "Packet does not follow the regional observation packet contract.")
    spec = ADAPTERS[packet["adapter"]]
    access = packet.get("access")
    if not isinstance(access, dict) or type(access.get("arrangement")) is not str \
            or type(access.get("terms_reference")) is not str:
        raise _hold(spec, "access_unavailable")
    if type(packet.get("retrieved_at")) is not str or not _AT.fullmatch(packet["retrieved_at"]):
        raise _hold(spec, "packet_shape")
    requested = packet.get("requested")
    if not isinstance(requested, dict):
        raise _hold(spec, "packet_shape")
    station_ids = requested.get("stations")
    requested_day = requested.get("date")
    if (not isinstance(station_ids, list) or not 1 <= len(station_ids) <= MAX_STATIONS
            or not all(type(sid) is str and _ID.fullmatch(sid) for sid in station_ids)
            or type(requested_day) is not str):
        raise _hold(spec, "packet_shape")
    try:
        parsed_day = date.fromisoformat(requested_day)
        support = time_support(requested_day, packet["retrieved_at"], max_lag_days=spec.max_lag_days)
    except (ValueError, OverflowError):
        raise _hold(spec, "packet_shape") from None
    if parsed_day.isoformat() != requested_day:
        raise _hold(spec, "packet_shape")
    requested_ids = set(station_ids)
    exclusions: list[dict[str, Any]] = []
    stations = _station_index(spec, packet, exclusions)
    rows, fields = _records(spec, packet)
    observations = []
    returned: dict[str, dict[str, Any] | None] = {}
    row_digests: dict[str, str | None] = {}
    for row in rows:
        sid, day = row.get(fields["station_id"]), row.get(fields["date"])
        if type(sid) is not str or type(day) is not str or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            exclusions.append({"station_id": None, "reason": "record_identity_missing"})
            continue
        if sid not in requested_ids:
            exclusions.append({"station_id": sid, "valid_date": day, "reason": "station_not_requested"})
            continue
        if day != requested_day:
            exclusions.append({"station_id": sid, "valid_date": day, "reason": "reporting_day_not_requested"})
            continue
        if sid not in returned:
            try:
                # Compare the owner contract's interpretation as well as the row bytes.
                row_digests[sid] = fingerprint({"row": row, "fields": fields})
                returned[sid] = row
            except (TypeError, ValueError, RecursionError):
                row_digests[sid] = returned[sid] = None
                exclusions.append({"station_id": sid, "valid_date": day, "reason": "unverifiable_station_day"})
            continue
        earlier = returned[sid]
        if earlier is None:
            continue  # A third row cannot clear an existing conflict.
        try:
            identical = row_digests[sid] == fingerprint({"row": row, "fields": fields})
        except (TypeError, ValueError, RecursionError):
            identical = False
        exclusions.append({"station_id": sid, "valid_date": day,
                           "reason": "duplicate_station_day" if identical else "conflicting_station_day"})
        if not identical:
            returned[sid] = None
            row_digests[sid] = None
    day = requested_day
    for sid, station_record in returned.items():
        if station_record is None:
            continue
        if sid not in stations:
            exclusions.append({"station_id": sid, "valid_date": day, "reason": "station_metadata_missing"})
            continue
        try:
            station = admit_station(stations[sid], day)
        except ValueError as exc:
            reason = str(exc)
            if reason in {"station_metadata_overlap", "ambiguous_station_place"}:
                row_digests[sid] = None
            exclusions.append({"station_id": sid, "valid_date": day, "reason": reason})
            continue
        if station["place"]["country_code"] not in spec.country_codes:
            # A verified foreign location contradicts an in-country copy
            # of this station-day even when its raw weather row matches.
            row_digests[sid] = fingerprint({"row_digest": row_digests[sid],
                                            "outside_country": station["place"]["country_code"]})
            exclusions.append({"station_id": sid, "valid_date": day, "reason": "station_outside_product_country"})
            continue
        flag = str(station_record.get(fields.get("qc_flag", ""), "") or "").strip() if fields.get("qc_flag") else ""
        variables: dict[str, dict[str, Any]] = {}
        for var, key, time_key in (("TMAX", "tmax_c", "tmax_time"), ("TMIN", "tmin_c", "tmin_time")):
            if key not in fields:
                continue
            raw = station_record.get(fields[key])
            value = _number(raw)
            if value is None:
                exclusions.append({"station_id": sid, "valid_date": day, "variable": var,
                                   "reason": "missing_value" if raw in (None, "") else "unparseable_or_unit_incompatible"})
            elif flag:
                exclusions.append({"station_id": sid, "valid_date": day, "variable": var, "reason": "qc_flagged"})
            elif not -90.0 <= value <= 60.0:
                exclusions.append({"station_id": sid, "valid_date": day, "variable": var, "reason": "out_of_physical_range"})
            else:
                obs_time = station_record.get(fields[time_key]) if time_key in fields else None
                variables[var] = {"value_c": value, "observation_time_local_text": obs_time if type(obs_time) is str else None}
        if not variables:
            continue
        evidence = {
            "domain": EVIDENCE_DOMAIN, "evidence_type": "observed", "source_product": spec.source_product,
            "adapter": spec.adapter_id, "station_id": sid, "valid_date": day, "timezone": None,
            "valid_start": None, "valid_end": None, "issued_at": None, "model_run": None,
            "retrieved_at": packet["retrieved_at"], "aggregation": "station_reported_daily_extreme", "unit": "C",
            "reporting_interval_known": False, "time_support": support, "variables": variables,
            "baseline": None, "comparison_warrant": None, "publication_time_qc_known": False,
            "source_payload_sha256": packet["payload_sha256"],
            "schema_version": (packet.get("schema_contract") or {}).get("version") or spec.source_product,
            "access_arrangement": access["arrangement"], "station": {k: v for k, v in station.items() if k != "place"},
            "place_id": station["place"]["place_id"], "sampling_point_id": station["place"]["sampling_point_id"],
        }
        evidence["revision_id"] = fingerprint({k: v for k, v in evidence.items() if k != "retrieved_at"})
        observations.append({"adapter": spec.adapter_id, "station": station, "evidence": evidence})
    return {
        "adapter": spec.adapter_id, "region": spec.region, "source_product": spec.source_product,
        "observations": observations, "exclusions": exclusions,
        # Reconciliation inputs stay local to this collector. Never put raw
        # rows, alternate captures or identities in the dashboard aggregates.
        "reporting_day": requested_day, "requested_station_ids": sorted(requested_ids),
        "time_support": support,
        "returned_row_digests": row_digests,
        "denominators": {"requested_stations": len(requested_ids), "returned_stations": len(returned),
                         "qualified_station_days": len(observations)},
        "scope": "Named stations in this packet only; not national, regional or global coverage.",
    }


def qualify_comparison(evidence: dict[str, Any], comparator: Any, variable: str = "TMAX") -> dict[str, Any]:
    """Join a supplied comparator; a record needs the scoped GHCN warrant for this exact station/day."""
    from src.data.ghcn import GHCN_SOURCE_PRODUCT, record_comparison_qualified

    reasons: list[str] = []
    if comparator is None:
        reasons.append("no_comparator_supplied")
    elif evidence.get("source_product") != GHCN_SOURCE_PRODUCT:
        reasons.append("comparator_warrant_not_scoped_to_this_product")
    elif not record_comparison_qualified(comparator, str(evidence.get("station_id")), str(evidence.get("valid_date")),
                                         variable):
        reasons.append("comparator_not_qualified")
    scope = "record" if not reasons else "value_or_absolute_band_only"
    return {"claim_scope": scope, "reasons": reasons, "variable": variable}


def _time_hold(evidence: dict[str, Any], spec: AdapterSpec, now: datetime | None) -> str | None:
    support = evidence.get("time_support")
    status = support.get("currentness") if isinstance(support, dict) else None
    if status in ("stale", "invalid_future_day"):
        return f"time_support_{status}"
    clock = now or datetime.now(timezone.utc)
    if clock.utcoffset() is None:
        return "regional_clock_requires_timezone"
    stamp, reporting_day = evidence.get("retrieved_at"), evidence.get("valid_date")
    if not isinstance(stamp, str) or not _AT.fullmatch(stamp) or not isinstance(reporting_day, str):
        return "time_support_unverified"
    try:
        day = date.fromisoformat(reporting_day)
        captured = datetime.fromisoformat(stamp)
        expected = time_support(reporting_day, stamp, max_lag_days=spec.max_lag_days)
    except (ValueError, OverflowError):
        return "time_support_unverified"
    if reporting_day != day.isoformat() or support != expected or status != "current":
        return "time_support_unverified"
    if captured > clock:
        return "time_support_future_capture"
    if (clock.astimezone(timezone.utc).date() - day).days > spec.max_lag_days:
        return "time_support_stale"
    return None


def reconcile_station_packets(results: list[dict[str, Any]], *, now: datetime) -> tuple[list[dict], dict, Counter[str]]:
    """One adapter's exact station-days across its qualified packet envelopes."""
    spec = ADAPTERS[results[0]["adapter"]]
    requested: set[tuple[str, str]] = set()
    returned: set[tuple[str, str]] = set()
    fingerprints: dict[tuple[str, str], str | None] = {}
    retained: dict[tuple[str, str], tuple[dict, str, tuple[str, str]]] = {}
    conflicts: set[tuple[str, str]] = set()
    repeats: set[tuple[str, str]] = set()
    exclusions: Counter[str] = Counter()
    for result in results:
        day = result["reporting_day"]
        requested.update((station_id, day) for station_id in result["requested_station_ids"])
        returned.update((station_id, day) for station_id in result["returned_row_digests"])
        exclusions.update(row["reason"] for row in result["exclusions"])
        support = result["time_support"]
        time_hold = _time_hold({"valid_date": day, "retrieved_at": support["retrieved_at"], "time_support": support},
                               spec, now)
        if time_hold:
            # An unrelated expired or future capture cannot veto current evidence.
            exclusions[time_hold] += 1
            continue
        for station_id, digest in result["returned_row_digests"].items():
            key = (station_id, day)
            if key in fingerprints and (digest is None or fingerprints[key] != digest):
                conflicts.add(key)
            fingerprints[key] = digest
        for observation in result["observations"]:
            evidence = observation["evidence"]
            key = (evidence["station_id"], day)
            # The same raw row may be captured in two enclosing files. Use
            # one complete original packet, never a blend of their fields.
            comparable = {name: value for name, value in evidence.items()
                          if name not in {"retrieved_at", "source_payload_sha256", "revision_id", "time_support",
                                          "access_arrangement"}}
            identity = fingerprint(comparable)
            preference = (evidence["revision_id"], evidence["retrieved_at"])
            prior = retained.get(key)
            if prior is not None:
                if prior[1] != identity:
                    conflicts.add(key)
                else:
                    repeats.add(key)
            if prior is None or preference < prior[2]:
                retained[key] = (observation, identity, preference)
    if conflicts:
        exclusions["conflicting_station_day_across_packets"] = len(conflicts)
    if repeats - conflicts:
        exclusions["duplicate_station_day_across_packets"] = len(repeats - conflicts)
    observations = [retained[key][0] for key in sorted(retained.keys() - conflicts)]
    return observations, {
        "requested_stations": len({station for station, _day in requested}),
        "returned_stations": len({station for station, _day in returned}),
        "requested_station_days": len(requested), "returned_station_days": len(returned),
        "qualified_station_days": len(observations),
    }, exclusions


def bundle_time_hold(bundle, *, now: datetime | None = None, expected_event_id: str | None = None,
                     expected_kind: str | None = None, required=False) -> str | None:
    """Apply the adapter's existing reporting-day window to retained evidence."""
    fields = ("raw_signal_dump", "event_id", "when", "signal_kind")
    if isinstance(bundle, dict):
        raw, event_id, when, kind = (bundle.get(key) for key in fields)
    else:
        raw, event_id, when, kind = (getattr(bundle, key, None) for key in fields)
    raw = raw if isinstance(raw, dict) else {}
    evidence = raw.get("evidence")
    evidence = evidence if isinstance(evidence, dict) else {}
    adapter = evidence.get("adapter")
    spec = ADAPTERS.get(adapter) if isinstance(adapter, str) else None
    if not (required or spec
            or any(isinstance(value, str) and value.startswith(EVENT_PREFIX)
                   for value in (event_id, raw.get("event_id"), expected_event_id))
            or any(evidence.get("source_product") == item.source_product
                   or raw.get("data_source") == f"observed_{item.adapter_id}" for item in ADAPTERS.values())):
        return None
    variant = raw.get("kind")
    if (spec is None or variant not in ("hot", "cold") or kind != f"absolute_extreme_{variant}"
            or not isinstance(event_id, str)
            or (expected_event_id is not None and event_id != expected_event_id)
            or (expected_kind is not None and kind != expected_kind)
            or raw.get("event_id") != event_id or not isinstance(when, str) or when != evidence.get("valid_date")
            or str(raw.get("signal_date")) != when
            or evidence.get("source_product") != spec.source_product
            or raw.get("data_source") != f"observed_{spec.adapter_id}"
            or evidence.get("domain") != EVIDENCE_DOMAIN or evidence.get("evidence_type") != "observed"):
        return "time_support_unverified"
    # The existing detector uses an unqualified prefix for the hot variant.
    variant_key = "absextreme_cold" if variant == "cold" else "absextreme"
    place_id, point_id = evidence.get("place_id"), evidence.get("sampling_point_id")
    if (not isinstance(place_id, str) or not isinstance(point_id, str)
            or event_id != f"{EVENT_PREFIX}{spec.adapter_id}_{variant_key}_loc1-{place_id}-{point_id}_{when}"):
        return "time_support_unverified"
    return _time_hold(evidence, spec, now)


def draft_time_hold(draft: dict, *, now: datetime | None = None) -> str | None:
    context = draft.get("review_context")
    context = context if isinstance(context, dict) else {}
    two_bot = context.get("two_bot")
    bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
    return bundle_time_hold(bundle, now=now, expected_event_id=draft.get("event_id") or "",
                            expected_kind=draft.get("type") or "",
                            required=context.get("source_key") == "regional_observed")


def build_candidate(observation: dict[str, Any], comparator: Any = None, *, now: datetime | None = None):
    """A StoryBundle for a qualified observed value crossing its absolute band, else ``None``.

    Uses the existing absolute-extreme detector and bundle; the evidence carries the
    station, time support and the narrower claim scope into checks and the brief.
    """
    from src.data.open_meteo import detect_absolute_extreme
    from src.data.temperature_evidence import attach_evidence
    from src.two_bot.intern.temperature import build_absolute_extreme_bundle

    evidence = dict(observation["evidence"])
    if hold := _time_hold(evidence, ADAPTERS[observation["adapter"]], now):
        return None, hold
    station, place = observation["station"], observation["station"]["place"]
    tmax = (evidence["variables"].get("TMAX") or {}).get("value_c")
    tmin = (evidence["variables"].get("TMIN") or {}).get("value_c")
    event = detect_absolute_extreme(station["station_lat"], station["station_lon"], tmax, tmin, place["city"],
                                    place["country"], signal_date=date.fromisoformat(evidence["valid_date"]),
                                    data_source=f"observed_{observation['adapter']}")
    if event is None:
        return None, "below_absolute_band"
    evidence["comparison_warrant"] = qualify_comparison(evidence, comparator)
    event.event_id = f"{EVENT_PREFIX}{observation['adapter']}_{event.event_id}"
    event.evidence = evidence  # carried in raw_signal_dump so project_story_evidence projects it
    bundle = build_absolute_extreme_bundle(event)
    attach_evidence(bundle, evidence)
    bundle.current_facts.extend([
        {"label": "source_station", "value": f"{station['source_station_name']} ({station['station_id']})"},
        {"label": "time_support", "value": evidence["time_support"]["limit"]},
        {"label": "coverage_scope", "value": "One named station; not national or regional coverage."},
    ])
    return bundle, None


__all__ = ["ADAPTERS", "AEMET_FIELDS", "PACKET_SCHEMA", "AdapterSpec", "RegionalHold", "admit_station",
           "build_candidate", "parse_packet", "qualify_comparison", "time_support"]
