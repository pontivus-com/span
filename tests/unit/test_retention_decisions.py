"""Pure FD-43 retention decisions over canonical accepted facts."""

import datetime
from dataclasses import replace

from span.core import model as m, support_rules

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
