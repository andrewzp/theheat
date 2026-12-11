"""The selected FEWS NET finding never borrows claims from a different report section."""
import pytest

from src.commands import retain_fews_seasonal as fews
from src.storage.retained_reports import ReportError


def report():
    edition = '<fews-anchor-nav-info-box report-type="Special Report" coverage-period="December 2, 2026">'
    paragraph = (f'<p>Invented control. The June to September 2026 season was among the '
                 f'<a href="{fews.RANK_MAP}"><u>{fews.RANK_TEXT}</u></a> across unimodal East Africa, '
                 f'with {fews.FOOTPRINT_TEXT}, and elsewhere.</p>')
    return (f'<link rel="canonical" href="{fews.SOURCE}">{edition}</fews-anchor-nav-info-box>'
            f'<div id="{fews.ANNEX}"><div>{paragraph}</div></div>'
            '<div><p>Invented out-of-scope forecast.</p></div>').encode()


def test_finding_preserves_linked_rank_and_scope():
    value = fews.extract_finding(report())
    assert fews.RANK_TEXT in value and fews.FOOTPRINT_TEXT in value
    assert "forecast" not in value


@pytest.mark.parametrize(("old", "new", "code"), [
    ("December 2, 2026", "December 1, 2026", "fews_edition_changed"),
    (fews.SOURCE, fews.SOURCE + "/print", "fews_edition_changed"),
    (fews.ANNEX, "forecast-outlook", "fews_annex_ambiguous"),
    (fews.RANK_MAP, fews.RANK_MAP.replace("/observed/", "/with_forecast/"), "fews_observed_finding_changed"),
    (fews.RANK_TEXT, "driest in the 45-year record", "fews_observed_finding_changed"),
    (fews.FOOTPRINT_TEXT, "record-low rainfall across all of South Sudan", "fews_observed_finding_changed"),
    ("with record-low rainfall", "without record-low rainfall", "fews_observed_finding_changed"),
    (fews.RANK_TEXT, f"<script>{fews.RANK_TEXT}</script>", "fews_observed_finding_changed"),
])
def test_changed_source_shape_or_finding_holds(old, new, code):
    with pytest.raises(ReportError, match=code):
        fews.extract_finding(report().replace(old.encode(), new.encode()))


def test_same_rank_url_linked_to_different_text_is_refused():
    before, after = report().split(b" across unimodal", 1)
    changed = before.replace(b"<u>", b"").replace(b"</u>", b"").replace(
        fews.RANK_TEXT.encode() + b"</a>", b"rank overview</a> " + fews.RANK_TEXT.encode())
    with pytest.raises(ReportError, match="fews_observed_finding_changed"):
        fews.extract_finding(changed + b" across unimodal" + after)
