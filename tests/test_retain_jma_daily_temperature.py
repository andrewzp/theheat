"""Invented JMA station tables for the offline temperature intake."""

from hashlib import sha256

import pytest

from src.commands import retain_jma_daily_temperature as jma
from src.storage.retained_reports import ReportError


@pytest.fixture
def station_capture():
    def page(role, title, rows):
        page_name, view = jma.PAGES[role]
        period = "&year=&month=" if role == "normal" else "&year=2026&month=12"
        query = "prec_no=65&block_no=0699" + period + "&day="
        data = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
        content = (f'<a href="../index.php?{query}&view={view}">Index</a><h1>{title}</h1>'
                   f"<h3>架空（架空県）{title}</h3><table id='tablefix1'>{data}</table>").encode()
        receipt = dict(source_url=f"https://www.data.jma.go.jp/stats/etrn/view/{page_name}?{query}&view={view}",
                       sha256=sha256(content).hexdigest(), retrieved_at="2026-12-09T02:00:00Z")
        return content, receipt

    raw, sites = {}, {}
    raw["observed"], sites["observed"] = page("observed", "2026年12月（日ごとの値）", [
        ["日", "降水量", "気温"],
        ["合計 (mm)", "最大1時間", "最大10分間", "平均 (℃)", "最高", "最低"],
        ["降水量(mm)", "時分", "降水量(mm)", "時分", "気温(℃)", "時分"],
        ["8", "0.0", "0.0", "00:00", "0.0", "00:00", "13.9", "26.7", "13:39", *(["0.0"] * 6)],
    ])
    raw["rank"], sites["rank"] = page("rank", "観測史上1～10位の値（12月としての値）", [
        ["要素名／順位", "1位", "2位"],
        ["日最高気温の高い方から (℃)", "26.7<br>(2026/12/8)", "24.0<br>(2023/12/16)",
         *(["12.0"] * 8), "1979/12<br>2026/12"],
        ["日最高気温の低い方から (℃)", "5.0"],
        ["日最低気温の高い方から (℃)", "2.0"],
    ])
    raw["normal"], sites["normal"] = page("normal", "平年値（年・月ごとの値）", [
        ["要素", "気温"],
        ["平均 (℃)", "日最高 (℃)", "日最低 (℃)"],
        ["統計期間", *(["1991～ 2020"] * 11)],
        ["資料年数", *(["30"] * 11)],
        ["6月", "20.1", "24.5", "12.6", *(["0.0"] * 8)],
        ["12月", "10.0", "14.3", "6.0", *(["0.0"] * 8)],
    ])
    return raw, dict(station_code="0699", prefecture_code="65", observation_date="2026-12-08",
                     comparison_month=6, pages=sites)


class Captures:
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


def test_completed_station_record_keeps_time_normal_scope_and_review_holds(station_capture):
    raw, capture = station_capture
    saved = Captures()
    result = jma.retain(saved, raw, capture, expected_head=None, operation_id="fixture")
    assert result["lineage_id"] == "jma:65:0699:daily-temperature:2026-12-08"
    assert result["reference_review"]["benchmark_eligible"] is False
    assert len(saved.artifacts) == len(result["artifact_refs"]) == 6
    observed, prior, current, contrast = result["claims"]
    assert [claim["quantity"]["value"] for claim in result["claims"]] == ["26.7", "24.0", "14.3", "24.5"]
    assert observed["times"]["as_of"] is None
    assert "最高気温の時分 13:39 JST" in observed["anchors"][0]["text"]
    assert observed["times"]["event_end"]["date"] == "2026-12-08"
    assert prior["times"]["event_start"]["date"] == "2023-12-16"
    assert all(value is None for claim in (current, contrast) for value in claim["times"].values())
    for claim in result["claims"]:
        assert claim["source_review"]["status"] == "pending"
        assert claim["translation"]["status"] == "unreviewed"
        anchor, = claim["anchors"]
        snippet, metadata = saved.artifacts[anchor["artifact_id"]]
        assert snippet.decode() == anchor["text"]
        assert metadata["original_artifact_id"] in saved.artifacts


@pytest.mark.parametrize(("role", "old", "new", "code"), [
    ("observed", "26.7", "26.7 ]", "jma_rank_disagreement"),
    ("observed", "13:39", "24:01", "jma_observation_time"),
    ("observed", "<td>最高</td>", "<td>最低</td>", "jma_daily_column_changed"),
    ("observed", "<td>13.9</td>", "", "jma_row_layout_changed"),
    ("rank", "(2023/12/16)", "(2023/11/16)", "jma_rank_disagreement"),
    ("rank", "24.0<br>", "26.7<br>", "jma_rank_disagreement"),
    ("rank", "<td>12.0</td>", "<td colspan='2'>12.0</td>", "jma_row_layout_changed"),
    ("normal", "日最高 (℃)", "日最低 (℃)", "jma_normal_column_changed"),
    ("normal", "24.5", "24.5 )", "jma_normal_unqualified"),
    ("normal", "<td>20.1</td>", "", "jma_row_layout_changed"),
    ("normal", "<td>20.1</td>", "<td rowspan='2'>20.1</td>", "jma_row_layout_changed"),
    ("normal", "<td>6月</td>", "<td rowspan='2'>6月</td>", "jma_row_layout_changed"),
    ("normal", "block_no=0699", "block_no=0688", "jma_capture_station_changed"),
])
def test_incompatible_temperature_captures_fail_before_first_write(station_capture, role, old, new, code):
    raw, capture = station_capture
    raw[role] = raw[role].replace(old.encode(), new.encode(), 1)
    capture["pages"][role]["sha256"] = sha256(raw[role]).hexdigest()
    saved = Captures()
    with pytest.raises(ReportError, match=code):
        jma.retain(saved, raw, capture, expected_head=None, operation_id="fixture")
    assert saved.artifacts == {}


def test_local_day_and_normal_identity_are_required(station_capture):
    raw, capture = station_capture
    saved = Captures()
    capture["pages"]["observed"]["retrieved_at"] = "2026-12-08T14:59:59Z"
    with pytest.raises(ReportError, match="jma_day_incomplete"):
        jma.retain(saved, raw, capture, expected_head=None, operation_id="fixture")
    assert saved.artifacts == {}
