"""A new historical milestone can qualify after the initial flood rise."""

from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
import json

import pytest

from src.data import asuncion_river as river
from src.editorial import asuncion_river_story as story
from src.media import asuncion_river_card
from tests.test_asuncion_river import descriptor, payload


RECORD_DAY = date(2026, 12, 22)
RECORD_CLOCK = datetime(2026, 12, 22, 18, tzinfo=UTC)


def milestone_payload():
    data = payload(latest=RECORD_DAY)
    days = (RECORD_DAY - date(2026, 1, 1)).days + 1
    heights = [5.5] * (days - 5) + [7.7, 8.07, 8.26, 8.50, 8.68]
    start = (date(2026, 1, 1) - date(1970, 1, 1)).days
    data["series_data"] = [[(start + index) * river.DAILY_LABEL_MS, height]
                           for index, height in enumerate(heights)]
    return data


def parse_record(data, *, now=RECORD_CLOCK):
    return river.parse_stage(descriptor(), json.dumps(data).encode(), now=now)


def test_new_post_1983_high_qualifies_after_initial_flood_window():
    stage = parse_record(milestone_payload())
    bundle = story.build_bundle(stage)

    assert bundle.event_id.endswith("2026-12-19")
    assert story.validate_bundle(bundle).latest.metres == Decimal("8.68")
    text = story.body(stage)
    assert "highest since 1983" in text and "33 cm below" in text
    assert story.claims_hold(text, bundle) is None
    assert story.claims_hold(text.replace("33 cm", "34 cm"), bundle) is not None


@pytest.mark.parametrize("change", ["missing", "late_start", "earlier_higher", "equal_prior", "unfresh"])
def test_historical_update_requires_complete_and_strictly_new_series(change):
    data = milestone_payload()
    now = RECORD_CLOCK
    if change == "missing":
        data["series_data"][90][1] = None
    elif change == "late_start":
        data["series_data"].pop(0)
    elif change in {"earlier_higher", "equal_prior"}:
        data["series_data"][90][1] = 8.75 if change == "earlier_higher" else 8.68
    else:
        timestamp = data["series_data"][-1][0]
        for offset, height in enumerate([8.72, 8.75, 8.79], start=1):
            data["series_data"].append([timestamp + offset * river.DAILY_LABEL_MS, height])
        now += timedelta(days=3)

    stage = parse_record(data, now=now)
    with pytest.raises(river.AsuncionSourceHeld, match="asuncion_new_disaster_stage_required"):
        story.build_bundle(stage)


def test_milestone_copy_stays_bound_to_the_history_and_one_flood_episode():
    stage = parse_record(milestone_payload())
    bundle = story.build_bundle(stage)
    original = bundle.to_dict()
    for key, replacement in (("archive_sha256", "f" * 64), ("previous_max", ["2026-12-21", "8.7"]),
                             ("first_higher", ["2026-12-21", "8.5"])):
        changed = deepcopy(original)
        changed["raw_signal_dump"]["evidence"]["historical_milestone"][key] = replacement
        with pytest.raises(river.AsuncionSourceHeld):
            story.validate_bundle(changed)
    assert story.nomination_hold(bundle, [{"event_id": bundle.event_id, "status": "posted"}]) == (
        "asuncion_episode_already_retained"
    )


def test_historical_milestone_from_an_older_episode_cannot_hide_a_new_crossing():
    data = milestone_payload()
    for point, metres in zip(data["series_data"][-3:], [8.60, 7.98, 8.68], strict=True):
        point[1] = metres

    stage = parse_record(data)
    bundle = story.build_bundle(stage)
    assert stage.historical_milestone is None
    assert bundle.event_id.endswith("2026-12-22")
    assert "disaster threshold" in story.body(stage)


def higher_milestone_payload():
    data = milestone_payload()
    for height in (8.82, 8.94, 9.01, 9.09, 9.17, 9.23):
        data["series_data"].append([data["series_data"][-1][0] + river.DAILY_LABEL_MS, height])
    return data


def test_new_1983_exceedance_qualifies_after_the_earlier_milestone_ages_out():
    now = RECORD_CLOCK + timedelta(days=6)
    stage = parse_record(higher_milestone_payload(), now=now)
    bundle = story.build_bundle(stage)
    assert bundle.event_id == story.build_bundle(parse_record(milestone_payload())).event_id
    assert story.validate_bundle(bundle) == stage
    assert stage.historical_milestone.first_higher.day == date(2026, 12, 26)
    assert "22 cm above the city’s 1983 flood mark" in story.body(stage)
    assert story.nomination_hold(bundle, [{"event_id": bundle.event_id, "status": "posted"}]) == (
        "asuncion_episode_already_retained"
    )
    _, alt = asuncion_river_card.render(bundle.to_dict())
    assert "22 cm above" in alt
    damaged = bundle.to_dict()
    damaged["raw_signal_dump"]["evidence"]["historical_milestone"]["first_higher"] = ["2026-12-27", "9.17"]
    with pytest.raises(river.AsuncionSourceHeld, match="asuncion_historical_milestone_invalid"):
        story.validate_bundle(damaged)


def test_fallback_flag_cannot_override_a_first_crossing_of_both_marks():
    data = milestone_payload()
    data["series_data"][-1][1] = 9.23
    stage = parse_record(data)
    bundle = story.build_bundle(stage).to_dict()
    evidence = bundle["raw_signal_dump"]["evidence"]["historical_milestone"]
    assert "historical_peak_crossing" not in evidence
    evidence["historical_peak_crossing"] = True
    with pytest.raises(river.AsuncionSourceHeld, match="asuncion_historical_milestone_invalid"):
        story.validate_bundle(bundle)


@pytest.mark.parametrize("change", ["older_exceedance", "held_series", "aged_out", "only_matching"])
def test_1983_exceedance_does_not_create_a_second_chance_for_old_or_incomplete_evidence(change):
    data = higher_milestone_payload()
    now = RECORD_CLOCK + timedelta(days=6)
    if change == "older_exceedance":
        data["series_data"][90][1] = 9.02
    elif change == "held_series":
        data["series_data"][90][1] = None
    elif change == "aged_out":
        data["series_data"].append([data["series_data"][-1][0] + river.DAILY_LABEL_MS, 9.24])
        now += timedelta(days=1)
    else:
        del data["series_data"][-3:]
        now -= timedelta(days=3)
    stage = parse_record(data, now=now)
    with pytest.raises(river.AsuncionSourceHeld, match="asuncion_new_disaster_stage_required"):
        story.build_bundle(stage)
