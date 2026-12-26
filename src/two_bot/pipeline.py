"""Stage orchestration for the two-bot pipeline."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
import re
from typing import Any

from src import config
from src.data.firms import FireEvent
from src.editorial.revisions import accepted_writer_observation, fingerprint, text_hash
from src.state_schema import BotState
from src.two_bot import critic, fact_check, memory, request_archive, writer
from src.two_bot.bundle_capture import BundleCapture
from src.two_bot.rejected_candidate import (
    capture_copy_rejection, capture_critic_rejection, capture_safety_rejection, capture_stage_input, stage_unavailable,
)
from src.two_bot.evidence_contract import audit_story_bundle, evidence_rejection_details
from src.two_bot.intern import build_fire_bundle
from src.two_bot.retry import BudgetExhaustedError
from src.two_bot.provider_preflight import current_provider_preflight
from src.two_bot.strict_contract import model_failure_snapshot
from src.two_bot.json_utils import model_response_diagnostic
from src.two_bot.types import FactCheckResult, MemorySlice, StoryBundle, WriterResult
from src.two_bot.source_links import format_source_link
from src.voice.safety import run_safety_pipeline


_FORBIDDEN_CLAIM_SIGNAL_KINDS = ("regional_anomaly", "heat_records_cluster")
# Story kinds that need an independently current source owner: one writer
# sample, no revise loop and the required critic, at every attempt.
_CURRENT_SOURCE_KINDS = ("official_warning", "nhc_advisory")
# Only fixed rule identifiers may appear in the public job log. The detailed
# local rejection and the required checker's response stay in private evidence.
_LOGGABLE_RAINFALL_RULES = frozenset({
    "rainfall_text_invalid",
    "rainfall_citation_required",
    "rainfall_satellite_estimate_label_required",
    "rainfall_quantity_label_required",
    "rainfall_point_scope_required",
    "rainfall_country_required",
    "rainfall_daily_window_required",
    "rainfall_date_required",
    "rainfall_unsupported_claim",
    "rainfall_text_source_invalid",
})


def _forbidden_claim_violation(tweet: str, bundle: StoryBundle) -> str | None:
    """§F deterministic honesty gate (Layer 0) for bundles carrying a curated
    ``historical_context.forbidden_claims`` denylist.

    For ``regional_anomaly`` this catches bare-region / national / area-weighted
    framings (see build_regional_anomaly_bundle). For ``heat_records_cluster`` (#414)
    it blocks single-cause synoptic attributions ("heat dome", blocking ridge, …) —
    the bundle proves clustered records, not their cause. Rejects any draft whose
    text contains a forbidden substring (case-insensitive). This is the LOAD-BEARING
    honesty layer; the writer prompt + fact-check + safety regex are backstops.
    Returns the matched phrase, or None when clean / not a guarded signal_kind.
    """
    if bundle.signal_kind not in _FORBIDDEN_CLAIM_SIGNAL_KINDS:
        return None
    # Normalize Unicode curly apostrophes to straight before matching: the writer
    # is Gemini, which routinely emits U+2019, and the possessive forbidden_claims
    # ("{region}'s average") use a straight apostrophe — so a curly-apostrophe
    # draft would otherwise EVADE this load-bearing gate. (safety.py:137 learned
    # the same lesson for date phrasing.)
    low = tweet.lower().replace("’", "'").replace("‘", "'")
    for phrase in bundle.historical_context.get("forbidden_claims", []):
        if phrase and phrase.lower() in low:
            return phrase
    return None


# Phase D deterministic cross-signal honesty gate (Layer 0). related_signals carry
# only verified FACTS, never a verifiable RELATION — so a draft that was handed
# them may enumerate ("the same week, X and Y") but must not assert causation, a
# shared cause/system, a trend, or that they're two expressions of one thing. The
# fact-checker is deliberately permissive ("when in doubt, ACCEPT"), so this CODE
# gate is the load-bearing FIRST layer of the protection (codex must-fix #1),
# backstopped at activation by the F3 critic ("default to KILL") and the
# voice-regression gate (see the activation runbook). The list is intentionally
# broad — causal/synthesis word STEMS, substring-matched — because a false kill of
# a multi-signal draft is the safe direction vs an unverifiable claim shipping, and
# the only allowed cross-signal form (bare enumeration) uses none of these. A
# substring denylist can never be paraphrase-complete; that residual is what the
# critic + voice-regression cover. ``co2``/``ch4``/global kinds never reach this
# gate (they're excluded from windowing), so stems like "fuel" won't false-kill a
# "fossil fuel" emissions tweet.
_CROSS_SIGNAL_BANNED_PHRASES: tuple[str, ...] = (
    # explicit pattern / causation framing
    "global pattern", "broader pattern", "larger pattern", "pattern of",
    "fingerprint", "signature of",
    "driven by", "driving", "driver", "driven", "drives",
    "fuel", "feeding", "feeds the", "feed the",
    "caused by", "causing", "the cause", "common cause", "root cause",
    "because of", "due to", "result of", "resulting from", "stems from",
    "stem from", "leads to", "leading to", "behind the", "behind both",
    "behind these", "trigger", "stok",
    # connection / correlation
    "linked", "link between", "connected", "connection between", "tied to",
    "tied together", "tie to", "correlat", "relationship between", "in common",
    "share a", "shares a", "share the same", "common thread", "common root",
    "interconnect", "all connected", "no coincidence", "not a coincidence",
    "not coincidental", "no accident", "not by chance",
    # amplification / compounding / worsening
    "amplif", "intensif", "exacerbat", "worsen", "worse", "compound",
    "accelerat", "magnif", "supercharg", "turbocharg",
    # systemic / trend / shared-expression framing
    "trend", "systemic", "same system", "same conditions", "same forces",
    "same story", "same root", "same driver", "feedback", "cascade",
    "ripple effect", "knock-on", "expression of", "expressions of",
    "manifestation", "symptom of", "symptoms of", "two sides of", "two faces of",
    "shared cause", "converg", "part of a", "part of the same",
)

# RelatedSignal contains no shared-event warrant. Co-occurrence cannot support
# these compact identity assertions either. Keep the vocabulary bounded: "one
# country" and "same day" are valid enumeration, not claims of a single event.
_SHARED_EVENT_ASSERTION = re.compile(
    r"\b(?:one|single|same)\s+"
    r"(?:(?:weather|dust|smoke|heat|cold|rain|rainfall|snow|ice|flood|fire|tropical)\s+){0,2}"
    r"(?:event|system|storm|episode|heatwave|coldwave|wave|plume|outbreak|cyclone|hurricane|typhoon|wildfire|flood)\b"
)


def _cross_signal_violation(tweet: str, bundle: StoryBundle) -> str | None:
    """Reject named shared-event upgrades of separately sourced measurements.

    Applies to related signals and paired marine products. Bare enumeration still
    needs ordinary required checks. Other single-event drafts are unaffected.
    """
    from src.editorial.marine_evidence import is_marine
    if not getattr(bundle, "related_signals", None) and not is_marine(bundle):
        return None
    low = tweet.lower().replace("’", "'").replace("‘", "'")
    for phrase in _CROSS_SIGNAL_BANNED_PHRASES:
        if phrase in low:
            return phrase
    # Normalize spacing and common Unicode hyphens only for this new rule, so
    # existing substring behavior and its established diagnostics stay intact.
    normalized = re.sub(r"[\s\-\u2010-\u2015\u2212]+", " ", low)
    match = _SHARED_EVENT_ASSERTION.search(normalized)
    if match:
        return match.group(0)
    return None


def _critic_enabled() -> bool:
    """Operations kill-switch for the critic stage.

    Defaults to enabled. Set ``THEHEAT_CRITIC_ENABLED=0`` (or
    ``false``/``off``/``no``) to skip the critic without touching the
    code path — useful if the critic ever starts over-killing drafts
    in production and we need to triage without a deploy.
    """

    raw = os.environ.get("THEHEAT_CRITIC_ENABLED", "").strip().lower()
    return raw not in {"0", "false", "off", "no"}


def _writer_samples() -> int:
    try:
        return max(1, int(os.environ.get("THEHEAT_WRITER_SAMPLES", str(config.WRITER_SAMPLES))))
    except ValueError:
        return config.WRITER_SAMPLES


def _critic_revise_enabled() -> bool:
    raw = os.environ.get("THEHEAT_CRITIC_REVISE_ENABLED")
    if raw is None:
        return config.CRITIC_REVISE_ENABLED
    return raw.strip().lower() in {"1", "true", "on", "yes"}


def _revision_constraint(previous_tweet: str, revise_instruction: str) -> str:
    return (
        f"Previous draft: {previous_tweet}\n"
        f"The critic requires: {revise_instruction}"
    )


def _audit_bundle_for_generation(
    bundle: StoryBundle,
    state: BotState,
    *,
    record_kill: Callable[[str, str], None] | None = None,
    prefix: str = "",
    result_out: dict | None = None,
) -> bool:
    from src.data.fire_identity import legacy_history_reason
    fire_hold = legacy_history_reason(state, bundle.event_id)
    if fire_hold:
        if record_kill is not None:
            record_kill("fire_history", fire_hold)
        print(f"[two_bot.pipeline] {prefix}Fire history hold: {fire_hold}")
        return False
    audit = audit_story_bundle(bundle)
    warning_codes = [issue.code for issue in audit.issues if issue.severity == "warning"]
    if warning_codes:
        print(
            f"[two_bot.pipeline] {prefix}Evidence warnings "
            f"({bundle.signal_kind}): {', '.join(warning_codes)}"
        )

    if audit.prompt_ready:
        return True

    reason = "; ".join(f"{issue.code} ({issue.field}): {issue.message}" for issue in audit.issues if issue.severity == "error") or "unknown"
    if result_out is not None:
        result_out["evidence_readiness"] = evidence_rejection_details(bundle, audit)
    print(
        f"[two_bot.pipeline] {prefix}Evidence contract rejected "
        f"{bundle.signal_kind} draft: {reason}"
    )
    if record_kill is not None:
        record_kill("evidence_contract", reason)
    return False


def _writer_sample_slate(
    bundle: StoryBundle,
    memory_slice: MemorySlice,
    samples: int,
) -> list[WriterResult]:
    from src.two_bot.trial_budget import current_trial, TrialStopped
    if current_trial() is not None and samples != 1:
        raise TrialStopped("trial_requires_one_writer_sample")
    if samples <= 1:
        return [writer.write_tweet(bundle, memory_slice)]
    from src.two_bot.call_inventory import submit_in_context
    with ThreadPoolExecutor(max_workers=samples) as executor:
        # Each sample joins the same candidate attempt/operation (own context copy).
        futures = [
            submit_in_context(executor, writer.write_tweet, bundle, memory_slice)
            for _ in range(samples)
        ]
        return [future.result() for future in futures]


def _warning_boundary(bundle, record_kill, *, candidate=None) -> bool:
    from src.editorial.official_warning import WarningHold
    from src.editorial.warning_runtime import guard_warning_generation_settings, guard_warning_story
    from src.two_bot.intern.nwps_forecast import forecast_clock, forecast_source_hold, forecast_text_hold, is_nwps_forecast
    try:
        guard_warning_story(bundle, candidate=candidate)
        nwps = is_nwps_forecast(bundle)
        if nwps:
            hold = forecast_source_hold(bundle.to_dict(), live=False, clock=forecast_clock)
            if not hold and candidate is not None:
                hold = forecast_text_hold(candidate)
            if hold:
                record_kill("nwps_source", hold)
                return False
        if nwps or getattr(bundle, "signal_kind", None) in _CURRENT_SOURCE_KINDS:
            guard_warning_generation_settings()
        return True
    except WarningHold as exc:
        record_kill("warning_source", exc.code)
        return False


def _check_safety_honesty_fact(
    tweet: str,
    bundle: StoryBundle,
    state: BotState,
    *,
    record_kill: Callable[[str, str], None],
    mark_stage: Callable[[str, str], None] | None = None,
    result_out: dict | None = None,
    candidate_attempt: int = 1,
    generation_input: BundleCapture | None = None,
) -> FactCheckResult | None:
    if not _warning_boundary(bundle, record_kill, candidate=tweet):
        return None
    if bundle.signal_kind == "observed_river_stage":
        from src.data.nwps_observed_stage import copy_hold
        if stage_hold := copy_hold(bundle, tweet):
            record_kill("river_stage_source", stage_hold)
            return None
    forbidden_hit = _forbidden_claim_violation(tweet, bundle)
    if forbidden_hit is not None:
        print(
            f"[two_bot.pipeline] Honesty gate rejected {bundle.signal_kind} "
            f"draft: forbidden claim {forbidden_hit!r}"
        )
        record_kill("honesty_gate", f"forbidden claim: {forbidden_hit!r}")
        return None

    cross_signal_hit = _cross_signal_violation(tweet, bundle)
    if cross_signal_hit is not None:
        print(
            f"[two_bot.pipeline] Cross-signal honesty gate rejected "
            f"{bundle.signal_kind} draft: {cross_signal_hit!r}"
        )
        record_kill("cross_signal", f"unverifiable cross-signal claim: {cross_signal_hit!r}")
        return None

    # Existing deterministic rules can reject unsupported/reused text without
    # buying safety or factual-model work. They never grant a completed pass.
    from src.two_bot.rejected_candidate import capture_fact_input, capture_fact_rejection
    captured_input = capture_fact_input(bundle) if result_out is not None else None
    fact_origin = "local_precheck"
    fact_result = fact_check.local_rejection(tweet, [], bundle, state)
    if fact_result is None:
        # Free deterministic copy rules (Andrew's editorial direction) reject an
        # unmistakable sterile/padded shape before any paid check. None is no pass.
        from src.two_bot.copy_gates import copy_rejection
        copy_hit = copy_rejection(tweet, bundle)
        if copy_hit is not None:
            if result_out is not None:
                result_out["rejected_candidate"] = (
                    capture_copy_rejection(tweet, bundle, capture_stage_input(bundle, generation_input),
                                           copy_hit, attempt=candidate_attempt)
                    if generation_input is not None else
                    stage_unavailable("copy_gate", candidate_attempt, "generation_input_unavailable"))
            if mark_stage is not None:
                mark_stage("copy_gate", "kill")
            record_kill("copy_gate", copy_hit)
            return None
        safety_input = (capture_stage_input(bundle, generation_input)
                        if result_out is not None and generation_input is not None else None)
        if not _warning_boundary(bundle, record_kill, candidate=tweet):
            return None
        safety_passed, safety_reason = run_safety_pipeline(tweet)
        if not safety_passed:
            print(
                f"[two_bot.pipeline] Safety rejected {bundle.signal_kind} "
                f"draft ({model_response_diagnostic(safety_reason)})"
            )
            if result_out is not None and safety_input is not None:
                result_out["rejected_candidate"] = capture_safety_rejection(
                    tweet, bundle, safety_input, safety_passed, safety_reason, attempt=candidate_attempt,
                )
            if safety_reason == "safety_unavailable: google_http_402":
                raise BudgetExhaustedError("safety: provider billing exhausted: google_http_402")
            record_kill("safety", safety_reason or "unknown")
            return None

        if not _warning_boundary(bundle, record_kill, candidate=tweet):
            return None
        fact_origin = "required_checker"
        fact_result = fact_check.fact_check(tweet, [], bundle, state)
    if not fact_result.passed:
        failures_str = "; ".join(fact_result.failures)
        rules = _LOGGABLE_RAINFALL_RULES.intersection(fact_result.failures) if fact_origin == "local_precheck" else set()
        rule_log = f" local_rules={','.join(sorted(rules))}" if rules else ""
        kind = fact_check.rejection_kind(fact_result)
        kind_log = f" rejection_kind={kind}" if kind is not None else ""
        print(
            f"[two_bot.pipeline] Fact-check rejected {bundle.signal_kind} "
            f"draft ({model_response_diagnostic(fact_result.raw_response)}) check_path={fact_origin}{rule_log}{kind_log}"
        )
        if result_out is not None:
            result_out.setdefault("model_diagnostics", []).append(
                model_failure_snapshot("fact_check", fact_result.raw_response)
            )
            if captured_input is not None:
                result_out["rejected_candidate"] = capture_fact_rejection(
                    tweet, bundle, captured_input, fact_result,
                    origin=fact_origin, attempt=candidate_attempt,
                )
        if mark_stage is not None:
            mark_stage("fact_check", "kill")
        record_kill("fact_check", failures_str or "unknown")
        return None
    if mark_stage is not None:
        mark_stage("fact_check", "pass")
    return fact_result


def generate_draft(
    bundle: StoryBundle,
    state: BotState,
    *,
    result_out: dict | None = None,
    candidate_observer: Callable[[str, int], None] | None = None,
) -> dict | None:
    """Run the full pipeline (writer → claim extract → fact-check) and
    return a save_draft-ready dict. Publish memory is recorded only after
    successful posting. Returns a save_draft-ready dict, or
    ``None`` if the writer kills, fact-check rejects, or anything raises.

    An optional internal observer can retain the exact selected text before
    required checks. Observation grants no check, review or approval. A failed
    observer stops this candidate before downstream calls; normal callers omit it.

    Signal-agnostic. The bundle's ``signal_kind`` carries the type
    forward so the writer can dispatch on it. Used by every live signal
    type that has a bundle builder; raw signal types still go through
    the voice generator until they get builders.

    Returns:
        ``{"text": str, "event_id": str, "type": str, "two_bot_metadata": dict}``
        on success. None otherwise.

    If ``result_out`` is provided, on every None-return path it will be
    populated with ``{"kill_stage": str, "kill_reason": str}`` so callers
    can record a suppression with the actual cause. Without this hook
    pipeline errors are visible only in stdout — invisible to the
    dashboard. (Found 2026-05-07: GHCN bundles dying with
    ``Object of type date is not JSON serializable`` for ~13 hours
    before anyone noticed, because the catch-all swallowed the stack.)

    Never raises.
    """

    # Phase A funnel telemetry: per-candidate terminal pass|kill per stage.
    # REVISE re-runs overwrite a stage's outcome (terminal wins), so each
    # stage counts a candidate once. Mirrored into result_out for the drain.
    stage_outcomes: dict[str, str] = {}
    if result_out is not None:
        # A caller may reuse its telemetry dict. A prior model verdict must
        # never authorize caching a later style, transport or contract failure.
        for field in ("cacheable", "kill_scope", "kill_code", "negative_cache_recorded",
                      "negative_cache_input_sha", "negative_cache_epoch", "provider_preflight",
                      "kill_stage", "kill_reason", "model_diagnostics", "evidence_readiness",
                      "rejected_candidate", "rainfall_critic_request_sha"):
            result_out.pop(field, None)
        result_out["stage_outcomes"] = stage_outcomes
        # Explicit operation accounting: False until the first writer call starts.
        result_out["writer_started"] = False

    def _record_kill(stage: str, reason: str) -> None:
        # Opt-in private evidence binding only; a no-op unless capture is open.
        request_archive.note_stage_outcome(stage, "kill", reason)
        if result_out is not None:
            result_out["kill_stage"] = stage
            result_out["kill_reason"] = reason

    def _mark_stage(stage: str, outcome: str) -> None:
        request_archive.note_stage_outcome(stage, outcome)
        stage_outcomes[stage] = outcome
        if result_out is not None:
            result_out["stage_outcomes"] = stage_outcomes

    def _observe_candidate(text: str, attempt: int) -> None:
        request_archive.note_candidate(text, attempt)
        if candidate_observer is not None:
            try:
                candidate_observer(text, attempt)
            except Exception:
                # Observer exceptions can contain private text or disk paths.
                raise RuntimeError("candidate_observation_failed") from None

    from src.editorial.policy import current_editorial_policy
    from src.editorial.official_warning import WarningHold
    from src.editorial.warning_runtime import begin_warning_provider_scope, end_warning_provider_scope
    warning_provider_token = None
    checked_policy = current_editorial_policy()
    try:
        from src.two_bot.ghcn_readable_warrant import WarrantError, prepare_bundle
        try:
            bundle = prepare_bundle(bundle)
        except WarrantError as exc:
            _record_kill("bundle_retention", str(exc))
            return None
        from src.editorial.observed_scope import MESSAGE, story_hold
        if scope_hold := story_hold(bundle):
            _record_kill("editorial_scope", scope_hold + ": " + MESSAGE)
            return None
        if checked_policy is None:
            _record_kill("editorial_policy", "Current editorial policy cannot be established")
            return None
        if not _warning_boundary(bundle, _record_kill):
            return None
        if not _audit_bundle_for_generation(bundle, state, record_kill=_record_kill, result_out=result_out):
            return None
        from src.editorial import nino12_monthly_story as nino12
        from src.orchestrator.common import _utc_now
        from src.editorial.approval import autoship_on_critic_pass_enabled
        from src.editorial.publication import automatic_publication_policy
        from src.media import ghcn_record_card

        ghcn_graphic = (ghcn_record_card.enabled() and ghcn_record_card.candidate(bundle)
                        and automatic_publication_policy(state)["enabled"] and autoship_on_critic_pass_enabled())
        if ghcn_graphic:
            if not _critic_enabled():
                _record_kill("ghcn_graphic", "ghcn_graphic_critic_required")
                return None
            try:
                prepared = ghcn_record_card.render(bundle.to_dict())
                ghcn_record_card.require_source_date(prepared["descriptor"], now=_utc_now)
            except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError):
                _record_kill("ghcn_graphic", "ghcn_graphic_unavailable")
                return None
        if bundle.signal_kind == "observed_river_stage":
            from src.data import nwps_observed_stage
            if stage_hold := (nwps_observed_stage.generation_hold(bundle, _utc_now())
                              or nwps_observed_stage.astor_operation_hold(bundle, state)):
                _record_kill("river_stage_source", stage_hold)
                return None

        monthly_nino12 = nino12.is_nino12(bundle)
        if monthly_nino12:
            if not nino12.is_direct(bundle) or nino12.expected_copy(bundle) is None:
                _record_kill("nino12_source", nino12.COPY_HOLD)
                return None
            if not _critic_enabled():
                _record_kill("nino12_source", "nino12_critic_required")
                return None
            if not nino12.nomination_context_matches(bundle.when[:7]):
                _record_kill("nino12_source", "nino12_explicit_report_run_required")
                return None
            if hold := nino12.current_bundle_hold(bundle, live=True, clock=_utc_now):
                _record_kill("nino12_source", hold)
                return None
        from src.data import coastal_observed
        if source_hold := coastal_observed.current_bundle_hold(bundle, live=True):
            _record_kill("coastal_source", source_hold)
            return None
        from src.data import awc_observed, awc_gust
        if source_hold := (awc_gust.operation_hold(bundle, state)
                           or awc_observed.current_bundle_hold(bundle, live=True)):
            _record_kill("awc_source", source_hold)
            return None
        from src.data import rainfall_observed
        if source_hold := rainfall_observed.operation_hold(bundle, state):
            _record_kill("rainfall_source", source_hold)
            return None
        if source_hold := rainfall_observed.current_bundle_hold(bundle, live=True):
            _record_kill("rainfall_source", source_hold)
            return None
        from src.editorial import spc_tornado_story
        if spc_tornado_story.is_family(bundle):
            if not spc_tornado_story.scheduled_drafting_allowed(state) or not _critic_enabled():
                _record_kill("spc_source", "spc_scheduled_checks_required")
                return None
            if source_hold := (spc_tornado_story.episode_hold(bundle, state.get("drafts", []))
                               or spc_tornado_story.source_hold(
                                   bundle, now=_utc_now, live=True, minimum_delay=spc_tornado_story.AUTO_DELAY)):
                _record_kill("spc_source", source_hold)
                return None
            from src.media import spc_tornado_card

            try:
                spc_tornado_card.render(bundle.to_dict())
            except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                _record_kill("spc_source", "spc_graphic_unavailable")
                return None
        from src.editorial import arpae_reno_story
        if arpae_reno_story.is_family(bundle):
            if not arpae_reno_story.scheduled_drafting_allowed(state):
                _record_kill("reno_source", "reno_scheduled_drafting_disabled")
                return None
            if not _critic_enabled():
                _record_kill("reno_source", "reno_critic_required")
                return None
            if source_hold := (arpae_reno_story.episode_hold(bundle, state.get("drafts", []))
                               or arpae_reno_story.source_hold(
                                   bundle, now=_utc_now, live=True, minimum_delay=arpae_reno_story.AUTO_DELAY)):
                _record_kill("reno_source", source_hold)
                return None
            from src.media import arpae_reno_card

            try:
                arpae_reno_card.render(bundle.to_dict())
            except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                _record_kill("reno_source", "reno_graphic_unavailable")
                return None
        from src.editorial import asuncion_river_story, gwis_wildfire_story
        from src.editorial import wis2_wind_story

        wis2 = wis2_wind_story.is_family(bundle)
        if wis2:
            if not _critic_enabled():
                _record_kill("wis2_source", "wis2_critic_required")
                return None
            if source_hold := (wis2_wind_story.episode_hold(bundle, state)
                               or wis2_wind_story.source_hold(
                                   bundle, now=_utc_now, live=True, minimum_delay=wis2_wind_story.AUTO_DELAY,
                               )):
                _record_kill("wis2_source", source_hold)
                return None
            from src.media import wis2_wind_card

            try:
                wis2_wind_card.render(bundle.to_dict())
            except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                _record_kill("wis2_source", "wis2_graphic_unavailable")
                return None
        gwis = gwis_wildfire_story.is_family(bundle)
        if gwis:
            if not _critic_enabled():
                _record_kill("gwis_source", "gwis_critic_required")
                return None
            if source_hold := (gwis_wildfire_story.nomination_hold(bundle, state.get("drafts", []))
                               or gwis_wildfire_story.source_hold(bundle, now=_utc_now, live=True)):
                _record_kill("gwis_source", source_hold)
                return None
            from src.media import gwis_wildfire_card

            try:
                gwis_wildfire_card.render(bundle.to_dict())
            except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                _record_kill("gwis_source", "gwis_graphic_unavailable")
                return None
        asuncion = asuncion_river_story.is_family(bundle)
        if asuncion:
            if not _critic_enabled():
                _record_kill("asuncion_source", "asuncion_critic_required")
                return None
            if source_hold := (asuncion_river_story.nomination_hold(bundle, state.get("drafts", []))
                               or asuncion_river_story.source_hold(bundle, now=_utc_now, live=True)):
                _record_kill("asuncion_source", source_hold)
                return None
            from src.media import asuncion_river_card

            try:
                asuncion_river_card.render(bundle.to_dict())
            except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                _record_kill("asuncion_source", "asuncion_graphic_unavailable")
                return None
        from src.editorial import ina_river_story
        ina = ina_river_story.is_family(bundle)
        if ina:
            if not _critic_enabled():
                _record_kill("ina_source", "ina_critic_required")
                return None
            if source_hold := (ina_river_story.episode_history_hold(bundle, state.get("drafts", []))
                               or ina_river_story.source_hold(bundle, now=_utc_now, live=True)):
                _record_kill("ina_source", source_hold)
                return None
        from src.editorial import eccc_area_story, eccc_pressure_story
        eccc = eccc_area_story.is_family(bundle)
        if eccc:
            if not _critic_enabled():
                _record_kill("eccc_source", "eccc_critic_required")
                return None
            if source_hold := (eccc_area_story.episode_hold(bundle, state.get("drafts", []))
                               or eccc_area_story.source_hold(bundle, now=_utc_now, live=True)):
                _record_kill("eccc_source", source_hold)
                return None
        if eccc_pressure_story.is_family(bundle):
            if not _critic_enabled():
                _record_kill("eccc_pressure_source", "eccc_pressure_critic_required")
                return None
            if source_hold := eccc_pressure_story.source_hold(bundle, now=_utc_now, live=True):
                _record_kill("eccc_pressure_source", source_hold)
                return None
            from src.media import eccc_pressure_card

            if eccc_pressure_card.enabled():
                try:
                    eccc_pressure_card.render(bundle.to_dict())
                except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                    _record_kill("eccc_pressure_source", "eccc_pressure_graphic_unavailable")
                    return None
        from src.editorial import jtwc_position_story
        jtwc_position = jtwc_position_story.is_family(bundle)
        if jtwc_position:
            if not _critic_enabled():
                _record_kill("jtwc_position_source", "jtwc_position_critic_required")
                return None
            if source_hold := jtwc_position_story.source_hold(
                bundle, now=_utc_now, live=True, history=state.get("cyclone_wind_history", {}),
                minimum_delay=jtwc_position_story.AUTO_DELAY,
            ):
                _record_kill("jtwc_position_source", source_hold)
                return None
            from src.media import jtwc_position_card

            if jtwc_position_card.enabled():
                try:
                    jtwc_position_card.render(bundle.to_dict())
                except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                    _record_kill("jtwc_position_source", "jtwc_graphic_unavailable")
                    return None
        from src.editorial import cge_flood_story, mato_grosso_flood_story
        mato_flood = mato_grosso_flood_story.is_family(bundle)
        if mato_flood:
            if not _critic_enabled():
                _record_kill("mato_source", "mato_critic_required")
                return None
            if source_hold := (mato_grosso_flood_story.episode_hold(bundle, state.get("drafts", []))
                               or mato_grosso_flood_story.source_hold(
                                   bundle, now=_utc_now, live=True, minimum_delay=mato_grosso_flood_story.AUTO_DELAY,
                               )):
                _record_kill("mato_source", source_hold)
                return None
            from src.media import mato_grosso_flood_card

            try:
                mato_grosso_flood_card.render(bundle.to_dict())
            except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                _record_kill("mato_source", "mato_graphic_unavailable")
                return None
        cge = cge_flood_story.is_family(bundle)
        if cge:
            if not _critic_enabled():
                _record_kill("cge_source", "cge_critic_required")
                return None
            if source_hold := (cge_flood_story.episode_hold(bundle, state.get("drafts", []))
                               or cge_flood_story.source_hold(bundle, now=_utc_now, live=True)):
                _record_kill("cge_source", source_hold)
                return None
        from src.editorial import nws_rain_story
        nws_rain = nws_rain_story.is_family(bundle)
        if nws_rain:
            if not _critic_enabled():
                _record_kill("nws_rain_source", "nws_rain_critic_required")
                return None
            if source_hold := (nws_rain_story.episode_hold(bundle, state.get("drafts", []))
                               or nws_rain_story.source_hold(bundle, now=_utc_now, live=True)):
                _record_kill("nws_rain_source", source_hold)
                return None
            from src.media import nws_rain_card
            try:
                nws_rain_card.render(bundle.to_dict())
            except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                _record_kill("nws_rain_source", "nws_rain_graphic_unavailable")
                return None
        from src.editorial import jma_snow_story, nws_snow_story
        from src.media import jma_snow_card, nws_snow_card
        snow_record = False
        for snow, snow_card, source in (
            (jma_snow_story, jma_snow_card, "jma_snow"),
            (nws_snow_story, nws_snow_card, "nws_snow"),
        ):
            if not snow.is_family(bundle):
                continue
            snow_record = True
            if not _critic_enabled():
                _record_kill(f"{source}_source", f"{source}_critic_required")
                return None
            if source_hold := (snow.episode_hold(bundle, state.get("drafts", []))
                               or snow.source_hold(bundle, now=_utc_now, live=True)):
                _record_kill(f"{source}_source", source_hold)
                return None
            try:
                snow_card.render(bundle.to_dict())
            except (ValueError, TypeError, OSError, OverflowError, RecursionError):
                _record_kill(f"{source}_source", f"{source}_graphic_unavailable")
                return None
        from src.data.c3s_monthly import KIND as C3S_KIND, current_bundle_hold
        if bundle.signal_kind == C3S_KIND and (source_hold := current_bundle_hold(bundle, live=True)):
            _record_kill("c3s_source", source_hold)
            return None

        from src.two_bot.bundle_capture import BundleCaptureError, capture_bundle
        try:
            checked_bundle = capture_bundle(bundle)
        except BundleCaptureError as exc:
            _mark_stage("bundle_retention", "kill")
            _record_kill("bundle_retention", str(exc))
            return None

        warning_provider_token = begin_warning_provider_scope(bundle, checked_bundle)

        preflight = current_provider_preflight(critic_enabled=_critic_enabled())
        if result_out is not None:
            result_out["provider_preflight"] = preflight
        if preflight["status"] == "blocked":
            _mark_stage("provider_preflight", "kill")
            _record_kill("provider_preflight", "; ".join(
                row["stage"] + ": " + row["reason"] for row in preflight["blocked_stages"]
            ))
            return None

        memory_slice = memory.build_memory_slice(state, bundle)
        request_archive.note_generation_input(bundle.event_id, bundle.signal_kind, checked_bundle, memory_slice)
        if not _warning_boundary(bundle, _record_kill):
            return None
        from src.two_bot.intern.nwps_forecast import forecast_clock, forecast_source_hold, is_nwps_forecast
        nwps = is_nwps_forecast(bundle)
        strict_source = (nwps or asuncion or gwis or wis2 or ghcn_graphic or ina or eccc or cge or mato_flood or nws_rain
                         or snow_record or monthly_nino12 or jtwc_position
                         or bundle.signal_kind in _CURRENT_SOURCE_KINDS
                         or bundle.signal_kind in {C3S_KIND, coastal_observed.KIND, awc_observed.KIND, "observed_metar_gust",
                                                   rainfall_observed.KIND, "observed_river_stage"})
        if nwps and (hold := forecast_source_hold(checked_bundle.payload(), live=True, clock=forecast_clock)):
            _record_kill("nwps_source", hold)
            return None
        samples = 1 if strict_source else _writer_samples()
        if result_out is not None:
            result_out["writer_started"] = True  # Set before the first paid writer call.
        # An opt-in air-quality forecast re-reads its one city/window here. A hold
        # keeps this candidate's slot, so it cannot buy another city or a refill.
        from src.data.air_quality_current import generation_hold
        air_quality_hold = generation_hold(bundle)
        if air_quality_hold is not None:
            _record_kill("air_quality_source", air_quality_hold)
            return None
        writer_results = _writer_sample_slate(bundle, memory_slice, samples)
        viable_results = [
            replace(result, tweet=format_source_link(result.tweet, bundle))
            for result in writer_results if result.tweet is not None
        ]
        if not viable_results:
            kill_reasons = [
                result.kill_reason or "unknown"
                for result in writer_results
            ]
            reason = "all writer samples killed: " + "; ".join(kill_reasons)
            print(f"[two_bot.pipeline] Writer killed {bundle.signal_kind} draft")
            if result_out is not None:
                result_out["model_diagnostics"] = [
                    result.failure_diagnostic for result in writer_results
                    if result.failure_diagnostic is not None
                ]
            _mark_stage("writer", "kill")
            _record_kill("writer", reason)
            # Only explicit, repeated model evidence judgments are reusable.
            # A failed sample is one verdict about one attempt, not objective
            # proof that the weather event is unpublishable.
            from src.two_bot.negative_cache import EVIDENCE_KILL_CODES
            from src.two_bot.memory import _signal_kind_to_category
            codes = {result.kill_code for result in writer_results}
            if (result_out is not None and writer_results and len(codes) == 1
                and codes.issubset(EVIDENCE_KILL_CODES)
                and all(result.kill_scope == "evidence" and result.failure_diagnostic is None
                        and result.initial_response is True for result in writer_results)
                and _signal_kind_to_category(bundle.signal_kind) not in memory_slice.recent_categories):
                result_out.update(cacheable=True, kill_scope="evidence", kill_code=next(iter(codes)))
            return None
        _mark_stage("writer", "pass")

        writer_result = viable_results[0]
        slate_critic_result = None
        if samples > 1 and _critic_enabled():
            candidate_texts = [result.tweet for result in viable_results if result.tweet is not None]
            slate_critic_result = critic.critic_select_slate(
                candidate_texts,
                bundle,
                state,
                shipped_recent=memory_slice.shipped_tweet_texts[:10],
            )
            if not slate_critic_result.passed:
                print(
                    f"[two_bot.pipeline] Critic rejected {bundle.signal_kind} "
                    f"slate: {slate_critic_result.kill_reason}"
                )
                _mark_stage("critic", "kill")
                _record_kill("critic", slate_critic_result.kill_reason or "unknown")
                return None
            _mark_stage("critic", "pass")
            selected_index = slate_critic_result.selected_index or 0
            writer_result = viable_results[selected_index]

        assert writer_result.tweet is not None
        _observe_candidate(writer_result.tweet, 1)
        fact_result = _check_safety_honesty_fact(
            writer_result.tweet,
            bundle,
            state,
            record_kill=_record_kill,
            mark_stage=_mark_stage,
            result_out=result_out,
            generation_input=checked_bundle,
        )
        if fact_result is None:
            return None

        # Stage 5: editorial critic — final gate before the draft reaches
        # the human-approval queue. In multi-sample mode the slate critic
        # already selected the strongest candidate before safety/fact-check.
        critic_result = None
        if _critic_enabled() and slate_critic_result is None:
            shipped_recent = memory_slice.shipped_tweet_texts[:10]
            revise_enabled = False if strict_source else _critic_revise_enabled()
            critic_input = capture_stage_input(bundle, checked_bundle) if result_out is not None else None
            critic_attempt = 1
            critic_text = writer_result.tweet
            if not _warning_boundary(bundle, _record_kill, candidate=writer_result.tweet):
                return None
            critic_result = critic.critic_review(
                writer_result.tweet,
                bundle,
                state,
                shipped_recent=shipped_recent,
                allow_revise=revise_enabled,
            )
            if critic_result.verdict == "REVISE":
                if not revise_enabled:
                    if result_out is not None:
                        result_out["rejected_candidate"] = stage_unavailable("critic", 1, "invalid_verdict")
                    _record_kill("critic", "critic returned REVISE while revise is disabled")
                    return None
                assert critic_result.revise_instruction is not None
                request_archive.note_revision_request(writer_result.tweet, 2)
                revised = writer.write_tweet(
                    bundle,
                    memory_slice,
                    revision_constraint=_revision_constraint(
                        writer_result.tweet,
                        critic_result.revise_instruction,
                    ),
                )
                if revised.tweet is None:
                    print(
                        f"[two_bot.pipeline] Revision writer killed "
                        f"{bundle.signal_kind} draft"
                    )
                    if result_out is not None and revised.failure_diagnostic is not None:
                        result_out.setdefault("model_diagnostics", []).append(revised.failure_diagnostic)
                    # Terminal outcome is a writer kill — overwrite the earlier
                    # writer pass so the candidate isn't double-counted.
                    _mark_stage("writer", "kill")
                    _record_kill("writer", revised.kill_reason or "unknown")
                    return None
                revised_tweet = format_source_link(revised.tweet, bundle)
                writer_result = replace(revised, tweet=revised_tweet)
                _observe_candidate(revised_tweet, 2)
                fact_result = _check_safety_honesty_fact(
                    revised_tweet,
                    bundle,
                    state,
                    record_kill=_record_kill,
                    mark_stage=_mark_stage,
                    result_out=result_out,
                    candidate_attempt=2,
                    generation_input=checked_bundle,
                )
                if fact_result is None:
                    return None
                critic_input = capture_stage_input(bundle, checked_bundle) if result_out is not None else None
                critic_attempt = 2
                critic_text = revised_tweet
                critic_result = critic.critic_review(
                    revised_tweet,
                    bundle,
                    state,
                    shipped_recent=shipped_recent,
                    allow_revise=False,
                )
            if not critic_result.passed:
                print(
                    f"[two_bot.pipeline] Critic rejected {bundle.signal_kind} "
                    f"draft ({model_response_diagnostic(critic_result.raw_response)})"
                )
                if result_out is not None and critic_input is not None:
                    rejection = capture_critic_rejection(
                        critic_text, bundle, critic_input, critic_result, attempt=critic_attempt,
                    )
                    result_out["rejected_candidate"] = rejection
                    if (critic_attempt == 1 and critic_result.rainfall_request_sha
                            and rejection.get("status") == "retained"):
                        result_out["rainfall_critic_request_sha"] = critic_result.rainfall_request_sha
                _mark_stage("critic", "kill")
                _record_kill("critic", critic_result.kill_reason or "unknown")
                return None
            _mark_stage("critic", "pass")

        if not _warning_boundary(bundle, _record_kill, candidate=writer_result.tweet):
            return None
        try:
            if capture_bundle(bundle) != checked_bundle:
                raise BundleCaptureError("bundle_changed_during_checks")
        except BundleCaptureError as exc:
            _mark_stage("bundle_retention", "kill")
            _record_kill("bundle_retention", str(exc))
            return None

        retained_bundle = checked_bundle.payload()
        metadata: dict[str, Any] = {
            "signal_kind": bundle.signal_kind,
            "angle_chosen": writer_result.angle_chosen,
            "era_anchor_used": writer_result.era_anchor_used,
            "peer_comparison_used": writer_result.peer_comparison_used,
            "reasoning": writer_result.reasoning,
            "fact_check": fact_result.to_dict(),
            "bundle": retained_bundle,
            # Informational scope only. All actual evidence stays in bundle,
            # under the existing cross-runtime reviewed_bundle fingerprint.
            "bundle_capture": {"schema_version": 1, "scope": "complete_story_bundle"},
            "writer_model": writer.WRITER_MODEL,
            "fact_checker_model": fact_check.FACT_CHECKER_MODEL,
        }
        # Bet A (A1): carry the offered impact facts + the writer's citation
        # self-report into review_context, where save_draft's decision-4 gate
        # (forced manual_only) and the dashboard reviewer read them.
        human_impact = checked_bundle.payload().get("human_impact")
        if human_impact:
            metadata["human_impact"] = human_impact
            metadata["cited_impact"] = writer_result.cited_impact
        if critic_result is not None:
            metadata["critic"] = critic_result.to_dict()
            metadata["critic_model"] = critic.CRITIC_MODEL
        elif slate_critic_result is not None:
            metadata["critic"] = slate_critic_result.to_dict()
            metadata["critic_model"] = critic.CRITIC_MODEL
        # Bind the checks where their actual input is known. Later URL appends or
        # edits must not silently inherit these verdicts for different text.
        checked_text = writer_result.tweet
        if checked_text is None:
            _record_kill("writer", "No checked text available for revision binding")
            return None
        if current_editorial_policy() != checked_policy:
            _record_kill("editorial_policy", "Editorial policy changed while checks were running; review again")
            return None
        metadata["reviewed_policy_sha256"] = fingerprint(checked_policy)
        metadata["reviewed_text_sha256"] = text_hash(checked_text)
        metadata["reviewed_bundle_sha256"] = fingerprint(metadata["bundle"])
        metadata["accepted_writer_observation"] = accepted_writer_observation(
            checked_text, metadata["bundle"], writer_result.angle_chosen, bundle.event_id,
        )
        return {
            "type": bundle.signal_kind,
            "text": checked_text,
            "event_id": bundle.event_id,
            "two_bot_metadata": metadata,
        }
    except WarningHold as exc:
        _record_kill("warning_source", exc.code)
        return None
    except BudgetExhaustedError as exc:
        print(
            f"[two_bot.pipeline] Budget exhausted ({bundle.signal_kind}): {exc}"
        )
        _record_kill("budget_exhausted", str(exc))
        return None
    except Exception as exc:
        print(
            f"[two_bot.pipeline] Pipeline error ({bundle.signal_kind}): {exc}"
        )
        _record_kill("pipeline_error", f"{type(exc).__name__}: {exc}")
        return None
    finally:
        end_warning_provider_scope(warning_provider_token)


def generate_fire_draft(
    fire: FireEvent,
    state: BotState,
    *,
    result_out: dict | None = None,
) -> dict | None:
    """Convenience wrapper: build a fire bundle and run the live pipeline.

    Kept for backwards-compat with main.py's existing fire integration.
    The ``"type"`` field is forced to ``"fire"`` for compatibility with
    the dashboard and existing draft-saving logic.
    """

    bundle = build_fire_bundle(fire)
    draft = generate_draft(bundle, state, result_out=result_out)
    if draft is not None:
        # Preserve the legacy "fire" type tag instead of "fire" coming
        # from bundle.signal_kind (which is already "fire", but be
        # explicit for any future bundle.signal_kind divergence).
        draft["type"] = "fire"
    return draft


def generate_shadow_draft(bundle: StoryBundle, state: BotState) -> dict | None:
    """Run the writer + fact-check stages WITHOUT recording memory.

    Used for the shadow A/B experiment: the live tweet is still produced by
    the voice generator and posted; this output is stored alongside it for
    side-by-side review.

    Returns ``{"text": str, "two_bot_metadata": dict}`` on success, or
    ``None`` if the writer kills, fact-check rejects, or any error occurs.
    Never raises.

    Critically, this does NOT call ``memory.record_shipped`` — the shadow
    tweet is not actually shipped, so writing it into the memory layer
    would corrupt the banned-reuse list with text the audience never saw.
    Memory is read (so the writer sees the real banned list) but not
    written.
    """

    try:
        from src.data.nwps_observed_stage import is_stage_bundle
        from src.two_bot.ghcn_readable_warrant import prepare_bundle
        bundle = prepare_bundle(bundle)
        # This review path requires a fresh source, a bound draft and the
        # editorial critic. The shadow writer does not run those checks.
        if is_stage_bundle(bundle):
            return None
        if not _audit_bundle_for_generation(bundle, state, prefix="Shadow "):
            return None

        memory_slice = memory.build_memory_slice(state, bundle)
        writer_result = writer.write_tweet(bundle, memory_slice)
        if writer_result.tweet is None:
            print(
                f"[two_bot.pipeline] Shadow writer killed "
                f"{bundle.signal_kind} draft: {writer_result.kill_reason}"
            )
            return None

        writer_result = replace(writer_result, tweet=format_source_link(writer_result.tweet, bundle))
        assert writer_result.tweet is not None
        safety_passed, safety_reason = run_safety_pipeline(writer_result.tweet)
        if not safety_passed:
            print(
                f"[two_bot.pipeline] Shadow safety rejected "
                f"{bundle.signal_kind} draft: {safety_reason}"
            )
            return None

        forbidden_hit = _forbidden_claim_violation(writer_result.tweet, bundle)
        if forbidden_hit is not None:
            print(
                f"[two_bot.pipeline] Shadow honesty gate rejected "
                f"{bundle.signal_kind} draft: forbidden claim {forbidden_hit!r}"
            )
            return None

        fact_result = fact_check.fact_check(
            writer_result.tweet, [], bundle, state
        )
        if not fact_result.passed:
            print(
                f"[two_bot.pipeline] Shadow fact-check rejected "
                f"{bundle.signal_kind} draft: " + "; ".join(fact_result.failures)
            )
            return None

        return {
            "text": writer_result.tweet,
            "two_bot_metadata": {
                "signal_kind": bundle.signal_kind,
                "angle_chosen": writer_result.angle_chosen,
                "era_anchor_used": writer_result.era_anchor_used,
                "peer_comparison_used": writer_result.peer_comparison_used,
                "reasoning": writer_result.reasoning,
                "fact_check": fact_result.to_dict(),
                "writer_model": writer.WRITER_MODEL,
                "fact_checker_model": fact_check.FACT_CHECKER_MODEL,
            },
        }
    except Exception as exc:
        print(
            f"[two_bot.pipeline] Shadow pipeline error "
            f"({bundle.signal_kind}): {exc}"
        )
        return None
