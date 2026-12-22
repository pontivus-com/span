"""One read-time surface status composer shared by ask and record (FD-60)."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator

from span.core import model as m
from span.core import selection
from span.ports.lifecycle import LifecycleStorePort
from span.service.support import SupportService
from span.service.evidence import EvidenceService

_observed_scopes: ContextVar[dict[str, tuple[m.EvidenceScope, ...]] | None] = (
    ContextVar("observed_scopes", default=None)
)


@contextmanager
def coverage_observation() -> Iterator[None]:
    """Read current revision membership lazily, once per owner in an ordered ask."""
    token = _observed_scopes.set({})
    try:
        yield
    finally:
        _observed_scopes.reset(token)


def _examined_scopes(
    store: LifecycleStorePort, repository_id: str
) -> tuple[m.EvidenceScope, ...]:
    scopes = _observed_scopes.get()
    if scopes is None:
        return store.current_revision_scopes(repository_id)
    if repository_id not in scopes:
        scopes[repository_id] = store.current_revision_scopes(repository_id)
    return scopes[repository_id]


def compose_surface_status(
    subject: m.StatusSubject,
    *,
    store: LifecycleStorePort,
    support: SupportService,
    evidence: EvidenceService,
    selected: tuple[m.Understanding, ...] | None = None,
    evaluations: tuple[m.UnderstandingSupport, ...] | None = None,
) -> m.SurfaceStatus:
    surface = subject.surface
    if not isinstance(subject, m.SurfaceStatusSubject):
        if selected is None:
            raise ValueError("exact status requires its selected population")
        return _distribution(
            subject, selected, store=store, support=support, evaluations=evaluations
        )
    # FD-8/59: a matched file covers its sole member and cannot own children.
    # A miss still needs scopes recorded on other surfaces.
    if surface.kind is m.SurfaceKind.FILE and selected is not None:
        return _surface_distribution(
            surface,
            selected,
            () if selected else _examined_scopes(store, surface.repository_id),
            store=store,
            support=support,
            evidence=evidence,
            evaluations=evaluations,
        )
    all_understandings = tuple(store.list_understandings(surface.repository_id))
    own = (
        selected
        if selected is not None
        else tuple(item for item in all_understandings if item.surface == surface)
    )
    examined = _examined_scopes(store, surface.repository_id)
    examined_symbols = frozenset(
        item.surface.locator
        for item in all_understandings
        if item.surface.kind is m.SurfaceKind.SYMBOL
    )
    surfaces = store.list_surfaces(surface.repository_id)
    children = selection.immediate_children(surface, surfaces)
    summaries = tuple(
        selection.summarize_surface(
            _surface_distribution(
                child,
                tuple(item for item in all_understandings if item.surface == child),
                examined,
                examined_symbols=examined_symbols,
                store=store,
                support=support,
                evidence=evidence,
            )
        )
        for child in children
    )
    return _surface_distribution(
        surface,
        own,
        examined,
        examined_symbols=examined_symbols,
        store=store,
        support=support,
        evidence=evidence,
        descendants=summaries,
        evaluations=evaluations,
    )


def _distribution(
    subject: m.StatusSubject,
    understandings: tuple[m.Understanding, ...],
    *,
    store: LifecycleStorePort,
    support: SupportService,
    coverage: tuple[int, bool] | None = None,
    descendants: tuple[m.SurfaceStatusSummary, ...] = (),
    evaluations: tuple[m.UnderstandingSupport, ...] | None = None,
) -> m.SurfaceStatus:
    if evaluations is None:
        evaluations = tuple(
            support.evaluate_version(
                understanding.understanding_id.value,
                understanding.current_version.value,
            )
            for understanding in understandings
        )
    curated = frozenset(
        conclusion.ref
        for qualification in evaluations
        for conclusion in qualification.conclusions
        if conclusion.evaluation.state is m.SupportState.CURRENT
        and store.find_curation(conclusion.ref, as_of_version=qualification.version)
        is not None
    )
    return selection.status_distribution(
        subject, evaluations, curated, coverage=coverage, descendants=descendants
    )


def _surface_distribution(
    surface: m.SurfaceKey,
    understandings: tuple[m.Understanding, ...],
    examined: tuple[m.EvidenceScope, ...],
    *,
    examined_symbols: frozenset[str] = frozenset(),
    store: LifecycleStorePort,
    support: SupportService,
    evidence: EvidenceService,
    descendants: tuple[m.SurfaceStatusSummary, ...] = (),
    evaluations: tuple[m.UnderstandingSupport, ...] | None = None,
) -> m.SurfaceStatus:
    coverage = _unexamined(
        surface,
        understandings,
        examined,
        examined_symbols,
        store=store,
        evidence=evidence,
    )
    return _distribution(
        m.SurfaceStatusSubject(surface),
        understandings,
        store=store,
        support=support,
        coverage=coverage,
        descendants=descendants,
        evaluations=evaluations,
    )


def _is_examined(locator: str, scopes: tuple[m.EvidenceScope, ...]) -> bool:
    member = m.EvidenceScope(paths=(locator,))
    return any(m.evidence_scope_contains(scope, member) for scope in scopes)


def _unexamined(
    surface: m.SurfaceKey,
    understandings: tuple[m.Understanding, ...],
    examined: tuple[m.EvidenceScope, ...],
    examined_symbols: frozenset[str],
    *,
    store: LifecycleStorePort,
    evidence: EvidenceService,
) -> tuple[int, bool]:
    """Boundary members with no understanding, and whether the count is bounded.

    A path or symbol surface is exactly one enumerable member. A declared
    surface can only enumerate the path and symbol surfaces the store has
    seen, so it reports the limit rather than claiming completeness
    (FD-8, scope.md "never as completeness").
    """
    if surface.kind in (m.SurfaceKind.FILE, m.SurfaceKind.SYMBOL):
        if _is_examined(surface.locator, examined):
            return 0, False
        return (0 if understandings else 1), False
    declared = store.find_surface(surface)
    if declared is None:
        return 0, True
    if not (declared.boundary.paths or declared.boundary.symbols):
        return 0, True
    unexamined = 0
    if declared.boundary.paths:
        for path in evidence.inventory_paths(
            surface.repository_id,
            m.EvidenceScope(paths=declared.boundary.paths),
        ):
            if not _is_examined(path, examined):
                unexamined += 1
    for symbol in declared.boundary.symbols:
        if symbol not in examined_symbols and not _is_examined(symbol, examined):
            unexamined += 1
    return unexamined, True
