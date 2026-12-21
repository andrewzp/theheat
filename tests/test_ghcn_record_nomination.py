"""Connected offline archive-selection checks using fictional stations and temperatures."""

from datetime import date, timedelta

import pytest

from src.data import ghcn
from src.data.ghcn_db import open_db, upsert_thresholds
from src.data.ghcn_format import DailyObs, StationThresholds

DAY = date(2026, 12, 20)
NOW = "2026-12-21T00:00:00Z"


def station_archive(station_id, current_tenths, current_qflag):
    months = {}
    first = date(2002, 1, 1)
    for offset in range((DAY - first).days + 1):
        day = first + timedelta(days=offset)
        cells = months.setdefault((day.year, day.month), ["-9999   "] * 31)
        value, qflag = (current_tenths, current_qflag) if day == DAY else (310, "")
        cells[day.day - 1] = f"{value:5d} {qflag or ' '}T"
    return "\n".join(
        f"{station_id}{year:04d}{month:02d}TMAX" + "".join(cells)
        for (year, month), cells in months.items()
    ).encode("ascii")


@pytest.mark.parametrize(
    ("archive_value", "qflag", "expected_record"),
    [(399, "", True), (389, "", False), (399, "S", False)],
)
def test_save_one_verification_for_a_potential_major_record(
    tmp_path, archive_value, qflag, expected_record,
):
    ids = {f"USC{index:08d}" for index in range(60)}
    ordinary = set(ghcn._select_archive_stations(set(), ids, now=NOW, limit=20)[0])
    possible_record = min(ids - ordinary)
    stations = [
        {"station_id": sid, "name": f"Test site {sid}", "country_code": "US",
         "country_name": "United States", "lat": 40.0, "lon": -110.0}
        for sid in sorted(ids)
    ]
    db = tmp_path / "station-thresholds.sqlite"
    with open_db(db) as conn:
        for sid in sorted(ids):
            conn.execute(
                "INSERT INTO stations (station_id, lat, lon, archive_years, tmax_archive_years) "
                "VALUES (?, 40.0, -110.0, 24, 24)", (sid,),
            )
            upsert_thresholds(
                conn, StationThresholds(station_id=sid, all_time_max_c=31.0,
                                        calendar_date_max={(DAY.month, DAY.day): (27.0, 2010)}),
            )
        conn.commit()
    observations = {
        (sid, DAY): [DailyObs(sid, DAY, "TMAX", 39.9 if sid == possible_record else 28.0)]
        for sid in sorted(ids)
    }
    fetched = []
    complete_archive = station_archive(possible_record, archive_value, qflag)

    def fetch(sid):
        fetched.append(sid)
        if sid == possible_record:
            return complete_archive
        header = f"{sid}202612TMAX".encode("ascii")
        return header + b"-9999   " * 19 + b"  280  T" + b"-9999   " * 11

    metrics = {}
    bundles, _ = ghcn.check_extreme_signals_for_stations(
        stations=stations, db_path=db, _fetch_obs_fn=lambda _: observations,
        _fetch_archive_fn=fetch, _now_fn=lambda: NOW, metrics_out=metrics,
    )

    assert len(set(fetched)) == len(fetched) == metrics["archive_verification_attempted"] == 20
    assert possible_record in fetched
    records = [bundle.all_time_high for bundle in bundles if bundle.all_time_high is not None]
    if expected_record:
        assert len(records) == 1
        record = records[0]
        assert record.new_temp_c == 39.9
        assert record.old_record_c == 31.0
        assert record.evidence["station_id"] == possible_record
        assert record.evidence["baseline"]["comparison_before"] == DAY.isoformat()
    else:
        assert records == []



def test_nomination_retains_the_tracked_sweep_and_deterministic_retries():
    tracked = {f"USC{index:08d}" for index in range(15)}
    candidates = {f"CAW{index:08d}" for index in range(82)}
    nominations = tuple(sorted(candidates)[-4:])
    start = date(2026, 12, 21)
    reached = set()
    for bucket in range(10):
        day = start + timedelta(days=bucket // 6)
        hour = (bucket % 6) * 4
        now = f"{day}T{hour:02d}:00:00Z"
        result, evidence = ghcn._select_archive_stations(
            tracked, candidates, now=now, limit=20, record_nominations=nominations,
        )
        repeated = ghcn._select_archive_stations(
            tracked, candidates, now=f"{day}T{hour:02d}:59:58Z", limit=20,
            record_nominations=nominations,
        )
        old, old_evidence = ghcn._select_archive_stations(tracked, candidates, now=now, limit=20)
        assert repeated == (result, evidence)
        assert len(set(result)) == len(result) == 20
        assert (set(old) & tracked) <= set(result)
        assert evidence["tracked"]["reserved_slots"] == old_evidence["tracked"]["reserved_slots"]
        assert evidence["tracked"]["stable_sweep_opportunities"] == old_evidence["tracked"]["stable_sweep_opportunities"]
        assert len(set(result) & candidates) >= 9
        assert evidence["candidates"]["stable_sweep_opportunities"] == 10
        assert evidence["candidate_record_nomination_slots"] == 1
        assert result[0] in nominations
        reached.update(result)
    assert reached == tracked | candidates


def test_nominations_require_current_qc_clean_values_and_matching_element_history():
    rows = {
        ("COLD", DAY): [DailyObs("COLD", DAY, "TMIN", -40.0)],
        ("WARM", DAY): [DailyObs("WARM", DAY, "TMAX", 39.9)],
        ("QC", DAY): [DailyObs("QC", DAY, "TMAX", 60.0, qflag="S")],
        ("THIN", DAY): [DailyObs("THIN", DAY, "TMIN", -55.0)],
        ("OLD", DAY - timedelta(days=ghcn.MAX_OBS_AGE_DAYS + 1)): [
            DailyObs("OLD", DAY - timedelta(days=ghcn.MAX_OBS_AGE_DAYS + 1), "TMAX", 55.0)
        ],
        ("MONTH", DAY): [DailyObs("MONTH", DAY, "TMIN", -33.0)],
        ("DAY_ONLY", DAY): [DailyObs("DAY_ONLY", DAY, "TMAX", 27.0)],
    }
    cached = {
        sid: StationThresholds(station_id=sid, all_time_min_c=-35.0, all_time_max_c=31.0,
                               monthly_min={12: (-32.0, 2005)},
                               tmax_archive_years=25, tmin_archive_years=10 if sid == "THIN" else 25)
        for sid, _ in rows
    }
    ids = set(cached)
    assert ghcn._rank_record_nominations(rows, cached, ids, today=DAY) == ("WARM", "COLD", "MONTH")
    assert ghcn._rank_record_nominations(rows, cached, ids - {"WARM"}, today=DAY) == ("COLD", "MONTH")



def test_ordinary_metrics_condition_the_sweep_on_stable_nomination_availability():
    candidates = {f"CAW{index:08d}" for index in range(40)}
    selected, legacy = ghcn._select_archive_stations(set(), candidates, now=NOW, limit=20)
    no_hint, report = ghcn._select_archive_stations(
        set(), candidates, now=NOW, limit=20, record_nominations=(),
    )
    assert no_hint == selected
    assert legacy["schema_version"] == 1
    assert report["schema_version"] == 2
    assert report["candidate_record_nomination_slots"] == 0
    assert "stable lane membership, limit and nomination availability" in report["coverage_bound_scope"]
