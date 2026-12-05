"""Deterministic comparison of a saved NOAA gauge reading and its same-time tide."""
from __future__ import annotations

import math
import re
from decimal import Decimal

from src.data import coastal_observed
from src.editorial.revisions import fingerprint

TEMPLATE = "coastal_gauge_comparison"
TEMPLATE_VERSION = "p31-coastal-pair-1"
ADAPTER_VERSION = "p31-noaa-coops-pair-1"
TITLE = "Water level vs predicted tide"
SOURCE = "NOAA Tides & Currents"
SCOPE = "One NOAA gauge and its tide prediction at the same UTC instant."
_AMOUNT = re.compile(
    r"(?<![\w.,])(?P<amount>(?:[+\-−]\s*)?(?:[0-9][0-9.,]*|\.[0-9][0-9.,]*))"
    r"\s*[-‐‑]?\s*(?P<unit>m|metres?|meters?|ft|foot|feet|cm|centimetres?|centimeters?|"
    r"mm|millimetres?|millimeters?|inch(?:es)?|in(?=[.)\],;!?]|$|\s+above\b))\b",
    re.I,
)
_SUPPORTED_SPELLING = re.compile(r"[0-9]{1,4}(?:\.[0-9]{1,3})?")
_ABOUT = re.compile(r"\babout\s+$", re.I)
_ABOVE = re.compile(r"^\s+above\s+(?:the\s+)?predicted\s+tide\b", re.I)
_CONTRADICTORY_PREFIX = re.compile(
    r"(?:[+\-−–—<>≤≥~±]|\b(?:not|minus|negative|under|over|less than|more than|up to|at least|at most)"
    r"|[0-9]\s+(?:to|or|and))\s*(?:about\s+)?$",
    re.I,
)


def graphic_spec(bundle, *, synthetic=False):
    saved = bundle["raw_signal_dump"]["evidence"]
    # Reconstruct the retained source for inspection at its own capture time.
    # Attachment and sending independently apply the live six-hour window.
    source = coastal_observed.validate_bundle(bundle, now=coastal_observed._time(saved["retrieved_at"]))
    observed, predicted, difference = (
        source["observed_m"], source["predicted_tide_m"], bundle["headline_metric"]["value"]
    )
    shown_observed, shown_predicted, shown_difference = (
        Decimal(f"{amount:.3f}") for amount in (observed, predicted, difference)
    )
    if shown_observed - shown_predicted != shown_difference:
        raise ValueError("The displayed gauge and tide would disagree with the displayed difference.")
    context = {
        "kind": TEMPLATE,
        "station": bundle["where"],
        "station_id": source["station_id"],
        "observed_at": source["valid_time"],
        "retrieved_at": source["retrieved_at"],
        "observed_m": observed,
        "predicted_m": predicted,
        "difference_m": difference,
        "quality": source["quality_status"],
    }
    return {"template": TEMPLATE, "expected_evidence_sha256": fingerprint(context),
            "evidence": {"context": context, "scope": SCOPE, "synthetic": synthetic}}


def text_matches(text, difference_m):
    if not isinstance(text, str) or not math.isfinite(difference_m) or difference_m <= 0:
        return False
    prose = re.sub(r"https?://\S+", "", text)
    amounts = list(_AMOUNT.finditer(prose))
    if len(amounts) != 1:
        return False
    amount = amounts[0]
    spelling, unit = amount["amount"], amount["unit"].lower()
    prefix = prose[:amount.start()]
    if (not _SUPPORTED_SPELLING.fullmatch(spelling) or not _ABOVE.match(prose[amount.end():])
            or _CONTRADICTORY_PREFIX.search(prefix)):
        return False
    places = len(spelling.partition(".")[2])
    actual = int(spelling.replace(".", ""))
    if actual <= 0:
        return False
    if unit in ("ft", "foot", "feet"):
        return bool(_ABOUT.search(prefix) and places == 0 and actual == math.floor(difference_m * 3.28084 + 0.5))
    if unit not in ("m", "metre", "metres", "meter", "meters"):
        return False
    # The canonical residual is already rounded to the nearest millimetre.
    millimetres = round(difference_m * 1000)
    return actual == (millimetres * 10 ** places + 500) // 1000


def delivery_text(evidence):
    row = evidence["context"]
    clock = coastal_observed._time(row["observed_at"]).strftime("%Y-%m-%d %H:%M UTC")
    return (
        ("Synthetic demonstration. " if evidence["synthetic"] else "")
        + f"{row['station']}, {clock}. {SOURCE} gauge ({row['quality']}) "
        + f"{row['observed_m']:.3f} m and same-time predicted tide {row['predicted_m']:.3f} m, "
        + f"both relative to mean lower low water. The gauge read {row['difference_m']:.3f} m above prediction. "
        + "Bars share one scale and start at zero."
    )


def full_description(evidence):
    row = evidence["context"]
    return delivery_text(evidence) + f" NOAA station {row['station_id']}; source captured {row['retrieved_at']}."


def draw_pair(canvas, evidence):
    row = evidence["context"]
    ink, muted = "#f4f4f5", "#b6bdcb"
    canvas.wrapped(64, 110, row["station"], size=56, fill=ink, lines=2, pitch=72)
    canvas.text((64, 290), f"{row['difference_m']:.3f} m above predicted tide", size=46, fill="#ffb38a")
    stamp = coastal_observed._time(row["observed_at"]).strftime("%Y-%m-%d %H:%M UTC")
    canvas.text((64, 355), stamp, size=42, fill=muted)
    observed, predicted = row["observed_m"], row["predicted_m"]
    low, high = min(0, observed, predicted), max(0, observed, predicted)

    def x(value):
        return round(64 + 1072 * (value - low) / (high - low))

    zero = x(0)
    canvas.draw.line((zero, 510, zero, 876), fill=muted, width=3)
    for y, label, amount, color in (
        (490, f"Gauge ({row['quality']})", observed, "#ffb38a"),
        (710, "Predicted tide", predicted, "#72b8e7"),
    ):
        canvas.text((64, y), label, size=42, fill=ink)
        canvas.text((1136, y), f"{amount:.3f} m", size=42, fill=ink, anchor="rs")
        if amount:
            canvas.draw.rectangle((min(zero, x(amount)), y + 32, max(zero, x(amount)), y + 105), fill=color)
    anchor = "ls" if zero < 170 else "rs" if zero > 1030 else "ms"
    canvas.text((zero, 934), "0 m", size=42, fill=muted, anchor=anchor)
    canvas.text((64, 1053), "Levels relative to mean lower low water", size=42, fill=muted)
    canvas.text((64, 1122), "NOAA Tides & Currents", size=42, fill=ink)
    if evidence["synthetic"]:
        canvas.text((64, 1332), "SYNTHETIC DATA", size=42, fill="#ffb38a")
