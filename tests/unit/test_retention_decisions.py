"""Pure FD-43 retention decisions over canonical accepted facts."""

import datetime
from dataclasses import replace

from span.core import model as m, support_rules
from span.core.recording import (
    RecordingValidationError,
    acceptance_envelope,
    accepted_detail_unavailable,
)
from span.core.schema import canonical_result_payload, encode_result_payload
from span.service.bounds import encoded_size, require_acceptance_capacity

import pytest

NOW = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
EXPIRED = NOW - datetime.timedelta(seconds=1)
COMMITTED = NOW - datetime.timedelta(hours=1)
REF = m.ConclusionRevisionRef(
    m.UnderstandingId("u"), m.ConclusionId("c"), m.ConclusionRevisionNumber(1)
)
OTHER = replace(REF, conclusion_id=m.ConclusionId("other"))
REASONS = (m.ChangeReason.DIRECT,)
SURFACE = m.SurfaceKey("repo", m.SurfaceKind.FILE, "src/a.py")


def _participation(*refs):
    return m.FunctionalPyramidReceipt(
        request_id=m.RequestId("pending"),
        content_digest=m.ContentDigest("digest"),
        committed_at=COMMITTED,
        action=m.FunctionalPyramidAction.EXCLUDE,
        pyramid_id=None,
        version=None,
        members=(),
        participation_effects=(),
        dependency_effects=m.AcceptedDependencyEffects(
            tuple(m.AcceptedDependencyEffect(SURFACE, ref, REASONS) for ref in refs)
        ),
    )


def _ordinary(effect):
    return m.RecordReceipt(
        key=m.RecordingKey("repo", m.RequestId("ordinary")),
        original_addressing_repository_id="repo",
        content_digest=m.ContentDigest("digest"),
        committed_at=COMMITTED,
        context=m.InvestigationContextRef("repo", m.InvestigationContextId("ctx")),
        accepted_effect=effect,
        replay_expires_at=EXPIRED,
    )


def _disposition(ref=REF, state=m.EffectDispositionState.SUPERSEDED):
    return m.EffectDisposition(
        ref,
        REASONS,
        state,
        "verified disposition",
        recovery=(
            "retrieve exact detail"
            if state is m.EffectDispositionState.UNAVAILABLE
            else None
        ),
        support=(
            m.SupportQualification(m.SupportState.CURRENT, NOW, "current", (), ())
            if state is m.EffectDispositionState.CURRENT
            else None
        ),
    )


def _eligible(receipt, dispositions=(), **kwargs):
    return support_rules.receipt_reap_eligible(
        receipt,
        now=NOW,
        replay_expires_at=EXPIRED,
        dispositions=dispositions,
        **kwargs,
    )


def test_pending_handoff_protects_expired_receipt_even_without_effects():
    receipt = _participation()
    pending = m.FunctionalPyramidReceiptSelector(receipt.request_id)
    assert not _eligible(receipt)
    assert not _eligible(
        receipt, pending_ownership_verified=True, pending_request=pending
    )
    assert not _eligible(
        receipt, pending_ownership_verified=False, pending_request=None
    )
    assert _eligible(receipt, pending_ownership_verified=True)
    assert _eligible(
        receipt,
        pending_ownership_verified=True,
        pending_request=m.FunctionalPyramidReceiptSelector(m.RequestId("new")),
    )


def test_pending_receipt_is_held_before_any_effect_and_candidate_is_not_approval():
    receipt = _participation(REF)
    facts = dict(now=NOW, replay_expires_at=EXPIRED)
    assert not support_rules.receipt_reap_candidate(receipt, **facts)
    assert not support_rules.receipt_reap_candidate(
        receipt,
        **facts,
        pending_ownership_verified=True,
        pending_request=m.FunctionalPyramidReceiptSelector(receipt.request_id),
    )
    assert support_rules.receipt_reap_candidate(
        receipt, **facts, pending_ownership_verified=True
    )
    assert not _eligible(receipt, pending_ownership_verified=True)


def test_effects_require_exact_complete_terminal_dispositions():
    receipt = _participation(REF, OTHER)
    terminal = (
        _disposition(REF, m.EffectDispositionState.CURRENT),
        _disposition(OTHER, m.EffectDispositionState.WITHDRAWN),
    )
    assert _eligible(receipt, terminal, pending_ownership_verified=True)
    for incomplete in (
        (),
        terminal[:1],
        (terminal[0], terminal[0]),
        (terminal[0], _disposition(OTHER, m.EffectDispositionState.UNAVAILABLE)),
        (
            terminal[0],
            m.ChangedConclusion(
                OTHER,
                m.UnderstandingVersionNumber(1),
                REASONS,
                m.SupportUnavailable("unavailable"),
            ),
        ),
    ):
        assert not _eligible(receipt, incomplete, pending_ownership_verified=True)


def test_ordinary_receipt_replay_deadline_and_unknown_history():
    receipt = _ordinary(m.AcceptedVerificationEffect(m.VerificationRunId("run")))
    assert _eligible(receipt)
    assert not support_rules.receipt_reap_eligible(
        receipt, now=EXPIRED, replay_expires_at=EXPIRED, dispositions=()
    )
    assert not support_rules.receipt_reap_eligible(
        receipt, now=NOW, replay_expires_at=None, dispositions=()
    )
    assert not _eligible(
        replace(
            receipt,
            accepted_effect=m.HistoricalAcceptanceDetailUnavailable(
                (), (), (), (), "unknown", "recover historical detail"
            ),
        )
    )


def test_replacement_requires_disposition_of_predecessor():
    receipt = _ordinary(
        m.AcceptedUnderstandingEffect(
            REF.understanding_id,
            m.UnderstandingVersionNumber(2),
            (
                m.AcceptedRevisionEffect(
                    m.RevisionEffectAction.REPLACE,
                    OTHER,
                    True,
                    m.CurationState.CAPTURED,
                    REF,
                ),
            ),
            (),
            m.AcceptedDependencyEffects(()),
        )
    )
    assert not _eligible(receipt)
    assert not _eligible(
        receipt, (_disposition(REF, m.EffectDispositionState.CURRENT),)
    )
    assert not _eligible(receipt, (_disposition(OTHER),))
    assert _eligible(receipt, (_disposition(REF),))
    effect = receipt.accepted_effect
    multiple = replace(
        receipt,
        accepted_effect=replace(
            effect,
            dependency_effects=m.AcceptedDependencyEffects(
                (m.AcceptedDependencyEffect(SURFACE, OTHER, REASONS),)
            ),
        ),
    )
    terminal = _disposition(OTHER, m.EffectDispositionState.CURRENT)
    assert _eligible(multiple, (terminal, _disposition(REF)))
    assert not _eligible(multiple, (terminal,))
    assert not _eligible(
        multiple, (terminal, _disposition(REF, m.EffectDispositionState.CURRENT))
    )


def test_reaping_preserves_transitive_replacement_lineage_for_retained_receipts():
    third = replace(REF, conclusion_id=m.ConclusionId("third"))

    def replacement(request, predecessor, successor):
        return replace(
            _ordinary(
                m.AcceptedUnderstandingEffect(
                    REF.understanding_id,
                    m.UnderstandingVersionNumber(2),
                    (
                        m.AcceptedRevisionEffect(
                            m.RevisionEffectAction.REPLACE,
                            successor,
                            True,
                            m.CurationState.CAPTURED,
                            predecessor,
                        ),
                    ),
                    (),
                    m.AcceptedDependencyEffects(()),
                )
            ),
            key=m.RecordingKey("repo", m.RequestId(request)),
        )

    first = replacement("first", REF, OTHER)
    second = replacement("second", OTHER, third)
    assert support_rules.replacement_receipts_to_retain(
        (first, second), (first, second), completed_refs=(REF,)
    ) == frozenset({first.key, second.key})
    opening = replace(
        _ordinary(
            m.AcceptedChallengeOpeningEffect(
                m.ChallengeId("dispute"),
                m.ChallengeRevision(1),
                REF.understanding_id,
                m.UnderstandingVersionNumber(1),
                (REF,),
            )
        ),
        key=m.RecordingKey("repo", m.RequestId("opening")),
    )
    assert support_rules.replacement_receipts_to_retain(
        (first, second, opening), (first, second)
    ) == frozenset({first.key, second.key})
    assert support_rules.replacement_receipts_to_retain(
        (first, second), (first, second), challenge_refs=(REF,)
    ) == frozenset({first.key, second.key})
    pending = _participation(REF)
    retained = (first, second, pending)
    eligible = (first, second)
    assert support_rules.replacement_receipts_to_retain(
        retained, eligible
    ) == frozenset({first.key, second.key})
    assert support_rules.replacement_receipts_to_retain(retained, retained) == (
        frozenset()
    )
    assert (
        support_rules.replacement_receipts_to_retain(retained, (first, pending))
        == frozenset()
    )
    assert support_rules.replacement_receipts_to_retain(
        retained, (second, pending)
    ) == frozenset({second.key})


def test_challenge_requires_verified_resolution_of_exact_opening():
    opening = m.AcceptedChallengeOpeningEffect(
        m.ChallengeId("challenge"),
        m.ChallengeRevision(1),
        REF.understanding_id,
        m.UnderstandingVersionNumber(1),
        (REF,),
    )
    receipt = _ordinary(opening)
    facts = m.ChallengeFacts(
        opening.challenge_id,
        opening.understanding_id,
        opening.target_version,
        "dispute",
        "operator",
        opening.challenge_revision,
        m.ChallengeState.OPEN,
        COMMITTED,
    )
    challenge = m.Challenge(facts, (REF,), ())
    resolved = replace(
        challenge,
        facts=replace(
            facts,
            state=m.ChallengeState.RESOLVED,
            challenge_revision=m.ChallengeRevision(2),
        ),
        resolution=m.ChallengeResolution(
            m.ChallengeResolutionFacts(
                "verified", REF.understanding_id, m.UnderstandingVersionNumber(2)
            ),
            conclusions=(OTHER,),
        ),
    )
    assert not _eligible(receipt)
    assert not _eligible(receipt, challenge=challenge)
    assert not _eligible(
        receipt, challenge=replace(resolved, target_conclusions=(OTHER,))
    )
    assert _eligible(receipt, challenge=resolved)


def test_minimum_acceptance_envelope_is_identity_only_for_both_namespaces():
    ordinary = _ordinary(m.AcceptedVerificationEffect(m.VerificationRunId("run")))
    installation = _participation(REF, OTHER)
    for receipt in (ordinary, installation):
        result = accepted_detail_unavailable(receipt)
        payload = canonical_result_payload(result)
        assert set(payload) == {
            "$type",
            "receipt_selector",
            "committed_at",
            "reason",
            "recovery",
        }
        assert result.committed_at == COMMITTED
        assert result.reason == "accepted detail cannot currently be delivered"
        assert "run" not in str(payload)
        assert "dependent_effects" not in str(payload)


def test_historical_detail_handoff_does_not_copy_retained_coordinates():
    receipt = _participation(REF)
    historical = replace(
        receipt,
        dependency_effects=m.HistoricalAcceptanceDetailUnavailable(
            (), (), (), (REF,), "old historical detail", "private historical reason"
        ),
    )
    result = accepted_detail_unavailable(historical)
    assert result.reason == "exact historical acceptance detail was not retained"
    assert "private historical reason" not in str(result)
    assert result.receipt_selector == m.FunctionalPyramidReceiptSelector(
        historical.request_id
    )


def test_minimum_envelope_does_not_grow_with_effect_collection():
    empty = _participation()
    refs = tuple(
        replace(REF, conclusion_id=m.ConclusionId(f"effect-{index}"))
        for index in range(100)
    )
    populated = _participation(*refs)
    assert encode_result_payload(
        canonical_result_payload(accepted_detail_unavailable(empty))
    ) == encode_result_payload(
        canonical_result_payload(accepted_detail_unavailable(populated))
    )


def test_capacity_uses_largest_exact_wire_representation():
    offset = datetime.timedelta(days=1) - datetime.timedelta(microseconds=1)
    largest_timestamp = datetime.datetime.max.replace(tzinfo=datetime.timezone(offset))
    for selector in (
        m.ReceiptRetrievalSelector("repo", "request"),
        m.FunctionalPyramidReceiptSelector(m.RequestId("request")),
    ):
        size = max(
            encoded_size(
                acceptance_envelope(selector, largest_timestamp, historical=historical)
            )
            for historical in (False, True)
        )
        require_acceptance_capacity(selector, size)
        with pytest.raises(RecordingValidationError, match="minimum accepted receipt"):
            require_acceptance_capacity(selector, size - 1)
