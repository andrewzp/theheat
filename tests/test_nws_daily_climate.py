"""Completed-day NWS fixtures cannot be replaced by partial readings."""
from datetime import UTC, date, datetime
from decimal import Decimal
import json

import pytest

from src.data import nws_daily_climate as daily
from src.two_bot.fact_check import local_rejection
from src.two_bot.source_links import format_source_link, source_citation


PRODUCT_ID = "e0587c97-78f7-432f-8cd6-bc0169a56509"
PARTIAL_ID = "e0587c97-78f7-432f-8cd6-bc0169a56510"
CAPTURED = "2026-09-29T09:30:00Z"
PRODUCT = """000
CDUS46 KLOX 290851
CLICMA

CLIMATE REPORT
NATIONAL WEATHER SERVICE LOS ANGELES/OXNARD
151 AM PDT TUE SEP 29 2026

...................................
...THE CAMARILLO AIRPORT CA CLIMATE SUMMARY FOR SEPTEMBER 28 2026...
CLIMATE NORMAL PERIOD: 1991 TO 2020
CLIMATE RECORD PERIOD: 1923 TO 2026

TEMPERATURE (F)
  YESTERDAY
PRECIPITATION (IN)
  YESTERDAY        2.94R         1.37 1951   0.04   2.90     0.00
  MONTH TO DATE    2.94                      0.04   2.90     0.00
  SINCE JUL 1      6.78                      1.49   5.29     7.25
  SINCE OCT 1      8.96                      1.41   7.55     4.10
  SINCE JAN 1     14.20                     10.34   3.86    11.64
SNOWFALL (IN)
  YESTERDAY       MM
$$
"""


def packet(product=PRODUCT, *, product_id=PRODUCT_ID, issuance="2026-09-29T08:51:00+00:00", **changes):
    return json.dumps(dict({
        "id": product_id, "@id": f"https://api.weather.gov/products/{product_id}",
        "wmoCollectiveId": "CDUS46", "issuingOffice": "KLOX", "issuanceTime": issuance,
        "productCode": "CLI", "productText": product,
    }, **changes)).encode()


def test_completed_reading_uses_local_day_and_exact_same_date_comparator():
    report = daily.parse_capture(packet())
    assert report.day == date(2026, 9, 28)
    assert report.previous_day == date(1951, 9, 28)
    assert report.amount == Decimal("2.94") and report.previous == Decimal("1.37")
    assert report.issue == datetime(2026, 9, 29, 8, 51, tzinfo=UTC)
    assert report.deadline == datetime(2026, 9, 30, 7, tzinfo=UTC)
    assert report.new_record


RECORD_COPY = ("Camarillo Airport recorded 2.94 inches of rain on Sept. 28, more than double the "
               "1.37-inch record for the date set in 1951, the NWS reports.")


@pytest.mark.parametrize("copy", [RECORD_COPY, RECORD_COPY.replace("for the date", "for that day"), (
    "On 28 September 2026, Camarillo Airport recorded 2.94 inches of rainfall. "
    "That beats the 1951 same-date record of 1.37 inches, the National Weather Service says."
), RECORD_COPY.replace(", more than double", " and more than doubled")])
def test_correct_copy_reaches_required_checks(copy):
    report = daily.parse_capture(packet())
    bundle = daily.observed_bundle(report, "a" * 64)
    assert local_rejection(f"{copy} {report.url}", [], bundle, {}) is None


def test_completed_day_appends_exact_public_product_before_required_checks():
    report = daily.parse_capture(packet())
    bundle = daily.observed_bundle(report, "a" * 64)
    final = format_source_link(RECORD_COPY, bundle)
    assert final == f"{RECORD_COPY}\n{report.url}"
    assert format_source_link(final, bundle) == final
    assert local_rejection(final, [], bundle, {}) is None


@pytest.mark.parametrize("form", [
    "", " {other}", " {url} {url}", " {other} {url}", " {url} extra",
    " See example.com/report {url}", " See //example.com/report {url}",
    " See beispiel。de {url}", " See www.example.com {url}",
])
def test_missing_wrong_or_extra_links_do_not_reach_required_checks(form):
    report = daily.parse_capture(packet())
    bundle = daily.observed_bundle(report, "a" * 64)
    extra = form.format(url=report.url, other="https://example.invalid/report")
    result = local_rejection(f"{RECORD_COPY}{extra}", [], bundle, {})
    assert result is not None and result.failures == ["nws_cli_daily_record_copy_scope"]


@pytest.mark.parametrize("replacement", ["https://example.invalid/", "https://api.weather.gov/products/", "?x=1", "#same"])
def test_source_citation_only_reads_the_bound_product_address(replacement):
    report = daily.parse_capture(packet())
    bundle = daily.observed_bundle(report, "a" * 64)
    bundle.raw_signal_dump["source"] = (report.url + replacement if replacement.startswith(("?", "#"))
                                       else replacement)
    bundle.current_facts.append({"label": "public_source_url", "value": report.url})
    assert source_citation(bundle) is None
    assert format_source_link(RECORD_COPY, bundle) == RECORD_COPY


@pytest.mark.parametrize("copy", [
    RECORD_COPY.replace("record for the date", "state rainfall record"),
    RECORD_COPY.replace("record for the date", "date record in California"),
    RECORD_COPY.replace("the 1.37-inch record for the date", "California’s 1.37-inch same-date record"),
    RECORD_COPY.replace("the 1.37-inch record for the date", "the county's 1.37-inch record for that day"),
    RECORD_COPY.replace("record for the date", "all-time record for the date"),
    RECORD_COPY.replace("1951", "1961"),
    RECORD_COPY.replace("Sept. 28", "Sept. 29"),
    RECORD_COPY.replace("Sept. 28", "Sept. 28, 1951").replace(" set in 1951", ""),
    RECORD_COPY.replace("2.94 inches", "1.37 inches").replace("1.37-inch", "2.94-inch"),
    RECORD_COPY.replace("2.94 inches", "-2.94 inches"),
    RECORD_COPY.replace("2.94 inches", "2.94 millimetres"),
    RECORD_COPY.replace("1.37-inch ", ""),
    RECORD_COPY.replace("more than double", "triple"),
    RECORD_COPY.replace("more than double", "nearly double"),
    ("Camarillo Airport got 2.94 inches of rain Sep. 28. That nearly tripled the "
     "1.37-inch record for that day set in 1951, NWS says."),
    RECORD_COPY.replace("more than double", "four times"),
    RECORD_COPY.replace("more than double", "threefold"),
    RECORD_COPY.replace("the NWS reports.", "the NWS reports. A 5.00-inch storm total."),
    RECORD_COPY.replace("Camarillo Airport", "California"),
    RECORD_COPY.replace(", the NWS reports", ""),
])
def test_unsupported_record_copy_is_refused_before_models(copy):
    report = daily.parse_capture(packet())
    bundle = daily.observed_bundle(report, "a" * 64)
    rejection = local_rejection(f"{copy} {report.url}", [], bundle, {})
    assert rejection is not None
    assert rejection.failures == ["nws_cli_daily_record_copy_scope"]


@pytest.mark.parametrize(("token", "replacement"), [
    ("YESTERDAY        2.94R", "TODAY            2.94R"),
    ("CLIMATE NORMAL", "VALID TODAY AS OF 0500 PM LOCAL TIME.\nCLIMATE NORMAL"),
    ("CAMARILLO AIRPORT CA", "DIFFERENT AIRPORT CA"),
    ("CLICMA", "CLIOXR"),
    ("PRECIPITATION (IN)", "PRECIPITATION (MM)"),
    ("PRECIPITATION (IN)", "...THE OXNARD CA CLIMATE SUMMARY FOR SEPTEMBER 28 2026...\nPRECIPITATION (IN)"),
    ("SEPTEMBER 28 2026", "SEPTEMBER 27 2026"),
    ("151 AM PDT", "251 AM PDT"),
    ("1.37 1951", "1.37 2026"),
    ("0.00\n  MONTH TO DATE", "0.00 RETRACTED\n  MONTH TO DATE"),
    ("SNOWFALL (IN)", "PRECIPITATION (IN)\nSNOWFALL (IN)"),
    ("$$", "$$\nOTHER SCOPE"),
])
def test_partial_or_inconsistent_scope_does_not_supply_a_record(token, replacement):
    assert token in PRODUCT
    with pytest.raises(ValueError):
        daily.parse_capture(packet(PRODUCT.replace(token, replacement, 1)))


@pytest.mark.parametrize("amount", ["2.94", "1.37R", "0.00"])
def test_a_completed_day_can_explicitly_supersede_a_record_claim(amount):
    assert not daily.parse_capture(packet(PRODUCT.replace("2.94R", amount))).new_record


def test_verified_trace_retains_its_comparator_without_a_numeric_amount():
    report = daily.parse_capture(packet(PRODUCT.replace("2.94R", "T", 1)))
    assert report.trace and report.amount is None and not report.new_record
    assert report.previous == Decimal("1.37") and report.previous_day == date(1951, 9, 28)
    assert "T" in report.anchors[-1].split()
    with pytest.raises(ValueError, match="nws_cli_daily_record_unavailable"):
        daily.observed_bundle(report, "a" * 64)


@pytest.mark.parametrize("amount", ["TR", "MM"])
def test_uncertain_or_record_marked_trace_is_not_a_verified_trace(amount):
    raw = packet(PRODUCT.replace("2.94R", amount, 1))
    with pytest.raises(ValueError, match="nws_cli_precipitation_row"):
        daily.parse_capture(raw)
    report = daily.parse_capture(raw, allow_unavailable=True)
    assert not report.trace and report.amount is None and not report.new_record


def test_corrected_product_can_carry_a_missing_measurement_without_becoming_eligible():
    raw = packet(PRODUCT.replace("290851", "290851 COR").replace("2.94R", "MM"))
    report = daily.parse_capture(raw, allow_unavailable=True)
    assert not report.new_record and report.amount is None and report.day == date(2026, 9, 28)


def index_row(raw):
    row = json.loads(raw)
    del row["productText"]
    return row


def partial_packet():
    text = (PRODUCT.replace("290851", "300051").replace("151 AM", "551 PM")
            .replace("SEPTEMBER 28", "SEPTEMBER 29").replace("YESTERDAY", "TODAY")
            .replace("CLIMATE NORMAL", "VALID TODAY AS OF 0500 PM LOCAL TIME.\nCLIMATE NORMAL"))
    return packet(text, product_id=PARTIAL_ID, issuance="2026-09-30T00:51:00Z")


def install_discovery(monkeypatch, rows, products, *, index_time="2026-09-30T01:10:00Z"):
    calls = []

    def fetch(url):
        calls.append(url)
        if url == daily._INDEX_URL:
            return json.dumps({"@graph": rows}).encode(), index_time
        product = products[url]
        return product if isinstance(product, tuple) else (product, index_time)

    monkeypatch.setattr(daily, "_fetch_api_response", fetch)
    return calls


def test_current_index_respects_an_explicit_false_valued_reader(monkeypatch):
    class FixtureReader:
        def __bool__(self):
            return False

        def __call__(self, url):
            assert url == daily._INDEX_URL
            raise ValueError("fixture_reader_selected")

    monkeypatch.setattr(daily, "_fetch_api_response", lambda url: pytest.fail("unexpected default transport"))
    with pytest.raises(ValueError, match="fixture_reader_selected"):
        daily.fetch_current_completed_day(reader=FixtureReader())


def test_current_index_selects_completed_yesterday_after_newer_today_update(monkeypatch):
    complete, partial = packet(), partial_packet()
    good, newer = index_row(complete), index_row(partial)
    calls = install_discovery(monkeypatch, [good, newer, good], {good["@id"]: complete, newer["@id"]: partial})
    result, captured = daily.fetch_current_completed_day()
    assert result == complete and captured == "2026-09-30T01:10:00Z"
    assert calls == [daily._INDEX_URL, newer["@id"], good["@id"]]


def test_current_index_treats_an_unavailable_correction_as_current(monkeypatch):
    complete = packet()
    corrected = packet(
        PRODUCT.replace("290851", "291651 COR").replace("151 AM", "951 AM").replace("2.94R", "MM"),
        product_id=PARTIAL_ID, issuance="2026-09-29T16:51:00Z",
    )
    good, newer = index_row(complete), index_row(corrected)
    calls = install_discovery(monkeypatch, [good, newer], {newer["@id"]: corrected})
    result, _ = daily.fetch_current_completed_day()
    assert calls == [daily._INDEX_URL, newer["@id"]]
    assert not daily.parse_capture(result, allow_unavailable=True).new_record


@pytest.mark.parametrize("change", [
    "missing_cutoff", "wrong_date", "wrong_office", "wrong_id", "wrong_issue", "yesterday_row",
    "yesterday_in_temperature", "duplicate_today_row", "reversed_clock", "future_cutoff", "next_day",
])
def test_newer_untrustworthy_response_never_falls_back(monkeypatch, change):
    complete, partial = packet(), partial_packet()
    good, newer = index_row(complete), index_row(partial)
    value = json.loads(partial)
    replacements = {
        "missing_cutoff": ("VALID TODAY AS OF", "UNCONFIRMED AS OF"),
        "wrong_date": ("SEPTEMBER 29", "SEPTEMBER 27"),
        "wrong_office": ("LOS ANGELES/OXNARD", "SAN DIEGO"),
        "yesterday_row": ("TODAY        2.94", "YESTERDAY        2.94"),
        "yesterday_in_temperature": ("TEMPERATURE (F)\n  TODAY", "TEMPERATURE (F)\n  YESTERDAY"),
        "duplicate_today_row": ("  MONTH TO DATE", "  TODAY        4.94\n  MONTH TO DATE"),
        "future_cutoff": ("0500 PM", "0600 PM"),
    }
    if change in replacements:
        original, replacement = replacements[change]
        assert original in value["productText"]
        value["productText"] = value["productText"].replace(original, replacement)
    elif change == "wrong_id":
        value.update(id=good["id"], **{"@id": good["@id"]})
    elif change == "wrong_issue":
        value["issuanceTime"] = "2026-09-30T00:52:00Z"
    response = json.dumps(value).encode()
    if change == "reversed_clock":
        response = (response, "2026-09-30T00:59:00Z")
    if change == "next_day":
        response = (response, "2026-09-30T07:00:00Z")
    calls = install_discovery(monkeypatch, [good, newer], {newer["@id"]: response})
    with pytest.raises(ValueError):
        daily.fetch_current_completed_day()
    assert calls == [daily._INDEX_URL, newer["@id"]]


def test_receipt_clock_cannot_run_backwards_between_products(monkeypatch):
    complete, partial = packet(), partial_packet()
    good, newer = index_row(complete), index_row(partial)
    calls = install_discovery(monkeypatch, [good, newer], {
        newer["@id"]: (partial, "2026-09-30T01:12:00Z"),
        good["@id"]: (complete, "2026-09-30T01:11:00Z"),
    })
    with pytest.raises(ValueError, match="nws_cli_discovery_clock"):
        daily.fetch_current_completed_day()
    assert calls == [daily._INDEX_URL, newer["@id"], good["@id"]]


@pytest.mark.parametrize("change", ["competing_id", "conflicting_clock", "foreign_url", "future"])
def test_suspect_index_fails_before_requesting_any_product(monkeypatch, change):
    good, newer = index_row(packet()), index_row(partial_packet())
    if change == "competing_id":
        newer["issuanceTime"] = good["issuanceTime"]
    elif change == "conflicting_clock":
        newer.update(id=good["id"], **{"@id": good["@id"]})
    elif change == "foreign_url":
        newer["@id"] = "https://example.invalid/product"
    elif change == "future":
        newer["issuanceTime"] = "2026-09-30T01:11:00Z"
    calls = install_discovery(monkeypatch, [good, newer], {})
    with pytest.raises(ValueError):
        daily.fetch_current_completed_day()
    assert calls == [daily._INDEX_URL]


def test_current_index_does_not_read_an_old_local_day(monkeypatch):
    calls = install_discovery(monkeypatch, [index_row(partial_packet())], {}, index_time="2026-09-30T07:00:00Z")
    with pytest.raises(ValueError, match="nws_cli_no_completed_day"):
        daily.fetch_current_completed_day()
    assert calls == [daily._INDEX_URL]


def test_product_read_limit_does_not_fall_back_past_verified_partials(monkeypatch):
    complete = packet()
    good = index_row(complete)
    rows, products = [good], {}
    for minute in range(51, 56):
        template = json.loads(partial_packet())["productText"]
        text = template.replace("300051", f"3000{minute}").replace("551 PM", f"5{minute} PM")
        body = packet(text, product_id=f"e0587c97-78f7-432f-8cd6-bc0169a565{minute}",
                      issuance=f"2026-09-30T00:{minute}:00Z")
        row = index_row(body)
        rows.append(row)
        products[row["@id"]] = body
    calls = install_discovery(monkeypatch, rows, products)
    with pytest.raises(ValueError, match="nws_cli_no_completed_day"):
        daily.fetch_current_completed_day()
    assert calls == [daily._INDEX_URL, *(row["@id"] for row in rows[:0:-1][:4])]
