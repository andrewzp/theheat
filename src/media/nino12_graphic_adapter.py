"""Monthly NOAA record bars from the same source and text as the draft."""

from copy import deepcopy
from decimal import Decimal

from src.commands.schema import utc_datetime
from src.data.nino12_monthly_contract import (
    BASELINE, KIND, LINEAGE_PREFIX, PRODUCT, _last_complete_month, expected_copy, fahrenheit_departure,
)
from src.editorial.revisions import fingerprint, review_is_current, text_hash
from src.two_bot.types import StoryBundle

TEMPLATE = "nino12_monthly_comparator"
MEDIA_KIND = "gist_nino12_monthly_record_v1"
TEMPLATE_VERSION = "nino12-monthly-bars-1"
ADAPTER_VERSION = "nino12-monthly-evidence-1"
TITLE = "Pacific warmth above normal"
SCOPE = "Niño 1+2 regional sea-surface temperature departures from the 1991–2020 normal."
SOURCE_LABEL = "NOAA CPC · monthly OISST v2.1"


def graphic_spec(bundle: dict, *, expected_bundle_sha256: str, synthetic: bool) -> dict:
    if type(synthetic) is not bool or fingerprint(bundle) != expected_bundle_sha256:
        raise ValueError("NOAA graphic bundle binding changed")
    view = StoryBundle(**deepcopy(bundle))
    if expected_copy(view) is None:
        raise ValueError("NOAA graphic requires a qualified monthly departure")
    history = view.historical_context
    source = view.raw_signal_dump["evidence"]
    evidence = {"schema_version": 1, "event_id": view.event_id, "synthetic": synthetic, "scope": SCOPE,
                "current_month": view.when[:7], "current_departure_c": view.headline_metric["value"],
                "previous_month": history["previous_month"], "previous_departure_c": history["previous_departure_c"],
                "first_month": history["series_first_month"], "captured_at": source["captured_at"],
                "input_binding": {"adapter_version": ADAPTER_VERSION, "bundles": [{
                    "bundle": deepcopy(bundle), "bundle_sha256": expected_bundle_sha256}]}}
    return {"template": TEMPLATE, "evidence": evidence, "expected_evidence_sha256": fingerprint(evidence)}


def alt_text(evidence) -> str:
    prefix = "Synthetic demonstration. " if evidence["synthetic"] else ""
    current = Decimal(str(evidence["current_departure_c"]))
    return (f"{prefix}Sea surface temperature off Peru and Ecuador, NOAA Niño 1+2. "
            f"{evidence['current_month']} was {current:+.2f}°C ({fahrenheit_departure(current):+.1f}°F) "
            f"from the {BASELINE} normal. "
            f"The previous largest monthly departure was {evidence['previous_departure_c']:+.2f}°C "
            f"in {evidence['previous_month']}. Series starts {evidence['first_month']}. {SOURCE_LABEL}.")


def claims(draft: dict, bundle: dict) -> bool:
    raw = bundle.get("raw_signal_dump")
    source = raw.get("evidence") if isinstance(raw, dict) else None
    return (draft.get("type") == KIND or bundle.get("signal_kind") == KIND
            or str(draft.get("event_id", "")).startswith(LINEAGE_PREFIX)
            or isinstance(source, dict) and source.get("source_product") == PRODUCT)


def spec_for_saved_nomination(draft: dict, *, synthetic: bool,
                              policy_source_sha256: str, editorial_policy: dict | None = None) -> dict:
    """Display the exact saved direct nomination under the existing preview lock."""
    two_bot = draft["review_context"]["two_bot"]
    bundle = two_bot["bundle"]
    if not caption_matches(draft, bundle):
        raise ValueError("NOAA saved nomination and exact copy are required")
    bundle_sha = fingerprint(bundle)
    text_sha = text_hash(draft["text"])
    # Attaching clears model review on the next draft revision. Its retained
    # predecessor can still establish the checked source and unchanged caption.
    stable = {key: draft.get(key) for key in ("event_id", "type", "tweet_date", "hot10_rows")}
    if not any(_same_checked_copy({**row, **stable}, bundle_sha, text_sha, policy_source_sha256, editorial_policy)
               for row in [draft, *draft.get("revision_history", [])] if isinstance(row, dict)):
        raise ValueError("NOAA nomination needs a valid model review for the exact copy and source")
    return graphic_spec(bundle, expected_bundle_sha256=bundle_sha, synthetic=synthetic)


def caption_matches(draft: dict, bundle: dict) -> bool:
    source = bundle["raw_signal_dump"]["evidence"]
    view = StoryBundle(**bundle)
    copy = expected_copy(view)
    return (draft.get("type") == KIND and draft.get("event_id") == view.event_id
            and source["report_sha256"] is None and copy is not None and draft.get("text") == copy)


def _same_checked_copy(row: dict, bundle_sha: str, text_sha: str,
                       policy_source_sha256: str, editorial_policy: dict | None) -> bool:
    try:
        saved, binding = row["review_context"]["two_bot"], row["review_binding"]
        reviewed_policy = binding["editorial_policy"]
        return (binding["kind"] == "model" and "media_attachment" not in row
                and reviewed_policy["source_sha256"] == policy_source_sha256
                and reviewed_policy["flags"]["observed_weather_only"] is True
                and (editorial_policy is None or reviewed_policy == editorial_policy)
                and saved["reviewed_policy_sha256"] == binding["policy_sha256"]
                and saved["reviewed_bundle_sha256"] == bundle_sha and saved["reviewed_text_sha256"] == text_sha
                and fingerprint(saved["bundle"]) == bundle_sha and text_hash(row["text"]) == text_sha
                and review_is_current(row, policy=reviewed_policy))
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def direct_graphic_spec(bundle: dict, *, synthetic: bool = False) -> dict:
    if bundle["raw_signal_dump"]["evidence"]["report_sha256"] is not None:
        raise ValueError("NOAA post images require a direct report nomination")
    return graphic_spec(bundle, expected_bundle_sha256=fingerprint(bundle), synthetic=synthetic)


def currentness(bundle: dict, now):
    try:
        spec = direct_graphic_spec(bundle)["evidence"]
        captured = utc_datetime(spec["captured_at"])
        if captured > now:
            return "media_source_future", "the saved NOAA table is dated in the future"
        if _last_complete_month(now.date()).strftime("%Y-%m") != spec["current_month"]:
            return "media_source_stale", "the NOAA report is past its completed-month review window"
    except (AttributeError, KeyError, TypeError, ValueError):
        return "media_source_unqualified", "the saved NOAA table comparison is not qualified"
    return None


def source_context(evidence: dict) -> dict:
    source = evidence["input_binding"]["bundles"][0]["bundle"]["raw_signal_dump"]["evidence"]
    return {"kind": TEMPLATE, "table_sha256": source["table_sha256"],
            **{key: evidence[key] for key in ("current_month", "current_departure_c", "previous_month",
                                             "previous_departure_c", "first_month", "captured_at")}}
