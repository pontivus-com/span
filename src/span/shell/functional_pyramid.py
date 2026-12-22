"""Filesystem-backed Functional Pyramid declaration source."""

from __future__ import annotations

import contextlib as _contextlib
import datetime as _datetime
import json as _json
import pathlib as _pathlib
import typing as _typing

from span.core import functional_pyramid as _fp
from span.core import model as m
from span.ports.evidence import RegisteredRepositoryRoots
from span.ports.functional_pyramid import (
    FunctionalPyramidDeclarationInvalid,
    FunctionalPyramidDeclarationPort,
    FunctionalPyramidRepositoryRuntime,
    FunctionalPyramidRepositoryUnavailable,
    FunctionalPyramidStatePort,
)
from span.shell.filesystem_evidence import (
    FilesystemEvidenceSource,
    FilesystemRegisteredRoots,
)
from span.shell.install.governed import pending_participation
from span.shell.sqlite_ownership import store_use_ownership
from span.shell.sqlite_store.functional_pyramid import (
    FunctionalPyramidInstallationStore,
    functional_pyramid_installation_path,
)
from span.shell.sqlite_store.lifecycle import (
    LifecycleStore,
    SchemaVersionError,
    UnknownRepository,
)
from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY
from span.service.functional_pyramid import FunctionalPyramidService


class FilesystemFunctionalPyramidDeclarations(FunctionalPyramidDeclarationPort):
    """Read strict declarations from registered repository roots."""

    def __init__(
        self,
        repository_root: _typing.Callable[[str], str],
        *,
        registered_roots: RegisteredRepositoryRoots | None = None,
    ) -> None:
        self._repository_root = repository_root
        self._registered_roots = registered_roots
        self._sources: dict[str, FilesystemEvidenceSource] | None = None
        self._verified: _typing.Mapping[
            m.EvidenceRef, m.FunctionalPyramidDeclaration
        ] = {}

    @_contextlib.contextmanager
    def declaration_pass(
        self,
        verified: _typing.Mapping[m.EvidenceRef, m.FunctionalPyramidDeclaration],
    ) -> _typing.Iterator[None]:
        """Bind reusable typed declarations only during live source reads."""
        roots = self._registered_roots
        prior = self._sources, self._verified
        with (
            roots.declaration_pass()
            if isinstance(roots, FilesystemRegisteredRoots)
            else _contextlib.nullcontext()
        ):
            self._sources, self._verified = {}, verified
            try:
                yield
            finally:
                self._sources, self._verified = prior

    def _source(self, repository_id: str) -> FilesystemEvidenceSource:
        if self._sources is not None and repository_id in self._sources:
            return self._sources[repository_id]
        try:
            root = self._repository_root(repository_id)
        except (OSError, ValueError, UnknownRepository) as exc:
            raise FunctionalPyramidRepositoryUnavailable(
                f"Functional Pyramid member {repository_id!r} is unavailable"
            ) from exc
        source = FilesystemEvidenceSource(
            repository_id, root, registered_roots=self._registered_roots
        )
        if self._sources is not None:
            self._sources[repository_id] = source
        return source

    def read_bootstrap(
        self, repository_id: str
    ) -> tuple[m.EvidenceRef, m.FunctionalPyramidBootstrap] | None:
        request = m.EvidenceRequest(".span/functional-pyramid.json")
        result = self._source(repository_id).read_exact(repository_id, request, None)
        if isinstance(result, m.EvidenceSourceFailure):
            if result.kind is m.EvidenceSourceFailureKind.MISSING:
                return None
            raise FunctionalPyramidDeclarationInvalid(
                "Functional Pyramid bootstrap cannot be read"
            )
        try:
            bootstrap = _fp.decode_functional_pyramid_bootstrap(result.content)
        except ValueError as exc:
            raise FunctionalPyramidDeclarationInvalid(
                "Functional Pyramid bootstrap violates the Version-2 contract"
            ) from exc
        return result.evidence_ref, bootstrap

    def directory_exists(self, repository_id: str, directory: str) -> bool:
        root = _pathlib.Path(self._repository_root(repository_id)).resolve()
        selected = root if directory == "." else (root / directory).resolve()
        try:
            selected.relative_to(root)
        except ValueError:
            return False
        return selected.is_dir()

    def read_declaration(self, repository_id: str, request: m.EvidenceRequest) -> (
        tuple[
            m.EvidenceRef,
            m.FunctionalPyramidDeclaration,
            tuple[m.FunctionalPyramidFinding, ...],
        ]
        | m.EvidenceSourceFailure
    ):
        if request.ranges:
            raise FunctionalPyramidDeclarationInvalid(
                "Functional Pyramid declaration sources must be whole documents"
            )
        result = self._source(repository_id).read_exact(repository_id, request, None)
        if isinstance(result, m.EvidenceSourceFailure):
            return result
        previous = self._verified.get(result.evidence_ref)
        if previous is not None:
            return result.evidence_ref, previous, ()
        try:
            declaration, findings = _fp.decode_functional_pyramid_declaration(
                result.content,
                repository_id=repository_id,
                declaration_locator=request.locator,
            )
        except ValueError as exc:
            unsupported_version: int | None = None
            try:
                parsed = _json.loads(result.content)
                if isinstance(parsed, dict):
                    version = parsed.get("version")
                    if isinstance(version, int) and not isinstance(version, bool):
                        unsupported_version = version
            except _json.JSONDecodeError:
                pass
            raise FunctionalPyramidDeclarationInvalid(
                "Functional Pyramid declaration violates the Version-4 contract",
                unsupported_version=unsupported_version,
            ) from exc
        return result.evidence_ref, declaration, findings


class _InstallationAuthorityResolver:
    def __init__(
        self,
        repository_runtime: _typing.Callable[[str], FunctionalPyramidRepositoryRuntime],
    ) -> None:
        self._repository_runtime = repository_runtime

    def resolve_authority(
        self, repository_id: str, authority_ref: str
    ) -> m.AuthorityBinding:
        return self._repository_runtime(repository_id).store.resolve_authority(
            repository_id, authority_ref
        )


@_contextlib.contextmanager
def open_functional_pyramid_service(
    data_dir: str | _pathlib.Path,
    *,
    repository_runtime: _typing.Callable[[str], FunctionalPyramidRepositoryRuntime],
    registered_roots: RegisteredRepositoryRoots,
    policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
) -> _typing.Iterator[FunctionalPyramidService | None]:
    """Open existing installation state; never create or migrate it."""
    root = _pathlib.Path(data_dir)
    path = functional_pyramid_installation_path(root)
    if not path.is_file():
        yield None
        return

    with store_use_ownership(root):
        from span.shell.sqlite_store.schema import FORMAT_IDENTITY, SCHEMA_VERSION
        from span.shell.store_transition import _read_store_identity_ro

        for repository_id in registered_roots.repository_ids():
            repository = root / f"{repository_id}.db"
            if repository.is_file() and _read_store_identity_ro(repository) != (
                SCHEMA_VERSION,
                FORMAT_IDENTITY,
            ):
                raise ValueError(
                    "registered repository requires a coordinated offline transition"
                )
        state = FunctionalPyramidInstallationStore(
            path,
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        try:
            yield compose_functional_pyramid_service(
                state=state,
                policy=policy,
                repository_runtime=repository_runtime,
                registered_roots=registered_roots,
                repository_paths=lambda repository_ids: tuple(
                    (repository_id, str(root / f"{repository_id}.db"))
                    for repository_id in repository_ids
                ),
                pending_participation=lambda: pending_participation(
                    root, state.receipt, state.pyramid_members
                ),
            )
        finally:
            state.close()


def compose_functional_pyramid_service(
    *,
    state: FunctionalPyramidStatePort,
    repository_runtime: _typing.Callable[[str], FunctionalPyramidRepositoryRuntime],
    registered_roots: RegisteredRepositoryRoots,
    repository_paths: _typing.Callable[[tuple[str, ...]], tuple[tuple[str, str], ...]],
    clock: _typing.Callable[[], _datetime.datetime] | None = None,
    new_context_id: _typing.Callable[[], str] | None = None,
    policy: m.ServiceBoundsPolicy = DEFAULT_SERVICE_BOUNDS_POLICY,
    pending_participation: (
        _typing.Callable[[], tuple[bool, m.FunctionalPyramidReceiptSelector | None]]
        | None
    ) = None,
) -> FunctionalPyramidService:
    """Compose the one installation-wide Functional Pyramid service."""

    def open_member(repository_id: str) -> FunctionalPyramidRepositoryRuntime:
        try:
            return repository_runtime(repository_id)
        except SchemaVersionError:
            raise
        except (UnknownRepository,) + LifecycleStore.operational_errors as exc:
            if repository_id not in registered_roots.repository_ids():
                raise
            raise FunctionalPyramidRepositoryUnavailable(repository_id) from exc

    declarations = FilesystemFunctionalPyramidDeclarations(
        registered_roots.root, registered_roots=registered_roots
    )
    return FunctionalPyramidService(
        declarations=declarations,
        declaration_pass=declarations.declaration_pass,
        authority=_InstallationAuthorityResolver(open_member),
        state=state,
        policy=policy,
        registered_roots=registered_roots,
        repository_paths=repository_paths,
        repository_runtime=open_member,
        clock=clock,
        new_context_id=new_context_id,
        pending_participation=pending_participation,
    )
