"""Flat Functional Pyramid classification (FD-88A).

One row is one canonical document's placement decision. The row carries only
what Span cannot derive: the owner's layer, directory scope, governing document
references, authority kind/status and place/exclude decision. Sources,
membership, placement identity, ordering and the bootstrap are derived.
"""

from __future__ import annotations

import dataclasses as _dataclasses
import enum as _enum

from span.core.model.functional_pyramid import (
    FunctionalDirectoryScope,
    FunctionalDocumentIdentity,
    FunctionalPyramidDeclaration,
    FunctionalPyramidLayer,
)
from span.core.model.primitives import (
    AuthorityKind,
    AuthorityStatus,
    _require_non_empty,
)

__all__ = [
    "FunctionalPyramidClassification",
    "FunctionalPyramidClassificationDisposition",
    "FunctionalPyramidClassificationCoverage",
    "FunctionalPyramidClassificationExclusion",
    "FunctionalPyramidClassificationRow",
    "FunctionalPyramidDerivation",
]


class FunctionalPyramidClassificationDisposition(_enum.Enum):
    PLACE = "place"
    EXCLUDE = "exclude"


@_dataclasses.dataclass(frozen=True)
class FunctionalPyramidClassificationCoverage:
    """One owner-classified coverage entry of a canonical document."""

    scope: str
    excluded_subtrees: tuple[str, ...]
    governing_documents: tuple[tuple[str, FunctionalDocumentIdentity] | str, ...]

    def __post_init__(self) -> None:
        FunctionalDirectoryScope(self.scope).validate_exclusions(self.excluded_subtrees)


@_dataclasses.dataclass(frozen=True)
class FunctionalPyramidClassificationRow:
    """One document's owner-decided placement."""

    declaring_repository_id: str
    repository_id: str
    document_ref: str
    disposition: FunctionalPyramidClassificationDisposition
    layer: FunctionalPyramidLayer | None = None
    coverage: tuple[FunctionalPyramidClassificationCoverage, ...] = ()
    exclusion_reason: str | None = None
    authority_kind: AuthorityKind | None = None
    authority_status: AuthorityStatus | None = None

    def __post_init__(self) -> None:
        _require_non_empty("declaring_repository_id", self.declaring_repository_id)
        identity = FunctionalDocumentIdentity(self.repository_id, self.document_ref)
        if not isinstance(self.disposition, FunctionalPyramidClassificationDisposition):
            raise ValueError("row.disposition is not a classification disposition")
        if self.disposition is FunctionalPyramidClassificationDisposition.EXCLUDE:
            if (
                self.layer is not None
                or self.coverage
                or self.authority_kind is not None
                or self.authority_status is not None
            ):
                raise ValueError(
                    "an exclude row carries no layer, scope, governing documents "
                    "or authority"
                )
            if (
                not isinstance(self.exclusion_reason, str)
                or not self.exclusion_reason.strip()
            ):
                raise ValueError("an exclude row requires an exclusion reason")
            return
        if self.exclusion_reason is not None:
            raise ValueError("a place row carries no exclusion reason")
        if self.layer is None or not self.coverage:
            raise ValueError("a place row requires layer and nonempty coverage")
        if not isinstance(self.layer, FunctionalPyramidLayer):
            raise ValueError("row.layer is not a Functional Pyramid layer")
        if len({entry.scope for entry in self.coverage}) != len(self.coverage):
            raise ValueError("coverage inclusion scopes must be distinct")
        if not isinstance(self.authority_kind, AuthorityKind):
            raise ValueError("a place row requires an authority kind")
        if not isinstance(self.authority_status, AuthorityStatus):
            raise ValueError("a place row requires an authority status")

        for entry in self.coverage:
            self._validate_governing(entry.governing_documents, identity)

    def _validate_governing(
        self,
        governing: tuple[tuple[str, FunctionalDocumentIdentity] | str, ...],
        identity: FunctionalDocumentIdentity,
    ) -> None:
        for parent in governing:
            if isinstance(parent, str):
                if parent != "ROOT":
                    raise ValueError("the only string governing terminal is ROOT")
            elif (
                not isinstance(parent, tuple)
                or len(parent) != 2
                or not isinstance(parent[0], str)
                or not parent[0]
                or not isinstance(parent[1], FunctionalDocumentIdentity)
            ):
                raise ValueError(
                    "governing documents are declaring/document identities or ROOT"
                )
            elif parent == (self.declaring_repository_id, identity):
                raise ValueError("a placement cannot govern itself")
        if len(set(governing)) != len(governing):
            raise ValueError("governing documents must be distinct")
        if self.layer is FunctionalPyramidLayer.P0:
            if governing != ("ROOT",):
                raise ValueError("a P0 row is governed by ROOT, not a document")
        elif not governing:
            raise ValueError("a non-P0 row requires at least one governing document")
        elif "ROOT" in governing:
            raise ValueError("ROOT governs only P0 placements")


@_dataclasses.dataclass(frozen=True)
class FunctionalPyramidClassificationExclusion:
    """One explicit non-placement decision and its reason."""

    declaring_repository_id: str
    repository_id: str
    document_ref: str
    reason: str

    def __post_init__(self) -> None:
        _require_non_empty("declaring_repository_id", self.declaring_repository_id)
        FunctionalDocumentIdentity(self.repository_id, self.document_ref)
        _require_non_empty("exclusion.reason", self.reason)


@_dataclasses.dataclass(frozen=True)
class FunctionalPyramidDerivation:
    """The canonical Version-4 source set derived from one classification."""

    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...]
    exclusions: tuple[FunctionalPyramidClassificationExclusion, ...] = ()

    def __post_init__(self) -> None:
        if not self.declarations:
            raise ValueError("a derivation requires at least one declaration source")


@_dataclasses.dataclass(frozen=True)
class FunctionalPyramidClassification:
    """One approved flat classification."""

    rows: tuple[FunctionalPyramidClassificationRow, ...]
    version: int = 2

    def __post_init__(self) -> None:
        if type(self.version) is not int or self.version != 2:
            raise ValueError("classification.version must be 2")
        identities = [
            (row.declaring_repository_id, row.repository_id, row.document_ref)
            for row in self.rows
        ]
        if len(set(identities)) != len(identities):
            raise ValueError(
                "classification rows must be unique per document in the declaring repository"
            )
        decisions: dict[
            FunctionalDocumentIdentity,
            tuple[FunctionalPyramidLayer, AuthorityKind, AuthorityStatus],
        ] = {}
        for row in self.rows:
            if row.disposition is FunctionalPyramidClassificationDisposition.EXCLUDE:
                continue
            assert row.authority_kind is not None and row.authority_status is not None
            document = FunctionalDocumentIdentity(row.repository_id, row.document_ref)
            assert row.layer is not None
            decision = (row.layer, row.authority_kind, row.authority_status)
            if decisions.setdefault(document, decision) != decision:
                raise ValueError(
                    "shared document has conflicting layer or authority decisions"
                )
