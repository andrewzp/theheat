"""Exact production matching for supplied reference units (W15.2).

Joins each reference unit from a W15.1 intake record to rows of a supplied
saved Gist state: drafts and their delivery receipts, suppression rows (stage
outcomes, including budget exclusions) and source-run outcomes. Every match or
near-match keeps the evidence that decided it (alias, hazard, place, window).
More than one distinct production event matching is ``trace_ambiguous``; it is
neither a success nor a miss. With no match, the nearest difference is named
(wrong window, place or type; unavailable source; budget exclusion; factual
rejection) and anything else stays unobserved. The result feeds the existing
``coverage.evaluate`` contract and coverage view; production history is read,
never rewritten, and nothing here computes recall.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import re
from typing import Any

from src.data.places import country_key, normalize
from src.evaluation import coverage as cov
from src.evaluation import reference_intake

MATCH_SCHEMA = "theheat.production-match/v1"
MAX_ROWS = 5000
_HAZARDS = (
    ("tropical_cyclone", ("cyclone", "hurricane", "typhoon", "tropical", "nhc")),
    ("flood", ("flood", "rain", "precip", "gpm")),
    ("fire", ("fire", "firms", "wildfire", "smoke")),
    ("air_quality", ("air_quality", "pm25", "pm2.5", "dust", "aq_")),
    ("heat", ("heat", "temperature", "record", "hot10", "wetbulb", "wet_bulb", "anomaly")),
    ("drought", ("drought",)),
    ("snow", ("snow", "blizzard")),
    ("severe_weather", ("severe", "tornado", "nws", "warning")),
)
CHECK_STAGES = {"safety", "honesty_gate", "copy_gate", "evidence_contract", "fact_check", "critic"}
BUDGET_STAGES = {"budget_exhausted", "triage_cap", "billing_cycle_abort"}
FAILED_SOURCE = {"error", "failed", "unavailable", "access_expired", "timeout"}
_COLLECTION_MODES = ("alerts", "both", "leaderboard", "observed_report", "metar_report")


def hazard(value: Any) -> str | None:
    text = str(value or "").lower()
    for name, words in _HAZARDS:
        if any(word in text for word in words):
            return name
    return None


def _place_parts(value: Any) -> tuple[str, ...]:
    if not isinstance(value, str):
        return ()
    return tuple(part for raw in normalize(value).split(",") if (part := " ".join(raw.split())))


def _country(value: str) -> str:
    # This registry lists the older English name. Match the name used by
    # the retained local sources without altering the runtime place inventory.
    return country_key("cape verde" if value == "cabo verde" else value)


def _place_scope(parts: tuple[str, ...]) -> tuple[tuple[str, ...], str]:
    if len(parts) > 1:
        country = _country(parts[-1])
        if not country.startswith("label:"):
            return parts[:-1], country
    return parts, ""


def _phrase(value: Any) -> str:
    return " ".join(re.findall(r"[^\W_]+", normalize(value))) if isinstance(value, str) else ""


def _when(value: Any) -> datetime | None:
    """An aware instant in UTC, or None; a naive or malformed time never matches a window."""
    # fromisoformat silently truncates finer fractions. Do not round a
    # later source fact or acknowledgement into the cutoff.
    if not isinstance(value, str) or re.search(r"[.,][0-9]{7}", value):
        return None
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return at.astimezone(UTC) if at.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


def _geography(row: dict) -> list[dict]:
    context = row.get("review_context")
    two_bot = context.get("two_bot") if isinstance(context, dict) else None
    bundle = two_bot.get("bundle") if isinstance(two_bot, dict) else None
    geography = []
    for source in (row, bundle) if isinstance(bundle, dict) else (row,):
        names: set[str] = set()
        countries: set[str] = set()
        for key in ("city", "place", "location", "region", "where"):
            scope, country = _place_scope(_place_parts(source.get(key)))
            names.update(scope)
            if country:
                countries.add(country)
        for label in _place_parts(source.get("country")):
            names.add(label)
            countries.add(_country(label))
        if names or countries:
            geography.append({"places": sorted(names), "countries": sorted(countries)})
    return geography


def _place_agrees(scoped: list[tuple[tuple[str, ...], str]], names: list[str], row: dict) -> bool | None:
    geography = row["geography"]
    countries = {key for source in geography for key in source["countries"]}
    if len(countries) > 1:
        return False
    if scoped:
        # Broad region labels and suppression summaries cannot stand in for
        # the specific locality retained by the reference.
        if not geography:
            return None
        # One saved representation must establish the complete scope. Parts
        # from the draft header and source bundle cannot be spliced together.
        return any(
            set(source["places"]).issuperset(parts) and (not country or source["countries"] == [country])
            for parts, country in scoped for source in geography
        )

    summary = row.get("place_summary", "")
    if not geography and not summary:
        return None
    places = {part for source in geography for part in source["places"]}
    return any(
        label in places or _country(label) in countries or f" {_phrase(label)} " in f" {summary} "
        for label in names if _phrase(label)
    )


def _source_run_rows(state: dict, cutoff: datetime | None) -> list[dict]:
    """Project completed collection outcomes and the older single-time rows."""
    by_id: dict[str, dict | None] = {}
    history = state.get("run_history")
    for run in history if isinstance(history, list) else []:
        if not isinstance(run, dict) or not isinstance(run.get("sources"), list):
            continue
        if "mode" in run and run["mode"] not in _COLLECTION_MODES:
            continue
        if "status" in run and run["status"] not in ("success", "partial_failure"):
            continue
        if "id" in run:
            if "mode" not in run or "status" not in run:
                continue
            run_id, at, available_at = run["id"], run.get("started_at"), run.get("ended_at")
            if "run_id" in run and run["run_id"] != run_id:
                continue
        else:
            run_id = run.get("run_id") or run.get("ts")
            if "ended_at" in run:
                at, available_at = run.get("started_at", run.get("ts")), run["ended_at"]
            else:
                at = available_at = run.get("ts")
        start, available = _when(at), _when(available_at)
        if (not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:+-]{1,128}", run_id)
                or start is None or available is None or available < start
                or (cutoff is not None and available > cutoff)):
            continue
        for source in run["sources"]:
            if not isinstance(source, dict):
                continue
            name = source.get("source", source.get("name"))
            if (not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,79}", name)
                    or ("name" in source and source["name"] != name)):
                continue
            key = f"{run_id}:{name}"
            status = source.get("status")
            row: dict[str, Any] = {
                "kind": "source_run", "id": key, "event_id": "", "hazard": hazard(name), "places": [],
                "at": at, "available_at": available_at, "status": status if isinstance(status, str) else None,
            }
            # A saved outcome without a stage identity cannot resolve two different receipts.
            by_id[key] = row if key not in by_id or by_id[key] == row else None
    return [row for row in by_id.values() if row is not None]


def _confirmed_at(draft: dict, receipt: Any, saved_at: Any) -> str | None:
    """A bound receipt for the same delivered revision, with its own clock."""
    from src.editorial.revisions import binding_matches, text_hash

    tweet_id = draft.get("tweet_id")
    if (draft.get("status") != "posted" or draft.get("publish_outcome") not in (None, "confirmed")
            or not isinstance(tweet_id, str) or not re.fullmatch(r"[1-9][0-9]{0,29}", tweet_id)
            or not isinstance(receipt, dict) or receipt.get("phase") != "confirmed"
            or receipt.get("tweet_id") != tweet_id
            or ("event_id" in receipt and receipt["event_id"] != draft.get("event_id"))
            or ("draft_id" in receipt and receipt["draft_id"] != draft.get("id"))):
        return None
    for row in (draft, receipt):
        if any(row.get(field, []) != [] for field in ("attempt_conflicts", "revision_conflicts")):
            return None
    created, confirmed = _when(saved_at), _when(receipt.get("confirmed_at"))
    if created is None or confirmed is None or confirmed < created:
        return None
    if "at" in receipt:
        attempted = _when(receipt["at"])
        if attempted is None or not created <= attempted <= confirmed:
            return None
    text = draft.get("text")
    if not isinstance(text, str) or not text.strip() or ("text" in receipt and receipt["text"] != text):
        return None
    try:
        if any(key in row for row in (draft, receipt) for key in ("content_revision", "evidence_sha256")):
            if not binding_matches(draft, receipt):
                return None
        # Legacy full-text receipts can support the exact delivered copy;
        # they cannot stand in for a missing modern revision binding.
        elif receipt.get("text") != text or receipt.get("text_sha256") != text_hash(text):
            return None
    except (ValueError, TypeError, UnicodeError, OverflowError):
        return None
    return receipt["confirmed_at"]


def _attempts_visible_at(row: Any, horizon: datetime | None, *, depth: int = 0) -> list[Any]:
    """Keep evidenced attempts through the horizon, including nested alternatives."""
    if not isinstance(row, dict):
        return [row]
    if depth >= 32:
        return [None]  # Excessively deep evidence cannot establish a clear attempt.
    conflicts = row.get("attempt_conflicts", [])
    if not isinstance(conflicts, list):
        return [row]
    visible = [attempt for child in conflicts
               for attempt in _attempts_visible_at(child, horizon, depth=depth + 1)]
    clock = row.get("confirmed_at") if row.get("phase") == "confirmed" else row.get("at")
    at = _when(clock)
    if horizon is not None and at is not None and at > horizon:
        return visible
    if "attempt_conflicts" not in row:
        return [row]
    return [{**row, "attempt_conflicts": visible}]


def _confirmation_with_aliases(
    draft: dict, key: str, ledger: dict[str, Any], saved_at: Any, cutoff: datetime | None,
) -> str | None:
    from src.editorial.revisions import has_unresolved_publish

    confirmed_at = _confirmed_at(draft, ledger.get(key), saved_at)
    if confirmed_at is None:
        return None
    confirmation = _when(confirmed_at)
    if confirmation is None:
        return None
    # For a later acknowledgement, compare the evidence available when it
    # became known. A later alias alone cannot rewrite an earlier assessment.
    horizon = max(cutoff, confirmation) if cutoff is not None else None
    known_ids = {value.strip() for value in (key, draft.get("id")) if isinstance(value, str) and value.strip()}
    for alias, row in ledger.items():
        if alias == key or not isinstance(alias, str) or alias.strip() not in known_ids:
            continue
        for attempt in _attempts_visible_at(row, horizon):
            if (_confirmed_at(draft, attempt, saved_at) is None
                    and has_unresolved_publish(draft, {"publish_ledger": {alias: attempt}})):
                return None
    return confirmed_at


def production_rows(state: dict, *, cutoff: datetime | None = None) -> list[dict]:
    """Bounded projection of rows available by the cutoff, with separate receipt time."""
    def visible(value):
        at = _when(value)
        return cutoff is None or (at is not None and at <= cutoff)

    rows: list[dict] = []
    raw = state.get("publish_ledger")
    ledger: dict[str, Any] = raw if isinstance(raw, dict) else {}
    for draft in state.get("drafts", []) if isinstance(state.get("drafts"), list) else []:
        if not isinstance(draft, dict) or not draft.get("id"):
            continue
        at = draft.get("created_at") or draft.get("posted_at")
        if not visible(at):
            continue
        event_id = draft.get("event_id")
        key = (event_id or draft["id"]) if event_id is None or isinstance(event_id, str) else None
        receipt = ledger.get(key) if isinstance(key, str) else None
        rows.append({"kind": "draft", "id": str(draft["id"]), "event_id": event_id if isinstance(event_id, str) else "",
                     "hazard": hazard(draft.get("type")), "geography": _geography(draft),
                     "at": at, "status": draft.get("status"),
                     "receipt_phase": receipt.get("phase") if isinstance(receipt, dict) else None,
                     "confirmed_at": _confirmation_with_aliases(draft, key, ledger, at, cutoff)
                     if isinstance(key, str) else None})
    for row in state.get("suppressions", []) if isinstance(state.get("suppressions"), list) else []:
        if isinstance(row, dict) and row.get("id") and visible(row.get("ts")):
            event_id = row.get("event_id")
            rows.append({"kind": "suppression", "id": str(row["id"]),
                         "event_id": event_id if isinstance(event_id, str) else "",
                         "hazard": hazard(row.get("category")) or hazard(row.get("source")) or hazard(row.get("event_id")),
                         "geography": _geography(row), "place_summary": _phrase(row.get("summary")),
                         "at": row.get("ts"), "stage": row.get("stage")})
    rows.extend(_source_run_rows(state, cutoff))
    return rows[:MAX_ROWS]


def _window(unit: dict) -> tuple[datetime | None, datetime | None, str]:
    times = unit["time_fields"]
    start, end = times["event_start"], times["event_end"]
    def edge(value, late):
        if value is None:
            return None
        if value["precision"] == "instant":
            return cov.utc_datetime(value["utc"])
        if value["precision"] == "calendar":
            # A source-calendar day stays a whole-day interval; the match slack covers its unknown offset.
            return datetime.fromisoformat(value["date"] + ("T23:59:59+00:00" if late else "T00:00:00+00:00"))
        return None
    return edge(start, False), edge(end, True), "calendar" if any(
        v and v["precision"] == "calendar" for v in (start, end)) else "instant"


def _within(at: datetime | None, start: datetime | None, end: datetime | None, slack_hours: float) -> bool | None:
    """Production work may trail the event (reporting delay), so the late edge gets two extra days."""
    if at is None or (start is None and end is None):
        return None
    slack = timedelta(hours=slack_hours)
    return (start is None or at >= start - slack) and (end is None or at <= end + slack + timedelta(days=2))


def match_unit(unit: dict, sidecar: dict, rows: list[dict], *, slack_hours: float = 36.0) -> dict:
    hazards = {h for h in (hazard(label["label"]) for label in unit["hazard_labels"]) if h}
    locations = [_place_parts(label["label"]) for label in unit["region_memberships"]]
    scoped = [_place_scope(parts) for parts in locations if len(parts) > 1]
    names = [parts[0] for parts in locations if len(parts) == 1]
    aliases = set(reference_intake.bound_production_aliases(unit, sidecar))
    start, end, precision = _window(unit)
    evaluated = []
    seen_rows: dict[str, dict] = {}
    conflicting_ids: set[str] = set()
    for row in rows:
        if row["kind"] == "source_run":
            continue
        previous = seen_rows.setdefault(row["id"], row)
        if previous is not row:
            if previous == row:
                continue
            conflicting_ids.add(row["id"])
        alias = row["event_id"] in aliases
        evidence = {"alias": alias, "hazard": row["hazard"] in hazards if row["hazard"] else None,
                    "place": _place_agrees(scoped, names, row),
                    "window": _within(_when(row["at"]), start, end, slack_hours)}
        evaluated.append((row, evidence))
    matched = [(r, e) for r, e in evaluated if e["alias"] or (e["hazard"] and e["place"] and e["window"])]
    events = {r["event_id"] or r["id"] for r, _ in matched}
    out: dict[str, Any] = {"schema": MATCH_SCHEMA, "unit_id": unit["unit_id"], "window_precision": precision,
                           "rule": "exact retained alias, or hazard, retained place scope and window agree",
                           "matched": [], "near": [],
                           "status": "unmatched", "reasons": []}
    if matched:
        out["matched"] = [{"kind": r["kind"], "id": r["id"], "event_id": r["event_id"], "evidence": e}
                          for r, e in matched[:20]]
        if len(events) > 1 or any(row["id"] in conflicting_ids for row, _ in matched):
            out["status"], out["reasons"] = "ambiguous", ["trace_ambiguous"]
        else:
            out["status"] = "matched"
        return out
    near = []
    for row, e in evaluated:
        if e["hazard"] and e["place"] and e["window"] is False:
            near.append((row, e, "reference_out_of_window"))
        elif e["hazard"] and e["window"] and e["place"] is False:
            near.append((row, e, "place_mismatch"))
        elif e["place"] and e["window"] and e["hazard"] is False:
            near.append((row, e, "hazard_mismatch"))
    out["near"] = [{"kind": r["kind"], "id": r["id"], "event_id": r["event_id"], "evidence": e, "difference": why}
                   for r, e, why in near[:20]]
    reasons = sorted({why for _, _, why in near})
    failed_sources = [r for r in rows if r["kind"] == "source_run" and r["hazard"] in hazards
                      and str(r.get("status") or "").lower() in FAILED_SOURCE
                      and _within(_when(r["at"]), start, end, slack_hours)]
    if failed_sources:
        reasons.append("source_failed")
        out["source_failures"] = [r["id"] for r in failed_sources[:10]]
        out["source_failure_scope"] = "same_hazard_and_window_only"
    out["reasons"] = reasons or ["selection_not_observed", "trace_missing"]
    out["status"] = "near_match" if near else "unobserved"
    return out


def _ref(row: dict) -> dict:
    snapshot = row["id"] if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}", row["id"]) else cov.digest(row["id"])
    return {"namespace": "gist-state-record-v1", "snapshot_id": snapshot, "sha256": cov.digest(row)}


def _instant(value: Any) -> dict | None:
    at = _when(value)
    return cov.instant_time(at.isoformat().replace("+00:00", "Z")) if at is not None else None


def stages_for(match: dict, rows_by_id: dict[str, dict], *, execution_class: str) -> tuple[list[dict], list[str]]:
    """Coverage stage cells and unit holds from one match; ambiguous matches record nothing."""
    if match["status"] != "matched":
        return [], list(match["reasons"])
    cells: dict[str, dict] = {}
    holds: list[str] = []
    drafts: list[tuple[datetime, dict]] = []
    confirmations: list[tuple[datetime, dict]] = []
    unresolved: list[dict] = []
    for item in match["matched"]:
        row = rows_by_id[item["id"]]
        if row["kind"] == "draft" and (saved := _when(row.get("at"))) is not None:
            drafts.append((saved, row))
            confirmed = _when(row.get("confirmed_at"))
            if confirmed is not None:
                confirmations.append((confirmed, row))
            elif row.get("status") == "posted" or row.get("receipt_phase") not in (None, "not_sent"):
                unresolved.append(row)
            elif row.get("status") in ("pending", "approved"):
                holds.append("manual_review_pending")
        elif row["kind"] == "suppression":
            stage_name = str(row.get("stage") or "")
            code = ("budget_excluded" if stage_name in BUDGET_STAGES else "checks_failed" if stage_name in CHECK_STAGES
                    else "writer_rejected" if stage_name == "writer" else "selection_not_observed")
            cells.setdefault("checks_completed", cov.stage(
                "checks_completed", state="held", refs=[_ref(row)], recorded_at=_instant(row.get("at")),
                execution_class=execution_class, current_binding="current", reason_codes=(code,)))
            holds.append(code)
    if drafts:
        _, first = min(drafts, key=lambda pair: (pair[0], pair[1]["id"]))
        cells["draft_saved"] = cov.stage("draft_saved", state="recorded", refs=[_ref(first)],
                                         recorded_at=_instant(first["at"]), execution_class=execution_class,
                                         current_binding="current", reason_codes=())
    # Earliest exact confirmation supplies the first supported stage. Neither
    # a pending copy nor later confirmation evidence erases that stage.
    if confirmations:
        _, first = min(confirmations, key=lambda pair: (pair[0], pair[1]["id"]))
        cells["publication_confirmed"] = cov.stage(
            "publication_confirmed", state="recorded", refs=[_ref(first)], recorded_at=_instant(first["confirmed_at"]),
            execution_class=execution_class, current_binding="current", reason_codes=())
    elif unresolved:
        first = min(unresolved, key=lambda row: row["id"])
        cells["publication_confirmed"] = cov.stage(
            "publication_confirmed", state="held", refs=[_ref(first)],
            execution_class=execution_class, reason_codes=("publication_unknown",))
    return list(cells.values()), sorted(set(holds))


def assess(record: dict, state: dict, *, cutoff: str, evaluated_at: str, state_version: int, policy_sha256: str,
           execution_class: str = "retained_runtime") -> dict:
    """The existing coverage assessment, with each unit's reviewable matching evidence attached."""
    retained = reference_intake.retained_input(record)
    labels = record.get("labels")
    if not isinstance(labels, dict):
        raise reference_intake.IntakeError("record_labels_shape")
    document = retained.value(cov.SET)["wrapper"]["document"]
    rows = production_rows(state, cutoff=cov.utc_datetime(cutoff))
    by_id = {row["id"]: row for row in rows if row["kind"] != "source_run"}
    resolved = []
    summary = {"matched": 0, "ambiguous": 0, "near_match": 0, "unobserved": 0}
    for unit in document["units"]:
        match = match_unit(unit, labels.get(unit["unit_id"], {}), rows)
        summary[match["status"] if match["status"] != "unmatched" else "unobserved"] += 1
        cells, holds = stages_for(match, by_id, execution_class=execution_class)
        resolved.append(cov.ResolvedUnit.create(unit_id=unit["unit_id"], source_label=unit["hazard_labels"][0]["label"],
                                                stages=cells, holds=holds, match=match))
    result = cov.evaluate(retained, resolved, cutoff=cutoff, evaluated_at=evaluated_at, state_version=state_version,
                          policy_sha256=policy_sha256, input_refs=[])
    return {**result, "production_match": {"schema": MATCH_SCHEMA, "rows_examined": len(rows), "summary": summary,
                                           "note": "Counts describe this supplied set only; they are not recall."}}


__all__ = ["MATCH_SCHEMA", "assess", "hazard", "match_unit", "production_rows", "stages_for"]
