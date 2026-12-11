"""Check calendar labels for one UTC source day in observed-weather copy."""

from datetime import date
import re

MONTH_ABBREVIATIONS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_FULL_MONTHS = ("January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December")
_COPY_MONTH_NUMBERS = {
    name.lower(): number for month_names in (MONTH_ABBREVIATIONS, _FULL_MONTHS)
    for number, name in enumerate(month_names, start=1)
}
_COPY_MONTH_NUMBERS["sept"] = 9
_COPY_MONTH = r"(?P<month>" + "|".join(_COPY_MONTH_NUMBERS) + r")\b\.?"
_COPY_DAY_NUMBER = r"[0-9]{1,2}(?:st|nd|rd|th)?"
_COPY_DAY = r"(?P<day>[0-9]{1,2})(?:st|nd|rd|th)?\b"
_COPY_YEAR = r"(?:,?\s+(?P<year>[0-9]{4})\b)?"
_COPY_SOURCE_DAYS = (
    re.compile(r"\b" + _COPY_DAY + r"\s+(?:of\s+)?" + _COPY_MONTH + _COPY_YEAR, re.I),
    re.compile(r"\b" + _COPY_MONTH + r"\s+" + _COPY_DAY + _COPY_YEAR, re.I),
)
_COPY_ISO_DAY = re.compile(r"\b([0-9]{4})-([0-9]{2})-([0-9]{2})(?![0-9])")
_COPY_DAY_CONNECTOR = r"(?:[-‐‑‒–—−]|\b(?:to|through|and|or)\b)"
_COPY_DAY_BEFORE = re.compile(r"\b" + _COPY_DAY_NUMBER + r"\s*" + _COPY_DAY_CONNECTOR + r"\s*$", re.I)
_COPY_DAY_AFTER = re.compile(
    r"^\s*" + _COPY_DAY_CONNECTOR + r"\s*" + _COPY_DAY_NUMBER
    + r"\b(?!\.[0-9]|[\s\-‐‑]*(?:(?:hours?|hrs?|h|mm|cm|metres?|meters?|inches|inch)\b|in\.))",
    re.I,
)
_COPY_WEEKDAY_NUMBERS = {name: index for index, name in enumerate(("mon", "tue", "wed", "thu", "fri", "sat", "sun"))}
_COPY_WEEKDAY = (r"\b(?:mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:rs(?:day)?)?|"
                 r"fri(?:day)?|sat(?:urday)?|sun(?:day)?)\b\.?")
_COPY_WEEKDAY_LIST = _COPY_WEEKDAY + rf"(?:\s*(?:[/‐‑‒–—−-]|\b(?:and|or|to|through)\b)\s*{_COPY_WEEKDAY})*"
_COPY_WEEKDAY_TOKEN = re.compile(_COPY_WEEKDAY, re.I)
_COPY_WEEKDAY_BEFORE = re.compile(_COPY_WEEKDAY_LIST + r"[\s,–—-]+(?:the\s+)?$", re.I)
_COPY_WEEKDAY_AFTER = re.compile(r"^\s*\(\s*" + _COPY_WEEKDAY_LIST + r"\s*\)", re.I)


def _weekday_labels_agree(prose: str, match: re.Match[str], day: date) -> bool:
    """Check weekday labels attached to this date rather than unrelated prose."""
    for label in (_COPY_WEEKDAY_BEFORE.search(prose[:match.start()]),
                  _COPY_WEEKDAY_AFTER.match(prose[match.end():])):
        if label and any(_COPY_WEEKDAY_NUMBERS[token.group()[:3].lower()] != day.weekday()
                         for token in _COPY_WEEKDAY_TOKEN.finditer(label.group())):
            return False
    return True


def matches_source_day(prose: str, day: date) -> bool:
    """Require at least one explicit source day, with agreement across mentions."""
    mentioned = False
    expected = day.year, day.month, day.day
    for match in _COPY_ISO_DAY.finditer(prose):
        if (tuple(map(int, match.groups())) != expected or _COPY_DAY_AFTER.search(prose[match.end():])
                or not _weekday_labels_agree(prose, match, day)):
            return False
        mentioned = True
    for pattern in _COPY_SOURCE_DAYS:
        for match in pattern.finditer(prose):
            month = _COPY_MONTH_NUMBERS[match["month"].lower()]
            year = int(match["year"]) if match["year"] is not None else day.year
            if (year, month, int(match["day"])) != expected:
                return False
            if (_COPY_DAY_BEFORE.search(prose[:match.start()])
                    or _COPY_DAY_AFTER.search(prose[match.end():])
                    or not _weekday_labels_agree(prose, match, day)):
                return False
            mentioned = True
    return mentioned
