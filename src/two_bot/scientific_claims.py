"""Conservative local checks for hazardous upgrades of source evidence.

These checks deliberately do not classify a thermal pixel, certify an archive,
or infer landfall from a storm name. Passing a typed warrant is only a schema
requirement; source adapters and independent checking still own its truth.
"""
from __future__ import annotations

import math
import re
from typing import Any, TypeGuard

from src.two_bot.strict_contract import valid_date, valid_url


# A bounded absence-of-classification statement is not a positive fire identity.
# Match the whole clause: a distant negative, quotation or connective cannot
# excuse an affirmative claim. The required checkers still assess its truth.
_UNAVAILABLE_INCIDENT_CLAUSE = re.compile(
    r"(?:^|[.;][ \t]+)"
    r"(?P<clause>no[ \t]+(?:independently[ \t]+(?:sourced|verified)|independent)"
    r"[ \t]+incident[ \t]+classification[ \t]+is[ \t]+available"
    r"(?:[ \t]+to[ \t]+(?:confirm|establish)[ \t]+vegetation(?:-|[ \t]+)fire"
    r"[ \t]+identity(?:[ \t]+(?:and|or)[ \t]+(?:extent|cause)"
    r"|,[ \t]+extent(?:,?[ \t]+(?:and|or)[ \t]+cause)?)?)?)"
    r"(?=[.;]|\Z)"
)

# Ignore only complete immediate disclaimers in the observation-word scan.
# Every other clause and every other scientific check still sees the full text.
_NEGATED_STATION_MEASUREMENT_CLAUSE = re.compile(
    r"(?:^|[.;,][ \t]+)"
    r"(?P<clause>not[ \t]+station(?:-|[ \t]+)measured)"
    r"(?=[.;]|\Z)"
)
_NEGATED_OBSERVATION_CLAUSE = re.compile(
    r"(?:^|[.;,][ \t]+)(?P<clause>not[ \t]+observed)(?=[.;]|\Z)"
)
_PARENTHETICAL_FORECAST_DENIAL = re.compile(
    r"(?:\d°[cf][ \t]+\([ \t]*(?:forecast,[ \t]+)?|"
    r"\b(?:sampled cities|sampled locations)[ \t]+\([ \t]*forecast,[ \t]+)"
    r"(?P<clause>not[ \t]+observed)[ \t]*\)(?=[ \t]*(?:[.;]|\Z))"
)
_PARENTHETICAL_CAMS_DENIAL = re.compile(
    r"(?:[µμu]g/m[³3]|\bwho[ \t]+(?:24(?:-|[ \t]+)hour[ \t]+)?(?:guideline|limit|standard)s?)"
    r"[ \t]+\([ \t]*cams[ \t]+model[ \t]+forecast,[ \t]+"
    r"(?P<clause>not[ \t]+station(?:-|[ \t]+)measured)[ \t]*\)(?=[ \t]*(?:[.;]|\Z))"
)


def _incident_classification_scan(text: str) -> str:
    """Mask only complete recognized negative clauses in the temporary scan."""
    if any(char in text for char in "\"'‘’“”«»‹›\r\n"):
        return text
    chars = list(text)
    for match in _UNAVAILABLE_INCIDENT_CLAUSE.finditer(text):
        start, end = match.span("clause")
        chars[start:end] = " " * (end - start)
    return "".join(chars)


def _forecast_observation_scan(text: str) -> str:
    """Mask bounded disclaimers, without treating quoted text as a denial."""
    # Possessive/contraction apostrophes do not quote the disclaimer.
    quote_scan = re.sub(r"(?<=\w)['’](?=\w)", "", text)
    if any(char in quote_scan for char in "\"'‘’“”«»‹›\r\n"):
        return text
    chars = list(text)
    for pattern in (_NEGATED_STATION_MEASUREMENT_CLAUSE, _NEGATED_OBSERVATION_CLAUSE,
                    _PARENTHETICAL_FORECAST_DENIAL, _PARENTHETICAL_CAMS_DENIAL):
        for match in pattern.finditer(text):
            start, end = match.span("clause")
            chars[start:end] = " " * (end - start)
    return "".join(chars)


def _source_warrant(value: Any, bundle) -> TypeGuard[dict[str, Any]]:
    return (
        isinstance(value, dict)
        and all(isinstance(value.get(key), str) and value[key].strip() for key in ("source_product", "revision_id"))
        and valid_url(value.get("source_url"))
        and valid_date(value.get("valid_date"))
        and value["valid_date"][:10] == str(bundle.when)[:10]
        and value.get("target_event_id") == bundle.event_id
    )


def _finite_number(value: Any) -> TypeGuard[int | float]:
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _moisture_diagnostic(value: Any, bundle, text: str) -> bool:
    if not _source_warrant(value, bundle):
        return False
    diagnostic = "wet_bulb_temperature" if re.search(r"wet[- ]bulb", text) else ("humidex" if "humidex" in text else "heat_index")
    if value.get("diagnostic") != diagnostic or not _finite_number(value.get("value")) or value.get("unit") not in ("C", "°C", "F", "°F"):
        return False
    if value.get("evidence_type") == "observed_diagnostic":
        return True
    inputs = value.get("inputs")
    if value.get("evidence_type") != "calculated_diagnostic" or not isinstance(value.get("method"), str) or not value["method"].strip() or not isinstance(inputs, dict):
        return False
    humidity = inputs.get("relative_humidity_pct")
    moisture_available = (_finite_number(humidity) and 0 <= humidity <= 100) or _finite_number(inputs.get("dewpoint_c"))
    return _finite_number(inputs.get("temperature_c")) and moisture_available


def scientific_claim_failures(tweet: str, bundle) -> list[str]:
    """Reject recognizable unsupported claims before asking a model.

    Lexical coverage is bounded; this is not a general entailment proof or a
    replacement for the temperature domain contract and historical-case audit.
    """
    if not isinstance(tweet, str):
        return []  # The output schema supplies the actionable text-type error.
    raw = bundle.raw_signal_dump if isinstance(bundle.raw_signal_dump, dict) else {}
    evidence = raw.get("evidence")
    evidence = evidence if isinstance(evidence, dict) else {}
    facts = {
        fact.get("label"): fact.get("value")
        for fact in bundle.current_facts if isinstance(fact, dict) and isinstance(fact.get("label"), str)
    } if isinstance(bundle.current_facts, list) else {}
    failures: list[str] = []
    signal = bundle.signal_kind
    text = tweet.lower()

    from src.data import coastal_observed
    failures.extend(coastal_observed.claim_failures(tweet, bundle))
    from src.editorial.observed_scope import is_gwis_wildfire, is_wis2_french

    if is_wis2_french(bundle):
        from src.editorial.wis2_wind_story import claims_hold as wis2_claims_hold

        if hold := wis2_claims_hold(tweet, bundle):
            failures.append(hold)
    if is_gwis_wildfire(bundle):
        try:
            from src.editorial.gwis_wildfire_story import claims_hold as gwis_claims_hold

            if hold := gwis_claims_hold(tweet, bundle):
                failures.append(hold)
        except ImportError:
            failures.append("gwis_story_evidence_invalid")
    from src.editorial.observed_scope import is_spc_tornado
    if is_spc_tornado(bundle):
        try:
            from src.editorial.spc_tornado_story import claims_hold as spc_claims_hold

            if hold := spc_claims_hold(tweet, bundle, require_source=True):
                failures.append(hold)
        except ImportError:
            failures.append("spc_bundle_invalid")
    from src.editorial.observed_scope import is_arpae_reno
    if is_arpae_reno(bundle):
        try:
            from src.editorial.arpae_reno_story import claims_hold as reno_claims_hold

            if hold := reno_claims_hold(tweet, bundle, require_source=True):
                failures.append(hold)
        except ImportError:
            failures.append("reno_bundle_invalid")
    from src.editorial import asuncion_river_story
    if asuncion_river_story.is_family(bundle) and (hold := asuncion_river_story.claims_hold(tweet, bundle)):
        failures.append(hold)
    from src.editorial.observed_scope import is_ina_river
    if is_ina_river(bundle):
        from src.editorial.ina_river_story import claims_hold
        if hold := claims_hold(tweet, bundle):
            failures.append(hold)
    from src.editorial import eccc_area_story, eccc_pressure_story
    if eccc_area_story.is_family(bundle) and (hold := eccc_area_story.claims_hold(tweet, bundle)):
        failures.append(hold)
    if eccc_pressure_story.is_family(bundle) and (hold := eccc_pressure_story.claims_hold(tweet, bundle)):
        failures.append(hold)
    from src.editorial.observed_scope import is_jtwc_position
    if is_jtwc_position(bundle):
        try:
            from src.editorial import jtwc_position_story

            if hold := jtwc_position_story.claims_hold(tweet, bundle):
                failures.append(hold)
        except ImportError:
            failures.append("jtwc_position_bundle_invalid")
    from src.editorial.observed_scope import is_cge_flood, is_mato_grosso_flood
    if is_mato_grosso_flood(bundle):
        try:
            from src.editorial.mato_grosso_flood_story import claims_hold as mato_claims_hold

            if hold := mato_claims_hold(tweet, bundle):
                failures.append(hold)
        except ImportError:
            failures.append("mato_bundle_invalid")
    if is_cge_flood(bundle):
        try:
            from src.editorial.cge_flood_story import claims_hold as cge_claims
            if hold := cge_claims(tweet, bundle):
                failures.append(hold)
        except ImportError:
            failures.append("cge_bundle_invalid")
    from src.editorial.observed_scope import is_nws_rain
    if is_nws_rain(bundle):
        try:
            from src.editorial.nws_rain_story import claims_hold as rain_claims
            if hold := rain_claims(tweet, bundle):
                failures.append(hold)
        except ImportError:
            failures.append("nws_rain_bundle_invalid")
    from src.editorial.observed_scope import is_jma_snow
    if is_jma_snow(bundle):
        try:
            from src.editorial.jma_snow_story import claims_hold as jma_snow_claims

            if hold := jma_snow_claims(tweet, bundle):
                failures.append(hold)
        except ImportError:
            failures.append("jma_snow_bundle_invalid")
    from src.editorial.observed_scope import is_nws_snow
    if is_nws_snow(bundle):
        try:
            from src.editorial.nws_snow_story import claims_hold as nws_snow_claims

            if hold := nws_snow_claims(tweet, bundle):
                failures.append(hold)
        except ImportError:
            failures.append("nws_snow_bundle_invalid")
    from src.data.awc_observed import claim_failures as awc_claims
    from src.data.rainfall_observed import claim_failures as rainfall_report_claims
    failures.extend(rainfall_report_claims(tweet, bundle))
    failures.extend(awc_claims(tweet, bundle))

    from src.data.air_quality_evidence import bundle_failures as aq_failures, is_air_quality
    failures.extend("air_quality_window_unqualified: " + reason for reason in aq_failures(bundle))
    from src.two_bot.air_quality_claims import causal_claim_failures
    failures.extend(causal_claim_failures(tweet, bundle))

    from src.editorial.marine_evidence import bundle_failures as marine_failures, claim_failures as marine_claims
    failures.extend("marine_source_unqualified: " + reason for reason in marine_failures(bundle))
    failures.extend(marine_claims(tweet, bundle))

    from src.data.fire_evidence import fire_bundle_failures, is_thermal, temporal_claim_failures
    failures.extend("thermal_source_unqualified: " + reason for reason in fire_bundle_failures(bundle))
    failures.extend(temporal_claim_failures(tweet, bundle))

    from src.data.coral_evidence import is_dhw_only_bundle, dhw_only_bundle_failures, regional_bundle_failures, regional_alert_failures

    failures.extend("coral_regional_unqualified: " + reason for reason in regional_bundle_failures(bundle))
    failures.extend("unwarranted_coral_alert: " + reason for reason in regional_alert_failures(tweet, bundle))

    if is_dhw_only_bundle(bundle):
        failures.extend("dhw_only_alert_unwarranted: " + reason for reason in dhw_only_bundle_failures(bundle))
        normalized = re.sub(r"[\s\-\u2010-\u2015\u2212]+", " ", text)
        # This deliberately bounded label check does not prove general semantic
        # entailment. An unnumbered unknown-status statement remains reviewable.
        if re.search(
            r"\b(?:no stress|bleaching (?:watch|warning)|"
            r"(?:bleaching )?(?:alert(?: level)?|level)\s*[:=]?\s*"
            r"(?:\d+|[ivx]+|zero|one|two|three|four|five|six|seven|eight|nine|ten))\b",
            normalized,
        ):
            failures.append("unwarranted_coral_alert: DHW alone does not establish a current bleaching alert class; HotSpot or qualified BAA evidence is missing")

    if signal.startswith("precipitation") and re.search(r"\b(?:record(?:[- ]breaking)?|wettest|all[- ]time)\b", text):
        # In particular, a `previous_record_mm` field copied from a threshold
        # does not qualify. Require the archived comparison's own provenance.
        comparison = evidence.get("record_comparison")
        if not (_source_warrant(comparison, bundle) and comparison.get("evidence_type") == "archive_comparison"
                and all(isinstance(comparison.get(key), str) and comparison[key].strip() for key in ("comparison_scope", "metric", "unit"))
                and valid_date(comparison.get("cutoff")) and comparison["cutoff"][:10] < str(bundle.when)[:10]
                and _finite_number(comparison.get("value")) and comparison.get("unit") == bundle.headline_metric.get("unit")):
            failures.append("unwarranted_record: rainfall record language requires a sourced, scoped archive comparison; an alert threshold is not a record")

    if is_thermal(bundle):
        # FRP is the satellite product's physical metric, not an incident
        # classification. Other fire assertions (including a satellite-
        # confirmed "fire") require an independently attributed incident.
        classification_text = re.sub(
            r"\bfire[- ]radiative[- ]power\b", "", _incident_classification_scan(text)
        )
        if re.search(r"\b(?:fires?|wildfires?|burning forests?|burning vegetation)\b", classification_text):
            incident = evidence.get("incident")
            if not (_source_warrant(incident, bundle) and incident.get("evidence_type") == "verified_incident"
                    and incident.get("classification") == "vegetation_fire"):
                failures.append("unverified_incident: thermal detection confidence does not establish vegetation-fire identity")
        if re.search(r"\b(?:convective lid|atmospheric cap|pyrocumul\w*|fire[- ]generated thunderstorm)\b", text):
            failures.append("unwarranted_fire_cause: event-specific atmospheric explanation requires a reviewed diagnostic; thermal power alone is insufficient")

    cyclone = signal.startswith("cyclone") or any(
        "cyclone" in str(value).lower() or value == "TC"
        for value in (raw.get("event_type"), raw.get("disaster_type"), facts.get("disaster_type"))
    )
    if cyclone and (raw.get("source_product") == "gdacs-georss" or facts.get("source_product") == "gdacs-georss"):
        normalized = re.sub(r"[\s\-\u2010-\u2015\u2212]+", " ", text)
        if re.search(r"\b\d+(?:[.,]\d+)*\s*(?:km\s*/\s*h|kmh|kph|mph|kt|kts|knots?)\b", normalized) or re.search(r"\b(?:category|cat\.?)\s*[1-5]\b", normalized):
            failures.append("unqualified_gdacs_wind: numeric wind and category claims require a qualified timed advisory; the RSS severity metric has unverified temporal scope")

    if cyclone:
        for match in re.finditer(r"\blandfall\b", text):
            before = text[max(0, match.start() - 70):match.start()]
            after = text[match.end():match.end() + 30]
            # Qualifiers must govern this occurrence directly. A "forecast"
            # or "no" in a different clause cannot excuse completed landfall.
            qualified = re.search(r"\b(?:forecast|expected|possible|potential|could|may|might|will|not|no|never|risk of)\s+(?:(?:a|to|make|made|making|is|of|for|any)\s+){0,4}$", before)
            qualified = qualified or re.match(r"\s+(?:risk|forecast|uncertainty|remains possible|is expected)\b", after)
            if not qualified:
                landfall = evidence.get("landfall")
                if not (_source_warrant(landfall, bundle) and landfall.get("status") == "confirmed"
                        and valid_date(landfall.get("confirmed_at")) and landfall["confirmed_at"][:10] <= str(bundle.when)[:10]):
                    failures.append("unconfirmed_landfall: completed landfall requires dated source confirmation, not a forecast or event label")
                    break

    # P06 supplies the more precise temperature source/valid-time rule. This
    # also covers explicitly modelled non-temperature fallback products.
    forecast = is_air_quality(bundle) or evidence.get("evidence_type") == "forecast" or facts.get("evidence_grade") in {"modelled", "model_fallback", "forecast"}
    if forecast and re.search(r"\b(?:recorded|measured|observed|has broken|broke the record|set a (?:new )?record)\b", _forecast_observation_scan(text)):
        failures.append("forecast_as_observation: a forecast cannot establish an already observed measurement or record")
    if re.search(r"\b(?:wet[- ]bulb|heat index|humidex)\b", text):
        moisture = evidence.get("moisture_diagnostic")
        if not _moisture_diagnostic(moisture, bundle, text):
            failures.append("missing_moisture_evidence: an event-specific moisture diagnostic requires sourced inputs and a method or attributed diagnostic")
    return failures
