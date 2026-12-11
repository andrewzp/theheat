"""The bound Observatory graphic enters the actual native review workflow."""
from datetime import timedelta
from io import BytesIO
from uuid import uuid4

from PIL import Image
import pytest

from src.commands import postgres_authority
from src.commands.schema import Command, CommandError, utc_text
from src.data.hko_daily_capture import OPEN_CREDIT, OPEN_MAXIMA_URL
from src.media import hko_comparison_graphic as graphic
from tests import test_postgres_editor_media as editor
from tests import test_postgres_sourced_generation as sourced, test_postgres_synchronous_generation as synchronous
from tests.native_profile_helpers import native_dependencies as native_dependencies
from tests.test_hko_warm_low_review import CLOCK
from tests.test_postgres_editor_media import offline_connections as offline_connections
from tests.test_postgres_hko_comparison_generation import (
    base_store as base_store, case as case, cluster as cluster, core as core, database as database,
    inputs as inputs, make_authority as make_authority, source_row as source_row, spend_store as spend_store,
    store as store, worker_store as worker_store,
)


@pytest.fixture
def prepared_chart(case, core, native_dependencies, offline_connections, tmp_path, monkeypatch):
    store = case["store"]
    assert sourced.request(case, now=CLOCK)["status"] == "applied"
    case["text"] = case["writer_copy"]
    _, transport = synchronous.transport(case)
    assert sourced.run(case, "write", transport, at=CLOCK)["outcome"] == "response_retained"
    monkeypatch.setattr(synchronous.candidate, "AT", CLOCK)
    case["text"] += "\n" + case["bundle"].raw_signal_dump["source"]
    synchronous.checked(case, monkeypatch, capture_at=CLOCK, explicit_transport=True)
    at = CLOCK + timedelta(seconds=30)
    core[2].initialize_media_staging()
    core[2].initialize_media_commands()
    store.configure_editor_media(**native_dependencies, scratch=tmp_path / "native")
    ready = editor.view(case, now=at)
    assert ready["status"] == "ready", ready
    _, prepared = editor.action(case, "prepare_media_revision", {
        key: ready[key] for key in ("expected_policy_sha256", "expected_renderer_profile_sha256")
    }, at=at)
    assert prepared["status"] == "unchanged", prepared
    preview = editor.view(case, now=at)
    assert preview["status"] == "prepared", preview
    return case, at, preview


def attachment(preview):
    return dict(proposal_sha256=preview["preparation"]["proposal_sha256"],
        expected_policy_sha256=preview["expected_policy_sha256"],
        expected_packet_sha256=preview["packet"]["packet_sha256"],
        review=dict(decision="accept", confirmations={key:True for key in editor.CONFIRMATIONS},
                    reason="Local observed comparison labels and meaning reviewed."))


@pytest.mark.parametrize("source_row", [False, True], indirect=True, ids=("published", "derived"))
def test_qualified_chart_attaches_under_joint_review_and_holds_changed_text(prepared_chart, monkeypatch):
    case, at, preview = prepared_chart
    store = case["store"]
    before = store.read()
    packet = preview["packet"]
    assert packet["graphic_binding"]["template"] == graphic.TEMPLATE
    proposal = preview["preparation"]["proposal_sha256"]
    png = editor.view(case, now=at, png=proposal)
    assert Image.open(BytesIO(png)).size == (1200, 1500)
    normal_url = case["bundle"].raw_signal_dump["evidence"]["normals_url"]
    if normal_url == OPEN_MAXIMA_URL:
        assert "baseline of 21.0°C" in packet["media"]["alt_text"] and OPEN_CREDIT in packet["media"]["alt_text"]
    else:
        assert "normal daytime high of 21.0°C" in packet["media"]["alt_text"]
    package = store.read_media_proposal(proposal)
    bound = package["capture"]["inputs"]
    with pytest.raises(CommandError, match="native editor"):
        store.stage_media_proposal(case["draft_id"], dict(expected_revision=bound["expected_revision"],
            expected_policy_sha256=preview["expected_policy_sha256"], graphic_spec=bound["graphic_spec"],
            renderer_manifest=bound["renderer_manifest"], proposal_at=bound["at"], expected_proposal_sha256=proposal),
            editor.candidate.EDITOR, assets=package["assets"], resolve_principal=editor.candidate.resolve, now=at)
    with monkeypatch.context() as patch:
        patch.delattr(store, "editor_media_configuration")
        _, refused = editor.action(case, "attach_media_revision", attachment(preview), at=at)
        assert refused["code"] == "hko_native_media_required"
    assert store.read() == before
    _, attached = editor.action(case, "attach_media_revision", attachment(preview), at=at)
    assert attached["status"] == "applied", attached
    current = editor.view(case, now=at)
    assert current["review_current"] and current["review_only"] and not current["publication_approved"]
    assert current["checks_status"] == "not_requested"
    assert editor.view(case, png=proposal, now=at) == png
    assert store.read()[1].get("publish_ledger") == before[1].get("publish_ledger")
    _, edited = editor.action(case, "edit_revision", {"text":case["text"].replace("4.2°C", "5.2°C")}, at=at)
    assert edited["status"] == "applied", edited
    assert editor.view(case, now=at)["code"] == "hko_comparison_copy_scope"


def test_expired_observation_cannot_attach_an_already_rendered_chart(prepared_chart):
    case, at, preview = prepared_chart
    before = case["store"].read()
    _, refused = editor.action(case, "attach_media_revision", attachment(preview), at=at+timedelta(hours=3))
    assert refused["status"] == "rejected" and refused["code"] == "media_source_expired", refused
    assert case["store"].read() == before


def test_attachment_rolls_back_if_deadline_passes_at_the_terminal_receipt(prepared_chart, monkeypatch):
    case, at, preview = prepared_chart
    authority = case["store"]
    command = Command.from_request(dict(command_id=str(uuid4()), action="attach_media_revision",
        requested_at=utc_text(at), expires_at=utc_text(at + timedelta(minutes=5)),
        targets=[preview["target"]], payload=attachment(preview)), editor.candidate.EDITOR,
        environment="local", now=at)
    authority.accept(command, editor.candidate.EDITOR, now=at)
    before = authority.read()
    completed = False
    record_event = authority._event

    def event(c, identity, kind, *args):
        nonlocal completed
        record_event(c, identity, kind, *args)
        if identity == command.command_id and kind == "completed":
            completed = True

    monkeypatch.setattr(authority, "_event", event)
    monkeypatch.setattr(postgres_authority, "_clock", lambda _: at + timedelta(minutes=5) if completed else at)
    with pytest.raises(CommandError) as denied:
        authority.consume(editor.candidate.resolve, command_id=command.command_id, now=at)
    assert denied.value.code == "media_completion_expired" and completed
    assert authority.read() == before and authority.result(command.command_id) is None
