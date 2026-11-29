"""Typed collection selection for ordinary reads (FD-54–57).

The ordered collection occurrences are reconstructed from the exact original
obtain; the manifest stores only their coordinates and evaluated fingerprint.
"""

from __future__ import annotations

import dataclasses as _dataclasses
import typing as _typing

from span.core import model as m

OrdinaryResult = m.Answer | m.Gap | m.AmbiguousSurface | m.RetrievedUnderstanding
_T = _typing.TypeVar("_T")


def result_kind(result: OrdinaryResult) -> m.ResultKind:
    if isinstance(result, m.Answer):
        return m.ResultKind.ANSWER
    if isinstance(result, m.Gap):
        return m.ResultKind.GAP
    if isinstance(result, m.AmbiguousSurface):
        return m.ResultKind.AMBIGUOUS_SURFACE
    return m.ResultKind.RETRIEVED_UNDERSTANDING


def collections(
    result: OrdinaryResult, history: tuple[m.VerificationView, ...]
) -> tuple[m.ResultPart, ...]:
    """Select complete ordinary collections in their consumer order."""
    if isinstance(result, m.AmbiguousSurface):
        return (
            m.AmbiguousCandidatesPart(0, len(result.candidates), result.candidates),
        )
    parts: list[m.ResultPart] = []
    if isinstance(result, m.RetrievedUnderstanding):
        if result.conclusions:
            parts.append(
                m.AuditConclusionsPart(0, len(result.conclusions), result.conclusions)
            )
        if result.gaps:
            parts.append(m.GapsPart(0, len(result.gaps), result.gaps))
        if result.challenges:
            parts.append(m.ChallengesPart(0, len(result.challenges), result.challenges))
        if result.curations:
            parts.append(m.CurationsPart(0, len(result.curations), result.curations))
        return tuple(parts)
    if isinstance(result, m.Answer):
        if result.conclusions:
            parts.append(
                m.ConclusionsPart(0, len(result.conclusions), result.conclusions)
            )
        for index, group in enumerate(result.groups):
            head = _dataclasses.replace(group, conclusions=group.conclusions[:1])
            parts.append(m.GroupsPart(index, len(result.groups), (head,)))
            if len(group.conclusions) > 1:
                parts.append(
                    m.GroupConclusionsPart(
                        group.question, 1, len(group.conclusions), group.conclusions[1:]
                    )
                )
        if result.gaps:
            parts.append(m.GapsPart(0, len(result.gaps), result.gaps))
    else:
        if result.historical:
            parts.append(m.HistoricalPart(0, len(result.historical), result.historical))
        if result.changed_evidence:
            parts.append(
                m.ChangedEvidencePart(
                    0, len(result.changed_evidence), result.changed_evidence
                )
            )
        if result.missing:
            parts.append(m.MissingPart(0, len(result.missing), result.missing))
        if result.source_pointers:
            parts.append(
                m.SourcePointersPart(
                    0, len(result.source_pointers), result.source_pointers
                )
            )
    view = result.functional_pyramid
    if isinstance(view, m.FunctionalPyramidView):
        if view.placements:
            parts.append(m.PlacementsPart(0, len(view.placements), view.placements))
        if view.unresolved:
            parts.append(m.UnresolvedPart(0, len(view.unresolved), view.unresolved))
    status = result.status
    if status.pending_refs:
        parts.append(
            m.PendingRefsPart(0, len(status.pending_refs), status.pending_refs)
        )
    if status.stale_refs:
        parts.append(m.StaleRefsPart(0, len(status.stale_refs), status.stale_refs))
    if status.descendants:
        parts.append(m.DescendantsPart(0, len(status.descendants), status.descendants))
    if isinstance(result, m.Answer):
        if result.verification:
            parts.append(
                m.VerificationPart(0, len(result.verification), result.verification)
            )
        if history:
            parts.append(m.VerificationHistoryPart(0, len(history), history))
    return tuple(parts)


def delivery_range(part: m.ResultPart) -> m.DeliveryRange:
    """The exact collection-local interval carried by a typed result part."""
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
            m.DeliveryCollection.PENDING_REFS, part.start, len(part.items)
        )
    if isinstance(part, m.StaleRefsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.STALE_REFS, part.start, len(part.items)
        )
    if isinstance(part, m.DescendantsPart):
        return m.DeliveryRange(
            m.DeliveryCollection.DESCENDANTS, part.start, len(part.items)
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
            m.DeliveryCollection.PLACEMENTS, part.start, len(part.items)
        )
    if isinstance(part, m.UnresolvedPart):
        return m.DeliveryRange(
            m.DeliveryCollection.UNRESOLVED, part.start, len(part.items)
        )
    raise ValueError("part is not an ordinary read collection")


def part_at(
    parts: tuple[m.ResultPart, ...], position: m.DeliveryPosition, count: int
) -> m.ResultPart:
    """Return precisely the requested suffix at the bound collection occurrence."""
    for part in parts:
        extent = delivery_range(part)
        if (
            extent.collection is position.collection
            and extent.parent == position.parent
            and extent.start <= position.offset < extent.start + extent.count
        ):
            start = position.offset - extent.start
            if isinstance(part, m.ConclusionsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.GroupsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.GroupConclusionsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.GapsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.HistoricalPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.ChangedEvidencePart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.MissingPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.SourcePointersPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.PendingRefsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.StaleRefsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.DescendantsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.VerificationPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.AuditConclusionsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.ChallengesPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.CurationsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.AmbiguousCandidatesPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.VerificationHistoryPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.PlacementsPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
            if isinstance(part, m.UnresolvedPart):
                return _dataclasses.replace(
                    part, start=position.offset, items=part.items[start : start + count]
                )
    raise ValueError("delivery position is outside the ordinary selection")


def initial_prefix(
    result: OrdinaryResult,
    count: int,
    selection_id: str,
    cursor: str,
    omitted: tuple[str, ...],
) -> OrdinaryResult:
    """Retain the original envelope and exactly the selected ordered prefix."""
    remaining = count

    def take(items: tuple[_T, ...]) -> tuple[_T, ...]:
        nonlocal remaining
        prefix = items[:remaining]
        remaining -= len(prefix)
        return prefix

    if isinstance(result, m.AmbiguousSurface):
        return _dataclasses.replace(
            result,
            candidates=take(result.candidates),
            selection_id=selection_id,
            continuation=cursor,
            omitted=omitted,
            truncated=True,
        )
    if isinstance(result, m.RetrievedUnderstanding):
        return _dataclasses.replace(
            result,
            conclusions=take(result.conclusions),
            gaps=take(result.gaps),
            challenges=take(result.challenges),
            curations=take(result.curations),
            selection_id=selection_id,
            continuation=cursor,
            omitted=omitted,
            truncated=True,
        )
    if isinstance(result, m.Answer):
        conclusions = take(result.conclusions)
        groups = []
        for group in result.groups:
            selected = take(group.conclusions)
            if not selected:
                break
            groups.append(_dataclasses.replace(group, conclusions=selected))
        result = _dataclasses.replace(
            result,
            conclusions=conclusions,
            groups=tuple(groups),
            gaps=take(result.gaps),
        )
    else:
        result = _dataclasses.replace(
            result,
            historical=take(result.historical),
            changed_evidence=take(result.changed_evidence),
            missing=take(result.missing),
            source_pointers=take(result.source_pointers),
        )
    view = result.functional_pyramid
    if isinstance(view, m.FunctionalPyramidView):
        placements = take(view.placements)
        unresolved = take(view.unresolved)
        incomplete = placements != view.placements or unresolved != view.unresolved
        if incomplete:
            view = _dataclasses.replace(
                view,
                placements=placements,
                unresolved=unresolved,
                truncated=True,
                omitted=("governance collection continues in the enclosing selection",),
            )
    status = result.status
    pending = take(status.pending_refs)
    stale = take(status.stale_refs)
    descendants = take(status.descendants)
    status = _dataclasses.replace(
        status,
        pending_refs=pending,
        stale_refs=stale,
        descendants=descendants,
        partial=pending != status.pending_refs
        or stale != status.stale_refs
        or descendants != status.descendants,
    )
    if isinstance(result, m.Answer):
        result = _dataclasses.replace(result, verification=take(result.verification))
    return _dataclasses.replace(
        result,
        status=status,
        functional_pyramid=view,
        selection_id=selection_id,
        continuation=cursor,
        omitted=omitted,
        truncated=True,
    )
