"""Functional Pyramid declaration and resolution orchestration."""

from __future__ import annotations

import contextlib as _contextlib
import dataclasses as _dataclasses
import datetime as _datetime
import typing as _typing

from span.core import functional_pyramid as _fp
from span.core import model as m
from span.core import support_rules as _support_rules
from span.core.identity import (
    functional_pyramid_candidate_coordinate,
    functional_pyramid_record_digest,
    payload_digest,
)
from span.core.recording import (
    RecordingConflict,
    RecordingValidationError,
    receipt_content_decision,
    accepted_detail_unavailable,
)
from span.core.rejection import RejectionCauseKind
from span.ports.evidence import RegisteredRepositoryRoots
from span.ports.functional_pyramid import (
    FunctionalPyramidDeclarationInvalid,
    FunctionalPyramidDeclarationPort,
    FunctionalPyramidRepositoryRuntime,
    FunctionalPyramidRepositoryUnavailable,
    FunctionalPyramidStatePort,
    FunctionalPyramidStateTransaction,
)
from span.ports.lifecycle import LifecycleAuthorityResolver, LifecycleStorePort
from span.service.bounds import (
    DEFAULT_SERVICE_BOUNDS_POLICY,
    require_acceptance_capacity,
)
from span.service.cancellation import checkpoint
from span.service.continuation import ContinuationService, deliver_committed
from span.service.ordinary_delivery import AcceptedResult
from span.service.contexts import ContextBinding, build_context
from span.service.effects import DependencyEffectService
from span.service.ids import server_context_id
from span.service.support import SupportService, revision_owner

_DeclarationEntry = tuple[str, m.FunctionalPyramidDeclaration]
_AuthorityMap = dict[tuple[str, str], m.AuthorityBinding]
_Decoded = _typing.Mapping[m.EvidenceRef, m.FunctionalPyramidDeclaration]


@_dataclasses.dataclass(frozen=True)
class _VerifiedStructure:
    """One discardable projection, with no source bytes or support decisions."""

    pyramid_id: m.FunctionalPyramidId
    version: m.FunctionalPyramidVersion
    members: tuple[m.FunctionalPyramidMemberView, ...]
    roots: dict[str, str]
    available: frozenset[str]
    declarations: tuple[_DeclarationEntry, ...]
    structure: _fp.FunctionalPyramidStructure


@_dataclasses.dataclass(frozen=True)
class _ActiveContext:
    """One live declaration and authority evaluation shared by one ask."""

    current_members: tuple[m.FunctionalPyramidMemberView, ...]
    declarations: tuple[_DeclarationEntry, ...]
    available: frozenset[str]
    authority_bindings: _AuthorityMap
    findings: tuple[m.FunctionalPyramidFinding, ...]


def _active_health(
    context: _ActiveContext, roots: dict[str, str]
) -> tuple[m.FunctionalPyramidHealth, tuple[m.FunctionalPyramidFinding, ...]]:
    return _fp.evaluate_functional_pyramid_health(
        context.current_members,
        context.declarations,
        context.available,
        context.findings,
        roots=roots,
    )


def _read_fingerprint(
    result: (
        m.FunctionalPyramidView
        | m.FunctionalPyramidStatus
        | m.FunctionalPyramidCandidate
    ),
    roots: dict[str, str],
    members: tuple[m.FunctionalPyramidMemberView, ...],
    authorities: _AuthorityMap | None = None,
    route: m.FunctionalRouteIdentity | None = None,
) -> m.ContentDigest:
    bindings = authorities or {}
    return payload_digest(
        {
            "result": m.to_canonical(result),
            "roots": sorted(roots.items()),
            "members": m.to_canonical(members),
            "authorities": m.to_canonical(
                tuple(bindings[key] for key in sorted(bindings))
            ),
            "route": m.to_canonical(route),
        }
    )


_RepositoryPaths = _typing.Callable[
    [tuple[str, ...]],
    tuple[tuple[str, str], ...],
]


def _ordered_validation_findings(
    findings: list[m.FunctionalPyramidValidationIssue],
) -> tuple[m.FunctionalPyramidValidationIssue, ...]:
    return tuple(
        sorted(
            findings,
            key=lambda item: (
                item.reason.value,
                item.repository_id or "",
                item.declaration_locator or "",
                "" if item.pyramid_id is None else item.pyramid_id.value,
            ),
        )
    )


def _validation_finding(
    reason: m.FunctionalPyramidValidationReason,
    repository_id: str | None,
    detail: str,
    recovery: str,
    *,
    pyramid_id: m.FunctionalPyramidId | None = None,
    declaration_locator: str | None = None,
    expected_version: m.FunctionalPyramidVersion | None = None,
    current_version: m.FunctionalPyramidVersion | None = None,
) -> m.FunctionalPyramidValidationIssue:
    return m.FunctionalPyramidValidationIssue(
        reason=reason,
        repository_id=repository_id,
        pyramid_id=pyramid_id,
        declaration_locator=declaration_locator,
        expected_version=expected_version,
        current_version=current_version,
        detail=detail,
        recovery=recovery,
    )


def _graph_finding(
    reason: m.FunctionalPyramidFindingReason,
    repository_id: str,
    detail: str,
    recovery: str,
    *,
    declaration_locator: str | None = None,
    placement: m.FunctionalDocumentPlacement | None = None,
) -> m.FunctionalPyramidFinding:
    return m.FunctionalPyramidFinding(
        reason=reason,
        repository_id=repository_id,
        declaration_locator=declaration_locator,
        placement=placement,
        detail=detail,
        recovery=recovery,
    )


def all_document_placements(
    declarations: tuple[_DeclarationEntry, ...],
) -> frozenset[m.FunctionalDocumentPlacement]:
    """Health, candidate validation and readiness check the entire instance."""
    return frozenset(
        entry.placement
        for _, declaration in declarations
        for entry in declaration.placements
    )


def resolve_document_authorities(
    members: tuple[m.FunctionalPyramidMemberView, ...],
    placements: _typing.Collection[m.FunctionalDocumentPlacement],
    available: frozenset[str],
    *,
    is_available: _typing.Callable[[str, str], bool],
    load_bindings: _typing.Callable[[str], tuple[m.AuthorityBinding, ...]],
) -> tuple[_AuthorityMap, tuple[m.FunctionalPyramidFinding, ...]]:
    """Resolve document availability and binding identity for runtime and read-only verification."""
    member_repositories = frozenset(member.repository_id for member in members)
    bindings: _AuthorityMap = {}
    findings: list[m.FunctionalPyramidFinding] = []
    evaluated_documents: set[tuple[str, str]] = set()
    unavailable_documents: set[tuple[str, str]] = set()
    repository_bindings: dict[str, tuple[m.AuthorityBinding, ...]] = {}

    for placement in sorted(
        placements,
        key=lambda item: (
            item.document.repository_id,
            item.document.document_ref,
            item.document.layer.value,
            item.declaring_repository_id,
            item.scope,
        ),
    ):
        document = placement.document
        key = (document.repository_id, document.document_ref)
        if document.repository_id not in member_repositories:
            findings.append(
                _graph_finding(
                    m.FunctionalPyramidFindingReason.INVALID_DOCUMENT_REFERENCE,
                    document.repository_id,
                    "canonical document owner repository is outside the active pyramid",
                    "reference a canonical document owned by an instance member",
                    placement=placement,
                )
            )
            continue
        if document.repository_id not in available:
            findings.append(
                _graph_finding(
                    m.FunctionalPyramidFindingReason.REPOSITORY_UNAVAILABLE,
                    document.repository_id,
                    "canonical document owner repository is unavailable",
                    "restore the named member repository",
                    placement=placement,
                )
            )
            continue

        if key not in evaluated_documents:
            if not is_available(document.repository_id, document.document_ref):
                unavailable_documents.add(key)
            evaluated_documents.add(key)
        if key in unavailable_documents:
            findings.append(
                _graph_finding(
                    m.FunctionalPyramidFindingReason.DOCUMENT_UNAVAILABLE,
                    document.repository_id,
                    "canonical Functional Pyramid document is unavailable",
                    "restore the canonical document at its declared locator",
                    placement=placement,
                )
            )
        if key in bindings:
            continue

        candidates = repository_bindings.get(document.repository_id)
        if candidates is None:
            candidates = load_bindings(document.repository_id)
            repository_bindings[document.repository_id] = candidates
        candidates = tuple(
            binding
            for binding in candidates
            if binding.evidence_ref.locator == document.document_ref
        )
        canonical = tuple(
            binding
            for binding in candidates
            if binding.evidence_ref.section_or_span is None
        )
        if not candidates:
            findings.append(
                _graph_finding(
                    m.FunctionalPyramidFindingReason.MISSING_DOCUMENT_AUTHORITY,
                    document.repository_id,
                    "canonical document has no declared authority binding",
                    "declare one whole-document authority binding for the canonical document",
                    placement=placement,
                )
            )
            continue
        if not canonical:
            findings.append(
                _graph_finding(
                    m.FunctionalPyramidFindingReason.NONCANONICAL_DOCUMENT_AUTHORITY,
                    document.repository_id,
                    "canonical document is bound only through section/span authority",
                    "declare one whole-document authority binding",
                    placement=placement,
                )
            )
            continue
        if len(canonical) != 1:
            findings.append(
                _graph_finding(
                    m.FunctionalPyramidFindingReason.AMBIGUOUS_DOCUMENT_AUTHORITY,
                    document.repository_id,
                    "canonical document resolves to more than one whole-document authority binding",
                    "retain one canonical whole-document authority binding",
                    placement=placement,
                )
            )
            continue
        bindings[key] = canonical[0]

    return bindings, tuple(findings)


_Membership = tuple[m.FunctionalPyramidMemberView, ...]
_Participation = tuple[
    m.FunctionalPyramidParticipationState,
    m.FunctionalPyramidId | None,
    m.FunctionalPyramidVersion | None,
    _Membership,
]


class _RouteObservation:
    """Facts shared by one pure obtain. Nothing here survives a continuation."""

    def __init__(self) -> None:
        self.participation: dict[str, _Participation] = {}
        self.members: dict[
            tuple[m.FunctionalPyramidId, m.FunctionalPyramidVersion], _Membership
        ] = {}
        self.selections: _fp.SelectionCache = {}
        self.bindings: dict[
            tuple[m.FunctionalDocumentPlacement, ...],
            tuple[_AuthorityMap, tuple[m.FunctionalPyramidFinding, ...]],
        ] = {}
        self.routes: dict[
            tuple[str, tuple[tuple[str, bool], ...]], m.FunctionalPyramidResolution
        ] = {}

    def clear_structure(self) -> None:
        self.selections.clear()
        self.bindings.clear()
        self.routes.clear()


class FunctionalPyramidService:
    """Compose exact source loading, authority binding and pure graph rules."""

    def __init__(
        self,
        *,
        declarations: FunctionalPyramidDeclarationPort,
        authority: LifecycleAuthorityResolver,
        declaration_pass: _typing.Callable[
            [_Decoded], _typing.ContextManager[None]
        ] = lambda _: _contextlib.nullcontext(),
        state: FunctionalPyramidStatePort | None = None,
        registered_roots: RegisteredRepositoryRoots | None = None,
        repository_paths: _RepositoryPaths | None = None,
        repository_runtime: (
            _typing.Callable[[str], FunctionalPyramidRepositoryRuntime] | None
        ) = None,
        clock: _typing.Callable[[], _datetime.datetime] | None = None,
        new_context_id: _typing.Callable[[], str] | None = None,
        policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
        pending_participation: (
            _typing.Callable[[], tuple[bool, m.FunctionalPyramidReceiptSelector | None]]
            | None
        ) = None,
    ) -> None:
        self._pending_participation = pending_participation
        self._policy = policy
        self._declarations = declarations
        self._declaration_pass = declaration_pass
        self._verified: _VerifiedStructure | None = None
        self._observation: _RouteObservation | None = None
        self._authority = authority
        self._state = state
        self._registered_roots = registered_roots
        self._repository_paths = repository_paths
        self._repository_runtime = repository_runtime
        self._clock = clock or (lambda: _datetime.datetime.now(_datetime.timezone.utc))
        self._new_context_id = new_context_id or server_context_id

    def discard_structure(self) -> None:
        self._verified = None

    @_contextlib.contextmanager
    def route_observation(self) -> _typing.Iterator[None]:
        """Share successful route projections only within one synchronous obtain."""
        previous = self._observation
        self._observation = _RouteObservation()
        try:
            yield
        finally:
            self._observation = previous

    def _require_state(self) -> FunctionalPyramidStatePort:
        if self._state is None:
            raise ValueError("Functional Pyramid state service is not configured")
        return self._state

    def reap_expired(self) -> int:
        """FD-43: qualify locked candidates before approving any receipt deletion."""
        repositories = self.registered_repository_ids()
        paths = self._attached_paths(repositories)
        now = self._clock()
        with self._require_state().transaction(paths) as transaction:
            candidates = transaction.expired_receipts(now)
            pending_verified, pending = (
                self._pending_participation()
                if self._pending_participation is not None
                else (False, None)
            )
            required_governance = frozenset(
                repository_id
                for repository_id in repositories
                if transaction.active_pyramid_id(repository_id) is not None
            )
            effects = self.transaction_effects(transaction)
            completed = transaction.retained_completed_selections()
            completed_approved = []
            completed_refs: list[m.ConclusionRevisionRef] = []
            for selection in completed:
                binding = selection.binding
                assert isinstance(binding, m.CompletedChangeBinding)
                if selection.expires_at < now:
                    pinned = m.AcceptedDependencyEffects(
                        tuple(
                            item
                            for surface in binding.surfaces
                            for item in surface.effects
                        )
                    )
                    dispositions = effects.reap_dispositions(
                        pinned, required_governance=required_governance
                    )
                    if dispositions is not None and _support_rules.effects_disposed(
                        binding.refs, dispositions
                    ):
                        completed_approved.append(selection)
                        continue
                completed_refs.extend(binding.refs)
            approved: list[
                tuple[m.RecordReceipt | m.FunctionalPyramidReceipt, _datetime.datetime]
            ] = []
            for receipt, expiry in candidates:
                challenge: m.Challenge | None = None
                if isinstance(receipt, m.RecordReceipt) and isinstance(
                    receipt.accepted_effect, m.AcceptedChallengeOpeningEffect
                ):
                    owner = transaction.repository_store(receipt.key.repository_id)
                    try:
                        challenge = owner.get_challenge(
                            receipt.accepted_effect.challenge_id.value
                        )
                    except (OSError,) + owner.operational_errors:
                        continue
                if not _support_rules.receipt_reap_candidate(
                    receipt,
                    now=now,
                    replay_expires_at=expiry,
                    challenge=challenge,
                    pending_ownership_verified=pending_verified,
                    pending_request=pending,
                ):
                    continue
                try:
                    dispositions = effects.reap_receipt_dispositions(
                        receipt, required_governance=required_governance
                    )
                except (OSError, RecordingValidationError):
                    continue
                if dispositions is not None and _support_rules.receipt_reap_eligible(
                    receipt,
                    now=now,
                    replay_expires_at=expiry,
                    dispositions=dispositions,
                    challenge=challenge,
                    pending_ownership_verified=pending_verified,
                    pending_request=pending,
                ):
                    approved.append((receipt, expiry))
            if (
                self._pending_participation is not None
                and self._pending_participation() != (pending_verified, pending)
            ):
                # A changed administrative handoff cannot prove receipt disposal.
                approved = [
                    item for item in approved if isinstance(item[0], m.RecordReceipt)
                ]
            if any(
                isinstance(receipt, m.RecordReceipt)
                and isinstance(receipt.accepted_effect, m.AcceptedUnderstandingEffect)
                and any(
                    effect.replaced_ref is not None
                    for effect in receipt.accepted_effect.revision_effects
                )
                for receipt, _ in approved
            ):
                challenged_understandings = {
                    (receipt.key.repository_id, effect.understanding_id)
                    for receipt, _ in approved
                    if isinstance(receipt, m.RecordReceipt)
                    and isinstance(
                        effect := receipt.accepted_effect, m.AcceptedUnderstandingEffect
                    )
                }
                challenge_refs = tuple(
                    target
                    for repository_id, understanding_id in challenged_understandings
                    for challenge in transaction.repository_store(
                        repository_id
                    ).get_challenges(understanding_id.value)
                    if challenge.facts.state is not m.ChallengeState.RESOLVED
                    for target in challenge.target_conclusions
                )
                protected = _support_rules.replacement_receipts_to_retain(
                    transaction.retained_receipts(),
                    tuple(receipt for receipt, _ in approved),
                    completed_refs=tuple(completed_refs),
                    challenge_refs=challenge_refs,
                )
                approved = [
                    (receipt, expiry)
                    for receipt, expiry in approved
                    if not isinstance(receipt, m.RecordReceipt)
                    or receipt.key not in protected
                ]
            return transaction.reap_completed_selections(
                now, tuple(completed_approved)
            ) + transaction.reap_approved(now, tuple(approved))

    def continuation_service(
        self, transaction: FunctionalPyramidStateTransaction | None = None
    ) -> ContinuationService:
        """The one bound-delivery owner, including transaction-bound admission."""
        return ContinuationService(
            self._require_state(),
            self._clock,
            transaction=(
                None
                if transaction is None
                else lambda: _contextlib.nullcontext(transaction)
            ),
        )

    def fit_accepted(
        self, result: AcceptedResult
    ) -> AcceptedResult | m.AcceptedDetailUnavailable:
        """An already accepted receipt survives unavailable delivery composition."""
        return self.continuation_service().initial_accepted(
            result, self._policy.max_response_bytes
        )

    def _roots(self) -> RegisteredRepositoryRoots:
        if self._registered_roots is None:
            raise ValueError("Functional Pyramid repository registry is not configured")
        return self._registered_roots

    def _registered(self) -> frozenset[str]:
        return frozenset(self._roots().repository_ids())

    def _root_coordinates(
        self, members: tuple[m.FunctionalPyramidMemberView, ...]
    ) -> dict[str, str]:
        return self._roots().coordinates(
            frozenset(member.repository_id for member in members)
        )

    def registered_repository_ids(self) -> tuple[str, ...]:
        """Return the exact installation registry used by Functional Pyramid state."""
        return tuple(sorted(self._registered()))

    def _runtime(self, repository_id: str) -> FunctionalPyramidRepositoryRuntime:
        if self._repository_runtime is None:
            raise RuntimeError(
                "Functional Pyramid repository runtime is not configured"
            )
        return self._repository_runtime(repository_id)

    def support_for_repository(
        self,
        repository_id: str,
        *,
        store_for_repository: _typing.Callable[[str], LifecycleStorePort] | None = None,
    ) -> SupportService:
        runtime = self._runtime(repository_id)
        lookup = store_for_repository or (lambda repo: self._runtime(repo).store)
        store = lookup(repository_id)

        def premise_service(ref: m.ConclusionRevisionRef) -> SupportService | None:
            owner = revision_owner(ref, self.registered_repository_ids(), lookup)
            if owner is None:
                return None
            return self.support_for_repository(owner, store_for_repository=lookup)

        return SupportService(
            store=store,
            evidence=runtime.evidence,
            authority=store,
            policy=self._policy,
            clock=self._clock,
            functional_route_resolver=self.support_route,
            repository_runtime=self._runtime,
            store_for_repository=lookup,
            premise_service=premise_service,
        )

    def _active_participation(
        self, selector: m.FunctionalPyramidSelector
    ) -> _Participation:
        observation = self._observation
        owner = selector.repository_id
        if observation is None or owner is None:
            return self._read_participation(selector)
        if owner not in observation.participation:
            observation.participation[owner] = self._read_participation(selector)
        return observation.participation[owner]

    def _read_participation(
        self, selector: m.FunctionalPyramidSelector
    ) -> _Participation:
        """Resolve durable participation and its current member intent (FD-83)."""
        state = self._require_state()
        pyramid_id = selector.pyramid_id
        if selector.repository_id is not None:
            repository_id = selector.repository_id
            if repository_id not in self._registered():
                raise RecordingValidationError(
                    f"unknown repository: {repository_id!r}",
                    public_identity=repository_id,
                    public_cause=(
                        f"the exact repository {repository_id!r} is not registered"
                    ),
                )
            pyramid_id = state.active_pyramid_id(repository_id)
            if pyramid_id is None:
                self.discard_structure()
                participation = (
                    m.FunctionalPyramidParticipationState.EXCLUDED
                    if state.is_excluded(repository_id)
                    else m.FunctionalPyramidParticipationState.UNCONFIGURED
                )
                return participation, None, None, ()

        assert pyramid_id is not None
        version = state.pyramid_version(pyramid_id)
        if version is None:
            identity = pyramid_id.value
            raise RecordingValidationError(
                f"unknown Functional Pyramid: {identity!r}",
                public_identity=identity,
                public_cause=(
                    f"the exact Functional Pyramid {identity!r} is not ACTIVE"
                ),
            )
        observation = self._observation
        key = pyramid_id, version
        if observation is None:
            members = state.pyramid_members(*key)
        else:
            if key not in observation.members:
                observation.members[key] = state.pyramid_members(*key)
            members = observation.members[key]
        return (
            m.FunctionalPyramidParticipationState.ACTIVE,
            pyramid_id,
            version,
            members,
        )

    def status(
        self, selector: m.FunctionalPyramidSelector
    ) -> m.FunctionalPyramidStatus:
        """Complete administrative verdict; delivery never limits validation."""
        return self._status_projection(selector)[0]

    def _status_projection(
        self, selector: m.FunctionalPyramidSelector
    ) -> tuple[m.FunctionalPyramidStatus, m.ContentDigest]:
        participation, pyramid_id, version, members = self._active_participation(
            selector
        )
        if participation is not m.FunctionalPyramidParticipationState.ACTIVE:
            result = m.FunctionalPyramidStatus(state=participation)
            return result, _read_fingerprint(result, {}, ())
        roots = self._root_coordinates(members)
        assert pyramid_id is not None
        assert version is not None
        context = self._load_active_context(members)
        health, findings = _active_health(context, roots)
        result = m.FunctionalPyramidStatus(
            state=m.FunctionalPyramidParticipationState.ACTIVE,
            health=health,
            pyramid_id=pyramid_id,
            version=version,
            member_repository_ids=tuple(sorted(item.repository_id for item in members)),
            findings=_fp.project_functional_pyramid_findings(
                findings, context.declarations, roots
            ),
        )
        return result, _read_fingerprint(
            result, roots, context.current_members, context.authority_bindings
        )

    def obtain_status(self, selector: m.FunctionalPyramidSelector) -> m.AskResult:
        result, fingerprint = self._status_projection(selector)
        return ContinuationService(self._require_state(), self._clock).initial(
            selector, result, fingerprint, self._policy.max_response_bytes
        )

    def obtain_candidate(
        self, selector: m.FunctionalPyramidCandidateSelector
    ) -> m.AskResult:
        result, _, _, fingerprint = self._candidate(selector, self._require_state())
        return ContinuationService(self._require_state(), self._clock).initial(
            selector, result, fingerprint, self._policy.max_response_bytes
        )

    def route(
        self,
        repository_id: str,
        surface: m.SurfaceKey,
        semantic_scope: m.EvidenceScope,
    ) -> (
        m.FunctionalPyramidParticipation
        | m.FunctionalPyramidUnavailable
        | m.FunctionalPyramidResolution
    ):
        """Resolve the current repository route through the installation state."""
        try:
            participation, pyramid_id, version, members = self._active_participation(
                m.FunctionalPyramidSelector(repository_id=repository_id)
            )
            if participation is not m.FunctionalPyramidParticipationState.ACTIVE:
                return m.FunctionalPyramidParticipation(participation)
            assert pyramid_id is not None
            assert version is not None
            return self.resolve(
                pyramid_id=pyramid_id,
                version=version,
                members=members,
                surface=surface,
                semantic_scope=semantic_scope,
            )
        except (OSError, FunctionalPyramidRepositoryUnavailable):
            return m.FunctionalPyramidUnavailable(
                failure="Functional Pyramid governance cannot be evaluated",
                recovery="restore the registered member repository and retry",
            )

    def directory(
        self, selector: m.FunctionalPyramidDirectorySelector
    ) -> (
        m.FunctionalPyramidParticipation
        | m.FunctionalPyramidUnavailable
        | m.FunctionalPyramidView
        | m.ResultPage
        | m.Unavailable
    ):
        """Resolve the exact directory or its previously issued delivery position."""
        if selector.after is not None:
            return self.continue_delivery(
                selector.after, _dataclasses.replace(selector, after=None)
            )
        return self._directory_obtain(selector)

    def continue_delivery(
        self,
        cursor_id: str,
        selector: m.FunctionalPyramidDirectorySelector | None = None,
    ) -> (
        m.FunctionalPyramidParticipation
        | m.FunctionalPyramidUnavailable
        | m.FunctionalPyramidView
        | m.ResultPage
        | m.Unavailable
    ):
        bound = self.continuation_service().load(cursor_id, selector)
        return self.resume_delivery(bound)

    def resume_delivery(
        self,
        bound: tuple[m.DeliverySelection, m.DeliveryPosition],
    ) -> (
        m.FunctionalPyramidParticipation
        | m.FunctionalPyramidUnavailable
        | m.FunctionalPyramidView
        | m.ResultPage
        | m.Unavailable
    ):
        """Resume a selection already loaded by the installation delivery owner."""
        delivery = self.continuation_service()
        binding = bound[0].binding
        if isinstance(binding, m.CompletedChangeBinding):
            with self.semantic_transaction() as (transaction, effects):
                completed = effects.completed_effects(
                    binding,
                    required_governance=frozenset(
                        owner
                        for owner in transaction.repository_ids
                        if transaction.active_pyramid_id(owner) is not None
                    ),
                )
                return self.continuation_service(transaction).resume_effect(
                    bound, completed, self._policy.max_response_bytes
                )
        if isinstance(binding, m.AcceptedWriteBinding):
            if not isinstance(binding.selector, m.FunctionalPyramidReceiptSelector):
                raise delivery.stale(bound[0])
            with self.semantic_transaction() as (transaction, _):
                retained = transaction.receipt(binding.selector.request_id)
                if retained is None:
                    raise delivery.stale(bound[0])
                accepted = self._project_receipt(
                    transaction, retained, retained_contexts=binding.contexts
                )
                if not isinstance(accepted, m.FunctionalPyramidRecorded):
                    return m.Unavailable(
                        "ask",
                        "accepted participation detail is unavailable",
                        "retrieve the named receipt or retry the continuation",
                    )
                return self.continuation_service(transaction).resume_effect(
                    bound, accepted, self._policy.max_response_bytes
                )
        if isinstance(binding, m.DirectoryReadBinding):
            return self._directory_obtain(binding.selector, bound)
        if isinstance(binding, m.PyramidStatusReadBinding):
            result, fingerprint = self._status_projection(binding.selector)
            return delivery.resume(
                bound, result, fingerprint, self._policy.max_response_bytes
            )
        if isinstance(binding, m.PyramidReceiptReadBinding):
            receipt = self.receipt(binding.selector)
            if receipt is None:
                raise delivery.stale(bound[0])
            return delivery.resume(
                bound,
                receipt,
                payload_digest(m.to_canonical(receipt)),
                self._policy.max_response_bytes,
            )
        if not isinstance(binding, m.PyramidCandidateReadBinding):
            raise delivery.stale(bound[0])
        candidate, _, _, fingerprint = self._candidate(
            binding.selector, self._require_state()
        )
        return delivery.resume(
            bound, candidate, fingerprint, self._policy.max_response_bytes
        )

    def _directory_obtain(
        self,
        selector: m.FunctionalPyramidDirectorySelector,
        bound: tuple[m.DeliverySelection, m.DeliveryPosition] | None = None,
    ) -> (
        m.FunctionalPyramidParticipation
        | m.FunctionalPyramidUnavailable
        | m.FunctionalPyramidView
        | m.ResultPage
        | m.Unavailable
    ):
        delivery = ContinuationService(self._require_state(), self._clock)
        try:
            owner, directory = self._roots().resolve(
                selector.repository_id, selector.directory
            )
        except ValueError as exc:
            if bound is not None:
                raise delivery.stale(bound[0]) from exc
            raise RecordingValidationError(
                "directory ownership cannot be resolved",
                public_identity=selector.directory,
                public_cause="select a directory with one registered repository owner",
            ) from exc
        except (OSError, FunctionalPyramidRepositoryUnavailable):
            return m.FunctionalPyramidUnavailable(
                failure="Registered repository roots cannot be resolved",
                recovery="restore the registered repository and retry",
            )
        participation, pyramid_id, version, members = self._active_participation(
            m.FunctionalPyramidSelector(repository_id=owner)
        )
        try:
            if participation is not m.FunctionalPyramidParticipationState.ACTIVE:
                if bound is not None:
                    raise delivery.stale(bound[0])
                return m.FunctionalPyramidParticipation(
                    participation,
                    resolved_repository_id=owner,
                    directory=m.public_pyramid_path(
                        owner,
                        directory,
                        self._roots().coordinates(frozenset({owner}), subtrees=False),
                    ),
                )
            assert pyramid_id is not None
            assert version is not None
            roots = self._root_coordinates(members)
            if not self._declarations.directory_exists(owner, directory):
                if bound is not None:
                    raise delivery.stale(bound[0])
                raise RecordingValidationError(
                    f"Functional Pyramid directory does not exist: {selector.directory!r}",
                    public_identity=selector.directory,
                    public_cause="the exact repository-relative directory is not present",
                )
            resolution, current_members, authorities = self._resolve_route(
                pyramid_id=pyramid_id,
                version=version,
                members=members,
                target=m.FunctionalPyramidDirectorySelector(owner, directory),
                roots=roots,
            )
            fingerprint = _read_fingerprint(
                resolution.view,
                roots,
                current_members,
                authorities,
                resolution.identity,
            )
            limit = self._policy.max_response_bytes
            if bound is not None:
                return delivery.resume(bound, resolution.view, fingerprint, limit)
            initial = delivery.initial(selector, resolution.view, fingerprint, limit)
            assert isinstance(initial, (m.FunctionalPyramidView, m.Unavailable))
            return initial
        except (OSError, FunctionalPyramidRepositoryUnavailable):
            return m.FunctionalPyramidUnavailable(
                failure="Functional Pyramid governance cannot be evaluated",
                recovery="restore the registered member repository and retry",
            )

    def orientation(
        self,
        repository_id: str,
        surface: m.SurfaceKey,
        semantic_scope: m.EvidenceScope | None,
    ) -> (
        m.FunctionalPyramidParticipation
        | m.FunctionalPyramidView
        | m.FunctionalPyramidUnavailable
    ):
        """Project ordinary ask orientation without requiring ACTIVE-only scope early."""
        participation, pyramid_id, version, members = self._active_participation(
            m.FunctionalPyramidSelector(repository_id=repository_id)
        )
        if participation is not m.FunctionalPyramidParticipationState.ACTIVE:
            return m.FunctionalPyramidParticipation(participation)
        if semantic_scope is None:
            return m.FunctionalPyramidUnavailable(
                failure="Functional Pyramid semantic scope cannot be resolved",
                recovery="select a canonical file, symbol, service, or domain surface",
            )
        assert pyramid_id is not None
        assert version is not None
        try:
            resolution = self.resolve(
                pyramid_id=pyramid_id,
                version=version,
                members=members,
                surface=surface,
                semantic_scope=semantic_scope,
            )
            return resolution.view
        except (OSError, FunctionalPyramidRepositoryUnavailable):
            return m.FunctionalPyramidUnavailable(
                failure="Functional Pyramid governance cannot be evaluated",
                recovery="restore the registered member repository and retry",
            )

    def support_route(
        self,
        dependency: m.FunctionalRouteSupport,
        surface: m.SurfaceKey,
    ) -> tuple[
        m.FunctionalPyramidParticipation
        | m.FunctionalPyramidView
        | m.FunctionalPyramidUnavailable,
        m.FunctionalRouteIdentity | None,
    ]:
        """Resolve one retained FunctionalRouteSupport against current state."""
        current = self.route(
            dependency.repository_id,
            surface,
            dependency.semantic_scope,
        )
        if isinstance(current, m.FunctionalPyramidResolution):
            return current.view, current.identity
        return current, None

    def _indexed_route_dependencies(
        self,
        pyramid_id: m.FunctionalPyramidId,
        repository_ids: _typing.Iterable[str],
    ) -> _typing.Iterator[tuple[m.SurfaceKey, m.FunctionalRouteSupport]]:
        """Read current indexed route dependencies only from relevant owners."""
        for owner in sorted(set(repository_ids)):
            store = self._runtime(owner).store
            for ref in store.current_functional_route_dependents(pyramid_id.value):
                understanding = store.get_understanding(ref.understanding_id.value)
                revisions = store.get_version_conclusions(
                    ref.understanding_id.value, understanding.current_version.value
                )
                revision = next(
                    (
                        item
                        for item in revisions
                        if item.conclusion_id == ref.conclusion_id
                        and item.revision == ref.revision
                    ),
                    None,
                )
                if revision is None or not isinstance(
                    revision.content, m.SupportedConclusion
                ):
                    raise OSError("indexed current route revision is unavailable")
                dependencies = tuple(
                    dependency
                    for dependency in revision.content.support
                    if isinstance(dependency, m.FunctionalRouteSupport)
                    and dependency.pyramid_id == pyramid_id
                )
                if (
                    understanding.repository_id != owner
                    or not dependencies
                    or any(
                        dependency.repository_id != owner for dependency in dependencies
                    )
                ):
                    raise OSError(
                        "indexed current route owner or dependency is inconsistent"
                    )
                for dependency in dependencies:
                    yield understanding.surface, dependency

    def changed_route_identities(
        self,
        repository_id: str,
        changed_scope: m.EvidenceScope,
    ) -> tuple[m.FunctionalRouteIdentity, ...]:
        """Qualify retained routes after a relevant declaration or member-root change."""
        state = self._require_state()
        pyramid_id = state.active_pyramid_id(repository_id)
        if pyramid_id is None:
            return ()
        version = state.pyramid_version(pyramid_id)
        if version is None:
            raise OSError("active Functional Pyramid version is unavailable")
        members = state.pyramid_members(pyramid_id, version)
        changed_member = next(
            (member for member in members if member.repository_id == repository_id),
            None,
        )
        if changed_member is None:
            raise OSError("active Functional Pyramid member is unavailable")
        whole_member = (
            not (changed_scope.paths or changed_scope.evidence_refs)
            or "." in changed_scope.paths
        )
        if not whole_member:
            return ()

        # Removed members can still have current revisions supported by this
        # instance. Retain those owners; do not enumerate unrelated stores.
        owners = {member.repository_id for member in members}
        for number in range(1, version.value):
            prior = state.pyramid_members(
                pyramid_id, m.FunctionalPyramidVersion(number)
            )
            if not prior:
                raise OSError("retained Functional Pyramid membership is unavailable")
            owners.update(member.repository_id for member in prior)

        impacted: set[m.FunctionalRouteIdentity] = set()
        for surface, dependency in self._indexed_route_dependencies(pyramid_id, owners):
            current, route_identity = self.support_route(dependency, surface)
            evaluation = _support_rules.functional_route_state(
                recorded=dependency,
                current=current,
                current_route_identity=route_identity,
                observed_at=self._clock(),
            )
            if evaluation.state is not m.SupportState.CURRENT:
                impacted.add(dependency.route_identity)
        return tuple(sorted(impacted, key=lambda item: item.value))

    def candidate(
        self, selector: m.FunctionalPyramidCandidateSelector
    ) -> m.FunctionalPyramidCandidate:
        """Pure action-aware candidate validation (FD-84)."""
        candidate, _, _, _ = self._candidate(selector, self._require_state())
        return candidate

    def _candidate(
        self,
        selector: m.FunctionalPyramidCandidateSelector,
        state: FunctionalPyramidStatePort | FunctionalPyramidStateTransaction,
    ) -> tuple[
        m.FunctionalPyramidCandidate,
        tuple[m.FunctionalPyramidMemberView, ...],
        tuple[_DeclarationEntry, ...],
        m.ContentDigest,
    ]:
        (
            target_id,
            target_version,
            eligible,
            validation,
        ) = self._candidate_lifecycle(selector, state)
        roots = self._roots().coordinates(
            frozenset(intent.repository_id for intent in eligible)
        )
        if not eligible:
            result = m.FunctionalPyramidCandidate(
                action=selector.action,
                pyramid_id=target_id,
                version=target_version,
                activation_ready=False,
                validation_findings=tuple(
                    m.public_pyramid_validation_finding(item, roots)
                    for item in _ordered_validation_findings(validation)
                ),
                graph_findings=(),
            )
            return result, (), (), _read_fingerprint(result, roots, ())

        members, declarations, available, source_validation, source_graph = (
            self.load_candidate_members(eligible)
        )
        validation.extend(source_validation)
        authorities, authority_findings = self._authority_bindings(
            members, all_document_placements(declarations), available
        )
        _, structural = _fp.evaluate_functional_pyramid_health(
            members,
            declarations,
            available,
            source_graph + authority_findings,
            roots=roots,
        )
        ordered_validation = _ordered_validation_findings(validation)
        result = m.FunctionalPyramidCandidate(
            action=selector.action,
            pyramid_id=target_id,
            version=target_version,
            activation_ready=not ordered_validation and not structural,
            validation_findings=tuple(
                m.public_pyramid_validation_finding(item, roots)
                for item in ordered_validation
            ),
            graph_findings=_fp.project_functional_pyramid_findings(
                structural, declarations, roots
            ),
        )
        return (
            result,
            members,
            declarations,
            _read_fingerprint(result, roots, members, authorities),
        )

    def _candidate_lifecycle(
        self,
        selector: m.FunctionalPyramidCandidateSelector,
        state: FunctionalPyramidStatePort | FunctionalPyramidStateTransaction,
    ) -> tuple[
        m.FunctionalPyramidId | None,
        m.FunctionalPyramidVersion | None,
        tuple[m.FunctionalPyramidMemberIntent, ...],
        list[m.FunctionalPyramidValidationIssue],
    ]:
        registered = self._registered()
        validation: list[m.FunctionalPyramidValidationIssue] = []
        intents: dict[str, m.FunctionalPyramidMemberIntent] = {}
        duplicates: set[str] = set()
        for intent in selector.members:
            if intent.repository_id in intents:
                duplicates.add(intent.repository_id)
            else:
                intents[intent.repository_id] = intent

        for repository_id in sorted(duplicates):
            validation.append(
                _validation_finding(
                    m.FunctionalPyramidValidationReason.DUPLICATE_MEMBER,
                    repository_id,
                    "candidate contains the same repository more than once",
                    "retain exactly one member intent for the repository",
                )
            )

        target_id = selector.pyramid_id
        target_version: m.FunctionalPyramidVersion | None = None
        if selector.action is m.FunctionalPyramidAction.REVISE:
            assert target_id is not None
            assert selector.expected_version is not None
            target_version = state.pyramid_version(target_id)
            if target_version is None:
                validation.append(
                    _validation_finding(
                        m.FunctionalPyramidValidationReason.UNKNOWN_PYRAMID,
                        None,
                        "target Functional Pyramid is not ACTIVE",
                        "obtain current Functional Pyramid status before revising",
                        pyramid_id=target_id,
                    )
                )
            elif target_version != selector.expected_version:
                validation.append(
                    _validation_finding(
                        m.FunctionalPyramidValidationReason.STALE_PYRAMID_VERSION,
                        None,
                        "target Functional Pyramid version is stale",
                        "obtain current status and rebuild the revision candidate",
                        pyramid_id=target_id,
                        expected_version=selector.expected_version,
                        current_version=target_version,
                    )
                )

        eligible: list[m.FunctionalPyramidMemberIntent] = []
        for repository_id in sorted(intents):
            intent = intents[repository_id]
            if repository_id not in registered:
                validation.append(
                    _validation_finding(
                        m.FunctionalPyramidValidationReason.UNREGISTERED_MEMBER,
                        repository_id,
                        "candidate repository is not registered with Span",
                        "register the repository before Functional Pyramid validation",
                    )
                )
                continue
            active_id = state.active_pyramid_id(repository_id)
            if active_id is not None and active_id != target_id:
                validation.append(
                    _validation_finding(
                        m.FunctionalPyramidValidationReason.MEMBER_ALREADY_ACTIVE,
                        repository_id,
                        "repository already belongs to another ACTIVE Functional Pyramid",
                        "revise/deactivate the current instance before reassigning it",
                        pyramid_id=active_id,
                    )
                )
                continue
            eligible.append(intent)

        return target_id, target_version, tuple(eligible), validation

    def receipt(
        self, selector: m.FunctionalPyramidReceiptSelector
    ) -> m.RetrievedFunctionalPyramidReceipt | None:
        """Retrieve one immutable installation-scoped Functional Pyramid receipt."""
        retained = self._require_state().receipt(selector.request_id)
        return (
            None if retained is None else m.project_functional_pyramid_receipt(retained)
        )

    def obtain_receipt(
        self, selector: m.FunctionalPyramidReceiptSelector
    ) -> m.AskResult | None:
        receipt = self.receipt(selector)
        if receipt is None:
            return None
        return ContinuationService(self._require_state(), self._clock).initial(
            selector,
            receipt,
            payload_digest(m.to_canonical(receipt)),
            self._policy.max_response_bytes,
        )

    def record(
        self,
        *,
        request_id: m.RequestId,
        action: m.FunctionalPyramidAction,
        members: tuple[m.FunctionalPyramidMemberIntent, ...] = (),
        pyramid_id: m.FunctionalPyramidId | None = None,
        expected_version: m.FunctionalPyramidVersion | None = None,
        repository_id: str | None = None,
        changed_authority_refs: tuple[m.EvidenceRef, ...] = (),
        replay_only: bool = False,
    ) -> m.FunctionalPyramidRecorded | m.AcceptedDetailUnavailable:
        """Accept/replay one installation-scoped participation write (FD-85/FD-93).

        The administrative caller alone supplies old/new authority identities
        retained in pending installer provenance; these are not record-wire fields.
        """
        state = self._require_state()
        self.discard_structure()
        self._validate_record_shape(
            action=action,
            members=members,
            pyramid_id=pyramid_id,
            expected_version=expected_version,
            repository_id=repository_id,
        )
        digest = functional_pyramid_record_digest(
            action=action,
            members=members,
            pyramid_id=pyramid_id,
            expected_version=expected_version,
            repository_id=repository_id,
        )
        existing = state.receipt(request_id)
        decision = receipt_content_decision(
            None if existing is None else existing.content_digest,
            digest,
        )
        if decision is m.ReceiptDecisionKind.REPLAY:
            assert existing is not None
            return self._replay_record(existing)
        if decision is m.ReceiptDecisionKind.CONFLICT:
            raise RecordingConflict(
                "this Functional Pyramid request identity already committed different content",
                cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
            )

        if replay_only:
            raise RecordingValidationError(
                "new participation must be initialized by span-install",
                public_cause="initialize the Functional Pyramid using span-install and the classification document",
            )

        require_acceptance_capacity(
            m.FunctionalPyramidReceiptSelector(request_id),
            self._policy.max_response_bytes,
        )
        if action is m.FunctionalPyramidAction.EXCLUDE:
            assert repository_id is not None
            receipt = self._record_exclude(
                request_id=request_id,
                digest=digest,
                repository_id=repository_id,
            )
            return self._committed_record(receipt, (), ())

        if action is m.FunctionalPyramidAction.ACTIVATE:
            repository_ids = tuple(sorted({item.repository_id for item in members}))
        else:
            assert pyramid_id is not None
            current_members = state.pyramid_members(pyramid_id)
            repository_ids = tuple(
                sorted(
                    {item.repository_id for item in current_members}
                    | {item.repository_id for item in members}
                )
            )
        repository_ids = tuple(sorted(set(repository_ids) | set(self._registered())))
        repository_paths = self._attached_paths(repository_ids)
        try:
            with state.transaction(repository_paths) as transaction:
                replay = transaction.receipt(request_id)
                transaction_decision = receipt_content_decision(
                    None if replay is None else replay.content_digest,
                    digest,
                )
                if transaction_decision is m.ReceiptDecisionKind.CONFLICT:
                    raise RecordingConflict(
                        "this Functional Pyramid request identity already committed different content",
                        cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
                    )
                if transaction_decision is m.ReceiptDecisionKind.REPLAY:
                    assert replay is not None
                    acceptance = None
                elif action in (
                    m.FunctionalPyramidAction.ACTIVATE,
                    m.FunctionalPyramidAction.REVISE,
                ):
                    acceptance = self._record_active(
                        transaction=transaction,
                        request_id=request_id,
                        digest=digest,
                        action=action,
                        members=members,
                        pyramid_id=pyramid_id,
                        expected_version=expected_version,
                        changed_authority_refs=changed_authority_refs,
                    )
                else:
                    assert action is m.FunctionalPyramidAction.DEACTIVATE
                    assert pyramid_id is not None
                    assert expected_version is not None
                    acceptance = self._record_deactivate(
                        transaction=transaction,
                        request_id=request_id,
                        digest=digest,
                        pyramid_id=pyramid_id,
                        expected_version=expected_version,
                    )
        finally:
            # A proposed membership is local to this transaction, even on failure.
            self.discard_structure()
        if acceptance is None:
            assert replay is not None
            return self._replay_record(replay)
        return self._committed_record(*acceptance)

    @staticmethod
    def _validate_record_shape(
        *,
        action: m.FunctionalPyramidAction,
        members: tuple[m.FunctionalPyramidMemberIntent, ...],
        pyramid_id: m.FunctionalPyramidId | None,
        expected_version: m.FunctionalPyramidVersion | None,
        repository_id: str | None,
    ) -> None:
        if action is m.FunctionalPyramidAction.ACTIVATE:
            if not members or any(
                value is not None
                for value in (pyramid_id, expected_version, repository_id)
            ):
                raise RecordingValidationError(
                    "activate requires members and no pyramid/version/repository selector"
                )
            return
        if action is m.FunctionalPyramidAction.REVISE:
            if (
                not members
                or pyramid_id is None
                or expected_version is None
                or repository_id is not None
            ):
                raise RecordingValidationError(
                    "revise requires members, pyramid_id and expected_version"
                )
            return
        if action is m.FunctionalPyramidAction.DEACTIVATE:
            if (
                members
                or pyramid_id is None
                or expected_version is None
                or repository_id is not None
            ):
                raise RecordingValidationError(
                    "deactivate requires pyramid_id and expected_version only"
                )
            return
        if action is m.FunctionalPyramidAction.EXCLUDE:
            if (
                members
                or pyramid_id is not None
                or expected_version is not None
                or repository_id is None
                or not repository_id
            ):
                raise RecordingValidationError("exclude requires repository_id only")
            return
        raise ValueError(f"unsupported Functional Pyramid action: {action!r}")

    def _attached_paths(
        self, repository_ids: tuple[str, ...]
    ) -> tuple[tuple[str, str], ...]:
        if not repository_ids:
            return ()
        if self._repository_paths is None:
            raise ValueError("Functional Pyramid repository paths are not configured")
        paths = self._repository_paths(repository_ids)
        if tuple(repository_id for repository_id, _ in paths) != tuple(
            sorted(repository_ids)
        ):
            raise ValueError(
                "Functional Pyramid repository paths must cover repositories in sorted order"
            )
        return paths

    def _record_active(
        self,
        *,
        transaction: FunctionalPyramidStateTransaction,
        request_id: m.RequestId,
        digest: m.ContentDigest,
        action: m.FunctionalPyramidAction,
        members: tuple[m.FunctionalPyramidMemberIntent, ...],
        pyramid_id: m.FunctionalPyramidId | None,
        expected_version: m.FunctionalPyramidVersion | None,
        changed_authority_refs: tuple[m.EvidenceRef, ...] = (),
    ) -> tuple[
        m.FunctionalPyramidReceipt,
        tuple[m.ChangedSurface, ...],
        tuple[m.InvestigationContextRef, ...],
    ]:
        selector = m.FunctionalPyramidCandidateSelector(
            action=action,
            members=members,
            pyramid_id=pyramid_id,
            expected_version=expected_version,
        )
        selected_id, version = functional_pyramid_candidate_coordinate(
            request_id, selector
        )
        if (
            action is m.FunctionalPyramidAction.ACTIVATE
            and transaction.pyramid_members(selected_id, version)
        ):
            raise RecordingConflict(
                "activation identity has retained history but no receipt",
                cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
            )
        candidate, validated_members, declarations, _ = self._candidate(
            selector, transaction
        )
        stale = next(
            (
                finding
                for finding in candidate.validation_findings
                if finding.reason
                is m.FunctionalPyramidPublicReason.STALE_PYRAMID_VERSION
            ),
            None,
        )
        if stale is not None:
            observed = (
                None if stale.current_version is None else stale.current_version.value
            )
            raise RecordingConflict(
                "Functional Pyramid version changed before write commit",
                cause_kind=RejectionCauseKind.VERSION_CONFLICT,
                current_version=observed,
            )
        if not candidate.activation_ready:
            reasons = tuple(
                item.reason.value for item in candidate.validation_findings
            ) + tuple(item.reason.value for item in candidate.graph_findings)
            raise RecordingValidationError(
                "Functional Pyramid candidate is not activation-ready: "
                + ", ".join(reasons)
            )

        old_members: tuple[m.FunctionalPyramidMemberView, ...] = ()
        if action is m.FunctionalPyramidAction.REVISE:
            assert pyramid_id is not None
            assert expected_version is not None
            current = transaction.pyramid_version(pyramid_id)
            if current != expected_version:
                observed = None if current is None else current.value
                raise RecordingConflict(
                    "Functional Pyramid version changed before revision commit: "
                    f"expected {expected_version.value}, observed {observed}",
                    cause_kind=RejectionCauseKind.VERSION_CONFLICT,
                    current_version=observed,
                )
            old_members = transaction.pyramid_members(pyramid_id, current)

        effects = self._participation_effects(
            action=action,
            old_members=old_members,
            new_members=validated_members,
        )
        dependent, contexts, accepted = self._change_effects(
            transaction,
            action,
            selected_id,
            old_members,
            validated_members,
            declarations=declarations,
            changed_authority_refs=changed_authority_refs,
        )
        now = self._clock()
        transaction.write_pyramid_version(
            pyramid_id=selected_id,
            version=version,
            content_digest=digest,
            committed_at=now,
            members=validated_members,
            declarations=declarations,
        )
        transaction.set_current_pyramid(
            pyramid_id=selected_id,
            version=version,
            members=validated_members,
        )
        receipt = m.FunctionalPyramidReceipt(
            request_id=request_id,
            content_digest=digest,
            committed_at=now,
            action=action,
            pyramid_id=selected_id,
            version=version,
            members=validated_members,
            participation_effects=effects,
            dependency_effects=accepted,
        )
        transaction.write_receipt(
            receipt,
            replay_expires_at=now + self._require_state().retention.replay_retention,
        )
        return receipt, dependent, contexts

    def _record_deactivate(
        self,
        *,
        transaction: FunctionalPyramidStateTransaction,
        request_id: m.RequestId,
        digest: m.ContentDigest,
        pyramid_id: m.FunctionalPyramidId,
        expected_version: m.FunctionalPyramidVersion,
    ) -> tuple[
        m.FunctionalPyramidReceipt,
        tuple[m.ChangedSurface, ...],
        tuple[m.InvestigationContextRef, ...],
    ]:
        current = transaction.pyramid_version(pyramid_id)
        if current != expected_version:
            observed = None if current is None else current.value
            raise RecordingConflict(
                "Functional Pyramid version changed before deactivation commit: "
                f"expected {expected_version.value}, observed {observed}",
                cause_kind=RejectionCauseKind.VERSION_CONFLICT,
                current_version=observed,
            )
        old_members = transaction.pyramid_members(pyramid_id, current)
        if not old_members:
            raise RecordingValidationError(
                "cannot deactivate an unknown Functional Pyramid"
            )
        dependent, contexts, accepted = self._change_effects(
            transaction,
            m.FunctionalPyramidAction.DEACTIVATE,
            pyramid_id,
            old_members,
            (),
        )
        effects = tuple(
            m.FunctionalPyramidParticipationEffect(
                repository_id=member.repository_id,
                state=m.FunctionalPyramidParticipationState.EXCLUDED,
            )
            for member in sorted(old_members, key=lambda item: item.repository_id)
        )
        transaction.clear_current_pyramid(pyramid_id)
        for member in old_members:
            transaction.set_excluded(member.repository_id, True)
        now = self._clock()
        receipt = m.FunctionalPyramidReceipt(
            request_id=request_id,
            content_digest=digest,
            committed_at=now,
            action=m.FunctionalPyramidAction.DEACTIVATE,
            pyramid_id=pyramid_id,
            version=current,
            members=(),
            participation_effects=effects,
            dependency_effects=accepted,
        )
        transaction.write_receipt(
            receipt,
            replay_expires_at=now + self._require_state().retention.replay_retention,
        )
        return receipt, dependent, contexts

    def _record_exclude(
        self,
        *,
        request_id: m.RequestId,
        digest: m.ContentDigest,
        repository_id: str,
    ) -> m.FunctionalPyramidReceipt:
        if repository_id not in self._registered():
            raise RecordingValidationError("cannot exclude an unregistered repository")
        state = self._require_state()
        with state.transaction() as transaction:
            replay = transaction.receipt(request_id)
            decision = receipt_content_decision(
                None if replay is None else replay.content_digest,
                digest,
            )
            if decision is m.ReceiptDecisionKind.REPLAY:
                assert replay is not None
                return replay
            if decision is m.ReceiptDecisionKind.CONFLICT:
                raise RecordingConflict(
                    "this Functional Pyramid request identity already committed different content",
                    cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
                )
            if transaction.active_pyramid_id(repository_id) is not None:
                raise RecordingValidationError("ACTIVE repository cannot be excluded")
            changed = not transaction.is_excluded(repository_id)
            transaction.set_excluded(repository_id, True)
            effects = (
                (
                    m.FunctionalPyramidParticipationEffect(
                        repository_id=repository_id,
                        state=m.FunctionalPyramidParticipationState.EXCLUDED,
                    ),
                )
                if changed
                else ()
            )
            now = self._clock()
            receipt = m.FunctionalPyramidReceipt(
                request_id=request_id,
                content_digest=digest,
                committed_at=now,
                action=m.FunctionalPyramidAction.EXCLUDE,
                pyramid_id=None,
                version=None,
                members=(),
                participation_effects=effects,
                dependency_effects=m.AcceptedDependencyEffects(()),
            )
            transaction.write_receipt(
                receipt,
                replay_expires_at=now
                + self._require_state().retention.replay_retention,
            )
            return receipt

    def _replay_record(
        self, receipt: m.FunctionalPyramidReceipt
    ) -> m.FunctionalPyramidRecorded | m.AcceptedDetailUnavailable:
        state = self._require_state()

        def compose() -> m.FunctionalPyramidRecorded | m.AcceptedDetailUnavailable:
            repository_ids = tuple(
                sorted(
                    {member.repository_id for member in receipt.members}
                    | {effect.repository_id for effect in receipt.participation_effects}
                )
            )
            if receipt.dependency_refs:
                repository_ids = tuple(
                    sorted(set(repository_ids) | set(self._registered()))
                )
            paths = self._attached_paths(repository_ids) if repository_ids else ()
            with state.transaction(paths) as transaction:
                result = self._project_receipt(transaction, receipt)
            if isinstance(result, m.FunctionalPyramidRecorded):
                fitted = self.fit_accepted(result)
                assert isinstance(
                    fitted, (m.FunctionalPyramidRecorded, m.AcceptedDetailUnavailable)
                )
                return fitted
            return result

        return deliver_committed(
            m.FunctionalPyramidReceiptSelector(receipt.request_id),
            receipt.committed_at,
            compose,
            operational_errors=state.operational_errors,
        )

    def _committed_record(
        self,
        receipt: m.FunctionalPyramidReceipt,
        dependent: tuple[m.ChangedSurface, ...],
        contexts: tuple[m.InvestigationContextRef, ...],
    ) -> m.FunctionalPyramidRecorded | m.AcceptedDetailUnavailable:
        """Render only after durable acceptance; failure cannot undo it."""

        def compose() -> m.FunctionalPyramidRecorded | m.AcceptedDetailUnavailable:
            result = self._recorded(receipt, dependent, contexts)
            fitted = self.fit_accepted(result)
            assert isinstance(
                fitted, (m.FunctionalPyramidRecorded, m.AcceptedDetailUnavailable)
            )
            return fitted

        return deliver_committed(
            m.FunctionalPyramidReceiptSelector(receipt.request_id),
            receipt.committed_at,
            compose,
            operational_errors=self._require_state().operational_errors,
        )

    @_contextlib.contextmanager
    def addressed_transaction(
        self,
        binding: m.RequestBinding,
        kind: m.AddressBindingKind,
        new_owner: _typing.Callable[[], str],
        *,
        include_effects: bool = False,
    ) -> _typing.Iterator[
        tuple[
            FunctionalPyramidStateTransaction,
            str,
            m.InvestigationContext | m.RecordReceipt | None,
        ]
    ]:
        """Resolve retained origin first, reserve both keys and attach exact owners."""
        state = self._require_state()
        origin = binding.repository_id
        owner: str | None = None

        def paths() -> tuple[tuple[str, str], ...]:
            nonlocal owner
            retained = state.addressed_owner(origin, binding.request_id)
            if retained is not None:
                owner, retained_kind = retained
                if retained_kind is not kind:
                    raise RecordingConflict(
                        "request identity belongs to a different operation",
                        cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
                    )
            else:
                # A pre-addressing direct binding retains its canonical owner.
                store = self._runtime(origin).store
                if (
                    store.get_receipt(m.RecordingKey(origin, binding.request_id))
                    is not None
                    or store.find_context_by_request(origin, binding.request_id)
                    is not None
                ):
                    owner = origin
                else:
                    owner = new_owner()
            owners = {origin, owner}
            if include_effects:
                owners.update(self.registered_repository_ids())
            return self._attached_paths(tuple(sorted(owners)))

        with state.transaction(paths) as transaction:
            assert owner is not None
            retained = transaction.reserve_request(binding, owner, kind)
            yield transaction, owner, retained

    @_contextlib.contextmanager
    def repository_transaction(
        self, repository_id: str
    ) -> _typing.Iterator[LifecycleStorePort]:
        """Bind admission and its repository membership under installation ownership."""
        with self._require_state().transaction(
            self._attached_paths((repository_id,))
        ) as transaction:
            yield transaction.repository_store(repository_id)

    @_contextlib.contextmanager
    def semantic_transaction(
        self,
    ) -> _typing.Iterator[
        tuple[FunctionalPyramidStateTransaction, DependencyEffectService]
    ]:
        """Reserve the installation and all registered owners for exact effects."""
        with self._require_state().transaction(
            self._attached_paths(self.registered_repository_ids())
        ) as transaction:
            yield transaction, self.transaction_effects(transaction)

    def transaction_effects(
        self,
        transaction: FunctionalPyramidStateTransaction,
    ) -> DependencyEffectService:
        def issue(
            repository_id: str,
            context_id: str,
            binding: ContextBinding,
            source_observation_ids: tuple[str, ...],
            discovery_observation_ids: tuple[str, ...],
        ) -> m.InvestigationContextRef:
            context = build_context(
                retention=transaction.repository_store(repository_id).retention,
                binding=binding,
                repository_id=repository_id,
                request_id=m.RequestId(f"effects:{context_id}"),
                clock=self._clock,
                new_context_id=lambda: context_id,
            )
            transaction.write_reestablishment_context(
                context,
                source_observation_ids=source_observation_ids,
                discovery_observation_ids=discovery_observation_ids,
            )
            return m.InvestigationContextRef(
                repository_id=repository_id,
                context_id=context.context_id,
            )

        return DependencyEffectService(
            repository_runtime=self._runtime,
            registered_repository_ids=lambda: tuple(sorted(self._registered())),
            support_for_repository=lambda repo: self.support_for_repository(
                repo, store_for_repository=transaction.repository_store
            ),
            store_for_repository=transaction.repository_store,
            functional_route_impacts=self.changed_route_identities,
            clock=self._clock,
            new_context_id=self._new_context_id,
            context_issuer=issue,
        )

    def _project_receipt(
        self,
        transaction: FunctionalPyramidStateTransaction,
        receipt: m.FunctionalPyramidReceipt,
        *,
        retained_contexts: tuple[m.InvestigationContextRef, ...] = (),
    ) -> m.FunctionalPyramidRecorded | m.AcceptedDetailUnavailable:
        if isinstance(
            receipt.dependency_effects, m.HistoricalAcceptanceDetailUnavailable
        ):
            return accepted_detail_unavailable(receipt)
        if not receipt.dependency_effects.effects:
            return self._recorded(receipt, (), ())
        surfaces, contexts = self.transaction_effects(transaction).retained_effects(
            receipt.dependency_effects,
            retained_contexts=retained_contexts,
            required_governance=frozenset(
                effect.surface.repository_id
                for effect in receipt.dependency_effects.effects
                if transaction.active_pyramid_id(effect.surface.repository_id)
                is not None
            ),
        )
        return self._recorded(receipt, surfaces, contexts)

    def _proposed_changed_route_identities(
        self,
        *,
        pyramid_id: m.FunctionalPyramidId,
        proposed_version: m.FunctionalPyramidVersion,
        old_members: tuple[m.FunctionalPyramidMemberView, ...],
        new_members: tuple[m.FunctionalPyramidMemberView, ...],
        declarations: tuple[_DeclarationEntry, ...],
    ) -> tuple[m.FunctionalRouteIdentity, ...]:
        retained = {member.repository_id for member in old_members} & {
            member.repository_id for member in new_members
        }
        changed: set[m.FunctionalRouteIdentity] = set()
        for surface, dependency in self._indexed_route_dependencies(
            pyramid_id, retained
        ):
            resolution = self.resolve(
                pyramid_id=pyramid_id,
                version=proposed_version,
                proposed=declarations,
                members=new_members,
                surface=surface,
                semantic_scope=dependency.semantic_scope,
            )
            if (
                resolution.view.status is not m.FunctionalPyramidRouteStatus.RESOLVED
                or resolution.identity != dependency.route_identity
            ):
                changed.add(dependency.route_identity)
        return tuple(sorted(changed, key=lambda item: item.value))

    def _change_effects(
        self,
        transaction: FunctionalPyramidStateTransaction,
        action: m.FunctionalPyramidAction,
        pyramid_id: m.FunctionalPyramidId,
        old_members: tuple[m.FunctionalPyramidMemberView, ...],
        new_members: tuple[m.FunctionalPyramidMemberView, ...],
        *,
        declarations: tuple[_DeclarationEntry, ...] = (),
        changed_authority_refs: tuple[m.EvidenceRef, ...] = (),
    ) -> tuple[
        tuple[m.ChangedSurface, ...],
        tuple[m.InvestigationContextRef, ...],
        m.AcceptedDependencyEffects,
    ]:
        old = {member.repository_id for member in old_members}
        new = {member.repository_id for member in new_members}
        route_ids: tuple[m.FunctionalRouteIdentity, ...] = ()
        if action is m.FunctionalPyramidAction.REVISE:
            current = transaction.pyramid_version(pyramid_id)
            if current is None:
                raise RecordingValidationError(
                    "Functional Pyramid version is unavailable"
                )
            route_ids = self._proposed_changed_route_identities(
                pyramid_id=pyramid_id,
                proposed_version=m.FunctionalPyramidVersion(current.value + 1),
                old_members=old_members,
                new_members=new_members,
                declarations=declarations,
            )
        return self.transaction_effects(transaction).functional_pyramid_change(
            changed_route_identities=route_ids,
            changed_authority_refs=changed_authority_refs,
            newly_active_repositories=tuple(sorted(new - old)),
            deliberately_inactive_repositories=tuple(sorted(old - new)),
        )

    @staticmethod
    def _participation_effects(
        *,
        action: m.FunctionalPyramidAction,
        old_members: tuple[m.FunctionalPyramidMemberView, ...],
        new_members: tuple[m.FunctionalPyramidMemberView, ...],
    ) -> tuple[m.FunctionalPyramidParticipationEffect, ...]:
        old = {item.repository_id for item in old_members}
        new = {item.repository_id for item in new_members}
        effects: list[m.FunctionalPyramidParticipationEffect] = []
        if action is m.FunctionalPyramidAction.ACTIVATE:
            changed = sorted(new)
            target = m.FunctionalPyramidParticipationState.ACTIVE
            return tuple(
                m.FunctionalPyramidParticipationEffect(repository_id=item, state=target)
                for item in changed
            )
        if action is m.FunctionalPyramidAction.REVISE:
            for repository_id in sorted(new - old):
                effects.append(
                    m.FunctionalPyramidParticipationEffect(
                        repository_id=repository_id,
                        state=m.FunctionalPyramidParticipationState.ACTIVE,
                    )
                )
            for repository_id in sorted(old - new):
                effects.append(
                    m.FunctionalPyramidParticipationEffect(
                        repository_id=repository_id,
                        state=m.FunctionalPyramidParticipationState.UNCONFIGURED,
                    )
                )
        return tuple(effects)

    @staticmethod
    def _recorded(
        receipt: m.FunctionalPyramidReceipt,
        dependent_effects: tuple[m.ChangedSurface, ...],
        contexts: tuple[m.InvestigationContextRef, ...],
    ) -> m.FunctionalPyramidRecorded:
        return m.FunctionalPyramidRecorded(
            receipt_selector=m.FunctionalPyramidReceiptSelector(receipt.request_id),
            committed_at=receipt.committed_at,
            action=receipt.action,
            pyramid_id=receipt.pyramid_id,
            version=receipt.version,
            participation_effects=receipt.participation_effects,
            dependent_effects=dependent_effects,
            reestablishment_contexts=contexts,
        )

    def discover_bootstrap(
        self, repository_id: str
    ) -> tuple[m.EvidenceRef, m.FunctionalPyramidBootstrap] | None:
        """Read only the conventional optional bootstrap."""
        return self._declarations.read_bootstrap(repository_id)

    def _load_requests(
        self,
        repository_id: str,
        requests: tuple[m.EvidenceRequest, ...],
        *,
        candidate: bool,
    ) -> tuple[
        tuple[m.EvidenceRef, ...],
        tuple[_DeclarationEntry, ...],
        bool,
        tuple[m.FunctionalPyramidValidationIssue, ...],
        tuple[m.FunctionalPyramidFinding, ...],
    ]:
        refs: list[m.EvidenceRef] = []
        declarations: list[_DeclarationEntry] = []
        validation: list[m.FunctionalPyramidValidationIssue] = []
        graph: list[m.FunctionalPyramidFinding] = []
        available = True

        for request in requests:
            checkpoint()
            if request.ranges:
                if candidate:
                    validation.append(
                        _validation_finding(
                            m.FunctionalPyramidValidationReason.INVALID_DECLARATION_SOURCE,
                            repository_id,
                            "Functional Pyramid declaration source is ranged",
                            "select the complete declaration document",
                            declaration_locator=request.locator,
                        )
                    )
                else:
                    graph.append(
                        _graph_finding(
                            m.FunctionalPyramidFindingReason.INVALID_DECLARATION,
                            repository_id,
                            "ACTIVE Functional Pyramid declaration source is ranged",
                            "replace the active member intent with whole-document declaration sources",
                            declaration_locator=request.locator,
                        )
                    )
                continue

            try:
                result = self._declarations.read_declaration(repository_id, request)
            except FunctionalPyramidRepositoryUnavailable:
                available = False
                graph.append(
                    _graph_finding(
                        m.FunctionalPyramidFindingReason.REPOSITORY_UNAVAILABLE,
                        repository_id,
                        "Functional Pyramid member repository is unavailable",
                        "restore the registered member repository",
                        declaration_locator=request.locator,
                    )
                )
                break
            except FunctionalPyramidDeclarationInvalid as exc:
                if candidate:
                    validation.append(
                        _validation_finding(
                            m.FunctionalPyramidValidationReason.INVALID_DECLARATION_SOURCE,
                            repository_id,
                            "Functional Pyramid declaration violates the Version-4 contract",
                            "replace the named source with a valid Version-4 declaration",
                            declaration_locator=request.locator,
                        )
                    )
                else:
                    detail = (
                        "ACTIVE Functional Pyramid declaration uses unsupported "
                        f"Version {exc.unsupported_version}"
                        if exc.unsupported_version in (1, 2, 3)
                        else "ACTIVE Functional Pyramid declaration cannot be decoded"
                    )
                    graph.append(
                        _graph_finding(
                            m.FunctionalPyramidFindingReason.INVALID_DECLARATION,
                            repository_id,
                            detail,
                            "revise the ACTIVE instance with valid Version-4 declarations",
                            declaration_locator=request.locator,
                        )
                    )
                continue

            if isinstance(result, m.EvidenceSourceFailure):
                if candidate:
                    reason = (
                        m.FunctionalPyramidValidationReason.MISSING_DECLARATION_SOURCE
                        if result.kind is m.EvidenceSourceFailureKind.MISSING
                        else m.FunctionalPyramidValidationReason.INVALID_DECLARATION_SOURCE
                    )
                    validation.append(
                        _validation_finding(
                            reason,
                            repository_id,
                            "Functional Pyramid declaration source cannot be loaded",
                            "restore or correct the named declaration document",
                            declaration_locator=request.locator,
                        )
                    )
                else:
                    graph.append(
                        _graph_finding(
                            m.FunctionalPyramidFindingReason.INVALID_DECLARATION,
                            repository_id,
                            "required ACTIVE Functional Pyramid declaration source cannot be loaded",
                            "restore the named declaration source or revise the ACTIVE instance",
                            declaration_locator=request.locator,
                        )
                    )
                continue

            evidence_ref, declaration, decode_findings = result
            refs.append(evidence_ref)
            declarations.append((repository_id, declaration))
            graph.extend(decode_findings)

        return (
            tuple(refs),
            tuple(declarations),
            available,
            tuple(validation),
            tuple(graph),
        )

    def load_candidate_members(
        self, intents: tuple[m.FunctionalPyramidMemberIntent, ...]
    ) -> tuple[
        tuple[m.FunctionalPyramidMemberView, ...],
        tuple[_DeclarationEntry, ...],
        frozenset[str],
        tuple[m.FunctionalPyramidValidationIssue, ...],
        tuple[m.FunctionalPyramidFinding, ...],
    ]:
        """Resolve candidate source requests without changing participation."""
        members: list[m.FunctionalPyramidMemberView] = []
        declarations: list[_DeclarationEntry] = []
        available: set[str] = set()
        validation: list[m.FunctionalPyramidValidationIssue] = []
        graph: list[m.FunctionalPyramidFinding] = []

        for intent in intents:
            refs, loaded, is_available, source_validation, source_graph = (
                self._load_requests(
                    intent.repository_id,
                    intent.declaration_sources,
                    candidate=True,
                )
            )
            if is_available:
                available.add(intent.repository_id)
            validation.extend(source_validation)
            graph.extend(source_graph)
            declarations.extend(loaded)
            if refs:
                members.append(
                    m.FunctionalPyramidMemberView(
                        repository_id=intent.repository_id,
                        declaration_refs=refs,
                    )
                )

        return (
            tuple(members),
            tuple(declarations),
            frozenset(available),
            tuple(validation),
            tuple(graph),
        )

    def _load_active_context(
        self, members: tuple[m.FunctionalPyramidMemberView, ...]
    ) -> _ActiveContext:
        """Load declarations and authority once for one ask."""
        with self._declaration_pass({}):
            current_members, declarations, available, source_findings = (
                self._load_active_members(members)
            )
        authorities, authority_findings = self._authority_bindings(
            current_members, all_document_placements(declarations), available
        )
        return _ActiveContext(
            current_members=current_members,
            declarations=declarations,
            available=available,
            authority_bindings=authorities,
            findings=source_findings + authority_findings,
        )

    def _load_active_members(
        self, members: tuple[m.FunctionalPyramidMemberView, ...]
    ) -> tuple[
        tuple[m.FunctionalPyramidMemberView, ...],
        tuple[_DeclarationEntry, ...],
        frozenset[str],
        tuple[m.FunctionalPyramidFinding, ...],
    ]:
        current_members: list[m.FunctionalPyramidMemberView] = []
        declarations: list[_DeclarationEntry] = []
        available: set[str] = set()
        graph: list[m.FunctionalPyramidFinding] = []

        for member in members:
            requests = tuple(
                m.EvidenceRequest(ref.locator) for ref in member.declaration_refs
            )
            refs, loaded, is_available, _, source_graph = self._load_requests(
                member.repository_id,
                requests,
                candidate=False,
            )
            if is_available:
                available.add(member.repository_id)
            if refs != member.declaration_refs:
                observed = {ref.locator: ref for ref in refs}
                for accepted in member.declaration_refs:
                    if (
                        accepted.locator in observed
                        and observed[accepted.locator] != accepted
                    ):
                        graph.append(
                            _graph_finding(
                                m.FunctionalPyramidFindingReason.INVALID_DECLARATION,
                                member.repository_id,
                                "working declaration differs from accepted source",
                                "restore or revise the declaration",
                                declaration_locator=accepted.locator,
                            )
                        )
            graph.extend(source_graph)
            declarations.extend(loaded)
            current_members.append(
                m.FunctionalPyramidMemberView(
                    repository_id=member.repository_id,
                    declaration_refs=refs or member.declaration_refs,
                )
            )

        return (
            tuple(current_members),
            tuple(declarations),
            frozenset(available),
            tuple(graph),
        )

    def _authority_bindings(
        self,
        members: tuple[m.FunctionalPyramidMemberView, ...],
        placements: _typing.Collection[m.FunctionalDocumentPlacement],
        available: frozenset[str],
    ) -> tuple[_AuthorityMap, tuple[m.FunctionalPyramidFinding, ...]]:
        def load_bindings(repository_id: str) -> tuple[m.AuthorityBinding, ...]:
            store = self._runtime(repository_id).store
            try:
                return store.load_authority_bindings(repository_id)
            except store.operational_errors as exc:
                raise FunctionalPyramidRepositoryUnavailable(repository_id) from exc

        return resolve_document_authorities(
            members,
            placements,
            available,
            is_available=lambda repository_id, locator: self._runtime(
                repository_id
            ).evidence.is_available(repository_id, locator),
            load_bindings=load_bindings,
        )

    def resolve(
        self,
        *,
        pyramid_id: m.FunctionalPyramidId,
        version: m.FunctionalPyramidVersion,
        members: tuple[m.FunctionalPyramidMemberView, ...],
        surface: m.SurfaceKey,
        semantic_scope: m.EvidenceScope,
        proposed: tuple[_DeclarationEntry, ...] | None = None,
    ) -> m.FunctionalPyramidResolution:
        """Resolve accepted facts or an explicitly supplied revision candidate."""
        resolution, _, _ = self._resolve_route(
            pyramid_id=pyramid_id,
            version=version,
            members=members,
            target=(surface, semantic_scope),
            proposed=proposed,
            roots=self._root_coordinates(members),
            exact_files=frozenset(
                path
                for path in semantic_scope.paths
                if surface.kind.is_declared
                and self._runtime(surface.repository_id).evidence.is_available(
                    surface.repository_id, path
                )
            ),
        )
        return resolution

    def _resolve_route(
        self,
        *,
        pyramid_id: m.FunctionalPyramidId,
        version: m.FunctionalPyramidVersion,
        members: tuple[m.FunctionalPyramidMemberView, ...],
        target: (
            m.FunctionalPyramidDirectorySelector | tuple[m.SurfaceKey, m.EvidenceScope]
        ),
        roots: dict[str, str],
        exact_files: frozenset[str] = frozenset(),
        proposed: tuple[_DeclarationEntry, ...] | None = None,
    ) -> tuple[
        m.FunctionalPyramidResolution,
        tuple[m.FunctionalPyramidMemberView, ...],
        _AuthorityMap,
    ]:
        checkpoint()
        observation = (
            self._observation
            if proposed is None and isinstance(target, tuple)
            else None
        )
        previous = self._verified
        self.discard_structure()
        available = frozenset(
            member.repository_id
            for member in members
            if self._declarations.directory_exists(member.repository_id, ".")
        )
        if (
            previous is None
            or previous.pyramid_id != pyramid_id
            or previous.version != version
            or previous.members != members
            or previous.roots != roots
            or previous.available != available
            or (proposed is not None and previous.declarations != proposed)
        ):
            if self._observation is not None:
                self._observation.clear_structure()
            declarations = (
                proposed
                if proposed is not None
                else self._require_state().pyramid_declarations(pyramid_id, version)
            )
            structure = _fp.functional_pyramid_structure(
                members, declarations, available, roots
            )
            previous = _VerifiedStructure(
                pyramid_id, version, members, roots, available, declarations, structure
            )
        route = _fp.select_functional_pyramid_route(
            structure=previous.structure,
            target=target,
            selection_cache=observation.selections if observation else None,
            declarations=previous.declarations,
            roots=roots,
            exact_files=exact_files,
        )
        bindings = observation.bindings if observation else None
        if bindings is not None and route.selected in bindings:
            authorities, issues = bindings[route.selected]
        else:
            authorities, issues = self._authority_bindings(
                members, route.selected, available
            )
            if bindings is not None:
                bindings[route.selected] = authorities, issues
        # FD-73 identifies coverage by qualified point/subtree extents.
        # The view and provenance still carry the exact requested evidence scope.
        key = route.repository_id, tuple(
            (directory, subtree) for directory, subtree, _ in route.seeds
        )
        if observation is not None and key in observation.routes:
            resolution = observation.routes[key]
            if resolution.view.semantic_scope != route.selection:
                assert isinstance(route.selection, m.EvidenceScope)
                resolution = _dataclasses.replace(
                    resolution,
                    view=_dataclasses.replace(
                        resolution.view, semantic_scope=route.selection
                    ),
                    provenance=route.provenance,
                )
        else:
            resolution = _fp.resolve_selected_route(
                route,
                pyramid_id=pyramid_id,
                version=version,
                authority_bindings=authorities,
                authority_findings=issues,
            )
            if observation is not None:
                observation.routes[key] = resolution
        if not previous.structure.findings and len(available) == len(members):
            self._verified = previous
        return resolution, members, authorities

    def health(
        self, members: tuple[m.FunctionalPyramidMemberView, ...]
    ) -> tuple[m.FunctionalPyramidHealth, tuple[m.FunctionalPyramidFinding, ...]]:
        """Evaluate live structural health from current declarations."""
        return _active_health(
            self._load_active_context(members), self._root_coordinates(members)
        )
