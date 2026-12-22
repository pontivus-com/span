"""Schema-15 lifecycle store.

This is the replacement store boundary for the 0.10 lifecycle: canonical
contexts, understanding versions, conclusion revisions, challenges,
verification runs, and recording receipts in one SQLite transaction.

It is the active runtime store. Older stores are transitioned only through the
explicit offline protocol; the runtime never migrates at open.
"""

from __future__ import annotations

import contextlib as _contextlib
import dataclasses as _dataclasses
import datetime as _datetime
import json as _json
import pathlib as _pathlib
import sqlite3 as _sqlite3
import typing as _typing

from span.core import model as m
from span.core.identity import (
    challenge_identity,
    payload_digest,
    record_content_digest,
    recording_key,
)
from span.core.recording import (
    ChallengeEffect,
    RecordingConflict,
    RecordingValidationError,
    UnderstandingTransition,
    accepted_challenge_opening,
    apply_update,
    build_receipt,
    create_challenge as build_challenge,
    create_understanding,
    receipt_decision,
)
from span.core.rejection import RejectionCauseKind, SurfaceConflict
from span.shell.sqlite_ownership import store_use_ownership
from span.shell.sqlite_store import curation as _curation
from span.shell.sqlite_store import dependents as _dependents
from span.shell.sqlite_store.contexts import (
    add_context_discovery_row as _add_context_discovery_row,
    add_context_evidence_row as _add_context_evidence_row,
    insert_context_row as _insert_context_row,
)
from span.shell.sqlite_store.schema import (
    DDL as _DDL,
    SCHEMA_VERSION,
    mark_format,
    validate_schema as _validate_schema,
)
from span.shell.sqlite_store.transactions import (
    connect_store,
    immediate_transaction as _transaction,
)

__all__ = [
    "LifecycleStore",
    "LifecycleStoreBusyError",
    "LifecycleStoreError",
    "LifecycleRecordNotFound",
    "LifecycleStoreConfigurationError",
    "LifecycleStoreDataError",
    "LifecycleStoreInvariantError",
    "LifecycleStoreOperationalError",
    "SchemaVersionError",
    "SourceObservationRecord",
    "UnknownRepository",
]


class LifecycleStoreError(ValueError):
    """The store cannot satisfy this operation."""


class LifecycleStoreOperationalError(LifecycleStoreError):
    """The store cannot presently evaluate retained lifecycle state."""


class LifecycleStoreBusyError(LifecycleStoreOperationalError):
    """A competing operation prevented repository access."""


class LifecycleRecordNotFound(LifecycleStoreError):
    """One exact retained lifecycle record is absent."""

    def __init__(self, record_kind: str, identity: str) -> None:
        self.record_kind = record_kind
        self.identity = identity
        super().__init__(f"unknown {record_kind}: {identity}")


class LifecycleStoreConfigurationError(LifecycleStoreError):
    """Repository/setup state cannot satisfy the configured binding."""


class LifecycleStoreDataError(LifecycleStoreOperationalError):
    """Persisted canonical state is unreadable or internally inconsistent."""


class LifecycleStoreInvariantError(LifecycleStoreError):
    """A programming or transaction invariant was violated."""


class SchemaVersionError(LifecycleStoreOperationalError):
    """The store is not the supported schema version."""


class UnknownRepository(LifecycleStoreConfigurationError):
    """The repository has not been bound by the installer."""

    def __init__(self, repository_id: str) -> None:
        self.repository_id = repository_id
        super().__init__(
            f"repository {repository_id!r} is not bound; run the installer"
        )


SourceObservationRecord = m.SourceObservation


def _now() -> _datetime.datetime:
    return _datetime.datetime.now(_datetime.timezone.utc)


def _timestamp(value: _datetime.datetime) -> str:
    """Store one aware timestamp in canonical UTC ISO form."""
    return value.astimezone(_datetime.timezone.utc).isoformat()


_AuthorityIndex = tuple[
    tuple[m.AuthorityBinding, ...], dict[str, m.AuthorityBinding | None]
]
_AuthorityReads = dict[tuple[str, str], _AuthorityIndex]


class LifecycleStore:
    """One candidate SQLite store with atomic lifecycle acceptance."""

    _last_authorities: tuple[str, str, _AuthorityIndex] | None = None

    operational_errors: tuple[type[Exception], ...] = (
        LifecycleStoreOperationalError,
        LifecycleRecordNotFound,
        _sqlite3.OperationalError,
    )

    def __init__(
        self,
        path: str | _pathlib.Path,
        *,
        retention: m.LifecycleRetention,
        clock: _typing.Callable[[], _datetime.datetime] | None = None,
        initialize_schema: bool = True,
        ownership_root: _pathlib.Path | None = None,
    ) -> None:
        self.path = _pathlib.Path(path)
        self._schema = "main"
        self._bound = False
        self._authority_reads: _AuthorityReads | None = None
        self._request_binding: m.RequestBinding | None = None
        self.retention = retention
        self._clock = clock or _now
        database = (
            str(self.path)
            if initialize_schema
            else f"{self.path.resolve().as_uri()}?mode=rw"
        )
        with _contextlib.ExitStack() as resources:
            if ownership_root is not None:
                resources.enter_context(store_use_ownership(ownership_root))
            self._connection = connect_store(
                database,
                uri=not initialize_schema,
                contention_error=LifecycleStoreBusyError,
            )
            resources.callback(self._connection.close)
            self._connection.row_factory = _sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
            _validate_schema(
                self._connection,
                allow_empty=initialize_schema,
                error_factory=SchemaVersionError,
            )
            if initialize_schema:
                self._initialize_schema()
            self._resources = resources.pop_all()

    @classmethod
    def transaction_bound(
        cls,
        connection: _sqlite3.Connection,
        schema: str,
        *,
        retention: m.LifecycleRetention,
        clock: _typing.Callable[[], _datetime.datetime],
        request_binding: m.RequestBinding | None = None,
        authority_reads: _AuthorityReads | None = None,
    ) -> LifecycleStore:
        """Bind the existing canonical store operations to an owned attachment."""
        if not connection.in_transaction:
            raise LifecycleStoreInvariantError("repository attachment is not locked")
        path = next(
            (
                row[2]
                for row in connection.execute("PRAGMA database_list")
                if row[1] == schema
            ),
            None,
        )
        if path is None:
            raise LifecycleStoreInvariantError("unknown repository attachment")
        store = cls.__new__(cls)
        store.path = _pathlib.Path(path)
        store._schema = schema
        store._bound = True
        store._authority_reads = authority_reads if authority_reads is not None else {}
        store._request_binding = request_binding
        store.retention = retention
        store._clock = clock
        store._connection = connection
        store._resources = _contextlib.ExitStack()
        return store

    @_contextlib.contextmanager
    def _write_transaction(self) -> _typing.Iterator[_sqlite3.Connection]:
        if self._bound:
            if not self._connection.in_transaction:
                raise LifecycleStoreInvariantError("bound store transaction has ended")
            yield self._connection
        else:
            with _transaction(
                self._connection, contention_error=LifecycleStoreBusyError
            ) as connection:
                yield connection

    @_contextlib.contextmanager
    def transaction(self) -> _typing.Iterator[LifecycleStore]:
        """Use the existing writer under one caller-owned transaction."""
        with self._write_transaction() as connection:
            yield self.transaction_bound(
                connection,
                self._schema,
                retention=self.retention,
                clock=self._clock,
                request_binding=self._request_binding,
                authority_reads=self._authority_reads,
            )

    def close(self) -> None:
        self._last_authorities = None
        self._resources.close()

    def _initialize_schema(self) -> None:
        with self._write_transaction() as connection:
            for statement in _DDL:
                connection.execute(statement)
            row = connection.execute(
                f"SELECT value FROM {self._schema}.meta WHERE key='schema_version'"
            ).fetchone()
            if row is None:
                connection.execute(
                    f"INSERT INTO {self._schema}.meta(key, value) VALUES('schema_version', ?)",
                    (str(SCHEMA_VERSION),),
                )
                mark_format(connection)

    # -- repository binding ------------------------------------------------

    def register_repository(
        self,
        repository_id: str,
        root: str,
        *,
        authority_seeds: tuple[m.EvidenceRef, ...] = (),
        authority_bindings: tuple[m.AuthorityBinding, ...] | None = None,
    ) -> None:
        """Register one repository root without silent rebinding.

        ``authority_bindings=None`` preserves the configured bindings; an empty
        tuple clears them; a non-empty tuple replaces them.
        """
        if not repository_id:
            raise LifecycleStoreConfigurationError("repository_id is required")
        if not root:
            raise LifecycleStoreConfigurationError("repository root is required")
        seeds = _json.dumps(
            [m.to_canonical(item) for item in authority_seeds],
            sort_keys=True,
        )
        with self._write_transaction() as connection:
            self._last_authorities = None
            if self._authority_reads is not None:
                self._authority_reads.pop((self._schema, repository_id), None)
            row = connection.execute(
                f"SELECT root, authority_bindings_json FROM {self._schema}.repositories"
                " WHERE repository_id=?",
                (repository_id,),
            ).fetchone()
            if authority_bindings is None:
                bindings = row["authority_bindings_json"] if row is not None else "[]"
            else:
                bindings = _json.dumps(
                    [m.to_canonical(item) for item in authority_bindings],
                    sort_keys=True,
                )
            if row is None:
                connection.execute(
                    f"INSERT INTO {self._schema}.repositories"
                    "(repository_id, root, authority_seeds_json,"
                    " authority_bindings_json) VALUES(?,?,?,?)",
                    (repository_id, root, seeds, bindings),
                )
                return
            if row["root"] != root:
                raise LifecycleStoreConfigurationError(
                    f"repository {repository_id} is bound to {row['root']!r}, "
                    f"not {root!r}"
                )
            connection.execute(
                f"UPDATE {self._schema}.repositories SET authority_seeds_json=?,"
                " authority_bindings_json=? WHERE repository_id=?",
                (seeds, bindings, repository_id),
            )

    def rebind_repository(
        self, repository_id: str, root: str, *, expected_root: str
    ) -> None:
        """Explicitly move one repository root after a verified restore.

        Refuses an unknown repository and any current root other than
        ``expected_root``; implicit rebinding remains refused by
        :meth:`register_repository`. Only ``repositories.root`` changes.
        """
        if not repository_id:
            raise LifecycleStoreConfigurationError("repository_id is required")
        if not root:
            raise LifecycleStoreConfigurationError("repository root is required")
        if not expected_root:
            raise LifecycleStoreConfigurationError(
                "expected repository root is required"
            )
        with self._write_transaction() as connection:
            row = connection.execute(
                f"SELECT root FROM {self._schema}.repositories WHERE repository_id=?",
                (repository_id,),
            ).fetchone()
            if row is None:
                raise UnknownRepository(repository_id)
            if row["root"] != expected_root:
                raise LifecycleStoreConfigurationError(
                    f"repository {repository_id} is bound to {row['root']!r}, "
                    f"not the expected {expected_root!r}"
                )
            if row["root"] == root:
                return
            connection.execute(
                f"UPDATE {self._schema}.repositories SET root=? WHERE repository_id=?",
                (root, repository_id),
            )

    def load_authority_seeds(self, repository_id: str) -> tuple[m.EvidenceRef, ...]:
        """Return the declared authority seeds for one repository.

        Missing repository or malformed stored seeds fail closed; they never
        fall back to an empty configuration.
        """
        row = self._connection.execute(
            f"SELECT authority_seeds_json FROM {self._schema}.repositories"
            " WHERE repository_id=?",
            (repository_id,),
        ).fetchone()
        if row is None:
            return ()
        try:
            payload = _json.loads(row["authority_seeds_json"])
            if not isinstance(payload, list):
                raise ValueError("authority seeds are not a list")
            seeds = tuple(m.from_canonical(m.EvidenceRef, item) for item in payload)
        except (TypeError, ValueError) as exc:
            raise LifecycleStoreDataError(
                f"authority seeds for {repository_id} are not canonical: {exc}"
            ) from None
        for seed in seeds:
            if seed.repository_id != repository_id:
                raise LifecycleStoreDataError(
                    f"authority seed for {repository_id} belongs to "
                    f"{seed.repository_id}"
                )
        return seeds

    def load_authority_bindings(
        self, repository_id: str
    ) -> tuple[m.AuthorityBinding, ...]:
        """Return the declared authority bindings; malformed data fails closed."""
        return self._authority_index(repository_id)[0]

    def _authority_index(self, repository_id: str) -> _AuthorityIndex:
        key = self._schema, repository_id
        if self._authority_reads is not None:
            if not self._connection.in_transaction:
                raise LifecycleStoreInvariantError("bound store transaction has ended")
            if key in self._authority_reads:
                return self._authority_reads[key]
        # Outside a locked transaction a peer can update the row between reads.
        # Reuse decoding only after matching the owner and exact current value.
        previous, self._last_authorities = self._last_authorities, None
        row = self._connection.execute(
            f"SELECT authority_bindings_json FROM {self._schema}.repositories"
            " WHERE repository_id=?",
            (repository_id,),
        ).fetchone()
        if row is None:
            return (), {}
        serialized = row["authority_bindings_json"]
        if previous is not None and previous[:2] == (repository_id, serialized):
            self._last_authorities = previous
            return previous[2]
        try:
            payload = _json.loads(serialized)
            if not isinstance(payload, list):
                raise ValueError("authority bindings are not a list")
            bindings = tuple(
                m.from_canonical(m.AuthorityBinding, item) for item in payload
            )
        except (TypeError, ValueError) as exc:
            raise LifecycleStoreDataError(
                f"authority bindings for {repository_id} are not canonical: {exc}"
            ) from None
        by_id: dict[str, m.AuthorityBinding | None] = {}
        for binding in bindings:
            if binding.evidence_ref.repository_id != repository_id:
                raise LifecycleStoreDataError(
                    f"authority binding for {repository_id} belongs to "
                    f"{binding.evidence_ref.repository_id}"
                )
            identity = binding.evidence_ref.evidence_id.value
            # Keep all placements for route validation. Exact identity must be unique.
            by_id[identity] = None if identity in by_id else binding
        result = bindings, by_id
        if self._authority_reads is not None:
            self._authority_reads[key] = result
        else:
            self._last_authorities = repository_id, serialized, result
        return result

    def find_authority(
        self, repository_id: str, authority_ref: str
    ) -> m.AuthorityBinding | None:
        """Find one declared authority binding, or return None."""
        _, by_id = self._authority_index(repository_id)
        if authority_ref in by_id and by_id[authority_ref] is None:
            raise LifecycleStoreDataError(
                f"ambiguous authority reference in {repository_id}: {authority_ref}"
            )
        return by_id.get(authority_ref)

    def resolve_authority(
        self, repository_id: str, authority_ref: str
    ) -> m.AuthorityBinding:
        binding = self.find_authority(repository_id, authority_ref)
        if binding is None:
            raise RecordingValidationError(
                f"unknown authority reference: {authority_ref}"
            )
        return binding

    def schema_version(self) -> int:
        """Return the active lifecycle schema version."""
        return SCHEMA_VERSION

    # -- surfaces ----------------------------------------------------------

    def put_surface(self, surface: m.Surface) -> m.Surface:
        """Persist one surface at its current boundary version.

        Identical content is idempotent; a kind conflict or a changed boundary
        under the same version is rejected. Boundary changes use
        ``update_surface`` so history stays immutable.
        """
        with self._write_transaction() as connection:
            return self._put_surface_in(connection, surface)

    def _put_surface_in(
        self, connection: _sqlite3.Connection, surface: m.Surface
    ) -> m.Surface:
        key = surface.key
        row = connection.execute(
            f"SELECT kind, canonical_json FROM {self._schema}.surfaces"
            " WHERE repository_id=? AND locator=?",
            (key.repository_id, key.locator),
        ).fetchone()
        if row is None:
            self._insert_surface(connection, surface)
            return surface
        existing = m.from_canonical(m.Surface, _json.loads(row["canonical_json"]))
        if row["kind"] != key.kind.value:
            raise SurfaceConflict(
                f"surface {key.locator!r} is already declared as {row['kind']}",
                current_boundary_version=existing.boundary_version,
            )
        if existing == surface:
            return existing
        raise SurfaceConflict(
            f"surface {key.locator!r} already has boundary version "
            f"{existing.boundary_version}",
            current_boundary_version=existing.boundary_version,
        )

    def update_surface(
        self, surface: m.Surface, *, expected_boundary_version: int
    ) -> m.Surface:
        """Apply one compare-and-set boundary update, preserving history."""
        with self._write_transaction() as connection:
            return self._update_surface_in(
                connection, surface, expected_boundary_version=expected_boundary_version
            )

    def _update_surface_in(
        self,
        connection: _sqlite3.Connection,
        surface: m.Surface,
        *,
        expected_boundary_version: int,
    ) -> m.Surface:
        key = surface.key
        row = connection.execute(
            f"SELECT kind, boundary_version FROM {self._schema}.surfaces"
            " WHERE repository_id=? AND locator=?",
            (key.repository_id, key.locator),
        ).fetchone()
        if row is None:
            raise LifecycleRecordNotFound("surface", key.locator)
        current = int(row["boundary_version"])
        if surface.boundary_version != expected_boundary_version + 1:
            raise SurfaceConflict(
                "a boundary update must advance the version by exactly one",
                current_boundary_version=current,
            )
        if row["kind"] != key.kind.value:
            raise SurfaceConflict(
                f"surface {key.locator!r} is already declared as {row['kind']}",
                current_boundary_version=current,
            )
        if current != expected_boundary_version:
            raise SurfaceConflict(
                f"surface {key.locator!r} is at boundary version {current}, "
                f"not {expected_boundary_version}",
                current_boundary_version=current,
            )
        canonical = _json.dumps(m.to_canonical(surface), sort_keys=True)
        connection.execute(
            f"UPDATE {self._schema}.surfaces SET parent_kind=?, parent_locator=?,"
            " boundary_version=?, canonical_json=?"
            " WHERE repository_id=? AND kind=? AND locator=?",
            (
                None if surface.parent is None else surface.parent.kind.value,
                None if surface.parent is None else surface.parent.locator,
                surface.boundary_version,
                canonical,
                key.repository_id,
                key.kind.value,
                key.locator,
            ),
        )
        self._insert_boundary(connection, surface, canonical)
        return surface

    def record_surface(
        self,
        key: m.RecordingKey,
        surface: m.Surface,
        action: m.SurfaceAction,
        digest: m.ContentDigest,
    ) -> m.RecordReceipt:
        """Commit the exact boundary and receipt in the same existing transaction."""
        with self._write_transaction() as connection:
            now = self._clock()
            existing = self._get_receipt_in(connection, key)
            decision = receipt_decision(existing, key, digest)
            if decision.kind is m.ReceiptDecisionKind.REPLAY:
                assert decision.receipt is not None
                return decision.receipt
            if decision.kind is m.ReceiptDecisionKind.CONFLICT:
                raise RecordingConflict(
                    decision.reason, cause_kind=RejectionCauseKind.REPLAY_CONFLICT
                )
            if surface.key.repository_id != key.repository_id:
                raise RecordingValidationError("surface belongs to another repository")
            if action is m.SurfaceAction.CREATE:
                accepted = self._put_surface_in(connection, surface)
            else:
                accepted = self._update_surface_in(
                    connection,
                    surface,
                    expected_boundary_version=surface.boundary_version - 1,
                )
            receipt = build_receipt(
                key,
                digest,
                now,
                effect=m.AcceptedSurfaceEffect(
                    action, accepted.key, accepted.boundary_version
                ),
                context=None,
                original_addressing_repository_id=self._receipt_origin(key, digest),
                replay_expires_at=now + self.retention.replay_retention,
            )
            self._write_receipt(connection, receipt)
            return receipt

    def find_surface(self, key: m.SurfaceKey) -> m.Surface | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.surfaces"
            " WHERE repository_id=? AND kind=? AND locator=?",
            (key.repository_id, key.kind.value, key.locator),
        ).fetchone()
        if row is None:
            return None
        return m.from_canonical(m.Surface, _json.loads(row["canonical_json"]))

    def get_surface(self, key: m.SurfaceKey) -> m.Surface:
        surface = self.find_surface(key)
        if surface is None:
            raise LifecycleRecordNotFound(
                "surface", f"{key.repository_id}/{key.kind.value}/{key.locator}"
            )
        return surface

    def list_surfaces(self, repository_id: str) -> tuple[m.Surface, ...]:
        rows = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.surfaces WHERE repository_id=?"
            " ORDER BY locator, kind",
            (repository_id,),
        ).fetchall()
        return tuple(
            m.from_canonical(m.Surface, _json.loads(row["canonical_json"]))
            for row in rows
        )

    def surface_boundaries(self, key: m.SurfaceKey) -> tuple[m.Surface, ...]:
        rows = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.surface_boundary_versions"
            " WHERE repository_id=? AND kind=? AND locator=?"
            " ORDER BY boundary_version",
            (key.repository_id, key.kind.value, key.locator),
        ).fetchall()
        return tuple(
            m.from_canonical(m.Surface, _json.loads(row["canonical_json"]))
            for row in rows
        )

    def _resolve_create_surface(
        self, connection: _sqlite3.Connection, key: m.SurfaceKey
    ) -> int:
        """Return the boundary version a new understanding is recorded against.

        A path or symbol surface is created on first reference (L2 §4.2); a
        declared surface must already exist and is never inferred.
        """
        row = connection.execute(
            f"SELECT boundary_version FROM {self._schema}.surfaces"
            " WHERE repository_id=? AND kind=? AND locator=?",
            (key.repository_id, key.kind.value, key.locator),
        ).fetchone()
        if row is not None:
            return int(row["boundary_version"])
        if key.kind.is_declared:
            raise RecordingValidationError(
                f"declared surface has not been created: {key.locator}"
            )
        surface = m.Surface(key=key)
        self._insert_surface(connection, surface)
        return surface.boundary_version

    def _insert_surface(
        self, connection: _sqlite3.Connection, surface: m.Surface
    ) -> None:
        canonical = _json.dumps(m.to_canonical(surface), sort_keys=True)
        connection.execute(
            f"INSERT INTO {self._schema}.surfaces(repository_id, kind, locator, parent_kind,"
            " parent_locator, boundary_version, canonical_json)"
            " VALUES(?,?,?,?,?,?,?)",
            (
                surface.key.repository_id,
                surface.key.kind.value,
                surface.key.locator,
                None if surface.parent is None else surface.parent.kind.value,
                None if surface.parent is None else surface.parent.locator,
                surface.boundary_version,
                canonical,
            ),
        )
        self._insert_boundary(connection, surface, canonical)

    def _insert_boundary(
        self,
        connection: _sqlite3.Connection,
        surface: m.Surface,
        canonical: str,
    ) -> None:
        digest = payload_digest(m.to_canonical(surface.boundary))
        connection.execute(
            f"INSERT INTO {self._schema}.surface_boundary_versions(repository_id, kind, locator,"
            " boundary_version, boundary_digest, canonical_json)"
            " VALUES(?,?,?,?,?,?)",
            (
                surface.key.repository_id,
                surface.key.kind.value,
                surface.key.locator,
                surface.boundary_version,
                digest.value,
                canonical,
            ),
        )

    def require_repository(self, repository_id: str) -> str:
        """Return the registered root or reject an unknown repository."""
        row = self._connection.execute(
            f"SELECT root FROM {self._schema}.repositories WHERE repository_id=?",
            (repository_id,),
        ).fetchone()
        if row is None:
            raise UnknownRepository(repository_id)
        return str(row["root"])

    # -- evidence observations --------------------------------------------

    def put_source_observation(self, record: SourceObservationRecord) -> None:
        """Insert one immutable observation; an identity conflict rejects."""
        with self._write_transaction() as connection:
            ranges = _ranges_json(record.delivered_ranges)
            row = connection.execute(
                "SELECT repository_id, evidence_id, locator, content_digest,"
                " captured_at, total_lines, delivered_ranges_json, whole_file"
                f" FROM {self._schema}.source_observations WHERE observation_id=?",
                (record.observation_id.value,),
            ).fetchone()
            if row is not None:
                observed = (
                    row["repository_id"],
                    row["evidence_id"],
                    row["locator"],
                    row["content_digest"],
                    row["captured_at"],
                    int(row["total_lines"]),
                    row["delivered_ranges_json"],
                    int(row["whole_file"]),
                )
                proposed = (
                    record.repository_id,
                    record.evidence.evidence_id.value,
                    record.evidence.locator,
                    record.content_digest.value,
                    _timestamp(record.captured_at),
                    record.total_lines,
                    ranges,
                    int(record.whole_file),
                )
                if observed != proposed:
                    raise LifecycleStoreInvariantError(
                        "source observation is immutable: "
                        f"{record.observation_id.value} already exists with "
                        "different content"
                    )
                return
            connection.execute(
                f"INSERT INTO {self._schema}.source_observations"
                "(observation_id, repository_id, evidence_id, locator,"
                " content_digest, captured_at, total_lines,"
                " delivered_ranges_json, whole_file, canonical_json)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    record.observation_id.value,
                    record.repository_id,
                    record.evidence.evidence_id.value,
                    record.evidence.locator,
                    record.content_digest.value,
                    _timestamp(record.captured_at),
                    record.total_lines,
                    ranges,
                    int(record.whole_file),
                    _json.dumps(m.to_canonical(record.evidence), sort_keys=True),
                ),
            )

    def put_discovery_observation(self, observation: m.DiscoveryObservation) -> None:
        """Insert one immutable discovery observation, rejecting drift."""
        encoded = _json.dumps(m.to_canonical(observation), sort_keys=True)
        with self._write_transaction() as connection:
            row = connection.execute(
                f"SELECT canonical_json FROM {self._schema}.discovery_observations"
                " WHERE observation_id=?",
                (observation.observation_id.value,),
            ).fetchone()
            if row is not None:
                if row["canonical_json"] != encoded:
                    raise LifecycleStoreInvariantError(
                        "discovery observation is immutable: "
                        f"{observation.observation_id.value} already exists "
                        "with different content"
                    )
                return
            connection.execute(
                f"INSERT INTO {self._schema}.discovery_observations"
                "(observation_id, repository_id, canonical_json)"
                " VALUES(?,?,?)",
                (
                    observation.observation_id.value,
                    observation.repository_id,
                    encoded,
                ),
            )

    def has_source_observation(self, observation_id: str) -> bool:
        row = self._connection.execute(
            f"SELECT 1 FROM {self._schema}.source_observations WHERE observation_id=?",
            (observation_id,),
        ).fetchone()
        return row is not None

    def source_observation_ids_for_extent(
        self, repository_id: str, scope: m.EvidenceScope
    ) -> tuple[str, ...]:
        """Read retained source identities through the owner/locator index."""
        query = (
            f"SELECT observation_id FROM {self._schema}.source_observations"
            " WHERE repository_id=?"
        )
        if not (scope.paths or scope.evidence_refs) or "." in scope.paths:
            rows = self._connection.execute(query, (repository_id,))
            return tuple(sorted(str(row["observation_id"]) for row in rows))
        identities: set[str] = set()
        for path in scope.paths:
            # A slash-delimited subtree is an exact lexical interval. Unlike
            # LIKE/GLOB, file names containing pattern characters stay literal.
            rows = self._connection.execute(
                query + " AND (locator=? OR (locator>=? AND locator<?))",
                (repository_id, path, path + "/", path + "0"),
            )
            identities.update(str(row["observation_id"]) for row in rows)
        for ref in scope.evidence_refs:
            if ref.repository_id != repository_id:
                continue
            rows = self._connection.execute(
                query + " AND locator=?", (repository_id, ref.locator)
            )
            identities.update(str(row["observation_id"]) for row in rows)
        return tuple(sorted(identities))

    def find_source_observation(
        self, observation_id: str
    ) -> SourceObservationRecord | None:
        row = self._connection.execute(
            "SELECT observation_id, repository_id, evidence_id, locator,"
            " content_digest, captured_at, total_lines,"
            " delivered_ranges_json, whole_file, canonical_json"
            f" FROM {self._schema}.source_observations WHERE observation_id=?",
            (observation_id,),
        ).fetchone()
        return None if row is None else _observation_from_row(row)

    def get_source_observation(self, observation_id: str) -> SourceObservationRecord:
        record = self.find_source_observation(observation_id)
        if record is None:
            raise LifecycleRecordNotFound("source observation", observation_id)
        return record

    def list_context_evidence(
        self, context_id: str
    ) -> tuple[SourceObservationRecord, ...]:
        rows = self._connection.execute(
            "SELECT o.observation_id, o.repository_id, o.evidence_id,"
            " o.locator, o.content_digest, o.captured_at, o.total_lines,"
            " o.delivered_ranges_json, o.whole_file, o.canonical_json"
            f" FROM {self._schema}.context_evidence ce"
            f" JOIN {self._schema}.source_observations o"
            " ON o.observation_id = ce.observation_id"
            " AND o.repository_id = ce.repository_id"
            " WHERE ce.context_id=?"
            " ORDER BY o.observation_id",
            (context_id,),
        ).fetchall()
        return tuple(_observation_from_row(row) for row in rows)

    def find_discovery_observation(
        self, observation_id: str
    ) -> m.DiscoveryObservation | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.discovery_observations"
            " WHERE observation_id=?",
            (observation_id,),
        ).fetchone()
        if row is None:
            return None
        return m.from_canonical(
            m.DiscoveryObservation, _json.loads(row["canonical_json"])
        )

    def get_discovery_observation(self, observation_id: str) -> m.DiscoveryObservation:
        observation = self.find_discovery_observation(observation_id)
        if observation is None:
            raise LifecycleRecordNotFound("discovery observation", observation_id)
        return observation

    def list_discovery_observations(
        self, repository_id: str
    ) -> tuple[m.DiscoveryObservation, ...]:
        rows = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.discovery_observations"
            " WHERE repository_id=? ORDER BY observation_id",
            (repository_id,),
        ).fetchall()
        return tuple(
            m.from_canonical(m.DiscoveryObservation, _json.loads(row["canonical_json"]))
            for row in rows
        )

    def find_admitted_evidence(
        self, context_id: str, reference: str
    ) -> m.EvidenceRef | None:
        """Resolve one admitted observation/evidence reference by identity."""
        row = self._connection.execute(
            f"SELECT o.canonical_json FROM {self._schema}.context_evidence ce"
            f" JOIN {self._schema}.source_observations o"
            " ON o.observation_id = ce.observation_id"
            " AND o.repository_id = ce.repository_id"
            " WHERE ce.context_id=?"
            " AND (o.observation_id=? OR o.evidence_id=?)"
            " ORDER BY o.observation_id LIMIT 1",
            (context_id, reference, reference),
        ).fetchone()
        if row is None:
            return None
        return m.from_canonical(m.EvidenceRef, _json.loads(row["canonical_json"]))

    def has_admitted_observation(self, context_id: str, observation_id: str) -> bool:
        row = self._connection.execute(
            f"SELECT 1 FROM {self._schema}.context_evidence ce"
            f" JOIN {self._schema}.source_observations o"
            " ON o.observation_id = ce.observation_id"
            " AND o.repository_id = ce.repository_id"
            " WHERE ce.context_id=? AND ce.observation_id=?",
            (context_id, observation_id),
        ).fetchone()
        return row is not None

    def _context_repository(
        self, connection: _sqlite3.Connection, context_id: str
    ) -> str:
        row = connection.execute(
            f"SELECT repository_id FROM {self._schema}.investigation_contexts WHERE context_id=?",
            (context_id,),
        ).fetchone()
        if row is None:
            raise LifecycleRecordNotFound("context", context_id)
        return str(row["repository_id"])

    def add_context_evidence(self, context_id: str, observation_id: str) -> None:
        with self._write_transaction() as connection:
            repository_id = self._context_repository(connection, context_id)
            _add_context_evidence_row(
                connection,
                repository_id=repository_id,
                context_id=context_id,
                observation_id=observation_id,
                schema=self._schema,
            )

    def add_context_discovery_evidence(
        self, context_id: str, observation_id: str
    ) -> None:
        with self._write_transaction() as connection:
            repository_id = self._context_repository(connection, context_id)
            _add_context_discovery_row(
                connection,
                repository_id=repository_id,
                context_id=context_id,
                observation_id=observation_id,
                schema=self._schema,
            )

    def has_admitted_discovery(self, context_id: str, observation_id: str) -> bool:
        row = self._connection.execute(
            f"SELECT 1 FROM {self._schema}.context_discovery_evidence ce"
            f" JOIN {self._schema}.discovery_observations o"
            " ON o.observation_id = ce.observation_id"
            " AND o.repository_id = ce.repository_id"
            " WHERE ce.context_id=? AND ce.observation_id=?",
            (context_id, observation_id),
        ).fetchone()
        return row is not None

    # -- investigation contexts -------------------------------------------

    def resolve_context(
        self,
        repository_id: str,
        request_id: m.RequestId,
        binding_digest: m.ContentDigest,
        factory: _typing.Callable[[], m.InvestigationContext],
    ) -> m.InvestigationContext:
        """Return the context bound to this request, or create exactly one.

        The request binding and creation commit in one write transaction, so
        concurrent first calls cannot issue two contexts for one identity.
        """
        with self._write_transaction() as connection:
            row = connection.execute(
                "SELECT binding_digest, canonical_json"
                f" FROM {self._schema}.investigation_contexts"
                " WHERE repository_id=? AND request_id=?",
                (repository_id, request_id.value),
            ).fetchone()
            if row is not None:
                if row["binding_digest"] != binding_digest.value:
                    raise RecordingConflict(
                        "this request identity is already bound to "
                        "different context content",
                        cause_kind=RejectionCauseKind.CONTEXT_BINDING_CONFLICT,
                    )
                existing = _context_from_json(row["canonical_json"])
                if existing.state is not m.ContextState.LIVE:
                    raise RecordingValidationError(
                        "the bound request context is no longer live; "
                        "start a new request identity"
                    )
                if (
                    existing.expires_at is not None
                    and existing.expires_at < self._clock()
                ):
                    raise RecordingValidationError(
                        "the bound request context has expired; "
                        "start a new request identity"
                    )
                return existing
            context = factory()
            if (
                context.repository_id != repository_id
                or context.request_id != request_id
                or context.binding_digest != binding_digest
            ):
                raise LifecycleStoreInvariantError(
                    "the created context does not match its request binding"
                )
            self._insert_context(connection, context)
            return context

    def put_context(self, context: m.InvestigationContext) -> None:
        with self._write_transaction() as connection:
            self._insert_context(connection, context)

    def _insert_context(
        self,
        connection: _sqlite3.Connection,
        context: m.InvestigationContext,
    ) -> None:
        _insert_context_row(connection, context, schema=self._schema)

    def get_context(self, context_id: str) -> m.InvestigationContext:
        return self._get_context_in(self._connection, context_id)

    def _get_context_in(
        self, connection: _sqlite3.Connection, context_id: str
    ) -> m.InvestigationContext:
        row = connection.execute(
            f"SELECT canonical_json FROM {self._schema}.investigation_contexts WHERE context_id=?",
            (context_id,),
        ).fetchone()
        if row is None:
            raise RecordingValidationError.context_required("context unavailable")
        return _context_from_json(row["canonical_json"])

    def find_context_by_id(self, context_id: str) -> m.InvestigationContext | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.investigation_contexts WHERE context_id=?",
            (context_id,),
        ).fetchone()
        return None if row is None else _context_from_json(row["canonical_json"])

    def find_context(
        self, repository_id: str, request_id: str
    ) -> m.InvestigationContext | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.investigation_contexts"
            " WHERE repository_id=? AND request_id=?",
            (repository_id, request_id),
        ).fetchone()
        return None if row is None else _context_from_json(row["canonical_json"])

    def abandon_context(self, context_id: str) -> bool:
        """Discard one unaddressed context's operational payload and membership.

        Accepted understanding, challenge, verification and receipt state does
        not depend on the context row and survives. Returns whether a live row
        was removed.
        """
        with self._write_transaction() as connection:
            cursor = connection.execute(
                f"DELETE FROM {self._schema}.investigation_contexts WHERE context_id=?"
                " AND json_extract(canonical_json, '$.addressing') IS NULL",
                (context_id,),
            )
            return cursor.rowcount > 0

    # -- receipts ----------------------------------------------------------

    def accepted_understanding_effects(
        self, understanding_id: m.UnderstandingId
    ) -> tuple[m.AcceptedUnderstandingEffect, ...]:
        rows = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.record_receipts"
            " WHERE json_extract(canonical_json, '$.accepted_effect.understanding_id.value')=?"
            " AND json_extract(canonical_json, '$.accepted_effect.\"$type\"')="
            " 'AcceptedUnderstandingEffect' ORDER BY request_id",
            (understanding_id.value,),
        )
        effects = []
        for row in rows:
            receipt = m.from_canonical(
                m.RecordReceipt, _json.loads(row["canonical_json"])
            )
            if not isinstance(receipt.accepted_effect, m.AcceptedUnderstandingEffect):
                raise LifecycleStoreInvariantError(
                    "accepted effect index disagrees with receipt"
                )
            effects.append(receipt.accepted_effect)
        return tuple(effects)

    def get_receipt(self, key: m.RecordingKey) -> m.RecordReceipt | None:
        return self._get_receipt_in(self._connection, key)

    def find_context_by_request(
        self, repository_id: str, request_id: m.RequestId
    ) -> m.InvestigationContext | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.investigation_contexts"
            " WHERE repository_id=? AND request_id=?",
            (repository_id, request_id.value),
        ).fetchone()
        return None if row is None else _context_from_json(row["canonical_json"])

    def _get_receipt_in(
        self,
        connection: _sqlite3.Connection,
        key: m.RecordingKey,
    ) -> m.RecordReceipt | None:
        # FD-43: expiry is eligibility input, not logical absence. Until the
        # coordinated reaper deletes the row, it remains the replay owner.
        row = connection.execute(
            f"SELECT canonical_json, replay_expires_at FROM {self._schema}.record_receipts"
            " WHERE repository_id=? AND request_id=?",
            (
                key.repository_id,
                key.request_id.value,
            ),
        ).fetchone()
        if row is None:
            return None
        receipt = m.from_canonical(m.RecordReceipt, _json.loads(row["canonical_json"]))
        expiry = row["replay_expires_at"]
        if receipt.key != key or receipt.replay_expires_at != (
            None if expiry is None else _datetime.datetime.fromisoformat(expiry)
        ):
            raise LifecycleStoreDataError("receipt identity or expiry differs")
        return receipt

    # -- understanding recording ------------------------------------------

    def record_understanding(
        self,
        command: m.CreateUnderstandingCommand | m.UpdateUnderstandingCommand,
        *,
        understanding_id: m.UnderstandingId | None = None,
        content_digest: m.ContentDigest | None = None,
        current_confirmations: frozenset[m.ConclusionRevisionRef] = frozenset(),
    ) -> m.RecordReceipt:
        """Standalone repository acceptance using the same staged writer."""
        with self._write_transaction():
            staged = self.stage_understanding(
                command,
                understanding_id=understanding_id,
                content_digest=content_digest,
                current_confirmations=current_confirmations,
            )
            try:
                selected = next(staged)
                if isinstance(selected, m.RecordReceipt):
                    return selected
                reached = _dependents.premise_dependents(
                    self._connection, set(selected), schema=self._schema
                )
                dependencies = m.AcceptedDependencyEffects(
                    tuple(
                        m.AcceptedDependencyEffect(
                            self._get_understanding_in(
                                self._connection, ref.understanding_id.value
                            ).surface,
                            ref,
                            (m.ChangeReason.INDIRECT,),
                        )
                        for ref in self._current_dependent_refs(
                            self._connection, reached
                        )
                    )
                )
                accepted = staged.send(dependencies)
                assert isinstance(accepted, m.RecordReceipt)
                return accepted
            finally:
                staged.close()

    def stage_understanding(
        self,
        command: m.CreateUnderstandingCommand | m.UpdateUnderstandingCommand,
        *,
        understanding_id: m.UnderstandingId | None = None,
        content_digest: m.ContentDigest | None = None,
        current_confirmations: frozenset[m.ConclusionRevisionRef] = frozenset(),
    ) -> _typing.Generator[
        frozenset[m.ConclusionRevisionRef] | m.RecordReceipt,
        m.AcceptedDependencyEffects,
        None,
    ]:
        """Stage the one transition; receive complete effects before accepting."""
        connection = self._connection
        if not connection.in_transaction:
            raise LifecycleStoreInvariantError(
                "recording requires an owned transaction"
            )
        digest = content_digest or record_content_digest(command)
        if isinstance(command, m.CreateUnderstandingCommand):
            if understanding_id is None:
                raise LifecycleStoreInvariantError(
                    "a create recording requires an understanding identity"
                )
            selected = understanding_id
        else:
            if (
                understanding_id is not None
                and understanding_id != command.understanding_id
            ):
                raise LifecycleStoreInvariantError(
                    "the update understanding identity does not match the command"
                )
            selected = command.understanding_id
        now = self._clock()
        key = recording_key(command.identity)
        existing = self._get_receipt_in(connection, key)
        decision = receipt_decision(existing, key, digest)
        if decision.kind is m.ReceiptDecisionKind.REPLAY:
            if decision.receipt is None:
                raise LifecycleStoreInvariantError(
                    "a replay decision carried no receipt"
                )
            yield decision.receipt
            return
        if decision.kind is m.ReceiptDecisionKind.CONFLICT:
            raise RecordingConflict(
                decision.reason
                or "this submission identity already committed different content",
                cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
            )
        context = self._get_context_in(connection, command.identity.context_id.value)
        self._require_live_context(context, now, command.identity.repository_id)
        if isinstance(command, m.CreateUnderstandingCommand):
            boundary_version = self._resolve_create_surface(connection, command.surface)
            transition = create_understanding(
                selected,
                command,
                context,
                now,
                surface_boundary_version=boundary_version,
            )
            duplicate = connection.execute(
                f"SELECT understanding_id FROM {self._schema}.understandings"
                " WHERE repository_id=? AND surface_kind=?"
                " AND surface_locator=? AND question=?"
                " AND understanding_id<>?",
                (
                    transition.understanding.repository_id,
                    transition.understanding.surface.kind.value,
                    transition.understanding.surface.locator,
                    transition.understanding.question,
                    selected.value,
                ),
            ).fetchone()
            if duplicate is not None:
                raise RecordingConflict(
                    "an understanding already exists for this surface " "and question",
                    cause_kind=RejectionCauseKind.ALREADY_EXISTS,
                )
        else:
            understanding = self._get_understanding_in(connection, selected.value)
            version = self._get_version_in(
                connection,
                selected.value,
                understanding.current_version.value,
            )
            conclusions = self._get_conclusions_in(connection, selected.value)
            try:
                existing_curations = _curation.get_curations(
                    connection,
                    selected.value,
                    as_of_version=version.version,
                    schema=self._schema,
                )
            except (TypeError, ValueError) as exc:
                raise LifecycleStoreDataError(
                    f"curation disposition is not canonical: {exc}"
                ) from None
            transition = apply_update(
                understanding,
                version,
                conclusions,
                command,
                context,
                now,
                existing_challenges=self._get_challenges_in(connection, selected.value),
                existing_curations=existing_curations,
                existing_effects=(
                    self.accepted_understanding_effects(selected)
                    if command.challenge_dispositions or command.curate
                    else ()
                ),
                current_confirmations=current_confirmations,
            )
        if isinstance(command, m.CreateUnderstandingCommand) or (
            transition.new_version.version != command.expected_version
        ):
            self._write_transition(connection, transition)
        for disposition in transition.curations:
            self._insert_curation_in(connection, disposition)
        self._write_challenge_effects(connection, transition.challenge_effects)
        invalidated: frozenset[m.ConclusionRevisionRef] = frozenset()
        if not isinstance(command, m.CreateUnderstandingCommand):
            invalidated = frozenset(version.conclusions) - frozenset(
                transition.new_version.conclusions
            )
        dependencies = yield invalidated
        receipt = self._accepted_receipt(
            key, context, digest, now, transition.accepted_effect(dependencies)
        )
        self._write_receipt(connection, receipt)
        yield receipt

    def record_verification(
        self,
        command: m.RecordVerificationCommand,
        *,
        content_digest: m.ContentDigest | None = None,
    ) -> m.RecordReceipt:
        digest = content_digest or record_content_digest(command)
        with self._write_transaction() as connection:
            now = self._clock()
            key = recording_key(command.identity)
            existing = self._get_receipt_in(connection, key)
            decision = receipt_decision(existing, key, digest)
            if decision.kind is m.ReceiptDecisionKind.REPLAY:
                if decision.receipt is None:
                    raise LifecycleStoreInvariantError(
                        "a replay decision carried no receipt"
                    )
                return decision.receipt
            if decision.kind is m.ReceiptDecisionKind.CONFLICT:
                raise RecordingConflict(
                    decision.reason
                    or "this submission identity already committed different content",
                    cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
                )
            context = self._get_context_in(
                connection, command.identity.context_id.value
            )
            self._require_live_context(context, now, command.identity.repository_id)
            if command.run.repository_id != command.identity.repository_id:
                raise RecordingValidationError(
                    "a verification run belongs to another repository"
                )
            run = m.VerificationRun(
                facts=m.VerificationRunFacts(
                    run_id=m.VerificationRunId(
                        f"run:{command.identity.context_id.value}:"
                        f"{command.identity.request_id.value}"
                    ),
                    repository_id=command.run.repository_id,
                    scope=command.run.scope,
                    command=command.run.command,
                    scenario=command.run.scenario,
                    outcome=command.run.outcome,
                    observed_at=command.run.observed_at,
                    observer=command.run.observer,
                    provenance=command.run.provenance,
                ),
                observations=command.run.observations,
                environment_limitations=command.run.environment_limitations,
            )
            connection.execute(
                f"INSERT INTO {self._schema}.verification_runs"
                "(run_id, repository_id, canonical_json) VALUES(?,?,?)",
                (
                    run.facts.run_id.value,
                    run.facts.repository_id,
                    _json.dumps(m.to_canonical(run), sort_keys=True),
                ),
            )
            for observation in run.observations:
                connection.execute(
                    f"INSERT INTO {self._schema}.verification_observations"
                    "(repository_id, run_id, observation_id) VALUES(?,?,?)",
                    (
                        run.facts.repository_id,
                        run.facts.run_id.value,
                        observation.value,
                    ),
                )
            receipt = self._accepted_receipt(
                key,
                context,
                digest,
                now,
                m.AcceptedVerificationEffect(run.facts.run_id),
            )
            self._write_receipt(connection, receipt)
            return receipt

    def _require_live_context(
        self,
        context: m.InvestigationContext,
        now: _datetime.datetime,
        repository_id: str,
    ) -> None:
        if context.state is not m.ContextState.LIVE:
            raise RecordingValidationError("the investigation context is not live")
        if context.repository_id != repository_id:
            raise RecordingValidationError("the context belongs to another repository")
        if context.expires_at is not None and context.expires_at < now:
            raise RecordingValidationError("the investigation context has expired")

    # -- reads -------------------------------------------------------------

    def list_understandings(
        self,
        repository_id: str,
        *,
        surface: m.SurfaceKey | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[m.Understanding, ...]:
        statement = (
            f"SELECT canonical_json FROM {self._schema}.understandings"
            " WHERE repository_id=?"
        )
        parameters: list[object] = [repository_id]
        if surface is not None:
            if surface.repository_id != repository_id:
                raise ValueError("surface belongs to another repository")
            statement += " AND surface_kind=? AND surface_locator=?"
            parameters.extend((surface.kind.value, surface.locator))
        statement += " ORDER BY understanding_id"
        if limit is not None:
            statement += " LIMIT ? OFFSET ?"
            parameters.extend((limit, offset))
        rows = self._connection.execute(statement, tuple(parameters)).fetchall()
        return tuple(
            m.from_canonical(m.Understanding, _json.loads(row["canonical_json"]))
            for row in rows
        )

    def find_understanding(self, understanding_id: str) -> m.Understanding | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.understandings WHERE understanding_id=?",
            (understanding_id,),
        ).fetchone()
        if row is None:
            return None
        return m.from_canonical(m.Understanding, _json.loads(row["canonical_json"]))

    def get_understanding(self, understanding_id: str) -> m.Understanding:
        return self._get_understanding_in(self._connection, understanding_id)

    def _get_understanding_in(
        self, connection: _sqlite3.Connection, understanding_id: str
    ) -> m.Understanding:
        row = connection.execute(
            f"SELECT canonical_json FROM {self._schema}.understandings WHERE understanding_id=?",
            (understanding_id,),
        ).fetchone()
        if row is None:
            raise LifecycleRecordNotFound("understanding", understanding_id)
        return m.from_canonical(m.Understanding, _json.loads(row["canonical_json"]))

    def find_version(
        self, understanding_id: str, version: int
    ) -> m.UnderstandingVersion | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.understanding_versions"
            " WHERE understanding_id=? AND version=?",
            (understanding_id, version),
        ).fetchone()
        if row is None:
            return None
        return m.from_canonical(
            m.UnderstandingVersion, _json.loads(row["canonical_json"])
        )

    def get_version(
        self, understanding_id: str, version: int
    ) -> m.UnderstandingVersion:
        return self._get_version_in(self._connection, understanding_id, version)

    def _get_version_in(
        self,
        connection: _sqlite3.Connection,
        understanding_id: str,
        version: int,
    ) -> m.UnderstandingVersion:
        row = connection.execute(
            f"SELECT canonical_json FROM {self._schema}.understanding_versions"
            " WHERE understanding_id=? AND version=?",
            (understanding_id, version),
        ).fetchone()
        if row is None:
            raise LifecycleRecordNotFound(
                "understanding version", f"{understanding_id}@{version}"
            )
        return m.from_canonical(
            m.UnderstandingVersion, _json.loads(row["canonical_json"])
        )

    def get_conclusions(
        self, understanding_id: str
    ) -> tuple[m.ConclusionRevision, ...]:
        return self._get_conclusions_in(self._connection, understanding_id)

    def _get_conclusions_in(
        self, connection: _sqlite3.Connection, understanding_id: str
    ) -> tuple[m.ConclusionRevision, ...]:
        rows = connection.execute(
            f"SELECT canonical_json FROM {self._schema}.conclusions"
            " WHERE understanding_id=? ORDER BY conclusion_id, revision",
            (understanding_id,),
        ).fetchall()
        return tuple(
            m.from_canonical(m.ConclusionRevision, _json.loads(row["canonical_json"]))
            for row in rows
        )

    def find_conclusion_revision(
        self, ref: m.ConclusionRevisionRef
    ) -> m.ConclusionRevision | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.conclusions"
            " WHERE understanding_id=? AND conclusion_id=? AND revision=?",
            (ref.understanding_id.value, ref.conclusion_id.value, ref.revision.value),
        ).fetchone()
        if row is None:
            return None
        revision = m.from_canonical(
            m.ConclusionRevision, _json.loads(row["canonical_json"])
        )
        if (revision.understanding_id, revision.conclusion_id, revision.revision) != (
            ref.understanding_id,
            ref.conclusion_id,
            ref.revision,
        ):
            raise LifecycleStoreDataError("conclusion revision disagrees with its key")
        return revision

    def current_revision_scopes(
        self, repository_id: str
    ) -> tuple[m.EvidenceScope, ...]:
        """Read coverage from current membership, including stale supported revisions."""
        rows = self._connection.execute(
            "SELECT DISTINCT json_extract(c.canonical_json, '$.content.scope') AS scope"
            f" FROM {self._schema}.understandings u"
            f" JOIN {self._schema}.understanding_membership v"
            " ON v.understanding_id=u.understanding_id AND v.version=u.current_version"
            f" JOIN {self._schema}.conclusions c"
            " ON c.understanding_id=v.understanding_id AND c.conclusion_id=v.conclusion_id"
            " AND c.revision=v.revision WHERE u.repository_id=?"
            " AND json_extract(c.canonical_json, '$.content.\"$type\"')='SupportedConclusion'"
            " ORDER BY scope",
            (repository_id,),
        )
        return tuple(
            m.from_canonical(m.EvidenceScope, _json.loads(row["scope"])) for row in rows
        )

    def get_version_conclusions(
        self, understanding_id: str, version: int
    ) -> tuple[m.ConclusionRevision, ...]:
        """Return exact canonical version membership or report unavailable data."""
        selected = self.get_version(understanding_id, version)
        rows = self._connection.execute(
            f"SELECT c.canonical_json FROM {self._schema}.understanding_membership m"
            f" JOIN {self._schema}.conclusions c"
            " ON c.understanding_id = m.understanding_id"
            " AND c.conclusion_id = m.conclusion_id"
            " AND c.revision = m.revision"
            " WHERE m.understanding_id=? AND m.version=?"
            " ORDER BY m.conclusion_id",
            (understanding_id, version),
        ).fetchall()
        revisions = tuple(
            m.from_canonical(m.ConclusionRevision, _json.loads(row["canonical_json"]))
            for row in rows
        )
        by_ref = {
            m.ConclusionRevisionRef(
                revision.understanding_id, revision.conclusion_id, revision.revision
            ): revision
            for revision in revisions
        }
        if len(revisions) != len(selected.conclusions) or set(by_ref) != set(
            selected.conclusions
        ):
            raise LifecycleStoreDataError(
                "exact understanding membership is unavailable"
            )
        return tuple(by_ref[ref] for ref in selected.conclusions)

    def has_conclusion_revision(
        self, understanding_id: str, conclusion_id: str, revision: int
    ) -> bool:
        return self._has_conclusion_revision_in(
            self._connection, understanding_id, conclusion_id, revision
        )

    def _has_conclusion_revision_in(
        self,
        connection: _sqlite3.Connection,
        understanding_id: str,
        conclusion_id: str,
        revision: int,
    ) -> bool:
        row = connection.execute(
            f"SELECT 1 FROM {self._schema}.conclusions"
            " WHERE understanding_id=? AND conclusion_id=? AND revision=?",
            (understanding_id, conclusion_id, revision),
        ).fetchone()
        return row is not None

    def find_curation(
        self,
        ref: m.ConclusionRevisionRef,
        *,
        as_of_version: m.UnderstandingVersionNumber | None = None,
    ) -> m.CurationDisposition | None:
        """Return exact-revision curation effective at the requested version."""
        try:
            return _curation.find_curation(
                self._connection,
                ref,
                as_of_version=as_of_version,
                schema=self._schema,
            )
        except (TypeError, ValueError) as exc:
            raise LifecycleStoreDataError(
                f"curation disposition is not canonical: {exc}"
            ) from None

    def get_curations(
        self,
        understanding_id: str,
        *,
        as_of_version: m.UnderstandingVersionNumber | None = None,
    ) -> tuple[m.CurationDisposition, ...]:
        """Return immutable curation history, optionally as of one version."""
        try:
            return _curation.get_curations(
                self._connection,
                understanding_id,
                as_of_version=as_of_version,
                schema=self._schema,
            )
        except (TypeError, ValueError) as exc:
            raise LifecycleStoreDataError(
                f"curation disposition is not canonical: {exc}"
            ) from None

    def pending_curation_candidates(
        self,
        repository_id: str,
        *,
        after: m.ConclusionRevisionRef | None = None,
    ) -> tuple[m.PendingCurationItem, ...]:
        """Return storage candidates; service support-qualifies public pending."""
        return _curation.pending_curation_candidates(
            self._connection,
            repository_id,
            after=after,
            schema=self._schema,
        )

    def _insert_curation_in(
        self,
        connection: _sqlite3.Connection,
        disposition: m.CurationDisposition,
    ) -> None:
        """Insert one immutable exact-revision curation inside an owner txn."""
        ref = disposition.ref
        if not self._has_conclusion_revision_in(
            connection,
            ref.understanding_id.value,
            ref.conclusion_id.value,
            ref.revision.value,
        ):
            raise RecordingValidationError(
                "curation target revision does not exist: "
                f"{ref.conclusion_id.value}@{ref.revision.value}"
            )
        self._get_version_in(
            connection,
            ref.understanding_id.value,
            disposition.accepted_in_version.value,
        )
        inherited_revision = (
            None
            if disposition.inherited_from is None
            else disposition.inherited_from.revision.value
        )
        try:
            connection.execute(
                f"INSERT INTO {self._schema}.conclusion_curations"
                "(understanding_id, conclusion_id, revision,"
                " accepted_in_version, origin, inherited_from_revision,"
                " canonical_json) VALUES(?,?,?,?,?,?,?)",
                (
                    ref.understanding_id.value,
                    ref.conclusion_id.value,
                    ref.revision.value,
                    disposition.accepted_in_version.value,
                    disposition.origin.value,
                    inherited_revision,
                    _json.dumps(m.to_canonical(disposition), sort_keys=True),
                ),
            )
        except _sqlite3.IntegrityError as exc:
            raise LifecycleStoreInvariantError(
                "curation disposition violates exact-revision persistence: " f"{exc}"
            ) from None

    def support_dependents(
        self, dependency_kind: str, dependency_ref: str
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        """Return exact revisions whose support references one identity."""
        return _dependents.support_dependents(
            self._connection, dependency_kind, dependency_ref, schema=self._schema
        )

    def _current_dependent_refs(
        self,
        connection: _sqlite3.Connection,
        reached: tuple[m.ConclusionRevisionRef, ...],
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        membership: dict[str, frozenset[m.ConclusionRevisionRef]] = {}
        for ref in reached:
            identity = ref.understanding_id.value
            if identity not in membership:
                understanding = self._get_understanding_in(connection, identity)
                version = self._get_version_in(
                    connection, identity, understanding.current_version.value
                )
                membership[identity] = frozenset(version.conclusions)
        return tuple(
            ref for ref in reached if ref in membership[ref.understanding_id.value]
        )

    def current_functional_route_dependents(
        self, pyramid_id: str
    ) -> tuple[m.ConclusionRevisionRef, ...]:
        """Enumerate current route dependents without decoding conclusion payloads."""
        rows = self._connection.execute(
            "SELECT DISTINCT route.understanding_id, route.conclusion_id, route.revision"
            f" FROM {self._schema}.functional_route_dependency_index AS route"
            f" JOIN {self._schema}.understandings AS understanding ON understanding.understanding_id=route.understanding_id"
            f" JOIN {self._schema}.understanding_membership AS membership ON membership.understanding_id=route.understanding_id"
            " AND membership.version=understanding.current_version"
            " AND membership.conclusion_id=route.conclusion_id"
            " AND membership.revision=route.revision WHERE route.pyramid_id=?"
            " ORDER BY route.understanding_id, route.conclusion_id, route.revision",
            (pyramid_id,),
        ).fetchall()
        return tuple(
            m.ConclusionRevisionRef(
                understanding_id=m.UnderstandingId(row["understanding_id"]),
                conclusion_id=m.ConclusionId(row["conclusion_id"]),
                revision=m.ConclusionRevisionNumber(row["revision"]),
            )
            for row in rows
        )

    # -- challenges --------------------------------------------------------

    def list_context_discovery(
        self, context_id: str
    ) -> tuple[m.DiscoveryObservation, ...]:
        rows = self._connection.execute(
            f"SELECT o.canonical_json FROM {self._schema}.context_discovery_evidence ce"
            f" JOIN {self._schema}.discovery_observations o"
            " ON o.observation_id = ce.observation_id"
            " AND o.repository_id = ce.repository_id"
            " WHERE ce.context_id=? ORDER BY o.observation_id",
            (context_id,),
        ).fetchall()
        return tuple(
            m.from_canonical(m.DiscoveryObservation, _json.loads(row["canonical_json"]))
            for row in rows
        )

    def create_challenge(self, challenge: m.Challenge) -> None:
        """Persist one explicit dispute at its current revision."""
        with self._write_transaction() as connection:
            self._validate_challenge_in(connection, challenge)
            if connection.execute(
                f"SELECT 1 FROM {self._schema}.challenges WHERE challenge_id=?",
                (challenge.facts.challenge_id.value,),
            ).fetchone():
                raise RecordingValidationError(
                    f"challenge already exists: {challenge.facts.challenge_id.value}",
                    cause_kind=RejectionCauseKind.ALREADY_EXISTS,
                )
            self._insert_challenge(connection, challenge)

    def _validate_challenge_in(
        self,
        connection: _sqlite3.Connection,
        challenge: m.Challenge,
    ) -> None:
        understanding = self._get_understanding_in(
            connection, challenge.facts.understanding_id.value
        )
        version = self._get_version_in(
            connection,
            challenge.facts.understanding_id.value,
            challenge.facts.target_version.value,
        )
        for ref in challenge.target_conclusions:
            if ref not in version.conclusions:
                raise RecordingValidationError(
                    "challenge target revision does not belong to the selected version: "
                    f"{ref.conclusion_id.value}@{ref.revision.value}"
                )
        for evidence_ref in challenge.evidence:
            if evidence_ref.repository_id != understanding.repository_id:
                raise RecordingValidationError(
                    "challenge evidence belongs to another repository"
                )

    def _insert_challenge(
        self,
        connection: _sqlite3.Connection,
        challenge: m.Challenge,
    ) -> None:
        connection.execute(
            f"INSERT INTO {self._schema}.challenges"
            "(challenge_id, understanding_id, canonical_json)"
            " VALUES(?,?,?)",
            (
                challenge.facts.challenge_id.value,
                challenge.facts.understanding_id.value,
                _json.dumps(m.to_canonical(challenge), sort_keys=True),
            ),
        )

    def record_challenge(
        self,
        command: m.CreateChallengeCommand,
        *,
        content_digest: m.ContentDigest | None = None,
    ) -> m.RecordReceipt:
        """Accept one challenge create with receipt-first replay."""
        digest = content_digest or record_content_digest(command)
        with self._write_transaction() as connection:
            now = self._clock()
            key = recording_key(command.identity)
            existing = self._get_receipt_in(connection, key)
            decision = receipt_decision(existing, key, digest)
            if decision.kind is m.ReceiptDecisionKind.REPLAY:
                if decision.receipt is None:
                    raise LifecycleStoreInvariantError(
                        "a replay decision carried no receipt"
                    )
                return decision.receipt
            if decision.kind is m.ReceiptDecisionKind.CONFLICT:
                raise RecordingConflict(
                    decision.reason
                    or "this submission identity already committed different content",
                    cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
                )
            context = self._get_context_in(
                connection, command.identity.context_id.value
            )
            self._require_live_context(context, now, command.identity.repository_id)
            challenge_id = challenge_identity(command.identity)
            challenge = build_challenge(
                challenge_id=challenge_id,
                understanding_id=command.understanding_id,
                target_version=command.target_version,
                target_conclusions=command.target_conclusions,
                reason=command.reason,
                evidence=command.evidence,
                provenance=command.provenance,
                now=now,
            )
            self._validate_challenge_in(connection, challenge)
            self._insert_challenge(connection, challenge)
            receipt = self._accepted_receipt(
                key, context, digest, now, accepted_challenge_opening(challenge)
            )
            self._write_receipt(connection, receipt)
            return receipt

    def find_challenge(self, challenge_id: str) -> m.Challenge | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.challenges WHERE challenge_id=?",
            (challenge_id,),
        ).fetchone()
        if row is None:
            return None
        return m.from_canonical(m.Challenge, _json.loads(row["canonical_json"]))

    def get_challenge(self, challenge_id: str) -> m.Challenge:
        return self._get_challenge_in(self._connection, challenge_id)

    def _get_challenge_in(
        self, connection: _sqlite3.Connection, challenge_id: str
    ) -> m.Challenge:
        row = connection.execute(
            f"SELECT canonical_json FROM {self._schema}.challenges WHERE challenge_id=?",
            (challenge_id,),
        ).fetchone()
        if row is None:
            raise LifecycleRecordNotFound("challenge", challenge_id)
        return m.from_canonical(m.Challenge, _json.loads(row["canonical_json"]))

    def get_challenges(self, understanding_id: str) -> tuple[m.Challenge, ...]:
        return self._get_challenges_in(self._connection, understanding_id)

    def _get_challenges_in(
        self, connection: _sqlite3.Connection, understanding_id: str
    ) -> tuple[m.Challenge, ...]:
        rows = connection.execute(
            f"SELECT canonical_json FROM {self._schema}.challenges"
            " WHERE understanding_id=? ORDER BY challenge_id",
            (understanding_id,),
        ).fetchall()
        return tuple(
            m.from_canonical(m.Challenge, _json.loads(row["canonical_json"]))
            for row in rows
        )

    def find_verification_run(self, run_id: str) -> m.VerificationRun | None:
        row = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.verification_runs WHERE run_id=?",
            (run_id,),
        ).fetchone()
        if row is None:
            return None
        return m.from_canonical(m.VerificationRun, _json.loads(row["canonical_json"]))

    def get_verification_run(self, run_id: str) -> m.VerificationRun:
        run = self.find_verification_run(run_id)
        if run is None:
            raise LifecycleRecordNotFound("verification run", run_id)
        return run

    def list_verification_runs(
        self, repository_id: str
    ) -> tuple[m.VerificationRun, ...]:
        rows = self._connection.execute(
            f"SELECT canonical_json FROM {self._schema}.verification_runs"
            " WHERE repository_id=? ORDER BY run_id",
            (repository_id,),
        ).fetchall()
        return tuple(
            m.from_canonical(m.VerificationRun, _json.loads(row["canonical_json"]))
            for row in rows
        )

    # -- retention ---------------------------------------------------------

    def reap_expired(self, now: _datetime.datetime | None = None) -> int:
        """Only installation cleanup can release addressed contexts and receipts."""
        moment = now or self._clock()
        with self._write_transaction() as connection:
            return connection.execute(
                f"DELETE FROM {self._schema}.investigation_contexts"
                " WHERE expires_at IS NOT NULL AND expires_at < ?"
                " AND json_extract(canonical_json, '$.addressing') IS NULL",
                (_timestamp(moment),),
            ).rowcount

    # -- transactional writers --------------------------------------------

    def _write_transition(
        self,
        connection: _sqlite3.Connection,
        transition: UnderstandingTransition,
    ) -> None:
        understanding = transition.understanding
        version = transition.new_version
        connection.execute(
            f"INSERT INTO {self._schema}.understandings"
            "(understanding_id, repository_id, surface_kind, surface_locator,"
            " question, scope_json, current_version, canonical_json)"
            " VALUES(?,?,?,?,?,?,?,?)"
            " ON CONFLICT(understanding_id) DO UPDATE SET"
            " repository_id=excluded.repository_id,"
            " surface_kind=excluded.surface_kind,"
            " surface_locator=excluded.surface_locator,"
            " question=excluded.question,"
            " scope_json=excluded.scope_json,"
            " current_version=excluded.current_version,"
            " canonical_json=excluded.canonical_json",
            (
                understanding.understanding_id.value,
                understanding.repository_id,
                understanding.surface.kind.value,
                understanding.surface.locator,
                understanding.question,
                _json.dumps(m.to_canonical(understanding.scope), sort_keys=True),
                understanding.current_version.value,
                _json.dumps(m.to_canonical(understanding), sort_keys=True),
            ),
        )
        connection.execute(
            f"INSERT INTO {self._schema}.understanding_versions"
            "(understanding_id, version, canonical_json) VALUES(?,?,?)",
            (
                version.understanding_id.value,
                version.version.value,
                _json.dumps(m.to_canonical(version), sort_keys=True),
            ),
        )
        for revision in transition.new_conclusions:
            connection.execute(
                f"INSERT INTO {self._schema}.conclusions"
                "(understanding_id, conclusion_id, revision, canonical_json)"
                " VALUES(?,?,?,?)",
                (
                    revision.understanding_id.value,
                    revision.conclusion_id.value,
                    revision.revision.value,
                    _json.dumps(m.to_canonical(revision), sort_keys=True),
                ),
            )
            for dependency_kind, dependency_ref in _support_rows(revision):
                connection.execute(
                    f"INSERT INTO {self._schema}.support_dependencies"
                    "(understanding_id, conclusion_id, revision,"
                    " dependency_kind, dependency_ref) VALUES(?,?,?,?,?)",
                    (
                        revision.understanding_id.value,
                        revision.conclusion_id.value,
                        revision.revision.value,
                        dependency_kind,
                        dependency_ref,
                    ),
                )
            for route in _functional_route_rows(revision):
                connection.execute(
                    f"INSERT INTO {self._schema}.functional_route_dependency_index"
                    "(understanding_id, conclusion_id, revision, pyramid_id,"
                    " repository_id, route_identity) VALUES(?,?,?,?,?,?)",
                    (
                        revision.understanding_id.value,
                        revision.conclusion_id.value,
                        revision.revision.value,
                        route.pyramid_id.value,
                        route.repository_id,
                        route.route_identity.value,
                    ),
                )
        for ref in version.conclusions:
            connection.execute(
                f"INSERT OR REPLACE INTO {self._schema}.understanding_membership"
                "(understanding_id, version, conclusion_id, revision)"
                " VALUES(?,?,?,?)",
                (
                    version.understanding_id.value,
                    version.version.value,
                    ref.conclusion_id.value,
                    ref.revision.value,
                ),
            )

    def _write_challenge_effects(
        self,
        connection: _sqlite3.Connection,
        effects: tuple[ChallengeEffect, ...],
    ) -> None:
        for effect in effects:
            challenge = self._get_challenge_in(connection, effect.challenge_id.value)
            updated = _dataclasses.replace(
                challenge,
                facts=_dataclasses.replace(
                    challenge.facts,
                    challenge_revision=effect.new_revision,
                    state=effect.state,
                ),
                resolution=effect.resolution,
                dispositions=challenge.dispositions + (effect.disposition,),
            )
            connection.execute(
                f"UPDATE {self._schema}.challenges SET canonical_json=? WHERE challenge_id=?",
                (
                    _json.dumps(m.to_canonical(updated), sort_keys=True),
                    updated.facts.challenge_id.value,
                ),
            )

    def _receipt_origin(self, key: m.RecordingKey, digest: m.ContentDigest) -> str:
        binding = self._request_binding
        if binding is None:
            return key.repository_id
        if binding.request_id != key.request_id or binding.content_digest != digest:
            raise LifecycleStoreInvariantError("receipt differs from reserved request")
        return binding.repository_id

    def _accepted_receipt(
        self,
        key: m.RecordingKey,
        context: m.InvestigationContext,
        digest: m.ContentDigest,
        now: _datetime.datetime,
        effect: m.RuntimeAcceptedEffect,
    ) -> m.RecordReceipt:
        return build_receipt(
            key,
            digest,
            now,
            effect=effect,
            context=m.InvestigationContextRef(
                repository_id=context.repository_id, context_id=context.context_id
            ),
            original_addressing_repository_id=self._receipt_origin(key, digest),
            replay_expires_at=now + self.retention.replay_retention,
        )

    def _write_receipt(
        self, connection: _sqlite3.Connection, receipt: m.RecordReceipt
    ) -> None:
        connection.execute(
            f"INSERT INTO {self._schema}.record_receipts"
            "(repository_id, request_id, content_digest,"
            " canonical_json, replay_expires_at) VALUES(?,?,?,?,?)",
            (
                receipt.key.repository_id,
                receipt.key.request_id.value,
                receipt.content_digest.value,
                _json.dumps(m.to_canonical(receipt), sort_keys=True),
                (
                    _timestamp(receipt.replay_expires_at)
                    if receipt.replay_expires_at
                    else None
                ),
            ),
        )


def _ranges_json(ranges: tuple[m.SourceRange, ...]) -> str:
    return _json.dumps([m.to_canonical(item) for item in ranges], sort_keys=True)


def _observation_from_row(row: _sqlite3.Row) -> SourceObservationRecord:
    ranges = tuple(
        m.from_canonical(m.SourceRange, item)
        for item in _json.loads(row["delivered_ranges_json"])
    )
    return SourceObservationRecord(
        observation_id=m.SourceObservationId(row["observation_id"]),
        repository_id=row["repository_id"],
        evidence=m.from_canonical(m.EvidenceRef, _json.loads(row["canonical_json"])),
        content_digest=m.ContentDigest(row["content_digest"]),
        captured_at=_datetime.datetime.fromisoformat(row["captured_at"]),
        total_lines=int(row["total_lines"]),
        delivered_ranges=ranges,
        whole_file=bool(row["whole_file"]),
    )


def _context_from_json(payload: str) -> m.InvestigationContext:
    return m.from_canonical(m.InvestigationContext, _json.loads(payload))


def _functional_route_rows(
    revision: m.ConclusionRevision,
) -> tuple[m.FunctionalRouteSupport, ...]:
    """Derive schema-14 route-index rows from canonical support only."""
    return tuple(
        dependency
        for dependency in revision.content.support
        if isinstance(dependency, m.FunctionalRouteSupport)
    )


def _support_rows(
    revision: m.ConclusionRevision,
) -> tuple[tuple[str, str], ...]:
    """Project one revision's typed support into its reverse-index rows."""
    rows: list[tuple[str, str]] = []
    for dependency in revision.content.support:
        if isinstance(dependency, m.SourceSupport):
            rows.append(("SOURCE", dependency.observation_id.value))
            continue
        if isinstance(dependency, m.DiscoverySupport):
            rows.append(("DISCOVERY", dependency.observation_id.value))
            continue
        if isinstance(dependency, m.PremiseSupport):
            premise = dependency.premise
            rows.append(
                (
                    "PREMISE",
                    f"{premise.understanding_id.value}/"
                    f"{premise.conclusion_id.value}@"
                    f"{premise.revision.value}",
                )
            )
            continue
        if isinstance(dependency, m.AuthoritySupportDependency):
            rows.append(
                ("AUTHORITY", dependency.authority.evidence_ref.evidence_id.value)
            )
            continue
        if isinstance(dependency, m.FunctionalRouteSupport):
            rows.append(("FUNCTIONAL_ROUTE", dependency.route_identity.value))
            continue
        raise TypeError(f"unhandled support dependency: {type(dependency).__name__}")
    return tuple(rows)
