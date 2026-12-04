"""Administrative readiness is observational and never provisions."""

from __future__ import annotations

import contextlib
import datetime
import hashlib
import io
import json
import pathlib
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from span.core import model as m
from span.shell import install_verify
from span.shell.install.constants import INSTALL_VERSION
from span.shell.install.receipt import write_receipt
from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
from span.shell.readiness import (
    probe_active_functional_pyramid,
    probe_functional_pyramid_repository,
    probe_governed_provenance,
    probe_store,
)
from span.shell.sqlite_store.functional_pyramid import (
    FunctionalPyramidInstallationStore,
)
from span.shell.sqlite_store.lifecycle import LifecycleStore


def _ready(data: pathlib.Path, repository_id: str, root: pathlib.Path) -> None:
    data.mkdir(parents=True, exist_ok=True)
    store = LifecycleStore(
        data / f"{repository_id}.db", retention=DEFAULT_LIFECYCLE_RETENTION
    )
    try:
        store.register_repository(repository_id, str(root.resolve()))
    finally:
        store.close()


class StoreProbeTest(unittest.TestCase):
    def test_guidance_protects_retained_and_proposed_authority(self):
        from span.shell.install.governed import guidance_protected_paths

        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            root = base / "repo"
            root.mkdir()
            data = base / "data"
            data.mkdir()
            path = root / "AGENTS.md"
            path.write_text("# Authority\n")
            ref = m.EvidenceRef(
                m.EvidenceId("authority"),
                "repo",
                m.EvidenceSourceKind.DOCUMENTATION,
                "AGENTS.md",
            )
            binding = m.AuthorityBinding(
                ref, m.AuthorityKind.REPOSITORY_RULE, m.AuthorityStatus.ACCEPTED
            )
            request = m.InitializeRepositoryRequest(
                repository_locator=str(root), authority_bindings=(binding,)
            )
            self.assertEqual(
                guidance_protected_paths(data, (root,), {}, requests=(request,)),
                frozenset({path}),
            )
            store = LifecycleStore(
                data / "repo.db", retention=DEFAULT_LIFECYCLE_RETENTION
            )
            try:
                store.register_repository(
                    "repo", str(root), authority_bindings=(binding,)
                )
            finally:
                store.close()
            self.assertEqual(
                guidance_protected_paths(data, (root,), {}), frozenset({path})
            )

    def test_setup_authority_respects_registered_and_selected_descendants(self):
        from span.shell.context import (
            close_repository_runtime,
            provision_repository_runtime,
        )
        from span.shell.filesystem_evidence import FilesystemRegisteredRoots
        from span.shell.install.governed import setup_roots
        from span.shell.install.preflight import validate_authority_files
        from span.core.rejection import Rejection

        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            parent = base / "parent"
            child = parent / "child"
            child.mkdir(parents=True)
            data = base / "data"
            (parent / "own.md").write_text("parent\n")
            (child / "rules.md").write_text("child\n")
            wrong = m.EvidenceRef(
                m.EvidenceId("wrong"),
                "parent",
                m.EvidenceSourceKind.DOCUMENTATION,
                "child/rules.md",
            )
            right = m.EvidenceRef(
                m.EvidenceId("right"),
                "parent",
                m.EvidenceSourceKind.DOCUMENTATION,
                "own.md",
            )
            for registered in (False, True):
                if registered:
                    _ready(data, "child", child)
                targets = (parent,) if registered else (parent, child)
                roots = setup_roots(data, targets, None)
                registry = FilesystemRegisteredRoots(
                    roots.__getitem__, lambda: tuple(sorted(roots))
                )
                with self.assertRaises(SystemExit):
                    validate_authority_files(
                        targets, {"parent": (wrong,)}, {}, registered_roots=registry
                    )
                self.assertFalse((data / "parent.db").exists())
                requests = validate_authority_files(
                    targets, {"parent": (right,)}, {}, registered_roots=registry
                )
                self.assertEqual(requests[0].authority_seeds[0].locator, "own.md")
            request = m.InitializeRepositoryRequest(
                repository_locator=str(parent), authority_seeds=(wrong,)
            )
            with self.assertRaises(Rejection):
                provision_repository_runtime(data, request, registered_roots=registry)
            runtime, result = provision_repository_runtime(
                data, requests[0], registered_roots=registry
            )
            try:
                self.assertEqual(result.authority_seeds[0].locator, "own.md")
                self.assertFalse(
                    runtime.evidence.is_servable("parent", "child/rules.md")
                )
            finally:
                close_repository_runtime(runtime)

    def test_missing_store_reports_setup_and_creates_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp) / "data"
            data.mkdir()
            readiness = probe_store(data, "repo")
            self.assertFalse(readiness.ready)
            self.assertFalse(readiness.exists)
            self.assertIn("installer", readiness.action)
            self.assertEqual(list(data.iterdir()), [])

    def test_old_schema_reports_transition(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp) / "data"
            data.mkdir()
            connection = sqlite3.connect(data / "repo.db")
            try:
                connection.executescript(
                    "CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);"
                    "INSERT INTO meta VALUES('schema_version','9');"
                )
                connection.commit()
            finally:
                connection.close()
            readiness = probe_store(data, "repo")
            self.assertFalse(readiness.ready)
            self.assertEqual(readiness.schema_version, 9)
            self.assertIn("--transition-store", readiness.action)

    def test_bound_current_store_is_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()
            data = pathlib.Path(tmp) / "data"
            _ready(data, "repo", root)
            readiness = probe_store(data, "repo")
            self.assertTrue(readiness.ready)
            self.assertEqual(readiness.expected_version, 16)
            self.assertEqual(readiness.bound_root, str(root.resolve()))

    def test_prior_same_schema_format_is_not_ready(self):
        from span.shell.readiness import probe_functional_pyramid_installation_store
        from span.shell.store_transition_types import PRIOR_FORMAT_IDENTITY

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()
            data = pathlib.Path(tmp) / "data"
            _ready(data, "repo", root)
            installation = data / "installation" / "functional-pyramid.db"
            FunctionalPyramidInstallationStore.create(
                installation, retention=DEFAULT_LIFECYCLE_RETENTION
            ).close()
            for path in (data / "repo.db", installation):
                with sqlite3.connect(path) as connection:
                    connection.execute(
                        "UPDATE meta SET value=? WHERE key='format_identity'",
                        (PRIOR_FORMAT_IDENTITY,),
                    )
            self.assertFalse(probe_store(data, "repo").ready)
            self.assertFalse(probe_functional_pyramid_installation_store(data)["ready"])

    def test_functional_pyramid_probe_treats_bootstrap_as_optional(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp) / "data"
            data.mkdir()
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()

            report = probe_functional_pyramid_repository(data, "repo", root)

            self.assertEqual(report["declarations"]["status"], "absent")
            self.assertTrue(report["declarations"]["valid"])
            self.assertEqual(report["participation"]["state"], "UNAVAILABLE")
            self.assertEqual(report["activation_readiness"]["status"], "unavailable")
            self.assertEqual(list(data.iterdir()), [])
            self.assertFalse(any(root.rglob("*")))

    def test_functional_pyramid_probe_validates_bootstrap_and_declarations(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp) / "data"
            data.mkdir()
            root = pathlib.Path(tmp) / "repo"
            generated = root / ".span/functional-pyramid"
            generated.mkdir(parents=True)
            (root / "docs").mkdir()
            paths = ["docs/functional-pyramid.json"] + [
                f".span/functional-pyramid/{index}.json" for index in range(4)
            ]
            (root / ".span/functional-pyramid.json").write_text(
                json.dumps(
                    {
                        "version": 2,
                        "declaration_sources": [
                            {"locator": path, "ranges": []} for path in paths
                        ],
                    }
                )
            )
            document = {"repository_id": "repo", "document_ref": "docs/foundation.md"}
            declaration = {
                "version": 4,
                "source_id": "repo:repository",
                "kind": "repository",
                "scope": ".",
                "documents": [document],
                "placements": [
                    {
                        "document": {**document, "layer": "P0"},
                        "scope": ".",
                        "excluded_subtrees": [],
                        "governing_placements": ["ROOT"],
                    }
                ],
            }
            (root / paths[0]).write_text(json.dumps(declaration))
            (root / "docs" / "foundation.md").write_text("# Foundation\n")
            for index, path in enumerate(paths[1:]):
                (root / path).write_text(
                    json.dumps({**declaration, "source_id": f"repo:generated-{index}"})
                )
            report = probe_functional_pyramid_repository(data, "repo", root)
            self.assertEqual(report["declarations"]["status"], "ready")
            self.assertTrue(report["declarations"]["valid"])
            self.assertEqual(report["declarations"]["sources"], [])
            self.assertEqual(report["declarations"]["checked_sources"], len(paths))

            (root / paths[0]).write_text(
                json.dumps(
                    {
                        **declaration,
                        "documents": [],
                        "placements": [],
                        "unexpected": True,
                    }
                )
            )
            (root / paths[-1]).write_text("invalid")
            invalid = probe_functional_pyramid_repository(data, "repo", root)
            self.assertEqual(invalid["declarations"]["status"], "invalid")
            self.assertFalse(invalid["declarations"]["valid"])
            self.assertEqual(
                invalid["declarations"]["sources"][0]["locator"],
                "docs/functional-pyramid.json",
            )
            self.assertEqual(
                [
                    (item["locator"], item["status"])
                    for item in invalid["declarations"]["sources"]
                ],
                [(paths[0], "invalid"), ("repo", "invalid")],
            )

    def test_functional_pyramid_probe_reads_participation_without_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp) / "data"
            data.mkdir()
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()
            store = FunctionalPyramidInstallationStore.create(
                data / "installation" / "functional-pyramid.db",
                retention=DEFAULT_LIFECYCLE_RETENTION,
            )
            try:
                with store.transaction() as transaction:
                    transaction.set_excluded("repo", True)
            finally:
                store.close()

            before = (data / "installation" / "functional-pyramid.db").read_bytes()
            report = probe_functional_pyramid_repository(data, "repo", root)
            after = (data / "installation" / "functional-pyramid.db").read_bytes()

            self.assertEqual(report["participation"]["state"], "EXCLUDED")
            self.assertEqual(before, after)


class ActivationGuidanceTest(unittest.TestCase):
    def _installation(self, data):
        return FunctionalPyramidInstallationStore.create(
            data / "installation" / "functional-pyramid.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )

    def _member(self, data, root):
        root.mkdir()
        (root / "foundation.md").write_text("# Foundation")
        document = {
            "repository_id": root.name,
            "document_ref": "foundation.md",
            "layer": "P0",
        }
        source = root / "declaration.json"
        source.write_text(
            json.dumps(
                {
                    "version": 4,
                    "source_id": f"{root.name}:repository",
                    "kind": "repository",
                    "scope": ".",
                    "documents": [
                        {"repository_id": root.name, "document_ref": "foundation.md"}
                    ],
                    "placements": [
                        {
                            "document": document,
                            "scope": ".",
                            "excluded_subtrees": [],
                            "governing_placements": ["ROOT"],
                        }
                    ],
                }
            )
        )
        binding = m.AuthorityBinding(
            evidence_ref=m.EvidenceRef(
                evidence_id=m.EvidenceId(f"{root.name}-foundation"),
                repository_id=root.name,
                source_kind=m.EvidenceSourceKind.DOCUMENTATION,
                locator="foundation.md",
            ),
            authority_kind=m.AuthorityKind.REPOSITORY_RULE,
            status=m.AuthorityStatus.ACCEPTED,
        )
        store = LifecycleStore(
            data / f"{root.name}.db", retention=DEFAULT_LIFECYCLE_RETENTION
        )
        try:
            store.register_repository(
                root.name, str(root.resolve()), authority_bindings=(binding,)
            )
        finally:
            store.close()
        return m.FunctionalPyramidMemberView(
            repository_id=root.name,
            declaration_refs=(
                m.EvidenceRef(
                    evidence_id=m.EvidenceId(f"{root.name}-declaration"),
                    repository_id=root.name,
                    source_kind=m.EvidenceSourceKind.CONFIGURATION,
                    locator="declaration.json",
                    revision_or_fingerprint=hashlib.sha256(
                        source.read_bytes()
                    ).hexdigest(),
                ),
            ),
        )

    def _activate(self, store, name, members):
        identity = m.FunctionalPyramidId(name)
        version = m.FunctionalPyramidVersion(1)
        with store.transaction() as transaction:
            transaction.write_pyramid_version(
                pyramid_id=identity,
                version=version,
                content_digest=m.ContentDigest("digest"),
                committed_at=datetime.datetime.now(datetime.timezone.utc),
                members=members,
            )
            transaction.set_current_pyramid(
                pyramid_id=identity, version=version, members=members
            )

    def test_ordinary_excluded_and_explicit_governed_intent(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            root, data = base / "repo", base / "data"
            root.mkdir()
            _ready(data, "repo", root)
            store = self._installation(data)
            try:
                report = probe_functional_pyramid_repository(data, "repo", root)
                self.assertEqual(
                    report["activation_readiness"],
                    {"status": "not_required", "action": None},
                )
                with store.transaction() as transaction:
                    transaction.set_excluded("repo", True)
                report = probe_functional_pyramid_repository(data, "repo", root)
                self.assertEqual(report["participation"]["state"], "EXCLUDED")
                self.assertEqual(
                    report["activation_readiness"],
                    {"status": "not_required", "action": None},
                )
                with store.transaction() as transaction:
                    transaction.set_excluded("repo", False)
                receipt = {
                    "install_version": INSTALL_VERSION,
                    "repos": [str(root)],
                    "host_registration": {},
                    "governed_initialization": {"repo": {"root": str(root)}},
                }
                # Exercise the projection with explicit retained intent rather than manufacturing provenance.
                from span.shell.readiness import project_activation_guidance

                guidance = project_activation_guidance(
                    "repo",
                    probe_functional_pyramid_repository(data, "repo", root),
                    {"ready": True},
                    {},
                    receipt,
                    {},
                )
                self.assertEqual(guidance["status"], "requires_governed_install")
            finally:
                store.close()

    def test_pending_guidance_precedes_unavailable_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            root, data = base / "repo", base / "data"
            root.mkdir()
            data.mkdir()
            governed = "pending_governed_initialization"
            for key, pending in (
                (governed, {"backup_manifest_digest": "digest"}),
                (governed, {"accepted_pyramid_id": "p"}),
                (governed, {"restore_intent": {"backup": "backup"}}),
                ("pending_installation_effects", {}),
            ):
                with self.subTest(key=key, pending=pending):
                    write_receipt(
                        data,
                        {
                            "install_version": INSTALL_VERSION,
                            "repos": [str(root)],
                            "host_registration": {},
                            key: pending,
                        },
                    )
                    before = (data / "install.json").read_bytes()
                    guidance = probe_functional_pyramid_repository(data, "repo", root)[
                        "activation_readiness"
                    ]
                    self.assertEqual(guidance["status"], "pending_recovery")
                    if "restore_intent" in pending:
                        self.assertIn("--restore-backup", guidance["action"])
                    if key == "pending_installation_effects":
                        self.assertIn(
                            "original installation inputs", guidance["action"]
                        )
                    self.assertEqual((data / "install.json").read_bytes(), before)
                    self.assertFalse((data / "repo.db").exists())

    def test_active_observation_expands_members_and_separates_instances(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            data = base / "data"
            data.mkdir()
            roots = {name: base / name for name in ("a", "b", "c")}
            members = {name: self._member(data, root) for name, root in roots.items()}
            store = self._installation(data)
            try:
                self._activate(store, "first", (members["a"], members["b"]))
                self._activate(store, "second", (members["c"],))
            finally:
                store.close()
            selected = {"a": roots["a"], "c": roots["c"]}
            graph = probe_active_functional_pyramid(data, selected)
            self.assertEqual(graph["status"], "valid", graph)
            self.assertNotIn("members", graph)
            self.assertNotIn("findings", graph)
            self.assertEqual(
                {
                    frozenset(member["repository_id"] for member in instance["members"])
                    for instance in graph["instances"]
                },
                {frozenset(("a", "b")), frozenset(("c",))},
            )
            report = probe_functional_pyramid_repository(data, "a", roots["a"])
            self.assertEqual(
                report["activation_readiness"],
                {"status": "not_required", "action": None},
            )
            (roots["b"] / "declaration.json").write_text("{invalid")
            graph = probe_active_functional_pyramid(data, selected)
            findings = [
                item for instance in graph["instances"] for item in instance["findings"]
            ]
            self.assertTrue(findings)
            self.assertTrue(
                all(item["detail"] and item["recovery"] for item in findings)
            )
            report = probe_functional_pyramid_repository(data, "a", roots["a"])
            self.assertEqual(
                report["activation_readiness"]["status"], "requires_repair"
            )
            self.assertEqual(
                probe_functional_pyramid_repository(data, "c", roots["c"])[
                    "activation_readiness"
                ]["status"],
                "not_required",
            )
            roots["b"].rename(base / "unavailable")
            report = probe_functional_pyramid_repository(data, "a", roots["a"])
            self.assertEqual(report["activation_readiness"]["status"], "unavailable")

    def test_changing_membership_observation_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            data = base / "data"
            data.mkdir()
            root = base / "a"
            member = self._member(data, root)
            store = self._installation(data)
            self._activate(store, "first", (member,))
            store.close()
            from span.shell import readiness

            actual = readiness._retained_instances(data, ("a",))
            with patch.object(
                readiness, "_retained_instances", side_effect=[actual, ()]
            ):
                graph = probe_active_functional_pyramid(data, {"a": root})
            self.assertEqual(graph["status"], "unavailable")
            with patch.object(
                readiness,
                "_retained_instances",
                side_effect=ValueError("PRIVATE_DIAGNOSTIC_SENTINEL"),
            ):
                graph = probe_active_functional_pyramid(data, {"a": root})
            self.assertEqual(graph["status"], "unavailable")
            self.assertNotIn("PRIVATE_DIAGNOSTIC_SENTINEL", json.dumps(graph))
            self.assertIn("verify again", graph["action"])


class InstallVerifyTest(unittest.TestCase):
    def test_verify_only_is_observational(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp) / "data"
            data.mkdir()
            repo = pathlib.Path(tmp) / "repo"
            repo.mkdir()
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                install_verify.main(["--data-dir", str(data), "--repo", str(repo)])
            payload = json.loads(stream.getvalue())
            self.assertTrue(payload["restart_required"])
            store = payload["repos"][0]["store"]
            self.assertFalse(store["ready"])
            self.assertIn("installer", store["action"])
            self.assertEqual(list(data.iterdir()), [])
            self.assertFalse(any(repo.rglob("*")))
            self.assertEqual(
                payload["repos"][0]["functional_pyramid"]["declarations"]["status"],
                "absent",
            )
            self.assertEqual(
                payload["repos"][0]["functional_pyramid"]["participation"]["state"],
                "UNAVAILABLE",
            )

    def test_verify_only_reports_a_ready_bound_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()
            data = pathlib.Path(tmp) / "data"
            _ready(data, "repo", root)
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                install_verify.main(["--data-dir", str(data), "--repo", str(root)])
            payload = json.loads(stream.getvalue())
            self.assertTrue(payload["repos"][0]["store"]["ready"])
            self.assertNotIn("provider", payload["repos"][0])
            self.assertFalse((data / "structural").exists())
            self.assertEqual(payload["repos"][0]["store"]["schema_version"], 16)


class FunctionalPyramidProvenanceTest(unittest.TestCase):
    @staticmethod
    def _binding(locator: str) -> m.AuthorityBinding:
        return m.AuthorityBinding(
            evidence_ref=m.EvidenceRef(
                evidence_id=m.EvidenceId(f"authority-{locator}"),
                repository_id="repo",
                source_kind=m.EvidenceSourceKind.DOCUMENTATION,
                locator=locator,
                revision_or_fingerprint="rev",
            ),
            authority_kind=m.AuthorityKind.REPOSITORY_RULE,
            status=m.AuthorityStatus.ACCEPTED,
        )

    def _fixture(self, tmp: str):
        root = pathlib.Path(tmp) / "repo"
        (root / "docs").mkdir(parents=True)
        (root / ".span").mkdir()
        declaration = root / "docs" / "decl.json"
        declaration.write_text(
            json.dumps(
                {
                    "version": 4,
                    "source_id": "repo:repository",
                    "kind": "repository",
                    "scope": ".",
                    "documents": [],
                    "placements": [],
                }
            ),
            encoding="utf-8",
        )
        bootstrap = root / ".span" / "functional-pyramid.json"
        bootstrap.write_text(
            json.dumps(
                {
                    "version": 2,
                    "declaration_sources": [
                        {"locator": "docs/decl.json", "ranges": []}
                    ],
                }
            ),
            encoding="utf-8",
        )
        bindings = root / "docs" / "authority-bindings.json"
        binding = self._binding("docs/goals.md")
        bindings.write_text(json.dumps([m.to_canonical(binding)]), encoding="utf-8")
        data = pathlib.Path(tmp) / "data"
        data.mkdir()
        store = LifecycleStore(data / "repo.db", retention=DEFAULT_LIFECYCLE_RETENTION)
        try:
            store.register_repository(
                "repo",
                str(root.resolve()),
                authority_bindings=(binding,),
            )
        finally:
            store.close()
        inputs = [
            {
                "role": role,
                "locator": path.relative_to(root).as_posix(),
                "digest": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            for role, path in (
                ("bootstrap", bootstrap),
                ("declaration_source", declaration),
                ("authority_binding", bindings),
            )
        ]
        write_receipt(
            data,
            {
                "install_version": INSTALL_VERSION,
                "repos": [str(root)],
                "host_registration": {},
                "preflight_facts": {
                    str(root): {
                        "repository_id": "repo",
                        "governed_inputs": inputs,
                    }
                },
            },
        )
        return root, data, declaration, binding

    def test_matching_governed_inputs_report_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data, _, _ = self._fixture(tmp)
            result = probe_governed_provenance(data, "repo", root)
            self.assertEqual(result["state"], "PROVENANCE_MATCH")
            self.assertEqual(result["mismatches"], [])
            from span.shell.install.preflight import preflight_facts
            from span.shell.install.receipt import read_receipt

            receipt = read_receipt(data)
            entry = receipt["preflight_facts"][str(root)]
            wrong = {str(root.parent / "other"): entry}
            write_receipt(data, {**receipt, "preflight_facts": wrong})
            self.assertEqual(
                probe_governed_provenance(data, "repo", root)["state"],
                "PROVENANCE_MISMATCH",
            )
            with self.assertRaisesRegex(ValueError, "location conflicts"):
                preflight_facts((root,), prior_facts=wrong)
            for invalid in (
                {**wrong, str(root): entry},
                {str(root): {**entry, "governed_inputs": [None]}},
            ):
                write_receipt(data, {**receipt, "preflight_facts": invalid})
                with self.assertRaisesRegex(SystemExit, "input provenance"):
                    read_receipt(data)

    def test_changed_declaration_reports_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data, declaration, _ = self._fixture(tmp)
            declaration.write_text(
                declaration.read_text(encoding="utf-8") + "\n", encoding="utf-8"
            )
            from span.shell.install.preflight import preflight_facts
            from span.shell.install.receipt import read_receipt
            from span.shell.install.uninstall import _finish_uninstall_receipt

            receipt = read_receipt(data)
            prior = receipt["preflight_facts"]
            for targets in ((), (root,)):
                self.assertEqual(preflight_facts(targets, prior_facts=prior), prior)
            self.assertEqual(
                _finish_uninstall_receipt(data, receipt, False)["status"], "preserved"
            )
            result = probe_governed_provenance(data, "repo", root)
            self.assertEqual(result["state"], "PROVENANCE_MISMATCH")
            self.assertIn(
                "configured governance input has changed",
                {item["reason"] for item in result["mismatches"]},
            )

    def test_installed_binding_difference_reports_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data, _, _ = self._fixture(tmp)
            store = LifecycleStore(
                data / "repo.db", retention=DEFAULT_LIFECYCLE_RETENTION
            )
            try:
                store.register_repository(
                    "repo",
                    str(root.resolve()),
                    authority_bindings=(self._binding("docs/other.md"),),
                )
            finally:
                store.close()
            result = probe_governed_provenance(data, "repo", root)
            self.assertEqual(result["state"], "PROVENANCE_MISMATCH")
            self.assertIn(
                "installed authority differs from the supplied configuration",
                {item["reason"] for item in result["mismatches"]},
            )

    def test_absent_recorded_inputs_report_not_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()
            data = pathlib.Path(tmp) / "data"
            data.mkdir()
            write_receipt(
                data,
                {
                    "install_version": INSTALL_VERSION,
                    "repos": [str(root)],
                    "host_registration": {},
                },
            )
            result = probe_governed_provenance(data, "repo", root)
            self.assertEqual(result["state"], "PROVENANCE_NOT_RECORDED")


if __name__ == "__main__":
    unittest.main()
