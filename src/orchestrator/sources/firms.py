"""Source runner for NASA FIRMS wildfire alerts."""

from __future__ import annotations

# ruff: noqa: F403,F405
from src.data import source_incidents
from src.data._witness import degraded_via
from src.data.fire_identity import legacy_history_reason
from src.data.fire_source_contract import source_name, validate_event
from src.editorial import hazard_episodes
from src.orchestrator.common import *


def run_firms(bot_state: BotState, current_run: dict | None) -> None:
    # 2. Wildfire alerts via NASA FIRMS
    print("[alerts] Checking wildfires...")
    firms_start = time.perf_counter()
    attempts: list[dict] = []
    try:
        fires = _fetch_firms_with_attempts(attempts)
        eligible = []
        holds: dict[str, int] = {}
        for fire in fires:
            reason = legacy_history_reason(bot_state, fire.event_id)
            if reason:
                holds[reason] = min(999999, holds.get(reason, 0) + 1)
            else:
                eligible.append(fire)
        if holds:
            print("[firms] History holds: " + ", ".join(f"{reason}={count}" for reason, count in sorted(holds.items())))
        source_promoted = 0
        # Bet A A2 (default OFF): a sourced newsworthiness match can rescue a
        # NEAR-miss before the gate — the Congo-vs-Colorado fix. The plan is
        # computed over the WHOLE batch first so a nameless news event that
        # matches several same-state fires rescues NONE of them (identity
        # ambiguity — same rule as A1's enrich matcher). A planner error
        # degrades to no boosts; it must never kill the cycle.
        from src.editorial import newsworthiness as _news

        boost_plan: dict[str, dict] = {}
        if _news.news_boost_enabled():
            try:
                boost_plan = _news.plan_fire_boosts(
                    bot_state.get("news_events"),
                    [
                        {
                            "id": f.event_id, "country": f.country,
                            "when": validate_event(f).acquired_at[:10], "lat": f.lat, "lon": f.lon,
                        }
                        # Matching remains batch-wide: a history-held hotspot
                        # still makes a nameless report's identity ambiguous.
                        for f in fires
                    ],
                )
            except Exception as boost_exc:  # noqa: BLE001
                print(f"[news_boost] firms boost planning error (continuing): {boost_exc!r}")
        for fire in eligible:
            row = validate_event(fire)
            if state.is_duplicate(bot_state, fire.event_id):
                continue
            score = score_fire_event(fire.confidence, fire.frp, region=fire.nearest_city)
            # Applied between score construction and the passes check so a
            # rescued (or still-failing boosted) score reaches the suppression
            # ledger with its news_boost provenance visible.
            matched_news = boost_plan.get(fire.event_id)
            if matched_news is not None:
                try:
                    score = _news.apply_newsworthiness_boost(score, matched_news)
                except Exception as boost_exc:  # noqa: BLE001
                    print(f"[news_boost] firms boost error (continuing): {boost_exc!r}")
            if not _should_draft(score, fire.event_id):
                continue
            # W07 (THEHEAT_HAZARD_EPISODES, default off): bind the source-day cell episode.
            episode = hazard_episodes.admit(bot_state, hazard_episodes.firms_assertion(fire), source="firms",
                                            event_id=fire.event_id, score=score, summary=fire.nearest_city)
            if not episode.allowed:
                continue
            source_promoted += 1
            # State boxes overlap borders. Only a mapped US detection can
            # contribute to a US state synthesis story.
            syn_state = lat_lon_to_state(fire.lat, fire.lon) if fire.country == "US" else None
            if syn_state:
                state.record_synthesis_component(
                    bot_state,
                    kind="fire",
                    region=syn_state,
                    event_id=fire.event_id,
                    metadata={
                        "frp": float(fire.frp or 0),
                        "region": fire.nearest_city or "",
                    },
                )
            review_context = _review_context(
                source=source_name(row.source_product),
                source_key="firms",
                headline=f"Thermal detection near {fire.nearest_city}",
                current_run=current_run,
                facts=[
                    _fact("Nearest region", fire.nearest_city),
                    _fact("Country", fire.country),
                    _fact("Satellite confidence", (
                        f"{row.confidence_value}%" if row.confidence_kind == "numeric"
                        else row.confidence_value if row.confidence_kind == "categorical" else "Unavailable"
                    )),
                    _fact("Source product", row.source_product),
                    _fact("Acquired at (UTC; minute precision)", row.acquired_at),
                    _fact("Fire radiative power", f"{fire.frp:.0f} MW"),
                ],
            )
            hazard_episodes.bind(review_context, episode)
            from src.two_bot.intern import build_fire_bundle

            fire_bundle = build_fire_bundle(fire)
            _enqueue_story_candidate(
                bot_state,
                bundle=fire_bundle,
                score=score,
                source="firms",
                legacy_type="fire",
                event_id=fire.event_id,
                review_context=review_context,
            )
        # R-01/R-02: if the NOAA HMS witness served (primary FIRMS down), record
        # `degraded` with "served via <leg>" so the sentinel + dashboard show the
        # primary is down even while backup drafts still flow. A healthy primary
        # leaves source_leg unset -> success.
        served = degraded_via(fires)
        _record_source_run(
            current_run, bot_state, "firms", firms_start,
            status="degraded" if served else "success",
            observed=len(fires), promoted=source_promoted, drafted=0,
            note=served, details=_incident_details(attempts),
        )
    except SourceSkipped as e:
        print(f"[alerts] FIRMS skipped: {e}")
        _record_source_run(
            current_run, bot_state, "firms", firms_start,
            status="skipped", note=str(e), details=_incident_details(attempts),
        )
    except Exception as e:
        print(f"[alerts] FIRMS error: {e}")
        state.log_error(bot_state, "firms", str(e))
        _record_source_run(
            current_run, bot_state, "firms", firms_start,
            status="failed", error=str(e), details=_incident_details(attempts),
            error_class=_incident_error_class(attempts),
        )
    return


# The failing leg's own outcome classifies the run. The generic text classifier
# reads any "404" as an auth failure; a missing endpoint or an unpublished dated
# file is not a credential problem and must not send the owner to the key.
_OUTCOME_ERROR_CLASS = {"endpoint_missing": "endpoint_missing", "granule_missing": "granule_missing",
                        "access_refused": "auth", "access_expired": "auth", "access_not_configured": "auth",
                        "rate_limited": "http429", "provider_error": "http5xx", "transport_failure": "connection",
                        "malformed": "parse", "stale_product": "stale_product"}


def _incident_error_class(attempts: list[dict]) -> str | None:
    """Error class of the last failing leg reached; None keeps the generic text classifier."""
    for item in reversed(attempts):
        outcome = item.get("outcome") if isinstance(item, dict) else None
        if outcome in _OUTCOME_ERROR_CLASS:
            return _OUTCOME_ERROR_CLASS[outcome]
    return None


def _fetch_firms_with_attempts(attempts: list[dict]):
    """Strict fetch with a per-leg attempt sink; older test doubles take no sink."""
    try:
        return _fetch_strict(firms.fetch_fires, attempts=attempts)
    except TypeError as exc:
        if "unexpected keyword argument 'attempts'" not in str(exc):
            raise
        return _fetch_strict(firms.fetch_fires)


def _incident_details(attempts: list[dict]) -> dict | None:
    """Product-level incident payload for run history; absent when no leg was reached."""
    if not attempts:
        return None
    try:
        return {"incident": source_incidents.run_incident("firms", attempts)}
    except ValueError:  # telemetry capture must never change the run outcome
        return None
