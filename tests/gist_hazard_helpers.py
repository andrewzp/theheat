"""Invented hazard source bundles for Gist post images; never captured weather.

Values, places and times are fabricated. Each bundle is built by the production
source builders, so its retained receipts/windows are internally consistent.
"""
from copy import deepcopy
from datetime import UTC, datetime
import math
from pathlib import Path
import tempfile

from src.data.air_quality import _parse_single_location, detect_pm25_hazard
from src.media.temperature_graphic_adapter import story_bundle_snapshot
from src.two_bot.intern.air_quality import build_pm25_hazard_bundle
from tests.air_quality_fixtures import payload

PM25_TEXT = "Invented PM2.5 model forecast stays high through the local day at one grid point."
# A registered place identity: the existing sender gate refuses unregistered points.
# Its forecast values, times and grid are invented; this is not a weather claim.
SENDABLE_PM25 = dict(city="Kathmandu", country="Nepal", requested=(27.72, 85.32))


def pm25_bundle(values=None, *, day="2026-06-08", timezone="Asia/Kathmandu", offset=20700,
                requested_at=None, retrieved_at=None, city="Example City", country="Example Country",
                grid=(27.75, 85.25), requested=(27.7, 85.3)):
    data = payload(day=day, timezone=timezone, offset=offset, lat=grid[0], lon=grid[1])
    data["hourly"]["pm2_5"] = list(values) if values is not None else list(range(160, 184))
    obs = _parse_single_location(data, city, country, requested[0], requested[1], day,
                                 requested_at=requested_at or day + "T12:00:00Z",
                                 retrieved_at=retrieved_at or day + "T12:00:01Z")
    assert obs is not None, "invented forecast window must qualify"
    event = detect_pm25_hazard(obs)
    assert event is not None, "invented forecast must cross a PM2.5 tier"
    return story_bundle_snapshot(build_pm25_hazard_bundle(event))


def window(bundle):
    return bundle["raw_signal_dump"]["forecast_window"]


def with_bundle(draft, bundle):
    value = deepcopy(draft)
    value["review_context"]["two_bot"]["bundle"] = deepcopy(bundle)
    return value


# Per-family fixed clocks: one inside the image-path recency window, one after it.
# Hot10: captured 09:00Z; Bangkok (UTC+7), the earliest-ending ranked local day, ends 17:00Z.
HOT10_CAPTURE = datetime(2026, 10, 29, 9, 0, tzinfo=UTC)
CLOCKS = {"pm25": ("2026-06-08T13:00:00Z", "2026-06-08T18:15:00Z"),
          "c3s": ("2026-12-03T09:00:00Z", "2026-12-04T16:19:00Z"),
          "imerg": ("2026-11-16T12:10:00Z", "2026-11-18T00:00:00Z"),
          "coastal": ("2026-11-13T07:30:00Z", "2026-11-13T14:00:00Z"),
          "awc": ("2026-11-15T12:10:00Z", "2026-11-15T15:10:00Z"),
          "modis": ("2032-03-01T12:00:00Z", "2032-03-03T00:00:00Z"),
          "viirs": ("2032-03-01T12:00:00Z", "2032-03-03T00:00:00Z"),
          "hot10": ("2026-10-29T10:00:00Z", "2026-10-29T17:30:00Z")}
TYPES = {"pm25": "air_quality_hazard", "modis": "fire", "viirs": "fire", "hot10": "hot10",
         "c3s": "c3s_daily_archive_record",
         "imerg": "satellite_precipitation_report",
         "coastal": "coastal_observed_report",
         "awc": "observed_metar_contrast"}
TEXTS = {"pm25": PM25_TEXT, "modis": "Invented satellite heat detections near a saved source minute.",
         "imerg": ("NASA satellite estimates put water-equivalent precipitation in one 0.1° grid cell in Brazil "
                   "at 190.5 mm in 24 hours on 15 Nov UTC."),
         "coastal": ("The Battery, New York, read 2.1 m above the predicted tide at 07:24 UTC on 13 Nov, "
                     "NOAA’s preliminary reading shows."),
         "awc": "At 12:00 UTC Nov 15, North Test airport, Norway, recorded −20°C; South Test airport, Chile, 45°C—a 65°C gap.",
         "viirs": "Invented NOAA-20 VIIRS heat detections near a saved source minute.",
         "hot10": "Invented Hot 10 forecast: the sampled leader's daily high runs 9.2°C above its point normal."}
VIIRS_CATEGORIES = ("high", "nominal", "low", "high")
# Primary A deliberately not the maximum; four retained detections in source order.
MODIS_VALUES = (125.75, 500.1234, 750.25, 90.5)
MODIS_COORDINATES = [(35.25, -110.5), (38.5, -104.2), (31.9, -99.0), (44.4, -120.8)]
VARYING_PM25 = [round(160 + 30 * math.sin(i / 3.5) + i, 2) for i in range(24)]


# Long supported catalogue names, both signs and zero, two provider-local dates (captured 22:30Z).
HOT10_MIXED = (("Santiago de los Caballeros", "America/Santo_Domingo", 9.4), ("Lubumbashi", "Africa/Lubumbashi", 8.8),
               ("Mbuji-Mayi", "Africa/Lubumbashi", 7.1), ("Al Maḩallah al Kubrá", "Africa/Cairo", 4.4),
               ("Mazār-e Sharīf", "Asia/Kabul", 2.0), ("Hamhŭng", "Asia/Pyongyang", 0.0),
               ("Ra’s Bayrūt", "Asia/Beirut", -1.5), ("San Miguel de Tucumán", "America/Argentina/Tucuman", -3.2),
               ("Kisangani", "Africa/Lubumbashi", -6.7), ("Kinshasa", "Africa/Kinshasa", -8.0))
HOT10_MIXED_CAPTURE = datetime(2026, 10, 29, 22, 30, tzinfo=UTC)
# Kinshasa (UTC+1) ends its 2026-10-29 local day at 23:00Z; 22:45Z keeps every ranked day current.
HOT10_MIXED_CLOCK = "2026-10-29T22:45:00Z"


def hot10_bundle(cities=None, *, now=HOT10_CAPTURE, sampled=None):
    """A qualified bulletin from the real loaders, qualifier and bundle builder (invented values)."""
    from src.editorial import hot10_contract
    from src.two_bot.intern import build_hot10_bundle
    from tests import live_content_harness as h

    cities = h.CITIES if cities is None else cities
    with tempfile.TemporaryDirectory() as directory:
        _catalogue, normals, temps = h.qualified_inputs(Path(directory), now, cities)
    result = hot10_contract.qualify(temps, normals, sampled=sampled or len(cities), now=now)
    assert result["complete"], result["universe"]
    return build_hot10_bundle(result["rows"], changes=[], event_id=f"hot10_{now.date().isoformat()}",
                              universe=result["universe"]).to_dict()


def hot10_rows(bundle):
    """The production legacy compact rows saved beside every Hot10 draft."""
    from src.orchestrator.hot10 import _compact_hot10_rows
    return _compact_hot10_rows(bundle["raw_signal_dump"]["cities"])


def family_bundle(family):
    if family == "imerg":
        from src.data import rainfall_grid
        evidence = {"schema": rainfall_grid.SCHEMA, "source_url": rainfall_grid.SOURCE_URL, "source_product": "late",
                    "product_version": "V07C", "source_date": "2026-11-15",
                    "source_time_utc": "2026-11-15T00:00:00Z", "source_units": "mm/day",
                    "column": 1299, "row": 799, "mm_per_day": 190.5, "valid_half_hours": 48,
                    "source_file_sha256": "1" * 64, "geography_sha256": rainfall_grid.TABLE_SHA256}
        return rainfall_grid.build_bundle(evidence, now=datetime.fromisoformat(CLOCKS[family][0])).to_dict()
    if family == "coastal":
        from pytest import MonkeyPatch
        from src.data import coastal_observed
        from tests.test_coastal_observed_automatic import NOW, STATION, Transport
        with MonkeyPatch.context() as monkey:
            Transport().install(monkey.setattr)
            source = coastal_observed.fetch_point(STATION[0], "2026-11-13T07:24:00Z", now=NOW)
        return coastal_observed.build_bundle(source, now=NOW).to_dict()
    if family == "c3s":
        from src.data import c3s_daily_record as daily

        finding = daily.Finding(first_day="2026-11-27", last_day="2026-11-30",
                                previous_first_day="2026-11-22", previous_last_day="2026-11-23",
                                issued_at="2026-12-03T04:19:00+00:00", retrieved_at="2026-12-03T08:00:00+00:00",
                                response_sha256="a" * 64)
        return daily.build_bundle(finding).to_dict()
    if family == "awc":
        from pytest import MonkeyPatch
        from src.data import awc_observed
        from tests.test_awc_observed import NOW, install
        with MonkeyPatch.context() as monkey:
            install(monkey)
            return awc_observed.build_bundle(awc_observed.nominate(now=NOW), now=NOW).to_dict()
    if family == "hot10":
        return hot10_bundle()
    if family == "pm25":
        return pm25_bundle(VARYING_PM25, **SENDABLE_PM25)
    if family == "modis":
        return modis_bundle(MODIS_VALUES, coordinates=MODIS_COORDINATES)
    if family == "viirs":
        return viirs_bundle(MODIS_VALUES, categories=VIIRS_CATEGORIES, coordinates=MODIS_COORDINATES)
    raise ValueError(family)


def viirs_bundle(values=(500.1234, 125.75, 750.25), **options):
    from tests.viirs_graphic_helpers import viirs_bundle as build
    return story_bundle_snapshot(build(values, **options))


def modis_bundle(values=(500.1234, 125.75, 750.25), **options):
    from tests.fire_graphic_helpers import graphic_bundle
    return story_bundle_snapshot(graphic_bundle(values, **options))


def saved_state(family, *, runtime=None, bundle=None):
    """Two drafts sharing one invented retained source, plus an unrelated field."""
    from src.editorial import revisions

    bundle = family_bundle(family) if bundle is None else bundle
    if family == "c3s":
        from src.data import c3s_daily_record as daily

        text = daily.copy_options(bundle["raw_signal_dump"]["finding"])[0] + "\n" + daily.LINK
    else:
        text = TEXTS[family] + (" " + bundle["raw_signal_dump"]["evidence"]["source_url"] if family in {"awc", "imerg"} else "")
    drafts = []
    for suffix in ("", "-secondary"):
        draft = dict(id=f"invented-{family}{suffix}", event_id=bundle["event_id"], type=TYPES[family],
                     text=text,
                     status="pending", created_at=CLOCKS[family][0],
                     review_context=dict(two_bot=dict(bundle=deepcopy(bundle))))
        if family == "awc" and suffix:
            draft["text"] = "Second invented draft: " + draft["text"]
        if family == "hot10":
            draft["hot10_rows"] = hot10_rows(bundle)
        revisions.initialize_revision(draft)
        draft.update(content_revision=1, decision_revision=0)
        drafts.append(draft)
    return {"drafts": drafts, "publish_ledger": {}, "errors": [], "unrelated": {"preserve": True},
            "run_history": [runtime] if runtime else []}


# A Hot10 post delivered the previous local day; its image is inspected later from history.
HOT10_DELIVERED_CAPTURE = datetime(2026, 10, 28, 9, 0, tzinfo=UTC)
HOT10_DELIVERED_CLOCK = "2026-10-28T10:00:00Z"
HOT10_DELIVERED_TEXT = "Invented earlier Hot 10 forecast: the sampled leader ran 9.2°C above its point normal."


def deliver_with_fake_x(state, draft, *, at, reference_only=False):
    """Run the real manual sender once against invented X SDK factories; returns the recorded calls.

    Only the X client factories, Gist persistence, the final safety model and the
    Bluesky crosspost are replaced (as tests/gist_media_helpers.install_fake_x).
    """
    import os
    from types import SimpleNamespace
    from unittest import mock

    from freezegun import freeze_time

    from src.orchestrator import posting
    from src.posting import twitter

    calls = []
    storage = mock.MagicMock()
    storage.check_daily_cap.return_value = True
    storage.write_state.return_value = True

    def upload(*, filename, file, **_options):
        calls.append(("upload", file.read(), filename))
        return SimpleNamespace(media_id=98765)

    def create(*, text, **options):
        calls.append(("create", text, options))
        return SimpleNamespace(data={"id": "invented-x-receipt-" + draft["id"]})

    environment = {"DRAFT_ID": draft["id"], "TWEET_TEXT": draft["text"], "PUBLISH_INTENT_ID": draft["publish_intent_id"]}
    if reference_only:
        environment.update(TWEET_TEXT="", THEHEAT_SENDER_TEXT_SOURCE="state")
    with mock.patch.object(twitter, "_get_client", lambda: SimpleNamespace(create_tweet=create)), \
            mock.patch.object(twitter, "_get_upload_api", lambda: SimpleNamespace(
                media_upload=upload, create_media_metadata=lambda media_id, text, **_o: calls.append(("alt", media_id, text)))), \
            mock.patch.object(posting, "state", storage), mock.patch.object(posting, "post_tweet", twitter.post_tweet), \
            mock.patch.object(posting, "run_safety_pipeline", mock.MagicMock(return_value=(True, None))), \
            mock.patch.object(posting, "post_to_bluesky", mock.MagicMock(side_effect=AssertionError("no crosspost"))), \
            mock.patch.dict(os.environ, environment), freeze_time(at):
        posting.run_manual_tweet(state)
    return calls


def delivered_hot10_draft(state):
    """Append an earlier Hot10 draft, jointly reviewed and delivered once through the real sender."""
    from src.editorial import revisions
    from src.media import gist_media

    from freezegun import freeze_time

    bundle = hot10_bundle(now=HOT10_DELIVERED_CAPTURE)
    draft = dict(id="invented-hot10-delivered", event_id=bundle["event_id"], type="hot10", text=HOT10_DELIVERED_TEXT,
                 status="pending", created_at=HOT10_DELIVERED_CLOCK, hot10_rows=hot10_rows(bundle),
                 review_context=dict(two_bot=dict(bundle=deepcopy(bundle))))
    with freeze_time(HOT10_DELIVERED_CLOCK):
        revisions.initialize_revision(draft)
        revisions.invalidate_media_attachment(draft, gist_media.prepare_media(bundle)["descriptor"], at=HOT10_DELIVERED_CLOCK)
        revisions.record_joint_media_review(draft)
        revisions.authorize_draft(draft, "manual", "invented-delivered-intent")
    draft.update(status="approved", approval_mode="manual", publish_intent_id="invented-delivered-intent")
    state["drafts"].append(draft)
    calls = deliver_with_fake_x(state, draft, at=HOT10_DELIVERED_CLOCK)
    assert [call[0] for call in calls] == ["upload", "alt", "create"] and draft["status"] == "posted", calls
    return draft, calls
