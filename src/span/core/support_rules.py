"""Pure deterministic support decisions.

The core owns these rules. Services gather typed observations through ports
and call them; the shell only enforces storage and clock effects.
"""

from __future__ import annotations

import datetime as _datetime
import hashlib as _hashlib
from collections.abc import Generator as _Generator

from span.core.identity import payload_digest
from span.core import model as _m
from span.core.model import support as _s


class RetainedChallengeHistoryUnavailable(OSError):
    """FD-37: the retained dispute cannot be qualified or settled exactly."""

    def __init__(
        self, challenge_id: _m.ChallengeId, target: _m.ConclusionRevisionRef
    ) -> None:
        self.challenge_id = challenge_id
        self.target = target
        super().__init__(
            f"challenge {challenge_id.value}: target {target.label} unavailable"
        )


def challenge_successors(
    challenge: _m.Challenge,
    membership: tuple[_m.ConclusionRevisionRef, ...],
    revisions: tuple[_m.ConclusionRevision, ...],
    accepted: tuple[_m.AcceptedUnderstandingEffect, ...],
    *,
    proposed: tuple[_m.AcceptedRevisionEffect, ...] = (),
) -> tuple[_m.ConclusionRevisionRef, ...]:
    """Resolve every original target through exact retained lineage facts."""
    known = {
        (item.understanding_id, item.conclusion_id, item.revision) for item in revisions
    }
    successors: list[_m.ConclusionRevisionRef] = []
    for target in challenge.target_conclusions:
        successor = retained_successor(target, membership, accepted, proposed=proposed)
        target_key = (target.understanding_id, target.conclusion_id, target.revision)
        if (
            target_key not in known
            or successor is None
            or successor in successors
            or (successor.understanding_id, successor.conclusion_id, successor.revision)
            not in known
        ):
            raise RetainedChallengeHistoryUnavailable(
                challenge.facts.challenge_id, target
            )
        successors.append(successor)
    return tuple(successors)


def unsettled_challenges(
    ref: _m.ConclusionRevisionRef,
    challenges: tuple[_m.Challenge, ...],
    revisions: tuple[_m.ConclusionRevision, ...],
    snapshot: _m.UnderstandingVersion,
    accepted: tuple[_m.AcceptedUnderstandingEffect, ...],
) -> tuple[_m.Challenge, ...]:
    """Keep disputes attached to exact targets and unchanged successor meaning."""
    content = {
        (item.understanding_id, item.conclusion_id, item.revision): item.content
        for item in revisions
    }
    selected = content.get((ref.understanding_id, ref.conclusion_id, ref.revision))
    applicable: list[_m.Challenge] = []
    applicable_effects = tuple(
        effect for effect in accepted if effect.version.value <= snapshot.version.value
    )
    for challenge in challenges:
        if challenge.facts.state is _m.ChallengeState.RESOLVED:
            continue
        if snapshot.version.value < challenge.facts.target_version.value:
            # A later dispute can still name an exact revision in an older snapshot.
            if ref in challenge.target_conclusions:
                applicable.append(challenge)
            continue
        successors = challenge_successors(
            challenge, snapshot.conclusions, revisions, applicable_effects
        )
        for target, successor in zip(challenge.target_conclusions, successors):
            if successor != ref:
                continue
            prior = content.get(
                (target.understanding_id, target.conclusion_id, target.revision)
            )
            if target == ref or (
                isinstance(prior, _m.SupportedConclusion)
                and isinstance(selected, _m.SupportedConclusion)
                and prior.statement == selected.statement
                and prior.assertion_nature == selected.assertion_nature
                and prior.scope == selected.scope
            ):
                applicable.append(challenge)
                break
    return tuple(applicable)


def unvisited_premises(
    dependents: tuple[_m.ConclusionRevisionRef, ...],
    visited: set[_m.ConclusionRevisionRef],
) -> tuple[_m.ConclusionRevisionRef, ...]:
    """Select new frontier members, independent of edge cause attribution."""
    return tuple(dict.fromkeys(ref for ref in dependents if ref not in visited))


def premise_closure(
    direct: set[_m.ConclusionRevisionRef],
    forced: set[_m.ConclusionRevisionRef],
) -> _Generator[
    _m.ConclusionRevisionRef
    | tuple[set[_m.ConclusionRevisionRef], set[_m.ConclusionRevisionRef]],
    tuple[_m.ConclusionRevisionRef, ...],
    None,
]:
    """Pure frontier protocol: yield exact read coordinates, consume supplied edges.

    The final yield is the complete indirect/forced set. The caller owns every
    index read; the core owns graph traversal and cause propagation.
    """
    forced = set(forced)
    visited = direct | forced
    pending = [
        (ref, False) for ref in sorted(direct - forced, key=lambda ref: ref.sort_key)
    ]
    pending.extend((ref, True) for ref in sorted(forced, key=lambda ref: ref.sort_key))
    indirect: set[_m.ConclusionRevisionRef] = set()
    processed: set[_m.ConclusionRevisionRef] = set()
    while pending:
        ref, propagated = pending.pop()
        if ref in processed:
            continue
        processed.add(ref)
        dependents = yield ref
        indirect.update(dependents)
        unseen = unvisited_premises(dependents, visited)
        if propagated:
            promoted = set(dependents) - forced
            forced.update(dependents)
            pending.extend(
                (item, True)
                for item in sorted(promoted & direct, key=lambda item: item.sort_key)
            )
        visited.update(unseen)
        pending.extend((item, propagated) for item in unseen)
    yield indirect, forced


def dependency_change_reasons(
    direct: set[_m.ConclusionRevisionRef],
    indirect: set[_m.ConclusionRevisionRef],
) -> dict[_m.ConclusionRevisionRef, set[_m.ChangeReason]]:
    """Assign each exact revision its own causes, including both when present."""
    reasons = {ref: {_m.ChangeReason.DIRECT} for ref in direct}
    for ref in indirect:
        reasons.setdefault(ref, set()).add(_m.ChangeReason.INDIRECT)
    return reasons


def combine_states(states: tuple[_m.SupportState, ...]) -> _m.SupportState:
    """Combine independent conclusion states without promoting uncertainty."""
    if not states:
        return _m.SupportState.CURRENT
    if _m.SupportState.UNVERIFIABLE in states:
        return _m.SupportState.UNVERIFIABLE
    if _m.SupportState.REASSESSMENT_REQUIRED in states:
        return _m.SupportState.REASSESSMENT_REQUIRED
    return _m.SupportState.CURRENT


def worse_state(left: _m.SupportState, right: _m.SupportState) -> _m.SupportState:
    """Return the less current of two observed states."""
    return combine_states((left, right))


def evaluation(
    state: _m.SupportState,
    observed_at: _datetime.datetime,
    reason: str = "",
    *,
    dependencies: tuple[_s.SupportDependency, ...] = (),
    findings: tuple[_s.DependencyFinding, ...] = (),
    limitations: tuple[str, ...] = (),
) -> _s.SupportEvaluation:
    return _s.SupportEvaluation(
        state=state,
        dependencies=dependencies,
        reason=reason,
        findings=findings,
        observed_at=observed_at,
        limitations=limitations,
    )


def _fingerprint(value: str | None) -> str | None:
    if not value:
        return None
    return value.split(":", 1)[-1]


def ranged_fingerprint(content: str, ranges: tuple[_m.SourceRange, ...]) -> str | None:
    """Fingerprint the exact declared ranges, or None when they cannot bind.

    A range that names lines beyond the present text cannot be evaluated as
    that range; FD-18 requires the caller to fall back to the whole file
    rather than a narrower claim.
    """
    lines = content.splitlines(keepends=True)
    if any(item.end_line > len(lines) for item in ranges):
        return None
    ordered = sorted(ranges, key=lambda item: (item.start_line, item.end_line))
    excerpt = "".join(
        "".join(lines[item.start_line - 1 : item.end_line]) for item in ordered
    )
    return _hashlib.sha256(excerpt.encode("utf-8")).hexdigest()


def source_state(
    *,
    record: _m.SourceObservation | None,
    observed_fingerprint: str | None,
    expected_fingerprint: str | None,
    observed_at: _datetime.datetime,
) -> _s.SupportEvaluation:
    """Compare one admitted source observation with present bytes."""
    if record is None:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "source observation no longer exists",
        )
    if observed_fingerprint is None:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "observed source is no longer present",
        )
    expected = _fingerprint(expected_fingerprint)
    if expected is None:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "source observation has no content identity",
        )
    if expected != observed_fingerprint:
        return evaluation(
            _m.SupportState.REASSESSMENT_REQUIRED,
            observed_at,
            "observed source bytes changed",
        )
    return evaluation(_m.SupportState.CURRENT, observed_at)


def discovery_state(
    *,
    record: _m.DiscoveryObservation | None,
    observed_fingerprint: str | None,
    observed_at: _datetime.datetime,
) -> _s.SupportEvaluation:
    """Compare one discovery-membership observation with present membership."""
    if record is None:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "discovery observation no longer exists",
        )
    if observed_fingerprint is None:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "discovery membership could not be observed",
        )
    if observed_fingerprint != record.membership_fingerprint:
        return evaluation(
            _m.SupportState.REASSESSMENT_REQUIRED,
            observed_at,
            "discovery membership changed",
        )
    return evaluation(_m.SupportState.CURRENT, observed_at)


def authority_state(
    *,
    recorded: _m.AuthorityBinding,
    declared: _m.AuthorityBinding | None,
    observed_fingerprint: str | None,
    observed_at: _datetime.datetime,
) -> _s.SupportEvaluation:
    """Compare the recorded authority declaration with present authority state."""
    if declared is None:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "declared authority no longer resolves",
        )
    if declared.status is not _m.AuthorityStatus.ACCEPTED:
        state = (
            _m.SupportState.REASSESSMENT_REQUIRED
            if declared.status is _m.AuthorityStatus.SUPERSEDED
            else _m.SupportState.UNVERIFIABLE
        )
        return evaluation(
            state, observed_at, "authority status is " + declared.status.value
        )
    if (
        declared.evidence_ref.evidence_id != recorded.evidence_ref.evidence_id
        or declared.evidence_ref.repository_id != recorded.evidence_ref.repository_id
        or declared.evidence_ref.locator != recorded.evidence_ref.locator
    ):
        return evaluation(
            _m.SupportState.REASSESSMENT_REQUIRED,
            observed_at,
            "declared authority identity changed",
        )
    if (
        declared.authority_kind is not recorded.authority_kind
        or declared.applicability != recorded.applicability
    ):
        return evaluation(
            _m.SupportState.REASSESSMENT_REQUIRED,
            observed_at,
            "declared authority kind or applicability changed",
        )
    if observed_fingerprint is None:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "authority evidence is no longer present",
        )
    expected = _fingerprint(recorded.evidence_ref.revision_or_fingerprint)
    if expected is None:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "authority content identity is not recorded",
        )
    if expected != observed_fingerprint:
        return evaluation(
            _m.SupportState.REASSESSMENT_REQUIRED,
            observed_at,
            "authority content changed",
        )
    return evaluation(_m.SupportState.CURRENT, observed_at)


def functional_route_state(
    *,
    recorded: _m.FunctionalRouteSupport,
    current: (
        _m.FunctionalPyramidParticipation
        | _m.FunctionalPyramidView
        | _m.FunctionalPyramidUnavailable
    ),
    current_route_identity: _m.FunctionalRouteIdentity | None,
    observed_at: _datetime.datetime,
) -> _s.SupportEvaluation:
    """Qualify one recorded Functional Pyramid route against current state."""
    if isinstance(current, _m.FunctionalPyramidUnavailable):
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "governing applicability could not be evaluated",
        )
    if isinstance(current, _m.FunctionalPyramidParticipation):
        return evaluation(
            _m.SupportState.REASSESSMENT_REQUIRED,
            observed_at,
            "repository is no longer ACTIVE in the recorded Functional Pyramid",
        )
    if current.pyramid_id != recorded.pyramid_id:
        return evaluation(
            _m.SupportState.REASSESSMENT_REQUIRED,
            observed_at,
            "repository is ACTIVE in a different Functional Pyramid",
        )
    if current.status is _m.FunctionalPyramidRouteStatus.UNRESOLVED:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "current functional route is unresolved",
        )
    if current_route_identity is None:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "current governing applicability is unavailable",
        )
    if current_route_identity != recorded.route_identity:
        return evaluation(
            _m.SupportState.REASSESSMENT_REQUIRED,
            observed_at,
            "governing applicability changed",
        )
    return evaluation(_m.SupportState.CURRENT, observed_at)


def _replacement_edges(
    ref: _m.ConclusionRevisionRef,
    accepted: tuple[_m.AcceptedUnderstandingEffect, ...],
    proposed: tuple[_m.AcceptedRevisionEffect, ...] = (),
) -> tuple[_m.AcceptedRevisionEffect, ...]:
    effects = (
        tuple(
            effect for transition in accepted for effect in transition.revision_effects
        )
        + proposed
    )
    return tuple(
        effect
        for effect in effects
        if effect.replaced_ref is not None
        and effect.replaced_ref.understanding_id == ref.understanding_id
        and effect.replaced_ref.conclusion_id == ref.conclusion_id
        and effect.replaced_ref.revision.value >= ref.revision.value
    )


def retained_successor(
    ref: _m.ConclusionRevisionRef,
    membership: tuple[_m.ConclusionRevisionRef, ...],
    accepted: tuple[_m.AcceptedUnderstandingEffect, ...],
    *,
    proposed: tuple[_m.AcceptedRevisionEffect, ...] = (),
) -> _m.ConclusionRevisionRef | None:
    """Follow only retained lineage and unambiguous accepted replacement edges."""
    visited: set[_m.ConclusionId] = set()
    selected = ref
    while selected.conclusion_id not in visited:
        visited.add(selected.conclusion_id)
        current = tuple(
            item
            for item in membership
            if item.understanding_id == selected.understanding_id
            and item.conclusion_id == selected.conclusion_id
            and item.revision.value >= selected.revision.value
        )
        replacements = {
            effect.ref for effect in _replacement_edges(selected, accepted, proposed)
        }
        if current:
            return current[0] if len(current) == 1 and not replacements else None
        if len(replacements) != 1:
            return None
        selected = next(iter(replacements))
    return None


def replacement_receipts_to_retain(
    retained: tuple[_m.RecordReceipt | _m.FunctionalPyramidReceipt, ...],
    eligible: tuple[_m.RecordReceipt | _m.FunctionalPyramidReceipt, ...],
    *,
    completed_refs: tuple[_m.ConclusionRevisionRef, ...] = (),
    challenge_refs: tuple[_m.ConclusionRevisionRef, ...] = (),
) -> frozenset[_m.RecordingKey]:
    """Keep exact replacement edges needed by obligations outside the reap set.

    FD-43: eligibility of an individual receipt is insufficient when another
    retained receipt still needs its lineage. Close transitively over the
    original obligations and replacement successors, including mixed expiry.
    """
    eligible_keys = {
        receipt.key for receipt in eligible if isinstance(receipt, _m.RecordReceipt)
    }
    eligible_participation = {
        receipt.request_id
        for receipt in eligible
        if isinstance(receipt, _m.FunctionalPyramidReceipt)
    }
    transitions = tuple(
        receipt
        for receipt in retained
        if isinstance(receipt, _m.RecordReceipt)
        and isinstance(receipt.accepted_effect, _m.AcceptedUnderstandingEffect)
    )
    frontier: set[_m.ConclusionRevisionRef] = set(completed_refs) | set(challenge_refs)
    for receipt in retained:
        if isinstance(receipt, _m.RecordReceipt):
            if receipt.key not in eligible_keys:
                frontier.update(receipt.obligation_refs)
                opening = receipt.accepted_effect
                if isinstance(opening, _m.AcceptedChallengeOpeningEffect):
                    frontier.update(opening.target_conclusions)
        elif receipt.request_id not in eligible_participation:
            frontier.update(receipt.dependency_refs)
    visited: set[_m.ConclusionRevisionRef] = set()
    protected: set[_m.RecordingKey] = set()
    while frontier:
        ref = frontier.pop()
        if ref in visited:
            continue
        visited.add(ref)
        for receipt in transitions:
            effect = receipt.accepted_effect
            assert isinstance(effect, _m.AcceptedUnderstandingEffect)
            edges = _replacement_edges(ref, (effect,))
            if not edges:
                continue
            if receipt.key in eligible_keys and receipt.key not in protected:
                protected.add(receipt.key)
                frontier.update(receipt.obligation_refs)
            frontier.update(edge.ref for edge in edges)
    return frozenset(protected)


def replaced_refs(
    receipt: _m.RecordReceipt | _m.FunctionalPyramidReceipt,
) -> frozenset[_m.ConclusionRevisionRef]:
    if isinstance(receipt, _m.RecordReceipt) and isinstance(
        receipt.accepted_effect, _m.AcceptedUnderstandingEffect
    ):
        return frozenset(
            item.replaced_ref
            for item in receipt.accepted_effect.revision_effects
            if item.replaced_ref is not None
        )
    return frozenset()


def effect_disposed(
    item: _m.ChangedConclusion | _m.EffectDisposition,
    replaced: frozenset[_m.ConclusionRevisionRef],
) -> bool:
    """A single blocking fact suffices to retain the entire selection."""
    return (
        isinstance(item, _m.EffectDisposition)
        and item.state is not _m.EffectDispositionState.UNAVAILABLE
        and not (
            item.ref in replaced and item.state is _m.EffectDispositionState.CURRENT
        )
    )


def effects_disposed(
    refs: tuple[_m.ConclusionRevisionRef, ...],
    dispositions: tuple[_m.ChangedConclusion | _m.EffectDisposition, ...],
    replaced: frozenset[_m.ConclusionRevisionRef] = frozenset(),
) -> bool:
    """FD-43: exact pinned membership must have verified terminal disposition."""
    if len(dispositions) != len(set(refs)):
        return False
    if {item.ref for item in dispositions} != set(refs):
        return False
    return all(effect_disposed(item, replaced) for item in dispositions)


def _challenge_disposed(
    opening: _m.AcceptedChallengeOpeningEffect,
    challenge: _m.Challenge | None,
) -> bool:
    """A later verified resolution must belong to the accepted exact dispute."""
    if challenge is None:
        return False
    facts = challenge.facts
    return (
        facts.challenge_id == opening.challenge_id
        and facts.understanding_id == opening.understanding_id
        and facts.target_version == opening.target_version
        and challenge.target_conclusions == opening.target_conclusions
        and facts.challenge_revision.value > opening.challenge_revision.value
        and facts.state is _m.ChallengeState.RESOLVED
    )


def receipt_reap_candidate(
    receipt: _m.RecordReceipt | _m.FunctionalPyramidReceipt,
    *,
    now: _datetime.datetime,
    replay_expires_at: _datetime.datetime | None,
    challenge: _m.Challenge | None = None,
    pending_ownership_verified: bool = False,
    pending_request: _m.FunctionalPyramidReceiptSelector | None = None,
) -> bool:
    """Reject unconditional holds before acquiring dispositions (FD-43)."""
    if (
        now.utcoffset() is None
        or replay_expires_at is None
        or replay_expires_at.utcoffset() is None
        or replay_expires_at < receipt.committed_at
        or replay_expires_at >= now
    ):
        return False
    if isinstance(receipt, _m.FunctionalPyramidReceipt):
        if (
            not pending_ownership_verified
            or pending_request
            == _m.FunctionalPyramidReceiptSelector(receipt.request_id)
            or isinstance(
                receipt.dependency_effects, _m.HistoricalAcceptanceDetailUnavailable
            )
        ):
            return False
        return True
    if replay_expires_at != receipt.replay_expires_at:
        return False
    effect = receipt.accepted_effect
    if isinstance(effect, _m.HistoricalAcceptanceDetailUnavailable):
        return False
    if isinstance(effect, _m.AcceptedChallengeOpeningEffect):
        if not _challenge_disposed(effect, challenge):
            return False
    return True


def receipt_reap_eligible(
    receipt: _m.RecordReceipt | _m.FunctionalPyramidReceipt,
    *,
    now: _datetime.datetime,
    replay_expires_at: _datetime.datetime | None,
    dispositions: tuple[_m.ChangedConclusion | _m.EffectDisposition, ...],
    challenge: _m.Challenge | None = None,
    pending_ownership_verified: bool = False,
    pending_request: _m.FunctionalPyramidReceiptSelector | None = None,
) -> bool:
    """FD-43: require both verified ownership and complete terminal facts."""
    if not receipt_reap_candidate(
        receipt,
        now=now,
        replay_expires_at=replay_expires_at,
        challenge=challenge,
        pending_ownership_verified=pending_ownership_verified,
        pending_request=pending_request,
    ):
        return False
    if isinstance(receipt, _m.FunctionalPyramidReceipt):
        return effects_disposed(receipt.dependency_refs, dispositions)
    return effects_disposed(
        receipt.obligation_refs, dispositions, replaced_refs(receipt)
    )


def premise_membership_state(
    *,
    exists: bool,
    in_current_membership: bool,
    withdrawn: bool,
    observed_at: _datetime.datetime,
) -> _s.SupportEvaluation:
    """Check the premise's existence, withdrawal, and current membership."""
    if not exists:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "premise revision no longer exists",
        )
    if withdrawn:
        return evaluation(
            _m.SupportState.UNVERIFIABLE,
            observed_at,
            "premise revision was withdrawn",
        )
    if not in_current_membership:
        return evaluation(
            _m.SupportState.REASSESSMENT_REQUIRED,
            observed_at,
            "premise revision was superseded",
        )
    return evaluation(_m.SupportState.CURRENT, observed_at)


def discovery_membership_fingerprint(
    pairs: tuple[tuple[str, str], ...],
) -> str:
    """Hash one observed inventory membership deterministically."""
    payload = [list(item) for item in pairs]
    return payload_digest(payload).value
