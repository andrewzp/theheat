"""Source runner for NIFC fire footprint alerts."""

from __future__ import annotations

from datetime import UTC, datetime

# ruff: noqa: F403,F405
from src.orchestrator.common import *


def run_fire_footprint(bot_state: BotState, current_run: dict | None) -> None:
    # 2b. Fire footprint / acreage (NIFC, once per day)
    today_iso = date.today().isoformat()
    if bot_state.get("fire_footprint_last_run") != today_iso:
        print("[alerts] Checking fire footprints (NIFC)...")
        ff_start = time.perf_counter()
        source_promoted = 0
        source_details: dict = {}
        try:
            complexes = _fetch_strict(fire_footprint.fetch_active_fire_perimeters, metrics_out=source_details)
            tracking_holds: list[str] = []
            crossings = fire_footprint.detect_tier_crossings(
                complexes, cast(dict, bot_state), tracking_holds=tracking_holds,
            )
            if tracking_holds:
                source_details["admission_holds"] = len(tracking_holds)
            from src.editorial import newsworthiness as _news
            from src.two_bot.intern import build_fire_footprint_bundle

            ambiguous_names = _news.ambiguous_fire_incidents(complexes)
            boost_enabled = _news.news_boost_enabled()
            for fc in crossings:
                try:
                    if state.is_duplicate(bot_state, fc.event_id):
                        continue
                    score = score_fire_footprint(
                        hectares=fc.hectares,
                        tier=fc.tier,
                        region=fc.region,
                        has_name=bool(fc.name),
                    )
                    ff_bundle = build_fire_footprint_bundle(fc)
                    if boost_enabled:
                        try:
                            staffing = fire_footprint.report_personnel_fact(ff_bundle, now=datetime.now(UTC))
                            if staffing is not None:
                                score = _news.apply_newsworthiness_boost(
                                    score, {"confidence": "structured", "impact": [staffing]},
                                )
                        except Exception as boost_exc:  # noqa: BLE001
                            print(f"[news_boost] nifc boost error (continuing): {boost_exc!r}")
                    if not _should_draft(score, fc.event_id):
                        continue
                    tier_idx = min(fc.tier, len(fire_footprint.TIERS_HECTARES) - 1)
                    tier_threshold = fire_footprint.TIERS_HECTARES[tier_idx]
                    review_context = _review_context(
                        source="NIFC",
                        source_key="fire_footprint",
                        headline=f"NIFC reported incident size: {int(fc.hectares):,} ha (approx.)",
                        current_run=current_run,
                        facts=[
                            _fact("Incident", fc.name or fc.complex_id),
                            _fact("Country", fc.country),
                            _fact("Region", fc.region),
                            _fact("Reported incident size", f"{(fc.evidence or {}).get('source_record', {}).get('IncidentSize', 'unknown')} acres"),
                            _fact("Converted size (approx.)", f"{int(fc.hectares):,} ha"),
                            _fact("Internal size tier", f"{tier_threshold:,} ha"),
                            _fact("Source record modified", (fc.evidence or {}).get("record_modified_at")),
                            _fact("Ignition date", fc.start_date.isoformat() if fc.start_date else "—"),
                        ],
                    )
                    if fc.event_id in ambiguous_names:
                        review_context["fire_news_identity_ambiguous"] = True
                    _complex_id = fire_footprint.report_tracking_key(fc)
                    _tier = fc.tier

                    def _on_success(
                        _bs: BotState = bot_state,
                        _cid: str = _complex_id,
                        _tier: int = _tier,
                    ) -> None:
                        state.update_fire_complex_tier(_bs, _cid, _tier)

                    admission: dict = {}
                    if _enqueue_story_candidate(
                        bot_state,
                        bundle=ff_bundle,
                        score=score,
                        source="fire_footprint",
                        legacy_type="fire_footprint",
                        event_id=fc.event_id,
                        review_context=review_context,
                        on_draft_success=_on_success,
                        admission_out=admission,
                    ):
                        source_promoted += 1
                    elif admission.get("disposition") == "refused_evidence":
                        source_details["admission_holds"] = source_details.get("admission_holds", 0) + 1
                except Exception as fc_err:
                    print(f"[alerts] Fire footprint: error processing {fc.complex_id}: {fc_err}")
                    state.log_error(bot_state, "fire_footprint", f"{fc.complex_id}: {fc_err}")
            # Only mark as run-today on success — failed fetches retry on next cron tick.
            bot_state["fire_footprint_last_run"] = today_iso
            _record_source_run(
                current_run, bot_state, "fire_footprint", ff_start,
                status="degraded" if source_details.get("held_rows") or source_details.get("admission_holds") or source_details.get("coverage_truncated") else "success", observed=len(complexes),
                promoted=source_promoted, drafted=0,
                details=source_details or None,
                note="Reported incident sizes; ambiguous or unavailable saved-tier tracking held" if tracking_holds else (
                    "Reported incident sizes; row/admission holds or truncated coverage" if source_details.get("held_rows") or source_details.get("admission_holds") or source_details.get("coverage_truncated") else None),
            )
        except Exception as e:
            print(f"[alerts] Fire footprint error: {e}")
            state.log_error(bot_state, "fire_footprint", str(e))
            _record_source_run(
                current_run, bot_state, "fire_footprint", ff_start,
                status="failed", error=str(e),
            )
    else:
        ff_skipped_start = time.perf_counter()
        _record_source_run(
            current_run, bot_state, "fire_footprint", ff_skipped_start,
            status="skipped", note="Already ran today",
        )
    return
