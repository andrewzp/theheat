"""One operator-nominated retrospective C3S story through existing required checks."""
from __future__ import annotations

import os
import time
from typing import cast

from src.data import c3s_monthly, nino12_monthly_capture
from src.editorial import nino12_monthly_story as nino12
from src.storage.retained_reports import ReportError, require
from src.editorial.scoring._shared import _build_score
from src.orchestrator.candidate_budget import CandidateBudget, configured_max_candidates
from src.orchestrator.common import _utc_now
from src.orchestrator.suppression import _suppression_context
from src.orchestrator.telemetry import _record_source_run
from src.orchestrator.triage_queue import _enqueue_story_candidate, _drain_and_write_triage_queue
from src.state_schema import BotState
from src.two_bot.call_inventory import operation_cost_row, operation_scope, record_operation_cost


def run_observed_report(bot_state: BotState, current_run: dict | None = None) -> BotState:
    started = time.perf_counter()
    cast(dict, bot_state).pop("_triage_queue", None)
    # Fixed one-candidate budget independent of the ordinary multi-source ceiling.
    budget = CandidateBudget(operation="alerts", limit=0)
    nomination = os.environ.get("THEHEAT_OBSERVED_REPORT_MONTH", "")
    monthly_nino12 = nomination.startswith(nino12.NOMINATION_PREFIX)
    source = nino12.SOURCE_KEY if monthly_nino12 else "c3s_monthly"
    family = "nino12" if monthly_nino12 else "c3s"
    mode = (current_run or {}).get("mode")
    with nino12.report_invocation(nomination, mode), operation_scope("alerts") as joined, _suppression_context(
            bot_state, source=source, run_id=(current_run or {}).get("id")):
        try:
            budget.limit = min(1, configured_max_candidates())
            from src.editorial.observed_scope import enabled
            from src.two_bot.pipeline import _critic_enabled
            if os.environ.get("THEHEAT_PRODUCTION_PAUSED") == "1":
                raise c3s_monthly.ReportHeld(f"{family}_generation_paused")
            if not enabled() or not _critic_enabled():
                raise c3s_monthly.ReportHeld(f"{family}_observed_mode_and_critic_required")
            if monthly_nino12:
                require(nino12.nomination_context_matches(nomination.removeprefix(nino12.NOMINATION_PREFIX)),
                        "nino12_explicit_report_run_required")
                bundle = nino12.nominate_current_report(nomination, clock=_utc_now)
                if bundle is None:
                    _record_source_run(current_run, bot_state, source, started, status="success",
                                       note="Complete NOAA table, no new positive monthly record")
                    return bot_state
                headline = "NOAA monthly ocean-temperature record off Peru and Ecuador"
                publisher, source_url = nino12.PUBLISHER, nino12.SOURCE
                month_label = bundle.when[:7]
                note = "NOAA observed monthly ocean record; manual text review"
            else:
                report = c3s_monthly.fetch_report(nomination, now=_utc_now())
                bundle = c3s_monthly.build_bundle(report)
                headline = "Completed-month global temperature finding"
                publisher, source_url = report["publisher"], report["source_url"]
                month_label = report["report_month"]
                note = "Attributed retrospective ERA5 report; no annual forecast"
            score = _build_score(bundle.signal_kind, severity=96, novelty=92, timeliness=84,
                                 confidence=90, shareability=90, sensitivity=4, threshold=80,
                                 reasons=[headline if monthly_nino12 else
                                          "Nominated official completed-month global finding; required checks still apply"])
            admitted = _enqueue_story_candidate(bot_state, bundle=bundle, score=score,
                source=source, legacy_type=bundle.signal_kind, event_id=bundle.event_id,
                review_context={"source": publisher, "source_key": source, "headline": headline, "facts": [
                    {"label": "Source", "value": source_url}, {"label": "Month", "value": month_label}]})
            _record_source_run(current_run, bot_state, source, started, status="success",
                               observed=1, promoted=int(admitted), drafted=0, note=note)
            if not monthly_nino12 or admitted:
                _drain_and_write_triage_queue(bot_state, current_run, candidate_budget=budget,
                                             maintain_pending=not monthly_nino12)
        except (c3s_monthly.ReportHeld, ValueError, TypeError) as exc:
            reason = f"{family}_report_held"
            if isinstance(exc, (c3s_monthly.ReportHeld, ReportError, nino12_monthly_capture.SourceCaptureError)):
                reason = str(exc)
            _record_source_run(current_run, bot_state, source, started, status="failed",
                               error=reason, observed=0, promoted=0, drafted=0)
        finally:
            record_operation_cost(current_run, operation_cost_row("alerts", join=joined, candidate_budget=budget))
    return bot_state
