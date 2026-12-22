"""Shared SQLite transaction primitives for Span-owned stores."""

from __future__ import annotations

import contextlib as _contextlib
import sqlite3 as _sqlite3
import typing as _typing

from span.service.cancellation import checkpoint


def _classify_contention(exc: _sqlite3.Error, error: type[Exception]) -> None:
    # The low byte of extended result codes is the primary SQLite code.
    match exc:
        case _sqlite3.Error(sqlite_errorcode=code) if code & 0xFF in (
            _sqlite3.SQLITE_BUSY,
            _sqlite3.SQLITE_LOCKED,
        ):
            raise error("SQLite storage contention") from exc


class _StoreConnection(_sqlite3.Connection):
    """Classify statement locks even during schema checks and ordinary reads."""

    contention_error: type[Exception]

    def execute(
        self, sql: str, parameters: _sqlite3._Parameters = (), /
    ) -> _sqlite3.Cursor:
        try:
            return super().execute(sql, parameters)
        except _sqlite3.Error as exc:
            _classify_contention(exc, self.contention_error)
            raise


def connect_store(
    database: str, *, uri: bool, contention_error: type[Exception]
) -> _sqlite3.Connection:
    connection = _sqlite3.connect(
        database, uri=uri, check_same_thread=False, factory=_StoreConnection
    )
    connection.contention_error = contention_error
    return connection


@_contextlib.contextmanager
def immediate_transaction(
    connection: _sqlite3.Connection,
    *,
    contention_error: type[Exception],
) -> _typing.Iterator[_sqlite3.Connection]:
    """Serialize one write decision with BEGIN IMMEDIATE and atomic rollback."""
    checkpoint()
    try:
        connection.execute("BEGIN IMMEDIATE")
        try:
            checkpoint()
            yield connection
            checkpoint()
            connection.commit()
        except BaseException:
            # A busy COMMIT can leave the transaction and reservations open.
            connection.rollback()
            raise
    except _sqlite3.Error as exc:
        _classify_contention(exc, contention_error)
        raise
