"""Repository identity, state and transient exact evidence.

Part of the canonical domain carrier package. Import through
``span.core.model`` rather than this module.
"""

from __future__ import annotations

import datetime as _datetime
from dataclasses import dataclass as _dataclass

from span.core.model.primitives import (
    EvidenceRef,
    _require_non_empty,
    _require_positive_int,
)


@_dataclass(frozen=True)
class RepositoryIdentity:
    """Canonical identity of one repository root.

    ``repositories`` are keyed by ``repository_id``; ``canonical_root`` is the
    realpath the ID was derived from, so two roots that share a basename can be
    told apart after the fact.
    """

    repository_id: str
    canonical_root: str
    nested_within: str | None = None


class RepositoryIdentityConflict(ValueError):
    """Two roots resolve to one ID, or a store belongs to another root."""

    def __init__(
        self,
        repository_id: str,
        existing_root: str,
        incoming_root: str,
        *,
        store_path: str | None = None,
    ) -> None:
        self.repository_id = repository_id
        self.existing_root = existing_root
        self.incoming_root = incoming_root
        self.store_path = store_path
        where = f" (store {store_path})" if store_path else ""
        super().__init__(
            f"repository id {repository_id!r} is already bound to "
            f"{existing_root!r}{where}; incoming root {incoming_root!r} "
            "conflicts. Purge the unattributable store and re-initialize, or "
            "resolve the root collision."
        )


@_dataclass(frozen=True)
class RepositoryState:
    repository_id: str
    revision_id: str | None
    dirty: bool
    state_fingerprint: str
    observed_at: _datetime.datetime

    def __post_init__(self) -> None:
        _require_non_empty("repository_id", self.repository_id)
        _require_non_empty("state_fingerprint", self.state_fingerprint)
        # Plan: "observed_at: UTC-aware datetime" — naive datetimes rejected.
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("observed_at must be a timezone-aware datetime")


@_dataclass(frozen=True)
class EvidenceLineRange:
    """Canonical excerpt range ([design note I](docs/design-references.md#i) S7 §5.7).

    One-based positive integers with start_line <= end_line <=
    total_lines. None on the unit means complete provider text.
    """

    start_line: int
    end_line: int
    total_lines: int

    def __post_init__(self) -> None:
        _require_positive_int("start_line", self.start_line)
        _require_positive_int("end_line", self.end_line)
        _require_positive_int("total_lines", self.total_lines)
        if not (self.start_line <= self.end_line <= self.total_lines):
            raise ValueError(
                "EvidenceLineRange requires start_line <= end_line <= " "total_lines"
            )


@_dataclass(frozen=True)
class EvidenceUnit:
    evidence_ref: EvidenceRef
    content: str
    content_fingerprint: str
    content_range: EvidenceLineRange | None = None
