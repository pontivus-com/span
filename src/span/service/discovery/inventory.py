"""Span service evidence discovery (plan §6.2, §8.4–§8.5; v0.6 §14 Amendment A-01).

Relevance only — nothing selected here carries authority (authority is
established solely by §6.3 validation in the core). Verbatim from
span.service_operations; only the module path changed.
"""

from __future__ import annotations

from span.core import model as m
from span.ports.evidence import EvidenceSource


def enumerate_target_inventory(
    repository_id: str,
    scope: m.EvidenceScope,
    *,
    evidence: EvidenceSource,
    fingerprint_locators: tuple[str, ...] = (),
) -> tuple[tuple[tuple[str, str], ...], dict[str, str]]:
    """Enumerate complete exact membership through the metadata-only port.

    Identical identities deduplicate; conflicting identity/locator mappings
    fail closed. Fingerprints are requested separately, never implied by
    enumerating membership.
    """
    entries, fingerprints = evidence.list_inventory_entries(
        repository_id, scope, fingerprint_locators
    )
    locators: dict[str, str] = {}
    for locator, evidence_id in entries:
        previous = locators.setdefault(evidence_id, locator)
        if previous != locator:
            raise ValueError(f"conflicting evidence identity for {evidence_id!r}")
    return tuple(sorted((loc, eid) for eid, loc in locators.items())), fingerprints


def _inventory_snapshot(
    repository_id: str,
    discovery_scope: m.EvidenceScope,
    *,
    evidence: EvidenceSource,
    seeds: tuple[tuple[str, str], ...] = (),
    precomputed: tuple[str, dict[str, str]] | None = None,
) -> tuple[str, dict[str, str]]:
    """Inventory snapshot plus per-seed map (plan §8.5, J-1).

    Membership is enumerated over ``discovery_scope`` only. An empty
    scope enumerates the repository inventory, which is meaningful for
    initialization and inventory operations; persisted task coverage
    requires a non-empty scope. The combined fingerprint covers
    FROM-THAT-SCOPE membership,
    not content: newly added in-scope sources are visible even with no
    existing dependants, while content changes to known sources stay
    per-item through direct dependencies (MI-07 partial staleness).
    Seed content fingerprints come from the same metadata walk and may
    resolve outside the scope without enlarging membership.

    ``precomputed`` accepts one shared (membership, seed map) pair — typically
    one walk per scope per status call whose seed union covers every coverage
    examined against that scope. Same bytes, no extra walks.
    """
    import hashlib as _hashlib

    if precomputed is not None:
        # One walk per scope: the caller already produced this scope's
        # membership fingerprint and per-seed map.
        return precomputed
    entries, fingerprints = enumerate_target_inventory(
        repository_id,
        discovery_scope,
        evidence=evidence,
        fingerprint_locators=tuple(loc for loc, _ in seeds),
    )
    pairs = sorted(eid for _, eid in entries)
    membership = _hashlib.sha256(repr(pairs).encode("utf-8")).hexdigest()
    return membership, {eid: fingerprints.get(loc, "") for loc, eid in seeds}
