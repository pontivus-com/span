"""Typed rejection causes shared by core, service, and shell.

A rejection is the caller's to resolve and carries a typed cause. The adapter
copies the typed cause into the public result; it never derives a cause or an
action from message text (FD-39, FD-41, TD §9.2).
"""

from __future__ import annotations

import enum as _enum
from dataclasses import dataclass as _dataclass

__all__ = [
    "Rejection",
    "RejectionCauseKind",
    "StructuralFault",
    "StructuralValidationError",
    "SurfaceConflict",
    "required_action_for",
]


@_dataclass(frozen=True)
class StructuralFault:
    """One public structural coordinate and the canonical rule it violates."""

    coordinate: str
    rule: str
    message: str

    def __post_init__(self) -> None:
        if not self.coordinate or not self.rule or not self.message:
            raise ValueError("structural faults require coordinate, rule, and message")


class StructuralValidationError(ValueError):
    """Aggregate independently determinable request-shape faults."""

    def __init__(self, faults: tuple[StructuralFault, ...]) -> None:
        if not faults:
            raise ValueError(
                "a structural validation error requires at least one fault"
            )
        self.faults = faults
        super().__init__("; ".join(_render_structural_fault(item) for item in faults))

    def with_prefix(self, prefix: str) -> "StructuralValidationError":
        def coordinate(value: str) -> str:
            if value == "root":
                return prefix
            if value.startswith("["):
                return f"{prefix}{value}"
            return f"{prefix}.{value}"

        return StructuralValidationError(
            tuple(
                StructuralFault(
                    coordinate=coordinate(item.coordinate),
                    rule=item.rule,
                    message=item.message,
                )
                for item in self.faults
            )
        )


def _render_structural_fault(fault: StructuralFault) -> str:
    return f"{fault.coordinate}: {fault.message}"


class RejectionCauseKind(_enum.Enum):
    """Why a write was rejected, independent of its human message."""

    VALIDATION = "validation"
    SOURCE_DRIFT = "source_drift"
    VERSION_CONFLICT = "version_conflict"
    SURFACE_CONFLICT = "surface_conflict"
    SURFACE_REQUIRED = "surface_required"
    SURFACE_AMBIGUOUS = "surface_ambiguous"
    SURFACE_MISMATCH = "surface_mismatch"
    CONTEXT_TARGET_CONFLICT = "context_target_conflict"
    CONTEXT_BINDING_CONFLICT = "context_binding_conflict"
    CONTEXT_SCOPE_CONFLICT = "context_scope_conflict"
    CONTEXT_REQUIRED = "context_required"
    CONTINUATION_INVALID = "continuation_invalid"
    OBSERVATION_NOT_ADMITTED = "observation_not_admitted"
    REPLAY_CONFLICT = "replay_conflict"
    ALREADY_EXISTS = "already_exists"


def required_action_for(kind: RejectionCauseKind) -> str:
    """The one remedy for a typed cause; never derived from a message."""
    if kind is RejectionCauseKind.SOURCE_DRIFT:
        return "re-read the cited evidence, then record against the current revision"
    if kind is RejectionCauseKind.VERSION_CONFLICT:
        return "re-read the named state, then retry with its current version"
    if kind is RejectionCauseKind.SURFACE_CONFLICT:
        return "re-read the surface, then retry with its current boundary version"
    if kind is RejectionCauseKind.SURFACE_REQUIRED:
        return (
            "supply surface, or one scope_paths entry, or record against the "
            "context from ask"
        )
    if kind is RejectionCauseKind.SURFACE_AMBIGUOUS:
        return (
            "keep the intended semantic scope and cite evidence files in support; "
            "record separate conclusions for separate semantic surfaces; "
            "select an explicitly declared service/domain only when it owns the conclusion"
        )
    if kind is RejectionCauseKind.SURFACE_MISMATCH:
        return "make surface agree with the carried scope, or omit it and let Span derive it"
    if kind is RejectionCauseKind.CONTEXT_TARGET_CONFLICT:
        return "omit the explicit target when recording against a question context"
    if kind is RejectionCauseKind.CONTEXT_BINDING_CONFLICT:
        return "reuse the original content for this request identity, or use a new request identity"
    if kind is RejectionCauseKind.CONTEXT_SCOPE_CONFLICT:
        return "use evidence inside this context's scope, or omit context and supply direct scope/evidence so Span derives a recording context"
    if kind is RejectionCauseKind.CONTEXT_REQUIRED:
        return "supply the context that admitted these references, or provide explicit scope with direct source/discovery evidence"
    if kind is RejectionCauseKind.CONTINUATION_INVALID:
        return (
            "use a previously issued continuation for the same selection; "
            "repeat the original obtain for a pure read, retrieve the accepted "
            "receipt for an accepted write, or report an unavailable completed-effect selection"
        )
    if kind is RejectionCauseKind.OBSERVATION_NOT_ADMITTED:
        return (
            "use an observation admitted to this context, or cite a direct locator "
            "inside its scope; otherwise omit context and supply explicit "
            "scope/direct evidence"
        )
    if kind is RejectionCauseKind.REPLAY_CONFLICT:
        return (
            "reuse the original content for this request identity, or start a new "
            "request identity"
        )
    if kind is RejectionCauseKind.ALREADY_EXISTS:
        return (
            "record against the existing understanding with actions.add, "
            "actions.correct, or actions.replace"
        )
    return "correct the named field, then retry"


class Rejection(ValueError):
    """A typed, actionable rejection raised by the service or the store."""

    def __init__(
        self,
        cause: str,
        *,
        cause_kind: RejectionCauseKind = RejectionCauseKind.VALIDATION,
        current_version: int | None = None,
        current_boundary_version: int | None = None,
        public_identity: str | None = None,
        public_cause: str | None = None,
        required_action: str | None = None,
    ) -> None:
        super().__init__(cause)
        self.cause = cause
        self.cause_kind = cause_kind
        self.required_action = required_action or required_action_for(cause_kind)
        self.current_version = current_version
        self.current_boundary_version = current_boundary_version
        self.public_identity = public_identity
        self.public_cause = public_cause


class SurfaceConflict(ValueError):
    """A declared-surface boundary conflict, distinct from a store failure.

    The service maps this to a public ``Rejected`` with the current boundary
    version. It is not ``Unavailable``: the caller can resolve it.
    """

    def __init__(
        self, cause: str, *, current_boundary_version: int | None = None
    ) -> None:
        super().__init__(cause)
        self.cause = cause
        self.current_boundary_version = current_boundary_version
