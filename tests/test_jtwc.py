"""Tests for JTWC tropical-cyclone ingestion and parsing."""

from datetime import UTC, date, datetime, time, timedelta
from email.utils import format_datetime

import pytest
import responses

from src.data import jtwc


RSS_NO_ACTIVE = """<?xml version="1.0"?>
<rss><channel>
  <item>
    <title>No Active Tropical Warnings in the Northwest Pacific, North Indian Ocean, Central Pacific, Eastern Pacific, or Southern Hemisphere</title>
    <description>There are no active tropical warnings at this time.</description>
  </item>
</channel></rss>
"""


WARNING_TEXT = """
TROPICAL STORM 02W (MAWAR) WARNING NR 012
1. TROPICAL STORM 02W (MAWAR), LOCATED NEAR 12.5N 145.2E.
PRESENT WIND DISTRIBUTION:
MAX SUSTAINED WINDS - 70 KT, GUSTS 85 KT.
MINIMUM CENTRAL PRESSURE 975 MB.
"""
FRESH_PUB_DATE = format_datetime(
    datetime.combine(date.today() - timedelta(days=1), time(1, 30), tzinfo=UTC)
)


class TestJTWCParsing:
    def test_parse_no_active_rss_returns_empty(self):
        assert jtwc.parse_rss(RSS_NO_ACTIVE) == []

    def test_parse_warning_text_normalizes_category_and_basin(self):
        advisory = jtwc.parse_warning_text(
            WARNING_TEXT,
            fallback_url="https://www.metoc.navy.mil/jtwc/products/wp0226web.txt",
            fallback_issued_at="Fri, 15 May 2026 01:30:02 +0000",
        )

        assert advisory is not None
        assert advisory.source == "jtwc"
        assert advisory.storm_id == "02W"
        assert advisory.storm_name == "Mawar"
        assert advisory.basin == "Western Pacific"
        assert advisory.wind_kt == 70
        assert advisory.pressure_mb == 975
        assert advisory.lat == 12.5
        assert advisory.lon == 145.2
        assert advisory.category == 1
        assert advisory.classification == "Tropical Storm"

    def test_parse_warning_text_maps_super_typhoon_to_saffir_simpson(self):
        text = WARNING_TEXT.replace("TROPICAL STORM", "SUPER TYPHOON").replace("70 KT", "140 KT")
        advisory = jtwc.parse_warning_text(
            text,
            fallback_issued_at="Fri, 15 May 2026 01:30:02 +0000",
        )

        assert advisory is not None
        assert advisory.category == 5
        assert advisory.classification == "Super Typhoon"

    @pytest.mark.parametrize(("header", "rss_time", "expected"), [
        ("151200", "Fri, 15 May 2026 13:30:02 +0000", "2026-05-15T12:00:00Z"),
        ("151200", "Fri, 15 May 2026 14:30:02 +0000", "2026-05-15T12:00:00Z"),
        ("151200", "Fri, 15 May 2026 14:30:02 GMT", "2026-05-15T12:00:00Z"),
        ("302100", "Fri, 01 May 2026 00:15:02 +0000", "2026-04-30T21:00:00Z"),
        ("312100", "Thu, 01 Jan 2026 00:15:02 +0000", "2025-12-31T21:00:00Z"),
        ("151500", "Fri, 15 May 2026 14:30:02 +0000", None),
        ("391200", "Fri, 15 May 2026 14:30:02 +0000", None),
        ("150199", "Fri, 15 May 2026 14:30:02 +0000", None),
        ("121200", "Fri, 15 May 2026 14:30:02 +0000", None),
        ("151200", "", None),
        ("", "Fri, 15 May 2026 14:30:02 +0000", None),
    ])
    @pytest.mark.parametrize("bom", ["", "\ufeff"], ids=["plain", "bom"])
    def test_wmo_warning_clock_uses_feed_only_as_utc_calendar_reference(self, header, rss_time, expected, bom):
        envelope = f"{bom}WTPN31 PGTW {header}".rstrip()
        advisory = jtwc.parse_warning_text(f"{envelope}\r\n{WARNING_TEXT}", fallback_issued_at=rss_time)
        if expected is None:
            assert advisory is None
        else:
            assert advisory is not None and advisory.issued_at == expected

    @responses.activate
    def test_fetch_active_cyclones_follows_warning_links_from_rss(self):
        rss = """<?xml version="1.0"?>
        <rss><channel>
          <item>
            <title>Western Pacific Tropical Warning</title>
            <link>https://s3.amazonaws.com/www.metoc.navy.mil/jtwc/jtwc.html</link>
            <description><![CDATA[
              <a href="https://www.metoc.navy.mil/jtwc/products/wp0226web.txt">WP0226 Warning</a>
              <a href="https://www.metoc.navy.mil/jtwc/products/wp0226prog.txt">Prognostic Reasoning</a>
              <a href="https://www.metoc.navy.mil/jtwc/products/wp0226fix.txt">Satellite Fix Bulletin</a>
            ]]></description>
            <pubDate>{FRESH_PUB_DATE}</pubDate>
          </item>
        </channel></rss>
        """
        responses.add(responses.GET, jtwc.JTWC_RSS_URL, body=rss, status=200)
        responses.add(
            responses.GET,
            "https://www.metoc.navy.mil/jtwc/products/wp0226web.txt",
            body=WARNING_TEXT,
            status=200,
        )
        for suffix in ("prog", "fix"):
            responses.add(responses.GET, f"https://www.metoc.navy.mil/jtwc/products/wp0226{suffix}.txt",
                          body=WARNING_TEXT, status=200)

        advisories = jtwc.fetch_active_cyclones()

        assert len(advisories) == 1
        assert advisories[0].storm_name == "Mawar"
        assert len(responses.calls) == 2

    @responses.activate
    def test_direct_companion_link_cannot_fall_back_to_inline_warning(self):
        companion_url = "https://www.metoc.navy.mil/jtwc/products/wp0226prog.txt"
        rss = f"""<rss><channel><item>
          <title>Prognostic reasoning for warning NR 012</title><link>{companion_url}</link>
          <description>{WARNING_TEXT}</description><pubDate>{FRESH_PUB_DATE}</pubDate>
        </item></channel></rss>"""
        responses.add(responses.GET, companion_url, body=WARNING_TEXT, status=200)
        assert jtwc.parse_rss(rss) == []
        assert len(responses.calls) == 0

    @responses.activate
    def test_fetch_active_cyclones_tries_plain_rss_when_enhanced_feed_is_forbidden(self, capsys):
        rss = """<?xml version="1.0"?>
        <rss><channel>
          <item>
            <title>Western Pacific Tropical Warning</title>
            <description><![CDATA[
              TROPICAL STORM 02W (MAWAR) WARNING NR 012
              MAX SUSTAINED WINDS - 70 KT, GUSTS 85 KT.
              LOCATED NEAR 12.5N 145.2E.
            ]]></description>
            <pubDate>{FRESH_PUB_DATE}</pubDate>
          </item>
        </channel></rss>
        """
        responses.add(
            responses.GET,
            jtwc.JTWC_RSS_URL,
            status=403,
            body="Forbidden",
            match=[responses.matchers.query_param_matcher({"layout": "enhanced"})],
        )
        responses.add(responses.GET, jtwc.JTWC_PLAIN_RSS_URL, body=rss, status=200)

        advisories = jtwc.fetch_active_cyclones(strict=True)

        assert "[jtwc] served by plain_rss" in capsys.readouterr().out
        assert len(advisories) == 1
        assert advisories[0].storm_name == "Mawar"
        assert advisories[0].source_leg == "plain_rss"

    @responses.activate
    def test_fetch_error_returns_empty_non_strict(self):
        responses.add(responses.GET, jtwc.JTWC_RSS_URL, status=500)
        assert jtwc.fetch_active_cyclones() == []


@pytest.mark.parametrize("forecast", [
    "FORECASTS:",
    "FORECAST:",
    "12 HRS, VALID AT:",
])
def test_missing_current_wind_cannot_use_movement_or_forecast(forecast):
    text = ("TROPICAL CYCLONE 07P (EXAMPLE) WARNING NR 011\n"
            "WARNING POSITION: NEAR 9.7S 165.0W\n"
            "MOVEMENT PAST SIX HOURS - 320 DEGREES AT 04 KTS\n"
            f"{forecast}\nMAX SUSTAINED WINDS - 110 KT")
    assert jtwc.parse_warning_text(text, fallback_issued_at=FRESH_PUB_DATE) is None


@pytest.mark.parametrize("lookalike", [
    "PREVIOUS WARNING MAX SUSTAINED WINDS - 125 KT",
    "JTWC EXPECTS MAX SUSTAINED WINDS - 125 KT IN 12 HOURS",
    "MAX SUSTAINED WINDS - 125 KT IN 12 HOURS",
])
def test_historical_or_predicted_wind_does_not_become_analysis(lookalike):
    text = _JTWC_WARNING_FIXTURE.replace("MAX SUSTAINED WINDS - 135 KT, GUSTS 165 KT", lookalike)
    assert jtwc.parse_warning_text(text, fallback_issued_at=FRESH_PUB_DATE) is None


def test_inline_rss_bom_keeps_the_same_advisory_after_refresh():
    def parse(rss_time, bom):
        rss = f"""<rss><channel><item>
          <title>Western Pacific Tropical Warning</title>
          <description><![CDATA[
            {bom}WTPN31 PGTW 151200
            {WARNING_TEXT}
          ]]></description><pubDate>{rss_time}</pubDate>
        </item></channel></rss>"""
        advisory, = jtwc.parse_rss(rss)
        return advisory

    original = parse("Fri, 15 May 2026 13:30:02 +0000", "")
    assert original.issued_at == "2026-05-15T12:00:00Z"
    assert parse("Fri, 15 May 2026 14:30:02 +0000", "\ufeff") == original


@pytest.mark.parametrize("distribution", [
    "",
    "PREVIOUS WARNING WIND DISTRIBUTION:",
    "PRESENT WIND DISTRIBUTION:\nPREVIOUS WARNING:",
    "PRESENT WIND DISTRIBUTION:\nPRESENT WIND DISTRIBUTION:",
])
def test_official_warning_requires_one_current_distribution_before_wind(distribution):
    text = WARNING_TEXT.replace("PRESENT WIND DISTRIBUTION:", distribution)
    text = f"WTPN31 PGTW 151200\n{text}"
    assert jtwc.parse_warning_text(text, fallback_issued_at="Fri, 15 May 2026 13:30:02 +0000") is None


def test_warning_position_binds_current_wind_across_month_boundary():
    bulletin = (
        "WTSH32 PGTW 010300\r\n"
        "TROPICAL CYCLONE 03S (INVENTED) WARNING NR 012\r\n"
        "WARNING POSITION:\r\n"
        "  312100Z --- NEAR 12.5S 120.2E\r\n"
        "PRESENT WIND DISTRIBUTION:\r\n"
        "MAX SUSTAINED WINDS - 95 KT, GUSTS 110 KT.\r\n"
        "FORECASTS:\r\n"
        "WARNING POSITION:\r\n"
        "  010900Z --- NEAR 13.5S 121.2E\r\n"
        "MAX SUSTAINED WINDS - 110 KT, GUSTS 135 KT.\r\n"
    )
    options = dict(
        fallback_url="https://www.metoc.navy.mil/jtwc/products/sh0327web.txt",
        fallback_issued_at="2027-02-01T04:00:00Z",
    )
    advisory = jtwc.parse_warning_text(bulletin, **options)
    assert advisory is not None
    assert advisory.wind_analysis is not None
    assert advisory.wind_analysis.analyzed_at == "2027-01-31T21:00:00+00:00"
    assert advisory.wind_analysis.issued_at == "2027-02-01T03:00:00+00:00"
    assert advisory.wind_analysis.wind_kt == 95
    no_current_position = bulletin.replace("  312100Z --- NEAR", "  012100Z --- NEAR")
    standalone = jtwc.parse_warning_text(no_current_position, **options)
    assert standalone is not None and standalone.wind_kt == 95 and standalone.wind_analysis is None

    identity = "TROPICAL CYCLONE 03S (INVENTED)"
    forecast_identity = bulletin.replace(identity, "", 1) + identity
    wrong_storm_product = {**options, "fallback_url": options["fallback_url"].replace("sh03", "sh04")}
    for text, overrides in ((forecast_identity, options), (bulletin, wrong_storm_product)):
        standalone = jtwc.parse_warning_text(text, **overrides)
        assert standalone is not None and standalone.wind_analysis is None


@pytest.mark.parametrize("changed_body", [None, "storm", "name", "number", "missing"])
def test_genadmin_subject_and_numbered_warning_must_agree_before_analysis(changed_body):
    identity = "TROPICAL CYCLONE 05S (FIXTURE) WARNING NR 034"
    subject = f"SUBJ/{identity}//\n"
    section = f"1. {identity}\n"
    if changed_body == "storm":
        section = section.replace("05S", "06S")
    elif changed_body == "name":
        section = section.replace("FIXTURE", "OTHER")
    elif changed_body == "number":
        section = section.replace("034", "035")
    elif changed_body == "missing":
        section = ""
    text = (
        "WTXS31 PGTW 161500\n"
        "MSGID/GENADMIN/JOINT TYPHOON WRNCEN PEARL HARBOR HI//\n"
        + subject + "RMKS/\n" + section
        + "MAX SUSTAINED WINDS BASED ON ONE-MINUTE AVERAGE\n"
        "WARNING POSITION:\n"
        "161200Z --- NEAR 23.5S 70.5E\n"
        "PRESENT WIND DISTRIBUTION:\n"
        "MAX SUSTAINED WINDS - 045 KT, GUSTS 055 KT\n"
        "FORECASTS:\n"
        "MAX SUSTAINED WINDS - 035 KT, GUSTS 045 KT\n"
    )
    advisory = jtwc.parse_warning_text(
        text, fallback_issued_at="2026-12-16T16:00:00Z",
        fallback_url="https://www.metoc.navy.mil/jtwc/products/sh0527web.txt",
    )
    assert advisory is not None and advisory.wind_kt == 45
    if changed_body is None:
        assert advisory.wind_analysis is not None
        assert advisory.wind_analysis.analyzed_at == "2026-12-16T12:00:00+00:00"
        assert advisory.wind_analysis.issued_at == "2026-12-16T15:00:00+00:00"
    else:
        assert advisory.wind_analysis is None


def test_headerless_previous_warning_section_does_not_become_analysis():
    text = WARNING_TEXT.replace("PRESENT WIND DISTRIBUTION:", "PREVIOUS WARNING:")
    assert jtwc.parse_warning_text(text, fallback_issued_at=FRESH_PUB_DATE) is None


def test_analyzed_wind_and_position_exclude_forecast_values():
    text = ("TROPICAL CYCLONE 07P (EXAMPLE) WARNING NR 011\n"
            "MAX SUSTAINED WINDS - 35 KT\n"
            "FORECASTS:\nNEAR 9.7S 165.0W\n"
            "MINIMUM CENTRAL PRESSURE 950 MB\nMAX SUSTAINED WINDS - 110 KT")
    advisory = jtwc.parse_warning_text(text, fallback_issued_at=FRESH_PUB_DATE)
    assert advisory is not None
    assert advisory.wind_kt == 35
    assert advisory.lat is None and advisory.lon is None and advisory.pressure_mb is None
    assert jtwc.parse_warning_text(
        text.replace("FORECASTS:", "MAX SUSTAINED WINDS - 65 KT\nFORECASTS:"),
        fallback_issued_at=FRESH_PUB_DATE,
    ) is None


def test_companions_on_the_general_page_do_not_become_an_inline_warning():
    rss = f"""<rss><channel><item>
      <title>Tropical Warning</title><link>https://www.metoc.navy.mil/jtwc/jtwc.html</link>
      <description><![CDATA[
        <a href="https://www.metoc.navy.mil/jtwc/products/sh0727prog.txt">Prognostic Reasoning</a>
        {WARNING_TEXT}
      ]]></description><pubDate>{FRESH_PUB_DATE}</pubDate>
    </item></channel></rss>"""
    assert jtwc.parse_rss(rss) == []


# ---------------------------------------------------------------------------
# Forecast-section parsing (#375 land-threat data half)
# ---------------------------------------------------------------------------

_JTWC_WARNING_FIXTURE = """\
SUPER TYPHOON 05W (BAVI) WARNING NR 024
...
WARNING POSITION:
060600Z --- NEAR 21.8N 126.9E
MOVEMENT PAST SIX HOURS - 310 DEGREES AT 08 KTS
MAX SUSTAINED WINDS - 135 KT, GUSTS 165 KT
...
FORECASTS:
12 HRS, VALID AT:
070000Z --- 22.9N 125.7E
MAX SUSTAINED WINDS - 130 KT, GUSTS 160 KT
...
24 HRS, VALID AT:
071200Z --- 23.9N 124.2E
MAX SUSTAINED WINDS - 120 KT, GUSTS 145 KT
...
48 HRS, VALID AT:
081200Z --- 25.4N 121.6E
MAX SUSTAINED WINDS - 95 KT, GUSTS 115 KT
"""


def test_parse_jtwc_forecast_sections_extracts_tau_position_wind():
    from src.data.cyclones import parse_jtwc_forecast_sections
    points = parse_jtwc_forecast_sections(_JTWC_WARNING_FIXTURE)
    assert [p.tau_h for p in points] == [12, 24, 48]
    assert points[0].lat == 22.9 and points[0].lon == 125.7
    assert points[0].max_wind_kt == 130
    # valid_at keeps the raw DDHHMMZ token; consumers resolve it against
    # the advisory's issued_at month/year at detection time.
    assert points[0].valid_at == "070000Z"
    assert points[2].lat == 25.4 and points[2].lon == 121.6


def test_parse_jtwc_forecast_sections_west_longitudes_negative():
    from src.data.cyclones import parse_jtwc_forecast_sections
    text = "FORECASTS:\n12 HRS, VALID AT:\n070000Z --- 22.9N 125.7W\nMAX SUSTAINED WINDS - 040 KT, GUSTS 050 KT\n"
    (p,) = parse_jtwc_forecast_sections(text)
    assert p.lon == -125.7


def test_parse_jtwc_forecast_sections_empty_on_no_forecast_block():
    from src.data.cyclones import parse_jtwc_forecast_sections
    assert parse_jtwc_forecast_sections("MAX SUSTAINED WINDS - 135 KT") == ()


_NHC_TCM_FIXTURE = """\
FORECAST VALID 08/0000Z 24.5N 122.0W
MAX WIND 105 KT...GUSTS 130 KT.

FORECAST VALID 08/1200Z 25.6N 123.4W
MAX WIND  95 KT...GUSTS 115 KT.
"""

# Real-product edge shapes (verified against the archived AL012025 TCM):
# a status suffix after the position and a dissipated entry with no
# position at all — the point still parses (wind absent) / is skipped.
_NHC_TCM_EDGE_FIXTURE = """\
FORECAST VALID 25/1200Z 39.6N  41.5W...POST-TROP/REMNT LOW
MAX WIND  30 KT...GUSTS  40 KT.

FORECAST VALID 26/0000Z...DISSIPATED
"""


def test_parse_nhc_forecast_advisory_extracts_points():
    from src.data.cyclones import parse_nhc_forecast_advisory
    points = parse_nhc_forecast_advisory(_NHC_TCM_FIXTURE)
    assert len(points) == 2
    assert points[0].valid_at == "08/0000Z"
    assert points[0].lat == 24.5 and points[0].lon == -122.0
    assert points[0].max_wind_kt == 105


def test_parse_nhc_forecast_advisory_handles_real_product_edges():
    from src.data.cyclones import parse_nhc_forecast_advisory
    points = parse_nhc_forecast_advisory(_NHC_TCM_EDGE_FIXTURE)
    # The dissipated line has no position — one point only.
    assert len(points) == 1
    assert points[0].lat == 39.6 and points[0].lon == -41.5


def test_parse_warning_text_populates_forecast_points():
    parsed = jtwc.parse_warning_text(_JTWC_WARNING_FIXTURE)
    assert parsed is not None
    assert len(parsed.forecast_points) == 3
    assert parsed.forecast_points[0].tau_h == 12


# ---------------------------------------------------------------------------
# detect_land_threats (#375)
# ---------------------------------------------------------------------------

def _advisory_with_forecast(points, *, wind_kt=135, storm_id="05W", name="BAVI"):
    from src.data.cyclones import CycloneAdvisory
    now = datetime.now(UTC)
    return CycloneAdvisory(
        source="jtwc", storm_id=storm_id, storm_name=name, basin="WP",
        advisory_number="024", issued_at=now.isoformat(), wind_kt=wind_kt,
        lat=21.8, lon=126.9, forecast_points=tuple(points),
    )


_TAIPEI = [{"city": "Taipei", "country": "Taiwan", "lat": "25.03", "lon": "121.57", "elevation_m": "9"}]


def test_land_threat_fires_when_forecast_point_near_landmass():
    from src.data.cyclones import ForecastPoint, detect_land_threats, event_key
    adv = _advisory_with_forecast([
        ForecastPoint(valid_at="ignored", lat=25.4, lon=121.6, max_wind_kt=95, tau_h=48),
    ])
    events = detect_land_threats([adv], drafted_pairs={}, cities=_TAIPEI,
                                 now=datetime.now(UTC))
    assert len(events) == 1
    ev = events[0]
    assert ev.landmass_country == "Taiwan"
    assert ev.nearest_city == "Taipei"
    assert ev.min_distance_nm < 30
    assert ev.closest_tau_h == 48
    assert ev.forecast_wind_kt_at_closest == 95
    assert ev.event_id == event_key("jtwc", "land_threat", "05W", "024", "taiwan")


def test_land_threat_skips_weak_storms():
    from src.data.cyclones import ForecastPoint, detect_land_threats
    adv = _advisory_with_forecast(
        [ForecastPoint(valid_at="x", lat=25.4, lon=121.6, tau_h=24)], wind_kt=45)
    assert detect_land_threats([adv], {}, _TAIPEI, now=datetime.now(UTC)) == []


def test_land_threat_skips_far_or_late_points():
    from src.data.cyclones import ForecastPoint, detect_land_threats
    adv = _advisory_with_forecast([
        ForecastPoint(valid_at="x", lat=5.0, lon=150.0, tau_h=24),   # far (> MAX_NM)
        ForecastPoint(valid_at="x", lat=25.4, lon=121.6, tau_h=96),  # late (> MAX_HOURS)
    ])
    assert detect_land_threats([adv], {}, _TAIPEI, now=datetime.now(UTC)) == []


def test_land_threat_one_shot_per_storm_landmass_pair():
    from src.data.cyclones import ForecastPoint, detect_land_threats
    adv = _advisory_with_forecast(
        [ForecastPoint(valid_at="x", lat=25.4, lon=121.6, tau_h=48)])
    drafted = {"jtwc:05w": ["taiwan"]}
    assert detect_land_threats([adv], drafted, _TAIPEI, now=datetime.now(UTC)) == []


def test_land_threat_picks_the_closest_qualifying_point():
    from src.data.cyclones import ForecastPoint, detect_land_threats
    adv = _advisory_with_forecast([
        ForecastPoint(valid_at="x", lat=23.9, lon=124.2, max_wind_kt=120, tau_h=24),
        ForecastPoint(valid_at="x", lat=25.4, lon=121.6, max_wind_kt=95, tau_h=48),
    ])
    (ev,) = detect_land_threats([adv], {}, _TAIPEI, now=datetime.now(UTC))
    assert ev.closest_tau_h == 48  # 25.4N/121.6E is nearer Taipei


def test_land_threat_nhc_token_resolution_within_window():
    # NHC points carry no tau; the DD/HHMMZ token resolves against issued_at.
    from src.data.cyclones import ForecastPoint, detect_land_threats
    now = datetime.now(UTC)
    in_window = (now + timedelta(hours=24)).strftime("%d/%H00Z")
    out_window = (now + timedelta(hours=120)).strftime("%d/%H00Z")
    adv_in = _advisory_with_forecast(
        [ForecastPoint(valid_at=in_window, lat=25.4, lon=121.6, max_wind_kt=90)])
    adv_out = _advisory_with_forecast(
        [ForecastPoint(valid_at=out_window, lat=25.4, lon=121.6, max_wind_kt=90)],
        storm_id="06W")
    events = detect_land_threats([adv_in, adv_out], {}, _TAIPEI, now=now)
    assert len(events) == 1
    assert events[0].storm_id == "05W"


def test_land_threat_unparsable_token_never_mints():
    # Fail-closed: an unparsable valid_at (no tau) never produces an event.
    from src.data.cyclones import ForecastPoint, detect_land_threats
    adv = _advisory_with_forecast(
        [ForecastPoint(valid_at="garbage", lat=25.4, lon=121.6)])
    assert detect_land_threats([adv], {}, _TAIPEI, now=datetime.now(UTC)) == []


def test_land_threat_past_valid_time_never_mints():
    # codex #388 r1 P1: an already-passed closest approach must not mint a
    # forecast-tense event. Issued 2 days ago; token resolves ~30h in the
    # past; within the +72h window but NOT in the future → no event.
    from src.data.cyclones import CycloneAdvisory, ForecastPoint, detect_land_threats
    now = datetime.now(UTC)
    issued = now - timedelta(hours=48)
    past_token = (now - timedelta(hours=30)).strftime("%d/%H00Z")
    adv = CycloneAdvisory(
        source="nhc", storm_id="AL03", storm_name="Gert", basin="Atlantic",
        advisory_number="011", issued_at=issued.isoformat(), wind_kt=100,
        lat=24.0, lon=-70.0,
        forecast_points=(
            ForecastPoint(valid_at=past_token, lat=25.4, lon=121.6, max_wind_kt=90),
        ),
    )
    cities = [{"city": "Taipei", "country": "Taiwan", "lat": "25.03", "lon": "121.57", "elevation_m": "9"}]
    assert detect_land_threats([adv], {}, cities, now=now) == []
