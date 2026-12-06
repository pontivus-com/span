"""Unit tests for repository-portable backup, load, rebind and reaping."""

import datetime
import json
import pathlib
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "src"))

from span.shell import install
from span.shell.install import repository_backup
from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
from span.shell.readiness import probe_store
from span.shell.sqlite_store.lifecycle import LifecycleStore

NOW = datetime.datetime(2026, 11, 16, 12, 0, tzinfo=datetime.timezone.utc)


def _make_store(path, root):
    root.mkdir(parents=True, exist_ok=True)
    store = LifecycleStore(
        path, retention=DEFAULT_LIFECYCLE_RETENTION, clock=lambda: NOW
    )
    try:
        store.register_repository(root.name, str(root))
    finally:
        store.close()


class RepositoryBackupTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name)
        self.source = self.base / "source" / "repo"
        self.data = self.base / "source-data"
        self.data.mkdir()
        _make_store(self.data / "repo.db", self.source)
        self.target = self.base / "deploy" / "repo"
        self.target.mkdir(parents=True)
        self.target_data = self.base / "target-data"
        self.target_data.mkdir()

    def _backup(self):
        return pathlib.Path(install.create_repository_backup(self.source, self.data))

    def test_backup_writes_repository_artifact_and_verifies(self):
        artifact = self._backup()
        self.assertEqual(artifact.parent, self.source / ".span" / "backups")
        self.assertTrue((artifact / "repo.db").is_file())
        manifest = json.loads((artifact / "manifest.json").read_text())
        self.assertEqual(manifest["repository_id"], "repo")
        self.assertEqual(manifest["source_root"], str(self.source.resolve()))
        self.assertEqual(manifest["artifact"]["database"]["schema_version"], 16)
        self.assertTrue(
            (artifact / "manifest.sha256").read_text().endswith("  manifest.json\n")
        )
        report = install.verify_repository_backup(artifact)
        self.assertTrue(report.ok, report.failures)

    def test_verify_detects_tampering_and_legacy_schema(self):
        artifact = self._backup()
        with (artifact / "repo.db").open("ab") as handle:
            handle.write(b"tampered")
        report = install.verify_repository_backup(artifact)
        self.assertFalse(report.ok)
        self.assertTrue(any("sha256" in item for item in report.failures))

    def test_load_refuses_incompatible_format_before_replacement(self):
        destination = self.target_data / "repo.db"
        _make_store(destination, self.target)
        before = destination.read_bytes()
        for marker in ("beta5-pub-contract-v1", "unknown-format", None):
            with self.subTest(marker=marker):
                with sqlite3.connect(self.data / "repo.db") as db:
                    db.execute("DELETE FROM meta WHERE key='format_identity'")
                    if marker is not None:
                        db.execute(
                            "INSERT INTO meta VALUES('format_identity', ?)", (marker,)
                        )
                db.close()
                artifact = self._backup()
                self.assertFalse(install.verify_repository_backup(artifact).ok)
                with self.assertRaises(SystemExit):
                    install.load_repository_backup(
                        self.target, self.target_data, artifact=artifact
                    )
                self.assertEqual(destination.read_bytes(), before)
                self.assertFalse((self.target_data / "backups").exists())

    def test_load_into_clone_rebinds_and_is_ready(self):
        result = install.load_repository_backup(
            self.target, self.target_data, artifact=self._backup()
        )
        self.assertEqual(result.rebound_from, str(self.source.resolve()))
        self.assertEqual(result.pre_load_backup, None)
        readiness = probe_store(self.target_data, "repo")
        self.assertTrue(readiness.ready, readiness.action)
        self.assertEqual(readiness.bound_root, str(self.target.resolve()))
        self.assertTrue(pathlib.Path(result.restored_store).is_file())

    def test_load_snapshots_an_existing_store(self):
        _make_store(self.target_data / "repo.db", self.target)
        result = install.load_repository_backup(
            self.target, self.target_data, artifact=self._backup()
        )
        self.assertIsNotNone(result.pre_load_backup)
        self.assertTrue(pathlib.Path(result.pre_load_backup, "manifest.json").is_file())

    def test_load_refuses_a_renamed_clone(self):
        other = self.base / "deploy" / "other"
        other.mkdir(parents=True)
        with self.assertRaises(SystemExit):
            install.load_repository_backup(
                other, self.target_data, artifact=self._backup()
            )

    def test_load_refuses_a_held_store(self):
        _make_store(self.target_data / "repo.db", self.target)
        artifact = self._backup()
        holder = sqlite3.connect(
            str(self.target_data / "repo.db"), isolation_level=None
        )
        try:
            holder.execute("PRAGMA locking_mode = EXCLUSIVE")
            holder.execute("BEGIN EXCLUSIVE")
            with self.assertRaises(SystemExit):
                install.load_repository_backup(
                    self.target, self.target_data, artifact=artifact
                )
        finally:
            holder.close()

    def test_backup_refuses_a_wrong_checkout(self):
        other = self.base / "other" / "repo"
        other.mkdir(parents=True)
        with self.assertRaises(SystemExit):
            install.create_repository_backup(other, self.data)

    def test_reap_requires_explicit_keep_and_leaves_unmanaged(self):
        with mock.patch.object(
            repository_backup,
            "utc_stamp",
            side_effect=[
                "20260101T000000",
                "20260102T000000",
                "20260103T000000",
            ],
        ):
            for _ in range(3):
                self._backup()
        directory = self.source / ".span" / "backups"
        unmanaged = directory / "notes"
        unmanaged.mkdir()
        (unmanaged / "keep.txt").write_text("evidence\n")

        report = install.reap_repository_backups(self.source, 2)
        self.assertEqual(len(report["kept"]), 2)
        self.assertEqual(len(report["reaped"]), 1)
        self.assertFalse((directory / "20260101T000000").exists())
        self.assertTrue(unmanaged.is_dir())
        with self.assertRaises(SystemExit):
            install.reap_repository_backups(self.source, None)

        report = install.reap_repository_backups(self.source, 0, dry_run=True)
        self.assertEqual(len(report["reaped"]), 2)
        self.assertTrue((directory / "20260102T000000").exists())


if __name__ == "__main__":
    unittest.main()
