"""Canonical surface and answer carrier invariants (FD-1, FD-5–FD-8, FD-23–FD-29)."""

from __future__ import annotations

import datetime
import typing
import unittest

from span.core import model as m

KEY = m.SurfaceKey(
    repository_id="repo-1",
    kind=m.SurfaceKind.SERVICE,
    locator="billing",
)
FILE_KEY = m.SurfaceKey(
    repository_id="repo-1",
    kind=m.SurfaceKind.FILE,
    locator="src/billing/rates.py",
)
REF = m.ConclusionRevisionRef(
    understanding_id=m.UnderstandingId("u-1"),
    conclusion_id=m.ConclusionId("c-1"),
    revision=m.ConclusionRevisionNumber(1),
)

FP_UNCONFIGURED = m.FunctionalPyramidParticipation(
    m.FunctionalPyramidParticipationState.UNCONFIGURED
)


def status(surface: m.SurfaceKey = KEY) -> m.SurfaceStatus:
    return m.SurfaceStatus(
        subject=m.SurfaceStatusSubject(surface),
        unexamined=0,
        unexamined_limited=False,
        current=1,
    )


class SurfaceCarrierTest(unittest.TestCase):
    def test_surface_key_is_repository_relative(self) -> None:
        with self.assertRaises(ValueError):
            m.SurfaceKey(
                repository_id="repo-1",
                kind=m.SurfaceKind.FILE,
                locator="/etc/passwd",
            )
        with self.assertRaises(ValueError):
            m.SurfaceKey(
                repository_id="", kind=m.SurfaceKind.SERVICE, locator="billing"
            )

    def test_boundary_rejects_duplicates_and_absolute_paths(self) -> None:
        m.SurfaceBoundary(paths=("src",), symbols=("src/a.py::f",))
        with self.assertRaises(ValueError):
            m.SurfaceBoundary(paths=("src", "src"))
        with self.assertRaises(ValueError):
            m.SurfaceBoundary(paths=("/src",))
        with self.assertRaises(ValueError):
            m.SurfaceBoundary(symbols=("a", "a"))

    def test_parent_must_share_repository_and_not_be_self(self) -> None:
        surface = m.Surface(key=KEY, boundary=m.SurfaceBoundary(paths=("src",)))
        self.assertIsNone(surface.parent)
        other = m.SurfaceKey(
            repository_id="repo-2", kind=m.SurfaceKind.DOMAIN, locator="root"
        )
        with self.assertRaises(ValueError):
            m.Surface(key=KEY, parent=other)
        with self.assertRaises(ValueError):
            m.Surface(key=KEY, parent=KEY)
        with self.assertRaises(ValueError):
            m.Surface(key=KEY, boundary_version=0)

    def test_pending_refs_name_every_pending_conclusion(self) -> None:
        ref = m.PendingConclusionRef(
            ref=REF,
            understanding_version=m.UnderstandingVersionNumber(1),
        )
        with self.assertRaises(ValueError):
            m.SurfaceStatus(
                subject=m.SurfaceStatusSubject(KEY),
                unexamined=0,
                unexamined_limited=False,
                pending=1,
            )
        with self.assertRaises(ValueError):
            m.SurfaceStatus(
                subject=m.SurfaceStatusSubject(KEY),
                unexamined=0,
                unexamined_limited=False,
                pending=0,
                pending_refs=(ref,),
            )
        pending_status = m.SurfaceStatus(
            subject=m.SurfaceStatusSubject(KEY),
            unexamined=0,
            unexamined_limited=False,
            pending=1,
            pending_refs=(ref,),
        )
        self.assertEqual(pending_status.pending_refs, (ref,))

    def test_paired_disputes_in_pending_and_stale_status(self) -> None:
        from span.core import selection

        version = m.UnderstandingVersionNumber(3)
        challenges = tuple(
            m.ChallengeTargetRef(
                m.ChallengeId(name), m.UnderstandingVersionNumber(target)
            )
            for name, target in (("one", 1), ("two", 2), ("three", 1))
        )
        for state in (m.SupportState.CURRENT, m.SupportState.REASSESSMENT_REQUIRED):
            with self.subTest(state=state):
                support = m.ConclusionSupport(
                    REF, m.SupportEvaluation(state, ()), challenges
                )
                evaluated = m.UnderstandingSupport(
                    REF.understanding_id,
                    version,
                    (support,),
                    state,
                    datetime.datetime.now(datetime.timezone.utc),
                )
                status = selection.status_distribution(
                    m.UnderstandingStatusSubject(KEY, REF.understanding_id, version),
                    (evaluated,),
                    frozenset({REF}),
                )
                self.assertEqual((status.current, status.disputed), (0, 1))
                refs = status.pending_refs or status.stale_refs
                self.assertEqual(refs[0].challenges, challenges)
                self.assertEqual(
                    m.from_canonical(type(refs[0]), m.to_canonical(refs[0])), refs[0]
                )
                with self.assertRaisesRegex(
                    ValueError, "distinct challenge identities"
                ):
                    m.ConclusionSupport(
                        REF, support.evaluation, challenges + (challenges[0],)
                    )

    def test_stale_refs_name_every_stale_conclusion(self) -> None:
        ref = m.StaleConclusionRef(
            ref=m.ConclusionRevisionRef(
                understanding_id=m.UnderstandingId("u-1"),
                conclusion_id=m.ConclusionId("c-1"),
                revision=m.ConclusionRevisionNumber(1),
            ),
            understanding_version=m.UnderstandingVersionNumber(1),
            state=m.SupportState.REASSESSMENT_REQUIRED,
        )
        with self.assertRaises(ValueError):
            m.SurfaceStatus(
                subject=m.SurfaceStatusSubject(KEY),
                unexamined=0,
                unexamined_limited=False,
                stale=1,
            )
        with self.assertRaises(ValueError):
            m.SurfaceStatus(
                subject=m.SurfaceStatusSubject(KEY),
                unexamined=0,
                unexamined_limited=False,
                stale=0,
                stale_refs=(ref,),
            )
        with self.assertRaises(ValueError):
            m.StaleConclusionRef(
                ref=ref.ref,
                understanding_version=ref.understanding_version,
                state=m.SupportState.CURRENT,
            )
        status = m.SurfaceStatus(
            subject=m.SurfaceStatusSubject(KEY),
            unexamined=0,
            unexamined_limited=False,
            stale=1,
            stale_refs=(ref,),
        )
        self.assertEqual(status.stale_refs, (ref,))

    def test_status_unavailability_has_reason_and_roundtrips(self):
        from span.core.schema import schema_for_request

        unavailable = m.SurfaceStatusUnavailable("inventory unavailable", FILE_KEY)
        encoded = m.to_canonical(unavailable)
        self.assertEqual(
            m.from_canonical(m.SurfaceStatusUnavailable, encoded), unavailable
        )
        self.assertIn(
            "reason", schema_for_request(m.SurfaceStatusUnavailable)["properties"]
        )
        self.assertIsNone(m.SurfaceStatusUnavailable("owner read failed").surface)
        with self.assertRaises(ValueError):
            m.SurfaceStatusUnavailable("")

    def test_status_counts_are_non_negative(self) -> None:
        m.SurfaceStatus(
            subject=m.SurfaceStatusSubject(KEY),
            unexamined=0,
            unexamined_limited=False,
        )
        with self.assertRaises(ValueError):
            m.SurfaceStatus(
                subject=m.SurfaceStatusSubject(KEY),
                unexamined=0,
                unexamined_limited=False,
                stale=-1,
            )
        with self.assertRaises(ValueError):
            m.SurfaceStatus(
                subject=m.SurfaceStatusSubject(KEY),
                unexamined=0,
                unexamined_limited=False,
                current=True,
            )


class AnswerCarrierTest(unittest.TestCase):
    def test_answer_requires_current_content_and_matching_status(self) -> None:
        m.Answer(
            surface=KEY,
            conclusions=(REF,),
            status=status(),
            functional_pyramid=FP_UNCONFIGURED,
        )
        with self.assertRaises(ValueError):
            m.Answer(
                surface=KEY,
                conclusions=(),
                status=status(),
                functional_pyramid=FP_UNCONFIGURED,
            )
        with self.assertRaises(ValueError):
            m.Answer(
                surface=KEY,
                conclusions=(REF,),
                status=status(FILE_KEY),
                functional_pyramid=FP_UNCONFIGURED,
            )

    def test_gap_reasons_are_exhaustive(self) -> None:
        self.assertEqual(
            {reason.value for reason in m.GapReason},
            {
                "invalidated",
                "unverifiable",
                "pending_curation",
                "unassessed",
                "disputed",
            },
        )
        m.Gap(
            surface=KEY,
            status=status(),
            functional_pyramid=FP_UNCONFIGURED,
            reason=m.GapReason.UNASSESSED,
            recovery="record supported understanding for this surface",
        )
        with self.assertRaises(ValueError):
            m.Gap(
                surface=KEY,
                status=status(),
                functional_pyramid=FP_UNCONFIGURED,
                reason=m.GapReason.UNASSESSED,
                recovery="",
            )

    def test_ambiguity_requires_distinct_candidates(self) -> None:
        service = m.SurfaceReference(kind=KEY.kind, locator=KEY.locator)
        file = m.SurfaceReference(kind=FILE_KEY.kind, locator=FILE_KEY.locator)
        m.AmbiguousSurface(
            reference="billing",
            candidates=(service, file),
            missing_decision="choose granularity",
        )
        with self.assertRaises(ValueError):
            m.AmbiguousSurface(
                reference="billing",
                candidates=(service,),
                missing_decision="choose granularity",
            )
        with self.assertRaises(ValueError):
            m.AmbiguousSurface(
                reference="billing",
                candidates=(service, service),
                missing_decision="choose granularity",
            )

    def test_unavailable_and_rejected_are_actionable(self) -> None:
        m.Unavailable(operation="ask", failure="store down", recovery="retry")
        with self.assertRaises(ValueError):
            m.Unavailable(operation="ask", failure="", recovery="retry")
        m.Rejected(
            identity="repo/req-1",
            required_action="use a new request id",
            cause_kind=m.RejectionCauseKind.VALIDATION,
            cause="duplicate request id",
        )
        with self.assertRaises(ValueError):
            m.Rejected(
                identity="",
                required_action="retry",
                cause_kind=m.RejectionCauseKind.VALIDATION,
                cause="bad identity",
            )
        with self.assertRaises(ValueError):
            m.Rejected(
                identity="repo/req-1",
                required_action="retry",
                cause_kind=m.RejectionCauseKind.VALIDATION,
                cause="",
            )
        with self.assertRaises(ValueError):
            m.Rejected(
                identity="repo/req-1",
                required_action="retry",
                cause_kind=m.RejectionCauseKind.VERSION_CONFLICT,
                cause="stale version",
                current_version=0,
            )
        with self.assertRaises(ValueError):
            m.Rejected(
                identity="repo/req-1",
                required_action="retry",
                cause_kind=m.RejectionCauseKind.SURFACE_CONFLICT,
                cause="stale boundary",
                current_boundary_version=0,
            )


class ChangeCarrierTest(unittest.TestCase):
    def test_changed_surface_requires_reasons(self) -> None:
        changed = m.ChangedSurface(surface=KEY, reasons=(m.ChangeReason.CONTAINMENT,))
        self.assertEqual(changed.reasons, (m.ChangeReason.CONTAINMENT,))
        self.assertEqual(changed.conclusions, ())
        with self.assertRaises(ValueError):
            m.ChangedSurface(surface=KEY, reasons=())
        with self.assertRaises(ValueError):
            m.ChangedSurface(
                surface=KEY,
                reasons=(m.ChangeReason.DIRECT, m.ChangeReason.DIRECT),
            )

    def test_changed_cannot_claim_unaffected(self) -> None:
        changed = m.Changed(
            surfaces=(m.ChangedSurface(KEY, (m.ChangeReason.DIRECT,)),),
        )
        canonical = m.to_canonical(changed)
        self.assertNotIn("unaffected", canonical)
        with self.assertRaises((TypeError, ValueError)):
            m.from_canonical(m.Changed, {**canonical, "unaffected": []})

    def test_result_unions_are_closed(self) -> None:
        ask = set(typing.get_args(m.AskResult))
        record = set(typing.get_args(m.RecordResult))
        reconsider = set(typing.get_args(m.ReconsiderResult))
        # The ask union follows lifecycle contract §4.1 as amended by the
        # 2026-11-28 scope remediation: no EvidencePage and no effect-family
        # restart result. Effect families belong to record/reconsider only.
        self.assertEqual(
            ask,
            {
                m.ResultPage,
                m.SurfaceSetResult,
                m.Answer,
                m.Gap,
                m.AmbiguousSurface,
                m.RetrievedUnderstanding,
                m.RetrievedReceipt,
                m.RetrievedFunctionalPyramidReceipt,
                m.FunctionalPyramidStatus,
                m.FunctionalPyramidView,
                m.FunctionalPyramidParticipation,
                m.FunctionalPyramidUnavailable,
                m.FunctionalPyramidCandidate,
                m.PendingCuration,
                m.Rejected,
                m.Unavailable,
            },
        )
        self.assertEqual(
            record,
            {
                m.UnderstandingRecorded,
                m.VerificationRecorded,
                m.SurfaceDeclared,
                m.FunctionalPyramidRecorded,
                m.AcceptedDetailUnavailable,
                m.Rejected,
                m.Unavailable,
            },
        )
        self.assertEqual(
            reconsider,
            {
                m.Changed,
                m.Challenged,
                m.AcceptedDetailUnavailable,
                m.Rejected,
                m.Unavailable,
            },
        )
