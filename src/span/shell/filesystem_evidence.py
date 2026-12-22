"""Filesystem evidence source (production EvidenceSource, plan §5.3).

Serves repository files as evidence over the shared evidence mechanics.
This module owns only the filesystem seams: the walked text inventory, file
existence and exact byte reads. Retrieval
mechanics only; filename, path, or search-anchor matching never establishes
semantic authority (plan §5.3/§6.2).

The text inventory skips `.git/`, `graft/` index output, and files probing
binary (null byte in the first block). Text decodes as UTF-8 with replacement;
fingerprints cover raw bytes so preflight comparison stays exact.
"""

from __future__ import annotations

import contextlib as _contextlib
import errno as _errno
import os as _os
import pathlib as _pathlib
import posixpath as _posixpath
import typing as _typing

from span.core import containment
from span.core import model as m
from span.ports.evidence import RegisteredRepositoryRoots
from span.shell.evidence_source import EvidenceSourceBase

__all__ = ["FilesystemEvidenceSource", "is_probably_text"]

_SKIP_DIRS = frozenset({".git", "graft", "__pycache__", "node_modules"})
_PROBE_BYTES = 8192


def _text_prefix(handle: _typing.BinaryIO) -> bytes | None:
    prefix = handle.read(_PROBE_BYTES)
    return None if b"\x00" in prefix else prefix


def is_probably_text(path: _pathlib.Path) -> bool:
    """Null-byte probe: binary files are not evidence text."""
    try:
        with open(path, "rb") as handle:
            return _text_prefix(handle) is not None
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


def _within(path: _pathlib.PurePath, root: _pathlib.PurePath) -> bool:
    """Compare only the ancestor at root depth, using native path equality."""
    depth = len(path.parts) - len(root.parts)
    if depth == 0:
        return path == root
    parents = path.parents
    return 0 < depth <= len(parents) and parents[depth - 1] == root


class FilesystemRegisteredRoots:
    """Resolve filesystem facts against the installation's existing registry."""

    def __init__(
        self,
        repository_root: _typing.Callable[[str], str],
        registered_repository_ids: _typing.Callable[[], tuple[str, ...]],
    ) -> None:
        self._repository_root = repository_root
        self._registered_repository_ids = registered_repository_ids
        self._pass_roots: dict[str, _pathlib.Path] | None = None

    @_contextlib.contextmanager
    def declaration_pass(self) -> _typing.Iterator[None]:
        """Share coordinates for one batch and reject a changed registry."""
        previous = self._pass_roots
        observed: dict[str, _pathlib.Path] = {}
        identities = self.repository_ids()
        self._pass_roots = observed
        try:
            yield
            if identities != self.repository_ids() or any(
                _canonical_path(self._locator(key)) != path
                for key, path in observed.items()
            ):
                raise OSError("registered roots changed during declaration reads")
        finally:
            self._pass_roots = previous

    def _root_path(self, repository_id: str) -> _pathlib.Path:
        observed = self._pass_roots
        if observed is None:
            return _canonical_path(self._locator(repository_id))
        if repository_id not in observed:
            observed[repository_id] = _canonical_path(self._locator(repository_id))
        return observed[repository_id]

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
        return str(self._root_path(repository_id))

    def _related_roots(
        self,
        required: dict[str, str],
        extents: tuple[_pathlib.Path, ...],
        *,
        subtrees: bool,
    ) -> dict[str, str]:
        def relevant(root: _pathlib.Path) -> bool:
            return any(
                _within(extent, root) or (subtrees and _within(root, extent))
                for extent in extents
            )

        roots = dict(required)
        for identity in sorted(set(self.repository_ids()) - required.keys()):
            try:
                root = self._root_path(identity)
            except OSError as exc:
                locator = self._locator(identity)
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
        origin = self._root_path(repository_id)
        addressed = origin / relative
        selected = _canonical_path(addressed)
        if not _within(selected, origin):
            raise ValueError("path is outside its requested repository")
        extents = (selected,) if addressed == selected else (addressed, selected)
        roots = self._related_roots(
            {repository_id: str(origin)}, extents, subtrees=False
        )
        owner, locator = containment.registered_path_owner(roots, str(selected))
        if addressed == selected:
            return owner, locator
        lexical_owner, _ = containment.registered_path_owner(roots, str(addressed))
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

    def _owned_locator(self, locator: str) -> str | None:
        try:
            owner, selected = self._registered_roots.resolve(
                self._repository_id, locator
            )
        except ValueError:
            return None
        return selected if owner == self._repository_id else None

    def _owns(self, locator: str) -> bool:
        return self._owned_locator(locator) is not None

    def _paths(self) -> list[str]:
        return self._walk(self._root) if self._owns(".") else []

    def _descendants(self, directory: str) -> list[str]:
        start = self._root / directory
        if (
            not self._inventory_path(directory)
            or start.is_symlink()
            or not start.is_dir()
            or not self._owns(directory)
        ):
            return []
        return self._walk(start)

    def _walk(self, start: _pathlib.Path) -> list[str]:
        found: list[str] = []
        # Prune skipped trees before descending: identical output set to the
        # unpruned walk (same is_file/membership/text filters below), without
        # entering .git/graft/caches.
        for current, dirnames, filenames in _os.walk(start):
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

    def _inventory_path(self, locator: str) -> bool:
        """Match the lexical exclusions of the walked inventory."""
        if (
            not locator
            or _os.path.splitdrive(locator)[0]
            or locator.startswith(("/", _os.sep))
        ):
            return False
        if _posixpath.normpath(locator) != locator:
            return False
        candidate = self._root / locator
        if not _within(candidate, self._root):
            return False
        parts = candidate.parts[len(self._root.parts) :]
        if not parts or any(part in _SKIP_DIRS or part == ".." for part in parts):
            return False
        # os.walk does not descend directory symlinks, so their children are
        # not inventory members even though the file itself is readable.
        prefix = self._root
        for part in parts[:-1]:
            prefix = prefix / part
            if prefix.is_symlink():
                return False
        return True

    def _is_available(self, locator: str) -> bool:
        if not self._inventory_path(locator) or not self._exists(locator):
            return False
        try:
            with open(self._root / locator, "rb"):
                return True
        except OSError:
            return False

    def _is_servable(self, locator: str) -> bool:
        return (
            self._inventory_path(locator)
            and self._exists(locator)
            and is_probably_text(self._root / locator)
        )

    def _exact_bytes(self, locator: str) -> bytes | m.EvidenceSourceFailureKind:
        """Resolve ownership once and probe and read the same file handle."""
        candidate = self._root / locator
        if not candidate.is_file():
            return m.EvidenceSourceFailureKind.MISSING
        selected = self._owned_locator(locator)
        if selected is None:
            return m.EvidenceSourceFailureKind.MISSING
        if not self._inventory_path(locator):
            return m.EvidenceSourceFailureKind.UNREADABLE
        # The registry already resolved both lexical and physical ownership.
        # Bind that canonical locator to this source's actual repository.
        root = _pathlib.Path(self._registered_roots.root(self._repository_id))
        if self._root != root and self._root.resolve() != root:
            raise ValueError(f"evidence root differs from registration: {locator}")
        resolved = root / selected
        if resolved == root or not _within(resolved, root) or ".." in resolved.parts:
            raise ValueError(f"evidence escapes repository: {locator}")
        try:
            with resolved.open("rb") as handle:
                prefix = _text_prefix(handle)
                if prefix is None:
                    return m.EvidenceSourceFailureKind.UNREADABLE
                try:
                    return prefix + handle.read()
                except OSError as exc:
                    raise ValueError(f"unknown evidence locator: {locator}") from exc
        except OSError:
            return m.EvidenceSourceFailureKind.UNREADABLE

    def _read_bytes(self, locator: str) -> bytes:
        data = self._exact_bytes(locator)
        if isinstance(data, m.EvidenceSourceFailureKind):
            raise ValueError(f"unknown evidence locator: {locator}")
        return data
