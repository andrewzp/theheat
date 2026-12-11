"""Enroll current, locally retained NWS gauge evidence in the shared writer queue."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

from src.commands.prepare_nws_rainfall import KIND, _prepare_retained_gauge
from src.commands.preview_ingress import safe_environment
from src.commands.retain_nws_rainfall import hold_latest_issue
from src.commands.schema import CommandError, utc_datetime, utc_text
from src.storage import postgres_projection as p
from src.storage.retained_reports import RetainedReportSession, hold_current_report_heads, identifier, sha
from src.two_bot.sourced_generation import refuse

SOURCE_KEY = "nws_lox_rrm"
_REFERENCE_FIELDS = {"lineage_id", "report_sha256", "gauge_name", "county_lineage_id", "county_report_sha256"}


def validate_reference(value: dict) -> dict:
    if not isinstance(value, dict) or not (
            set(value) == _REFERENCE_FIELDS or set(value) == _REFERENCE_FIELDS | {"regional"}
            and value["regional"] is True
            and value["county_lineage_id"] is None and value["county_report_sha256"] is None):
        raise CommandError("nws_generation_reference", "Select an exact retained gauge report")
    try:
        identifier(value["lineage_id"])
        sha(value["report_sha256"])
        county_lineage, county_sha = value["county_lineage_id"], value["county_report_sha256"]
        if county_lineage is not None or county_sha is not None:
            identifier(county_lineage)
            sha(county_sha)
        gauge = value["gauge_name"]
        if not isinstance(gauge, str) or not 0 < len(gauge) <= 200 or not gauge.strip():
            raise ValueError("invalid_gauge")
    except ValueError:
        raise CommandError("nws_generation_reference", "Select an exact retained gauge report") from None
    return value


def _replay(authority, connection, reference, useful_until, now, *, include_product=False):
    refuse(authority.environment == "local", "nws_generation_local_only")
    reference = validate_reference(reference)
    lineages = [reference["lineage_id"]]
    if reference["county_lineage_id"] is not None:
        lineages.append(reference["county_lineage_id"])
    try:
        hold_latest_issue(connection, reference["lineage_id"], reference["report_sha256"])
        hold_current_report_heads(connection, *lineages)
        prepared = _prepare_retained_gauge(RetainedReportSession(authority.projections), **reference, now=now,
                                          include_product=include_product)
    except ValueError:
        raise CommandError("nws_generation_source_changed", "Refresh the retained rainfall reports") from None
    context = prepared.get("county_notice")
    captured = utc_datetime(prepared["captured_at"])
    if context is not None:
        captured = max(captured, utc_datetime(context["captured_at"]))
    refuse(captured <= now < utc_datetime(useful_until), "nws_generation_source_expired")
    bundle = prepared["bundle"]
    value = dict(schema_version=1, source_key=SOURCE_KEY, source_revision=reference["report_sha256"],
        captured_at=utc_text(captured), useful_until=useful_until, urgent=True, bundle=bundle,
        save=dict(legacy_type=KIND, event_id=bundle["event_id"], score=None, city="", tweet_date="",
            cooldown_exempt=False, review_context={"nws_retained_reports": reference}, evaluator_metadata=None))
    return value, prepared.get("product_text")


def _hold_retained_deadline(connection, value) -> list[str]:
    """A reread or changed county context cannot renew an unchanged gauge issue."""
    from src.commands import postgres_sourced_generation as generation

    deadline = utc_datetime(value["useful_until"])
    event_id = value["save"]["event_id"]
    retained_ids = generation.retained_revision_input_ids(connection, value)
    for identity in retained_ids:
        retained = generation.document(generation.read(connection, generation.INPUT, identity))
        if retained["save"]["event_id"] == event_id:
            refuse(deadline <= utc_datetime(retained["useful_until"]), "nws_generation_deadline_extension")
    return retained_ids


def assert_current(authority, connection, value: dict, now: datetime, *, include_product: bool = False) -> bytes | None:
    reference = value["save"]["review_context"]["nws_retained_reports"]
    actual, raw = _replay(authority, connection, reference, value["useful_until"], now,
                          include_product=include_product)
    refuse(actual == value, "nws_generation_evidence_changed")
    _hold_retained_deadline(connection, actual)
    return raw


def enroll(authority, reference: dict, *, useful_until: str, clock: Callable[[], datetime]) -> dict:
    """Retain the local source input. Generation still needs the usual allowance and editor command."""
    from src.commands import postgres_sourced_generation as generation

    safe_environment()
    refuse(authority.environment == "local", "nws_generation_local_only")
    deadline = utc_text(utc_datetime(useful_until))
    with authority.projections._connection(writing=True) as connection:
        authority._validate(connection)
        _, state = authority._state(connection, lock=True)
        refuse((state.get("publication_control") or {}).get("enabled") is not True, "candidate_publication_must_be_paused")
        now = clock()
        refuse(utc_datetime(deadline) - now > timedelta(minutes=10), "generation_window_or_request_invalid")
        replayed, _ = _replay(authority, connection, reference, deadline, now)
        value = generation.document(replayed)
        brief_id = p._sha(p._canonical(value))
        retained_ids = _hold_retained_deadline(connection, value)
        refuse(brief_id in retained_ids or len(retained_ids) < generation.REVISION_INPUT_LOOKUP_LIMIT,
               "generation_purchase_lookup_bound")
        generation.record(connection, generation.INPUT, brief_id, value)
    return dict(brief_id=brief_id, brief_sha256=brief_id, useful_until=deadline, required_checks="pending",
                publication_approved=False)
