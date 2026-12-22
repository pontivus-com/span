"""Answer, gap, ambiguity, rejection, and change results.

Part of the canonical domain carrier package. Import through
``span.core.model`` rather than this module.
"""

from __future__ import annotations

import datetime as _datetime
import enum as _enum
import typing as _typing
from dataclasses import dataclass as _dataclass
from dataclasses import InitVar as _InitVar
from dataclasses import replace as _replace

from span.core.model.claims import AssertionNature
from span.core.model.effects import (
    ChangedConclusion,
    ChangedSurface,
    EffectDisposition,
    effect_is_actionable,
)
from span.core.model.outcomes import (
    UnderstandingRecorded,
    RecordedRevisionEffect,
    VerificationRecorded,
)
from span.core.model.functional_pyramid import (
    FunctionalPyramidAction,
    FunctionalPyramidCandidate,
    FunctionalPyramidId,
    FunctionalPyramidParticipation,
    FunctionalPyramidParticipationEffect,
    FunctionalPyramidPlacementView,
    FunctionalPyramidPublicFinding,
    FunctionalPyramidValidationFinding,
    FunctionalPyramidReceiptSelector,
    FunctionalPyramidStatus,
    FunctionalPyramidUnavailable,
    FunctionalPyramidVersion,
    FunctionalPyramidView,
    RetrievedFunctionalPyramidReceipt,
)
from span.core.model.investigation import (
    EvidenceAdmissionView,
    EvidenceRequest,
    InvestigationContextRef,
)
from span.core.model.primitives import (
    ChallengeId,
    SourceObservationId,
    VerificationRunId,
    UnderstandingVersionRef,
    ConclusionRevisionRef,
    EvidenceRef,
    EvidenceScope,
    UnderstandingVersionNumber,
    SupportState,
    _require_non_empty,
)
from span.core.model.support import (
    SupportQualification,
    SupportFinding,
    SupportBasis,
    ObservationQualification,
    VerificationView,
)
from span.core.model.surfaces import (
    AcceptedDependencyEffect,
    SurfaceAction,
    SurfaceKey,
    SurfaceStatus,
    StatusSubject,
    SurfaceStatusSubject,
    PendingConclusionRef,
    StaleConclusionRef,
    SurfaceStatusSummary,
)
from span.core.model.understanding import (
    AcceptedChallengeDisposition,
    AcceptedChallengeDispositionRef,
    AcceptedRevisionEffect,
    AuditConclusion,
    ChallengeView,
    CurationDisposition,
    PendingCuration,
    ReceiptRetrievalSelector,
    RecordedQuestionGap,
    RetrievedReceipt,
    RetrievedUnderstanding,
)
from span.core.rejection import RejectionCauseKind


class GapReason(_enum.Enum):
    """The exhaustive semantic gap reasons (FD-25)."""

    INVALIDATED = "invalidated"
    UNVERIFIABLE = "unverifiable"
    PENDING_CURATION = "pending_curation"
    DISPUTED = "disputed"
    UNASSESSED = "unassessed"


@_dataclass(frozen=True)
class ConclusionView:
    """One current conclusion with the content the agent needs (F6, F7).

    The support evaluation is projected once. The view carries the statement,
    nature, scope, support, and the evidence references the conclusion cites,
    so a current answer never requires a second retrieval.
    """

    ref: ConclusionRevisionRef
    statement: str
    assertion_nature: AssertionNature
    scope: EvidenceScope
    support: SupportQualification
    evidence: tuple[EvidenceRef, ...] = ()

    def __post_init__(self) -> None:
        _require_non_empty("ConclusionView.statement", self.statement)


@_dataclass(frozen=True)
class AnswerGroup:
    """One recorded question's current conclusions in the document view."""

    question: str
    conclusions: tuple[ConclusionView, ...]

    def __post_init__(self) -> None:
        _require_non_empty("AnswerGroup.question", self.question)
        if not self.conclusions:
            raise ValueError("an AnswerGroup requires a current conclusion")


@_dataclass(frozen=True)
class Answer:
    """Current content for one surface (FD-23, FD-24, FD-28)."""

    surface: SurfaceKey
    status: SurfaceStatus
    functional_pyramid: (
        FunctionalPyramidView
        | FunctionalPyramidUnavailable
        | FunctionalPyramidParticipation
    )
    conclusions: tuple[ConclusionView, ...] = ()
    groups: tuple[AnswerGroup, ...] = ()
    gaps: tuple[RecordedQuestionGap, ...] = ()
    verification: tuple[VerificationView, ...] = ()
    admission: EvidenceAdmissionView | None = None
    omitted: tuple[str, ...] = ()
    truncated: bool = False
    selection_id: str | None = None
    continuation: str | None = None

    embedded: _InitVar[bool] = False

    def __post_init__(self, embedded: bool) -> None:
        _validate_enclosing_delivery(
            self.selection_id, self.continuation, self.omitted, self.truncated, embedded
        )
        if self.status.partial and not self.truncated:
            raise ValueError("partial status requires an enclosing continuation")
        if (
            isinstance(self.functional_pyramid, FunctionalPyramidView)
            and self.functional_pyramid.truncated
            and not self.truncated
        ):
            raise ValueError("partial governance requires an enclosing continuation")
        if not self.conclusions and not self.groups:
            raise ValueError("an Answer requires at least one current conclusion")
        if self.status.surface != self.surface:
            raise ValueError("Answer.status must describe Answer.surface")


@_dataclass(frozen=True)
class HistoricalConclusion:
    """One non-current conclusion served as historical content in a Gap.

    ``L2`` requires unsupported content to appear as historical content, not
    only as a reference. The carrier keeps the exact revision identity, the
    understanding version that holds it, the statement the agent needs, the
    evidence references the conclusion cites, and the present non-current
    support state that makes it historical. Evidence bodies are never copied.
    """

    ref: ConclusionRevisionRef
    understanding_version: UnderstandingVersionNumber
    statement: str
    state: SupportState
    evidence: tuple[EvidenceRef, ...] = ()

    def __post_init__(self) -> None:
        _require_non_empty("HistoricalConclusion.statement", self.statement)
        if self.state is SupportState.CURRENT:
            raise ValueError(
                "HistoricalConclusion.state must be non-current; a current "
                "conclusion belongs in Answer.conclusions"
            )


@_dataclass(frozen=True)
class Gap:
    """No current conclusion, with exactly one semantic reason (FD-25)."""

    surface: SurfaceKey
    status: SurfaceStatus
    functional_pyramid: (
        FunctionalPyramidView
        | FunctionalPyramidUnavailable
        | FunctionalPyramidParticipation
    )
    reason: GapReason
    recovery: str
    changed_evidence: tuple[EvidenceRef, ...] = ()
    historical: tuple[HistoricalConclusion, ...] = ()
    missing: tuple[str, ...] = ()
    source_pointers: tuple[EvidenceRequest, ...] = ()
    admission: EvidenceAdmissionView | None = None
    omitted: tuple[str, ...] = ()
    truncated: bool = False
    selection_id: str | None = None
    continuation: str | None = None

    embedded: _InitVar[bool] = False

    def __post_init__(self, embedded: bool) -> None:
        _validate_enclosing_delivery(
            self.selection_id, self.continuation, self.omitted, self.truncated, embedded
        )
        if self.status.partial and not self.truncated:
            raise ValueError("partial status requires an enclosing continuation")
        if (
            isinstance(self.functional_pyramid, FunctionalPyramidView)
            and self.functional_pyramid.truncated
            and not self.truncated
        ):
            raise ValueError("partial governance requires an enclosing continuation")
        _require_non_empty("Gap.recovery", self.recovery)
        if self.status.surface != self.surface:
            raise ValueError("Gap.status must describe Gap.surface")


@_dataclass(frozen=True)
class SurfaceDeclared:
    """One exact accepted surface boundary coordinate."""

    receipt_selector: ReceiptRetrievalSelector
    committed_at: _datetime.datetime
    action: SurfaceAction
    surface: SurfaceKey
    boundary_version: int


@_dataclass(frozen=True)
class AmbiguousSurface:
    """A reference resolves to more than one granularity (FD-26)."""

    reference: str
    candidates: tuple[SurfaceKey, ...]
    missing_decision: str
    selection_id: str | None = None
    continuation: str | None = None
    omitted: tuple[str, ...] = ()
    truncated: bool = False

    def __post_init__(self) -> None:
        _validate_enclosing_delivery(
            self.selection_id, self.continuation, self.omitted, self.truncated
        )
        _require_non_empty("AmbiguousSurface.reference", self.reference)
        _require_non_empty("AmbiguousSurface.missing_decision", self.missing_decision)
        if len(self.candidates) < 2:
            raise ValueError("AmbiguousSurface requires at least two candidates")
        if len(set(self.candidates)) != len(self.candidates):
            raise ValueError("AmbiguousSurface candidates must be distinct")


@_dataclass(frozen=True)
class Unavailable:
    """An operational failure, distinct from an empty result (FD-27, FD-39)."""

    operation: str
    failure: str
    recovery: str

    def __post_init__(self) -> None:
        _require_non_empty("Unavailable.operation", self.operation)
        _require_non_empty("Unavailable.failure", self.failure)
        _require_non_empty("Unavailable.recovery", self.recovery)


@_dataclass(frozen=True)
class Rejected:
    """An actionable rejection, distinct from replay (FD-39, FD-41).

    ``cause`` is the server's exact validation message. ``cause_kind`` is the
    typed reason; the adapter copies both and never re-derives them from text.
    """

    identity: str
    required_action: str
    cause_kind: RejectionCauseKind
    cause: str
    current_version: int | None = None
    current_boundary_version: int | None = None

    def __post_init__(self) -> None:
        _require_non_empty("Rejected.identity", self.identity)
        _require_non_empty("Rejected.required_action", self.required_action)
        _require_non_empty("Rejected.cause", self.cause)
        if self.current_version is not None and self.current_version < 1:
            raise ValueError("Rejected.current_version must be positive")
        if (
            self.current_boundary_version is not None
            and self.current_boundary_version < 1
        ):
            raise ValueError("Rejected.current_boundary_version must be positive")


@_dataclass(frozen=True)
class FunctionalPyramidRecorded:
    """Accepted Functional Pyramid write plus its current actionable projection."""

    receipt_selector: FunctionalPyramidReceiptSelector
    committed_at: _datetime.datetime
    action: FunctionalPyramidAction
    pyramid_id: FunctionalPyramidId | None
    version: FunctionalPyramidVersion | None
    participation_effects: tuple[FunctionalPyramidParticipationEffect, ...]
    dependent_effects: tuple[ChangedSurface, ...] = ()
    reestablishment_contexts: tuple[InvestigationContextRef, ...] = ()
    selection_id: str | None = None
    continuation: str | None = None
    omitted: tuple[str, ...] = ()
    truncated: bool = False

    def __post_init__(self) -> None:
        _validate_enclosing_delivery(
            self.selection_id, self.continuation, self.omitted, self.truncated
        )
        if self.committed_at.tzinfo is None or self.committed_at.utcoffset() is None:
            raise ValueError("FunctionalPyramidRecorded.committed_at must be aware")
        repositories = tuple(
            context.repository_id for context in self.reestablishment_contexts
        )
        if repositories != tuple(sorted(repositories)):
            raise ValueError(
                "FunctionalPyramidRecorded contexts must be ordered by repository_id"
            )
        if len(set(repositories)) != len(repositories):
            raise ValueError(
                "FunctionalPyramidRecorded has at most one context per repository"
            )


@_dataclass(frozen=True)
class Changed:
    """The bounded reconsideration result (FD-20, FD-21, FD-22, FD-89)."""

    reestablishment_contexts: tuple[InvestigationContextRef, ...] = ()
    surfaces: tuple[ChangedSurface, ...] = ()
    selection_id: str | None = None
    continuation: str | None = None
    omitted: tuple[str, ...] = ()
    truncated: bool = False

    def __post_init__(self) -> None:
        _validate_enclosing_delivery(
            self.selection_id, self.continuation, self.omitted, self.truncated
        )
        repositories = tuple(
            context.repository_id for context in self.reestablishment_contexts
        )
        if len(set(repositories)) != len(repositories):
            raise ValueError(
                "Changed.reestablishment_contexts must contain at most one "
                "context per repository"
            )
        if repositories != tuple(sorted(repositories)):
            raise ValueError(
                "Changed.reestablishment_contexts must be ordered by repository_id"
            )


@_dataclass(frozen=True)
class Challenged:
    """A challenge opened by reconsideration, with its derived context."""

    receipt_selector: ReceiptRetrievalSelector
    committed_at: _datetime.datetime
    challenge: ChallengeView
    context: InvestigationContextRef
    prior_conclusions: tuple[AuditConclusion, ...]
    selection_id: str | None = None
    continuation: str | None = None
    omitted: tuple[str, ...] = ()
    truncated: bool = False

    def __post_init__(self) -> None:
        if self.committed_at.tzinfo is None or self.committed_at.utcoffset() is None:
            raise ValueError("challenge commitment timestamp must be aware")
        _validate_enclosing_delivery(
            self.selection_id, self.continuation, self.omitted, self.truncated
        )
        if (
            not self.truncated
            and tuple(item.ref for item in self.prior_conclusions)
            != self.challenge.target_conclusions
        ):
            raise ValueError("challenge prior conclusions must match exact targets")


@_dataclass(frozen=True)
class AcceptedDetailUnavailable:
    """Minimal receipt handoff for an accepted write with unavailable detail."""

    receipt_selector: ReceiptRetrievalSelector | FunctionalPyramidReceiptSelector
    committed_at: _datetime.datetime
    reason: str
    recovery: str

    def __post_init__(self) -> None:
        if self.committed_at.tzinfo is None or self.committed_at.utcoffset() is None:
            raise ValueError("acceptance commitment timestamp must be aware")
        _require_non_empty("accepted detail reason", self.reason)
        _require_non_empty("accepted detail recovery", self.recovery)


class ResultKind(_enum.Enum):
    """Semantic classification of the original bounded result (L1–L4)."""

    ANSWER = "Answer"
    SURFACE_SET = "SurfaceSetResult"
    GAP = "Gap"
    RETRIEVED_UNDERSTANDING = "RetrievedUnderstanding"
    RETRIEVED_RECEIPT = "RetrievedReceipt"
    FUNCTIONAL_PYRAMID_VIEW = "FunctionalPyramidView"
    FUNCTIONAL_PYRAMID_STATUS = "FunctionalPyramidStatus"
    FUNCTIONAL_PYRAMID_CANDIDATE = "FunctionalPyramidCandidate"
    FUNCTIONAL_PYRAMID_RECORDED = "FunctionalPyramidRecorded"
    RETRIEVED_FUNCTIONAL_PYRAMID_RECEIPT = "RetrievedFunctionalPyramidReceipt"
    UNDERSTANDING_RECORDED = "UnderstandingRecorded"
    CHANGED = "Changed"
    CHALLENGED = "Challenged"
    AMBIGUOUS_SURFACE = "AmbiguousSurface"


def _validate_enclosing_delivery(
    selection_id: str | None,
    continuation: str | None,
    omitted: tuple[str, ...],
    truncated: bool,
    embedded: bool = False,
) -> None:
    if embedded:
        if (
            selection_id is not None
            or continuation is not None
            or truncated != bool(omitted)
        ):
            raise ValueError("embedded omissions use only the outer continuation")
        return
    if truncated != bool(omitted) or truncated != bool(continuation):
        raise ValueError("partial delivery requires omissions and continuation")
    if truncated != bool(selection_id):
        raise ValueError("partial delivery requires a bound selection")


def _validate_part(start: int, total: int, count: int) -> None:
    if not 0 <= start < total or not 0 < count <= total - start:
        raise ValueError("a result part must advance within its exact collection")


@_dataclass(frozen=True)
class PlacementsPart:
    start: int
    total: int
    items: tuple[FunctionalPyramidPlacementView, ...]

    parent: SurfaceKey | None = None

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class UnresolvedPart:
    start: int
    total: int
    items: tuple[FunctionalPyramidPublicFinding, ...]

    parent: SurfaceKey | None = None

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class MemberRepositoryIdsPart:
    start: int
    total: int
    items: tuple[str, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class StatusFindingsPart:
    start: int
    total: int
    items: tuple[FunctionalPyramidPublicFinding, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ValidationFindingsPart:
    start: int
    total: int
    items: tuple[FunctionalPyramidValidationFinding, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class GraphFindingsPart:
    start: int
    total: int
    items: tuple[FunctionalPyramidPublicFinding, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ParticipationEffectsPart:
    start: int
    total: int
    items: tuple[FunctionalPyramidParticipationEffect, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


def _validate_receipt_part(
    parent: tuple[FunctionalPyramidReceiptSelector | ReceiptRetrievalSelector, ...],
    start: int,
    total: int,
    count: int,
) -> None:
    if len(parent) != 1:
        raise ValueError("receipt effect part requires one receipt coordinate")
    _validate_part(start, total, count)


@_dataclass(frozen=True)
class AcceptedDependencyEffectsPart:
    parent: tuple[FunctionalPyramidReceiptSelector | ReceiptRetrievalSelector, ...]
    start: int
    total: int
    items: tuple[AcceptedDependencyEffect, ...]

    def __post_init__(self) -> None:
        _validate_receipt_part(self.parent, self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class DependentEffectRefsPart:
    parent: tuple[FunctionalPyramidReceiptSelector | ReceiptRetrievalSelector, ...]
    start: int
    total: int
    items: tuple[ConclusionRevisionRef, ...]

    def __post_init__(self) -> None:
        _validate_receipt_part(self.parent, self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class VerificationHistoryPart:
    """One ordered slice of the recorded verification history."""

    start: int
    total: int
    items: tuple[VerificationView, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class MemberDeclarationRefsPart:
    start: int
    total: int
    items: tuple[EvidenceRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ConclusionsPart:
    start: int
    total: int
    items: tuple[ConclusionView, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class GroupsPart:
    start: int
    total: int
    items: tuple[AnswerGroup, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class GroupConclusionsPart:
    parent: str
    start: int
    total: int
    items: tuple[ConclusionView, ...]

    def __post_init__(self) -> None:
        _require_non_empty("group question", self.parent)
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class GapsPart:
    start: int
    total: int
    items: tuple[RecordedQuestionGap, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class HistoricalPart:
    start: int
    total: int
    items: tuple[HistoricalConclusion, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ChangedEvidencePart:
    start: int
    total: int
    items: tuple[EvidenceRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class MissingPart:
    start: int
    total: int
    items: tuple[str, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class SourcePointersPart:
    start: int
    total: int
    items: tuple[EvidenceRequest, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class PendingRefsPart:
    parent: StatusSubject
    start: int
    total: int
    items: tuple[PendingConclusionRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class StaleRefsPart:
    parent: StatusSubject
    start: int
    total: int
    items: tuple[StaleConclusionRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class DescendantsPart:
    parent: SurfaceStatusSubject
    start: int
    total: int
    items: tuple[SurfaceStatusSummary, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class VerificationPart:
    start: int
    total: int
    items: tuple[VerificationView, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class AuditConclusionsPart:
    start: int
    total: int
    items: tuple[AuditConclusion, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ChallengesPart:
    start: int
    total: int
    items: tuple[ChallengeView, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class CurationsPart:
    start: int
    total: int
    items: tuple[CurationDisposition, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class AmbiguousCandidatesPart:
    start: int
    total: int
    items: tuple[SurfaceKey, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class RecordedRevisionEffectsPart:
    start: int
    total: int
    items: tuple[RecordedRevisionEffect, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class AcceptedChallengeDispositionsPart:
    start: int
    total: int
    items: tuple[AcceptedChallengeDisposition, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class AffectedSurfacesPart:
    start: int
    total: int
    items: tuple[ChangedSurface, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class AffectedConclusionsPart:
    parent: SurfaceKey
    start: int
    total: int
    items: tuple[ChangedConclusion | EffectDisposition, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class PriorConclusionsPart:
    start: int
    total: int
    items: tuple[AuditConclusion, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ChallengeTargetsPart:
    parent: ChallengeId | ReceiptRetrievalSelector
    start: int
    total: int
    items: tuple[ConclusionRevisionRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ChallengeEvidencePart:
    parent: ChallengeId
    start: int
    total: int
    items: tuple[EvidenceRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


SupportParent = tuple[
    ConclusionRevisionRef | VerificationRunId | SourceObservationId, ...
]


def support_parent_valid(parent: SupportParent, *, run_allowed: bool = False) -> bool:
    if len(parent) == 1:
        return isinstance(parent[0], ConclusionRevisionRef) or (
            run_allowed and isinstance(parent[0], VerificationRunId)
        )
    return (
        len(parent) == 2
        and isinstance(parent[0], VerificationRunId)
        and isinstance(parent[1], SourceObservationId)
    )


@_dataclass(frozen=True)
class EvidenceRefsPart:
    parent: ConclusionRevisionRef
    start: int
    total: int
    items: tuple[EvidenceRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class AuditBasisPart:
    parent: ConclusionRevisionRef
    start: int
    total: int
    items: tuple[SupportBasis, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class VerificationObservationsPart:
    parent: VerificationRunId
    start: int
    total: int
    items: tuple[SourceObservationId, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class EnvironmentLimitationsPart:
    parent: VerificationRunId
    start: int
    total: int
    items: tuple[str, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ObservationQualificationsPart:
    parent: VerificationRunId
    start: int
    total: int
    items: tuple[ObservationQualification, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class SupportFindingsPart:
    parent: SupportParent
    start: int
    total: int
    items: tuple[SupportFinding, ...]

    def __post_init__(self) -> None:
        if not support_parent_valid(self.parent):
            raise ValueError("invalid qualification parent")
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class LimitationsPart:
    parent: SupportParent
    start: int
    total: int
    items: tuple[str, ...]

    def __post_init__(self) -> None:
        if not support_parent_valid(self.parent, run_allowed=True):
            raise ValueError("invalid qualification parent")
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ChallengeDispositionsPart:
    parent: ChallengeId
    start: int
    total: int
    items: tuple[AcceptedChallengeDisposition, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ResolutionConclusionsPart:
    parent: AcceptedChallengeDispositionRef
    start: int
    total: int
    items: tuple[ConclusionRevisionRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ResolutionWithdrawnPart:
    parent: AcceptedChallengeDispositionRef
    start: int
    total: int
    items: tuple[ConclusionRevisionRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class ResolutionEvidencePart:
    parent: AcceptedChallengeDispositionRef
    start: int
    total: int
    items: tuple[EvidenceRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class VerificationRunsPart:
    start: int
    total: int
    items: tuple[VerificationView, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class AcceptedRevisionEffectsPart:
    start: int
    total: int
    items: tuple[AcceptedRevisionEffect, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class HistoricalUnderstandingVersionsPart:
    parent: ReceiptRetrievalSelector
    start: int
    total: int
    items: tuple[UnderstandingVersionRef, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class HistoricalVerificationRunIdsPart:
    parent: ReceiptRetrievalSelector
    start: int
    total: int
    items: tuple[VerificationRunId, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class HistoricalChallengeIdsPart:
    parent: ReceiptRetrievalSelector
    start: int
    total: int
    items: tuple[ChallengeId, ...]

    def __post_init__(self) -> None:
        _validate_part(self.start, self.total, len(self.items))


@_dataclass(frozen=True)
class SurfaceOutcome:
    index: int
    surface: SurfaceKey | None
    result: Answer | Gap | Rejected | Unavailable
    placements_from: int | None = None

    def __post_init__(self) -> None:
        if self.index < 0:
            raise ValueError("a surface index must be non-negative")
        if isinstance(self.result, (Answer, Gap)):
            if self.result.surface != self.surface:
                raise ValueError("the outcome must identify its resolved surface")
            if (
                self.result.admission
                or self.result.continuation
                or self.result.selection_id
            ):
                raise ValueError(
                    "ordered reads cannot admit evidence or bind child selections"
                )


def _complete_view(item: SurfaceOutcome) -> FunctionalPyramidView | None:
    result = item.result
    if isinstance(result, (Answer, Gap)) and not result.truncated:
        view = result.functional_pyramid
        if isinstance(view, FunctionalPyramidView) and not view.truncated:
            return view
    return None


def _placement_context(view: FunctionalPyramidView) -> tuple[object, ...]:
    return view.pyramid_id, view.version, view.declared_layers, view.absent_layers


def share_placements(items: tuple[SurfaceOutcome, ...]) -> tuple[SurfaceOutcome, ...]:
    """FD-29. Compact complete placement tuples within this page only."""
    first: dict[tuple[object, ...], int] = {}
    compact = []
    for item in items:
        view = _complete_view(item)
        if view is not None and view.placements:
            key = (*_placement_context(view), view.placements)
            parent = first.setdefault(key, item.index)
            if parent != item.index:
                assert isinstance(item.result, (Answer, Gap))
                result = _replace(
                    item.result, functional_pyramid=_replace(view, placements=())
                )
                item = _replace(item, placements_from=parent, result=result)
        compact.append(item)
    return tuple(compact)


def _validate_outcomes(
    start: int, total: int, items: tuple[SurfaceOutcome, ...]
) -> None:
    _validate_part(start, total, len(items))
    for i, item in enumerate(items, start):
        if item.index != i:
            raise ValueError("surface outcomes must follow the input order")
        ref = item.placements_from
        if ref is None:
            continue
        if type(ref) is not int or not start <= ref < i:
            raise ValueError(
                "placements_from must name an earlier position on this page"
            )
        source = items[ref - start]
        parent = _complete_view(source)
        view = _complete_view(item)
        if (
            source.placements_from is not None
            or parent is None
            or not parent.placements
            or view is None
            or view.placements
            or _placement_context(parent) != _placement_context(view)
        ):
            raise ValueError(
                "placements_from requires compatible complete inline placements"
            )


@_dataclass(frozen=True)
class SurfaceSetResult:
    items: tuple[SurfaceOutcome, ...]
    total: int
    selection_id: str | None = None
    continuation: str | None = None
    omitted: tuple[str, ...] = ()
    truncated: bool = False

    def __post_init__(self) -> None:
        _validate_outcomes(0, self.total, self.items)
        _validate_enclosing_delivery(
            self.selection_id, self.continuation, self.omitted, self.truncated
        )
        if not self.truncated and (
            self.total != len(self.items)
            or any(
                isinstance(item.result, (Answer, Gap)) and item.result.truncated
                for item in self.items
            )
        ):
            raise ValueError("partial surface outcomes require outer delivery")


@_dataclass(frozen=True)
class SurfaceOutcomesPart:
    start: int
    total: int
    items: tuple[SurfaceOutcome, ...]

    def __post_init__(self) -> None:
        _validate_outcomes(self.start, self.total, self.items)


OrdinarySurfacePart = _typing.Union[
    EvidenceRefsPart,
    VerificationObservationsPart,
    EnvironmentLimitationsPart,
    ObservationQualificationsPart,
    ConclusionsPart,
    GroupsPart,
    GroupConclusionsPart,
    VerificationPart,
    VerificationHistoryPart,
    SupportFindingsPart,
    LimitationsPart,
    PlacementsPart,
    UnresolvedPart,
    GapsPart,
    HistoricalPart,
    ChangedEvidencePart,
    MissingPart,
    SourcePointersPart,
    PendingRefsPart,
    StaleRefsPart,
    DescendantsPart,
]


@_dataclass(frozen=True)
class SurfaceOutcomePart:
    parent: int
    part: OrdinarySurfacePart

    @property
    def items(self) -> tuple[object, ...]:
        return self.part.items

    @property
    def start(self) -> int:
        return self.part.start

    @property
    def total(self) -> int:
        return self.part.total

    def __post_init__(self) -> None:
        if self.parent < 0 or not (
            _part_belongs(self.part, ResultKind.ANSWER)
            or _part_belongs(self.part, ResultKind.GAP)
        ):
            raise ValueError(
                "an outcome part requires a position and ordinary surface detail"
            )


ResultPart = _typing.Union[
    SurfaceOutcomesPart,
    SurfaceOutcomePart,
    EvidenceRefsPart,
    AuditBasisPart,
    VerificationObservationsPart,
    EnvironmentLimitationsPart,
    ObservationQualificationsPart,
    SupportFindingsPart,
    LimitationsPart,
    ChallengeDispositionsPart,
    ResolutionConclusionsPart,
    ResolutionWithdrawnPart,
    ResolutionEvidencePart,
    VerificationRunsPart,
    AcceptedRevisionEffectsPart,
    HistoricalUnderstandingVersionsPart,
    HistoricalVerificationRunIdsPart,
    HistoricalChallengeIdsPart,
    RecordedRevisionEffectsPart,
    AcceptedChallengeDispositionsPart,
    AffectedSurfacesPart,
    AffectedConclusionsPart,
    PriorConclusionsPart,
    ChallengeTargetsPart,
    ChallengeEvidencePart,
    ConclusionsPart,
    GroupsPart,
    GroupConclusionsPart,
    GapsPart,
    HistoricalPart,
    ChangedEvidencePart,
    MissingPart,
    SourcePointersPart,
    PendingRefsPart,
    StaleRefsPart,
    DescendantsPart,
    VerificationPart,
    AuditConclusionsPart,
    ChallengesPart,
    CurationsPart,
    AmbiguousCandidatesPart,
    PlacementsPart,
    UnresolvedPart,
    MemberRepositoryIdsPart,
    StatusFindingsPart,
    ValidationFindingsPart,
    GraphFindingsPart,
    MemberDeclarationRefsPart,
    ParticipationEffectsPart,
    AcceptedDependencyEffectsPart,
    DependentEffectRefsPart,
    VerificationHistoryPart,
]


def _part_belongs(part: ResultPart, kind: ResultKind) -> bool:
    if isinstance(part, (SurfaceOutcomePart, SurfaceOutcomesPart)):
        return kind is ResultKind.SURFACE_SET
    if isinstance(part, EvidenceRefsPart):
        return kind in (
            ResultKind.ANSWER,
            ResultKind.GAP,
            ResultKind.RETRIEVED_UNDERSTANDING,
            ResultKind.CHALLENGED,
        )
    if isinstance(part, (AuditBasisPart, ChallengeDispositionsPart)):
        return kind in (
            ResultKind.RETRIEVED_UNDERSTANDING,
            ResultKind.CHALLENGED,
        )
    if isinstance(part, (VerificationObservationsPart, EnvironmentLimitationsPart)):
        return kind in (
            ResultKind.ANSWER,
            ResultKind.RETRIEVED_RECEIPT,
        )
    if isinstance(
        part,
        (
            ObservationQualificationsPart,
            ConclusionsPart,
            GroupsPart,
            GroupConclusionsPart,
            VerificationPart,
            VerificationHistoryPart,
        ),
    ):
        return kind is ResultKind.ANSWER
    if isinstance(part, (SupportFindingsPart, LimitationsPart)):
        return kind is ResultKind.ANSWER or (
            kind is ResultKind.RETRIEVED_UNDERSTANDING
            and isinstance(part.parent[0], ConclusionRevisionRef)
        )
    if isinstance(
        part,
        (ResolutionConclusionsPart, ResolutionWithdrawnPart, ResolutionEvidencePart),
    ):
        return kind in (
            ResultKind.RETRIEVED_UNDERSTANDING,
            ResultKind.RETRIEVED_RECEIPT,
            ResultKind.UNDERSTANDING_RECORDED,
            ResultKind.CHALLENGED,
        )
    if isinstance(
        part,
        (
            VerificationRunsPart,
            AcceptedRevisionEffectsPart,
            HistoricalUnderstandingVersionsPart,
            HistoricalVerificationRunIdsPart,
            HistoricalChallengeIdsPart,
        ),
    ):
        return kind is ResultKind.RETRIEVED_RECEIPT
    if isinstance(part, RecordedRevisionEffectsPart):
        return kind is ResultKind.UNDERSTANDING_RECORDED
    if isinstance(part, AcceptedChallengeDispositionsPart):
        return kind in (ResultKind.UNDERSTANDING_RECORDED, ResultKind.RETRIEVED_RECEIPT)
    if isinstance(part, (AffectedSurfacesPart, AffectedConclusionsPart)):
        return kind in (
            ResultKind.CHANGED,
            ResultKind.UNDERSTANDING_RECORDED,
            ResultKind.FUNCTIONAL_PYRAMID_RECORDED,
        )
    if isinstance(part, PriorConclusionsPart):
        return kind is ResultKind.CHALLENGED
    if isinstance(part, ChallengeTargetsPart):
        return (
            kind is ResultKind.RETRIEVED_RECEIPT
            if isinstance(part.parent, ReceiptRetrievalSelector)
            else kind in (ResultKind.RETRIEVED_UNDERSTANDING, ResultKind.CHALLENGED)
        )
    if isinstance(part, ChallengeEvidencePart):
        return kind in (ResultKind.RETRIEVED_UNDERSTANDING, ResultKind.CHALLENGED)
    if isinstance(part, (PlacementsPart, UnresolvedPart)):
        return (
            kind is ResultKind.FUNCTIONAL_PYRAMID_VIEW
            if part.parent is None
            else kind in (ResultKind.ANSWER, ResultKind.GAP)
        )
    if isinstance(part, GapsPart):
        return kind in (ResultKind.ANSWER, ResultKind.RETRIEVED_UNDERSTANDING)
    if isinstance(
        part, (HistoricalPart, ChangedEvidencePart, MissingPart, SourcePointersPart)
    ):
        return kind is ResultKind.GAP
    if isinstance(part, (PendingRefsPart, StaleRefsPart, DescendantsPart)):
        return kind in (ResultKind.ANSWER, ResultKind.GAP)
    if isinstance(part, (AuditConclusionsPart, ChallengesPart, CurationsPart)):
        return kind is ResultKind.RETRIEVED_UNDERSTANDING
    if isinstance(part, AmbiguousCandidatesPart):
        return kind is ResultKind.AMBIGUOUS_SURFACE
    if isinstance(part, MemberRepositoryIdsPart):
        return kind in (
            ResultKind.FUNCTIONAL_PYRAMID_STATUS,
            ResultKind.RETRIEVED_FUNCTIONAL_PYRAMID_RECEIPT,
        )
    if isinstance(part, StatusFindingsPart):
        return kind is ResultKind.FUNCTIONAL_PYRAMID_STATUS
    if isinstance(part, (ValidationFindingsPart, GraphFindingsPart)):
        return kind is ResultKind.FUNCTIONAL_PYRAMID_CANDIDATE
    if isinstance(part, ParticipationEffectsPart):
        return kind in (
            ResultKind.FUNCTIONAL_PYRAMID_RECORDED,
            ResultKind.RETRIEVED_FUNCTIONAL_PYRAMID_RECEIPT,
        )
    if isinstance(part, (AcceptedDependencyEffectsPart, DependentEffectRefsPart)):
        return (
            kind is ResultKind.RETRIEVED_RECEIPT
            if isinstance(part.parent[0], ReceiptRetrievalSelector)
            else kind is ResultKind.RETRIEVED_FUNCTIONAL_PYRAMID_RECEIPT
        )
    return (
        isinstance(part, MemberDeclarationRefsPart)
        and kind is ResultKind.RETRIEVED_FUNCTIONAL_PYRAMID_RECEIPT
    )


def affected_part_owners(part: ResultPart) -> set[str]:
    """Only actionable affected items require a companion context."""
    if isinstance(part, AffectedConclusionsPart):
        return (
            {part.parent.repository_id}
            if any(map(effect_is_actionable, part.items))
            else set()
        )
    if isinstance(part, AffectedSurfacesPart):
        return {
            surface.surface.repository_id
            for surface in part.items
            if any(map(effect_is_actionable, surface.conclusions))
        }
    return set()


@_dataclass(frozen=True)
class ResultPage:
    """An advancing slice of one bound selection, never a repeated obtain."""

    selection_id: str
    result_kind: ResultKind
    parts: tuple[ResultPart, ...]
    continuation: str | None
    omitted: tuple[str, ...]
    truncated: bool
    reestablishment_contexts: tuple[InvestigationContextRef, ...] = ()

    def __post_init__(self) -> None:
        _require_non_empty("ResultPage.selection_id", self.selection_id)
        if not self.parts:
            raise ValueError("a result page must advance")
        if any(not _part_belongs(part, self.result_kind) for part in self.parts):
            raise ValueError("result part does not belong to the bound result kind")
        owners = set().union(*(affected_part_owners(part) for part in self.parts))
        actual = tuple(item.repository_id for item in self.reestablishment_contexts)
        if actual != tuple(sorted(owners)):
            raise ValueError(
                "result page must carry exactly its actionable owner contexts"
            )
        if self.truncated != (self.continuation is not None):
            raise ValueError("truncation requires an exact continuation")
        if self.truncated != bool(self.omitted):
            raise ValueError("omission metadata must match truncation")
        if self.continuation is not None:
            _require_non_empty("ResultPage.continuation", self.continuation)


AskResult = _typing.Union[
    ResultPage,
    SurfaceSetResult,
    Answer,
    Gap,
    AmbiguousSurface,
    RetrievedUnderstanding,
    RetrievedReceipt,
    RetrievedFunctionalPyramidReceipt,
    FunctionalPyramidStatus,
    FunctionalPyramidView,
    FunctionalPyramidParticipation,
    FunctionalPyramidUnavailable,
    FunctionalPyramidCandidate,
    PendingCuration,
    Rejected,
    Unavailable,
]
RecordResult = _typing.Union[
    UnderstandingRecorded,
    VerificationRecorded,
    SurfaceDeclared,
    FunctionalPyramidRecorded,
    AcceptedDetailUnavailable,
    Rejected,
    Unavailable,
]
ReconsiderResult = _typing.Union[
    Changed, Challenged, AcceptedDetailUnavailable, Rejected, Unavailable
]
