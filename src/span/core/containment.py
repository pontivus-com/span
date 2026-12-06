"""One containment resolver shared by resolution, status, and change mapping.

Implements FD-5, FD-7, and FD-17 membership. A parent link orders traversal
only; it never creates membership and can never remove it (FD-7). Boundaries
may overlap; a member may belong to any number of declared surfaces.
"""

from __future__ import annotations

import pathlib as _pathlib
import typing as _typing

from span.core.model.primitives import EvidenceScope, evidence_scope_allows
from span.core.model.surfaces import (
    Surface,
    SurfaceBoundary,
    SurfaceKey,
    SurfaceKind,
)


def _kind_width(kind: SurfaceKind) -> int:
    """Granularity rank: smallest region first."""
    if kind is SurfaceKind.SYMBOL:
        return 0
    if kind is SurfaceKind.FILE:
        return 1
    if kind is SurfaceKind.SERVICE:
        return 2
    return 3


def path_surface(repository_id: str, locator: str) -> SurfaceKey:
    """The path surface identity of one file (FD-1)."""
    return SurfaceKey(
        repository_id=repository_id,
        kind=SurfaceKind.FILE,
        locator=locator,
    )


def symbol_surface(repository_id: str, locator: str) -> SurfaceKey:
    """The symbol surface identity of one canonical locator (FD-1)."""
    return SurfaceKey(
        repository_id=repository_id,
        kind=SurfaceKind.SYMBOL,
        locator=locator,
    )


def surface_file_locator(locator: str) -> str | None:
    """The containing repository-relative file of a structural locator.

    A symbol identity is prefixed by its containing file; the structural
    provider's own rule is ``locator.split(":")[0]``. A locator with no file
    delimiter, or whose prefix is empty, cannot be resolved from the identity
    alone, so the caller must exclude it rather than guess.
    """
    if ":" not in locator:
        return None
    prefix = locator.split(":", 1)[0]
    return prefix or None


def boundary_contains_path(boundary: SurfaceBoundary, locator: str) -> bool:
    """True when a file locator is inside the declared path boundary."""
    for prefix in boundary.paths:
        stem = prefix.rstrip("/")
        if locator == stem or locator.startswith(stem + "/"):
            return True
    return False


def surface_contains(surface: Surface, member: SurfaceKey) -> bool:
    """True when ``member`` is contained by ``surface`` (FD-5, FD-7).

    Membership is by boundary only. Declared surfaces contain path and symbol
    surfaces; a surface always contains itself.
    """
    if surface.key.repository_id != member.repository_id:
        return False
    if member == surface.key:
        return True
    if member.kind is SurfaceKind.SYMBOL:
        return member.locator in surface.boundary.symbols
    if member.kind is SurfaceKind.FILE:
        return boundary_contains_path(surface.boundary, member.locator)
    return False


def scope_intersects(left: EvidenceScope, right: EvidenceScope) -> bool:
    """Whether two scopes in the same repository intersect, including exact refs."""
    if not (left.paths or left.evidence_refs) or "." in left.paths:
        return True
    if not (right.paths or right.evidence_refs) or "." in right.paths:
        return True
    return any(
        evidence_scope_allows(locator, right)
        for locator in (*left.paths, *(ref.locator for ref in left.evidence_refs))
    ) or any(
        evidence_scope_allows(locator, left)
        for locator in (*right.paths, *(ref.locator for ref in right.evidence_refs))
    )


def scope_surfaces(repository_id: str, scope: EvidenceScope) -> tuple[SurfaceKey, ...]:
    """Project complete semantic scope into canonical path identities (FD-5/30)."""
    locators = [(repository_id, path) for path in scope.paths]
    locators.extend((ref.repository_id, ref.locator) for ref in scope.evidence_refs)
    return order_surfaces(
        (
            symbol_surface(repository, locator)
            if surface_file_locator(locator) is not None
            else path_surface(repository, locator)
        )
        for repository, locator in locators
    )


def surface_sort_key(key: SurfaceKey) -> tuple[int, str, str, str]:
    """Narrowest to widest, then by kind and identity (FD-21)."""
    return (_kind_width(key.kind), key.kind.value, key.locator, key.repository_id)


def order_surfaces(
    keys: _typing.Iterable[SurfaceKey],
) -> tuple[SurfaceKey, ...]:
    """Deterministic, deduplicated surface order."""
    return tuple(sorted(set(keys), key=surface_sort_key))


def containing_surfaces(
    surfaces: _typing.Iterable[Surface], member: SurfaceKey
) -> tuple[SurfaceKey, ...]:
    """Every surface a path or symbol belongs to, narrowest first.

    The member's own path or symbol surface is included, along with every
    declared surface whose boundary contains it. Parent links are not read:
    an explicit parent orders surfaces but never adds or removes membership.
    """
    keys = [member]
    keys.extend(
        surface.key
        for surface in surfaces
        if surface.key != member and surface_contains(surface, member)
    )
    return order_surfaces(keys)


def registered_path_owner(
    roots: _typing.Mapping[str, str], target: str
) -> tuple[str, str]:
    """Select the deepest registered root, rejecting ambiguous equal roots."""
    path = _pathlib.PurePath(target)
    candidates: list[tuple[int, str, str]] = []
    for repository_id, root in roots.items():
        base = _pathlib.PurePath(root)
        if path.is_relative_to(base):
            candidates.append(
                (len(base.parts), repository_id, path.relative_to(base).as_posix())
            )
    if not candidates:
        raise ValueError("path is outside registered repositories")
    depth = max(item[0] for item in candidates)
    owners = [item for item in candidates if item[0] == depth]
    if len(owners) != 1:
        raise ValueError("path has ambiguous registered repository ownership")
    _, repository_id, relative = owners[0]
    return repository_id, relative
