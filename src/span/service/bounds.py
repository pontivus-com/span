"""Server-owned operational bounds (FD-54, technical design §13).

These are finite service limits, not semantic thresholds and not caller
choices. The composition boundary applies them; no public request carries a
response budget or a traversal bound.
"""

import datetime as _datetime

from span.core import model as m
from span.core.model import QueryBounds, ServiceBoundsPolicy
from span.core.recording import RecordingValidationError, acceptance_envelope
from span.core.schema import canonical_result_payload, encode_result_payload

__all__ = ["DEFAULT_SERVICE_BOUNDS_POLICY"]


def _bounds(
    max_results: int,
    max_depth: int,
    max_subjects: int,
    max_evidence_units: int,
    max_evidence_bytes: int,
    max_candidate_claims: int,
    max_candidate_relationships: int,
) -> QueryBounds:
    return QueryBounds(
        max_results=max_results,
        max_depth=max_depth,
        max_subjects=max_subjects,
        max_evidence_units=max_evidence_units,
        max_evidence_bytes=max_evidence_bytes,
        max_candidate_claims=max_candidate_claims,
        max_candidate_relationships=max_candidate_relationships,
    )


#: Initial required policy (plan §5.1). Operational bounds, not semantic
#: thresholds: changeable only as a configuration/versioned product
#: decision, never per-call model judgment.
DEFAULT_SERVICE_BOUNDS_POLICY = ServiceBoundsPolicy(
    # O-3: largest wire result observed delivered inline on the smaller of the
    # two supported hosts (OpenCode); Codex inlined 62,589 bytes. A per-host
    # install may raise it up to that host's measured value.
    max_response_bytes=51_133,
    default_query_bounds=_bounds(
        max_results=50,
        max_depth=2,
        max_subjects=8,
        max_evidence_units=24,
        max_evidence_bytes=96_000,
        max_candidate_claims=64,
        max_candidate_relationships=64,
    ),
    maximum_query_bounds=_bounds(
        max_results=250,
        max_depth=6,
        max_subjects=32,
        max_evidence_units=96,
        max_evidence_bytes=384_000,
        max_candidate_claims=256,
        max_candidate_relationships=256,
    ),
    hook_fast_bounds=_bounds(
        max_results=25,
        max_depth=0,
        max_subjects=8,
        max_evidence_units=16,
        max_evidence_bytes=64_000,
        max_candidate_claims=1,
        max_candidate_relationships=1,
    ),
)


def _payload_size(payload: dict[str, object]) -> int:
    return len(encode_result_payload(payload).encode("utf-8"))


def encoded_size(value: object) -> int:
    """The exact MCP wire size: the budget is measured on delivered bytes."""
    return _payload_size(canonical_result_payload(value))


def prefix_sizes(value: object) -> tuple[int, int]:
    """Exact bytes and a monotone lower bound for nonterminal prefix fitting.

    Only the root and embedded governance omission strings may disappear
    across collection boundaries. Remove them from the transient measurement
    projection, not from the result. The exact encoding still decides delivery.
    """
    payload = canonical_result_payload(value)
    exact = _payload_size(payload)
    for owner in (payload, payload.get("functional_pyramid")):
        if isinstance(owner, dict) and "omitted" in owner:
            owner["omitted"] = []
    return exact, _payload_size(payload)


def require_acceptance_capacity(
    selector: m.ReceiptRetrievalSelector | m.FunctionalPyramidReceiptSelector,
    limit: int,
) -> None:
    """FD-57 / TD 13: preflight the actual minimum envelope before mutation.

    Canonical timestamps use ISO format. Python's aware datetime can have
    microseconds in both the clock time and its strictly sub-day UTC offset.
    Use that maximum representation, not a guessed byte reservation, so a
    later commit-time representation never exceeds the checked envelope.
    Both fixed public reasons are measured with the real wire encoder.
    """
    maximum_offset = _datetime.timedelta(days=1) - _datetime.timedelta(microseconds=1)
    moment = _datetime.datetime.max.replace(tzinfo=_datetime.timezone(maximum_offset))
    required = max(
        encoded_size(acceptance_envelope(selector, moment, historical=historical))
        for historical in (False, True)
    )
    if required > limit:
        raise RecordingValidationError(
            "minimum accepted receipt handoff exceeds the response budget",
            public_cause=(
                "the receipt identity cannot fit the minimum acceptance envelope; "
                "use a shorter new request identity before recording"
            ),
        )
