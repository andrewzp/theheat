"""Refusals and identity checks for the official daily-area summary."""

from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from html import escape
import json

import pytest

from src.data import eccc_daily_records as area

ISSUED = datetime.fromisoformat("2026-12-16T07:42:00+00:00")
NOW = ISSUED + timedelta(hours=1)
ISSUE = area.BulletinRef(
    "https://dd.weather.gc.ca/20261216/WXO-DD/bulletins/alphanumeric/20261216/AW/CWHX/07/AWCN14_CWHX_160742___7",
    ISSUED,
)
IDENTITY = "20261216.AW.CWHX.07.AWCN14_CWHX_160742___7"
ROW = {
    "type": "Feature",
    "id": IDENTITY,
    "properties": {
        "identifier": IDENTITY, "datetime": "2026-12-16T07:42", "type": "AW",
        "ttaaii": "AWCN14", "issuer_code": "CWHX", "url": ISSUE.url,
    },
}
BODY = b"""AWCN14 CWHX 160742
WEATHER SUMMARY
FOR NEW BRUNSWICK
ISSUED BY ENVIRONMENT CANADA
AT 3:42 A.M. AST WEDNESDAY 16 DECEMBER 2026.

DISCUSSION.

THE FOLLOWING AREAS SET A DAILY MAXIMUM TEMPERATURE RECORD ON
DECEMBER 15, 2026 (TEMPERATURE VALUES GIVEN IN DEGREES CELSIUS):

PINE BAY AREA (PINE BAY EAST)
NEW RECORD OF 10.1
OLD RECORD OF 7.3 SET IN 1960
RECORDS IN THIS AREA HAVE BEEN KEPT SINCE 1901

FOG (NATIONAL PARK) AREA (FOG POINT (EAST) CS)
NEW RECORD OF 12.5
OLD RECORD OF 9.9 SET IN 2017
RECORDS IN THIS AREA HAVE BEEN KEPT SINCE 1950

NOTE: THE TEMPERATURE RECORDS REPORTED HERE HAVE BEEN DERIVED FROM A
SELECTION OF HISTORICAL STATIONS IN EACH GEOGRAPHIC AREA THAT WERE
ACTIVE DURING THE PERIOD OF RECORD.

PLEASE NOTE THAT THIS SUMMARY MAY CONTAIN PRELIMINARY OR UNOFFICIAL
INFORMATION AND DOES NOT CONSTITUTE A COMPLETE OR FINAL REPORT.

END/ASPC
"""


def index(*rows: dict) -> bytes:
    return json.dumps({
        "type": "FeatureCollection", "numberMatched": len(rows),
        "numberReturned": len(rows), "features": list(rows),
    }).encode()


def test_one_exact_issue_reports_distinct_area_and_station_identity():
    ref = area.current_reference(index(ROW, ROW), now=NOW)
    result = area.parse_summary(BODY, ref, now=NOW)
    assert result.response_sha256 == sha256(BODY).hexdigest()
    assert result.observed_on.isoformat() == "2026-12-15"
    assert result.records[0] == area.AreaRecord(
        "PINE BAY", "PINE BAY EAST", Decimal("10.1"), Decimal("7.3"), 1960, 1901,
    )
    assert result.records[1].area == "FOG (NATIONAL PARK)"
    assert result.records[1].station == "FOG POINT (EAST) CS"


@pytest.mark.parametrize(("needle", "wrong", "reason"), (
    (b"3:42 A.M. AST", b"3:41 A.M. AST", "province_or_issue_changed"),
    (b"NEW BRUNSWICK", b"NOVA SCOTIA", "province_or_issue_changed"),
    (b"DAILY MAXIMUM", b"DAILY MINIMUM", "daily_area_scope_changed"),
    (b"DECEMBER 15, 2026", b"DECEMBER 16, 2026", "daily_area_scope_changed"),
    (b"CELSIUS", b"FAHRENHEIT", "daily_area_scope_changed"),
    (b"MAY CONTAIN PRELIMINARY", b"CONTAINS FINAL", "daily_area_scope_changed"),
    (b"7.3 SET IN 1960", b"10.2 SET IN 1960", "daily_record_values_invalid"),
    (b"7.3 SET IN 1960", b"7.3 SET IN 1899", "daily_record_values_invalid"),
    (b"FOG (NATIONAL PARK) AREA", b"PINE BAY AREA", "duplicate_area"),
    (b"OLD RECORD OF 7.3 SET IN 1960\n", b"", "daily_record_row_changed"),
))
def test_unknown_or_inconsistent_bulletin_holds(needle, wrong, reason):
    with pytest.raises(area.SummaryHeld, match=f"eccc_{reason}"):
        area.parse_summary(BODY.replace(needle, wrong), ISSUE, now=NOW)


def test_foreign_archive_stale_issue_and_partial_index_hold():
    redirect = replace(ISSUE, url=ISSUE.url.replace("dd.weather.gc.ca", "example.com"))
    with pytest.raises(area.SummaryHeld, match="eccc_bulletin_url_changed"):
        area.parse_summary(BODY, redirect, now=NOW)
    with pytest.raises(area.SummaryHeld, match="eccc_no_current_issue"):
        area.current_reference(index(ROW), now=ISSUED + area.MAX_AGE + timedelta(seconds=1))
    with pytest.raises(area.SummaryHeld, match="eccc_index_incomplete"):
        incomplete = json.loads(index(ROW))
        incomplete["numberMatched"] += 1
        area.current_reference(json.dumps(incomplete).encode(), now=NOW)


def test_conflicting_current_archives_hold_without_choosing_a_winner():
    other_id = IDENTITY.removesuffix("7") + "8"
    other = dict(ROW, id=other_id, properties={
        **ROW["properties"], "identifier": other_id,
        "url": ISSUE.url.removesuffix("7") + "8",
    })
    for rows in ((ROW, other), (other, ROW)):
        with pytest.raises(area.SummaryHeld, match="eccc_conflicting_issues"):
            area.current_reference(index(*rows), now=NOW)


@pytest.mark.parametrize(("status", "body", "hold"), (
    (200, BODY, None),
    (302, BODY, "eccc_source_status_invalid"),
    (200, b"X" * (area.MAX_BYTES + 1), "eccc_read_limit"),
), ids=("current", "redirect", "too-large"))
def test_fetch_uses_only_pinned_requests_under_shared_bounds(monkeypatch, status, body, hold):
    from urllib.parse import parse_qs, urlsplit

    import requests

    from src.data import _bulletin_http
    from tests.live_content_harness import _reply, trap_network

    calls = []

    def fake(_adapter, request, **options):
        calls.append((request.url, options))
        assert request.method == "GET" and "authorization" not in request.headers
        if request.url.startswith(area.INDEX_URL + "?"):
            return _reply(request, 200, index(ROW), {"content-type": "application/geo+json"})
        assert request.url == ISSUE.url
        response = _reply(request, status, body, {"location": "https://example.invalid/"})
        del response.headers["Content-Type"]
        return response

    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", fake)
    trap_network(monkeypatch.setattr)
    if hold is None:
        assert area.fetch_archive_summary(lambda: NOW).bulletin == ISSUE
    else:
        with pytest.raises(area.SummaryHeld, match=hold):
            area.fetch_archive_summary(lambda: NOW)
    (first_url, first), (second_url, second) = calls
    assert first_url.split("?")[0] == area.INDEX_URL and second_url == ISSUE.url
    assert parse_qs(urlsplit(first_url).query)["filter"] == ["properties.ttaaii = 'AWCN14' AND properties.issuer_code = 'CWHX'"]
    assert 0 < second["timeout"] <= first["timeout"] <= area.READ_SECONDS


def test_tied_record_stays_out_of_broken_record_count():
    mixed = BODY.replace(b"SET A DAILY", b"SET OR TIED A DAILY")
    mixed = mixed.replace(b"NEW RECORD OF 12.5\nOLD RECORD OF 9.9 SET IN 2017", b"TIED RECORD OF 9.9 SET IN 2017")
    result = area.parse_summary(mixed, ISSUE, now=NOW)
    assert len(result.records) == 2
    assert result.records[1].current_c == result.records[1].prior_c == Decimal("9.9")
    assert result.broken_records == result.records[:1]
    with pytest.raises(area.SummaryHeld, match="eccc_daily_record_row_changed"):
        area.parse_summary(mixed.replace(b"SET OR TIED A DAILY", b"SET A DAILY"), ISSUE, now=NOW)



def public_page(payload: bytes, mobile: bytes | None = None) -> bytes:
    def layout(data: bytes) -> str:
        code, body = data.decode("ascii").split("\n", 1)
        return (f'<div><!--{code}--><strong>AWCN14 CWHX</strong>'
                f'<pre class="bulletintext">{escape(body)}</pre></div>')

    return (f'<section id="NB"><div class="hidden-xs"><h2>NEW BRUNSWICK</h2>{layout(payload)}</div>'
            f'<div class="hidden-sm hidden-md hidden-lg"><summary>New Brunswick</summary>{layout(mobile if mobile is not None else payload)}</div>'
            '</section><section id="NS"><p>Another region</p></section>').encode()


def test_public_summary_matches_archival_facts_and_keeps_its_own_identity():
    summary = area.parse_public_summary(public_page(BODY.splitlines()[0] + b"\n" + BODY.split(b"\n", 1)[1].title(), BODY), now=NOW)
    archive = area.parse_summary(BODY, ISSUE, now=NOW)
    assert summary.bulletin == area.BulletinRef(area.ECCC_SUMMARY_URL, ISSUE.issued_at)
    assert summary.observed_on == archive.observed_on and summary.records == archive.records
    assert summary.response_sha256 == sha256(BODY.rstrip()).hexdigest()


@pytest.mark.parametrize("case", ["duplicate-province", "different-copies", "old-issue", "foreign-region",
                                 "inert", "nonnumeric-time", "nested-markup", "dangling-heading"])
def test_ambiguous_public_summary_refuses(case):
    html = public_page(BODY)
    now = NOW
    if case == "duplicate-province":
        html *= 2
    elif case == "different-copies":
        html = public_page(BODY, BODY.replace(b"12.5", b"12.6"))
    elif case == "old-issue":
        now = ISSUE.issued_at + area.MAX_AGE + timedelta(seconds=1)
    elif case == "foreign-region":
        html = html.replace(b'id="NB"', b'id="AB"')
    elif case == "inert":
        html = b"<template>" + html + b"</template>"
    elif case == "nonnumeric-time":
        html = html.replace(b"160742", b"162542")
    elif case == "nested-markup":
        html = html.replace(b"NEW RECORD OF", b"<em>NEW RECORD OF</em>")
    else:
        html = html.replace(b'</section><section id="NS">', b'<!--AWCN14 CWHX 170000--></section><section id="NS">')
    with pytest.raises(area.SummaryHeld):
        area.parse_public_summary(html, now=now)


@pytest.mark.parametrize("status", [200, 302])
def test_public_summary_uses_one_fixed_request_without_archive_fallback(monkeypatch, status):
    import requests

    from src.data import _bulletin_http
    from tests.live_content_harness import _reply, trap_network

    seen = []
    def fake(_adapter, request, **options):
        seen.append(request.url)
        assert request.method == "GET" and "authorization" not in request.headers
        assert request.url == area.ECCC_SUMMARY_URL
        return _reply(request, status, public_page(BODY),
                      {"content-type": "text/html", "location": "https://example.invalid/"})

    monkeypatch.setattr(_bulletin_http, "_request_page", _bulletin_http._request_inprocess)
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", fake)
    trap_network(monkeypatch.setattr)
    if status == 200:
        assert area.fetch_summary(lambda: NOW).bulletin.url == area.ECCC_SUMMARY_URL
    else:
        with pytest.raises(area.SummaryHeld, match="eccc_source_status_invalid"):
            area.fetch_summary(lambda: NOW)
    assert seen == [area.ECCC_SUMMARY_URL]



def test_the_official_empty_page_is_distinct_from_a_missing_or_changed_layout():
    empty = b"<p>No weather summaries at this time.</p>"
    html = (b'<section id="NB"><div class="hidden-xs"><h2>NEW BRUNSWICK</h2>' + empty
            + b'</div><div class="hidden-sm hidden-md hidden-lg"><summary>New Brunswick</summary>' + empty + b"</div></section>")
    with pytest.raises(area.SummaryHeld, match="^eccc_no_public_summary$"):
        area.parse_public_summary(html, now=NOW)
    with pytest.raises(area.SummaryHeld, match="^eccc_public_summary_copies_disagree$"):
        area.parse_public_summary(html.replace(empty, b"", 1), now=NOW)



@pytest.mark.parametrize(("old", "new"), [
    (b'<section id="NB">', b'<section id="NB" hidden>'),
    (b'<section id="NB">', b'<section id="NB" style="display: none">'),
    (b'<section id="NB">', b'<div aria-hidden="true"><section id="NB">'),
    (b'<div class="hidden-xs">', b'<div class="hidden-xs" hidden>'),
    (b'<div class="hidden-xs">', b'<div class="hidden" class="hidden-xs">'),
    (b'</h2><div>', b'</h2><h3>AWCN14 CWHX CORRECTED AND WITHDRAWN</h3><div>'),
    (b'</h2><div>', b'</h2>CORRECTED AND WITHDRAWN<div>'),
    (b'<h2>NEW BRUNSWICK</h2>', b'<h2>ALBERTA</h2>'),
    (b'<summary>New Brunswick</summary>', b'<summary>Alberta</summary>'),
    (b'<strong>AWCN14 CWHX</strong>', b'<strong>AWCN14 CWHX CORRECTED AND WITHDRAWN</strong>'),
])
def test_public_summary_refuses_hidden_or_relabeled_presentation(old, new):
    html = public_page(BODY)
    assert old in html
    with pytest.raises(area.SummaryHeld, match="eccc_public_summary_(markup|province|product)_changed"):
        area.parse_public_summary(html.replace(old, new, 1), now=NOW)
