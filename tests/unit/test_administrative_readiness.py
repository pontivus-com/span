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
from span.shell.install.preflight import preflight_facts
from span.shell.install.receipt import PENDING_EFFECTS, read_receipt, write_receipt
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


def _ready(
    data: pathlib.Path,
    repository_id: str,
    root: pathlib.Path,
    *,
    bindings: tuple[m.AuthorityBinding, ...] | None = None,
    seeds: tuple[m.EvidenceRef, ...] = (),
) -> None:
    data.mkdir(parents=True, exist_ok=True)
    store = LifecycleStore(
        data / f"{repository_id}.db", retention=DEFAULT_LIFECYCLE_RETENTION
    )
    try:
        store.register_repository(
            repository_id,
            str(root.resolve()),
            authority_bindings=bindings,
            authority_seeds=seeds,
        )
    finally:
        store.close()


def _repo_paths(tmp, *, data_exists=False):
    root, data = pathlib.Path(tmp) / "repo", pathlib.Path(tmp) / "data"
    root.mkdir()
    if data_exists:
        data.mkdir()
    return root, data


def _receipt(root, **facts):
    return {
        "install_version": INSTALL_VERSION,
        "repos": [str(root)],
        "host_registration": {},
        **facts,
    }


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
            _ready(data, "repo", root, bindings=(binding,))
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
            root, data = _repo_paths(tmp)
            _ready(data, "repo", root)
            readiness = probe_store(data, "repo")
            self.assertTrue(readiness.ready)
            self.assertEqual(readiness.expected_version, 16)
            self.assertEqual(readiness.bound_root, str(root.resolve()))

    def test_prior_same_schema_format_is_not_ready(self):
        from span.shell.readiness import probe_functional_pyramid_installation_store
        from span.shell.store_transition_types import PRIOR_FORMAT_IDENTITY

        with tempfile.TemporaryDirectory() as tmp:
            root, data = _repo_paths(tmp)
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
            root, data = _repo_paths(tmp, data_exists=True)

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
            root, data = _repo_paths(tmp, data_exists=True)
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
    def setUp(self):
        self.declarations = {}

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
        _ready(data, root.name, root, bindings=(binding,))
        from span.core.functional_pyramid import decode_functional_pyramid_declaration

        self.declarations[root.name] = decode_functional_pyramid_declaration(
            source.read_text(),
            repository_id=root.name,
            declaration_locator="declaration.json",
        )[0]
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
                declarations=tuple(
                    (member.repository_id, self.declarations[member.repository_id])
                    for member in members
                ),
            )
            transaction.set_current_pyramid(
                pyramid_id=identity, version=version, members=members
            )

    def test_ordinary_excluded_and_explicit_governed_intent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data = _repo_paths(tmp)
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
                receipt = _receipt(
                    root, governed_initialization={"repo": {"root": str(root)}}
                )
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
            root, data = _repo_paths(tmp, data_exists=True)
            governed = "pending_governed_initialization"
            for key, pending in (
                (governed, {"backup_manifest_digest": "digest"}),
                (governed, {"accepted_pyramid_id": "p"}),
                (governed, {"restore_intent": {"backup": "backup"}}),
                ("pending_installation_effects", {}),
            ):
                with self.subTest(key=key, pending=pending):
                    write_receipt(data, _receipt(root, **{key: pending}))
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

    def test_offline_upgrade_preserves_only_exact_accepted_sources(self):
        self._upgrade_fixture(write_after=False)

    def test_offline_upgrade_requires_reconciliation_after_writes(self):
        self._upgrade_fixture(write_after=True)

    def _upgrade_fixture(self, *, write_after):
        import sqlite3
        from span.shell import store_transition as transition
        from span.shell.sqlite_store.functional_pyramid import (
            FunctionalPyramidInstallationStore,
            FunctionalPyramidInstallationSchemaError,
            functional_pyramid_installation_path,
        )

        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            data = base / "data"
            data.mkdir()
            root = base / "demo"
            member = self._member(data, root)
            store = self._installation(data)
            self._activate(store, "active", (member,))
            store.close()
            path = functional_pyramid_installation_path(data)
            with sqlite3.connect(path) as db:
                db.execute(
                    "ALTER TABLE functional_pyramid_versions DROP COLUMN declarations_json"
                )
                db.execute(
                    "ALTER TABLE functional_pyramid_versions DROP COLUMN declarations_digest"
                )
                db.execute("UPDATE meta SET value='2' WHERE key='schema_version'")
            before = path.read_bytes()
            repo = (data / "demo.db").read_bytes()
            with self.assertRaises(FunctionalPyramidInstallationSchemaError):
                FunctionalPyramidInstallationStore(
                    path, retention=DEFAULT_LIFECYCLE_RETENTION
                )
            source = root / "declaration.json"
            original = source.read_bytes()
            source.write_bytes(original.replace(b"demo:repository", b"demo:other_name"))
            with self.assertRaisesRegex(
                transition.TransitionError, "demo/declaration.json"
            ):
                transition._apply_installation_cutover(data, (root,))
            self.assertEqual(path.read_bytes(), before)
            source.write_bytes(original)
            reports = transition.dispatch_installation(
                data, (root,), transition.TransitionPhase.APPLY
            )
            self.assertEqual(
                [report.repository_id for report in reports if report.changed],
                ["installation"],
            )
            transition.dispatch_installation(
                data, (root,), transition.TransitionPhase.VERIFY
            )
            self.assertEqual((data / "demo.db").read_bytes(), repo)
            source.unlink()
            restarted = FunctionalPyramidInstallationStore(
                path, retention=DEFAULT_LIFECYCLE_RETENTION
            )
            try:
                self.assertEqual(
                    restarted.pyramid_declarations(
                        m.FunctionalPyramidId("active"), m.FunctionalPyramidVersion(1)
                    ),
                    (("demo", self.declarations["demo"]),),
                )
            finally:
                restarted.close()
            if write_after:
                with sqlite3.connect(path) as db:
                    db.execute("INSERT INTO meta VALUES('new-write','kept')")
                with self.assertRaisesRegex(
                    transition.TransitionError, "reconciliation"
                ):
                    transition._rollback_installation_cutover(data, (root,))
                with sqlite3.connect(path) as db:
                    self.assertEqual(
                        db.execute(
                            "SELECT value FROM meta WHERE key='new-write'"
                        ).fetchone()[0],
                        "kept",
                    )
                return
            transition._rollback_installation_cutover(data, (root,))
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual((data / "demo.db").read_bytes(), repo)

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
            repo, data = _repo_paths(tmp, data_exists=True)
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
            root, data = _repo_paths(tmp)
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
        declaration = root / "docs/decl.json"
        declaration.write_text(
            json.dumps(
                dict(
                    version=4,
                    source_id="repo:repository",
                    kind="repository",
                    scope=".",
                    documents=[],
                    placements=[],
                )
            )
        )
        bootstrap = root / ".span/functional-pyramid.json"
        source = {"locator": "docs/decl.json", "ranges": []}
        bootstrap.write_text(
            json.dumps({"version": 2, "declaration_sources": [source]})
        )
        bindings = root / "docs/authority-bindings.json"
        seeds = root / "docs/authority-seeds.json"
        binding = self._binding("docs/goals.md")
        seed = binding.evidence_ref
        declared = m.EvidenceRef(
            m.EvidenceId("submitted-seed"), "repo", seed.source_kind, seed.locator
        )
        bindings.write_text(json.dumps([m.to_canonical(binding)]))
        seeds.write_text(json.dumps([m.to_canonical(declared)]))
        data = pathlib.Path(tmp) / "data"
        _ready(data, "repo", root, bindings=(binding,), seeds=(seed,))
        facts = preflight_facts(
            (root,),
            seed_files=(("repo", str(seeds)),),
            binding_files=(("repo", str(bindings)),),
        )
        write_receipt(data, _receipt(root, preflight_facts=facts))
        return root, data, declaration, binding

    def test_matching_governed_inputs_report_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data, _, _ = self._fixture(tmp)
            result = probe_governed_provenance(data, "repo", root)
            self.assertEqual(result["state"], "PROVENANCE_MATCH")
            self.assertEqual(result["mismatches"], [])

            receipt = read_receipt(data)
            entry = receipt["preflight_facts"][str(root)]
            self.assertEqual(
                {item["role"] for item in entry["governed_inputs"]},
                set(
                    "bootstrap declaration_source authority_seed authority_binding".split()
                ),
            )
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
            root, data, _, binding = self._fixture(tmp)
            other = self._binding("docs/other.md")
            for role, bindings, seeds in (
                ("bindings", (other,), (binding.evidence_ref,)),
                ("seeds", (binding,), (other.evidence_ref,)),
            ):
                _ready(data, "repo", root, bindings=bindings, seeds=seeds)
                result = probe_governed_provenance(data, "repo", root)
                self.assertEqual(result["state"], "PROVENANCE_MISMATCH")
                self.assertEqual(
                    result["mismatches"],
                    [
                        {
                            "locator": str(root / f"docs/authority-{role}.json"),
                            "reason": "installed authority differs from the supplied configuration",
                        }
                    ],
                )
            seed_file = root / "docs/authority-seeds.json"
            seed_file.write_text("[]")
            receipt = read_receipt(data)
            prior = receipt["preflight_facts"]
            pending = preflight_facts(
                (root,), seed_files=(("repo", str(seed_file)),), prior_facts=prior
            )
            _ready(data, "repo", root, bindings=(binding,))
            receipt[PENDING_EFFECTS] = {"preflight_facts": pending}
            for pending_setup, state in (
                (False, "PROVENANCE_MISMATCH"),
                (True, "PROVENANCE_MATCH"),
            ):
                result = probe_governed_provenance(
                    data,
                    "repo",
                    root,
                    pending_setup=pending_setup,
                    receipt_context=receipt,
                )
                self.assertEqual(result["state"], state)

    def test_absent_recorded_inputs_report_not_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, data = _repo_paths(tmp, data_exists=True)
            write_receipt(data, _receipt(root))
            result = probe_governed_provenance(data, "repo", root)
            self.assertEqual(result["state"], "PROVENANCE_NOT_RECORDED")
            from span.shell.install.governed import guidance_protected_paths
            from span.shell.install.uninstall import _finish_uninstall_receipt

            seed_file = root / "seeds.json"
            seed_file.write_text("[]")
            _ready(data, "repo", root)
            receipt = read_receipt(data)
            receipt["preflight_facts"] = preflight_facts(
                (root,), seed_files=(("repo", str(seed_file)),)
            )
            write_receipt(data, receipt)
            self.assertEqual(
                guidance_protected_paths(data, (root,), receipt), {seed_file}
            )
            self.assertEqual(
                _finish_uninstall_receipt(data, receipt, False)["status"], "preserved"
            )
            self.assertEqual(
                probe_governed_provenance(data, "repo", root)["state"],
                "PROVENANCE_MATCH",
            )


if __name__ == "__main__":
    unittest.main()
