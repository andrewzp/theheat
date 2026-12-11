"""A qualified retained gauge through the ordinary one-shot writer and check authority."""
from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
import json
from uuid import uuid4

import pytest

from src.commands import nws_rainfall_generation as nws, postgres_sourced_generation as generation
from src.commands.prepare_nws_rainfall import prepare_gauge
from src.commands.retain_nws_rainfall import API_SOURCE_URL, SOURCE_URL, retain_capture
from src.commands.schema import CommandError, utc_text
from src.storage.retained_reports import ReportError, RetainedReportSession, _head_lock_id
from src.voice import safety
from tests import test_postgres_candidate_admission as candidate
from tests import test_postgres_sourced_generation as sourced, test_postgres_synchronous_generation as synchronous
from tests.test_postgres_batch import spend_store as spend_store
from tests.test_postgres_batch_results import worker_store as worker_store
from tests.test_postgres_check_observations import base_store as base_store, store as store
from tests.test_postgres_command_authority import core as core, make_authority as make_authority
from tests.test_postgres_nws_rainfall_intake import CAPTURED_AT, SOURCE, api_capture
from tests.test_postgres_projection import cluster as cluster, database as database
from tests.two_bot.test_batch_contract import inputs as inputs


def retain_later_issue(session):
    # The newer transmission has an earlier printed issue clock.
    raw = SOURCE.replace(b"031823", b"031833").replace(b"1020 AM", b"1018 AM").replace(b"11.41", b"12.01")
    return retain_capture(session, raw, expected_sha256=sha256(raw).hexdigest(), captured_at="2020-12-03T18:40:00Z")


def configure(case, core, monkeypatch):
    store, refs, now = (case[k] for k in ("store", "refs", "now"))
    monkeypatch.setenv("THEHEAT_CRITIC_ENABLED", "1")
    monkeypatch.setattr(safety, "GEMINI_API_KEY", "invented-offline-key")
    core[2].initialize_synchronous_checks(now=now)
    case["reserve"] = store.retain_generation_reservation(sourced.allowance_document(refs["brief_id"], now=now, schema_version=2,
        execution_mode="synchronous", samples=1, max_attempts=1, read_budget_seconds=180))
    case["config"] = dict(schema_version=2, current_inputs=[refs["brief_id"]],
                          reservations=dict(batch=None, synchronous=case["reserve"]))
    store.configure_sourced_generation(lambda: case["config"])


@pytest.fixture
def rainfall(store, core, monkeypatch, request):
    session = RetainedReportSession(store.projections)
    mode = getattr(request, "param", None)
    raw, url = (api_capture(), API_SOURCE_URL) if mode in ("api", "regional") else (SOURCE, SOURCE_URL)
    if mode == "regional":
        raw = raw.replace(b"7.99", b"8.20")
    report = retain_capture(session, raw, expected_sha256=sha256(raw).hexdigest(), captured_at=CAPTURED_AT,
                            source_url=url)
    reference = dict(lineage_id=report["lineage_id"], report_sha256=report["report_sha256"],
                     gauge_name="INVENTED HILLS", county_lineage_id=None, county_report_sha256=None)
    if mode == "regional":
        reference["regional"] = True
    now = sourced.NOW
    deadline = utc_text(now + timedelta(hours=2))
    first = nws.enroll(store, reference, useful_until=deadline, clock=lambda: now)
    assert nws.enroll(store, reference, useful_until=deadline, clock=lambda: now) == first
    prepared = prepare_gauge(session, now=now, **reference)
    case = dict(store=store, now=now, text=prepared["proposed_text"], reference=reference, session=session,
                refs={key: first[key] for key in ("brief_id", "brief_sha256")}, deadline=deadline)
    configure(case, core, monkeypatch)
    return case


@pytest.mark.parametrize("rainfall", ["html", "api", "regional"], indirect=True)
def test_report_enters_shared_queue_and_only_checked_draft_is_saved(rainfall, monkeypatch):
    case = rainfall
    store, refs, now = (case[k] for k in ("store", "refs", "now"))
    before = store.read()
    projection = store.generation_projection(now=now)["briefs"][0]
    assert projection["status"] == "ready", projection
    with store.projections._connection() as conn:
        brief = generation.read(conn, generation.INPUT, refs["brief_id"])
    with pytest.raises(CommandError) as direct:
        store.retain_generation_input(brief)
    assert direct.value.code == "nws_server_enrollment_required"
    with pytest.raises(CommandError) as wrong_source:
        generation.document(dict(brief, source_key="nws_alerts"))
    assert wrong_source.value.code == "generation_source_unknown"
    requested = sourced.request(case)
    assert requested["status"] == "applied", requested
    sent, factory = synchronous.transport(case)
    assert sourced.run(case, "write", factory)["outcome"] == "response_retained"
    assert sourced.run(case, "write", factory)["outcome"] == "reconciliation_required"
    assert len(sent) == 1
    assert (b"regional_rainfall_chart_reference" in sent[0]) is (case["reference"].get("regional") is True)
    synchronous.checked(case, monkeypatch, explicit_transport=True)
    state = store.read()[1]
    draft = state["drafts"][-1]
    assert draft["text"] == case["text"] and draft["status"] == "pending"
    assert draft["review_context"]["nws_retained_reports"] == case["reference"]
    assert "approval_binding" not in draft and state.get("publish_ledger") == before[1].get("publish_ledger")
    assert state["drafts"][:-1] == before[1]["drafts"]


def test_newer_source_issue_holds_previously_enrolled_writer_before_spend(rainfall):
    case = rainfall
    store, session, now = case["store"], case["session"], case["now"]
    assert sourced.request(case)["status"] == "applied"
    before = store.read()
    new_ref = retain_later_issue(session)
    # A cache can return the older issue again. Its exact historical reference
    # still resolves, but recapturing it cannot restore writer authority.
    assert retain_capture(session, SOURCE, expected_sha256=sha256(SOURCE).hexdigest(),
                          captured_at=CAPTURED_AT)["lineage_id"] == case["reference"]["lineage_id"]
    with pytest.raises(ReportError, match="nws_capture_issue_conflict"):
        retain_capture(session, SOURCE, expected_sha256=sha256(SOURCE).hexdigest(),
                       captured_at="2020-12-03T18:50:00Z")
    assert "11.41 inches" in prepare_gauge(session, now=now, **case["reference"])["proposed_text"]
    sent, factory = synchronous.transport(case)
    with pytest.raises(CommandError, match="Refresh the retained rainfall reports"):
        sourced.run(case, "write", factory)
    with pytest.raises(CommandError, match="Refresh the retained rainfall reports"):
        nws.enroll(store, case["reference"], useful_until=case["deadline"], clock=lambda: now)
    assert sent == [] and store.read() == before
    current = case["reference"] | {key: new_ref[key] for key in ("lineage_id", "report_sha256")}
    assert "12.01 inches" in prepare_gauge(session, now=now, **current)["proposed_text"]
    assert nws.enroll(store, current, useful_until=case["deadline"], clock=lambda: now)["brief_id"] != case["refs"]["brief_id"]


def test_expired_gauge_cannot_reenroll_without_a_new_bulletin(rainfall):
    case = rainfall
    store, session = case["store"], case["session"]
    later = candidate.utc_datetime(case["deadline"]) + timedelta(seconds=1)
    extension = utc_text(later + timedelta(hours=1))
    api = api_capture()
    recapture = retain_capture(session, api, expected_sha256=sha256(api).hexdigest(), captured_at=utc_text(later),
                              source_url=API_SOURCE_URL)
    assert recapture["report_sha256"] == case["reference"]["report_sha256"]
    with pytest.raises(CommandError) as refused:
        nws.enroll(store, case["reference"], useful_until=extension, clock=lambda: later)
    assert refused.value.code == "nws_generation_deadline_extension"
    new = retain_later_issue(session)
    reference = case["reference"] | {key: new[key] for key in ("lineage_id", "report_sha256")}
    fresh = nws.enroll(store, reference, useful_until=extension, clock=lambda: later)
    assert fresh["brief_id"] != case["refs"]["brief_id"] and fresh["useful_until"] == extension


def test_preexisting_extended_brief_cannot_authorize_a_writer(rainfall, core, monkeypatch):
    case = rainfall
    store = case["store"]
    with store.projections._connection(writing=True) as conn:
        old = generation.read(conn, generation.INPUT, case["refs"]["brief_id"])
        extended = old | {"useful_until": utc_text(case["now"] + timedelta(hours=3))}
        new_id = generation.p._sha(generation.p._canonical(extended))
        generation.record(conn, generation.INPUT, new_id, extended)
    case["refs"] = dict(brief_id=new_id, brief_sha256=new_id)
    configure(case, core, monkeypatch)
    before = store.read()
    result = sourced.request(case)
    assert result["status"] == "rejected" and result["code"] == "nws_generation_deadline_extension", result
    assert store.read() == before


def test_earlier_review_deadline_retains_the_same_gauge_evidence(rainfall):
    case = rainfall
    store, now = case["store"], case["now"]
    deadline = utc_text(now + timedelta(hours=1))
    shorter = nws.enroll(store, case["reference"], useful_until=deadline, clock=lambda: now)
    assert nws.enroll(store, case["reference"], useful_until=deadline, clock=lambda: now) == shorter
    with store.projections._connection() as conn:
        short = generation.read(conn, generation.INPUT, shorter["brief_id"])
        original = generation.read(conn, generation.INPUT, case["refs"]["brief_id"])
        assert dict(short, useful_until=original["useful_until"]) == original
        nws.assert_current(store, conn, short, now)
        with pytest.raises(CommandError) as refused:
            nws.assert_current(store, conn, original, now)
    assert refused.value.code == "nws_generation_deadline_extension"


def test_full_bulletin_revision_keeps_existing_briefs_usable(rainfall):
    case = rainfall
    store, now = case["store"], case["now"]
    original_id = case["refs"]["brief_id"]
    with store.projections._connection(writing=True) as conn:
        original = generation.read(conn, generation.INPUT, original_id)
        for index in range(1, 64):
            archived = deepcopy(original)
            archived["save"]["review_context"]["nws_retained_reports"].update(
                county_lineage_id=f"invented-county-{index}", county_report_sha256=f"{index:064x}")
            archived_id = generation.p._sha(generation.p._canonical(archived))
            generation.record(conn, generation.INPUT, archived_id, archived)

    deadline = utc_text(now + timedelta(hours=1))
    with pytest.raises(CommandError) as refused:
        nws.enroll(store, case["reference"], useful_until=deadline, clock=lambda: now)
    assert refused.value.code == "generation_purchase_lookup_bound"

    repeated = nws.enroll(store, case["reference"], useful_until=case["deadline"], clock=lambda: now)
    assert repeated["brief_id"] == original_id
    with store.projections._connection() as conn:
        assert len(generation.retained_revision_input_ids(conn, original)) == 64
        nws.assert_current(store, conn, original, now)


def test_shorter_deadline_during_write_retains_response_without_promoting(rainfall):
    case = rainfall
    store, now = case["store"], case["now"]
    assert sourced.request(case)["status"] == "applied"
    before = store.read()

    def shorten():
        nws.enroll(store, case["reference"], useful_until=utc_text(now + timedelta(hours=1)), clock=lambda: now)

    sent, factory = synchronous.transport(case, after=shorten)
    assert sourced.run(case, "write", factory)["outcome"] == "response_retained"
    with pytest.raises(CommandError) as refused:
        sourced.run(case, "capture")
    assert refused.value.code == "nws_generation_deadline_extension"
    assert len(sent) == 1 and store.read() == before and synchronous.retained(case)[2]["complete"]


@pytest.mark.parametrize("change", ["amount", "api_id", "printed_clock", "transmitted_clock"])
def test_conflicting_api_issue_holds_enrolled_writer_until_later_issue(rainfall, change):
    case = rainfall
    store, session, now = case["store"], case["session"], case["now"]
    retained = {key: case["reference"][key] for key in ("lineage_id", "report_sha256")}
    first = api_capture()
    assert retain_capture(session, first, expected_sha256=sha256(first).hexdigest(), captured_at=CAPTURED_AT,
                          source_url=API_SOURCE_URL)["report_sha256"] == retained["report_sha256"]
    assert sourced.request(case)["status"] == "applied"
    before = store.read()
    product = json.loads(first)
    match change:
        case "amount":
            product["productText"] = product["productText"].replace("11.41", "12.02")
        case "api_id":
            new_id = str(uuid4())
            product.update(id=new_id, **{"@id": f"https://api.weather.gov/products/{new_id}"})
        case "printed_clock":
            product["productText"] = product["productText"].replace("1020 AM", "1019 AM")
        case "transmitted_clock":
            product["issuanceTime"] = "2020-12-03T18:25:00Z"
            product["productText"] = product["productText"].replace("031823", "031825")
    differing = json.dumps(product).encode()
    assert differing != first
    with pytest.raises(ReportError, match="nws_capture_issue_conflict"):
        retain_capture(session, differing, expected_sha256=sha256(differing).hexdigest(), captured_at=CAPTURED_AT,
                       source_url=API_SOURCE_URL)
    assert session.read_current(retained["lineage_id"], retained["report_sha256"])
    sent, factory = synchronous.transport(case)
    with pytest.raises(CommandError, match="Refresh the retained rainfall reports"):
        sourced.run(case, "write", factory)
    assert sent == [] and store.read() == before
    later = retain_later_issue(session)
    newest = case["reference"] | {key: later[key] for key in ("lineage_id", "report_sha256")}
    assert nws.enroll(store, newest, useful_until=case["deadline"], clock=lambda: now)["brief_id"] != case["refs"]["brief_id"]


@pytest.mark.parametrize("during_wire", ["correction", "later_issue"])
def test_report_correction_before_request_or_during_wire_call_holds(rainfall, during_wire):
    case = rainfall
    session, reference = case["session"], case["reference"]
    requested = sourced.request(case)
    assert requested["status"] == "applied", requested
    sent, factory = synchronous.transport(case)
    with session.repository._connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (_head_lock_id(reference["lineage_id"]),))
        with pytest.raises(CommandError) as busy:
            sourced.run(case, "write", factory)
        assert busy.value.code == "nws_generation_source_changed"
    assert sent == []
    before = case["store"].read()

    def correct():
        if during_wire == "later_issue":
            retain_later_issue(session)
            return
        _, report = session.read_current(reference["lineage_id"], reference["report_sha256"])
        report["previous_report_sha256"] = reference["report_sha256"]
        report["limits"].append("Invented correction.")
        session.retain_revision(report, expected_head=reference["report_sha256"], operation_id=str(uuid4()))

    sent, factory = synchronous.transport(case, after=correct)
    assert sourced.run(case, "write", factory)["outcome"] == "response_retained"
    assert len(sent) == 1
    with pytest.raises(CommandError) as changed:
        sourced.run(case, "capture")
    assert changed.value.code == "nws_generation_source_changed"
    assert case["store"].read() == before
    assert synchronous.retained(case)[2]["complete"]


def test_unbound_weather_fact_is_refused_before_writer(rainfall):
    case = rainfall
    store = case["store"]
    with store.projections._connection(writing=True) as conn:
        brief = deepcopy(generation.read(conn, generation.INPUT, case["refs"]["brief_id"]))
        brief["bundle"]["headline_metric"]["value"] = 50.1
        brief_id = generation.p._sha(generation.p._canonical(brief))
        generation.record(conn, generation.INPUT, brief_id, brief)
    case["config"]["current_inputs"] = [brief_id]
    case["refs"] = dict(brief_id=brief_id, brief_sha256=brief_id)
    result = sourced.request(case)
    assert result["status"] == "rejected" and result["code"] == "nws_generation_evidence_changed"


def test_writer_deadline_crossing_during_exact_source_replay_grants_no_attempt(rainfall, monkeypatch):
    case = rainfall
    requested = sourced.request(case)
    assert requested["status"] == "applied"
    sent, factory = synchronous.transport(case)
    now, replays = case["now"], 0
    original = nws.assert_current

    def delayed(*args):
        nonlocal now, replays
        original(*args)
        replays += 1
        if replays == 2:  # SDK's actual before-send transaction
            now = candidate.utc_datetime(case["request"].expires_at)

    monkeypatch.setattr(nws, "assert_current", delayed)
    case["store"].execute_sourced_generation_once(case["request"].command_id, candidate.resolve,
        operation="write", clock=lambda: utc_text(now), transport_factory=factory, enabled=True)
    assert not sent and synchronous.retained(case)[1] is None


def test_late_checked_admission_rolls_back_source_and_draft(rainfall, monkeypatch):
    from src.commands import postgres_authority as authority, postgres_revision_checks as revision_checks

    case = rainfall
    assert sourced.request(case)["status"] == "applied"
    _, factory = synchronous.transport(case)
    assert sourced.run(case, "write", factory)["outcome"] == "response_retained"
    check_case = synchronous.checked(case, monkeypatch, explicit_transport=True, admit=False)
    store = case["store"]
    projection = store.candidate_projection((check_case["refs"]["admission_input_id"],), now=candidate.AT,
                                            resolve_principal=candidate.resolve)[0]
    cmd = candidate.command(check_case, "admit_checked_candidate",
                            changes={key: projection[key] for key in ("check_set_id", "expected_completion_sha256")})
    store.accept(cmd, candidate.EDITOR, now=candidate.AT)
    before = store.read()
    now = candidate.AT
    retain = revision_checks.retain_source

    def delayed(*args, **kwargs):
        nonlocal now
        retain(*args, **kwargs)
        now = candidate.utc_datetime(case["deadline"])

    monkeypatch.setattr(revision_checks, "retain_source", delayed)
    monkeypatch.setattr(authority, "_clock", lambda given=None: given if given is not None else now)
    with pytest.raises(CommandError) as expired:
        store.consume(candidate.resolve, command_id=cmd.command_id)
    assert expired.value.code == "candidate_completion_expired"
    assert store.read() == before and store.result(cmd.command_id) is None


def test_expired_check_command_after_source_replay_grants_no_model_call(rainfall, monkeypatch):
    import httpx

    case = rainfall
    assert sourced.request(case)["status"] == "applied"
    _, factory = synchronous.transport(case)
    assert sourced.run(case, "write", factory)["outcome"] == "response_retained"
    captured = sourced.run(case, "capture")
    check = dict(store=case["store"], refs=captured["candidate"])
    candidate.request(check)
    store = case["store"]
    command = check["request"]
    assert store.execute_candidate_check_once(command.command_id, candidate.resolve,
        clock=lambda: utc_text(candidate.AT), enabled=True)["checks"]["stages"]["deterministic"] == "passed"

    now = candidate.AT
    source = nws.assert_current

    def delayed(*args):
        nonlocal now
        source(*args)
        now = candidate.utc_datetime(command.expires_at)

    monkeypatch.setattr(nws, "assert_current", delayed)
    options = dict(api_key="invented-explicit-key",
                   http_transport=httpx.MockTransport(lambda request: pytest.fail("Late check sent a model call")))
    with pytest.raises(CommandError) as expired:
        store.execute_candidate_check_once(command.command_id, candidate.resolve, clock=lambda: utc_text(now),
                                           enabled=True, transport_options=options)
    assert expired.value.code == "nws_generation_window_changed"
