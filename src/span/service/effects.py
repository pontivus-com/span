"""Shared dependency-effect computation for reconsider and Functional Pyramid writes.

FD-17–FD-22 and FD-79/FD-89 have one service-owned effect engine. Repository
changed-scope and Functional Pyramid participation/route changes provide roots;
projection, premise closure, support qualification and re-establishment context
issuance are shared.
"""

from __future__ import annotations

import datetime as _datetime
import typing as _typing

from span.core import containment
from span.core import model as m
from span.core import support_rules as _support_rules
from span.core.recording import RecordingValidationError
from span.ports.functional_pyramid import FunctionalPyramidRepositoryRuntime
from span.ports.lifecycle import LifecycleStorePort
from span.service.contexts import ContextBinding, context_binding, issue_context
from span.service.ids import server_context_id
from span.service.support import SupportService, revision_owner

_FunctionalRouteImpactLookup = _typing.Callable[
    [str, m.EvidenceScope],
    tuple[m.FunctionalRouteIdentity, ...],
]

_ReestablishmentContextIssuer = _typing.Callable[
    [str, str, ContextBinding, tuple[str, ...], tuple[str, ...]],
    m.InvestigationContextRef,
]
_RepositoryRuntimeLookup = _typing.Callable[[str], FunctionalPyramidRepositoryRuntime]
_RegisteredRepositoryIds = _typing.Callable[[], tuple[str, ...]]
_SupportLookup = _typing.Callable[[str], SupportService]


class DependencyEffectService:
    """Compute canonical semantic effects from either supported change root."""

    def __init__(
        self,
        *,
        repository_runtime: _RepositoryRuntimeLookup,
        registered_repository_ids: _RegisteredRepositoryIds,
        support_for_repository: _SupportLookup,
        functional_route_impacts: _FunctionalRouteImpactLookup,
        clock: _typing.Callable[[], _datetime.datetime] | None = None,
        new_context_id: _typing.Callable[[], str] | None = None,
        context_issuer: _ReestablishmentContextIssuer | None = None,
        store_for_repository: _typing.Callable[[str], LifecycleStorePort] | None = None,
    ) -> None:
        self._store_lookup = store_for_repository or (
            lambda repo: repository_runtime(repo).store
        )
        self._registered_repository_ids = registered_repository_ids
        self._support_for_repository = support_for_repository
        self._functional_route_impacts = functional_route_impacts
        self._clock = clock or (lambda: _datetime.datetime.now(_datetime.timezone.utc))
        self._new_context_id = new_context_id or server_context_id
        self._context_issuer = context_issuer or self._issue_reestablishment_context

    def _store_for_repository(self, repository_id: str) -> LifecycleStorePort:
        return self._store_lookup(repository_id)

    def _repository_for_ref(self, ref: m.ConclusionRevisionRef) -> str:
        owner = revision_owner(
            ref, self._registered_repository_ids(), self._store_for_repository
        )
        if owner is None:
            raise RecordingValidationError(
                "affected conclusion revision has no registered owner: " f"{ref.label}"
            )
        return owner

    def _store_for_ref(self, ref: m.ConclusionRevisionRef) -> LifecycleStorePort:
        return self._store_for_repository(self._repository_for_ref(ref))

    def _support_dependents(
        self, dependency_kind: str, dependency_ref: str
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        refs: list[m.ConclusionRevisionRef] = []
        for repository_id in self._registered_repository_ids():
            refs.extend(
                self._store_for_repository(repository_id).support_dependents(
                    dependency_kind, dependency_ref
                )
            )
        return tuple(dict.fromkeys(refs))

    def repository_change(
        self,
        requests: tuple[m.ReconsiderRequest, ...],
        *,
        issue_contexts: bool = True,
    ) -> m.Changed:
        """Discover all repository roots before one shared premise closure."""
        reasons: dict[m.SurfaceKey, set[m.ChangeReason]] = {}
        direct: list[m.ConclusionRevisionRef] = []
        root_scopes: dict[str, tuple[m.EvidenceScope, ...]] = {}
        for request in requests:
            repository_id = request.bound_repository_id
            scopes = self._repository_root_scopes(request)
            root_scopes[repository_id] = (
                *root_scopes.get(repository_id, ()),
                *scopes,
            )
            direct.extend(self._change_roots(request, scopes, reasons))

        surfaces, contexts, _ = self._project(
            reasons=reasons,
            direct=direct,
            forced_reassessment={},
            root_scopes=root_scopes,
            issue_contexts=issue_contexts,
        )
        return m.Changed(reestablishment_contexts=contexts, surfaces=surfaces)

    def _change_roots(
        self,
        request: m.ReconsiderRequest,
        scopes: tuple[m.EvidenceScope, ...],
        reasons: dict[m.SurfaceKey, set[m.ChangeReason]],
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        if request.challenge is not None:
            raise ValueError("challenge is not a dependency-effect root")
        repository_id = request.bound_repository_id
        store = self._store_for_repository(repository_id)
        store.require_repository(repository_id)
        surfaces = store.list_surfaces(repository_id)
        for path in request.changed_paths:
            member = containment.path_surface(repository_id, path)
            for surface in containment.containing_surfaces(surfaces, member):
                reasons.setdefault(surface, set()).add(m.ChangeReason.CONTAINMENT)
        for surface in request.changed_surfaces:
            reasons.setdefault(surface, set()).add(m.ChangeReason.CONTAINMENT)
        direct: list[m.ConclusionRevisionRef] = []
        for scope in scopes:
            direct.extend(self._source_and_discovery_dependents(repository_id, scope))
            direct.extend(self._authority_dependents(repository_id, scope))
            direct.extend(
                self._route_dependents(
                    self._functional_route_impacts(repository_id, scope)
                )
            )
        return tuple(direct)

    def completed_effects(
        self,
        binding: m.CompletedChangeBinding,
        *,
        required_governance: frozenset[str] = frozenset(),
    ) -> m.Changed:
        """Requalify the original completed membership, including empty surfaces."""
        surfaces = tuple(
            m.ChangedSurface(
                surface=surface.surface,
                reasons=surface.reasons,
                conclusions=self.retained_dispositions(
                    m.AcceptedDependencyEffects(surface.effects),
                    required_governance=required_governance,
                ),
            )
            for surface in binding.surfaces
        )
        return m.Changed(
            surfaces=surfaces,
            reestablishment_contexts=self._reestablishment_contexts(
                surfaces, {}, retained_contexts=binding.contexts
            ),
        )

    def retained_effects(
        self,
        accepted: m.AcceptedDependencyEffects,
        *,
        required_governance: frozenset[str] = frozenset(),
        retained_contexts: tuple[m.InvestigationContextRef, ...] = (),
    ) -> tuple[
        tuple[m.ChangedSurface, ...],
        tuple[m.InvestigationContextRef, ...],
    ]:
        """Project every pinned ref at its accepted owner, preserving causes."""
        affected: dict[
            m.SurfaceKey, list[m.ChangedConclusion | m.EffectDisposition]
        ] = {}
        for effect, disposition in zip(
            accepted.effects,
            self.retained_dispositions(
                accepted, required_governance=required_governance
            ),
            strict=True,
        ):
            affected.setdefault(effect.surface, []).append(disposition)
        reasons = {
            surface: {reason for item in items for reason in item.reasons}
            for surface, items in affected.items()
        }
        surfaces = tuple(
            m.ChangedSurface(
                surface=surface,
                reasons=tuple(sorted(reasons[surface], key=lambda item: item.value)),
                conclusions=tuple(affected[surface]),
            )
            for surface in containment.order_surfaces(reasons)
        )
        return surfaces, self._reestablishment_contexts(
            surfaces, {}, retained_contexts=retained_contexts
        )

    def retained_dispositions(
        self,
        accepted: m.AcceptedDependencyEffects,
        *,
        required_governance: frozenset[str] = frozenset(),
    ) -> tuple[m.ChangedConclusion | m.EffectDisposition, ...]:
        """Qualify pinned membership without issuing any context or delivery state."""
        results = []
        for effect in accepted.effects:
            item = self._retained_effect(effect, required_governance)
            assert item is not None
            results.append(item)
        return tuple(results)

    def receipt_dispositions(
        self,
        receipt: m.RecordReceipt | m.FunctionalPyramidReceipt,
        *,
        required_governance: frozenset[str],
    ) -> tuple[m.ChangedConclusion | m.EffectDisposition, ...]:
        """Reuse the same exact projector for receipt and replacement obligations."""
        accepted = self._receipt_effects(receipt)
        if accepted is None:
            return ()
        return self.retained_dispositions(
            accepted, required_governance=required_governance
        )

    def reap_receipt_dispositions(
        self,
        receipt: m.RecordReceipt | m.FunctionalPyramidReceipt,
        *,
        required_governance: frozenset[str],
    ) -> tuple[m.ChangedConclusion | m.EffectDisposition, ...] | None:
        accepted = self._receipt_effects(receipt)
        if accepted is None:
            return None
        return self.reap_dispositions(
            accepted,
            required_governance=required_governance,
            replaced=_support_rules.replaced_refs(receipt),
        )

    def reap_dispositions(
        self,
        accepted: m.AcceptedDependencyEffects,
        *,
        required_governance: frozenset[str],
        replaced: frozenset[m.ConclusionRevisionRef] = frozenset(),
    ) -> tuple[m.ChangedConclusion | m.EffectDisposition, ...] | None:
        """Return complete facts or a definitive hold. Replay remains exhaustive."""
        results = []
        for effect in accepted.effects:
            item = self._retained_effect(effect, required_governance, for_reaping=True)
            if item is None or not _support_rules.effect_disposed(item, replaced):
                return None
            results.append(item)
        return tuple(results)

    def _receipt_effects(
        self, receipt: m.RecordReceipt | m.FunctionalPyramidReceipt
    ) -> m.AcceptedDependencyEffects | None:
        if isinstance(receipt, m.FunctionalPyramidReceipt):
            accepted = receipt.dependency_effects
            if isinstance(accepted, m.HistoricalAcceptanceDetailUnavailable):
                return None
        elif isinstance(receipt.accepted_effect, m.AcceptedUnderstandingEffect):
            accepted = receipt.accepted_effect.dependency_effects
            pinned = {effect.ref: effect for effect in accepted.effects}
            owner = self._store_for_repository(receipt.key.repository_id)
            for ref in receipt.obligation_refs:
                if ref not in pinned:
                    try:
                        understanding = owner.get_understanding(
                            ref.understanding_id.value
                        )
                    except (OSError,) + owner.operational_errors:
                        return None
                    if understanding.repository_id != receipt.key.repository_id:
                        raise RecordingValidationError("replacement owner differs")
                    pinned[ref] = m.AcceptedDependencyEffect(
                        understanding.surface, ref, (m.ChangeReason.DIRECT,)
                    )
            accepted = m.AcceptedDependencyEffects(tuple(pinned.values()))
        else:
            return m.AcceptedDependencyEffects(())
        return accepted

    def _retained_effect(
        self,
        effect: m.AcceptedDependencyEffect,
        required_governance: frozenset[str],
        *,
        for_reaping: bool = False,
    ) -> m.ChangedConclusion | m.EffectDisposition | None:
        ref = effect.ref
        try:
            store = self._store_for_repository(effect.surface.repository_id)
        except (OSError, ValueError):
            return self._unavailable_effect(effect, "accepted owner is unavailable")
        try:
            owner = store.get_understanding(ref.understanding_id.value)
            if owner.surface != effect.surface:
                return self._unavailable_effect(effect, "accepted owner differs")
            current = store.get_version(
                ref.understanding_id.value, owner.current_version.value
            )
            if self._repository_for_ref(ref) != effect.surface.repository_id:
                return self._unavailable_effect(
                    effect, "accepted revision owner differs"
                )
            revision = store.find_conclusion_revision(ref)
            if revision is None:
                return self._unavailable_effect(
                    effect, "accepted revision is unavailable"
                )
            if ref not in current.conclusions:
                return self._retained_successor(
                    effect, current, required_governance, for_reaping=for_reaping
                )
            if isinstance(revision.content, m.WithdrawnConclusion):
                return m.EffectDisposition(
                    ref,
                    effect.reasons,
                    m.EffectDispositionState.WITHDRAWN,
                    "exact revision was explicitly withdrawn",
                )
            support = self._retained_support(
                effect.surface.repository_id,
                revision,
                required_governance,
                for_reaping=for_reaping,
            )
        except (OSError, RecordingValidationError) + store.operational_errors:
            return self._unavailable_effect(effect, "retained detail is unavailable")
        if support is None:
            return None
        if (
            isinstance(support, m.SupportQualification)
            and support.state is m.SupportState.CURRENT
        ):
            return m.EffectDisposition(
                ref,
                effect.reasons,
                m.EffectDispositionState.CURRENT,
                "accepted revision has current support",
                support=support,
            )
        return m.ChangedConclusion(ref, current.version, effect.reasons, support)

    def _retained_support(
        self,
        repository_id: str,
        revision: m.ConclusionRevision,
        required_governance: frozenset[str],
        *,
        for_reaping: bool,
    ) -> m.SupportQualification | m.SupportUnavailable | None:
        missing_required_route = (
            repository_id in required_governance
            and isinstance(revision.content, m.SupportedConclusion)
            and revision.content.assertion_nature is m.AssertionNature.NORMATIVE
            and not any(
                isinstance(dependency, m.FunctionalRouteSupport)
                for dependency in revision.content.support
            )
        )
        if missing_required_route:
            return self._forced_reassessment(
                "ACTIVE normative revision predates required governing support"
            )
        if for_reaping:
            return self._support_for_repository(repository_id).current_for_retention(
                revision
            )
        return self._support_state(repository_id, revision)

    def _retained_successor(
        self,
        effect: m.AcceptedDependencyEffect,
        current: m.UnderstandingVersion,
        required_governance: frozenset[str],
        *,
        for_reaping: bool,
    ) -> m.EffectDisposition | None:
        ref = effect.ref
        store = self._store_for_repository(effect.surface.repository_id)
        successor = _support_rules.retained_successor(
            ref,
            current.conclusions,
            store.accepted_understanding_effects(ref.understanding_id),
        )
        if successor is None or successor == ref:
            return self._unavailable_effect(
                effect, "accepted replacement disposition cannot be established"
            )
        if self._repository_for_ref(successor) != effect.surface.repository_id:
            return self._unavailable_effect(effect, "successor owner differs")
        revision = store.find_conclusion_revision(successor)
        if revision is None:
            return self._unavailable_effect(effect, "successor is unavailable")
        if isinstance(revision.content, m.WithdrawnConclusion):
            return m.EffectDisposition(
                ref,
                effect.reasons,
                m.EffectDispositionState.WITHDRAWN,
                f"explicit withdrawal {successor.label}",
            )
        support = self._retained_support(
            effect.surface.repository_id,
            revision,
            required_governance,
            for_reaping=for_reaping,
        )
        if support is None:
            return None
        if (
            isinstance(support, m.SupportQualification)
            and support.state is m.SupportState.CURRENT
        ):
            return m.EffectDisposition(
                ref,
                effect.reasons,
                m.EffectDispositionState.SUPERSEDED,
                f"verified current successor {successor.label}",
            )
        return self._unavailable_effect(
            effect, f"successor {successor.label} still requires re-establishment"
        )

    @staticmethod
    def _unavailable_effect(
        effect: m.AcceptedDependencyEffect, reason: str
    ) -> m.EffectDisposition:
        return m.EffectDisposition(
            effect.ref,
            effect.reasons,
            m.EffectDispositionState.UNAVAILABLE,
            reason,
            recovery="retrieve the exact accepted revision and its current understanding",
        )

    def functional_pyramid_change(
        self,
        *,
        changed_route_identities: tuple[m.FunctionalRouteIdentity, ...] = (),
        changed_authority_refs: tuple[m.EvidenceRef, ...] = (),
        forced_reassessment_refs: tuple[m.ConclusionRevisionRef, ...] = (),
        newly_active_repositories: tuple[str, ...] = (),
        deliberately_inactive_repositories: tuple[str, ...] = (),
    ) -> tuple[
        tuple[m.ChangedSurface, ...],
        tuple[m.InvestigationContextRef, ...],
        m.AcceptedDependencyEffects,
    ]:
        """Project an accepted/proposed Functional Pyramid delta.

        T08 supplies only route identities whose applicability actually differs
        between old/new state plus durable participation changes. This engine
        derives their semantic dependents and never accepts caller-supplied
        dependent repository IDs.
        """
        route_dependents = self._route_dependents(changed_route_identities)
        direct = list(route_dependents)
        for authority in changed_authority_refs:
            direct.extend(
                self._authority_identity_dependents(
                    authority.repository_id, authority.evidence_id
                )
            )
        forced: dict[m.ConclusionRevisionRef, str] = {
            ref: "recorded governing route changed under the accepted Functional Pyramid delta"
            for ref in route_dependents
        }
        for ref in sorted(
            set(forced_reassessment_refs), key=lambda item: item.sort_key
        ):
            direct.append(ref)
            forced[ref] = (
                "Functional Pyramid route identity model changed during the "
                "Version-2 cutover and requires re-establishment"
            )

        for repository_id in sorted(set(newly_active_repositories)):
            self._store_for_repository(repository_id).require_repository(repository_id)
            for ref in self._current_normative_refs(
                repository_id, with_route_support=False
            ):
                direct.append(ref)
                forced[ref] = (
                    "repository became ACTIVE and this normative revision "
                    "predates required governing support"
                )

        for repository_id in sorted(set(deliberately_inactive_repositories)):
            self._store_for_repository(repository_id).require_repository(repository_id)
            for ref in self._current_normative_refs(
                repository_id, with_route_support=True
            ):
                direct.append(ref)
                forced[ref] = (
                    "recorded governing route deliberately ceased to be ACTIVE"
                )

        return self._project(
            reasons={},
            direct=direct,
            forced_reassessment=forced,
            root_scopes={},
        )

    def _project(
        self,
        *,
        reasons: dict[m.SurfaceKey, set[m.ChangeReason]],
        direct: _typing.Iterable[m.ConclusionRevisionRef],
        forced_reassessment: dict[m.ConclusionRevisionRef, str],
        root_scopes: dict[str, tuple[m.EvidenceScope, ...]],
        issue_contexts: bool = True,
    ) -> tuple[
        tuple[m.ChangedSurface, ...],
        tuple[m.InvestigationContextRef, ...],
        m.AcceptedDependencyEffects,
    ]:
        roots = set(direct)
        indirect, forced_descendants = self._premise_closure(
            roots, set(forced_reassessment)
        )
        for ref in forced_descendants:
            forced_reassessment.setdefault(
                ref,
                "premise depends on a conclusion whose governing support changed",
            )
        per_ref = _support_rules.dependency_change_reasons(roots, indirect)
        current_versions: dict[str, m.UnderstandingVersion] = {}
        accepted = self._select_current_effects(per_ref, reasons, current_versions)
        changed_surfaces: list[m.ChangedSurface] = []
        by_surface: dict[m.SurfaceKey, list[m.AcceptedDependencyEffect]] = {}
        for effect in accepted.effects:
            by_surface.setdefault(effect.surface, []).append(effect)
        for surface in containment.order_surfaces(reasons):
            conclusions = tuple(
                self._changed_conclusion(
                    effect,
                    current_versions,
                    forced_reassessment.get(effect.ref),
                )
                for effect in by_surface.get(surface, ())
            )
            changed_surfaces.append(
                m.ChangedSurface(
                    surface=surface,
                    reasons=tuple(
                        sorted(reasons[surface], key=lambda item: item.value)
                    ),
                    conclusions=conclusions,
                )
            )

        projection = tuple(changed_surfaces)
        contexts = (
            self._reestablishment_contexts(projection, root_scopes)
            if issue_contexts
            else ()
        )
        return (
            projection,
            contexts,
            accepted,
        )

    def recording_effects(
        self, invalidated: frozenset[m.ConclusionRevisionRef]
    ) -> m.AcceptedDependencyEffects:
        """Select complete premise effects of a staged ordinary transition."""
        indirect, _ = self._premise_closure(set(invalidated), set())
        return self._select_current_effects(
            _support_rules.dependency_change_reasons(set(), indirect), {}, {}
        )

    def _select_current_effects(
        self,
        per_ref: dict[m.ConclusionRevisionRef, set[m.ChangeReason]],
        reasons: dict[m.SurfaceKey, set[m.ChangeReason]],
        current_versions: dict[str, m.UnderstandingVersion],
    ) -> m.AcceptedDependencyEffects:
        """Share exact membership and reason ordering across every effect root."""
        affected: dict[m.SurfaceKey, list[m.AcceptedDependencyEffect]] = {}
        for ref, causes in per_ref.items():
            surface = self._surface_of(ref)
            reasons.setdefault(surface, set()).update(causes)
            version = self._current_version(ref, current_versions)
            if ref in version.conclusions:
                affected.setdefault(surface, []).append(
                    m.AcceptedDependencyEffect(
                        surface, ref, tuple(sorted(causes, key=lambda item: item.value))
                    )
                )
        positions = {
            ref: index
            for version in current_versions.values()
            for index, ref in enumerate(version.conclusions)
        }
        return m.AcceptedDependencyEffects(
            tuple(
                effect
                for surface in containment.order_surfaces(reasons)
                for effect in sorted(
                    affected.get(surface, ()),
                    key=lambda item: (
                        item.ref.understanding_id.value,
                        positions[item.ref],
                    ),
                )
            )
        )

    def _changed_conclusion(
        self,
        effect: m.AcceptedDependencyEffect,
        current_versions: dict[str, m.UnderstandingVersion],
        forced_reason: str | None,
    ) -> m.ChangedConclusion:
        ref = effect.ref
        version = self._current_version(ref, current_versions)
        support = (
            self._forced_reassessment(forced_reason)
            if forced_reason is not None
            else self._support_state(self._repository_for_ref(ref), ref)
        )
        return m.ChangedConclusion(
            ref=ref,
            expected_version=version.version,
            reasons=effect.reasons,
            support=support,
        )

    def _forced_reassessment(self, reason: str) -> m.SupportQualification:
        return m.compact_support(
            _support_rules.evaluation(
                m.SupportState.REASSESSMENT_REQUIRED,
                self._clock(),
                reason,
            ),
            (),
        )

    def _current_version(
        self,
        ref: m.ConclusionRevisionRef,
        current_versions: dict[str, m.UnderstandingVersion],
    ) -> m.UnderstandingVersion:
        understanding_id = ref.understanding_id.value
        if understanding_id not in current_versions:
            store = self._store_for_ref(ref)
            understanding = store.get_understanding(understanding_id)
            current_versions[understanding_id] = store.get_version(
                understanding_id, understanding.current_version.value
            )
        return current_versions[understanding_id]

    def _current_normative_refs(
        self,
        repository_id: str,
        *,
        with_route_support: bool,
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        refs: list[m.ConclusionRevisionRef] = []
        store = self._store_for_repository(repository_id)
        for understanding in store.list_understandings(repository_id):
            version = store.get_version(
                understanding.understanding_id.value,
                understanding.current_version.value,
            )
            for ref in version.conclusions:
                revision = self._conclusion_revision(ref)
                if not isinstance(revision.content, m.SupportedConclusion):
                    continue
                if revision.content.assertion_nature is not m.AssertionNature.NORMATIVE:
                    continue
                has_route = any(
                    isinstance(dependency, m.FunctionalRouteSupport)
                    for dependency in revision.content.support
                )
                if has_route is with_route_support:
                    refs.append(ref)
        return tuple(sorted(set(refs), key=lambda value: value.sort_key))

    def _source_and_discovery_dependents(
        self,
        repository_id: str,
        scope: m.EvidenceScope,
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        store = self._store_for_repository(repository_id)
        refs = [
            ref
            for observation in store.source_observation_ids_for_extent(
                repository_id, scope
            )
            for ref in store.support_dependents("SOURCE", observation)
        ]
        for discovery in store.list_discovery_observations(repository_id):
            if containment.scope_intersects(discovery.scope, scope):
                refs.extend(
                    store.support_dependents(
                        "DISCOVERY", discovery.observation_id.value
                    )
                )
        return tuple(dict.fromkeys(refs))

    def _authority_dependents(
        self,
        repository_id: str,
        changed: m.EvidenceScope,
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        refs: list[m.ConclusionRevisionRef] = []
        store = self._store_for_repository(repository_id)
        for binding in store.load_authority_bindings(repository_id):
            if not m.evidence_scope_contains(
                changed, m.EvidenceScope(evidence_refs=(binding.evidence_ref,))
            ):
                continue
            refs.extend(
                self._authority_identity_dependents(
                    repository_id, binding.evidence_ref.evidence_id
                )
            )
        return tuple(dict.fromkeys(refs))

    def _authority_identity_dependents(
        self, repository_id: str, evidence_id: m.EvidenceId
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        refs: list[m.ConclusionRevisionRef] = []
        for ref in self._support_dependents("AUTHORITY", evidence_id.value):
            revision = self._conclusion_revision(ref)
            if not isinstance(revision.content, m.SupportedConclusion):
                continue
            if any(
                isinstance(dependency, m.AuthoritySupportDependency)
                and dependency.authority.evidence_ref.repository_id == repository_id
                and dependency.authority.evidence_ref.evidence_id == evidence_id
                for dependency in revision.content.support
            ):
                refs.append(ref)
        return tuple(dict.fromkeys(refs))

    def _route_dependents(
        self,
        route_ids: _typing.Iterable[m.FunctionalRouteIdentity],
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        refs: list[m.ConclusionRevisionRef] = []
        for route_id in route_ids:
            refs.extend(self._support_dependents("FUNCTIONAL_ROUTE", route_id.value))
        return tuple(dict.fromkeys(refs))

    def _repository_root_scopes(
        self,
        request: m.ReconsiderRequest,
    ) -> tuple[m.EvidenceScope, ...]:
        """Normalize the actual changed extent once, before dependency discovery."""
        paths = set(request.changed_paths)
        for surface in request.changed_surfaces:
            if surface.kind is m.SurfaceKind.FILE:
                paths.add(surface.locator)
                continue
            if surface.kind is m.SurfaceKind.SYMBOL:
                owner = containment.surface_file_locator(surface.locator)
                if owner is not None:
                    paths.add(owner)
                continue
            declared = self._store_for_repository(
                request.bound_repository_id
            ).find_surface(surface)
            if declared is None:
                raise OSError("changed declared surface boundary is unavailable")
            paths.update(declared.boundary.paths)
            paths.update(
                owner
                for symbol in declared.boundary.symbols
                if (owner := containment.surface_file_locator(symbol)) is not None
            )
        if not paths:
            return ()
        scope = (
            m.EvidenceScope()
            if "." in paths
            else m.EvidenceScope(paths=tuple(sorted(paths)))
        )
        return (scope,)

    def _reestablishment_contexts(
        self,
        surfaces: tuple[m.ChangedSurface, ...],
        root_scopes: dict[str, tuple[m.EvidenceScope, ...]],
        *,
        retained_contexts: tuple[m.InvestigationContextRef, ...] = (),
    ) -> tuple[m.InvestigationContextRef, ...]:
        actionable: dict[str, list[m.ChangedConclusion]] = {}
        for surface in surfaces:
            repository_id = surface.surface.repository_id
            for conclusion in surface.conclusions:
                if isinstance(
                    conclusion, m.ChangedConclusion
                ) and m.effect_is_actionable(conclusion):
                    actionable.setdefault(repository_id, []).append(conclusion)

        pending: list[tuple[str, ContextBinding, tuple[str, ...], tuple[str, ...]]] = []
        for repository_id in sorted(actionable):
            store = self._store_for_repository(repository_id)
            scopes = list(root_scopes.get(repository_id, ()))
            source_observations: dict[str, m.SourceObservation] = {}
            discovery_observations: dict[str, m.DiscoveryObservation] = {}

            for conclusion in actionable[repository_id]:
                revision = self._conclusion_revision(conclusion.ref)
                if not isinstance(revision.content, m.SupportedConclusion):
                    continue
                scopes.append(revision.content.scope)
                for dependency in revision.content.support:
                    if isinstance(dependency, m.SourceSupport):
                        source_observation = store.find_source_observation(
                            dependency.observation_id.value
                        )
                        if source_observation is None:
                            continue
                        if source_observation.repository_id != repository_id:
                            raise RecordingValidationError(
                                "re-establishment source observation belongs to "
                                "another repository"
                            )
                        scopes.append(
                            m.EvidenceScope(
                                evidence_refs=(source_observation.evidence,)
                            )
                        )
                        source_observations[dependency.observation_id.value] = (
                            source_observation
                        )
                    elif isinstance(dependency, m.DiscoverySupport):
                        discovery_observation = store.find_discovery_observation(
                            dependency.observation_id.value
                        )
                        if discovery_observation is None:
                            continue
                        if discovery_observation.repository_id != repository_id:
                            raise RecordingValidationError(
                                "re-establishment discovery observation belongs to "
                                "another repository"
                            )
                        scopes.append(discovery_observation.scope)
                        discovery_observations[dependency.observation_id.value] = (
                            discovery_observation
                        )
                    elif isinstance(dependency, m.AuthoritySupportDependency):
                        if (
                            dependency.authority.evidence_ref.repository_id
                            == repository_id
                        ):
                            scopes.append(
                                m.EvidenceScope(
                                    evidence_refs=(dependency.authority.evidence_ref,)
                                )
                            )
                    elif isinstance(dependency, m.FunctionalRouteSupport):
                        if dependency.repository_id == repository_id:
                            scopes.append(dependency.semantic_scope)

            if not scopes:
                scopes.append(m.EvidenceScope())

            pending.append(
                (
                    repository_id,
                    context_binding(
                        scope=m.evidence_scope_union(scopes),
                        origin=m.ContextOrigin.CHANGED_SUPPORT,
                    ),
                    tuple(sorted(source_observations)),
                    tuple(sorted(discovery_observations)),
                )
            )

        # All owner scopes and retained observation identities must be known
        # before issuing any context. An interrupted discovery writes nothing.
        retained = {context.repository_id: context for context in retained_contexts}
        result: list[m.InvestigationContextRef] = []
        for repository_id, binding, source_ids, discovery_ids in pending:
            previous = retained.get(repository_id)
            if previous is not None and self._context_covers(
                previous, binding, source_ids, discovery_ids
            ):
                result.append(previous)
            else:
                result.append(
                    self._context_issuer(
                        repository_id,
                        self._new_context_id(),
                        binding,
                        source_ids,
                        discovery_ids,
                    )
                )
        return tuple(result)

    def _context_covers(
        self,
        reference: m.InvestigationContextRef,
        binding: ContextBinding,
        source_ids: tuple[str, ...],
        discovery_ids: tuple[str, ...],
    ) -> bool:
        store = self._store_for_repository(reference.repository_id)
        identity = reference.context_id.value
        context = store.find_context_by_id(identity)
        if (
            context is None
            or context.repository_id != reference.repository_id
            or context.origin is not m.ContextOrigin.CHANGED_SUPPORT
            or context.state is not m.ContextState.LIVE
            or (context.expires_at is not None and context.expires_at <= self._clock())
            or not m.evidence_scope_contains(context.scope, binding.scope)
        ):
            return False
        return set(source_ids) <= {
            item.observation_id.value for item in store.list_context_evidence(identity)
        } and set(discovery_ids) <= {
            item.observation_id.value for item in store.list_context_discovery(identity)
        }

    def _issue_reestablishment_context(
        self,
        repository_id: str,
        context_id: str,
        binding: ContextBinding,
        source_observation_ids: tuple[str, ...],
        discovery_observation_ids: tuple[str, ...],
    ) -> m.InvestigationContextRef:
        def fixed_context_id() -> str:
            return context_id

        store = self._store_for_repository(repository_id)
        context = issue_context(
            store,
            binding=binding,
            repository_id=repository_id,
            request_id=m.RequestId(f"effects:{context_id}"),
            clock=self._clock,
            new_context_id=fixed_context_id,
        )
        for observation_id in source_observation_ids:
            store.add_context_evidence(context_id, observation_id)
        for observation_id in discovery_observation_ids:
            store.add_context_discovery_evidence(context_id, observation_id)
        return m.InvestigationContextRef(
            repository_id=repository_id,
            context_id=context.context_id,
        )

    def _conclusion_revision(
        self,
        ref: m.ConclusionRevisionRef,
    ) -> m.ConclusionRevision:
        store = self._store_for_ref(ref)
        revision = store.find_conclusion_revision(ref)
        if revision is not None:
            return revision
        raise RecordingValidationError(
            "affected conclusion revision is missing: "
            f"{ref.conclusion_id.value}@{ref.revision.value}"
        )

    def _support_state(
        self,
        repository_id: str,
        target: m.ConclusionRevisionRef | m.ConclusionRevision,
    ) -> m.SupportQualification | m.SupportUnavailable:
        support = self._support_for_repository(repository_id)
        store = self._store_for_repository(repository_id)
        try:
            return support.qualify_support(support.evaluate_revision(target))
        except (OSError,) + store.operational_errors:
            return m.SupportUnavailable("conclusion support evaluation is unavailable")

    def _surface_of(self, ref: m.ConclusionRevisionRef) -> m.SurfaceKey:
        store = self._store_for_ref(ref)
        return store.get_understanding(ref.understanding_id.value).surface

    def _premise_closure(
        self,
        direct: set[m.ConclusionRevisionRef],
        forced: set[m.ConclusionRevisionRef],
    ) -> tuple[set[m.ConclusionRevisionRef], set[m.ConclusionRevisionRef]]:
        """Read each reached reverse-index entry once, forced roots first."""
        traversal = _support_rules.premise_closure(direct, forced)
        position = next(traversal)
        while isinstance(position, m.ConclusionRevisionRef):
            position = traversal.send(
                self._support_dependents("PREMISE", position.label)
            )
        return position
