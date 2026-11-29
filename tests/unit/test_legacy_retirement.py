"""Exercise offline retirement only against isolated synthetic installations."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from span.shell.install import legacy_retirement as retirement
from span.shell.install.backup_io import logical_database_digest
from span.shell.install.cli import main
from span.shell.sqlite_ownership import store_use_ownership


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _digest(path: Path) -> str:
    with sqlite3.connect(path) as connection:
        return logical_database_digest(connection)


class Installation:
    def __init__(self, root: Path):
        self.data = root / "data"
        self.venv = root / "runtime" / "venv"
        self.tools = self.venv.parent / "tools"
        self.package = self.tools / "node_modules/@nanonets/graft"
        self.binary = self.tools / "node_modules/.bin/graft"
        self.target = root / "target"
        self.target.mkdir()
        self.source = self.target / "source.py"
        self.source.write_text("source", encoding="utf-8")
        self.venv.mkdir(parents=True)
        self.cache = self.data / "structural/target"
        _write(self.cache / ".graph/wiring.json", {"wiring": []})
        (self.cache / "card.md").write_text("# card.py\n", encoding="utf-8")
        (self.cache / "INDEX.md").write_text("# graft — repo map\n", encoding="utf-8")
        self.database = self.data / "target.db"
        self.installation_db = self.data / "installation/functional-pyramid.db"
        self.installation_db.parent.mkdir()
        for db in (self.database, self.installation_db):
            with sqlite3.connect(db) as connection:
                connection.execute("CREATE TABLE retained(value TEXT)")
                connection.execute("INSERT INTO retained VALUES ('preserve')")
                if db == self.database:
                    connection.execute(
                        "CREATE TABLE repositories(repository_id TEXT, root TEXT)"
                    )
                    connection.execute(
                        "INSERT INTO repositories VALUES (?, ?)",
                        ("target", str(self.target)),
                    )
        self.receipt = self.data / "install.json"
        self.receipt_value = {
            "install_version": 2,
            "data_dir": str(self.data),
            "venv_dir": str(self.venv),
            "repos": [str(self.target)],
            "host_registration": {"hooks": {}},
            "structural_indexer": {"managed": True, "version": "0.25.0"},
        }
        _write(self.receipt, self.receipt_value)
        self.pointer = self.data / "structural-indexer.json"
        _write(
            self.pointer,
            {
                "package": "@nanonets/graft",
                "version": "0.25.0",
                "binary": str(self.binary),
            },
        )
        _write(
            self.tools / "package.json", {"dependencies": {"@nanonets/graft": "0.25.0"}}
        )
        _write(
            self.tools / "package-lock.json",
            {"packages": {"node_modules/@nanonets/graft": {"version": "0.25.0"}}},
        )
        _write(
            self.package / "package.json",
            {
                "name": "@nanonets/graft",
                "version": "0.25.0",
                "files": ["dist"],
                "bin": {"graft": "./dist/index.js"},
            },
        )
        (self.package / "dist").mkdir()
        (self.package / "dist/index.js").write_text("fixture", encoding="utf-8")
        self.binary.parent.mkdir()
        self.binary.symlink_to("../@nanonets/graft/dist/index.js")
        self.unrelated = self.tools / "node_modules/independent/package.json"
        _write(self.unrelated, {"name": "independent"})
        self.host = root / "host.json"
        _write(self.host, {"host": "preserve"})

    def run(self, *args: str) -> None:
        main(
            [
                "--retire-legacy-index",
                "--data-dir",
                str(self.data),
                "--venv-dir",
                str(self.venv),
                *args,
            ]
        )


@pytest.fixture
def installation(tmp_path, monkeypatch):
    # The real process probe has its own subprocess test below.
    monkeypatch.setattr(retirement, "_assert_legacy_quiescent", lambda *_: None)
    return Installation(tmp_path)


def test_dry_run_and_retirement_preserve_installation(installation, capsys):
    item = installation
    paths = (item.receipt, item.source, item.host, item.unrelated)
    content = {path: path.read_bytes() for path in paths}
    dbs = (item.database, item.installation_db)
    digests = {path: _digest(path) for path in dbs}
    item.run("--dry-run")
    planned = json.loads(capsys.readouterr().out)
    assert planned["status"] == "planned"
    assert str(item.pointer) in planned["paths"]
    assert not (item.data / ".install.lock").exists()
    assert not (item.data / ".store-use.lock").exists()
    assert item.cache.exists() and item.binary.is_symlink()
    item.run()
    assert json.loads(capsys.readouterr().out)["status"] == "retired"
    assert not item.pointer.exists()
    assert not item.cache.exists()
    assert not item.package.exists()
    assert not item.binary.is_symlink()
    assert all(path.read_bytes() == value for path, value in content.items())
    assert all(_digest(path) == value for path, value in digests.items())
    item.run()
    assert json.loads(capsys.readouterr().out)["status"] == "already_absent"


@pytest.mark.parametrize("flag", ["--verify-only", "--uninstall", "--backup"])
def test_incompatible_operations_refuse_before_ownership(installation, flag):
    with pytest.raises(SystemExit):
        installation.run(flag)
    assert installation.pointer.exists()
    assert not (installation.data / ".install.lock").exists()


def test_pending_setup_blocks_retirement(installation):
    item = installation
    item.receipt_value["pending_governed_initialization"] = {}
    _write(item.receipt, item.receipt_value)
    with pytest.raises(SystemExit, match="pending governed setup"):
        item.run()
    assert item.pointer.exists() and item.cache.exists()


@pytest.mark.parametrize(
    "conflict",
    ["missing_pointer", "unregistered_cache", "unknown_entry", "override", "symlink"],
)
def test_conflicts_preserve_artifacts(installation, conflict):
    item = installation
    if conflict == "missing_pointer":
        item.pointer.unlink()
    elif conflict == "unregistered_cache":
        (item.cache.parent / "unregistered").mkdir()
    elif conflict == "unknown_entry":
        (item.cache / "unrelated.py").write_text("preserve", encoding="utf-8")
    elif conflict == "override":
        _write(
            item.pointer,
            {
                "package": "@nanonets/graft",
                "version": "0.25.0",
                "binary": str(item.source),
            },
        )
    else:
        (item.cache / "link.md").symlink_to(item.source)
    with pytest.raises(SystemExit, match="legacy retirement conflict"):
        item.run()
    assert item.cache.exists() and item.package.exists()
    assert item.source.read_text(encoding="utf-8") == "source"


def test_runtime_lease_blocks_retirement(installation):
    item = installation
    with store_use_ownership(item.data, exclusive=True):
        with pytest.raises(SystemExit):
            item.run()
    assert item.pointer.exists() and item.cache.exists()


def test_partial_retirement_preserves_pointer_and_can_resume(installation, monkeypatch):
    item = installation
    remove = retirement._remove_one

    def interrupted(path, expected, ancestors):
        if path == item.package / "package.json":
            raise OSError("fixture interruption")
        remove(path, expected, ancestors)

    with monkeypatch.context() as patch:
        patch.setattr(retirement, "_remove_one", interrupted)
        with pytest.raises(SystemExit, match="fixture interruption"):
            item.run()
    assert item.pointer.exists()
    assert (item.package / "package.json").exists()
    assert not item.cache.exists()
    item.run()
    assert not item.pointer.exists() and not item.package.exists()


def test_new_artifact_before_deletion_refuses(installation, monkeypatch):
    item = installation
    calls = 0

    def inject(*_):
        nonlocal calls
        calls += 1
        if calls == 2:
            (item.cache.parent / "unexpected").mkdir()

    monkeypatch.setattr(retirement, "_assert_legacy_quiescent", inject)
    with pytest.raises(SystemExit, match="unreceipted legacy cache"):
        item.run()
    assert item.pointer.exists() and item.cache.exists()


def test_legacy_process_probe_detects_fixture_process(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)", f"--data-dir={data}"]
    )
    try:
        monkeypatch.setattr(
            retirement, "_processes", lambda: iter((Path(f"/proc/{process.pid}"),))
        )
        with pytest.raises(ValueError, match="installation process is live"):
            retirement._assert_legacy_quiescent(data, tmp_path / "tools")
    finally:
        process.terminate()
        process.wait(timeout=5)


@pytest.mark.parametrize("entry", [".graph/extra.json", ".cache/extract.json", "foreign.md"])
def test_unverified_cache_shapes_are_never_removed(installation, entry):
    path = installation.cache / entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# unrelated source\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="legacy retirement conflict"):
        installation.run()
    assert path.is_file()
    assert installation.pointer.exists()
    assert installation.package.exists()


def test_unreadable_legacy_process_evidence_is_a_conflict(tmp_path, monkeypatch):
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        proc = Path(f"/proc/{process.pid}")
        monkeypatch.setattr(retirement, "_processes", lambda: iter((proc,)))

        def denied(_path):
            raise PermissionError("fixture process metadata unavailable")

        monkeypatch.setattr(retirement.os, "readlink", denied)
        with pytest.raises(ValueError, match="cannot establish quiescence"):
            retirement._assert_legacy_quiescent(tmp_path / "data", tmp_path / "tools")
    finally:
        process.terminate()
        process.wait(timeout=5)
