"""Evidence admission service: exact sources and same-context extension.

This is the source-first half of the lifecycle. It admits exact text sources
into one server-issued context, reuses canonical observations for repeated
bytes/ranges, and reports one closed outcome per submitted item. It creates no
semantic question and performs no coverage work.
"""

from __future__ import annotations

import dataclasses as _dataclasses
import datetime as _datetime
import typing as _typing

from span.core import model as m
from span.core import support_rules
from span.core.identity import payload_digest, source_observation_identity
from span.core.recording import RecordingValidationError
from span.ports.evidence import EvidenceSource
from span.ports.lifecycle import LifecycleStorePort
from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY
from span.service.contexts import ContextBinding
from span.service.ids import server_context_id

__all__ = ["EvidenceService"]


class EvidenceService:
    """Admit exact source evidence into repository-bound contexts."""

    def __init__(
        self,
        *,
        store: LifecycleStorePort,
        evidence: EvidenceSource,
        clock: _typing.Callable[[], _datetime.datetime] | None = None,
        new_context_id: _typing.Callable[[], str] | None = None,
        policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
        transaction: (
            _typing.Callable[[], _typing.ContextManager[LifecycleStorePort]] | None
        ) = None,
    ) -> None:
        self._transaction = transaction or store.transaction
        self._store = store
        self._evidence = evidence
        self._clock = clock or (lambda: _datetime.datetime.now(_datetime.timezone.utc))
        self._new_context_id = new_context_id or server_context_id
        self._policy = policy

    # -- context start / extension ----------------------------------------

    def is_available(self, repository_id: str, locator: str) -> bool:
        """Check access without reading the document."""
        return self._evidence.is_available(repository_id, locator)

    def is_servable(self, repository_id: str, locator: str) -> bool:
        """Check one path for text inventory membership."""
        return self._evidence.is_servable(repository_id, locator)

    def inventory_paths(
        self, repository_id: str, scope: m.EvidenceScope
    ) -> tuple[str, ...]:
        """Servable repository paths inside one scope, for boundary status."""
        pairs, _ = self._evidence.list_inventory_entries(repository_id, scope)
        return tuple(path for path, _ in pairs)

    def inventory_entries(
        self, repository_id: str, scope: m.EvidenceScope
    ) -> tuple[tuple[str, str], ...]:
        """Membership pairs for a discovery observation."""
        pairs, _ = self._evidence.list_inventory_entries(repository_id, scope)
        return pairs

    def context_observations(self, context_id: str) -> tuple[m.SourceObservation, ...]:
        """Return one context's admitted source observations in stable order."""
        return tuple(
            sorted(
                self._store.list_context_evidence(context_id),
                key=lambda item: item.observation_id.value,
            )
        )

    def admit(
        self,
        context: m.InvestigationContext,
        requests: tuple[m.EvidenceRequest, ...],
        bounds: m.QueryBounds,
    ) -> tuple[m.EvidenceAdmissionOutcome, ...]:
        """Bind exact source references into one live context."""

        with self._transaction() as store:
            retained = store.get_context(context.context_id.value)
            self._require_live(retained)
            outcomes, observations = self._stage_admission(
                store, retained, requests, bounds
            )
            self._commit_admission(store, retained, outcomes, observations)
            return outcomes

    def bind_admission(
        self,
        binding: ContextBinding,
        repository_id: str,
        request_id: m.RequestId,
        factory: _typing.Callable[[], m.InvestigationContext],
        fit: _typing.Callable[[m.EvidenceAdmissionView], m.AskResult],
    ) -> m.AskResult:
        """Stage, preflight and atomically bind the original ordered outcomes."""
        digest = payload_digest(binding)
        with self._transaction() as store:
            existing = store.find_context_by_request(repository_id, request_id)
            if existing is not None:
                retained = store.resolve_context(
                    repository_id, request_id, digest, lambda: existing
                )
                return self.recover_admission(retained, fit)
            context = factory()
            outcomes, observations = self._stage_admission(
                store,
                context,
                binding.source_requests,
                self._policy.default_query_bounds,
            )
            context = _dataclasses.replace(context, admission_outcomes=outcomes)
            fitted = fit(self._admission_view(context))
            if isinstance(fitted, m.Unavailable):
                return fitted
            store.resolve_context(repository_id, request_id, digest, lambda: context)
            self._commit_admission(store, context, outcomes, observations)
            return fitted

    def recover_admission(
        self,
        retained: m.InvestigationContext,
        fit: _typing.Callable[[m.EvidenceAdmissionView], m.AskResult],
    ) -> m.AskResult:
        """A live accepted binding is never silently renewed or replaced."""
        self._require_live(retained)
        if retained.admission_outcomes is None:
            fitted: m.AskResult = m.Unavailable(
                operation="ask",
                failure="original admission outcomes are historically unavailable",
                recovery="recover historical detail",
            )
        else:
            try:
                fitted = fit(self._admission_view(retained))
            except (OSError, ValueError, TypeError, LookupError) + (
                self._store.operational_errors
            ):
                fitted = m.Unavailable(
                    operation="ask",
                    failure="bound admission detail or continuation is unavailable",
                    recovery="restore delivery availability",
                )
        if isinstance(fitted, m.Unavailable):
            return _dataclasses.replace(
                fitted,
                recovery=(
                    f"original request {retained.request_id.value!r} remains bound "
                    f"to context {retained.context_id.value!r} in "
                    f"{retained.repository_id!r}; retry the identical request after "
                    "resolving the named delivery blocker"
                ),
            )
        return fitted

    @staticmethod
    def _admission_view(context: m.InvestigationContext) -> m.EvidenceAdmissionView:
        if context.admission_outcomes is None:
            raise ValueError("no complete original admission binding")
        return m.EvidenceAdmissionView(
            m.InvestigationContextRef(context.repository_id, context.context_id),
            context.admission_outcomes,
        )

    @staticmethod
    def _commit_admission(
        store: LifecycleStorePort,
        context: m.InvestigationContext,
        outcomes: tuple[m.EvidenceAdmissionOutcome, ...],
        observations: tuple[m.SourceObservation, ...],
    ) -> None:
        for observation in observations:
            store.put_source_observation(observation)
        for outcome in outcomes:
            if isinstance(outcome, (m.AdmittedEvidence, m.AlreadyAdmittedEvidence)):
                store.add_context_evidence(
                    context.context_id.value, outcome.observation_id.value
                )

    def _stage_admission(
        self,
        store: LifecycleStorePort,
        context: m.InvestigationContext,
        requests: tuple[m.EvidenceRequest, ...],
        bounds: m.QueryBounds,
    ) -> tuple[tuple[m.EvidenceAdmissionOutcome, ...], tuple[m.SourceObservation, ...]]:
        now = self._clock()
        outcomes: list[m.EvidenceAdmissionOutcome] = []
        observations: dict[m.SourceObservationId, m.SourceObservation] = {}
        for index, request in enumerate(requests):
            if index >= bounds.max_evidence_units:
                outcomes.append(
                    m.OmittedEvidence(
                        request,
                        "batch bound reached; resubmit the remaining items",
                    )
                )
                continue
            scope = context.scope
            if (scope.paths or scope.evidence_refs) and not (
                m.evidence_scope_allows(request.locator, scope)
            ):
                outcomes.append(
                    m.OmittedEvidence(
                        request,
                        "locator lies outside the admitted scope",
                    )
                )
                continue
            unit = self._evidence.read_exact(context.repository_id, request, None)
            if isinstance(unit, m.EvidenceSourceFailure):
                outcomes.append(unit)
                continue
            lines = unit.content.splitlines(keepends=True)
            total_lines = len(lines)
            if request.ranges:
                delivered = tuple(
                    sorted(
                        request.ranges,
                        key=lambda item: (item.start_line, item.end_line),
                    )
                )
                if any(item.end_line > total_lines for item in delivered):
                    outcomes.append(
                        m.OmittedEvidence(
                            request,
                            "requested range exceeds the observed "
                            f"{total_lines} lines",
                        )
                    )
                    continue
                whole_file = False
            else:
                delivered = ()
                whole_file = True
            if request.ranges:
                ranged = support_rules.ranged_fingerprint(unit.content, delivered)
                if ranged is None:
                    outcomes.append(
                        m.OmittedEvidence(
                            request,
                            "requested range cannot bind to the observed text",
                        )
                    )
                    continue
                digest = m.ContentDigest(f"sha256:{ranged}")
            else:
                digest = m.ContentDigest(f"sha256:{unit.content_fingerprint}")
            observation_id = source_observation_identity(
                context.repository_id,
                request.locator,
                digest,
                delivered,
                whole_file,
            )
            existed = observation_id in observations or store.has_source_observation(
                observation_id.value
            )
            if not existed:
                observations[observation_id] = m.SourceObservation(
                    observation_id=observation_id,
                    repository_id=context.repository_id,
                    evidence=unit.evidence_ref,
                    content_digest=digest,
                    captured_at=now,
                    total_lines=total_lines,
                    delivered_ranges=delivered,
                    whole_file=whole_file,
                )
            if existed:
                outcomes.append(m.AlreadyAdmittedEvidence(request, observation_id))
            else:
                outcomes.append(
                    m.AdmittedEvidence(
                        request=request,
                        observation_id=observation_id,
                        delivered_ranges=delivered,
                        admitted_at=now,
                        whole_file=whole_file,
                    )
                )
        return tuple(outcomes), tuple(observations.values())

    def _require_live(self, context: m.InvestigationContext) -> None:
        if context.state is not m.ContextState.LIVE:
            raise RecordingValidationError("the investigation context is not live")
        if context.expires_at is not None and context.expires_at < self._clock():
            raise RecordingValidationError("the investigation context has expired")
