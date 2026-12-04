"""Installation-scoped request addressing (FD-1/62).

Resolve typed path selections before repository services consume them.
Identity-bound selectors are not translated.
"""

from __future__ import annotations

import dataclasses as _dataclasses
import typing as _typing

from span.core import containment, model as m
from span.core.identity import payload_digest
from span.core.recording import RecordingValidationError
from span.core.schema import record_wire as _rw
from span.ports.evidence import RegisteredRepositoryRoots
from span.ports.functional_pyramid import FunctionalPyramidRepositoryRuntime
from span.service.contexts import canonical_source_requests

_Action = _typing.TypeVar(
    "_Action",
    _rw.AddConclusionWire,
    _rw.ConfirmConclusionWire,
    _rw.CorrectConclusionWire,
    _rw.ReplaceActionWire,
    _rw.WithdrawActionWire,
)


def admission_request_binding(request: m.AskRequest) -> m.RequestBinding:
    """Bind the decoded origin-relative selection before root translation."""
    assert request.repository_id is not None
    assert request.request_id is not None
    assert request.evidence is not None
    canonical = _dataclasses.replace(
        request, evidence=canonical_source_requests(request.evidence)
    )
    return m.RequestBinding(
        request.repository_id,
        m.RequestId(request.request_id),
        payload_digest(canonical),
    )


def recording_request_binding(request: _rw.RecordRequestWire) -> m.RequestBinding:
    """Use the existing ordered recording digest at the original origin."""
    return m.RequestBinding(
        request.bound_repository_id,
        m.RequestId(request.request_id),
        _rw.wire_content_digest(request),
    )


def resolve_surface_reference(
    reference: str,
    member: m.SurfaceKey,
    origin_surfaces: tuple[m.Surface, ...],
    owner_surfaces: tuple[m.Surface, ...],
    path_exists: bool,
) -> m.SurfaceKey | m.AmbiguousSurface:
    """Combine exact declared names and path membership without guessing."""
    declared = {
        item.key
        for surfaces, name in (
            (origin_surfaces, reference),
            (owner_surfaces, member.locator),
        )
        for item in surfaces
        if item.key.kind.is_declared and item.key.locator == name
    }
    path_matches = containment.containing_surfaces(owner_surfaces, member)
    candidates = containment.order_surfaces(
        (*declared, *path_matches) if not declared or path_exists else declared
    )
    if len(candidates) == 1:
        return candidates[0]
    return m.AmbiguousSurface(
        reference=reference,
        candidates=candidates,
        missing_decision="choose the exact repository, kind, and surface locator",
    )


class AddressingService:
    def __init__(
        self,
        roots: RegisteredRepositoryRoots,
        runtime: (
            _typing.Callable[[str], FunctionalPyramidRepositoryRuntime] | None
        ) = None,
    ) -> None:
        self._roots = roots
        self._runtime = runtime

    def resolve_reference(
        self, repository_id: str, reference: str
    ) -> m.SurfaceKey | m.AmbiguousSurface:
        assert self._runtime is not None
        owner, locator = self._locator(repository_id, reference)
        origin_runtime = self._runtime(repository_id)
        owner_runtime = self._runtime(owner)
        origin_surfaces = tuple(origin_runtime.store.list_surfaces(repository_id))
        owner_surfaces = (
            origin_surfaces
            if owner == repository_id
            else tuple(owner_runtime.store.list_surfaces(owner))
        )
        member = containment.path_surface(owner, locator)
        return resolve_surface_reference(
            reference,
            member,
            origin_surfaces,
            owner_surfaces,
            owner_runtime.evidence.is_servable(owner, locator),
        )

    def _locator(
        self, repository_id: str, locator: str, *, symbol: bool = True
    ) -> tuple[str, str]:
        path, separator, suffix = (
            locator.partition(":") if symbol else (locator, "", "")
        )
        try:
            owner, relative = self._roots.resolve(repository_id, path)
        except ValueError as exc:
            raise RecordingValidationError(
                "path ownership cannot be resolved",
                public_identity=locator,
                public_cause="select a path inside exactly one registered owner",
            ) from exc
        return owner, relative + separator + suffix

    def _surface(
        self, repository_id: str, surface: m.SurfaceReference
    ) -> tuple[str, m.SurfaceReference]:
        if surface.kind.is_declared:
            return repository_id, surface
        owner, locator = self._locator(
            repository_id, surface.locator, symbol=surface.kind is m.SurfaceKind.SYMBOL
        )
        return owner, _dataclasses.replace(surface, locator=locator)

    def obtain(self, request: m.AskRequest) -> m.AskRequest:
        """Canonicalize path-addressed obtain and admission before dispatch."""
        if request.reference is not None and self._runtime is not None:
            assert request.repository_id is not None
            match = self.resolve_reference(request.repository_id, request.reference)
            if isinstance(match, m.AmbiguousSurface):
                return request
            selected = _dataclasses.replace(
                request,
                repository_id=match.repository_id,
                reference=None,
                surface=m.SurfaceReference(match.kind, match.locator),
            )
        else:
            selected = self._selection(request)
        if request.evidence is None:
            return selected
        assert request.repository_id is not None
        assert selected.repository_id is not None
        evidence: list[m.EvidenceRequest] = []
        for item in request.evidence:
            owner, locator = self._locator(
                request.repository_id, item.locator, symbol=False
            )
            if owner != selected.repository_id:
                raise RecordingValidationError(
                    "admission crosses registered repository owners",
                    public_identity=item.locator,
                    public_cause=(
                        f"evidence belongs to {owner}; selected repository owner "
                        f"is {selected.repository_id}"
                    ),
                )
            evidence.append(_dataclasses.replace(item, locator=locator))
        return _dataclasses.replace(selected, evidence=tuple(evidence))

    def _selection(self, request: m.AskRequest) -> m.AskRequest:
        if request.continuation is not None:
            return request
        selector = request.selector
        if isinstance(selector, m.RecordedQuestionSelector):
            owner, surface = self._surface(selector.repository_id, selector.surface)
            return _dataclasses.replace(
                request,
                selector=_dataclasses.replace(
                    selector, repository_id=owner, surface=surface
                ),
            )
        if request.repository_id is None:
            return request
        if request.surface is not None:
            owner, surface = self._surface(request.repository_id, request.surface)
            return _dataclasses.replace(request, repository_id=owner, surface=surface)
        if request.reference is not None:
            owner, locator = self._locator(request.repository_id, request.reference)
            return _dataclasses.replace(request, repository_id=owner, reference=locator)
        return request

    def record(self, request: _rw.RecordRequestWire) -> _rw.RecordRequestWire:
        """Resolve all local paths once; never reinterpret semantic identities."""
        if request.kind is m.RecordKind.FUNCTIONAL_PYRAMID:
            return request
        declared = request.bound_repository_id
        resolved: str | None = (
            declared
            if request.context is not None or request.understanding_id is not None
            else None
        )

        def take(owner: str, locator: str) -> str:
            nonlocal resolved
            if resolved is None:
                resolved = owner
            elif owner != resolved:
                raise RecordingValidationError(
                    "record crosses registered repository owners",
                    public_identity=locator,
                    public_cause=(
                        f"path belongs to {owner}; selected repository owner is "
                        f"{resolved}"
                    ),
                )
            return locator

        def path(locator: str, *, symbol: bool = True) -> str:
            return take(*self._locator(declared, locator, symbol=symbol))

        def surface_locator(kind: m.SurfaceKind, locator: str) -> str:
            if kind.is_declared:
                return take(declared, locator)
            return path(locator, symbol=kind is m.SurfaceKind.SYMBOL)

        def support(value: _rw.SupportWire) -> _rw.SupportWire:
            if isinstance(value, _rw.SourceSupportWire):
                return _dataclasses.replace(
                    value, locator=path(value.locator, symbol=False)
                )
            if isinstance(value, _rw.DiscoveryBoundarySupportWire):
                return _dataclasses.replace(
                    value,
                    scope=_dataclasses.replace(
                        value.scope, paths=tuple(path(p) for p in value.scope.paths)
                    ),
                )
            return value

        def action(value: _Action) -> _Action:
            value = _dataclasses.replace(
                value,
                locator=None if value.locator is None else path(value.locator),
                support=tuple(support(item) for item in value.support),
            )
            if isinstance(
                value,
                (
                    _rw.AddConclusionWire,
                    _rw.CorrectConclusionWire,
                    _rw.ReplaceActionWire,
                ),
            ):
                scoped = _typing.cast(
                    _rw.AddConclusionWire
                    | _rw.CorrectConclusionWire
                    | _rw.ReplaceActionWire,
                    value,
                )
                return _typing.cast(
                    _Action,
                    _dataclasses.replace(
                        scoped, scope_paths=tuple(path(p) for p in scoped.scope_paths)
                    ),
                )
            return value

        surface = request.surface
        if surface is not None:
            locator = surface_locator(surface.kind, surface.locator)
            boundary = surface.boundary
            if boundary is not None:
                boundary = _dataclasses.replace(
                    boundary,
                    paths=tuple(path(p, symbol=False) for p in boundary.paths),
                    symbols=tuple(path(p) for p in boundary.symbols),
                )
            parent = surface.parent
            if parent is not None:
                parent = _dataclasses.replace(
                    parent, locator=surface_locator(parent.kind, parent.locator)
                )
            surface = _dataclasses.replace(
                surface, locator=locator, boundary=boundary, parent=parent
            )
        locator_field = None if request.locator is None else path(request.locator)
        paths = tuple(path(p) for p in request.scope_paths)
        dependencies = tuple(support(item) for item in request.support)
        actions = request.actions
        if actions is not None:
            actions = _dataclasses.replace(
                actions,
                add=tuple(action(item) for item in actions.add),
                confirm=tuple(action(item) for item in actions.confirm),
                correct=tuple(action(item) for item in actions.correct),
                replace=tuple(action(item) for item in actions.replace),
                withdraw=tuple(action(item) for item in actions.withdraw),
            )
        run = request.run
        if run is not None:
            run = _dataclasses.replace(
                run,
                scope_paths=tuple(path(p) for p in run.scope_paths),
                evidence=tuple(
                    _dataclasses.replace(item, locator=path(item.locator, symbol=False))
                    for item in run.evidence
                ),
            )
        return _dataclasses.replace(
            request,
            repository_id=None if request.context is not None else resolved or declared,
            surface=surface,
            locator=locator_field,
            scope_paths=paths,
            support=dependencies,
            actions=actions,
            run=run,
        )

    def changes(self, request: m.ReconsiderRequest) -> tuple[m.ReconsiderRequest, ...]:
        """Partition path roots before the single shared traversal."""
        if request.challenge is not None:
            raise ValueError("challenge is identity-addressed")
        paths: dict[str, list[str]] = {}
        surfaces: dict[str, list[m.SurfaceKey]] = {}
        for path in request.changed_paths:
            owner, locator = self._locator(
                request.bound_repository_id, path, symbol=False
            )
            paths.setdefault(owner, []).append(locator)
        for surface in request.changed_surfaces:
            owner, reference = self._surface(
                surface.repository_id, m.SurfaceReference(surface.kind, surface.locator)
            )
            surfaces.setdefault(owner, []).append(
                m.SurfaceKey(owner, reference.kind, reference.locator)
            )
        return tuple(
            m.ReconsiderRequest(
                repository_id=owner,
                changed_paths=tuple(dict.fromkeys(paths.get(owner, []))),
                changed_surfaces=tuple(dict.fromkeys(surfaces.get(owner, []))),
            )
            for owner in sorted(set(paths) | set(surfaces))
        )
