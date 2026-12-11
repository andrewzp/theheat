"""Project the same qualified ERA5 streak used by the ordinary draft into bars."""
from datetime import date

from src.data import c3s_daily_record as daily
from src.editorial.revisions import fingerprint

TEMPLATE = "c3s_daily_record_bars"
TEMPLATE_VERSION = "c3s-daily-record-bars-2"
ADAPTER_VERSION = "c3s-daily-record-gist-2"
DERIVATION = "c3s_daily_record_delivery_v2"
PRIOR_TEMPLATE_VERSION = "c3s-daily-record-bars-1"
PRIOR_ADAPTER_VERSION = "c3s-daily-record-gist-1"
PRIOR_DERIVATION = "c3s_daily_record_delivery_v1"
PRIOR_PROFILE = "a383da24"
SOURCE = daily.PUBLISHER
TITLE = "A record global heat streak"
SCOPE = "Finalized global ERA5 daily estimates, compared with the 1850–1900 average."
ATTRIBUTION = ("TheHeat calculated both streaks using the Climate Pulse daily CSV from "
               "Copernicus C3S / ECMWF. Data licensed CC BY 4.0, https://creativecommons.org/licenses/by/4.0/")


def graphic_spec(bundle, *, synthetic=False):
    finding = daily.validate_bundle(bundle, now=daily._time(bundle["raw_signal_dump"]["finding"]["retrieved_at"]))
    evidence = {"synthetic": synthetic, "scope": SCOPE, "finding": finding,
                "days": bundle["headline_metric"]["value"],
                "previous_days": (date.fromisoformat(finding["previous_last_day"])
                                  - date.fromisoformat(finding["previous_first_day"])).days + 1}
    return {"template": TEMPLATE, "evidence": evidence, "expected_evidence_sha256": fingerprint(evidence)}


def source_context(evidence):
    return {"kind": TEMPLATE, "finding": evidence["finding"]}


def _period(start, end):
    from src.data.c3s_monthly import MONTHS

    first, last = date.fromisoformat(start), date.fromisoformat(end)
    name = f"{MONTHS[first.month][:3]} {first.day}"
    close = f"{MONTHS[last.month][:3]} {last.day}"
    if first.year != last.year:
        return f"{name}, {first.year} to {close}, {last.year}"
    if first.month == last.month:
        return f"{name}–{last.day}, {last.year}"
    return f"{name} to {close}, {last.year}"


def period(evidence, previous=False):
    finding = evidence["finding"]
    if previous:
        return _period(finding["previous_first_day"], finding["previous_last_day"])
    return _period(finding["first_day"], finding["last_day"])


def description(evidence, *, prior=False):
    previous_days = evidence["previous_days"]
    unit = "day" if previous_days == 1 else "days"
    return ("Zero-based bar chart: consecutive days when global surface air temperature was more than 2°C "
            "above the 1850–1900 average. "
            f"New longest streak: {evidence['days']} days, {period(evidence)}. "
            f"Previous longest: {previous_days} {unit}, {period(evidence, previous=True)}. "
            "Finalized ERA5 daily estimates since 1940. "
            + ("Source: Copernicus C3S / ECMWF." if prior else ATTRIBUTION))


def currentness(bundle, now):
    try:
        daily.validate_bundle(bundle, now=now)
    except daily.ReportHeld:
        return ("media_source_unqualified", "the saved Copernicus daily archive is invalid or outside its review window")
    return None
