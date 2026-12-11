"""Retained Observatory comparisons use the real one-shot local checks."""
from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest

from scripts.hko_warm_low_review import retain_review
from src.commands import hko_comparison_generation as hko, postgres_sourced_generation as generation
from src.commands import check_journal, postgres_candidate_admission as admission
from src.commands.schema import CommandError, utc_text
from src.storage.retained_reports import RetainedReportSession
from src.two_bot.fact_check import local_rejection
from src.two_bot.types import StoryBundle
from tests import test_postgres_sourced_generation as sourced, test_postgres_synchronous_generation as synchronous
from tests.test_hko_warm_low_review import CLOCK, collector_receipt, entry
from tests.test_postgres_batch import spend_store as spend_store
from tests.test_postgres_batch_results import worker_store as worker_store
from tests.test_postgres_check_observations import base_store as base_store, store as store
from tests.test_postgres_command_authority import core as core, make_authority as make_authority
from tests.test_postgres_nws_rainfall_generation import configure
from tests.test_postgres_projection import cluster as cluster, database as database
from tests.two_bot.test_batch_contract import inputs as inputs


def retain(store, row, *, head=None, receipt=None):
    selected = row["day"], row["observed"]["sha256"], row["normals"]["sha256"]
    retained = retain_review(store, [row], expected_selection=selected, expected_head=head,
                             operation_id=str(uuid4()), clock=lambda: CLOCK, collector_receipt=receipt)
    return {key: retained[key] for key in ("lineage_id", "report_sha256")}


@pytest.fixture
def source_row(tmp_path, request):
    return entry(tmp_path, 7, "25.2", derived=getattr(request, "param", False))


@pytest.fixture
def case(store, core, monkeypatch, source_row):
    row = source_row
    reference = retain(store, row, receipt=collector_receipt(row, monkeypatch))
    deadline = utc_text(CLOCK + timedelta(hours=2))
    enrolled = hko.enroll(store, reference, useful_until=deadline, clock=lambda: CLOCK)
    assert hko.enroll(store, reference, useful_until=deadline, clock=lambda: CLOCK) == enrolled
    refs = {key: enrolled[key] for key in ("brief_id", "brief_sha256")}
    with store.projections._connection() as connection:
        brief = generation.read(connection, generation.INPUT, refs["brief_id"])
    bundle = StoryBundle(**brief["bundle"])
    result = dict(store=store, row=row, now=CLOCK, reference=reference, refs=refs, brief=brief,
                  writer_copy=hko.expected_copy(bundle), bundle=bundle, deadline=deadline)
    configure(result, core, monkeypatch)
    return result


@pytest.mark.parametrize("source_row", [False, True], indirect=True, ids=("published", "derived"))
def test_comparison_review_can_request_one_writer_and_admit_only_checked_pending_text(case, monkeypatch):
    store = case["store"]
    before = store.read()[1]
    with pytest.raises(CommandError) as direct:
        store.retain_generation_input(case["brief"])
    assert direct.value.code == "hko_server_enrollment_required"
    assert sourced.request(case, now=CLOCK)["status"] == "applied"
    case["text"] = case["writer_copy"]
    sent, transport = synchronous.transport(case)
    assert sourced.run(case, "write", transport, at=CLOCK)["outcome"] == "response_retained"
    assert len(sent) == 1 and b"normal_daily_maximum_c" in sent[0] and b"OtherSiteReadingsMinTemp" not in sent[0]
    monkeypatch.setattr(synchronous.candidate, "AT", CLOCK)
    case["text"] += "\n" + case["bundle"].raw_signal_dump["source"]
    synchronous.checked(case, monkeypatch, capture_at=CLOCK, explicit_transport=True)
    after = store.read()[1]
    draft = next(row for row in after["drafts"] if row["id"] == case["draft_id"])
    assert draft["text"] == case["text"] and draft["status"] == "pending"
    assert draft["review_context"][hko.REFERENCE_KEY] == case["reference"]
    assert "approval_binding" not in draft and after.get("publish_ledger") == before.get("publish_ledger")
    with store.projections._connection() as connection:
        assert utc_text(hko.verify_draft_review(store, connection, draft, now=CLOCK)) == case["deadline"]
    bundle = case["bundle"]
    if bundle.raw_signal_dump["evidence"]["normals_url"] == hko.OPEN_MAXIMA_URL:
        assert "derived 1991–2020 daytime baseline" in draft["text"] and hko.OPEN_CREDIT in draft["text"]
        from src.media.hko_comparison_graphic import alt_text, graphic_spec

        graphic = graphic_spec(bundle)
        assert "derived five-day" in alt_text(graphic["evidence"])
        assert hko.OPEN_CREDIT in alt_text(graphic["evidence"])
    assert local_rejection(case["text"], [], bundle, {}) is None
    for edit in ("Dec. 8", "a record", "25.3°C", "4.3°C", "forecast"):
        assert hko.COPY_HOLD in local_rejection(case["text"] + " " + edit, [], bundle, {}).failures


def test_rereading_the_same_retained_bytes_cannot_buy_again_or_extend_the_deadline(case, core, monkeypatch):
    store = case["store"]
    assert sourced.request(case, now=CLOCK)["status"] == "applied"
    renamed = deepcopy(case["row"])
    renamed["observed"]["retrieved_at"] = "2026-12-08T00:46:00Z"
    reference = retain(store, renamed, head=case["reference"]["report_sha256"])
    assert reference != case["reference"]
    with pytest.raises(CommandError) as extended:
        hko.enroll(store, reference, useful_until=utc_text(CLOCK + timedelta(hours=3)), clock=lambda: CLOCK)
    assert extended.value.code == "hko_comparison_deadline_extension"
    new = hko.enroll(store, reference, useful_until=case["deadline"], clock=lambda: CLOCK)
    new_case = dict(case, refs={key: new[key] for key in ("brief_id", "brief_sha256")})
    configure(new_case, core, monkeypatch)
    old_transport, no_send = synchronous.transport(case)
    with pytest.raises(CommandError):
        sourced.run(case, "write", no_send, at=CLOCK)
    assert old_transport == []
    new_case.pop("request", None)
    result = sourced.request(new_case, now=CLOCK)
    assert result["status"] == "rejected" and result["code"] == "generation_duplicate_engine_purchase"


@pytest.mark.parametrize("source_row", [True], indirect=True, ids=("derived",))
def test_unrelated_open_source_bytes_keep_the_same_purchase_identity(case, core, monkeypatch, tmp_path):
    assert sourced.request(case, now=CLOCK)["status"] == "applied"
    updated = deepcopy(case["row"])
    for role in ("observed", "normals"):
        old = Path(updated[role]["path"])
        raw = old.read_bytes() + b"\n"  # Whitespace changes the retained source, without changing the claim.
        new = tmp_path / f"new-{old.name}"
        new.write_bytes(raw)
        updated[role].update(path=str(new), sha256=sha256(raw).hexdigest())
    store = case["store"]
    reference = retain(store, updated, head=case["reference"]["report_sha256"])
    assert reference != case["reference"]
    enrolled = hko.enroll(store, reference, useful_until=case["deadline"], clock=lambda: CLOCK)
    with store.projections._connection() as connection:
        brief = generation.read(connection, generation.INPUT, enrolled["brief_id"])
    assert brief["source_revision"] == case["brief"]["source_revision"]
    assert brief["bundle"]["raw_signal_dump"]["evidence"] != case["brief"]["bundle"]["raw_signal_dump"]["evidence"]
    new_case = dict(case, refs={key: enrolled[key] for key in ("brief_id", "brief_sha256")})
    configure(new_case, core, monkeypatch)
    new_case.pop("request", None)
    decision = sourced.request(new_case, now=CLOCK)
    assert decision["status"] == "rejected" and decision["code"] == "generation_duplicate_engine_purchase"


def test_expired_or_changed_source_pair_is_held_before_enrollment(case, tmp_path):
    store = case["store"]
    with pytest.raises(CommandError) as stale:
        hko.enroll(store, case["reference"], useful_until=utc_text(CLOCK + timedelta(hours=50)),
                   clock=lambda: CLOCK + timedelta(hours=48))
    assert stale.value.code == hko.EXPIRY
    altered = entry(tmp_path, 7, "26.1", name="changed.json")
    current = retain(store, altered, head=case["reference"]["report_sha256"])
    with pytest.raises(CommandError) as changed:
        hko.enroll(store, case["reference"], useful_until=case["deadline"], clock=lambda: CLOCK)
    assert changed.value.code == hko.CHANGED
    result = hko.enroll(store, current, useful_until=case["deadline"], clock=lambda: CLOCK)
    assert result["brief_id"] != case["refs"]["brief_id"]


def test_review_with_a_claim_hold_cannot_enroll_the_unchanged_originals(case):
    store, ref = case["store"], case["reference"]
    session = RetainedReportSession(store.projections)
    with store.projections._connection() as connection:
        _, value = session._head(connection, ref["lineage_id"])
    report = deepcopy(value["document"])
    report["previous_report_sha256"] = ref["report_sha256"]
    report["claims"][0]["holds"] = ["observation_needs_remeasurement"]
    revision = session.retain_revision(report, expected_head=ref["report_sha256"], operation_id=str(uuid4()))
    new_ref = {key:revision[key] for key in ref}
    with pytest.raises(CommandError, match="Reopen the current Observatory comparison") as held:
        hko.enroll(store, new_ref, useful_until=case["deadline"], clock=lambda: CLOCK)
    assert held.value.code == hko.CHANGED


def test_batch_candidates_cannot_enroll_comparison_or_pay_for_standalone_checks(case):
    from src.editorial.revisions import fingerprint

    brief = case["brief"]
    candidate = dict(schema_version=1, job_id="invented", custom_id="invented", candidate_id="a"*64,
        receipt_id="b"*64, plan_sha256="c"*64, bundle=brief["bundle"], memory={}, current_context={},
        state_version=1, state_sha256="d"*64, captured_at=utc_text(CLOCK), save=brief["save"])
    with pytest.raises(CommandError) as held:
        admission._document(candidate)
    assert held.value.code == "hko_comparison_sync_enrollment_required"
    payload = dict(job_id="invented", custom_id="invented", owner="invented", fence=1,
        receipt_id="b"*64, checker_state={}, bundle=brief["bundle"], memory={},
        current_context={"bundle_sha256":fingerprint(brief["bundle"]), "memory_sha256":fingerprint({})})
    with pytest.raises(check_journal.CheckJournalError, match="hko_comparison_sync_enrollment_required"):
        case["store"].candidate_checks("intake", payload, now=utc_text(CLOCK))


def test_low_level_begin_cannot_grant_a_comparison_check(case, monkeypatch):
    store = case["store"]
    assert sourced.request(case, now=CLOCK)["status"] == "applied"
    case["text"] = case["writer_copy"]
    _, transport = synchronous.transport(case)
    assert sourced.run(case, "write", transport, at=CLOCK)["outcome"] == "response_retained"
    captured = sourced.run(case, "capture", at=CLOCK)
    request = dict(store=store, refs=captured["candidate"])
    monkeypatch.setattr(synchronous.candidate, "AT", CLOCK)
    synchronous.candidate.request(request)
    check_id = request["check_set_id"]
    packet = store.check_execution("read", {"check_set_id": check_id}, now=utc_text(CLOCK))["packet"]
    with store.projections._connection() as connection:
        owner = admission.owner_for(request["request"], c=connection)
    lease = store.acquire_check_lease(check_id, owner, 60, now=utc_text(CLOCK))["lease"]
    payload = dict(check_set_id=check_id, stage="deterministic", owner=owner, fence=lease["fence"],
        checker_state_sha256=packet["checker_state_sha256"], current_context=packet["current_context"], reservation=None)
    status = store.candidate_checks("status", {k:v for k,v in payload.items() if k not in {"stage", "reservation"}},
                                    now=utc_text(CLOCK))
    assert status["blocked_reason"] == "hko_comparison_scoped_check_required"
    assert status["dispatch_granted"] is status["required_checks_completed"] is False
    with pytest.raises(check_journal.CheckJournalError, match="hko_comparison_scoped_check_required"):
        store.candidate_checks("begin", payload, now=utc_text(CLOCK), request=b"invented")
