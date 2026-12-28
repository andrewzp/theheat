"""JMA daily evidence and schedule-to-X coverage using invented responses."""

import base64
import csv
from dataclasses import replace
from datetime import date, timedelta
import io
import json
from urllib.parse import urlsplit

import pytest

from src.data import _bulletin_http as http, jma_snow as snow
from src.editorial import jma_snow_story as story
from src.editorial.revisions import approval_is_current, revoke_approval
from src.media import jma_snow_card as card
from src.orchestrator.sources.jma_snow_records import run_jma_snow_records
from src.posting.outbox_outcome import delivery_identity
from tests import live_content_harness as h
from tests.test_rainfall_grid_pipeline import (
    NOW, collect, enabled, grid_world, ordinary_grid_world, send,  # noqa: F401
)

DAY = NOW.astimezone(snow.LOCAL).date() - timedelta(days=1)
SITE = "11111"
ROW = [
    SITE, "架空県", "雪野（ユキノ）", "", *DAY.strftime("%Y %m %d").split(), "", "", "", "",
    "35", "8", "24", "00", "8", str(DAY.month), "0", "55", "8", "2020", "01", "12",
    "22", "8", "2019", f"{DAY.month:02d}", "12", "2009",
]
CATALOG = json.dumps({SITE: {"kjName": "雪野", "enName": "Yukino"}}, ensure_ascii=False).encode()


def bulletin(*rows, header=None):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(snow._header(DAY, "観測時刻") if header is None else header)
    writer.writerows(rows or (ROW,))
    return output.getvalue().encode("cp932")


def records(bulletin_bytes=None, catalog=CATALOG):
    payload = bulletin() if bulletin_bytes is None else bulletin_bytes
    return snow._qualified(payload, catalog, snow._rows(payload, DAY))


def annual_record_row():
    row = ROW.copy()
    row[11] = "65"
    row[16] = "13"
    row[21] = f"{(DAY.month % 12) + 1:02d}"
    return row


def test_annual_record_flag_retains_the_same_month_comparison():
    [record] = records(bulletin(annual_record_row()))
    assert (record.snowfall_cm, record.previous_cm) == (65, 22)
    text = story.body(record)
    assert "43 cm above" in text and "before this winter" in text
    assert story.claims_hold(text, story.build_bundle(record)) is None
    assert story.claims_hold(text.replace("before this winter", "of all time"), story.build_bundle(record))


@pytest.mark.parametrize(("index", "value"), [
    (18, "70"), (18, "10"), (19, "4"), (20, "2008"), (21, "13"), (22, "32"),
])
def test_annual_record_requires_a_consistent_good_quality_older_annual_comparator(index, value):
    row = annual_record_row()
    row[index] = value
    assert records(bulletin(row)) == []


def test_annual_record_rejects_a_comparator_from_the_current_snow_season():
    row = annual_record_row()
    winter_start = date(DAY.year - (DAY.month < 8), 8, 1)
    row[20:23] = winter_start.isoformat().split("-")
    assert records(bulletin(row)) == []


def test_annual_record_rejects_a_monthly_comparator_disproved_by_the_annual_row():
    row = annual_record_row()
    row[21] = f"{DAY.month:02d}"
    assert records(bulletin(row)) == []


def test_completed_snowfall_retains_previous_winter_month_and_local_end():
    [record] = records()
    assert record.station_name == "Yukino"
    assert record.ended_at.strftime("%H:%M %z") == "00:00 +0900"
    assert record.ended_at.date() == DAY + timedelta(days=1)
    assert (record.snowfall_cm, record.previous_cm, record.since_year) == (35, 22, 2009)
    bundle = story.build_bundle(record)
    png, alt = card.render(bundle.to_dict())
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert all(label in alt for label in ("35 cm", "22 cm", "from zero", record.url))
    text = story.body(record)
    assert "13 cm above" in text and "before this winter" in text
    assert story.claims_hold(text, bundle) is None
    assert story.claims_hold(text.replace("24 hours", "12 hours"), bundle)
    assert story.claims_hold(text.replace("before this winter", "of all time"), bundle)
    payload = bundle.to_dict()
    payload["country"] = "US"
    assert story.claims_hold(text, payload) == "jma_snow_bundle_invalid"


@pytest.mark.parametrize(("index", "value"), [
    (11, "23"), (12, "4"), (13, "00"), (14, "15"), (15, "4"), (16, "13"),
    (17, "1"), (23, "31"), (24, "4"), (25, str(DAY.year)), (26, "01"), (28, "2020"),
])
def test_withhold_weak_or_mislabeled_comparisons(index, value):
    row = ROW.copy()
    row[index] = value
    assert records(bulletin(row)) == []


def test_table_rejects_wrong_day_bad_header_and_duplicate_station():
    row = ROW.copy()
    row[6] = f"{(DAY - timedelta(days=1)).day:02d}"
    with pytest.raises(snow.SnowHeld, match="incomplete_or_wrong_day"):
        records(bulletin(row))
    header = snow._header(DAY, "観測時刻")
    header[11] = "積雪の深さ"
    with pytest.raises(snow.SnowHeld, match="schema_changed"):
        records(bulletin(header=header))
    with pytest.raises(snow.SnowHeld, match="station_identity_invalid"):
        records(bulletin(ROW, ROW))
    elapsed = ROW.copy()
    elapsed[7:9] = ["23", "00"]
    with pytest.raises(snow.SnowHeld, match="incomplete_or_wrong_day"):
        records(bulletin(elapsed, header=snow._header(DAY, "現在時刻")))


def test_source_contract_keeps_released_inventory_bytes():
    from hashlib import sha256

    from src.data.source_product_contracts import JMA_SNOW_CONTRACT_SCHEMA, RIVER_OBSERVED_SCHEMA, product_contract_document

    previous = product_contract_document(schema=RIVER_OBSERVED_SCHEMA)
    encoded = json.dumps(previous, sort_keys=True, separators=(",", ":")).encode()
    assert sha256(encoded).hexdigest() == "27277f4993aefad913b372be0fc1a9e374f01033b689aefb44bc0ee53f1432b7"
    current = product_contract_document(schema=JMA_SNOW_CONTRACT_SCHEMA)
    assert [row for row in current["adapters"] if row["source_id"] != story.SOURCE] == previous["adapters"]
    assert [row for row in current["products"] if row["source_id"] != story.SOURCE] == previous["products"]
    [new] = [row for row in current["products"] if row["source_id"] == story.SOURCE]
    assert new["product_id"] == "jma_snow_records.amedas_24h_snowfall"
    assert new["data_kind"] == "observed_station" and not new["claim_permission_granted"]


def test_catalog_join_rejects_changed_or_ambiguous_place():
    assert records(catalog=b'{"11111":{"kjName":"Wrong","enName":"Yukino"}}') == []
    roster = json.loads(CATALOG)
    roster["22222"] = {"enName": "YUKINO"}
    assert records(catalog=json.dumps(roster, ensure_ascii=False).encode()) == []
    with pytest.raises(snow.SnowHeld, match="catalog_invalid"):
        records(catalog=b'{"11111":{}, "11111":{}}')


@pytest.mark.parametrize(("url", "media_type", "limit"), [
    ("https://else.invalid/snd24h1116.csv", "text/csv", 80 * 1024),
    (http.JMA_SNOW_BASE + "/snd12h1116.csv", "text/csv", 80 * 1024),
    (http.JMA_SNOW_BASE + "/snd24h1116.csv?other=1", "text/csv", 80 * 1024),
    (http.JMA_SNOW_BASE + "/snd24h1116.csv", "text/csv", 81 * 1024),
    (http.JMA_STATION_CATALOG, "text/plain", 150 * 1024),
    (http.JMA_STATION_CATALOG, "application/json", 241 * 1024),
])
def test_read_scope_stays_bounded(url, media_type, limit):
    with pytest.raises(http.BulletinReadError):
        http._validate(url, media_type, limit, None)


@pytest.mark.parametrize("case", [
    "published", "annual_record", "disabled", "manual", "changed_before_writer", "changed_before_sender",
    "changed_during_upload", "revoked_after_alt", "overlap_added_after_alt", "disabled_during_upload", "missing_graphic",
])
def test_real_schedule_checks_and_x_chart_delivery(monkeypatch, ordinary_grid_world, case):  # noqa: F811
    transport, state, _, models, module = ordinary_grid_world
    for key, value in {
        "THEHEAT_TRIAGE_ENABLED": "1", "THEHEAT_PORTFOLIO_SELECTION": "0",
        "THEHEAT_CONCURRENT_SOURCES": "1" if case == "published" else "0",
        "THEHEAT_WRITER_SAMPLES": "2", story.FLAG: "0" if case == "disabled" else "1",
    }.items():
        monkeypatch.setenv(key, value)
    if case == "manual":
        monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setattr(module, "run_jma_snow_records", run_jma_snow_records)
    monkeypatch.setattr(module, "run_gpm_imerg", lambda *args: None)
    monkeypatch.setattr(http, "_request_page", http._request_inprocess)
    row = annual_record_row() if case == "annual_record" else ROW
    current = bulletin(row)
    [record] = records(current)
    bundle = story.build_bundle(record)
    text = story.body(record)
    png, alt = card.render(bundle.to_dict())
    delivery = delivery_identity(text, png, alt)
    models.copies[story.KIND] = text
    changed = row.copy()
    changed[11] = str(int(row[11]) + 1)
    source_reads, media_calls = [], []
    original_send = transport.send

    def send_fixture(adapter, request, **options):
        nonlocal current
        url = urlsplit(request.url)
        if request.url == record.url:
            source_reads.append("bulletin")
            if case == "changed_before_writer" and source_reads.count("bulletin") > 1:
                current = bulletin(changed)
            return h._reply(request, 200, current, {"content-type": "text/csv"})
        if request.url == http.JMA_STATION_CATALOG:
            source_reads.append("catalog")
            return h._reply(request, 200, CATALOG, {"content-type": "application/json"})
        if request.url in ("https://api.x.com/2/media/upload", "https://api.x.com/2/media/metadata", h.X_CREATE):
            phase = url.path.rsplit("/", 1)[1]
            media_calls.append(phase)
            submitted = json.loads(transport.gist["state.json"])["publish_ledger"][bundle.event_id]
            assert submitted["phase"] == "submitted" and submitted["delivery_identity"] == delivery
            payload = json.loads(request.body)
            if phase == "upload":
                assert base64.b64decode(payload["media"], validate=True) == png
                if case == "changed_during_upload":
                    current = bulletin(changed)
                if case == "disabled_during_upload":
                    monkeypatch.setenv(story.FLAG, "0")
                return h._reply(request, 200, json.dumps({"data": {"id": "98765", "size": len(png)}}).encode())
            if phase == "metadata":
                assert payload == {"id": "98765", "metadata": {"alt_text": {"text": alt}}}
                if case in {"revoked_after_alt", "overlap_added_after_alt"}:
                    stored = json.loads(transport.gist["state.json"])
                    if case == "revoked_after_alt":
                        revoke_approval(stored["drafts"][0])
                    else:
                        competing = story.build_bundle(replace(record, station_id="22222", station_name="Shiroyuki"))
                        stored["drafts"].append({"id": "invented-competing-draft", "type": story.KIND,
                            "event_id": competing.event_id, "status": "pending",
                            "review_context": {"two_bot": {"bundle": competing.to_dict()}}})
                    transport.gist["state.json"] = json.dumps(stored)
                return h._reply(request, 200, b'{"data":{"id":"98765"}}')
            assert payload == {"text": text, "media": {"media_ids": ["98765"]}}
        return original_send(adapter, request, **options)

    monkeypatch.setattr(transport, "send", send_fixture)
    assert collect(ordinary_grid_world) is state
    if case in {"disabled", "manual", "changed_before_writer"}:
        assert not state["drafts"] and not models.stages() and not media_calls
        assert len(source_reads) == (4 if case == "changed_before_writer" else 0)
        return
    assert models.stages() == ["writer", "safety", "fact_check", "critic"], state.get("suppressions")
    [draft] = state["drafts"]
    assert draft["text"] == text and approval_is_current(draft, "auto")
    assert draft["review_context"][card.RECIPE] == card.prepare(bundle.to_dict(), text)
    if case == "changed_before_sender":
        current = bulletin(changed)
    if case == "missing_graphic":
        draft["review_context"].pop(card.RECIPE)
    send(monkeypatch, ordinary_grid_world)
    row = state.get("publish_ledger", {}).get(bundle.event_id, {})
    if case in {"published", "annual_record"}:
        assert media_calls == ["upload", "metadata", "tweets"], draft.get("post_error")
        assert row["phase"] == "confirmed" and draft["status"] == "posted"
        send(monkeypatch, ordinary_grid_world, at=NOW + timedelta(minutes=5))
        assert media_calls == ["upload", "metadata", "tweets"]
    else:
        assert not transport.x_posts and draft["status"] == "pending"
        if case in {"changed_during_upload", "revoked_after_alt", "overlap_added_after_alt", "disabled_during_upload"}:
            assert row["phase"] == "not_sent" and row["delivery_outcome"]["proof"] == "create_not_attempted"
            assert media_calls == (["upload"] if case == "disabled_during_upload" else ["upload", "metadata"])
        else:
            assert not media_calls
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
