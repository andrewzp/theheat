"""Observed cyclone position and historical comparison through the ordinary collector."""

from copy import deepcopy
from dataclasses import asdict, replace
from datetime import UTC, date, datetime, timedelta

import pytest

from scripts.gen_ibtracs_south_pacific import comparison
from src.data import cyclone_rarity as rarity, jtwc
from src.orchestrator import cyclones
from src.state import DEFAULT_STATE, _merge_state

NOW = datetime(2026, 12, 22, 22, tzinfo=UTC)
PRODUCT = "https://www.metoc.navy.mil/jtwc/products/sh0927web.txt"
WARNING = """WTPS31 PGTW 222100
SUBJ/TROPICAL CYCLONE 09P (SAMPLE) WARNING NR 002//
1. TROPICAL CYCLONE 09P (SAMPLE) WARNING NR 002
   01 ACTIVE TROPICAL CYCLONE IN SOUTHPAC
   MAX SUSTAINED WINDS BASED ON ONE-MINUTE AVERAGE
   WARNING POSITION:
   221800Z --- NEAR 11.6S 148.0W
     POSITION ACCURATE TO WITHIN 060 NM
   PRESENT WIND DISTRIBUTION:
   MAX SUSTAINED WINDS - 055 KT, GUSTS 070 KT
   REPEAT POSIT: 11.6S 148.0W
   FORECASTS:
   12 HRS, VALID AT:
   230600Z --- 12.7S 146.7W
   MAX SUSTAINED WINDS - 065 KT, GUSTS 080 KT
REMARKS:
222100Z POSITION NEAR 11.9S 148.2W.
22DEC26. TROPICAL CYCLONE 09P (SAMPLE), LOCATED OVER WATER.
"""


def advisory(body=WARNING, *, url=PRODUCT, rss="Tue, 22 Dec 2026 22:00:00 GMT"):
    parsed = jtwc.parse_warning_text(body, fallback_url=url, fallback_issued_at=rss)
    assert parsed is not None
    return parsed


def collector(monkeypatch, advisories, *, initial=None, now=NOW):
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz)

    def unexpected_enqueue(*args, **kwargs):
        pytest.fail("A rarity discovery must not enqueue a writer call")

    monkeypatch.setattr(cyclones, "load_cities", lambda: [])
    monkeypatch.setattr(cyclones, "datetime", FixedClock)
    monkeypatch.setattr("src.orchestrator.common._enqueue_story_candidate", unexpected_enqueue)
    saved = deepcopy(DEFAULT_STATE) if initial is None else initial
    run = {"sources": []}
    cyclones._process_cyclone_source(saved, run, source_key="jtwc", source_label="JTWC",
                                     fetch_fn=lambda: advisories, detect_module=jtwc)
    [saved_result] = run["sources"]
    assert saved_result["status"] == "success"
    assert saved_result["promoted"] == saved_result["writer_attempted"] == saved_result["drafted"] == 0
    return saved_result.get("details", {}).get("events", [])


def test_actual_collector_records_exact_comparison_once(monkeypatch):
    storm = advisory()
    [signal] = collector(monkeypatch, [storm, storm])
    assert signal["event_id"] == "jtwc_south_pacific_east_sh0927"
    assert signal["decision"] == "detected"
    assert signal["source_url"] == PRODUCT
    assert signal["wind_kt"] == 55
    assert signal["observed_at"] == "2026-12-22T18:00:00+00:00"
    assert signal["source_issue_at"] == "2026-12-22T21:00:00+00:00"
    assert signal["center"] == {"lat": -11.6, "lon": -148.0, "accuracy_nm": 60}
    assert signal["analysis_sha256"] == storm.wind_analysis.analysis_sha256
    assert signal["comparison"] == {
        "source_url": rarity.ARCHIVE_URL, "first_year": 1980, "last_year": 2025, "month": 12,
        "storm_count": 49, "eastern_count": 3, "archive_sha256": rarity._archive()["archive_sha256"],
        "minimum_wind_kt": 35, "strictly_east_of_longitude_w": 150,
    }


@pytest.mark.parametrize(("old", "new"), [
    ("WTPS31", "WTPN31"),
    ("IN SOUTHPAC", "IN WESTPAC"),
    ("ONE-MINUTE", "TEN-MINUTE"),
    ("060 NM", "200 NM"),
    ("148.0W", "149.5W"),
    ("148.0W", "151.0W"),
    ("055 KT", "030 KT"),
    ("REPEAT POSIT: 11.6S 148.0W", "REPEAT POSIT: 11.6S 149.0W"),
    ("POSITION ACCURATE TO WITHIN 060 NM", "ACCURACY UNAVAILABLE"),
])
def test_holds_incompatible_or_uncertain_current_position(monkeypatch, old, new):
    assert collector(monkeypatch, [advisory(WARNING.replace(old, new))]) == []


def test_forecast_winds_cannot_be_substituted_in_collector(monkeypatch):
    body = WARNING.replace("PRESENT WIND DISTRIBUTION:", "FORECAST WIND DISTRIBUTION:")
    parsed = jtwc.parse_warning_text(body, fallback_url=PRODUCT,
                                    fallback_issued_at="Tue, 22 Dec 2026 22:00:00 GMT")
    assert parsed is None
    assert collector(monkeypatch, []) == []


def test_latest_conflicting_or_coasting_warning_cannot_fall_back(monkeypatch):
    current = advisory()
    conflicting = advisory(WARNING.replace("148.0W", "151.0W"))
    assert collector(monkeypatch, [current, conflicting]) == []
    assert collector(monkeypatch, [conflicting, current]) == []

    newer = WARNING.replace("222100", "222130").replace("002", "003").replace("148.0W", "151.0W")
    assert collector(monkeypatch, [advisory(newer), current]) == []


@pytest.mark.parametrize("new_time", ["222100", "222130"])
def test_unverified_position_cannot_be_forgotten_across_collection_and_merge(monkeypatch, new_time):
    good = advisory()
    unverified = advisory(WARNING.replace("222100", new_time).replace("WARNING POSITION:", "POSITION:")
                          .replace("148.0W", "151.0W"))
    assert unverified.wind_analysis is None and unverified.wind_kt == good.wind_kt
    stale = deepcopy(DEFAULT_STATE)
    disputed = deepcopy(DEFAULT_STATE)
    assert collector(monkeypatch, [good], initial=stale)
    assert collector(monkeypatch, [unverified], initial=disputed) == []
    for retained in (disputed, _merge_state(stale, disputed), _merge_state(disputed, stale)):
        assert collector(monkeypatch, [good], initial=retained) == []

    newer = advisory(WARNING.replace("222100", "222145").replace("002", "003"))
    assert collector(monkeypatch, [newer], initial=disputed)


def test_dated_remarks_and_product_season_block_wrong_month_or_year(monkeypatch):
    january = advisory(rss="Fri, 22 Jan 2027 22:00:00 GMT")
    assert january.wind_analysis is not None
    assert collector(monkeypatch, [january], now=datetime(2027, 1, 22, 22, tzinfo=UTC)) == []
    assert collector(monkeypatch, [advisory(url=PRODUCT.replace("27web", "17web"))]) == []
    assert collector(monkeypatch, [advisory(WARNING.replace("22DEC26.", "NO ISSUE DATE."))]) == []
    mismatched = replace(advisory(), public_advisory_url=PRODUCT.replace("27web", "17web"))
    assert collector(monkeypatch, [mismatched]) == []


def test_newer_retained_analysis_and_invalid_digest_hold(monkeypatch):
    current = advisory()
    newer = advisory(WARNING.replace("222100", "222130").replace("002", "003"))
    saved = deepcopy(DEFAULT_STATE)
    saved["cyclone_wind_history"] = {current.tracking_key: [{
        "issued_at": newer.issued_at, "wind_kt": newer.wind_kt, "wind_analysis": asdict(newer.wind_analysis),
    }]}
    assert collector(monkeypatch, [current], initial=saved) == []
    assert collector(monkeypatch, [replace(current, advisory_text=current.advisory_text + " tampered")])
    assert collector(monkeypatch, [replace(current, advisory_text=current.advisory_text.replace("060 NM", "061 NM"))]) == []


def test_expiry_and_analysis_month_gate(monkeypatch):
    assert collector(monkeypatch, [advisory()], now=NOW - timedelta(hours=2)) == []
    assert collector(monkeypatch, [advisory()], now=NOW + timedelta(hours=8, seconds=1)) == []
    assert rarity.month_comparison(date(2027, 1, 4)).month == 1
    with pytest.raises(rarity.ComparisonHeld, match="reference_outside_window"):
        rarity.month_comparison(date(2028, 1, 1))
    with pytest.raises(rarity.ComparisonHeld, match="rarity_unqualified"):
        rarity.month_comparison(date(2026, 11, 1))


def test_archive_preserves_original_positions_and_unique_storms():
    header = (
        "SID,ISO_TIME,BASIN,TRACK_TYPE,NATURE,USA_AGENCY,IFLAG,USA_WIND,USA_LAT,USA_LON\n"
        ",,,,,,,kts,degrees_north,degrees_east\n"
    )
    rows = [
        "1991001S11001,1991-12-01 00:00:00,SP,main,TS,jtwc_sh,O,45,-11.0,-151.0",
        "1991001S11001,1991-12-01 06:00:00,SP,main,TS,jtwc_sh,V,55,-11.0,-148.5",
        "1991001S11002,1991-12-01 00:00:00,SP,main,TS,jtwc_sh,O,35,-11.0,175.0",
        "1991001S11002,1991-12-01 06:00:00,SP,main,TS,jtwc_sh,I,55,-11.0,-148.0",
        "1991001S11003,1991-12-01 00:00:00,SP,main,TS,jtwc_sh,O,30,-11.0,-130.0",
        "1991001S11004,1991-12-01 00:00:00,SP,main,TS,nadi,O,50,-11.0,-131.0",
        "1991001S11005,1991-12-01 00:00:00,SP,spur,TS,jtwc_sh,O,55,-11.0,-132.0",
        "1991001S11006,1991-12-01 00:00:00,SP,main,ET,jtwc_sh,O,55,-11.0,-132.0",
        "1991001S11007,2026-12-01 00:00:00,SP,main,TS,jtwc_sh,O,55,-11.0,-132.0",
    ]
    result = comparison((header + "\n".join(rows)).encode(), last_year=2025)
    assert result["months"] == [[]] * 11 + [[1750, 2115]]
    with pytest.raises(ValueError, match="ibtracs_archive_units"):
        comparison(header.splitlines()[0].encode(), last_year=2025)
