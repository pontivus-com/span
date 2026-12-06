"""EvidenceSource port (plan §5.3).

Exact filesystem evidence and metadata membership only; no source
delivery or structural navigation. Evidence identity is not authority.
"""

import typing as _typing

from span.core.model import (
    EvidenceRequest,
    EvidenceScope,
    EvidenceSourceFailure,
    EvidenceUnit,
    QueryBounds,
)


class RegisteredRepositoryRoots(_typing.Protocol):
    """Registered root facts and canonical path ownership, without store access."""

    def repository_ids(self) -> tuple[str, ...]: ...

    def root(self, repository_id: str) -> str: ...

    def coordinates(
        self, required: frozenset[str], *, subtrees: bool = True
    ) -> dict[str, str]: ...

    def resolve(self, repository_id: str, path: str) -> tuple[str, str]: ...


@_typing.runtime_checkable
class EvidenceSource(_typing.Protocol):
    def read_exact(
        self,
        repository_id: str,
        request: EvidenceRequest,
        bounds: QueryBounds | None,
    ) -> EvidenceUnit | EvidenceSourceFailure:
        """Read source for exact binding, budgeting only when bounds is given.

        Content retains the enclosing text for range identity and total lines.
        Admission passes ``None`` because a reference is not delivered.
        An unbindable range is budgeted as a whole file for support-evaluation
        fallback.
        """
        ...

    def is_servable(self, repository_id: str, locator: str) -> bool:
        """Whether one exact locator names existing text this source can serve.

        This is the single-locator form of inventory membership. It answers
        only existence and text servability for that one locator; it never
        enumerates the repository and never reads the locator's content.
        """
        ...

    def fingerprints(
        self, repository_id: str, locators: tuple[str, ...]
    ) -> dict[str, str]:
        """Content fingerprints for exact locators this source can serve.

        The single-file companion to ``list_inventory_entries`` with
        ``fingerprint_locators``: it applies the same membership rule and
        reads only the requested locators, never enumerating the repository.
        """
        ...

    def list_inventory_entries(
        self,
        repository_id: str,
        scope: EvidenceScope,
        fingerprint_locators: tuple[str, ...] = (),
    ) -> tuple[tuple[tuple[str, str], ...], dict[str, str]]:
        """Membership-only inventory listing plus targeted fingerprints.

        Returns ((locator, evidence_id value) pairs in deterministic
        order, {locator: content fingerprint} for the requested
        locators present). Membership is restricted to ``scope``; an
        empty ``scope`` (no paths and no refs) enumerates repository-wide
        inventory. Requested fingerprints
        may resolve outside the scope for explicit authority seeds and
        never enlarge membership. Non-requested content is neither read
        nor hashed. Retrieval mechanics only — never authority.
        """
        ...
