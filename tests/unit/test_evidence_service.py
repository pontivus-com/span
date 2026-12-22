"""Evidence binding service: exact references, order, and explicit omissions."""

from __future__ import annotations

import datetime
import pathlib
import tempfile
import unittest

from span.core import model as m
from span.service.contexts import context_binding, issue_context
from span.service.evidence import EvidenceService
from span.service.discovery import enumerate_target_inventory
from span.shell.filesystem_evidence import (
    FilesystemEvidenceSource,
    FilesystemRegisteredRoots,
)
from span.shell.sqlite_store.lifecycle import LifecycleStore

NOW = datetime.datetime(2026, 10, 31, 12, 0, tzinfo=datetime.timezone.utc)
RETENTION = m.LifecycleRetention(
    context_lifetime=datetime.timedelta(hours=1),
    replay_retention=datetime.timedelta(hours=4),
)
BOUNDS = m.QueryBounds(
    max_results=10,
    max_depth=2,
    max_subjects=8,
    max_evidence_units=10,
    max_evidence_bytes=10_000,
    max_candidate_claims=64,
    max_candidate_relationships=64,
)


def _write(root: pathlib.Path, relative: str, content: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class EvidenceServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = pathlib.Path(self._tmp.name)
        self.root = base / "repo"
        self.root.mkdir()
        _write(self.root, "src/app.py", "line1\nline2\nline3\nline4\n")
        _write(self.root, "styles/site.css", "body { color: red; }\n")
        (self.root / "assets").mkdir()
        (self.root / "assets" / "blob.dat").write_bytes(b"\x00\x01\x02")
        self.store = LifecycleStore(
            base / "lifecycle.db", retention=RETENTION, clock=lambda: NOW
        )
        self.addCleanup(self.store.close)
        self.store.register_repository("repo-1", str(self.root))
        self.evidence = FilesystemEvidenceSource("repo-1", self.root)
        self.service = EvidenceService(
            store=self.store,
            evidence=self.evidence,
            clock=lambda: NOW,
            new_context_id=lambda: "ctx-ev-1",
        )

    def _bind(
        self,
        requests: tuple[m.EvidenceRequest, ...],
        *,
        scope_paths: tuple[str, ...] = (),
        request_id: str = "req-ev-1",
    ) -> tuple[m.EvidenceAdmissionOutcome, ...]:
        context = issue_context(
            self.store,
            binding=context_binding(
                scope=m.EvidenceScope(paths=scope_paths),
                origin=m.ContextOrigin.EVIDENCE_ONLY,
                source_requests=requests,
            ),
            repository_id="repo-1",
            request_id=m.RequestId(request_id),
            clock=lambda: NOW,
            new_context_id=lambda: "ctx-ev-1",
        )
        return self.service.admit(context, requests, BOUNDS)

    def test_availability_opens_and_closes_without_reading_text_or_binary(self) -> None:
        from unittest.mock import patch

        for locator in ("src/app.py", "assets/blob.dat"):
            with self.subTest(locator=locator), patch("builtins.open") as opened:
                handle = opened.return_value.__enter__.return_value
                handle.read.side_effect = AssertionError("unexpected content read")
                self.assertTrue(self.service.is_available("repo-1", locator))
                opened.assert_called_once_with(self.root / locator, "rb")
                opened.return_value.__exit__.assert_called_once()
                handle.read.assert_not_called()
        self.assertTrue(self.service.is_available("repo-1", "assets/blob.dat"))
        self.assertFalse(self.service.is_servable("repo-1", "assets/blob.dat"))
        with patch("builtins.open", side_effect=PermissionError):
            self.assertFalse(self.service.is_available("repo-1", "src/app.py"))

    def test_availability_rejects_ineligible_paths_before_open(self) -> None:
        from unittest.mock import patch

        _write(self.root, ".git/file", "excluded")
        (self.root / "link").symlink_to(self.root.parent / "lifecycle.db")
        with patch("builtins.open", side_effect=AssertionError("unexpected open")):
            for path in ("missing", "src", ".git/file", "../lifecycle.db", "link"):
                with self.subTest(path=path):
                    self.assertFalse(self.service.is_available("repo-1", path))
            with self.assertRaises(ValueError):
                self.service.is_available("unknown", "src/app.py")

    def test_registered_descendants_are_excluded_from_every_evidence_operation(
        self,
    ) -> None:
        child = self.root / "nested"
        _write(child, "src/a.py", "child\n")
        sibling = self.root / "nested-other"
        _write(sibling, "own.py", "parent\n")
        grandchild = child / "grandchild"
        _write(grandchild, "file.py", "grandchild\n")
        (self.root / "child-alias.py").symlink_to(child / "src/a.py")
        roots = {
            "repo-1": str(self.root),
            "child": str(child),
            "grandchild": str(grandchild),
        }
        registry = FilesystemRegisteredRoots(
            roots.__getitem__, lambda: tuple(sorted(roots))
        )
        source = FilesystemEvidenceSource(
            "repo-1", self.root, registered_roots=registry
        )
        blocked = ("nested/src/a.py", "nested/grandchild/file.py", "child-alias.py")
        own = ("src/app.py", "nested-other/own.py")
        inventory, fingerprints = source.list_inventory_entries(
            "repo-1", m.EvidenceScope(), (*blocked, *own)
        )
        self.assertEqual(set(fingerprints), set(own))
        self.assertTrue(set(own).issubset({path for path, _ in inventory}))
        self.assertTrue(set(blocked).isdisjoint({path for path, _ in inventory}))
        for locator in blocked:
            self.assertFalse(source.is_available("repo-1", locator))
            self.assertFalse(source.is_servable("repo-1", locator))
            self.assertIsInstance(
                source.read_exact("repo-1", m.EvidenceRequest(locator), None),
                m.EvidenceSourceFailure,
            )
        member = FilesystemEvidenceSource("child", child, registered_roots=registry)
        pairs, _ = member.list_inventory_entries("child", m.EvidenceScope())
        self.assertEqual(tuple(path for path, _ in pairs), ("src/a.py",))

    def test_root_resolution_excludes_only_provably_unrelated_cycles(self) -> None:
        from unittest.mock import patch

        unrelated = self.root.parent / "unrelated"
        unrelated.symlink_to(unrelated)
        nested = self.root / "nested"
        nested.symlink_to(nested)
        roots = {"repo-1": str(self.root), "unrelated": str(unrelated)}
        registry = FilesystemRegisteredRoots(roots.__getitem__, lambda: tuple(roots))
        self.assertEqual(
            registry.resolve("repo-1", "src/deleted.py"),
            ("repo-1", "src/deleted.py"),
        )
        self.assertEqual(
            registry.coordinates(frozenset({"repo-1"})), {"repo-1": str(self.root)}
        )
        roots["nested"] = str(nested)
        self.assertEqual(
            registry.resolve("repo-1", "src/app.py"), ("repo-1", "src/app.py")
        )
        with self.assertRaises(OSError):
            registry.resolve("repo-1", "nested")
        with self.assertRaises(OSError):
            registry.coordinates(frozenset({"repo-1"}))
        del roots["nested"]
        with self.assertRaises(OSError):
            registry.coordinates(frozenset({"unrelated"}))

        def inaccessible(key: str) -> str:
            if key != "repo-1":
                raise PermissionError("unknown root extent")
            return roots[key]

        with patch.object(registry, "_repository_root", side_effect=inaccessible):
            with self.assertRaises(PermissionError):
                registry.resolve("repo-1", "src/app.py")
        roots["unknown"] = ""
        with patch.object(
            registry,
            "_repository_root",
            side_effect=lambda key: roots[key] if key != "unknown" else "",
        ):
            # A missing registered locator cannot establish irrelevance.
            with self.assertRaises(OSError):
                registry.resolve("repo-1", "src/app.py")

    def test_scoped_inventory_walks_only_disjoint_owned_directories(self) -> None:
        import os
        from unittest.mock import patch

        _write(self.root, "src/sub/deep.py", "deep")
        _write(self.root, "src/graft/private.py", "hidden")
        _write(self.root, "nested/secret.py", "nested")
        (self.root / "subtree").symlink_to(self.root / "src", target_is_directory=True)
        (self.root / "alias.py").symlink_to(self.root / "src/app.py")
        roots = {"repo-1": str(self.root), "child": str(self.root / "nested")}
        source = FilesystemEvidenceSource(
            "repo-1",
            self.root,
            registered_roots=FilesystemRegisteredRoots(
                roots.__getitem__, lambda: tuple(roots)
            ),
        )
        full, _ = source.list_inventory_entries("repo-1", m.EvidenceScope())
        with patch.object(os, "walk", wraps=os.walk) as walk:
            exact, fingerprints = source.list_inventory_entries(
                "repo-1",
                m.EvidenceScope(
                    paths=(
                        "src/app.py",
                        "missing",
                        "alias.py",
                        "subtree/app.py",
                        "assets/blob.dat",
                        "nested",
                        "src/graft",
                    )
                ),
                ("styles/site.css",),
            )
            walk.assert_not_called()
            self.assertEqual([p for p, _ in exact], ["alias.py", "src/app.py"])
            self.assertEqual(set(fingerprints), {"styles/site.css"})
            scoped, _ = source.list_inventory_entries(
                "repo-1",
                m.EvidenceScope(
                    paths=("src/sub", "styles", "src", "subtree", "src/app.py")
                ),
            )
            self.assertEqual(
                [c.args[0] for c in walk.call_args_list],
                [self.root / "src", self.root / "styles"],
            )
            self.assertEqual(
                scoped,
                tuple(item for item in full if item[0].startswith(("src/", "styles/"))),
            )
        _write(self.root, "src/new.py", "changed")
        changed, _ = source.list_inventory_entries(
            "repo-1", m.EvidenceScope(paths=("src",))
        )
        self.assertIn(("src/new.py", "ev-src/new.py"), changed)

    def test_ancestor_comparison_matches_native_path_semantics(self) -> None:
        from span.shell.filesystem_evidence import _within

        for kind, paths in (
            (
                pathlib.PurePosixPath,
                (".", "src", "/", "/repo", "/repo/src", "/repo2/src"),
            ),
            (
                pathlib.PureWindowsPath,
                ("C:/", "C:/Repo", "c:/repo/src", "D:/repo", "//server/share/repo"),
            ),
        ):
            for path in map(kind, paths):
                for root in map(kind, paths):
                    self.assertEqual(
                        _within(path, root), path.is_relative_to(root), (path, root)
                    )

    def test_inventory_uses_verified_suffix_without_parent_walk(self) -> None:
        from unittest.mock import patch

        with patch.object(pathlib.Path, "relative_to", side_effect=AssertionError):
            self.assertTrue(self.evidence._inventory_path("src/app.py"))
            for path in (
                ".",
                "..",
                "../repo/src/app.py",
                "src/lib/../app.py",
                str(self.root / "src/app.py"),
                "src/.git/config",
            ):
                self.assertFalse(self.evidence._inventory_path(path), path)

    def test_exact_reads_check_distinct_extents_and_reject_alias_escape(self) -> None:
        from unittest.mock import patch

        roots = {"repo-1": str(self.root), "child": str(self.root / "src")}
        registry = FilesystemRegisteredRoots(roots.__getitem__, lambda: tuple(roots))
        source = FilesystemEvidenceSource(
            "repo-1", self.root, registered_roots=registry
        )
        _write(self.root, "src2/file", "sibling")
        alias = self.root / "alias"
        alias.symlink_to("src2/file")
        with (
            registry.declaration_pass(),
            patch.object(
                registry, "_related_roots", wraps=registry._related_roots
            ) as related,
        ):
            self.assertEqual(source._exact_bytes("src2/file"), b"sibling")
            self.assertEqual(len(related.call_args.args[1]), 1)
            self.assertEqual(source._exact_bytes("alias"), b"sibling")
            self.assertEqual(len(related.call_args.args[1]), 2)
            alias.unlink()
            alias.symlink_to("src/app.py")
            self.assertEqual(
                source._exact_bytes("alias"), m.EvidenceSourceFailureKind.MISSING
            )
            self.assertEqual(
                source._exact_bytes("../repo/src2/file"),
                m.EvidenceSourceFailureKind.MISSING,
            )

    def test_declaration_pass_reuses_roots_only_and_rechecks_ownership(self) -> None:
        from unittest.mock import patch

        from span.shell import filesystem_evidence
        from span.shell.functional_pyramid import (
            FilesystemFunctionalPyramidDeclarations,
        )

        roots = {"repo-1": str(self.root), "child": str(self.root / "styles")}
        registry = FilesystemRegisteredRoots(roots.__getitem__, lambda: tuple(roots))
        declarations = FilesystemFunctionalPyramidDeclarations(
            registry.root, registered_roots=registry
        )
        request = m.EvidenceRequest("src/app.py")
        with patch.object(
            filesystem_evidence,
            "_canonical_path",
            wraps=filesystem_evidence._canonical_path,
        ) as canonical:
            with declarations.declaration_pass({}):
                for i in range(5):
                    _write(self.root, "src/app.py", str(i))
                    unit = declarations._source("repo-1").read_exact(
                        "repo-1", request, None
                    )
                    assert isinstance(unit, m.EvidenceUnit)
                    self.assertEqual(unit.content, str(i))
            for root in roots.values():
                self.assertLessEqual(
                    sum(
                        c.args[0] == pathlib.Path(root)
                        for c in canonical.call_args_list
                    ),
                    2,
                )
        roots["child"] = str(self.root / "src")
        with declarations.declaration_pass({}):
            blocked = declarations._source("repo-1").read_exact("repo-1", request, None)
            self.assertIsInstance(blocked, m.EvidenceSourceFailure)

    def test_declaration_projection_requires_current_whole_content(self) -> None:
        from span.shell.functional_pyramid import (
            FilesystemFunctionalPyramidDeclarations,
        )

        roots = {"repo-1": str(self.root)}
        registry = FilesystemRegisteredRoots(roots.__getitem__, lambda: tuple(roots))
        declarations = FilesystemFunctionalPyramidDeclarations(
            registry.root, registered_roots=registry
        )
        request = m.EvidenceRequest("member.json")
        content = '{"version":4,"source_id":"one","kind":"repository","scope":".","documents":[],"placements":[]}'
        _write(self.root, request.locator, content)
        initial = declarations.read_declaration("repo-1", request)
        assert isinstance(initial, tuple)
        ref, declaration, _ = initial
        with declarations.declaration_pass({ref: declaration}):
            same = declarations.read_declaration("repo-1", request)
            assert isinstance(same, tuple)
            self.assertIs(same[1], declaration)
            _write(self.root, request.locator, content.replace("one", "two"))
            changed = declarations.read_declaration("repo-1", request)
            assert isinstance(changed, tuple)
            self.assertEqual(changed[1].source_id, "two")
        with self.assertRaises(OSError), declarations.declaration_pass({}):
            declarations.read_declaration("repo-1", request)
            roots["repo-1"] = str(self.root / "styles")
        missing = declarations.read_declaration("repo-1", request)
        self.assertIsInstance(missing, m.EvidenceSourceFailure)

    def test_exact_inventory_membership_does_not_read_source(self) -> None:
        from unittest.mock import patch

        with patch.object(
            self.evidence, "_read_bytes", side_effect=AssertionError("source read")
        ):
            entries, fingerprints = enumerate_target_inventory(
                "repo-1", m.EvidenceScope(paths=("src",)), evidence=self.evidence
            )
        self.assertEqual(entries, (("src/app.py", "ev-src/app.py"),))
        self.assertEqual(fingerprints, {})

    def test_fingerprints_probe_and_hash_the_same_read(self) -> None:
        import hashlib
        from unittest.mock import patch

        with (
            patch.object(
                self.evidence, "_exact_bytes", wraps=self.evidence._exact_bytes
            ) as read,
            patch.object(
                self.evidence, "_is_servable", side_effect=AssertionError("extra probe")
            ),
        ):
            fingerprints = self.evidence.fingerprints(
                "repo-1", ("src/app.py", "assets/blob.dat", "absent", "src/app.py")
            )
        self.assertEqual(read.call_count, 3)
        expected = hashlib.sha256((self.root / "src/app.py").read_bytes()).hexdigest()
        self.assertEqual(fingerprints, {"src/app.py": expected})

    def test_exact_read_resolves_ownership_once_and_rechecks_each_read(self) -> None:
        from unittest.mock import patch

        from span.core import containment

        roots = {"repo-1": str(self.root)}
        registry = FilesystemRegisteredRoots(roots.__getitem__, lambda: tuple(roots))
        source = FilesystemEvidenceSource(
            "repo-1", self.root, registered_roots=registry
        )
        request = m.EvidenceRequest("src/app.py")
        with patch.object(
            containment,
            "registered_path_owner",
            wraps=containment.registered_path_owner,
        ) as owner:
            first = source.read_exact("repo-1", request, None)
            assert isinstance(first, m.EvidenceUnit)
            self.assertEqual(first.content, "line1\nline2\nline3\nline4\n")
            owner.assert_called_once()
        roots["child"] = str(self.root / "src")
        blocked = source.read_exact("repo-1", request, None)
        assert isinstance(blocked, m.EvidenceSourceFailure)
        self.assertIs(blocked.kind, m.EvidenceSourceFailureKind.MISSING)

    def test_exact_read_preserves_alias_and_text_membership(self) -> None:
        (self.root / "alias.py").symlink_to(self.root / "src/app.py")
        (self.root / "subtree").symlink_to(self.root / "src", target_is_directory=True)
        _write(self.root, ".git/private", "hidden")
        alias = self.evidence.read_exact("repo-1", m.EvidenceRequest("alias.py"), None)
        assert isinstance(alias, m.EvidenceUnit)
        self.assertEqual(alias.evidence_ref.locator, "alias.py")
        for locator in ("subtree/app.py", ".git/private", "assets/blob.dat"):
            with self.subTest(locator=locator):
                result = self.evidence.read_exact(
                    "repo-1", m.EvidenceRequest(locator), None
                )
                assert isinstance(result, m.EvidenceSourceFailure)
                self.assertIs(result.kind, m.EvidenceSourceFailureKind.UNREADABLE)

    def test_exact_inventory_deduplicates_and_rejects_identity_conflict(self) -> None:
        from unittest.mock import patch

        entry = ("src/app.py", "ev-src/app.py")
        with patch.object(
            self.evidence, "list_inventory_entries", return_value=((entry, entry), {})
        ):
            entries, _ = enumerate_target_inventory(
                "repo-1", m.EvidenceScope(), evidence=self.evidence
            )
        self.assertEqual(entries, (entry,))
        with patch.object(
            self.evidence,
            "list_inventory_entries",
            return_value=((entry, ("other.py", entry[1])), {}),
        ):
            with self.assertRaisesRegex(ValueError, "conflicting evidence identity"):
                enumerate_target_inventory(
                    "repo-1", m.EvidenceScope(), evidence=self.evidence
                )

    def test_cross_file_batch_binds_each_source_in_request_order(self) -> None:
        outcomes = self._bind(
            (
                m.EvidenceRequest("src/app.py"),
                m.EvidenceRequest("styles/site.css"),
            )
        )
        self.assertEqual(
            [outcome.request.locator for outcome in outcomes],
            ["src/app.py", "styles/site.css"],
        )
        self.assertTrue(all(isinstance(item, m.AdmittedEvidence) for item in outcomes))

    def test_duplicate_request_reuses_the_same_observation(self) -> None:
        outcomes = self._bind(
            (m.EvidenceRequest("src/app.py"), m.EvidenceRequest("src/app.py"))
        )
        self.assertIsInstance(outcomes[0], m.AdmittedEvidence)
        self.assertIsInstance(outcomes[1], m.AlreadyAdmittedEvidence)
        self.assertEqual(outcomes[0].observation_id, outcomes[1].observation_id)

    def test_missing_and_unreadable_are_distinct_and_success_survives(self) -> None:
        outcomes = self._bind(
            (
                m.EvidenceRequest("src/missing.py"),
                m.EvidenceRequest("assets/blob.dat"),
                m.EvidenceRequest("src/app.py"),
            )
        )
        self.assertIsInstance(outcomes[0], m.EvidenceSourceFailure)
        self.assertIsInstance(outcomes[1], m.EvidenceSourceFailure)
        self.assertIsInstance(outcomes[2], m.AdmittedEvidence)

    def test_locator_outside_scope_is_omitted(self) -> None:
        outcomes = self._bind(
            (m.EvidenceRequest("styles/site.css"),),
            scope_paths=("src",),
        )
        self.assertIsInstance(outcomes[0], m.OmittedEvidence)

    def test_out_of_range_request_is_omitted(self) -> None:
        outcomes = self._bind(
            (m.EvidenceRequest("src/app.py", ranges=[m.SourceRange(9, 12)]),)
        )
        self.assertIsInstance(outcomes[0], m.OmittedEvidence)

    def test_ambiguous_source_outcome_is_preserved(self) -> None:
        class AmbiguousSource:
            def read_exact(self, repository_id, request, bounds):
                return m.EvidenceSourceFailure(
                    request,
                    m.EvidenceSourceFailureKind.AMBIGUOUS,
                    "two candidate sources",
                )

        service = EvidenceService(
            store=self.store,
            evidence=AmbiguousSource(),
            clock=lambda: NOW,
            new_context_id=lambda: "ctx-ambiguous",
        )
        context = issue_context(
            self.store,
            binding=context_binding(
                scope=m.EvidenceScope(),
                origin=m.ContextOrigin.EVIDENCE_ONLY,
                source_requests=(m.EvidenceRequest("src/app.py"),),
            ),
            repository_id="repo-1",
            request_id=m.RequestId("req-ambiguous"),
            clock=lambda: NOW,
            new_context_id=lambda: "ctx-ambiguous",
        )
        outcomes = service.admit(context, (m.EvidenceRequest("src/app.py"),), BOUNDS)
        self.assertIsInstance(outcomes[0], m.EvidenceSourceFailure)
        self.assertEqual(outcomes[0].kind, m.EvidenceSourceFailureKind.AMBIGUOUS)

    def test_provider_failure_propagates(self) -> None:
        class FailingSource:
            def read_exact(self, repository_id, request, bounds):
                raise RuntimeError("provider down")

        service = EvidenceService(
            store=self.store,
            evidence=FailingSource(),
            clock=lambda: NOW,
            new_context_id=lambda: "ctx-failing",
        )
        context = issue_context(
            self.store,
            binding=context_binding(
                scope=m.EvidenceScope(),
                origin=m.ContextOrigin.EVIDENCE_ONLY,
                source_requests=(m.EvidenceRequest("src/app.py"),),
            ),
            repository_id="repo-1",
            request_id=m.RequestId("req-failing"),
            clock=lambda: NOW,
            new_context_id=lambda: "ctx-failing",
        )
        with self.assertRaises(RuntimeError):
            service.admit(context, (m.EvidenceRequest("src/app.py"),), BOUNDS)

    def test_retry_same_request_reuses_the_existing_binding(self) -> None:
        first = self._bind((m.EvidenceRequest("src/app.py"),))
        second = self._bind((m.EvidenceRequest("src/app.py"),))
        self.assertIsInstance(second[0], m.AlreadyAdmittedEvidence)
        self.assertEqual(first[0].observation_id, second[0].observation_id)


if __name__ == "__main__":
    unittest.main()
