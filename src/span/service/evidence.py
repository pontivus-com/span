"""Evidence admission service: exact sources and same-context extension.

This is the source-first half of the lifecycle. It admits exact text sources
into one server-issued context, reuses canonical observations for repeated
bytes/ranges, and reports one closed outcome per submitted item. It creates no
semantic question and performs no coverage work.
"""

from __future__ import annotations

import datetime as _datetime
import typing as _typing

from span.core import model as m
from span.core import support_rules
from span.core.identity import source_observation_identity
from span.core.recording import RecordingValidationError
from span.ports.evidence import EvidenceSource
from span.ports.lifecycle import LifecycleStorePort
from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY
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
    ) -> None:
        self._store = store
        self._evidence = evidence
        self._clock = clock or (lambda: _datetime.datetime.now(_datetime.timezone.utc))
        self._new_context_id = new_context_id or server_context_id
        self._policy = policy

    # -- context start / extension ----------------------------------------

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
        self._require_live(context)
        return self._admit(context, requests, bounds)

    def _admit(
        self,
        context: m.InvestigationContext,
        requests: tuple[m.EvidenceRequest, ...],
        bounds: m.QueryBounds,
    ) -> tuple[m.EvidenceAdmissionOutcome, ...]:
        now = self._clock()
        outcomes: list[m.EvidenceAdmissionOutcome] = []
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
            existed = self._store.has_source_observation(observation_id.value)
            if not existed:
                self._store.put_source_observation(
                    m.SourceObservation(
                        observation_id=observation_id,
                        repository_id=context.repository_id,
                        evidence=unit.evidence_ref,
                        content_digest=digest,
                        captured_at=now,
                        total_lines=total_lines,
                        delivered_ranges=delivered,
                        whole_file=whole_file,
                    )
                )
            self._store.add_context_evidence(
                context.context_id.value, observation_id.value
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
        return tuple(outcomes)

    def _require_live(self, context: m.InvestigationContext) -> None:
        if context.state is not m.ContextState.LIVE:
            raise RecordingValidationError("the investigation context is not live")
        if context.expires_at is not None and context.expires_at < self._clock():
            raise RecordingValidationError("the investigation context has expired")
