"""Canonical repository locator identity at the filesystem boundary."""

import pathlib as _pathlib


def repo_root_from_config(config: str) -> _pathlib.Path:
    """Resolve the sole plain repository locator grammar."""
    if not config or ":" in config:
        raise ValueError(f"invalid repository locator: {config!r} (pass a plain path)")
    return _pathlib.Path(config)


def repository_id_from_config(config: str) -> str:
    """Deterministic identity from the repository locator."""
    return repo_root_from_config(config).name


def canonical_root_from_config(config: str) -> str:
    """Absolute, symlink-resolved root for identity provenance."""
    return str(repo_root_from_config(config).resolve())
