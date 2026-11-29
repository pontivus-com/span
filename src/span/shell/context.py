"""Repository runtime opening and canonical lifecycle service composition.

Raw repository capabilities are opened independently of semantic services.
Installation-scoped Functional Pyramid composition consumes those raw runtimes;
only afterwards is a repository ServiceContext composed. This keeps the shell
as the effects/adapter owner and prevents a ServiceContext -> Functional Pyramid
-> ServiceContext construction cycle.
"""

from __future__ import annotations

import contextlib as _contextlib
import pathlib as _pathlib
import typing as _typing
from dataclasses import dataclass as _dataclass

from span.core import model as m
from span.ports.functional_pyramid import (
    FunctionalPyramidRepositoryRuntime,
    FunctionalPyramidStateTransaction,
)
from span.ports.lifecycle import LifecycleStorePort
from span.ports.evidence import RegisteredRepositoryRoots
from span.shell.filesystem_evidence import FilesystemEvidenceSource
from span.shell.mcp import ServiceContext
from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
from span.shell.sqlite_ownership import store_use_ownership
from span.shell.sqlite_store.lifecycle import (
    LifecycleStore,
    LifecycleStoreError,
)
from span.shell.sqlite_store.functional_pyramid import (
    FunctionalPyramidInstallationStore,
    FunctionalPyramidInstallationStoreError,
    ensure_functional_pyramid_installation_store,
    functional_pyramid_installation_path,
)
from span.shell.repository_identity import (
    canonical_root_from_config,
    repository_id_from_config,
)
from span.service.administration import initialize_repository
from span.service.answer import AnswerService
from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY
from span.service.addressing import AddressingService
from span.service.effects import DependencyEffectService
from span.service.evidence import EvidenceService
from span.service.functional_pyramid import FunctionalPyramidService
from span.service.lifecycle import LifecycleService
from span.service.reconsider import ReconsiderService
from span.service.support import SupportService
from span.service.understand import UnderstandService

__all__ = [
    "RepositoryNotInitialized",
    "RepositoryRuntime",
    "close_repository_context",
    "close_repository_runtime",
    "compose_context",
    "open_repository_context",
    "open_repository_runtime",
    "provision_repository",
    "provision_repository_runtime",
]


class RepositoryNotInitialized(LifecycleStoreError):
    """No compatible store exists for this repository; explicit setup is due."""


@_dataclass(frozen=True)
class RepositoryRuntime:
    """Raw registered-repository capabilities; no semantic services."""

    repository_id: str
    root: str
    evidence: FilesystemEvidenceSource
    store: LifecycleStore


def _open_store(
    data_root: _pathlib.Path,
    *,
    repository_id: str,
    root: str,
) -> LifecycleStore:
    store_path = data_root / f"{repository_id}.db"
    if not store_path.is_file():
        raise RepositoryNotInitialized(
            f"repository {repository_id} is not initialized; run the installer "
            "to bind it"
        )
    store = LifecycleStore(
        store_path,
        retention=DEFAULT_LIFECYCLE_RETENTION,
        initialize_schema=False,
        ownership_root=data_root,
    )
    try:
        try:
            bound_root = store.require_repository(repository_id)
        except LifecycleStoreError:
            raise RepositoryNotInitialized(
                f"store {store_path} has no binding for {repository_id}; "
                "run the installer to bind this repository"
            ) from None
        if bound_root != root:
            raise LifecycleStoreError(
                f"repository {repository_id} is bound to {bound_root!r}, "
                f"not {root!r}; refusing to serve a different root"
            )
    except BaseException:
        store.close()
        raise
    return store


def open_repository_runtime(
    data_dir: str | _pathlib.Path,
    repository_locator: str,
    *,
    registered_roots: RegisteredRepositoryRoots | None = None,
) -> RepositoryRuntime:
    """Open raw repository capabilities without composing semantic services."""
    data_root = _pathlib.Path(data_dir)
    repository_id = repository_id_from_config(repository_locator)
    root = canonical_root_from_config(repository_locator)
    store = _open_store(data_root, repository_id=repository_id, root=root)
    return RepositoryRuntime(
        repository_id=repository_id,
        root=root,
        evidence=FilesystemEvidenceSource(
            repository_id, root, registered_roots=registered_roots
        ),
        store=store,
    )


def close_repository_runtime(runtime: FunctionalPyramidRepositoryRuntime) -> None:
    """Close a raw runtime when its store is the canonical SQLite implementation."""
    store = runtime.store
    if not isinstance(store, LifecycleStore):
        raise TypeError("repository runtime store is not a LifecycleStore")
    store.close()


def compose_context(
    *,
    runtime: RepositoryRuntime,
    functional_pyramid: FunctionalPyramidService,
    repository_runtime: _typing.Callable[[str], FunctionalPyramidRepositoryRuntime],
    policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
    addressing: AddressingService | None = None,
    observational: bool = False,
    transaction: FunctionalPyramidStateTransaction | None = None,
    request_binding: m.RequestBinding | None = None,
) -> ServiceContext:
    """Compose the same lifecycle services over raw or transaction-bound ports."""
    repository_id = runtime.repository_id
    store: LifecycleStorePort = (
        runtime.store
        if transaction is None
        else transaction.repository_store(repository_id)
    )
    # Failure to acquire the complete retention transaction proves no receipt
    # eligible. Context membership expiry remains independently authorized.
    if not observational and transaction is None:
        try:
            functional_pyramid.reap_expired()
        except FunctionalPyramidInstallationStoreError:
            runtime.store.reap_expired()
    evidence = runtime.evidence
    seeds = store.load_authority_seeds(repository_id)

    def store_for(repo: str) -> LifecycleStorePort:
        if transaction is not None and repo in transaction.repository_ids:
            return transaction.repository_store(repo)
        return repository_runtime(repo).store

    def support_for(repo: str) -> SupportService:
        if transaction is None:
            return functional_pyramid.support_for_repository(repo)
        return functional_pyramid.support_for_repository(
            repo, store_for_repository=store_for
        )

    support = support_for(repository_id)
    evidence_service = EvidenceService(
        store=store,
        evidence=evidence,
        policy=policy,
        transaction=(
            (lambda: functional_pyramid.repository_transaction(repository_id))
            if transaction is None
            else store.transaction
        ),
    )
    semantic_transaction: _typing.Callable[
        [],
        _typing.ContextManager[
            tuple[FunctionalPyramidStateTransaction, DependencyEffectService]
        ],
    ]
    if transaction is None:
        effects = DependencyEffectService(
            repository_runtime=repository_runtime,
            registered_repository_ids=lambda: tuple(
                sorted(functional_pyramid.registered_repository_ids())
            ),
            support_for_repository=support_for,
            functional_route_impacts=functional_pyramid.changed_route_identities,
        )
        semantic_transaction = functional_pyramid.semantic_transaction
    else:
        effects = functional_pyramid.transaction_effects(transaction)

        def bound_semantic_transaction() -> (
            _typing.ContextManager[
                tuple[FunctionalPyramidStateTransaction, DependencyEffectService]
            ]
        ):
            assert transaction is not None
            return _contextlib.nullcontext((transaction, effects))

        semantic_transaction = bound_semantic_transaction
    lifecycle = LifecycleService(
        store=store,
        authority=store,
        support=support,
        evidence=evidence_service,
        functional_pyramid_route=functional_pyramid.route,
        effects=effects,
        semantic_transaction=semantic_transaction,
        policy=policy,
        request_binding=request_binding,
    )
    understand = UnderstandService(store=store, support=support)
    reconsider = ReconsiderService(
        store=store,
        effects=effects,
        understand=understand,
        evidence=evidence_service,
        policy=policy,
        addressing=addressing,
        semantic_transaction=semantic_transaction,
        continuation_for_transaction=functional_pyramid.continuation_service,
    )
    continuation = (
        functional_pyramid.continuation_service()
        if transaction is None
        else functional_pyramid.continuation_service(transaction)
    )
    answer = AnswerService(
        store=store,
        support=support,
        understand=understand,
        evidence=evidence_service,
        policy=policy,
        functional_pyramid_orientation=functional_pyramid.orientation,
        continuation=continuation,
        governance_continuation=functional_pyramid.continue_delivery,
        addressing=addressing,
    )
    return ServiceContext(
        repository_id=repository_id,
        root=runtime.root,
        evidence=evidence,
        store=store,
        lifecycle=lifecycle,
        evidence_service=evidence_service,
        understand=understand,
        support=support,
        reconsider=reconsider,
        answer=answer,
        authority_seeds=seeds,
    )


def open_repository_context(
    data_dir: str | _pathlib.Path,
    repository_locator: str,
    *,
    functional_pyramid: FunctionalPyramidService,
    repository_runtime: _typing.Callable[[str], FunctionalPyramidRepositoryRuntime],
    policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
) -> tuple[str, ServiceContext]:
    """Open and compose one repository through the installation runtime."""
    runtime = open_repository_runtime(data_dir, repository_locator)
    try:
        context = compose_context(
            runtime=runtime,
            functional_pyramid=functional_pyramid,
            repository_runtime=repository_runtime,
            policy=policy,
        )
    except BaseException:
        runtime.store.close()
        raise
    return runtime.repository_id, context


def close_repository_context(context: ServiceContext) -> None:
    """Close one composed repository context."""
    store = context.store
    if not isinstance(store, LifecycleStore):
        raise TypeError("repository context store is not a LifecycleStore")
    store.close()


def create_empty_repository_store(path: _pathlib.Path) -> None:
    """Create canonical empty schema; no authority or semantic registration."""
    LifecycleStore(path, retention=DEFAULT_LIFECYCLE_RETENTION).close()


def create_empty_installation_store(path: _pathlib.Path) -> None:
    FunctionalPyramidInstallationStore.create(
        path, retention=DEFAULT_LIFECYCLE_RETENTION
    ).close()


def provision_repository_runtime(
    data_dir: str | _pathlib.Path,
    request: m.InitializeRepositoryRequest,
    *,
    registered_roots: RegisteredRepositoryRoots | None = None,
    prepare_store: (
        _typing.Callable[[_pathlib.Path, _typing.Callable[[_pathlib.Path], None]], None]
        | None
    ) = None,
) -> tuple[RepositoryRuntime, m.InitializeRepositoryResult]:
    """Explicit setup, returning raw capabilities rather than partial services."""
    data_root = _pathlib.Path(data_dir)
    repository_id = repository_id_from_config(request.repository_locator)
    root = canonical_root_from_config(request.repository_locator)
    with store_use_ownership(data_root):
        repository_path = data_root / f"{repository_id}.db"
        if prepare_store is not None:
            prepare_store(
                functional_pyramid_installation_path(data_root),
                create_empty_installation_store,
            )
            prepare_store(repository_path, create_empty_repository_store)
        installation_store = ensure_functional_pyramid_installation_store(
            data_root, retention=DEFAULT_LIFECYCLE_RETENTION
        )
        installation_store.close()
        store = LifecycleStore(
            repository_path,
            retention=DEFAULT_LIFECYCLE_RETENTION,
            ownership_root=data_root,
        )
    try:
        evidence = FilesystemEvidenceSource(
            repository_id, root, registered_roots=registered_roots
        )
        result = initialize_repository(
            request,
            repository_id=repository_id,
            canonical_root=root,
            store=store,
            evidence=evidence,
        )
        runtime = RepositoryRuntime(
            repository_id=repository_id,
            root=root,
            evidence=evidence,
            store=store,
        )
    except BaseException:
        store.close()
        raise
    return runtime, result


def provision_repository(
    data_dir: str | _pathlib.Path,
    request: m.InitializeRepositoryRequest,
    *,
    functional_pyramid: FunctionalPyramidService,
    repository_runtime: _typing.Callable[[str], FunctionalPyramidRepositoryRuntime],
    policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
) -> tuple[ServiceContext, m.InitializeRepositoryResult]:
    """Explicit setup followed by canonical installation-aware composition."""
    runtime, result = provision_repository_runtime(data_dir, request)
    try:
        context = compose_context(
            runtime=runtime,
            functional_pyramid=functional_pyramid,
            repository_runtime=repository_runtime,
            policy=policy,
        )
    except BaseException:
        runtime.store.close()
        raise
    return context, result
