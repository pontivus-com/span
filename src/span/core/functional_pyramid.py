"""Pure document-placement algebra and Functional Pyramid resolution."""

from __future__ import annotations

import collections as _collections
import collections.abc as _collections_abc
import dataclasses as _dataclasses
import hashlib as _hashlib
import json as _json
import posixpath as _posixpath

from span.core import containment as _containment
from span.core.model.classification import (
    FunctionalPyramidClassification,
    FunctionalPyramidClassificationCoverage,
    FunctionalPyramidClassificationDisposition,
    FunctionalPyramidClassificationRow,
    FunctionalPyramidDerivation,
)
from span.core.model.functional_pyramid import (
    FunctionalDirectoryScope,
    FunctionalDocumentDeclaration,
    FunctionalDocumentIdentity,
    FunctionalDocumentPlacement,
    FunctionalDocumentRef,
    FunctionalDocumentRoute,
    FunctionalPyramidBootstrap,
    FunctionalPyramidDeclaration,
    FunctionalPyramidDirectorySelector,
    FunctionalPyramidFinding,
    FunctionalPyramidFindingReason,
    FunctionalPyramidHealth,
    FunctionalPyramidId,
    FunctionalPyramidLayer,
    FunctionalPyramidMemberIntent,
    FunctionalPyramidMemberView,
    FunctionalPyramidPath,
    FunctionalPyramidPlacementView,
    FunctionalPyramidPublicFinding,
    FunctionalPyramidResolution,
    FunctionalPyramidRouteStatus,
    FunctionalPyramidSourceKind,
    FunctionalPyramidVersion,
    FunctionalPyramidView,
    FunctionalRouteIdentity,
    FunctionalRouteProvenance,
    public_pyramid_finding,
    public_pyramid_path,
    public_pyramid_placement,
)
from span.core.model.investigation import EvidenceRequest, SourceRange
from span.core.model.primitives import (
    AuthorityApplicability,
    AuthorityBinding,
    AuthorityKind,
    AuthorityStatus,
    EvidenceId,
    EvidenceRef,
    EvidenceScope,
    EvidenceSourceKind,
    _require_non_empty,
)
from span.core.model.surfaces import SurfaceKey, SurfaceKind

_LAYER_ORDER = (
    FunctionalPyramidLayer.P0,
    FunctionalPyramidLayer.P1,
    FunctionalPyramidLayer.P2S,
    FunctionalPyramidLayer.P2W,
    FunctionalPyramidLayer.P3,
    FunctionalPyramidLayer.P4,
)
_LAYER_RANK = {layer: index for index, layer in enumerate(_LAYER_ORDER)}


def normalize_directory_scope(value: str) -> str:
    """Validate and return one canonical repository-relative directory scope."""
    return FunctionalDirectoryScope(value).value


def directory_scope_contains(outer: str, inner: str) -> bool:
    """Return whether directory scope outer contains inner."""
    return FunctionalDirectoryScope(outer).contains(FunctionalDirectoryScope(inner))


def directory_scope_intersects(left: str, right: str) -> bool:
    """Directory scopes intersect exactly when one contains the other."""
    return directory_scope_contains(left, right) or directory_scope_contains(
        right, left
    )


# Pure set expressions: an inclusion coordinate minus a finite set of
# descendant coordinates. No persisted or public carrier is introduced.
CoverageRegion = tuple[FunctionalPyramidPath, tuple[FunctionalPyramidPath, ...]]


def coverage_region(
    repository_id: str,
    scope: str,
    excluded_subtrees: tuple[str, ...],
    roots: _collections_abc.Mapping[str, str],
) -> CoverageRegion:
    """Qualify one FD-66 coverage branch through the existing root owner."""
    inclusion = public_pyramid_path(repository_id, scope, roots)
    FunctionalDirectoryScope(scope).validate_exclusions(excluded_subtrees)
    return inclusion, tuple(
        public_pyramid_path(repository_id, excluded, roots)
        for excluded in sorted(excluded_subtrees)
    )


def _qualified_contains(
    outer: FunctionalPyramidPath, inner: FunctionalPyramidPath
) -> bool:
    # FunctionalPyramidPath already validated these coordinates.
    return outer.repository_id == inner.repository_id and (
        outer.path == "."
        or outer.path == inner.path
        or inner.path.startswith(outer.path + "/")
    )


def coverage_point(
    regions: tuple[CoverageRegion, ...], point: FunctionalPyramidPath
) -> bool:
    """Exact point membership, not subtree intersection (FD-63)."""
    return any(
        _qualified_contains(root, point)
        and not any(_qualified_contains(excluded, point) for excluded in holes)
        for root, holes in regions
    )


def _boundary_parent(
    point: FunctionalPyramidPath,
    boundaries: _collections_abc.Collection[FunctionalPyramidPath],
) -> FunctionalPyramidPath | None:
    path = point.path
    while path != ".":
        path = _posixpath.dirname(path) or "."
        parent = FunctionalPyramidPath(point.repository_id, path)
        if parent in boundaries:
            return parent
    return None


def _region_partition(
    left: tuple[CoverageRegion, ...],
    right: tuple[CoverageRegion, ...],
    select: _collections_abc.Callable[[bool, bool], bool],
) -> tuple[CoverageRegion, ...]:
    """Partition on finite prefix boundaries, then remove redundant transitions."""
    boundaries = {point for root, holes in (*left, *right) for point in (root, *holes)}
    membership = {
        point: select(coverage_point(left, point), coverage_point(right, point))
        for point in boundaries
    }
    transitions: dict[FunctionalPyramidPath, bool] = {}
    for point, selected in membership.items():
        parent = _boundary_parent(point, boundaries)
        if selected != (membership[parent] if parent is not None else False):
            transitions[point] = selected
    regions: dict[FunctionalPyramidPath, list[FunctionalPyramidPath]] = {
        point: [] for point, selected in transitions.items() if selected
    }
    for point, selected in transitions.items():
        if not selected:
            parent = _boundary_parent(point, transitions.keys())
            assert parent is not None and parent in regions
            regions[parent].append(point)

    def key(point: FunctionalPyramidPath) -> tuple[str, str]:
        return point.repository_id, point.path

    return tuple(
        (root, tuple(sorted(regions[root], key=key)))
        for root in sorted(regions, key=key)
    )


def coverage_union(regions: tuple[CoverageRegion, ...]) -> tuple[CoverageRegion, ...]:
    """Canonical union; equal effective regions have identical expressions."""
    return _region_partition(regions, (), lambda left, _right: left)


def coverage_intersection(
    left: tuple[CoverageRegion, ...], right: tuple[CoverageRegion, ...]
) -> tuple[CoverageRegion, ...]:
    if not left or not right:
        return ()
    return _region_partition(left, right, lambda a, b: a and b)


def coverage_difference(
    left: tuple[CoverageRegion, ...], right: tuple[CoverageRegion, ...]
) -> tuple[CoverageRegion, ...]:
    return _region_partition(left, right, lambda a, b: a and not b)


def coverage_contains(
    outer: tuple[CoverageRegion, ...], inner: tuple[CoverageRegion, ...]
) -> bool:
    """Union-containment across one or several explicitly declared branches."""
    if len(outer) == 1 and not outer[0][1]:
        return all(_qualified_contains(outer[0][0], root) for root, _ in inner)
    return not coverage_difference(inner, outer)


def _regions_overlap(left: CoverageRegion, right: CoverageRegion) -> bool:
    """Intersecting prefix regions contain the more specific root, even with holes."""
    return coverage_point((left,), right[0]) or coverage_point((right,), left[0])


def _placement_sort_key(
    placement: FunctionalDocumentPlacement,
) -> tuple[int, str, str, str, str]:
    return (
        _LAYER_RANK[placement.document.layer],
        placement.declaring_repository_id,
        placement.document.repository_id,
        placement.document.document_ref,
        placement.scope,
    )


def _finding_sort_key(
    finding: FunctionalPyramidFinding,
) -> tuple[str, str, tuple[int, str, str, str, str], str, str, str]:
    placement_key = (
        (-1, "", "", "", "")
        if finding.placement is None
        else _placement_sort_key(finding.placement)
    )
    return (
        finding.reason.value,
        finding.repository_id or "",
        placement_key,
        finding.directory or "",
        finding.declaration_locator or "",
        finding.detail,
    )


def _ordered_findings(
    findings: _collections_abc.Iterable[FunctionalPyramidFinding],
) -> tuple[FunctionalPyramidFinding, ...]:
    return tuple(sorted(set(findings), key=_finding_sort_key))


def _finding(
    reason: FunctionalPyramidFindingReason,
    detail: str,
    recovery: str,
    *,
    repository_id: str | None = None,
    declaration_locator: str | None = None,
    placement: FunctionalDocumentPlacement | None = None,
    directory: str | None = None,
) -> FunctionalPyramidFinding:
    return FunctionalPyramidFinding(
        reason=reason,
        repository_id=repository_id,
        declaration_locator=declaration_locator,
        placement=placement,
        directory=directory,
        detail=detail,
        recovery=recovery,
    )


def _require_json_object(
    value: object, required: frozenset[str], optional: frozenset[str] = frozenset()
) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("Functional Pyramid JSON value must be an object")
    if any(not isinstance(key, str) for key in value):
        raise ValueError("Functional Pyramid JSON object keys must be strings")
    keys = frozenset(value)
    allowed = required | optional
    if keys - allowed:
        raise ValueError(
            "unknown Functional Pyramid JSON fields: "
            + ", ".join(sorted(keys - allowed))
        )
    missing = required - keys
    if missing:
        raise ValueError(
            "missing Functional Pyramid JSON fields: " + ", ".join(sorted(missing))
        )
    return value


def _require_json_array(value: object, name: str) -> list[object]:
    if not isinstance(value, list):
        raise ValueError(f"{name} must be an array")
    return value


def _require_json_string(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    return _require_non_empty(name, value)


def _decode_evidence_request(value: object) -> EvidenceRequest:
    raw = _require_json_object(value, frozenset({"locator"}), frozenset({"ranges"}))
    ranges: list[SourceRange] = []
    for item in _require_json_array(raw.get("ranges", []), "EvidenceRequest.ranges"):
        range_raw = _require_json_object(item, frozenset({"start_line", "end_line"}))
        start = range_raw["start_line"]
        end = range_raw["end_line"]
        if not isinstance(start, int) or isinstance(start, bool):
            raise ValueError("SourceRange.start_line must be an integer")
        if not isinstance(end, int) or isinstance(end, bool):
            raise ValueError("SourceRange.end_line must be an integer")
        ranges.append(SourceRange(start_line=start, end_line=end))
    return EvidenceRequest(
        locator=_require_json_string(raw["locator"], "EvidenceRequest.locator"),
        ranges=tuple(ranges),
    )


def decode_functional_pyramid_bootstrap(text: str) -> FunctionalPyramidBootstrap:
    """Decode the optional Version-2 initialization bootstrap."""
    try:
        value = _json.loads(text)
    except _json.JSONDecodeError as exc:
        raise ValueError("Functional Pyramid bootstrap is not valid JSON") from exc
    raw = _require_json_object(value, frozenset({"version", "declaration_sources"}))
    if raw["version"] != 2:
        raise ValueError("Functional Pyramid bootstrap version must be 2")
    sources = tuple(
        _decode_evidence_request(item)
        for item in _require_json_array(
            raw["declaration_sources"], "bootstrap declaration_sources"
        )
    )
    return FunctionalPyramidBootstrap(version=2, declaration_sources=sources)


def _decode_document_ref(value: object) -> FunctionalDocumentRef:
    raw = _require_json_object(
        value, frozenset({"repository_id", "document_ref", "layer"})
    )
    try:
        layer = FunctionalPyramidLayer(
            _require_json_string(raw["layer"], "FunctionalDocumentRef.layer")
        )
    except ValueError as exc:
        raise ValueError("unknown Functional Pyramid layer") from exc
    return FunctionalDocumentRef(
        repository_id=_require_json_string(
            raw["repository_id"], "FunctionalDocumentRef.repository_id"
        ),
        document_ref=_require_json_string(
            raw["document_ref"], "FunctionalDocumentRef.document_ref"
        ),
        layer=layer,
    )


def _decode_placement(
    value: object,
    *,
    declaring_repository_id: str,
    declaration_locator: str,
    allow_explicit_owner: bool,
) -> tuple[FunctionalDocumentPlacement | None, FunctionalPyramidFinding | None]:
    required = (
        {"declaring_repository_id", "document", "scope"}
        if allow_explicit_owner
        else {"document", "scope"}
    )
    raw = _require_json_object(value, frozenset(required))
    explicit_owner = raw.get("declaring_repository_id")
    if allow_explicit_owner:
        declaring_repository_id = _require_json_string(
            explicit_owner,
            "FunctionalDocumentPlacement.declaring_repository_id",
        )
    document = _decode_document_ref(raw["document"])
    scope = _require_json_string(raw["scope"], "FunctionalDocumentPlacement.scope")
    try:
        normalized = normalize_directory_scope(scope)
    except ValueError:
        return None, _finding(
            FunctionalPyramidFindingReason.INVALID_PLACEMENT_SCOPE,
            f"placement scope {scope!r} is not canonical repository-relative directory scope",
            "declare '.' or a canonical POSIX repository-relative directory scope",
            repository_id=declaring_repository_id,
            declaration_locator=declaration_locator,
        )
    return (
        FunctionalDocumentPlacement(
            declaring_repository_id=declaring_repository_id,
            document=document,
            scope=normalized,
        ),
        None,
    )


def _decode_document_identity(value: object) -> FunctionalDocumentIdentity:
    raw = _require_json_object(value, frozenset({"repository_id", "document_ref"}))
    return FunctionalDocumentIdentity(
        repository_id=_require_json_string(
            raw["repository_id"], "FunctionalDocumentIdentity.repository_id"
        ),
        document_ref=_require_json_string(
            raw["document_ref"], "FunctionalDocumentIdentity.document_ref"
        ),
    )


def _decode_classification_coverage(
    value: object,
) -> FunctionalPyramidClassificationCoverage:
    raw = _require_json_object(
        value, frozenset({"scope", "excluded_subtrees", "governing_documents"})
    )
    parents: list[tuple[str, FunctionalDocumentIdentity] | str] = []
    for parent in _require_json_array(
        raw["governing_documents"], "coverage.governing_documents"
    ):
        if isinstance(parent, str):
            parents.append(parent)
        else:
            coordinates = _require_json_object(
                parent,
                frozenset({"declaring_repository_id", "repository_id", "document_ref"}),
            )
            parents.append(
                (
                    _require_json_string(
                        coordinates["declaring_repository_id"],
                        "governing declaring repository",
                    ),
                    _decode_document_identity(
                        {
                            "repository_id": coordinates["repository_id"],
                            "document_ref": coordinates["document_ref"],
                        }
                    ),
                )
            )
    return FunctionalPyramidClassificationCoverage(
        scope=_require_json_string(raw["scope"], "coverage.scope"),
        excluded_subtrees=tuple(
            _require_json_string(item, "coverage exclusion")
            for item in _require_json_array(
                raw["excluded_subtrees"], "coverage.excluded_subtrees"
            )
        ),
        governing_documents=tuple(parents),
    )


def decode_functional_pyramid_classification(
    text: str, *, repository_id: str
) -> FunctionalPyramidClassification:
    """Decode one repository-owned Version-2 classification (FD-88A).

    Decode exact fields into the existing canonical row model. The repository
    routing identity is explicit; cross-repository governing identities are
    resolved only after combining the complete selected member set.
    """
    _require_non_empty("classification repository_id", repository_id)

    def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate classification JSON field: {key}")
            result[key] = value
        return result

    try:
        value = _json.loads(text, object_pairs_hook=unique_object)
    except _json.JSONDecodeError as exc:
        raise ValueError("Functional Pyramid classification is not valid JSON") from exc
    raw = _require_json_object(value, frozenset({"version", "rows"}))
    if type(raw["version"]) is not int or raw["version"] != 2:
        raise ValueError("classification.version must be 2")
    common = frozenset(
        {"declaring_repository_id", "repository_id", "document_ref", "disposition"}
    )
    rows: list[FunctionalPyramidClassificationRow] = []
    for item in _require_json_array(raw["rows"], "classification.rows"):
        if not isinstance(item, dict):
            raise ValueError("classification row must be an object")
        disposition = FunctionalPyramidClassificationDisposition(
            _require_json_string(item.get("disposition"), "row.disposition")
        )
        fields = (
            common | {"exclusion_reason"}
            if disposition is FunctionalPyramidClassificationDisposition.EXCLUDE
            else common
            | {
                "layer",
                "coverage",
                "authority_kind",
                "authority_status",
            }
        )
        row = _require_json_object(item, fields)
        declaring = _require_json_string(
            row["declaring_repository_id"], "row.declaring_repository_id"
        )
        owner = _require_json_string(row["repository_id"], "row.repository_id")
        if declaring != repository_id:
            raise ValueError(
                "classification row declaring repository identity mismatch"
            )
        document = _require_json_string(row["document_ref"], "row.document_ref")
        if disposition is FunctionalPyramidClassificationDisposition.EXCLUDE:
            rows.append(
                FunctionalPyramidClassificationRow(
                    declaring_repository_id=declaring,
                    repository_id=owner,
                    document_ref=document,
                    disposition=disposition,
                    exclusion_reason=_require_json_string(
                        row["exclusion_reason"], "row.exclusion_reason"
                    ),
                )
            )
            continue
        rows.append(
            FunctionalPyramidClassificationRow(
                declaring_repository_id=declaring,
                repository_id=owner,
                document_ref=document,
                disposition=disposition,
                layer=FunctionalPyramidLayer(
                    _require_json_string(row["layer"], "row.layer")
                ),
                coverage=tuple(
                    _decode_classification_coverage(entry)
                    for entry in _require_json_array(row["coverage"], "row.coverage")
                ),
                authority_kind=AuthorityKind(
                    _require_json_string(row["authority_kind"], "row.authority_kind")
                ),
                authority_status=AuthorityStatus(
                    _require_json_string(
                        row["authority_status"], "row.authority_status"
                    )
                ),
            )
        )
    return FunctionalPyramidClassification(rows=tuple(rows))


def decode_functional_pyramid_declaration(
    text: str,
    *,
    repository_id: str,
    declaration_locator: str,
) -> tuple[FunctionalPyramidDeclaration, tuple[FunctionalPyramidFinding, ...]]:
    """Strictly decode one Version-4 declaration and retain scope findings.

    JSON/version/kind/source-scope/membership-shape failures raise ValueError and
    are owned by the declaration-source validation path. Once a placement entry's
    non-scope coordinates are recoverable, a non-canonical placement scope is
    returned exclusively as INVALID_PLACEMENT_SCOPE and no invalid canonical
    placement is built.
    """
    try:
        value = _json.loads(text)
    except _json.JSONDecodeError as exc:
        raise ValueError("Functional Pyramid declaration is not valid JSON") from exc
    raw = _require_json_object(
        value,
        frozenset({"version", "source_id", "kind", "scope", "documents", "placements"}),
    )
    if type(raw["version"]) is not int or raw["version"] != 4:
        raise ValueError("Functional Pyramid declaration version must be 4")
    source_id = _require_json_string(raw["source_id"], "declaration source_id")
    kind_token = _require_json_string(raw["kind"], "declaration kind")
    try:
        kind = FunctionalPyramidSourceKind(kind_token)
    except ValueError as exc:
        raise ValueError("unknown Functional Pyramid source kind") from exc
    source_scope_token = _require_json_string(raw["scope"], "declaration scope")
    try:
        source_scope = normalize_directory_scope(source_scope_token)
    except ValueError as exc:
        raise ValueError(
            "Functional Pyramid declaration source scope is not canonical "
            "repository-relative directory scope"
        ) from exc
    documents = tuple(
        _decode_document_identity(item)
        for item in _require_json_array(raw["documents"], "declaration documents")
    )

    declarations: list[FunctionalDocumentDeclaration] = []
    findings: list[FunctionalPyramidFinding] = []
    for item in _require_json_array(raw["placements"], "declaration placements"):
        entry = _require_json_object(
            item,
            frozenset(
                {"document", "scope", "excluded_subtrees", "governing_placements"}
            ),
        )
        placement, placement_finding = _decode_placement(
            {"document": entry["document"], "scope": entry["scope"]},
            declaring_repository_id=repository_id,
            declaration_locator=declaration_locator,
            allow_explicit_owner=False,
        )
        if placement_finding is not None:
            findings.append(placement_finding)
            continue
        assert placement is not None
        try:
            excluded = tuple(
                _require_json_string(path, "placement exclusion")
                for path in _require_json_array(
                    entry["excluded_subtrees"], "placement excluded_subtrees"
                )
            )
            FunctionalDirectoryScope(placement.scope).validate_exclusions(excluded)
        except ValueError:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_PLACEMENT_SCOPE,
                    "placement exclusions are not canonical disjoint descendant scopes",
                    "correct the excluded subtree coordinates",
                    repository_id=repository_id,
                    declaration_locator=declaration_locator,
                    placement=placement,
                    directory=placement.scope,
                )
            )
            continue

        governing: list[FunctionalDocumentPlacement | str] = []
        invalid_parent_scope = False
        for parent_raw in _require_json_array(
            entry["governing_placements"], "placement governing_placements"
        ):
            if isinstance(parent_raw, str):
                if parent_raw != "ROOT":
                    raise ValueError("the only string governing terminal is ROOT")
                governing.append("ROOT")
                continue
            parent, parent_finding = _decode_placement(
                parent_raw,
                declaring_repository_id=repository_id,
                declaration_locator=declaration_locator,
                allow_explicit_owner=True,
            )
            if parent_finding is not None:
                findings.append(parent_finding)
                invalid_parent_scope = True
                continue
            assert parent is not None
            governing.append(parent)
        if invalid_parent_scope and not governing:
            continue
        declarations.append(
            FunctionalDocumentDeclaration(
                placement=placement,
                governing_placements=tuple(governing),
                excluded_subtrees=excluded,
            )
        )

    return (
        FunctionalPyramidDeclaration(
            version=4,
            source_id=source_id,
            kind=kind,
            scope=source_scope,
            documents=documents,
            placements=tuple(declarations),
        ),
        _ordered_findings(findings),
    )


def derive_functional_pyramid_declarations(
    classification: FunctionalPyramidClassification,
    *,
    member_ids: frozenset[str],
    roots: _collections_abc.Mapping[str, str],
) -> FunctionalPyramidDerivation:
    """Derive Version-4 sources from explicit classification and selected members."""
    if not member_ids or not member_ids <= roots.keys():
        raise ValueError("classification requires registered selected members")
    placed: dict[
        tuple[str, FunctionalDocumentIdentity],
        list[
            tuple[FunctionalDocumentPlacement, FunctionalPyramidClassificationCoverage]
        ],
    ] = {}
    exclusions: list[FunctionalPyramidClassificationRow] = []
    regions: dict[FunctionalDocumentPlacement, CoverageRegion] = {}
    for row in classification.rows:
        if (
            row.repository_id not in member_ids
            or row.declaring_repository_id not in member_ids
        ):
            raise ValueError(
                "canonical document owner is outside the selected member set"
            )
        if row.disposition is FunctionalPyramidClassificationDisposition.EXCLUDE:
            exclusions.append(row)
            continue
        assert row.layer is not None
        document = FunctionalDocumentRef(row.repository_id, row.document_ref, row.layer)
        entries = placed.setdefault(
            (row.declaring_repository_id, document.identity), []
        )
        for entry in row.coverage:
            placement = FunctionalDocumentPlacement(
                row.declaring_repository_id, document, entry.scope
            )
            entries.append((placement, entry))
            regions[placement] = coverage_region(
                row.declaring_repository_id, entry.scope, entry.excluded_subtrees, roots
            )
    grouped: dict[tuple[str, str], list[FunctionalDocumentDeclaration]] = {
        (repository_id, "."): [] for repository_id in member_ids
    }
    for entries in placed.values():
        for placement, entry in entries:
            governing = _classification_governing(placement, entry, placed, regions)
            grouped.setdefault(
                (placement.declaring_repository_id, placement.scope), []
            ).append(
                FunctionalDocumentDeclaration(
                    placement,
                    governing,
                    tuple(sorted(entry.excluded_subtrees)),
                )
            )
    return FunctionalPyramidDerivation(
        declarations=tuple(
            (repository_id, _derived_source(repository_id, scope, entries))
            for (repository_id, scope), entries in sorted(grouped.items())
        ),
        exclusions=tuple(
            sorted(
                exclusions,
                key=lambda exclusion: (
                    exclusion.declaring_repository_id,
                    exclusion.repository_id,
                    exclusion.document_ref,
                ),
            )
        ),
    )


def _classification_governing(
    placement: FunctionalDocumentPlacement,
    coverage: FunctionalPyramidClassificationCoverage,
    placed: dict[
        tuple[str, FunctionalDocumentIdentity],
        list[
            tuple[FunctionalDocumentPlacement, FunctionalPyramidClassificationCoverage]
        ],
    ],
    regions: dict[FunctionalDocumentPlacement, CoverageRegion],
) -> tuple[FunctionalDocumentPlacement | str, ...]:
    if placement.document.layer is FunctionalPyramidLayer.P0:
        return ("ROOT",)
    resolved: set[FunctionalDocumentPlacement] = set()
    for parent in coverage.governing_documents:
        assert not isinstance(parent, str)
        parent_entries = placed.get(parent)
        if parent_entries is None:
            raise ValueError("governing document is not a placed document")
        witnesses = {
            witness
            for witness, _ in parent_entries
            if coverage_intersection((regions[witness],), (regions[placement],))
        }
        if not witnesses:
            raise ValueError("governing document has no intersecting coverage")
        resolved.update(witnesses)
    return tuple(sorted(resolved, key=_placement_sort_key))


def _derived_source(
    repository_id: str,
    scope: str,
    entries: list[FunctionalDocumentDeclaration],
) -> FunctionalPyramidDeclaration:
    return FunctionalPyramidDeclaration(
        version=4,
        source_id=f"{repository_id}:{scope}",
        kind=(
            FunctionalPyramidSourceKind.REPOSITORY
            if scope == "."
            else FunctionalPyramidSourceKind.AREA
        ),
        scope=scope,
        documents=tuple(
            sorted(
                {entry.placement.document.identity for entry in entries},
                key=lambda identity: (identity.repository_id, identity.document_ref),
            )
        ),
        placements=tuple(
            sorted(entries, key=lambda entry: _placement_sort_key(entry.placement))
        ),
    )


def _declaration_bytes(payload: dict[str, object]) -> bytes:
    """Stable bytes for the two existing untagged declaration carriers."""
    return (
        _json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def _placement_payload(placement: FunctionalDocumentPlacement) -> dict[str, object]:
    return {
        "document": {
            "repository_id": placement.document.repository_id,
            "document_ref": placement.document.document_ref,
            "layer": placement.document.layer.value,
        },
        "scope": placement.scope,
    }


def encode_functional_pyramid_declaration(
    repository_id: str, declaration: FunctionalPyramidDeclaration
) -> bytes:
    """Encode the exact Version-4 source grammar consumed by the decoder."""
    entries: list[dict[str, object]] = []
    for entry in declaration.placements:
        if entry.placement.declaring_repository_id != repository_id:
            raise ValueError("declaration placement belongs to a different repository")
        entries.append(
            {
                **_placement_payload(entry.placement),
                "excluded_subtrees": list(entry.excluded_subtrees),
                "governing_placements": [
                    (
                        parent
                        if isinstance(parent, str)
                        else {
                            **_placement_payload(parent),
                            "declaring_repository_id": parent.declaring_repository_id,
                        }
                    )
                    for parent in entry.governing_placements
                ],
            }
        )
    return _declaration_bytes(
        {
            "version": declaration.version,
            "source_id": declaration.source_id,
            "kind": declaration.kind.value,
            "scope": declaration.scope,
            "documents": [
                {"repository_id": item.repository_id, "document_ref": item.document_ref}
                for item in declaration.documents
            ],
            "placements": entries,
        }
    )


def functional_pyramid_declaration_request(
    repository_id: str, declaration: FunctionalPyramidDeclaration
) -> EvidenceRequest:
    """Address immutable source bytes, not a mutable repository/scope filename."""
    digest = _hashlib.sha256(
        encode_functional_pyramid_declaration(repository_id, declaration)
    ).hexdigest()
    return EvidenceRequest(locator=f".span/functional-pyramid/{digest}.json")


def derive_functional_pyramid_member_intents(
    derivation: FunctionalPyramidDerivation,
    *,
    roots: _collections_abc.Mapping[str, str],
) -> tuple[FunctionalPyramidMemberIntent, ...]:
    """Derive the complete member input from validated canonical sources."""
    findings = evaluate_functional_pyramid_source_structure(
        derivation.declarations, roots=roots
    )
    if findings:
        raise ValueError(
            "invalid derived Functional Pyramid: "
            + "; ".join(finding.detail for finding in findings)
        )
    requests: dict[str, list[EvidenceRequest]] = {}
    for repository_id, declaration in derivation.declarations:
        requests.setdefault(repository_id, []).append(
            functional_pyramid_declaration_request(repository_id, declaration)
        )
    return tuple(
        FunctionalPyramidMemberIntent(
            repository_id=repository_id,
            declaration_sources=tuple(requests[repository_id]),
        )
        for repository_id in sorted(requests)
    )


def encode_functional_pyramid_bootstrap(
    bootstrap: FunctionalPyramidBootstrap,
) -> bytes:
    """Encode the existing Version-2 navigation bootstrap, not a source."""
    return _declaration_bytes(
        {
            "version": bootstrap.version,
            "declaration_sources": [
                {
                    "locator": request.locator,
                    "ranges": [
                        {"start_line": item.start_line, "end_line": item.end_line}
                        for item in request.ranges
                    ],
                }
                for request in bootstrap.declaration_sources
            ],
        }
    )


def _binding_key(binding: AuthorityBinding) -> tuple[str, str]:
    reference = binding.evidence_ref
    return reference.repository_id, reference.evidence_id.value


def _binding_identity(binding: AuthorityBinding) -> FunctionalDocumentIdentity:
    reference = binding.evidence_ref
    return FunctionalDocumentIdentity(reference.repository_id, reference.locator)


def _classification_binding_matches(
    binding: AuthorityBinding, row: FunctionalPyramidClassificationRow
) -> bool:
    return (
        binding.authority_kind is row.authority_kind
        and binding.status is row.authority_status
        and binding.applicability == AuthorityApplicability()
        and binding.declared_precedence is None
    )


def _derived_authority_binding(
    row: FunctionalPyramidClassificationRow,
    fingerprint: str,
    existing: AuthorityBinding | None,
) -> AuthorityBinding:
    assert row.authority_kind is not None
    assert row.authority_status is not None
    digest = _hashlib.sha256(
        _declaration_bytes(
            {"repository_id": row.repository_id, "document_ref": row.document_ref}
        )
    ).hexdigest()
    identity = (
        existing.evidence_ref.evidence_id
        if existing is not None
        else EvidenceId(f"authority-document-{digest}")
    )
    return AuthorityBinding(
        evidence_ref=EvidenceRef(
            evidence_id=identity,
            repository_id=row.repository_id,
            source_kind=EvidenceSourceKind.DOCUMENTATION,
            locator=row.document_ref,
            revision_or_fingerprint=fingerprint,
        ),
        authority_kind=row.authority_kind,
        status=row.authority_status,
    )


def reconcile_functional_pyramid_bindings(
    classification: FunctionalPyramidClassification,
    *,
    fingerprints: _collections_abc.Mapping[FunctionalDocumentIdentity, str],
    registered: tuple[AuthorityBinding, ...],
    previously_owned: tuple[AuthorityBinding, ...],
) -> tuple[tuple[AuthorityBinding, ...], tuple[AuthorityBinding, ...]]:
    """Return reconciled bindings and exact FP-owned subset (FD-88A).

    The caller supplies observed source identities and prior accepted ownership
    evidence, not a naming heuristic. Equivalent independent bindings retain
    their original evidence identity and values.
    """
    current = {_binding_key(binding): binding for binding in registered}
    old_owned = {_binding_key(binding): binding for binding in previously_owned}
    if len(current) != len(registered) or len(old_owned) != len(previously_owned):
        raise ValueError("duplicate authority binding identity")
    for key, previous in old_owned.items():
        if previous.evidence_ref.section_or_span is not None:
            raise ValueError("invalid Functional Pyramid binding ownership evidence")
        if key in current and current[key] != previous:
            raise ValueError("Functional Pyramid binding ownership conflict")
    whole: dict[tuple[str, str], list[AuthorityBinding]] = {}
    for binding in registered:
        if binding.evidence_ref.section_or_span is None:
            reference = binding.evidence_ref
            whole.setdefault((reference.repository_id, reference.locator), []).append(
                binding
            )
    result = {key: value for key, value in current.items() if key not in old_owned}
    owned: dict[tuple[str, str], AuthorityBinding] = {}
    for row in classification.rows:
        document = FunctionalDocumentIdentity(row.repository_id, row.document_ref)
        fingerprint = fingerprints.get(document)
        if not fingerprint:
            raise ValueError(f"classified document is unavailable: {document}")
        if row.disposition is FunctionalPyramidClassificationDisposition.EXCLUDE:
            continue
        candidates = whole.get((document.repository_id, document.document_ref), [])
        if len(candidates) > 1:
            raise ValueError(f"competing whole-document authority bindings: {document}")
        existing = candidates[0] if candidates else None
        if existing is not None and _classification_binding_matches(existing, row):
            binding = existing
            is_owned = _binding_key(existing) in old_owned
        else:
            if existing is not None and _binding_key(existing) not in old_owned:
                raise ValueError(f"independent authority binding conflict: {document}")
            binding = _derived_authority_binding(row, fingerprint, existing)
            is_owned = True
        key = _binding_key(binding)
        if key in result and result[key] != binding:
            raise ValueError(f"authority binding identity collision: {document}")
        if key in old_owned and _binding_identity(old_owned[key]) != document:
            raise ValueError(f"authority binding ownership collision: {document}")
        result[key] = binding
        if is_owned:
            owned[key] = binding
    return (
        tuple(result[key] for key in sorted(result)),
        tuple(owned[key] for key in sorted(owned)),
    )


def _governing_layer_is_valid(
    child: FunctionalPyramidLayer, parent: FunctionalPyramidLayer
) -> bool:
    if child is FunctionalPyramidLayer.P0:
        return False
    if child is FunctionalPyramidLayer.P1:
        return parent is FunctionalPyramidLayer.P0
    if child is FunctionalPyramidLayer.P2S:
        return parent in (FunctionalPyramidLayer.P0, FunctionalPyramidLayer.P1)
    if child is FunctionalPyramidLayer.P2W:
        return parent in (
            FunctionalPyramidLayer.P0,
            FunctionalPyramidLayer.P1,
            FunctionalPyramidLayer.P2S,
        )
    if child is FunctionalPyramidLayer.P3:
        return parent in (
            FunctionalPyramidLayer.P0,
            FunctionalPyramidLayer.P1,
            FunctionalPyramidLayer.P2S,
            FunctionalPyramidLayer.P2W,
        )
    return parent in (
        FunctionalPyramidLayer.P0,
        FunctionalPyramidLayer.P1,
        FunctionalPyramidLayer.P2S,
        FunctionalPyramidLayer.P2W,
        FunctionalPyramidLayer.P3,
    )


def _governing_edge_is_valid(
    child: FunctionalDocumentPlacement,
    parent: FunctionalDocumentPlacement,
    regions: dict[FunctionalDocumentPlacement, CoverageRegion],
) -> bool:
    """Each explicitly named witness must intersect and have a valid layer."""
    return (
        _governing_layer_is_valid(child.document.layer, parent.document.layer)
        and child in regions
        and parent in regions
        and bool(coverage_intersection((regions[child],), (regions[parent],)))
    )


def _indexes(
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
) -> tuple[
    dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration],
    tuple[FunctionalPyramidFinding, ...],
]:
    by_placement: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration] = {}
    findings: list[FunctionalPyramidFinding] = []
    seen: set[FunctionalDocumentPlacement] = set()
    for repository_id, declaration in declarations:
        for entry in declaration.placements:
            placement = entry.placement
            if placement.declaring_repository_id != repository_id:
                findings.append(
                    _finding(
                        FunctionalPyramidFindingReason.INVALID_DECLARATION,
                        "placement owner does not match the repository-owned declaration",
                        "correct the declaration placement owner",
                        repository_id=repository_id,
                        placement=placement,
                    )
                )
                continue
            if placement in seen:
                by_placement.pop(placement, None)
                findings.append(
                    _finding(
                        FunctionalPyramidFindingReason.DUPLICATE_DOCUMENT_PLACEMENT,
                        "one placement identity is declared more than once",
                        "retain one canonical declaration for the placement identity",
                        repository_id=repository_id,
                        placement=placement,
                        directory=placement.scope,
                    )
                )
                continue
            seen.add(placement)
            by_placement[placement] = entry
    return by_placement, _ordered_findings(findings)


def project_functional_pyramid_findings(
    findings: tuple[FunctionalPyramidFinding, ...],
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
    roots: _collections_abc.Mapping[str, str],
) -> tuple[FunctionalPyramidPublicFinding, ...]:
    """Use exact declaration witnesses when projecting structural diagnostics."""
    index, _ = _indexes(declarations)
    return tuple(public_pyramid_finding(item, roots, index) for item in findings)


def _member_availability_findings(
    member_ids: frozenset[str],
    available_repositories: frozenset[str],
) -> tuple[FunctionalPyramidFinding, ...]:
    return tuple(
        _finding(
            FunctionalPyramidFindingReason.REPOSITORY_UNAVAILABLE,
            "active Functional Pyramid member is unavailable",
            "restore the named member repository",
            repository_id=repository_id,
        )
        for repository_id in sorted(member_ids)
        if repository_id not in available_repositories
    )


def _placement_graph_findings(
    index: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration],
    *,
    ambiguous: frozenset[FunctionalDocumentPlacement],
    member_ids: frozenset[str],
    available_repositories: frozenset[str],
    regions: dict[FunctionalDocumentPlacement, CoverageRegion],
) -> tuple[FunctionalPyramidFinding, ...]:
    findings: list[FunctionalPyramidFinding] = []
    for placement, declaration in index.items():
        document_repository = placement.document.repository_id
        if document_repository not in member_ids:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_DOCUMENT_REFERENCE,
                    "document reference targets a repository outside the Functional Pyramid instance",
                    "reference a canonical document owned by an instance member",
                    repository_id=document_repository,
                    placement=placement,
                )
            )
        elif document_repository not in available_repositories:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.REPOSITORY_UNAVAILABLE,
                    "document owner repository is unavailable",
                    "restore the named member repository",
                    repository_id=document_repository,
                    placement=placement,
                )
            )
        findings.extend(
            _governing_findings(
                placement,
                declaration,
                index=index,
                ambiguous=ambiguous,
                member_ids=member_ids,
                available_repositories=available_repositories,
                regions=regions,
            )
        )
    return tuple(findings)


def _governing_findings(
    placement: FunctionalDocumentPlacement,
    declaration: FunctionalDocumentDeclaration,
    *,
    index: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration],
    ambiguous: frozenset[FunctionalDocumentPlacement],
    member_ids: frozenset[str],
    available_repositories: frozenset[str],
    regions: dict[FunctionalDocumentPlacement, CoverageRegion],
) -> tuple[FunctionalPyramidFinding, ...]:
    findings: list[FunctionalPyramidFinding] = []
    if placement.document.layer is FunctionalPyramidLayer.P0:
        if declaration.governing_placements != ("ROOT",):
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_GOVERNING_EDGE,
                    "P0 placement must have exactly ROOT as its governing relationship",
                    "declare exactly ROOT for the P0 placement",
                    repository_id=placement.declaring_repository_id,
                    placement=placement,
                )
            )
    elif "ROOT" in declaration.governing_placements:
        findings.append(
            _finding(
                FunctionalPyramidFindingReason.INVALID_GOVERNING_EDGE,
                "only P0 placements may be governed directly by ROOT",
                "declare a permitted governing placement under FD-67",
                repository_id=placement.declaring_repository_id,
                placement=placement,
            )
        )

    parent_groups: dict[
        FunctionalDocumentIdentity, list[FunctionalDocumentPlacement]
    ] = {}
    for parent in declaration.governing_placements:
        if isinstance(parent, str):
            continue
        parent_groups.setdefault(parent.document.identity, []).append(parent)
        if parent.declaring_repository_id not in member_ids:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_DOCUMENT_REFERENCE,
                    "governing placement targets a repository outside the instance",
                    "correct the repository-qualified governing placement",
                    repository_id=parent.declaring_repository_id,
                    placement=placement,
                )
            )
        elif parent.declaring_repository_id not in available_repositories:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.REPOSITORY_UNAVAILABLE,
                    "governing placement member repository is unavailable",
                    "restore the named member repository",
                    repository_id=parent.declaring_repository_id,
                    placement=placement,
                )
            )
        elif parent not in index:
            duplicate = parent in ambiguous
            findings.append(
                _finding(
                    (
                        FunctionalPyramidFindingReason.DUPLICATE_DOCUMENT_PLACEMENT
                        if duplicate
                        else FunctionalPyramidFindingReason.UNKNOWN_DOCUMENT
                    ),
                    (
                        "required governing placement has conflicting declarations"
                        if duplicate
                        else "required governing placement is absent"
                    ),
                    (
                        "retain one canonical declaration for the governing placement"
                        if duplicate
                        else "correct or declare the exact governing placement"
                    ),
                    repository_id=parent.declaring_repository_id,
                    placement=placement,
                )
            )
        elif not _governing_edge_is_valid(placement, parent, regions):
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_GOVERNING_EDGE,
                    "governing placement is not admissible for the governed placement",
                    "declare a governing edge permitted by FD-67",
                    repository_id=placement.declaring_repository_id,
                    placement=placement,
                )
            )
    for parents in parent_groups.values():
        if not all(
            parent in index
            and parent.declaring_repository_id in available_repositories
            and _governing_edge_is_valid(placement, parent, regions)
            for parent in parents
        ):
            continue
        if not coverage_contains(
            tuple(regions[parent] for parent in parents), (regions[placement],)
        ):
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_GOVERNING_EDGE,
                    "governing document witnesses do not cover the governed branch",
                    "declare parent witnesses whose union contains the governed coverage",
                    repository_id=placement.declaring_repository_id,
                    placement=placement,
                )
            )
    return tuple(findings)


def _cycle_findings(
    index: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration],
    regions: dict[FunctionalDocumentPlacement, CoverageRegion],
) -> tuple[FunctionalPyramidFinding, ...]:
    cycle_nodes: set[FunctionalDocumentPlacement] = set()
    visiting: set[FunctionalDocumentPlacement] = set()
    visited: set[FunctionalDocumentPlacement] = set()

    def visit(
        node: FunctionalDocumentPlacement,
        stack: tuple[FunctionalDocumentPlacement, ...],
    ) -> None:
        if node in visiting:
            start = stack.index(node) if node in stack else 0
            cycle_nodes.update(stack[start:])
            cycle_nodes.add(node)
            return
        if node in visited:
            return
        visiting.add(node)
        entry = index.get(node)
        if entry is not None:
            for parent in entry.governing_placements:
                if (
                    not isinstance(parent, str)
                    and parent in index
                    and _governing_edge_is_valid(node, parent, regions)
                ):
                    visit(parent, stack + (node,))
        visiting.remove(node)
        visited.add(node)

    for placement in sorted(index, key=_placement_sort_key):
        visit(placement, ())
    return tuple(
        _finding(
            FunctionalPyramidFindingReason.DOCUMENT_CYCLE,
            "governing document placements form a cycle",
            "remove the cycle from the declaration graph",
            repository_id=placement.declaring_repository_id,
            placement=placement,
        )
        for placement in sorted(cycle_nodes, key=_placement_sort_key)
    )


def _source_set_findings(
    repository_id: str,
    declarations: tuple[FunctionalPyramidDeclaration, ...],
) -> tuple[FunctionalPyramidFinding, ...]:
    """Enforce S1-S5 source-set topology (FD-66/S-VALIDATE-01)."""
    findings: list[FunctionalPyramidFinding] = []
    source_ids = _collections.Counter(
        declaration.source_id for declaration in declarations
    )
    for declaration in declarations:
        if (count := source_ids[declaration.source_id]) > 1:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_DECLARATION,
                    f"declaration source identity {declaration.source_id!r} "
                    f"is declared {count} times in one declaring repository",
                    "retain one source identity per declaring repository",
                    repository_id=repository_id,
                    directory=declaration.scope,
                )
            )
    source_scopes = _collections.Counter(
        declaration.scope for declaration in declarations
    )
    for scope, count in sorted(source_scopes.items()):
        if count > 1:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_DECLARATION,
                    f"declaration source scope {scope!r} is declared {count} times",
                    "retain one declaration source per scope",
                    repository_id=repository_id,
                    directory=scope,
                )
            )
    repository_sources = tuple(
        declaration
        for declaration in declarations
        if declaration.kind is FunctionalPyramidSourceKind.REPOSITORY
    )
    if len(repository_sources) != 1:
        findings.append(
            _finding(
                FunctionalPyramidFindingReason.INVALID_DECLARATION,
                "a declaring repository must have exactly one repository-kind "
                f"source; observed {len(repository_sources)}",
                "declare exactly one repository-kind source at scope '.'",
                repository_id=repository_id,
            )
        )
    for declaration in declarations:
        if (
            declaration.kind is FunctionalPyramidSourceKind.REPOSITORY
            and declaration.scope != "."
        ):
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_DECLARATION,
                    "a repository-kind source must have scope '.'",
                    "move the repository-kind source to scope '.'",
                    repository_id=repository_id,
                    directory=declaration.scope,
                )
            )
        if (
            declaration.kind is FunctionalPyramidSourceKind.AREA
            and declaration.scope == "."
        ):
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.INVALID_DECLARATION,
                    "an area-kind source must have a non-root scope",
                    "declare the area source at its canonical directory scope",
                    repository_id=repository_id,
                    directory=declaration.scope,
                )
            )
    return tuple(findings)


def _source_local_findings(
    repository_id: str,
    declaration: FunctionalPyramidDeclaration,
) -> tuple[FunctionalPyramidFinding, ...]:
    """Enforce S6 (within source), S8, S9 and S10 for one source."""
    findings: list[FunctionalPyramidFinding] = []
    source_scope = declaration.scope
    for identity, count in sorted(
        _collections.Counter(declaration.documents).items(),
        key=lambda item: (item[0].repository_id, item[0].document_ref),
    ):
        if count > 1:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.DUPLICATE_DOCUMENT_SOURCE,
                    f"{identity.repository_id}:{identity.document_ref} is listed "
                    f"{count} times in source {declaration.source_id!r}",
                    "list the canonical document exactly once in the source",
                    repository_id=repository_id,
                    directory=source_scope,
                )
            )
    listed = set(declaration.documents)
    for entry in declaration.placements:
        placement = entry.placement
        identity = placement.document.identity
        if placement.scope != source_scope:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.DOCUMENT_SCOPE_MISMATCH,
                    f"{identity.repository_id}:{identity.document_ref} is placed at "
                    f"{placement.scope!r} but belongs to source "
                    f"{declaration.source_id!r} at {source_scope!r}",
                    "correct the placement scope or the declaration source",
                    repository_id=repository_id,
                    placement=placement,
                    directory=source_scope,
                )
            )
        if identity not in listed:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.UNLISTED_AREA_DOCUMENT,
                    f"{identity.repository_id}:{identity.document_ref} is placed in "
                    f"source {declaration.source_id!r} but is absent from its "
                    "document membership",
                    "list the document in the source or remove the placement",
                    repository_id=repository_id,
                    placement=placement,
                    directory=source_scope,
                )
            )
    placed_at_source_scope = {
        entry.placement.document.identity
        for entry in declaration.placements
        if entry.placement.scope == source_scope
    }
    for identity in sorted(
        listed, key=lambda item: (item.repository_id, item.document_ref)
    ):
        if identity not in placed_at_source_scope:
            findings.append(
                _finding(
                    FunctionalPyramidFindingReason.MISSING_AREA_DOCUMENT,
                    f"{identity.repository_id}:{identity.document_ref} is listed in "
                    f"source {declaration.source_id!r} but has no placement at "
                    f"{source_scope!r}",
                    "place the listed document at the source scope",
                    repository_id=repository_id,
                    directory=source_scope,
                )
            )
    return tuple(findings)


def _complete_membership_findings(
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
    roots: _collections_abc.Mapping[str, str],
    region_for: _collections_abc.Callable[
        [FunctionalDocumentDeclaration], CoverageRegion
    ],
) -> tuple[FunctionalPyramidFinding, ...]:
    """Inspect every branch before indexing; same-document disjoint reuse is valid."""
    by_identity: dict[
        FunctionalDocumentIdentity, list[FunctionalDocumentDeclaration]
    ] = {}
    for _, declaration in declarations:
        for entry in declaration.placements:
            by_identity.setdefault(entry.placement.document.identity, []).append(entry)
    findings: list[FunctionalPyramidFinding] = []
    for entries in by_identity.values():
        layers = {entry.placement.document.layer for entry in entries}
        if len(layers) > 1:
            findings.extend(
                _finding(
                    FunctionalPyramidFindingReason.DUPLICATE_DOCUMENT_LAYER,
                    "canonical document is placed at more than one layer",
                    "retain one authoritative layer for the document",
                    repository_id=entry.placement.declaring_repository_id,
                    placement=entry.placement,
                )
                for entry in entries
            )
        for index, entry in enumerate(entries):
            placement = entry.placement
            if placement.declaring_repository_id not in roots:
                continue
            region = region_for(entry)
            for other in entries[:index]:
                if (
                    placement == other.placement
                    or other.placement.declaring_repository_id not in roots
                ):
                    continue
                if _regions_overlap(region, region_for(other)):
                    findings.extend(
                        _finding(
                            FunctionalPyramidFindingReason.DUPLICATE_DOCUMENT_SCOPE,
                            "distinct branches of one document have overlapping coverage",
                            "declare disjoint effective coverage for one document",
                            repository_id=branch.declaring_repository_id,
                            placement=branch,
                        )
                        for branch in (placement, other.placement)
                    )
    return tuple(findings)


def _declaration_region(
    entry: FunctionalDocumentDeclaration,
    roots: _collections_abc.Mapping[str, str],
) -> CoverageRegion:
    placement = entry.placement
    return coverage_region(
        placement.declaring_repository_id,
        placement.scope,
        entry.excluded_subtrees,
        roots,
    )


def _owned_region(
    repository_id: str,
    roots: _collections_abc.Mapping[str, str],
) -> tuple[CoverageRegion, ...]:
    """The registered owner's extent excludes every independent descendant root."""
    region = coverage_region(repository_id, ".", (), roots)
    children = tuple(
        other
        for owner in roots
        if owner != repository_id
        and _qualified_contains(
            region[0], (other := coverage_region(owner, ".", (), roots))[0]
        )
    )
    return coverage_difference((region,), children)


def _uncovered_foundation(
    member_ids: frozenset[str],
    index: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration],
    regions: dict[FunctionalDocumentPlacement, CoverageRegion],
    roots: _collections_abc.Mapping[str, str],
) -> tuple[CoverageRegion, ...]:
    required = tuple(
        region
        for repository_id in member_ids
        if repository_id in roots
        for region in _owned_region(repository_id, roots)
    )
    foundation = tuple(
        regions[placement]
        for placement, entry in index.items()
        if placement in regions
        and placement.document.layer is FunctionalPyramidLayer.P0
        and entry.governing_placements == ("ROOT",)
    )
    return coverage_difference(required, foundation)


def _root_findings(
    member_ids: frozenset[str],
    uncovered: tuple[CoverageRegion, ...],
    roots: _collections_abc.Mapping[str, str],
) -> tuple[FunctionalPyramidFinding, ...]:
    """One missing-foundation finding per outermost participating root."""
    members = {
        owner: coverage_region(owner, ".", (), roots)
        for owner in member_ids
        if owner in roots
    }
    return tuple(
        _finding(
            FunctionalPyramidFindingReason.MISSING_ROOT_PLACEMENT,
            "foundational coverage does not contain the required participating extent",
            "declare applicable P0 coverage governed by ROOT for the missing region",
            repository_id=owner,
            directory=".",
        )
        for owner, region in sorted(members.items())
        if not any(
            other != owner and _qualified_contains(parent[0], region[0])
            for other, parent in members.items()
        )
        and coverage_intersection((region,), uncovered)
    )


@_dataclasses.dataclass(frozen=True)
class FunctionalPyramidStructure:
    index: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration]
    findings: tuple[FunctionalPyramidFinding, ...]
    regions: _Regions
    uncovered: tuple[CoverageRegion, ...]
    downstream: dict[
        FunctionalDocumentPlacement, tuple[FunctionalDocumentPlacement, ...]
    ]


def _structural_findings(
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
    *,
    member_ids: frozenset[str],
    available_repositories: frozenset[str],
    roots: _collections_abc.Mapping[str, str],
    declaration_findings: tuple[FunctionalPyramidFinding, ...] = (),
) -> FunctionalPyramidStructure:
    by_repository: dict[str, list[FunctionalPyramidDeclaration]] = {}
    for repository_id, declaration in declarations:
        by_repository.setdefault(repository_id, []).append(declaration)
    source_findings: list[FunctionalPyramidFinding] = []
    for repository_id in sorted(by_repository):
        repository_declarations = tuple(by_repository[repository_id])
        source_findings.extend(
            _source_set_findings(repository_id, repository_declarations)
        )
        for declaration in repository_declarations:
            source_findings.extend(_source_local_findings(repository_id, declaration))
    # Roots are fixed for this evaluation. Include exclusions in the key so
    # conflicting declarations keep their distinct coverage before indexing.
    qualified: dict[tuple[str, str, tuple[str, ...]], CoverageRegion] = {}

    def region_for(entry: FunctionalDocumentDeclaration) -> CoverageRegion:
        placement = entry.placement
        key = (
            placement.declaring_repository_id,
            placement.scope,
            entry.excluded_subtrees,
        )
        if key not in qualified:
            qualified[key] = _declaration_region(entry, roots)
        return qualified[key]

    source_findings.extend(
        _complete_membership_findings(declarations, roots, region_for)
    )
    index, duplicate_findings = _indexes(declarations)
    regions = {
        placement: region_for(entry)
        for placement, entry in index.items()
        if placement.declaring_repository_id in roots
    }
    findings = (
        *declaration_findings,
        *source_findings,
        *duplicate_findings,
        *_member_availability_findings(member_ids, available_repositories),
        *_placement_graph_findings(
            index,
            ambiguous=frozenset(
                item.placement
                for item in duplicate_findings
                if item.reason
                is FunctionalPyramidFindingReason.DUPLICATE_DOCUMENT_PLACEMENT
                and item.placement is not None
            ),
            member_ids=member_ids,
            available_repositories=available_repositories,
            regions=regions,
        ),
        *_cycle_findings(index, regions),
    )
    uncovered = _uncovered_foundation(member_ids, index, regions, roots)
    findings = (*findings, *_root_findings(member_ids, uncovered, roots))
    return FunctionalPyramidStructure(
        index,
        _ordered_findings(findings),
        regions,
        uncovered,
        _downstream(index, regions),
    )


def functional_pyramid_structure(
    members: tuple[FunctionalPyramidMemberView, ...],
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
    available_repositories: frozenset[str],
    roots: _collections_abc.Mapping[str, str],
    declaration_findings: tuple[FunctionalPyramidFinding, ...] = (),
) -> FunctionalPyramidStructure:
    return _structural_findings(
        declarations,
        member_ids=frozenset(member.repository_id for member in members),
        available_repositories=available_repositories,
        roots=roots,
        declaration_findings=declaration_findings,
    )


def evaluate_functional_pyramid_source_structure(
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
    declaration_findings: tuple[FunctionalPyramidFinding, ...] = (),
    *,
    roots: _collections_abc.Mapping[str, str],
) -> tuple[FunctionalPyramidFinding, ...]:
    """Pure structural validation over one declared source set (installer preflight)."""
    member_ids = frozenset(repository_id for repository_id, _ in declarations)
    return _structural_findings(
        declarations,
        member_ids=member_ids,
        available_repositories=member_ids,
        roots=roots,
        declaration_findings=declaration_findings,
    ).findings


def evaluate_functional_pyramid_health(
    members: tuple[FunctionalPyramidMemberView, ...],
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
    available_repositories: frozenset[str],
    declaration_findings: tuple[FunctionalPyramidFinding, ...] = (),
    *,
    roots: _collections_abc.Mapping[str, str],
) -> tuple[FunctionalPyramidHealth, tuple[FunctionalPyramidFinding, ...]]:
    """Evaluate current structural graph health without authority/support currency."""
    findings = functional_pyramid_structure(
        members, declarations, available_repositories, roots, declaration_findings
    ).findings
    return (
        (
            FunctionalPyramidHealth.VALID
            if not findings
            else FunctionalPyramidHealth.DEGRADED
        ),
        findings,
    )


def _directory_for_file(path: str) -> str:
    parent = _posixpath.dirname(path)
    return "." if parent in ("", ".") else normalize_directory_scope(parent)


# Each seed retains the exact semantic portion and point/subtree selection.
_Seed = tuple[str, bool, EvidenceScope | None]
_Regions = dict[FunctionalDocumentPlacement, CoverageRegion]


def _semantic_seeds(
    surface: SurfaceKey,
    semantic_scope: EvidenceScope,
    exact_files: frozenset[str],
) -> tuple[_Seed, ...]:
    if surface.kind is SurfaceKind.FILE:
        return ((_directory_for_file(surface.locator), False, semantic_scope),)
    if surface.kind is SurfaceKind.SYMBOL:
        owner = _containment.surface_file_locator(surface.locator)
        if owner is None:
            raise ValueError("SYMBOL surface has no canonical owning file")
        return ((_directory_for_file(owner), False, semantic_scope),)
    if not semantic_scope.paths and not semantic_scope.evidence_refs:
        return ((".", True, semantic_scope),)

    seeds: list[_Seed] = []
    known_files = exact_files | frozenset(
        ref.locator for ref in semantic_scope.evidence_refs
    )
    for path in semantic_scope.paths:
        owner = _containment.surface_file_locator(path)
        is_file = owner is not None or path in known_files
        directory = (
            _directory_for_file(owner or path)
            if is_file
            else normalize_directory_scope(path)
        )
        seeds.append((directory, not is_file, EvidenceScope(paths=(path,))))
    for ref in semantic_scope.evidence_refs:
        if ref.repository_id != surface.repository_id:
            raise ValueError("semantic scope crosses its owning repository")
        owner = _containment.surface_file_locator(ref.locator)
        seeds.append(
            (
                _directory_for_file(owner or ref.locator),
                False,
                EvidenceScope(evidence_refs=(ref,)),
            )
        )
    return tuple(seeds)


def _seed_extent(
    repository_id: str,
    seed: _Seed,
    roots: _collections_abc.Mapping[str, str],
) -> tuple[CoverageRegion, ...]:
    directory, subtree, _ = seed
    region = coverage_region(repository_id, directory, (), roots)
    if not subtree:
        return (region,)
    return coverage_intersection((region,), _owned_region(repository_id, roots))


def _selected_coverage(
    regions: tuple[CoverageRegion, ...],
    extent: tuple[CoverageRegion, ...],
    *,
    subtree: bool,
) -> tuple[CoverageRegion, ...]:
    if subtree:
        return coverage_intersection(regions, extent)
    return tuple(region for region in extent if coverage_point(regions, region[0]))


def _direct_selection(
    regions: _Regions,
    extent: tuple[CoverageRegion, ...],
    *,
    subtree: bool,
) -> tuple[FunctionalDocumentPlacement, ...]:
    """Select every applicable branch; governing edges never add membership."""
    return tuple(
        sorted(
            (
                placement
                for placement, region in regions.items()
                if _selected_coverage((region,), extent, subtree=subtree)
            ),
            key=_placement_sort_key,
        )
    )


def _downstream(
    index: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration],
    regions: _Regions,
) -> dict[FunctionalDocumentPlacement, tuple[FunctionalDocumentPlacement, ...]]:
    """Index valid reverse edges once per structure, independent of route selection."""
    children: dict[FunctionalDocumentPlacement, list[FunctionalDocumentPlacement]] = {}
    for child in sorted(index, key=_placement_sort_key):
        for parent in dict.fromkeys(index[child].governing_placements):
            if isinstance(parent, str):
                continue
            if _governing_edge_is_valid(child, parent, regions):
                children.setdefault(parent, []).append(child)
    return {parent: tuple(items) for parent, items in children.items()}


def _matches_selection(
    coverage: tuple[CoverageRegion, ...],
    extents: tuple[tuple[CoverageRegion, ...], ...],
    seeds: tuple[_Seed, ...],
) -> bool:
    return any(
        _selected_coverage(coverage, extent, subtree=seed[1])
        for seed, extent in zip(seeds, extents, strict=True)
    )


def _relevant_findings(
    findings: tuple[FunctionalPyramidFinding, ...],
    *,
    repository_id: str,
    selected: tuple[FunctionalDocumentPlacement, ...],
    index: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration],
    seeds: tuple[_Seed, ...],
    extents: tuple[tuple[CoverageRegion, ...], ...],
    uncovered: tuple[CoverageRegion, ...],
    roots: _collections_abc.Mapping[str, str],
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
) -> tuple[FunctionalPyramidFinding, ...]:
    required = set(selected)
    for placement in selected:
        required.update(
            parent
            for parent in index[placement].governing_placements
            if not isinstance(parent, str)
        )
    relevant_repositories = {repository_id}
    for placement in required:
        relevant_repositories.update(
            (placement.declaring_repository_id, placement.document.repository_id)
        )
    relevant: list[FunctionalPyramidFinding] = []
    for finding in findings:
        if finding.placement is not None:
            if finding.placement in selected or (
                finding.placement in required
                and finding.placement.declaring_repository_id not in roots
            ):
                relevant.append(finding)
                continue
            if finding.placement in index:
                continue
            # Excluded ambiguous placements retain every decoded coverage claim,
            # not whichever declaration happened to enter the index first.
            claims = tuple(
                _declaration_region(entry, roots)
                for _, declaration in declarations
                for entry in declaration.placements
                if entry.placement == finding.placement
                and entry.placement.declaring_repository_id in roots
            )
            if claims:
                if _matches_selection(claims, extents, seeds):
                    relevant.append(finding)
                continue
            # Undecodable branches retain only recoverable inclusion coordinates.
        owner = (
            finding.placement.declaring_repository_id
            if finding.placement is not None
            else finding.repository_id
        )
        scope = finding.directory or (
            finding.placement.scope if finding.placement is not None else "."
        )
        if finding.reason is FunctionalPyramidFindingReason.MISSING_ROOT_PLACEMENT:
            if owner is not None and owner in roots:
                missing = coverage_intersection(
                    uncovered, (coverage_region(owner, ".", (), roots),)
                )
                if _matches_selection(missing, extents, seeds):
                    relevant.append(finding)
            continue
        if owner is not None and owner in roots:
            source = coverage_region(owner, scope, (), roots)
            if _matches_selection((source,), extents, seeds):
                relevant.append(finding)
                continue
        if (
            owner in relevant_repositories
            and finding.directory is None
            and finding.placement is None
        ):
            relevant.append(finding)
    return _ordered_findings(relevant)


def _witness_key(
    placement: FunctionalDocumentPlacement,
) -> tuple[str, str, str, str]:
    return (
        placement.declaring_repository_id,
        placement.document.repository_id,
        placement.document.document_ref,
        placement.document.layer.value,
    )


def _region_payload(regions: tuple[CoverageRegion, ...]) -> list[object]:
    return [
        (
            (root.repository_id, root.path),
            [(hole.repository_id, hole.path) for hole in holes],
        )
        for root, holes in regions
    ]


def _region_key(item: CoverageRegion) -> tuple[str, str]:
    return item[0].repository_id, item[0].path


def _route_identity(
    *,
    repository_id: str,
    seeds: tuple[_Seed, ...],
    extents: tuple[tuple[CoverageRegion, ...], ...],
    selected: tuple[FunctionalDocumentPlacement, ...],
    index: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration],
    regions: _Regions,
    roots: _collections_abc.Mapping[str, str],
) -> FunctionalRouteIdentity:
    """Hash effective applicability, not raw declaration partitions or prose."""
    subtrees = coverage_union(
        tuple(
            region
            for seed, extent in zip(seeds, extents, strict=True)
            if seed[1]
            for region in extent
        )
    )
    points = tuple(
        sorted(
            {
                region
                for seed, extent in zip(seeds, extents, strict=True)
                if not seed[1]
                for region in extent
                if not coverage_point(subtrees, region[0])
            },
            key=_region_key,
        )
    )
    witnesses: dict[tuple[str, str, str, str], list[CoverageRegion]] = {}
    relationships: dict[
        tuple[tuple[str, str, str, str], tuple[str, ...]], list[CoverageRegion]
    ] = {}
    witness_points: dict[tuple[str, str, str, str], set[CoverageRegion]] = {}
    relationship_points: dict[
        tuple[tuple[str, str, str, str], tuple[str, ...]], set[CoverageRegion]
    ] = {}
    required_owners = {repository_id}
    for placement in selected:
        key = _witness_key(placement)
        required_owners.update(
            (placement.declaring_repository_id, placement.document.repository_id)
        )
        branch = (regions[placement],)
        effective = coverage_intersection(branch, subtrees)
        effective_points = _selected_coverage(branch, points, subtree=False)
        witnesses.setdefault(key, []).extend(effective)
        witness_points.setdefault(key, set()).update(effective_points)
        for parent in index[placement].governing_placements:
            if isinstance(parent, str):
                parent_key: tuple[str, ...] = ("ROOT",)
                parent_regions = effective
                parent_points = effective_points
            elif parent in regions:
                parent_key = _witness_key(parent)
                parent_regions = coverage_intersection(effective, (regions[parent],))
                parent_points = _selected_coverage(
                    (regions[parent],), effective_points, subtree=False
                )
                if not parent_regions and not parent_points:
                    continue
                required_owners.update(
                    (parent.declaring_repository_id, parent.document.repository_id)
                )
            else:
                continue
            edge = (key, parent_key)
            relationships.setdefault(edge, []).extend(parent_regions)
            relationship_points.setdefault(edge, set()).update(parent_points)
    payload = {
        "repository_id": repository_id,
        "subtrees": _region_payload(subtrees),
        "points": _region_payload(points),
        "bindings": [
            (owner, roots[owner]) for owner in sorted(required_owners) if owner in roots
        ],
        "witnesses": [
            (
                key,
                _region_payload(coverage_union(tuple(witnesses[key]))),
                _region_payload(tuple(sorted(witness_points[key], key=_region_key))),
            )
            for key in sorted(witnesses)
        ],
        "relationships": [
            (
                key,
                _region_payload(coverage_union(tuple(relationships[key]))),
                _region_payload(
                    tuple(sorted(relationship_points[key], key=_region_key))
                ),
            )
            for key in sorted(relationships)
        ],
    }
    return FunctionalRouteIdentity(
        _hashlib.sha256(
            _json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
    )


def _grouped_placements(
    selected: tuple[FunctionalDocumentPlacement, ...],
    index: dict[FunctionalDocumentPlacement, FunctionalDocumentDeclaration],
    roots: _collections_abc.Mapping[str, str],
) -> tuple[FunctionalPyramidPlacementView, ...]:
    grouped: dict[FunctionalDocumentIdentity, list[FunctionalDocumentDeclaration]] = {}
    for placement in selected:
        if (
            placement.declaring_repository_id in roots
            and placement.document.repository_id in roots
        ):
            grouped.setdefault(placement.document.identity, []).append(index[placement])
    # Conflicting authoritative layers have no unique document projection.
    # Their exact branches remain visible through structural findings.
    return tuple(
        public_pyramid_placement(tuple(entries), roots)
        for entries in sorted(
            grouped.values(),
            key=lambda entries: (
                _LAYER_RANK[entries[0].placement.document.layer],
                entries[0].placement.document.repository_id,
                entries[0].placement.document.document_ref,
            ),
        )
        if len({entry.placement.document.layer for entry in entries}) == 1
    )


@_dataclasses.dataclass(frozen=True)
class FunctionalRouteSelection:
    """FD-63/68 witnesses shared by scoped binding and route projection."""

    repository_id: str
    structure: FunctionalPyramidStructure
    seeds: tuple[_Seed, ...]
    selection: str | EvidenceScope
    roots: _collections_abc.Mapping[str, str]
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...]
    extents: tuple[tuple[CoverageRegion, ...], ...]
    provenance: tuple[FunctionalRouteProvenance, ...]
    selected: tuple[FunctionalDocumentPlacement, ...]


SelectionCache = dict[
    tuple[str, tuple[CoverageRegion, ...], bool],
    tuple[FunctionalDocumentPlacement, ...],
]


def select_functional_pyramid_route(
    *,
    structure: FunctionalPyramidStructure,
    target: FunctionalPyramidDirectorySelector | tuple[SurfaceKey, EvidenceScope],
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
    roots: _collections_abc.Mapping[str, str],
    exact_files: frozenset[str] = frozenset(),
    selection_cache: SelectionCache | None = None,
) -> FunctionalRouteSelection:
    """Resolve declaration coverage before the service reads document authorities."""
    selection: str | EvidenceScope
    seeds: tuple[_Seed, ...]
    if isinstance(target, FunctionalPyramidDirectorySelector):
        repository_id = target.repository_id
        selection = normalize_directory_scope(target.directory)
        seeds = ((selection, False, None),)
    else:
        surface, selection = target
        repository_id = surface.repository_id
        seeds = _semantic_seeds(surface, selection, exact_files)
    extents = tuple(_seed_extent(repository_id, seed, roots) for seed in seeds)

    def select(
        extent: tuple[CoverageRegion, ...], subtree: bool
    ) -> tuple[FunctionalDocumentPlacement, ...]:
        key = (repository_id, extent, subtree)
        if selection_cache is None:
            return _direct_selection(structure.regions, extent, subtree=subtree)
        if key not in selection_cache:
            selection_cache[key] = _direct_selection(
                structure.regions, extent, subtree=subtree
            )
        return selection_cache[key]

    provenance = tuple(
        FunctionalRouteProvenance(
            directory=seed[0],
            semantic_scope=seed[2],
            placements=select(extent, seed[1]),
        )
        for seed, extent in zip(seeds, extents, strict=True)
    )
    selected = tuple(
        sorted(
            {placement for portion in provenance for placement in portion.placements},
            key=_placement_sort_key,
        )
    )
    return FunctionalRouteSelection(
        repository_id=repository_id,
        structure=structure,
        seeds=seeds,
        selection=selection,
        roots=roots,
        declarations=declarations,
        extents=extents,
        provenance=provenance,
        selected=selected,
    )


def resolve_selected_route(
    route: FunctionalRouteSelection,
    *,
    pyramid_id: FunctionalPyramidId,
    version: FunctionalPyramidVersion,
    authority_bindings: dict[tuple[str, str], AuthorityBinding],
    authority_findings: tuple[FunctionalPyramidFinding, ...] = (),
) -> FunctionalPyramidResolution:
    """Project the exact selected branches with their current authority facts."""
    repository_id = route.repository_id
    selection = route.selection
    selected = route.selected
    index = route.structure.index
    roots = route.roots
    regions = route.structure.regions
    unresolved = _relevant_findings(
        route.structure.findings + authority_findings,
        repository_id=repository_id,
        selected=selected,
        index=index,
        seeds=route.seeds,
        extents=route.extents,
        uncovered=route.structure.uncovered,
        roots=roots,
        declarations=route.declarations,
    )
    routes = tuple(
        FunctionalDocumentRoute(
            placement=placement,
            authority=authority_bindings[
                (placement.document.repository_id, placement.document.document_ref)
            ],
            governing_placements=index[placement].governing_placements,
            downstream_placements=route.structure.downstream.get(placement, ()),
        )
        for placement in selected
        if (placement.document.repository_id, placement.document.document_ref)
        in authority_bindings
    )
    declared = tuple(
        layer
        for layer in _LAYER_ORDER
        if any(placement.document.layer is layer for placement in selected)
    )
    absent = tuple(layer for layer in _LAYER_ORDER if layer not in declared)
    directory_selection = (
        public_pyramid_path(repository_id, selection, roots)
        if isinstance(selection, str)
        else None
    )
    return FunctionalPyramidResolution(
        view=FunctionalPyramidView(
            pyramid_id=pyramid_id,
            version=version,
            status=(
                FunctionalPyramidRouteStatus.UNRESOLVED
                if unresolved
                else FunctionalPyramidRouteStatus.RESOLVED
            ),
            resolved_repository_id=repository_id if directory_selection else None,
            directory=directory_selection,
            semantic_scope=selection if isinstance(selection, EvidenceScope) else None,
            placements=_grouped_placements(selected, index, roots),
            unresolved=tuple(
                public_pyramid_finding(item, roots, index) for item in unresolved
            ),
            declared_layers=declared,
            absent_layers=absent,
        ),
        identity=_route_identity(
            repository_id=repository_id,
            seeds=route.seeds,
            extents=route.extents,
            selected=selected,
            index=index,
            regions=regions,
            roots=roots,
        ),
        routes=routes,
        provenance=route.provenance,
        findings=unresolved,
    )


def resolve_functional_pyramid_route(
    *,
    pyramid_id: FunctionalPyramidId,
    version: FunctionalPyramidVersion,
    members: tuple[FunctionalPyramidMemberView, ...],
    surface: SurfaceKey,
    semantic_scope: EvidenceScope,
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
    available_repositories: frozenset[str],
    authority_bindings: dict[tuple[str, str], AuthorityBinding],
    roots: _collections_abc.Mapping[str, str],
    declaration_findings: tuple[FunctionalPyramidFinding, ...] = (),
    exact_files: frozenset[str] = frozenset(),
) -> FunctionalPyramidResolution:
    """Resolve the exact effective semantic scope through document placements."""
    route = select_functional_pyramid_route(
        structure=functional_pyramid_structure(
            members, declarations, available_repositories, roots, declaration_findings
        ),
        target=(surface, semantic_scope),
        declarations=declarations,
        roots=roots,
        exact_files=exact_files,
    )
    return resolve_selected_route(
        route,
        pyramid_id=pyramid_id,
        version=version,
        authority_bindings=authority_bindings,
    )


def resolve_functional_pyramid_directory_route(
    *,
    pyramid_id: FunctionalPyramidId,
    version: FunctionalPyramidVersion,
    members: tuple[FunctionalPyramidMemberView, ...],
    repository_id: str,
    directory: str,
    declarations: tuple[tuple[str, FunctionalPyramidDeclaration], ...],
    available_repositories: frozenset[str],
    authority_bindings: dict[tuple[str, str], AuthorityBinding],
    roots: _collections_abc.Mapping[str, str],
    declaration_findings: tuple[FunctionalPyramidFinding, ...] = (),
) -> FunctionalPyramidResolution:
    """Resolve one exact directory as a point in the repository tree."""
    route = select_functional_pyramid_route(
        structure=functional_pyramid_structure(
            members, declarations, available_repositories, roots, declaration_findings
        ),
        target=FunctionalPyramidDirectorySelector(repository_id, directory),
        declarations=declarations,
        roots=roots,
    )
    return resolve_selected_route(
        route,
        pyramid_id=pyramid_id,
        version=version,
        authority_bindings=authority_bindings,
    )
