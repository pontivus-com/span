"""Durable bound delivery coordinates (L1–L4, FD-54–57, TD §13).

Only selectors, exact selected coordinates and state fingerprints are stored.
No public result bodies, authority facts or source bytes are retained here.
"""

from __future__ import annotations

import datetime as _datetime
import enum as _enum
from dataclasses import dataclass as _dataclass

from span.core.model.answers import ResultKind, SupportParent, support_parent_valid
from span.core.model.investigation import InvestigationContextRef
from span.core.model.surfaces import (
    AcceptedDependencyEffect,
    ChangeReason,
    SurfaceKey,
    StatusSubject,
    SurfaceStatusSubject,
    QuestionStatusSubject,
    UnderstandingStatusSubject,
)
from span.core.model.understanding import (
    AcceptedChallengeDispositionRef,
    ReceiptRetrievalSelector,
)
from span.core.model.commands import AskRequest
from span.core.model.functional_pyramid import (
    FunctionalPyramidCandidateSelector,
    FunctionalPyramidDirectorySelector,
    FunctionalPyramidId,
    FunctionalPyramidPlacementView,
    FunctionalPyramidReceiptSelector,
    FunctionalPyramidSelector,
    FunctionalPyramidVersion,
)
from span.core.model.primitives import (
    ChallengeId,
    ConclusionRevisionRef,
    ContentDigest,
    VerificationRunId,
    _require_non_empty,
    _require_non_negative_int,
)


class DeliveryCollection(_enum.Enum):
    SURFACE_OUTCOMES = "surface_outcomes"
    SURFACE_DETAIL = "surface_detail"
    PLACEMENTS = "placements"
    UNRESOLVED = "unresolved"
    MEMBER_REPOSITORY_IDS = "member_repository_ids"
    STATUS_FINDINGS = "status_findings"
    VALIDATION_FINDINGS = "validation_findings"
    GRAPH_FINDINGS = "graph_findings"
    MEMBER_DECLARATION_REFS = "member_declaration_refs"
    PARTICIPATION_EFFECTS = "participation_effects"
    ACCEPTED_DEPENDENCY_EFFECTS = "accepted_dependency_effects"
    DEPENDENT_EFFECT_REFS = "dependent_effect_refs"
    VERIFICATION_HISTORY = "verification_history"
    EVIDENCE_REFS = "evidence_refs"
    AUDIT_BASIS = "audit_basis"
    VERIFICATION_OBSERVATIONS = "verification_observations"
    ENVIRONMENT_LIMITATIONS = "environment_limitations"
    OBSERVATION_QUALIFICATIONS = "observation_qualifications"
    SUPPORT_FINDINGS = "support_findings"
    LIMITATIONS = "limitations"
    CHALLENGE_DISPOSITIONS = "challenge_dispositions"
    RESOLUTION_CONCLUSIONS = "resolution_conclusions"
    RESOLUTION_WITHDRAWN = "resolution_withdrawn"
    RESOLUTION_EVIDENCE = "resolution_evidence"
    VERIFICATION_RUNS = "verification_runs"
    ACCEPTED_REVISION_EFFECTS = "accepted_revision_effects"
    HISTORICAL_UNDERSTANDING_VERSIONS = "historical_understanding_versions"
    HISTORICAL_VERIFICATION_RUN_IDS = "historical_verification_run_ids"
    HISTORICAL_CHALLENGE_IDS = "historical_challenge_ids"
    RECORDED_REVISION_EFFECTS = "recorded_revision_effects"
    ACCEPTED_CHALLENGE_DISPOSITIONS = "accepted_challenge_dispositions"
    AFFECTED_SURFACES = "affected_surfaces"
    AFFECTED_CONCLUSIONS = "affected_conclusions"
    PRIOR_CONCLUSIONS = "prior_conclusions"
    CHALLENGE_TARGETS = "challenge_targets"
    CHALLENGE_EVIDENCE = "challenge_evidence"
    CONCLUSIONS = "conclusions"
    GROUPS = "groups"
    GROUP_CONCLUSIONS = "group_conclusions"
    GAPS = "gaps"
    HISTORICAL = "historical"
    CHANGED_EVIDENCE = "changed_evidence"
    MISSING = "missing"
    SOURCE_POINTERS = "source_pointers"
    PENDING_REFS = "pending_refs"
    STALE_REFS = "stale_refs"
    DESCENDANTS = "descendants"
    VERIFICATION = "verification"
    AUDIT_CONCLUSIONS = "audit_conclusions"
    CHALLENGES = "challenges"
    CURATIONS = "curations"
    AMBIGUOUS_CANDIDATES = "ambiguous_candidates"


GovernanceReadSelector = (
    FunctionalPyramidDirectorySelector
    | FunctionalPyramidSelector
    | FunctionalPyramidCandidateSelector
    | FunctionalPyramidReceiptSelector
)


@_dataclass(frozen=True)
class DirectoryReadBinding:
    selector: FunctionalPyramidDirectorySelector
    owner_repository_id: str
    placements: tuple[FunctionalPyramidPlacementView, ...]
    unresolved_count: int

    def __post_init__(self) -> None:
        _require_non_empty("owner_repository_id", self.owner_repository_id)
        if self.selector.after is not None:
            raise ValueError("a selection binds the original obtain, not its cursor")
        _require_non_negative_int("unresolved_count", self.unresolved_count)
        if len(set(self.placements)) != len(self.placements):
            raise ValueError("directory placement coordinates must be distinct")


@_dataclass(frozen=True)
class PyramidStatusReadBinding:
    selector: FunctionalPyramidSelector
    pyramid_id: FunctionalPyramidId
    version: FunctionalPyramidVersion
    member_repository_ids: tuple[str, ...]
    findings_count: int

    def __post_init__(self) -> None:
        _require_non_negative_int("findings_count", self.findings_count)
        if not self.member_repository_ids or len(
            set(self.member_repository_ids)
        ) != len(self.member_repository_ids):
            raise ValueError(
                "status binding requires distinct active member identities"
            )


@_dataclass(frozen=True)
class PyramidCandidateReadBinding:
    selector: FunctionalPyramidCandidateSelector
    version: FunctionalPyramidVersion | None
    validation_count: int
    graph_count: int

    def __post_init__(self) -> None:
        _require_non_negative_int("validation_count", self.validation_count)
        _require_non_negative_int("graph_count", self.graph_count)


@_dataclass(frozen=True)
class PyramidReceiptReadBinding:
    selector: FunctionalPyramidReceiptSelector
    member_repository_ids: tuple[str, ...]
    declaration_count: int
    participation_count: int
    dependency_count: int
    historical: bool

    def __post_init__(self) -> None:
        _require_non_negative_int("declaration_count", self.declaration_count)
        _require_non_negative_int("participation_count", self.participation_count)
        _require_non_negative_int("dependency_count", self.dependency_count)


GovernanceReadBinding = (
    DirectoryReadBinding
    | PyramidStatusReadBinding
    | PyramidCandidateReadBinding
    | PyramidReceiptReadBinding
)


@_dataclass(frozen=True)
class DeliveryRange:
    """One exact ordered collection occurrence; offsets are collection-local."""

    collection: DeliveryCollection
    start: int
    count: int
    parent: (
        str
        | SurfaceKey
        | ChallengeId
        | ConclusionRevisionRef
        | VerificationRunId
        | SupportParent
        | AcceptedChallengeDispositionRef
        | ReceiptRetrievalSelector
        | StatusSubject
        | None
    ) = None

    def __post_init__(self) -> None:
        _require_non_negative_int("range start", self.start)
        if self.count <= 0:
            raise ValueError("delivery range must advance")
        collection = self.collection
        parent = self.parent
        if collection is DeliveryCollection.GROUP_CONCLUSIONS:
            valid = isinstance(parent, str) and bool(parent)
        elif collection is DeliveryCollection.SURFACE_DETAIL:
            valid = (
                isinstance(parent, str)
                and parent.isascii()
                and parent.isdecimal()
                and (parent == "0" or not parent.startswith("0"))
            )
        elif collection is DeliveryCollection.AFFECTED_CONCLUSIONS:
            valid = isinstance(parent, SurfaceKey)
        elif collection in (
            DeliveryCollection.PLACEMENTS,
            DeliveryCollection.UNRESOLVED,
        ):
            valid = parent is None or isinstance(parent, SurfaceKey)
        elif collection in (
            DeliveryCollection.PENDING_REFS,
            DeliveryCollection.STALE_REFS,
        ):
            valid = isinstance(
                parent,
                (
                    SurfaceStatusSubject,
                    QuestionStatusSubject,
                    UnderstandingStatusSubject,
                ),
            )
        elif collection is DeliveryCollection.DESCENDANTS:
            valid = isinstance(parent, SurfaceStatusSubject)
        elif collection is DeliveryCollection.CHALLENGE_TARGETS:
            valid = isinstance(parent, (ChallengeId, ReceiptRetrievalSelector))
        elif collection in (
            DeliveryCollection.CHALLENGE_EVIDENCE,
            DeliveryCollection.CHALLENGE_DISPOSITIONS,
        ):
            valid = isinstance(parent, ChallengeId)
        elif collection in (
            DeliveryCollection.EVIDENCE_REFS,
            DeliveryCollection.AUDIT_BASIS,
        ):
            valid = isinstance(parent, ConclusionRevisionRef)
        elif collection in (
            DeliveryCollection.VERIFICATION_OBSERVATIONS,
            DeliveryCollection.ENVIRONMENT_LIMITATIONS,
            DeliveryCollection.OBSERVATION_QUALIFICATIONS,
        ):
            valid = isinstance(parent, VerificationRunId)
        elif collection in (
            DeliveryCollection.SUPPORT_FINDINGS,
            DeliveryCollection.LIMITATIONS,
        ):
            valid = isinstance(parent, tuple) and support_parent_valid(
                parent, run_allowed=collection is DeliveryCollection.LIMITATIONS
            )
        elif collection in (
            DeliveryCollection.RESOLUTION_CONCLUSIONS,
            DeliveryCollection.RESOLUTION_WITHDRAWN,
            DeliveryCollection.RESOLUTION_EVIDENCE,
        ):
            valid = isinstance(parent, AcceptedChallengeDispositionRef)
        elif collection in (
            DeliveryCollection.HISTORICAL_UNDERSTANDING_VERSIONS,
            DeliveryCollection.HISTORICAL_VERIFICATION_RUN_IDS,
            DeliveryCollection.HISTORICAL_CHALLENGE_IDS,
        ):
            valid = isinstance(parent, ReceiptRetrievalSelector)
        elif collection in (
            DeliveryCollection.ACCEPTED_DEPENDENCY_EFFECTS,
            DeliveryCollection.DEPENDENT_EFFECT_REFS,
        ):
            valid = parent is None or isinstance(parent, ReceiptRetrievalSelector)
        else:
            valid = parent is None
        if not valid:
            raise ValueError("delivery range has the wrong parent")


@_dataclass(frozen=True)
class OrdinaryReadBinding:
    """One exact ordinary obtain, including all selected verification history."""

    repository_id: str
    request: AskRequest
    result_kind: ResultKind
    ranges: tuple[DeliveryRange, ...]
    history_run_ids: tuple[VerificationRunId, ...] = ()

    def __post_init__(self) -> None:
        _require_non_empty("OrdinaryReadBinding.repository_id", self.repository_id)
        if self.request.evidence is not None or self.request.continuation is not None:
            raise ValueError("delivery requires a pure obtain selector")
        if self.result_kind not in (
            ResultKind.SURFACE_SET,
            ResultKind.ANSWER,
            ResultKind.GAP,
            ResultKind.AMBIGUOUS_SURFACE,
            ResultKind.RETRIEVED_UNDERSTANDING,
            ResultKind.RETRIEVED_RECEIPT,
        ):
            raise ValueError("ordinary read binding has an unsupported result")
        if len(set(self.history_run_ids)) != len(self.history_run_ids):
            raise ValueError("history requires distinct exact run identities")
        if sum(
            r.count
            for r in self.ranges
            if r.collection is DeliveryCollection.VERIFICATION_HISTORY
        ) != len(self.history_run_ids):
            raise ValueError("history membership differs from the delivery ranges")


ReadBinding = GovernanceReadBinding | OrdinaryReadBinding


@_dataclass(frozen=True)
class AcceptedWriteBinding:
    """An accepted receipt identity and its stable public collection positions."""

    selector: ReceiptRetrievalSelector | FunctionalPyramidReceiptSelector
    result_kind: ResultKind
    ranges: tuple[DeliveryRange, ...]
    contexts: tuple[InvestigationContextRef, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.selector, FunctionalPyramidReceiptSelector):
            valid = self.result_kind is ResultKind.FUNCTIONAL_PYRAMID_RECORDED
        else:
            valid = self.result_kind in (
                ResultKind.UNDERSTANDING_RECORDED,
                ResultKind.CHALLENGED,
            )
        if not valid:
            raise ValueError("accepted selection does not match its receipt kind")


@_dataclass(frozen=True)
class ChangedSurfaceSelection:
    """Immutable considered surface and exact per-revision cause coordinates."""

    surface: SurfaceKey
    reasons: tuple[ChangeReason, ...]
    effects: tuple[AcceptedDependencyEffect, ...]

    def __post_init__(self) -> None:
        if not self.reasons or any(
            item.surface != self.surface for item in self.effects
        ):
            raise ValueError(
                "completed change must preserve its exact owner and causes"
            )
        if len({item.ref for item in self.effects}) != len(self.effects):
            raise ValueError("completed change has duplicate revision coordinates")


@_dataclass(frozen=True)
class CompletedChangeBinding:
    """Completed traversal membership; no copied qualification or statement."""

    surfaces: tuple[ChangedSurfaceSelection, ...]
    contexts: tuple[InvestigationContextRef, ...]

    def __post_init__(self) -> None:
        if len({item.surface for item in self.surfaces}) != len(self.surfaces):
            raise ValueError("completed change has duplicate surfaces")

    @property
    def ranges(self) -> tuple[DeliveryRange, ...]:
        result: list[DeliveryRange] = []
        for index, surface in enumerate(self.surfaces):
            result.append(DeliveryRange(DeliveryCollection.AFFECTED_SURFACES, index, 1))
            if len(surface.effects) > 1:
                result.append(
                    DeliveryRange(
                        DeliveryCollection.AFFECTED_CONCLUSIONS,
                        1,
                        len(surface.effects) - 1,
                        surface.surface,
                    )
                )
        return tuple(result)

    @property
    def refs(self) -> tuple[ConclusionRevisionRef, ...]:
        return tuple(
            effect.ref for surface in self.surfaces for effect in surface.effects
        )


SelectionBinding = ReadBinding | AcceptedWriteBinding | CompletedChangeBinding


@_dataclass(frozen=True)
class DeliverySelection:
    """One typed selection, bound to evaluated or immutable coordinates."""

    selection_id: str
    created_at: _datetime.datetime
    expires_at: _datetime.datetime
    state_fingerprint: ContentDigest
    binding: SelectionBinding

    def __post_init__(self) -> None:
        _require_non_empty("selection_id", self.selection_id)
        if (
            self.created_at.utcoffset() is None
            or self.expires_at.utcoffset() is None
            or self.expires_at <= self.created_at
        ):
            raise ValueError("delivery lifetime must be positive and timezone-aware")


@_dataclass(frozen=True)
class DeliveryPosition:
    """One issued position in a collection at an exact evaluated state."""

    collection: DeliveryCollection
    offset: int
    state_fingerprint: ContentDigest
    parent: (
        str
        | SurfaceKey
        | ChallengeId
        | ConclusionRevisionRef
        | VerificationRunId
        | SupportParent
        | AcceptedChallengeDispositionRef
        | ReceiptRetrievalSelector
        | StatusSubject
        | None
    ) = None

    def __post_init__(self) -> None:
        _require_non_negative_int("delivery offset", self.offset)
        DeliveryRange(self.collection, self.offset, 1, self.parent)


def delivery_extents(
    binding: SelectionBinding,
) -> tuple[tuple[DeliveryCollection, int], ...]:
    """The exact ordered collections, with ordinal coordinates for findings."""
    if isinstance(
        binding, (OrdinaryReadBinding, AcceptedWriteBinding, CompletedChangeBinding)
    ):
        return tuple((item.collection, item.count) for item in binding.ranges)
    if isinstance(binding, DirectoryReadBinding):
        return (
            (DeliveryCollection.PLACEMENTS, len(binding.placements)),
            (DeliveryCollection.UNRESOLVED, binding.unresolved_count),
        )
    if isinstance(binding, PyramidStatusReadBinding):
        return (
            (
                DeliveryCollection.MEMBER_REPOSITORY_IDS,
                len(binding.member_repository_ids),
            ),
            (DeliveryCollection.STATUS_FINDINGS, binding.findings_count),
        )
    if isinstance(binding, PyramidReceiptReadBinding):
        return (
            (
                DeliveryCollection.MEMBER_REPOSITORY_IDS,
                len(binding.member_repository_ids),
            ),
            (DeliveryCollection.MEMBER_DECLARATION_REFS, binding.declaration_count),
            (DeliveryCollection.PARTICIPATION_EFFECTS, binding.participation_count),
            (
                (
                    DeliveryCollection.DEPENDENT_EFFECT_REFS
                    if binding.historical
                    else DeliveryCollection.ACCEPTED_DEPENDENCY_EFFECTS
                ),
                binding.dependency_count,
            ),
        )
    return (
        (DeliveryCollection.VALIDATION_FINDINGS, binding.validation_count),
        (DeliveryCollection.GRAPH_FINDINGS, binding.graph_count),
    )


def _delivery_ranges(binding: SelectionBinding) -> tuple[DeliveryRange, ...]:
    if isinstance(
        binding, (OrdinaryReadBinding, AcceptedWriteBinding, CompletedChangeBinding)
    ):
        return binding.ranges
    return tuple(
        DeliveryRange(collection, 0, count)
        for collection, count in delivery_extents(binding)
        if count
    )


def delivery_position(
    selection: DeliverySelection, delivered: int
) -> DeliveryPosition | None:
    """Map a complete ordered prefix to its first undelivered coordinate."""
    _require_non_negative_int("delivered", delivered)
    for item in _delivery_ranges(selection.binding):
        if delivered < item.count:
            return DeliveryPosition(
                item.collection,
                item.start + delivered,
                selection.state_fingerprint,
                item.parent,
            )
        delivered -= item.count
    if delivered:
        raise ValueError("delivery prefix exceeds its selection")
    return None


def delivery_offset(
    selection: DeliverySelection, position: DeliveryPosition
) -> tuple[int, int]:
    """Return absolute progress and remaining items in the named collection."""
    if position.state_fingerprint != selection.state_fingerprint:
        raise ValueError("delivery position belongs to a different evaluated state")
    preceding = 0
    for item in _delivery_ranges(selection.binding):
        if (
            item.collection is position.collection
            and item.parent == position.parent
            and item.start <= position.offset < item.start + item.count
        ):
            return (
                preceding + position.offset - item.start,
                item.start + item.count - position.offset,
            )
        preceding += item.count
    raise ValueError("delivery position is outside its selection")
