"""Compatibility limited to inspection of an already confirmed image."""
from __future__ import annotations

from copy import deepcopy
from importlib.resources import files
import json
from pathlib import Path

from src.editorial.revisions import fingerprint

_PROFILE_NAME = "delivered-renderer-profiles.json"
_CANVAS_PATH = "src/media/gist_hazard_media.py"
_PUBLISHED = frozenset({"gist_published_chart_v1", "gist_published_radar_v1"})


def _profiles():
    resource = files(__package__).joinpath(_PROFILE_NAME)
    if isinstance(resource, Path) and not resource.is_file():
        resource = Path(__file__).resolve().parents[2] / "dashboard" / "lib" / _PROFILE_NAME
    with resource.open("rb") as reader:
        return json.load(reader)


def matches_delivered_descriptor(saved, rebuilt, *, required_profile=None):
    """Compare *all* the rebuilt evidence, pixels and text against the exact recipe.

    The caller already selected a receipt-bound revision and rebuilt locally.
    Only named older file pins may differ. Never adapt a descriptor presented
    for review, attachment, approval or sending.
    """
    identity = fingerprint(saved)
    if required_profile is None and identity == fingerprint(rebuilt):
        return True
    kind = rebuilt["kind"]
    if kind == "gist_temperature_comparator_v1":
        return False  # The three shared files are not in this profile.
    profiles = _profiles()
    current = profiles["current"]
    for profile in profiles["profiles"]:
        if kind not in profile["kinds"] or (required_profile is not None and profile["commit"] != required_profile):
            continue
        if kind == "gist_c3s_daily_record_v1" and required_profile is None and profile["commit"] == "a383da24":
            continue  # The first C3S renderer has a different image and description.
        expected = deepcopy(rebuilt)
        allow = profile["files"]
        if kind == "gist_nwps_forecast_v1":
            binding = expected["binding"]
            if binding["canvas_sha256"] != current[_CANVAS_PATH]:
                continue
            binding["canvas_sha256"] = allow[_CANVAS_PATH]
        else:
            pins = expected["converter" if kind in _PUBLISHED else "renderer"]["files"]
            changes = pins.keys() & allow.keys()
            if not changes or any(pins[path] != current[path] for path in changes):
                continue
            pins.update({path: allow[path] for path in changes})
        if identity == fingerprint(expected):
            return True
    return False
