"""Local sourced starts using existing batch, spending and candidate authority."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from src.commands import hosted_fixture
from src.commands import postgres_batch as batch, postgres_batch_results as results, postgres_batch_worker as worker
from src.commands import postgres_candidate_admission as admission
from src.commands.schema import CommandError, authorize, utc_datetime, utc_text
from src.editorial.policy import valid_policy
from src.editorial.revisions import fingerprint
from src.storage import postgres_projection as p
from src.two_bot import negative_cache
from src.two_bot.candidate_derivation import has_ghcn_reference
from src.two_bot.sourced_generation import prepare as prepare_plan, identity as plan_identity, refuse, source_bundle

INPUT = "sourced-generation-input-v1"
RESERVATION = "sourced-generation-reservation-v1"
JOB = "sourced-generation-job-v1"
CAPTURE = "sourced-generation-capture-v1"
RESOLUTION = "sourced-generation-resolution-v1"
MAX_INPUT = 131072
REVISION_INPUT_LOOKUP_LIMIT = 64
FIELDS = {"schema_version", "source_key", "source_revision", "captured_at", "useful_until", "urgent", "bundle", "save"}
RESERVATION_FIELDS = {"schema_version", "basis", "provider", "role", "model", "policy_sha256",
    "brief_ids", "reserve_micro_usd", "valid_from", "valid_until"}
# Editor media commands that use a saved draft's current source evidence. Removal
# only invalidates, so it stays available while a source cannot be resolved.
EDITOR_SOURCE_ACTIONS = frozenset({"prepare_media_revision", "attach_media_revision", "review_media_revision",
    "request_revision_checks", "approve_media_revision"})


def configuration(authority):
    load = getattr(authority, "generation_configuration", None)
    refuse(hosted_fixture.allowed(authority) and callable(load), "sourced_generation_unavailable")
    assert callable(load)
    value = p._decode(p._canonical(load()))
    refuse(isinstance(value, dict) and (set(value) == {"current_inputs", "reservation"} or set(value) == {"schema_version", "current_inputs", "reservations"} and type(value["schema_version"]) is int and value["schema_version"] == 2), "generation_configuration_invalid")
    ids = value["current_inputs"]
    refuse(isinstance(ids, list) and len(ids) <= 16
        and all(isinstance(i, str) and re.fullmatch(r"[a-f0-9]{64}", i) for i in ids)
        and len(set(ids)) == len(ids), "generation_configuration_invalid")
    if "reservations" in value:
        refuse(type(value["reservations"]) is dict and set(value["reservations"]) == {"batch", "synchronous"}, "generation_configuration_invalid")
    reserves = [value["reservation"]] if "reservation" in value else list(value["reservations"].values())
    for reserve in reserves:
        if reserve is None and "reservations" in value:
            continue
        refuse(isinstance(reserve, dict) and set(reserve) == {"estimate_sha256", "reserve_micro_usd"}, "generation_reservation_invalid")
        from src.commands.spend_journal import _amount, _sha
        _amount(reserve["reserve_micro_usd"], positive=True)
        _sha(reserve["estimate_sha256"])
    return value


def private_configuration(path):
    """Reread an explicitly named owner-only local file; never discover secrets."""
    path = Path(path)
    refuse(path.is_absolute(), "generation_configuration_invalid")
    def load():
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            meta = os.fstat(stream.fileno())
            refuse(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.getuid()
                and stat.S_IMODE(meta.st_mode) == 0o600 and meta.st_size <= 16384, "generation_configuration_invalid")
            from src.commands.preview_ingress import strict_json
            return strict_json(stream.read(16385))
    return load


def record(c, namespace, identity, value):
    raw, fields = p._snapshot(value)
    return p.PostgresProjectionRepository._record(c, namespace, identity, raw, fields)


def read(c, namespace, identity):
    return p.PostgresProjectionRepository._read(c, namespace, identity)[1]


def exists(c, namespace, identity):
    return c.execute("SELECT 1 FROM theheat_projection.versions WHERE namespace=%s AND snapshot_id=%s", (namespace, identity)).fetchone() is not None


def document(value):
    refuse(isinstance(value, dict) and set(value) == FIELDS and type(value["schema_version"]) is int
        and value["schema_version"] in (1, 2), "generation_input_invalid")
    refuse(len(p._canonical(value)) <= MAX_INPUT, "generation_input_bound")
    for k in ("source_key", "source_revision"):
        refuse(isinstance(value[k], str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value[k]), "generation_source_invalid")
    from src.commands import fews_seasonal_generation as fews, hko_autumn_generation as hko
    from src.commands import hko_comparison_generation as comparison
    from src.commands import hko_daily_generation as warm_low
    from src.commands import hko_thunder_generation as thunder
    from src.commands.nws_rainfall_generation import KIND as NWS_KIND, SOURCE_KEY as NWS_KEY, validate_reference
    nws = value["source_key"] == NWS_KEY
    observatory = value["source_key"] == hko.SOURCE_KEY
    daily_minimum = value["source_key"] == warm_low.SOURCE_KEY
    daily_comparison = value["source_key"] == comparison.SOURCE_KEY
    seasonal = value["source_key"] == fews.SOURCE_KEY
    bundle = value["bundle"]
    retained_kinds = {NWS_KEY: NWS_KIND, hko.SOURCE_KEY: hko.KIND, fews.SOURCE_KEY: fews.KIND,
                      warm_low.SOURCE_KEY: warm_low.KIND, comparison.SOURCE_KEY: comparison.KIND,
                      thunder.SOURCE_KEY: thunder.KIND}
    retained_kind = retained_kinds.get(value["source_key"])
    if retained_kind is not None or isinstance(bundle, dict) and bundle.get("signal_kind") in retained_kinds.values():
        refuse(retained_kind is not None and value["schema_version"] == 1 and value["urgent"] is True
               and isinstance(bundle, dict) and bundle.get("signal_kind") == retained_kind, "generation_source_unknown")
    else:
        refuse(value["schema_version"] == 2 and value["source_key"] == "ghcn"
            or value["schema_version"] == 1 and value["source_key"] != "__init__" and
            (Path(__file__).resolve().parents[1]/"orchestrator"/"sources"/(value["source_key"]+".py")).is_file(),
            "generation_source_unknown")
        refuse(not isinstance(bundle, dict) or not comparison.comparison_family(bundle), "generation_source_unknown")
    refuse(type(value["urgent"]) is bool, "generation_input_invalid")
    refuse(utc_datetime(value["captured_at"]) < utc_datetime(value["useful_until"]), "generation_window_invalid")
    if value["schema_version"] == 2:
        from src.two_bot.ghcn_claim_view import structural_view
        refuse(value["source_key"] == "ghcn" and value["urgent"] is True, "generation_input_invalid")
        structural_view(value["bundle"])
    else:
        refuse(not has_ghcn_reference(value["bundle"]), "generation_input_invalid")
        source_bundle(value["bundle"])
    admission._save(value["save"], value["bundle"])
    context = value["save"]["review_context"]
    if nws:
        refuse(isinstance(context, dict) and set(context) == {"nws_retained_reports"}, "nws_generation_reference")
        validate_reference(context["nws_retained_reports"])
    elif observatory:
        refuse(isinstance(context, dict) and set(context) == {hko.REFERENCE_KEY}, "hko_report_reference")
        hko.validate_reference(context[hko.REFERENCE_KEY])
    elif daily_minimum:
        refuse(isinstance(context, dict) and set(context) == {warm_low.REFERENCE_KEY}, "hko_daily_report_reference")
        warm_low.validate_reference(context[warm_low.REFERENCE_KEY])
    elif daily_comparison:
        refuse(isinstance(context, dict) and set(context) == {comparison.REFERENCE_KEY}, "hko_comparison_reference")
        comparison.validate_reference(context[comparison.REFERENCE_KEY])
    elif value["source_key"] == thunder.SOURCE_KEY:
        refuse(isinstance(context, dict) and set(context) == {thunder.REFERENCE_KEY}, "hko_thunder_report_reference")
        thunder.validate_reference(context[thunder.REFERENCE_KEY])
    elif seasonal:
        refuse(isinstance(context, dict) and set(context) == {fews.REFERENCE_KEY}, "fews_report_reference")
        fews.validate_reference(context[fews.REFERENCE_KEY])
    else:
        dump = bundle.get("raw_signal_dump")
        evidence = dump.get("evidence") if isinstance(dump, dict) else None
        refuse(not (context and any(key in context for key in (
                    hko.REFERENCE_KEY, fews.REFERENCE_KEY, warm_low.REFERENCE_KEY,
                    comparison.REFERENCE_KEY, thunder.REFERENCE_KEY)))
               and not value["save"]["event_id"].startswith("hko-hq-autumn:")
               and value["save"]["event_id"] not in {fews.EVENT_ID, warm_low.EVENT_ID, thunder.EVENT_ID}
               and not fews.names_reviewed_report(bundle, value["source_revision"])
               and not warm_low.names_reviewed_report(bundle, value["source_revision"])
               and not thunder.names_reviewed_report(bundle, value["source_revision"])
               and not (isinstance(evidence, dict) and evidence.get("source_product") in (hko.SOURCE_KEY, fews.SOURCE_KEY, warm_low.SOURCE_KEY)),
               "generation_source_unknown")
    return value


def reservation_document(value):
    """An invented local allowance, never a price quote or production grant."""
    sync = isinstance(value, dict) and type(value.get("schema_version")) is int and value["schema_version"] == 2
    extra = {"execution_mode", "samples", "max_attempts", "read_budget_seconds"} if sync else set()
    refuse(isinstance(value, dict) and set(value) == RESERVATION_FIELDS | extra
        and type(value["schema_version"]) is int and value["schema_version"] == (2 if sync else 1), "generation_reservation_invalid")
    if sync:
        refuse(value["execution_mode"] == "synchronous" and all(type(value[k]) is int and value[k] == n
            for k,n in (("samples",1),("max_attempts",1),("read_budget_seconds",180))), "generation_reservation_invalid")
    refuse(value["basis"] == "invented_local_allowance" and value["provider"] == "anthropic"
        and value["role"] == "writer", "generation_reservation_invalid")
    refuse(isinstance(value["model"], str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}", value["model"])
        and isinstance(value["policy_sha256"], str) and re.fullmatch(r"[a-f0-9]{64}", value["policy_sha256"]),
        "generation_reservation_invalid")
    ids = value["brief_ids"]
    refuse(isinstance(ids, list) and 1 <= len(ids) <= 16
        and all(isinstance(i, str) and re.fullmatch(r"[a-f0-9]{64}", i) for i in ids)
        and len(set(ids)) == len(ids), "generation_reservation_invalid")
    refuse(type(value["reserve_micro_usd"]) is int and 1 <= value["reserve_micro_usd"] <= 10**12,
        "generation_reservation_invalid")
    refuse(utc_datetime(value["valid_from"]) < utc_datetime(value["valid_until"]), "generation_reservation_invalid")
    return value


def current_reservation(c, reserve, identity, policy, now, *, synchronous=False):
    refuse(type(reserve) is dict, "generation_reservation_missing")
    digest = reserve["estimate_sha256"]
    refuse(exists(c, RESERVATION, digest), "generation_reservation_missing")
    value = reservation_document(read(c, RESERVATION, digest))
    refuse(p._sha(p._canonical(value)) == digest and value["schema_version"] == (2 if synchronous else 1), "generation_reservation_mismatch")
    refuse(value["reserve_micro_usd"] == reserve["reserve_micro_usd"]
        and identity in value["brief_ids"] and value["provider"] == policy["models"]["writer_provider"]
        and value["model"] == policy["models"]["writer"] and value["policy_sha256"] == fingerprint(policy),
        "generation_reservation_mismatch")
    refuse(utc_datetime(value["valid_from"]) <= now < utc_datetime(value["valid_until"]), "generation_reservation_expired")


def current(authority, c, identity, policy, now, *, resolved=None, require_reservation=True):
    hosted_fixture.profile(c, authority.environment)
    config = configuration(authority)
    refuse(identity in config["current_inputs"], "generation_source_superseded")
    value = document(read(c, INPUT, identity))
    refuse(p._sha(p._canonical(value)) == identity, "generation_input_mismatch")
    if value["schema_version"] == 2:
        source_bundle(value["bundle"], resolved=resolved)
    # A configuration cannot nominate two current versions of the same event.
    keys = []
    for other in config["current_inputs"]:
        item = document(read(c, INPUT, other))
        keys.append((item["source_key"], item["save"]["event_id"]))
    refuse(len(set(keys)) == len(keys), "generation_configuration_invalid")
    refuse(utc_datetime(value["captured_at"]) <= now < utc_datetime(value["useful_until"]), "generation_source_expired")
    refuse(not value["urgent"] or config.get("schema_version") == 2, "urgent_input_not_batchable")
    refuse(valid_policy(policy) and policy["flags"]["writer_samples"] == 1
        and policy["flags"]["critic_enabled"] and policy["flags"]["safety_llm_enabled"], "generation_policy_unavailable")
    refuse(os.environ.get("THEHEAT_PRODUCTION_PAUSED") != "1", "production_paused")
    from src.commands import fews_seasonal_generation as fews, hko_autumn_generation as hko
    from src.commands import hko_comparison_generation as comparison
    from src.commands import hko_daily_generation as warm_low
    from src.commands import hko_thunder_generation as thunder
    from src.commands.nws_rainfall_generation import SOURCE_KEY as NWS_KEY, assert_current
    if value["source_key"] == NWS_KEY:
        assert_current(authority, c, value, now)
    elif value["source_key"] == hko.SOURCE_KEY:
        hko.assert_current(authority, c, value, now)
    elif value["source_key"] == fews.SOURCE_KEY:
        fews.assert_current(authority, c, value, now)
    elif value["source_key"] == warm_low.SOURCE_KEY:
        warm_low.assert_current(authority, c, value, now)
    elif value["source_key"] == comparison.SOURCE_KEY:
        comparison.assert_current(authority, c, value, now)
    elif value["source_key"] == thunder.SOURCE_KEY:
        thunder.assert_current(authority, c, value, now)
    reserve = config["reservations"]["synchronous" if value["urgent"] else "batch"] if "reservations" in config else config["reservation"]
    if require_reservation:
        current_reservation(c, reserve, identity, policy, now, synchronous=value["urgent"])
    if not value["urgent"] and "reservations" in config:
        config = dict(current_inputs=config["current_inputs"], reservation=reserve)
    return value, config


def retained_report_expiry(*, kind=None, source=None):
    """Named clock fence for retained, server-enrolled writer inputs."""
    from src.commands import fews_seasonal_generation as fews, hko_autumn_generation as hko
    from src.commands import hko_comparison_generation as comparison
    from src.commands import hko_daily_generation as warm_low
    from src.commands import hko_thunder_generation as thunder
    from src.commands.nws_rainfall_generation import KIND as NWS_KIND, SOURCE_KEY as NWS_KEY

    if kind == fews.KIND or source == fews.SOURCE_KEY:
        return fews.EXPIRY
    if kind == hko.KIND or source == hko.SOURCE_KEY:
        return "hko_report_review_expired"
    if kind == warm_low.KIND or source == warm_low.SOURCE_KEY:
        return warm_low.EXPIRY
    if kind == comparison.KIND or source == comparison.SOURCE_KEY:
        return comparison.EXPIRY
    if kind == thunder.KIND or source == thunder.SOURCE_KEY:
        return thunder.EXPIRY
    if kind == NWS_KIND or source == NWS_KEY:
        return "nws_generation_window_changed"
    return None


def prepare(authority, c, state, version, command, actor, *, now, policy, editorial_policy, resolved=None):
    authorize(actor, command.action)
    refuse(actor.subject == command.actor_subject and actor.authentication_context == command.authentication_context,
           "generation_actor_changed")
    refuse(not policy.enabled and policy.epoch is None and now < utc_datetime(command.expires_at), "generation_command_expired")
    refs = command.payload
    refuse(refs["expected_state_version"] == version and refs["expected_policy_sha256"] == fingerprint(editorial_policy), "generation_context_changed")
    refuse(refs["brief_id"] == refs["brief_sha256"], "generation_input_mismatch")
    value, config = current(authority, c, refs["brief_id"], editorial_policy, now, resolved=resolved)
    from src.two_bot.engine_boundary import duplicate_purchases
    # One purchase per source revision/event across engines: an urgent twin of a
    # batch brief (even one whose submission outcome is unknown) cannot buy again.
    current_values = {i: read(c, INPUT, i) for i in configuration(authority)["current_inputs"]}
    refuse(refs["brief_id"] not in duplicate_purchases(current_values), "generation_duplicate_engine_purchase")
    _, _, context, key = plan_identity(value, state, editorial_policy, now=now, epoch=admission.PAUSED_EPOCH, resolved=resolved)
    from src.commands import postgres_synchronous_generation as sync
    retained_purchase_guard(c, value, refs["brief_id"], sync.JOB if value["urgent"] else JOB,
        ("gss_" if value["urgent"] else "gs_") + key)
    from src.commands.postgres_important_variants import ordinary_guard
    ordinary_guard(c, value, refs["brief_id"])
    bundle = source_bundle(value["bundle"], resolved=resolved)
    refuse(negative_cache.should_skip(state, value["save"]["event_id"], bundle, now=now) is None, "generation_negative_cache")
    if value["urgent"]:
        return sync.prepare(c, value, config, state, editorial_policy, now, authority.environment, resolved=resolved)
    job = "gs_"+key
    reused = exists(c, JOB, job)
    if reused:
        saved = read(c, JOB, job)
        refuse(saved["brief_id"] == refs["brief_id"] and saved["context"] == context, "generation_job_changed")
        registration = batch.read(c, job, environment=authority.environment)
        refuse(saved["reservation"] == config["reservation"], "generation_reservation_changed")
    else:
        from src.two_bot.batch_contract import BatchContractError
        try:
            raw, memory, _, _ = prepare_plan(value, state, editorial_policy, now=now, epoch=admission.PAUSED_EPOCH)
        except BatchContractError:
            raise CommandError("generation_window_or_request_invalid", "Retained brief cannot enter this batch lane") from None
        sha = hashlib.sha256(raw).hexdigest()
        plan = json.loads(raw)
        reservation = dict(config["reservation"], intent_id="writer_"+key, job_id=job,
            request_sha256=sha, provider="anthropic", model=editorial_policy["models"]["writer"], role="writer")
        from src.commands.spend_journal import SpendError
        try:
            registration = batch.register(c, raw, expected_plan_sha256=sha, reservation=reservation,
                                         now=utc_text(now), environment=authority.environment)
        except SpendError as exc:
            if str(exc) not in {"spending_allowance_exhausted", "spend_limits_not_configured"}:
                raise
            raise CommandError(str(exc), "Generation spending allowance is unavailable") from None
        record(c, JOB, job, dict(brief_id=refs["brief_id"], memory=memory, context=context,
            reservation=config["reservation"], negative_cache_input_sha=negative_cache.bundle_fingerprint(bundle, state, now=now),
            negative_cache_epoch=negative_cache.decision_epoch(), custom_id=plan["requests"][0]["custom_id"]))
    return dict(brief_id=refs["brief_id"], job_id=job, plan_sha256=registration["plan_sha256"],
        intent_id=registration["intent_id"], generation_status="reused" if reused else "queued")


def runner_identity(authority, c, command_id):
    stored = authority._intent(c, command_id)
    completed = authority._result(c, command_id)
    refuse(stored is not None and completed is not None and completed.get("status") == "applied"
        and stored[0].action == "request_sourced_generation", "generation_not_accepted")
    command = stored[0]
    refs = completed["generation"]
    job = read(c, JOB, refs["job_id"])
    refuse(job["brief_id"] == refs["brief_id"], "generation_job_changed")
    return command, refs, job


def runner_context(authority, c, command_id, resolve, state, policy, now):
    command, refs, job = runner_identity(authority, c, command_id)
    try:
        actor = resolve(command.actor_subject)
    except Exception:
        raise CommandError("authorization_unavailable", "Generation operator authorization is unavailable") from None
    refuse(actor is not None, "forbidden")
    authorize(actor, command.action)
    refuse(actor.subject == command.actor_subject and actor.authentication_context == command.authentication_context, "forbidden")
    value, config = current(authority, c, refs["brief_id"], policy, now)
    from src.two_bot.memory import build_memory_slice
    memory = build_memory_slice(deepcopy(state), source_bundle(value["bundle"]), now=now).to_dict()
    refuse(job["brief_id"] == refs["brief_id"] and job["context"] == dict(bundle_sha256=fingerprint(value["bundle"]),
        memory_sha256=fingerprint(memory), policy_sha256=fingerprint(policy), publication_epoch=admission.PAUSED_EPOCH), "generation_context_changed")
    refuse(job["reservation"] == config["reservation"], "generation_reservation_changed")
    return refs, job, value


def capture(authority, c, refs, job, value, state, version, policy, now, owner):
    job_id = refs["job_id"]
    index = results.index(c, {"job_id": job_id}, now=utc_text(now), environment=authority.environment)
    refuse(index["chosen_receipt_id"] is not None, "generation_result_unavailable")
    leased = worker.apply(c, "acquire", dict(job_id=job_id, owner=owner, ttl_seconds=60), now=utc_text(now), environment=authority.environment)
    payload = dict(job_id=job_id, owner=owner, fence=leased["lease"]["fence"], receipt_id=index["chosen_receipt_id"], current_context=job["context"])
    review = results.evaluate(c, payload, now=utc_text(now), environment=authority.environment)
    row = next((row for row in review["report"]["rows"] if row["custom_id"] == job["custom_id"]), None)
    if row is not None and row["blocked_reasons"] == ["writer_kill"]:
        return retain_kill(authority, c, refs, job, value, state, version, now, index, row)
    refuse(row is not None and row["eligible_for_checks"], "generation_candidate_unavailable")
    assert row is not None
    if exists(c, CAPTURE, job_id):
        saved = read(c, CAPTURE, job_id)
        refuse(saved["candidate_id"] == row["candidate_id"], "generation_candidate_changed")
        return saved
    candidate = admission.capture(c, dict(job_id=job_id, custom_id=job["custom_id"], receipt_id=index["chosen_receipt_id"],
        owner=owner, fence=leased["lease"]["fence"], bundle=value["bundle"], memory=job["memory"], save=value["save"]),
        version=version, state=state, policy=policy, now=now, environment=authority.environment)
    record(c, CAPTURE, job_id, candidate)
    return candidate


def retain_kill(authority, c, refs, job, value, state, version, now, index, row):
    from src.commands.postgres_authority import NAMESPACE
    from src.two_bot import writer
    job_id = refs["job_id"]
    receipts = results._receipts(c, job_id, index["submission"]["grant_id"])
    receipt = next(r for r in receipts if r["receipt_id"] == index["chosen_receipt_id"])
    if exists(c, RESOLUTION, job_id):
        saved = read(c, RESOLUTION, job_id)
        refuse(saved["receipt_id"] == receipt["receipt_id"], "generation_result_changed")
        return dict(terminal=True, reason="writer_kill", cost_usd=None)
    parsed = json.loads(receipt["results"])
    verdict = writer._parse_writer_json(parsed["result"]["message"]["content"][0]["text"])
    updated = deepcopy(state)
    disposition = dict(cacheable=verdict.kill_scope == "evidence" and verdict.kill_code in negative_cache.EVIDENCE_KILL_CODES,
        kill_scope=verdict.kill_scope, kill_code=verdict.kill_code, kill_stage="writer", kill_reason=verdict.kill_reason,
        negative_cache_input_sha=job["negative_cache_input_sha"], negative_cache_epoch=job["negative_cache_epoch"])
    negative_cache.record_result(updated, value["save"]["event_id"], source_bundle(value["bundle"]), disposition,
                                 now=utc_datetime(receipt["recorded_at"]))
    if updated != state:
        refuse(version < p.MAX_INTEGER, "authority_version_exhausted")
        record(c, NAMESPACE, str(version+1), updated)
        c.execute("UPDATE theheat_commands.state SET version=%s,snapshot_id=%s WHERE singleton=1", (version+1, str(version+1)))
    record(c, RESOLUTION, job_id, dict(receipt_id=receipt["receipt_id"], recorded_at=utc_text(now),
        negative_cache_updated=updated != state, usage_status=row["usage_status"], cost_usd=None))
    return dict(terminal=True, reason="writer_kill", cost_usd=None)


def writer_usage(authority, c, job_id, now):
    """One chosen receipt's bounded observations; never sum, price or settle."""
    from src.two_bot.usage_observations import CONTRACT, observe_response
    token_keys = [key for key in CONTRACT["counts"]["anthropic"] if "tokens" in key]
    job = read(c, JOB, job_id)
    registered = batch.read(c, job_id, environment=authority.environment)
    index = results.index(c, {"job_id": job_id}, now=utc_text(now), environment=authority.environment)
    row = dict(job_id=job_id, custom_id=job["custom_id"], receipt_id=index["chosen_receipt_id"],
        intent_id=registered["intent_id"], reservation_state=registered["reservation_state"],
        usage_status="absent", counts=dict.fromkeys(token_keys), cost_usd=None, cost_status="unreconciled")
    if row["receipt_id"] is None:
        return row
    receipt = next(item for item in results._receipts(c, job_id, index["submission"]["grant_id"])
                   if item["receipt_id"] == row["receipt_id"])
    try:
        entries = [json.loads(line) for line in receipt["results"].splitlines() if line.strip()]
        matched = [item for item in entries if item.get("custom_id") == job["custom_id"]]
        if len(matched) != 1:
            raise ValueError("ambiguous_usage_row")
        result = matched[0]["result"]
        message = result.get("message") if result.get("type") == "succeeded" else None
        observed = observe_response("writer", message, None, "anthropic")
        row.update(usage_status=observed["usage_status"], counts={key: observed["counts"][key] for key in token_keys})
    except (ValueError, KeyError, TypeError, AttributeError):
        row["usage_status"] = "invalid"
    return row


def project(authority, c, state, version, policy, now):
    if not callable(getattr(authority, "generation_configuration", None)):
        return dict(schema_version=1, enabled=False, disabled_reason="sourced_generation_unavailable", briefs=[])
    config = configuration(authority)
    rows = []
    from src.two_bot.engine_boundary import duplicate_purchases
    duplicates = duplicate_purchases({i: read(c, INPUT, i) for i in config["current_inputs"]})
    for identity in config["current_inputs"]:
        value = document(read(c, INPUT, identity))
        if identity in duplicates:
            # Same source revision/event under two briefs: neither engine may buy it.
            rows.append(dict(brief_id=identity, brief_sha256=identity, source_key=value["source_key"],
                event_id=value["save"]["event_id"], signal_kind=value["bundle"]["signal_kind"],
                where=str(value["bundle"]["where"])[:512], when=str(value["bundle"]["when"])[:512],
                captured_at=value["captured_at"], useful_until=value["useful_until"], expected_state_version=version,
                expected_policy_sha256=fingerprint(policy), status="blocked", job_id=None, writer_usage=None,
                execution_mode="synchronous" if value["urgent"] else "batch",
                reason="generation_duplicate_engine_purchase"))
            continue
        row = dict(brief_id=identity, brief_sha256=identity, source_key=value["source_key"],
            event_id=value["save"]["event_id"], signal_kind=value["bundle"]["signal_kind"],
            where=str(value["bundle"]["where"])[:512], when=str(value["bundle"]["when"])[:512],
            captured_at=value["captured_at"], useful_until=value["useful_until"], expected_state_version=version,
            expected_policy_sha256=fingerprint(policy), status="ready", job_id=None, writer_usage=None,
            execution_mode="synchronous" if value["urgent"] else "batch")
        from src.commands import postgres_synchronous_generation as sync
        try:
            retained_purchase_guard(c, value, identity, sync.JOB if value["urgent"] else JOB, None)
        except CommandError as exc:
            row.update(status="blocked", reason=exc.code)
            rows.append(row)
            continue
        if value["schema_version"] == 2:
            from src.commands import postgres_synchronous_generation as sync
            row["status"] = "pending_validation"
            row["reason"] = "ghcn_source_validation_required"
            jobs = jobs_for(c, identity, sync.JOB)
            if len(jobs) == 1:
                row.update(sync.project(c, jobs[0]))
                if row["status"] == "ready":
                    row["status"] = "pending_validation"
            elif jobs:
                row["status"] = "blocked"
                row["reason"] = "generation_multiple_retained_jobs"
            if now >= utc_datetime(value["useful_until"]):
                row["status"] = "expired"
            rows.append(row)
            continue
        try:
            current(authority, c, identity, policy, now)
            _, _, _, key = plan_identity(value, state, policy, now=now, epoch=admission.PAUSED_EPOCH)
            if value["urgent"]:
                from src.commands import postgres_synchronous_generation as sync
                row.update(sync.project(c, "gss_"+key))
                row["execution_mode"] = "synchronous"
                rows.append(row)
                continue
            job_id = "gs_"+key
            if exists(c, JOB, job_id):
                row["job_id"] = job_id
                saved = worker.apply(c, "status", {"job_id": job_id}, now=utc_text(now), environment=authority.environment)
                row["writer_usage"] = writer_usage(authority, c, job_id, now)
                row["status"] = {"registered": "queued", "reserved": "queued", "ready": "queued", "submitted": "submitted"}.get(saved["state"], "reconciliation_required")
                if exists(c, CAPTURE, job_id):
                    row["status"] = "candidate_ready"
                elif exists(c, RESOLUTION, job_id):
                    row["status"] = "terminal"
        except (CommandError, ValueError) as exc:
            row["reason"] = exc.code if isinstance(exc, CommandError) else "source_validation_unavailable"
            row["status"] = "expired" if now >= utc_datetime(value["useful_until"]) else "blocked"
        from src.commands.postgres_important_variants import project_brief
        rows.append(project_brief(authority, c, row, state, version, policy, now))
    return dict(schema_version=1, enabled=True, disabled_reason=None, briefs=rows)


def candidates(authority, c):
    identities = []
    for identity in configuration(authority)["current_inputs"]:
        from src.commands import postgres_synchronous_generation as sync
        for namespace in (JOB, sync.JOB):
            identities.extend(candidates_for(c, identity, namespace))
            refuse(len(identities) <= 16, "generation_candidate_capacity")
    from src.commands.postgres_important_variants import candidate_inputs
    identities.extend(candidate_inputs(authority, c))
    refuse(len(identities) <= 16, "generation_candidate_capacity")
    return tuple(identities)


def jobs_for(c, identity, namespace):
    rows = c.execute("""SELECT f.snapshot_id FROM theheat_projection.fields f
        JOIN theheat_projection.artifacts a ON a.sha=f.artifact_sha
        WHERE f.namespace=%s AND f.name_json=%s AND a.payload=%s
        ORDER BY f.snapshot_id LIMIT 17""", (namespace, b'"brief_id"', json.dumps(identity).encode())).fetchall()
    refuse(len(rows) <= 16, "generation_candidate_capacity")
    return [row[0] for row in rows]


def retained_revision_input_ids(c, value):
    """Find existing inputs for the exact source revision under the shared lookup bound."""
    rows = c.execute("""SELECT k.snapshot_id FROM theheat_projection.fields k
        JOIN theheat_projection.artifacts ka ON ka.sha=k.artifact_sha
        JOIN theheat_projection.fields r ON r.namespace=k.namespace AND r.snapshot_id=k.snapshot_id
        JOIN theheat_projection.artifacts ra ON ra.sha=r.artifact_sha
        WHERE k.namespace=%s AND k.name_json=%s AND ka.payload=%s
          AND r.name_json=%s AND ra.payload=%s ORDER BY k.snapshot_id LIMIT %s""",
        (INPUT, b'"source_key"', p._canonical(value["source_key"]), b'"source_revision"',
         p._canonical(value["source_revision"]), REVISION_INPUT_LOOKUP_LIMIT + 1)).fetchall()
    refuse(len(rows) <= REVISION_INPUT_LOOKUP_LIMIT, "generation_purchase_lookup_bound")
    return [row[0] for row in rows]


def hold_retained_deadline(c, value, *, code):
    """New evidence retrieval cannot extend a retained issue's useful window."""
    deadline = utc_datetime(value["useful_until"])
    event_id = value["save"]["event_id"]
    retained_ids = retained_revision_input_ids(c, value)
    for identity in retained_ids:
        retained = document(read(c, INPUT, identity))
        if retained["save"]["event_id"] == event_id:
            refuse(deadline <= utc_datetime(retained["useful_until"]), code)
    return retained_ids


def retained_purchase_guard(c, value, brief_id, namespace, job_id):
    """Check both durable engines while holding the caller's state-row lock.

    Current configuration is only a view; removing an old brief cannot release
    its registered/reserved/unknown purchase. Query retained input identities
    by source and revision, bound artifact reads, then compare the exact story
    identity. Existing job records are the claim; no migration or new backend
    is needed, including for jobs registered before this guard existed.
    """
    from src.commands import postgres_synchronous_generation as sync
    from src.two_bot.engine_boundary import purchase_identity

    identity = purchase_identity(value)
    for retained_id in retained_revision_input_ids(c, value):
        if purchase_identity(read(c, INPUT, retained_id)) != identity:
            continue
        for retained_namespace in (JOB, sync.JOB):
            for retained_job in jobs_for(c, retained_id, retained_namespace):
                refuse(retained_id == brief_id and retained_namespace == namespace
                    and (job_id is None or retained_job == job_id),
                    "generation_duplicate_engine_purchase")


def candidates_for(c, identity, namespace):
    identities = []
    for job_id in jobs_for(c, identity, namespace):
        refuse(read(c, namespace, job_id)["brief_id"] == identity, "generation_input_mismatch")
        if exists(c, CAPTURE, job_id):
            identities.append(read(c, CAPTURE, job_id)["admission_input_id"])
            refuse(len(identities) <= 16, "generation_candidate_capacity")
    return identities


def prepare_ghcn_command(authority, command_id, *, executed=False):
    """Resolve before the mutation connection. Completed command reads stay passive."""
    # Unconfigured authorities retain their original single-transaction path.
    # Actual GHCN work still requires an exact resolved scientific context.
    if not hasattr(authority, "ghcn_baseline"):
        return None
    from src.commands import postgres_synchronous_generation as sync
    with authority.projections._connection() as c:
        authority._validate(c)
        if command_id is None:
            row=c.execute("SELECT i.command_id FROM theheat_commands.intents i LEFT JOIN theheat_commands.results r USING(command_id) WHERE r.command_id IS NULL ORDER BY i.sequence LIMIT 1").fetchone()
            if row is None:
                return None
            command_id=row[0]
        stored=authority._intent(c,command_id)
        if stored is None or (not executed and authority._result(c,command_id) is not None):
            return None
        command=stored[0]
        if command.action == "request_sourced_generation":
            value=document(read(c,INPUT,command.payload["brief_id"]))
            bundle=value["bundle"]
        elif command.action in {"request_candidate_checks","admit_checked_candidate"} and command.payload.get("origin_kind")=="synchronous_writer_v1":
            value=admission.read_input(c,command.payload)
            bundle=sync.job(c,value["generation_id"])["bundle"]
        elif command.action in EDITOR_SOURCE_ACTIONS and len(command.targets)==1:
            # The saved draft names its compact claim. The command boundary still
            # verifies that draft, origin and claim against the locked state.
            _,state=authority._state(c)
            drafts=[d for d in state.get("drafts",[]) if isinstance(d,dict) and d.get("id")==command.targets[0].draft_id]
            if len(drafts)!=1:
                return None
            context=drafts[0].get("review_context")
            two_bot=context.get("two_bot") if isinstance(context,dict) else None
            bundle=two_bot.get("bundle") if isinstance(two_bot,dict) else None
        else:
            return None
        if not has_ghcn_reference(bundle):
            return None
    if command.action in EDITOR_SOURCE_ACTIONS:
        from src.storage.cyclone_supply import CycloneSupplyError
        try:
            return prepare_ghcn_bundle(authority,bundle)
        except CycloneSupplyError as exc:
            # A malformed saved reference is a durable editor refusal, not an
            # infrastructure fault that would hold the command queue.
            return GhcnPreparationFailure(str(exc))
    return prepare_ghcn_bundle(authority,bundle)


def retain_ghcn(authority, run_id, selection, *, clock):
    """Only the operator-owned source resolver may retain schema2; never allowlist it."""
    from datetime import date, datetime, timedelta, timezone
    from src.two_bot.ghcn_claim_view import prepare_execution, json_tree
    from src.storage.ghcn_runtime_inputs import ghcn
    prepared=prepare_execution(authority,run_id,selection)
    claim=prepared.claim
    source_revision=fingerprint(dict(reference=claim.reference,view_sha256=claim.view_sha256,
        policy_sha256=prepared.checkpoint["policy_sha256"]))
    with authority.projections._connection(writing=True) as c:
        authority._validate(c)
        version,state=authority._state(c,lock=True)
        prepared.current(authority,c,state,version)
        now=utc_datetime(clock())
        rows=c.execute("""SELECT f.snapshot_id FROM theheat_projection.fields f
            JOIN theheat_projection.artifacts a ON a.sha=f.artifact_sha
            WHERE f.namespace=%s AND f.name_json=%s AND a.payload=%s ORDER BY f.snapshot_id LIMIT 2""",
            (INPUT,b'"source_revision"',json.dumps(source_revision).encode())).fetchall()
        refuse(len(rows)<=1,"generation_duplicate_enrollment")
        if rows:
            saved=document(read(c,INPUT,rows[0][0]))
            refuse(saved["source_key"]=="ghcn" and saved["bundle"]==json_tree(claim.verify_saved(saved["bundle"]).to_dict())
                and saved["save"]==prepared.save,"generation_enrollment_changed")
            return dict(brief_id=rows[0][0],brief_sha256=rows[0][0])
        day=date.fromisoformat(selection["signal_date"])
        refuse(0 <= (now.date()-day).days <= ghcn.MAX_OBS_AGE_DAYS,"ghcn_observation_stale")
        expiry=datetime.combine(day+timedelta(days=ghcn.MAX_OBS_AGE_DAYS+1),datetime.min.time(),tzinfo=timezone.utc)
        deadline=min(now+timedelta(hours=1),expiry)
        refuse((deadline-now).total_seconds()>600,"generation_window_or_request_invalid")
        from src.two_bot.bundle_capture import capture_bundle
        value=document(dict(schema_version=2,source_key="ghcn",source_revision=source_revision,
            captured_at=utc_text(now),useful_until=utc_text(deadline),urgent=True,bundle=capture_bundle(claim.view).payload(),save=prepared.save))
        identity=p._sha(p._canonical(value))
        record(c,INPUT,identity,value)
        return dict(brief_id=identity,brief_sha256=identity)


@dataclass(frozen=True)
class GhcnPreparationFailure:
    code: str
    claim: object = None

    def current(self,authority,c,state,version):
        raise CommandError(self.code,"Current GHCN source evidence is unavailable")


def prepare_ghcn_bundle(authority,bundle):
    from src.two_bot.ghcn_claim_view import prepare_execution, structural_view
    from src.storage.cyclone_supply import CycloneSupplyError
    reference=structural_view(bundle)
    try:
        context=prepare_execution(authority,reference["source_run_id"],reference["selection"])
        context.claim.verify_saved(bundle)
        return context
    except CycloneSupplyError as exc:
        return GhcnPreparationFailure(str(exc))
    except OSError:
        return GhcnPreparationFailure("ghcn_baseline_unavailable")
