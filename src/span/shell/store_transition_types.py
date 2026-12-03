"""Canonical offline transition identities, paths and retained manifest facts."""

from __future__ import annotations

import dataclasses as _dataclasses
import datetime as _datetime
import enum as _enum
import pathlib as _pathlib
import shutil as _shutil
import typing as _typing

from span.shell.sqlite_store.schema import FORMAT_IDENTITY, SCHEMA_VERSION

TARGET_SCHEMA = SCHEMA_VERSION
PRIOR_FORMAT_IDENTITY = "beta5-pub-contract-v1"

_TRANSITIONS_DIR = "transitions"
_MANIFEST = "manifest.json"
_ARCHIVE = "archive.db"
_EXPORT = "export.jsonl"
_EXPORT_REPORT = "export-report.json"
_REPORT = "report.md"
_STAGING = "staging.db"
_PREVIOUS = "previous.db"
_SMOKE = "smoke.db"
_MAPPING = "mapping.json"

class TransitionError(ValueError):
    """The transition cannot proceed without risking preserved data."""


class TransitionPhase(_enum.Enum):
    """Installer-visible transition phases."""

    INSPECT = "inspect"
    APPLY = "apply"
    VERIFY = "verify"
    ROLLBACK = "rollback"


class TransitionState(_enum.Enum):
    """Restart-safe position in the offline protocol."""

    MISSING = "MISSING"
    INSPECTED = "INSPECTED"
    ARCHIVED = "ARCHIVED"
    STAGED = "STAGED"
    ACTIVATED = "ACTIVATED"
    VERIFIED = "VERIFIED"
    ALREADY_CURRENT = "ALREADY_CURRENT"
    ROLLING_BACK = "ROLLING_BACK"
    ROLLED_BACK = "ROLLED_BACK"


@_dataclasses.dataclass(frozen=True)
class TransitionConfig:
    """One explicit transition request (no inferred store or root)."""

    data_dir: _pathlib.Path
    repository_id: str
    root: str | None = None
    #: Free-space probe, injectable so a test can prove the refusal path
    #: without filling a real filesystem.
    free_bytes: _typing.Callable[[_pathlib.Path], int] = _dataclasses.field(
        default=lambda path: _shutil.disk_usage(path).free
    )
    clock: _typing.Callable[[], _datetime.datetime] = _dataclasses.field(
        default=lambda: _datetime.datetime.now(_datetime.timezone.utc)
    )

    def __post_init__(self) -> None:
        if not self.repository_id:
            raise TransitionError("transition requires an explicit repository id")
        if (
            "/" in self.repository_id
            or "\\" in self.repository_id
            or self.repository_id in {".", ".."}
        ):
            raise TransitionError(
                "repository id must be a plain identifier, not a path"
            )


@_dataclasses.dataclass(frozen=True)
class TransitionPaths:
    """Every path the protocol may read or own."""

    data_dir: _pathlib.Path
    repository_id: str
    target_schema: int | None = None
    installation: bool = False

    @property
    def active(self) -> _pathlib.Path:
        if self.installation:
            from span.shell.sqlite_store.functional_pyramid import (
                functional_pyramid_installation_path,
            )

            return functional_pyramid_installation_path(self.data_dir)
        return self.data_dir / f"{self.repository_id}.db"

    @property
    def transition_dir(self) -> _pathlib.Path:
        if self.installation:
            directory = self.active.parent / _TRANSITIONS_DIR
        else:
            directory = self.data_dir / _TRANSITIONS_DIR / self.repository_id
        target = self.target_schema or TARGET_SCHEMA
        return directory / f"schema-{target}-{FORMAT_IDENTITY}"

    @property
    def manifest(self) -> _pathlib.Path:
        return self.transition_dir / _MANIFEST

    @property
    def archive(self) -> _pathlib.Path:
        return self.transition_dir / _ARCHIVE

    @property
    def export(self) -> _pathlib.Path:
        return self.transition_dir / _EXPORT

    @property
    def export_report(self) -> _pathlib.Path:
        return self.transition_dir / _EXPORT_REPORT

    @property
    def report(self) -> _pathlib.Path:
        return self.transition_dir / _REPORT

    @property
    def staging(self) -> _pathlib.Path:
        return self.transition_dir / _STAGING

    @property
    def previous(self) -> _pathlib.Path:
        return self.transition_dir / _PREVIOUS

    @property
    def smoke(self) -> _pathlib.Path:
        return self.transition_dir / _SMOKE

    @property
    def mapping(self) -> _pathlib.Path:
        return self.transition_dir / _MAPPING


@_dataclasses.dataclass(frozen=True)
class TableInventory:
    """Observed columns, rows and value hash for one table."""

    name: str
    columns: tuple[str, ...]
    row_count: int
    sha256: str
    unknown: bool = False


@_dataclasses.dataclass(frozen=True)
class LegacyInspection:
    """Read-only facts about one observed legacy store."""

    path: _pathlib.Path
    exists: bool
    integrity: str
    schema_version: int | None
    format_identity: str | None
    tables: tuple[TableInventory, ...]
    repository_ids: tuple[str, ...]
    file_bytes: int
    logical_bytes: int
    empty_target_bytes: int
    required_free_bytes: int
    unknown_tables: tuple[str, ...]
    limitations: tuple[str, ...] = ()


@_dataclasses.dataclass(frozen=True)
class TransitionStep:
    """One completed manifest step (audit trail, not a semantic claim)."""

    name: str
    at: str
    detail: str = ""


@_dataclasses.dataclass(frozen=True)
class TransitionManifest:
    """Restart-safe record of one store transition."""

    repository_id: str
    source_path: str
    source_schema_version: int
    source_format_identity: str | None
    root: str
    state: TransitionState
    expected_active_schema: int
    expected_active_format_identity: str
    archive_sha256: str
    export_sha256: str
    tables: tuple[TableInventory, ...]
    created_at: str
    updated_at: str
    build: str
    staged_sha256: str = ""
    previous_sha256: str = ""
    rollback_sha256: str = ""
    coordinated_roots: tuple[str, ...] = ()
    steps: tuple[TransitionStep, ...] = ()
    limitations: tuple[str, ...] = ()


@_dataclasses.dataclass(frozen=True)
class TransitionReport:
    """Machine-readable effect report for one phase."""

    phase: TransitionPhase
    state: TransitionState
    repository_id: str
    changed: bool
    effects: tuple[str, ...]
    inspection: LegacyInspection
    manifest: TransitionManifest | None
    limitations: tuple[str, ...] = ()


