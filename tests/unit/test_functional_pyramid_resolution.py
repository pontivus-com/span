import unittest
from functools import partial
from unittest import mock

from span.core import functional_pyramid as fp
from span.core import model as m


def _evidence(repository_id: str, locator: str, identity: str) -> m.EvidenceRef:
    return m.EvidenceRef(
        evidence_id=m.EvidenceId(identity),
        repository_id=repository_id,
        source_kind=m.EvidenceSourceKind.DOCUMENTATION,
        locator=locator,
        revision_or_fingerprint="rev",
    )


def _authority(repository_id: str, locator: str, identity: str) -> m.AuthorityBinding:
    return m.AuthorityBinding(
        evidence_ref=_evidence(repository_id, locator, identity),
        authority_kind=m.AuthorityKind.REPOSITORY_RULE,
        status=m.AuthorityStatus.ACCEPTED,
    )


def _placement(
    declaring_repository_id: str,
    document_repository_id: str,
    locator: str,
    layer: m.FunctionalPyramidLayer,
    scope: str,
) -> m.FunctionalDocumentPlacement:
    return m.FunctionalDocumentPlacement(
        declaring_repository_id=declaring_repository_id,
        document=m.FunctionalDocumentRef(
            repository_id=document_repository_id,
            document_ref=locator,
            layer=layer,
        ),
        scope=scope,
    )


def _declaration(
    placement: m.FunctionalDocumentPlacement,
    *parents: m.FunctionalDocumentPlacement | str,
    excluded_subtrees: tuple[str, ...] = (),
) -> m.FunctionalDocumentDeclaration:
    return m.FunctionalDocumentDeclaration(
        placement=placement,
        governing_placements=tuple(parents),
        excluded_subtrees=excluded_subtrees,
    )


def _member(repository_id: str) -> m.FunctionalPyramidMemberView:
    return m.FunctionalPyramidMemberView(
        repository_id=repository_id,
        declaration_refs=(
            _evidence(repository_id, ".span/pyramid.json", f"decl-{repository_id}"),
        ),
    )


_Declarations = tuple[tuple[str, m.FunctionalPyramidDeclaration], ...]


def _declaration_sources(
    repository_id: str,
    entries: tuple[m.FunctionalDocumentDeclaration, ...],
) -> _Declarations:
    """Group test placements into one Version-4 source per declared scope."""
    grouped: dict[str, list[m.FunctionalDocumentDeclaration]] = {}
    for entry in entries:
        grouped.setdefault(entry.placement.scope, []).append(entry)
    grouped.setdefault(".", [])
    sources: list[tuple[str, m.FunctionalPyramidDeclaration]] = []
    for scope in sorted(grouped):
        scope_entries = tuple(grouped[scope])
        sources.append(
            (
                repository_id,
                m.FunctionalPyramidDeclaration(
                    version=4,
                    source_id=f"{repository_id}:{scope}",
                    kind=(
                        m.FunctionalPyramidSourceKind.REPOSITORY
                        if scope == "."
                        else m.FunctionalPyramidSourceKind.AREA
                    ),
                    scope=scope,
                    documents=tuple(
                        dict.fromkeys(
                            entry.placement.document.identity for entry in scope_entries
                        )
                    ),
                    placements=scope_entries,
                ),
            )
        )
    return tuple(sources)


class FunctionalPyramidResolutionTest(unittest.TestCase):
    def setUp(self) -> None:
        layer = m.FunctionalPyramidLayer
        self.p0, self.p1, self.p3, self.sibling = (
            _placement("repo-a", "repo-a", locator, level, scope)
            for locator, level, scope in (
                ("docs/foundation.md", layer.P0, "."),
                ("docs/product.md", layer.P1, "src"),
                ("docs/design.md", layer.P3, "src/service"),
                ("docs/ui.md", layer.P3, "ui"),
            )
        )
        self.declaration_entries = (
            _declaration(self.p0, "ROOT"),
            _declaration(self.p1, self.p0),
            _declaration(self.p3, self.p1),
            _declaration(self.sibling, self.p0),
        )
        self.declarations = _declaration_sources("repo-a", self.declaration_entries)
        self.authorities = {
            ("repo-a", p.document.document_ref): _authority(
                "repo-a", p.document.document_ref, identity
            )
            for p, identity in zip(
                (self.p0, self.p1, self.p3, self.sibling),
                ("a0", "a1", "a3", "aui"),
                strict=True,
            )
        }

    def _directory(
        self,
        directory: str,
        *,
        version: int = 1,
        members: tuple[str, ...] = ("repo-a",),
        declarations: _Declarations | None = None,
        authorities: dict[tuple[str, str], m.AuthorityBinding] | None = None,
        findings: tuple[m.FunctionalPyramidFinding, ...] = (),
    ) -> m.FunctionalPyramidResolution:
        return fp.resolve_functional_pyramid_directory_route(
            roots={"repo-a": "/repos/repo-a", "repo-b": "/repos/repo-b"},
            pyramid_id=m.FunctionalPyramidId("pyramid"),
            version=m.FunctionalPyramidVersion(version),
            members=tuple(_member(owner) for owner in members),
            repository_id="repo-a",
            directory=directory,
            declarations=self.declarations if declarations is None else declarations,
            available_repositories=frozenset(members),
            authority_bindings=self.authorities if authorities is None else authorities,
            declaration_findings=findings,
        )

    def _health(
        self, declarations: _Declarations
    ) -> tuple[m.FunctionalPyramidHealth, tuple[m.FunctionalPyramidFinding, ...]]:
        return fp.evaluate_functional_pyramid_health(
            (_member("repo-a"),),
            declarations,
            frozenset({"repo-a"}),
            roots={"repo-a": "/repos/repo-a", "repo-b": "/repos/repo-b"},
        )

    @staticmethod
    def _public(
        placement: m.FunctionalDocumentPlacement,
    ) -> m.FunctionalPyramidPlacementView:
        return m.FunctionalPyramidPlacementView(
            document_repository_id=placement.document.repository_id,
            layer=placement.document.layer,
            document=m.FunctionalPyramidPath(
                placement.document.repository_id, placement.document.document_ref
            ),
            coverage=(
                m.FunctionalPyramidCoverageView(
                    placement.declaring_repository_id,
                    m.FunctionalPyramidPath(
                        placement.declaring_repository_id, placement.scope
                    ),
                    (),
                ),
            ),
        )

    def test_resolution_reuses_qualified_coverage_only_within_one_call(self) -> None:
        extra = _placement(
            "repo-a", "repo-a", "another.md", m.FunctionalPyramidLayer.P1, "src"
        )
        declarations = _declaration_sources(
            "repo-a", (*self.declaration_entries, _declaration(extra, self.p0))
        )
        with (
            mock.patch.object(
                fp, "_declaration_region", wraps=fp._declaration_region
            ) as region,
            mock.patch.object(
                fp, "_uncovered_foundation", wraps=fp._uncovered_foundation
            ) as uncovered,
        ):
            for count in (1, 2):
                self._directory("src", declarations=declarations)
                self.assertEqual(
                    region.call_count, len(self.declaration_entries) * count
                )
                self.assertEqual(uncovered.call_count, count)

    def test_prefix_checks_match_partition_for_exclusions_and_nested_roots(
        self,
    ) -> None:
        roots = {"a": "/a", "nested": "/a/src/sub", "b": "/b"}
        regions = (
            fp.coverage_region("a", ".", (), roots),
            fp.coverage_region("a", "src", (), roots),
            fp.coverage_region("a", "src", ("src/sub",), roots),
            fp.coverage_region("a", "src2", (), roots),
            fp.coverage_region("nested", ".", ("deep",), roots),
            fp.coverage_region("nested", "deep", (), roots),
            fp.coverage_region("b", "src", (), roots),
        )
        for left in regions:
            for right in regions:
                with self.subTest(left=left, right=right):
                    self.assertEqual(
                        fp._regions_overlap(left, right),
                        bool(fp.coverage_intersection((left,), (right,))),
                    )
                    self.assertEqual(
                        fp.coverage_contains((left,), (right,)),
                        not fp.coverage_difference((right,), (left,)),
                    )

    def test_equivalent_branch_partitions_preserve_route_identity(self) -> None:
        roots = {"repo-a": "/repos/repo-a"}
        split = _placement(
            "repo-a",
            "repo-a",
            "docs/foundation.md",
            m.FunctionalPyramidLayer.P0,
            "src/legacy",
        )

        def resolve(
            entries: tuple[m.FunctionalDocumentDeclaration, ...],
        ) -> m.FunctionalPyramidResolution:
            return fp.resolve_functional_pyramid_route(
                roots=roots,
                pyramid_id=m.FunctionalPyramidId("pyramid"),
                version=m.FunctionalPyramidVersion(1),
                members=(_member("repo-a"),),
                surface=m.SurfaceKey("repo-a", m.SurfaceKind.DOMAIN, "domain"),
                semantic_scope=m.EvidenceScope(),
                declarations=_declaration_sources("repo-a", entries),
                available_repositories=frozenset({"repo-a"}),
                authority_bindings=self.authorities,
            )

        whole = resolve((_declaration(self.p0, "ROOT"),))
        branch = _declaration(self.p0, "ROOT", excluded_subtrees=("src/legacy",))
        partitioned = resolve((branch, _declaration(split, "ROOT")))
        self.assertEqual(partitioned.identity, whole.identity)
        self.assertEqual(
            partitioned.view.status, m.FunctionalPyramidRouteStatus.RESOLVED
        )
        self.assertEqual(len(partitioned.view.placements), 1)
        self.assertEqual(
            {w.scope.path for w in partitioned.view.placements[0].coverage},
            {".", "src/legacy"},
        )
        self.assertEqual(len(partitioned.routes), 2)
        incomplete = resolve((branch,))
        self.assertNotEqual(incomplete.identity, whole.identity)
        self.assertEqual(
            incomplete.view.status, m.FunctionalPyramidRouteStatus.UNRESOLVED
        )
        self.declarations = _declaration_sources("repo-a", (branch,))
        self.assertEqual(
            self._directory("src/current").view.status,
            m.FunctionalPyramidRouteStatus.RESOLVED,
        )
        self.assertEqual(
            self._directory("src/legacy").view.status,
            m.FunctionalPyramidRouteStatus.UNRESOLVED,
        )

    def test_root_totality_and_additive_ancestor_composition(self) -> None:
        root = self._directory(".").view
        self.assertEqual(root.placements, (self._public(self.p0),))
        nested = self._directory("src/service").view
        self.assertEqual(
            nested.placements,
            (self._public(self.p0), self._public(self.p1), self._public(self.p3)),
        )
        self.assertNotIn(self._public(self.sibling), nested.placements)
        self.assertEqual(
            nested.declared_layers,
            (
                m.FunctionalPyramidLayer.P0,
                m.FunctionalPyramidLayer.P1,
                m.FunctionalPyramidLayer.P3,
            ),
        )
        self.assertEqual(
            nested.absent_layers,
            (
                m.FunctionalPyramidLayer.P2S,
                m.FunctionalPyramidLayer.P2W,
                m.FunctionalPyramidLayer.P4,
            ),
        )
        self.assertEqual(nested.status, m.FunctionalPyramidRouteStatus.RESOLVED)

    def test_descendant_placement_does_not_apply_to_ancestor(self) -> None:
        src = self._directory("src").view
        self.assertEqual(src.placements, (self._public(self.p0), self._public(self.p1)))
        self.assertNotIn(self._public(self.p3), src.placements)

    def test_directory_without_own_placement_inherits_all_ancestors(self) -> None:
        leaf = self._directory("src/service/leaf").view
        self.assertEqual(
            leaf.placements,
            (self._public(self.p0), self._public(self.p1), self._public(self.p3)),
        )
        self.assertEqual(leaf.status, m.FunctionalPyramidRouteStatus.RESOLVED)

    def test_disconnected_placements_apply_only_at_their_declared_scopes(self) -> None:
        service = self._directory("src/service").view
        ui = self._directory("ui").view
        self.assertNotIn(self._public(self.sibling), service.placements)
        self.assertEqual(
            ui.placements, (self._public(self.p0), self._public(self.sibling))
        )

    def test_document_locator_never_infers_applicability(self) -> None:
        deceptive = _placement(
            "repo-a",
            "repo-a",
            "src/service/looks-governing.md",
            m.FunctionalPyramidLayer.P3,
            "ui",
        )
        declarations = _declaration_sources(
            "repo-a",
            (
                _declaration(self.p0, "ROOT"),
                _declaration(deceptive, self.p0),
            ),
        )
        authorities = {
            ("repo-a", "docs/foundation.md"): self.authorities[
                ("repo-a", "docs/foundation.md")
            ],
            ("repo-a", "src/service/looks-governing.md"): _authority(
                "repo-a",
                "src/service/looks-governing.md",
                "deceptive",
            ),
        }
        view = fp.resolve_functional_pyramid_route(
            roots={"repo-a": "/repos/repo-a", "repo-b": "/repos/repo-b"},
            pyramid_id=m.FunctionalPyramidId("pyramid"),
            version=m.FunctionalPyramidVersion(1),
            members=(_member("repo-a"),),
            surface=m.SurfaceKey(
                repository_id="repo-a",
                kind=m.SurfaceKind.FILE,
                locator="src/service/app.py",
            ),
            semantic_scope=m.EvidenceScope(paths=("src/service/app.py",)),
            declarations=declarations,
            available_repositories=frozenset({"repo-a"}),
            authority_bindings=authorities,
        ).view
        self.assertEqual(view.placements, (self._public(self.p0),))
        self.assertNotIn(self._public(deceptive), view.placements)

    def test_narrower_governing_scope_is_invalid(self) -> None:
        broad = _placement(
            "repo-a",
            "repo-a",
            "docs/broad.md",
            m.FunctionalPyramidLayer.P3,
            "src",
        )
        narrow_parent = _placement(
            "repo-a",
            "repo-a",
            "docs/narrow.md",
            m.FunctionalPyramidLayer.P1,
            "src/service",
        )
        declarations = _declaration_sources(
            "repo-a",
            (
                _declaration(self.p0, "ROOT"),
                _declaration(narrow_parent, self.p0),
                _declaration(broad, narrow_parent),
            ),
        )
        health, findings = self._health(declarations)
        self.assertEqual(health, m.FunctionalPyramidHealth.DEGRADED)
        self.assertIn(
            m.FunctionalPyramidFindingReason.INVALID_GOVERNING_EDGE,
            {finding.reason for finding in findings},
        )

    def test_missing_root_is_structural_health_finding(self) -> None:
        declarations = _declaration_sources("repo-a", (_declaration(self.p3, self.p1),))
        health, findings = self._health(declarations)
        self.assertEqual(health, m.FunctionalPyramidHealth.DEGRADED)
        self.assertIn(
            m.FunctionalPyramidFindingReason.MISSING_ROOT_PLACEMENT,
            {finding.reason for finding in findings},
        )

    def test_unaffected_route_can_resolve_while_health_is_degraded(self) -> None:
        unrelated = _placement(
            "repo-a",
            "repo-a",
            "docs/bad.md",
            m.FunctionalPyramidLayer.P3,
            "broken",
        )
        finding = m.FunctionalPyramidFinding(
            reason=m.FunctionalPyramidFindingReason.DOCUMENT_UNAVAILABLE,
            repository_id="repo-a",
            placement=unrelated,
            detail="bad document unavailable",
            recovery="restore it",
        )
        view = self._directory("src/service", findings=(finding,)).view
        self.assertEqual(view.status, m.FunctionalPyramidRouteStatus.RESOLVED)

    def test_multi_path_summary_is_union_not_intersection_or_last_path(self) -> None:
        resolution = fp.resolve_functional_pyramid_route(
            roots={"repo-a": "/repos/repo-a", "repo-b": "/repos/repo-b"},
            pyramid_id=m.FunctionalPyramidId("pyramid"),
            version=m.FunctionalPyramidVersion(1),
            members=(_member("repo-a"),),
            surface=m.SurfaceKey(
                repository_id="repo-a",
                kind=m.SurfaceKind.DOMAIN,
                locator="domain",
            ),
            semantic_scope=m.EvidenceScope(paths=("src/service", "ui")),
            declarations=self.declarations,
            available_repositories=frozenset({"repo-a"}),
            authority_bindings=self.authorities,
        )
        view = resolution.view
        self.assertEqual(
            view.placements,
            tuple(
                self._public(item) for item in (self.p0, self.p1, self.p3, self.sibling)
            ),
        )
        self.assertEqual(
            view.declared_layers,
            (
                m.FunctionalPyramidLayer.P0,
                m.FunctionalPyramidLayer.P1,
                m.FunctionalPyramidLayer.P3,
            ),
        )
        self.assertEqual(len(resolution.provenance), 2)
        self.assertEqual(
            tuple(item.directory for item in resolution.provenance),
            ("src/service", "ui"),
        )

    def test_repository_wide_semantic_scope_selects_all_placements(self) -> None:
        view = fp.resolve_functional_pyramid_route(
            roots={"repo-a": "/repos/repo-a", "repo-b": "/repos/repo-b"},
            pyramid_id=m.FunctionalPyramidId("pyramid"),
            version=m.FunctionalPyramidVersion(1),
            members=(_member("repo-a"),),
            surface=m.SurfaceKey(
                repository_id="repo-a",
                kind=m.SurfaceKind.DOMAIN,
                locator="domain",
            ),
            semantic_scope=m.EvidenceScope(),
            declarations=self.declarations,
            available_repositories=frozenset({"repo-a"}),
            authority_bindings=self.authorities,
        ).view
        self.assertEqual(
            set(view.placements),
            {self._public(item) for item in (self.p0, self.p1, self.p3, self.sibling)},
        )

    def test_unrelated_member_does_not_change_route_identity(self) -> None:
        first = self._directory("src/service").identity
        repo_b_root = _placement(
            "repo-b",
            "repo-b",
            "docs/foundation.md",
            m.FunctionalPyramidLayer.P0,
            ".",
        )
        repo_b_declarations = _declaration_sources(
            "repo-b", (_declaration(repo_b_root, "ROOT"),)
        )
        second = self._directory(
            "src/service",
            version=2,
            members=("repo-a", "repo-b"),
            declarations=(*self.declarations, *repo_b_declarations),
            authorities={
                **self.authorities,
                ("repo-b", "docs/foundation.md"): _authority(
                    "repo-b", "docs/foundation.md", "b0"
                ),
            },
        ).identity
        self.assertEqual(first, second)

    def test_material_applicability_change_changes_route_identity(self) -> None:
        first = self._directory("src/service").identity
        changed = _placement(
            "repo-a",
            "repo-a",
            "docs/extra.md",
            m.FunctionalPyramidLayer.P4,
            "src/service",
        )
        declarations = _declaration_sources(
            "repo-a",
            (*self.declaration_entries, _declaration(changed, self.p3)),
        )
        second = self._directory(
            "src/service",
            declarations=declarations,
            authorities={
                **self.authorities,
                ("repo-a", "docs/extra.md"): _authority(
                    "repo-a", "docs/extra.md", "a4"
                ),
            },
        ).identity
        self.assertNotEqual(first, second)

    def test_reused_structure_does_not_recheck_downstream_edges(self) -> None:
        roots = {"repo-a": "/repos/repo-a", "repo-b": "/repos/repo-b"}
        for valid in (True, False):
            with self.subTest(valid=valid):
                entries = list(self.declaration_entries)
                if not valid:
                    entries[2] = _declaration(self.p3, self.sibling)
                declarations = _declaration_sources("repo-a", tuple(entries))
                structure = fp.functional_pyramid_structure(
                    (_member("repo-a"),), declarations, frozenset({"repo-a"}), roots
                )
                expected = self._directory("src/service", declarations=declarations)
                self.assertEqual(bool(expected.findings), not valid)
                with mock.patch.object(
                    fp,
                    "_governing_edge_is_valid",
                    side_effect=AssertionError("edge recheck"),
                ):
                    for _ in range(2):
                        route = fp.select_functional_pyramid_route(
                            structure=structure,
                            target=m.FunctionalPyramidDirectorySelector(
                                "repo-a", "src/service"
                            ),
                            declarations=declarations,
                            roots=roots,
                        )
                        actual = fp.resolve_selected_route(
                            route,
                            pyramid_id=m.FunctionalPyramidId("pyramid"),
                            version=m.FunctionalPyramidVersion(1),
                            authority_bindings=self.authorities,
                        )
                        self.assertEqual(actual, expected)
                        self.assertEqual(
                            {
                                item.placement: item.downstream_placements
                                for item in actual.routes
                            },
                            {
                                self.p0: (self.p1, self.sibling),
                                self.p1: (self.p3,) if valid else (),
                                self.p3: (),
                            },
                        )

    def test_authority_currency_does_not_change_route_identity_or_health(self) -> None:
        first_resolution = self._directory("src/service")
        draft = dict(self.authorities)
        draft[("repo-a", "docs/design.md")] = m.AuthorityBinding(
            evidence_ref=_evidence("repo-a", "docs/design.md", "a3-draft"),
            authority_kind=m.AuthorityKind.REPOSITORY_RULE,
            status=m.AuthorityStatus.DRAFT,
        )
        second_resolution = self._directory("src/service", authorities=draft)
        self.assertEqual(first_resolution.identity, second_resolution.identity)
        self.assertEqual(
            first_resolution.view.status, m.FunctionalPyramidRouteStatus.RESOLVED
        )
        self.assertEqual(
            second_resolution.view.status, m.FunctionalPyramidRouteStatus.RESOLVED
        )
        health, findings = self._health(self.declarations)
        self.assertEqual(health, m.FunctionalPyramidHealth.VALID)
        self.assertEqual(findings, ())

    def test_explicit_p2w_to_p2s_governing_edge_is_valid(self) -> None:
        p2s = _placement(
            "repo-a",
            "repo-a",
            "docs/shared-contract.md",
            m.FunctionalPyramidLayer.P2S,
            "src",
        )
        p2w = _placement(
            "repo-a",
            "repo-a",
            "docs/workflow-contract.md",
            m.FunctionalPyramidLayer.P2W,
            "src/service",
        )
        declarations = _declaration_sources(
            "repo-a",
            (
                _declaration(self.p0, "ROOT"),
                _declaration(p2s, self.p0),
                _declaration(p2w, p2s),
            ),
        )
        health, findings = self._health(declarations)
        self.assertEqual(health, m.FunctionalPyramidHealth.VALID)
        self.assertEqual(findings, ())

    def test_reverse_p2s_to_p2w_governing_edge_is_invalid(self) -> None:
        p2s = _placement(
            "repo-a",
            "repo-a",
            "docs/shared-contract.md",
            m.FunctionalPyramidLayer.P2S,
            "src/service",
        )
        p2w = _placement(
            "repo-a",
            "repo-a",
            "docs/workflow-contract.md",
            m.FunctionalPyramidLayer.P2W,
            "src",
        )
        declarations = _declaration_sources(
            "repo-a",
            (
                _declaration(self.p0, "ROOT"),
                _declaration(p2w, self.p0),
                _declaration(p2s, p2w),
            ),
        )
        _, findings = self._health(declarations)
        self.assertIn(
            m.FunctionalPyramidFindingReason.INVALID_GOVERNING_EDGE,
            {finding.reason for finding in findings},
        )

    def test_same_contract_sublayer_governing_edges_are_invalid(self) -> None:
        for layer in (m.FunctionalPyramidLayer.P2S, m.FunctionalPyramidLayer.P2W):
            with self.subTest(layer=layer):
                parent = _placement(
                    "repo-a",
                    "repo-a",
                    "docs/parent-contract.md",
                    layer,
                    "src",
                )
                child = _placement(
                    "repo-a",
                    "repo-a",
                    "docs/child-contract.md",
                    layer,
                    "src/service",
                )
                declarations = _declaration_sources(
                    "repo-a",
                    (
                        _declaration(self.p0, "ROOT"),
                        _declaration(parent, self.p0),
                        _declaration(child, parent),
                    ),
                )
                _, findings = self._health(declarations)
                self.assertIn(
                    m.FunctionalPyramidFindingReason.INVALID_GOVERNING_EDGE,
                    {finding.reason for finding in findings},
                )

    def test_route_identity_tracks_applicability_not_pyramid_version(self) -> None:
        first = self._directory("src/service").identity
        second = self._directory("src/service", version=2).identity
        self.assertEqual(first, second)


class FunctionalPyramidSinglePyramidSelectionTest(unittest.TestCase):
    """Nested members inherit all applicable authority without scope override."""

    @staticmethod
    def _resolve(
        declarations: tuple[tuple[str, m.FunctionalPyramidDeclaration], ...],
        authorities: dict[tuple[str, str], m.AuthorityBinding],
        *,
        directory: str,
    ) -> m.FunctionalPyramidView:
        return fp.resolve_functional_pyramid_directory_route(
            roots={"parent": "/repos/parent", "child": "/repos/parent/child"},
            pyramid_id=m.FunctionalPyramidId("pyramid"),
            version=m.FunctionalPyramidVersion(1),
            members=(_member("parent"), _member("child")),
            repository_id="child",
            directory=directory,
            declarations=declarations,
            available_repositories=frozenset({"parent", "child"}),
            authority_bindings=authorities,
        ).view

    @staticmethod
    def _p0(repository_id: str, locator: str, scope: str):
        return _placement(
            repository_id, repository_id, locator, m.FunctionalPyramidLayer.P0, scope
        )

    def test_local_and_enclosing_coverage_are_both_selected(self) -> None:
        parent = self._p0("parent", "docs/principles.md", ".")
        broad = self._p0("child", "docs/broad.md", "area")
        narrow = self._p0("child", "docs/narrow.md", "area/nested")
        entries = (parent, broad, narrow)
        authorities = {
            (p.document.repository_id, p.document.document_ref): _authority(
                p.document.repository_id,
                p.document.document_ref,
                p.document.document_ref,
            )
            for p in entries
        }
        declarations = _declaration_sources(
            "parent", (_declaration(parent, "ROOT"),)
        ) + _declaration_sources(
            "child", tuple(_declaration(p, "ROOT") for p in entries[1:])
        )
        for directory, paths in (
            ("area/sub", {"docs/principles.md", "child/docs/broad.md"}),
            (
                "area/nested/deep",
                {"docs/principles.md", "child/docs/broad.md", "child/docs/narrow.md"},
            ),
        ):
            with self.subTest(directory=directory):
                view = self._resolve(declarations, authorities, directory=directory)
                self.assertEqual(
                    {item.document.path for item in view.placements}, paths
                )
                self.assertEqual(view.status, m.FunctionalPyramidRouteStatus.RESOLVED)
                child = next(
                    item
                    for item in view.placements
                    if item.document.path == "child/docs/broad.md"
                )
                self.assertEqual(child.document_repository_id, "child")
                self.assertEqual(child.document.repository_id, "parent")
                self.assertEqual(child.coverage[0].declaring_repository_id, "child")
                self.assertEqual(
                    child.coverage[0].scope,
                    m.FunctionalPyramidPath("parent", "child/area"),
                )

    def test_qualified_parent_witness_union_and_owner_extent(self) -> None:
        parent = self._p0("parent", "docs/principles.md", ".")
        child = _placement(
            "child", "parent", "docs/principles.md", parent.document.layer, "."
        )
        rule = _placement(
            "parent", "parent", "docs/rule.md", m.FunctionalPyramidLayer.P1, "."
        )
        local = self._p0("child", "docs/local.md", "area")
        authorities = {
            (doc.repository_id, doc.document_ref): _authority(
                doc.repository_id, doc.document_ref, doc.document_ref
            )
            for doc in (parent.document, rule.document, local.document)
        }
        roots = {"parent": "/repos/parent", "child": "/repos/parent/child"}
        members = (_member("parent"), _member("child"))
        for complete in (True, False):
            with self.subTest(complete=complete):
                parents = (parent, child) if complete else (parent,)
                declarations = _declaration_sources(
                    "parent",
                    (
                        _declaration(parent, "ROOT", excluded_subtrees=("child",)),
                        _declaration(rule, *parents),
                    ),
                ) + _declaration_sources(
                    "child", (_declaration(child, "ROOT"), _declaration(local, "ROOT"))
                )
                health, findings = fp.evaluate_functional_pyramid_health(
                    members, declarations, frozenset(roots), roots=roots
                )
                self.assertEqual(health is m.FunctionalPyramidHealth.VALID, complete)
                self.assertEqual(
                    {item.reason for item in findings},
                    (
                        set()
                        if complete
                        else {m.FunctionalPyramidFindingReason.INVALID_GOVERNING_EDGE}
                    ),
                )
                if not complete:
                    continue
                for owner in roots:
                    view = fp.resolve_functional_pyramid_route(
                        roots=roots,
                        pyramid_id=m.FunctionalPyramidId("pyramid"),
                        version=m.FunctionalPyramidVersion(1),
                        members=members,
                        surface=m.SurfaceKey(owner, m.SurfaceKind.DOMAIN, "domain"),
                        semantic_scope=m.EvidenceScope(),
                        declarations=declarations,
                        available_repositories=frozenset(roots),
                        authority_bindings=authorities,
                    ).view
                    expected = {"docs/principles.md", "docs/rule.md"}
                    if owner == "child":
                        expected.add("child/docs/local.md")
                    self.assertEqual(
                        view.status, m.FunctionalPyramidRouteStatus.RESOLVED
                    )
                    self.assertEqual(
                        {item.document.path for item in view.placements}, expected
                    )
                    shared = next(
                        item
                        for item in view.placements
                        if item.document.path == "docs/principles.md"
                    )
                    self.assertEqual(shared.document_repository_id, "parent")
                    self.assertEqual(shared.document.repository_id, "parent")
                    self.assertEqual(
                        {
                            (
                                witness.declaring_repository_id,
                                witness.scope.repository_id,
                                witness.scope.path,
                                tuple(hole.path for hole in witness.excluded_subtrees),
                            )
                            for witness in shared.coverage
                        },
                        (
                            {("child", "parent", "child", ())}
                            if owner == "child"
                            else {("parent", "parent", ".", ("child",))}
                        ),
                    )

    def test_parent_pyramid_is_returned_when_member_has_none(self) -> None:
        parent = self._p0("parent", "docs/principles.md", ".")
        members = (_member("parent"), _member("child"))
        available = frozenset({"parent", "child"})
        doc = "docs/principles.md"
        authorities = {("parent", doc): _authority("parent", doc, "p0")}
        resolve = partial(
            fp.resolve_functional_pyramid_route,
            pyramid_id=m.FunctionalPyramidId("pyramid"),
            version=m.FunctionalPyramidVersion(1),
            members=members,
            available_repositories=available,
            authority_bindings=authorities,
        )
        for bridge in (False, True):
            child_path = "bridge/child" if bridge else "child"
            roots = {"parent": "/repos/parent", "child": "/repos/parent/" + child_path}
            if bridge:
                roots["bridge"] = "/repos/parent/bridge"
            for excluded in ((), (child_path.split("/")[0],)):
                with self.subTest(bridge=bridge, excluded=excluded):
                    entry = _declaration(parent, "ROOT", excluded_subtrees=excluded)
                    declarations = _declaration_sources(
                        "parent", (entry,)
                    ) + _declaration_sources("child", ())
                    health, findings = fp.evaluate_functional_pyramid_health(
                        members, declarations, available, roots=roots
                    )
                    self.assertEqual(
                        health is m.FunctionalPyramidHealth.VALID, not excluded
                    )
                    self.assertEqual(
                        {item.reason.value for item in findings},
                        {"MISSING_ROOT_PLACEMENT"} if excluded else set(),
                    )
                    if not bridge and not excluded:
                        point = self._resolve(
                            declarations, authorities, directory="empty/deep"
                        )
                        self.assertEqual(
                            point.status, m.FunctionalPyramidRouteStatus.RESOLVED
                        )
                        self.assertEqual(point.placements[0].document.path, doc)
                    for owner in available:
                        view = resolve(
                            roots=roots,
                            surface=m.SurfaceKey(owner, m.SurfaceKind.DOMAIN, "domain"),
                            semantic_scope=m.EvidenceScope(),
                            declarations=declarations,
                        ).view
                        missing = bool(excluded) and owner == "child"
                        self.assertEqual(
                            {item.reason.value for item in view.unresolved},
                            {"DOCUMENT_SET_INCOMPLETE"} if missing else set(),
                        )
                        self.assertEqual(
                            {item.document.path for item in view.placements},
                            set() if missing else {"docs/principles.md"},
                        )
                        self.assertEqual(
                            view.status is m.FunctionalPyramidRouteStatus.UNRESOLVED,
                            missing,
                        )
                        if not missing:
                            (placement,) = view.placements
                            self.assertEqual(
                                placement.coverage[0].declaring_repository_id, "parent"
                            )


if __name__ == "__main__":
    unittest.main()
