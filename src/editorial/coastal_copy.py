"""Bind coastal report copy to its retained gauge reading."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import re

from src.data import coastal_observed
from src.editorial.sample_date import matches_source_day
from src.two_bot.types import StoryBundle

# Names that need their retained geographic qualifier for a global reader.
# Values expand the roster's state labels without changing station identity.
_GAUGE_LOCATIONS = {
    "The Battery, NY": ("The Battery, New York", r"(?:the\s+)?Battery", r"(?:New York(?: City)?|NYC|NY)"),
    "Panama City, FL": ("Panama City, Florida", r"Panama\s+City", r"(?:Florida|FL)"),
}


def copy_location(where: str) -> str | None:
    location = _GAUGE_LOCATIONS.get(where)
    return location[0] if location else None


_CLOCK = re.compile(
    r"(?<![\d:])(?P<hour>[0-9]{1,2}):(?P<minute>[0-9]{2})"
    r"(?::(?P<second>[0-9]{2})(?:\.(?P<fraction>[0-9]+))?)?(?![\d:])"
    r"(?:\s*(?P<meridiem>[ap]\.?m\b\.?))?"
    r"(?:\s*(?P<utc>UTC)\b(?P<offset>\s*[+\-−]\s*[0-9]{1,2}(?::[0-9]{2})?)?)?",
    re.I,
)
_ADJACENT_ZONE = re.compile(
    r"^\s*(?:\(\s*)?(?:UTC|GMT|[ECMPAH][SD]T|AK[SD]T|ChST|SST)\b", re.I,
)
_LEVEL = re.compile(
    r"(?<![\w.,+\-−])(?P<amount>(?:[+\-−]\s*)?(?:[0-9][0-9.,]*|\.[0-9][0-9.,]*))"
    r"\s*[-‐‑]?\s*(?P<unit>m|metres?|meters?|ft|foot|feet|cm|centimetres?|centimeters?|"
    r"mm|millimetres?|millimeters?|inch(?:es)?|in(?=[.)\],;!?]|$|\s+(?:above|higher\s+than)\b))\b",
    re.I,
)
_APPROXIMATE = r"(?:about|around|roughly|approximately)"
_TIDE_COMPARISON = r"\b(?:above|higher than)\s+(?:the\s+)?(?:predicted tide|tide prediction|tide tables?)\b"
_AFTER_AMOUNT = re.compile(rf"^\s+(?:difference\s+)?{_TIDE_COMPARISON}", re.I)
_BEFORE_AMOUNT = re.compile(rf"{_TIDE_COMPARISON}\s+by\s+(?:{_APPROXIMATE}\s+)?$", re.I)
_ROUNDED_FEET = re.compile(rf"\b{_APPROXIMATE}\s+$", re.I)
_AMBIGUOUS_LEVEL_PREFIX = re.compile(
    r"(?:\d\s*(?:to\b|or\b|and\b|[\-‐‑–—−])|[<>≤≥±]|"
    r"\b(?:not|minus|negative|exactly|over|under|at least|at most|less than|more than|up to)\b)"
    rf"\s*(?:{_APPROXIMATE}\s+)?$", re.I,
)


def _sample_time_hold(text: str, valid_time: str) -> str | None:
    target = datetime.fromisoformat(valid_time)
    prose = re.sub(r"https?://\S+", "", text)
    clocks = list(_CLOCK.finditer(prose))
    # A second clock can claim the same wall time in another zone. There is
    # only one retained sample time, expressed as HH:MM UTC.
    if len(clocks) != 1:
        return "coastal_clock_label_conflict"
    clock, = clocks
    if (not clock["utc"] or clock["offset"] or clock["second"] or clock["meridiem"]
            or _ADJACENT_ZONE.match(prose[clock.end():])
            or (int(clock["hour"]), int(clock["minute"]), 0) != (target.hour, target.minute, target.second)):
        return "coastal_clock_label_conflict"
    # A number following a date and dash can be a clock or water level,
    # rather than the second day in a range.
    calendar_copy = _LEVEL.sub(" ", _CLOCK.sub(" ", prose))
    return None if matches_source_day(calendar_copy, target.date()) else "coastal_date_label_conflict"


def _amount_hold(text: str, current_facts: list[dict]) -> str | None:
    prose = re.sub(r"https?://\S+", "", text)
    levels = list(_LEVEL.finditer(prose))
    conflict = "coastal_residual_amount_conflict"
    if len(levels) != 1:
        return conflict
    level = levels[0]
    spelling = level["amount"]
    prefix, suffix = prose[:level.start()], prose[level.end():]
    if (not re.fullmatch(r"(?:[0-9]{1,4}(?:\.[0-9]{1,3})?|\.[0-9]{1,3})", spelling)
            or _AMBIGUOUS_LEVEL_PREFIX.search(prefix)
            or not (_AFTER_AMOUNT.match(suffix) or _BEFORE_AMOUNT.search(prefix))):
        return conflict
    amount = Decimal(spelling)
    precision = len(spelling.partition(".")[2])
    # Both callers already verified the unmodified bundle against its exact NOAA readings.
    facts = {fact["label"]: fact["value"] for fact in current_facts}
    unit = level["unit"].lower()
    if unit in {"ft", "foot", "feet"}:
        expected = Decimal(facts["difference_ft_rounded"])
        if precision != 0 or not _ROUNDED_FEET.search(prefix):
            return conflict
    elif unit in {"m", "metre", "metres", "meter", "meters"}:
        resolution = Decimal(1).scaleb(-precision)
        expected = Decimal(str(facts["difference_m"])).quantize(resolution, rounding=ROUND_HALF_UP)
    else:
        return conflict
    return None if amount == expected and amount > 0 else conflict


def _copy_hold(text: str, where: str, when: str, facts: list[dict]) -> str | None:
    if location := _GAUGE_LOCATIONS.get(where):
        _, gauge, region = location
        after_gauge = rf"{gauge}(?:\s+gauge)?(?:\s*,\s*|\s+(?:in\s+)?)"
        named_place = rf"\b(?:{after_gauge}{region}|{region}['’]s\s+{gauge})\b"
        prose = re.sub(r"https?://\S+", "", text)
        if len(re.findall(rf"\b{gauge}\b", prose, re.I)) != 1 or not re.search(named_place, prose, re.I):
            return "coastal_gauge_location_unclear"
        if where == "Panama City, FL" and re.search(rf"\b{after_gauge}Panama\b", prose, re.I):
            return "coastal_gauge_location_unclear"
    return _sample_time_hold(text, when) or _amount_hold(text, facts)


def claim_failures(text: str, bundle: StoryBundle) -> list[str]:
    failures = coastal_observed.claim_failures(text, bundle)
    if failures or bundle.signal_kind != coastal_observed.KIND:
        return failures
    hold = _copy_hold(text, bundle.where, bundle.when, bundle.current_facts)
    return [hold] if hold else []


def current_draft_hold(draft, *, live=False, now=None):
    # Retain the source and existing claim checks in the pinned coastal adapter.
    # Inspect the exact candidate copy before starting its live source reread.
    hold = coastal_observed.current_draft_hold(draft, now=now)
    if hold or draft.get("type") != coastal_observed.KIND:
        return hold
    bundle = draft["review_context"]["two_bot"]["bundle"]
    return (_copy_hold(draft["text"], bundle["where"], bundle["when"], bundle["current_facts"])
            or (coastal_observed.current_bundle_hold(bundle, live=True, now=now) if live else None))
