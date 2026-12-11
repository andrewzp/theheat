"""Source runner for the newsworthiness retrieval lane (Bet A phase 0).

Flag-gated by ``THEHEAT_NEWSWORTHINESS_ENABLED`` (default OFF → a skipped
source-health row, exactly like reganom shipped). When ON it retrieves cited
world events (NIFC feed + grounded search, verification ladder inside
``src.data.newsworthiness``) and records them to ``state["news_events"]``.

The lane does not nominate drafts. An observed Google payment failure trips
the existing process-only billing circuit before later generation. Other
retrieval failures record source health and the cycle continues without news.
"""

from __future__ import annotations

import os
import time
from typing import TYPE_CHECKING, overload

if TYPE_CHECKING:
    from src.storage.retained_reports import RetainedNewsReportLane

from src import state
from src.data.newsworthiness import fetch_news_events
from src.orchestrator.common import _record_source_run
from src.state_schema import BotState

SOURCE_KEY = "newsworthiness"


def _enabled() -> bool:
    return os.environ.get("THEHEAT_NEWSWORTHINESS_ENABLED", "") == "1"


@overload
def run_newsworthiness(bot_state: BotState, current_run: dict | None, *, retention_observer: None = None) -> None: ...


@overload
def run_newsworthiness(bot_state: BotState, current_run: dict | None, *, retention_observer: RetainedNewsReportLane) -> dict | None: ...


def run_newsworthiness(bot_state: BotState, current_run: dict | None, *, retention_observer=None) -> dict | None:
    source_start = time.perf_counter()
    if not _enabled():
        _record_source_run(
            current_run, bot_state, SOURCE_KEY, source_start,
            status="skipped", note="THEHEAT_NEWSWORTHINESS_ENABLED is not 1",
        )
        return None

    print("[alerts] Retrieving newsworthiness events (NIFC + grounded search)...")
    from src.two_bot.call_inventory import operation_cost_row, operation_scope, record_operation_cost
    # Discovery is joined in whichever thread runs it (the scheduler copies the
    # submitting context); its row is separate from candidate (selection) spend.
    with operation_scope("alerts") as discovery_join:
        try:
            result = fetch_news_events()
        except Exception as exc:  # noqa: BLE001 — the lane must never block the cycle
            # Requests sent before the failure stay recorded, unknown and spent.
            record_operation_cost(current_run, operation_cost_row(
                "alerts", join=discovery_join, spend_class="discovery", source=SOURCE_KEY), join=discovery_join)
            _record_source_run(
                current_run, bot_state, SOURCE_KEY, source_start,
                status="failed", observed=0, error=f"newsworthiness fetch failed: {exc}",
            )
            return None

    if getattr(result, "provider_billing_exhausted", False) is True:
        from src.orchestrator.triage_queue import _abort_cycle_on_billing

        _abort_cycle_on_billing(
            bot_state, current_run, None, [], "", bump_triaged_out=False,
        )

    retained = None
    if retention_observer is not None:
        from src.storage.retained_reports import RetainedNewsReportLane
        # Explicit local opt-in only. Observer failure is returned separately;
        # source state/health and retrieval call counts remain the legacy result.
        try:
            if type(retention_observer) is not RetainedNewsReportLane:
                raise ValueError("explicit_retained_news_lane_required")
            # This exact trusted lane immediately snapshots JSON metadata; the
            # live allowance owns a lock and must never be copied as authority.
            retained = retention_observer(result)
        except Exception:  # noqa: BLE001 — no report storage failure may stop source health.
            retained = {"status": "retention_unavailable", "generation_available": False, "publication_enabled": False}
    state.record_news_events(bot_state, result.events)
    # Discovery spend is reported separately from candidate (selection) spend.
    record_operation_cost(current_run, operation_cost_row(
        "alerts", join=discovery_join, allowances=(result.allowance,), spend_class="discovery", source=SOURCE_KEY),
        join=discovery_join)
    observed = len(result.events)
    note_bits = [
        f"events={observed}",
        f"dropped_unwarranted={result.dropped_unwarranted}",
        f"dropped_unverified={result.dropped_unverified}",
    ]
    usage = result.verification_usage()
    note_bits.extend([f"verify_calls={result.verify_calls}/{usage['model_call_limit']}",
                      f"verify_cache_hits={result.verify_cache_hits}",
                      f"verify_budget_skips={result.verify_budget_skips + result.verify_fetch_budget_skips}"])
    if result.notes:
        note_bits.append("; ".join(result.notes[:3]))
    # Failed or deliberately limited verification leaves partial coverage.
    # Unsupported claims alone are a valid result, including no retained news.
    failures = (any("leg failed" in n for n in result.notes)
                or result.verify_fetch_failures > 0 or result.verify_errors > 0)
    budget_limited = result.verify_budget_skips > 0 or result.verify_fetch_budget_skips > 0
    status = "degraded" if failures or budget_limited else "success"
    stages = usage["allowance"]["stages"]
    search = stages["newsworthiness_search"]
    grounded = sum(event.get("retrieved_via") == "grounded_search" for event in result.events)
    print(f"[newsworthiness] status={status} search_attempts={search['physical_attempts']} "
          f"search_malformed={search['outcomes']['malformed']} "
          f"verify_attempts={stages['newsworthiness_verify']['physical_attempts']} "
          f"returned_events={observed} grounded_events={grounded}")
    _record_source_run(
        current_run, bot_state, SOURCE_KEY, source_start,
        status=status, observed=observed, note=" | ".join(note_bits),
        details={"verification": usage},
        error_class="verification_budget" if budget_limited and not failures else None,
    )
    return retained
