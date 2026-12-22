"""Cooperative cancellation for a single synchronous dispatch (FD-20, FD-45)."""

from asyncio import CancelledError
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_cancelled: ContextVar[Callable[[], bool] | None] = ContextVar(
    "span_cancelled", default=None
)


@contextmanager
def cancellation_scope(cancelled: Callable[[], bool]) -> Iterator[None]:
    """Bind only the calling worker's request. Never carry it into the next call."""
    token = _cancelled.set(cancelled)
    try:
        yield
    finally:
        _cancelled.reset(token)


def checkpoint() -> None:
    cancelled = _cancelled.get()
    if cancelled is not None and cancelled():
        raise CancelledError
