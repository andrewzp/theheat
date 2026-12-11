"""Stage 4: deterministic reuse checks plus strict Gemini fact-checking."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
import json
import os

from src.config import CHEAP_MODEL
from src.state_schema import BotState
from src.two_bot import memory
from src.two_bot.prompts.fact_check_prompt import (
    COASTAL_CHECK_GUIDANCE,
    FACT_CHECK_SYSTEM_PROMPT,
    FACT_CHECK_USER_PROMPT_TEMPLATE,
)
from src.two_bot.retry import call_with_retries
from src.two_bot.trial_budget import completed_google_text, google_trial_options, provider_call
from src.two_bot.google_output import CHECK_OUTPUT_TOKENS
from src.two_bot.scientific_claims import scientific_claim_failures
from src.two_bot.strict_contract import CLAIM_KINDS, bundle_schema_issues, material_span_failures, review_snapshot
from src.two_bot.types import ExtractedClaim, FactCheckResult, StoryBundle
from src.two_bot.json_utils import json_default as _json_default, loads_model_json, model_bundle_view, model_response_diagnostic, ModelJSONIntegrityError, ModelOutputContractError

FACT_CHECKER_MODEL = os.environ.get("THEHEAT_FACT_CHECK_MODEL", CHEAP_MODEL)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

# JSON-parse retry budget — mirrors the writer's same-named constant. If the
# Gemini fact-checker returns empty / non-JSON / mid-truncation output, retry
# once with a stronger contract reminder before bubbling up as a structured
# failure. Production failures this prevents: 2026-05-15 Somalia coral_bleaching
# alerts run hit "ValueError: invalid JSON: Expecting ',' delimiter line 7 col
# 384" — single attempt, no retry, surfaced as pipeline_error. Stochastic
# refusal usually unblocks on a second sampling.
JSON_PARSE_RETRY_BUDGET = 1
_VALID_CLAIM_KINDS = CLAIM_KINDS

FACT_CHECK_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "passed": {"type": "boolean"},
        "extracted_claims": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"text": {"type": "string"}, "kind": {"type": "string", "enum": sorted(CLAIM_KINDS)}},
                "required": ["text", "kind"],
                "additionalProperties": False,
            },
        },
        "failures": {
            "type": "array",
            "items": {"anyOf": [
                {"type": "string"},
                {"type": "object", "properties": {key: {"type": "string"} for key in ("claim", "category", "reason")},
                 "required": ["claim", "category", "reason"], "additionalProperties": False},
            ]},
        },
    },
    "required": ["passed", "extracted_claims", "failures"],
    "additionalProperties": False,
}


def _format_failure(item) -> str:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        claim = item.get("claim", "")
        category = item.get("category", "")
        reason = item.get("reason", "")
        parts = [str(part) for part in (claim, category, reason) if part]
        return ": ".join(parts) if parts else json.dumps(item, sort_keys=True)
    return str(item)


def _parse_extracted_claims(value, *, required: bool) -> list[ExtractedClaim]:
    """Keep every supported claim; unsupported kinds are explicit failures."""
    if value is None:
        if required:
            raise ModelOutputContractError("Fact-checker response must include extracted_claims")
        return []
    if not isinstance(value, list):
        raise ModelOutputContractError("Fact-checker extracted_claims must be a list")
    claims: list[ExtractedClaim] = []
    for item in value:
        if not isinstance(item, dict):
            raise ModelOutputContractError("Fact-checker extracted_claims items must be objects")
        text = item.get("text")
        kind = item.get("kind")
        if not isinstance(text, str) or not text.strip() or not isinstance(kind, str):
            raise ModelOutputContractError("Fact-checker claims must include text and kind strings")
        if set(item) != {"text", "kind"}:
            raise ModelOutputContractError("Fact-checker claim fields do not match the extraction contract")
        if kind not in _VALID_CLAIM_KINDS:
            raise ModelOutputContractError(f"Unsupported extracted claim kind: {kind!r}; claim remains unresolved")
        claims.append(ExtractedClaim(text=text, kind=kind))
    return claims


def _parse_fact_check_json(
    raw: str,
    *,
    require_extracted_claims: bool = False,
) -> tuple[bool, list[str], list[ExtractedClaim]]:
    try:
        parsed = loads_model_json(raw, expected="object")
    except ModelJSONIntegrityError as exc:
        raise ModelJSONIntegrityError(f"Fact-checker returned invalid JSON ({model_response_diagnostic(raw)})") from exc
    except ValueError as exc:
        raise ValueError(f"Fact-checker returned invalid JSON ({model_response_diagnostic(raw)})") from exc
    if not isinstance(parsed, dict):
        raise ModelOutputContractError("Fact-checker response must be a JSON object")
    if not isinstance(parsed.get("passed"), bool):
        raise ModelOutputContractError("Fact-checker response must include boolean passed")
    allowed = {"passed", "failures", "extracted_claims"}
    if "failures" not in parsed or set(parsed) - allowed:
        raise ModelOutputContractError("Fact-checker response fields do not match the output contract")
    failures = parsed["failures"]
    if not isinstance(failures, list):
        raise ModelOutputContractError("Fact-checker failures must be a list")
    extracted_claims = _parse_extracted_claims(
        parsed.get("extracted_claims"),
        required=require_extracted_claims,
    )
    for failure in failures:
        if isinstance(failure, str) and failure.strip():
            continue
        if not isinstance(failure, dict) or set(failure) != {"claim", "category", "reason"} or not all(isinstance(failure[key], str) and failure[key].strip() for key in failure):
            raise ModelOutputContractError("Fact-checker failures require a nonempty reason and exact claim/category fields")
    if parsed["passed"] != (not failures):
        raise ModelOutputContractError("Fact-checker passed flag contradicts its failures")
    return (
        parsed["passed"],
        [_format_failure(item) for item in failures],
        extracted_claims,
    )


def prepare_request(
    tweet: str, bundle: StoryBundle, *, verification_date: date, retry_suffix: str = "",
) -> dict:
    """Pure request shared by synchronous and single-attempt check execution."""
    if type(verification_date) is not date:
        raise ValueError("invalid_fact_check_verification_date")
    user_prompt = FACT_CHECK_USER_PROMPT_TEMPLATE.format(
        tweet=tweet,
        bundle_json=json.dumps(model_bundle_view(bundle), sort_keys=True, default=_json_default, allow_nan=False),
    )
    if bundle.signal_kind == "coastal_observed_report":
        from src.editorial.coastal_copy import copy_location

        user_prompt += f"\n{COASTAL_CHECK_GUIDANCE}"
        if location := copy_location(bundle.where):
            user_prompt += f"Check that the copy clearly identifies the gauge location as {location}.\n"
    return dict(
        model=FACT_CHECKER_MODEL,
        contents=(
            f"{FACT_CHECK_SYSTEM_PROMPT}\n\n"
            f"VERIFICATION DATE (UTC): {verification_date.isoformat()}\n\n"
            f"{user_prompt}{retry_suffix}"
        ),
        config=dict(response_mime_type="application/json", response_json_schema=FACT_CHECK_OUTPUT_SCHEMA,
                    max_output_tokens=CHECK_OUTPUT_TOKENS),
    )


def interpret_response(
    tweet: str, raw: str, state: BotState, *, bundle: StoryBundle | None = None,
) -> FactCheckResult:
    """Apply the actual strict inventory and reuse checks, without a retry."""
    passed, failures, claims = _parse_fact_check_json(raw, require_extracted_claims=True)
    spans = material_span_failures(tweet, claims, bundle=bundle)
    reuse = _claim_reuse_failures(claims, state)
    kind = None
    if not passed or failures:
        kind = "model_verdict"
    elif spans:
        kind = "claim_inventory"
    elif reuse:
        kind = "claim_reuse"
    failures.extend(spans)
    failures.extend(reuse)
    if kind is None:
        return FactCheckResult(True, failures, raw, claims)
    return _FactRejection(False, failures, raw, claims, failure_kind=kind)


@dataclass
class _FactRejection(FactCheckResult):
    # Execution metadata stays out of the existing archive and check identity.
    failure_kind: str = field(kw_only=True, compare=False, repr=False)


def rejection_kind(result: FactCheckResult) -> str | None:
    """Fixed workflow diagnostic derived from an actual checker branch."""
    if not isinstance(result, _FactRejection):
        return None
    kind = result.failure_kind
    if type(kind) is str and kind in {
        "model_verdict", "claim_inventory", "claim_reuse", "output_contract", "invalid_json", "local_deterministic",
    }:
        return kind
    return None


def _call_gemini(
    tweet: str, bundle: StoryBundle, *, retry_suffix: str = "", verification_date: date | None = None,
) -> str:
    """One Gemini fact-check call. Network-level retries handled by
    call_with_retries; JSON-parse retries handled by the caller (fact_check)
    via the ``retry_suffix`` kwarg, which appends a contract-reinforcement
    message to the user prompt on the second attempt.
    """

    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for fact-checking")
    from google import genai
    from google.genai import types as genai_types

    # NB: google-genai HttpOptions.timeout is MILLISECONDS, not seconds.
    # (Confirmed against googleapis/python-genai/google/genai/types.py 2026-05-08.)
    # Prior value of `timeout=90` meant 90ms — every fact-check call failed
    # with ReadTimeout in <300ms total across 3 retry attempts, silently
    # killing every draft from 2026-05-03 onward (4-day production outage).
    # 90000 = 90 seconds, the original intent.
    client = genai.Client(api_key=api_key, http_options=genai_types.HttpOptions(timeout=90000, **google_trial_options()))
    if verification_date is None:
        verification_date = datetime.now(UTC).date()
    request = prepare_request(tweet, bundle, verification_date=verification_date, retry_suffix=retry_suffix)
    response = call_with_retries(
        "gemini fact-check",
        lambda: provider_call("fact_check", "google", dict(
            model=request["model"], contents=request["contents"],
            config=genai_types.GenerateContentConfig(**request["config"]),
        ), client.models.generate_content),
    )
    from src.two_bot.usage_ledger import record_response
    record_response("fact_check", response, FACT_CHECKER_MODEL, "google")
    return completed_google_text(response)


def _claim_reuse_failures(claims: list[ExtractedClaim], state: BotState) -> list[str]:
    reuse_failures: list[str] = []
    for claim in claims:
        if claim.kind == "era_anchor" and memory.is_reuse(state, claim.text, "era_anchor"):
            reuse_failures.append(f"reuse: era anchor '{claim.text}' already used")
        if claim.kind == "peer_comparison" and memory.is_reuse(state, claim.text, "peer_comparison"):
            reuse_failures.append(f"reuse: peer comparison '{claim.text}' already used")
    return reuse_failures


def local_rejection(
    tweet: str,
    extracted: list[ExtractedClaim],
    bundle: StoryBundle,
    state: BotState,
) -> FactCheckResult | None:
    """Return an existing deterministic rejection, or None if models are needed.

    None is not a factual pass or completed check. The full fact checker always
    repeats this cheap boundary; callers cannot supply a cached local approval.
    """

    failures: list[str] = [f"{code}: {field}: {message}" for code, field, message in bundle_schema_issues(bundle)]
    if not failures:
        from src.data.temperature_evidence import temperature_claim_failures
        failures.extend(scientific_claim_failures(tweet, bundle))
        if isinstance(tweet, str):
            failures.extend(temperature_claim_failures(tweet, bundle))
            from src.data.nino12_monthly_contract import COPY_HOLD, expected_copy, is_nino12

            if is_nino12(bundle) and expected_copy(bundle) != tweet:
                failures.append(COPY_HOLD)
            if bundle.signal_kind == "nws_lox_daily_rainfall_record":
                from src.data.nws_daily_climate import copy_hold

                if daily_hold := copy_hold(tweet, bundle):
                    failures.append(daily_hold)
            if bundle.signal_kind == "c3s_daily_archive_record":
                from src.data import c3s_daily_record

                try:
                    if c3s_hold := c3s_daily_record.copy_hold(tweet, bundle, now=datetime.now(UTC)):
                        failures.append(c3s_hold)
                except c3s_daily_record.ReportHeld as exc:
                    failures.append(str(exc))
            if bundle.signal_kind == "hko_autumn_temperature_record":
                from src.commands.hko_autumn_generation import copy_hold as hko_copy_hold

                if hko_hold := hko_copy_hold(tweet, bundle):
                    failures.append(hko_hold)
            if bundle.signal_kind == "hko_daily_minimum_record":
                from src.commands.hko_daily_generation import copy_hold as hko_daily_copy_hold

                if hko_daily_hold := hko_daily_copy_hold(tweet, bundle):
                    failures.append(hko_daily_hold)
            if bundle.signal_kind == "hko_daily_warm_low":
                from src.commands.hko_comparison_generation import copy_hold as hko_comparison_copy_hold

                if comparison_hold := hko_comparison_copy_hold(tweet, bundle):
                    failures.append(comparison_hold)
            if bundle.signal_kind == "hko_observed_december_thunder":
                from src.commands.hko_thunder_generation import copy_hold as thunder_copy_hold

                if thunder_hold := thunder_copy_hold(tweet, bundle):
                    failures.append(thunder_hold)
            if bundle.signal_kind == "fews_observed_seasonal_rainfall_record":
                from src.commands.fews_seasonal_generation import copy_hold as fews_copy_hold

                if fews_hold := fews_copy_hold(tweet, bundle):
                    failures.append(fews_hold)
            from src.data.rainfall_supply import rainfall_claim_failures
            from src.two_bot.intern.nwps_forecast import forecast_text_hold, is_nwps_forecast
            failures.extend(rainfall_claim_failures(tweet, bundle))
            if is_nwps_forecast(bundle) and (hold := forecast_text_hold(tweet)):
                failures.append(hold)
    if not isinstance(tweet, str) or not tweet.strip() or len(tweet) > 280:
        failures.append("invalid_tweet: fact checking requires nonempty tweet text within 280 characters")
    elif isinstance(tweet, str):
        try:
            tweet.encode("utf-8")
        except UnicodeError:
            failures.append("invalid_tweet: malformed Unicode")
    if not isinstance(extracted, list) or any(not isinstance(claim, ExtractedClaim) or not isinstance(claim.kind, str) or claim.kind not in CLAIM_KINDS or not isinstance(claim.text, str) or not claim.text.strip() for claim in extracted):
        return _FactRejection(
            passed=False, failures=[*failures, "invalid_claim_inventory: supplied claims must have nonempty text and a supported kind"],
            raw_response=json.dumps(review_snapshot(extracted), allow_nan=False), extracted_claims=[],
            failure_kind="local_deterministic",
        )
    extracted = list(extracted)

    if isinstance(tweet, str) and memory.is_reuse(state, tweet, "tweet_text"):
        failures.append("reuse: tweet text duplicates shipped tweet")

    failures.extend(_claim_reuse_failures(extracted, state))

    if failures:
        return _FactRejection(
            passed=False,
            failures=failures,
            raw_response="(local deterministic checks)",
            extracted_claims=extracted,
            failure_kind="local_deterministic",
        )

    return None


def fact_check(
    tweet: str,
    extracted: list[ExtractedClaim],
    bundle: StoryBundle,
    state: BotState,
) -> FactCheckResult:
    """Run strict local reuse checks, then required model verification."""
    rejected = local_rejection(tweet, extracted, bundle, state)
    if rejected is not None:
        return rejected
    extracted = list(extracted)

    # JSON-parse retry loop. The Gemini fact-checker occasionally returns
    # empty / mid-truncated / non-JSON output (stochastic refusal class).
    # call_with_retries handles network-level errors INSIDE _call_gemini,
    # but the JSON parse happens AFTER that returns — so without this
    # outer retry a malformed response surfaces as pipeline_error. Mirror
    # the writer's pattern: retry once with an explicit contract reminder,
    # then return a structured fact_check FAIL instead of letting
    # ValueError bubble up. Fail-closed is the right disposition for a
    # gate — better to block a draft than ship an unchecked one.
    last_parse_error: str | None = None
    raw = ""
    verification_date = datetime.now(UTC).date()
    for parse_attempt in range(JSON_PARSE_RETRY_BUDGET + 1):
        retry_suffix = ""
        if parse_attempt > 0 and last_parse_error is not None:
            retry_suffix = (
                "\n\n[JSON-output retry: the previous attempt did not return "
                "valid JSON. Return ONLY the JSON object specified above — "
                "no prose before or after, no markdown fences, no chain-of-"
                "thought. Include every material claim as an exact tweet substring "
                "with a supported kind, even when every claim passes. Never "
                "replace extraction with an empty pass response.]"
            )
        raw = _call_gemini(tweet, bundle, retry_suffix=retry_suffix, verification_date=verification_date)
        try:
            # A prior extractor is context, not permission for this checker to
            # omit its inventory. Each completed factual check owns its claims.
            return interpret_response(tweet, raw, state, bundle=bundle)
        except (ModelJSONIntegrityError, ModelOutputContractError) as exc:
            return _FactRejection(
                passed=False, failures=[f"Fact-check output contract rejected: {exc}"],
                raw_response=raw, extracted_claims=extracted,
                failure_kind="output_contract",
            )
        except ValueError as exc:
            last_parse_error = str(exc)

    # Retry budget exhausted — fail-closed with a clear failures entry so
    # the suppression dashboard categorizes it as a fact_check stage kill
    # (not pipeline_error). The draft is blocked; the human-approval queue
    # never sees something the fact-checker couldn't read.
    return _FactRejection(
        passed=False,
        failures=[
            f"fact-checker returned invalid JSON across "
            f"{JSON_PARSE_RETRY_BUDGET + 1} attempts: {last_parse_error}"
        ],
        raw_response=raw,
        extracted_claims=extracted,
        failure_kind="invalid_json",
    )
