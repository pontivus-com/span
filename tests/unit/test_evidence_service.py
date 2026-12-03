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
        registry = FilesystemRegisteredRoots(
            roots.__getitem__, lambda: tuple(roots)
        )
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
