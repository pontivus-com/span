"""Offline retirement of the former installer-managed navigation provider.

Only the explicit maintenance dispatcher calls this owner, under administrative
and exclusive store-use leases. Dry-run has no lease or write side effects.
"""

from __future__ import annotations

import contextlib
import json
import os
import sqlite3
import stat
from pathlib import Path
from typing import Iterator

from span.shell.install.backup_io import logical_database_digest
from span.shell.install.receipt import _validate_current_receipt, pending_effects

_PACKAGE = "@nanonets/graft"
_VERSION = "0.25.0"
_POINTER = "structural-indexer.json"
_INSTALLATION_DB = "installation/functional-pyramid.db"


def _absolute(path: Path) -> Path:
    return Path(os.path.abspath(path))


@contextlib.contextmanager
def _directory_fd(
    path: Path, expected: dict[Path, tuple[int, ...]] | None = None
) -> Iterator[int]:
    """Open each component without following a symlink."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open("/", flags)
    try:
        location = Path("/")
        for component in _absolute(path).parts[1:]:
            child = os.open(component, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            location /= component
            if expected is not None and location in expected:
                if _directory_identity(os.fstat(fd)) != expected[location]:
                    raise ValueError(f"artifact ancestor identity changed: {location}")
        yield fd
    finally:
        os.close(fd)


def _entry(path: Path) -> os.stat_result | None:
    try:
        with _directory_fd(path.parent) as fd:
            return os.stat(path.name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return None


def _owned(path: Path, value: os.stat_result, *, link: bool = False) -> None:
    if value.st_uid != os.geteuid():
        raise ValueError(f"unexpected artifact owner: {path}")
    if stat.S_ISDIR(value.st_mode):
        return
    if stat.S_ISREG(value.st_mode) and value.st_nlink == 1:
        return
    if link and stat.S_ISLNK(value.st_mode):
        return
    raise ValueError(f"unexpected artifact type or shared inode: {path}")


def _identity(value: os.stat_result) -> tuple[int, ...]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_uid,
        value.st_nlink,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def _directory_identity(value: os.stat_result) -> tuple[int, ...]:
    return (value.st_dev, value.st_ino, value.st_mode, value.st_uid)


def _children(path: Path) -> tuple[Path, ...]:
    with _directory_fd(path) as fd:
        return tuple(path / name for name in sorted(os.listdir(fd)))


def _bytes(path: Path) -> bytes:
    with _directory_fd(path.parent) as parent:
        fd = os.open(
            path.name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
            dir_fd=parent,
        )
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())
            _owned(path, before)
            if not stat.S_ISREG(before.st_mode):
                raise ValueError(f"not a regular metadata file: {path}")
            content = stream.read()
            if _identity(before) != _identity(os.fstat(stream.fileno())):
                raise ValueError(f"metadata changed during inspection: {path}")
    return content


def _object(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ValueError(f"invalid {label}")
    return dict(value)


def _metadata(path: Path) -> dict[str, object]:
    return _object(json.loads(_bytes(path)), str(path))


def _safe_relative(value: object) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError("invalid package-owned relative path")
    value = value.removeprefix("./")
    path = Path(value)
    if path.is_absolute() or any(part in ("", ".", "..") for part in value.split("/")):
        raise ValueError("noncanonical package-owned relative path")
    if any(char in value for char in "*?[]\\"):
        raise ValueError("package ownership pattern is not an exact path")
    return path


def validate_locations(data_dir: Path, venv_dir: Path) -> None:
    """Reject symlinked location components before either lease is acquired."""
    try:
        for original in (data_dir, venv_dir):
            if ".." in original.parts:
                raise ValueError(f"noncanonical installation location: {original}")
            path = _absolute(original)
            for parent in (*reversed(path.parents), path):
                if parent == Path("/"):
                    continue
                value = _entry(parent)
                if value is not None and not stat.S_ISDIR(value.st_mode):
                    raise ValueError(f"non-directory or symlink location: {parent}")
    except (OSError, ValueError) as exc:
        raise SystemExit(f"legacy retirement conflict: {exc}") from None


def _legacy_id(repository_id: str) -> str:
    # Exact mapping used by the retired provider; no new identity grammar.
    cleaned = "".join(
        c if (c.isalnum() or c in ("-", "_", ".")) else "_" for c in repository_id
    ).strip("._")
    return cleaned or "repo"


def _processes() -> Iterator[Path]:
    return Path("/proc").iterdir()


def _assert_legacy_quiescent(data: Path, tools: Path) -> None:
    """Check same-user legacy processes independently of modern leases."""
    commands = {
        "span-mcp",
        "span-hook",
        "span-hooks",
        "span-install",
        "span-install-verify",
        "install-span.py",
        "span.shell.mcp_server",
        "span.shell.hooks",
        "span.shell.install_verify",
    }
    roots = (str(data), str(tools))

    def within(argument: str) -> bool:
        return any(
            argument == root or argument.startswith(root + "/") for root in roots
        )

    for process in _processes():
        if not process.name.isdecimal() or int(process.name) == os.getpid():
            continue
        try:
            if process.stat().st_uid != os.geteuid():
                continue
            arguments = (process / "cmdline").read_bytes().split(b"\0")
            for raw in arguments:
                argument = os.fsdecode(raw)
                if Path(argument).name in commands or argument in commands:
                    raise ValueError(f"legacy Span process is live: PID {process.name}")
                if within(argument) or (
                    "=" in argument and within(argument.split("=", 1)[1])
                ):
                    raise ValueError(
                        f"installation process is live: PID {process.name}"
                    )
            for name in ("cwd", "exe"):
                try:
                    destination = os.readlink(process / name)
                except FileNotFoundError:
                    continue
                if within(destination):
                    raise ValueError(
                        f"installation process is live: PID {process.name}"
                    )
            for handle in (process / "fd").iterdir():
                try:
                    destination = os.readlink(handle)
                except FileNotFoundError:
                    continue
                if within(destination):
                    raise ValueError(
                        f"installation artifact is open: PID {process.name}"
                    )
        except (FileNotFoundError, ProcessLookupError):
            continue
        except PermissionError as exc:
            raise ValueError(
                f"cannot establish quiescence for PID {process.name}"
            ) from exc


def _tree(path: Path, *, device: int | None = None) -> dict[Path, os.stat_result]:
    value = _entry(path)
    if value is None:
        return {}
    _owned(path, value)
    if device is not None and value.st_dev != device:
        raise ValueError(f"artifact crosses filesystem boundary: {path}")
    if not stat.S_ISDIR(value.st_mode):
        return {path: value}
    result: dict[Path, os.stat_result] = {}
    for child in _children(path):
        result.update(_tree(child, device=value.st_dev))
    result[path] = value
    return result


def _cache_card(path: Path, expected: os.stat_result, relative: Path) -> None:
    """Recognize generated card identity without retaining its source text."""
    with _directory_fd(path.parent) as parent:
        fd = os.open(
            path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent
        )
        with os.fdopen(fd, "rb") as stream:
            if _identity(os.fstat(stream.fileno())) != _identity(expected):
                raise ValueError(f"cache card changed during inspection: {path}")
            limit = os.fpathconf(parent, "PC_PATH_MAX") + len(b"# \r\n")
            header = stream.readline(limit).rstrip(b"\r\n")
            if _identity(os.fstat(stream.fileno())) != _identity(expected):
                raise ValueError(f"cache card changed during inspection: {path}")
    if relative == Path("INDEX.md"):
        if header != b"# graft \xe2\x80\x94 repo map":
            raise ValueError(f"unknown generated index format: {path}")
    elif not header.startswith(b"# "):
        raise ValueError(f"unknown generated card format: {path}")
    else:
        source = Path(os.fsdecode(header[2:]))
        if (
            source.is_absolute()
            or ".." in source.parts
            or source.with_suffix(".md") != relative
        ):
            raise ValueError(f"unknown generated card identity: {path}")


def _cache_nodes(path: Path) -> dict[Path, os.stat_result]:
    value = _entry(path)
    if value is None or not stat.S_ISDIR(value.st_mode):
        raise ValueError(f"cache is not an owned directory: {path}")
    nodes = _tree(path)
    for child, identity in nodes.items():
        if child == path:
            continue
        relative = child.relative_to(path)
        directory = stat.S_ISDIR(identity.st_mode)
        if relative == Path(".graph"):
            if not directory:
                raise ValueError(f"unexpected graph entry type: {child}")
        elif relative == Path(".graph/wiring.json"):
            if directory:
                raise ValueError(f"unexpected graph entry type: {child}")
        elif any(part.startswith(".") for part in relative.parts):
            raise ValueError(f"unverified cache entry: {child}")
        elif not directory:
            if child.suffix != ".md":
                raise ValueError(f"unexpected cache entry: {child}")
            _cache_card(child, identity, relative)
    return nodes


def _package_nodes(
    tools: Path, package: Path, binary: Path
) -> dict[Path, os.stat_result]:
    value = _entry(package)
    link = _entry(binary)
    if value is None and link is None:
        return {}
    manifest = _metadata(tools / "package.json")
    dependencies = _object(manifest.get("dependencies"), "managed dependencies")
    if dependencies.get(_PACKAGE) not in (_VERSION, "^" + _VERSION, "~" + _VERSION):
        raise ValueError("managed package declaration does not match the legacy pin")
    lock = _metadata(tools / "package-lock.json")
    entries = _object(lock.get("packages"), "managed package lock")
    locked = _object(entries.get("node_modules/" + _PACKAGE), "locked Graft package")
    if locked.get("version") != _VERSION:
        raise ValueError("managed package lock does not match the legacy pin")
    if value is None or not stat.S_ISDIR(value.st_mode):
        raise ValueError("legacy binary has no verified owned package")
    nodes = _tree(package)
    metadata_path = package / "package.json"
    if metadata_path not in nodes:
        if link is not None or set(nodes) != {package}:
            raise ValueError("legacy package metadata missing with surviving entries")
        return nodes
    metadata = _metadata(metadata_path)
    if metadata.get("name") != _PACKAGE or metadata.get("version") != _VERSION:
        raise ValueError("installed package identity does not match the legacy pin")
    declared = metadata.get("files")
    if not isinstance(declared, list):
        raise ValueError("installed package lacks exact file ownership metadata")
    owned = tuple(_safe_relative(item) for item in declared)
    bin_map = _object(metadata.get("bin"), "managed package binary map")
    bin_target = _safe_relative(bin_map.get("graft"))
    owned += (bin_target,)
    for field in ("main", "types", "typings"):
        if isinstance(metadata.get(field), str):
            owned += (_safe_relative(metadata[field]),)
    for path in nodes:
        if path in (package, metadata_path):
            continue
        relative = path.relative_to(package)
        standard = len(relative.parts) == 1 and relative.name.upper().startswith(
            ("README", "LICENSE", "LICENCE", "CHANGELOG", "NOTICE")
        )
        if not standard and not any(
            relative == item
            or relative.is_relative_to(item)
            or item.is_relative_to(relative)
            for item in owned
        ):
            raise ValueError(f"unexpected managed package entry: {path}")
    ordered: dict[Path, os.stat_result] = {}
    if link is not None:
        _owned(binary, link, link=True)
        if not stat.S_ISLNK(link.st_mode):
            raise ValueError("managed binary is not the expected npm link")
        with _directory_fd(binary.parent) as fd:
            target = os.readlink(binary.name, dir_fd=fd)
        if (
            os.path.isabs(target)
            or _absolute(binary.parent / target) != package / bin_target
        ):
            raise ValueError(
                "managed binary link does not name its declared package entry"
            )
        ordered[binary] = link
    for path, identity in nodes.items():
        if path not in (metadata_path, package):
            ordered[path] = identity
    ordered[metadata_path] = nodes[metadata_path]
    ordered[package] = nodes[package]
    return ordered


def _databases(data: Path) -> tuple[Path, ...]:
    result = [path for path in _children(data) if path.suffix == ".db"]
    installation = data / _INSTALLATION_DB
    if _entry(installation) is not None:
        result.append(installation)
    for path in result:
        value = _entry(path)
        if value is None or not stat.S_ISREG(value.st_mode):
            raise ValueError(f"unverifiable database path: {path}")
        _owned(path, value)
    return tuple(result)


@contextlib.contextmanager
def _connections(
    data: Path, *, dry_run: bool
) -> Iterator[dict[Path, sqlite3.Connection]]:
    from span.shell.sqlite_ownership import exclusive_ownership

    with contextlib.ExitStack() as stack:
        result: dict[Path, sqlite3.Connection] = {}
        for path in _databases(data):
            before = _entry(path)
            if before is None:
                raise ValueError(f"database disappeared during inspection: {path}")
            if dry_run:
                for suffix in ("-wal", "-journal"):
                    sidecar = _entry(Path(str(path) + suffix))
                    if sidecar is not None and sidecar.st_size:
                        raise ValueError(
                            f"dry-run cannot verify unsettled database: {path}"
                        )
                db = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
                result[path] = stack.enter_context(contextlib.closing(db))
            else:
                result[path] = stack.enter_context(exclusive_ownership(path))
            after = _entry(path)
            if after is None or _directory_identity(before) != _directory_identity(
                after
            ):
                raise ValueError(f"database identity changed during inspection: {path}")
        yield result


def _plan(
    data: Path,
    venv: Path,
    connections: dict[Path, sqlite3.Connection],
) -> tuple[dict[Path, os.stat_result], bytes]:
    tools = venv.parent / "tools"
    package = tools / "node_modules" / _PACKAGE
    binary = tools / "node_modules" / ".bin" / "graft"
    pointer = data / _POINTER
    structural = data / "structural"
    cache_paths = _children(structural) if _entry(structural) is not None else ()
    receipt_path = data / "install.json"
    receipt_bytes = _bytes(receipt_path) if _entry(receipt_path) is not None else b""
    try:
        receipt = (
            _validate_current_receipt(receipt_path, json.loads(receipt_bytes))
            if _entry(receipt_path) is not None
            else {}
        )
    except SystemExit as exc:
        raise ValueError("invalid installation receipt") from exc
    if pending_effects(receipt) is not None:
        raise ValueError(
            "resolve the pending governed setup or ordinary installation setup before retirement"
        )
    if not cache_paths and all(
        _entry(path) is None for path in (package, binary, pointer)
    ):
        return {}, receipt_bytes
    if not receipt or _entry(pointer) is None:
        raise ValueError("surviving legacy artifacts lack receipt or pointer ownership")
    if receipt.get("data_dir") != str(data) or receipt.get("venv_dir") != str(venv):
        raise ValueError(
            "receipt does not identify the selected installation locations"
        )
    provider = _object(receipt.get("structural_indexer"), "legacy provider receipt")
    if provider.get("managed") is not True or provider.get("version") != _VERSION:
        raise ValueError("legacy provider ownership is not established")
    if _metadata(pointer) != {
        "package": _PACKAGE,
        "version": _VERSION,
        "binary": str(binary),
    }:
        raise ValueError("legacy pointer does not identify the managed package/bin")
    repos = receipt.get("repos")
    if not isinstance(repos, list):
        raise ValueError("legacy receipt repository identities are unavailable")
    mapped: dict[str, str] = {}
    for root in repos:
        if not isinstance(root, str):
            raise ValueError("invalid registered root")
        target = Path(root)
        if (
            not target.is_absolute()
            or target.resolve() != target
            or not target.is_dir()
        ):
            raise ValueError(f"canonical registered root cannot be verified: {root}")
        if any(
            path.is_relative_to(target) or target.is_relative_to(path)
            for path in (data, tools)
        ):
            raise ValueError(f"installation artifact path overlaps a target: {root}")
        repository_id = target.name
        db = connections.get(data / f"{repository_id}.db")
        if db is None or db.execute(
            "SELECT repository_id,root FROM repositories"
        ).fetchall() != [(repository_id, root)]:
            raise ValueError(
                f"registered repository binding cannot be verified: {root}"
            )
        legacy_id = _legacy_id(repository_id)
        if legacy_id in mapped:
            raise ValueError(f"legacy cache mapping collision: {legacy_id}")
        mapped[legacy_id] = repository_id
    nodes: dict[Path, os.stat_result] = {}
    for cache in cache_paths:
        if cache.name not in mapped:
            raise ValueError(f"unreceipted legacy cache: {cache}")
        nodes.update(_cache_nodes(cache))
    nodes.update(_package_nodes(tools, package, binary))
    value = _entry(pointer)
    if value is None:
        raise ValueError("legacy pointer disappeared during inspection")
    _owned(pointer, value)
    if not stat.S_ISREG(value.st_mode):
        raise ValueError("legacy pointer is not a regular file")
    nodes[pointer] = value
    return nodes, receipt_bytes


def _verify_nodes(nodes: dict[Path, os.stat_result]) -> None:
    for path, expected in nodes.items():
        value = _entry(path)
        if value is None or _identity(value) != _identity(expected):
            raise ValueError(f"legacy artifact changed during inspection: {path}")


def _remove_one(
    path: Path, expected: os.stat_result, ancestors: dict[Path, tuple[int, ...]]
) -> None:
    with _directory_fd(path.parent, ancestors) as parent:
        current = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        if stat.S_ISDIR(expected.st_mode):
            # Removing its verified children changes the directory timestamp.
            if _directory_identity(current) != _directory_identity(expected):
                raise ValueError(f"legacy directory identity changed: {path}")
            os.rmdir(path.name, dir_fd=parent)
        else:
            if _identity(current) != _identity(expected):
                raise ValueError(f"legacy artifact identity changed: {path}")
            os.unlink(path.name, dir_fd=parent)
        os.fsync(parent)


def retire_legacy_index(data_dir: Path, venv_dir: Path, *, dry_run: bool) -> None:
    """Retire only currently verified owned paths, pointer last."""
    from span.shell.sqlite_ownership import StoreHeldError

    data, venv = _absolute(data_dir), _absolute(venv_dir)
    nodes: dict[Path, os.stat_result] = {}
    try:
        validate_locations(data, venv)
        if _entry(data) is None:
            tools = venv.parent / "tools" / "node_modules"
            if any(
                _entry(path) is not None
                for path in (tools / _PACKAGE, tools / ".bin" / "graft")
            ):
                raise ValueError(
                    "surviving package has no selected installation receipt"
                )
            print(json.dumps({"status": "already_absent", "paths": []}))
            return
        if not dry_run:
            _assert_legacy_quiescent(data, venv.parent / "tools")
        with _connections(data, dry_run=dry_run) as connections:
            nodes, receipt = _plan(data, venv, connections)
            if not nodes:
                print(json.dumps({"status": "already_absent", "paths": []}))
                return
            paths = [str(path) for path in nodes]
            if dry_run:
                print(
                    json.dumps(
                        {
                            "status": "planned",
                            "quiescence": "not_verified_in_dry_run",
                            "paths": paths,
                            "evidence": (
                                "verified receipt, pointer, bindings and package metadata"
                            ),
                        }
                    )
                )
                return
            digests = {
                path: logical_database_digest(db) for path, db in connections.items()
            }
            ancestors: dict[Path, tuple[int, ...]] = {}
            for path in (*nodes, *connections):
                for ancestor in path.parents:
                    if ancestor in ancestors:
                        continue
                    with _directory_fd(ancestor) as fd:
                        ancestors[ancestor] = _directory_identity(os.fstat(fd))
            database_identities = {}
            for path in connections:
                value = _entry(path)
                if value is None:
                    raise ValueError(f"database disappeared: {path}")
                database_identities[path] = _directory_identity(value)

            def verify_preserved() -> None:
                if _bytes(data / "install.json") != receipt or set(
                    _databases(data)
                ) != set(connections):
                    raise ValueError("installation state changed during retirement")
                for path, db in connections.items():
                    value = _entry(path)
                    if (
                        value is None
                        or _directory_identity(value) != database_identities[path]
                        or logical_database_digest(db) != digests[path]
                    ):
                        raise ValueError(f"logical database state changed: {path}")

            _assert_legacy_quiescent(data, venv.parent / "tools")
            current, current_receipt = _plan(data, venv, connections)
            if current_receipt != receipt or current.keys() != nodes.keys():
                raise ValueError("installation ownership changed before retirement")
            _verify_nodes(nodes)
            verify_preserved()
            pointer = data / _POINTER
            for path, expected in nodes.items():
                if path != pointer:
                    _remove_one(path, expected, ancestors)
            remaining_nodes, remaining_receipt = _plan(data, venv, connections)
            if set(remaining_nodes) != {pointer} or remaining_receipt != receipt:
                raise ValueError("legacy retirement absence is not established")
            verify_preserved()
            _remove_one(pointer, nodes[pointer], ancestors)
            final, _ = _plan(data, venv, connections)
            if final or any(_entry(path) is not None for path in nodes):
                raise ValueError("legacy retirement absence is not established")
            verify_preserved()
            print(json.dumps({"status": "retired", "paths": paths}))
    except (OSError, sqlite3.Error, StoreHeldError, ValueError) as exc:
        removed: list[str] = []
        remaining: list[str] = []
        for path in nodes:
            try:
                absent = _entry(path) is None
            except OSError:
                absent = False
            (removed if absent else remaining).append(str(path))
        print(json.dumps({"removed": removed, "remaining": remaining}))
        raise SystemExit(
            f"legacy retirement conflict: {exc}. Preserve remaining artifacts "
            "and retry --retire-legacy-index only after resolving the conflict."
        ) from None
