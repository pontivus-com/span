"""Installation-scoped runtime composition for the Version-1 lifecycle."""

from __future__ import annotations

import contextlib as _contextlib
import pathlib as _pathlib
import typing as _typing

from span.core import model as m
from span.core.schema import record_wire as _rw
from span.shell.context import (
    RepositoryRuntime,
    close_repository_runtime,
    compose_context,
    open_repository_runtime,
)
from span.shell.filesystem_evidence import FilesystemRegisteredRoots
from span.shell.functional_pyramid import open_functional_pyramid_service
from span.shell.mcp import ServiceContext
from span.shell.sqlite_store.lifecycle import (
    LifecycleRecordNotFound,
    LifecycleStoreConfigurationError,
    LifecycleStoreError,
    LifecycleStoreOperationalError,
)
from span.shell.sqlite_store.functional_pyramid import (
    FunctionalPyramidInstallationStoreError,
)
from span.shell.repository_identity import (
    canonical_root_from_config,
    repository_id_from_config,
)
from span.service.addressing import (
    AddressingService,
    admission_request_binding,
    recording_request_binding,
)
from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY
from span.service.continuation import deliver_committed
from span.service.functional_pyramid import FunctionalPyramidService
from span.service.reconsider import ReconsiderService

_IdentityRequest = m.AskRequest | _rw.RecordRequestWire | m.ReconsiderRequest
_IdentityResult = m.AskResult | m.RecordResult | m.ReconsiderResult


class _UnacceptedOperation(Exception):
    """Rollback an ordinary result that did not bind or accept anything."""

    def __init__(self, outcome: _IdentityResult) -> None:
        super().__init__("operation did not accept")
        self.outcome = outcome


class InstallationRuntime:
    """Own raw repository lifetimes and compose semantic contexts afterwards."""

    def __init__(
        self,
        *,
        data_dir: str | _pathlib.Path,
        repository_locator: _typing.Callable[[str], str],
        registered_repository_ids: _typing.Callable[[], tuple[str, ...]],
        policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
    ) -> None:
        self._data_dir = _pathlib.Path(data_dir)
        self._repository_locator = repository_locator
        self.registered_roots = FilesystemRegisteredRoots(
            lambda identity: canonical_root_from_config(repository_locator(identity)),
            registered_repository_ids,
        )
        self.addressing = AddressingService(
            self.registered_roots, self.repository_runtime
        )
        self._policy = policy
        self._runtimes: dict[str, RepositoryRuntime] = {}
        self._contexts: dict[str, ServiceContext] = {}
        self._functional_pyramid: FunctionalPyramidService | None = None

    @property
    def functional_pyramid(self) -> FunctionalPyramidService | None:
        return self._functional_pyramid

    def bind_functional_pyramid(self, service: FunctionalPyramidService | None) -> None:
        if self._functional_pyramid is not None:
            raise RuntimeError("Functional Pyramid service is already bound")
        self._functional_pyramid = service

    def repository_runtime(self, repository_id: str) -> RepositoryRuntime:
        runtime = self._runtimes.get(repository_id)
        if runtime is not None:
            return runtime
        try:
            locator = self._repository_locator(repository_id)
        except (KeyError, ValueError) as exc:
            raise LifecycleStoreError(
                f"unknown registered repository: {repository_id!r}"
            ) from exc
        runtime = open_repository_runtime(
            self._data_dir, locator, registered_roots=self.registered_roots
        )
        if runtime.repository_id != repository_id:
            runtime.store.close()
            raise LifecycleStoreError(
                "registered repository locator resolved to a different identity: "
                f"{repository_id!r} != {runtime.repository_id!r}"
            )
        self._runtimes[repository_id] = runtime
        return runtime

    def context_for_locator(
        self, repository_locator: str, *, observational: bool = False
    ) -> ServiceContext:
        repository_id = repository_id_from_config(repository_locator)
        context = self._contexts.get(repository_id)
        if context is not None:
            return context
        service = self._functional_pyramid
        if service is None:
            raise LifecycleStoreError(
                "Functional Pyramid installation state is unavailable; "
                "run the installer before serving repository operations"
            )
        runtime = self.repository_runtime(repository_id)
        context = compose_context(
            runtime=runtime,
            functional_pyramid=service,
            repository_runtime=self.repository_runtime,
            policy=self._policy,
            addressing=self.addressing,
            observational=observational,
        )
        self._contexts[repository_id] = context
        return context

    def addressed_operation(self, request: _IdentityRequest) -> _IdentityResult:
        """One installation transaction for an original request and canonical write."""
        service = self._functional_pyramid
        if service is None:
            raise LifecycleStoreError("installation request ownership is unavailable")
        if isinstance(request, m.AskRequest):
            binding = admission_request_binding(request)
            kind = m.AddressBindingKind.ADMISSION
        elif isinstance(request, _rw.RecordRequestWire):
            binding = recording_request_binding(request)
            kind = m.AddressBindingKind.RECORD
        else:
            binding = ReconsiderService.challenge_binding(request)
            kind = m.AddressBindingKind.RECORD
        normalized: _IdentityRequest = request

        def new_owner() -> str:
            nonlocal normalized
            if isinstance(request, m.AskRequest):
                normalized = self.addressing.obtain(request)
                assert normalized.repository_id is not None
                return normalized.repository_id
            if isinstance(request, _rw.RecordRequestWire):
                normalized = self.addressing.record(request)
                return normalized.bound_repository_id
            return request.bound_repository_id

        accepted: m.RecordReceipt | None = None
        outcome: _IdentityResult | None = None
        try:
            with service.addressed_transaction(
                binding,
                kind,
                new_owner,
                include_effects=(
                    isinstance(request, _rw.RecordRequestWire)
                    and request.kind is m.RecordKind.UNDERSTANDING
                ),
            ) as (transaction, owner, retained):
                context = compose_context(
                    runtime=self.repository_runtime(owner),
                    functional_pyramid=service,
                    repository_runtime=self.repository_runtime,
                    policy=self._policy,
                    addressing=self.addressing,
                    observational=True,
                    transaction=transaction,
                    request_binding=(
                        binding if kind is m.AddressBindingKind.RECORD else None
                    ),
                )
                if isinstance(normalized, m.AskRequest):
                    if retained is None:
                        outcome = context.answer.ask(normalized, addressing=binding)
                    else:
                        assert isinstance(retained, m.InvestigationContext)
                        outcome = context.answer.recover_admission(retained)
                    if (
                        context.store.find_context_by_request(owner, binding.request_id)
                        is None
                    ):
                        raise _UnacceptedOperation(outcome)
                elif isinstance(retained, m.RecordReceipt):
                    accepted = retained
                elif isinstance(normalized, _rw.RecordRequestWire):
                    decision = context.lifecycle.accept_record(normalized)
                    if isinstance(decision, m.Unavailable):
                        raise _UnacceptedOperation(decision)
                    accepted = decision
                else:
                    accepted = context.reconsider.accept_challenge(normalized)
                transaction.bind_request(binding, owner, kind)
        except _UnacceptedOperation as exc:
            return exc.outcome
        if accepted is not None:
            return self._deliver_committed(owner, service, accepted)
        assert outcome is not None
        return outcome

    def _deliver_committed(
        self,
        owner: str,
        service: FunctionalPyramidService,
        receipt: m.RecordReceipt,
    ) -> _IdentityResult:
        """Project after the receipt and addressed index have durably committed."""

        def compose() -> _IdentityResult:
            context = self.context_for_locator(
                self._repository_locator(owner), observational=True
            )
            result: m.RecordResult | m.ReconsiderResult
            if isinstance(receipt.accepted_effect, m.AcceptedChallengeOpeningEffect):
                result = context.understand.challenge_opening(receipt)
            else:
                result = context.lifecycle.replay(receipt)
            if isinstance(result, (m.UnderstandingRecorded, m.Challenged)):
                return service.fit_accepted(result)
            return result

        return deliver_committed(
            receipt.selector,
            receipt.committed_at,
            compose,
            operational_errors=(
                LifecycleRecordNotFound,
                LifecycleStoreConfigurationError,
                LifecycleStoreOperationalError,
                FunctionalPyramidInstallationStoreError,
            ),
        )

    def resume_accepted(
        self, bound: tuple[m.DeliverySelection, m.DeliveryPosition]
    ) -> m.AskResult:
        service = self._functional_pyramid
        binding = bound[0].binding
        if service is None or not isinstance(binding, m.AcceptedWriteBinding):
            raise LifecycleStoreError("accepted delivery owner is unavailable")
        selector = binding.selector
        if isinstance(selector, m.FunctionalPyramidReceiptSelector):
            return service.resume_delivery(bound)
        with service.semantic_transaction() as (transaction, _):
            context = compose_context(
                runtime=self.repository_runtime(selector.repository_id),
                functional_pyramid=service,
                repository_runtime=self.repository_runtime,
                policy=self._policy,
                addressing=self.addressing,
                observational=True,
                transaction=transaction,
            )
            receipt = context.store.get_receipt(
                m.RecordingKey(selector.repository_id, m.RequestId(selector.request_id))
            )
            delivery = service.continuation_service(transaction)
            if receipt is None:
                raise delivery.stale(bound[0])
            result: m.RecordResult | m.ReconsiderResult
            if binding.result_kind is m.ResultKind.CHALLENGED:
                result = context.understand.challenge_opening(receipt)
            else:
                result = context.lifecycle.replay(
                    receipt, retained_contexts=binding.contexts
                )
            if isinstance(result, (m.Challenged, m.UnderstandingRecorded)):
                return delivery.resume_effect(
                    bound, result, self._policy.max_response_bytes
                )
            return m.Unavailable(
                "ask",
                "accepted result detail is unavailable",
                "retrieve the named receipt or retry the continuation",
            )

    def close(self) -> None:
        self._contexts.clear()
        for repository_id in sorted(self._runtimes, reverse=True):
            close_repository_runtime(self._runtimes[repository_id])
        self._runtimes.clear()


@_contextlib.contextmanager
def open_installation_runtime(
    data_dir: str | _pathlib.Path,
    *,
    repository_locator: _typing.Callable[[str], str],
    registered_repository_ids: _typing.Callable[[], tuple[str, ...]],
    policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
) -> _typing.Iterator[InstallationRuntime]:
    """Open the one installation composition root and all lazy repository runtimes."""
    runtime = InstallationRuntime(
        data_dir=data_dir,
        repository_locator=repository_locator,
        registered_repository_ids=registered_repository_ids,
        policy=policy,
    )
    try:
        with open_functional_pyramid_service(
            data_dir,
            repository_runtime=runtime.repository_runtime,
            registered_roots=runtime.registered_roots,
            policy=policy,
        ) as functional_pyramid:
            runtime.bind_functional_pyramid(functional_pyramid)
            yield runtime
    finally:
        runtime.close()
