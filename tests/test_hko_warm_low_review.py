from datetime import datetime
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from scripts.hko_warm_low_review import retain_review, select_review
from src.data import hko_daily_capture as collector
from src.data.bounded_http import Response
from src.orchestrator.sources import hko_daily_comparison as source
from tests.test_hko_daily_capture import open_maxima
from tests.test_hko_daily_comparison import DATE_ROW, NORMALS, observed

CLOCK = datetime.fromisoformat("2026-12-08T01:00:00Z")


def entry(tmp, day, low, *, name=None, derived=False):
    date_key = f"202612{day:02d}"
    raw = observed(ReportTimeInfoDate=date_key, BulletinDate=f"202612{day+1:02d}", HKOReadingsMinTemp=low,
                   HKOReadingsMaxTemp="31.0")
    prior = DATE_ROW.replace("7-Dec", "6-Dec").replace("21.0", "21.3")
    normal = NORMALS.replace(DATE_ROW, prior + DATE_ROW).encode()

    def write(file, data, url):
        path = Path(tmp) / file
        path.write_bytes(data)
        return {"path": str(path.resolve()), "sha256": sha256(data).hexdigest(),
                "retrieved_at": "2026-12-08T00:45:00Z", "url": url}

    api = "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=RYES&lang=en&date="
    normal_ref = (write("normal.csv", open_maxima(), collector.OPEN_MAXIMA_URL) if derived else
                  write("normal.html", normal, "https://www.weather.gov.hk/en/cis/normal/1991_2020/dnormal12.htm"))
    return {"day":f"2026-12-{day:02d}", "observed":write(name or f"{day}.json", raw, api + date_key),
            "normals":normal_ref}


def collector_receipt(row, monkeypatch):
    derived = row["normals"]["url"] == collector.OPEN_MAXIMA_URL
    bodies = {ref["url"]: (Path(ref["path"]).read_bytes(), mime)
              for ref, mime in ((row["observed"], "application/json"),
                                (row["normals"], "text/csv" if derived else "text/html"))}
    capture = collector.capture_current
    run = {}

    def read(url):
        body, mime = bodies[url]
        return Response(url, url, 200, {"content-type":mime}, body, len(body))

    def capture_receipt(*, clock):
        if derived:
            return capture(clock=clock, get=read)
        day = datetime.fromisoformat(row["day"]).date()
        obs_url, normal_url = row["observed"]["url"], row["normals"]["url"]
        obs, normal = bodies[obs_url][0], bodies[normal_url][0]
        low, issued = collector.completed_day_low(obs, day=day, retrieved_at=clock())
        high = collector.reference_maximum(normal, day, normal_url)
        return collector.Comparison(day, issued, low, high, collector.SourceCapture(obs_url, obs, clock()),
                                    collector.SourceCapture(normal_url, normal, clock()))

    with monkeypatch.context() as patch:
        patch.setenv(collector.FLAG, "1")
        patch.setattr(source, "_utc_now", lambda: CLOCK)
        patch.setattr(collector, "capture_current", capture_receipt)
        source.run_hko_daily_comparison(None, run)
    receipt, = run["sources"]
    return receipt


@pytest.mark.parametrize("derived", [False, True])
def test_collector_handoff_matches_both_bodies_and_keeps_the_existing_review(tmp_path, monkeypatch, derived):
    row = entry(tmp_path, 7, "25.2", derived=derived)
    receipt = collector_receipt(row, monkeypatch)
    expected = select_review([row], as_of=CLOCK)
    assert select_review([row], as_of=CLOCK, collector_receipt=receipt) == expected
    assert expected["selected"]["difference_c"] == "4.2"
    assert expected["generation_authorized"] is expected["publication_authorized"] is False
    alternate = entry(tmp_path, 7, "26.1", name="revision.json", derived=derived)
    with pytest.raises(ValueError, match="^hko_review_collector_receipt_changed$"):
        select_review([alternate], as_of=CLOCK, collector_receipt=receipt)
    with pytest.raises(ValueError, match="^hko_review_collector_selection_required$"):
        select_review([row, alternate], as_of=CLOCK, collector_receipt=receipt)


@pytest.mark.parametrize(("path", "value", "reason"), [
    (("source",), "regional_observed", "receipt_unqualified"),
    (("writer_attempted",), 1, "receipt_unqualified"),
    (("observed",), True, "receipt_unqualified"),
    (("details", collector.SOURCE_KEY, "observed_source", "retrieved_at"), "2026-12-08T02:00:00Z", "clock"),
    (("details", collector.SOURCE_KEY, "normal_source", "retrieved_at"), [], "receipt_unqualified"),
    (("details", collector.SOURCE_KEY, "normal_source", "sha256"), "a" * 64, "receipt_changed"),
    (("details", collector.SOURCE_KEY, "normal_daily_max_c"), "20.0", "receipt_changed"),
    (("details", collector.SOURCE_KEY, "review_until"), "2026-12-09T05:15:00Z", "receipt_changed"),
])
def test_collector_handoff_refuses_changed_receipts(tmp_path, monkeypatch, path, value, reason):
    row = entry(tmp_path, 7, "25.2")
    receipt = collector_receipt(row, monkeypatch)
    target = receipt
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = value
    with pytest.raises(ValueError, match=f"^hko_review_collector_{reason}$"):
        select_review([row], as_of=CLOCK, collector_receipt=receipt)


def test_collector_handoff_refuses_before_opening_storage(tmp_path, monkeypatch):
    row = entry(tmp_path, 7, "25.2")
    receipt = collector_receipt(row, monkeypatch)
    receipt["status"] = "degraded"
    authority = SimpleNamespace(environment="local")
    selection = row["day"], row["observed"]["sha256"], row["normals"]["sha256"]
    with pytest.raises(ValueError, match="^hko_review_collector_receipt_unqualified$"):
        retain_review(authority, [row], expected_selection=selection, expected_head=None,
                      operation_id=str(uuid4()), clock=lambda: CLOCK, collector_receipt=receipt)


def test_selects_one_actual_comparison_and_reuses_exact_duplicate(tmp_path):
    prior, latest = entry(tmp_path, 6, "24.4"), entry(tmp_path, 7, "25.2")
    result = select_review([latest, prior, latest], as_of=CLOCK)
    assert result == select_review([prior, latest], as_of=CLOCK)
    assert [row["difference_c"] for row in result["days"]] == ["3.1", "4.2"]
    assert result["selected"]["day"] == "2026-12-07"
    assert result["generation_authorized"] is result["publication_authorized"] is False


def test_conflicting_versions_hold_before_comparison(tmp_path):
    first = entry(tmp_path, 7, "25.2")
    second = entry(tmp_path, 7, "26.0", name="revision.json")
    result = select_review([entry(tmp_path, 6, "24.4"), first, second], as_of=CLOCK)
    assert result["days"][1] == {"day":"2026-12-07", "status":"held", "reason":"hko_review_conflicting_day"}
    assert result["selected"]["day"] == "2026-12-06"


def test_future_duplicate_or_revision_cannot_change_an_earlier_review(tmp_path):
    prior = entry(tmp_path, 7, "25.2")
    revision = entry(tmp_path, 7, "26.1", name="revision.json")
    expected = select_review([prior], as_of=CLOCK)
    future = "2026-12-08T02:00:00Z"
    recapture = prior | {"observed": prior["observed"] | {"retrieved_at": future}}
    changed = revision | {"normals": revision["normals"] | {"retrieved_at": future}}
    assert select_review([prior, recapture], as_of=CLOCK) == expected
    assert select_review([changed, prior], as_of=CLOCK) == expected
    assert select_review([changed, prior], as_of=datetime.fromisoformat(future))["selected"] is None
    unrelated = recapture | {"observed":recapture["observed"] | {"url":"https://example.invalid/"}}
    assert select_review([unrelated, prior], as_of=CLOCK) == expected


@pytest.mark.parametrize(("prior_low", "winner"), [("26.3", "2026-12-06"), ("25.5", "2026-12-07")])
def test_larger_excess_wins_and_the_newer_date_breaks_a_tie(tmp_path, prior_low, winner):
    earlier = entry(tmp_path, 6, prior_low)
    later = entry(tmp_path, 7, "25.2")
    assert select_review([later, earlier], as_of=CLOCK)["selected"]["day"] == winner


def test_digest_url_cutoff_and_a_nonpositive_comparison_remain_held(tmp_path):
    capture = entry(tmp_path, 7, "20.8")
    assert select_review([capture], as_of=CLOCK)["days"][0]["reason"] == "hko_review_low_not_above_normal_high"
    valid = entry(tmp_path, 7, "25.2")
    expired = datetime.fromisoformat("2026-12-09T04:15:00Z")
    assert select_review([valid], as_of=expired)["days"][0]["reason"] == "hko_review_expired"
    early = datetime.fromisoformat("2026-12-08T00:44:59Z")
    assert select_review([valid], as_of=early)["days"][0]["reason"] == "hko_review_capture_after_as_of"
    bad_url = valid | {"observed": valid["observed"] | {"url":"https://example.invalid/"}}
    assert select_review([bad_url], as_of=CLOCK)["days"][0]["reason"] == "hko_review_capture_url"
    bad_digest = valid | {"observed": valid["observed"] | {"sha256":"0"*64}}
    assert select_review([bad_digest], as_of=CLOCK)["days"][0]["reason"] == "hko_review_capture_digest"


def test_retaining_requires_local_preview_before_resolving_any_source(monkeypatch):
    monkeypatch.setattr("scripts.hko_warm_low_review.safe_environment", lambda: None)
    authority = SimpleNamespace(environment="production")
    with pytest.raises(ValueError, match="hko_review_local_only"):
        retain_review(authority, [], expected_selection=("2026-12-07", "0"*64, "0"*64),
                      expected_head=None, operation_id=str(uuid4()), clock=lambda: CLOCK)
