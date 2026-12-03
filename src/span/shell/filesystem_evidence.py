"""Filesystem evidence source (production EvidenceSource, plan §5.3).

Serves repository files as evidence over the shared evidence mechanics.
This module owns only the filesystem seams: the walked text inventory, file
existence and exact byte reads. Retrieval
mechanics only; filename, path, or search-anchor matching never establishes
semantic authority (plan §5.3/§6.2).

Skipped unconditionally: `.git/`, `graft/` index output, and files probing
binary (null byte in the first block). Text decodes as UTF-8 with replacement;
fingerprints cover raw bytes so preflight comparison stays exact.
"""

from __future__ import annotations

import errno as _errno
import os as _os
import pathlib as _pathlib
import posixpath as _posixpath
import typing as _typing

from span.core import containment
from span.ports.evidence import RegisteredRepositoryRoots
from span.shell.evidence_source import EvidenceSourceBase

__all__ = ["FilesystemEvidenceSource", "is_probably_text"]

_SKIP_DIRS = frozenset({".git", "graft", "__pycache__", "node_modules"})
_PROBE_BYTES = 8192


def is_probably_text(path: _pathlib.Path) -> bool:
    """Null-byte probe: binary files are not evidence text."""
    try:
        with open(path, "rb") as handle:
            return b"\x00" not in handle.read(_PROBE_BYTES)
    except OSError:
        return False


def _canonical_path(path: _pathlib.Path) -> _pathlib.Path:
    """Resolve an existing path or a normalized path with a missing suffix."""
    try:
        try:
            return path.resolve(strict=True)
        except FileNotFoundError:
            return path.resolve()
    except RuntimeError as exc:
        # pathlib before Python 3.13 reports symlink cycles as RuntimeError.
        raise OSError(_errno.ELOOP, "registered path cannot be resolved") from exc


class FilesystemRegisteredRoots:
    """Resolve filesystem facts against the installation's existing registry."""

    def __init__(
        self,
        repository_root: _typing.Callable[[str], str],
        registered_repository_ids: _typing.Callable[[], tuple[str, ...]],
    ) -> None:
        self._repository_root = repository_root
        self._registered_repository_ids = registered_repository_ids

    def repository_ids(self) -> tuple[str, ...]:
        return self._registered_repository_ids()

    def _locator(self, repository_id: str) -> _pathlib.Path:
        try:
            locator = self._repository_root(repository_id)
            if not locator:
                raise ValueError("empty registered root coordinate")
            return _pathlib.Path(locator)
        except (KeyError, ValueError) as exc:
            raise OSError("registered root coordinate is unavailable") from exc

    def root(self, repository_id: str) -> str:
        return str(_canonical_path(self._locator(repository_id)))

    def _related_roots(
        self,
        required: dict[str, str],
        extents: tuple[_pathlib.Path, ...],
        *,
        subtrees: bool,
    ) -> dict[str, str]:
        def relevant(root: _pathlib.Path) -> bool:
            return any(
                extent.is_relative_to(root)
                or (subtrees and root.is_relative_to(extent))
                for extent in extents
            )

        roots = dict(required)
        for identity in sorted(set(self.repository_ids()) - required.keys()):
            locator = self._locator(identity)
            try:
                root = _canonical_path(locator)
            except OSError as exc:
                # A proved cycle cannot alias another root. Its independently
                # resolved parent still identifies the potentially affected branch.
                if exc.errno != _errno.ELOOP or relevant(
                    _canonical_path(locator.parent) / locator.name
                ):
                    raise
                continue
            if relevant(root):
                roots[identity] = str(root)
        return roots

    def coordinates(
        self, required: frozenset[str], *, subtrees: bool = True
    ) -> dict[str, str]:
        if not required:
            return {}
        roots = {identity: self.root(identity) for identity in sorted(required)}
        return self._related_roots(
            roots,
            tuple(_pathlib.Path(root) for root in roots.values()),
            subtrees=subtrees,
        )

    def resolve(self, repository_id: str, path: str) -> tuple[str, str]:
        if repository_id not in self.repository_ids():
            raise ValueError("unknown registered repository")
        relative = _pathlib.PurePosixPath(path)
        if not path or relative.is_absolute() or ".." in relative.parts:
            raise ValueError("path must be relative to its requested repository")
        origin = _pathlib.Path(self.root(repository_id))
        addressed = origin / relative
        selected = _canonical_path(addressed)
        if not selected.is_relative_to(origin):
            raise ValueError("path is outside its requested repository")
        roots = self._related_roots(
            {repository_id: str(origin)}, (addressed, selected), subtrees=False
        )
        lexical_owner, _ = containment.registered_path_owner(roots, str(addressed))
        owner, locator = containment.registered_path_owner(roots, str(selected))
        if lexical_owner != owner:
            raise ValueError("path alias crosses registered repository ownership")
        return owner, locator


class FilesystemEvidenceSource(EvidenceSourceBase):
    """EvidenceSource over a repository working tree."""

    def __init__(
        self,
        repository_id: str,
        root: str | _pathlib.Path,
        *,
        registered_roots: RegisteredRepositoryRoots | None = None,
    ) -> None:
        super().__init__(repository_id)
        self._root = _pathlib.Path(root)
        self._registered_roots = registered_roots or FilesystemRegisteredRoots(
            lambda _owner: str(self._root), lambda: (repository_id,)
        )

    def _owns(self, locator: str) -> bool:
        try:
            owner, _ = self._registered_roots.resolve(self._repository_id, locator)
        except ValueError:
            return False
        return owner == self._repository_id

    def _paths(self) -> list[str]:
        found: list[str] = []
        # Prune skipped trees before descending: identical output set to the
        # unpruned walk (same is_file/membership/text filters below), without
        # entering .git/graft/caches.
        if not self._owns("."):
            return found
        for current, dirnames, filenames in _os.walk(self._root):
            directory = _pathlib.Path(current)
            dirnames[:] = sorted(
                name
                for name in dirnames
                if name not in _SKIP_DIRS
                and not (directory / name).is_symlink()
                and self._owns((directory / name).relative_to(self._root).as_posix())
            )
            for name in sorted(filenames):
                if name in _SKIP_DIRS:
                    continue
                path = _pathlib.Path(current) / name
                if not path.is_file():
                    continue
                try:
                    relative = path.relative_to(self._root)
                except ValueError:
                    continue
                if path.is_symlink() and not self._owns(relative.as_posix()):
                    continue
                if not is_probably_text(path):
                    continue
                found.append(relative.as_posix())
        return sorted(found)

    def _exists(self, locator: str) -> bool:
        return (self._root / locator).is_file() and self._owns(locator)

    def _is_servable(self, locator: str) -> bool:
        """Membership rule for one locator, matching the walked inventory."""
        if not locator or locator.startswith("/"):
            return False
        if _posixpath.normpath(locator) != locator:
            return False
        candidate = self._root / locator
        try:
            relative = candidate.relative_to(self._root)
        except ValueError:
            return False
        parts = relative.parts
        if not parts or any(part in _SKIP_DIRS or part == ".." for part in parts):
            return False
        # os.walk does not descend directory symlinks, so their children are
        # not inventory members even though the file itself is readable.
        prefix = self._root
        for part in parts[:-1]:
            prefix = prefix / part
            if prefix.is_symlink():
                return False
        if not candidate.is_file() or not self._owns(locator):
            return False
        return is_probably_text(candidate)

    def _read_bytes(self, locator: str) -> bytes:
        candidate = self._root / locator
        try:
            resolved = candidate.resolve()
        except OSError as exc:
            raise ValueError(f"unknown evidence locator: {locator}") from exc
        if self._root.resolve() not in resolved.parents or not self._owns(locator):
            raise ValueError(f"evidence escapes repository: {locator}")
        try:
            return resolved.read_bytes()
        except OSError as exc:
            raise ValueError(f"unknown evidence locator: {locator}") from exc
