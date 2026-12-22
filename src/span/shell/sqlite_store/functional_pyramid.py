"""Installation-scoped Functional Pyramid SQLite persistence.

This store owns only cross-repository Functional Pyramid participation/version/
receipt state. Ordinary semantic/audit state remains in repository LifecycleStore
files. Runtime open never creates or migrates this database.
"""

from __future__ import annotations

import contextlib as _contextlib
import dataclasses as _dataclasses
import datetime as _datetime
import hashlib as _hashlib
import json as _json
import pathlib as _pathlib
import sqlite3 as _sqlite3
import typing as _typing

from span.core import model as m
from span.core.recording import RecordingConflict
from span.core.rejection import RejectionCauseKind
from span.service.cancellation import checkpoint
from span.shell.sqlite_store.contexts import (
    add_context_discovery_row,
    add_context_evidence_row,
    insert_context_row,
)
from span.shell.sqlite_store.lifecycle import LifecycleStore, _AuthorityReads
from span.shell.sqlite_store.schema import (
    SCHEMA_VERSION as REPOSITORY_SCHEMA_VERSION,
    mark_format,
    require_format,
)
from span.shell.sqlite_store.transactions import connect_store, immediate_transaction

INSTALLATION_SCHEMA_VERSION = 3
INSTALLATION_STORE_RELATIVE = _pathlib.Path("installation") / "functional-pyramid.db"

_DDL = (
    """
    CREATE TABLE IF NOT EXISTS meta(
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS functional_pyramid_versions(
        pyramid_id TEXT NOT NULL,
        version INTEGER NOT NULL,
        content_digest TEXT NOT NULL,
        committed_at TEXT NOT NULL,
        members_json TEXT NOT NULL,
        declarations_json TEXT,
        declarations_digest TEXT,
        PRIMARY KEY(pyramid_id, version)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS functional_pyramids(
        pyramid_id TEXT PRIMARY KEY,
        version INTEGER NOT NULL,
        FOREIGN KEY(pyramid_id, version)
            REFERENCES functional_pyramid_versions(pyramid_id, version)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS functional_pyramid_active_members(
        repository_id TEXT PRIMARY KEY,
        pyramid_id TEXT NOT NULL,
        version INTEGER NOT NULL,
        member_json TEXT NOT NULL,
        FOREIGN KEY(pyramid_id, version)
            REFERENCES functional_pyramid_versions(pyramid_id, version)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS functional_pyramid_exclusions(
        repository_id TEXT PRIMARY KEY
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS functional_pyramid_receipts(
        request_id TEXT PRIMARY KEY,
        content_digest TEXT NOT NULL,
        committed_at TEXT NOT NULL,
        replay_expires_at TEXT,
        action TEXT NOT NULL,
        pyramid_id TEXT,
        version INTEGER,
        members_json TEXT NOT NULL,
        participation_effects_json TEXT NOT NULL,
        dependent_effect_refs_json TEXT NOT NULL
    )
    """,
)


# The target schema's additive tables are defined once at the installation
# SQLite owner. The offline transition initializes them before activation.
SCHEMA2_DDL = (
    """
    CREATE TABLE IF NOT EXISTS delivery_selections(
        selection_id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        owner_repository_id TEXT,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        canonical_json TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS delivery_cursors(
        cursor_id TEXT PRIMARY KEY,
        selection_id TEXT NOT NULL
            REFERENCES delivery_selections(selection_id) ON DELETE CASCADE,
        position_json TEXT NOT NULL,
        UNIQUE(selection_id, position_json)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS addressed_requests(
        addressing_repository_id TEXT NOT NULL,
        request_id TEXT NOT NULL,
        owner_repository_id TEXT NOT NULL,
        binding_kind TEXT NOT NULL,
        PRIMARY KEY(addressing_repository_id, request_id)
    )
    """,
)


class FunctionalPyramidInstallationStoreError(ValueError):
    """The installation-scoped Functional Pyramid store cannot satisfy a request."""


class FunctionalPyramidInstallationSchemaError(FunctionalPyramidInstallationStoreError):
    """The installation store is absent or has an unsupported schema."""


class InstallationStoreBusyError(FunctionalPyramidInstallationStoreError):
    """A competing operation prevented installation store access."""


def _canonical_json(value: object) -> str:
    return _json.dumps(m.to_canonical(value), sort_keys=True, separators=(",", ":"))


def _selection_kind(binding: m.SelectionBinding) -> str:
    if isinstance(binding, m.AcceptedWriteBinding):
        return "accepted_write"
    if isinstance(binding, m.CompletedChangeBinding):
        return "completed_change"
    return "pure_read"


def _selection_owner(binding: m.SelectionBinding) -> str | None:
    if isinstance(binding, m.OrdinaryReadBinding):
        return binding.repository_id
    if isinstance(binding, m.AcceptedWriteBinding) and isinstance(
        binding.selector, m.ReceiptRetrievalSelector
    ):
        return binding.selector.repository_id
    return None


def _decode_selection(row: _sqlite3.Row) -> m.DeliverySelection:
    selection = m.from_canonical(
        m.DeliverySelection, _json.loads(row["canonical_json"])
    )
    if (
        row["kind"] != _selection_kind(selection.binding)
        or row["selection_id"] != selection.selection_id
        or row["owner_repository_id"] != _selection_owner(selection.binding)
    ):
        raise FunctionalPyramidInstallationStoreError(
            "delivery selection metadata differs"
        )
    return selection


def _member_json(member: m.FunctionalPyramidMemberView) -> str:
    return _canonical_json(member)


def _members_json(members: tuple[m.FunctionalPyramidMemberView, ...]) -> str:
    return _json.dumps(
        [m.to_canonical(member) for member in members],
        sort_keys=True,
        separators=(",", ":"),
    )


def _decode_member_data(value: object) -> m.FunctionalPyramidMemberView:
    try:
        return m.from_canonical(m.FunctionalPyramidMemberView, value)
    except m.CanonicalDecodeError:
        pass
    if not isinstance(value, dict):
        raise FunctionalPyramidInstallationStoreError(
            "stored pyramid member is invalid"
        )
    if value.get("$type") != "FunctionalPyramidMemberView":
        raise FunctionalPyramidInstallationStoreError(
            "stored pyramid member type is invalid"
        )
    allowed = {
        "$type",
        "repository_id",
        "declaration_refs",
        "functional_scope",
        "coverage",
    }
    if (
        set(value) - allowed
        or "repository_id" not in value
        or "declaration_refs" not in value
    ):
        raise FunctionalPyramidInstallationStoreError(
            "stored pyramid member cannot be projected to Version-2 membership"
        )
    projected = {
        "$type": "FunctionalPyramidMemberView",
        "repository_id": value["repository_id"],
        "declaration_refs": value["declaration_refs"],
    }
    return m.from_canonical(m.FunctionalPyramidMemberView, projected)


def _decode_member(payload: str) -> m.FunctionalPyramidMemberView:
    return _decode_member_data(_json.loads(payload))


def _decode_members(payload: str) -> tuple[m.FunctionalPyramidMemberView, ...]:
    raw = _json.loads(payload)
    if not isinstance(raw, list):
        raise FunctionalPyramidInstallationStoreError(
            "stored pyramid members are invalid"
        )
    return tuple(_decode_member_data(item) for item in raw)


def _declarations_digest(
    pyramid_id: str, version: int, members_json: str, payload: str
) -> str:
    record = _json.dumps(
        (pyramid_id, version, members_json, payload), separators=(",", ":")
    )
    return _hashlib.sha256(record.encode()).hexdigest()


def _encode_declarations(
    members: tuple[m.FunctionalPyramidMemberView, ...],
    declarations: tuple[tuple[str, m.FunctionalPyramidDeclaration], ...],
) -> str:
    owners = tuple(
        member.repository_id for member in members for _ in member.declaration_refs
    )
    if not owners or owners != tuple(owner for owner, _ in declarations):
        raise FunctionalPyramidInstallationSchemaError(
            "declarations do not match retained members"
        )
    return _json.dumps(
        [[owner, m.to_canonical(fact)] for owner, fact in declarations],
        sort_keys=True,
        separators=(",", ":"),
    )


def _active_pyramid_id(
    connection: _sqlite3.Connection,
    repository_id: str,
) -> m.FunctionalPyramidId | None:
    row = connection.execute(
        "SELECT pyramid_id FROM functional_pyramid_active_members"
        " WHERE repository_id=?",
        (repository_id,),
    ).fetchone()
    return None if row is None else m.FunctionalPyramidId(str(row["pyramid_id"]))


def _pyramid_version(
    connection: _sqlite3.Connection,
    pyramid_id: m.FunctionalPyramidId,
) -> m.FunctionalPyramidVersion | None:
    row = connection.execute(
        "SELECT version FROM functional_pyramids WHERE pyramid_id=?",
        (pyramid_id.value,),
    ).fetchone()
    return None if row is None else m.FunctionalPyramidVersion(int(row["version"]))


def _pyramid_members(
    connection: _sqlite3.Connection,
    pyramid_id: m.FunctionalPyramidId,
    version: m.FunctionalPyramidVersion | None,
) -> tuple[m.FunctionalPyramidMemberView, ...]:
    selected = version or _pyramid_version(connection, pyramid_id)
    if selected is None:
        return ()
    row = connection.execute(
        "SELECT members_json FROM functional_pyramid_versions"
        " WHERE pyramid_id=? AND version=?",
        (pyramid_id.value, selected.value),
    ).fetchone()
    if row is None:
        return ()
    return _decode_members(str(row["members_json"]))


def _is_excluded(connection: _sqlite3.Connection, repository_id: str) -> bool:
    return (
        connection.execute(
            "SELECT 1 FROM functional_pyramid_exclusions WHERE repository_id=?",
            (repository_id,),
        ).fetchone()
        is not None
    )


def _decode_receipt(row: _sqlite3.Row) -> m.FunctionalPyramidReceipt:
    members_raw = _json.loads(str(row["members_json"]))
    effects_raw = _json.loads(str(row["participation_effects_json"]))
    accepted_raw = _json.loads(str(row["dependent_effect_refs_json"]))
    if not isinstance(members_raw, list):
        raise FunctionalPyramidInstallationStoreError(
            "stored receipt members are invalid"
        )
    if not isinstance(effects_raw, list):
        raise FunctionalPyramidInstallationStoreError(
            "stored receipt participation effects are invalid"
        )
    pyramid_value = row["pyramid_id"]
    version_value = row["version"]
    return m.FunctionalPyramidReceipt(
        request_id=m.RequestId(str(row["request_id"])),
        content_digest=m.ContentDigest(str(row["content_digest"])),
        committed_at=_datetime.datetime.fromisoformat(str(row["committed_at"])),
        action=m.FunctionalPyramidAction(str(row["action"])),
        pyramid_id=(
            None if pyramid_value is None else m.FunctionalPyramidId(str(pyramid_value))
        ),
        version=(
            None
            if version_value is None
            else m.FunctionalPyramidVersion(int(version_value))
        ),
        members=tuple(_decode_member_data(item) for item in members_raw),
        participation_effects=tuple(
            m.from_canonical(m.FunctionalPyramidParticipationEffect, item)
            for item in effects_raw
        ),
        dependency_effects=(
            m.from_canonical(m.AcceptedDependencyEffects, accepted_raw)
            if isinstance(accepted_raw, dict)
            and accepted_raw.get("$type") == "AcceptedDependencyEffects"
            else m.from_canonical(m.HistoricalAcceptanceDetailUnavailable, accepted_raw)
        ),
    )


def _receipt(
    connection: _sqlite3.Connection,
    request_id: m.RequestId,
) -> m.FunctionalPyramidReceipt | None:
    row = connection.execute(
        "SELECT request_id, content_digest, committed_at, action, pyramid_id,"
        " version, members_json, participation_effects_json,"
        " dependent_effect_refs_json FROM functional_pyramid_receipts"
        " WHERE request_id=?",
        (request_id.value,),
    ).fetchone()
    return None if row is None else _decode_receipt(row)


class _FunctionalPyramidInstallationReader:
    """Shared read projection over installation-scoped Functional Pyramid state."""

    _connection: _sqlite3.Connection

    def active_pyramid_id(self, repository_id: str) -> m.FunctionalPyramidId | None:
        return _active_pyramid_id(self._connection, repository_id)

    def pyramid_version(
        self, pyramid_id: m.FunctionalPyramidId
    ) -> m.FunctionalPyramidVersion | None:
        return _pyramid_version(self._connection, pyramid_id)

    def pyramid_members(
        self,
        pyramid_id: m.FunctionalPyramidId,
        version: m.FunctionalPyramidVersion | None = None,
    ) -> tuple[m.FunctionalPyramidMemberView, ...]:
        return _pyramid_members(self._connection, pyramid_id, version)

    def pyramid_declarations(
        self,
        pyramid_id: m.FunctionalPyramidId,
        version: m.FunctionalPyramidVersion,
    ) -> tuple[tuple[str, m.FunctionalPyramidDeclaration], ...]:
        row = self._connection.execute(
            "SELECT members_json, declarations_json, declarations_digest FROM functional_pyramid_versions WHERE pyramid_id=? AND version=?",
            (pyramid_id.value, version.value),
        ).fetchone()
        if (
            row is None
            or not row["declarations_json"]
            or row["declarations_digest"]
            != _declarations_digest(
                pyramid_id.value,
                version.value,
                row["members_json"],
                row["declarations_json"],
            )
        ):
            raise FunctionalPyramidInstallationSchemaError(
                "retained declarations unavailable or inconsistent"
            )
        try:
            return tuple(
                (owner, m.from_canonical(m.FunctionalPyramidDeclaration, fact))
                for owner, fact in _json.loads(row["declarations_json"])
            )
        except (ValueError, TypeError, KeyError) as exc:
            raise FunctionalPyramidInstallationSchemaError(
                "invalid retained declarations"
            ) from exc

    def is_excluded(self, repository_id: str) -> bool:
        return _is_excluded(self._connection, repository_id)

    def receipt(self, request_id: m.RequestId) -> m.FunctionalPyramidReceipt | None:
        return _receipt(self._connection, request_id)

    def addressed_owner(
        self, repository_id: str, request_id: m.RequestId
    ) -> tuple[str, m.AddressBindingKind] | None:
        row = self._connection.execute(
            "SELECT owner_repository_id, binding_kind FROM addressed_requests"
            " WHERE addressing_repository_id=? AND request_id=?",
            (repository_id, request_id.value),
        ).fetchone()
        if row is None:
            return None
        return str(row["owner_repository_id"]), m.AddressBindingKind(
            row["binding_kind"]
        )

    def load_delivery_cursor(
        self, cursor_id: str
    ) -> tuple[m.DeliverySelection, m.DeliveryPosition] | None:
        try:
            row = self._connection.execute(
                "SELECT s.selection_id, s.kind, s.owner_repository_id,"
                " s.canonical_json, c.position_json"
                " FROM delivery_cursors c JOIN delivery_selections s"
                " ON c.selection_id=s.selection_id WHERE c.cursor_id=?",
                (cursor_id,),
            ).fetchone()
        except _sqlite3.Error as exc:
            raise FunctionalPyramidInstallationStoreError(
                "cannot read bound delivery selection"
            ) from exc
        if row is None:
            return None
        selection = _decode_selection(row)
        position = m.from_canonical(
            m.DeliveryPosition, _json.loads(row["position_json"])
        )
        if selection.selection_id != row["selection_id"]:
            raise FunctionalPyramidInstallationStoreError(
                "delivery selection identity mismatch"
            )
        return selection, position


class FunctionalPyramidInstallationTransaction(_FunctionalPyramidInstallationReader):
    """One locked installation write across attached repository stores."""

    def __init__(
        self,
        connection: _sqlite3.Connection,
        aliases: tuple[tuple[str, str], ...],
        *,
        retention: m.LifecycleRetention,
        clock: _typing.Callable[[], _datetime.datetime],
    ) -> None:
        self._connection = connection
        self._aliases = aliases
        self._authority_reads: _AuthorityReads = {}
        self._addressing: tuple[m.RequestBinding, str, m.AddressBindingKind] | None = (
            None
        )
        self._retention = retention
        self._clock = clock

    def _schema(self, repository_id: str) -> str:
        for current, alias in self._aliases:
            if current == repository_id:
                return alias
        raise FunctionalPyramidInstallationStoreError(
            f"repository is not attached to this pyramid transaction: {repository_id}"
        )

    @property
    def repository_ids(self) -> tuple[str, ...]:
        return tuple(repository_id for repository_id, _ in self._aliases)

    @staticmethod
    def _request_conflict(kind: m.AddressBindingKind) -> RecordingConflict:
        return RecordingConflict(
            "this request identity is already bound to a different origin, owner or content",
            cause_kind=(
                RejectionCauseKind.CONTEXT_BINDING_CONFLICT
                if kind is m.AddressBindingKind.ADMISSION
                else RejectionCauseKind.REPLAY_CONFLICT
            ),
        )

    def reserve_request(
        self, binding: m.RequestBinding, owner: str, kind: m.AddressBindingKind
    ) -> m.InvestigationContext | m.RecordReceipt | None:
        """One locked arbitration of both namespaces, with no copied digest."""
        origin, request = binding.repository_id, binding.request_id
        retained = self.addressed_owner(origin, request)
        if retained is not None and retained != (owner, kind):
            raise self._request_conflict(kind)
        if origin != owner:
            origin_store = self.repository_store(origin)
            if (
                self.addressed_owner(owner, request) is not None
                or origin_store.get_receipt(m.RecordingKey(origin, request)) is not None
                or origin_store.find_context_by_request(origin, request) is not None
            ):
                raise self._request_conflict(kind)
        other = self._connection.execute(
            "SELECT 1 FROM addressed_requests WHERE owner_repository_id=?"
            " AND request_id=? AND addressing_repository_id<>?",
            (owner, request.value, origin),
        ).fetchone()
        if other is not None:
            raise self._request_conflict(kind)
        store = self.repository_store(owner)
        receipt = store.get_receipt(m.RecordingKey(owner, request))
        context = store.find_context_by_request(owner, request)
        accepted = self._request_acceptance(binding, owner, kind, receipt, context)
        if retained is not None and accepted is None:
            raise FunctionalPyramidInstallationStoreError(
                "addressed request has lost its canonical owner"
            )
        self._addressing = binding, owner, kind
        return accepted

    def _request_acceptance(
        self,
        binding: m.RequestBinding,
        owner: str,
        kind: m.AddressBindingKind,
        receipt: m.RecordReceipt | None,
        context: m.InvestigationContext | None,
    ) -> m.InvestigationContext | m.RecordReceipt | None:
        if receipt is not None:
            if (
                kind is not m.AddressBindingKind.RECORD
                or receipt.original_addressing_repository_id != binding.repository_id
                or receipt.content_digest != binding.content_digest
            ):
                raise self._request_conflict(kind)
            return receipt
        if context is None:
            return None
        if kind is not m.AddressBindingKind.ADMISSION:
            raise self._request_conflict(kind)
        if context.addressing is None:
            if binding.repository_id != owner or context.admission_outcomes is None:
                raise self._request_conflict(kind)
            # Historical direct admissions have no proven original selector.
            # Preserve the binding; its detail is explicitly unavailable.
            return context
        if context.addressing != binding:
            raise self._request_conflict(kind)
        return context

    def bind_request(
        self, binding: m.RequestBinding, owner: str, kind: m.AddressBindingKind
    ) -> None:
        if self._addressing != (binding, owner, kind):
            raise FunctionalPyramidInstallationStoreError("request was not reserved")
        store = self.repository_store(owner)
        accepted = self._request_acceptance(
            binding,
            owner,
            kind,
            store.get_receipt(m.RecordingKey(owner, binding.request_id)),
            store.find_context_by_request(owner, binding.request_id),
        )
        if accepted is None:
            raise FunctionalPyramidInstallationStoreError("request has not accepted")
        if isinstance(accepted, m.InvestigationContext) and accepted.addressing is None:
            return
        self._connection.execute(
            "INSERT OR IGNORE INTO addressed_requests"
            "(addressing_repository_id, request_id, owner_repository_id, binding_kind)"
            " VALUES(?,?,?,?)",
            (binding.repository_id, binding.request_id.value, owner, kind.value),
        )
        if self.addressed_owner(binding.repository_id, binding.request_id) != (
            owner,
            kind,
        ):
            raise self._request_conflict(kind)

    def repository_store(self, repository_id: str) -> LifecycleStore:
        return LifecycleStore.transaction_bound(
            self._connection,
            self._schema(repository_id),
            authority_reads=self._authority_reads,
            retention=self._retention,
            clock=self._clock,
            request_binding=(
                self._addressing[0]
                if self._addressing is not None
                and self._addressing[1] == repository_id
                and self._addressing[2] is m.AddressBindingKind.RECORD
                else None
            ),
        )

    def retained_receipts(
        self,
    ) -> tuple[m.RecordReceipt | m.FunctionalPyramidReceipt, ...]:
        return tuple(receipt for receipt, _ in self._receipt_candidates(None))

    def expired_receipts(
        self, now: _datetime.datetime
    ) -> tuple[
        tuple[m.RecordReceipt | m.FunctionalPyramidReceipt, _datetime.datetime], ...
    ]:
        return tuple(
            (receipt, expiry)
            for receipt, expiry in self._receipt_candidates(now)
            if expiry is not None
        )

    def _receipt_candidates(self, before: _datetime.datetime | None) -> tuple[
        tuple[m.RecordReceipt | m.FunctionalPyramidReceipt, _datetime.datetime | None],
        ...,
    ]:
        """Decode exact retained facts under the existing attached write locks."""
        try:
            return self._read_receipt_candidates(before)
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            raise FunctionalPyramidInstallationStoreError(
                "retained receipt identity or expiry cannot be verified"
            ) from exc

    def _read_receipt_candidates(self, before: _datetime.datetime | None) -> tuple[
        tuple[m.RecordReceipt | m.FunctionalPyramidReceipt, _datetime.datetime | None],
        ...,
    ]:
        condition = "" if before is None else " WHERE replay_expires_at < ?"
        params = (
            ()
            if before is None
            else (before.astimezone(_datetime.timezone.utc).isoformat(),)
        )
        candidates: list[
            tuple[
                m.RecordReceipt | m.FunctionalPyramidReceipt, _datetime.datetime | None
            ]
        ] = []
        rows = self._connection.execute(
            "SELECT * FROM functional_pyramid_receipts"
            + condition
            + " ORDER BY request_id",
            params,
        ).fetchall()
        for row in rows:
            candidates.append(
                (
                    _decode_receipt(row),
                    (
                        None
                        if row["replay_expires_at"] is None
                        else _datetime.datetime.fromisoformat(row["replay_expires_at"])
                    ),
                )
            )
        for repository_id, alias in self._aliases:
            rows = self._connection.execute(
                "SELECT repository_id, request_id, canonical_json, replay_expires_at"
                f' FROM "{alias}".record_receipts'
                + condition
                + " ORDER BY repository_id, request_id",
                params,
            ).fetchall()
            for row in rows:
                receipt = m.from_canonical(
                    m.RecordReceipt, _json.loads(row["canonical_json"])
                )
                expiry = (
                    None
                    if row["replay_expires_at"] is None
                    else _datetime.datetime.fromisoformat(row["replay_expires_at"])
                )
                if (
                    receipt.key.repository_id != repository_id
                    or receipt.key.repository_id != row["repository_id"]
                    or receipt.key.request_id.value != row["request_id"]
                    or receipt.replay_expires_at != expiry
                ):
                    raise FunctionalPyramidInstallationStoreError(
                        "expired receipt identity or expiry differs from canonical state"
                    )
                candidates.append((receipt, expiry))
        return tuple(candidates)

    def retained_completed_selections(self) -> tuple[m.DeliverySelection, ...]:
        return tuple(
            _decode_selection(row)
            for row in self._connection.execute(
                "SELECT * FROM delivery_selections WHERE kind='completed_change'"
                " ORDER BY selection_id"
            )
        )

    def reap_completed_selections(
        self, now: _datetime.datetime, approved: tuple[m.DeliverySelection, ...]
    ) -> int:
        current = self.retained_completed_selections()
        if any(item not in current or item.expires_at >= now for item in approved):
            raise FunctionalPyramidInstallationStoreError(
                "completed selection changed before retention deletion"
            )
        return sum(
            self._connection.execute(
                "DELETE FROM delivery_selections WHERE selection_id=?",
                (item.selection_id,),
            ).rowcount
            for item in approved
        )

    def _delete_accepted_selections(
        self, receipt: m.RecordReceipt | m.FunctionalPyramidReceipt
    ) -> int:
        selector = (
            receipt.selector
            if isinstance(receipt, m.RecordReceipt)
            else m.FunctionalPyramidReceiptSelector(receipt.request_id)
        )
        deleted = 0
        for row in self._connection.execute(
            "SELECT * FROM delivery_selections WHERE kind='accepted_write'"
        ).fetchall():
            selection = _decode_selection(row)
            binding = selection.binding
            if (
                isinstance(binding, m.AcceptedWriteBinding)
                and binding.selector == selector
            ):
                deleted += self._connection.execute(
                    "DELETE FROM delivery_selections WHERE selection_id=?",
                    (selection.selection_id,),
                ).rowcount
        return deleted

    def reap_approved(
        self,
        now: _datetime.datetime,
        approved: tuple[
            tuple[m.RecordReceipt | m.FunctionalPyramidReceipt, _datetime.datetime],
            ...,
        ],
    ) -> int:
        """Delete only service-approved canonical identities after locked recheck."""
        current = self.expired_receipts(now)
        if any(candidate not in current for candidate in approved):
            raise FunctionalPyramidInstallationStoreError(
                "approved receipt changed before retention deletion"
            )
        cutoff = now.astimezone(_datetime.timezone.utc).isoformat()
        deleted = self._connection.execute(
            "DELETE FROM delivery_selections"
            " WHERE kind='pure_read' AND expires_at <= ?",
            (cutoff,),
        ).rowcount
        for receipt, expiry in approved:
            deleted += self._delete_accepted_selections(receipt)
            timestamp = expiry.astimezone(_datetime.timezone.utc).isoformat()
            if isinstance(receipt, m.FunctionalPyramidReceipt):
                deleted += self._connection.execute(
                    "DELETE FROM functional_pyramid_receipts"
                    " WHERE request_id=? AND replay_expires_at=?",
                    (receipt.request_id.value, timestamp),
                ).rowcount
            else:
                alias = self._schema(receipt.key.repository_id)
                deleted += self._connection.execute(
                    f'DELETE FROM "{alias}".record_receipts'
                    " WHERE repository_id=? AND request_id=? AND replay_expires_at=?",
                    (
                        receipt.key.repository_id,
                        receipt.key.request_id.value,
                        timestamp,
                    ),
                ).rowcount
        for repository_id, alias in self._aliases:
            deleted += self._connection.execute(
                f'DELETE FROM "{alias}".investigation_contexts'
                " WHERE expires_at IS NOT NULL AND expires_at < ?",
                (cutoff,),
            ).rowcount
            self._connection.execute(
                "DELETE FROM addressed_requests WHERE owner_repository_id=?"
                f' AND NOT EXISTS (SELECT 1 FROM "{alias}".investigation_contexts c'
                " WHERE c.repository_id=addressed_requests.owner_repository_id"
                " AND c.request_id=addressed_requests.request_id)"
                f' AND NOT EXISTS (SELECT 1 FROM "{alias}".record_receipts r'
                " WHERE r.repository_id=addressed_requests.owner_repository_id"
                " AND r.request_id=addressed_requests.request_id)",
                (repository_id,),
            )
        return deleted

    def write_delivery_selection(self, selection: m.DeliverySelection) -> None:
        self._connection.execute(
            "INSERT INTO delivery_selections"
            "(selection_id, kind, owner_repository_id, created_at, expires_at, canonical_json)"
            " VALUES(?,?,?,?,?,?)",
            (
                selection.selection_id,
                _selection_kind(selection.binding),
                _selection_owner(selection.binding),
                selection.created_at.astimezone(_datetime.timezone.utc).isoformat(),
                selection.expires_at.astimezone(_datetime.timezone.utc).isoformat(),
                _canonical_json(selection),
            ),
        )

    def refresh_delivery_contexts(
        self,
        selection: m.DeliverySelection,
        contexts: tuple[m.InvestigationContextRef, ...],
    ) -> None:
        binding = selection.binding
        if not isinstance(binding, (m.AcceptedWriteBinding, m.CompletedChangeBinding)):
            raise ValueError("only effect selections carry re-establishment contexts")
        updated_binding = (
            _dataclasses.replace(binding, contexts=contexts)
            if isinstance(binding, m.AcceptedWriteBinding)
            else _dataclasses.replace(binding, contexts=contexts)
        )
        updated = _dataclasses.replace(selection, binding=updated_binding)
        cursor = self._connection.execute(
            "UPDATE delivery_selections SET canonical_json=? WHERE selection_id=? AND canonical_json=?",
            (
                _canonical_json(updated),
                selection.selection_id,
                _canonical_json(selection),
            ),
        )
        if cursor.rowcount != 1:
            raise FunctionalPyramidInstallationStoreError(
                "effect selection changed before context refresh"
            )

    def issue_delivery_cursor(
        self, selection_id: str, position: m.DeliveryPosition, cursor_id: str
    ) -> str:
        payload = _canonical_json(position)
        row = self._connection.execute(
            "SELECT cursor_id FROM delivery_cursors"
            " WHERE selection_id=? AND position_json=?",
            (selection_id, payload),
        ).fetchone()
        if row is not None:
            return str(row["cursor_id"])
        self._connection.execute(
            "INSERT INTO delivery_cursors(cursor_id, selection_id, position_json)"
            " VALUES(?,?,?)",
            (cursor_id, selection_id, payload),
        )
        return cursor_id

    def write_pyramid_version(
        self,
        *,
        pyramid_id: m.FunctionalPyramidId,
        version: m.FunctionalPyramidVersion,
        content_digest: m.ContentDigest,
        committed_at: _datetime.datetime,
        members: tuple[m.FunctionalPyramidMemberView, ...],
        declarations: tuple[tuple[str, m.FunctionalPyramidDeclaration], ...],
    ) -> None:
        if committed_at.tzinfo is None or committed_at.utcoffset() is None:
            raise ValueError("pyramid commit time must be timezone-aware")
        encoded_members = _members_json(members)
        payload = _encode_declarations(members, declarations)
        self._connection.execute(
            "INSERT INTO functional_pyramid_versions"
            "(pyramid_id, version, content_digest, committed_at, members_json,declarations_json,declarations_digest)"
            " VALUES(?,?,?,?,?,?,?)",
            (
                pyramid_id.value,
                version.value,
                content_digest.value,
                committed_at.astimezone(_datetime.timezone.utc).isoformat(),
                encoded_members,
                payload,
                _declarations_digest(
                    pyramid_id.value, version.value, encoded_members, payload
                ),
            ),
        )

    def set_current_pyramid(
        self,
        *,
        pyramid_id: m.FunctionalPyramidId,
        version: m.FunctionalPyramidVersion,
        members: tuple[m.FunctionalPyramidMemberView, ...],
    ) -> None:
        self._connection.execute(
            "INSERT INTO functional_pyramids(pyramid_id, version) VALUES(?,?)"
            " ON CONFLICT(pyramid_id) DO UPDATE SET version=excluded.version",
            (pyramid_id.value, version.value),
        )
        self._connection.execute(
            "DELETE FROM functional_pyramid_active_members WHERE pyramid_id=?",
            (pyramid_id.value,),
        )
        for member in sorted(members, key=lambda item: item.repository_id):
            conflict = self._connection.execute(
                "SELECT pyramid_id FROM functional_pyramid_active_members"
                " WHERE repository_id=?",
                (member.repository_id,),
            ).fetchone()
            if conflict is not None and str(conflict["pyramid_id"]) != pyramid_id.value:
                raise FunctionalPyramidInstallationStoreError(
                    f"repository already belongs to an ACTIVE Functional Pyramid: "
                    f"{member.repository_id}"
                )
            self._connection.execute(
                "DELETE FROM functional_pyramid_exclusions WHERE repository_id=?",
                (member.repository_id,),
            )
            self._connection.execute(
                "INSERT INTO functional_pyramid_active_members"
                "(repository_id, pyramid_id, version, member_json)"
                " VALUES(?,?,?,?)",
                (
                    member.repository_id,
                    pyramid_id.value,
                    version.value,
                    _member_json(member),
                ),
            )

    def clear_current_pyramid(self, pyramid_id: m.FunctionalPyramidId) -> None:
        self._connection.execute(
            "DELETE FROM functional_pyramid_active_members WHERE pyramid_id=?",
            (pyramid_id.value,),
        )
        self._connection.execute(
            "DELETE FROM functional_pyramids WHERE pyramid_id=?",
            (pyramid_id.value,),
        )

    def set_excluded(self, repository_id: str, excluded: bool) -> None:
        if excluded:
            if self.active_pyramid_id(repository_id) is not None:
                raise FunctionalPyramidInstallationStoreError(
                    f"ACTIVE repository cannot be excluded: {repository_id}"
                )
            self._connection.execute(
                "INSERT OR IGNORE INTO functional_pyramid_exclusions(repository_id)"
                " VALUES(?)",
                (repository_id,),
            )
            return
        self._connection.execute(
            "DELETE FROM functional_pyramid_exclusions WHERE repository_id=?",
            (repository_id,),
        )

    def write_receipt(
        self,
        receipt: m.FunctionalPyramidReceipt,
        *,
        replay_expires_at: _datetime.datetime,
    ) -> None:
        if replay_expires_at.tzinfo is None or replay_expires_at.utcoffset() is None:
            raise ValueError("receipt replay expiry must be timezone-aware")
        self._connection.execute(
            "INSERT INTO functional_pyramid_receipts"
            "(request_id, content_digest, committed_at, replay_expires_at,"
            " action, pyramid_id, version, members_json,"
            " participation_effects_json, dependent_effect_refs_json)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                receipt.request_id.value,
                receipt.content_digest.value,
                receipt.committed_at.astimezone(_datetime.timezone.utc).isoformat(),
                replay_expires_at.astimezone(_datetime.timezone.utc).isoformat(),
                receipt.action.value,
                None if receipt.pyramid_id is None else receipt.pyramid_id.value,
                None if receipt.version is None else receipt.version.value,
                _members_json(receipt.members),
                _json.dumps(
                    [
                        m.to_canonical(effect)
                        for effect in receipt.participation_effects
                    ],
                    sort_keys=True,
                    separators=(",", ":"),
                ),
                _json.dumps(
                    m.to_canonical(receipt.dependency_effects),
                    sort_keys=True,
                    separators=(",", ":"),
                ),
            ),
        )

    def write_reestablishment_context(
        self,
        context: m.InvestigationContext,
        *,
        source_observation_ids: tuple[str, ...] = (),
        discovery_observation_ids: tuple[str, ...] = (),
    ) -> None:
        schema = self._schema(context.repository_id)
        insert_context_row(self._connection, context, schema=schema)
        for observation_id in source_observation_ids:
            add_context_evidence_row(
                self._connection,
                repository_id=context.repository_id,
                context_id=context.context_id.value,
                observation_id=observation_id,
                schema=schema,
            )
        for observation_id in discovery_observation_ids:
            add_context_discovery_row(
                self._connection,
                repository_id=context.repository_id,
                context_id=context.context_id.value,
                observation_id=observation_id,
                schema=schema,
            )


class FunctionalPyramidInstallationStore(_FunctionalPyramidInstallationReader):
    """One installation-wide durable owner for Functional Pyramid state."""

    operational_errors: tuple[type[Exception], ...] = (
        _sqlite3.OperationalError,
        InstallationStoreBusyError,
        FunctionalPyramidInstallationSchemaError,
    )

    def __init__(
        self,
        path: str | _pathlib.Path,
        *,
        retention: m.LifecycleRetention,
        clock: _typing.Callable[[], _datetime.datetime] | None = None,
        read_only: bool = False,
    ) -> None:
        self.path = _pathlib.Path(path)
        self.retention = retention
        self._clock = clock or (lambda: _datetime.datetime.now(_datetime.timezone.utc))
        if not self.path.is_file():
            raise FunctionalPyramidInstallationSchemaError(
                f"Functional Pyramid installation store is not initialized: {self.path}"
            )
        database = (
            f"{self.path.resolve().as_uri()}?mode=ro" if read_only else str(self.path)
        )
        self._connection = connect_store(
            database, uri=read_only, contention_error=InstallationStoreBusyError
        )
        with _contextlib.ExitStack() as resources:
            resources.callback(self._connection.close)
            self._connection.row_factory = _sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
            self._validate_schema()
            self._validate_transaction_mode()
            resources.pop_all()

    @classmethod
    def create(
        cls,
        path: str | _pathlib.Path,
        *,
        retention: m.LifecycleRetention,
        clock: _typing.Callable[[], _datetime.datetime] | None = None,
    ) -> "FunctionalPyramidInstallationStore":
        """Explicitly create the installation store; never used by pure runtime ask."""
        target = _pathlib.Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        connection = _sqlite3.connect(str(target))
        try:
            connection.row_factory = _sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            mode = str(connection.execute("PRAGMA journal_mode = DELETE").fetchone()[0])
            if mode.lower() != "delete":
                raise FunctionalPyramidInstallationStoreError(
                    f"installation store requires DELETE journal mode, observed {mode}"
                )
            connection.execute("PRAGMA synchronous = FULL")
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='meta'"
            ).fetchone()
            if existing is not None:
                row = connection.execute(
                    "SELECT value FROM meta WHERE key='schema_version'"
                ).fetchone()
                if row is None or int(row["value"]) != INSTALLATION_SCHEMA_VERSION:
                    raise FunctionalPyramidInstallationSchemaError(
                        "existing installation store requires an offline transition"
                    )
                require_format(
                    connection, error_factory=FunctionalPyramidInstallationSchemaError
                )
            for statement in (*_DDL, *SCHEMA2_DDL):
                connection.execute(statement)
            row = connection.execute(
                "SELECT value FROM meta WHERE key='schema_version'"
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO meta(key, value) VALUES('schema_version', ?)",
                    (str(INSTALLATION_SCHEMA_VERSION),),
                )
                mark_format(connection)
            elif int(row["value"]) != INSTALLATION_SCHEMA_VERSION:
                raise FunctionalPyramidInstallationSchemaError(
                    "unsupported Functional Pyramid installation schema "
                    f"{row['value']}; expected {INSTALLATION_SCHEMA_VERSION}"
                )
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()
        return cls(target, retention=retention, clock=clock)

    def close(self) -> None:
        self._connection.close()

    def schema_version(self) -> int:
        return INSTALLATION_SCHEMA_VERSION

    def _validate_schema(self) -> None:
        tables = {
            str(row["name"])
            for row in self._connection.execute(
                "SELECT name FROM sqlite_master"
                " WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        if "meta" not in tables:
            raise FunctionalPyramidInstallationSchemaError(
                "Functional Pyramid installation store has no schema marker"
            )
        row = self._connection.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()
        if row is None or int(row["value"]) != INSTALLATION_SCHEMA_VERSION:
            observed = None if row is None else row["value"]
            raise FunctionalPyramidInstallationSchemaError(
                "unsupported Functional Pyramid installation schema "
                f"{observed}; expected {INSTALLATION_SCHEMA_VERSION}"
            )
        require_format(
            self._connection, error_factory=FunctionalPyramidInstallationSchemaError
        )
        required = {
            "functional_pyramid_versions",
            "functional_pyramids",
            "functional_pyramid_active_members",
            "functional_pyramid_exclusions",
            "functional_pyramid_receipts",
            "delivery_selections",
            "delivery_cursors",
            "addressed_requests",
        }
        missing = required - tables
        if missing:
            raise FunctionalPyramidInstallationSchemaError(
                "Functional Pyramid installation store is missing tables: "
                + ", ".join(sorted(missing))
            )

        columns = {
            row["name"]
            for row in self._connection.execute(
                "PRAGMA table_info(functional_pyramid_versions)"
            )
        }
        if not {"declarations_json", "declarations_digest"} <= columns:
            raise FunctionalPyramidInstallationSchemaError(
                "missing retained declarations columns"
            )

    def _validate_transaction_mode(self) -> None:
        mode = str(self._connection.execute("PRAGMA journal_mode").fetchone()[0])
        synchronous = int(self._connection.execute("PRAGMA synchronous").fetchone()[0])
        if mode.lower() in {"wal", "off", "memory"} or synchronous == 0:
            raise FunctionalPyramidInstallationStoreError(
                "Functional Pyramid installation store does not support atomic "
                f"multi-database writes: journal_mode={mode}, synchronous={synchronous}"
            )

    @_contextlib.contextmanager
    def transaction(
        self,
        repository_paths: (
            tuple[tuple[str, str], ...]
            | _typing.Callable[[], tuple[tuple[str, str], ...]]
        ) = (),
    ) -> _typing.Iterator[FunctionalPyramidInstallationTransaction]:
        """Reserve installation before routing, then attach the exact owners."""
        aliases: list[tuple[str, str]] = []
        try:
            with immediate_transaction(
                self._connection, contention_error=InstallationStoreBusyError
            ):
                paths = (
                    repository_paths()
                    if callable(repository_paths)
                    else repository_paths
                )
                ordered = tuple(sorted(paths))
                if len({repository_id for repository_id, _ in ordered}) != len(ordered):
                    raise ValueError(
                        "repository attachments must have unique repository IDs"
                    )
                for index, (repository_id, raw_path) in enumerate(ordered):
                    path = _pathlib.Path(raw_path)
                    if not path.is_file():
                        raise FunctionalPyramidInstallationStoreError(
                            f"repository lifecycle store is unavailable: {repository_id}"
                        )
                    alias = f"repo_{index}"
                    self._connection.execute(
                        f'ATTACH DATABASE ? AS "{alias}"',
                        (str(path),),
                    )
                    aliases.append((repository_id, alias))
                    row = self._connection.execute(
                        f'SELECT value FROM "{alias}".meta WHERE key="schema_version"'
                    ).fetchone()
                    if row is None or int(row["value"]) != REPOSITORY_SCHEMA_VERSION:
                        raise FunctionalPyramidInstallationStoreError(
                            f"repository store has incompatible schema: {repository_id}"
                        )
                    require_format(
                        self._connection,
                        error_factory=FunctionalPyramidInstallationStoreError,
                        schema=alias,
                    )
                    mode = str(
                        self._connection.execute(
                            f'PRAGMA "{alias}".journal_mode'
                        ).fetchone()[0]
                    )
                    synchronous = int(
                        self._connection.execute(
                            f'PRAGMA "{alias}".synchronous'
                        ).fetchone()[0]
                    )
                    if mode.lower() in {"wal", "off", "memory"} or synchronous == 0:
                        raise FunctionalPyramidInstallationStoreError(
                            "repository store does not support atomic Functional Pyramid "
                            f"writes: {repository_id}"
                        )
                # Establish an explicit write reservation on every database
                # before a service reads facts used in a write decision.
                # The zero-row statements do not alter any retained state.
                self._connection.execute("UPDATE main.meta SET value=value WHERE 0")
                for _, alias in aliases:
                    self._connection.execute(
                        f'UPDATE "{alias}".meta SET value=value WHERE 0'
                    )
                    checkpoint()
                yield FunctionalPyramidInstallationTransaction(
                    self._connection,
                    tuple(aliases),
                    retention=self.retention,
                    clock=self._clock,
                )
        except _sqlite3.Error as exc:
            raise FunctionalPyramidInstallationStoreError(
                f"Functional Pyramid transaction failed: {exc}"
            ) from exc
        finally:
            for _, alias in reversed(aliases):
                try:
                    self._connection.execute(f'DETACH DATABASE "{alias}"')
                except _sqlite3.Error:
                    pass

    def reap_expired(self, moment: _datetime.datetime | None = None) -> int:
        """Reap pure reads only; receipt deletion requires service approval."""
        now = moment or self._clock()
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("reap time must be timezone-aware")
        cutoff = now.astimezone(_datetime.timezone.utc).isoformat()
        with immediate_transaction(
            self._connection, contention_error=InstallationStoreBusyError
        ) as connection:
            selections = connection.execute(
                "DELETE FROM delivery_selections"
                " WHERE kind='pure_read' AND expires_at <= ?",
                (cutoff,),
            )
            return selections.rowcount


def functional_pyramid_installation_path(
    data_dir: str | _pathlib.Path,
) -> _pathlib.Path:
    return _pathlib.Path(data_dir) / INSTALLATION_STORE_RELATIVE


def ensure_functional_pyramid_installation_store(
    data_dir: str | _pathlib.Path,
    *,
    retention: m.LifecycleRetention,
) -> FunctionalPyramidInstallationStore:
    """Explicit setup owner for the installation store."""
    path = functional_pyramid_installation_path(data_dir)
    if path.is_file():
        return FunctionalPyramidInstallationStore(path, retention=retention)
    return FunctionalPyramidInstallationStore.create(path, retention=retention)
