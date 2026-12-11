"""Synthetic JMA shapes with no live source or provider traffic."""

from hashlib import sha256

import pytest

from src.commands import retain_jma_daily_rainfall as jma
from src.storage.retained_reports import ReportError


@pytest.fixture
def specimen():
    def html(role, title, rows):
        date_params = "&year=&month=" if role == "normal" else "&year=2026&month=11"
        query = "prec_no=85&block_no=47999" + date_params + "&day="
        page, view = jma.PAGES[role]
        def row(cells):
            return "<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"
        raw = (f'<a href="../index.php?{query}&view={view}">Index</a>'
               f"<h1>{title}</h1><h3>架空（架空県）{title}</h3>"
               "<table id='tablefix1'>" + "".join(map(row, rows)) + "</table>").encode()
        url = f"https://www.data.jma.go.jp/stats/etrn/view/{page}?{query}&view={view}"
        return raw, dict(source_url=url, sha256=sha256(raw).hexdigest(), retrieved_at="2026-11-03T00:00:00Z")

    raw, sites = {}, {}
    raw["observed"], sites["observed"] = html("observed", "2026年11月（日ごとの値）", [
        ["日", "気圧(hPa)", "降水量(mm)"], ["現地", "海面"], ["平均", "平均", "合計", "最大", "平均"],
        ["2", "1008.0", "1010.0", "160.5", "30.5", "12.5"],
    ])
    raw["rank"], sites["rank"] = html("rank", "観測史上1～10位の値（11月としての値）", [
        ["要素名／順位", "1位", "2位"],
        ["日降水量 (mm)", "160.5<br>(2026/11/2)", "101.0<br>(1950/11/3)",
         *(["45.5<br>(1951/11/3)"] * 8), "1890/11<br>2026/11"],
        ["月最大24時間降水量 (mm)", "161.0"],
        ["月降水量の多い方から (mm)", "203.5 ]"],
    ])
    raw["normal"], sites["normal"] = html("normal", "平年値（年・月ごとの値）", [
        ["要素", "気圧", "降水量"], ["現地平均 (hPa)", "海面平均 (hPa)", "合計 (mm)"],
        ["統計期間", "1991～ 2020", "1991～ 2020", "1991～ 2020"],
        ["資料年数", "30", "30", "30"], ["11月", "1010.0", "1020.0", "72.5"],
    ])
    return raw, dict(station_code="47999", prefecture_code="85", observation_date="2026-11-02", pages=sites)


class NoWrites:
    def retain_artifact(self, *args, **kwargs):
        pytest.fail("An invalid three-page capture reached its first write")


@pytest.mark.parametrize(("role", "before", "after", "code"), [
    ("observed", "160.5", "160.0", "jma_rank_disagreement"),
    ("observed", "合計", "最大", "jma_daily_column_changed"),
    ("rank", "(1950/11/3)", "(1950/10/3)", "jma_rank_disagreement"),
    ("rank", "1890/11", "1970/11", "jma_rank_disagreement"),
    ("rank", "101.0<br>", "101.0 ]<br>", "jma_rank_quality"),
    ("rank", "日降水量 (mm)", "月最大24時間降水量 (mm)", "jma_row_unavailable"),
    ("rank", "<h1>観測史上1～10位の値（11月としての値）", "<h1>観測史上1～10位の値（12月としての値）", "jma_rank_scope_changed"),
    ("normal", "72.5", "72.5 )", "jma_normal_unqualified"),
    ("normal", ">30</td></tr>", ">29</td></tr>", "jma_normal_unqualified"),
    ("normal", "架空県", "他地域", "jma_capture_station_changed"),
    ("normal", "block_no=47999", "block_no=47998", "jma_capture_station_changed"),
])
def test_mixed_tables_refuse_before_writing(specimen, role, before, after, code):
    raw, capture = specimen
    raw[role] = raw[role].replace(before.encode(), after.encode(), 1)
    capture["pages"][role]["sha256"] = sha256(raw[role]).hexdigest()
    with pytest.raises(ReportError, match=code):
        jma.retain(NoWrites(), raw, capture, expected_head=None, operation_id="unused")


@pytest.mark.parametrize(("field", "changed", "code"), [
    ("sha256", "0" * 64, "jma_capture_changed"),
    ("retrieved_at", "2026-11-02T14:59:59Z", "jma_day_incomplete"),
    ("source_url", "https://example.test/data", "jma_source_url"),
])
def test_capture_receipt_refuses_before_writing(specimen, field, changed, code):
    raw, capture = specimen
    capture["pages"]["observed"][field] = changed
    with pytest.raises(ReportError, match=code):
        jma.retain(NoWrites(), raw, capture, expected_head=None, operation_id="unused")


def test_exact_three_page_report_sets_no_claim_eligibility(specimen):
    class Session:
        def __init__(self):
            self.artifacts = {}

        def retain_artifact(self, raw, declared_sha256, metadata):
            from types import SimpleNamespace
            assert sha256(raw).hexdigest() == declared_sha256
            self.artifacts[declared_sha256] = (raw, metadata)
            return SimpleNamespace(snapshot_id=declared_sha256)

        def retain_revision(self, document, *, expected_head, operation_id):
            assert expected_head is None and operation_id == "fixture"
            return document

    raw, capture = specimen
    session = Session()
    result = jma.retain(session, raw, capture, expected_head=None, operation_id="fixture")
    assert result["lineage_id"] == "jma:47999:daily-rainfall:2026-11-02"
    assert result["reference_review"]["benchmark_eligible"] is False
    assert len(result["artifact_refs"]) == len(session.artifacts) == 6
    assert [claim["quantity"]["value"] for claim in result["claims"]] == ["160.5", "101.0", "72.5"]
    for claim in result["claims"]:
        assert claim["translation"]["status"] == "unreviewed"
        assert claim["source_review"]["status"] == "pending"
        anchor, = claim["anchors"]
        data, meta = session.artifacts[anchor["artifact_id"]]
        assert data.decode() == anchor["text"] and meta["original_artifact_id"] in session.artifacts
    assert result["claims"][0]["times"]["event_end"]["timezone"] == "Asia/Tokyo"
    assert result["claims"][1]["times"]["event_start"]["date"] == "1950-11-03"
    assert result["claims"][2]["times"]["event_start"] is None
