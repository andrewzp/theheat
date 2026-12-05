"""The captured-report CLI and the ordinary local review ingress."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
from requests import Response

from src.commands import retain_nws_rainfall as intake
from src.commands.retain_nws_rainfall import _INTAKE_LOCK_NAMESPACE, _ProductText, retain_capture
from src.commands.prepare_nws_rainfall import prepare_gauge
from src.data import ventura_beach_notice as county
from src.storage.retained_reports import ReportError, RetainedReportSession
from tests.test_nws_precipitation_summary import REPORT
from tests.test_postgres_preview_command_ingress import (
    clean_environment, cluster, database, http, preview,  # noqa: F401
)
from tests.test_postgres_preview_report_development import request


ROOT = Path(__file__).resolve().parents[1]
SOURCE = b'<main><pre class="glossaryProduct">' + REPORT.replace(b"2026", b"2020") + b"</pre></main>"
CAPTURED_AT = "2020-12-03T18:30:00Z"

API_ORIGIN = "https://api.weather.gov/products/types/RRM/locations/LOX/latest"
API_ID = "c07414d1-df1f-4c16-815d-3c88e361e541"


def api_capture(**changes):
    product = _ProductText().extract(SOURCE).decode().replace("123\n", "000\n", 1).rstrip("\n")
    return json.dumps(dict(id=API_ID, wmoCollectiveId="SRUS46", issuingOffice="KLOX", productCode="RRM",
        issuanceTime="2020-12-03T18:23:00+00:00", productText=product,
        **{"@id": f"https://api.weather.gov/products/{API_ID}"}) | changes).encode()


@pytest.mark.parametrize("changes", [
    {"issuingOffice": "KXYZ"},
    {"productCode": "PNS"},
    {"wmoCollectiveId": "SRUS91"},
    {"issuanceTime": "2020-12-03T18:20:00Z"},
    {"@id": f"https://invented.invalid/products/{API_ID}"},
    {"productText": 123},
])
def test_api_metadata_disagreement_holds_before_retention(tmp_path, changes, monkeypatch):
    from src.storage.postgres_projection import PostgresProjectionRepository

    session = RetainedReportSession(PostgresProjectionRepository(
        socket_directory=tmp_path, database="sample", user="runtime", environment="local"))
    data = api_capture(**changes)

    def unexpected(*args, **kwargs):
        pytest.fail("An invalid API product tried to enter retention")

    monkeypatch.setattr(PostgresProjectionRepository, "_connection", unexpected)
    with pytest.raises(ReportError, match="nws_capture_api"):
        retain_capture(session, data, expected_sha256=sha256(data).hexdigest(), captured_at=CAPTURED_AT,
                       source_url=API_ORIGIN)


@pytest.mark.parametrize("first_format", ["html", "api"])
def test_matching_html_and_api_issues_reuse_the_original_without_refreshing_its_clock(preview, first_format):  # noqa: F811
    _, authority, initial, _, _, _, _ = preview
    session = RetainedReportSession(authority.projections)
    payloads = {"html": (SOURCE, {}), "api": (api_capture(), {"source_url": API_ORIGIN})}
    raw, options = payloads[first_format]
    first = retain_capture(session, raw, expected_sha256=sha256(raw).hexdigest(), captured_at=CAPTURED_AT, **options)
    raw, options = payloads["api" if first_format == "html" else "html"]
    later = "2020-12-03T18:45:00Z"
    assert retain_capture(session, raw, expected_sha256=sha256(raw).hexdigest(), captured_at=later, **options) == first
    api = api_capture()
    assert retain_capture(session, api, expected_sha256=sha256(api).hexdigest(), captured_at=later,
                          source_url=API_ORIGIN) == first
    conflicts = [api.replace(b"11.41", b"12.12"), api_capture(productText=json.loads(api)["productText"] + "\nA different bulletin footer\n")]
    conflicts.append(api.replace(API_ID.encode(), b"40d93341-6dc6-411a-8356-e0fd1998297c"))
    for changed in conflicts:
        with pytest.raises(ReportError, match="nws_capture_issue_conflict"):
            retain_capture(session, changed, expected_sha256=sha256(changed).hexdigest(), captured_at=later,
                           source_url=API_ORIGIN)
    with pytest.raises(ReportError, match="nws_capture_issue_conflict"):
        retain_capture(session, api, expected_sha256=sha256(api).hexdigest(), captured_at="2020-12-03T18:29:00Z",
                       source_url=API_ORIGIN)

    _, document = session.read_current(first["lineage_id"], first["report_sha256"])
    assert document["captured_at"] == CAPTURED_AT
    _, original, original_raw = session.read_artifact(document["artifact_refs"][0])
    assert original_raw == payloads[first_format][0]
    if first_format == "api":
        assert original["metadata"]["source_url"] == API_ORIGIN
        assert original["metadata"]["media_type"] == "application/json"
    prepared = prepare_gauge(session, lineage_id=first["lineage_id"], report_sha256=first["report_sha256"],
                             gauge_name="INVENTED HILLS", now=datetime.now(UTC))
    assert prepared["bundle"]["headline_metric"]["value"] == 11.41
    assert prepared["required_checks"] == "pending" and authority.read() == (0, initial)


@pytest.mark.parametrize(("status", "response_url", "headers", "mode", "error"), [
    (200, API_ORIGIN, {}, "normal", None),
    (302, API_ORIGIN, {}, "normal", "nws_capture_api_unavailable"),
    (200, "https://invented.invalid/latest", {}, "normal", "nws_capture_api_unavailable"),
    (200, API_ORIGIN, {"Content-Type": "text/html"}, "normal", "nws_capture_api_unavailable"),
    (200, API_ORIGIN, {"Content-Encoding": "gzip"}, "normal", "nws_capture_api_unavailable"),
    (200, API_ORIGIN, {"Content-Length": "9999999"}, "normal", "nws_capture_size"),
    (200, API_ORIGIN, {"Content-Length": "1"}, "normal", "nws_capture_api_incomplete"),
    (200, API_ORIGIN, {}, "oversized", "nws_capture_api_bound"),
    (200, API_ORIGIN, {}, "slow_end", "nws_capture_api_bound"),
])
def test_latest_api_transport_attempts_one_fixed_public_request(monkeypatch, status, response_url, headers, mode, error):
    api = api_capture()
    sent = []
    ticks = iter([10, 11, 26]) if mode == "slow_end" else iter([10, 11, 12])
    monkeypatch.setattr(intake, "monotonic", lambda: next(ticks))

    class Transport:
        def __init__(self, *, max_retries):
            assert max_retries == 0

        def close(self):
            pass

        def send(self, request, **kwargs):
            sent.append((request.method, request.url, dict(request.headers), kwargs))
            response = Response()
            response.status_code, response.url = status, response_url
            response.headers.update({"Content-Type": "application/ld+json; charset=utf-8"} | headers)
            response._content = api if mode != "oversized" else b"A" * (intake._MAX_CAPTURE_BYTES + 1)
            response._content_consumed = True
            if status == 302:
                response.headers["Location"] = "https://invented.invalid/redirect"
                monkeypatch.setattr(response, "iter_content", lambda *args: pytest.fail("Read a redirect body"))
            if mode == "oversized":
                monkeypatch.setattr(intake, "monotonic", lambda: 10)
            return response

    monkeypatch.setattr(intake.requests.adapters, "HTTPAdapter", Transport)
    if error:
        with pytest.raises(ReportError, match=error):
            intake._fetch_latest_api()
    else:
        assert intake._fetch_latest_api()[0] == api
    assert sent == [("GET", API_ORIGIN, {"Accept": "application/ld+json", "Accept-Encoding": "identity",
        "User-Agent": "(theheat-bot, contact@theheat.app)"}, dict(timeout=(5, 8), stream=True, verify=True,
        cert=None, proxies={}))]


@pytest.mark.parametrize("source", [
    b"<pre>one</pre><pre>two</pre>",
    b"<pre><pre>nested</pre></pre>",
    b"<pre>unclosed",
    b"<pre>dynamic<script>bad</script></pre>",
])
def test_source_requires_one_plain_report_block(source):
    with pytest.raises(ReportError, match="nws_capture_product_markup"):
        _ProductText().extract(source)


def test_programmatic_intake_refuses_preview_repository_before_capture_parse(tmp_path):
    from src.storage.postgres_projection import PostgresProjectionRepository

    session = RetainedReportSession(PostgresProjectionRepository(
        socket_directory=tmp_path, database="sample", user="runtime", environment="preview"))
    with pytest.raises(ReportError, match="nws_capture_local_repository_required"):
        retain_capture(session, b"", expected_sha256="0"*64, captured_at=CAPTURED_AT)


def run_import(params, path):
    return subprocess.run(
        [sys.executable, "-m", "src.commands.retain_nws_rainfall", "--source", str(path),
         "--source-sha256", sha256(path.read_bytes()).hexdigest(), "--captured-at", CAPTURED_AT,
         "--socket-directory", params["host"], "--database-port", str(params["port"]),
         "--database", params["dbname"], "--user", "projection_runtime"],
        cwd=ROOT, env=clean_environment(), capture_output=True, text=True, timeout=20)


def test_retained_gauge_prepares_private_copy_and_refuses_unwarranted_revision(preview, tmp_path):  # noqa: F811
    _, authority, initial, _, _, _, params = preview
    source = tmp_path.resolve() / "capture.html"
    source.write_bytes(SOURCE)
    captured = run_import(params, source)
    assert captured.returncode == 0, captured.stderr
    receipt = json.loads(captured.stdout)["current_reports"][0]
    refs = {key: receipt[key] for key in ("lineage_id", "report_sha256")}
    command = [sys.executable, "-m", "src.commands.prepare_nws_rainfall", "--lineage-id", refs["lineage_id"],
               "--report-sha256", refs["report_sha256"], "--gauge", "INVENTED HILLS",
               "--socket-directory", params["host"], "--database-port", str(params["port"]),
               "--database", params["dbname"], "--user", "projection_runtime"]
    result = subprocess.run(command, cwd=ROOT, env=clean_environment(), capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    prepared = json.loads(result.stdout)
    assert prepared["proposed_text"] == (
        "California’s Invented Hills gauge logged 11.41 inches in 2 days through 10 a.m. PST on Dec 3, "
        "a preliminary NWS tally shows.")
    assert prepared["bundle"]["raw_signal_dump"]["evidence"]["interval_start"] is None
    assert prepared["bundle"]["raw_signal_dump"]["evidence"]["report_sha256"] == refs["report_sha256"]
    assert prepared["required_checks"] == "pending" and prepared["approval"] == prepared["delivery"] == "none"
    session = RetainedReportSession(authority.projections)
    with pytest.raises(ReportError, match="nws_brief_gauge"):
        prepare_gauge(session, **refs, gauge_name="OTHER GAUGE", now=datetime.now(UTC))
    _, retained = session.read_current(refs["lineage_id"], refs["report_sha256"])
    retained["previous_report_sha256"] = refs["report_sha256"]
    retained["claims"][0]["quantity"]["value"] = 99
    replacement = session.retain_revision(retained, expected_head=refs["report_sha256"], operation_id=str(uuid4()))
    with pytest.raises(ReportError, match="report_head_changed"):
        prepare_gauge(session, **refs, gauge_name="INVENTED HILLS", now=datetime.now(UTC))
    with pytest.raises(ReportError, match="nws_brief_claim_changed"):
        prepare_gauge(session, lineage_id=refs["lineage_id"], report_sha256=replacement["report_sha256"],
                      gauge_name="INVENTED HILLS", now=datetime.now(UTC))
    assert authority.read() == (0, initial)


def test_subdaily_brief_keeps_local_cutoff(preview):  # noqa: F811
    _, authority, _, _, _, _, _ = preview
    source = SOURCE.replace(b"2 DAY", b"2 HOUR").replace(b"THROUGH 1000 AM", b"THROUGH 935 AM")
    assert source != SOURCE
    session = RetainedReportSession(authority.projections)
    receipt = retain_capture(session, source, expected_sha256=sha256(source).hexdigest(), captured_at=CAPTURED_AT)
    prepared = prepare_gauge(session, lineage_id=receipt["lineage_id"], report_sha256=receipt["report_sha256"],
                             gauge_name="INVENTED HILLS", now=datetime.now(UTC))
    assert "in 2 hours through 9:35 a.m. PST on Dec 3" in prepared["proposed_text"]
    assert prepared["required_checks"] == "pending"


def exercise_draft_pipeline(prepared, monkeypatch):
    """Existing draft path with only the model boundary replaced."""
    from copy import deepcopy

    from src.orchestrator.two_bot_dispatch import _try_two_bot_draft
    from src.state import DEFAULT_STATE
    from src.two_bot.candidate_derivation import retained_bundle
    from src.voice import safety
    from tests import live_content_harness as harness

    bundle = retained_bundle(prepared["bundle"])
    state = deepcopy(DEFAULT_STATE)
    models = harness.ModelScript(copy=prepared["proposed_text"])
    with monkeypatch.context() as test:
        for key, value in harness.MODEL_ENV.items():
            test.setenv(key, value)
        test.setenv("THEHEAT_OBSERVED_WEATHER_ONLY", "1")
        test.setattr(safety, "GEMINI_API_KEY", harness.INVENTED_TOKEN)
        test.setattr(safety, "_SAFETY_CACHE", type(safety._SAFETY_CACHE)())
        models.install(test.setattr)
        harness.trap_network(test.setattr)
        observations = {}
        assert _try_two_bot_draft(bundle, state, None, legacy_type=bundle.signal_kind,
                                 event_id=bundle.event_id, review_context={}, result_out=observations), observations
    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    assert len(state["drafts"]) == 1
    draft = state["drafts"][0]
    assert draft["text"] == prepared["proposed_text"] and draft["status"] == "pending"
    assert "approval_binding" not in draft
    assert not state["publish_ledger"]
    return draft, models.stages()


def test_nws_brief_reaches_existing_draft_save_with_fixture_models(preview, monkeypatch):  # noqa: F811
    _, authority, initial, _, _, _, _ = preview
    session = RetainedReportSession(authority.projections)
    receipt = retain_capture(session, SOURCE, expected_sha256=sha256(SOURCE).hexdigest(), captured_at=CAPTURED_AT)
    prepared = prepare_gauge(session, lineage_id=receipt["lineage_id"], report_sha256=receipt["report_sha256"],
                             gauge_name="INVENTED HILLS", now=datetime.now(UTC))
    exercise_draft_pipeline(prepared, monkeypatch)
    assert authority.read() == (0, initial)


def retain_county_notice(session, raw, captured_at):
    from src.storage.retained_reports import TIME_KEYS

    original = session.retain_artifact(raw, declared_sha256=sha256(raw).hexdigest(), metadata=dict(
        media_type="text/html", source_url=county.URL, retrieved_at=captured_at,
        original_artifact_id=None, extraction=None)).snapshot_id
    # Standalone legacy-free notice claim. The copy preparer qualifies the two
    # exact statements from the HTML independently of these summary fields.
    wording = b"Ventura County notice retained for report review."
    extracted = session.retain_artifact(wording, declared_sha256=sha256(wording).hexdigest(), metadata=dict(
        media_type="text/plain", source_url=county.URL, retrieved_at=captured_at, original_artifact_id=original,
        extraction=dict(method="fixture", version="1", section="notice"))).snapshot_id
    scope = dict(reported_scope="Ventura County beaches, California", role="reported_footprint",
                 map_marker=None, geometry=None)
    claims = [dict(claim_id="county-claim", kind="unclassified", summary="Notice retained for review",
                   anchors=[dict(artifact_id=extracted, content_sha256=sha256(wording).hexdigest(),
                                 start=0, end=len(wording), text=wording.decode())],
                   original_language="en", translation=dict(text=None, status="not_needed", decision_ref=None),
                   source_review=dict(status="pending", decision_ref=None), attribution=county.PUBLISHER,
                   times=dict.fromkeys(TIME_KEYS), quantity=None, geography=scope, identity_reference=None, holds=[])]
    lineage = "ventura-closure-fixture-" + uuid4().hex
    document = dict(schema_version=1, lineage_id=lineage, previous_report_sha256=None, publisher=county.PUBLISHER,
                    source_url=county.URL, hazards=["reported_flooding"], original_language="en",
                    artifact_refs=[original, extracted], upstream_lineage_refs=[], claims=claims, limits=[],
                    captured_at=captured_at, reference_review=dict(candidate_id=None,
                        adjudication="pending_human_and_source_review", benchmark_eligible=False, importance=None,
                        detection_deadline=None, bot_match="not_evaluated"), legacy_metadata=None)
    return session.retain_revision(document, expected_head=None, operation_id=str(uuid4()))


def test_county_context_stays_scoped_and_follows_current_notice(preview, monkeypatch):  # noqa: F811
    _, authority, initial, _, _, _, _ = preview
    session = RetainedReportSession(authority.projections)
    gauge = retain_capture(session, SOURCE, expected_sha256=sha256(SOURCE).hexdigest(), captured_at=CAPTURED_AT)
    kwargs = dict(lineage_id=gauge["lineage_id"], report_sha256=gauge["report_sha256"],
                  gauge_name="INVENTED HILLS", now=datetime.now(UTC))

    def county_args(ref):
        return dict(county_lineage_id=ref["lineage_id"], county_report_sha256=ref["report_sha256"])

    original = b"<main>Invented retained December 3 county notice.</main>"
    report = county.BeachNotice(date(2020, 12, 3), datetime(2020, 12, 3, 17, 5, tzinfo=UTC),
                                datetime(2020, 12, 3, 17, 10, tzinfo=UTC))
    monkeypatch.setitem(county._VERIFIED_NOTICES, sha256(original).hexdigest(), report)
    same_day = retain_county_notice(session, original, CAPTURED_AT)
    prepared = prepare_gauge(session, **kwargs, **county_args(same_day))
    assert prepared["proposed_text"] == (
        "California’s Invented Hills gauge logged 11.41 inches in 2 days through 10 a.m. PST on Dec 3, "
        "a preliminary NWS tally shows. Ventura County’s Dec 3 notice said all beaches were closed.")
    assert prepared["county_notice"]["notice_date"] == "2020-12-03"
    assert prepared["county_notice"]["event_time"] is None
    assert [row["report_sha256"] for row in prepared["bundle"]["human_impact"]] == [same_day["report_sha256"]] * 2
    assert "human_impact" not in prepare_gauge(session, **kwargs)["bundle"]
    exercise_draft_pipeline(prepared, monkeypatch)

    with pytest.raises(ReportError, match="county_context_reference"):
        prepare_gauge(session, **kwargs, county_lineage_id=same_day["lineage_id"])
    wrong_day = original.replace(b"December 3", b"December 2")
    monkeypatch.setitem(county._VERIFIED_NOTICES, sha256(wrong_day).hexdigest(), county.BeachNotice(
        date(2020, 12, 2), report.published_at.replace(day=2), report.modified_at.replace(day=2)))
    unrelated = retain_county_notice(session, wrong_day, CAPTURED_AT)
    with pytest.raises(ReportError, match="county_context_calendar_day"):
        prepare_gauge(session, **kwargs, **county_args(unrelated))
    future_capture = retain_county_notice(session, original, "2020-12-03T17:07:00Z")
    with pytest.raises(ReportError, match="county_context_capture_clock"):
        prepare_gauge(session, **kwargs, **county_args(future_capture))
    corrected = retain_county_notice(session, original + b"<p>Correction: the beaches reopened.</p>", CAPTURED_AT)
    with pytest.raises(ValueError, match="county_notice_unqualified"):
        prepare_gauge(session, **kwargs, **county_args(corrected))
    _, notice = session.read_current(same_day["lineage_id"], same_day["report_sha256"])
    notice["previous_report_sha256"] = same_day["report_sha256"]
    session.retain_revision(notice, expected_head=same_day["report_sha256"], operation_id=str(uuid4()))
    with pytest.raises(ReportError, match="report_head_changed"):
        prepare_gauge(session, **kwargs, **county_args(same_day))
    assert authority.read() == (0, initial)


def test_captured_issue_reaches_local_reports_and_refuses_a_second_version(preview, tmp_path):  # noqa: F811
    from src.commands.postgres_report_development import private_configuration

    port, authority, initial, _, _, args, params = preview
    source = tmp_path.resolve() / "capture.html"
    source.write_bytes(SOURCE)
    first = run_import(params, source)
    assert first.returncode == 0, first.stderr
    config = json.loads(first.stdout)
    repeat = run_import(params, source)
    assert repeat.returncode == 0 and repeat.stdout == first.stdout
    receipt = config["current_reports"][0]
    assert receipt["lineage_id"] == "nws-lox-rrm:20201203T1820Z"
    session = RetainedReportSession(authority.projections)
    _, document = session.read_current(receipt["lineage_id"], receipt["report_sha256"])
    assert session.read_artifact(document["artifact_refs"][0])[2] == SOURCE
    assert len(document["claims"]) == 2
    assert not config["decision_refs"]

    config_path = tmp_path / "reports.json"
    config_path.write_text(first.stdout)
    config_path.chmod(0o600)
    authority.configure_report_development(private_configuration(config_path))
    code, entered, _ = http(port, "/reports")
    assert code == 200
    command = request(entered["reports"][0])
    assert http(port, "/commands", method="POST", value=command, role="viewer")[0] == 403
    code, response, _ = http(port, "/commands", method="POST", value=command)
    assert code == 202
    assert http(port, "/commands", method="POST", value=command)[1] == response
    worker = subprocess.run([sys.executable, "-m", "src.commands.preview_worker", *args,
        "--report-inputs", str(config_path), "--command-id", command["command_id"]], cwd=ROOT,
        env=clean_environment(), capture_output=True, text=True, timeout=30)
    assert worker.returncode == 0, worker.stderr
    result = json.loads(worker.stdout)["result"]
    assert result["status"] == "applied"
    assert not result["report_development"]["provider_request_created"]
    assert not result["report_development"]["draft_mutated"]

    with authority.projections._connection() as connection:
        count_before = connection.execute("SELECT count(*) FROM theheat_projection.versions").fetchone()
    source.write_bytes(SOURCE.replace(b"11.41", b"16.00"))
    refused = run_import(params, source)
    assert refused.returncode == 1 and not refused.stdout
    assert session.read_current(receipt["lineage_id"], receipt["report_sha256"])[1] == document
    opened = http(port, "/reports")[1]["reports"][0]
    assert opened["development_status"] == "evidence_review_required"
    assert not opened["generation_available"] and not opened["publication_enabled"]
    reading = opened["claims"][0]
    assert reading["quantity"] == {"value": 11.41, "unit": "in", "operator": "reported", "scope": "period_total"}
    assert reading["times"]["event_start"] is None
    assert reading["times"]["event_end"]["utc"] == "2020-12-03T18:00:00Z"
    assert authority.read() == (0, initial)
    with authority.projections._connection() as connection:
        assert connection.execute("SELECT count(*) FROM theheat_projection.versions").fetchone() == count_before


def test_competing_capture_waits_before_retaining_any_artifact(preview, monkeypatch):  # noqa: F811
    _, authority, _, _, _, _, _ = preview
    session = RetainedReportSession(authority.projections)
    first_at_artifact, release_first = Event(), Event()
    original = RetainedReportSession.retain_artifact
    competing_source = SOURCE.replace(b"11.41", b"16.00")

    def hold_first(session, raw, **kwargs):
        if raw == SOURCE:
            first_at_artifact.set()
            assert release_first.wait(6)
        return original(session, raw, **kwargs)

    monkeypatch.setattr(RetainedReportSession, "retain_artifact", hold_first)
    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(retain_capture, session, SOURCE, expected_sha256=sha256(SOURCE).hexdigest(),
                               captured_at=CAPTURED_AT)
        try:
            assert first_at_artifact.wait(5)
            second = workers.submit(retain_capture, session, competing_source,
                                    expected_sha256=sha256(competing_source).hexdigest(), captured_at=CAPTURED_AT)
            deadline = monotonic() + 3
            waiting = False
            with authority.projections._connection() as connection:
                while not second.done() and monotonic() < deadline:
                    waiting = connection.execute(
                        "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE locktype='advisory' AND classid=%s AND NOT granted)",
                        (_INTAKE_LOCK_NAMESPACE,),
                    ).fetchone()[0]
                    if waiting:
                        break
                    sleep(0.02)
            assert waiting, "competing import did not wait on the open issue"
        finally:
            release_first.set()
        stored = first.result(timeout=5)
        with pytest.raises(ReportError, match="nws_capture_issue_conflict"):
            second.result(timeout=5)
    _, document = session.read_current(stored["lineage_id"], stored["report_sha256"])
    assert session.read_artifact(document["artifact_refs"][0])[2] == SOURCE
    with authority.projections._connection() as connection:
        count = connection.execute(
            "SELECT count(*) FROM theheat_projection.versions WHERE namespace='retained-report-artifact-v1'",
        ).fetchone()[0]
    assert count == 2


def test_issue_reference_and_current_index_commit_together(preview, monkeypatch):  # noqa: F811
    from src.commands.retain_nws_rainfall import _ISSUE_NAMESPACE, hold_latest_issue
    from src.storage.postgres_projection import PostgresProjectionRepository

    _, authority, _, _, _, _, _ = preview
    session = RetainedReportSession(authority.projections)
    original = PostgresProjectionRepository._record

    def interrupt(connection, namespace, *args):
        if namespace == _ISSUE_NAMESPACE:
            raise RuntimeError("invented index failure")
        return original(connection, namespace, *args)

    with monkeypatch.context() as patch:
        patch.setattr(PostgresProjectionRepository, "_record", staticmethod(interrupt))
        with pytest.raises(RuntimeError, match="invented index failure"):
            retain_capture(session, SOURCE, expected_sha256=sha256(SOURCE).hexdigest(), captured_at=CAPTURED_AT)
    with pytest.raises(ReportError, match="report_not_found"):
        session.read_current("nws-lox-rrm:20201203T1820Z")
    ref = retain_capture(session, SOURCE, expected_sha256=sha256(SOURCE).hexdigest(), captured_at=CAPTURED_AT)
    with authority.projections._connection() as writer:
        hold_latest_issue(writer, ref["lineage_id"], ref["report_sha256"])
        with authority.projections._connection() as importer:
            lock = importer.execute("SELECT pg_try_advisory_xact_lock(%s, %s)", (_INTAKE_LOCK_NAMESPACE, 0)).fetchone()
            assert lock == (False,)


def test_first_cached_import_does_not_override_unindexed_legacy_issue(preview, monkeypatch):  # noqa: F811
    from src.commands.retain_nws_rainfall import _ISSUE_NAMESPACE, hold_latest_issue
    from src.storage.postgres_projection import PostgresProjectionRepository

    _, authority, _, _, _, _, _ = preview
    session = RetainedReportSession(authority.projections)
    source = SOURCE.replace(b"031823", b"031833").replace(b"1020 AM", b"1018 AM").replace(b"11.41", b"12.01")
    original = PostgresProjectionRepository._record

    def old_catalog(connection, namespace, *args):
        if namespace != _ISSUE_NAMESPACE:
            return original(connection, namespace, *args)
        return None

    with monkeypatch.context() as patch:
        patch.setattr(PostgresProjectionRepository, "_record", staticmethod(old_catalog))
        saved_before_upgrade = retain_capture(session, source, expected_sha256=sha256(source).hexdigest(),
                                             captured_at="2020-12-03T18:40:00Z")
    cached = retain_capture(session, SOURCE, expected_sha256=sha256(SOURCE).hexdigest(), captured_at=CAPTURED_AT)
    with session.repository._connection() as connection, pytest.raises(ReportError, match="nws_issue_index_incomplete"):
        hold_latest_issue(connection, cached["lineage_id"], cached["report_sha256"])
    same_issue_api = api_capture(issuanceTime="2020-12-03T18:33:00Z", productText=_ProductText().extract(source).decode())
    with pytest.raises(ReportError, match="nws_issue_index_incomplete"):
        retain_capture(session, same_issue_api, expected_sha256=sha256(same_issue_api).hexdigest(),
                       captured_at="2020-12-03T18:45:00Z", source_url=API_ORIGIN)
    # Index the exact original. This does not create a new report or new
    # capture time, and the historical gauge can still be inspected.
    current = retain_capture(session, source, expected_sha256=sha256(source).hexdigest(),
                             captured_at="2020-12-03T18:40:00Z")
    assert current == saved_before_upgrade
    with session.repository._connection() as connection:
        hold_latest_issue(connection, current["lineage_id"], current["report_sha256"])
        with pytest.raises(ReportError, match="nws_issue_no_longer_latest"):
            hold_latest_issue(connection, cached["lineage_id"], cached["report_sha256"])
    assert session.read_current(cached["lineage_id"], cached["report_sha256"])[0].canonical_sha256 == cached["report_sha256"]


@pytest.mark.parametrize("case", ["digest", "clock", "before_transmission", "production", "credential", "symlink", "unit"])
def test_unsafe_capture_refuses_before_database_access(tmp_path, case, monkeypatch, capsys):
    from src.commands import retain_nws_rainfall as command

    source = tmp_path.resolve() / "capture.html"
    source.write_bytes(SOURCE)
    digest = sha256(SOURCE).hexdigest()
    captured = CAPTURED_AT
    if case == "digest":
        digest = "0"*64
    elif case == "clock":
        captured = "2020-12-03T18:19:00Z"
    elif case == "before_transmission":
        captured = "2020-12-03T18:21:00Z"
    elif case == "production":
        monkeypatch.setenv("THEHEAT_ENVIRONMENT", "production")
    elif case == "credential":
        monkeypatch.setenv("INVENTED_TOKEN", "fixture-value")
    elif case == "symlink":
        alias = source.with_name("alias.html")
        alias.symlink_to(source)
        source = alias
    else:
        source.write_bytes(SOURCE.replace(b"IN INCHES", b"IN MILLIMETERS"))
        digest = sha256(source.read_bytes()).hexdigest()

    def unexpected_connection(*args, **kwargs):
        pytest.fail("The refused capture reached the database")

    monkeypatch.setattr(command.PostgresProjectionRepository, "_connection", unexpected_connection)
    monkeypatch.setattr(sys, "argv", ["retain_nws_rainfall", "--source", str(source), "--source-sha256", digest,
        "--captured-at", captured, "--socket-directory", str(tmp_path),
        "--database-port", "5432", "--database", "fixture_db", "--user", "projection_runtime"])
    assert command.main() == 1
    output = capsys.readouterr()
    assert output.out == "" and output.err == '{"error":"nws_rainfall_intake_refused"}\n'
