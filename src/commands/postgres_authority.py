"""Isolated PostgreSQL command/spending core; no production ingress or providers.

Principal/resolver/policy are trusted local adapter inputs, not authentication.
The current pointer, immutable projection and terminal result commit together.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from src.commands import postgres_batch, postgres_batch_results, postgres_batch_worker, postgres_spending
from src.commands import postgres_check_observations, postgres_checks, postgres_media, postgres_media_commands
from src.commands import recovery_provenance
from src.commands.reducer import AutomaticPolicy, reduce_command
from src.commands.schema import SOURCE_ACTIONS, COVERAGE_ACTIONS, REPORT_ACTIONS, GENERATION_ACTIONS, CANDIDATE_ACTIONS, MEDIA_ACTIONS, EDITOR_MEDIA_ACTIONS, Command, CommandError, Principal, authorize, canonical_json, utc_datetime, utc_text
from src.editorial.policy import current_editorial_policy
from src.editorial.revisions import fingerprint
from src.storage import postgres_projection as p

SCHEMA = "theheat_commands"
NAMESPACE = "command-core-v1"
MIGRATION = p.MIGRATION.with_name("002_command_core.sql")
MAX_BODY = 1024 * 1024
MAX_JOURNAL_BYTES = 8 * MAX_BODY


def _id(value: str) -> str:
    try:
        valid = type(value) is str and len(value) == 36 and str(UUID(value)) == value
    except (ValueError, AttributeError):
        valid = False
    p._require(valid, "invalid_command_id")
    return value


def _clock(now: datetime | None) -> datetime:
    if now is not None and not isinstance(now, datetime):
        raise CommandError("invalid_time", "An aware execution clock is required")
    return utc_datetime(utc_text(now if now is not None else datetime.now(UTC)))


def _body(value: dict) -> bytes:
    encoded = p._canonical(value)
    p._require(len(encoded) <= MAX_BODY, "command_record_bound")
    return encoded


def _decode(raw: bytes, digest: str) -> dict:
    p._require(type(raw) is bytes and len(raw) <= MAX_BODY and p._sha(raw) == digest,
               "corrupt_command_record")
    value = p._decode(raw)
    p._require(type(value) is dict and _body(value) == raw, "corrupt_command_record")
    return value


def _command(raw: bytes, digest: str) -> Command:
    value = _decode(raw, digest)
    try:
        command = Command.from_stored(canonical_json(value))
        p._require(command.digest == digest, "corrupt_command_intent")
        return command
    except CommandError:
        raise p.ProjectionError("corrupt_command_intent") from None


def _bind_transitions(state: dict, reduction, command: Command, *, source_invalidation_ids: tuple[str, ...] = ()) -> None:
    """Every domain reduction stays inside its role/command transition binding.

    A violation is an implementation fault, not operator input: it rolls back
    every domain effect and leaves the accepted intent pending.
    """
    from src.commands.command_roles import RoleError, require_transitions
    try:
        require_transitions(state, reduction.state, command.action, tuple(t.draft_id for t in command.targets),
                            source_invalidation_ids=source_invalidation_ids)
    except RoleError as exc:
        raise RuntimeError(exc.code) from None


class PostgresCommandAuthority:
    def __init__(self, *, socket_directory: str | Path, database: str, user: str,
                 port: int = 5432, environment: str = "local"):
        self.projections = p.PostgresProjectionRepository(
            socket_directory=socket_directory, database=database, user=user,
            port=port, environment=environment,
        )
        self.environment = environment

    @classmethod
    def for_hosted_staging(cls, config):
        """Same transactions and role/catalog checks through an explicit TLS input."""
        p._require(cls is PostgresCommandAuthority, "explicit_staging_config_required")
        result = cls.__new__(cls)
        result.projections = p.PostgresProjectionRepository.for_hosted_staging(config)
        result.environment = "preview"
        return result

    def _validate(self, c, *, runtime: bool = True) -> None:
        self.projections._validate(c, runtime=runtime)
        row = c.execute(f"SELECT version,migration_sha,catalog_sha,environment,owner_role,runtime_role FROM {SCHEMA}.metadata WHERE singleton=1").fetchone()
        p._require(row is not None and row[0] == 1 and row[1] == p._sha(MIGRATION.read_bytes()),
                   "unsupported_command_schema")
        from src.commands import postgres_delivery as delivery
        if delivery.upgraded(c):
            delivery.validate_core_catalog(c, row, self.environment)
        else:
            p._require(c.execute("SELECT to_regnamespace('theheat_delivery')").fetchone()[0] is None,
                       "delivery_intermediate_catalog")
            p._require(row[2] == p._catalog(c, SCHEMA), "changed_command_schema")
        p._require(row[3] == self.environment, "command_environment_mismatch")
        roles = c.execute(f"SELECT owner_role,runtime_role FROM {p.SCHEMA}.metadata WHERE singleton=1").fetchone()
        p._require(tuple(row[4:]) == roles, "command_role_mismatch")
        if not runtime:
            p._require(row[4] == self.projections.user, "migration_owner_required")

    @staticmethod
    def _pointer(c, *, lock: bool = False) -> tuple[int, str, str]:
        row = c.execute(f"SELECT version,namespace,snapshot_id FROM {SCHEMA}.state WHERE singleton=1" + (" FOR UPDATE" if lock else "")).fetchone()
        p._require(row is not None and row[1] == NAMESPACE and row[2] == str(row[0]),
                   "corrupt_authority_pointer")
        return row

    @staticmethod
    def _state(c, *, lock: bool = False) -> tuple[int, dict]:
        row = PostgresCommandAuthority._pointer(c, lock=lock)
        _, state = p.PostgresProjectionRepository._read(c, row[1], row[2])
        return row[0], state

    def initialize_media_staging(self) -> None:
        """Explicit owner migration; no attachment or production activation."""
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            postgres_media.install(c, self.environment)

    def initialize_delivery(self, *, now: datetime) -> None:
        """Explicit owner-only local catalog upgrade; never a sender activation."""
        from src.commands import postgres_delivery as delivery, hosted_fixture
        p._require(hosted_fixture.allowed(self, purpose="owner"), "explicit_staging_config_required")
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            delivery.install(c, self.environment, now=_clock(now))

    def configure_delivery(self, path) -> None:
        from src.commands.postgres_delivery import configure
        configure(self, path)

    def delivery_projection(self, draft_id, resolve_principal, *, now):
        from src.commands import postgres_delivery as delivery
        from src.commands.postgres_editor_media import view_claim
        claim = view_claim(self, draft_id)
        with self.projections._connection() as c:
            self._validate(c)
            self._pointer(c, lock=True)
            return delivery.projection(self, c, draft_id, resolve_principal, _clock(now), claim=claim)

    def delivery_content(self, draft_id, intent_id):
        from src.commands import postgres_delivery as delivery
        with self.projections._connection() as c:
            self._validate(c)
            _, state = self._state(c, lock=True)
            return delivery.historical_content(self, c, draft_id, intent_id, state)

    def initialize_media_commands(self) -> None:
        """Explicit owner migration after media staging; no production cutover."""
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            postgres_media_commands.install(c, self.environment)

    def read_media_review(self, command_id: str) -> dict:
        """Trusted local historical read, never current reviewer permission."""
        command_id = _id(command_id)
        with self.projections._connection() as c:
            self._validate(c)
            result = self._result(c, command_id)
            intent = self._intent(c, command_id)
            p._require(result is not None and intent is not None, "media_command_review_not_found")
            assert intent is not None and result is not None
            retained = postgres_media_commands.read(c, intent[0], result, self.environment)
        return retained

    def stage_media_proposal(self, draft_id: str, request: dict, principal: Principal, *,
                             assets: dict, resolve_principal: Callable[[str], Principal | None],
                             now: datetime) -> dict:
        """Trusted local ingress; a Principal object is not web authentication."""
        request, assets = postgres_media.prepare(request, assets)
        if not isinstance(principal, Principal):
            raise CommandError("forbidden", "An authenticated local principal is required")
        principal = Principal(principal.subject, principal.role, principal.authentication_context)
        authorize(principal, "stage_media_proposal")
        if not isinstance(now, datetime):
            raise CommandError("invalid_time", "An explicit aware staging clock is required")
        clock = _clock(now)
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            version, state = self._state(c, lock=True)
            try:
                current = resolve_principal(principal.subject)
                if current is not None:
                    if not isinstance(current, Principal):
                        raise TypeError("invalid resolved principal")
                    current = Principal(current.subject, current.role, current.authentication_context)
            except Exception:
                raise CommandError("authorization_unavailable", "Current operator authorization is unavailable") from None
            if current is None or current.subject != principal.subject:
                raise CommandError("forbidden", "Operator authorization is unavailable")
            authorize(current, "stage_media_proposal")
            actor = Principal(principal.subject, current.role, principal.authentication_context)
            from src.media.evidence_graphic import HKO_COMPARISON_TEMPLATE
            from src.media.hko_autumn_graphic import TEMPLATE as HKO_CHART
            spec = request["graphic_spec"]
            if isinstance(spec, dict) and spec.get("template") in {HKO_CHART, HKO_COMPARISON_TEMPLATE}:
                raise CommandError("hko_native_media_required", "Prepare this report graphic through the native editor")
            result = postgres_media.stage(c, draft_id, request, assets=assets, principal=actor,
                state=state, authority_version=version, policy=current_editorial_policy(),
                now=clock, environment=self.environment)
        return result

    def read_media_proposal(self, proposal_sha256: str) -> dict:
        """Trusted local historical read; no public asset-serving endpoint."""
        with self.projections._connection() as c:
            self._validate(c)
            self._pointer(c, lock=True)
            result = postgres_media.read(c, proposal_sha256, self.environment)
        return result

    def initialize_check_executions(self) -> None:
        """Explicit owner install for immutable raw check observations."""
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            postgres_check_observations.install(c, self.environment)

    def check_execution(self, action: str, payload: dict, *, now: str,
                        raw: bytes | None = None) -> dict:
        with self.projections._connection(writing=action != "read") as c:
            self._validate(c)
            self._pointer(c, lock=True)
            result = postgres_check_observations.apply(c, action, payload, now=now,
                                                       raw=raw, environment=self.environment)
        return result

    def read_check_request(self, check_set_id: str, stage: str, grant_id: str) -> bytes:
        """Exact request for one committed grant, even before a response exists."""
        with self.projections._connection() as c:
            self._validate(c)
            self._pointer(c, lock=True)
            raw = postgres_check_observations.read_request(c, check_set_id, stage, grant_id,
                                                           environment=self.environment)
        return raw

    def read_check_response(self, check_set_id: str, stage: str, grant_id: str) -> bytes:
        """Grant-bound retained bytes; does not interpret or approve the response."""
        with self.projections._connection() as c:
            self._validate(c)
            self._pointer(c, lock=True)
            raw = postgres_check_observations.read_response(c, check_set_id, stage, grant_id,
                                                            environment=self.environment)
        return raw

    def initialize_candidate_checks(self) -> None:
        """Explicit owner install; no provider execution or check pass is implied."""
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            postgres_checks.install(c, self.environment)

    def initialize_revision_checks(self, *, now: datetime | None = None) -> None:
        """Explicit owner-only catalog evolution; no runtime migration fallback."""
        from src.commands import postgres_revision_checks
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            postgres_revision_checks.install(c, self.environment, now=utc_text(_clock(now)))

    def acquire_check_lease(self, check_set_id: str, owner: str, ttl_seconds: int, *, now: str) -> dict:
        from src.commands import postgres_revision_checks as revisions
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            self._pointer(c, lock=True)
            postgres_checks.validate(c, self.environment)
            packet, _ = postgres_checks._packet(c, check_set_id, self.environment)
            if packet.get("schema_version") in (3, 4, 6):
                result = revisions.acquire(c, check_set_id, owner, ttl_seconds, now=now, environment=self.environment, origin_kind=packet["origin_kind"])
            else:
                result = postgres_batch_worker.apply(c, "acquire", dict(job_id=packet["job_id"], owner=owner,
                    ttl_seconds=ttl_seconds), now=now, environment=self.environment)
        return result

    def initialize_stage_revision_checks(self, *, now: datetime | None = None) -> None:
        """Explicit owner-only catalog4; existing enrollments are never converted."""
        from src.commands import postgres_stage_revision_checks as stages
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            stages.install(c, self.environment, now=utc_text(_clock(now)))

    def candidate_checks(self, action: str, payload: dict, *, now: str,
                         request: bytes | None = None, receipt: dict | None = None) -> dict:
        with self.projections._connection(writing=action != "status") as c:
            self._validate(c)
            self._pointer(c, lock=True)
            result = postgres_checks.apply(c, action, payload, now=now, environment=self.environment,
                                           request=request, receipt=receipt)
        # Do not expose a grant until commit acknowledgment succeeds.
        return result

    def initialize_batch_results(self) -> None:
        """Explicit owner install for raw results and immutable review evidence."""
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            postgres_batch_results.install(c, self.environment)

    def record_batch_results(self, payload: dict, *, metadata: bytes, results: bytes, now: str) -> dict:
        return self._batch_results_transaction("record", payload, metadata=metadata, results=results, now=now)

    def batch_results_status(self, job_id: str, *, now: str) -> dict:
        return self._batch_results_transaction("index", {"job_id": job_id}, now=now)

    def review_batch_results(self, payload: dict, *, now: str) -> dict:
        return self._batch_results_transaction("review", payload, now=now)

    def _batch_results_transaction(self, action: str, payload: dict, *, now: str,
                                   metadata: bytes | None = None, results: bytes | None = None) -> dict:
        with self.projections._connection(writing=action != "index") as c:
            self._validate(c)
            self._pointer(c, lock=True)
            if action == "record":
                receipt = postgres_batch_results.record(c, payload, metadata, results, now=now, environment=self.environment)
            elif action == "index":
                receipt = postgres_batch_results.index(c, payload, now=now, environment=self.environment)
            else:
                receipt = postgres_batch_results.review(c, payload, now=now, environment=self.environment)
        return receipt

    def initialize_batch_workers(self) -> None:
        """Explicit owner-only installation; no limits, jobs or grants selected."""
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            postgres_batch_worker.install(c, self.environment)

    def batch_work(self, action: str, payload: dict, *, now: str, raw: bytes | None = None) -> dict:
        with self.projections._connection(writing=action != "status") as c:
            self._validate(c)
            self._pointer(c, lock=True)
            result = postgres_batch_worker.apply(c, action, payload, now=now, raw=raw, environment=self.environment)
        # A lost commit acknowledgment never returns a provisional dispatch grant.
        return result

    def local_cost_projection(self, *, now):
        """Bounded read-only local journal view; no billing or editorial authority."""
        from src.commands.postgres_cost_projection import project
        return project(self, now=now)

    def initialize_spending(self) -> None:
        """Explicit owner-only install; never selects limits or changes state."""
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            postgres_spending.install(c, self.environment)

    def spending(self, action: str, payload: dict, *, now: str) -> dict:
        """Trusted local operation; dispatch permission exists only after commit."""
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            self._pointer(c, lock=True)
            result = postgres_spending.apply(c, action, payload, now=now, environment=self.environment)
        return result

    def initialize_batches(self) -> None:
        """Explicit owner-only registration schema install; no holds or jobs."""
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            postgres_batch.install(c, self.environment)

    def prepare_batch(self, plan_bytes: bytes, *, expected_plan_sha256: str,
                      reservation: dict, now: str) -> dict:
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            self._pointer(c, lock=True)
            result = postgres_batch.register(c, plan_bytes,
                expected_plan_sha256=expected_plan_sha256, reservation=reservation,
                now=now, environment=self.environment)
        return result

    def batch_status(self, job_id: str) -> dict:
        with self.projections._connection() as c:
            self._validate(c)
            self._pointer(c, lock=True)
            result = postgres_batch.read(c, job_id, environment=self.environment)
        return result

    def read_batch_plan(self, job_id: str) -> bytes:
        with self.projections._connection() as c:
            self._validate(c)
            self._pointer(c, lock=True)
            saved = postgres_batch.read(c, job_id, environment=self.environment)
            return postgres_batch._plan_bytes(c, saved["plan_sha256"])

    def configure_ghcn_source_results(self, baseline) -> None:
        from src.commands import postgres_ghcn_source_results as ghcn_source
        self.ghcn_baseline = baseline
        ghcn_source.configured(self)

    def ghcn_dependency_snapshot(self):
        from src.commands import postgres_ghcn_source_results as ghcn_source
        return ghcn_source.snapshot(self)

    def ghcn_source_run_projection(self, run_id):
        from src.commands import postgres_ghcn_source_results as ghcn_source
        return ghcn_source.projection(self, run_id)

    def configure_source_results(self) -> None:
        from src.commands import postgres_source_results as sources
        self.source_results_enabled = True
        sources.configured(self)

    def source_run_projection(self, run_id: str) -> dict:
        from src.commands import postgres_source_results as sources
        return sources.projection(self, run_id)

    def configure_coverage(self, load_configuration) -> None:
        from src.commands import postgres_coverage as coverage
        self.coverage_configuration = load_configuration
        coverage.configuration(self)

    def coverage_projection(self, *, now: datetime) -> dict:
        from src.commands import postgres_coverage as coverage
        return coverage.projection(self, now=_clock(now))

    def configure_report_development(self, load_configuration) -> None:
        """Explicit retained local inputs; no report upload or trust verdict API."""
        from src.commands import postgres_report_development as reports
        self.report_configuration = load_configuration
        reports.configuration(self)

    def report_projection(self, *, now: datetime | None = None) -> dict:
        from src.commands import postgres_report_development as reports
        return reports.projection(self, now=_clock(now), clock_now=lambda: _clock(now))

    def initialize_synchronous_checks(self, *, now: datetime) -> None:
        from src.commands import postgres_sync_checks as sync
        with self.projections._connection(writing=True) as c:
            self._validate(c, runtime=False)
            self._pointer(c, lock=True)
            sync.install(c, self.environment, now=utc_text(_clock(now)))

    def configure_sourced_generation(self, load_configuration) -> None:
        """Explicit local adapter input; no ambient backend selection."""
        from src.commands import postgres_sourced_generation as generation
        self.generation_configuration = load_configuration
        generation.configuration(self)

    def configure_important_variants(self, load_configuration) -> None:
        from src.commands import postgres_important_variants as important
        self.important_variants_configuration = load_configuration
        important.configuration(self)

    def retain_important_allowance(self, value: dict) -> dict:
        from src.commands import postgres_important_variants as important
        from src.two_bot.important_variants import allowance_document
        important.refuse(self.environment == "local", "local_generation_required")
        value = p._decode(p._canonical(value))
        allowance_document(value)
        identity = p._sha(p._canonical(value))
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            self._pointer(c, lock=True)
            important.record(c, important.ALLOWANCE, identity, value)
        return dict(allowance_id=identity, allowance_sha256=identity)

    def retain_generation_input(self, value: dict) -> dict:
        from src.commands.fews_seasonal_generation import SOURCE_KEY as FEWS_SOURCE
        from src.commands.hko_autumn_generation import SOURCE_KEY as HKO_SOURCE
        from src.commands.hko_comparison_generation import SOURCE_KEY as HKO_COMPARISON_SOURCE
        from src.commands.hko_daily_generation import SOURCE_KEY as HKO_DAILY_SOURCE
        from src.commands.hko_thunder_generation import SOURCE_KEY as HKO_THUNDER_SOURCE
        from src.commands import postgres_sourced_generation as generation
        from src.commands.nws_rainfall_generation import SOURCE_KEY as NWS_KEY
        value = p._decode(p._canonical(value))
        generation.document(value)
        generation.refuse(value["schema_version"] == 1, "ghcn_server_enrollment_required")
        generation.refuse(value["source_key"] != NWS_KEY, "nws_server_enrollment_required")
        generation.refuse(value["source_key"] not in (HKO_SOURCE, HKO_DAILY_SOURCE, HKO_COMPARISON_SOURCE, HKO_THUNDER_SOURCE),
                          "hko_server_enrollment_required")
        generation.refuse(value["source_key"] != FEWS_SOURCE, "fews_server_enrollment_required")
        identity = p._sha(p._canonical(value))
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            self._pointer(c, lock=True)
            from src.commands import hosted_fixture
            generation.refuse(hosted_fixture.allowed(self), "local_generation_required")
            hosted_fixture.profile(c, self.environment)
            generation.record(c, generation.INPUT, identity, value)
        return dict(brief_id=identity, brief_sha256=identity)

    def retain_ghcn_generation_input(self, run_id, selection, *, clock):
        """Trusted local operator entry; paths, eligibility and save fields are server-owned."""
        from src.commands import postgres_sourced_generation as generation
        return generation.retain_ghcn(self, run_id, selection, clock=clock)

    def retain_generation_reservation(self, value: dict) -> dict:
        """Retain an explicit invented local allowance; not exposed to HTTP."""
        from src.commands import postgres_sourced_generation as generation
        value = p._decode(p._canonical(value))
        generation.reservation_document(value)
        identity = p._sha(p._canonical(value))
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            self._pointer(c, lock=True)
            from src.commands import hosted_fixture
            generation.refuse(hosted_fixture.allowed(self), "local_generation_required")
            hosted_fixture.profile(c, self.environment)
            generation.record(c, generation.RESERVATION, identity, value)
        return dict(estimate_sha256=identity, reserve_micro_usd=value["reserve_micro_usd"])

    def generation_projection(self, *, now: datetime) -> dict:
        from src.commands import postgres_sourced_generation as generation
        with self.projections._connection() as c:
            self._validate(c)
            version, state = self._state(c, lock=True)
            return generation.project(self, c, state, version, current_editorial_policy(), _clock(now))

    def generated_candidate_inputs(self) -> tuple[str, ...]:
        from src.commands import postgres_sourced_generation as generation
        if not callable(getattr(self, "generation_configuration", None)):
            return ()
        with self.projections._connection() as c:
            self._validate(c)
            self._pointer(c, lock=True)
            return generation.candidates(self, c)

    def execute_sourced_generation_once(self, command_id: str, resolve_principal, *, clock,
            operation: str, enabled: bool = False, refresh: bool = False, transport_factory=None) -> dict:
        """One explicit existing transport operation; no scheduler or retry loop."""
        from src.commands import postgres_sourced_generation
        from src.commands import postgres_important_variants
        generation: Any = postgres_sourced_generation
        from src.two_bot.batch_transport import submit_batch_once
        from src.two_bot.batch_collector import collect_batch_once
        generation.refuse(type(enabled) is bool, "generation_enabled_requires_boolean")
        generation.refuse(type(refresh) is bool, "generation_refresh_requires_boolean")
        if not enabled:
            return dict(outcome="disabled", publication_approved=False)
        with self.projections._connection() as c:
            self._validate(c)
            accepted = self._result(c, _id(command_id))
        if accepted and accepted.get("generation", {}).get("execution_mode") == "synchronous":
            from src.commands.postgres_synchronous_generation import execute
            return execute(self, command_id, resolve_principal, operation=operation, clock=clock, transport_factory=transport_factory)
        important_group = bool(accepted and accepted.get("generation", {}).get("execution_mode") == "important_batch")
        if important_group:
            generation = postgres_important_variants
        generation.refuse(operation in {"submit", "collect", "capture"}, "generation_operation_refused")
        authority = self
        command_id = _id(command_id)
        owner = "generation-"+command_id

        def transaction(action, payload=None, *, now=None, raw=None, metadata=None, results=None):
            at = utc_datetime(now if now is not None else clock())
            with authority.projections._connection(writing=action not in {"context", "status", "plan", "index"}) as c:
                authority._validate(c)
                version, state = authority._state(c, lock=True)
                policy = current_editorial_policy()
                if action in {"observe_ack", "uncertain", "record"}:
                    # A granted attempt's bytes/cost uncertainty survive later
                    # role, source, policy or lease drift. Lower journals bind
                    # receipts to the exact grant; this cannot buy or promote work.
                    _, refs, job = generation.runner_identity(authority, c, command_id)
                else:
                    refs, job, value = generation.runner_context(authority, c, command_id, resolve_principal, state, policy, at)
                if action == "context":
                    return refs, job
                if action == "collection_cycle":
                    return generation.collection_cycle(c, refs["job_id"], now=at)
                if action == "capture":
                    return generation.capture(authority, c, refs, job, value, state, version, policy, at, owner)
                generation.refuse(payload["job_id"] == refs["job_id"], "generation_job_mismatch")
                if "owner" in payload:
                    generation.refuse(payload["owner"] == owner, "generation_owner_mismatch")
                if "current_context" in payload:
                    generation.refuse(payload["current_context"] == job["context"], "generation_context_changed")
                if action in {"status", "plan"}:
                    registration = postgres_batch.read(c, refs["job_id"], environment=authority.environment)
                    return postgres_batch._plan_bytes(c, registration["plan_sha256"]) if action == "plan" else registration
                if action == "index":
                    return postgres_batch_results.index(c, payload, now=utc_text(at), environment=authority.environment)
                if action == "record":
                    return postgres_batch_results.record(c, payload, metadata, results, now=utc_text(at), environment=authority.environment)
                if action == "review":
                    return postgres_batch_results.review(c, payload, now=utc_text(at), environment=authority.environment)
                return postgres_batch_worker.apply(c, "status" if action == "worker_status" else action,
                    payload, now=utc_text(at), raw=raw, environment=authority.environment)

        refs, job = transaction("context")
        class ScopedAuthority:
            def batch_status(self, job_id):
                return transaction("status", dict(job_id=job_id))
            def read_batch_plan(self, job_id):
                return transaction("plan", dict(job_id=job_id))
            def batch_work(self, action, payload, *, now, raw=None):
                generation.refuse(action in {"acquire", "begin", "uncertain", "status", "observe_ack", "adopt"}, "generation_operation_refused")
                # Worker status differs from registration status.
                return transaction("worker_status" if action == "status" else action, payload, now=now, raw=raw)
            def record_batch_results(self, payload, *, metadata, results, now):
                return transaction("record", payload, metadata=metadata, results=results, now=now)
            def batch_results_status(self, job_id, *, now):
                return transaction("index", dict(job_id=job_id), now=now)
            def review_batch_results(self, payload, *, now):
                return transaction("review", payload, now=now)
        if operation == "capture":
            captured = transaction("capture")
            if captured.get("terminal"):
                return dict(outcome="terminal", reason=captured["reason"], cost_usd=None, publication_approved=False)
            if important_group:
                from src.commands.postgres_important_variants import captured_outcome
                return dict(**captured_outcome(captured), candidate=captured, publication_approved=False)
            return dict(outcome="candidate_ready", candidate=captured, publication_approved=False)
        runner = submit_batch_once if operation == "submit" else collect_batch_once
        from src.two_bot.batch_transport import AnthropicBatchTransport
        import os
        def guarded_transport():
            if important_group and operation == "collect":
                transaction("collection_cycle")
            inner = (transport_factory or (lambda: AnthropicBatchTransport(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))))()
            class GuardedTransport:
                def submit(self, requests):
                    transaction("context")
                    return inner.submit(requests)
                def retrieve(self, provider_id):
                    transaction("context")
                    return inner.retrieve(provider_id)
                def results(self, provider_id):
                    transaction("context")
                    return inner.results(provider_id)
                def close(self):
                    inner.close()
            return GuardedTransport()
        return runner(ScopedAuthority(), refs["job_id"], current_context=job["context"], owner=owner,
            clock=clock, enabled=True, transport_factory=guarded_transport, **({"refresh": refresh} if operation == "collect" else {}))

    def delivery_reconciliation(self, request: dict, principal: Principal, *, now: datetime | None = None,
                                before_commit: Callable[[], None] | None = None) -> dict:
        """Confirm/cancel one publish attempt against operator receipt evidence.

        Same rules as the SQLite adapter; never sends, never permits a retry,
        and is not a production-Gist path (``delivery_reconciliation.apply_postgres``).
        """
        from src.commands import delivery_reconciliation
        return delivery_reconciliation.apply_postgres(self, request, actor=principal.subject, role=principal.role,
                                                      now=utc_text(_clock(now)), before_commit=before_commit)

    def delivery_reconciliation_view(self) -> dict:
        """Read-only inspection of every publish attempt in the current state."""
        from src.commands import delivery_reconciliation
        return delivery_reconciliation.inspect(self.read()[1])

    def initialize(self, initial_state: dict, *, runtime_role: str) -> None:
        encoded, fields = p._snapshot(initial_state)
        # Separate schema provisioning may commit first; no authority exists yet.
        self.projections.initialize(runtime_role=runtime_role)
        driver = p._driver()
        with self.projections._connection(writing=True) as c:
            c.execute("SELECT pg_advisory_xact_lock(724718,1102)")
            self.projections._validate(c, runtime=False)
            if c.execute("SELECT 1 FROM pg_namespace WHERE nspname=%s", (SCHEMA,)).fetchone():
                self._validate(c, runtime=False)
                _, current = self._state(c, lock=True)
                p._require(p._canonical(current) == encoded, "already_initialized")
            else:
                c.execute(MIGRATION.read_text())
                role = driver.sql.Identifier(runtime_role)
                c.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA {SCHEMA} FROM PUBLIC")
                c.execute(f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA {SCHEMA} FROM PUBLIC")
                c.execute(f"REVOKE ALL ON ALL FUNCTIONS IN SCHEMA {SCHEMA} FROM PUBLIC")
                for statement in (
                    f"REVOKE ALL ON SCHEMA {SCHEMA} FROM {{}}",
                    f"REVOKE ALL ON ALL TABLES IN SCHEMA {SCHEMA} FROM {{}}",
                    f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA {SCHEMA} FROM {{}}",
                    f"REVOKE ALL ON ALL FUNCTIONS IN SCHEMA {SCHEMA} FROM {{}}",
                    f"GRANT USAGE ON SCHEMA {SCHEMA} TO {{}}",
                    f"GRANT SELECT ON ALL TABLES IN SCHEMA {SCHEMA} TO {{}}",
                    f"GRANT INSERT ON {SCHEMA}.intents,{SCHEMA}.results,{SCHEMA}.events TO {{}}",
                    f"GRANT UPDATE(version,snapshot_id) ON {SCHEMA}.state TO {{}}",
                    f"GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA {SCHEMA} TO {{}}",
                ):
                    c.execute(driver.sql.SQL(statement).format(role))
                c.execute(f"INSERT INTO {SCHEMA}.metadata VALUES(1,1,%s,%s,%s,current_user,%s)",
                          (p._sha(MIGRATION.read_bytes()), p._catalog(c, SCHEMA), self.environment, runtime_role))
                self.projections._record(c, NAMESPACE, "0", encoded, fields)
                c.execute(f"INSERT INTO {SCHEMA}.state VALUES(1,0,%s,'0')", (NAMESPACE,))
                self._validate(c, runtime=False)
                self._state(c)

    @staticmethod
    def _intent(c, command_id: str) -> tuple[Command, dict] | None:
        row = c.execute(f"SELECT sequence,digest,command_bytes,accepted_at FROM {SCHEMA}.intents WHERE command_id=%s", (command_id,)).fetchone()
        if row is None:
            return None
        sequence, digest, raw, accepted_at = row
        command = _command(raw, digest)
        p._require(command.command_id == command_id, "corrupt_command_intent")
        utc_datetime(accepted_at)
        receipt = {"command_id": command_id, "sequence": sequence,
                   "accepted_at": accepted_at, "digest": digest}
        PostgresCommandAuthority._verify_event(c, command_id, "accepted", accepted_at, receipt)
        return command, receipt

    @staticmethod
    def _verify_event(c, command_id: str, event: str, at: str, value: dict) -> None:
        row = c.execute(f"SELECT recorded_at,data_bytes,digest FROM {SCHEMA}.events WHERE command_id=%s AND event=%s",
                        (command_id, event)).fetchone()
        p._require(row is not None and row[0] == at, "missing_command_event")
        p._require(_body(_decode(row[1], row[2])) == _body(value), "corrupt_command_event")

    @staticmethod
    def _event(c, command_id: str, event: str, at: str, data: dict) -> None:
        encoded = _body(data)
        c.execute(f"INSERT INTO {SCHEMA}.events(command_id,event,recorded_at,data_bytes,digest) VALUES(%s,%s,%s,%s,%s)",
                  (command_id, event, at, encoded, p._sha(encoded)))

    def _result(self, c, command_id: str, *, media: bool = True) -> dict | None:
        """``media=False`` only for a caller that verifies the same retained media read itself."""
        row = c.execute(f"SELECT result_bytes,digest,state_version,namespace,snapshot_id FROM {SCHEMA}.results WHERE command_id=%s", (command_id,)).fetchone()
        if row is None:
            return None
        raw, digest, version, namespace, snapshot_id = row
        result = _decode(raw, digest)
        intent = self._intent(c, command_id)
        p._require(intent is not None and namespace == NAMESPACE and snapshot_id == str(version), "corrupt_command_result")
        assert intent is not None
        cmd, _ = intent
        p._require(result.get("command_id") == command_id and result.get("digest") == cmd.digest
                   and type(result.get("state_version")) is int and result["state_version"] == version
                   and result.get("actor_subject") == cmd.actor_subject
                   and type(result.get("status")) is str
                   and result["status"] in {"applied", "unchanged", "rejected"}, "corrupt_command_result")
        utc_datetime(result.get("completed_at"))
        self.projections._read(c, namespace, snapshot_id)
        self._verify_event(c, command_id, "completed", result["completed_at"], result)
        if media and cmd.action in {"attach_media_revision", "review_media_revision"} and result["status"] == "applied":
            postgres_media_commands.read(c, cmd, result, self.environment)
        return result

    def accept(self, command: Command, principal: Principal, *, now: datetime | None = None) -> dict:
        if not isinstance(command, Command) or not isinstance(principal, Principal):
            raise CommandError("invalid_command", "A validated command and trusted principal are required")
        command = Command.from_stored(canonical_json(command.as_dict()))
        if command.action == "abandon_submission":
            raise CommandError("invalid_action", "Submission closure requires the dedicated local boundary")
        principal = Principal(principal.subject, principal.role, principal.authentication_context)
        if command.environment != self.environment:
            raise CommandError("environment_mismatch", "Command belongs to another authority environment")
        if command.actor_subject != principal.subject or command.authentication_context != principal.authentication_context:
            raise CommandError("forbidden", "Command identity does not match authenticated ingress")
        authorize(principal, command.action)
        if command.action == "commit_ghcn_source_run":
            from src.commands.postgres_ghcn_source_results import configured
            configured(self)
        raw = _body(command.as_dict())
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            _, state = self._state(c, lock=True)
            clock = _clock(now)
            prior = self._intent(c, command.command_id)
            if prior:
                if prior[0].digest != command.digest:
                    raise CommandError("command_id_reused", "Command ID already belongs to another request")
                receipt = prior[1]
            else:
                if clock >= utc_datetime(command.expires_at):
                    raise CommandError("command_expired", "Command expired before durable acceptance")
                if utc_datetime(command.requested_at) > clock + timedelta(minutes=5):
                    raise CommandError("invalid_time", "Command was requested too far in the future")
                recovery_provenance.require_current(self, command, state)
                at = utc_text(clock)
                row = c.execute(f"INSERT INTO {SCHEMA}.intents(command_id,digest,command_bytes,accepted_at) VALUES(%s,%s,%s,%s) RETURNING sequence",
                                (command.command_id, command.digest, raw, at)).fetchone()
                receipt = {"command_id": command.command_id, "sequence": row[0], "accepted_at": at, "digest": command.digest}
                self._event(c, command.command_id, "accepted", at, receipt)
        return receipt

    def abandon_submission(self, command_id, body, principal, resolve_principal, *, now=None):
        """Serialize proven absence with acceptance. Never cancel real work."""
        from src.commands import submission_recovery as recovery
        if self.environment != "local":
            raise CommandError("local_recovery_only", "Submission recovery is local only")
        command_id = _id(command_id)
        reference = recovery.reference(body)
        if not isinstance(principal, Principal):
            raise CommandError("forbidden", "Current operator required")
        authorize(principal, recovery.ACTION)
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            version, _ = self._state(c, lock=True)
            try:
                current = resolve_principal(principal.subject)
            except Exception:
                raise CommandError("authorization_unavailable", "Current authorization unavailable") from None
            if (not isinstance(current, Principal) or current.subject != principal.subject
                or current.authentication_context != principal.authentication_context):
                raise CommandError("forbidden", "Current operator identity required")
            authorize(current, recovery.ACTION)
            prior = self._intent(c, command_id)
            if prior:
                original, receipt = prior
                expected = original.payload if original.action == recovery.ACTION else dict(
                    original_action=original.action, request_sha256=recovery.request_sha(original))
                if original.actor_subject != current.subject or reference != expected:
                    raise CommandError("submission_reference_conflict", "The reference does not belong to this operator and request")
                result = self._result(c, command_id)
                p._require(original.action != recovery.ACTION or result is not None, "incomplete_submission_closure")
            else:
                at = _clock(now)
                original = recovery.make(command_id, reference, current, at)
                raw = _body(original.as_dict())
                row = c.execute(f"INSERT INTO {SCHEMA}.intents(command_id,digest,command_bytes,accepted_at) VALUES(%s,%s,%s,%s) RETURNING sequence",
                    (command_id, original.digest, raw, utc_text(at))).fetchone()
                receipt = dict(command_id=command_id, sequence=row[0], accepted_at=utc_text(at), digest=original.digest)
                self._event(c, command_id, "accepted", utc_text(at), receipt)
                result = dict(status="unchanged", code="submission_abandoned", changed_ids=[], identities=[],
                    publish_intent_id=None, command_id=command_id, digest=original.digest, state_version=version,
                    completed_at=utc_text(at), actor_subject=current.subject)
                encoded = _body(result)
                c.execute(f"INSERT INTO {SCHEMA}.results VALUES(%s,%s,%s,%s,%s,%s)",
                    (command_id, encoded, p._sha(encoded), version, NAMESPACE, str(version)))
                self._event(c, command_id, "completed", utc_text(at), result)
            return dict(status="completed" if result else "pending", result=result, receipt=receipt,
                submission_reference=reference,
                recoverable_command=None if original.action == recovery.ACTION else recovery.request(original),
                local_preview=True, publication_enabled=False)

    def consume(self, resolve_principal: Callable[[str], Principal | None], *, command_id: str | None = None,
                now: datetime | None = None, policy: AutomaticPolicy = AutomaticPolicy(), _prepared_media=None) -> dict | None:
        if command_id is not None:
            command_id = _id(command_id)
        from src.commands import postgres_ghcn_source_results as ghcn_source
        ghcn_prepared = ghcn_source.preflight(self, command_id) if hasattr(self, "ghcn_baseline") else None
        from src.commands import postgres_sourced_generation as generation_domain
        generation_prepared = generation_domain.prepare_ghcn_command(self, command_id)
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            version, state = self._state(c, lock=True)
            prior = self._result(c, command_id) if command_id is not None else None
            if prior is not None:
                result = prior
            else:
                oldest = c.execute(f"SELECT i.command_id FROM {SCHEMA}.intents i LEFT JOIN {SCHEMA}.results r USING(command_id) WHERE r.command_id IS NULL ORDER BY i.sequence LIMIT 1").fetchone()
                if command_id is not None:
                    if self._intent(c, command_id) is None:
                        raise CommandError("command_not_found", "No durable acceptance exists for this command")
                    if oldest is None or oldest[0] != command_id:
                        raise CommandError("command_pending", "An earlier accepted command must finish first")
                if oldest is None:
                    result = None
                else:
                    intent = self._intent(c, oldest[0])
                    p._require(intent is not None, "corrupt_command_intent")
                    assert intent is not None
                    command, _ = intent
                    p._require(command.action != "abandon_submission", "incomplete_submission_closure")
                    p._require(command.environment == self.environment, "command_environment_mismatch")
                    needs_native = command.action == "prepare_media_revision" and _prepared_media is None
                    if command.action == ghcn_source.ACTION and (ghcn_prepared is None
                            or ghcn_prepared.command_id != command.command_id or ghcn_prepared.command_digest != command.digest):
                        raise CommandError("ghcn_preparation_required", "Independent source replay must finish before consuming this command")
                    clock = _clock(now)
                    # Resolver failures are infrastructure uncertainty, never a
                    # durable rejection. An explicit None is actual revocation.
                    try:
                        actor = resolve_principal(command.actor_subject)
                        if actor is not None:
                            p._require(isinstance(actor, Principal), "invalid_resolved_principal")
                            actor = Principal(actor.subject, actor.role, actor.authentication_context)
                    except Exception:
                        raise CommandError("authorization_unavailable", "Current operator authorization is unavailable") from None
                    editorial_policy = current_editorial_policy()
                    changed = None
                    media_transition = None
                    candidate_transition = None
                    generation = None
                    editor_media = None
                    delivery_plan = None
                    report_transition = None
                    coverage_outcome = None
                    source_transition = None
                    retained_report_review_window = None
                    try:
                        if actor is None:
                            raise CommandError("forbidden", "Operator authorization was revoked before execution")
                        recovery_provenance.require_current(self, command, state)
                        if needs_native:
                            raise CommandError("native_preparation_required", "The separate native worker must prepare this graphic")
                        if command.action in SOURCE_ACTIONS:
                            from src.commands import postgres_source_results as sources
                            from src.commands.reducer import Reduction
                            with c.transaction(), sources.expected_domain_failures():
                                if command.action == ghcn_source.ACTION:
                                    source_transition = ghcn_source.prepare(self, c, state, version, command, actor,
                                        now=clock, editorial_policy=editorial_policy, prepared=ghcn_prepared)
                                else:
                                    source_transition = sources.prepare(self, c, state, command, actor,
                                        now=clock, editorial_policy=editorial_policy)
                            clock = source_transition.completed_at
                            reduction = Reduction(source_transition.state, (), ())
                        elif command.action in COVERAGE_ACTIONS:
                            from src.commands import postgres_coverage as coverage
                            from src.commands.reducer import Reduction
                            with c.transaction(), coverage.expected_domain_failures():
                                coverage_outcome = coverage.prepare(self, c, state, version, command, actor,
                                    now=clock, editorial_policy=editorial_policy)
                            reduction = Reduction(state, (), ())
                        elif command.action in REPORT_ACTIONS:
                            from src.commands import postgres_report_development as reports
                            from src.commands.reducer import Reduction
                            with c.transaction(), reports.expected_domain_failures():
                                report_transition = reports.prepare(self, c, state, command, actor,
                                    now=clock, editorial_policy=editorial_policy, clock_now=lambda: _clock(now))
                            reduction = Reduction(state, (), ())
                        elif command.action in EDITOR_MEDIA_ACTIONS:
                            from src.commands import postgres_editor_media as editor_domain
                            with c.transaction():
                                reduction, result_key, references = editor_domain.boundary(self, c, state, version,
                                    command, actor, editorial_policy, clock, resolve_principal, _prepared_media,
                                    ghcn=generation_prepared)
                                if command.action == "approve_media_revision" and hasattr(self, "delivery_configuration"):
                                    from src.commands import postgres_delivery as delivery
                                    proposed = next(d for d in reduction.state["drafts"] if d["id"] == command.targets[0].draft_id)
                                    delivery_plan = delivery.prepare(self, c, proposed, command)
                            editor_media = (result_key, references)
                        elif command.action in GENERATION_ACTIONS:
                            from src.commands import postgres_sourced_generation as generation_domain
                            from src.commands.reducer import Reduction
                            with c.transaction():
                                resolved = generation_prepared.current(self,c,state,version) if generation_prepared is not None else None
                                clock = _clock(now)
                                prepare_generation: Callable = generation_domain.prepare
                                if command.action == "request_important_variants":
                                    from src.commands.postgres_important_variants import prepare as prepare_important
                                    prepare_generation = prepare_important
                                generation = prepare_generation(self, c, state, version, command, actor,
                                    now=clock, policy=policy, editorial_policy=editorial_policy,
                                    resolved=resolved)
                            reduction = Reduction(state, (), ())
                        elif command.action in CANDIDATE_ACTIONS:
                            from src.commands import postgres_candidate_admission as admission
                            # Deterministic refusals keep their command result but
                            # roll back every domain write (including a new lease).
                            with c.transaction(), admission.expected_domain_failures():
                                prepare_candidate: Callable = admission.prepare
                                if command.action == "admit_checked_slate":
                                    from src.commands.postgres_important_variants import admit
                                    prepare_candidate = admit
                                candidate_transition = prepare_candidate(self, c, state, version, command, actor,
                                    now=clock, policy=policy, editorial_policy=editorial_policy, resolve_principal=resolve_principal, prepared=generation_prepared, clock_now=lambda:_clock(now))
                            reduction = candidate_transition.reduction
                            if candidate_transition.completed_at is not None:
                                clock = candidate_transition.completed_at
                        elif command.action in MEDIA_ACTIONS:
                            from src.commands.postgres_delivery import description_profiles
                            from src.commands.fews_seasonal_generation import review_target as fews_review_target
                            from src.commands.hko_autumn_generation import review_target as hko_review_target
                            from src.commands.hko_comparison_generation import review_target as hko_comparison_review_target
                            from src.commands.hko_daily_generation import review_target as hko_daily_review_target
                            from src.commands.hko_thunder_generation import review_target as hko_thunder_review_target
                            if command.action != "remove_media_revision":
                                if any(isinstance(d, dict) and d.get("id") == command.targets[0].draft_id
                                       and (hko_daily_review_target(d) or hko_thunder_review_target(d))
                                       for d in state["drafts"]):
                                    raise CommandError("hko_daily_native_media_unavailable", "Only the checked text is available for this record")
                                hko_media = any(isinstance(d, dict) and d.get("id") == command.targets[0].draft_id
                                                and (hko_review_target(d) or hko_comparison_review_target(d))
                                                for d in state["drafts"])
                                if hko_media and not hasattr(self, "editor_media_configuration"):
                                    raise CommandError("hko_native_media_required", "The current native report graphic is required")
                                if not hasattr(self, "editor_media_configuration") and any(
                                        isinstance(d, dict) and d.get("id") == command.targets[0].draft_id
                                        and fews_review_target(d) for d in state["drafts"]):
                                    raise CommandError("fews_native_media_required", "The qualified native rank map is required")
                            if hasattr(self, "editor_media_configuration") and command.action != "remove_media_revision":
                                from src.commands import postgres_editor_media as editor_domain
                                draft, current_media = editor_domain.command_inputs(self, c, state, command, actor, editorial_policy, clock,
                                    ghcn=generation_prepared, version=version)
                                if command.action in {"attach_media_revision", "review_media_revision"}:
                                    editor_domain.package_current(self, c, draft, command.payload["proposal_sha256"], current_media, editorial_policy)
                            media_transition = postgres_media_commands.prepare(c, state, command, actor,
                                now=clock, editorial_policy=editorial_policy, environment=self.environment,
                                platform_profiles=description_profiles(self) if command.action != "remove_media_revision" else None)
                            reduction = media_transition.reduction
                        else:
                            reduction = reduce_command(state, command, actor, now=clock, policy=policy, editorial_policy=editorial_policy)
                            if command.action in {"record_review", "approve_revision", "schedule_revision"}:
                                from src.commands import fews_seasonal_generation as fews, hko_autumn_generation as hko
                                draft = next(d for d in state["drafts"]
                                             if isinstance(d, dict) and d.get("id") == command.targets[0].draft_id)
                                from src.commands import hko_daily_generation as warm_low
                                from src.commands import hko_comparison_generation as comparison
                                from src.commands import hko_thunder_generation as thunder
                                reviewer = next((module for module in (comparison, warm_low, thunder, fews, hko)
                                                 if module.review_target(draft)), None)
                                if reviewer is not None:
                                    expiry = "hko_report_review_expired" if reviewer is hko else reviewer.EXPIRY
                                    source_deadline = reviewer.verify_draft_review(self, c, draft, now=clock)
                                    deadline = min(source_deadline, utc_datetime(command.expires_at))
                                    finished = _clock(now)
                                    reviewer.refuse(clock <= finished < deadline, expiry)
                                    retained_report_review_window = deadline, expiry
                                    clock = finished
                        # GHCN prepare computed these IDs after exact replay and
                        # locked target ownership checks. Payload/command targets
                        # and reused source outcomes cannot grant this exception.
                        invalidated = tuple(source_transition.outcome.get("changed_draft_ids", ())) if (
                            command.action == ghcn_source.ACTION and source_transition is not None
                            and source_transition.state_changed and source_transition.outcome.get("reused") is False) else ()
                        _bind_transitions(state, reduction, command, source_invalidation_ids=invalidated)
                        result = {"status": "applied" if reduction.changed_ids else "unchanged", "changed_ids": list(reduction.changed_ids),
                                  "identities": list(reduction.identities), "publish_intent_id": reduction.publish_intent_id}
                        if source_transition is not None:
                            result.update(status="applied" if source_transition.state_changed else "unchanged", source_run=source_transition.outcome)
                        if coverage_outcome is not None:
                            result.update(status="applied", coverage=coverage_outcome)
                        if report_transition is not None:
                            result.update(status="applied", report_development=report_transition.outcome)
                        if generation is not None:
                            result.update(status="applied", generation=generation)
                        if candidate_transition is not None:
                            result["candidate"] = candidate_transition.references
                        if media_transition is not None:
                            result["media"] = media_transition.references
                        if editor_media is not None:
                            result[editor_media[0]] = editor_media[1]
                        if delivery_plan is not None:
                            result["delivery"] = delivery.references(delivery_plan)
                        if reduction.changed_ids or (source_transition is not None and source_transition.state_changed):
                            changed = reduction.state
                    except CommandError as exc:
                        if needs_native and exc.code == "native_preparation_required":
                            raise  # unchanged pending handoff, after the imported-target hold
                        result = {"status": "rejected", "code": exc.code, "message": str(exc)}
                    except (ValueError, TypeError, UnicodeError, OverflowError):
                        if command.action in SOURCE_ACTIONS | MEDIA_ACTIONS | EDITOR_MEDIA_ACTIONS | CANDIDATE_ACTIONS | GENERATION_ACTIONS | REPORT_ACTIONS | COVERAGE_ACTIONS:
                            # Domain preparation converts deterministic input errors
                            # itself; storage/implementation uncertainty rolls back.
                            raise
                        result = {"status": "rejected", "code": "invalid_revision", "message": "Stored revision cannot be validated"}
                    # Storage work is deliberately outside reducer error handling.
                    if media_transition is not None:
                        postgres_media_commands.retain(c, command, media_transition)
                    if changed is not None:
                        encoded, fields = p._snapshot(changed)
                        p._require(version < p.MAX_INTEGER, "authority_version_exhausted")
                        version += 1
                        self.projections._record(c, NAMESPACE, str(version), encoded, fields)
                        c.execute(f"UPDATE {SCHEMA}.state SET version=%s,snapshot_id=%s WHERE singleton=1", (version, str(version)))
                    if source_transition is not None:
                        # A late deadline/clock refusal rolls back ALL source and
                        # state effects. The exact accepted intent remains pending.
                        clock = sources.final_clock(command, clock)
                    media_final_window = None
                    if result["status"] in {"applied", "unchanged"} and command.action in MEDIA_ACTIONS | EDITOR_MEDIA_ACTIONS and command.action != "remove_media_revision":
                        original_draft = next(d for d in state["drafts"] if d.get("id") == command.targets[0].draft_id)
                        from src.commands.hko_autumn_generation import review_target as hko_review_target
                        from src.commands.hko_comparison_generation import review_target as hko_comparison_target
                        from src.commands.fews_seasonal_generation import review_target as fews_review_target
                        if (original_draft.get("type") in {"severe_weather", "nws_lox_gauge_rainfall"}
                                or hko_review_target(original_draft) or hko_comparison_target(original_draft)
                                or fews_review_target(original_draft)):
                            from src.commands import postgres_editor_media as editor_domain
                            finished = _clock(now)
                            editor_domain.refuse(finished >= clock, "media_completion_clock_regressed")
                            # Outside refusal conversion: a late expiry rolls back
                            # package/review/state effects and leaves intent pending.
                            current_actor = editor_domain.resolve(resolve_principal, command.actor_subject,
                                publisher=command.action == "approve_media_revision")
                            _, current_media = editor_domain.command_inputs(self, c, state, command, current_actor, current_editorial_policy(), finished)
                            deadline = min(utc_datetime(command.expires_at),
                                utc_datetime(current_media["source"]["source_useful_until"]),
                                utc_datetime(current_media["source"]["provenance_useful_until"]))
                            if original_draft.get("type") == "severe_weather":
                                deadline = min(deadline, utc_datetime(current_media["spec"]["evidence"]["useful_until"]))
                            check_date = None
                            if command.action in {"request_revision_checks", "approve_media_revision"}:
                                refs = result["revision_checks"] if command.action == "request_revision_checks" else result["media_approval"]
                                packet, _ = postgres_checks._packet(c, refs["check_set_id"], self.environment)
                                deadline = min(deadline, utc_datetime(packet["useful_until"]))
                                check_date = packet["check_date"]
                                if command.action == "approve_media_revision":
                                    from src.commands import postgres_stage_revision_checks as stage_authority
                                    if stage_authority.protocol(c, refs["check_set_id"]) == 2:
                                        deadline = min(deadline, utc_datetime(stage_authority.final_deadline(c, refs["check_set_id"], packet)))
                                    else:
                                        lease = c.execute("SELECT fence,owner,expires_at FROM theheat_checks.draft_leases WHERE check_set_id=%s ORDER BY fence DESC LIMIT 1", (refs["check_set_id"],)).fetchone()
                                        editor_domain.refuse(lease is not None and lease[1] == "revision-checks:" + packet["enrollment_id"], "stale_revision_check_owner")
                                        deadline = min(deadline, utc_datetime(lease[2]))
                            media_final_window = deadline, check_date
                            clock = finished
                    result.update(command_id=command.command_id, digest=command.digest, state_version=version,
                                  completed_at=utc_text(clock), actor_subject=command.actor_subject)
                    encoded_result = _body(result)
                    c.execute(f"INSERT INTO {SCHEMA}.results VALUES(%s,%s,%s,%s,%s,%s)",
                              (command.command_id, encoded_result, p._sha(encoded_result), version, NAMESPACE, str(version)))
                    self._event(c, command.command_id, "completed", utc_text(clock), result)
                    delivery_context = None
                    enrollment_transition = None
                    if delivery_plan is not None and result["status"] == "applied":
                        # The predecessor was checked before reduction. Enrollment
                        # needs the exact approval successor, not that stale state.
                        delivery_context = generation_prepared.media_approval_successor(
                            self, c, command, state, version - 1, resolve_principal) if generation_prepared is not None else None
                        enrollment_transition = delivery.enroll(self, c, delivery_plan, resolve_principal, clock, ghcn=delivery_context)
                    if command.action in {"attach_media_revision", "review_media_revision"} and result["status"] == "applied":
                        self._result(c, command.command_id)
                    if command.action == "approve_media_revision" and result["status"] == "applied":
                        from src.commands import postgres_stage_revision_checks as stage_authority
                        refs = result["media_approval"]
                        if stage_authority.protocol(c, refs["check_set_id"]) == 2:
                            # ALL saved-revision families, AFTER result/event and
                            # actual outbox writes. Refusal escapes the owning
                            # transaction; no stale park/result/outbox survives.
                            from src.commands import postgres_editor_media as editor_domain
                            checked_at = _clock(now)
                            editor_domain.refuse(checked_at >= clock, "media_completion_clock_regressed")
                            final_version, final_state = self._state(c, lock=True)
                            editor_domain.refuse(final_version == version == refs["resulting_state_version"]
                                and changed is not None and p._canonical(final_state) == p._canonical(changed), "parked_media_state_changed")
                            final_draft = next(d for d in final_state["drafts"] if d.get("id") == command.targets[0].draft_id)
                            binding = final_draft["approval_binding"]
                            editor_domain.refuse(binding["command_id"] == command.command_id
                                and binding["consumed_state_version"] == refs["consumed_state_version"]
                                and binding["completion"]["check_set_id"] == refs["check_set_id"]
                                and binding["completion"]["completion_sha256"] == refs["completion_sha256"]
                                == command.payload["expected_check_completion_sha256"], "check_completion_changed")
                            editor_domain.resolve(resolve_principal, command.actor_subject, publisher=True)
                            editor_domain.resolve(resolve_principal, binding["requesting_actor"])
                            final_policy = current_editorial_policy()
                            editor_domain.refuse(fingerprint(final_policy) == binding["policy_sha256"], "editorial_policy_changed")
                            final_claim = None
                            if generation_prepared is not None:
                                if delivery_plan is not None:
                                    if delivery_context is None or enrollment_transition is None:
                                        raise CommandError("delivery_enrollment_context_required", "The exact owning enrollment context is unavailable")
                                    final_context = delivery_context.media_enrollment_successor(self, c, enrollment_transition)
                                else:
                                    final_context = generation_prepared.media_approval_successor(
                                        self, c, command, state, refs["consumed_state_version"], resolve_principal)
                                final_claim = final_context.claim
                            current_media = editor_domain.inputs(self, c, final_draft, final_policy, checked_at, claim=final_claim)
                            _, final_review = editor_domain._reviewed(self, c, final_draft, current_media, final_policy, resolve_principal)
                            packet, _ = postgres_checks._packet(c, refs["check_set_id"], self.environment)
                            editor_domain.refuse(packet["state_version"] == binding["consumed_state_version"]
                                and packet["state_sha256"] == binding["consumed_state_sha256"]
                                and packet["source_origin"] == current_media["source_origin"]
                                and packet["renderer_profile_sha256"] == current_media["profile_sha256"] == binding["renderer_profile_sha256"]
                                and packet["current_context"]["policy_sha256"] == current_media["policy_sha256"] == binding["policy_sha256"],
                                "parked_media_obsolete")
                            deadline = min(utc_datetime(command.expires_at), utc_datetime(packet["useful_until"]),
                                utc_datetime(stage_authority.final_deadline(c, refs["check_set_id"], packet)),
                                utc_datetime(current_media["source"]["source_useful_until"]),
                                utc_datetime(current_media["source"]["provenance_useful_until"]))
                            # Only the closed published-radar family has an
                            # additional graphic evidence.useful_until field.
                            if packet["schema_version"] == 6:
                                deadline = min(deadline, utc_datetime(current_media["spec"]["evidence"]["useful_until"]))
                            editor_domain.resolve(resolve_principal, command.actor_subject, publisher=True)
                            editor_domain.resolve(resolve_principal, binding["requesting_actor"])
                            editor_domain.resolve(resolve_principal, final_review["reviewer"]["subject"])
                            editor_domain.refuse(fingerprint(current_editorial_policy()) == binding["policy_sha256"], "editorial_policy_changed")
                            ended = _clock(now)
                            editor_domain.refuse(ended >= checked_at, "media_completion_clock_regressed")
                            editor_domain.refuse(ended < deadline and utc_text(ended)[:10] == packet["check_date"], "media_completion_expired")
                    if media_final_window is not None:
                        # This fence follows terminal receipt and outbox work.
                        # It is a sampled bound, not atomic wall-clock COMMIT.
                        # Refusal escapes the outer transaction: the accepted
                        # intent remains, but no new result/park/outbox survives.
                        ended = _clock(now)
                        deadline, check_date = media_final_window
                        editor_domain.refuse(ended >= clock, "media_completion_clock_regressed")
                        editor_domain.refuse(ended < deadline and (check_date is None or utc_text(ended)[:10] == check_date), "media_completion_expired")
                    if candidate_transition is not None and candidate_transition.final_window is not None:
                        # Sample after all terminal writes; a late refusal rolls
                        # back the whole admission and leaves its intent pending.
                        ended = _clock(now)
                        deadline, check_date = candidate_transition.final_window
                        admission.refuse(ended >= clock, "candidate_completion_clock_regressed")
                        admission.refuse(ended < deadline and utc_text(ended)[:10] == check_date, "candidate_completion_expired")
                    if retained_report_review_window is not None and result["status"] in {"applied", "unchanged"}:
                        # A late expiry must unwind the result, state and terminal event together.
                        from src.two_bot.sourced_generation import refuse as generation_refuse

                        ended = _clock(now)
                        deadline, expiry = retained_report_review_window
                        generation_refuse(clock <= ended < deadline, expiry)
        return result

    def configure_editor_media(self, *, rasterizer, scratch, dependency_manifest):
        from src.commands.postgres_editor_media import configure
        configure(self, rasterizer=rasterizer, scratch=scratch, dependency_manifest=dependency_manifest)

    def editor_media_projection(self, draft_id, resolve_principal, *, now, png_proposal=None, original=False):
        from src.commands import postgres_editor_media as domain
        # Historical bytes need no current source; a compact claim is rebuilt
        # before the locked read, never inside it.
        inspection = domain._open_passive_inspection(self, _clock(now)) if png_proposal is None else None
        try:
            claim = domain.view_claim(self, draft_id) if inspection is not None else None
            with self.projections._connection() as c:
                self._validate(c)
                version, state = self._state(c, lock=True)
                if inspection is None:
                    return domain.projection(self, c, draft_id, state=state, version=version,
                        policy=current_editorial_policy(), now=_clock(now), resolve_principal=resolve_principal,
                        png_proposal=png_proposal, original=original, claim=claim)
                inspection.bind(c, state, version, current_editorial_policy(), claim)
                value = inspection.project(draft_id, resolve_principal)
                from src.commands import postgres_delivery as delivery
                if delivery.upgraded(c):
                    value["delivery"] = inspection.delivery(draft_id, resolve_principal)
                inspection.finish(value, resolve_principal)
                return value
        finally:
            if inspection is not None:
                inspection.close()

    def execute_revision_check_once(self, command_id, resolve_principal, *, clock, reservation=None, enabled=False, transport_options=None):
        from src.commands import postgres_editor_media as domain, postgres_revision_checks as revisions
        from src.commands import postgres_stage_revision_checks as stage_authority
        from src.two_bot.check_executor import execute_check_once
        if type(enabled) is not bool:
            raise ValueError("check_execution_flag_requires_boolean")
        if not enabled:
            return execute_check_once(self, "", current_context={}, checker_state={}, owner="", clock=clock)
        command_id = _id(command_id)
        authority = self
        # A compact saved claim follows the candidate-check pattern: resolve
        # once before any connection, recheck it under every locked read.
        from src.commands import postgres_sourced_generation as generation
        prepared = generation.prepare_ghcn_command(authority, command_id, executed=True)
        resolved = prepared.claim if prepared is not None else None
        expected_progression = None

        def transaction(operation, payload=None, *, now=None, raw=None, request=None, receipt=None):
            nonlocal expected_progression
            at = utc_datetime(now if now is not None else clock())
            with authority.projections._connection(writing=operation in {"lease", "begin", "complete", "observe"}) as c:
                authority._validate(c)
                version, state = authority._state(c, lock=True)
                if operation == "observe":
                    # Passive evidence retention follows the committed original
                    # grant even after permissions, source or current state drift.
                    intent = authority._intent(c, command_id)
                    result = authority._result(c, command_id)
                    domain.refuse(intent is not None and intent[0].action == "request_revision_checks"
                        and result is not None and result["status"] == "unchanged"
                        and result["revision_checks"]["check_set_id"] == payload["check_set_id"], "check_request_mismatch")
                    attempt = postgres_check_observations._scoped_attempt(c, payload["check_set_id"], payload["stage"], payload["grant_id"], authority.environment)
                    packet, _ = postgres_checks._packet(c, payload["check_set_id"], authority.environment)
                    domain.refuse(attempt["binding"]["owner"] == "revision-checks:" + packet["enrollment_id"], "check_owner_mismatch")
                    return postgres_check_observations.apply(c, "observe", payload, now=utc_text(at), raw=raw, environment=authority.environment)
                # A trusted clock sampled before a connection/pointer wait is
                # not authority for a later grant or interpretation.
                locked_at = utc_datetime(clock())
                domain.refuse(locked_at >= at, "revision_check_clock_regressed")
                at = locked_at
                claim = prepared.current(authority, c, state, version) if prepared is not None else None
                _, identity, packet, _ = domain.runner_context(authority, c, command_id, resolve_principal,
                    state, version, current_editorial_policy(), at, claim=claim)
                owner = "revision-checks:" + packet["enrollment_id"]

                def fresh(previous):
                    sampled = utc_datetime(clock())
                    domain.refuse(sampled >= previous, "revision_check_clock_regressed")
                    domain.refuse(sampled < utc_datetime(packet["useful_until"])
                        and utc_text(sampled)[:10] == packet["check_date"], "revision_checks_obsolete")
                    return sampled

                if operation == "context":
                    if stage_authority.protocol(c, identity) == 2:
                        expected_progression = stage_authority.progression(c, identity, packet, authority.environment)
                    fresh(at)
                    return identity, packet, state, owner
                domain.refuse(payload["check_set_id"] == identity, "check_request_mismatch")
                if stage_authority.protocol(c, identity) == 2:
                    at = fresh(at)
                    scope = stage_authority._scope(c, identity, owner, clock, expected_progression)
                    scope.resolved = resolved
                    try:
                        latest_cap = stage_authority.lease(c, identity)
                        if latest_cap is not None and operation != "lease":
                            domain.refuse(latest_cap["owner"] == owner and utc_text(at) < latest_cap["expires_at"], "stale_revision_check_owner")
                            if operation in {"begin", "complete"}:
                                domain.refuse(payload["fence"] == latest_cap["fence"], "stale_revision_check_owner")
                        if operation == "lease":
                            domain.refuse(payload["owner"] == owner, "check_owner_mismatch")
                            value = stage_authority.acquire(c, identity, owner, payload["ttl_seconds"], now=utc_text(at),
                                environment=authority.environment, scope=scope)
                        elif operation in {"begin", "complete", "status"}:
                            domain.refuse(payload["owner"] == owner, "check_owner_mismatch")
                            value = stage_authority.apply(c, operation, payload, now=utc_text(at), request=request, receipt=receipt,
                                environment=authority.environment, scope=scope)
                        elif operation == "read":
                            value = postgres_check_observations.apply(c, "read", payload, now=utc_text(at), environment=authority.environment)
                        else:
                            reader = postgres_check_observations.read_response if operation == "response" else postgres_check_observations.read_request
                            value = reader(c, identity, payload["stage"], payload["grant_id"], environment=authority.environment)
                        # Heavy prefix/request/receipt work can outlive current
                        # source, permission or policy. Reauthorize under the
                        # same lock AFTER that work; a clock check alone cannot
                        # detect those changes. Passive observe returned above.
                        final_version, final_state = authority._state(c, lock=True)
                        final_claim = prepared.current(authority, c, final_state, final_version) if prepared is not None else None
                        reauthorized_at = fresh(max(at, getattr(scope, "completed_at", at), getattr(scope, "issued_at", at)))
                        _, final_identity, _, _ = domain.runner_context(authority, c, command_id, resolve_principal,
                            final_state, final_version, current_editorial_policy(), reauthorized_at, claim=final_claim)
                        domain.refuse(final_identity == identity and final_version == version, "check_request_mismatch")
                        # AFTER every heavy proof/write, include the predecessor's
                        # original expiry as well as the target's original cap.
                        ended = fresh(reauthorized_at)
                        domain.refuse(all(ended < utc_datetime(bound) for bound in scope.deadlines), "stale_revision_check_owner")
                        if operation in {"lease", "begin", "complete"}:
                            final_cap = stage_authority.lease(c, identity)
                            expected_fence = value["lease"]["fence"] if operation == "lease" else payload["fence"]
                            domain.refuse(final_cap is not None and final_cap["fence"] == expected_fence
                                and final_cap["owner"] == owner and ended < utc_datetime(final_cap["expires_at"]), "stale_revision_check_owner")
                            # The final sample follows even the last cap SQL read.
                            after_cap = fresh(ended)
                            domain.refuse(after_cap < utc_datetime(final_cap["expires_at"])
                                and all(after_cap < utc_datetime(bound) for bound in scope.deadlines), "stale_revision_check_owner")
                        return value
                    finally:
                        scope.close()
                latest = c.execute("SELECT fence,owner,expires_at FROM theheat_checks.draft_leases WHERE check_set_id=%s ORDER BY fence DESC LIMIT 1", (identity,)).fetchone()
                at = fresh(at)
                if latest is not None and operation != "lease":
                    domain.refuse(latest[1] == owner and at < utc_datetime(latest[2]), "stale_revision_check_owner")
                    if operation in {"begin", "complete"}:
                        domain.refuse(payload["fence"] == latest[0], "stale_revision_check_owner")
                if operation == "lease":
                    domain.refuse(payload["owner"] == owner, "check_owner_mismatch")
                    value = revisions.acquire(c, identity, owner, payload["ttl_seconds"], now=utc_text(at), environment=authority.environment)
                elif operation in {"begin", "complete", "status"}:
                    domain.refuse(payload["owner"] == owner, "check_owner_mismatch")
                    value = postgres_checks.apply(c, operation, payload, now=utc_text(at), request=request, receipt=receipt, environment=authority.environment)
                elif operation == "read":
                    value = postgres_check_observations.apply(c, "read", payload, now=utc_text(at), environment=authority.environment)
                else:
                    reader = postgres_check_observations.read_response if operation == "response" else postgres_check_observations.read_request
                    value = reader(c, identity, payload["stage"], payload["grant_id"], environment=authority.environment)
                # Cheap final bounds follow all blocking/proof/write work. A
                # refusal escapes this owning transaction and rolls back every
                # new lease, hold, attempt or terminal receipt. Passive observe
                # deliberately returns above under its original grant instead.
                if operation in {"lease", "begin", "complete"}:
                    final_lease = c.execute("SELECT fence,owner,expires_at FROM theheat_checks.draft_leases WHERE check_set_id=%s ORDER BY fence DESC LIMIT 1", (identity,)).fetchone()
                    ended = fresh(at)
                    expected_fence = value["lease"]["fence"] if operation == "lease" else payload["fence"]
                    domain.refuse(final_lease is not None and final_lease[0] == expected_fence
                        and final_lease[1] == owner and ended < utc_datetime(final_lease[2]), "stale_revision_check_owner")
                else:
                    fresh(at)
                return value

        identity, packet, state, owner = transaction("context")
        class ScopedAuthority:
            resolved_check_context = resolved
            def acquire_check_lease(self, check_set_id, owner, ttl_seconds, *, now):
                return transaction("lease", dict(check_set_id=check_set_id, owner=owner, ttl_seconds=ttl_seconds), now=now)
            def candidate_checks(self, action, payload, *, now, request=None, receipt=None):
                domain.refuse(action in {"begin", "complete", "status"}, "check_operation_refused")
                return transaction(action, payload, now=now, request=request, receipt=receipt)
            def check_execution(self, action, payload, *, now, raw=None):
                domain.refuse(action in {"read", "observe"}, "check_operation_refused")
                return transaction(action, payload, now=now, raw=raw)
            def read_check_request(self, check_set_id, stage, grant_id):
                return transaction("request", dict(check_set_id=check_set_id, stage=stage, grant_id=grant_id))
            def read_check_response(self, check_set_id, stage, grant_id):
                return transaction("response", dict(check_set_id=check_set_id, stage=stage, grant_id=grant_id))
        return execute_check_once(ScopedAuthority(), identity, current_context=packet["current_context"], checker_state=state,
                                  owner=owner, clock=clock, reservation=reservation, enabled=True, transport_options=transport_options)

    def capture_candidate_input(self, payload: dict, *, now: datetime) -> dict:
        """Trusted local fixture-producer input; no HTTP route grants this ability."""
        from src.commands import postgres_candidate_admission as admission
        with self.projections._connection(writing=True) as c:
            self._validate(c)
            version, state = self._state(c, lock=True)
            receipt = admission.capture(c, payload, version=version, state=state,
                policy=current_editorial_policy(), now=_clock(now), environment=self.environment)
        return receipt

    def candidate_projection(self, allowed: tuple[str, ...], *, now: datetime, resolve_principal=None) -> list[dict]:
        from src.commands import postgres_candidate_admission as admission
        admission.refuse(isinstance(allowed, (list, tuple)) and len(allowed) <= 16 and len(set(allowed)) == len(allowed), "candidate_list_bound")
        for identity in allowed:
            admission.refuse(isinstance(identity,str) and admission.re.fullmatch(r"[a-f0-9]{64}",identity), "invalid_candidate_allowlist")
        with self.projections._connection() as c:
            self._validate(c)
            version, state = self._state(c, lock=True)
            result = admission.project(self, c, allowed, version=version, state=state,
                policy=current_editorial_policy(), now=_clock(now), resolve_principal=resolve_principal)
        return result

    def execute_candidate_check_once(self, command_id: str, resolve_principal, *, clock,
                                     reservation: dict | None = None, enabled: bool = False,
                                     transport_options: dict | None = None) -> dict:
        """Separate explicitly enabled runner using the existing four-stage executor.

        Reauthorize and compare the locked state for every grant/observation/read.
        The browser cannot select the owner, packet, role, provider or reservation.
        """
        from src.commands import postgres_candidate_admission as admission
        from src.commands.postgres_important_variants import is_group
        from src.two_bot.check_executor import execute_check_once
        if type(enabled) is not bool:
            raise ValueError("check_execution_flag_requires_boolean")
        if not enabled:
            return execute_check_once(self, "", current_context={}, checker_state={}, owner="", clock=clock)
        authority = self
        command_id = _id(command_id)
        from src.commands import postgres_sourced_generation as generation
        prepared = generation.prepare_ghcn_command(authority, command_id, executed=True)
        resolved = prepared.claim if prepared is not None else None

        def transaction(operation, payload=None, *, now=None, raw=None, request=None, receipt=None):
            at = utc_datetime(now if now is not None else clock())
            with authority.projections._connection(writing=operation not in {"context", "read", "request", "response"}) as c:
                authority._validate(c)
                version, state = authority._state(c, lock=True)
                at = max(at, utc_datetime(clock()))
                if operation == "observe":
                    original = authority._intent(c, command_id)
                    if original is not None and (original[0].payload.get("origin_kind") == "synchronous_writer_v1" or is_group(c, original[0].payload.get("job_id"), environment=authority.environment)):
                        result = authority._result(c, command_id)
                        admission.refuse(original[0].action == "request_candidate_checks" and result is not None
                            and result["status"] == "unchanged" and result["candidate"]["check_set_id"] == payload["check_set_id"], "check_request_mismatch")
                        granted = postgres_check_observations._scoped_attempt(c, payload["check_set_id"], payload["stage"], payload["grant_id"], authority.environment)
                        admission.refuse(granted["binding"]["owner"] == admission.owner_for(original[0], c=c), "check_owner_mismatch")
                        return postgres_check_observations.apply(c, "observe", payload, now=utc_text(at), raw=raw, environment=authority.environment)
                if prepared is not None:
                    prepared.current(authority,c,state,version)
                    at=max(at,utc_datetime(clock()))
                command, value, identity = admission.runner_context(authority, c, command_id, resolve_principal,
                    version=version, state=state, policy=current_editorial_policy(), now=at, resolved=resolved)
                from src.commands import postgres_sourced_generation as generation
                if expiry := generation.retained_report_expiry(kind=value["bundle"].get("signal_kind")):
                    fresh = utc_datetime(clock())
                    admission.refuse(at <= fresh < utc_datetime(command.expires_at),
                        expiry)
                    at = fresh
                if operation == "context":
                    return command, value, identity, state, admission.owner_for(command, c=c)
                if operation == "lease":
                    from src.commands.postgres_revision_checks import acquire
                    admission.refuse(payload["owner"] == admission.owner_for(command, c=c), "check_owner_mismatch")
                    return acquire(c, identity, payload["owner"], payload["ttl_seconds"], now=utc_text(at), environment=authority.environment,
                        origin_kind="synchronous_writer_v1")
                if operation == "batch":
                    admission.refuse(payload["job_id"] == value["job_id"] and payload["owner"] == admission.owner_for(command, c=c), "check_request_mismatch")
                    if is_group(c, value.get("job_id"), environment=authority.environment):
                        from src.commands.postgres_important_variants import shared_lease
                        return dict(lease=shared_lease(c, value, payload["owner"], now=at, environment=authority.environment))
                    return postgres_batch_worker.apply(c, "acquire", payload, now=utc_text(at), environment=authority.environment)
                admission.refuse(payload["check_set_id"] == identity, "check_request_mismatch")
                if operation == "begin" and is_group(c, value.get("job_id"), environment=authority.environment):
                    from src.commands.postgres_important_variants import check_reservation
                    check_reservation(c, value, payload["stage"], p._sha(request), payload.get("reservation"), environment=authority.environment)
                if operation in {"begin", "complete", "status"}:
                    admission.refuse(payload["owner"] == admission.owner_for(command, c=c), "check_owner_mismatch")
                    return postgres_checks.apply(c, operation, payload, now=utc_text(at), environment=authority.environment,
                        request=request, receipt=receipt, resolved=resolved, scoped_candidate=True)
                if operation in {"read", "observe"}:
                    return postgres_check_observations.apply(c, operation, payload, now=utc_text(at), environment=authority.environment, raw=raw)
                reader = postgres_check_observations.read_response if operation == "response" else postgres_check_observations.read_request
                return reader(c, payload["check_set_id"], payload["stage"], payload["grant_id"], environment=authority.environment)

        command, value, identity, state, check_owner = transaction("context")
        class ScopedAuthority:
            resolved_check_context = resolved
            def acquire_check_lease(self, check_set_id, owner, ttl_seconds, *, now):
                admission.refuse(check_set_id == identity, "check_request_mismatch")
                if value.get("origin_kind") == "synchronous_writer_v1":
                    return transaction("lease", dict(owner=owner, ttl_seconds=ttl_seconds), now=now)
                return transaction("batch", dict(job_id=value["job_id"], owner=owner, ttl_seconds=ttl_seconds), now=now)
            def batch_work(self, action, payload, *, now, raw=None):
                admission.refuse(action == "acquire" and raw is None, "check_operation_refused")
                return transaction("batch", payload, now=now)
            def candidate_checks(self, action, payload, *, now, request=None, receipt=None):
                admission.refuse(action in {"begin", "complete", "status"}, "check_operation_refused")
                return transaction(action, payload, now=now, request=request, receipt=receipt)
            def check_execution(self, action, payload, *, now, raw=None):
                admission.refuse(action in {"read", "observe"}, "check_operation_refused")
                return transaction(action, payload, now=now, raw=raw)
            def read_check_request(self, check_set_id, stage, grant_id):
                return transaction("request", dict(check_set_id=check_set_id, stage=stage, grant_id=grant_id))
            def read_check_response(self, check_set_id, stage, grant_id):
                return transaction("response", dict(check_set_id=check_set_id, stage=stage, grant_id=grant_id))
        return execute_check_once(ScopedAuthority(), identity, current_context=admission.context_for(value, current_editorial_policy()),
            checker_state=state, owner=check_owner, clock=clock, reservation=reservation, enabled=enabled,
            transport_options=transport_options)

    def read(self) -> tuple[int, dict]:
        with self.projections._connection() as c:
            self._validate(c)
            result = self._state(c)
        return result

    def result(self, command_id: str) -> dict | None:
        command_id = _id(command_id)
        with self.projections._connection() as c:
            self._validate(c)
            result = self._result(c, command_id)
        return result

    def journal(self, *, after_sequence: int = 0, limit: int = 100) -> list[dict]:
        p._require(type(after_sequence) is int and 0 <= after_sequence <= p.MAX_INTEGER and type(limit) is int and 1 <= limit <= 100,
                   "invalid_journal_page")
        with self.projections._connection() as c:
            self._validate(c)
            rows = c.execute(f"SELECT sequence,command_id,event,recorded_at,octet_length(data_bytes) FROM {SCHEMA}.events WHERE sequence>%s ORDER BY sequence LIMIT %s",
                             (after_sequence, limit)).fetchall()
            p._require(sum(row[4] for row in rows) <= MAX_JOURNAL_BYTES, "journal_page_bound")
            events = []
            for sequence, command_id, event, at, _ in rows:
                raw, digest = c.execute(f"SELECT data_bytes,digest FROM {SCHEMA}.events WHERE sequence=%s", (sequence,)).fetchone()
                data = _decode(raw, digest)
                expected: dict | None
                if event == "accepted":
                    intent = self._intent(c, command_id)
                    p._require(intent is not None, "corrupt_command_event")
                    assert intent is not None
                    expected = intent[1]
                    expected_at = expected["accepted_at"]
                else:
                    expected = self._result(c, command_id)
                    p._require(expected is not None, "corrupt_command_event")
                    assert expected is not None
                    expected_at = expected["completed_at"]
                p._require(_body(data) == _body(expected) and at == expected_at, "corrupt_command_event")
                events.append({"sequence": sequence, "command_id": command_id, "event": event, "recorded_at": at, "data": data})
        return events
