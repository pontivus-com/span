"""Support evaluation: gather typed observations, apply core support rules.

The deterministic decisions live in ``span.core.support_rules``. This service
only obtains present observations through ports and composes the resulting
canonical carriers.
"""

from __future__ import annotations

import datetime as _datetime
import typing as _typing
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace as _replace

from span.core import model as m
from span.core import support_rules as _rules
from span.core.recording import RecordingValidationError
from span.core.rejection import RejectionCauseKind
from span.ports.evidence import EvidenceSource
from span.ports.functional_pyramid import FunctionalPyramidRepositoryRuntime
from span.ports.lifecycle import (
    LifecycleAuthorityResolver,
    LifecycleStorePort,
)
from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY
from span.service.cancellation import checkpoint

__all__ = ["SupportService", "evidence_observation"]

_Extent = tuple[str, str, tuple[m.SourceRange, ...], int | None]
_Digests = tuple[str | None, str | None]
_observations: ContextVar[dict[_Extent, _Digests] | None] = ContextVar(
    "support_observations", default=None
)


@contextmanager
def evidence_observation() -> _typing.Iterator[None]:
    """Share exact digests across owners during one synchronous obtain."""
    token = _observations.set({})
    try:
        yield
    finally:
        _observations.reset(token)


def _digests(
    evidence: EvidenceSource,
    repository_id: str,
    locator: str,
    ranges: tuple[m.SourceRange, ...] = (),
    bounds: m.QueryBounds | None = None,
) -> _Digests:
    """Observe whole and optional range identities independently of recorded claims."""
    observations = _observations.get()
    key = (
        repository_id,
        locator,
        ranges,
        bounds.max_evidence_bytes if bounds else None,
    )
    if observations is not None and key in observations:
        return observations[key]
    whole = ranged = None
    if ranges:
        unit = evidence.read_exact(
            repository_id, m.EvidenceRequest(locator, ranges), bounds
        )
        if isinstance(unit, m.EvidenceUnit):
            whole = unit.content_fingerprint
            ranged = _rules.ranged_fingerprint(unit.content, ranges)
    else:
        whole = evidence.fingerprints(repository_id, (locator,)).get(locator)
    if observations is not None:
        observations[key] = whole, ranged
    return whole, ranged


def _same_fingerprint(left: str, right: str) -> bool:
    return left.split(":", 1)[-1] == right.split(":", 1)[-1]


def revision_owner(
    ref: m.ConclusionRevisionRef,
    repository_ids: tuple[str, ...],
    store_for_repository: _typing.Callable[[str], LifecycleStorePort],
) -> str | None:
    """Resolve the exact immutable revision in one registered owner."""
    owners = [
        repo
        for repo in repository_ids
        if store_for_repository(repo).has_conclusion_revision(
            ref.understanding_id.value,
            ref.conclusion_id.value,
            ref.revision.value,
        )
    ]
    if len(owners) > 1:
        raise RecordingValidationError(
            f"revision resolves to more than one registered repository: {ref.label}"
        )
    return owners[0] if owners else None


class SupportService:
    """Qualify exact supported content against present evidence."""

    def __init__(
        self,
        *,
        store: LifecycleStorePort,
        evidence: EvidenceSource,
        authority: LifecycleAuthorityResolver,
        clock=None,
        policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
        functional_route_resolver: (
            _typing.Callable[
                [m.FunctionalRouteSupport, m.SurfaceKey],
                tuple[
                    m.FunctionalPyramidParticipation
                    | m.FunctionalPyramidView
                    | m.FunctionalPyramidUnavailable,
                    m.FunctionalRouteIdentity | None,
                ],
            ]
            | None
        ) = None,
        repository_runtime: (
            _typing.Callable[[str], FunctionalPyramidRepositoryRuntime] | None
        ) = None,
        store_for_repository: _typing.Callable[[str], LifecycleStorePort] | None = None,
        premise_service: (
            _typing.Callable[[m.ConclusionRevisionRef], SupportService | None] | None
        ) = None,
    ) -> None:
        self._premise_service = premise_service
        self._store_for_repository = store_for_repository
        self._store = store
        self._evidence = evidence
        self._authority = authority
        self._clock = clock or (lambda: _datetime.datetime.now(_datetime.timezone.utc))
        self._policy = policy
        self._functional_route_resolver = functional_route_resolver
        self._repository_runtime = repository_runtime

    def evaluate_version(
        self,
        understanding_id: str,
        version: int | None = None,
    ) -> m.UnderstandingSupport:
        understanding = self._store.get_understanding(understanding_id)
        selected = understanding.current_version.value if version is None else version
        snapshot = self._store.get_version(understanding_id, selected)
        evaluations: list[m.ConclusionSupport] = []
        limitations: list[str] = []
        challenges = self._store.get_challenges(understanding_id)
        revisions = self._store.get_conclusions(understanding_id) if challenges else ()
        accepted = (
            self._store.accepted_understanding_effects(understanding.understanding_id)
            if challenges
            else ()
        )
        for ref in snapshot.conclusions:
            evaluation = self.evaluate_revision(ref)
            disputes = _rules.unsettled_challenges(
                ref, challenges, revisions, snapshot, accepted
            )
            evaluations.append(
                m.ConclusionSupport(
                    ref=ref,
                    evaluation=evaluation,
                    challenges=tuple(
                        m.ChallengeTargetRef(
                            item.facts.challenge_id, item.facts.target_version
                        )
                        for item in disputes
                    ),
                )
            )
            if evaluation.state is not m.SupportState.CURRENT:
                limitations.append(
                    f"{ref.conclusion_id.value}@{ref.revision.value}: "
                    f"{evaluation.state.value}"
                )
        states = tuple(item.evaluation.state for item in evaluations)
        return m.UnderstandingSupport(
            understanding_id=m.UnderstandingId(understanding_id),
            version=m.UnderstandingVersionNumber(selected),
            conclusions=tuple(evaluations),
            state=_rules.combine_states(states),
            observed_at=self._clock(),
            limitations=tuple(limitations),
        )

    def evaluate_revision(
        self, ref: m.ConclusionRevisionRef | m.ConclusionRevision
    ) -> m.SupportEvaluation:
        """Reuse an already loaded immutable revision, always evaluating live support."""
        revision = (
            ref
            if isinstance(ref, m.ConclusionRevision)
            else self._store.find_conclusion_revision(ref)
        )
        result = self._revision_eval(revision, frozenset())
        assert result is not None
        return result

    def current_for_retention(
        self, revision: m.ConclusionRevision
    ) -> m.SupportQualification | None:
        """FD-43 needs proof of CURRENT or a hold, never a partial evaluation."""
        result = self._revision_eval(revision, frozenset(), only_current=True)
        if result is None or result.state is not m.SupportState.CURRENT:
            return None
        return self.qualify_support(result)

    def unsettled_challenges(
        self, ref: m.ConclusionRevisionRef
    ) -> tuple[m.Challenge, ...]:
        challenges = self._store.get_challenges(ref.understanding_id.value)
        if not challenges:
            return ()
        understanding = self._store.get_understanding(ref.understanding_id.value)
        snapshot = self._store.get_version(
            ref.understanding_id.value, understanding.current_version.value
        )
        return _rules.unsettled_challenges(
            ref,
            challenges,
            self._store.get_conclusions(ref.understanding_id.value),
            snapshot,
            self._store.accepted_understanding_effects(ref.understanding_id),
        )

    def evaluate_command(
        self,
        command: m.RecordCommand,
    ) -> m.SupportEvaluation:
        """Qualify every support dependency declared by a command."""
        dependencies = m.command_support_dependencies(command)
        surface = self._command_surface(command)
        evaluations = tuple(
            self._dependency_eval(dependency, frozenset(), surface)
            for dependency in dependencies
        )
        state = _rules.combine_states(tuple(item.state for item in evaluations))
        reasons = tuple(
            item.reason
            for item in evaluations
            if item.state is not m.SupportState.CURRENT and item.reason
        )
        return _rules.evaluation(
            state, self._clock(), "; ".join(reasons), dependencies=dependencies
        )

    def assert_current(self, command: m.RecordCommand) -> None:
        """Reject acceptance when declared support is not current."""
        evaluation = self.evaluate_command(command)
        if evaluation.state is not m.SupportState.CURRENT:
            raise RecordingValidationError(
                "support is not current: "
                f"{evaluation.state.value}: {evaluation.reason}",
                cause_kind=RejectionCauseKind.SOURCE_DRIFT,
            )

    def assert_observations(
        self, observation_ids: tuple[m.SourceObservationId, ...]
    ) -> None:
        """Reject a run whose cited observation state is no longer current."""
        for observation_id in observation_ids:
            evaluation = self._source_eval(observation_id.value)
            if evaluation.state is not m.SupportState.CURRENT:
                raise RecordingValidationError(
                    "verification observation is not current: "
                    f"{observation_id.value}: {evaluation.state.value}",
                    cause_kind=RejectionCauseKind.SOURCE_DRIFT,
                )

    def evaluate_verification(self, run_id: str) -> m.VerificationSupport:
        """Qualify the exact observations cited by one independent run."""
        run = self._store.get_verification_run(run_id)
        observations = tuple(
            m.ObservationSupport(
                observation_id=observation,
                evaluation=self._source_eval(observation.value),
            )
            for observation in run.observations
        )
        state = _rules.combine_states(
            tuple(item.evaluation.state for item in observations)
        )
        limitations = tuple(
            f"{item.observation_id.value}: {item.evaluation.state.value}"
            for item in observations
            if item.evaluation.state is not m.SupportState.CURRENT
        )
        return m.VerificationSupport(
            run=run,
            observations=observations,
            state=state,
            observed_at=self._clock(),
            limitations=limitations,
        )

    def support_basis(self, dependency: m.SupportDependency) -> m.SupportBasis:
        """Load only the exact immutable facts required by the core projection."""
        observation: m.SourceObservation | m.DiscoveryObservation | None = None
        try:
            if isinstance(dependency, m.SourceSupport):
                observation = self._store.find_source_observation(
                    dependency.observation_id.value
                )
            elif isinstance(dependency, m.DiscoverySupport):
                observation = self._store.find_discovery_observation(
                    dependency.observation_id.value
                )
        except (OSError,) + self._store.operational_errors:
            observation = None
        return m.project_support_basis(dependency, observation)

    def qualify_support(self, value: m.SupportEvaluation) -> m.SupportQualification:
        bases = tuple(
            self.support_basis(finding.dependency)
            for finding in value.findings
            if finding.state is not m.SupportState.CURRENT
        )
        return m.compact_support(value, bases)

    def qualify_understanding(
        self, value: m.UnderstandingSupport
    ) -> m.UnderstandingQualification:
        return m.UnderstandingQualification(
            state=value.state,
            observed_at=value.observed_at,
            limitations=value.limitations,
            conclusions=tuple(
                m.ConclusionQualification(
                    ref=item.ref, evaluation=self.qualify_support(item.evaluation)
                )
                for item in value.conclusions
            ),
        )

    def qualify_verification(
        self, value: m.VerificationSupport
    ) -> m.VerificationQualification:
        return m.VerificationQualification(
            state=value.state,
            observed_at=value.observed_at,
            limitations=value.limitations,
            observations=tuple(
                m.ObservationQualification(
                    observation_id=item.observation_id,
                    evaluation=self.qualify_support(item.evaluation),
                )
                for item in value.observations
            ),
        )

    # -- dependency evaluation --------------------------------------------

    def _revision_eval(
        self,
        revision: m.ConclusionRevision | None,
        visited: frozenset[tuple[str, str, int]],
        *,
        only_current: bool = False,
    ) -> m.SupportEvaluation | None:
        if revision is None:
            return _rules.evaluation(
                m.SupportState.UNVERIFIABLE,
                self._clock(),
                "conclusion revision no longer exists",
            )
        key = m.ConclusionRevisionRef(
            revision.understanding_id, revision.conclusion_id, revision.revision
        ).sort_key
        if key in visited:
            return _rules.evaluation(
                m.SupportState.UNVERIFIABLE, self._clock(), "premise cycle"
            )
        if isinstance(revision.content, m.WithdrawnConclusion):
            return _rules.evaluation(
                m.SupportState.UNVERIFIABLE,
                self._clock(),
                "conclusion revision was withdrawn",
            )
        dependencies = tuple(revision.content.support)
        understanding = self._store.get_understanding(revision.understanding_id.value)
        # FD-15: no later dependency can restore CURRENT. FD-16 still requires
        # every finding in recorded order when returning an evaluation.
        positions = range(len(dependencies))
        order = (
            sorted(
                positions,
                key=lambda i: (
                    not isinstance(dependencies[i], m.SourceSupport),
                    not isinstance(dependencies[i], m.AuthoritySupportDependency),
                ),
            )
            if only_current
            else positions
        )
        observed: dict[int, m.SupportEvaluation] = {}
        branch = visited | {key}
        for index in order:
            result = self._dependency_eval(
                dependencies[index], branch, understanding.surface
            )
            if only_current and result.state is not m.SupportState.CURRENT:
                return None
            observed[index] = result
        evaluations = tuple((dependencies[i], observed[i]) for i in positions)
        state = _rules.combine_states(
            tuple(evaluation.state for _, evaluation in evaluations)
        )
        findings = tuple(
            m.DependencyFinding(
                dependency=dependency,
                state=evaluation.state,
                reason=evaluation.reason,
            )
            for dependency, evaluation in evaluations
        )
        reasons = tuple(
            evaluation.reason
            for _, evaluation in evaluations
            if evaluation.state is not m.SupportState.CURRENT and evaluation.reason
        )
        return _rules.evaluation(
            state,
            self._clock(),
            "; ".join(reasons),
            dependencies=dependencies,
            findings=findings,
            limitations=tuple(
                dict.fromkeys(
                    limitation
                    for _, evaluation in evaluations
                    for limitation in evaluation.limitations
                )
            ),
        )

    def _dependency_eval(
        self,
        dependency: m.SupportDependency,
        visited: frozenset[tuple[str, str, int]],
        surface: m.SurfaceKey | None,
    ) -> m.SupportEvaluation:
        checkpoint()
        if isinstance(dependency, m.SourceSupport):
            return self._source_eval(dependency.observation_id.value)
        if isinstance(dependency, m.DiscoverySupport):
            return self._discovery_eval(dependency.observation_id.value)
        if isinstance(dependency, m.PremiseSupport):
            return self._premise_eval(dependency.premise, visited)
        if isinstance(dependency, m.AuthoritySupportDependency):
            return self._authority_eval(dependency.authority, surface)
        if isinstance(dependency, m.FunctionalRouteSupport):
            return self._functional_route_eval(dependency, surface)
        raise TypeError("unhandled support dependency: " f"{type(dependency).__name__}")

    def _command_surface(self, command: m.RecordCommand) -> m.SurfaceKey | None:
        if isinstance(command, m.CreateUnderstandingCommand):
            return command.surface
        if isinstance(command, m.UpdateUnderstandingCommand):
            return self._store.get_understanding(command.understanding_id.value).surface
        return None

    def _functional_route_eval(
        self,
        dependency: m.FunctionalRouteSupport,
        surface: m.SurfaceKey | None,
    ) -> m.SupportEvaluation:
        if surface is None:
            return _rules.evaluation(
                m.SupportState.UNVERIFIABLE,
                self._clock(),
                "functional route support has no semantic owner surface",
            )
        if self._functional_route_resolver is None:
            raise RuntimeError("Functional Pyramid route evaluation is not configured")
        current, route_identity = self._functional_route_resolver(dependency, surface)
        return _rules.functional_route_state(
            recorded=dependency,
            current=current,
            current_route_identity=route_identity,
            observed_at=self._clock(),
        )

    def _source_eval(self, observation_id: str) -> m.SupportEvaluation:
        record = self._store.find_source_observation(observation_id)
        observed: str | None = None
        expected: str | None = None
        if record is not None:
            ranges = () if record.whole_file else record.delivered_ranges
            observed, ranged = _digests(
                self._evidence,
                record.repository_id,
                record.evidence.locator,
                ranges,
                self._policy.default_query_bounds if ranges else None,
            )
            expected = record.content_digest.value
            if ranges and observed is not None:
                original = record.evidence.revision_or_fingerprint
                if ranged is None:
                    # An unbound range must match the original whole file.
                    expected = original
                elif original is None or not _same_fingerprint(expected, original):
                    # Legacy rows recording whole-file identity retain that check.
                    observed = ranged
        evaluation = _rules.source_state(
            record=record,
            observed_fingerprint=observed,
            expected_fingerprint=expected,
            observed_at=self._clock(),
        )
        dependency = m.SourceSupport(
            observation_id=m.SourceObservationId(observation_id)
        )
        return _replace(
            evaluation,
            dependencies=(dependency,),
            findings=(
                m.DependencyFinding(
                    dependency=dependency,
                    state=evaluation.state,
                    reason=evaluation.reason,
                ),
            ),
        )

    def _discovery_eval(self, observation_id: str) -> m.SupportEvaluation:
        record = self._store.find_discovery_observation(observation_id)
        observed: str | None = None
        if record is not None:
            pairs, _ = self._evidence.list_inventory_entries(
                record.repository_id, record.scope
            )
            observed = _rules.discovery_membership_fingerprint(pairs)
        return _rules.discovery_state(
            record=record,
            observed_fingerprint=observed,
            observed_at=self._clock(),
        )

    def _authority_eval(
        self,
        binding: m.AuthorityBinding,
        surface: m.SurfaceKey | None,
    ) -> m.SupportEvaluation:
        reference = binding.evidence_ref
        authority: LifecycleAuthorityResolver = self._authority
        evidence = self._evidence
        if self._repository_runtime is not None:
            runtime = self._repository_runtime(reference.repository_id)
            authority = (
                runtime.store
                if self._store_for_repository is None
                else self._store_for_repository(reference.repository_id)
            )
            evidence = runtime.evidence
        elif surface is not None and reference.repository_id != surface.repository_id:
            raise RuntimeError(
                "repository-qualified authority evaluation is not configured"
            )
        try:
            declared: m.AuthorityBinding | None = authority.resolve_authority(
                reference.repository_id, reference.evidence_id.value
            )
        except RecordingValidationError:
            declared = None
        observed: str | None = None
        if declared is not None:
            locator = declared.evidence_ref.locator
            observed, _ = _digests(evidence, reference.repository_id, locator)
        return _rules.authority_state(
            recorded=binding,
            declared=declared,
            observed_fingerprint=observed,
            observed_at=self._clock(),
        )

    def _premise_owner(self, premise: m.ConclusionRevisionRef) -> SupportService | None:
        if self._premise_service is not None:
            return self._premise_service(premise)
        return (
            self
            if self._store.has_conclusion_revision(
                premise.understanding_id.value,
                premise.conclusion_id.value,
                premise.revision.value,
            )
            else None
        )

    def premise_exists(self, premise: m.ConclusionRevisionRef) -> bool:
        return self._premise_owner(premise) is not None

    def _premise_eval(
        self,
        premise: m.ConclusionRevisionRef,
        visited: frozenset[tuple[str, str, int]],
    ) -> m.SupportEvaluation:
        if premise.sort_key in visited:
            return _rules.evaluation(
                m.SupportState.UNVERIFIABLE, self._clock(), "premise cycle"
            )
        try:
            owner = self._premise_owner(premise)
        except RecordingValidationError:
            return _rules.evaluation(
                m.SupportState.UNVERIFIABLE, self._clock(), "premise owner is ambiguous"
            )
        if owner is None:
            return _rules.premise_membership_state(
                exists=False,
                in_current_membership=False,
                withdrawn=False,
                observed_at=self._clock(),
            )
        return owner._premise_membership_eval(premise, visited)

    def _premise_membership_eval(
        self,
        premise: m.ConclusionRevisionRef,
        visited: frozenset[tuple[str, str, int]],
    ) -> m.SupportEvaluation:
        revision = self._store.find_conclusion_revision(premise)
        in_membership = False
        withdrawn = False
        if revision is not None:
            understanding = self._store.get_understanding(
                premise.understanding_id.value
            )
            current = self._store.get_version(
                premise.understanding_id.value,
                understanding.current_version.value,
            )
            lineage_ref = next(
                (
                    ref
                    for ref in current.conclusions
                    if ref.conclusion_id == premise.conclusion_id
                ),
                None,
            )
            in_membership = lineage_ref == premise
            lineage_revision = revision if in_membership else None
            if not in_membership and lineage_ref is not None:
                lineage_revision = self._store.find_conclusion_revision(lineage_ref)
            withdrawn = isinstance(
                lineage_revision.content if lineage_revision else None,
                m.WithdrawnConclusion,
            )
        membership = _rules.premise_membership_state(
            exists=revision is not None,
            in_current_membership=in_membership,
            withdrawn=withdrawn,
            observed_at=self._clock(),
        )
        if membership.state is not m.SupportState.CURRENT:
            return membership
        evaluation = self._revision_eval(revision, visited)
        assert evaluation is not None
        disputes = self.unsettled_challenges(premise)
        if not disputes:
            return evaluation
        repository = self._store.get_understanding(
            premise.understanding_id.value
        ).surface.repository_id
        return _replace(
            evaluation,
            limitations=(
                *evaluation.limitations,
                *(
                    f"Premise {premise.label} in repository {repository} "
                    f"has unsettled challenge {item.facts.challenge_id.value}; "
                    f"inspect target version {item.facts.target_version.value} "
                    "and resolve before unqualified reliance"
                    for item in disputes
                ),
            ),
        )
