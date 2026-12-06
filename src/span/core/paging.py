"""Pure exact-prefix fitting for canonical bound result delivery (FD-55)."""

from __future__ import annotations

from typing import Callable as _Callable

__all__ = ["largest_fitting_prefix"]


def _monotone_prefix(low: int, high: int, fits: _Callable[[int], bool]) -> int | None:
    best = None
    while low <= high:
        middle = (low + high) // 2
        if fits(middle):
            best = middle
            low = middle + 1
        else:
            high = middle - 1
    return best


def largest_fitting_prefix(
    total: int,
    fits: _Callable[[int], bool],
    *,
    transitions: tuple[int, ...] = (),
    possible: _Callable[[int], bool] | None = None,
) -> int | None:
    """Find the largest exact fit across monotone envelope segments.

    The terminal envelope may shrink. Within a truncated segment the encoded
    size grows, but a new omission coordinate at a transition can shrink it.
    An optional monotone necessary condition bounds the search before probing
    segments, so a large undeliverable suffix need not be encoded repeatedly.
    """
    if total < 0:
        raise ValueError("collection size must be non-negative")
    if fits(total):
        return total
    high = total - 1
    if possible is not None:
        high = _monotone_prefix(1, high, possible) or 0
    for low in sorted({1, *(n for n in transitions if 1 < n <= high)}, reverse=True):
        best = _monotone_prefix(low, high, fits)
        if best is not None:
            return best
        high = low - 1
    return 0 if total > 0 and fits(0) else None
