"""Verify the CWA edition contract before any story authority is available."""
import base64
from datetime import UTC, date, datetime, timedelta
import gzip
from hashlib import sha256
import json
from uuid import uuid4

import pytest

from src.commands import retain_cwa_taipei as intake
from src.data import cwa_capture
from src.storage.postgres_projection import SCHEMA
from src.storage.retained_reports import ReportError, RetainedReportSession
from tests.test_postgres_preview_command_ingress import cluster as cluster, database as database, preview as preview

NOW = datetime(2030, 12, 9, 6, tzinfo=UTC)
CAPTURED = "2030-12-09T04:32:01Z"
REVIEW_UNTIL = "2030-12-09T10:00:00Z"


def product():
    first = date(2030, 11, 8)
    readings = [dict(Date=(first + timedelta(days=i)).isoformat(), Maximum="27.0") for i in range(31)]
    for row in readings[-4:]:
        row["Maximum"] = "30.4"
    return dict(cwaopendata={
        "@xmlns": "urn:cwa:gov:tw:cwacommon:0.1", "datasetID": "S0001", "dataItemID": "S0001-01000",
        "status": "Actual", "scope": "Public", "msgType": "Issue", "sent": "2030-12-09T12:30:00+08:00",
        "resources": {"resource": {
            "metadata": {
                "resourceID": "S0001-01000-003", "resourceName": "中央氣象署氣候觀測_逐時_多要素氣象資料",
                "temporal": {"startTime": "2030-11-08T01:00:00+08:00", "endTime": "2030-12-09T00:00:00+08:00"},
                "statistics": {"statisticalPeriods": {"statisticalPeriod": {"periodTagName": "daily"}},
                               "weatherElement": {"tagName": "AirTemperature", "units": "˚C",
                                                  "statisticalMethods": {"statisticalMethod": [{"methodTagName": "Maximum"}]}}},
            },
            "data": {"surfaceObs": {"location": [
                {"station": {"StationID": intake.STATION, "StationName": "臺北", "StationNameEN": "Taipei"},
                 "stationObsStatistics": {"AirTemperature": {"daily": readings}}},
            ]}},
        }},
    })


def daily(document):
    return document["cwaopendata"]["resources"]["resource"]["data"]["surfaceObs"]["location"][0][
        "stationObsStatistics"]["AirTemperature"]["daily"]


def capture(doc, captured=CAPTURED):
    raw = json.dumps(doc, ensure_ascii=False).encode()
    return raw, dict(catalog_url=intake.CATALOG, download_product=intake.PRODUCT, catalog_http=200,
                     requests=[dict(host="opendata.cwa.gov.tw", status=302),
                               dict(host="cwaopendata.s3.ap-northeast-1.amazonaws.com", status=200)],
                     catalog_sha256="a" * 64, body_bytes=len(raw), body_sha256=sha256(raw).hexdigest(), completed_utc=captured)


@pytest.mark.parametrize(("change", "reason"), [
    ("double-date", "cwa_daily_date_conflict"),
    ("invalid-reading", "cwa_taipei_temperature"),
    ("incomplete", "cwa_daily_window_incomplete"),
    ("wrong-unit", "cwa_daily_maximum_contract"),
])
def test_invalid_or_unqualified_observations(change, reason):
    doc = product()
    readings = daily(doc)
    if change == "double-date":
        readings[-2]["Date"] = readings[-1]["Date"]
    elif change == "invalid-reading":
        readings[-1]["Maximum"] = "-99.0"
    elif change == "incomplete":
        readings.pop(0)
    else:
        doc["cwaopendata"]["resources"]["resource"]["metadata"]["statistics"]["weatherElement"]["units"] = "°F"
    with pytest.raises(cwa_capture.CwaCaptureError, match=reason):
        cwa_capture.taipei_window(capture(doc)[0])


def test_threshold_tie_has_no_qualifying_streak():
    doc = product()
    daily(doc)[-1]["Maximum"] = "30.0"
    _, _, high, streak = cwa_capture.taipei_window(capture(doc)[0])
    assert high == "30.0" and not streak


def test_lossless_packet_refuses_tampering_and_second_member():
    raw, _ = capture(product())
    archive = intake._encode_capture(raw, NOW)
    assert intake.recover_capture(archive) == raw
    packet = json.loads(archive)
    for changes in ({"source_sha256": "a" * 64}, {"source_bytes": 8}, {"version": True},
                    {"compressed_base64": base64.b64encode(gzip.compress(raw) + gzip.compress(b"extra")).decode()}):
        with pytest.raises(ReportError):
            intake.recover_capture(json.dumps(packet | changes).encode())


def test_report_correction_and_idempotency(preview):
    _, authority, initial, _, _, _, _ = preview
    session = RetainedReportSession(authority.projections)
    doc = product()
    raw, proof = capture(doc)
    def keep(data, receipt, head, op, cutoff=REVIEW_UNTIL):
        return intake.retain(authority, data, receipt, expected_head=head, operation_id=op,
                             review_until=cutoff, clock=lambda: NOW)
    first_op = str(uuid4())
    with pytest.raises(ReportError, match="cwa_capture_stale_or_future"):
        keep(raw, proof, None, first_op, cutoff="2030-12-09T06:00:00Z")
    first = keep(raw, proof, None, first_op)
    assert keep(raw, proof, None, first_op) == first
    head = first["report_sha256"]
    _, document = session.read_current(first["lineage_id"], head)
    first_claim, = document["claims"]
    assert first_claim["quantity"]["value"] == 4
    assert first_claim["times"]["event_end"]["date"] == "2030-12-08"
    assert first_claim["source_review"]["status"] == "pending"
    assert first["current_report"]["review_until"] == REVIEW_UNTIL
    assert intake.recover_capture(session.read_artifact(document["artifact_refs"][0])[2]) == raw
    later = "2030-12-09T05:32:01Z"
    with pytest.raises(ReportError, match="cwa_publisher_edition_not_newer"):
        keep(raw, proof | {"completed_utc": later}, head, str(uuid4()))
    daily(doc)[-1]["Maximum"] = "31.2"
    changed, changed_proof = capture(doc, later)
    with pytest.raises(ReportError, match="cwa_publisher_edition_not_newer"):
        keep(changed, changed_proof, head, str(uuid4()))
    doc["cwaopendata"]["sent"] = "2030-12-09T13:30:00+08:00"
    revised, revised_proof = capture(doc, later)
    with pytest.raises(ReportError, match="cwa_review_deadline_extended"):
        keep(revised, revised_proof, head, str(uuid4()), cutoff="2030-12-09T10:01:00Z")
    corrected_op = str(uuid4())
    revised_result = keep(revised, revised_proof, head, corrected_op)
    assert revised_result["sequence"] == 2 and revised_result["report_sha256"] != head
    assert keep(revised, revised_proof, head, corrected_op) == revised_result
    daily(doc)[-1]["Maximum"] = "29.9"
    doc["cwaopendata"]["sent"] = "2030-12-09T13:45:00+08:00"
    withdrawn, withdrawn_proof = capture(doc, "2030-12-09T05:46:00Z")
    with pytest.raises(ReportError, match="cwa_no_complete_december_streak"):
        keep(withdrawn, withdrawn_proof, None, str(uuid4()))
    withdraw_op = str(uuid4())
    removed = keep(withdrawn, withdrawn_proof, revised_result["report_sha256"], withdraw_op)
    assert removed["sequence"] == 3 and removed["current_report"] is None
    assert keep(withdrawn, withdrawn_proof, revised_result["report_sha256"], withdraw_op) == removed
    _, corrected = session.read_current(first["lineage_id"], removed["report_sha256"])
    assert corrected["claims"][0]["holds"] == ["cwa_previous_streak_withdrawn"]
    with pytest.raises(ReportError, match="report_head_changed"):
        session.read_current(first["lineage_id"], revised_result["report_sha256"])
    authority.configure_report_development(
        lambda: {"current_reports": [revised_result["current_report"]], "decision_refs": []}
    )
    unavailable, = authority.report_projection(now=NOW)["reports"]
    assert unavailable["development_status"] == "unavailable" and unavailable["claims"] == []
    assert authority.read() == (0, initial)


def test_public_reread_does_not_retain_or_renew_an_edition(preview):
    _, authority, initial, _, _, _, _ = preview
    raw, proof = capture(product())
    first = intake.retain(authority, raw, proof, expected_head=None, operation_id=str(uuid4()),
                          review_until=REVIEW_UNTIL, clock=lambda: NOW, reread_current=True)

    def version_count():
        with authority.projections._connection() as connection:
            return connection.execute(f"SELECT count(*) FROM {SCHEMA}.versions").fetchone()[0]

    versions = version_count()
    later_proof = proof | {"completed_utc": "2030-12-09T06:00:01Z"}
    reused = intake.retain(authority, raw, later_proof, expected_head=None, operation_id=str(uuid4()),
                           review_until="2030-12-09T13:00:00Z", clock=lambda: NOW + timedelta(minutes=1),
                           reread_current=True)
    assert reused["status"] == "unchanged" and reused["report_sha256"] == first["report_sha256"]
    assert reused["current_report"] == first["current_report"]
    expired = intake.retain(authority, raw, later_proof, expected_head=None, operation_id=str(uuid4()),
                            review_until="2030-12-09T13:00:00Z", clock=lambda: NOW + timedelta(hours=5),
                            reread_current=True)
    assert expired["status"] == "unchanged" and expired["current_report"] is None
    assert expired["report_sha256"] == first["report_sha256"]
    assert version_count() == versions and authority.read() == (0, initial)


def test_public_correction_retry_recovers_recorded_operation(preview):
    _, authority, initial, _, _, _, _ = preview
    doc = product()
    raw, receipt = capture(doc)

    def keep(data, proof, head, op):
        return intake.retain(authority, data, proof, expected_head=head, operation_id=op,
                             review_until=REVIEW_UNTIL, clock=lambda: NOW, reread_current=True)

    first = keep(raw, receipt, None, str(uuid4()))
    head = first["report_sha256"]
    daily(doc)[-1]["Maximum"] = "31.2"
    doc["cwaopendata"]["sent"] = "2030-12-09T13:30:00+08:00"
    updated, updated_proof = capture(doc, "2030-12-09T05:32:01Z")
    operation = str(uuid4())
    result = keep(updated, updated_proof, head, operation)
    later = updated_proof | {"completed_utc": "2030-12-09T05:34:01Z"}
    replay = keep(updated, later, head, operation)
    assert replay["sequence"] == 2 and replay["current_report"] == result["current_report"]
    assert replay["report_sha256"] == result["report_sha256"]
    with pytest.raises(ReportError, match="report_head_changed"):
        keep(updated, later, head, str(uuid4()))
    assert authority.read() == (0, initial)
