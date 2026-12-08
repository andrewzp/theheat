"""Two-bot draft dispatch helpers."""

from __future__ import annotations

import os

from src.orchestrator.suppression import (
    _current_suppression_ctx,
    _record_downstream_suppression,
)
from src.state_schema import BotState
from src.two_bot.source_links import CYCLONE_LINK_KINDS, format_source_link


def _two_bot_bundle_for_extreme_signal(
    strongest_type: str,
    strongest_signal,
    *,
    result_out: dict | None = None,
    source: str = "open_meteo",
):
    """Return a StoryBundle for the extreme_signals dispatch loop.

    All extreme_signals types now have bundle builders (full port,
    2026-05-04). Voice generator is no longer reachable from this loop.
    Returns None only if a build raises — in which case the signal is
    silently dropped rather than falling through to voice gen.
    """
    try:
        from src.two_bot import intern

        if strongest_type in ("record", "record_low"):
            return intern.build_record_bundle(strongest_signal, source=source)
        if strongest_type in ("monthly_high", "monthly_low"):
            return intern.build_monthly_high_bundle(strongest_signal, source=source)
        if strongest_type in ("all_time_high", "all_time_low"):
            return intern.build_all_time_record_bundle(strongest_signal, source=source)
        if strongest_type in ("anomaly_hot", "anomaly_cold"):
            return intern.build_anomaly_bundle(strongest_signal, source=source)
        if strongest_type == "absolute_extreme":
            return intern.build_absolute_extreme_bundle(strongest_signal)
    except Exception as exc:
        print(f"[two_bot.dispatch] Bundle build failed for {strongest_type}: {exc}")
        if result_out is not None:
            result_out["kill_stage"] = "bundle_build"
            result_out["kill_reason"] = f"{type(exc).__name__}: {exc}"
        return None
    if result_out is not None:
        result_out["kill_stage"] = "bundle_build"
        result_out["kill_reason"] = f"No bundle builder for {strongest_type!r}"
    return None


def _try_two_bot_draft(
    bundle,
    bot_state: BotState,
    score,
    *,
    legacy_type: str,
    event_id: str,
    review_context: dict,
    candidate_source: str | None = None,
    city: str = "",
    tweet_date: str = "",
    cooldown_exempt: bool = False,
    draft_metadata: dict | None = None,
    result_out: dict | None = None,
    generation_client=None,
) -> bool:
    """Run the live two-bot pipeline (writer → claim extract → fact-check
    → memory) and save the draft. Returns True iff a draft was saved.

    Bypasses the voice generator entirely. The cheap-model directive
    (2026-05-03): no Gemini Flash writes the audience-facing text. If
    two-bot returns None, no draft ships for this signal — we do NOT
    fall through to the voice generator.

    ``legacy_type`` is the pre-port signal-type label (e.g. "record",
    "monthly_high", "country_high") used by the dashboard and editorial
    state. The bundle.signal_kind may differ slightly (e.g.
    "calendar_record" vs "record") to give the writer better semantic
    cues, but the saved draft uses the legacy label for compatibility.

    On a None return from the pipeline (writer kill, fact-check rejection,
    or pipeline exception), records a downstream suppression so the
    dashboard surfaces it. These are *post-score* kills, distinct from
    the editorial-gate near-misses captured by ``_should_draft``.
    The queue supplies the originating collector for these records. Direct
    callers keep their existing operation-context attribution.
    """
    if result_out is not None:
        # The pipeline flips this immediately before a writer call. A refusal
        # below (source hold, cache hit, prerequisite) leaves it False, so the
        # drain can tell a no-cost refusal from a paid attempt.
        result_out["writer_started"] = False
    from src.two_bot.ghcn_readable_warrant import WarrantError, prepare_bundle
    try:
        bundle = prepare_bundle(bundle)
    except WarrantError as exc:
        if result_out is not None:
            result_out.update(kill_stage="bundle_retention", kill_reason=str(exc))
        retention_ctx = _current_suppression_ctx() or {}
        _record_downstream_suppression(bot_state=bot_state, source=candidate_source or retention_ctx.get("source") or "writer",
            run_id=retention_ctx.get("run_id"), event_id=event_id, score=score,
            kill_stage="bundle_retention", kill_reason=str(exc),
            summary=getattr(bundle, "where", None) or city or None)
        return False
    from src.data import nwps_observed_stage
    if legacy_type == nwps_observed_stage.KIND or nwps_observed_stage.is_stage_bundle(bundle):
        hold = None
        if (getattr(bundle, "signal_kind", None) != nwps_observed_stage.KIND
                or legacy_type != nwps_observed_stage.KIND or event_id != bundle.event_id):
            hold = "nwps_observed_stage_identity_changed"
        elif generation_client is not None:
            hold = "nwps_observed_stage_command_unsupported"
        if hold:
            if result_out is not None:
                result_out.update(kill_stage="river_stage_source", kill_reason=hold)
            return False
    if (getattr(bundle, "signal_kind", None) in ("official_warning", "nhc_advisory")
        or str(getattr(bundle, "event_id", "")).startswith(("official_warning:", "nhc_advisory:"))):
        from src.editorial.official_warning import WarningHold
        from src.editorial.warning_runtime import guard_warning_story
        try:
            if generation_client is not None:
                raise WarningHold("warning_async_current_source_unsupported")
            guard_warning_story(bundle)
        except WarningHold as exc:
            if result_out is not None:
                result_out.update(kill_stage="warning_source", kill_reason=exc.code)
            # Visible like the cache refusal below: a source hold before any paid
            # attempt leaves a row, not only an optional funnel terminal.
            hold_ctx = _current_suppression_ctx() or {}
            _record_downstream_suppression(bot_state=bot_state, source=candidate_source or hold_ctx.get("source") or "writer",
                run_id=hold_ctx.get("run_id"), event_id=event_id, score=score,
                kill_stage="warning_source", kill_reason=exc.code,
                summary=getattr(bundle, "where", None) or city or None)
            return False
    if generation_client is not None:
        from src.commands.schema import CommandError
        try:
            queued = generation_client.submit(bundle, score=score, legacy_type=legacy_type, event_id=event_id,
                review_context=review_context, city=city, tweet_date=tweet_date,
                cooldown_exempt=cooldown_exempt, draft_metadata=draft_metadata)
            if result_out is not None:
                result_out.clear()
                result_out.update(queued)
        except CommandError as exc:
            if result_out is not None:
                result_out.clear()
                result_out.update(kill_stage="generation_start", kill_reason=exc.code)
        return False  # Queued is not a saved draft; never fall back to a provider.

    from src.two_bot.pipeline import generate_draft

    # When the caller supplies ``result_out`` (Phase A funnel drain), generate_draft
    # writes ``kill_stage`` / ``kill_reason`` / ``stage_outcomes`` straight into it.
    pipeline_result: dict = result_out if result_out is not None else {}
    from src.two_bot import negative_cache
    from src.two_bot.evidence_contract import audit_story_bundle
    # The direct caller has the same cache boundary as both queue modes. Keep
    # required evidence validation ahead of cache attribution; cache metadata
    # cannot convert a zero-cost contract rejection into a claimed paid skip.
    try:
        prompt_ready = audit_story_bundle(bundle).prompt_ready
    except Exception:
        prompt_ready = False
    skip_reason = negative_cache.should_skip(bot_state, event_id, bundle) if prompt_ready else None
    if skip_reason is not None:
        for field in ("rejected_candidate", "model_diagnostics", "evidence_readiness"):
            pipeline_result.pop(field, None)
        pipeline_result.update(kill_stage="negative_cache", kill_reason=skip_reason, stage_outcomes={})
        cache_ctx = _current_suppression_ctx() or {}
        _record_downstream_suppression(bot_state=bot_state, source=candidate_source or cache_ctx.get("source") or "writer",
            run_id=cache_ctx.get("run_id"), event_id=event_id, score=score,
            kill_stage="negative_cache", kill_reason=skip_reason,
            summary=getattr(bundle, "where", None) or city or None)
        return False
    input_sha = negative_cache.bundle_fingerprint(bundle, bot_state)
    input_epoch = negative_cache.decision_epoch()
    draft = generate_draft(bundle, bot_state, result_out=pipeline_result)
    pipeline_result["negative_cache_input_sha"] = input_sha
    pipeline_result["negative_cache_epoch"] = input_epoch
    if draft is None:
        negative_cache.record_result(bot_state, event_id, bundle, pipeline_result)
    if draft is None:
        ctx = _current_suppression_ctx()
        if ctx is not None:
            _record_downstream_suppression(
                bot_state=ctx["bot_state"],
                source=candidate_source or ctx.get("source"),
                run_id=ctx.get("run_id"),
                event_id=event_id,
                score=score,
                kill_stage=pipeline_result.get("kill_stage", "unknown"),
                kill_reason=pipeline_result.get("kill_reason", "unknown"),
                summary=getattr(bundle, "where", None) or city or None,
                evidence_readiness=pipeline_result.get("evidence_readiness"),
                model_diagnostics=pipeline_result.get("model_diagnostics"),
                rejected_candidate=pipeline_result.get("rejected_candidate"),
            )
        return False
    if legacy_type in CYCLONE_LINK_KINDS and (
        getattr(bundle, "signal_kind", None) != legacy_type
        or format_source_link(draft["text"], bundle) != draft["text"]
    ):
        # The pipeline must check the final formatted candidate. Never append a
        # URL here or buy a second partial check to bless post-check editing.
        reason = "Pipeline result requires final source-link formatting or has a mismatched kind"
        pipeline_result.update(kill_stage="final_format", kill_reason=reason)
        pipeline_result.setdefault("stage_outcomes", {})["final_format"] = "kill"
        ctx = _current_suppression_ctx() or {}
        _record_downstream_suppression(
            bot_state=bot_state, source=candidate_source or ctx.get("source") or "writer",
            run_id=ctx.get("run_id"), event_id=event_id, score=score,
            kill_stage="final_format", kill_reason=reason,
            summary=getattr(bundle, "where", None) or city or None,
        )
        return False
    review_context["two_bot"] = draft["two_bot_metadata"]
    from src.orchestrator import common as _common

    return _common.save_draft(
        draft["text"],
        bot_state,
        legacy_type,
        event_id,
        score=score,
        review_context=review_context,
        evaluator_metadata=draft_metadata,
        city=city,
        tweet_date=tweet_date,
        cooldown_exempt=cooldown_exempt,
    )


def _maybe_shadow_two_bot(bundle, bot_state: BotState, review_context: dict) -> None:
    """Run the shadow two-bot pipeline if enabled, attaching results in place.

    Gated by ``THEHEAT_SHADOW_AB_ENABLED=1``. The shadow's tweet text and
    metadata are stored on ``review_context["shadow_two_bot"]``; the live
    voice-generator tweet is unaffected. Never raises.
    """
    if os.environ.get("THEHEAT_SHADOW_AB_ENABLED") != "1":
        return
    if review_context is None:
        return
    try:
        from src.two_bot.pipeline import generate_shadow_draft

        shadow = generate_shadow_draft(bundle, bot_state)
        if shadow:
            review_context["shadow_two_bot"] = {
                "text": shadow["text"],
                **shadow["two_bot_metadata"],
            }
    except Exception as exc:
        print(f"[shadow_ab] Skipped due to error: {exc}")


__all__ = [
    "_maybe_shadow_two_bot",
    "_try_two_bot_draft",
    "_two_bot_bundle_for_extreme_signal",
]
