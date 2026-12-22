"""Typed collection selection for ordinary reads (FD-54–57).

The ordered collection occurrences are reconstructed from the exact original
obtain; the manifest stores only their coordinates and evaluated fingerprint.
"""

from __future__ import annotations

import dataclasses as _dataclasses
import datetime as _datetime
import typing as _typing

from span.core import model as m
from span.core.paging import largest_fitting_prefix

OrdinaryResult = (
    m.Answer
    | m.Gap
    | m.AmbiguousSurface
    | m.RetrievedUnderstanding
    | m.RetrievedReceipt
)
AcceptedResult = m.UnderstandingRecorded | m.FunctionalPyramidRecorded | m.Challenged
EffectResult = AcceptedResult | m.Changed
_T = _typing.TypeVar("_T")


def _stable_conclusion(
    value: m.ConclusionView, at: _datetime.datetime
) -> m.ConclusionView:
    return _dataclasses.replace(
        value, support=_dataclasses.replace(value.support, observed_at=at)
    )


def _stable_verification(
    value: m.VerificationView, at: _datetime.datetime
) -> m.VerificationView:
    qualification = value.qualification
    if not isinstance(qualification, m.VerificationQualification):
        return value
    observations = tuple(
        _dataclasses.replace(
            item, evaluation=_dataclasses.replace(item.evaluation, observed_at=at)
        )
        for item in qualification.observations
    )
    return _dataclasses.replace(
        value,
        qualification=_dataclasses.replace(
            qualification, observed_at=at, observations=observations
        ),
    )


def _stable_audit(
    value: m.AuditConclusion, at: _datetime.datetime
) -> m.AuditConclusion:
    content = value.content
    if not isinstance(content, m.SupportedAuditContent) or not isinstance(
        content.qualification, m.SupportQualification
    ):
        return value
    return _dataclasses.replace(
        value,
        content=_dataclasses.replace(
            content,
            qualification=_dataclasses.replace(content.qualification, observed_at=at),
        ),
    )


def stable_observation(
    result: OrdinaryResult,
    history: tuple[m.VerificationView, ...],
    at: _datetime.datetime,
) -> tuple[OrdinaryResult, tuple[m.VerificationView, ...]]:
    """Keep the original pure selection's live observation time on every page."""
    if isinstance(result, m.Answer):
        result = _dataclasses.replace(
            result,
            conclusions=tuple(
                _stable_conclusion(item, at) for item in result.conclusions
            ),
            groups=tuple(
                _dataclasses.replace(
                    group,
                    conclusions=tuple(
                        _stable_conclusion(item, at) for item in group.conclusions
                    ),
                )
                for group in result.groups
            ),
            verification=tuple(
                _stable_verification(item, at) for item in result.verification
            ),
        )
    elif isinstance(result, m.RetrievedUnderstanding):
        result = _dataclasses.replace(
            result,
            conclusions=tuple(_stable_audit(item, at) for item in result.conclusions),
        )
    return result, tuple(_stable_verification(item, at) for item in history)


def result_kind(result: OrdinaryResult) -> m.ResultKind:
    if isinstance(result, m.Answer):
        return m.ResultKind.ANSWER
    if isinstance(result, m.Gap):
        return m.ResultKind.GAP
    if isinstance(result, m.AmbiguousSurface):
        return m.ResultKind.AMBIGUOUS_SURFACE
    if isinstance(result, m.RetrievedReceipt):
        return m.ResultKind.RETRIEVED_RECEIPT
    return m.ResultKind.RETRIEVED_UNDERSTANDING


def delivery_range(part: m.ResultPart) -> m.DeliveryRange:
    """Exact collection-local coordinates, including typed nested parents."""
    if isinstance(part, m.ConclusionsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.CONCLUSIONS, part.start, len(part.items)
        )
    if isinstance(part, m.GroupsPart):
        return m.DeliveryRange(m.DeliveryCollection.GROUPS, part.start, len(part.items))
    if isinstance(part, m.GroupConclusionsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.GROUP_CONCLUSIONS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.GapsPart):
        return m.DeliveryRange(m.DeliveryCollection.GAPS, part.start, len(part.items))
    if isinstance(part, m.HistoricalPart):
        return m.DeliveryRange(
            m.DeliveryCollection.HISTORICAL, part.start, len(part.items)
        )
    if isinstance(part, m.ChangedEvidencePart):
        return m.DeliveryRange(
            m.DeliveryCollection.CHANGED_EVIDENCE, part.start, len(part.items)
        )
    if isinstance(part, m.MissingPart):
        return m.DeliveryRange(
            m.DeliveryCollection.MISSING, part.start, len(part.items)
        )
    if isinstance(part, m.SourcePointersPart):
        return m.DeliveryRange(
            m.DeliveryCollection.SOURCE_POINTERS, part.start, len(part.items)
        )
    if isinstance(part, m.PendingRefsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.PENDING_REFS, part.start, len(part.items), part.parent
        )
    if isinstance(part, m.StaleRefsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.STALE_REFS, part.start, len(part.items), part.parent
        )
    if isinstance(part, m.DescendantsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.DESCENDANTS, part.start, len(part.items), part.parent
        )
    if isinstance(part, m.VerificationPart):
        return m.DeliveryRange(
            m.DeliveryCollection.VERIFICATION, part.start, len(part.items)
        )
    if isinstance(part, m.AuditConclusionsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.AUDIT_CONCLUSIONS, part.start, len(part.items)
        )
    if isinstance(part, m.ChallengesPart):
        return m.DeliveryRange(
            m.DeliveryCollection.CHALLENGES, part.start, len(part.items)
        )
    if isinstance(part, m.CurationsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.CURATIONS, part.start, len(part.items)
        )
    if isinstance(part, m.AmbiguousCandidatesPart):
        return m.DeliveryRange(
            m.DeliveryCollection.AMBIGUOUS_CANDIDATES, part.start, len(part.items)
        )
    if isinstance(part, m.VerificationHistoryPart):
        return m.DeliveryRange(
            m.DeliveryCollection.VERIFICATION_HISTORY, part.start, len(part.items)
        )
    if isinstance(part, m.PlacementsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.PLACEMENTS, part.start, len(part.items), part.parent
        )
    if isinstance(part, m.UnresolvedPart):
        return m.DeliveryRange(
            m.DeliveryCollection.UNRESOLVED, part.start, len(part.items), part.parent
        )
    if isinstance(part, m.RecordedRevisionEffectsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.RECORDED_REVISION_EFFECTS, part.start, len(part.items)
        )
    if isinstance(part, m.AcceptedChallengeDispositionsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.ACCEPTED_CHALLENGE_DISPOSITIONS,
            part.start,
            len(part.items),
        )
    if isinstance(part, m.AffectedSurfacesPart):
        return m.DeliveryRange(
            m.DeliveryCollection.AFFECTED_SURFACES, part.start, len(part.items)
        )
    if isinstance(part, m.AffectedConclusionsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.AFFECTED_CONCLUSIONS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.PriorConclusionsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.PRIOR_CONCLUSIONS, part.start, len(part.items)
        )
    if isinstance(part, m.ChallengeTargetsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.CHALLENGE_TARGETS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.ChallengeEvidencePart):
        return m.DeliveryRange(
            m.DeliveryCollection.CHALLENGE_EVIDENCE,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.ParticipationEffectsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.PARTICIPATION_EFFECTS, part.start, len(part.items)
        )
    return _nested_range(part)


def _nested_range(part: m.ResultPart) -> m.DeliveryRange:
    if isinstance(part, m.EvidenceRefsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.EVIDENCE_REFS, part.start, len(part.items), part.parent
        )
    if isinstance(part, m.AuditBasisPart):
        return m.DeliveryRange(
            m.DeliveryCollection.AUDIT_BASIS, part.start, len(part.items), part.parent
        )
    if isinstance(part, m.VerificationObservationsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.VERIFICATION_OBSERVATIONS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.EnvironmentLimitationsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.ENVIRONMENT_LIMITATIONS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.ObservationQualificationsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.OBSERVATION_QUALIFICATIONS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.SupportFindingsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.SUPPORT_FINDINGS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.LimitationsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.LIMITATIONS, part.start, len(part.items), part.parent
        )
    if isinstance(part, m.ChallengeDispositionsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.CHALLENGE_DISPOSITIONS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.ResolutionConclusionsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.RESOLUTION_CONCLUSIONS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.ResolutionWithdrawnPart):
        return m.DeliveryRange(
            m.DeliveryCollection.RESOLUTION_WITHDRAWN,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.ResolutionEvidencePart):
        return m.DeliveryRange(
            m.DeliveryCollection.RESOLUTION_EVIDENCE,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.VerificationRunsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.VERIFICATION_RUNS, part.start, len(part.items)
        )
    if isinstance(part, m.AcceptedRevisionEffectsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.ACCEPTED_REVISION_EFFECTS, part.start, len(part.items)
        )
    if isinstance(part, m.HistoricalUnderstandingVersionsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.HISTORICAL_UNDERSTANDING_VERSIONS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.HistoricalVerificationRunIdsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.HISTORICAL_VERIFICATION_RUN_IDS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.HistoricalChallengeIdsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.HISTORICAL_CHALLENGE_IDS,
            part.start,
            len(part.items),
            part.parent,
        )
    if isinstance(part, m.AcceptedDependencyEffectsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.ACCEPTED_DEPENDENCY_EFFECTS,
            part.start,
            len(part.items),
            (
                part.parent[0]
                if isinstance(part.parent[0], m.ReceiptRetrievalSelector)
                else None
            ),
        )
    if isinstance(part, m.DependentEffectRefsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.DEPENDENT_EFFECT_REFS,
            part.start,
            len(part.items),
            (
                part.parent[0]
                if isinstance(part.parent[0], m.ReceiptRetrievalSelector)
                else None
            ),
        )
    raise ValueError("part is outside the supported selection")


def part_at(
    parts: tuple[m.ResultPart, ...], position: m.DeliveryPosition, count: int
) -> m.ResultPart:
    """Return precisely the requested suffix at the bound occurrence."""
    for part in parts:
        extent = delivery_range(part)
        if (
            extent.collection is position.collection
            and extent.parent == position.parent
            and extent.start <= position.offset < extent.start + extent.count
        ):
            start = position.offset - extent.start
            return _slice_part(part, position.offset, start, count)
    raise ValueError("delivery position is outside the selection")


def _slice_part(
    part: m.ResultPart, offset: int, start: int, count: int
) -> m.ResultPart:
    if isinstance(part, m.ConclusionsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.GroupsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.GroupConclusionsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.GapsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.HistoricalPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ChangedEvidencePart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.MissingPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.SourcePointersPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.PendingRefsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.StaleRefsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.DescendantsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.VerificationPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.AuditConclusionsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ChallengesPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.CurationsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.AmbiguousCandidatesPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.VerificationHistoryPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.PlacementsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.UnresolvedPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.RecordedRevisionEffectsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.AcceptedChallengeDispositionsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.AffectedSurfacesPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.AffectedConclusionsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.PriorConclusionsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ChallengeTargetsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ChallengeEvidencePart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ParticipationEffectsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    return _slice_nested(part, offset, start, count)


def _slice_nested(
    part: m.ResultPart, offset: int, start: int, count: int
) -> m.ResultPart:
    if isinstance(part, m.EvidenceRefsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.AuditBasisPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.VerificationObservationsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.EnvironmentLimitationsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ObservationQualificationsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.SupportFindingsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.LimitationsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ChallengeDispositionsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ResolutionConclusionsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ResolutionWithdrawnPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ResolutionEvidencePart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.VerificationRunsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.AcceptedRevisionEffectsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.HistoricalUnderstandingVersionsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.HistoricalVerificationRunIdsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.HistoricalChallengeIdsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.AcceptedDependencyEffectsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.DependentEffectRefsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.MemberRepositoryIdsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.StatusFindingsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.ValidationFindingsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.GraphFindingsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    if isinstance(part, m.MemberDeclarationRefsPart):
        return _dataclasses.replace(
            part, start=offset, items=part.items[start : start + count]
        )
    raise ValueError("unknown result part")


def effect_kind(result: EffectResult) -> m.ResultKind:
    if isinstance(result, m.Changed):
        return m.ResultKind.CHANGED
    if isinstance(result, m.Challenged):
        return m.ResultKind.CHALLENGED
    if isinstance(result, m.UnderstandingRecorded):
        return m.ResultKind.UNDERSTANDING_RECORDED
    return m.ResultKind.FUNCTIONAL_PYRAMID_RECORDED


def completed_binding(result: m.Changed) -> m.CompletedChangeBinding:
    """Retain complete immutable membership from the completed traversal."""
    return m.CompletedChangeBinding(
        tuple(
            m.ChangedSurfaceSelection(
                surface.surface,
                surface.reasons,
                tuple(
                    m.AcceptedDependencyEffect(surface.surface, item.ref, item.reasons)
                    for item in surface.conclusions
                ),
            )
            for surface in result.surfaces
        ),
        result.reestablishment_contexts,
    )


def page_contexts(
    part: m.ResultPart, contexts: tuple[m.InvestigationContextRef, ...]
) -> tuple[m.InvestigationContextRef, ...]:
    return _contexts_for_owners(contexts, m.affected_part_owners(part))


def _contexts_for_owners(
    contexts: tuple[m.InvestigationContextRef, ...], owners: set[str]
) -> tuple[m.InvestigationContextRef, ...]:
    selected = tuple(context for context in contexts if context.repository_id in owners)
    if {context.repository_id for context in selected} != owners:
        raise ValueError("actionable selected effects lack an owner context")
    return selected


class _Walk:
    """A local ordered prefix walk; collect full coordinates independent of bounds."""

    def __init__(self, count: int | None) -> None:
        self.remaining = count
        self.parts: list[m.ResultPart] = []

    def include(self, part: m.ResultPart) -> int:
        self.parts.append(part)
        size = len(part.items)
        if self.remaining is None:
            return size
        count = min(self.remaining, size)
        self.remaining -= count
        return count


def _take(
    walk: _Walk,
    items: tuple[_T, ...],
    make: _typing.Callable[[tuple[_T, ...]], m.ResultPart],
) -> tuple[_T, ...]:
    if not items:
        return ()
    return items[: walk.include(make(items))]


def _support_head(support: m.SupportQualification) -> m.SupportQualification:
    return _dataclasses.replace(support, findings=(), limitations=())


def _support_nested(
    walk: _Walk, support: m.SupportQualification, parent: m.SupportParent
) -> m.SupportQualification:
    findings = _take(
        walk,
        support.findings,
        lambda items: m.SupportFindingsPart(parent, 0, len(items), items),
    )
    limitations = _take(
        walk,
        support.limitations,
        lambda items: m.LimitationsPart(parent, 0, len(items), items),
    )
    return _dataclasses.replace(support, findings=findings, limitations=limitations)


def _conclusion_head(value: m.ConclusionView) -> m.ConclusionView:
    return _dataclasses.replace(
        value, evidence=(), support=_support_head(value.support)
    )


def _conclusion_nested(walk: _Walk, value: m.ConclusionView) -> m.ConclusionView:
    evidence = _take(
        walk,
        value.evidence,
        lambda items: m.EvidenceRefsPart(value.ref, 0, len(items), items),
    )
    support = _support_nested(walk, value.support, (value.ref,))
    return _dataclasses.replace(value, evidence=evidence, support=support)


def _conclusions(
    walk: _Walk,
    values: tuple[m.ConclusionView, ...],
    question: str | None = None,
    start: int = 0,
) -> tuple[m.ConclusionView, ...]:
    result: list[m.ConclusionView] = []
    for index in range(start, len(values)):
        value = values[index]
        head = _conclusion_head(value)
        part: m.ResultPart = (
            m.ConclusionsPart(index, len(values), (head,))
            if question is None
            else m.GroupConclusionsPart(question, index, len(values), (head,))
        )
        include = walk.include(part)
        nested = _conclusion_nested(walk, value)
        if include:
            result.append(nested)
    return tuple(result)


def _groups(
    walk: _Walk, values: tuple[m.AnswerGroup, ...]
) -> tuple[m.AnswerGroup, ...]:
    result = []
    for index, group in enumerate(values):
        first = group.conclusions[0]
        head = _dataclasses.replace(group, conclusions=(_conclusion_head(first),))
        include = walk.include(m.GroupsPart(index, len(values), (head,)))
        primary = _conclusion_nested(walk, first)
        tail = _conclusions(walk, group.conclusions, group.question, start=1)
        if include:
            result.append(_dataclasses.replace(group, conclusions=(primary, *tail)))
    return tuple(result)


def _historical(
    walk: _Walk, values: tuple[m.HistoricalConclusion, ...]
) -> tuple[m.HistoricalConclusion, ...]:
    result = []
    for index, value in enumerate(values):
        head = _dataclasses.replace(value, evidence=())
        include = walk.include(m.HistoricalPart(index, len(values), (head,)))
        evidence = _take(
            walk,
            value.evidence,
            lambda items: m.EvidenceRefsPart(value.ref, 0, len(items), items),
        )
        if include:
            result.append(_dataclasses.replace(value, evidence=evidence))
    return tuple(result)


def _audit_head(value: m.AuditConclusion, *, live_nested: bool) -> m.AuditConclusion:
    content = value.content
    if isinstance(content, m.SupportedAuditContent):
        qualification = content.qualification
        if live_nested and isinstance(qualification, m.SupportQualification):
            qualification = _support_head(qualification)
        content = _dataclasses.replace(
            content, evidence=(), qualification=qualification
        )
    return _dataclasses.replace(value, content=content, basis=())


def _audit_nested(
    walk: _Walk, value: m.AuditConclusion, *, live_nested: bool
) -> m.AuditConclusion:
    content = value.content
    if isinstance(content, m.SupportedAuditContent):
        evidence = _take(
            walk,
            content.evidence,
            lambda items: m.EvidenceRefsPart(value.ref, 0, len(items), items),
        )
        qualification = content.qualification
        if live_nested and isinstance(qualification, m.SupportQualification):
            qualification = _support_nested(walk, qualification, (value.ref,))
        content = _dataclasses.replace(
            content, evidence=evidence, qualification=qualification
        )
    basis = _take(
        walk,
        value.basis,
        lambda items: m.AuditBasisPart(value.ref, 0, len(items), items),
    )
    return _dataclasses.replace(value, content=content, basis=basis)


def _audits(
    walk: _Walk, values: tuple[m.AuditConclusion, ...], *, live_nested: bool
) -> tuple[m.AuditConclusion, ...]:
    result = []
    for index, value in enumerate(values):
        head = _audit_head(value, live_nested=live_nested)
        part: m.ResultPart = (
            m.AuditConclusionsPart(index, len(values), (head,))
            if live_nested
            else m.PriorConclusionsPart(index, len(values), (head,))
        )
        include = walk.include(part)
        nested = _audit_nested(walk, value, live_nested=live_nested)
        if include:
            result.append(nested)
    return tuple(result)


def _verification_head(value: m.VerificationView) -> m.VerificationView:
    qualification = value.qualification
    if isinstance(qualification, m.VerificationQualification):
        qualification = _dataclasses.replace(
            qualification, observations=(), limitations=()
        )
    return _dataclasses.replace(
        value, observations=(), environment_limitations=(), qualification=qualification
    )


def _verification_qualification(
    walk: _Walk, value: m.VerificationQualification, parent: m.VerificationRunId
) -> m.VerificationQualification:
    observations = []
    for index, item in enumerate(value.observations):
        head = _dataclasses.replace(item, evaluation=_support_head(item.evaluation))
        include = walk.include(
            m.ObservationQualificationsPart(
                parent, index, len(value.observations), (head,)
            )
        )
        evaluated = _support_nested(
            walk, item.evaluation, (parent, item.observation_id)
        )
        if include:
            observations.append(_dataclasses.replace(item, evaluation=evaluated))
    limitations = _take(
        walk,
        value.limitations,
        lambda items: m.LimitationsPart((parent,), 0, len(items), items),
    )
    return _dataclasses.replace(
        value, observations=tuple(observations), limitations=limitations
    )


def _verification_nested(walk: _Walk, value: m.VerificationView) -> m.VerificationView:
    parent = value.facts.run_id
    observations = _take(
        walk,
        value.observations,
        lambda items: m.VerificationObservationsPart(parent, 0, len(items), items),
    )
    limitations = _take(
        walk,
        value.environment_limitations,
        lambda items: m.EnvironmentLimitationsPart(parent, 0, len(items), items),
    )
    qualification = value.qualification
    if isinstance(qualification, m.VerificationQualification):
        qualification = _verification_qualification(walk, qualification, parent)
    return _dataclasses.replace(
        value,
        observations=observations,
        environment_limitations=limitations,
        qualification=qualification,
    )


def _verifications(
    walk: _Walk,
    values: tuple[m.VerificationView, ...],
    collection: m.DeliveryCollection,
) -> tuple[m.VerificationView, ...]:
    result = []
    for index, value in enumerate(values):
        head = _verification_head(value)
        part: m.ResultPart
        if collection is m.DeliveryCollection.VERIFICATION:
            part = m.VerificationPart(index, len(values), (head,))
        elif collection is m.DeliveryCollection.VERIFICATION_HISTORY:
            part = m.VerificationHistoryPart(index, len(values), (head,))
        else:
            part = m.VerificationRunsPart(index, len(values), (head,))
        include = walk.include(part)
        nested = _verification_nested(walk, value)
        if include:
            result.append(nested)
    return tuple(result)


def _resolution_head(value: m.ChallengeResolutionView) -> m.ChallengeResolutionView:
    return _dataclasses.replace(value, conclusions=(), withdrawn=(), evidence=())


def _resolution_nested(
    walk: _Walk,
    value: m.ChallengeResolutionView,
    parent: m.AcceptedChallengeDispositionRef,
) -> m.ChallengeResolutionView:
    conclusions = _take(
        walk,
        value.conclusions,
        lambda items: m.ResolutionConclusionsPart(parent, 0, len(items), items),
    )
    withdrawn = _take(
        walk,
        value.withdrawn,
        lambda items: m.ResolutionWithdrawnPart(parent, 0, len(items), items),
    )
    evidence = _take(
        walk,
        value.evidence,
        lambda items: m.ResolutionEvidencePart(parent, 0, len(items), items),
    )
    return _dataclasses.replace(
        value, conclusions=conclusions, withdrawn=withdrawn, evidence=evidence
    )


def _dispositions(
    walk: _Walk,
    values: tuple[m.AcceptedChallengeDisposition, ...],
    parent: m.ChallengeId | None = None,
) -> tuple[m.AcceptedChallengeDisposition, ...]:
    result: list[m.AcceptedChallengeDisposition] = []
    for index, value in enumerate(values):
        head: m.AcceptedChallengeDisposition = value
        if isinstance(value, m.AcceptedResolvedChallengeDisposition):
            head = _dataclasses.replace(
                value, resolution=_resolution_head(value.resolution)
            )
        part: m.ResultPart = (
            m.AcceptedChallengeDispositionsPart(index, len(values), (head,))
            if parent is None
            else m.ChallengeDispositionsPart(parent, index, len(values), (head,))
        )
        include = walk.include(part)
        if isinstance(value, m.AcceptedResolvedChallengeDisposition):
            coordinate = m.AcceptedChallengeDispositionRef(
                value.challenge_id, value.decision.challenge_revision
            )
            value = _dataclasses.replace(
                value, resolution=_resolution_nested(walk, value.resolution, coordinate)
            )
        if include:
            result.append(value)
    return tuple(result)


def _challenge_head(value: m.ChallengeView) -> m.ChallengeView:
    return _dataclasses.replace(
        value,
        target_conclusions=(),
        evidence=(),
        dispositions=(),
        resolution=(
            None if value.resolution is None else _resolution_head(value.resolution)
        ),
    )


def _challenge_nested(walk: _Walk, value: m.ChallengeView) -> m.ChallengeView:
    parent = value.facts.challenge_id
    targets = _take(
        walk,
        value.target_conclusions,
        lambda items: m.ChallengeTargetsPart(parent, 0, len(items), items),
    )
    evidence = _take(
        walk,
        value.evidence,
        lambda items: m.ChallengeEvidencePart(parent, 0, len(items), items),
    )
    dispositions = _dispositions(walk, value.dispositions, parent)
    resolution = value.resolution
    if resolution is not None:
        resolution = _resolution_nested(
            walk,
            resolution,
            m.AcceptedChallengeDispositionRef(parent, value.facts.challenge_revision),
        )
    return _dataclasses.replace(
        value,
        target_conclusions=targets,
        evidence=evidence,
        dispositions=dispositions,
        resolution=resolution,
    )


def _challenges(
    walk: _Walk, values: tuple[m.ChallengeView, ...]
) -> tuple[m.ChallengeView, ...]:
    result = []
    for index, value in enumerate(values):
        include = walk.include(
            m.ChallengesPart(index, len(values), (_challenge_head(value),))
        )
        nested = _challenge_nested(walk, value)
        if include:
            result.append(nested)
    return tuple(result)


def _governance(
    walk: _Walk, result: m.Answer | m.Gap
) -> (
    m.FunctionalPyramidView
    | m.FunctionalPyramidUnavailable
    | m.FunctionalPyramidParticipation
):
    view = result.functional_pyramid
    if not isinstance(view, m.FunctionalPyramidView):
        return view
    placements = _take(
        walk,
        view.placements,
        lambda items: m.PlacementsPart(0, len(items), items, parent=result.surface),
    )
    unresolved = _take(
        walk,
        view.unresolved,
        lambda items: m.UnresolvedPart(0, len(items), items, parent=result.surface),
    )
    incomplete = placements != view.placements or unresolved != view.unresolved
    if not incomplete:
        return view
    return _dataclasses.replace(
        view,
        placements=placements,
        unresolved=unresolved,
        truncated=True,
        omitted=("governance collection continues in the enclosing selection",),
    )


def _status(walk: _Walk, status: m.SurfaceStatus) -> m.SurfaceStatus:
    parent = status.subject
    pending = _take(
        walk,
        status.pending_refs,
        lambda items: m.PendingRefsPart(parent, 0, len(items), items),
    )
    stale = _take(
        walk,
        status.stale_refs,
        lambda items: m.StaleRefsPart(parent, 0, len(items), items),
    )
    descendants: tuple[m.SurfaceStatusSummary, ...] = ()
    if isinstance(parent, m.SurfaceStatusSubject):
        descendants = _take(
            walk,
            status.descendants,
            lambda items: m.DescendantsPart(parent, 0, len(items), items),
        )
    return _dataclasses.replace(
        status,
        pending_refs=pending,
        stale_refs=stale,
        descendants=descendants,
        partial=pending != status.pending_refs
        or stale != status.stale_refs
        or descendants != status.descendants,
    )


def _answer(
    walk: _Walk, value: m.Answer, history: tuple[m.VerificationView, ...]
) -> m.Answer:
    conclusions = _conclusions(walk, value.conclusions)
    groups = _groups(walk, value.groups)
    gaps = _take(walk, value.gaps, lambda items: m.GapsPart(0, len(items), items))
    governance = _governance(walk, value)
    status = _status(walk, value.status)
    verification = _verifications(
        walk, value.verification, m.DeliveryCollection.VERIFICATION
    )
    _verifications(walk, history, m.DeliveryCollection.VERIFICATION_HISTORY)
    return _dataclasses.replace(
        value,
        embedded=value.truncated and value.continuation is None,
        conclusions=conclusions,
        groups=groups,
        gaps=gaps,
        status=status,
        functional_pyramid=governance,
        verification=verification,
    )


def _gap(walk: _Walk, value: m.Gap) -> m.Gap:
    historical = _historical(walk, value.historical)
    changed_evidence = _take(
        walk,
        value.changed_evidence,
        lambda items: m.ChangedEvidencePart(0, len(items), items),
    )
    missing = _take(
        walk, value.missing, lambda items: m.MissingPart(0, len(items), items)
    )
    source_pointers = _take(
        walk,
        value.source_pointers,
        lambda items: m.SourcePointersPart(0, len(items), items),
    )
    governance = _governance(walk, value)
    status = _status(walk, value.status)
    return _dataclasses.replace(
        value,
        embedded=value.truncated and value.continuation is None,
        historical=historical,
        changed_evidence=changed_evidence,
        missing=missing,
        source_pointers=source_pointers,
        functional_pyramid=governance,
        status=status,
    )


def _snapshot(walk: _Walk, value: m.RetrievedUnderstanding) -> m.RetrievedUnderstanding:
    conclusions = _audits(walk, value.conclusions, live_nested=True)
    gaps = _take(walk, value.gaps, lambda items: m.GapsPart(0, len(items), items))
    challenges = _challenges(walk, value.challenges)
    curations = _take(
        walk, value.curations, lambda items: m.CurationsPart(0, len(items), items)
    )
    return _dataclasses.replace(
        value,
        conclusions=conclusions,
        gaps=gaps,
        challenges=challenges,
        curations=curations,
    )


def _historical_receipt(
    walk: _Walk,
    effect: m.HistoricalAcceptanceDetailUnavailable,
    parent: m.ReceiptRetrievalSelector,
) -> m.HistoricalAcceptanceDetailUnavailable:
    versions = _take(
        walk,
        effect.understanding_versions,
        lambda items: m.HistoricalUnderstandingVersionsPart(
            parent, 0, len(items), items
        ),
    )
    runs = _take(
        walk,
        effect.verification_run_ids,
        lambda items: m.HistoricalVerificationRunIdsPart(parent, 0, len(items), items),
    )
    challenges = _take(
        walk,
        effect.challenge_ids,
        lambda items: m.HistoricalChallengeIdsPart(parent, 0, len(items), items),
    )
    refs = _take(
        walk,
        effect.dependent_effect_refs,
        lambda items: m.DependentEffectRefsPart((parent,), 0, len(items), items),
    )
    return _dataclasses.replace(
        effect,
        understanding_versions=versions,
        verification_run_ids=runs,
        challenge_ids=challenges,
        dependent_effect_refs=refs,
    )


def _receipt(walk: _Walk, value: m.RetrievedReceipt) -> m.RetrievedReceipt:
    effect = value.accepted_effect
    parent = value.receipt_selector
    if isinstance(effect, m.AcceptedVerificationReceipt):
        effect = _dataclasses.replace(
            effect,
            verification_runs=_verifications(
                walk, effect.verification_runs, m.DeliveryCollection.VERIFICATION_RUNS
            ),
        )
    elif isinstance(effect, m.AcceptedUnderstandingReceipt):
        revisions = _take(
            walk,
            effect.revision_effects,
            lambda items: m.AcceptedRevisionEffectsPart(0, len(items), items),
        )
        dispositions = _dispositions(walk, effect.challenge_dispositions)
        dependencies = _take(
            walk,
            effect.dependency_effects.effects,
            lambda items: m.AcceptedDependencyEffectsPart(
                (parent,), 0, len(items), items
            ),
        )
        effect = _dataclasses.replace(
            effect,
            revision_effects=revisions,
            challenge_dispositions=dispositions,
            dependency_effects=m.AcceptedDependencyEffects(dependencies),
        )
    elif isinstance(effect, m.AcceptedChallengeReceipt):
        effect = _dataclasses.replace(
            effect,
            target_conclusions=_take(
                walk,
                effect.target_conclusions,
                lambda items: m.ChallengeTargetsPart(parent, 0, len(items), items),
            ),
        )
    elif isinstance(effect, m.HistoricalAcceptanceDetailUnavailable):
        effect = _historical_receipt(walk, effect, parent)
    return _dataclasses.replace(value, accepted_effect=effect)


def _project_ordinary(
    walk: _Walk, result: OrdinaryResult, history: tuple[m.VerificationView, ...]
) -> OrdinaryResult:
    if isinstance(result, m.Answer):
        return _answer(walk, result, history)
    if isinstance(result, m.Gap):
        return _gap(walk, result)
    if isinstance(result, m.RetrievedUnderstanding):
        return _snapshot(walk, result)
    if isinstance(result, m.RetrievedReceipt):
        return _receipt(walk, result)
    candidates = _take(
        walk,
        result.candidates,
        lambda items: m.AmbiguousCandidatesPart(0, len(items), items),
    )
    return _dataclasses.replace(result, candidates=candidates)


def collections(
    result: OrdinaryResult, history: tuple[m.VerificationView, ...]
) -> tuple[m.ResultPart, ...]:
    walk = _Walk(None)
    _project_ordinary(walk, result, history)
    return tuple(walk.parts)


def ordinary_limits(
    result: OrdinaryResult, parts: tuple[m.ResultPart, ...]
) -> tuple[int, int]:
    """Require one complete usable primary Answer conclusion; defer older history."""
    minimum = 2 if isinstance(result, m.AmbiguousSurface) else int(bool(parts))
    if isinstance(result, m.Answer):
        for part in parts[1:]:
            if not isinstance(
                part, (m.EvidenceRefsPart, m.SupportFindingsPart, m.LimitationsPart)
            ):
                break
            minimum += len(part.items)
    maximum = 0
    for part in parts:
        if isinstance(part, m.VerificationHistoryPart):
            break
        maximum += len(part.items)
    return minimum, maximum


def initial_prefix(
    result: OrdinaryResult,
    count: int,
    selection_id: str,
    cursor: str,
    omitted: tuple[str, ...],
) -> OrdinaryResult:
    marked = _dataclasses.replace(
        result,
        selection_id=selection_id,
        continuation=cursor,
        omitted=omitted,
        truncated=True,
    )
    return _project_ordinary(_Walk(count), marked, ())


def _surfaces(
    walk: _Walk, values: tuple[m.ChangedSurface, ...]
) -> tuple[m.ChangedSurface, ...]:
    selected = []
    for index, surface in enumerate(values):
        head = _dataclasses.replace(surface, conclusions=surface.conclusions[:1])
        include = walk.include(m.AffectedSurfacesPart(index, len(values), (head,)))
        tail = surface.conclusions[1:]
        if tail:
            tail = tail[
                : walk.include(
                    m.AffectedConclusionsPart(
                        surface.surface, 1, len(surface.conclusions), tail
                    )
                )
            ]
        if include:
            selected.append(
                _dataclasses.replace(
                    surface, conclusions=surface.conclusions[:1] + tail
                )
            )
    return tuple(selected)


def _project_effect(walk: _Walk, result: EffectResult) -> EffectResult:
    if isinstance(result, m.Challenged):
        prior = _audits(walk, result.prior_conclusions, live_nested=False)
        challenge = _challenge_nested(walk, result.challenge)
        return _dataclasses.replace(
            result, prior_conclusions=prior, challenge=challenge
        )
    if isinstance(result, m.UnderstandingRecorded):
        result = _dataclasses.replace(
            result,
            revision_effects=_take(
                walk,
                result.revision_effects,
                lambda items: m.RecordedRevisionEffectsPart(0, len(items), items),
            ),
            challenge_dispositions=_dispositions(walk, result.challenge_dispositions),
        )
    elif isinstance(result, m.FunctionalPyramidRecorded):
        result = _dataclasses.replace(
            result,
            participation_effects=_take(
                walk,
                result.participation_effects,
                lambda items: m.ParticipationEffectsPart(0, len(items), items),
            ),
        )
    surfaces = _surfaces(
        walk,
        result.surfaces if isinstance(result, m.Changed) else result.dependent_effects,
    )
    contexts = _contexts_for_owners(
        result.reestablishment_contexts,
        {
            surface.surface.repository_id
            for surface in surfaces
            if any(map(m.effect_is_actionable, surface.conclusions))
        },
    )
    if isinstance(result, m.Changed):
        return _dataclasses.replace(
            result, surfaces=surfaces, reestablishment_contexts=contexts
        )
    return _dataclasses.replace(
        result, dependent_effects=surfaces, reestablishment_contexts=contexts
    )


def effect_collections(result: EffectResult) -> tuple[m.ResultPart, ...]:
    walk = _Walk(None)
    _project_effect(walk, result)
    return tuple(walk.parts)


def effect_prefix(
    result: EffectResult,
    count: int,
    selection_id: str,
    cursor: str,
    omitted: tuple[str, ...],
) -> EffectResult:
    marked = _dataclasses.replace(
        result,
        selection_id=selection_id,
        continuation=cursor,
        omitted=omitted,
        truncated=True,
    )
    return _project_effect(_Walk(count), marked)


SurfaceHistories = tuple[tuple[m.VerificationView, ...], ...]


@_dataclasses.dataclass(frozen=True)
class SurfaceDelivery:
    """Initial ordered outcomes and the exact bound collection slices."""

    items: tuple[m.SurfaceOutcome, ...]
    ranges: tuple[m.DeliveryRange, ...]


def _surface_head(item: m.SurfaceOutcome, count: int) -> m.SurfaceOutcome:
    value = item.result
    assert isinstance(value, (m.Answer, m.Gap))
    marked = _dataclasses.replace(
        value,
        embedded=True,
        truncated=True,
        omitted=("continues in the enclosing selection",),
    )
    walk = _Walk(count)
    head = (
        _answer(walk, marked, ())
        if isinstance(marked, m.Answer)
        else _gap(walk, marked)
    )
    return _dataclasses.replace(item, result=head)


def surface_delivery(
    result: m.SurfaceSetResult,
    histories: SurfaceHistories,
    at: _datetime.datetime,
    fits: _typing.Callable[[m.SurfaceOutcome, int, int], bool],
) -> SurfaceDelivery:
    """Size single outcomes from the end so omission counts include later details."""
    items = list(result.items)
    details = {}
    prefixes = {}
    remaining = 0
    for index in reversed(range(result.total)):
        item = items[index]
        if isinstance(item.result, (m.Answer, m.Gap)):
            value, history = stable_observation(item.result, histories[index], at)
            assert isinstance(value, (m.Answer, m.Gap))
            item = _dataclasses.replace(item, result=value)
            if history or not fits(item, 0, remaining):
                parts = collections(value, history)
                minimum, maximum = ordinary_limits(value, parts)
                size = sum(len(part.items) for part in parts)
                maximum = min(maximum, size - 1)
                if maximum >= minimum:
                    n = largest_fitting_prefix(
                        maximum - minimum,
                        lambda k: fits(
                            _surface_head(item, minimum + k),
                            size - minimum - k,
                            remaining,
                        ),
                    )
                    prefix = minimum + (n or 0)
                    item = _surface_head(item, prefix)
                    details[index] = parts
                    prefixes[index] = prefix
                    remaining += size - prefix
            items[index] = item
        remaining += 1
    ranges = []
    start = 0
    for index in sorted(details):
        ranges.append(
            m.DeliveryRange(
                m.DeliveryCollection.SURFACE_OUTCOMES, start, index + 1 - start
            )
        )
        start = index + 1
        offset = 0
        for part in details[index]:
            size = len(part.items)
            skip = max(0, prefixes[index] - offset)
            if skip < size:
                ranges.append(
                    m.DeliveryRange(
                        m.DeliveryCollection.SURFACE_DETAIL,
                        offset + skip,
                        size - skip,
                        str(index),
                    )
                )
            offset += size
    if start < len(items):
        ranges.append(
            m.DeliveryRange(
                m.DeliveryCollection.SURFACE_OUTCOMES, start, len(items) - start
            )
        )
    return SurfaceDelivery(tuple(items), tuple(ranges))


def surface_page(
    result: m.SurfaceSetResult,
    histories: SurfaceHistories,
    selection: m.DeliverySelection,
    position: m.DeliveryPosition,
) -> _typing.Callable[[int], m.ResultPart]:
    """Reconstruct only the pending collection after complete fingerprint validation."""
    delivered, remaining = m.delivery_offset(selection, position)
    start = position.offset
    if position.collection is m.DeliveryCollection.SURFACE_OUTCOMES:
        end = start + remaining
        items = list(result.items[start:end])
        if len(items) != remaining:
            raise ValueError("surface range exceeds the bound selection")
        for i, item in enumerate(items):
            if isinstance(item.result, m.Answer):
                stable, _ = stable_observation(item.result, (), selection.created_at)
                assert isinstance(stable, m.Answer)
                items[i] = _dataclasses.replace(item, result=stable)
        # A split outcome always ends its range. Its first detail offset is
        # the exact number of children included in the original head.
        following = m.delivery_position(selection, delivered + remaining)
        if following is not None:
            if (
                following.collection is not m.DeliveryCollection.SURFACE_DETAIL
                or following.parent != str(end - 1)
            ):
                raise ValueError("surface range has an invalid detail parent")
            items[-1] = _surface_head(items[-1], following.offset)
        return lambda n: m.SurfaceOutcomesPart(
            start, result.total, m.share_placements(tuple(items[:n]))
        )

    if (
        position.collection is not m.DeliveryCollection.SURFACE_DETAIL
        or not isinstance(position.parent, str)
    ):
        raise ValueError("invalid surface detail position")
    index = int(position.parent)
    if not 0 <= index < result.total:
        raise ValueError("surface detail outside selection")
    value = result.items[index].result
    if not isinstance(value, (m.Answer, m.Gap)):
        raise ValueError("a failed surface has no details")
    stable_value, history = stable_observation(
        value, histories[index], selection.created_at
    )
    for part in collections(stable_value, history):
        if start < len(part.items):
            if start + remaining != len(part.items):
                raise ValueError(
                    "surface detail extent differs from the bound collection"
                )
            offset = delivery_range(part).start + start
            return lambda n: m.SurfaceOutcomePart(
                index,
                _typing.cast(
                    m.OrdinarySurfacePart, _slice_part(part, offset, start, n)
                ),
            )
        start -= len(part.items)
    raise ValueError("surface detail outside selected outcome")
