"""One evidence-source implementation over a storage seam (plan §2.6, S9/D4).

Exact observation and membership mechanics are shared across storage
backends. No semantic authority is assigned here.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import hashlib as _hashlib

from span.core import model as m

__all__ = ["EvidenceSourceBase"]


_DOCUMENT_SUFFIXES = (".md", ".rst", ".txt")


def _evidence_kind_for_path(path: str) -> m.EvidenceSourceKind:
    """Deterministic evidence-kind metadata, never authority."""
    if path.endswith(_DOCUMENT_SUFFIXES):
        return m.EvidenceSourceKind.DOCUMENTATION
    return m.EvidenceSourceKind.SOURCE_CODE


class EvidenceSourceBase(ABC):
    """Shared EvidenceSource mechanics over a concrete storage backend."""

    def __init__(self, repository_id: str) -> None:
        self._repository_id = repository_id

    # -- storage seams ---------------------------------------------------

    @abstractmethod
    def _paths(self) -> list[str]:
        """Every locator the backend can serve, in deterministic order."""

    @abstractmethod
    def _exists(self, locator: str) -> bool:
        """Whether one locator names a servable file."""

    @abstractmethod
    def _read_bytes(self, locator: str) -> bytes:
        """Raw bytes for one locator; unknown or escaping locators raise."""

    @abstractmethod
    def _is_available(self, locator: str) -> bool:
        """Whether the backend can open this file without testing its content."""

    @abstractmethod
    def _is_servable(self, locator: str) -> bool:
        """Whether one locator names existing text the backend serves."""

    def _exact_bytes(self, locator: str) -> bytes | m.EvidenceSourceFailureKind:
        """Check membership and read within one backend operation."""
        if not self._exists(locator):
            return m.EvidenceSourceFailureKind.MISSING
        if not self._is_servable(locator):
            return m.EvidenceSourceFailureKind.UNREADABLE
        return self._read_bytes(locator)

    # -- shared mechanics -------------------------------------------------

    def _check_repository(self, repository_id: str) -> None:
        if repository_id != self._repository_id:
            raise ValueError(f"unknown repository: {repository_id}")

    def _ref_for(self, path: str, fingerprint: str) -> m.EvidenceRef:
        return m.EvidenceRef(
            evidence_id=m.EvidenceId(f"ev-{path}"),
            repository_id=self._repository_id,
            source_kind=_evidence_kind_for_path(path),
            locator=path,
            revision_or_fingerprint=fingerprint,
        )

    def _descendants(self, directory: str) -> list[str]:
        """Return inventory members under a single directory."""
        prefix = directory + "/"
        return [path for path in self._paths() if path.startswith(prefix)]

    def _expand_paths(self, paths: tuple[str, ...]) -> set[str]:
        """Resolve each disjoint scope once, without widening exact references."""
        expanded: set[str] = set()
        prefix = ""
        for path in sorted(set(paths), key=lambda item: item.split("/")):
            if prefix and path.startswith(prefix):
                continue
            if self._is_servable(path):
                expanded.add(path)
            else:
                directory = path.rstrip("/")
                expanded.update(self._descendants(directory))
                prefix = directory + "/"
        return expanded

    # -- port operations --------------------------------------------------

    def is_available(self, repository_id: str, locator: str) -> bool:
        self._check_repository(repository_id)
        return self._is_available(locator)

    def is_servable(self, repository_id: str, locator: str) -> bool:
        """Check the backend's text membership rule for one locator."""
        self._check_repository(repository_id)
        return self._is_servable(locator)

    def fingerprints(
        self, repository_id: str, locators: tuple[str, ...]
    ) -> dict[str, str]:
        """Fingerprint exact servable locators without enumerating inventory."""
        self._check_repository(repository_id)
        return {
            locator: _hashlib.sha256(data).hexdigest()
            for locator in dict.fromkeys(locators)
            if isinstance(data := self._exact_bytes(locator), bytes)
        }

    def list_inventory_entries(
        self,
        repository_id: str,
        scope: m.EvidenceScope,
        fingerprint_locators: tuple[str, ...] = (),
    ) -> tuple[tuple[tuple[str, str], ...], dict[str, str]]:
        self._check_repository(repository_id)
        if scope.paths or scope.evidence_refs:
            paths = sorted(
                self._expand_paths(tuple(scope.paths))
                | {
                    ref.locator
                    for ref in scope.evidence_refs
                    if self._is_servable(ref.locator)
                }
            )
        else:
            paths = self._paths()
        return (
            tuple((path, f"ev-{path}") for path in paths),
            self.fingerprints(repository_id, fingerprint_locators),
        )

    def read_exact(
        self,
        repository_id: str,
        request: m.EvidenceRequest,
        bounds: m.QueryBounds | None,
    ) -> m.EvidenceUnit | m.EvidenceSourceFailure:
        """Read one exact locator without structural subjects.

        The enclosing content binds ranges and source identity; the declared
        excerpt determines admitted bytes. An unbindable range is budgeted as
        a whole file so support evaluation can apply FD-18 safely.
        Missing and unservable evidence are explicit outcomes; provider errors
        propagate.
        """
        self._check_repository(repository_id)
        data = self._exact_bytes(request.locator)
        if data is m.EvidenceSourceFailureKind.MISSING:
            return m.EvidenceSourceFailure(
                request,
                m.EvidenceSourceFailureKind.MISSING,
                f"unknown evidence locator: {request.locator}",
            )
        if isinstance(data, m.EvidenceSourceFailureKind):
            return m.EvidenceSourceFailure(
                request,
                m.EvidenceSourceFailureKind.UNREADABLE,
                "not servable text evidence",
            )
        content = data.decode("utf-8", errors="replace")
        admitted_bytes = len(data)
        if request.ranges:
            lines = content.splitlines(keepends=True)
            if all(item.end_line <= len(lines) for item in request.ranges):
                admitted_bytes = sum(
                    len(
                        "".join(lines[item.start_line - 1 : item.end_line]).encode(
                            "utf-8"
                        )
                    )
                    for item in request.ranges
                )
        if bounds is not None and admitted_bytes > bounds.max_evidence_bytes:
            return m.EvidenceSourceFailure(
                request,
                m.EvidenceSourceFailureKind.UNREADABLE,
                "evidence exceeds max_evidence_bytes",
            )
        fingerprint = _hashlib.sha256(data).hexdigest()
        return m.EvidenceUnit(
            evidence_ref=self._ref_for(request.locator, fingerprint),
            content=content,
            content_fingerprint=fingerprint,
        )
