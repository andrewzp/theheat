"""Bet A phase A1 — enrich: sourced human-impact on matched StoryBundles.

Covers the editorial matcher (src/editorial/newsworthiness.py), the bundle
serialization (cache-safe when empty), the decision-4 forced-manual_only
citation detection, the save_draft override (including autoship-eligible
record types), the evidence-contract floor for human_impact entries, and the
writer/fact-check prompt riders. All fixture dates are today-relative (the
time-travel canary runs this suite at +30/+365 days).
"""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, date, datetime, timedelta

import pytest

from src.data.fire_footprint import report_personnel_fact
from src.editorial.newsworthiness import (
    MAX_IMPACT_FACTS_PER_BUNDLE,
    ImpactCitation,
    attach_human_impact,
    detect_impact_citation,
    match_news_to_candidates,
    news_enrich_enabled,
)
from src.editorial.scoring._shared import EditorialScore
from src.two_bot.types import StoryBundle, TriageCandidateBundle

TODAY = date.today()


def _iso(days_ago: int) -> str:
    return (TODAY - timedelta(days=days_ago)).isoformat()


def _impact(
    claim: str = "3 firefighters killed on the Alpine fire",
    value: int | float | str = 3,
    source_name: str = "NIFC",
    url: str = "https://example.test/nifc",
    as_of: str | None = None,
) -> dict:
    return {
        "claim": claim,
        "value": value,
        "source_name": source_name,
        "url": url,
        "as_of": as_of or _iso(0),
    }


def _news_event(
    *,
    kind: str = "fire",
    country: str = "United States",
    admin1: str | None = "CO",
    name: str | None = "Alpine",
    window_start: str | None = None,
    window_end: str | None = None,
    impact: list[dict] | None = None,
    confidence: str = "structured",
) -> dict:
    return {
        "kind": kind,
        "headline": f"{name or country} event",
        "place": {"country": country, "admin1": admin1, "name": name},
        "window_start": window_start or _iso(0),
        "window_end": window_end or _iso(0),
        "impact": impact if impact is not None else [_impact()],
        "retrieved_via": "feed:nifc",
        "confidence": confidence,
    }


def _bundle(
    *,
    signal_kind: str = "fire",
    event_id: str = "ev1",
    where: str = "Somewhere",
    when: str | None = None,
    country: str = "",
    facts: list[dict] | None = None,
) -> StoryBundle:
    return StoryBundle(
        signal_kind=signal_kind,
        where=where,
        when=when or _iso(0),
        event_id=event_id,
        headline_metric={"label": "x", "value": 1},
        current_facts=facts if facts is not None else [{"label": "x", "value": 1}],
        country=country,
    )


def _score(total: int = 80) -> EditorialScore:
    return EditorialScore(
        category="fire", severity=80, novelty=80, timeliness=80, confidence=80,
        shareability=80, sensitivity=0, total=total, threshold=64, reasons=[],
    )


def _cand(
    *,
    event_id: str,
    legacy_type: str = "fire",
    signal_kind: str | None = None,
    total: int = 80,
    when: str | None = None,
    country: str = "",
    facts: list[dict] | None = None,
) -> TriageCandidateBundle:
    return TriageCandidateBundle(
        bundle=_bundle(
            signal_kind=signal_kind or legacy_type,
            event_id=event_id,
            when=when,
            country=country,
            facts=facts,
        ),
        score=_score(total),
        event_id=event_id,
        source="test",
        review_context={},
        city="",
        tweet_date="",
        cooldown_exempt=False,
        legacy_type=legacy_type,
        created_at=f"{_iso(0)}T12:00:00Z",
    )


def _firms_fire_cand(*, event_id: str = "f1", lat: float = 39.0, lon: float = -105.5,
                     total: int = 80, when: str | None = None) -> TriageCandidateBundle:
    """A FIRMS satellite-detection fire candidate located in Colorado by default."""
    return _cand(
        event_id=event_id,
        legacy_type="fire",
        total=total,
        when=when,
        facts=[
            {"label": "country", "value": "United States"},
            {"label": "lat", "value": lat},
            {"label": "lon", "value": lon},
        ],
    )


def _named_fire_cand() -> TriageCandidateBundle:
    return _cand(event_id="invented-alpine", legacy_type="fire_footprint", facts=[
        {"label": "incident_name", "value": "Alpine Fire"},
        {"label": "region", "value": "CO"},
        {"label": "country", "value": "United States"},
    ])


def _named_report(monkeypatch, *, incident_name="Alpine Fire", identifier="2026-CO-EXAMPLE-001", **fields):
    import json
    import requests
    from src.data import fire_footprint
    from tests.test_nifc_reported_area_consumer import record

    now = datetime.now(UTC)
    feature = record(IncidentName=incident_name, UniqueFireIdentifier=identifier, POOState="US-CO",
        FireDiscoveryDateTime=int((now - timedelta(days=2)).timestamp() * 1000),
        ModifiedOnDateTime_dt=int((now - timedelta(hours=1)).timestamp() * 1000), **fields)

    def fetch(url, **kwargs):
        response = requests.Response()
        response.status_code, response.url = 200, url
        response._content = json.dumps({"features": [feature]}).encode()
        return response

    monkeypatch.setattr(fire_footprint, "fetch_with_retry", fetch)
    [incident] = fire_footprint.fetch_active_fire_perimeters(strict=True)
    return incident


def _named_report_bundle(monkeypatch, **fields) -> StoryBundle:
    from src.two_bot.intern.fire import build_fire_footprint_bundle

    return build_fire_footprint_bundle(_named_report(monkeypatch, **fields))


def test_exact_wfigs_revision_reaches_only_its_own_candidate(monkeypatch):
    from src.orchestrator.sources import nifc
    from src.state import DEFAULT_STATE, update_fire_complex_tier

    for flag in ("THEHEAT_NEWSWORTHINESS_ENABLED", "THEHEAT_NEWS_ENRICH_ENABLED", "THEHEAT_NEWS_BOOST_ENABLED"):
        monkeypatch.setenv(flag, "1")
    subject = _named_report(monkeypatch, TotalIncidentPersonnel=670)
    competing = _named_report(monkeypatch, identifier="2026-CO-EXAMPLE-002", TotalIncidentPersonnel=900)
    monkeypatch.setattr(nifc, "_fetch_strict", lambda *args, **kwargs: [competing, subject])
    monkeypatch.setattr(nifc, "score_fire_footprint", lambda **kwargs: _score(62))
    state = deepcopy(DEFAULT_STATE)
    state["news_events"] = [_news_event()]
    update_fire_complex_tier(state, nifc.fire_footprint.report_tracking_key(competing), competing.tier)

    nifc.run_fire_footprint(state, {"id": "invented-same-name-capture", "sources": []})
    [candidate] = state["_triage_queue"]
    assert candidate.event_id == subject.event_id
    assert attach_human_impact([candidate], state["news_events"]) == 1
    personnel = candidate.bundle.human_impact[0]
    assert personnel["value"] == 670
    assert personnel["as_of"] == subject.evidence["record_modified_at"]
    assert len(candidate.bundle.human_impact) == 1


def test_repeated_wfigs_enrichment_keeps_an_exact_supplied_report(monkeypatch, tmp_path):
    from dataclasses import replace
    import hashlib
    import json
    from src.editorial.report_supply import PACKET_DIRECTORY_ENV, REPORT_SCHEMA
    from src.two_bot.bundle_capture import capture_bundle
    from src.two_bot.evidence_contract import audit_story_bundle

    bundle = _named_report_bundle(monkeypatch, TotalIncidentPersonnel=670)
    candidate = replace(_named_fire_cand(), bundle=bundle, event_id=bundle.event_id)
    statement = "The road was closed at the south junction."
    report_packet = {
        "target_event_id": bundle.event_id,
        "bundle_sha256": hashlib.sha256(capture_bundle(bundle).serialized.encode()).hexdigest(),
        "selected_claim_ids": ["road"],
        "report": {
            "schema": REPORT_SCHEMA, "retrieval_status": "full_text_retained",
            "retained_text": statement, "retained_text_sha256": hashlib.sha256(statement.encode()).hexdigest(),
            "report_sha256": "a" * 64, "source_name": "Invented local authority",
            "source_date": _iso(0), "url": "https://example.test/incident",
            "claims": [{"claim_id": "road", "quote": statement, "original_language": "en",
                        "attribution": "Invented local authority"}],
        },
    }
    monkeypatch.setenv(PACKET_DIRECTORY_ENV, str(tmp_path))
    (tmp_path / "report.json").write_text(json.dumps(report_packet))
    for _ in range(2):
        assert attach_human_impact([candidate], []) == 1
        assert [fact["value"] for fact in bundle.human_impact] == [statement, 670]
        assert audit_story_bundle(bundle).prompt_ready
    monkeypatch.delenv(PACKET_DIRECTORY_ENV)
    assert attach_human_impact([candidate], []) == 1
    assert [fact["value"] for fact in bundle.human_impact] == [670]


# ---------------------------------------------------------------------------
# serialization (cache-safety)
# ---------------------------------------------------------------------------


class TestSerialization:
    def test_to_dict_omits_empty_human_impact(self):
        d = _bundle().to_dict()
        assert "human_impact" not in d  # byte-identical to pre-A1

    def test_to_dict_includes_human_impact_when_present(self):
        b = _bundle()
        b.human_impact = [_impact()]
        d = b.to_dict()
        assert d["human_impact"][0]["source_name"] == "NIFC"


# ---------------------------------------------------------------------------
# flag
# ---------------------------------------------------------------------------


class TestFlag:
    def test_off_by_default(self, monkeypatch):
        monkeypatch.delenv("THEHEAT_NEWSWORTHINESS_ENABLED", raising=False)
        monkeypatch.delenv("THEHEAT_NEWS_ENRICH_ENABLED", raising=False)
        assert news_enrich_enabled() is False

    def test_enrich_alone_is_not_enough(self, monkeypatch):
        monkeypatch.delenv("THEHEAT_NEWSWORTHINESS_ENABLED", raising=False)
        monkeypatch.setenv("THEHEAT_NEWS_ENRICH_ENABLED", "1")
        assert news_enrich_enabled() is False

    def test_master_alone_is_not_enough(self, monkeypatch):
        monkeypatch.setenv("THEHEAT_NEWSWORTHINESS_ENABLED", "1")
        monkeypatch.delenv("THEHEAT_NEWS_ENRICH_ENABLED", raising=False)
        assert news_enrich_enabled() is False

    def test_both_on(self, monkeypatch):
        monkeypatch.setenv("THEHEAT_NEWSWORTHINESS_ENABLED", "1")
        monkeypatch.setenv("THEHEAT_NEWS_ENRICH_ENABLED", "1")
        assert news_enrich_enabled() is True


# ---------------------------------------------------------------------------
# matcher
# ---------------------------------------------------------------------------


class TestMatcher:
    def test_nameless_us_fire_does_not_match_a_single_thermal_point(self):
        ev = _news_event(admin1="CO", name=None)
        assert match_news_to_candidates([ev], [_firms_fire_cand()]) == []

    def test_named_fire_event_never_matches_nameless_hotspot(self):
        # Incident-scoped identity: the "Alpine" death toll must not ride a
        # nameless same-state FIRMS hotspot (codex P0, round 1).
        ev = _news_event(admin1="CO", name="Alpine")
        assert match_news_to_candidates([ev], [_firms_fire_cand()]) == []

    def test_us_fire_does_not_match_wrong_state(self):
        ev = _news_event(admin1="VT")
        assert match_news_to_candidates([ev], [_named_fire_cand()]) == []

    def test_named_fire_report_cannot_derive_state_from_coordinates(self):
        cand = _named_fire_cand()
        cand.bundle.current_facts = [fact for fact in cand.bundle.current_facts if fact["label"] != "region"]
        cand.bundle.current_facts.extend([{"label": "lat", "value": 39.0}, {"label": "lon", "value": -105.5}])
        assert match_news_to_candidates([_news_event()], [cand]) == []

    def test_us_fire_event_without_state_never_matches(self):
        ev = _news_event(admin1=None)
        assert match_news_to_candidates([ev], [_named_fire_cand()]) == []

    def test_fire_footprint_matches_on_region_code(self):
        ev = _news_event(admin1="CO", name="Alpine")
        cand = _cand(
            event_id="fp1",
            legacy_type="fire_footprint",
            facts=[
                {"label": "complex_name", "value": "Alpine"},
                {"label": "region", "value": "CO"},
                {"label": "country", "value": "United States"},
            ],
        )
        assert len(match_news_to_candidates([ev], [cand])) == 1

    def test_nameless_event_never_matches_named_complex(self):
        # Namespace partition (codex A2-r2): a nameless fire report never
        # attaches to a NAMED complex — the NIFC retrieval leg would have
        # produced a named event if the news were about that complex.
        ev = _news_event(admin1="CO", name=None)
        cand = _cand(
            event_id="fp1",
            legacy_type="fire_footprint",
            facts=[
                {"label": "complex_name", "value": "Alpine"},
                {"label": "region", "value": "CO"},
                {"label": "country", "value": "United States"},
            ],
        )
        assert match_news_to_candidates([ev], [cand]) == []

    def test_name_contradiction_blocks_match(self):
        # Same state, same window — but the incident names disagree. A death
        # toll must never ride a different fire's tweet.
        ev = _news_event(admin1="CO", name="Madre")
        cand = _cand(
            event_id="fp1",
            legacy_type="fire_footprint",
            facts=[
                {"label": "complex_name", "value": "Alpine"},
                {"label": "region", "value": "CO"},
                {"label": "country", "value": "United States"},
            ],
        )
        assert match_news_to_candidates([ev], [cand]) == []

    def test_non_us_heat_matches_reganom_by_region_country(self):
        ev = _news_event(
            kind="heat_mortality", country="France", admin1=None, name=None,
            window_start=_iso(8), window_end=_iso(2),
            impact=[_impact(claim="about 1,300 excess deaths", value=1300,
                            source_name="WHO", url="https://example.test/who")],
            confidence="verified",
        )
        reganom = _cand(
            event_id="rg1",
            legacy_type="regional_anomaly",
            when=_iso(3),
            facts=[
                {"label": "region", "value": "France"},
                {"label": "window_start", "value": _iso(9)},
                {"label": "window_end", "value": _iso(3)},
            ],
        )
        assert len(match_news_to_candidates([ev], [reganom])) == 1

    def test_us_heat_requires_state_on_both_sides(self):
        ev = _news_event(kind="heat_mortality", country="United States",
                         admin1=None, name=None, confidence="verified")
        ghcn = _cand(
            event_id="g1",
            legacy_type="all_time_high",
            signal_kind="all_time_record",
            facts=[
                {"label": "country", "value": "United States"},
                {"label": "state", "value": "Vermont"},
            ],
        )
        assert match_news_to_candidates([ev], [ghcn]) == []

    def test_us_heat_matches_when_states_agree(self):
        ev = _news_event(kind="heat_mortality", country="United States",
                         admin1="VT", name=None, confidence="verified")
        ghcn = _cand(
            event_id="g1",
            legacy_type="all_time_high",
            signal_kind="all_time_record",
            facts=[
                {"label": "country", "value": "United States"},
                {"label": "state", "value": "Vermont"},
            ],
        )
        assert len(match_news_to_candidates([ev], [ghcn])) == 1

    def test_cold_types_never_match_heat_mortality(self):
        ev = _news_event(kind="heat_mortality", country="France", admin1=None,
                         name=None, confidence="verified")
        cold = _cand(event_id="c1", legacy_type="all_time_low",
                     signal_kind="all_time_record",
                     facts=[{"label": "country", "value": "France"}])
        assert match_news_to_candidates([ev], [cold]) == []

    def test_cold_absolute_extreme_never_hosts_heat_mortality(self):
        # legacy_type "absolute_extreme" covers BOTH directions; the bundle's
        # signal_kind/kind fact carries the direction (codex P1, round 3).
        ev = _news_event(kind="heat_mortality", country="Norway", admin1=None,
                         name=None, confidence="verified")
        cold = _cand(event_id="ae_cold", legacy_type="absolute_extreme",
                     signal_kind="absolute_extreme_cold",
                     facts=[{"label": "country", "value": "Norway"},
                            {"label": "kind", "value": "cold"}])
        hot = _cand(event_id="ae_hot", legacy_type="absolute_extreme",
                    signal_kind="absolute_extreme_hot",
                    facts=[{"label": "country", "value": "Norway"},
                           {"label": "kind", "value": "hot"}])
        assert match_news_to_candidates([ev], [cold]) == []
        matches = match_news_to_candidates([ev], [cold, hot])
        assert len(matches) == 1
        assert matches[0][1].event_id == "ae_hot"

    def test_kind_family_mismatch_never_matches(self):
        ev = _news_event(admin1="CO")  # fire
        heat = _cand(event_id="h1", legacy_type="all_time_high",
                     signal_kind="all_time_record",
                     facts=[{"label": "country", "value": "United States"},
                            {"label": "state", "value": "Colorado"}])
        assert match_news_to_candidates([ev], [heat]) == []

    def test_window_outside_slack_does_not_match(self):
        ev = _news_event(window_start=_iso(10), window_end=_iso(8))
        cand = _named_fire_cand()
        assert match_news_to_candidates([ev], [cand]) == []

    def test_nameless_fire_event_with_two_hosts_attaches_to_none(self):
        # Two same-state fires in-window cannot be told apart — guessing by
        # score is the wrong-fire failure. Attach to none.
        ev = _news_event(admin1="CO", name=None)
        weak = _firms_fire_cand(event_id="weak", total=66)
        strong = _firms_fire_cand(event_id="strong", total=90)
        assert match_news_to_candidates([ev], [weak, strong]) == []

    def test_ambiguous_heat_event_attaches_to_highest_score_only(self):
        # Heat mortality is region-scoped: a country heatwave is ONE event, so
        # the spec's highest-score ambiguity rule stands.
        ev = _news_event(kind="heat_mortality", country="France", admin1=None,
                         name=None, confidence="verified")
        weak = _cand(event_id="weak", legacy_type="regional_anomaly", total=66,
                     facts=[{"label": "region", "value": "France"}])
        strong = _cand(event_id="strong", legacy_type="all_time_high",
                       signal_kind="all_time_record", total=90,
                       facts=[{"label": "country", "value": "France"}])
        matches = match_news_to_candidates([ev], [weak, strong])
        assert len(matches) == 1
        assert matches[0][1].event_id == "strong"

    def test_named_fire_event_matches_same_named_complex_among_hotspots(self):
        ev = _news_event(admin1="CO", name="Alpine")
        hotspot = _firms_fire_cand(event_id="hotspot", total=95)
        complex_cand = _cand(
            event_id="alpine",
            legacy_type="fire_footprint",
            total=70,
            facts=[
                {"label": "complex_name", "value": "Alpine Fire"},
                {"label": "region", "value": "CO"},
                {"label": "country", "value": "United States"},
            ],
        )
        matches = match_news_to_candidates([ev], [hotspot, complex_cand])
        assert len(matches) == 1
        assert matches[0][1].event_id == "alpine"

    def test_unverified_event_never_matches(self):
        ev = _news_event(confidence="unverified")
        assert match_news_to_candidates([ev], [_named_fire_cand()]) == []


# ---------------------------------------------------------------------------
# attach
# ---------------------------------------------------------------------------


class TestAttach:
    def test_ordinary_report_capture_enriches_only_the_matching_heat_story(self, monkeypatch):
        import json
        from types import SimpleNamespace

        from src import state
        from src.data import newsworthiness
        from src.orchestrator.sources.newsworthiness import run_newsworthiness

        now = datetime.now(UTC).date().isoformat()
        report = _news_event(kind="heat_mortality", country="France", admin1="Occitanie", name=None,
                             window_start=now, window_end=now,
                             impact=[_impact(claim="18 heat-related deaths in Occitanie", value=18,
                                             url="https://example.test/qualified", as_of=now)])
        ambiguous = {**report, "window_end": None,
                     "impact": [_impact(value=90, url="https://example.test/unqualified", as_of=now)]}
        page_calls, verify_calls = [], []

        def fetch(url, **_kwargs):
            page_calls.append(url)
            return SimpleNamespace(text="Invented source text", raise_for_status=lambda: None)

        def verify(claim, value, _page):
            verify_calls.append((claim, value))
            return '{"supported": true}'

        monkeypatch.setenv("THEHEAT_NEWSWORTHINESS_ENABLED", "1")
        monkeypatch.setattr(newsworthiness, "_fetch_nifc_events", lambda _now: [])
        monkeypatch.setattr(newsworthiness, "_call_grounded_search", lambda _now: json.dumps([ambiguous, report]))
        monkeypatch.setattr(newsworthiness, "fetch_with_retry", fetch)
        monkeypatch.setattr(newsworthiness, "_call_verify_flash", verify)
        saved, source_run = state._fresh_state(), {"id": "invented-heat-report", "sources": []}
        run_newsworthiness(saved, source_run)

        assert page_calls == ["https://example.test/qualified"]
        assert verify_calls == [("18 heat-related deaths in Occitanie", 18)]
        assert len(saved["news_events"]) == 1 and saved["news_events"][0]["confidence"] == "verified"
        assert source_run["sources"][0]["observed"] == 1
        peer = _cand(event_id="other-province", legacy_type="all_time_high", when=now, total=90,
                     country="France", facts=[{"label": "state", "value": "Brittany"}])
        matching = _cand(event_id="declared-province", legacy_type="all_time_high", when=now, total=70,
                         country="France", facts=[{"label": "state", "value": "Occitanie"}])
        assert attach_human_impact([peer, matching], saved["news_events"]) == 1
        assert matching.bundle.human_impact == report["impact"]
        assert not peer.bundle.human_impact

    def test_subnational_heat_report_attaches_only_to_a_candidate_in_its_declared_area(self):
        ev = _news_event(kind="heat_mortality", country="France", admin1="Occitanie",
                         name=None, confidence="verified",
                         impact=[_impact(claim="18 heat-related deaths in Occitanie", value=18,
                                         source_name="Fixture health office")])
        other = _cand(event_id="brittany", legacy_type="all_time_high", total=96, facts=[
            {"label": "country", "value": "France"}, {"label": "state", "value": "Brittany"},
        ])
        matching = _cand(event_id="occitanie", legacy_type="all_time_high", total=70, facts=[
            {"label": "country", "value": "France"}, {"label": "state", "value": " occitanie "},
        ])
        country_only = _cand(event_id="country-index", legacy_type="regional_anomaly", total=90,
                             facts=[{"label": "region", "value": "France"}])

        assert attach_human_impact([other, country_only, matching], [ev]) == 1
        assert matching.bundle.human_impact
        assert not other.bundle.human_impact and not country_only.bundle.human_impact

    @pytest.mark.parametrize("extra_facts", [
        [], [{"label": "region", "value": "Occitanie"}],
        [{"label": "state", "value": "Occitanie"}, {"label": "state", "value": "Brittany"}],
    ])
    def test_subnational_heat_report_cannot_use_unknown_or_conflicting_candidate_area(self, extra_facts):
        ev = _news_event(kind="heat_mortality", country="France", admin1="Occitanie",
                         name=None, confidence="verified",
                         impact=[_impact(claim="18 heat-related deaths in Occitanie", value=18,
                                         source_name="Fixture health office")])
        cand = _cand(event_id="station-high", legacy_type="all_time_high", facts=[
            {"label": "country", "value": "France"}, *extra_facts,
        ])

        assert attach_human_impact([cand], [ev]) == 0
        assert not cand.bundle.human_impact

    def test_named_heat_report_cannot_use_a_candidate_without_an_incident_name(self):
        ev = _news_event(kind="heat_mortality", country="France", admin1=None,
                         name="Invented Coastal Heatwave", confidence="verified",
                         impact=[_impact(claim="18 deaths in the Invented Coastal Heatwave", value=18,
                                         source_name="Fixture health office")])
        cand = _cand(event_id="unbound", legacy_type="all_time_high",
                     facts=[{"label": "country", "value": "France"}])
        matching = _cand(event_id="bound", legacy_type="all_time_high", total=65, facts=[
            {"label": "country", "value": "France"},
            {"label": "incident_name", "value": "Invented Coastal Heatwave"},
        ])

        assert attach_human_impact([cand, matching], [ev]) == 1
        assert not cand.bundle.human_impact and matching.bundle.human_impact

    @pytest.mark.parametrize(("area", "expected"), [(None, 0), ("Georgia", 0), ("Alabama", 1)])
    def test_us_country_whitespace_cannot_bypass_required_state_agreement(self, area, expected):
        ev = _news_event(kind="heat_mortality", country="United  States", admin1=area,
                         name="Invented Summer Heatwave", confidence="verified")
        cand = _cand(event_id="alabama", legacy_type="all_time_high", country="United States", facts=[
            {"label": "state", "value": "Alabama"},
            {"label": "incident_name", "value": "Invented Summer Heatwave"},
        ])
        assert attach_human_impact([cand], [ev]) == expected

    @pytest.mark.parametrize(("bundle_country", "countries"), [
        ("France", ["Spain"]), ("", ["France", "Spain"]),
    ])
    def test_subnational_report_holds_conflicting_candidate_country(self, bundle_country, countries):
        ev = _news_event(kind="heat_mortality", country="France", admin1="Occitanie",
                         name=None, confidence="verified")
        cand = _cand(event_id="conflicting-country", legacy_type="all_time_high",
                     country=bundle_country, facts=[
            {"label": "state", "value": "Occitanie"},
            *({"label": "country", "value": value} for value in countries),
        ])
        assert match_news_to_candidates([ev], [cand]) == []

    def test_a_country_label_with_different_spacing_cannot_be_its_own_subnational_scope(self):
        ev = _news_event(kind="heat_mortality", country="New  Zealand", admin1="New Zealand",
                         name=None, confidence="verified")
        cand = _cand(event_id="same-country-and-area", legacy_type="all_time_high",
                     country="New  Zealand", facts=[{"label": "state", "value": "New Zealand"}])
        assert match_news_to_candidates([ev], [cand]) == []

    def test_earliest_valid_calendar_date_cannot_break_other_report_matches(self):
        valid = _news_event(kind="heat_mortality", country="France", admin1=None,
                            name=None, confidence="verified")
        old = {**valid, "window_start": "0001-01-01", "window_end": "0001-01-01"}
        cand = _cand(event_id="regional-heat", legacy_type="regional_anomaly",
                     facts=[{"label": "region", "value": "France"}])

        assert match_news_to_candidates([old, valid], [cand]) == [(valid, cand)]

    @pytest.mark.parametrize("bad_window", [
        {"window_start": None}, {"window_end": None},
        {"window_start": _iso(0), "window_end": _iso(1)},
        {"window_end": _iso(0) + " partial"},
        {"window_end": "2026-02-29"},
    ])
    def test_saved_heat_report_with_incomplete_window_supplies_no_impact(self, bad_window):
        ev = _news_event(kind="heat_mortality", country="France", admin1=None,
                         name=None, confidence="verified")
        ev.update(bad_window)
        cand = _cand(event_id="regional-heat", legacy_type="regional_anomaly",
                     facts=[{"label": "region", "value": "France"}])

        assert attach_human_impact([cand], [ev]) == 0
        assert not cand.bundle.human_impact

    def test_attaches_impact_to_matched_bundle(self):
        cand = _named_fire_cand()
        n = attach_human_impact([cand], [_news_event()])
        assert n == 1
        assert cand.bundle.human_impact[0]["source_name"] == "NIFC"

    def test_generic_report_holds_same_name_for_two_distinct_source_incidents(self, monkeypatch):
        from dataclasses import replace

        first = _named_report_bundle(monkeypatch)
        other = _named_report_bundle(monkeypatch, identifier="2026-CO-EXAMPLE-002")
        assert first.event_id != other.event_id
        candidates = [replace(_named_fire_cand(), bundle=bundle, event_id=bundle.event_id, score=_score(score))
                      for bundle, score in [(first, 70), (other, 93)]]
        assert attach_human_impact(candidates, [_news_event()]) == 0
        assert attach_human_impact(candidates[::-1], [_news_event()]) == 0
        assert not first.human_impact and not other.human_impact

    def test_unnamed_source_incident_cannot_borrow_display_placeholder_identity(self, monkeypatch):
        from dataclasses import replace

        bundle = _named_report_bundle(monkeypatch, incident_name=None)
        candidate = replace(_named_fire_cand(), bundle=bundle, event_id=bundle.event_id)
        assert attach_human_impact([candidate], [_news_event(name="Unnamed Fire")]) == 0
        assert not bundle.human_impact

    def test_no_events_is_a_noop(self):
        cand = _firms_fire_cand()
        assert attach_human_impact([cand], []) == 0
        assert attach_human_impact([cand], None) == 0
        assert cand.bundle.human_impact == []

    def test_unwarranted_entries_are_dropped_at_attach(self):
        bad = {"claim": "10 dead", "value": 10, "source_name": "", "url": "", "as_of": ""}
        ev = _news_event(impact=[bad, _impact()])
        cand = _named_fire_cand()
        attach_human_impact([cand], [ev])
        assert [e["source_name"] for e in cand.bundle.human_impact] == ["NIFC"]

    def test_duplicate_facts_are_not_attached_twice(self):
        ev1 = _news_event()
        ev2 = _news_event()
        cand = _named_fire_cand()
        attach_human_impact([cand], [ev1, ev2])
        assert len(cand.bundle.human_impact) == 1

    def test_attached_facts_are_capped(self):
        impacts = [
            _impact(claim=f"fact {i}", value=100 + i, url=f"https://example.test/{i}")
            for i in range(MAX_IMPACT_FACTS_PER_BUNDLE + 3)
        ]
        ev = _news_event(impact=impacts)
        cand = _named_fire_cand()
        attach_human_impact([cand], [ev])
        assert len(cand.bundle.human_impact) == MAX_IMPACT_FACTS_PER_BUNDLE


# ---------------------------------------------------------------------------
# decision 4 — citation detection
# ---------------------------------------------------------------------------


def _review_context(*, entries: list[dict] | None, cited_impact) -> dict:
    two_bot: dict = {"signal_kind": "fire"}
    if entries is not None:
        two_bot["human_impact"] = entries
        two_bot["cited_impact"] = cited_impact
    return {"two_bot": two_bot}


class TestCitationDetection:
    def test_no_impact_entries_is_never_forced(self):
        rc = _review_context(entries=None, cited_impact=None)
        c = detect_impact_citation("A fire is burning.", rc)
        assert c == ImpactCitation(forced=False, writer_flag=None, regex_hit=False)

    def test_writer_flag_true_forces(self):
        rc = _review_context(entries=[_impact()], cited_impact=True)
        c = detect_impact_citation("Per NIFC, 3 firefighters were killed.", rc)
        assert c.forced is True

    def test_regex_source_name_hit_forces_even_when_writer_says_no(self):
        rc = _review_context(entries=[_impact()], cited_impact=False)
        c = detect_impact_citation("Per NIFC, crews responded.", rc)
        assert c.forced is True
        assert c.disagreement is True

    def test_source_name_requires_word_boundary(self):
        rc = _review_context(
            entries=[_impact(source_name="WHO", url="https://example.test/who")],
            cited_impact=False,
        )
        # "whole" must not read as a WHO citation.
        c = detect_impact_citation("The whole valley burned.", rc)
        assert c.forced is False

    def test_large_value_hit_forces(self):
        rc = _review_context(
            entries=[_impact(claim="1,300 excess deaths", value=1300,
                             source_name="Santé publique France")],
            cited_impact=False,
        )
        c = detect_impact_citation("An estimated 1,300 people died.", rc)
        assert c.forced is True

    def test_small_value_alone_does_not_force(self):
        # value=3 must not trip on a date digit; source attribution is the
        # load-bearing regex signal for small figures.
        rc = _review_context(entries=[_impact(value=3)], cited_impact=False)
        c = detect_impact_citation("Verkhoyansk hit 14.8C on July 3.", rc)
        assert c.forced is False

    def test_casualty_wording_forces_even_without_source_or_value(self):
        # The deterministic net for a lying/mistaken cited_impact=false: an
        # enriched draft whose TEXT talks casualties always gets a human.
        rc = _review_context(entries=[_impact(value=3)], cited_impact=False)
        c = detect_impact_citation("Three firefighters died battling the blaze.", rc)
        assert c.forced is True

    def test_casualty_wording_in_plain_draft_is_out_of_scope(self):
        # No impact facts offered → decision 4 never fires; impact-sounding
        # text on a non-enriched draft is fact-check's problem.
        rc = _review_context(entries=None, cited_impact=None)
        c = detect_impact_citation("Evacuations were ordered.", rc)
        assert c.forced is False

    def test_string_value_echo_forces(self):
        # The A1 contract allows string values; a verbatim echo of "1,450"
        # must trip the sweep even with no source name and no casualty word
        # (codex P1, round 2).
        rc = _review_context(
            entries=[_impact(claim="1,450 personnel assigned", value="1,450",
                             source_name="NIFC")],
            cited_impact=False,
        )
        c = detect_impact_citation("1,450 personnel are assigned to the fire.", rc)
        assert c.forced is True

    def test_string_dollar_value_echo_forces(self):
        rc = _review_context(
            entries=[_impact(claim="damage estimated at $2 million",
                             value="$2 million", source_name="Reuters")],
            cited_impact=False,
        )
        c = detect_impact_citation("Early estimates put damage at $2 million.", rc)
        assert c.forced is True

    def test_bare_digit_string_value_does_not_false_positive(self):
        # value="3" must not literal-match every "3" in the text.
        rc = _review_context(entries=[_impact(value="3")], cited_impact=False)
        c = detect_impact_citation("Verkhoyansk hit 14.8C on July 3.", rc)
        assert c.forced is False

    def test_rewritten_money_value_forces(self):
        # "$2 million" entry, text says "2 million dollars" — the magnitude
        # pattern catches the rewrite (codex P1, round 3). Text avoids all
        # casualty/damage stems so THIS layer is what's proven.
        rc = _review_context(
            entries=[_impact(claim="damage estimated at $2 million",
                             value="$2 million", source_name="Reuters")],
            cited_impact=False,
        )
        c = detect_impact_citation("Early estimates put it at 2 million dollars.", rc)
        assert c.forced is True

    def test_costa_rica_is_not_a_cost_hit(self):
        rc = _review_context(entries=[_impact(value=250)], cited_impact=False)
        c = detect_impact_citation("A fire near San José, Costa Rica is burning.", rc)
        assert c.forced is False

    def test_missing_writer_flag_fails_closed(self):
        rc = _review_context(entries=[_impact()], cited_impact=None)
        c = detect_impact_citation("A fire is burning.", rc)
        assert c.forced is True
        assert c.disagreement is True

    def test_writer_true_without_regex_hit_is_disagreement_but_forced(self):
        rc = _review_context(entries=[_impact()], cited_impact=True)
        c = detect_impact_citation("A fire is burning.", rc)
        assert c.forced is True
        assert c.disagreement is True


# ---------------------------------------------------------------------------
# decision 4 — save_draft forcing
# ---------------------------------------------------------------------------


@pytest.mark.usefixtures("automatic_publication_release")
class TestSaveDraftForcing:
    @pytest.fixture()
    def bot_state(self):
        from src.state import DEFAULT_STATE

        state = deepcopy(DEFAULT_STATE)
        state["drafts"] = []
        return state

    def _critic_pass_context(self, text, *, entries=None, cited_impact=None) -> dict:
        from tests.revision_helpers import model_review_context

        two_bot = model_review_context(text)["two_bot"]
        two_bot["signal_kind"] = "all_time_record"
        if entries is not None:
            two_bot["human_impact"] = entries
            two_bot["cited_impact"] = cited_impact
        return {"two_bot": two_bot}

    def test_cited_impact_forces_manual_on_autoship_type(self, monkeypatch, bot_state):
        from src.orchestrator.draft_save import save_draft

        monkeypatch.setenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "1")
        rc = self._critic_pass_context(
            "Per NIFC, 3 firefighters were killed on the Alpine fire.",
            entries=[_impact()], cited_impact=True,
        )
        assert save_draft(
            "Per NIFC, 3 firefighters were killed on the Alpine fire.",
            bot_state, "all_time_high", event_id="e1",
            score=_score(), review_context=rc,
        )
        draft = bot_state["drafts"][-1]
        assert draft["approval_mode"] == "manual"
        assert "auto_approve_at" not in draft
        assert draft["approval_policy"]["mode"] == "manual_only"
        assert draft["forced_manual"] == "cited_impact"
        assert "autoship_on_critic_pass" not in draft

    def test_uncited_enriched_draft_keeps_autoship(self, monkeypatch, bot_state):
        from src.orchestrator.draft_save import save_draft

        monkeypatch.setenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", "1")
        rc = self._critic_pass_context(
            "Island Pond, Vermont hit 92F, hottest in 37 years of records.",
            entries=[_impact()], cited_impact=False,
        )
        assert save_draft(
            "Island Pond, Vermont hit 92F, hottest in 37 years of records.",
            bot_state, "all_time_high", event_id="e2",
            score=_score(), review_context=rc,
        )
        draft = bot_state["drafts"][-1]
        assert draft["approval_mode"] == "auto"
        assert draft["autoship_on_critic_pass"] is True
        assert "auto_approve_at" in draft

    def test_cited_impact_blocks_armed_auto_path(self, monkeypatch, bot_state):
        from src.orchestrator.draft_save import save_draft

        monkeypatch.delenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", raising=False)
        rc = self._critic_pass_context(
            "Per NIFC, 3 firefighters were killed on the Alpine fire.",
            entries=[_impact()], cited_impact=True,
        )
        # hot10 with strong scores would normally arm the policy_auto window.
        strong = {"total": 80}
        assert save_draft(
            "Per NIFC, 3 firefighters were killed on the Alpine fire.",
            bot_state, "hot10", event_id="e3",
            score=EditorialScore(
                category="hot10", severity=80, novelty=80, timeliness=80,
                confidence=80, shareability=80, sensitivity=0, total=80,
                threshold=64, reasons=[],
            ),
            candidate_score=strong, review_context=rc,
        )
        draft = bot_state["drafts"][-1]
        assert draft["approval_mode"] == "manual"
        assert "auto_approve_at" not in draft
        assert draft["approval_policy"]["mode"] == "manual_only"

    def test_plain_draft_behavior_unchanged(self, monkeypatch, bot_state):
        from src.orchestrator.draft_save import save_draft

        monkeypatch.delenv("THEHEAT_AUTOSHIP_ON_CRITIC_PASS", raising=False)
        rc = self._critic_pass_context("A fire in Mali is radiating 361 MW of heat.")
        assert save_draft(
            "A fire in Mali is radiating 361 MW of heat.",
            bot_state, "fire", event_id="e4",
            score=_score(), review_context=rc,
        )
        draft = bot_state["drafts"][-1]
        assert draft["approval_mode"] == "manual"
        assert draft["approval_policy"]["mode"] == "manual_only"  # fire policy
        assert "forced_manual" not in draft


# ---------------------------------------------------------------------------
# evidence contract
# ---------------------------------------------------------------------------


class TestEvidenceContract:
    def test_bound_impact_entries_pass_on_named_report(self, monkeypatch):
        from src.two_bot.evidence_contract import audit_story_bundle

        b = _named_report_bundle(monkeypatch, TotalIncidentPersonnel=670)
        fact = report_personnel_fact(b)
        assert fact is not None
        b.human_impact = [fact]
        audit = audit_story_bundle(b)
        assert audit.prompt_ready is True

    def test_unwarranted_impact_entry_blocks_the_writer(self, monkeypatch):
        from src.two_bot.evidence_contract import audit_story_bundle

        b = _named_report_bundle(monkeypatch)
        b.human_impact = [{"claim": "10 dead", "value": 10, "source_name": "NIFC",
                           "url": "", "as_of": _iso(0)}]
        audit = audit_story_bundle(b)
        assert audit.prompt_ready is False
        assert any(i.code == "impact_entry_unwarranted" for i in audit.issues)

    def test_non_dict_impact_entry_blocks_the_writer(self, monkeypatch):
        from src.two_bot.evidence_contract import audit_story_bundle

        b = _named_report_bundle(monkeypatch)
        b.human_impact = ["3 killed"]  # type: ignore[list-item]
        audit = audit_story_bundle(b)
        assert audit.prompt_ready is False


# ---------------------------------------------------------------------------
# prompt riders
# ---------------------------------------------------------------------------


class TestPromptRiders:
    def test_impact_guidance_covers_the_iron_constraint(self):
        from src.two_bot.prompts.writer_prompt import IMPACT_GUIDANCE

        assert "human_impact" in IMPACT_GUIDANCE
        assert "cited_impact" in IMPACT_GUIDANCE
        assert "attribut" in IMPACT_GUIDANCE.lower()
        assert "past tense" in IMPACT_GUIDANCE.lower()

    def test_writer_system_prompt_does_not_carry_the_rider(self):
        # The system prompt is cached (byte-identity matters); the impact
        # guidance rides the USER prompt only, like MULTISIGNAL_GUIDANCE.
        from src.two_bot.prompts.writer_prompt import (
            IMPACT_GUIDANCE,
            WRITER_SYSTEM_PROMPT,
        )

        assert IMPACT_GUIDANCE not in WRITER_SYSTEM_PROMPT

    def test_fact_check_prompt_carries_the_mechanical_kill_rule(self):
        from src.two_bot.prompts.fact_check_prompt import FACT_CHECK_SYSTEM_PROMPT

        assert "human_impact" in FACT_CHECK_SYSTEM_PROMPT
        assert "no warrant, no claim" in FACT_CHECK_SYSTEM_PROMPT

    def test_fact_check_prompt_preserves_bundle_fact_impact_claims(self):
        # codex P0 (round 1): GDACS floods cite population_affected from
        # ordinary bundle facts — the new rule must keep those BUNDLE_FACT,
        # not kill them for lacking a human_impact entry.
        from src.two_bot.prompts.fact_check_prompt import FACT_CHECK_SYSTEM_PROMPT

        assert "ordinary bundle fact" in FACT_CHECK_SYSTEM_PROMPT
        assert "population_affected" in FACT_CHECK_SYSTEM_PROMPT
        assert "source-qualified ordinary bundle fact" in FACT_CHECK_SYSTEM_PROMPT

    def test_writer_result_parses_cited_impact(self):
        from src.two_bot.writer import _parse_writer_json

        result = _parse_writer_json(
            '{"tweet": "x", "kill_reason": null, "angle_chosen": "a",'
            ' "era_anchor_used": null, "peer_comparison_used": null,'
            ' "reasoning": "r", "cited_impact": true}'
        )
        assert result.cited_impact is True

    def test_writer_result_cited_impact_defaults_to_none(self):
        from src.two_bot.writer import _parse_writer_json

        result = _parse_writer_json(
            '{"tweet": "x", "kill_reason": null, "angle_chosen": "a",'
            ' "era_anchor_used": null, "peer_comparison_used": null,'
            ' "reasoning": "r"}'
        )
        assert result.cited_impact is None
        assert "cited_impact" not in result.to_dict()


# ---------------------------------------------------------------------------
# drain wiring
# ---------------------------------------------------------------------------


class TestDrainWiring:
    def _state_with_news(self) -> dict:
        from src.state import DEFAULT_STATE

        state = deepcopy(DEFAULT_STATE)
        state["drafts"] = []
        state["news_events"] = [_news_event()]
        return state

    def test_flag_off_leaves_bundles_untouched(self, monkeypatch):
        from src.orchestrator.triage_queue import _drain_and_write_triage_queue

        monkeypatch.delenv("THEHEAT_NEWSWORTHINESS_ENABLED", raising=False)
        monkeypatch.delenv("THEHEAT_NEWS_ENRICH_ENABLED", raising=False)
        seen: list = []
        monkeypatch.setattr(
            "src.orchestrator.common._try_two_bot_draft",
            lambda bundle, *a, **k: seen.append(bundle) or False,
        )
        state = self._state_with_news()
        cand = _firms_fire_cand()
        state["_triage_queue"] = [cand]
        _drain_and_write_triage_queue(state, None)
        assert seen and seen[0].human_impact == []

    def test_flag_on_enriches_before_drafting(self, monkeypatch):
        from dataclasses import replace
        from src.orchestrator.triage_queue import _drain_and_write_triage_queue
        from src.two_bot.evidence_contract import audit_story_bundle

        monkeypatch.setenv("THEHEAT_NEWSWORTHINESS_ENABLED", "1")
        monkeypatch.setenv("THEHEAT_NEWS_ENRICH_ENABLED", "1")
        seen: list = []
        monkeypatch.setattr(
            "src.orchestrator.common._try_two_bot_draft",
            lambda bundle, *a, **k: seen.append(bundle) or False,
        )
        state = self._state_with_news()
        cand = _named_fire_cand()
        bundle = _named_report_bundle(monkeypatch, TotalIncidentPersonnel=670)
        assert audit_story_bundle(bundle).prompt_ready
        cand = replace(cand, bundle=bundle, event_id=bundle.event_id)
        state["_triage_queue"] = [cand]
        _drain_and_write_triage_queue(state, None)
        assert seen and seen[0].human_impact
        assert seen[0].human_impact[0]["source_name"] == "NIFC"
        assert seen[0].human_impact[0]["value"] == 670
        assert len(seen[0].human_impact) == 1

    def test_hidden_same_name_source_incident_prevents_rescue_and_attachment(self, monkeypatch):
        from src.data.fire_footprint import report_tracking_key
        from src.orchestrator.sources import nifc
        from src.state import update_fire_complex_tier

        for flag in ("THEHEAT_NEWSWORTHINESS_ENABLED", "THEHEAT_NEWS_ENRICH_ENABLED", "THEHEAT_NEWS_BOOST_ENABLED"):
            monkeypatch.setenv(flag, "1")
        subject = _named_report(monkeypatch)
        competing = _named_report(monkeypatch, identifier="2026-CO-EXAMPLE-002")
        monkeypatch.setattr(nifc, "_fetch_strict", lambda *a, **k: [subject, competing])
        for total in (62, 80):
            state = self._state_with_news()
            update_fire_complex_tier(state, report_tracking_key(competing), competing.tier)
            monkeypatch.setattr(nifc, "score_fire_footprint", lambda **k: _score(total))
            nifc.run_fire_footprint(state, {"id": "invented-same-name-capture", "sources": []})
            if total == 62:
                assert not state.get("_triage_queue")
                continue
            [candidate] = state["_triage_queue"]
            assert candidate.event_id == subject.event_id
            assert candidate.review_context["fire_news_identity_ambiguous"] is True
            assert attach_human_impact([candidate], state["news_events"]) == 0

    def test_attach_error_does_not_block_the_drain(self, monkeypatch):
        from src.orchestrator.triage_queue import _drain_and_write_triage_queue

        monkeypatch.setenv("THEHEAT_NEWSWORTHINESS_ENABLED", "1")
        monkeypatch.setenv("THEHEAT_NEWS_ENRICH_ENABLED", "1")

        def _boom(*a, **k):
            raise RuntimeError("matcher exploded")

        monkeypatch.setattr(
            "src.editorial.newsworthiness.attach_human_impact", _boom
        )
        seen: list = []
        monkeypatch.setattr(
            "src.orchestrator.common._try_two_bot_draft",
            lambda bundle, *a, **k: seen.append(bundle) or False,
        )
        state = self._state_with_news()
        state["_triage_queue"] = [_firms_fire_cand()]
        _drain_and_write_triage_queue(state, None)
        assert len(seen) == 1  # the cycle still drafted


# ---------------------------------------------------------------------------
# pipeline metadata
# ---------------------------------------------------------------------------


class TestPipelineMetadata:
    def test_metadata_carries_impact_and_citation_flag(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "offline-fixture-no-provider-access")
        monkeypatch.setenv("GEMINI_API_KEY", "offline-fixture-no-provider-access")
        monkeypatch.setattr("src.voice.safety.GEMINI_API_KEY", "offline-fixture-no-provider-access")
        from src.state import DEFAULT_STATE
        from src.two_bot import pipeline
        from src.two_bot.types import FactCheckResult, WriterResult

        bundle = _named_report_bundle(monkeypatch, TotalIncidentPersonnel=670)
        fact = report_personnel_fact(bundle)
        assert fact is not None
        bundle.human_impact = [fact]

        writer_result = WriterResult(
            tweet="Alpine Fire had 670 personnel assigned in the latest NIFC incident report.",
            kill_reason=None, angle_chosen="impact", era_anchor_used=None,
            peer_comparison_used=None, reasoning="r", cited_impact=True,
        )
        monkeypatch.setattr(pipeline, "_writer_samples", lambda: 1)
        monkeypatch.setattr(pipeline.writer, "write_tweet", lambda *a, **k: writer_result)
        monkeypatch.setattr(
            pipeline.memory, "build_memory_slice",
            lambda *a, **k: __import__("src.two_bot.types", fromlist=["MemorySlice"]).MemorySlice(),
        )
        monkeypatch.setattr(pipeline, "run_safety_pipeline", lambda t: (True, None))
        monkeypatch.setattr(
            pipeline.fact_check, "fact_check",
            lambda *a, **k: FactCheckResult(passed=True, failures=[], raw_response="{}"),
        )
        monkeypatch.setattr(pipeline, "_critic_enabled", lambda: False)

        state = deepcopy(DEFAULT_STATE)
        draft = pipeline.generate_draft(bundle, state)
        assert draft is not None
        md = draft["two_bot_metadata"]
        assert md["human_impact"][0]["source_name"] == "NIFC"
        assert md["cited_impact"] is True
