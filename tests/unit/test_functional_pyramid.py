import json
import unittest

from span.core import functional_pyramid as fp
from span.core import model as m


def _doc(
    repository_id: str,
    locator: str,
    layer: m.FunctionalPyramidLayer,
) -> dict[str, object]:
    return {
        "repository_id": repository_id,
        "document_ref": locator,
        "layer": layer.value,
    }


class FunctionalDirectoryScopeTest(unittest.TestCase):
    def test_root_and_canonical_relative_scopes_are_valid(self) -> None:
        self.assertEqual(fp.normalize_directory_scope("."), ".")
        self.assertEqual(fp.normalize_directory_scope("src"), "src")
        self.assertEqual(fp.normalize_directory_scope("src/service"), "src/service")

    def test_noncanonical_scopes_are_rejected(self) -> None:
        for value in (
            "",
            "/src",
            "src/",
            "src//service",
            "./src",
            "src/./service",
            "src/../service",
            r"src\service",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                fp.normalize_directory_scope(value)

    def test_containment_and_intersection_are_directionally_correct(self) -> None:
        self.assertTrue(fp.directory_scope_contains(".", "src/service"))
        self.assertTrue(fp.directory_scope_contains("src", "src/service"))
        self.assertFalse(fp.directory_scope_contains("src/service", "src"))
        self.assertTrue(fp.directory_scope_intersects("src/service", "src"))
        self.assertFalse(fp.directory_scope_intersects("src", "docs"))


class QualifiedCoverageTest(unittest.TestCase):
    def test_coverage_union_difference_and_intersection(self) -> None:
        roots = {
            "parent": "/work/main",
            "child": "/work/main/src/child",
            "unrelated": "/other",
        }
        parent = fp.coverage_region("parent", "src", ("src/child",), roots)
        child = fp.coverage_region("child", ".", ("legacy",), roots)
        legacy = fp.coverage_region("child", "legacy", (), roots)
        whole = fp.coverage_region("parent", "src", (), roots)
        unrelated = fp.coverage_region("unrelated", "src", (), roots)
        self.assertEqual(fp.coverage_union((child, parent, legacy, child)), (whole,))
        self.assertEqual(fp.coverage_difference((whole,), (child,)), (parent, legacy))
        self.assertEqual(fp.coverage_intersection((parent,), (child,)), ())
        self.assertEqual(fp.coverage_intersection((whole,), (child,)), (child,))
        self.assertEqual(fp.coverage_intersection((whole,), (unrelated,)), ())
        self.assertTrue(fp.coverage_contains((parent, child, legacy), (whole,)))
        self.assertFalse(fp.coverage_contains((parent, child), (whole,)))
        self.assertEqual(fp.coverage_difference((whole,), (parent, child)), (legacy,))

    def test_point_membership_is_not_subtree_membership(self) -> None:
        roots = {"r": "/work"}
        coverage = (
            fp.coverage_region("r", "src", ("src/legacy",), roots),
            fp.coverage_region("r", "src/legacy/new", (), roots),
        )
        expected = {
            ".": False,
            "src": True,
            "src2": False,
            "src/current": True,
            "src/legacy": False,
            "src/legacy/old": False,
            "src/legacy/new": True,
            "src/legacy/new/sub": True,
        }
        for path, included in expected.items():
            with self.subTest(path=path):
                self.assertEqual(
                    fp.coverage_point(coverage, m.FunctionalPyramidPath("r", path)),
                    included,
                )
        self.assertEqual(fp.coverage_union(coverage), coverage)
        self.assertFalse(
            fp.coverage_point(coverage, m.FunctionalPyramidPath("other", "src"))
        )

    def test_invalid_exclusions_are_not_normalized_away(self) -> None:
        for exclusions in (
            ("src",),
            (".",),
            ("src-other",),
            ("src/a", "src/a"),
            ("src/a/b", "src/a"),
            ("src/../other",),
        ):
            with self.subTest(exclusions=exclusions), self.assertRaises(ValueError):
                fp.coverage_region("r", "src", exclusions, {"r": "/work"})


class FunctionalPyramidCarrierTest(unittest.TestCase):
    def test_retired_model_is_absent_from_public_carriers(self) -> None:
        retired = {
            "FunctionalScope",
            "FunctionalScopeRelation",
            "FunctionalPyramidCoverage",
            "FunctionalRuleDeclaration",
            "FunctionalRuleRoute",
            "FunctionalContextDeclaration",
            "FunctionalContextRoute",
            "FunctionalGraphRef",
        }
        self.assertTrue(retired.isdisjoint(set(m.__all__)))

    def test_closed_finding_vocabularies_match_beta5_contract(self) -> None:
        self.assertEqual(
            {reason.value for reason in m.FunctionalPyramidFindingReason},
            {
                "INVALID_DECLARATION",
                "INVALID_PLACEMENT_SCOPE",
                "DUPLICATE_DOCUMENT_PLACEMENT",
                "DUPLICATE_DOCUMENT_SOURCE",
                "DUPLICATE_DOCUMENT_LAYER",
                "DUPLICATE_DOCUMENT_SCOPE",
                "DOCUMENT_SCOPE_MISMATCH",
                "MISSING_AREA_DOCUMENT",
                "UNLISTED_AREA_DOCUMENT",
                "INVALID_DOCUMENT_REFERENCE",
                "MISSING_DOCUMENT_AUTHORITY",
                "AMBIGUOUS_DOCUMENT_AUTHORITY",
                "NONCANONICAL_DOCUMENT_AUTHORITY",
                "DOCUMENT_UNAVAILABLE",
                "UNKNOWN_DOCUMENT",
                "DOCUMENT_CYCLE",
                "INVALID_GOVERNING_EDGE",
                "UNRESOLVED_DOCUMENT_PARENT",
                "REPOSITORY_UNAVAILABLE",
                "MISSING_ROOT_PLACEMENT",
            },
        )
        self.assertEqual(
            {reason.value for reason in m.FunctionalPyramidValidationReason},
            {
                "UNREGISTERED_MEMBER",
                "DUPLICATE_MEMBER",
                "MEMBER_ALREADY_ACTIVE",
                "UNKNOWN_PYRAMID",
                "STALE_PYRAMID_VERSION",
                "MISSING_DECLARATION_SOURCE",
                "INVALID_DECLARATION_SOURCE",
            },
        )

    def test_public_governance_findings_exclude_internal_diagnostics(self) -> None:
        from span.core.schema import schema_for_result, to_wire_root

        for reason in m.FunctionalPyramidFindingReason:
            finding = m.public_pyramid_finding(
                m.FunctionalPyramidFinding(
                    reason=reason,
                    detail="internal secret.json",
                    recovery="secret.json",
                    declaration_locator="secret.json",
                ),
                {},
                {},
            )
            payload = json.dumps(to_wire_root(type(finding), m.to_canonical(finding)))
            self.assertNotIn("declaration_locator", payload)
            self.assertNotIn("secret.json", payload)
            self.assertIn(finding.reason, tuple(m.FunctionalPyramidPublicReason))
        for carrier in (
            m.FunctionalPyramidView,
            m.FunctionalPyramidStatus,
            m.FunctionalPyramidCandidate,
        ):
            schema = json.dumps(schema_for_result(carrier))
            self.assertNotIn("declaration_locator", schema)
            self.assertNotIn("INVALID_PLACEMENT_SCOPE", schema)
            self.assertNotIn("INVALID_DECLARATION_SOURCE", schema)

    def test_public_validation_and_graph_findings_have_exact_distinct_shapes(self):
        from span.core.schema import schema_for_result, to_wire_root

        candidate = schema_for_result(m.FunctionalPyramidCandidate)["$defs"]
        validation = candidate["FunctionalPyramidValidationFinding"]["properties"]
        graph = candidate["FunctionalPyramidPublicFinding"]["properties"]
        self.assertEqual(
            set(validation),
            {
                "reason",
                "detail",
                "recovery",
                "repository_id",
                "pyramid_id",
                "directory",
                "expected_version",
                "current_version",
            },
        )
        self.assertEqual(
            set(graph),
            {"reason", "detail", "recovery", "repository_id", "directory", "placement"},
        )
        for reason in m.FunctionalPyramidValidationReason:
            issue = m.FunctionalPyramidValidationIssue(
                reason=reason,
                detail="validation detail",
                recovery="validation recovery",
                repository_id="repo-a",
                declaration_locator="private.json",
                directory="src",
                expected_version=m.FunctionalPyramidVersion(1),
                current_version=m.FunctionalPyramidVersion(2),
            )
            result = m.public_pyramid_validation_finding(issue, {"repo-a": "/repo-a"})
            self.assertEqual(result.directory, m.FunctionalPyramidPath("repo-a", "src"))
            self.assertEqual(result.expected_version, issue.expected_version)
            self.assertEqual(result.current_version, issue.current_version)
            self.assertIn(result.reason.value, validation["reason"]["enum"])
            wire = to_wire_root(type(result), m.to_canonical(result))
            self.assertNotIn("private.json", json.dumps(wire))
            self.assertEqual(
                m.from_canonical(type(result), m.to_canonical(result)), result
            )
        self.assertEqual(
            set(validation["reason"]["enum"]),
            {
                "DECLARATION_INVALID",
                "UNREGISTERED_MEMBER",
                "DUPLICATE_MEMBER",
                "MEMBER_ALREADY_ACTIVE",
                "UNKNOWN_PYRAMID",
                "STALE_PYRAMID_VERSION",
            },
        )

    def test_document_placement_identity_includes_scope_and_layer(self) -> None:
        ref = m.FunctionalDocumentRef(
            repository_id="repo-a",
            document_ref="docs/foundation.md",
            layer=m.FunctionalPyramidLayer.P0,
        )
        root = m.FunctionalDocumentPlacement("repo-a", ref, ".")
        local = m.FunctionalDocumentPlacement("repo-a", ref, "src")
        self.assertNotEqual(root, local)

    def test_view_requires_one_selection_and_complete_layer_partition(self) -> None:
        with self.assertRaises(ValueError):
            m.FunctionalPyramidView(
                pyramid_id=m.FunctionalPyramidId("p"),
                version=m.FunctionalPyramidVersion(1),
                status=m.FunctionalPyramidRouteStatus.RESOLVED,
                resolved_repository_id="repo-a",
                directory=m.FunctionalPyramidPath("repo-a", "."),
                semantic_scope=m.EvidenceScope(),
                placements=(),
                declared_layers=(),
                absent_layers=tuple(m.FunctionalPyramidLayer),
            )


class FunctionalPyramidVersion4DecodeTest(unittest.TestCase):
    def test_bootstrap_is_version2_only(self) -> None:
        bootstrap = fp.decode_functional_pyramid_bootstrap(
            json.dumps(
                {
                    "version": 2,
                    "declaration_sources": [{"locator": ".span/pyramid.json"}],
                }
            )
        )
        self.assertEqual(bootstrap.version, 2)
        with self.assertRaises(ValueError):
            fp.decode_functional_pyramid_bootstrap(
                json.dumps(
                    {
                        "version": 1,
                        "declaration_sources": [{"locator": ".span/pyramid.json"}],
                    }
                )
            )

    @staticmethod
    def _baseline() -> dict[str, object]:
        return {
            "version": 4,
            "source_id": "repo-a:repository",
            "kind": "repository",
            "scope": ".",
            "documents": [
                {"repository_id": "repo-a", "document_ref": "docs/foundation.md"}
            ],
            "placements": [
                {
                    "document": _doc(
                        "repo-a", "docs/foundation.md", m.FunctionalPyramidLayer.P0
                    ),
                    "scope": ".",
                    "excluded_subtrees": [],
                    "governing_placements": ["ROOT"],
                }
            ],
        }

    def test_decode_requires_fully_qualified_governing_placement(self) -> None:
        payload = self._baseline()
        payload["placements"] = [
            *payload["placements"],  # type: ignore[misc]
            {
                "document": _doc(
                    "repo-a", "docs/design.md", m.FunctionalPyramidLayer.P3
                ),
                "scope": ".",
                "excluded_subtrees": [],
                "governing_placements": [
                    {
                        "document": _doc(
                            "repo-a",
                            "docs/foundation.md",
                            m.FunctionalPyramidLayer.P0,
                        ),
                        "scope": ".",
                    }
                ],
            },
        ]
        payload["documents"] = [
            *payload["documents"],  # type: ignore[misc]
            {"repository_id": "repo-a", "document_ref": "docs/design.md"},
        ]
        with self.assertRaises(ValueError):
            fp.decode_functional_pyramid_declaration(
                json.dumps(payload),
                repository_id="repo-a",
                declaration_locator=".span/pyramid.json",
            )

    def test_invalid_scope_is_graph_finding_not_source_failure(self) -> None:
        payload = self._baseline()
        payload["placements"] = [
            {
                "document": _doc(
                    "repo-a", "docs/foundation.md", m.FunctionalPyramidLayer.P0
                ),
                "scope": "../outside",
                "excluded_subtrees": [],
                "governing_placements": ["ROOT"],
            }
        ]
        declaration, findings = fp.decode_functional_pyramid_declaration(
            json.dumps(payload),
            repository_id="repo-a",
            declaration_locator=".span/pyramid.json",
        )
        self.assertEqual(declaration.version, 4)
        self.assertEqual(declaration.placements, ())
        self.assertEqual(
            declaration.documents,
            (m.FunctionalDocumentIdentity("repo-a", "docs/foundation.md"),),
        )
        self.assertEqual(
            tuple(finding.reason for finding in findings),
            (m.FunctionalPyramidFindingReason.INVALID_PLACEMENT_SCOPE,),
        )
        self.assertEqual(findings[0].repository_id, "repo-a")
        self.assertIsNone(findings[0].placement)

    def test_invalid_json_and_unsupported_versions_are_source_failures(self) -> None:
        payloads: list[str] = ["{"]
        for version in (1, 2, 3):
            payload = self._baseline()
            payload["version"] = version
            payloads.append(json.dumps(payload))
        for payload in payloads:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                fp.decode_functional_pyramid_declaration(
                    payload,
                    repository_id="repo-a",
                    declaration_locator=".span/pyramid.json",
                )

    def test_malformed_source_metadata_is_a_decoding_failure(self) -> None:
        mutations = (
            ("source_id", ""),
            ("kind", "unknown"),
            ("scope", "../outside"),
        )
        for field, value in mutations:
            with self.subTest(field=field):
                payload = self._baseline()
                payload[field] = value
                with self.assertRaises(ValueError):
                    fp.decode_functional_pyramid_declaration(
                        json.dumps(payload),
                        repository_id="repo-a",
                        declaration_locator=".span/pyramid.json",
                    )
        missing = self._baseline()
        del missing["documents"]
        with self.assertRaises(ValueError):
            fp.decode_functional_pyramid_declaration(
                json.dumps(missing),
                repository_id="repo-a",
                declaration_locator=".span/pyramid.json",
            )

    def test_valid_declaration_round_trips_canonical_carriers(self) -> None:
        payload = self._baseline()
        payload["placements"] = [
            {
                "document": _doc(
                    "repo-a", "docs/foundation.md", m.FunctionalPyramidLayer.P0
                ),
                "scope": ".",
                "excluded_subtrees": [],
                "governing_placements": ["ROOT"],
            },
            {
                "document": _doc(
                    "repo-a", "docs/design.md", m.FunctionalPyramidLayer.P3
                ),
                "scope": "src/service",
                "excluded_subtrees": ["src/service/internal"],
                "governing_placements": [
                    {
                        "declaring_repository_id": "repo-a",
                        "document": _doc(
                            "repo-a",
                            "docs/foundation.md",
                            m.FunctionalPyramidLayer.P0,
                        ),
                        "scope": ".",
                    }
                ],
            },
        ]
        payload["documents"] = [
            {"repository_id": "repo-a", "document_ref": "docs/foundation.md"},
            {"repository_id": "repo-a", "document_ref": "docs/design.md"},
        ]
        declaration, findings = fp.decode_functional_pyramid_declaration(
            json.dumps(payload),
            repository_id="repo-a",
            declaration_locator=".span/pyramid.json",
        )
        self.assertEqual(findings, ())
        self.assertEqual(declaration.source_id, "repo-a:repository")
        self.assertEqual(declaration.scope, ".")
        self.assertEqual(len(declaration.documents), 2)
        self.assertEqual(len(declaration.placements), 2)
        self.assertEqual(
            declaration.placements[1].excluded_subtrees, ("src/service/internal",)
        )
        restored = m.from_canonical(
            m.FunctionalPyramidDeclaration,
            m.to_canonical(declaration),
        )
        self.assertEqual(restored, declaration)


if __name__ == "__main__":
    unittest.main()
