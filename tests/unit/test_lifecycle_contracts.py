"""Canonical lifecycle contracts: model, identity, transitions, receipts.

These tests exercise the pure core only. They do not claim a live host
delivery, database transition, or product acceptance.
"""

from __future__ import annotations

import datetime
import dataclasses
import json
import unittest

from jsonschema import Draft202012Validator

from span.core import model as m
from span.core.identity import payload_digest, record_content_digest, recording_key
from span.core.schema import (
    canonical_result_payload,
    encode_result_payload,
    schema_for_result,
    to_wire_root,
)
from span.core.support_rules import (
    RetainedChallengeHistoryUnavailable,
    combine_states,
    unsettled_challenges,
)
from span.core.recording import (
    RecordingConflict,
    RecordingValidationError,
    accepted_challenge_opening,
    apply_challenge_dispositions,
    apply_update,
    build_receipt,
    create_challenge,
    create_understanding,
    receipt_decision,
)

NOW = datetime.datetime(2026, 10, 31, 12, 0, tzinfo=datetime.timezone.utc)
LATER = datetime.datetime(2026, 10, 31, 13, 0, tzinfo=datetime.timezone.utc)


def _evidence(locator: str = "src/a.py") -> m.EvidenceRef:
    return m.EvidenceRef(
        evidence_id=m.EvidenceId(f"ev:{locator}"),
        repository_id="repo-1",
        source_kind=m.EvidenceSourceKind.SOURCE_CODE,
        locator=locator,
        revision_or_fingerprint="sha256:abc",
        section_or_span="L1-L9",
    )


def _basis(summary: str = "read the source") -> m.SemanticBasis:
    return m.SemanticBasis(
        derivation=m.DerivationKind.EXPLICIT_EVIDENCE,
        summary=summary,
        input_refs=(_evidence(),),
    )


def _support(locator: str = "src/a.py") -> tuple[m.SupportDependency, ...]:
    return (m.SourceSupport(observation_id=m.SourceObservationId(f"obs:{locator}")),)


def _scope(*paths: str) -> m.EvidenceScope:
    return m.EvidenceScope(paths=tuple(paths) or ("src/a.py",))


def _content(statement: str = "A does X", *paths: str) -> dict[str, object]:
    return {
        "statement": statement,
        "assertion_nature": m.AssertionNature.DESCRIPTIVE,
        "scope": _scope(*paths),
        "support": _support(),
        "basis": _basis(),
    }


def _proposed(
    conclusion_id: str = "c-1",
    statement: str = "A does X",
    *paths: str,
) -> m.ProposedConclusion:
    return m.ProposedConclusion(
        conclusion_id=m.ConclusionId(conclusion_id),
        **_content(statement, *paths),
    )


def _confirm(
    conclusion_id: str = "c-1",
    statement: str = "A does X",
    *paths: str,
) -> m.ConfirmConclusion:
    return m.ConfirmConclusion(
        conclusion_id=m.ConclusionId(conclusion_id),
        **_content(statement, *paths),
    )


def _correct(
    conclusion_id: str = "c-3",
    statement: str = "A actually does Z",
    *paths: str,
) -> m.CorrectConclusion:
    return m.CorrectConclusion(
        conclusion_id=m.ConclusionId(conclusion_id),
        **_content(statement, *paths),
    )


def _replace(
    old: m.ConclusionRevisionRef,
    new_conclusion_id: str = "c-5",
    statement: str = "A is replaced",
    *paths: str,
) -> m.ReplaceConclusion:
    return m.ReplaceConclusion(
        old=old,
        new_conclusion_id=m.ConclusionId(new_conclusion_id),
        replacement_basis=_basis("replacement"),
        **_content(statement, *paths),
    )


def _identity(submission: str = "sub-1") -> m.RecordingIdentity:
    return m.RecordingIdentity(
        repository_id="repo-1",
        context_id=m.InvestigationContextId("ctx-1"),
        request_id=m.RequestId(submission),
    )


def _context(
    origin: m.ContextOrigin = m.ContextOrigin.QUESTION,
    *,
    question: str | None = "What does A do?",
    scope: m.EvidenceScope | None = None,
    state: m.ContextState = m.ContextState.LIVE,
) -> m.InvestigationContext:
    return m.InvestigationContext(
        context_id=m.InvestigationContextId("ctx-1"),
        repository_id="repo-1",
        request_id=m.RequestId("req-1"),
        binding_digest=m.ContentDigest("sha256:request"),
        origin=origin,
        state=state,
        scope=scope or _scope(),
        created_at=NOW,
        question=question,
    )


def _create_command(
    *,
    target: m.UnderstandingTarget | None = None,
    conclusion_id: str = "c-1",
    statement: str = "A does X",
    paths: tuple[str, ...] = (),
) -> m.CreateUnderstandingCommand:
    return m.CreateUnderstandingCommand(
        identity=_identity(),
        surface=m.SurfaceKey(
            repository_id="repo-1",
            kind=m.SurfaceKind.FILE,
            locator=paths[0] if paths else "src/a.py",
        ),
        target=target or m.ContextBoundTarget(),
        conclusions=(_proposed(conclusion_id, statement, *paths),),
    )


def _created() -> tuple[
    m.Understanding,
    m.UnderstandingVersion,
    tuple[m.ConclusionRevision, ...],
]:
    transition = create_understanding(
        m.UnderstandingId("u-1"),
        _create_command(),
        _context(),
        NOW,
    )
    return transition.understanding, transition.new_version, transition.new_conclusions


def _update_command(
    *,
    expected: int = 1,
    add: tuple[m.ProposedConclusion, ...] = (),
    confirm: tuple[m.ConfirmConclusion, ...] = (),
    correct: tuple[m.CorrectConclusion, ...] = (),
    replace: tuple[m.ReplaceConclusion, ...] = (),
    withdraw: tuple[m.WithdrawConclusion, ...] = (),
    gaps: tuple[m.GapDraft, ...] | None = None,
    dispositions: tuple[m.ChallengeDisposition, ...] = (),
    submission: str = "sub-2",
) -> m.UpdateUnderstandingCommand:
    return m.UpdateUnderstandingCommand(
        identity=_identity(submission),
        understanding_id=m.UnderstandingId("u-1"),
        expected_version=m.UnderstandingVersionNumber(expected),
        add=add,
        confirm=confirm,
        correct=correct,
        replace=replace,
        withdraw=withdraw,
        gaps=gaps,
        challenge_dispositions=dispositions,
    )


class SurfaceReferenceContractTest(unittest.TestCase):
    def test_surface_reference_rejects_nested_repository_even_null(self) -> None:
        from span.core.schema import from_wire

        for repository_id in ("repo-1", None):
            with self.assertRaisesRegex(ValueError, "unknown field"):
                from_wire(
                    m.AskRequest,
                    {
                        "repository_id": "repo-1",
                        "surface": {
                            "kind": "FILE",
                            "locator": "src/a.py",
                            "repository_id": repository_id,
                        },
                    },
                )


class CanonicalRoundTripTest(unittest.TestCase):
    def test_create_command_round_trips(self):
        command = _create_command()
        self.assertEqual(
            m.from_canonical(m.CreateUnderstandingCommand, m.to_canonical(command)),
            command,
        )

    def test_update_command_round_trips_all_actions(self):
        command = _update_command(
            expected=1,
            add=(_proposed("c-2", "A also does Y"),),
            confirm=(_confirm("c-1"),),
            correct=(_correct("c-3"),),
            replace=(
                _replace(
                    m.ConclusionRevisionRef(
                        understanding_id=m.UnderstandingId("u-1"),
                        conclusion_id=m.ConclusionId("c-4"),
                        revision=m.ConclusionRevisionNumber(1),
                    ),
                    "c-5",
                ),
            ),
            withdraw=(
                m.WithdrawConclusion(
                    conclusion_id=m.ConclusionId("c-6"),
                    basis=_basis("no longer true"),
                ),
            ),
        )
        self.assertEqual(
            m.from_canonical(m.UpdateUnderstandingCommand, m.to_canonical(command)),
            command,
        )

    def test_unknown_tag_rejects(self):
        with self.assertRaises(m.CanonicalDecodeError):
            m.from_canonical(m.CreateUnderstandingCommand, {"$type": "Unknown"})

    def test_missing_branch_field_rejects(self):
        encoded = m.to_canonical(_create_command())
        del encoded["conclusions"]
        with self.assertRaises(m.CanonicalDecodeError):
            m.from_canonical(m.CreateUnderstandingCommand, encoded)


class RecordedAuditProjectionTest(unittest.TestCase):
    def test_support_basis_projection_preserves_exact_supplied_facts(self) -> None:
        source = m.SourceObservation(
            observation_id=m.SourceObservationId("obs-source"),
            repository_id="repo-1",
            evidence=_evidence(),
            content_digest=m.ContentDigest("sha256:private-source"),
            captured_at=NOW,
            total_lines=9,
            delivered_ranges=(m.SourceRange(2, 4),),
        )
        discovery = m.DiscoveryObservation(
            observation_id=m.DiscoveryObservationId("obs-discovery"),
            repository_id="repo-1",
            scope=_scope(),
            membership_fingerprint="sha256:private-discovery",
            captured_at=LATER,
        )
        authority = m.AuthorityBinding(
            evidence_ref=_evidence("docs/adr.md"),
            authority_kind=m.AuthorityKind.REPOSITORY_RULE,
            status=m.AuthorityStatus.SUPERSEDED,
            applicability=m.AuthorityApplicability(description="Recorded scope"),
            declared_precedence=None,
        )
        understanding, version, revisions = _created()
        premise = version.conclusions[0]
        route = m.FunctionalRouteSupport(
            repository_id="repo-1",
            pyramid_id=m.FunctionalPyramidId("fp-audit"),
            semantic_scope=_scope(),
            route_identity=m.FunctionalRouteIdentity("private-route"),
        )
        source_dependency = m.SourceSupport(source.observation_id)
        discovery_dependency = m.DiscoverySupport(discovery.observation_id)
        self.assertEqual(
            m.project_support_basis(source_dependency, source),
            m.SourceSupportBasis(
                source.evidence,
                source.observation_id,
                source.delivered_ranges,
                NOW,
                False,
            ),
        )
        self.assertEqual(
            m.project_support_basis(discovery_dependency, discovery),
            m.DiscoverySupportBasis("repo-1", discovery.scope, LATER),
        )
        self.assertEqual(
            m.project_support_basis(m.AuthoritySupportDependency(authority)),
            m.AuthoritySupportBasis(
                authority.evidence_ref,
                authority.authority_kind,
                authority.status,
                authority.applicability,
                authority.declared_precedence,
            ),
        )
        self.assertEqual(
            m.project_support_basis(m.PremiseSupport(premise)),
            m.PremiseSupportBasis(premise),
        )
        self.assertEqual(
            m.project_support_basis(route),
            m.GovernanceSupportBasis("repo-1", route.pyramid_id, route.semantic_scope),
        )
        for dependency in (source_dependency, discovery_dependency):
            missing = m.project_support_basis(dependency)
            assert isinstance(missing, m.UnavailableSupportBasis)
            self.assertEqual(missing.reference, dependency.observation_id)
        with self.assertRaisesRegex(ValueError, "exact recorded observation"):
            m.project_support_basis(source_dependency, discovery)
        with self.assertRaisesRegex(ValueError, "exact recorded observation"):
            m.project_support_basis(
                discovery_dependency,
                dataclasses.replace(
                    discovery, observation_id=m.DiscoveryObservationId("other")
                ),
            )

        missing_source = m.SourceSupport(m.SourceObservationId("missing"))
        dependencies = (
            source_dependency,
            discovery_dependency,
            m.AuthoritySupportDependency(authority),
            m.PremiseSupport(premise),
            route,
            missing_source,
        )
        bases = tuple(
            m.project_support_basis(dependency, observation)
            for dependency, observation in zip(
                dependencies, (source, discovery, None, None, None, None), strict=True
            )
        )
        states = (
            m.SupportState.CURRENT,
            m.SupportState.REASSESSMENT_REQUIRED,
            m.SupportState.REASSESSMENT_REQUIRED,
            m.SupportState.CURRENT,
            m.SupportState.REASSESSMENT_REQUIRED,
            m.SupportState.UNVERIFIABLE,
        )
        evaluation = m.SupportEvaluation(
            state=combine_states(states),
            dependencies=dependencies,
            findings=tuple(
                m.DependencyFinding(dependency, state, state.value)
                for dependency, state in zip(dependencies, states, strict=True)
            ),
            observed_at=LATER,
        )
        non_current = tuple(
            basis
            for basis, state in zip(bases, states, strict=True)
            if state is not m.SupportState.CURRENT
        )
        qualification = m.compact_support(evaluation, non_current)
        self.assertEqual(qualification.state, m.SupportState.UNVERIFIABLE)
        self.assertEqual(
            tuple(finding.basis for finding in qualification.findings), non_current
        )
        self.assertEqual(
            tuple(finding.state for finding in qualification.findings),
            tuple(state for state in states if state is not m.SupportState.CURRENT),
        )
        revision = revisions[0]
        assert isinstance(revision.content, m.SupportedConclusion)
        revision = dataclasses.replace(
            revision,
            content=dataclasses.replace(revision.content, support=dependencies),
        )
        audit = m.audit_conclusion(
            revision,
            bases,
            maturity=m.CurationState.CURATED,
            qualification=qualification,
        )
        assert isinstance(audit.content, m.SupportedAuditContent)
        self.assertEqual(audit.ref, premise)
        self.assertEqual(audit.basis, bases)
        self.assertEqual(audit.content.statement, revision.content.statement)
        self.assertEqual(
            audit.content.evidence, (source.evidence, authority.evidence_ref)
        )
        self.assertEqual(audit.content.maturity, m.CurationState.CURATED)
        self.assertEqual(audit.content.qualification, qualification)
        self.assertEqual(audit.derivation, revision.basis.derivation)
        self.assertEqual(audit.summary, revision.basis.summary)
        self.assertEqual(audit.input_refs, revision.basis.input_refs)
        snapshot = m.RetrievedUnderstanding(
            repository_id=understanding.repository_id,
            surface=understanding.surface,
            understanding_id=version.understanding_id,
            version=version.version,
            question=version.question,
            scope=version.scope,
            created_at=version.created_at,
            provenance=version.provenance,
            previous_version=version.previous_version,
            surface_boundary_version=version.surface_boundary_version,
            gaps=version.gaps,
            conclusions=(audit,),
        )
        payload = canonical_result_payload(snapshot, m.AskResult)
        with self.assertRaises(TypeError):
            canonical_result_payload(snapshot, m.RecordResult)
        canonical = m.to_canonical(snapshot)
        assert isinstance(canonical, dict)
        canonical["private_state"] = "private"
        with self.assertRaises(TypeError):
            to_wire_root(m.RetrievedUnderstanding, canonical)
        encoded = encode_result_payload(payload)
        self.assertEqual(json.loads(encoded), payload)
        Draft202012Validator(schema_for_result(m.AskResult)).validate(payload)
        for sentinel in ("private-source", "private-discovery", "private-route"):
            self.assertNotIn(sentinel, encoded)

    def test_withdrawn_audit_preserves_basis_without_live_qualification(self) -> None:
        _, _, revisions = _created()
        revision = revisions[0]
        dependency = m.SourceSupport(m.SourceObservationId("missing"))
        withdrawn = dataclasses.replace(
            revision,
            revision=m.ConclusionRevisionNumber(2),
            originating_version=m.UnderstandingVersionNumber(2),
            content=m.WithdrawnConclusion("superseded evidence", (dependency,)),
        )
        bases = (m.project_support_basis(dependency),)
        audit = m.audit_conclusion(
            withdrawn, bases, maturity=m.CurationState.CAPTURED, qualification=None
        )
        self.assertEqual(audit.ref.revision, withdrawn.revision)
        self.assertEqual(audit.originating_version, withdrawn.originating_version)
        self.assertEqual(audit.basis, bases)
        self.assertEqual(audit.content, m.WithdrawnAuditContent("superseded evidence"))
        self.assertEqual(audit.input_refs, withdrawn.basis.input_refs)
        self.assertEqual(
            m.from_canonical(m.AuditConclusion, m.to_canonical(audit)), audit
        )

    def test_verification_keeps_all_recorded_facts_without_live_support(self):
        run = m.VerificationRun(
            facts=m.VerificationRunFacts(
                run_id=m.VerificationRunId("run-1"),
                repository_id="repo-1",
                scope=m.VerificationScope("exact execution", _scope()),
                command="pytest -q",
                scenario=None,
                outcome=m.VerificationOutcome.FAIL,
                observed_at=NOW,
                observer="test operator",
                provenance="recorded failure",
            ),
            observations=(m.SourceObservationId("obs-1"),),
            environment_limitations=("offline", "one host"),
        )
        view = m.verification_view(run, None)
        self.assertEqual(view.facts.run_id, run.facts.run_id)
        self.assertEqual(view.facts.scope, run.facts.scope)
        self.assertEqual(view.facts.outcome, run.facts.outcome)
        self.assertEqual(view.facts.observed_at, NOW)
        self.assertEqual(view.facts.provenance, run.facts.provenance)
        self.assertEqual(view.observations, run.observations)
        self.assertEqual(view.environment_limitations, run.environment_limitations)
        self.assertIsNone(view.qualification)
        self.assertEqual(
            m.from_canonical(m.VerificationView, m.to_canonical(view)), view
        )
        live = m.verification_view(run, m.SupportUnavailable("offline evaluator"))
        self.assertEqual(live.facts, view.facts)
        with self.assertRaises(ValueError):
            m.AcceptedVerificationReceipt((live,))

    def test_challenge_view_preserves_history_and_separately_recorded_resolution(self):
        understanding, version, _ = _created()
        challenge = create_challenge(
            challenge_id=m.ChallengeId("ch-audit"),
            understanding_id=understanding.understanding_id,
            target_version=version.version,
            target_conclusions=version.conclusions,
            reason="disputed conclusion",
            evidence=(_evidence(),),
            provenance="recorded challenge",
            now=NOW,
        )
        resolution = m.ChallengeResolution(
            facts=m.ChallengeResolutionFacts(
                reasoning="resolved from exact evidence",
                resulting_understanding_id=understanding.understanding_id,
                resulting_version=m.UnderstandingVersionNumber(2),
            ),
            conclusions=version.conclusions,
            evidence=(_evidence("docs/adr.md"),),
        )
        history = m.ResolvedChallengeRecord(
            decision=m.ChallengeDispositionDecision(
                challenge_revision=m.ChallengeRevision(2),
                recorded_at=LATER,
            ),
            resolution=resolution,
        )
        settled = dataclasses.replace(
            challenge,
            facts=dataclasses.replace(
                challenge.facts,
                challenge_revision=m.ChallengeRevision(2),
                state=m.ChallengeState.RESOLVED,
            ),
            resolution=resolution,
            dispositions=(history,),
        )
        view = m.challenge_view(settled)
        self.assertEqual(
            view.facts.challenge_revision, settled.facts.challenge_revision
        )
        self.assertEqual(view.target_conclusions, challenge.target_conclusions)
        self.assertEqual(view.evidence, challenge.evidence)
        self.assertIsNone(view.resolution)
        disposition = view.dispositions[0]
        assert isinstance(disposition, m.AcceptedResolvedChallengeDisposition)
        self.assertEqual(disposition.resolution.evidence, resolution.evidence)
        self.assertEqual(disposition.decision.recorded_at, LATER)
        inconsistent = dataclasses.replace(
            settled,
            resolution=dataclasses.replace(
                resolution,
                facts=dataclasses.replace(resolution.facts, reasoning="different"),
            ),
        )
        separate = m.challenge_view(inconsistent)
        self.assertIsNotNone(separate.resolution)
        self.assertEqual(separate.dispositions, view.dispositions)
        self.assertEqual(
            m.from_canonical(m.ChallengeView, m.to_canonical(separate)), separate
        )


class IdentityDigestTest(unittest.TestCase):
    def test_content_digest_ignores_request_identity(self):
        first = _create_command()
        second = m.CreateUnderstandingCommand(
            identity=_identity("sub-2"),
            surface=first.surface,
            target=first.target,
            conclusions=first.conclusions,
        )
        self.assertEqual(record_content_digest(first), record_content_digest(second))

    def test_content_digest_changes_with_content(self):
        first = _create_command()
        second = _create_command(statement="A does something else")
        self.assertNotEqual(record_content_digest(first), record_content_digest(second))

    def test_payload_digest_is_stable_and_order_independent(self):
        left = payload_digest({"b": 2, "a": 1})
        right = payload_digest({"a": 1, "b": 2})
        self.assertEqual(left, right)

    def test_recording_key_projects_the_identity(self):
        key = recording_key(_identity())
        self.assertEqual(key.repository_id, "repo-1")
        self.assertEqual(key.request_id.value, "sub-1")


class ReceiptDecisionTest(unittest.TestCase):
    def test_new_replay_and_conflict(self):
        command = _create_command()
        digest = record_content_digest(command)
        self.assertEqual(
            receipt_decision(
                None,
                m.RecordingKey(
                    command.identity.repository_id, command.identity.request_id
                ),
                digest,
            ).kind,
            m.ReceiptDecisionKind.NEW,
        )
        receipt = build_receipt(
            m.RecordingKey(command.identity.repository_id, command.identity.request_id),
            digest,
            NOW,
            effect=create_understanding(
                m.UnderstandingId("u-1"), command, _context(), NOW
            ).accepted_effect(m.AcceptedDependencyEffects(())),
            context=m.InvestigationContextRef("repo-1", command.identity.context_id),
            original_addressing_repository_id="repo-1",
        )
        self.assertEqual(
            receipt_decision(
                receipt,
                m.RecordingKey(
                    command.identity.repository_id, command.identity.request_id
                ),
                digest,
            ).kind,
            m.ReceiptDecisionKind.REPLAY,
        )
        self.assertEqual(
            receipt_decision(
                receipt,
                m.RecordingKey(
                    command.identity.repository_id, command.identity.request_id
                ),
                m.ContentDigest("sha256:other"),
            ).kind,
            m.ReceiptDecisionKind.CONFLICT,
        )

    def test_receipt_identity_mismatch_rejects(self):
        command = _create_command()
        receipt = build_receipt(
            m.RecordingKey(command.identity.repository_id, command.identity.request_id),
            record_content_digest(command),
            NOW,
            effect=create_understanding(
                m.UnderstandingId("u-1"), command, _context(), NOW
            ).accepted_effect(m.AcceptedDependencyEffects(())),
            context=m.InvestigationContextRef("repo-1", command.identity.context_id),
            original_addressing_repository_id="repo-1",
        )
        with self.assertRaises(RecordingConflict):
            receipt_decision(
                receipt,
                m.RecordingKey("repo-1", m.RequestId("sub-other")),
                receipt.content_digest,
            )


class AcceptedRevisionEffectTest(unittest.TestCase):
    def test_create_effect_is_exact_and_round_trips(self):
        transition = create_understanding(
            m.UnderstandingId("u-1"), _create_command(), _context(), NOW
        )
        effect = transition.revision_effects[0]
        self.assertEqual(effect.action, m.RevisionEffectAction.CREATE)
        self.assertEqual(effect.ref, transition.new_version.conclusions[0])
        self.assertEqual(effect.maturity, m.CurationState.CAPTURED)
        self.assertTrue(effect.changed)
        self.assertEqual(
            m.from_canonical(m.AcceptedRevisionEffect, m.to_canonical(effect)), effect
        )

    def test_accepted_transition_keeps_exact_action_and_dependency_causes(self):
        transition = create_understanding(
            m.UnderstandingId("u-1"), _create_command(), _context(), NOW
        )
        dependency = m.AcceptedDependencyEffect(
            m.SurfaceKey("other", m.SurfaceKind.FILE, "src/b.py"),
            m.ConclusionRevisionRef(
                m.UnderstandingId("u-2"),
                m.ConclusionId("c-2"),
                m.ConclusionRevisionNumber(3),
            ),
            (m.ChangeReason.INDIRECT,),
        )
        dependencies = m.AcceptedDependencyEffects((dependency,))
        accepted = transition.accepted_effect(dependencies)
        self.assertEqual(accepted.revision_effects, transition.revision_effects)
        self.assertEqual(accepted.dependency_effects, dependencies)
        self.assertEqual(accepted.challenge_dispositions, ())
        self.assertEqual(
            m.from_canonical(m.AcceptedUnderstandingEffect, m.to_canonical(accepted)),
            accepted,
        )
        with self.assertRaisesRegex(ValueError, "crosses understandings"):
            dataclasses.replace(accepted, understanding_id=m.UnderstandingId("other"))

    def test_accepted_surface_boundary_is_exact(self):
        surface = m.SurfaceKey("repo-1", m.SurfaceKind.SERVICE, "service")
        accepted = m.AcceptedSurfaceEffect(m.SurfaceAction.UPDATE, surface, 2)
        self.assertEqual(
            m.from_canonical(m.AcceptedSurfaceEffect, m.to_canonical(accepted)),
            accepted,
        )
        with self.assertRaises(ValueError):
            dataclasses.replace(accepted, boundary_version=1)

    def test_replacement_records_exact_old_and_new_lineages(self):
        understanding, version, revisions = _created()
        old = version.conclusions[0]
        transition = apply_update(
            understanding,
            version,
            revisions,
            _update_command(replace=(_replace(old),)),
            _context(),
            LATER,
        )
        self.assertEqual(
            transition.revision_effects,
            (
                m.AcceptedRevisionEffect(
                    m.RevisionEffectAction.REPLACE,
                    transition.new_version.conclusions[0],
                    True,
                    m.CurationState.CAPTURED,
                    old,
                ),
            ),
        )

    def test_gap_only_update_does_not_restate_membership_as_effects(self):
        understanding, version, revisions = _created()
        transition = apply_update(
            understanding,
            version,
            revisions,
            _update_command(gaps=(m.GapDraft(question="Why?", basis="Unknown"),)),
            _context(),
            LATER,
        )
        self.assertEqual(transition.revision_effects, ())
        self.assertEqual(transition.new_version.conclusions, version.conclusions)
        accepted = transition.accepted_effect(m.AcceptedDependencyEffects(()))
        self.assertEqual(accepted.revision_effects, ())
        self.assertEqual(accepted.version, transition.new_version.version)


class ExactEffectProjectionTest(unittest.TestCase):
    def test_accepted_action_requires_live_support_except_withdrawal(self):
        _, version, _ = _created()
        ref = version.conclusions[0]
        accepted = m.AcceptedRevisionEffect(
            m.RevisionEffectAction.CONFIRM, ref, False, m.CurationState.CAPTURED
        )
        current = m.SupportQualification(m.SupportState.CURRENT, NOW, "", (), ())
        for support in (current, m.SupportUnavailable("evaluation unavailable")):
            effect = m.RecordedRevisionEffect(accepted, support)
            self.assertEqual(
                m.from_canonical(m.RecordedRevisionEffect, m.to_canonical(effect)),
                effect,
            )
        with self.assertRaises(ValueError):
            m.RecordedRevisionEffect(accepted, None)
        withdrawn = m.AcceptedRevisionEffect(
            m.RevisionEffectAction.WITHDRAW, ref, True, None
        )
        self.assertEqual(m.RecordedRevisionEffect(withdrawn, None).effect, withdrawn)
        with self.assertRaises(ValueError):
            m.RecordedRevisionEffect(withdrawn, current)

    def test_page_contexts_are_exact_and_only_for_actionable_effects(self) -> None:
        understanding, version, _ = _created()
        surface = understanding.surface
        effect = m.ChangedConclusion(
            version.conclusions[0],
            version.version,
            (m.ChangeReason.DIRECT,),
            m.SupportUnavailable("source unavailable"),
        )
        part = m.AffectedConclusionsPart(surface, 0, 1, (effect,))
        context = m.InvestigationContextRef(
            surface.repository_id, m.InvestigationContextId("ctx-owner")
        )
        page = m.ResultPage(
            "selection",
            m.ResultKind.CHANGED,
            (part,),
            None,
            (),
            False,
            (context,),
        )
        self.assertEqual(m.from_canonical(m.ResultPage, m.to_canonical(page)), page)
        for contexts in ((), (context, context)):
            with self.subTest(contexts=contexts), self.assertRaises(ValueError):
                dataclasses.replace(page, reestablishment_contexts=contexts)
        with self.assertRaises(ValueError):
            dataclasses.replace(page, result_kind=m.ResultKind.ANSWER)
        with self.assertRaises(ValueError):
            m.DeliveryRange(
                m.DeliveryCollection.DESCENDANTS,
                0,
                1,
                m.QuestionStatusSubject(surface, "question"),
            )

    def test_pinned_disposition_requires_real_support_or_recovery(self):
        _, version, _ = _created()
        ref = version.conclusions[0]
        causes = (m.ChangeReason.DIRECT, m.ChangeReason.INDIRECT)
        current = m.SupportQualification(m.SupportState.CURRENT, NOW, "", (), ())
        settled = m.EffectDisposition(
            ref, causes, m.EffectDispositionState.CURRENT, "verified", support=current
        )
        unavailable = m.EffectDisposition(
            ref,
            causes,
            m.EffectDispositionState.UNAVAILABLE,
            "owner cannot be established",
            recovery="restore owner availability",
        )
        for item in (settled, unavailable):
            self.assertEqual(
                m.from_canonical(m.EffectDisposition, m.to_canonical(item)), item
            )
        with self.assertRaises(ValueError):
            dataclasses.replace(settled, support=None)
        with self.assertRaises(ValueError):
            dataclasses.replace(unavailable, recovery=None)
        with self.assertRaises(ValueError):
            dataclasses.replace(unavailable, support=current)
        with self.assertRaises(ValueError):
            dataclasses.replace(unavailable, reasons=(m.ChangeReason.CONTAINMENT,))
        with self.assertRaises(ValueError):
            dataclasses.replace(unavailable, reasons=(m.ChangeReason.DIRECT,) * 2)


class CreateUnderstandingTest(unittest.TestCase):
    def test_question_context_uses_bound_target(self):
        understanding, version, revisions = _created()
        self.assertEqual(version.version, m.UnderstandingVersionNumber(1))
        self.assertEqual(version.question, "What does A do?")
        self.assertEqual(len(version.conclusions), 1)
        self.assertEqual(revisions[0].revision, m.ConclusionRevisionNumber(1))

    def test_evidence_only_context_requires_explicit_target(self):
        command = _create_command(
            target=m.ExplicitTarget(
                question="What does A do?",
                scope=_scope(),
            )
        )
        transition = create_understanding(
            m.UnderstandingId("u-1"),
            command,
            _context(
                m.ContextOrigin.EVIDENCE_ONLY,
                question=None,
            ),
            NOW,
        )
        self.assertEqual(transition.new_version.question, "What does A do?")

    def test_evidence_only_context_rejects_context_bound_target(self):
        with self.assertRaises(RecordingValidationError):
            create_understanding(
                m.UnderstandingId("u-1"),
                _create_command(),
                _context(m.ContextOrigin.EVIDENCE_ONLY, question=None),
                NOW,
            )

    def test_question_context_rejects_re_authored_target(self):
        with self.assertRaises(RecordingValidationError):
            create_understanding(
                m.UnderstandingId("u-1"),
                _create_command(
                    target=m.ExplicitTarget(
                        question="What does A do?",
                        scope=_scope(),
                    )
                ),
                _context(),
                NOW,
            )

    def test_reconsideration_context_cannot_create(self):
        with self.assertRaises(RecordingValidationError):
            create_understanding(
                m.UnderstandingId("u-1"),
                _create_command(),
                _context(m.ContextOrigin.CHALLENGE),
                NOW,
            )

    def test_conclusion_scope_outside_understanding_rejects(self):
        with self.assertRaises(RecordingValidationError):
            create_understanding(
                m.UnderstandingId("u-1"),
                _create_command(statement="A does X", paths=("src/b.py",)),
                _context(),
                NOW,
            )

    def test_expired_context_rejects(self):
        with self.assertRaises(RecordingValidationError):
            create_understanding(
                m.UnderstandingId("u-1"),
                _create_command(),
                _context(state=m.ContextState.EXPIRED),
                NOW,
            )


class UpdateUnderstandingTest(unittest.TestCase):
    def test_confirm_advances_revision_and_retains_lineage(self):
        understanding, version, revisions = _created()
        transition = apply_update(
            understanding,
            version,
            revisions,
            _update_command(confirm=(_confirm("c-1"),)),
            _context(),
            LATER,
        )
        self.assertEqual(transition.new_version.version.value, 2)
        self.assertEqual(transition.new_version.conclusions[0].revision.value, 2)
        self.assertEqual(transition.new_conclusions[0].revision.value, 2)

    def test_current_confirmation_has_an_exact_unchanged_effect(self):
        understanding, version, revisions = _created()
        ref = version.conclusions[0]
        transition = apply_update(
            understanding,
            version,
            revisions,
            _update_command(confirm=(_confirm("c-1"),)),
            _context(),
            LATER,
            current_confirmations=frozenset({ref}),
        )
        self.assertEqual(transition.new_version, version)
        self.assertEqual(transition.understanding, understanding)
        self.assertEqual(transition.new_conclusions, ())
        self.assertEqual(
            transition.revision_effects,
            (
                m.AcceptedRevisionEffect(
                    m.RevisionEffectAction.CONFIRM, ref, False, m.CurationState.CAPTURED
                ),
            ),
        )

    def test_confirm_rejects_semantic_change(self):
        understanding, version, revisions = _created()
        with self.assertRaisesRegex(RecordingValidationError, "requires correct"):
            apply_update(
                understanding,
                version,
                revisions,
                _update_command(confirm=(_confirm("c-1", "changed statement"),)),
                _context(),
                LATER,
            )

    def test_add_preserves_unmentioned_membership(self):
        understanding, version, revisions = _created()
        transition = apply_update(
            understanding,
            version,
            revisions,
            _update_command(add=(_proposed("c-2", "A also does Y"),)),
            _context(),
            LATER,
        )
        lineages = {
            ref.conclusion_id.value for ref in transition.new_version.conclusions
        }
        self.assertEqual(lineages, {"c-1", "c-2"})
        first = next(
            ref
            for ref in transition.new_version.conclusions
            if ref.conclusion_id.value == "c-1"
        )
        self.assertEqual(first, version.conclusions[0])

    def test_withdraw_creates_explicit_withdrawal_revision(self):
        understanding, version, revisions = _created()
        transition = apply_update(
            understanding,
            version,
            revisions,
            _update_command(
                withdraw=(
                    m.WithdrawConclusion(
                        conclusion_id=m.ConclusionId("c-1"),
                        basis=_basis("withdrawn"),
                    ),
                )
            ),
            _context(),
            LATER,
        )
        new_revision = transition.new_conclusions[0]
        self.assertIsInstance(new_revision.content, m.WithdrawnConclusion)
        self.assertEqual(transition.new_version.conclusions[0].revision.value, 2)

    def test_replace_removes_old_lineage_from_membership(self):
        understanding, version, revisions = _created()
        transition = apply_update(
            understanding,
            version,
            revisions,
            _update_command(replace=(_replace(version.conclusions[0], "c-2"),)),
            _context(),
            LATER,
        )
        self.assertEqual(
            [ref.conclusion_id.value for ref in transition.new_version.conclusions],
            ["c-2"],
        )
        self.assertEqual(transition.new_conclusions[0].conclusion_id.value, "c-2")

    def test_expected_version_mismatch_rejects(self):
        understanding, version, revisions = _created()
        with self.assertRaises(RecordingConflict):
            apply_update(
                understanding,
                version,
                revisions,
                _update_command(
                    expected=2,
                    confirm=(_confirm("c-1"),),
                ),
                _context(),
                LATER,
            )

    def test_empty_update_rejects(self):
        with self.assertRaises(ValueError):
            _update_command()

    def test_duplicate_conclusion_action_rejects(self):
        with self.assertRaises(ValueError):
            _update_command(
                confirm=(_confirm("c-1"),),
                correct=(_correct("c-1", "corrected"),),
            )


def _resulting_version(
    version: m.UnderstandingVersion,
    number: int,
) -> m.UnderstandingVersion:
    return m.UnderstandingVersion(
        understanding_id=version.understanding_id,
        version=m.UnderstandingVersionNumber(number),
        question=version.question,
        scope=version.scope,
        conclusions=version.conclusions,
        created_at=NOW,
        gaps=version.gaps,
        previous_version=version.version,
    )


class ChallengeTransitionTest(unittest.TestCase):
    def test_opening_acceptance_retains_exact_original_target(self):
        _, version, _ = _created()
        challenge = create_challenge(
            challenge_id=m.ChallengeId("ch-1"),
            understanding_id=m.UnderstandingId("u-1"),
            target_version=version.version,
            target_conclusions=version.conclusions,
            reason="why?",
            evidence=(_evidence(),),
            provenance="test",
            now=NOW,
        )
        accepted = accepted_challenge_opening(challenge)
        self.assertEqual(accepted.target_conclusions, version.conclusions)
        self.assertEqual(accepted.target_version, version.version)
        self.assertEqual(
            m.from_canonical(
                m.AcceptedChallengeOpeningEffect, m.to_canonical(accepted)
            ),
            accepted,
        )
        with self.assertRaisesRegex(ValueError, "newly accepted revision"):
            accepted_challenge_opening(
                dataclasses.replace(
                    challenge,
                    facts=dataclasses.replace(
                        challenge.facts, challenge_revision=m.ChallengeRevision(2)
                    ),
                )
            )

    def test_unresolved_disposition_advances_revision(self):
        understanding, version, revisions = _created()
        challenge = create_challenge(
            challenge_id=m.ChallengeId("ch-1"),
            understanding_id=m.UnderstandingId("u-1"),
            target_version=version.version,
            target_conclusions=version.conclusions,
            reason="why?",
            evidence=(_evidence(),),
            provenance="test",
            now=NOW,
        )
        effects = apply_challenge_dispositions(
            existing_challenges=(challenge,),
            dispositions=(
                m.UnresolvedChallengeDisposition(
                    challenge_id=m.ChallengeId("ch-1"),
                    expected_challenge_revision=m.ChallengeRevision(1),
                    remaining_question="still?",
                    basis="need more",
                ),
            ),
            resulting_understanding_id=m.UnderstandingId("u-1"),
            resulting_understanding=_resulting_version(version, 2),
            known_revisions=revisions,
            revision_effects=(),
            now=NOW,
        )
        self.assertEqual(effects[0].new_revision.value, 2)
        self.assertEqual(effects[0].state, m.ChallengeState.UNRESOLVED)
        self.assertEqual(effects[0].disposition.remaining_question, "still?")
        self.assertEqual(effects[0].disposition.basis, "need more")

    def test_resolved_disposition_records_resolution(self):
        understanding, version, revisions = _created()
        challenge = create_challenge(
            challenge_id=m.ChallengeId("ch-1"),
            understanding_id=m.UnderstandingId("u-1"),
            target_version=version.version,
            target_conclusions=version.conclusions,
            reason="why?",
            evidence=(_evidence(),),
            provenance="test",
            now=NOW,
        )
        effects = apply_challenge_dispositions(
            existing_challenges=(challenge,),
            dispositions=(
                m.ResolvedChallengeDisposition(
                    challenge_id=m.ChallengeId("ch-1"),
                    expected_challenge_revision=m.ChallengeRevision(1),
                    reasoning="confirmed by source",
                    evidence=(_evidence(),),
                ),
            ),
            resulting_understanding_id=m.UnderstandingId("u-1"),
            resulting_understanding=_resulting_version(version, 2),
            known_revisions=revisions,
            revision_effects=(),
            now=NOW,
        )
        self.assertEqual(effects[0].state, m.ChallengeState.RESOLVED)
        self.assertIsNotNone(effects[0].resolution)

    def test_resolution_rejects_an_unknown_target_lineage(self) -> None:
        understanding, version, revisions = _created()
        challenge = create_challenge(
            challenge_id=m.ChallengeId("ch-1"),
            understanding_id=m.UnderstandingId("u-1"),
            target_version=version.version,
            target_conclusions=version.conclusions,
            reason="why?",
            evidence=(_evidence(),),
            provenance="test",
            now=NOW,
        )
        with self.assertRaises(RecordingValidationError):
            apply_challenge_dispositions(
                existing_challenges=(challenge,),
                dispositions=(
                    m.ResolvedChallengeDisposition(
                        challenge_id=m.ChallengeId("ch-1"),
                        expected_challenge_revision=m.ChallengeRevision(1),
                        reasoning="settled",
                        target_conclusion_ids=(m.ConclusionId("never-existed"),),
                    ),
                ),
                resulting_understanding_id=m.UnderstandingId("u-1"),
                resulting_understanding=_resulting_version(version, 2),
                known_revisions=revisions,
                revision_effects=(),
                now=NOW,
            )

    def test_resolution_rejects_partial_and_unrelated_targets(self):
        understanding, version, revisions = _created()
        added = apply_update(
            understanding,
            version,
            revisions,
            _update_command(add=(_proposed("c-2"), _proposed("c-3"))),
            _context(),
            LATER,
        )
        targets = added.new_version.conclusions[:2]
        challenge = create_challenge(
            challenge_id=m.ChallengeId("ch-1"),
            understanding_id=understanding.understanding_id,
            target_version=added.new_version.version,
            target_conclusions=targets,
            reason="both targets are disputed",
            evidence=(_evidence(),),
            provenance="test",
            now=LATER,
        )
        for ids in (
            (targets[0].conclusion_id,),
            (targets[0].conclusion_id, added.new_version.conclusions[2].conclusion_id),
            (targets[0].conclusion_id, targets[0].conclusion_id),
        ):
            with self.subTest(ids=ids), self.assertRaises(RecordingValidationError):
                apply_challenge_dispositions(
                    existing_challenges=(challenge,),
                    dispositions=(
                        m.ResolvedChallengeDisposition(
                            challenge_id=challenge.facts.challenge_id,
                            expected_challenge_revision=m.ChallengeRevision(1),
                            reasoning="incomplete",
                            target_conclusion_ids=ids,
                        ),
                    ),
                    resulting_understanding_id=understanding.understanding_id,
                    resulting_understanding=added.new_version,
                    known_revisions=(*revisions, *added.new_conclusions),
                    revision_effects=(),
                    now=LATER,
                )

    def test_prior_replacement_preserves_dispute_and_can_be_settled(self):
        understanding, version, revisions = _created()
        original = version.conclusions[0]
        challenge = create_challenge(
            challenge_id=m.ChallengeId("ch-1"),
            understanding_id=understanding.understanding_id,
            target_version=version.version,
            target_conclusions=(original,),
            reason="why?",
            evidence=(_evidence(),),
            provenance="test",
            now=NOW,
        )
        replaced = apply_update(
            understanding,
            version,
            revisions,
            _update_command(replace=(_replace(original, statement="A does X"),)),
            _context(),
            LATER,
            existing_challenges=(challenge,),
        )
        successor = replaced.new_version.conclusions[0]
        history = (*revisions, *replaced.new_conclusions)
        accepted = (replaced.accepted_effect(m.AcceptedDependencyEffects(())),)
        self.assertEqual(
            unsettled_challenges(
                successor, (challenge,), history, replaced.new_version, accepted
            ),
            (challenge,),
        )
        with self.assertRaises(RetainedChallengeHistoryUnavailable):
            unsettled_challenges(
                successor, (challenge,), history, replaced.new_version, ()
            )
        command = _update_command(
            expected=2,
            dispositions=(
                m.ResolvedChallengeDisposition(
                    challenge_id=challenge.facts.challenge_id,
                    expected_challenge_revision=m.ChallengeRevision(1),
                    reasoning="confirmed",
                    target_conclusion_ids=(original.conclusion_id,),
                ),
            ),
        )
        with self.assertRaises(RetainedChallengeHistoryUnavailable):
            apply_update(
                replaced.understanding,
                replaced.new_version,
                history,
                command,
                _context(),
                LATER,
                existing_challenges=(challenge,),
            )
        settled = apply_update(
            replaced.understanding,
            replaced.new_version,
            history,
            command,
            _context(),
            LATER,
            existing_challenges=(challenge,),
            existing_effects=accepted,
        )
        resolution = settled.challenge_effects[0].resolution
        self.assertIsNotNone(resolution)
        assert resolution is not None
        self.assertEqual(resolution.conclusions, (successor,))
        self.assertEqual(resolution.withdrawn, ())

    def test_wrong_expected_revision_rejects(self):
        understanding, version, revisions = _created()
        challenge = create_challenge(
            challenge_id=m.ChallengeId("ch-1"),
            understanding_id=m.UnderstandingId("u-1"),
            target_version=version.version,
            target_conclusions=version.conclusions,
            reason="why?",
            evidence=(_evidence(),),
            provenance="test",
            now=NOW,
        )
        with self.assertRaises(RecordingConflict):
            apply_challenge_dispositions(
                existing_challenges=(challenge,),
                dispositions=(
                    m.UnresolvedChallengeDisposition(
                        challenge_id=m.ChallengeId("ch-1"),
                        expected_challenge_revision=m.ChallengeRevision(2),
                        remaining_question="still?",
                        basis="need more",
                    ),
                ),
                resulting_understanding_id=m.UnderstandingId("u-1"),
                resulting_understanding=_resulting_version(version, 2),
                known_revisions=revisions,
                revision_effects=(),
                now=NOW,
            )

    def test_unaddressed_challenge_is_unchanged(self):
        understanding, version, revisions = _created()
        effects = apply_challenge_dispositions(
            existing_challenges=(),
            dispositions=(),
            resulting_understanding_id=m.UnderstandingId("u-1"),
            resulting_understanding=_resulting_version(version, 2),
            known_revisions=revisions,
            revision_effects=(),
            now=NOW,
        )
        self.assertEqual(effects, ())


class DeliveryAllowlistTest(unittest.TestCase):
    """Collection-to-parent permission matrix for P2 §4.1's closed allowlist.

    ``DeliveryRange`` carries no result-family field; family membership is
    enforced by the part/binding owner. This matrix covers the parent half:
    every collection accepts exactly its permitted parent shapes and rejects
    every other sample, including typed wrong-family parents.
    """

    @staticmethod
    def _surface() -> m.SurfaceKey:
        return m.SurfaceKey("repo-1", m.SurfaceKind.FILE, "src/a.py")

    @staticmethod
    def _revision() -> m.ConclusionRevisionRef:
        return m.ConclusionRevisionRef(
            m.UnderstandingId("u-1"),
            m.ConclusionId("c-1"),
            m.ConclusionRevisionNumber(1),
        )

    @staticmethod
    def _selector() -> m.ReceiptRetrievalSelector:
        return m.ReceiptRetrievalSelector("repo-1", "req-1")

    @staticmethod
    def _accepted() -> m.AcceptedChallengeDispositionRef:
        return m.AcceptedChallengeDispositionRef(
            m.ChallengeId("ch-1"), m.ChallengeRevision(1)
        )

    @classmethod
    def expected_parents(cls) -> dict[m.DeliveryCollection, tuple[object, ...]]:
        surface = cls._surface()
        revision = cls._revision()
        selector = cls._selector()
        challenge = m.ChallengeId("ch-1")
        run = m.VerificationRunId("run-1")
        observation = m.SourceObservationId("obs-1")
        subject = m.SurfaceStatusSubject(surface)
        question = m.QuestionStatusSubject(surface, "question")
        understanding = m.UnderstandingStatusSubject(
            surface, m.UnderstandingId("u-1"), m.UnderstandingVersionNumber(1)
        )
        accepted = cls._accepted()
        one = m.DeliveryCollection
        return {
            one.SURFACE_OUTCOMES: (None,),
            one.SURFACE_DETAIL: ("0", "12"),
            one.PLACEMENTS: (None, surface),
            one.UNRESOLVED: (None, surface),
            one.MEMBER_REPOSITORY_IDS: (None,),
            one.STATUS_FINDINGS: (None,),
            one.VALIDATION_FINDINGS: (None,),
            one.GRAPH_FINDINGS: (None,),
            one.MEMBER_DECLARATION_REFS: (None,),
            one.PARTICIPATION_EFFECTS: (None,),
            one.ACCEPTED_DEPENDENCY_EFFECTS: (None, selector),
            one.DEPENDENT_EFFECT_REFS: (None, selector),
            one.VERIFICATION_HISTORY: (None,),
            one.EVIDENCE_REFS: (revision,),
            one.AUDIT_BASIS: (revision,),
            one.VERIFICATION_OBSERVATIONS: (run,),
            one.ENVIRONMENT_LIMITATIONS: (run,),
            one.OBSERVATION_QUALIFICATIONS: (run,),
            one.SUPPORT_FINDINGS: ((revision,), (run, observation)),
            one.LIMITATIONS: ((revision,), (run,), (run, observation)),
            one.CHALLENGE_DISPOSITIONS: (challenge,),
            one.RESOLUTION_CONCLUSIONS: (accepted,),
            one.RESOLUTION_WITHDRAWN: (accepted,),
            one.RESOLUTION_EVIDENCE: (accepted,),
            one.VERIFICATION_RUNS: (None,),
            one.ACCEPTED_REVISION_EFFECTS: (None,),
            one.HISTORICAL_UNDERSTANDING_VERSIONS: (selector,),
            one.HISTORICAL_VERIFICATION_RUN_IDS: (selector,),
            one.HISTORICAL_CHALLENGE_IDS: (selector,),
            one.RECORDED_REVISION_EFFECTS: (None,),
            one.ACCEPTED_CHALLENGE_DISPOSITIONS: (None,),
            one.AFFECTED_SURFACES: (None,),
            one.AFFECTED_CONCLUSIONS: (surface,),
            one.PRIOR_CONCLUSIONS: (None,),
            one.CHALLENGE_TARGETS: (challenge, selector),
            one.CHALLENGE_EVIDENCE: (challenge,),
            one.CONCLUSIONS: (None,),
            one.GROUPS: (None,),
            # Any nonempty question is legal, including malformed ordinals.
            one.GROUP_CONCLUSIONS: ("group-1", "0", "12", "-1", "01", "๑"),
            one.GAPS: (None,),
            one.HISTORICAL: (None,),
            one.CHANGED_EVIDENCE: (None,),
            one.MISSING: (None,),
            one.SOURCE_POINTERS: (None,),
            one.PENDING_REFS: (subject, question, understanding),
            one.STALE_REFS: (subject, question, understanding),
            one.DESCENDANTS: (subject,),
            one.VERIFICATION: (None,),
            one.AUDIT_CONCLUSIONS: (None,),
            one.CHALLENGES: (None,),
            one.CURATIONS: (None,),
            one.AMBIGUOUS_CANDIDATES: (None,),
        }

    def test_matrix_covers_every_collection(self) -> None:
        self.assertEqual(set(self.expected_parents()), set(m.DeliveryCollection))

    def test_permitted_parents_are_accepted(self) -> None:
        for collection, parents in self.expected_parents().items():
            for parent in parents:
                with self.subTest(collection=collection, parent=parent):
                    m.DeliveryRange(collection, 0, 1, parent)

    def test_every_other_parent_is_rejected(self) -> None:
        table = self.expected_parents()
        samples = {parent for parents in table.values() for parent in parents}
        samples.update({"", object()})
        for collection, permitted in table.items():
            for parent in samples - set(permitted):
                with self.subTest(collection=collection, parent=parent):
                    with self.assertRaisesRegex(ValueError, "wrong parent"):
                        m.DeliveryRange(collection, 0, 1, parent)

    def test_range_requires_forward_progress_and_non_negative_start(self) -> None:
        with self.assertRaises(ValueError):
            m.DeliveryRange(m.DeliveryCollection.GROUPS, 0, 0)
        with self.assertRaises(ValueError):
            m.DeliveryRange(m.DeliveryCollection.GROUPS, -1, 1)


if __name__ == "__main__":
    unittest.main()
