"""Durable bound delivery over installation selections.

A continuation binds one selected result and its evaluated state to a typed
collection position. It introduces no second codec: the token is an opaque
installation cursor. The store owns expiry; no source content is delivered.
"""

from __future__ import annotations

import dataclasses as _dataclasses
import datetime as _datetime
import logging as _logging
import typing as _typing
from functools import cache as _cache
from itertools import accumulate as _accumulate

from span.core import model as m
from span.core.paging import largest_fitting_prefix
from span.core.identity import payload_digest
from span.core.recording import RecordingValidationError, acceptance_envelope
from span.core.rejection import RejectionCauseKind
from span.ports.functional_pyramid import (
    FunctionalPyramidStatePort,
    FunctionalPyramidStateTransaction,
)
from span.service.bounds import encoded_size, prefix_sizes
from span.service.ids import server_cursor_id, server_selection_id
from span.service import ordinary_delivery as _ordinary

__all__ = ["ContinuationService", "attempt_delivery", "deliver_committed"]

_LOGGER = _logging.getLogger(__name__)
_T = _typing.TypeVar("_T")


def attempt_delivery(
    compose: _typing.Callable[[], _T],
    *,
    operational_errors: tuple[type[Exception], ...] = (),
) -> _T | None:
    """Contain delivery defects, not semantic execution or acceptance."""
    try:
        return compose()
    except (OSError,) + operational_errors:
        return None
    except Exception:  # noqa: BLE001 - delivery boundary
        _LOGGER.exception("unexpected result delivery failure")
        return None


def deliver_committed(
    selector: m.ReceiptRetrievalSelector | m.FunctionalPyramidReceiptSelector,
    committed_at: _datetime.datetime,
    compose: _typing.Callable[[], _T],
    *,
    operational_errors: tuple[type[Exception], ...] = (),
) -> _T | m.AcceptedDetailUnavailable:
    """P2 §4.2: once acceptance is durable, preserve its identity on failure."""
    detail = attempt_delivery(compose, operational_errors=operational_errors)
    if detail is None:
        return acceptance_envelope(selector, committed_at)
    return detail


_GovernanceResult = (
    m.FunctionalPyramidView
    | m.FunctionalPyramidStatus
    | m.FunctionalPyramidCandidate
    | m.RetrievedFunctionalPyramidReceipt
)
_BoundCursor = tuple[m.DeliverySelection, m.DeliveryPosition]


def _binding(
    selector: m.GovernanceReadSelector, result: _GovernanceResult
) -> m.GovernanceReadBinding:
    if isinstance(selector, m.FunctionalPyramidDirectorySelector) and isinstance(
        result, m.FunctionalPyramidView
    ):
        assert result.resolved_repository_id is not None
        return m.DirectoryReadBinding(
            selector,
            result.resolved_repository_id,
            result.placements,
            len(result.unresolved),
        )
    if isinstance(selector, m.FunctionalPyramidSelector) and isinstance(
        result, m.FunctionalPyramidStatus
    ):
        if result.pyramid_id is None or result.version is None:
            raise ValueError("inactive status has no pageable selection")
        return m.PyramidStatusReadBinding(
            selector,
            result.pyramid_id,
            result.version,
            result.member_repository_ids,
            len(result.findings),
        )
    if isinstance(selector, m.FunctionalPyramidCandidateSelector) and isinstance(
        result, m.FunctionalPyramidCandidate
    ):
        return m.PyramidCandidateReadBinding(
            selector,
            result.version,
            len(result.validation_findings),
            len(result.graph_findings),
        )
    if isinstance(selector, m.FunctionalPyramidReceiptSelector) and isinstance(
        result, m.RetrievedFunctionalPyramidReceipt
    ):
        historical = isinstance(
            result.dependency_effects, m.HistoricalAcceptanceDetailUnavailable
        )
        return m.PyramidReceiptReadBinding(
            selector,
            result.member_repository_ids,
            len(result.member_declaration_refs),
            len(result.participation_effects),
            len(_receipt_effects(result)),
            historical,
        )
    raise ValueError("result does not belong to the supplied exact selector")


def _result_kind(binding: m.GovernanceReadBinding) -> m.ResultKind:
    if isinstance(binding, m.DirectoryReadBinding):
        return m.ResultKind.FUNCTIONAL_PYRAMID_VIEW
    if isinstance(binding, m.PyramidStatusReadBinding):
        return m.ResultKind.FUNCTIONAL_PYRAMID_STATUS
    if isinstance(binding, m.PyramidReceiptReadBinding):
        return m.ResultKind.RETRIEVED_FUNCTIONAL_PYRAMID_RECEIPT
    return m.ResultKind.FUNCTIONAL_PYRAMID_CANDIDATE


def _total(selection: m.DeliverySelection) -> int:
    return sum(count for _, count in m.delivery_extents(selection.binding))


def _initial_count(
    selection: m.DeliverySelection,
    minimum: int,
    maximum: int,
    build: _typing.Callable[[int], object],
    limit: int,
) -> int | None:
    """Fit the exact prefix without assuming omission sizes grow across owners."""
    if maximum < minimum:
        return None
    ends = _accumulate(count for _, count in m.delivery_extents(selection.binding))
    transitions = tuple(end - minimum for end in ends if minimum < end < maximum)

    @_cache
    def measure(offset: int) -> tuple[int, int]:
        return prefix_sizes(build(offset + minimum))

    offset = largest_fitting_prefix(
        maximum - minimum,
        lambda n: measure(n)[0] <= limit,
        transitions=transitions,
        possible=lambda n: measure(n)[1] <= limit,
    )
    return None if offset is None else offset + minimum


def _parent_coordinate(position: m.DeliveryPosition) -> str:
    parent = position.parent
    if parent is None:
        return ""
    if isinstance(parent, str):
        coordinate = parent
    elif isinstance(parent, m.SurfaceKey):
        coordinate = f"{parent.repository_id}/{parent.locator}"
    elif isinstance(parent, m.ConclusionRevisionRef):
        coordinate = parent.label
    elif isinstance(parent, (m.ChallengeId, m.VerificationRunId)):
        coordinate = parent.value
    elif isinstance(parent, tuple):
        coordinate = "/".join(
            item.label if isinstance(item, m.ConclusionRevisionRef) else item.value
            for item in parent
        )
    elif isinstance(parent, m.AcceptedChallengeDispositionRef):
        coordinate = f"{parent.challenge_id.value}/{parent.challenge_revision.value}"
    elif isinstance(parent, m.ReceiptRetrievalSelector):
        coordinate = f"{parent.repository_id}/{parent.request_id}"
    else:
        coordinate = f"{parent.surface.repository_id}/{parent.surface.locator}"
        if isinstance(parent, m.QuestionStatusSubject):
            coordinate += f": {parent.question}"
        elif isinstance(parent, m.UnderstandingStatusSubject):
            coordinate += f"/{parent.understanding_id.value}/{parent.version.value}"
    return f" (parent {coordinate})"


def _omission(selection: m.DeliverySelection, delivered: int) -> tuple[str, ...]:
    position = m.delivery_position(selection, delivered)
    if position is None:
        return ()
    remaining = _total(selection) - delivered
    owner = _parent_coordinate(position)
    return (
        f"{position.collection.value}{owner}: {remaining} remaining selected items",
    )


def _recovery(binding: m.SelectionBinding) -> str:
    if isinstance(binding, m.CompletedChangeBinding):
        return "Retry the existing continuation when the named blocker is resolved"
    if isinstance(binding, m.AcceptedWriteBinding):
        return "Retrieve the accepted receipt or retry the existing continuation"
    if isinstance(binding, m.OrdinaryReadBinding):
        return "Repeat the original ask selection with no continuation"
    selector = binding.selector
    if isinstance(selector, m.FunctionalPyramidDirectorySelector):
        return (
            "Repeat FunctionalPyramidDirectorySelector with repository_id="
            f"{selector.repository_id!r}, directory={selector.directory!r}, "
            "and no after token"
        )
    if isinstance(selector, m.FunctionalPyramidSelector):
        coordinate = (
            f"repository_id={selector.repository_id!r}"
            if selector.repository_id is not None
            else (
                f"pyramid_id={selector.pyramid_id.value!r}"
                if selector.pyramid_id
                else "the original identity"
            )
        )
        return f"Repeat FunctionalPyramidSelector with {coordinate}"
    if isinstance(selector, m.FunctionalPyramidReceiptSelector):
        return f"Repeat FunctionalPyramidReceiptSelector with request_id={selector.request_id.value!r}"
    return (
        f"Repeat the original FunctionalPyramidCandidateSelector for {selector.action.value} "
        "with the same target version and member intents"
    )


def _unavailable(selection: m.DeliverySelection, delivered: int) -> m.Unavailable:
    position = m.delivery_position(selection, delivered)
    coordinate = (
        "initial result envelope"
        if position is None
        else f"{position.collection.value}[{position.offset}]"
    )
    if position is not None:
        coordinate += _parent_coordinate(position)
    return m.Unavailable(
        operation="ask",
        failure=f"Response budget cannot carry the required unit {coordinate}",
        recovery=(
            f"{_recovery(selection.binding)} with a narrower existing selection "
            "where applicable; otherwise report the named indivisible delivery blocker"
        ),
    )


def _effect_coordinate(part: m.ResultPart) -> str:
    if isinstance(part, m.AffectedSurfacesPart):
        surface = part.items[0]
        key = surface.surface
        coordinate = f"{key.repository_id}/{key.locator}"
        if surface.conclusions:
            coordinate += f": {surface.conclusions[0].ref.label}"
        return coordinate
    if isinstance(part, m.AffectedConclusionsPart):
        return f"{part.parent.repository_id}/{part.parent.locator}: {part.items[0].ref.label}"
    if isinstance(part, m.RecordedRevisionEffectsPart):
        return part.items[0].effect.ref.label
    if isinstance(part, m.PriorConclusionsPart):
        return part.items[0].ref.label
    if isinstance(part, m.ChallengeTargetsPart):
        return part.items[0].label
    if isinstance(part, m.ParticipationEffectsPart):
        return part.items[0].repository_id
    extent = _ordinary.delivery_range(part)
    return f"{extent.collection.value}[{extent.start}]"


def _blocked_effect(
    operation: str, part: m.ResultPart, recovery: str, limit: int
) -> m.Unavailable:
    """Measure the failure itself; the bound cursor identifies its exact unit."""
    detail = m.Unavailable(
        operation,
        f"Response budget cannot carry the required unit {_effect_coordinate(part)}",
        recovery,
    )
    if encoded_size(detail) <= limit:
        return detail
    return m.Unavailable(
        operation,
        "The exact unit at the retained continuation position cannot fit",
        recovery,
    )


def _receipt_effects(
    result: m.RetrievedFunctionalPyramidReceipt,
) -> tuple[m.AcceptedDependencyEffect, ...] | tuple[m.ConclusionRevisionRef, ...]:
    effects = result.dependency_effects
    if isinstance(effects, m.AcceptedDependencyEffects):
        return effects.effects
    return effects.dependent_effect_refs


def _receipt_prefix(
    result: m.RetrievedFunctionalPyramidReceipt, count: int
) -> m.RetrievedFunctionalPyramidReceipt:
    members = result.member_repository_ids[:count]
    count = max(0, count - len(result.member_repository_ids))
    declarations = result.member_declaration_refs[:count]
    count = max(0, count - len(result.member_declaration_refs))
    participation = result.participation_effects[:count]
    count = max(0, count - len(result.participation_effects))
    effects = result.dependency_effects
    if isinstance(effects, m.AcceptedDependencyEffects):
        effects = _dataclasses.replace(effects, effects=effects.effects[:count])
    else:
        effects = _dataclasses.replace(
            effects, dependent_effect_refs=effects.dependent_effect_refs[:count]
        )
    return _dataclasses.replace(
        result,
        member_repository_ids=members,
        member_declaration_refs=declarations,
        participation_effects=participation,
        dependency_effects=effects,
    )


def _initial_prefix(
    result: _GovernanceResult,
    selection: m.DeliverySelection,
    count: int,
    cursor: str,
) -> _GovernanceResult:
    if count == _total(selection):
        return result
    omitted = _omission(selection, count)
    if isinstance(result, m.FunctionalPyramidView):
        return _dataclasses.replace(
            result,
            placements=result.placements[:count],
            unresolved=result.unresolved[: max(0, count - len(result.placements))],
            selection_id=selection.selection_id,
            next_after=cursor,
            omitted=omitted,
            truncated=True,
        )
    if isinstance(result, m.FunctionalPyramidStatus):
        return _dataclasses.replace(
            result,
            member_repository_ids=result.member_repository_ids[:count],
            findings=result.findings[
                : max(0, count - len(result.member_repository_ids))
            ],
            selection_id=selection.selection_id,
            continuation=cursor,
            omitted=omitted,
            truncated=True,
        )
    if isinstance(result, m.RetrievedFunctionalPyramidReceipt):
        marked = _dataclasses.replace(
            result,
            selection_id=selection.selection_id,
            continuation=cursor,
            omitted=omitted,
            truncated=True,
        )
        return _receipt_prefix(marked, count)
    return _dataclasses.replace(
        result,
        validation_findings=result.validation_findings[:count],
        graph_findings=result.graph_findings[
            : max(0, count - len(result.validation_findings))
        ],
        selection_id=selection.selection_id,
        continuation=cursor,
        omitted=omitted,
        truncated=True,
    )


def _part(
    result: _GovernanceResult, position: m.DeliveryPosition, count: int
) -> m.ResultPart:
    start, end = position.offset, position.offset + count
    collection = position.collection
    if isinstance(result, m.FunctionalPyramidView):
        if collection is m.DeliveryCollection.PLACEMENTS:
            return m.PlacementsPart(
                start, len(result.placements), result.placements[start:end]
            )
        if collection is m.DeliveryCollection.UNRESOLVED:
            return m.UnresolvedPart(
                start, len(result.unresolved), result.unresolved[start:end]
            )
    if isinstance(result, m.FunctionalPyramidStatus):
        if collection is m.DeliveryCollection.MEMBER_REPOSITORY_IDS:
            return m.MemberRepositoryIdsPart(
                start,
                len(result.member_repository_ids),
                result.member_repository_ids[start:end],
            )
        if collection is m.DeliveryCollection.STATUS_FINDINGS:
            return m.StatusFindingsPart(
                start, len(result.findings), result.findings[start:end]
            )
    if isinstance(result, m.FunctionalPyramidCandidate):
        if collection is m.DeliveryCollection.VALIDATION_FINDINGS:
            return m.ValidationFindingsPart(
                start,
                len(result.validation_findings),
                result.validation_findings[start:end],
            )
        if collection is m.DeliveryCollection.GRAPH_FINDINGS:
            return m.GraphFindingsPart(
                start,
                len(result.graph_findings),
                result.graph_findings[start:end],
            )
    if isinstance(result, m.RetrievedFunctionalPyramidReceipt):
        return _receipt_part(result, position, count)
    raise ValueError("collection does not belong to the bound result")


def _receipt_part(
    result: m.RetrievedFunctionalPyramidReceipt,
    position: m.DeliveryPosition,
    count: int,
) -> m.ResultPart:
    start, end = position.offset, position.offset + count
    collection = position.collection
    if collection is m.DeliveryCollection.MEMBER_REPOSITORY_IDS:
        items = result.member_repository_ids
        return m.MemberRepositoryIdsPart(start, len(items), items[start:end])
    if collection is m.DeliveryCollection.MEMBER_DECLARATION_REFS:
        refs = result.member_declaration_refs
        return m.MemberDeclarationRefsPart(start, len(refs), refs[start:end])
    if collection is m.DeliveryCollection.PARTICIPATION_EFFECTS:
        participation = result.participation_effects
        return m.ParticipationEffectsPart(
            start, len(participation), participation[start:end]
        )
    parent = (m.FunctionalPyramidReceiptSelector(result.request_id),)
    effects = result.dependency_effects
    if isinstance(effects, m.AcceptedDependencyEffects):
        if collection is m.DeliveryCollection.ACCEPTED_DEPENDENCY_EFFECTS:
            return m.AcceptedDependencyEffectsPart(
                parent, start, len(effects.effects), effects.effects[start:end]
            )
    elif collection is m.DeliveryCollection.DEPENDENT_EFFECT_REFS:
        dependent = effects.dependent_effect_refs
        return m.DependentEffectRefsPart(
            parent, start, len(dependent), dependent[start:end]
        )
    raise ValueError("collection does not belong to the accepted receipt")


class ContinuationService:
    """Bind and fit public semantic selections at the existing installation owner."""

    def __init__(
        self,
        state: FunctionalPyramidStatePort,
        clock: _typing.Callable[[], _datetime.datetime],
        *,
        transaction: (
            _typing.Callable[
                [], _typing.ContextManager[FunctionalPyramidStateTransaction]
            ]
            | None
        ) = None,
    ) -> None:
        self._state = state
        self._clock = clock
        self._transaction = transaction or state.transaction

    @staticmethod
    def stale(selection: m.DeliverySelection) -> RecordingValidationError:
        return RecordingValidationError(
            "the bound selection is no longer current",
            cause_kind=RejectionCauseKind.CONTINUATION_INVALID,
            public_identity=selection.selection_id,
            public_cause="The bound selection is no longer available at this position.",
            required_action=_recovery(selection.binding),
        )

    def load(
        self,
        cursor_id: str,
        selector: m.FunctionalPyramidDirectorySelector | None = None,
    ) -> _BoundCursor:
        bound = self._state.load_delivery_cursor(cursor_id)
        if bound is None:
            raise RecordingValidationError.continuation_invalid(
                "the delivery cursor was not issued"
            )
        selection, position = bound
        governance = isinstance(
            selection.binding,
            (
                m.DirectoryReadBinding,
                m.PyramidStatusReadBinding,
                m.PyramidCandidateReadBinding,
                m.PyramidReceiptReadBinding,
            ),
        )
        stale = (
            not isinstance(
                selection.binding, (m.AcceptedWriteBinding, m.CompletedChangeBinding)
            )
            and self._clock() >= selection.expires_at
        ) or position.state_fingerprint != selection.state_fingerprint
        if selector is not None:
            if governance and isinstance(
                selection.binding,
                (
                    m.DirectoryReadBinding,
                    m.PyramidStatusReadBinding,
                    m.PyramidCandidateReadBinding,
                    m.PyramidReceiptReadBinding,
                ),
            ):
                stale = stale or selector != selection.binding.selector
            else:
                stale = True
        if stale:
            raise self.stale(selection)
        return bound

    def _surface_delivery(
        self,
        result: m.SurfaceSetResult,
        histories: _ordinary.SurfaceHistories,
        at: _datetime.datetime,
        selection_id: str,
        limit: int,
    ) -> _ordinary.SurfaceDelivery:
        cursor = server_cursor_id()

        def fits(item: m.SurfaceOutcome, detail: int, later: int) -> bool:
            remaining = detail + later
            if not remaining and item.index == 0:
                return False
            name = (
                f"surface_detail (parent {item.index})"
                if detail
                else "surface_outcomes"
            )
            omitted = (
                (f"{name}: {remaining} remaining selected items",) if remaining else ()
            )
            if item.index == 0:
                return (
                    encoded_size(
                        m.SurfaceSetResult(
                            (item,), result.total, selection_id, cursor, omitted, True
                        )
                    )
                    <= limit
                )
            return (
                encoded_size(
                    m.ResultPage(
                        selection_id=selection_id,
                        result_kind=m.ResultKind.SURFACE_SET,
                        parts=(
                            m.SurfaceOutcomesPart(item.index, result.total, (item,)),
                        ),
                        continuation=cursor if omitted else None,
                        omitted=omitted,
                        truncated=bool(omitted),
                        reestablishment_contexts=(),
                    )
                )
                <= limit
            )

        return _ordinary.surface_delivery(result, histories, at, fits)

    def initial_surface_set(
        self,
        request: m.AskRequest,
        result: m.SurfaceSetResult,
        histories: _ordinary.SurfaceHistories,
        fingerprint: m.ContentDigest,
        limit: int,
    ) -> m.AskResult:
        assert isinstance(request.selector, m.SurfaceSetSelector)
        now = self._clock()
        identity = server_selection_id()
        delivery = self._surface_delivery(result, histories, now, identity, limit)
        binding = m.OrdinaryReadBinding(
            request.selector.repository_id,
            request,
            m.ResultKind.SURFACE_SET,
            delivery.ranges,
        )
        selection = m.DeliverySelection(
            identity,
            now,
            now + self._state.retention.context_lifetime,
            fingerprint,
            binding,
        )
        cursor = server_cursor_id()

        def candidate(count: int) -> m.SurfaceSetResult:
            return m.SurfaceSetResult(
                m.share_placements(delivery.items[:count]),
                result.total,
                identity,
                cursor,
                _omission(selection, count),
                True,
            )

        count = _initial_count(
            selection,
            1,
            min(delivery.ranges[0].count, _total(selection) - 1),
            candidate,
            limit,
        )
        if count is None:
            return _unavailable(selection, 0)
        position = m.delivery_position(selection, count)
        assert position is not None
        with self._transaction() as transaction:
            transaction.write_delivery_selection(selection)
            issued = transaction.issue_delivery_cursor(identity, position, cursor)
        return _dataclasses.replace(candidate(count), continuation=issued)

    def resume_surface_set(
        self,
        bound: _BoundCursor,
        result: m.SurfaceSetResult,
        histories: _ordinary.SurfaceHistories,
        fingerprint: m.ContentDigest,
        limit: int,
    ) -> m.AskResult:
        selection, position = bound
        binding = selection.binding
        if (
            not isinstance(binding, m.OrdinaryReadBinding)
            or binding.result_kind is not m.ResultKind.SURFACE_SET
            or fingerprint != selection.state_fingerprint
            or self._clock() >= selection.expires_at
        ):
            raise self.stale(selection)
        try:
            part = _ordinary.surface_page(result, histories, selection, position)
        except ValueError as exc:
            raise self.stale(selection) from exc
        page = self._fit_page(bound, binding.result_kind, part, limit)
        if page is None:
            return _unavailable(selection, m.delivery_offset(selection, position)[0])
        return page

    def initial_ordinary(
        self,
        request: m.AskRequest,
        repository_id: str,
        result: _ordinary.OrdinaryResult,
        history: tuple[m.VerificationView, ...],
        fingerprint: m.ContentDigest,
        limit: int,
    ) -> m.AskResult:
        if not history and encoded_size(result) <= limit:
            return result
        now = self._clock()
        result, history = _ordinary.stable_observation(result, history, now)
        parts = _ordinary.collections(result, history)
        binding = m.OrdinaryReadBinding(
            repository_id,
            request,
            _ordinary.result_kind(result),
            tuple(_ordinary.delivery_range(part) for part in parts),
            tuple(item.facts.run_id for item in history),
        )
        selection = m.DeliverySelection(
            server_selection_id(),
            now,
            now + self._state.retention.context_lifetime,
            fingerprint,
            binding,
        )
        cursor_id = server_cursor_id()
        minimum, maximum = _ordinary.ordinary_limits(result, parts)

        def candidate(count: int) -> _ordinary.OrdinaryResult:
            return _ordinary.initial_prefix(
                result,
                count,
                selection.selection_id,
                cursor_id,
                _omission(selection, count),
            )

        maximum = min(maximum, _total(selection) - 1)
        count = _initial_count(selection, minimum, maximum, candidate, limit)
        if count is None:
            return _unavailable(selection, 0)
        position = m.delivery_position(selection, count)
        if position is None:
            return _unavailable(selection, count)
        fitted = candidate(count)
        with self._transaction() as transaction:
            transaction.write_delivery_selection(selection)
            issued = transaction.issue_delivery_cursor(
                selection.selection_id, position, cursor_id
            )
        return _dataclasses.replace(fitted, continuation=issued)

    def resume_ordinary(
        self,
        bound: _BoundCursor,
        result: _ordinary.OrdinaryResult,
        history: tuple[m.VerificationView, ...],
        fingerprint: m.ContentDigest,
        limit: int,
    ) -> m.AskResult:
        selection, position = bound
        binding = selection.binding
        result, history = _ordinary.stable_observation(
            result, history, selection.created_at
        )
        parts = _ordinary.collections(result, history)
        if (
            not isinstance(binding, m.OrdinaryReadBinding)
            or fingerprint != selection.state_fingerprint
            or self._clock() >= selection.expires_at
            or _ordinary.result_kind(result) is not binding.result_kind
            or tuple(_ordinary.delivery_range(part) for part in parts) != binding.ranges
            or tuple(item.facts.run_id for item in history) != binding.history_run_ids
        ):
            raise self.stale(selection)
        page = self._fit_page(
            bound,
            binding.result_kind,
            lambda count: _ordinary.part_at(parts, position, count),
            limit,
        )
        if page is None:
            delivered, _ = m.delivery_offset(selection, position)
            return _unavailable(selection, delivered)
        return page

    def initial_accepted(
        self, result: _ordinary.AcceptedResult, limit: int
    ) -> _ordinary.AcceptedResult | m.AcceptedDetailUnavailable:
        def compose() -> _ordinary.AcceptedResult | m.AcceptedDetailUnavailable:
            if encoded_size(result) <= limit:
                return result
            parts = _ordinary.effect_collections(result)
            binding = m.AcceptedWriteBinding(
                result.receipt_selector,
                _ordinary.effect_kind(result),
                tuple(_ordinary.delivery_range(part) for part in parts),
                (
                    ()
                    if isinstance(result, m.Challenged)
                    else result.reestablishment_contexts
                ),
            )
            fitted = self._initial_effect(result, binding, limit)
            if isinstance(
                fitted,
                (m.UnderstandingRecorded, m.FunctionalPyramidRecorded, m.Challenged),
            ):
                return fitted
            return acceptance_envelope(result.receipt_selector, result.committed_at)

        return deliver_committed(
            result.receipt_selector,
            result.committed_at,
            compose,
            operational_errors=self._state.operational_errors,
        )

    def initial_completed(
        self, result: m.Changed, limit: int
    ) -> m.Changed | m.Unavailable:
        if encoded_size(result) <= limit:
            return result
        binding = _ordinary.completed_binding(result)
        fitted = self._initial_effect(result, binding, limit)
        if isinstance(fitted, (m.Changed, m.Unavailable)):
            return fitted
        return m.Unavailable(
            "reconsider",
            "completed change cannot fit its minimum delivery envelope",
            "resolve the indivisible result delivery blocker",
        )

    def _initial_effect(
        self,
        result: _ordinary.EffectResult,
        binding: m.AcceptedWriteBinding | m.CompletedChangeBinding,
        limit: int,
    ) -> _ordinary.EffectResult | m.Unavailable | None:
        now = self._clock()
        selection = m.DeliverySelection(
            server_selection_id(),
            now,
            now + self._state.retention.replay_retention,
            payload_digest(_dataclasses.replace(binding, contexts=())),
            binding,
        )
        maximum = _total(selection) - 1
        if maximum < 1:
            return self._blocked_initial_effect(selection, result, limit)
        cursor_id = server_cursor_id()

        def candidate(count: int) -> _ordinary.EffectResult:
            return _ordinary.effect_prefix(
                result,
                count,
                selection.selection_id,
                cursor_id,
                _omission(selection, count),
            )

        count = _initial_count(selection, 1, maximum, candidate, limit)
        if count is None:
            return self._blocked_initial_effect(selection, result, limit)
        position = m.delivery_position(selection, count)
        assert position is not None
        fitted = candidate(count)
        with self._transaction() as transaction:
            transaction.write_delivery_selection(selection)
            issued = transaction.issue_delivery_cursor(
                selection.selection_id, position, cursor_id
            )
        return _dataclasses.replace(fitted, continuation=issued)

    def _blocked_initial_effect(
        self,
        selection: m.DeliverySelection,
        result: _ordinary.EffectResult,
        limit: int,
    ) -> m.Unavailable | None:
        if not isinstance(selection.binding, m.CompletedChangeBinding):
            return None
        position = m.delivery_position(selection, 0)
        if position is None:
            return None
        part = _ordinary.part_at(_ordinary.effect_collections(result), position, 1)
        cursor = server_cursor_id()
        with self._transaction() as transaction:
            transaction.write_delivery_selection(selection)
            issued = transaction.issue_delivery_cursor(
                selection.selection_id, position, cursor
            )
        return _blocked_effect(
            "reconsider",
            part,
            "Retry ask with continuation=" + issued,
            limit,
        )

    def resume_effect(
        self, bound: _BoundCursor, result: _ordinary.EffectResult, limit: int
    ) -> m.ResultPage | m.Unavailable:
        selection, position = bound
        binding = selection.binding
        parts = _ordinary.effect_collections(result)
        kind = _ordinary.effect_kind(result)
        if isinstance(binding, m.AcceptedWriteBinding):
            valid = (
                not isinstance(result, m.Changed)
                and result.receipt_selector == binding.selector
                and kind is binding.result_kind
            )
        else:
            valid = isinstance(binding, m.CompletedChangeBinding) and isinstance(
                result, m.Changed
            )
        if not valid or not isinstance(
            binding, (m.AcceptedWriteBinding, m.CompletedChangeBinding)
        ):
            raise self.stale(selection)
        if tuple(_ordinary.delivery_range(part) for part in parts) != binding.ranges:
            raise self.stale(selection)
        contexts = (
            () if isinstance(result, m.Challenged) else result.reestablishment_contexts
        )
        if contexts != binding.contexts:
            with self._transaction() as transaction:
                transaction.refresh_delivery_contexts(selection, contexts)
        page = self._fit_page(
            bound,
            kind,
            lambda n: _ordinary.part_at(parts, position, n),
            limit,
            contexts=contexts,
        )
        if page is None:
            blocked = _ordinary.part_at(parts, position, 1)
            return _blocked_effect("ask", blocked, _recovery(binding), limit)
        return page

    def issue_at(
        self, selection: m.DeliverySelection, position: m.DeliveryPosition
    ) -> str:
        """Issue one more opaque position on an already bound selection."""
        cursor_id = server_cursor_id()
        with self._transaction() as transaction:
            return transaction.issue_delivery_cursor(
                selection.selection_id, position, cursor_id
            )

    def initial(
        self,
        selector: m.GovernanceReadSelector,
        result: _GovernanceResult,
        fingerprint: m.ContentDigest,
        limit: int,
    ) -> _GovernanceResult | m.Unavailable:
        if encoded_size(result) <= limit:
            return result
        now = self._clock()
        selection = m.DeliverySelection(
            selection_id=server_selection_id(),
            created_at=now,
            expires_at=now + self._state.retention.context_lifetime,
            state_fingerprint=fingerprint,
            binding=_binding(selector, result),
        )
        cursor_id = server_cursor_id()
        count = _initial_count(
            selection,
            1,
            _total(selection),
            lambda n: _initial_prefix(result, selection, n, cursor_id),
            limit,
        )
        if count is None:
            return _unavailable(selection, 0)
        position = m.delivery_position(selection, count)
        if position is None:
            return result
        candidate = _initial_prefix(result, selection, count, cursor_id)
        with self._transaction() as transaction:
            transaction.write_delivery_selection(selection)
            issued = transaction.issue_delivery_cursor(
                selection.selection_id, position, cursor_id
            )
        if isinstance(candidate, m.FunctionalPyramidView):
            return _dataclasses.replace(candidate, next_after=issued)
        return _dataclasses.replace(candidate, continuation=issued)

    def resume(
        self,
        bound: _BoundCursor,
        result: _GovernanceResult,
        fingerprint: m.ContentDigest,
        limit: int,
    ) -> m.ResultPage | m.Unavailable:
        selection, position = bound
        binding = selection.binding
        if not isinstance(
            binding,
            (
                m.DirectoryReadBinding,
                m.PyramidStatusReadBinding,
                m.PyramidCandidateReadBinding,
                m.PyramidReceiptReadBinding,
            ),
        ):
            raise self.stale(selection)
        if (
            fingerprint != selection.state_fingerprint
            or self._clock() >= selection.expires_at
            or _binding(binding.selector, result) != binding
        ):
            raise self.stale(selection)
        page = self._fit_page(
            bound,
            _result_kind(binding),
            lambda count: _part(result, position, count),
            limit,
        )
        if page is None:
            delivered, _ = m.delivery_offset(selection, position)
            return _unavailable(selection, delivered)
        return page

    def _fit_page(
        self,
        bound: _BoundCursor,
        result_kind: m.ResultKind,
        part: _typing.Callable[[int], m.ResultPart],
        limit: int,
        *,
        contexts: tuple[m.InvestigationContextRef, ...] = (),
    ) -> m.ResultPage | None:
        """One exact encoded-size and position fitter for bound results."""
        selection, position = bound
        try:
            delivered, remaining = m.delivery_offset(selection, position)
        except ValueError as exc:
            raise self.stale(selection) from exc
        cursor_id = server_cursor_id()

        def build(count: int) -> m.ResultPage:
            omitted = _omission(selection, delivered + count)
            selected = part(count)
            return m.ResultPage(
                selection_id=selection.selection_id,
                result_kind=result_kind,
                parts=(selected,),
                reestablishment_contexts=_ordinary.page_contexts(selected, contexts),
                continuation=cursor_id if omitted else None,
                omitted=omitted,
                truncated=bool(omitted),
            )

        count = largest_fitting_prefix(
            remaining, lambda n: n > 0 and encoded_size(build(n)) <= limit
        )
        if not count:
            return None
        candidate = build(count)
        next_position = m.delivery_position(selection, delivered + count)
        if next_position is None:
            return candidate
        with self._transaction() as transaction:
            issued = transaction.issue_delivery_cursor(
                selection.selection_id, next_position, cursor_id
            )
        return _dataclasses.replace(candidate, continuation=issued)
