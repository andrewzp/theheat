"""Prompt evidence checks for two-bot story bundles."""

from __future__ import annotations

from src.data import coastal_observed


from dataclasses import dataclass, replace
import hashlib
import re
from numbers import Number
from typing import Any, Literal

from src.two_bot.types import StoryBundle
from src.two_bot.strict_contract import bundle_schema_issues

EvidenceSeverity = Literal["error", "warning"]


@dataclass(frozen=True)
class EvidenceIssue:
    severity: EvidenceSeverity
    code: str
    field: str
    message: str


@dataclass(frozen=True)
class EvidenceAudit:
    signal_kind: str
    event_id: str
    prompt_ready: bool
    issues: tuple[EvidenceIssue, ...]


class EvidenceContractError(ValueError):
    """Raised when a bundle is missing evidence required before generation."""


def thermal_impact_failure(bundle: StoryBundle) -> str | None:
    """A thermal measurement cannot warrant an incident impact in copy."""
    if getattr(bundle, "human_impact", None):
        from src.data.fire_evidence import is_thermal
        if is_thermal(bundle):
            return "thermal detection has no incident-bound impact warrant"
    return None


_SOURCE_LIKE_TOKENS = (
    "source",
    "sender",
    "url",
    "station",
    "gauge",
    "activation",
    "region_id",
    "event_id",
    "storm_id",
)

_UNIT_LABEL_SUFFIXES = (
    "_c",
    "_f",
    "_ft",
    "_gt",
    "_kt",
    "_m",
    "_mb",
    "_mm",
    "_mw",
    "_pct",
    "_ppm",
    "_ppb",
    "_km2",
    "_hectares",
    "_days",
)


def audit_story_bundle(bundle: StoryBundle, *, episode_context=None) -> EvidenceAudit:
    """Return prompt-readiness issues for a StoryBundle.

    Errors mean the writer would receive an unusable evidence packet. Warnings
    surface weak context while allowing generation to continue.
    """

    from src.two_bot.ghcn_readable_warrant import WarrantError, scientific_bundle
    try:
        bundle = scientific_bundle(bundle)
    except WarrantError as exc:
        return EvidenceAudit(signal_kind=getattr(bundle, "signal_kind", ""),
            event_id=getattr(bundle, "event_id", ""), prompt_ready=False,
            issues=(_issue("error", "ghcn_readable_warrant_invalid", "raw_signal_dump.evidence", str(exc)),))

    issues: list[EvidenceIssue] = [_issue("error", code, field, message) for code, field, message in bundle_schema_issues(bundle)]

    _require_text(issues, bundle.signal_kind, "signal_kind", "missing_signal_kind")
    _require_text(issues, bundle.where, "where", "missing_where")
    _require_text(issues, bundle.when, "when", "missing_when")
    _require_text(issues, bundle.event_id, "event_id", "missing_event_id")

    headline_metric = bundle.headline_metric
    if not isinstance(headline_metric, dict) or not headline_metric:
        issues.append(
            _issue(
                "error",
                "missing_headline_metric",
                "headline_metric",
                "headline_metric must be a non-empty object",
            )
        )
    else:
        _require_metric_key(issues, headline_metric, "label")
        _require_metric_key(issues, headline_metric, "value")
        if _numeric_without_unit_signal(headline_metric):
            issues.append(
                _issue(
                    "warning",
                    "numeric_headline_without_unit",
                    "headline_metric",
                    "numeric headline_metric has no unit or unit-bearing label",
                )
            )

    current_facts = bundle.current_facts
    if not isinstance(current_facts, list) or not current_facts:
        issues.append(
            _issue(
                "error",
                "missing_current_facts",
                "current_facts",
                "current_facts must be a non-empty list",
            )
        )
    else:
        _check_fact_list(issues, current_facts, "current_facts")

    historical_context = bundle.historical_context
    if not historical_context:
        issues.append(
            _issue(
                "warning",
                "empty_historical_context",
                "historical_context",
                "historical_context is empty",
            )
        )
    elif isinstance(historical_context, dict):
        _check_nested_fact_dicts(issues, historical_context, "historical_context")
    else:
        issues.append(
            _issue(
                "warning",
                "unexpected_historical_context_shape",
                "historical_context",
                "historical_context should be an object",
            )
        )

    # Bet A (A1): the iron constraint as a pre-writer gate. Every attached
    # human-impact fact must carry its full warrant (claim + value +
    # source_name + url + as_of) or the writer never runs — belt to the
    # retrieval lane's parse-time suspenders. Errors, not warnings: a bundle
    # offering an unwarranted impact claim is unusable, full stop.
    for index, entry in enumerate(getattr(bundle, "human_impact", None) or []):
        if not isinstance(entry, dict) or not (
            all(
                isinstance(entry.get(key), str) and entry.get(key)
                for key in ("claim", "source_name", "url", "as_of")
            )
            and entry.get("value") not in (None, "")
        ):
            issues.append(
                _issue(
                    "error",
                    "impact_entry_unwarranted",
                    f"human_impact[{index}]",
                    "human_impact entries require claim, value, source_name, "
                    "url, and as_of",
                )
            )

    raw_signal_dump = bundle.raw_signal_dump
    if bundle.signal_kind == "source_mapped_fire_perimeter" or isinstance(raw_signal_dump, dict) and (
        raw_signal_dump.get("source_product") == "nifc.wfigs_interagency_perimeters_current"
    ):
        # Closed optional family: existing sealed-runtime bundles never import
        # the local PostgreSQL resolver or acquire any new authority.
        fire_reason: str | None = "resolved_fire_context_required"
        if episode_context is not None:
            from src.two_bot.intern.fire_perimeter import bundle_hold
            fire_reason = bundle_hold(bundle, episode_context)
        if fire_reason:
            issues.append(_issue("error", "mapped_fire_unqualified", "raw_signal_dump", fire_reason))
    if not isinstance(raw_signal_dump, dict) or not raw_signal_dump:
        issues.append(
            _issue(
                "error",
                "missing_raw_signal_dump",
                "raw_signal_dump",
                "raw_signal_dump must be a non-empty object",
            )
        )
    else:
        if len(raw_signal_dump) < 2:
            issues.append(
                _issue(
                    "warning",
                    "sparse_raw_signal_dump",
                    "raw_signal_dump",
                    "raw_signal_dump has fewer than two keys",
                )
            )
        if not _has_source_like_anchor(raw_signal_dump, current_facts):
            issues.append(
                _issue(
                    "warning",
                    "missing_source_anchor",
                    "raw_signal_dump",
                    "no source-like key found in raw_signal_dump or current_facts",
                )
            )

    for reason in coastal_observed.bundle_failures(bundle):
        issues.append(_issue("error", "coastal_source_unqualified", "raw_signal_dump", reason))
    from src.data.awc_observed import bundle_failures as awc_failures
    for reason in awc_failures(bundle):
        issues.append(_issue("error", "awc_observation_unqualified", "raw_signal_dump", reason))
    from src.data.rainfall_observed import bundle_failures as rainfall_report_failures
    for reason in rainfall_report_failures(bundle):
        issues.append(_issue("error", "rainfall_observation_unqualified", "raw_signal_dump", reason))
    if bundle.signal_kind == "observed_river_stage" or (
        isinstance(raw_signal_dump, dict)
        and {"nwps_observed_stage", "nwps_observed_stage_capture_sha256"}.intersection(raw_signal_dump)
    ):
        from src.data.nwps_observed_stage import bundle_hold as river_stage_hold
        if reason := river_stage_hold(bundle):
            issues.append(_issue("error", "river_stage_unqualified", "raw_signal_dump", reason))

    from src.data.air_quality_evidence import bundle_failures as aq_failures
    from src.data.c3s_monthly import bundle_failures as c3s_failures
    from src.data.c3s_daily_record import bundle_failures as c3s_daily_failures
    for reason in c3s_failures(bundle):
        issues.append(_issue("error", "c3s_finding_unqualified", "raw_signal_dump", reason))
    for reason in c3s_daily_failures(bundle):
        issues.append(_issue("error", "c3s_daily_finding_unqualified", "raw_signal_dump", reason))
    for reason in aq_failures(bundle):
        issues.append(_issue("error", "air_quality_window_unqualified", "raw_signal_dump", reason))

    from src.editorial.marine_evidence import bundle_failures as marine_failures
    for reason in marine_failures(bundle):
        issues.append(_issue("error", "marine_source_unqualified", "raw_signal_dump", reason))

    from src.data.fire_evidence import fire_bundle_failures
    if reason := thermal_impact_failure(bundle):
        issues.append(_issue("error", "thermal_source_unqualified", "raw_signal_dump", reason))
    for reason in fire_bundle_failures(bundle):
        issues.append(_issue("error", "thermal_source_unqualified", "raw_signal_dump", reason))

    report = raw_signal_dump.get("evidence") if isinstance(raw_signal_dump, dict) else None
    if bundle.signal_kind == "reported_fire_incident_size" or isinstance(report, dict) and (
        report.get("schema") == "nifc-incident-size-capture-v1"
        or report.get("source_product") == "nifc-wfigs-reported-incident-size-v1"
    ):
        # This collector is absent from the sealed graphics runtime. Other
        # families must not import it; NIFC reports still require its full audit.
        from src.data.fire_footprint import PERSONNEL_EVIDENCE_CLASS, report_bundle_hold, report_personnel_fact
        if reason := report_bundle_hold(bundle):
            issues.append(_issue("error", "nifc_report_unqualified", "raw_signal_dump.evidence", reason))
        impacts = bundle.human_impact or []
        if impacts:
            staffing = [entry for entry in impacts if isinstance(entry, dict)
                        and entry.get("evidence_class") == PERSONNEL_EVIDENCE_CLASS]
            supplied = [entry for entry in impacts if isinstance(entry, dict)
                        and entry.get("evidence_class") == "attributed_report_statement"]
            unbound = len(staffing) + len(supplied) != len(impacts)
            if staffing:
                unbound |= (len(staffing) != 1 or type(staffing[0].get("value")) is not int
                            or staffing[0] != report_personnel_fact(bundle))
            if supplied:
                from src.two_bot.bundle_capture import BundleCaptureError, capture_bundle
                try:
                    source_bundle = capture_bundle(replace(bundle, human_impact=[]))
                    target_sha = hashlib.sha256(source_bundle.serialized.encode()).hexdigest()
                except BundleCaptureError:
                    unbound = True
                else:
                    unbound |= any(
                        entry.get("target_bundle_sha256") != target_sha
                        or not re.fullmatch(r"[0-9a-f]{64}", str(entry.get("retained_text_sha256")))
                        for entry in supplied
                    )
            if unbound:
                issues.append(_issue("error", "nifc_impact_unbound", "human_impact",
                                     "Incident context needs an exact retained record or supplied report"))

    from src.data.temperature_evidence import temperature_aggregate_failures, ghcn_record_point_failures
    from src.data.crw_contract import reference_climatology_failures
    from src.data.coral_evidence import dhw_only_bundle_failures, regional_bundle_failures

    for reason in dhw_only_bundle_failures(bundle):
        issues.append(_issue("error", "dhw_only_alert_unwarranted", "raw_signal_dump", reason))

    for reason in regional_bundle_failures(bundle):
        issues.append(_issue("error", "coral_regional_unqualified", "raw_signal_dump", reason))

    for reason in reference_climatology_failures(bundle):
        issues.append(_issue("error", "crw_climatology_unqualified", "historical_context.reference_climatology", reason))

    for reason in temperature_aggregate_failures(bundle):
        issues.append(_issue("error", "temperature_aggregate_unqualified", "raw_signal_dump", reason))

    for reason in ghcn_record_point_failures(bundle):
        issues.append(_issue("error", "ghcn_record_point_unqualified", "raw_signal_dump", reason))

    # The strict boundary and older shape diagnostics can report the same
    # field. Keep one actionable instruction per code/field/severity.
    unique_issues: dict[tuple[str, str, str], EvidenceIssue] = {}
    for issue in issues:
        unique_issues.setdefault((issue.code, issue.field, issue.severity), issue)
    issues = list(unique_issues.values())
    has_errors = any(issue.severity == "error" for issue in issues)
    return EvidenceAudit(
        signal_kind=bundle.signal_kind,
        event_id=bundle.event_id,
        prompt_ready=not has_errors,
        issues=tuple(issues),
    )


def assert_prompt_ready(bundle: StoryBundle) -> None:
    audit = audit_story_bundle(bundle)
    if audit.prompt_ready:
        return

    codes = ", ".join(issue.code for issue in audit.issues if issue.severity == "error")
    raise EvidenceContractError(f"bundle is not prompt-ready: {codes}")


def _issue(
    severity: EvidenceSeverity,
    code: str,
    field: str,
    message: str,
) -> EvidenceIssue:
    return EvidenceIssue(
        severity=severity,
        code=code,
        field=field,
        message=message,
    )


def _require_text(
    issues: list[EvidenceIssue],
    value: Any,
    field: str,
    code: str,
) -> None:
    if not isinstance(value, str) or not value.strip():
        issues.append(
            _issue("error", code, field, f"{field} must be a non-empty string")
        )


def _require_metric_key(
    issues: list[EvidenceIssue],
    headline_metric: dict[str, Any],
    key: str,
) -> None:
    if key not in headline_metric or headline_metric[key] in (None, ""):
        issues.append(
            _issue(
                "error",
                f"missing_headline_metric_{key}",
                f"headline_metric.{key}",
                f"headline_metric.{key} is required",
            )
        )


def _check_fact_list(
    issues: list[EvidenceIssue],
    facts: list[Any],
    field: str,
) -> None:
    for index, fact in enumerate(facts):
        if not isinstance(fact, dict):
            issues.append(
                _issue(
                    "warning",
                    "fact_not_object",
                    f"{field}[{index}]",
                    f"{field}[{index}] should be an object",
                )
            )
            continue
        if "label" not in fact or fact["label"] in (None, ""):
            issues.append(
                _issue(
                    "warning",
                    "fact_missing_label",
                    f"{field}[{index}].label",
                    f"{field}[{index}].label is missing",
                )
            )
        if "value" not in fact:
            issues.append(
                _issue(
                    "warning",
                    "fact_missing_value",
                    f"{field}[{index}].value",
                    f"{field}[{index}].value is missing",
                )
            )
        if fact.get("from_cache") is True:
            issues.append(
                _issue(
                    "error",
                    "cached_reading_in_story_bundle",
                    f"{field}[{index}].from_cache",
                    "cached last-good readings cannot be used for story bundles",
                )
            )


def _check_nested_fact_dicts(
    issues: list[EvidenceIssue],
    values: dict[str, Any],
    field: str,
) -> None:
    for key, value in values.items():
        if key == "reference_climatology":
            # This versioned object has its own strict source/methodology check.
            continue
        if not isinstance(value, dict):
            continue
        if "label" not in value or value["label"] in (None, ""):
            issues.append(
                _issue(
                    "warning",
                    "fact_missing_label",
                    f"{field}.{key}.label",
                    f"{field}.{key}.label is missing",
                )
            )
        if "value" not in value:
            issues.append(
                _issue(
                    "warning",
                    "fact_missing_value",
                    f"{field}.{key}.value",
                    f"{field}.{key}.value is missing",
                )
            )


def _numeric_without_unit_signal(headline_metric: dict[str, Any]) -> bool:
    value = headline_metric.get("value")
    if not isinstance(value, Number) or isinstance(value, bool):
        return False
    if headline_metric.get("unit"):
        return False
    label = str(headline_metric.get("label", "")).lower()
    return not label.endswith(_UNIT_LABEL_SUFFIXES)


def _has_source_like_anchor(
    raw_signal_dump: dict[str, Any],
    current_facts: Any,
) -> bool:
    keys = {str(key).lower() for key in raw_signal_dump}
    if isinstance(current_facts, list):
        for fact in current_facts:
            if isinstance(fact, dict):
                label = fact.get("label")
                if label is not None:
                    keys.add(str(label).lower())

    return any(
        token in key
        for key in keys
        for token in _SOURCE_LIKE_TOKENS
    )


def evidence_rejection_details(bundle: StoryBundle, audit: EvidenceAudit) -> dict:
    """Retain the rejected candidate and repair instructions in its ledger row."""
    from src.two_bot.strict_contract import CONTRACT_VERSION, review_snapshot

    # to_dict itself can fail on a malformed related-signal object. The dataclass
    # fields still describe the received packet and are retained diagnostically.
    try:
        received = bundle.to_dict()
    except (TypeError, ValueError, AttributeError, RecursionError, OverflowError):
        received = vars(bundle)
    return {
        "contract_version": CONTRACT_VERSION,
        "status": "needs_evidence_repair",
        "issues": [{"code": issue.code, "field": issue.field, "message": issue.message}
                   for issue in audit.issues if issue.severity == "error"],
        "candidate_bundle": review_snapshot(received),
    }
