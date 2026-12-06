"""Lifecycle service: server-issued contexts and reference-only recording.

The service is the single composition boundary between the canonical wire
projection and the lifecycle store. It issues repository-bound contexts,
resolves admitted references, validates admission preconditions, and
delegates the atomic acceptance decision to the store.

It owns no SQL, no semantic transition rule, and no duplicated carrier: the
wire types are decoded by ``span.core.schema.record_wire`` and the store
persists canonical model carriers.
"""

from __future__ import annotations

import dataclasses as _dataclasses
import datetime as _datetime
import typing as _typing

from span.core import containment
from span.core import model as m
from span.core import support_rules
from span.core.identity import (
    discovery_observation_identity,
    recording_key,
    understanding_identity,
)
from span.core.recording import (
    RecordingConflict,
    RecordingValidationError,
    receipt_decision,
    accepted_detail_unavailable,
)
from span.core.rejection import Rejection, RejectionCauseKind, SurfaceConflict
from span.core.schema import record_wire as _rw
from span.ports.functional_pyramid import FunctionalPyramidStateTransaction
from span.ports.lifecycle import LifecycleAuthorityResolver, LifecycleStorePort
from span.service.bounds import (
    DEFAULT_SERVICE_BOUNDS_POLICY,
    require_acceptance_capacity,
)
from span.service.contexts import context_binding, issue_context
from span.service.continuation import deliver_committed
from span.service.evidence import EvidenceService
from span.service.support import SupportService
from span.service.ids import server_context_id
from span.service.effects import DependencyEffectService

__all__ = ["LifecycleService"]

_FunctionalPyramidRouteResult = (
    m.FunctionalPyramidParticipation
    | m.FunctionalPyramidUnavailable
    | m.FunctionalPyramidResolution
)
_FunctionalPyramidRouteLookup = _typing.Callable[
    [str, m.SurfaceKey, m.EvidenceScope],
    _FunctionalPyramidRouteResult,
]


def _recording_identity(value: _rw.IdentityWire) -> m.RecordingIdentity:
    if value.context_id is None:
        raise RecordingValidationError(
            "recording requires an evidence context; supply context_id or "
            "locator/range source support"
        )
    return m.RecordingIdentity(
        repository_id=value.repository_id,
        request_id=m.RequestId(value.request_id),
        context_id=m.InvestigationContextId(value.context_id),
    )


def _cited_locators(value: object) -> tuple[str, ...]:
    """Every source locator a wire cites, in deterministic order."""
    found: list[str] = []
    if isinstance(value, _rw.SourceSupportWire):
        found.append(value.locator)
    elif _dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in _dataclasses.fields(value):
            found.extend(_cited_locators(getattr(value, field.name)))
    elif isinstance(value, (tuple, list)):
        for item in value:
            found.extend(_cited_locators(item))
    return tuple(sorted(set(found)))


def _record_wire_locators(value: object) -> tuple[str, ...]:
    """Every source locator cited by a record request's actions."""
    return _cited_locators(value)


def _direct_source_requests(value: object) -> tuple[m.EvidenceRequest, ...]:
    """Exact direct source selections that admission will consume."""
    found: list[m.EvidenceRequest] = []
    if isinstance(value, _rw.SourceSupportWire):
        found.append(
            m.EvidenceRequest(
                value.locator,
                tuple(
                    m.SourceRange(item.start_line, item.end_line)
                    for item in value.ranges
                ),
            )
        )
    elif _dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in _dataclasses.fields(value):
            found.extend(_direct_source_requests(getattr(value, field.name)))
    elif isinstance(value, (tuple, list)):
        for item in value:
            found.extend(_direct_source_requests(item))
    return tuple(found)


def _direct_discovery_scopes(value: object) -> tuple[m.EvidenceScope, ...]:
    """Exact direct discovery scopes that admission will consume."""
    found: list[m.EvidenceScope] = []
    if isinstance(value, _rw.DiscoveryBoundarySupportWire):
        found.append(m.EvidenceScope(paths=value.scope.paths))
    elif _dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in _dataclasses.fields(value):
            found.extend(_direct_discovery_scopes(getattr(value, field.name)))
    elif isinstance(value, (tuple, list)):
        for item in value:
            found.extend(_direct_discovery_scopes(item))
    return tuple(found)


def _record_context_selection(
    wire: _rw.RecordRequestWire,
) -> tuple[tuple[m.EvidenceRequest, ...], tuple[m.EvidenceScope, ...]]:
    sources = list(_direct_source_requests(wire.support))
    discovery = list(_direct_discovery_scopes(wire.support))
    if wire.locator is not None:
        sources.append(m.EvidenceRequest(wire.locator))
    if wire.actions is not None:
        actions: tuple[_rw.RecordActionWire, ...] = (
            *wire.actions.add,
            *wire.actions.confirm,
            *wire.actions.correct,
            *wire.actions.replace,
            *wire.actions.withdraw,
        )
        for action in actions:
            if action.locator is not None:
                sources.append(m.EvidenceRequest(action.locator))
            sources.extend(_direct_source_requests(action.support))
            discovery.extend(_direct_discovery_scopes(action.support))
    if wire.run is not None:
        sources.extend(
            m.EvidenceRequest(
                item.locator,
                tuple(
                    m.SourceRange(value.start_line, value.end_line)
                    for value in item.ranges
                ),
            )
            for item in wire.run.evidence
        )
    return tuple(sources), tuple(discovery)


class LifecycleService:
    """One repository-independent lifecycle service over one store."""

    def __init__(
        self,
        *,
        store: LifecycleStorePort,
        authority: LifecycleAuthorityResolver,
        support: SupportService,
        evidence: EvidenceService,
        clock: _typing.Callable[[], _datetime.datetime] | None = None,
        new_context_id: _typing.Callable[[], str] | None = None,
        functional_pyramid_route: _FunctionalPyramidRouteLookup | None = None,
        effects: DependencyEffectService | None = None,
        semantic_transaction: (
            _typing.Callable[
                [],
                _typing.ContextManager[
                    tuple[FunctionalPyramidStateTransaction, DependencyEffectService]
                ],
            ]
            | None
        ) = None,
        policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
        request_binding: m.RequestBinding | None = None,
    ) -> None:
        self._request_binding = request_binding
        self._store = store
        self._authority = authority
        self._support = support
        self._evidence = evidence
        self._clock = clock or (lambda: _datetime.datetime.now(_datetime.timezone.utc))
        self._new_context_id = new_context_id or server_context_id
        self._functional_pyramid_route = functional_pyramid_route
        self._effects = effects
        self._semantic_transaction = semantic_transaction
        self._policy = policy

    # -- context issuance --------------------------------------------------

    def start_context(self, request: m.StartContextRequest) -> m.InvestigationContext:
        """Issue or recover the one context bound to this request identity."""
        self._store.require_repository(request.repository_id)
        return issue_context(
            self._store,
            binding=context_binding(
                scope=request.scope,
                origin=(
                    m.ContextOrigin.QUESTION
                    if request.question is not None
                    else m.ContextOrigin.EVIDENCE_ONLY
                ),
                question=request.question,
            ),
            repository_id=request.repository_id,
            request_id=request.request_id,
            clock=self._clock,
            new_context_id=self._new_context_id,
        )

    # -- recording ---------------------------------------------------------

    def record(self, wire: _rw.RecordRequestWire) -> m.RecordResult:
        """Accept at the canonical writer, then qualify the accepted receipt."""
        accepted = self.accept_record(wire)
        if isinstance(accepted, m.Unavailable):
            return accepted
        return deliver_committed(
            accepted.selector,
            accepted.committed_at,
            lambda: self.replay(accepted),
            operational_errors=self._store.operational_errors,
        )

    def accept_record(
        self, wire: _rw.RecordRequestWire
    ) -> m.RecordReceipt | m.Unavailable:
        """Return immutable acceptance, without evaluating delivery detail."""
        self._store.require_repository(wire.bound_repository_id)
        if wire.kind is m.RecordKind.SURFACE:
            return self._declare_surface(wire)
        if wire.kind is m.RecordKind.VERIFICATION:
            return self._store_verification(wire)
        return self._record_understanding_request(wire)

    def _record_digest(self, wire: _rw.RecordRequestWire) -> m.ContentDigest:
        binding = self._request_binding
        if binding is None:
            return _rw.wire_content_digest(wire)
        if binding.request_id.value != wire.request_id:
            raise ValueError("record differs from its reserved request")
        return binding.content_digest

    def replay(
        self,
        receipt: m.RecordReceipt,
        *,
        retained_contexts: tuple[m.InvestigationContextRef, ...] = (),
    ) -> m.RecordResult:
        """Render the retained acceptance, without re-resolving submitted paths."""
        effect = receipt.accepted_effect
        if isinstance(effect, m.AcceptedSurfaceEffect):
            return self._qualify_surface(receipt)
        if isinstance(effect, m.AcceptedVerificationEffect):
            return self.qualify_verification(receipt)
        return self.qualify_understanding(receipt, retained_contexts=retained_contexts)

    def _declare_surface(self, wire: _rw.RecordRequestWire) -> m.RecordReceipt:
        digest = self._record_digest(wire)
        receipt = self._replay_or_require_capacity(
            wire.bound_repository_id, wire.request_id, digest
        )
        if receipt is None:
            surface = _rw.surface_declaration(wire)
            if surface.key.kind.is_declared:
                self._require_valid_parent(surface)
            action = _typing.cast(m.SurfaceAction, wire.action)
            if action is m.SurfaceAction.UPDATE:
                if not surface.key.kind.is_declared:
                    raise RecordingValidationError(
                        "only a service or domain surface has a mutable boundary"
                    )
                if self._store.find_surface(surface.key) is None:
                    raise RecordingValidationError(
                        f"unknown surface: {surface.key.locator}",
                        public_identity=surface.key.locator,
                        public_cause=(
                            f"the exact surface {surface.key.locator!r} does not exist"
                        ),
                    )
            try:
                receipt = self._store.record_surface(
                    m.RecordingKey(
                        wire.bound_repository_id, m.RequestId(wire.request_id)
                    ),
                    surface,
                    action,
                    digest,
                )
            except SurfaceConflict as exc:
                raise Rejection(
                    exc.cause,
                    cause_kind=RejectionCauseKind.SURFACE_CONFLICT,
                    current_boundary_version=exc.current_boundary_version,
                ) from exc
        return receipt

    @staticmethod
    def _qualify_surface(
        receipt: m.RecordReceipt,
    ) -> m.SurfaceDeclared | m.AcceptedDetailUnavailable:
        effect = receipt.accepted_effect
        if not isinstance(effect, m.AcceptedSurfaceEffect):
            return accepted_detail_unavailable(receipt)
        return m.SurfaceDeclared(
            receipt_selector=receipt.selector,
            committed_at=receipt.committed_at,
            action=effect.action,
            surface=effect.surface,
            boundary_version=effect.boundary_version,
        )

    def _flat_conclusion(
        self,
        wire: _rw.RecordRequestWire,
        scope: m.EvidenceScope,
    ) -> m.ProposedConclusion:
        """Build the one conclusion from the flat create fields.

        The conclusion scope is the effective create scope already established
        by the request or its bound context. A declared surface name is an
        owner identity, never an evidence path.
        """
        if wire.conclusion is None:
            raise ValueError("a flat conclusion requires conclusion text")
        resolver = self._resolver(wire.identity)
        locator = wire.locator or (scope.paths[0] if scope.paths else "")
        default: m.SourceSupport | None = None
        if not wire.support:
            if wire.observation_id is not None:
                observation = self._store.find_source_observation(wire.observation_id)
                if observation is None:
                    raise RecordingValidationError(
                        f"unknown source observation: {wire.observation_id!r}",
                        public_identity=wire.observation_id,
                        public_cause=(
                            "the exact source observation "
                            f"{wire.observation_id!r} does not exist"
                        ),
                    )
                if observation.repository_id != wire.identity.repository_id:
                    raise RecordingValidationError(
                        "the observation belongs to another repository",
                        public_identity=wire.observation_id,
                        public_cause="observation_id belongs to another repository",
                        required_action="use an observation admitted for the selected repository",
                    )
                locator = observation.evidence.locator
                default = m.SourceSupport(
                    observation_id=m.SourceObservationId(wire.observation_id)
                )
            elif wire.locator is not None:
                default = m.SourceSupport(
                    observation_id=resolver.source(wire.locator, ())
                )
        return _rw.flat_conclusion(
            wire,
            resolver,
            locator=locator,
            default_support=default,
            scope=scope,
        )

    def _create_scope(
        self,
        wire: _rw.RecordRequestWire,
        context: m.InvestigationContext | None,
    ) -> m.EvidenceScope:
        """Resolve the complete semantic scope, independently of support."""
        if context is not None and context.origin is m.ContextOrigin.QUESTION:
            if wire.question or wire.scope_paths:
                raise Rejection(
                    "a question context binds the create target; omit question and scope_paths",
                    cause_kind=RejectionCauseKind.CONTEXT_TARGET_CONFLICT,
                )
            return context.scope
        if not wire.question:
            raise Rejection(
                "an evidence-only context cannot bind the semantic question",
                public_cause="question is required for an evidence-only create",
                required_action="supply question and semantic scope, then retry",
            )
        if wire.scope_paths:
            return m.EvidenceScope(paths=wire.scope_paths)
        if wire.locator is not None:
            return m.EvidenceScope(paths=(wire.locator,))
        if wire.surface is not None and wire.surface.kind is m.SurfaceKind.FILE:
            return m.EvidenceScope(paths=(wire.surface.locator,))
        raise Rejection(
            "a create requires an explicit semantic scope",
            public_cause="missing semantic scope: scope_paths, locator or FILE surface",
            required_action="supply scope_paths, locator or a FILE surface, then retry",
        )

    def _resolve_create_surface(
        self,
        wire: _rw.RecordRequestWire,
        scope: m.EvidenceScope,
    ) -> m.SurfaceKey:
        """Resolve one owner and validate its agreement with semantic scope."""
        repository_id = wire.bound_repository_id
        if wire.surface is not None:
            surface = m.SurfaceKey(
                repository_id, wire.surface.kind, wire.surface.locator
            )
            self._require_surface_in_scope(surface, scope)
            return surface
        paths = set(scope.paths) | {ref.locator for ref in scope.evidence_refs}
        if len(paths) == 1:
            return containment.path_surface(repository_id, next(iter(paths)))
        if not paths:
            raise Rejection(
                "semantic scope does not identify one owner",
                cause_kind=RejectionCauseKind.SURFACE_REQUIRED,
            )
        raise Rejection(
            "semantic scope names multiple candidate surfaces: "
            + ", ".join(sorted(paths)),
            cause_kind=RejectionCauseKind.SURFACE_AMBIGUOUS,
        )

    def _require_surface_in_scope(
        self, surface: m.SurfaceKey, scope: m.EvidenceScope
    ) -> None:
        if not scope.paths and not scope.evidence_refs:
            raise Rejection(
                f"{surface.kind.value} surface {surface.locator!r} cannot own repository-wide semantic scope",
                cause_kind=RejectionCauseKind.SURFACE_MISMATCH,
            )
        owner = (
            self._store.find_surface(surface)
            if surface.kind.is_declared
            else m.Surface(key=surface)
        )
        if owner is None:
            raise RecordingValidationError(
                "an understanding create against a declared surface requires that surface to exist",
                public_identity=f"{surface.repository_id}/{surface.locator}",
                public_cause="surface locator does not identify a declared surface",
                required_action="select an existing declared surface or declare it before recording",
            )
        members = containment.scope_surfaces(surface.repository_id, scope)
        for member in members:
            if not containment.surface_contains(owner, member):
                raise Rejection(
                    f"semantic member {member.locator!r} lies outside {surface.kind.value} surface {surface.locator!r}",
                    cause_kind=RejectionCauseKind.SURFACE_MISMATCH,
                    public_identity=f"{member.repository_id}/{member.locator}",
                    public_cause=f"scope member lies outside surface {surface.locator!r}",
                )

    def _require_valid_parent(self, surface: m.Surface) -> None:
        """Reject an unknown, undeclared, or cyclic parent for create and update."""
        parent = surface.parent
        seen: set[m.SurfaceKey] = set()
        while parent is not None:
            if parent == surface.key or parent in seen:
                raise RecordingValidationError(
                    "a surface parent chain cannot contain a cycle"
                )
            seen.add(parent)
            parent_surface = self._store.find_surface(parent)
            if parent_surface is None:
                raise RecordingValidationError(
                    f"unknown parent surface: {parent.locator}",
                    public_identity=f"{parent.repository_id}/{parent.locator}",
                    public_cause="parent does not identify a declared surface",
                    required_action="select an existing declared parent or omit parent",
                )
            if not parent_surface.key.kind.is_declared:
                raise RecordingValidationError(
                    "a parent surface must be a declared service or domain"
                )
            parent = parent_surface.parent

    def _record_understanding_request(
        self, wire: _rw.RecordRequestWire
    ) -> m.RecordReceipt | m.Unavailable:
        digest = self._record_digest(wire)
        replay = self._replay_or_require_capacity(
            wire.identity.repository_id, wire.identity.request_id, digest
        )
        if replay is not None:
            return replay
        create = wire.conclusion is not None
        supplied_context = (
            self._store.get_context(wire.context_id)
            if wire.context_id is not None
            else None
        )
        scope = self._create_scope(wire, supplied_context) if create else None
        current_revisions: tuple[m.ConclusionRevision, ...] = ()
        expected_snapshot: m.UnderstandingVersion | None = None
        update_scope: m.EvidenceScope | None = None
        if not create:
            expected_snapshot, current_revisions = self._update_snapshot(wire)
            update_scope = expected_snapshot.scope
        wire = self._resolve_record_request(
            wire,
            semantic_scope=scope,
            update_scope=update_scope,
        )
        context = self._store.get_context(_typing.cast(str, wire.context_id))
        context_bound = context.origin is m.ContextOrigin.QUESTION
        derived = (
            self._resolve_create_surface(wire, scope) if scope is not None else None
        )
        derived_conclusions = (
            (self._flat_conclusion(wire, scope),) if scope is not None else None
        )
        command = _rw.record_command(
            wire,
            self._resolver(wire.identity),
            context_bound=context_bound,
            derived_surface=derived,
            derived_scope=scope,
            derived_conclusions=derived_conclusions,
            current_revisions=current_revisions,
        )
        if isinstance(command, m.CreateUnderstandingCommand):
            self._require_admitted_support(command)
            self._support.assert_current(command)
            governed = self._derive_normative_governance(command)
            if isinstance(governed, m.Unavailable):
                return governed
            return self._accept_understanding(
                governed,
                understanding_id=understanding_identity(governed.identity),
                content_digest=digest,
            )
        if isinstance(command, m.UpdateUnderstandingCommand):
            if expected_snapshot is None:
                raise RuntimeError("update command has no expected snapshot")
            self._require_curatable(command, expected_snapshot)
            self._require_admitted_support(command)
            self._support.assert_current(command)
            governed = self._derive_normative_governance(command)
            if isinstance(governed, m.Unavailable):
                return governed
            if not isinstance(governed, m.UpdateUnderstandingCommand):
                raise TypeError(
                    "update governance derivation returned a create command"
                )
            confirmed = {action.conclusion_id for action in governed.confirm}
            current = frozenset(
                ref
                for ref in expected_snapshot.conclusions
                if ref.conclusion_id in confirmed
                and self._support.evaluate_revision(ref).state is m.SupportState.CURRENT
            )
            return self._accept_understanding(
                governed, content_digest=digest, current_confirmations=current
            )
        raise RecordingValidationError("record did not produce a command")

    def _accept_understanding(
        self,
        command: m.CreateUnderstandingCommand | m.UpdateUnderstandingCommand,
        *,
        understanding_id: m.UnderstandingId | None = None,
        content_digest: m.ContentDigest,
        current_confirmations: frozenset[m.ConclusionRevisionRef] = frozenset(),
    ) -> m.RecordReceipt:
        """Accept one transition only after complete transaction-bound effects."""
        if self._semantic_transaction is None:
            return self._store.record_understanding(
                command,
                understanding_id=understanding_id,
                content_digest=content_digest,
                current_confirmations=current_confirmations,
            )
        with self._semantic_transaction() as (transaction, effects):
            store = transaction.repository_store(command.identity.repository_id)
            staged = store.stage_understanding(
                command,
                understanding_id=understanding_id,
                content_digest=content_digest,
                current_confirmations=current_confirmations,
            )
            try:
                roots = next(staged)
                if isinstance(roots, m.RecordReceipt):
                    return roots
                dependencies = effects.recording_effects(roots)
                accepted = staged.send(dependencies)
                assert isinstance(accepted, m.RecordReceipt)
                return accepted
            finally:
                staged.close()

    def _governance_support(
        self,
        *,
        repository_id: str,
        surface: m.SurfaceKey,
        semantic_scope: m.EvidenceScope,
    ) -> tuple[m.SupportDependency, ...] | m.Unavailable:
        """Derive the server-owned governance dependency set for one NORMATIVE scope."""
        if self._functional_pyramid_route is None:
            raise RuntimeError("Functional Pyramid route composition is not configured")
        current = self._functional_pyramid_route(repository_id, surface, semantic_scope)
        if isinstance(current, m.FunctionalPyramidParticipation):
            return ()
        if isinstance(current, m.FunctionalPyramidUnavailable):
            return m.Unavailable(
                operation="record",
                failure=current.failure,
                recovery=current.recovery,
            )
        resolution = current
        view = resolution.view
        derived: list[m.SupportDependency] = [
            m.FunctionalRouteSupport(
                repository_id=repository_id,
                pyramid_id=view.pyramid_id,
                semantic_scope=semantic_scope,
                route_identity=resolution.identity,
            )
        ]
        for route in resolution.routes:
            dependency = m.AuthoritySupportDependency(authority=route.authority)
            if dependency not in derived:
                derived.append(dependency)
        return tuple(derived)

    def _governed_content(
        self,
        content: m.ConclusionContentDraft,
        *,
        repository_id: str,
        surface: m.SurfaceKey,
    ) -> m.ConclusionContentDraft | m.Unavailable:
        if content.assertion_nature is not m.AssertionNature.NORMATIVE:
            return content
        derived = self._governance_support(
            repository_id=repository_id,
            surface=surface,
            semantic_scope=content.scope,
        )
        if isinstance(derived, m.Unavailable):
            return derived
        support = list(content.support)
        for dependency in derived:
            if dependency not in support:
                support.append(dependency)
        return _dataclasses.replace(content, support=tuple(support))

    def _derive_normative_governance(
        self,
        command: m.CreateUnderstandingCommand | m.UpdateUnderstandingCommand,
    ) -> m.CreateUnderstandingCommand | m.UpdateUnderstandingCommand | m.Unavailable:
        """Add required governance without changing caller-owned semantic content."""
        if isinstance(command, m.CreateUnderstandingCommand):
            conclusions: list[m.ProposedConclusion] = []
            for conclusion in command.conclusions:
                governed = self._governed_content(
                    conclusion,
                    repository_id=command.identity.repository_id,
                    surface=command.surface,
                )
                if isinstance(governed, m.Unavailable):
                    return governed
                conclusions.append(_typing.cast(m.ProposedConclusion, governed))
            return _dataclasses.replace(command, conclusions=tuple(conclusions))

        surface = self._store.get_understanding(command.understanding_id.value).surface

        def governed_tuple(
            values: tuple[
                m.ProposedConclusion
                | m.ConfirmConclusion
                | m.CorrectConclusion
                | m.ReplaceConclusion,
                ...,
            ],
        ) -> (
            tuple[
                m.ProposedConclusion
                | m.ConfirmConclusion
                | m.CorrectConclusion
                | m.ReplaceConclusion,
                ...,
            ]
            | m.Unavailable
        ):
            results: list[
                m.ProposedConclusion
                | m.ConfirmConclusion
                | m.CorrectConclusion
                | m.ReplaceConclusion
            ] = []
            for value in values:
                governed = self._governed_content(
                    value,
                    repository_id=command.identity.repository_id,
                    surface=surface,
                )
                if isinstance(governed, m.Unavailable):
                    return governed
                results.append(
                    _typing.cast(
                        m.ProposedConclusion
                        | m.ConfirmConclusion
                        | m.CorrectConclusion
                        | m.ReplaceConclusion,
                        governed,
                    )
                )
            return tuple(results)

        add = governed_tuple(command.add)
        if isinstance(add, m.Unavailable):
            return add
        confirm = governed_tuple(command.confirm)
        if isinstance(confirm, m.Unavailable):
            return confirm
        correct = governed_tuple(command.correct)
        if isinstance(correct, m.Unavailable):
            return correct
        replace = governed_tuple(command.replace)
        if isinstance(replace, m.Unavailable):
            return replace
        return _dataclasses.replace(
            command,
            add=_typing.cast(tuple[m.ProposedConclusion, ...], add),
            confirm=_typing.cast(tuple[m.ConfirmConclusion, ...], confirm),
            correct=_typing.cast(tuple[m.CorrectConclusion, ...], correct),
            replace=_typing.cast(tuple[m.ReplaceConclusion, ...], replace),
        )

    def _update_snapshot(
        self, wire: _rw.RecordRequestWire
    ) -> tuple[m.UnderstandingVersion, tuple[m.ConclusionRevision, ...]]:
        """Resolve the caller's exact snapshot without pre-empting receipt-first CAS.

        Compact actions need the membership the caller named. An existing older
        snapshot is therefore safe to decode against; the store transaction still
        decides replay/replay-conflict before its authoritative version CAS. A
        requested snapshot that never existed can reject immediately because no
        accepted write could have been derived from it.
        """
        understanding_id = _typing.cast(str, wire.understanding_id)
        expected = _typing.cast(int, wire.expected_version)
        understanding = self._store.find_understanding(understanding_id)
        if understanding is None:
            raise RecordingValidationError(
                f"unknown understanding: {understanding_id!r}",
                public_identity=understanding_id,
                public_cause=(
                    f"the exact understanding {understanding_id!r} does not exist"
                ),
            )
        version = self._store.find_version(understanding_id, expected)
        if version is None:
            if understanding.current_version.value == expected:
                # A current pointer without its retained row is operational
                # history loss, not a caller-created validation error.
                self._store.get_version(understanding_id, expected)
            raise RecordingConflict(
                "expected understanding version "
                f"{expected} does not match current "
                f"{understanding.current_version.value}",
                current_version=understanding.current_version.value,
            )
        return (
            version,
            self._store.get_version_conclusions(understanding_id, expected),
        )

    def _require_curatable(
        self,
        command: m.UpdateUnderstandingCommand,
        expected_snapshot: m.UnderstandingVersion,
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        """Resolve exact curation targets and require CURRENT support (FD-97)."""
        if not command.curate:
            return ()
        current = {ref.conclusion_id: ref for ref in expected_snapshot.conclusions}
        targets: list[m.ConclusionRevisionRef] = []
        for action in command.curate:
            ref = current.get(action.conclusion_id)
            if ref is None:
                raise RecordingValidationError(
                    "curation target is not in the expected understanding version: "
                    f"{action.conclusion_id.value}",
                    public_identity=action.conclusion_id.value,
                    public_cause="curation target is absent from the expected version",
                    required_action="ask for the current understanding and select an eligible conclusion",
                )
            if (
                self._store.find_curation(
                    ref,
                    as_of_version=expected_snapshot.version,
                )
                is not None
            ):
                raise RecordingValidationError(
                    "curation target is already curated: "
                    f"{action.conclusion_id.value}@{ref.revision.value}",
                    public_identity=f"{action.conclusion_id.value}@{ref.revision.value}",
                    public_cause="the exact curation target is already curated",
                    required_action="retain the existing curation or select a pending revision",
                )
            evaluation = self._support.evaluate_revision(ref)
            if evaluation.state is not m.SupportState.CURRENT:
                reason = f": {evaluation.reason}" if evaluation.reason else ""
                raise RecordingValidationError(
                    "curation target support is not current: "
                    f"{action.conclusion_id.value}@{ref.revision.value}: "
                    f"{evaluation.state.value}{reason}",
                    cause_kind=RejectionCauseKind.SOURCE_DRIFT,
                    public_identity=action.conclusion_id.value,
                    public_cause=(
                        "the exact curation target must have CURRENT support "
                        "before it can be accepted for shared reuse"
                    ),
                )
            targets.append(ref)
        return tuple(targets)

    def _store_verification(self, wire: _rw.RecordRequestWire) -> m.RecordReceipt:
        """The one verification write path for wire and typed submissions.

        Evidence-only and observation-only runs are both accepted: cited
        evidence is admitted first, then the resulting observation ids travel
        through the same command and admission checks. The two submissions
        never take a divergent route.
        """
        digest = self._record_digest(wire)
        replay = self._replay_or_require_capacity(
            wire.bound_repository_id, wire.request_id, digest
        )
        if replay is not None:
            return replay
        wire = self._resolve_record_request(wire)
        run = wire.run
        if run is None:
            raise RecordingValidationError("a verification record requires run")
        if run.evidence:
            admitted = [
                self._admit_source(
                    wire.bound_repository_id,
                    wire.context_id or "",
                    item.locator,
                    tuple(
                        m.SourceRange(
                            start_line=value.start_line,
                            end_line=value.end_line,
                        )
                        for value in item.ranges
                    ),
                )
                for item in run.evidence
            ]
            run = _dataclasses.replace(
                run,
                observations=tuple(
                    dict.fromkeys(
                        [*run.observations, *(item.value for item in admitted)]
                    )
                ),
            )
            wire = _dataclasses.replace(wire, run=run)
        command = _rw.record_command(wire, self._resolver(wire.identity))
        if not isinstance(command, m.RecordVerificationCommand):
            raise RecordingValidationError("verification record produced no run")
        self._require_admitted_verification(command)
        self._support.assert_observations(command.run.observations)
        return self._store.record_verification(command, content_digest=digest)

    def receipt(self, identity: m.RecordingIdentity) -> m.RecordReceipt | None:
        """Return the retained receipt for one caller-known request identity."""
        return self._store.get_receipt(recording_key(identity))

    def _replay_or_require_capacity(
        self, repository_id: str, request_id: str, digest: m.ContentDigest
    ) -> m.RecordReceipt | None:
        """Resolve a retained receipt before any new-write dependency check."""
        key = m.RecordingKey(
            repository_id=repository_id,
            request_id=m.RequestId(request_id),
        )
        existing = self._store.get_receipt(key)
        if existing is None:
            require_acceptance_capacity(
                m.ReceiptRetrievalSelector(repository_id, request_id),
                self._policy.max_response_bytes,
            )
            return None
        decision = receipt_decision(existing, key, digest)
        if decision.kind is m.ReceiptDecisionKind.REPLAY:
            return decision.receipt
        raise RecordingConflict(
            decision.reason
            or "this submission identity already committed different content",
            cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
        )

    def qualify_understanding(
        self,
        receipt: m.RecordReceipt,
        *,
        retained_contexts: tuple[m.InvestigationContextRef, ...] = (),
    ) -> m.UnderstandingRecorded | m.AcceptedDetailUnavailable:
        effect = receipt.accepted_effect
        if not isinstance(effect, m.AcceptedUnderstandingEffect):
            return accepted_detail_unavailable(receipt)
        operational_errors = (OSError,) + self._store.operational_errors
        try:
            owner = self._store.get_understanding(effect.understanding_id.value).surface
            dispositions = []
            for coordinate in effect.challenge_dispositions:
                challenge = self._store.get_challenge(coordinate.challenge_id.value)
                record = next(
                    item
                    for item in challenge.dispositions
                    if item.challenge_revision == coordinate.challenge_revision
                )
                dispositions.append(
                    m.accepted_challenge_disposition(coordinate.challenge_id, record)
                )
            effects = []
            for revision in effect.revision_effects:
                qualification: m.SupportQualification | m.SupportUnavailable | None = (
                    None
                )
                if revision.action is not m.RevisionEffectAction.WITHDRAW:
                    try:
                        qualification = self._support.qualify_support(
                            self._support.evaluate_revision(revision.ref)
                        )
                    except operational_errors:
                        qualification = m.SupportUnavailable(
                            "conclusion support evaluation is unavailable"
                        )
                effects.append(m.RecordedRevisionEffect(revision, qualification))
            dependent: tuple[m.ChangedSurface, ...] = ()
            contexts: tuple[m.InvestigationContextRef, ...] = ()
            if effect.dependency_effects.effects:
                if self._semantic_transaction is not None:
                    with self._semantic_transaction() as (transaction, evaluator):
                        required = frozenset(
                            item.surface.repository_id
                            for item in effect.dependency_effects.effects
                            if transaction.active_pyramid_id(item.surface.repository_id)
                            is not None
                        )
                        dependent, contexts = evaluator.retained_effects(
                            effect.dependency_effects,
                            required_governance=required,
                            retained_contexts=retained_contexts,
                        )
                elif self._effects is not None:
                    dependent, contexts = self._effects.retained_effects(
                        effect.dependency_effects, retained_contexts=retained_contexts
                    )
                else:
                    return accepted_detail_unavailable(receipt)
            return m.UnderstandingRecorded(
                receipt_selector=receipt.selector,
                committed_at=receipt.committed_at,
                understanding_id=effect.understanding_id,
                version=effect.version,
                surface=owner,
                revision_effects=tuple(effects),
                challenge_dispositions=tuple(dispositions),
                dependent_effects=dependent,
                reestablishment_contexts=contexts,
            )
        except (StopIteration,) + operational_errors:
            return accepted_detail_unavailable(receipt)

    def qualify_verification(
        self, receipt: m.RecordReceipt
    ) -> m.VerificationRecorded | m.AcceptedDetailUnavailable:
        effect = receipt.accepted_effect
        if not isinstance(effect, m.AcceptedVerificationEffect):
            return accepted_detail_unavailable(receipt)
        run_id = effect.run_id.value
        operational_errors = (OSError,) + self._store.operational_errors
        try:
            run = self._store.get_verification_run(run_id)
            try:
                qualification: m.VerificationQualification | m.SupportUnavailable = (
                    self._support.qualify_verification(
                        self._support.evaluate_verification(run_id)
                    )
                )
            except operational_errors:
                qualification = m.SupportUnavailable(
                    "verification support evaluation is unavailable"
                )
            return m.VerificationRecorded(
                receipt_selector=receipt.selector,
                committed_at=receipt.committed_at,
                run_id=run.facts.run_id,
                command=run.facts.command,
                scenario=run.facts.scenario,
                outcome=run.facts.outcome,
                qualification=qualification,
            )
        except operational_errors:
            return accepted_detail_unavailable(receipt)

    def qualify_challenge(self, receipt: m.RecordReceipt) -> m.ChallengeRecorded:
        effect = receipt.accepted_effect
        if not isinstance(effect, m.AcceptedChallengeOpeningEffect):
            raise RecordingValidationError("a challenge receipt has no exact opening")
        return m.ChallengeRecorded(
            receipt=receipt,
            challenge=self._store.get_challenge(effect.challenge_id.value),
        )

    # -- reference resolution and admission --------------------------------

    def _resolve_record_request(
        self,
        wire: _rw.RecordRequestWire,
        *,
        semantic_scope: m.EvidenceScope | None = None,
        update_scope: m.EvidenceScope | None = None,
    ) -> _rw.RecordRequestWire:
        if wire.context_id is not None:
            return wire
        requirements = self._record_request_scopes(
            wire,
            semantic_scope,
            update_scope=update_scope,
        )
        if not requirements:
            raise RecordingValidationError(
                "context-free recording requires explicit scope or direct evidence",
                cause_kind=RejectionCauseKind.CONTEXT_REQUIRED,
            )
        source_requests, discovery_scopes = _record_context_selection(wire)
        context = issue_context(
            self._store,
            binding=context_binding(
                scope=m.evidence_scope_union(requirements),
                origin=m.ContextOrigin.EVIDENCE_ONLY,
                question=wire.question if wire.conclusion is not None else None,
                source_requests=source_requests,
                discovery_scopes=discovery_scopes,
            ),
            repository_id=wire.bound_repository_id,
            request_id=m.RequestId(wire.request_id),
            clock=self._clock,
            new_context_id=self._new_context_id,
        )
        return _dataclasses.replace(
            wire,
            repository_id=None,
            context=m.InvestigationContextRef(
                repository_id=context.repository_id,
                context_id=context.context_id,
            ),
        )

    def _record_request_scopes(
        self,
        wire: _rw.RecordRequestWire,
        semantic_scope: m.EvidenceScope | None,
        *,
        update_scope: m.EvidenceScope | None = None,
    ) -> tuple[m.EvidenceScope, ...]:
        """Actual complete scope requirements; absent fields are not operands."""
        scopes: list[m.EvidenceScope] = []
        if semantic_scope is not None:
            scopes.append(semantic_scope)
        if update_scope is not None:
            scopes.append(update_scope)
        supports: list[_rw.SupportWire] = list(wire.support)
        locators = list(_cited_locators(wire.support))
        if wire.locator is not None:
            locators.append(wire.locator)
        if wire.actions is not None:
            actions: tuple[_rw.RecordActionWire, ...] = (
                *wire.actions.add,
                *wire.actions.confirm,
                *wire.actions.correct,
                *wire.actions.replace,
                *wire.actions.withdraw,
            )
            for action in actions:
                supports.extend(action.support)
                if action.locator is not None:
                    locators.append(action.locator)
                if (
                    isinstance(
                        action,
                        (
                            _rw.AddConclusionWire,
                            _rw.CorrectConclusionWire,
                            _rw.ReplaceActionWire,
                        ),
                    )
                    and action.scope_paths
                ):
                    scopes.append(m.EvidenceScope(paths=action.scope_paths))
            locators.extend(_record_wire_locators(wire.actions))
        if wire.run is not None:
            scopes.append(m.EvidenceScope(paths=wire.run.scope_paths))
            locators.extend(item.locator for item in wire.run.evidence)
        scopes.extend(m.EvidenceScope(paths=(locator,)) for locator in locators)
        for support in supports:
            if isinstance(support, _rw.DiscoveryBoundarySupportWire):
                if support.scope.evidence_refs:
                    raise RecordingValidationError(
                        "discovery evidence references require their admitting context or direct evidence/discovery scope",
                        cause_kind=RejectionCauseKind.CONTEXT_REQUIRED,
                    )
                scopes.append(m.EvidenceScope(paths=support.scope.paths))
        return tuple(scopes)

    def _resolver(self, identity_wire: _rw.IdentityWire) -> _rw.RecordWireResolver:
        identity = _recording_identity(identity_wire)
        context_id = identity.context_id.value
        repository_id = identity.repository_id

        def reference(value: str) -> m.EvidenceRef:
            resolved = self._store.find_admitted_evidence(context_id, value)
            if resolved is None:
                raise RecordingValidationError(
                    f"evidence reference {value!r} is not admitted in "
                    f"context {context_id}",
                    public_identity=value,
                    public_cause="evidence reference is not admitted in this context",
                    required_action="use an evidence reference returned for this context",
                )
            if resolved.repository_id != repository_id:
                raise RecordingValidationError(
                    f"evidence reference {value!r} belongs to another repository",
                    public_identity=value,
                    public_cause="evidence reference belongs to another repository",
                    required_action="use an evidence reference admitted for the selected repository",
                )
            return resolved

        def authority(value: str) -> m.AuthorityBinding:
            return self._authority.resolve_authority(repository_id, value)

        def source(
            locator: str, ranges: tuple[m.SourceRange, ...]
        ) -> m.SourceObservationId:
            return self._admit_source(repository_id, context_id, locator, ranges)

        def discovery(scope: m.EvidenceScope) -> m.DiscoveryObservationId:
            return self._admit_discovery(repository_id, context_id, scope)

        def observation_locator(observation_id: str) -> str:
            observation = self._store.find_source_observation(observation_id)
            if observation is None:
                raise RecordingValidationError(
                    f"unknown source observation: {observation_id!r}",
                    public_identity=observation_id,
                    public_cause="observation_id does not identify a retained observation",
                    required_action="use an observation returned by admission or cite a direct locator",
                )
            if observation.repository_id != repository_id:
                raise RecordingValidationError(
                    f"observation {observation_id!r} belongs to another repository",
                    public_identity=observation_id,
                    public_cause="observation_id belongs to another repository",
                    required_action="use an observation admitted for the selected repository",
                )
            return observation.evidence.locator

        return _rw.RecordWireResolver(
            reference=reference,
            authority=authority,
            source=source,
            discovery=discovery,
            observation_locator=observation_locator,
        )

    def _admit_source(
        self,
        repository_id: str,
        context_id: str,
        locator: str,
        ranges: tuple[m.SourceRange, ...],
    ) -> m.SourceObservationId:
        """Admit one cited source inside the recording operation (F7, TD §12)."""
        context = self._store.get_context(context_id)
        if context.repository_id != repository_id:
            raise RecordingValidationError(
                f"context belongs to repository {context.repository_id!r}, not "
                f"{repository_id!r}"
            )
        if (
            context.scope.paths or context.scope.evidence_refs
        ) and not m.evidence_scope_allows(locator, context.scope):
            raise RecordingValidationError(
                f"source {locator!r} lies outside context {context_id!r} scope {context.scope!r}",
                cause_kind=RejectionCauseKind.CONTEXT_SCOPE_CONFLICT,
                public_identity=f"{repository_id}/{locator}",
                public_cause="source locator lies outside the admitted context scope",
            )
        result = self._evidence.admit(
            context,
            (m.EvidenceRequest(locator, ranges),),
            self._policy.default_query_bounds,
        )
        outcome = result[0]
        if isinstance(outcome, (m.AdmittedEvidence, m.AlreadyAdmittedEvidence)):
            return outcome.observation_id
        raise RecordingValidationError(
            f"source evidence {locator!r} could not be admitted: {outcome.reason}",
            public_identity=f"{repository_id}/{locator}",
            public_cause="source locator could not be admitted",
            required_action="check the exact locator and requested ranges, then retry",
        )

    def _admit_discovery(
        self,
        repository_id: str,
        context_id: str,
        scope: m.EvidenceScope,
    ) -> m.DiscoveryObservationId:
        """Observe one supplied boundary and admit the membership snapshot."""
        context = self._store.get_context(context_id)
        if context.repository_id != repository_id:
            raise RecordingValidationError(
                f"context belongs to repository {context.repository_id!r}, not "
                f"{repository_id!r}"
            )
        if not m.evidence_scope_contains(context.scope, scope):
            raise RecordingValidationError(
                f"discovery scope {scope!r} lies outside context {context_id!r} scope {context.scope!r}",
                cause_kind=RejectionCauseKind.CONTEXT_SCOPE_CONFLICT,
                public_identity="support.scope",
                public_cause="discovery scope lies outside the admitted context scope",
            )
        pairs = self._evidence.inventory_entries(repository_id, scope)
        fingerprint = support_rules.discovery_membership_fingerprint(pairs)
        observation_id = discovery_observation_identity(
            repository_id, scope, fingerprint
        )
        existing = self._store.find_discovery_observation(observation_id.value)
        if existing is None:
            self._store.put_discovery_observation(
                m.DiscoveryObservation(
                    observation_id=observation_id,
                    repository_id=repository_id,
                    scope=scope,
                    membership_fingerprint=fingerprint,
                    captured_at=self._clock(),
                )
            )
        self._store.add_context_discovery_evidence(context_id, observation_id.value)
        return observation_id

    def _require_admitted_support(
        self,
        command: m.CreateUnderstandingCommand | m.UpdateUnderstandingCommand,
    ) -> None:
        context_id = command.identity.context_id.value
        for dependency in m.command_support_dependencies(command):
            if isinstance(dependency, m.SourceSupport):
                if not self._store.has_admitted_observation(
                    context_id, dependency.observation_id.value
                ):
                    raise RecordingValidationError(
                        "source observation "
                        f"{dependency.observation_id.value!r} is not admitted "
                        f"in context {context_id}; ask returned the admitted "
                        "observations for this context",
                        cause_kind=RejectionCauseKind.OBSERVATION_NOT_ADMITTED,
                        public_identity=dependency.observation_id.value,
                    )
            elif isinstance(dependency, m.PremiseSupport):
                premise = dependency.premise
                if not self._support.premise_exists(premise):
                    raise RecordingValidationError(
                        "premise revision "
                        f"{premise.understanding_id.value}/"
                        f"{premise.conclusion_id.value}@"
                        f"{premise.revision.value} does not exist",
                        public_identity=(
                            f"{premise.understanding_id.value}/"
                            f"{premise.conclusion_id.value}@{premise.revision.value}"
                        ),
                        public_cause="the selected premise revision does not exist",
                        required_action="select an exact premise revision returned by ask",
                    )
            elif isinstance(dependency, m.DiscoverySupport):
                if not self._store.has_admitted_discovery(
                    context_id, dependency.observation_id.value
                ):
                    raise RecordingValidationError(
                        "discovery observation "
                        f"{dependency.observation_id.value!r} is not admitted "
                        f"in context {context_id}; ask returned the admitted "
                        "observations for this context",
                        cause_kind=RejectionCauseKind.OBSERVATION_NOT_ADMITTED,
                        public_identity=dependency.observation_id.value,
                    )

    def _require_admitted_verification(
        self, command: m.RecordVerificationCommand
    ) -> None:
        if command.run.repository_id != command.identity.repository_id:
            raise RecordingValidationError(
                "a verification run belongs to another repository"
            )
        context_id = command.identity.context_id.value
        for observation in command.run.observations:
            if not self._store.has_admitted_observation(context_id, observation.value):
                raise RecordingValidationError(
                    f"verification observation {observation.value!r} is not "
                    f"admitted in context {context_id}; use the observation id "
                    "ask returned, or cite the locator in run.evidence",
                    cause_kind=RejectionCauseKind.OBSERVATION_NOT_ADMITTED,
                    public_identity=observation.value,
                    required_action="use an admitted observation or cite the locator in run.evidence",
                )
