"""Answer composition and document view (FD-23–FD-29)."""

from __future__ import annotations

import asyncio
import contextlib
import datetime
import hashlib
import pathlib
import tempfile
import unittest
from unittest import mock

from span.core import model as m
from span.core.recording import RecordingValidationError, create_challenge
from span.shell.filesystem_evidence import FilesystemEvidenceSource
from span.service.answer import AnswerService
from span.service.functional_pyramid import FunctionalPyramidService
from span.service.understand import UnderstandService
from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY, encoded_size
from span.service.continuation import ContinuationService
from span.service.cancellation import cancellation_scope
from span.service.evidence import EvidenceService
from span.service.ordinary_delivery import collections, result_kind
from span.service.support import SupportService
from span.shell.sqlite_store.functional_pyramid import (
    FunctionalPyramidInstallationStore,
)
from span.shell.sqlite_store.lifecycle import LifecycleStore
from tests.support.functional_pyramid import functional_pyramid_view

NOW = datetime.datetime(2026, 11, 1, 12, 0, tzinfo=datetime.timezone.utc)
RETENTION = m.LifecycleRetention(
    context_lifetime=datetime.timedelta(hours=1),
    replay_retention=datetime.timedelta(hours=4),
)
CONTEXT_ID = m.InvestigationContextId("ctx-1")
PAGED_SOURCE = "line\n" * 400
PAGED_RESPONSE_BUDGET = len(PAGED_SOURCE.encode("utf-8")) - 1


def _basis() -> m.SemanticBasis:
    return m.SemanticBasis(
        derivation=m.DerivationKind.EXPLICIT_EVIDENCE,
        summary="read",
        input_refs=(),
    )


def _unconfigured_orientation(
    _repository_id: str,
    _surface: m.SurfaceKey,
    _scope: m.EvidenceScope | None,
) -> m.FunctionalPyramidParticipation:
    return m.FunctionalPyramidParticipation(
        m.FunctionalPyramidParticipationState.UNCONFIGURED
    )


def _continuation(tmp: str, filename: str = "install.db") -> ContinuationService:
    """The one durable bound-delivery owner over a fresh installation store."""
    state = FunctionalPyramidInstallationStore.create(
        pathlib.Path(tmp) / filename, retention=RETENTION
    )
    return ContinuationService(state, lambda: NOW)


class AnswerServiceTest(unittest.TestCase):
    def test_accepted_encoding_failure_preserves_receipt_identity(self) -> None:
        from unittest.mock import patch

        service = _continuation(self._tmp.name, "accepted-encoding.db")
        selector = m.ReceiptRetrievalSelector("repo-1", "committed")
        result = m.UnderstandingRecorded(
            receipt_selector=selector,
            committed_at=NOW,
            understanding_id=m.UnderstandingId("u-committed"),
            version=m.UnderstandingVersionNumber(1),
            surface=m.SurfaceKey("repo-1", m.SurfaceKind.FILE, "src/a.py"),
            revision_effects=(),
            challenge_dispositions=(),
            dependent_effects=(),
            reestablishment_contexts=(),
        )
        with (
            patch(
                "span.service.continuation.encoded_size",
                side_effect=RuntimeError("encoding"),
            ),
            self.assertLogs("span.service.continuation", level="ERROR") as logs,
        ):
            outcome = service.initial_accepted(result, PAGED_RESPONSE_BUDGET)
        self.assertIn("encoding", "\n".join(logs.output))
        assert isinstance(outcome, m.AcceptedDetailUnavailable)
        self.assertEqual(outcome.receipt_selector, selector)
        self.assertEqual(outcome.committed_at, NOW)

    def test_blocked_completed_change_retains_first_position(self) -> None:
        path = pathlib.Path(self._tmp.name) / "blocked.db"
        state = FunctionalPyramidInstallationStore.create(path, retention=RETENTION)
        self.addCleanup(state.close)
        service = ContinuationService(state, lambda: NOW)
        ref = m.ConclusionRevisionRef(
            m.UnderstandingId("u-blocked"),
            m.ConclusionId("c-blocked"),
            m.ConclusionRevisionNumber(1),
        )
        key = m.SurfaceKey("repo-1", m.SurfaceKind.FILE, "src/a.py")
        reasons = (m.ChangeReason.DIRECT,)
        result = m.Changed(
            reestablishment_contexts=(m.InvestigationContextRef("repo-1", CONTEXT_ID),),
            surfaces=(
                m.ChangedSurface(
                    key,
                    reasons,
                    (
                        m.ChangedConclusion(
                            ref,
                            m.UnderstandingVersionNumber(1),
                            reasons,
                            m.SupportUnavailable("x" * 10000),
                        ),
                    ),
                ),
            ),
        )
        blocked = service.initial_completed(result, PAGED_RESPONSE_BUDGET)
        assert isinstance(blocked, m.Unavailable)
        self.assertIn(ref.label, blocked.failure)
        cursor = blocked.recovery.split("continuation=", 1)[1]
        bound = service.load(cursor)
        again = service.resume_effect(bound, result, PAGED_RESPONSE_BUDGET)
        assert isinstance(again, m.Unavailable)
        self.assertIn(ref.label, again.failure)
        self.assertEqual(service.load(cursor), bound)
        resolved = m.Changed(
            surfaces=(
                m.ChangedSurface(
                    key,
                    reasons,
                    (
                        m.EffectDisposition(
                            ref,
                            reasons,
                            m.EffectDispositionState.WITHDRAWN,
                            "withdrawn",
                        ),
                    ),
                ),
            ),
        )
        page = service.resume_effect(bound, resolved, PAGED_RESPONSE_BUDGET)
        assert isinstance(page, m.ResultPage)
        self.assertIsNone(page.continuation)
        self.assertEqual(page.parts[0].items, resolved.surfaces)

        from dataclasses import replace
        from span.service.ids import server_cursor_id, server_selection_id

        surfaces = []
        for label, surface, count in (
            ("short", resolved.surfaces[0], 4),
            ("large", result.surfaces[0], 3),
        ):
            item = surface.conclusions[0]
            conclusions = tuple(
                replace(
                    item, ref=replace(ref, conclusion_id=m.ConclusionId(f"{label}-{i}"))
                )
                for i in range(count)
            )
            surfaces.append(replace(surface, conclusions=conclusions))
        first, second = surfaces
        first = replace(first, surface=replace(key, locator="src/" + "p" * 4000))
        complete = replace(result, surfaces=(first, second))
        expected = m.Changed(
            surfaces=(first,),
            selection_id=server_selection_id(),
            continuation=server_cursor_id(),
            omitted=("affected_surfaces: 3 remaining selected items",),
            truncated=True,
        )
        fitted = service.initial_completed(complete, encoded_size(expected))
        assert isinstance(fitted, m.Changed)
        self.assertEqual(fitted.surfaces, expected.surfaces)
        self.assertEqual(fitted.omitted, expected.omitted)
        self.assertLessEqual(encoded_size(fitted), encoded_size(expected))

    def test_blocker_identity_larger_than_budget_preserves_exact_cursor(self) -> None:
        from span.service.bounds import encoded_size

        state = FunctionalPyramidInstallationStore.create(
            pathlib.Path(self._tmp.name) / "large-identity.db", retention=RETENTION
        )
        self.addCleanup(state.close)
        service = ContinuationService(state, lambda: NOW)
        ref = m.ConclusionRevisionRef(
            m.UnderstandingId("u-long"),
            m.ConclusionId("c" * (PAGED_RESPONSE_BUDGET + 1)),
            m.ConclusionRevisionNumber(1),
        )
        key = m.SurfaceKey("repo-1", m.SurfaceKind.FILE, "src/a.py")
        reasons = (m.ChangeReason.DIRECT,)
        result = m.Changed(
            surfaces=(
                m.ChangedSurface(
                    key,
                    reasons,
                    (
                        m.EffectDisposition(
                            ref,
                            reasons,
                            m.EffectDispositionState.WITHDRAWN,
                            "withdrawn",
                        ),
                    ),
                ),
            ),
        )
        blocked = service.initial_completed(result, PAGED_RESPONSE_BUDGET)
        assert isinstance(blocked, m.Unavailable)
        self.assertLessEqual(encoded_size(blocked), PAGED_RESPONSE_BUDGET)
        cursor = blocked.recovery.split("continuation=", 1)[1]
        bound = service.load(cursor)
        binding = bound[0].binding
        assert isinstance(binding, m.CompletedChangeBinding)
        self.assertEqual(binding.surfaces[0].effects[0].ref, ref)
        rejection = service.stale(bound[0])
        self.assertIn("existing continuation", rejection.required_action)
        self.assertNotIn("original obtain", rejection.required_action)
        replay = service.resume_effect(bound, result, PAGED_RESPONSE_BUDGET)
        assert isinstance(replay, m.Unavailable)
        self.assertLessEqual(encoded_size(replay), PAGED_RESPONSE_BUDGET)
        self.assertEqual(service.load(cursor), bound)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = pathlib.Path(self._tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "src").mkdir()
        (self.root / "src/a.py").write_text("a\n", encoding="utf-8")
        self.store = LifecycleStore(
            pathlib.Path(self._tmp.name) / "lifecycle.db",
            retention=RETENTION,
            clock=lambda: NOW,
        )
        self.addCleanup(self.store.close)
        self.store.register_repository("repo-1", str(self.root))
        self.store.put_context(
            m.InvestigationContext(
                context_id=CONTEXT_ID,
                repository_id="repo-1",
                request_id=m.RequestId("req-1"),
                binding_digest=m.ContentDigest("sha256:request"),
                origin=m.ContextOrigin.EVIDENCE_ONLY,
                state=m.ContextState.LIVE,
                scope=m.EvidenceScope(),
                created_at=NOW,
                expires_at=NOW + RETENTION.context_lifetime,
            )
        )
        self.evidence = FilesystemEvidenceSource("repo-1", self.root)
        self.support = SupportService(
            store=self.store,
            evidence=self.evidence,
            authority=self.store,
            clock=lambda: NOW,
        )
        self.service = AnswerService(
            store=self.store,
            support=self.support,
            understand=UnderstandService(store=self.store, support=self.support),
            evidence=EvidenceService(store=self.store, evidence=self.evidence),
            functional_pyramid=mock.MagicMock(
                spec=FunctionalPyramidService, orientation=_unconfigured_orientation
            ),
            continuation=_continuation(self._tmp.name),
        )
        self._observation("obs-a", "src/a.py")
        self._create("u-a", "src/a.py", "What does A do?")

    def _observation(self, observation_id: str, locator: str) -> None:
        data = (self.root / locator).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        self.store.put_source_observation(
            m.SourceObservation(
                observation_id=m.SourceObservationId(observation_id),
                repository_id="repo-1",
                evidence=m.EvidenceRef(
                    evidence_id=m.EvidenceId(f"ev-{locator}"),
                    repository_id="repo-1",
                    source_kind=m.EvidenceSourceKind.SOURCE_CODE,
                    locator=locator,
                    revision_or_fingerprint=digest,
                ),
                content_digest=m.ContentDigest(f"sha256:{digest}"),
                captured_at=NOW,
                total_lines=1,
                whole_file=True,
            )
        )

    def _create(
        self,
        understanding_id: str,
        locator: str,
        question: str,
        *,
        conclusions: int = 1,
        curate: bool = True,
        observation_id: str = "obs-a",
        statement: str | None = None,
        request_id: str | None = None,
        premise: m.ConclusionRevisionRef | None = None,
        surface: m.SurfaceKey | None = None,
    ) -> None:
        dependency = (
            m.PremiseSupport(premise=premise)
            if premise is not None
            else m.SourceSupport(observation_id=m.SourceObservationId(observation_id))
        )
        self.store.record_understanding(
            m.CreateUnderstandingCommand(
                identity=m.RecordingIdentity(
                    repository_id="repo-1",
                    request_id=m.RequestId(request_id or f"req-{understanding_id}"),
                    context_id=CONTEXT_ID,
                ),
                surface=surface or m.SurfaceKey("repo-1", m.SurfaceKind.FILE, locator),
                target=m.ExplicitTarget(
                    question=question,
                    scope=m.EvidenceScope(paths=(locator,)),
                ),
                conclusions=tuple(
                    m.ProposedConclusion(
                        conclusion_id=m.ConclusionId(f"c-{index}"),
                        statement=statement or f"A does X number {index}.",
                        assertion_nature=m.AssertionNature.DESCRIPTIVE,
                        scope=m.EvidenceScope(paths=(locator,)),
                        support=(dependency,),
                        basis=_basis(),
                    )
                    for index in range(1, conclusions + 1)
                ),
            ),
            understanding_id=m.UnderstandingId(understanding_id),
        )
        if curate:
            self._curate(understanding_id)

    def _curate(self, understanding_id: str, *, request_id: str | None = None) -> None:
        understanding = self.store.get_understanding(understanding_id)
        version = self.store.get_version(
            understanding_id,
            understanding.current_version.value,
        )
        self.store.record_understanding(
            m.UpdateUnderstandingCommand(
                identity=m.RecordingIdentity(
                    repository_id="repo-1",
                    request_id=m.RequestId(
                        request_id
                        or f"curate-{understanding_id}-{version.version.value}"
                    ),
                    context_id=CONTEXT_ID,
                ),
                understanding_id=m.UnderstandingId(understanding_id),
                expected_version=version.version,
                curate=tuple(
                    m.CurateConclusion(
                        conclusion_id=ref.conclusion_id,
                        reasoning="reviewed for shared reuse",
                    )
                    for ref in version.conclusions
                ),
                provenance="test-reviewer",
            )
        )

    def _service(
        self,
        max_bytes: int,
        *,
        max_results: int = 50,
        store: LifecycleStore | None = None,
        support: SupportService | None = None,
    ) -> AnswerService:
        selected_store = self.store if store is None else store
        selected_support = self.support if support is None else support
        bounds = m.QueryBounds(
            max_results=max_results,
            max_depth=2,
            max_subjects=8,
            max_evidence_units=24,
            max_evidence_bytes=max_bytes,
            max_candidate_claims=64,
            max_candidate_relationships=64,
        )
        return AnswerService(
            store=selected_store,
            support=selected_support,
            understand=UnderstandService(
                store=selected_store, support=selected_support
            ),
            evidence=EvidenceService(store=selected_store, evidence=self.evidence),
            policy=m.ServiceBoundsPolicy(
                default_query_bounds=bounds,
                maximum_query_bounds=bounds,
                hook_fast_bounds=bounds,
                max_response_bytes=max_bytes,
            ),
            functional_pyramid=mock.MagicMock(
                spec=FunctionalPyramidService, orientation=_unconfigured_orientation
            ),
            continuation=_continuation(self._tmp.name),
        )

    def _ask(self, reference: str, question: str | None, request_id: str = "req-ask"):
        del question, request_id
        return self.service.ask(
            m.AskRequest(
                repository_id="repo-1",
                reference=reference,
            )
        )

    def _governing_view(self, count: int) -> m.FunctionalPyramidView:
        placements = tuple(
            m.FunctionalPyramidPlacementView(
                document_repository_id="repo-1",
                layer=m.FunctionalPyramidLayer.P0,
                document=m.FunctionalPyramidPath(
                    "repo-1", f"docs/foundation-{index}.md"
                ),
                coverage=(
                    m.FunctionalPyramidCoverageView(
                        declaring_repository_id="repo-1",
                        scope=m.FunctionalPyramidPath("repo-1", "."),
                        excluded_subtrees=(),
                    ),
                ),
            )
            for index in range(count)
        )
        return m.FunctionalPyramidView(
            pyramid_id=m.FunctionalPyramidId("fp"),
            version=m.FunctionalPyramidVersion(1),
            status=m.FunctionalPyramidRouteStatus.RESOLVED,
            semantic_scope=m.EvidenceScope(paths=("src/c.py",)),
            placements=placements,
            declared_layers=(m.FunctionalPyramidLayer.P0,),
            absent_layers=tuple(
                layer
                for layer in m.FunctionalPyramidLayer
                if layer is not m.FunctionalPyramidLayer.P0
            ),
        )

    def test_oversized_governing_view_is_truncated_not_refused(self) -> None:
        (self.root / "src/c.py").write_text("c\n", encoding="utf-8")
        view = self._governing_view(1200)

        def orientation(
            _repository_id: str,
            _surface: m.SurfaceKey,
            _scope: m.EvidenceScope | None,
        ) -> m.FunctionalPyramidView:
            return view

        service = AnswerService(
            store=self.store,
            support=self.support,
            understand=UnderstandService(store=self.store, support=self.support),
            evidence=EvidenceService(store=self.store, evidence=self.evidence),
            functional_pyramid=mock.MagicMock(
                spec=FunctionalPyramidService, orientation=orientation
            ),
            continuation=self.service._continuation,
        )
        result = service.ask(m.AskRequest(repository_id="repo-1", reference="src/c.py"))
        self.assertIsInstance(result, m.Gap)
        self.assertTrue(result.truncated)
        self.assertIsInstance(result.functional_pyramid, m.FunctionalPyramidView)
        governing = result.functional_pyramid
        assert isinstance(governing, m.FunctionalPyramidView)
        self.assertTrue(governing.truncated)
        self.assertTrue(governing.omitted)
        self.assertLess(len(governing.placements), len(view.placements))
        self.assertEqual(governing.unresolved, ())

    def test_declared_surface_status_counts_unexamined_members(self) -> None:
        (self.root / "src/b.py").write_text("b\n", encoding="utf-8")
        service_surface = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.SERVICE, locator="svc"
        )
        self.store.put_surface(
            m.Surface(
                key=service_surface,
                boundary=m.SurfaceBoundary(paths=("src",)),
            )
        )
        self._create_on_surface("u-svc", service_surface, "What does the service do?")
        result = self._ask("svc", None)
        assert isinstance(result, m.Answer)
        self.assertEqual(result.status.unexamined, 1)
        self.assertTrue(result.status.unexamined_limited)
        self.assertEqual(
            tuple(item.surface.locator for item in result.status.descendants),
            ("src/a.py",),
        )
        self.assertEqual(result.status.descendants[0].current, 1)

    def test_descendant_status_is_reported_separately(self) -> None:
        parent = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.DOMAIN, locator="domain"
        )
        child = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.SERVICE, locator="svc"
        )
        self.store.put_surface(
            m.Surface(
                key=parent,
                boundary=m.SurfaceBoundary(paths=("src",)),
            )
        )
        self.store.put_surface(
            m.Surface(
                key=child,
                boundary=m.SurfaceBoundary(paths=("src",)),
                parent=parent,
            )
        )
        for key, understanding_id in ((parent, "u-domain"), (child, "u-child")):
            self._create_on_surface(
                understanding_id, key, f"What does {key.locator} do?"
            )
        result = self._ask("domain", None)
        assert isinstance(result, m.Answer)
        self.assertEqual(len(result.status.descendants), 1)
        self.assertEqual(result.status.descendants[0].surface, child)
        self.assertEqual(result.status.current, 1)
        self.assertEqual(result.status.descendants[0].current, 1)
        exact = self._ask_exact_question(
            "What does domain do?", m.SurfaceReference(m.SurfaceKind.DOMAIN, "domain")
        )
        assert isinstance(exact, m.Answer)
        self.assertEqual(exact.status.current, 1)
        self.assertEqual(exact.status.descendants, ())
        self.assertIsNone(exact.status.unexamined)

    def test_descendant_stale_ref_is_not_merged_into_parent(self) -> None:
        (self.root / "src/b.py").write_text("b\n", encoding="utf-8")
        self._observation("obs-b", "src/b.py")
        parent = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.DOMAIN, locator="domain"
        )
        child = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.SERVICE, locator="svc"
        )
        self.store.put_surface(
            m.Surface(key=parent, boundary=m.SurfaceBoundary(paths=("src",)))
        )
        self.store.put_surface(
            m.Surface(
                key=child,
                boundary=m.SurfaceBoundary(paths=("src",)),
                parent=parent,
            )
        )
        self._create_on_surface("u-domain", parent, "What does domain do?")
        self._create_siblings(
            "u-child-stale", child, "What does svc do?", "req-child-stale"
        )
        (self.root / "src/b.py").write_text("changed\n", encoding="utf-8")
        result = self._ask("domain", None)
        assert isinstance(result, m.Answer)
        self.assertEqual(result.status.stale, 0)
        self.assertEqual(result.status.stale_refs, ())
        self.assertEqual(len(result.status.descendants), 1)
        child_status = result.status.descendants[0]
        self.assertEqual(child_status.surface, child)
        self.assertEqual(child_status.stale, 1)
        self.assertFalse(hasattr(child_status, "stale_refs"))
        child_result = self._ask("svc", None)
        assert isinstance(child_result, m.Answer)
        self.assertEqual(
            child_result.status.stale_refs[0].ref.conclusion_id.value, "c-2"
        )

    def _admit_range(self, start: int, end: int) -> m.SourceObservationId:
        evidence = EvidenceService(
            store=self.store, evidence=self.evidence, clock=lambda: NOW
        )
        admission = evidence.admit(
            self.store.get_context(CONTEXT_ID.value),
            (m.EvidenceRequest("src/a.py", ranges=(m.SourceRange(start, end),)),),
            DEFAULT_SERVICE_BOUNDS_POLICY.default_query_bounds,
        )
        return next(
            item.observation_id
            for item in admission
            if isinstance(item, m.AdmittedEvidence)
        )

    def test_ranged_support_ignores_an_unrelated_edit(self) -> None:
        (self.root / "src/a.py").write_text("one\ntwo\nthree\n", encoding="utf-8")
        observation = self._admit_range(1, 2)
        self._create(
            "u-range",
            "src/a.py",
            "What are the first two lines?",
            observation_id=observation.value,
            statement="The first two lines are one and two.",
            request_id="req-range",
        )
        first = self._ask("src/a.py", "What are the first two lines?")
        self.assertIsInstance(first, m.Answer)
        (self.root / "src/a.py").write_text("one\ntwo\nchanged\n", encoding="utf-8")
        after_unrelated = self._ask("src/a.py", "What are the first two lines?")
        self.assertIsInstance(after_unrelated, m.Answer)
        (self.root / "src/a.py").write_text("changed\ntwo\nchanged\n", encoding="utf-8")
        after_range = self._ask("src/a.py", "What are the first two lines?")
        assert isinstance(after_range, m.Gap)
        self.assertEqual(after_range.reason, m.GapReason.INVALIDATED)

    def test_unbound_range_falls_back_to_the_whole_file(self) -> None:
        (self.root / "src/a.py").write_text("one\ntwo\nthree\n", encoding="utf-8")
        observation = self._admit_range(2, 3)
        self._create(
            "u-unbound",
            "src/a.py",
            "What are the last two lines?",
            observation_id=observation.value,
            statement="The last two lines are two and three.",
            request_id="req-unbound",
        )
        # The range can no longer bind; the whole file still matches.
        (self.root / "src/a.py").write_text("one\ntwo\n", encoding="utf-8")
        unbound = self._ask("src/a.py", "What are the last two lines?")
        assert isinstance(unbound, m.Gap)
        self.assertEqual(unbound.reason, m.GapReason.INVALIDATED)
        (self.root / "src/a.py").write_text("zero\ntwo\n", encoding="utf-8")
        changed = self._ask("src/a.py", "What are the last two lines?")
        self.assertIsInstance(changed, m.Gap)

    def test_legacy_ranged_row_is_validated_against_the_whole_file(self) -> None:
        path = self.root / "src/a.py"
        path.write_text("one\ntwo\nthree\n", encoding="utf-8")
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        self.store.put_source_observation(
            m.SourceObservation(
                observation_id=m.SourceObservationId("obs-legacy"),
                repository_id="repo-1",
                evidence=m.EvidenceRef(
                    evidence_id=m.EvidenceId("ev-legacy"),
                    repository_id="repo-1",
                    source_kind=m.EvidenceSourceKind.SOURCE_CODE,
                    locator="src/a.py",
                    revision_or_fingerprint=digest,
                ),
                content_digest=m.ContentDigest(f"sha256:{digest}"),
                captured_at=NOW,
                total_lines=3,
                delivered_ranges=(m.SourceRange(1, 2),),
                whole_file=False,
            )
        )
        self._create(
            "u-legacy",
            "src/a.py",
            "What are the first two lines?",
            observation_id="obs-legacy",
            statement="The first two lines are one and two.",
            request_id="req-legacy",
        )
        path.write_text("one\ntwo\nchanged\n", encoding="utf-8")
        result = self._ask("src/a.py", "What are the first two lines?")
        assert isinstance(result, m.Gap)
        self.assertEqual(result.reason, m.GapReason.INVALIDATED)

    def test_current_content_is_an_answer(self) -> None:
        result = self._ask("src/a.py", "What does A do?")
        assert isinstance(result, m.Answer)
        self.assertEqual(
            sum(len(group.conclusions) for group in result.groups),
            1,
        )
        self.assertEqual(result.status.current, 1)

    def test_current_capture_is_pending_until_curated(self) -> None:
        from unittest import mock

        path = self.root / "src/pending.py"
        path.write_text("pending\n", encoding="utf-8")
        self._observation("obs-pending", "src/pending.py")
        self._create(
            "u-pending",
            "src/pending.py",
            "What does pending do?",
            curate=False,
            observation_id="obs-pending",
        )
        request = m.AskRequest(
            selector=m.CurrentUnderstandingSelector("repo-1", "u-pending")
        )
        with mock.patch.object(self.store, "list_understandings", side_effect=OSError):
            captured = self.service.ask(request)
        assert isinstance(captured, m.Gap)
        self.assertIs(captured.reason, m.GapReason.PENDING_CURATION)
        self.assertEqual(captured.status.current, 0)
        self.assertEqual(captured.status.pending, 1)
        self.assertEqual(
            captured.status.pending_refs[0].ref.understanding_id.value,
            "u-pending",
        )

        with mock.patch.object(
            self.store, "list_verification_runs", side_effect=OSError
        ):
            self.assertEqual(self.service.ask(request), captured)
            surface_gap = self._ask("src/pending.py", None)
            assert isinstance(surface_gap, m.Gap)
            self.assertIs(surface_gap.reason, m.GapReason.PENDING_CURATION)

        self._curate("u-pending")
        with mock.patch.object(self.store, "list_understandings", side_effect=OSError):
            curated = self.service.ask(request)
        assert isinstance(curated, m.Answer)
        self.assertEqual(curated.status.current, 1)
        self.assertEqual(curated.status.pending, 0)
        self.assertEqual(len(curated.conclusions), 1)
        with (
            mock.patch.object(
                self.store, "list_verification_runs", side_effect=OSError
            ),
            self.assertRaises(OSError),
        ):
            self.service.ask(request)

    def test_mixed_curated_and_captured_surface_exposes_only_curated_answer(
        self,
    ) -> None:
        path = self.root / "src/mixed.py"
        path.write_text("mixed\n", encoding="utf-8")
        self._observation("obs-mixed", "src/mixed.py")
        self._create(
            "u-mixed-curated",
            "src/mixed.py",
            "What is stable?",
            observation_id="obs-mixed",
        )
        self._create(
            "u-mixed-pending",
            "src/mixed.py",
            "What still needs review?",
            curate=False,
            observation_id="obs-mixed",
        )

        result = self.service.ask(
            m.AskRequest(repository_id="repo-1", reference="src/mixed.py")
        )
        assert isinstance(result, m.Answer)
        self.assertEqual(result.status.current, 1)
        self.assertEqual(result.status.pending, 1)
        self.assertEqual(
            tuple(group.question for group in result.groups),
            ("What is stable?",),
        )

    def _challenge(
        self, identity: str, version: int, refs: tuple[m.ConclusionRevisionRef, ...]
    ) -> None:
        self.store.create_challenge(
            create_challenge(
                challenge_id=m.ChallengeId(identity),
                understanding_id=refs[0].understanding_id,
                target_version=m.UnderstandingVersionNumber(version),
                target_conclusions=refs,
                reason="reviewed disagreement",
                evidence=(),
                provenance="reviewer",
                now=NOW,
            )
        )

    def test_independent_challenges_across_selectors(self) -> None:
        locator = "src/disputed.py"
        question, owner = "What remains reusable?", "u-mixed"
        (self.root / locator).write_text("review\n", encoding="utf-8")
        self._observation("obs-review", locator)
        self._create(
            owner, locator, question, conclusions=3, observation_id="obs-review"
        )
        target, sibling, eligible = self.store.get_version(owner, 2).conclusions
        premise = sibling
        unrelated = self.store.get_version("u-a", 2).conclusions[0]
        dependent_refs = set()
        for name in ("u-direct-premise", "u-transitive-premise"):
            self._create(name, "src/a.py", name, premise=premise)
            premise = self.store.get_version(name, 2).conclusions[0]
            dependent_refs.add(premise)

        def check_premises(disputed: bool) -> None:
            answer = self._ask("src/a.py", None)
            assert isinstance(answer, m.Answer)
            views = [view for group in answer.groups for view in group.conclusions]
            self.assertEqual({view.ref for view in views}, dependent_refs | {unrelated})
            for view in views:
                self.assertIs(view.support.state, m.SupportState.CURRENT)
                if disputed and view.ref in dependent_refs:
                    self.assertIn(
                        "challenge first;", " ".join(view.support.limitations)
                    )
                else:
                    self.assertEqual(view.support.limitations, ())

        check_premises(False)
        for identity, version, refs in (
            ("first", 1, (target, sibling)),
            ("second", 2, (target,)),
            ("third", 2, (target,)),
        ):
            self._challenge(identity, version, refs)

        def read() -> tuple[m.Answer, ...]:
            results = (
                self._ask(locator, None),
                self._ask_exact_question(
                    question, m.SurfaceReference(m.SurfaceKind.FILE, locator)
                ),
                self.service.ask(
                    m.AskRequest(
                        selector=m.CurrentUnderstandingSelector("repo-1", owner)
                    )
                ),
            )
            for result in results:
                assert isinstance(result, m.Answer)
            return tuple(result for result in results if isinstance(result, m.Answer))

        coordinates = tuple(
            m.ChallengeTargetRef(
                m.ChallengeId(identity), m.UnderstandingVersionNumber(v)
            )
            for identity, v in (("first", 1), ("second", 2), ("third", 2))
        )
        for answer in read():
            self.assertEqual((answer.status.current, answer.status.disputed), (1, 2))
            self.assertEqual(
                {item.ref: set(item.challenges) for item in answer.status.pending_refs},
                {target: set(coordinates), sibling: {coordinates[0]}},
            )
            refs = {item.ref for item in answer.conclusions}
            refs.update(
                item.ref for group in answer.groups for item in group.conclusions
            )
            self.assertEqual(refs, {eligible})
        check_premises(True)
        self.store.record_understanding(
            m.UpdateUnderstandingCommand(
                identity=m.RecordingIdentity(
                    repository_id="repo-1",
                    context_id=CONTEXT_ID,
                    request_id=m.RequestId("settle-first"),
                ),
                understanding_id=target.understanding_id,
                expected_version=m.UnderstandingVersionNumber(2),
                challenge_dispositions=(
                    m.ResolvedChallengeDisposition(
                        m.ChallengeId("first"),
                        m.ChallengeRevision(1),
                        "review complete",
                    ),
                ),
            )
        )
        for answer in read():
            self.assertEqual((answer.status.current, answer.status.disputed), (2, 1))
            (pending,) = answer.status.pending_refs
            self.assertEqual(pending.ref, target)
            self.assertTrue(pending.curated)
            self.assertEqual(set(pending.challenges), set(coordinates[1:]))
        self.assertEqual(
            self.store.get_version(owner, 3).conclusions, (target, sibling, eligible)
        )
        check_premises(False)

        # Captured and stale siblings coexist with eligible and disputed ones
        # in the same selected understanding, not just in another group.
        stale_path = self.root / "src/stale-support.py"
        stale_path.write_text("before\n", encoding="utf-8")
        self._observation("obs-stale-support", "src/stale-support.py")
        self.store.record_understanding(
            m.UpdateUnderstandingCommand(
                identity=m.RecordingIdentity(
                    repository_id="repo-1",
                    context_id=CONTEXT_ID,
                    request_id=m.RequestId("add-mixed-status"),
                ),
                understanding_id=target.understanding_id,
                expected_version=m.UnderstandingVersionNumber(3),
                add=tuple(
                    m.ProposedConclusion(
                        conclusion_id=m.ConclusionId(name),
                        statement=f"{name} fixture conclusion",
                        assertion_nature=m.AssertionNature.DESCRIPTIVE,
                        scope=m.EvidenceScope(paths=(locator,)),
                        support=(
                            m.SourceSupport(
                                observation_id=m.SourceObservationId(observation)
                            ),
                        ),
                        basis=_basis(),
                    )
                    for name, observation in (
                        ("captured", "obs-review"),
                        ("stale", "obs-stale-support"),
                    )
                ),
            )
        )
        captured, stale = self.store.get_version(owner, 4).conclusions[-2:]
        self._challenge("stale-dispute", 4, (stale,))
        stale_path.write_text("after\n", encoding="utf-8")
        for answer in read():
            status = answer.status
            self.assertEqual(
                (status.current, status.pending, status.stale, status.disputed),
                (2, 2, 1, 2),
            )
            self.assertEqual(
                {
                    item.ref: (item.curated, set(item.challenges))
                    for item in status.pending_refs
                },
                {target: (True, set(coordinates[1:])), captured: (False, set())},
            )
            (stale_item,) = status.stale_refs
            self.assertEqual(stale_item.ref, stale)
            self.assertEqual(
                stale_item.challenges,
                (
                    m.ChallengeTargetRef(
                        m.ChallengeId("stale-dispute"), m.UnderstandingVersionNumber(4)
                    ),
                ),
            )
            self.assertEqual(
                {item.ref for item in answer.conclusions}
                | {item.ref for group in answer.groups for item in group.conclusions},
                {sibling, eligible},
            )

        request = m.AskRequest(selector=m.CurrentUnderstandingSelector("repo-1", owner))
        full = self.service.ask(request)
        assert isinstance(full, m.Answer)
        limit = encoded_size(full) - 1
        bounded = self._service(limit)
        first = bounded.ask(request)
        assert isinstance(first, m.Answer) and first.continuation is not None
        pending_refs = list(first.status.pending_refs)
        stale_refs = list(first.status.stale_refs)
        token = first.continuation
        resumed = self._service(limit)
        while token is not None:
            page = resumed.ask(m.AskRequest(continuation=token))
            assert isinstance(page, m.ResultPage)
            self.assertLessEqual(encoded_size(page), limit)
            for part in page.parts:
                if isinstance(part, m.PendingRefsPart):
                    self.assertEqual(part.parent, full.status.subject)
                    self.assertEqual(part.start, len(pending_refs))
                    pending_refs.extend(part.items)
                elif isinstance(part, m.StaleRefsPart):
                    self.assertEqual(part.parent, full.status.subject)
                    self.assertEqual(part.start, len(stale_refs))
                    stale_refs.extend(part.items)
            token = page.continuation
        self.assertEqual(tuple(pending_refs), full.status.pending_refs)
        self.assertEqual(tuple(stale_refs), full.status.stale_refs)

        for version, statement in ((4, "A does X number 1."), (5, "A does Y.")):
            successor = m.ConclusionId(f"replacement-{version}")
            self.store.record_understanding(
                m.UpdateUnderstandingCommand(
                    identity=m.RecordingIdentity(
                        repository_id="repo-1",
                        context_id=CONTEXT_ID,
                        request_id=m.RequestId(successor.value),
                    ),
                    understanding_id=target.understanding_id,
                    expected_version=m.UnderstandingVersionNumber(version),
                    replace=(
                        m.ReplaceConclusion(
                            old=target,
                            new_conclusion_id=successor,
                            replacement_basis=_basis(),
                            statement=statement,
                            assertion_nature=m.AssertionNature.DESCRIPTIVE,
                            scope=m.EvidenceScope(paths=(locator,)),
                            support=(
                                m.SourceSupport(m.SourceObservationId("obs-review")),
                            ),
                            basis=_basis(),
                        ),
                    ),
                )
            )
            target = next(
                ref
                for ref in self.store.get_version(owner, version + 1).conclusions
                if ref.conclusion_id == successor
            )
            for answer in read():
                pending = next(
                    item for item in answer.status.pending_refs if item.ref == target
                )
                self.assertFalse(pending.curated)
                self.assertEqual(
                    set(pending.challenges),
                    set(coordinates[1:]) if version == 4 else set(),
                )
                self.assertEqual(answer.status.disputed, 2 if version == 4 else 1)

    def test_noncurrent_capture_is_stale_not_pending(self) -> None:
        path = self.root / "src/stale-capture.py"
        path.write_text("before\n", encoding="utf-8")
        self._observation("obs-stale-capture", "src/stale-capture.py")
        self._create(
            "u-stale-capture",
            "src/stale-capture.py",
            "What did this file do?",
            curate=False,
            observation_id="obs-stale-capture",
        )
        path.write_text("after\n", encoding="utf-8")

        result = self.service.ask(
            m.AskRequest(
                selector=m.CurrentUnderstandingSelector("repo-1", "u-stale-capture")
            )
        )
        assert isinstance(result, m.Gap)
        self.assertIs(result.reason, m.GapReason.INVALIDATED)
        self.assertEqual(result.status.pending, 0)
        self.assertEqual(result.status.stale, 1)
        self.assertEqual(len(result.status.stale_refs), 1)

    def test_snapshot_curation_projection_is_version_aware(self) -> None:
        path = self.root / "src/audit.py"
        path.write_text("audit\n", encoding="utf-8")
        self._observation("obs-audit", "src/audit.py")
        self._create(
            "u-audit",
            "src/audit.py",
            "What does audit do?",
            curate=False,
            observation_id="obs-audit",
        )
        self._curate("u-audit")

        before = self.service.ask(
            m.AskRequest(
                selector=m.UnderstandingSnapshotSelector(
                    repository_id="repo-1",
                    understanding_id="u-audit",
                    version=1,
                )
            )
        )
        after = self.service.ask(
            m.AskRequest(
                selector=m.UnderstandingSnapshotSelector(
                    repository_id="repo-1",
                    understanding_id="u-audit",
                    version=2,
                )
            )
        )
        self.assertIsInstance(before, m.RetrievedUnderstanding)
        self.assertIsInstance(after, m.RetrievedUnderstanding)
        assert isinstance(before, m.RetrievedUnderstanding)
        assert isinstance(after, m.RetrievedUnderstanding)
        self.assertEqual(before.curations, ())
        before_content = before.conclusions[0].content
        after_content = after.conclusions[0].content
        assert isinstance(before_content, m.SupportedAuditContent)
        assert isinstance(after_content, m.SupportedAuditContent)
        self.assertEqual(before_content.maturity, m.CurationState.CAPTURED)
        self.assertEqual(after_content.maturity, m.CurationState.CURATED)
        self.assertEqual(before.version.value, 1)
        self.assertEqual(after.version.value, 2)
        self.assertEqual(before.conclusions[0].basis, after.conclusions[0].basis)
        self.assertEqual(
            before.conclusions[0].derivation, m.DerivationKind.EXPLICIT_EVIDENCE
        )
        self.assertEqual(before.conclusions[0].summary, "read")
        self.assertEqual(len(after.curations), 1)
        self.assertEqual(after.curations[0].ref.revision.value, 1)
        self.assertEqual(after.curations[0].accepted_in_version.value, 2)

    def _capture_pages(self, names: tuple[str, ...]) -> None:
        for name in names:
            locator = f"src/{name}.py"
            (self.root / locator).write_text(f"{name}\n", encoding="utf-8")
            observation_id = f"obs-{name}"
            self._observation(observation_id, locator)
            self._create(
                f"u-{name}",
                locator,
                f"What does {name} do?",
                curate=False,
                observation_id=observation_id,
            )

    def test_pending_curation_keyset_paging_has_no_skip_or_duplicate(self) -> None:
        self._capture_pages(("page-a", "page-a-disputed", "page-a-stale", "page-b"))
        disputed = "u-page-a-disputed"
        refs = self.store.get_version(disputed, 1).conclusions
        self._challenge("pending-dispute", 1, refs)
        (self.root / "src/page-a-stale.py").write_text("changed\n")
        gap = self._ask("src/page-a-disputed.py", None)
        assert isinstance(gap, m.Gap)
        self.assertIs(gap.reason, m.GapReason.DISPUTED)
        self.assertEqual(gap.status.pending_refs[0].ref, refs[0])
        with self.assertRaisesRegex(RecordingValidationError, "unsettled challenge"):
            self._curate(disputed)
        self.assertEqual(
            self.store.get_understanding(disputed).current_version.value, 1
        )
        self.assertEqual(self.store.get_curations(disputed), ())
        service = self._service(51_133, max_results=1)

        request = m.AskRequest(selector=m.PendingCurationSelector("repo-1"))
        first = service.ask(request)
        assert isinstance(first, m.PendingCuration)
        self.assertTrue(first.truncated)
        self.assertEqual(len(first.items), 1)
        self.assertEqual(first.next_after, first.items[0].ref)

        blocked = self._service(encoded_size(first) - 1, max_results=1).ask(request)
        assert isinstance(blocked, m.Unavailable)
        self.assertIn(first.items[0].ref.label, blocked.failure)
        self.assertIn("do not advance", blocked.recovery)
        self.assertNotIn("configuration", blocked.recovery)
        self.assertEqual(first, service.ask(request))

        second = service.ask(
            m.AskRequest(
                selector=m.PendingCurationSelector(
                    repository_id="repo-1",
                    after=first.next_after,
                )
            )
        )
        self._assert_pending_pages(first, second, {"u-page-a", "u-page-b"})

    def _assert_pending_pages(
        self, first: m.PendingCuration, second: m.AskResult, expected: set[str]
    ) -> None:
        assert isinstance(second, m.PendingCuration)
        self.assertFalse(second.truncated)
        self.assertIsNone(second.next_after)
        self.assertEqual(len(second.items), 1)
        self.assertNotEqual(first.items[0].ref, second.items[0].ref)
        self.assertEqual(
            {
                first.items[0].ref.understanding_id.value,
                second.items[0].ref.understanding_id.value,
            },
            expected,
        )

    def test_pending_curation_keyset_paging_resumes_after_restart(self) -> None:
        self._capture_pages(("restart-a", "restart-b"))
        first = self._service(51_133, max_results=1).ask(
            m.AskRequest(selector=m.PendingCurationSelector(repository_id="repo-1"))
        )
        assert isinstance(first, m.PendingCuration)
        self.assertTrue(first.truncated)
        self.assertEqual(len(first.items), 1)
        cursor = first.next_after
        self.assertIsNotNone(cursor)

        self.store.close()
        reopened = LifecycleStore(
            pathlib.Path(self._tmp.name) / "lifecycle.db",
            retention=RETENTION,
            clock=lambda: NOW,
        )
        self.addCleanup(reopened.close)
        reopened_support = SupportService(
            store=reopened,
            evidence=self.evidence,
            authority=reopened,
            clock=lambda: NOW,
        )
        second = self._service(
            51_133,
            max_results=1,
            store=reopened,
            support=reopened_support,
        ).ask(
            m.AskRequest(
                selector=m.PendingCurationSelector(
                    repository_id="repo-1",
                    after=cursor,
                )
            )
        )
        self._assert_pending_pages(first, second, {"u-restart-a", "u-restart-b"})

    def test_changed_source_is_an_invalidated_gap(self) -> None:
        (self.root / "src/a.py").write_text("changed\n", encoding="utf-8")
        result = self._ask("src/a.py", "What does A do?")
        assert isinstance(result, m.Gap)
        self.assertEqual(result.reason, m.GapReason.INVALIDATED)
        self.assertEqual(len(result.historical), 1)
        historical = result.historical[0]
        self.assertEqual(historical.statement, "A does X number 1.")
        self.assertEqual(historical.understanding_version.value, 2)
        self.assertIs(historical.state, m.SupportState.REASSESSMENT_REQUIRED)
        version = self.store.get_version("u-a", 2)
        self.assertIsNotNone(
            self.store.find_curation(
                version.conclusions[0],
                as_of_version=version.version,
            )
        )
        self.assertEqual(
            [item.evidence_id.value for item in historical.evidence],
            ["ev-src/a.py"],
        )

    def _create_siblings(
        self, owner: str, surface: m.SurfaceKey, question: str, request_id: str
    ) -> None:
        self.store.record_understanding(
            m.CreateUnderstandingCommand(
                identity=m.RecordingIdentity(
                    repository_id="repo-1",
                    request_id=m.RequestId(request_id),
                    context_id=CONTEXT_ID,
                ),
                surface=surface,
                target=m.ExplicitTarget(
                    question=question,
                    scope=m.EvidenceScope(paths=("src/a.py", "src/b.py")),
                ),
                conclusions=tuple(
                    m.ProposedConclusion(
                        conclusion_id=m.ConclusionId(f"c-{index}"),
                        statement=statement,
                        assertion_nature=m.AssertionNature.DESCRIPTIVE,
                        scope=m.EvidenceScope(paths=(locator,)),
                        support=(m.SourceSupport(m.SourceObservationId(observation)),),
                        basis=_basis(),
                    )
                    for index, (statement, locator, observation) in enumerate(
                        (
                            ("A does X.", "src/a.py", "obs-a"),
                            ("B does Y.", "src/b.py", "obs-b"),
                        ),
                        1,
                    )
                ),
            ),
            understanding_id=m.UnderstandingId(owner),
        )
        self._curate(owner)

    def test_stale_sibling_is_referenced_in_status(self) -> None:
        (self.root / "src/b.py").write_text("b\n", encoding="utf-8")
        self._observation("obs-b", "src/b.py")
        self._create_siblings(
            "u-sibling",
            m.SurfaceKey("repo-1", m.SurfaceKind.FILE, "src/a.py"),
            "What else does A do?",
            "req-sibling",
        )
        (self.root / "src/b.py").write_text("changed\n", encoding="utf-8")
        result = self._ask("src/a.py", "What else does A do?", "req-sibling-ask")
        assert isinstance(result, m.Answer)
        self.assertEqual(result.status.stale, 1)
        self.assertEqual(len(result.status.stale_refs), 1)
        stale = result.status.stale_refs[0]
        self.assertEqual(stale.ref.conclusion_id.value, "c-2")
        self.assertEqual(stale.ref.understanding_id.value, "u-sibling")
        self.assertEqual(stale.understanding_version.value, 2)
        self.assertIs(stale.state, m.SupportState.REASSESSMENT_REQUIRED)
        self.assertEqual(
            sum(len(group.conclusions) for group in result.groups),
            2,
        )

    def test_document_view_gap_carries_historical_content(self) -> None:
        (self.root / "src/a.py").write_text("changed\n", encoding="utf-8")
        result = self._ask("src/a.py", None)
        assert isinstance(result, m.Gap)
        self.assertEqual(result.reason, m.GapReason.INVALIDATED)
        self.assertEqual(result.historical[0].statement, "A does X number 1.")

    def test_unknown_surface_is_unassessed(self) -> None:
        result = self._ask("src/missing.py", "What does it do?")
        assert isinstance(result, m.Gap)
        self.assertEqual(result.reason, m.GapReason.UNASSESSED)
        self.assertEqual(result.source_pointers, ())

    def test_gap_source_pointers_are_concrete_owned_files(self) -> None:
        (self.root / "src/b.py").write_text("b\n", encoding="utf-8")
        for kind, locator, expected in (
            (m.SurfaceKind.FILE, "src/b.py", ("src/b.py",)),
            (m.SurfaceKind.SYMBOL, "src/b.py::B", ("src/b.py",)),
        ):
            with self.subTest(kind=kind):
                result = self.service.ask(
                    m.AskRequest(
                        repository_id="repo-1",
                        surface=m.SurfaceReference(kind=kind, locator=locator),
                    )
                )
                assert isinstance(result, m.Gap)
                self.assertEqual(
                    result.source_pointers,
                    tuple(m.EvidenceRequest(path) for path in expected),
                )

        for name, boundary, expected in (
            ("directory-svc", m.SurfaceBoundary(paths=("src",)), ()),
            (
                "mixed-svc",
                m.SurfaceBoundary(
                    paths=("src", "src/b.py"),
                    symbols=("src/b.py::B",),
                ),
                ("src/b.py",),
            ),
        ):
            with self.subTest(boundary=boundary):
                key = m.SurfaceKey("repo-1", m.SurfaceKind.SERVICE, name)
                self.store.put_surface(m.Surface(key=key, boundary=boundary))
                result = self._ask_exact_question(
                    "What does the service do?",
                    m.SurfaceReference(key.kind, key.locator),
                )
                assert isinstance(result, m.Gap)
                self.assertEqual(
                    result.source_pointers,
                    tuple(m.EvidenceRequest(path) for path in expected),
                )

    def test_unknown_current_understanding_selector_is_rejected(self) -> None:
        selector = m.CurrentUnderstandingSelector("repo-1", "u:missing")
        with self.assertRaises(RecordingValidationError):
            self.service.ask(m.AskRequest(selector=selector))

    def _ask_exact_question(
        self,
        question: str,
        surface: m.SurfaceReference | None = None,
    ) -> m.AskResult:
        reference = surface or m.SurfaceReference(m.SurfaceKind.FILE, "src/a.py")
        return self.service.ask(
            m.AskRequest(
                selector=m.RecordedQuestionSelector(
                    repository_id="repo-1", surface=reference, question=question
                )
            )
        )

    def test_exact_question_loads_its_surface_only(self) -> None:
        self._create("u-b", "src/b.py", "What does A do?")
        with mock.patch.object(
            self.store, "list_understandings", wraps=self.store.list_understandings
        ) as read:
            result = self._ask_exact_question("What does A do?")
        assert isinstance(result, m.Answer)
        self.assertEqual(result.status.current, 1)
        read.assert_called_once_with(
            "repo-1", surface=m.SurfaceKey("repo-1", m.SurfaceKind.FILE, "src/a.py")
        )

    def test_exact_question_status_excludes_unrelated_capture(self) -> None:
        self._create("u-unrelated", "src/a.py", "Another question?", curate=False)
        result = self._ask_exact_question("What does A do?")
        assert isinstance(result, m.Answer)
        self.assertEqual(result.status.current, 1)
        self.assertEqual(result.status.pending, 0)
        self.assertEqual(result.status.pending_refs, ())
        self.assertEqual(result.status.descendants, ())
        self.assertIsNone(result.status.unexamined)
        self.assertIsInstance(result.status.subject, m.QuestionStatusSubject)

    def test_exact_question_without_membership_is_unassessed(self) -> None:
        result = self._ask_exact_question("What else?")
        assert isinstance(result, m.Gap)
        self.assertEqual(result.reason, m.GapReason.UNASSESSED)
        self.assertEqual(result.missing, ("What else?",))

    def test_exact_question_selector_does_not_paraphrase_match(self) -> None:
        result = self._ask_exact_question("Why does A exist?")
        assert isinstance(result, m.Gap)
        self.assertEqual(result.reason, m.GapReason.UNASSESSED)

    def test_surface_document_view_is_reuse_path(self) -> None:
        result = self._ask("src/a.py", None)
        assert isinstance(result, m.Answer)
        self.assertEqual(
            [group.question for group in result.groups],
            ["What does A do?"],
        )

    def test_verification_run_appears_only_on_its_scope(self) -> None:
        verification_context = m.InvestigationContextId("ctx-ver")
        self.store.put_context(
            m.InvestigationContext(
                context_id=verification_context,
                repository_id="repo-1",
                request_id=m.RequestId("req-ver"),
                binding_digest=m.ContentDigest("sha256:ver"),
                origin=m.ContextOrigin.EVIDENCE_ONLY,
                state=m.ContextState.LIVE,
                scope=m.EvidenceScope(),
                created_at=NOW,
                expires_at=NOW + RETENTION.context_lifetime,
            )
        )
        self.store.record_verification(
            m.RecordVerificationCommand(
                identity=m.RecordingIdentity(
                    repository_id="repo-1",
                    request_id=m.RequestId("req-ver"),
                    context_id=verification_context,
                ),
                run=m.ProposedVerificationRun(
                    repository_id="repo-1",
                    scope=m.VerificationScope(
                        description="a only",
                        scope=m.EvidenceScope(paths=("src/a.py",)),
                    ),
                    observations=(m.SourceObservationId("obs-a"),),
                    command="python3 -m unittest",
                    scenario=None,
                    outcome=m.VerificationOutcome.PASS,
                    observed_at=NOW,
                    observer="test",
                ),
            )
        )
        on_scope = self._ask("src/a.py", "What does A do?")
        assert isinstance(on_scope, m.Answer)
        self.assertEqual(len(on_scope.verification), 1)

        (self.root / "src/b.py").write_text("b\n", encoding="utf-8")
        self._observation("obs-b", "src/b.py")
        self._create("u-b", "src/b.py", "What does B do?")
        off_scope = self._ask("src/b.py", "What does B do?", "req-ask-b")
        assert isinstance(off_scope, m.Answer)
        self.assertEqual(off_scope.verification, ())

    def _record_verification_paths(
        self,
        request_id: str,
        paths: tuple[str, ...],
        *,
        description: str | None = None,
        observed_at: datetime.datetime = NOW,
        environment_limitations: tuple[str, ...] = (),
        outcome: m.VerificationOutcome = m.VerificationOutcome.PASS,
    ) -> m.RecordReceipt:
        verification_context = m.InvestigationContextId(f"ctx-{request_id}")
        self.store.put_context(
            m.InvestigationContext(
                context_id=verification_context,
                repository_id="repo-1",
                request_id=m.RequestId(request_id),
                binding_digest=m.ContentDigest(f"sha256:{request_id}"),
                origin=m.ContextOrigin.EVIDENCE_ONLY,
                state=m.ContextState.LIVE,
                scope=m.EvidenceScope(),
                created_at=NOW,
                expires_at=NOW + RETENTION.context_lifetime,
            )
        )
        return self.store.record_verification(
            m.RecordVerificationCommand(
                identity=m.RecordingIdentity(
                    repository_id="repo-1",
                    request_id=m.RequestId(request_id),
                    context_id=verification_context,
                ),
                run=m.ProposedVerificationRun(
                    repository_id="repo-1",
                    scope=m.VerificationScope(
                        description=description or request_id,
                        scope=m.EvidenceScope(paths=paths),
                    ),
                    observations=(m.SourceObservationId("obs-a"),),
                    command="python3 -m unittest",
                    scenario=None,
                    outcome=outcome,
                    observed_at=observed_at,
                    observer="test",
                    environment_limitations=environment_limitations,
                ),
            )
        )

    def _create_on_surface(
        self, understanding_id: str, surface: m.SurfaceKey, question: str
    ) -> None:
        self._create(
            understanding_id,
            "src/a.py",
            question,
            statement="A does X.",
            surface=surface,
        )

    def test_multi_file_run_is_visible_on_each_file(self) -> None:
        (self.root / "src/b.py").write_text("b\n", encoding="utf-8")
        self._observation("obs-b", "src/b.py")
        self._create("u-b", "src/b.py", "What does B do?")
        self._record_verification_paths("req-multi", ("src/a.py", "src/b.py"))
        for reference, question, request_id in (
            ("src/a.py", "What does A do?", "req-ask-a"),
            ("src/b.py", "What does B do?", "req-ask-b"),
        ):
            result = self._ask(reference, question, request_id)
            assert isinstance(result, m.Answer)
            self.assertEqual(len(result.verification), 1, reference)

    def test_one_file_run_is_not_visible_on_a_broader_service(self) -> None:
        service_key = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.SERVICE, locator="svc"
        )
        self.store.put_surface(
            m.Surface(key=service_key, boundary=m.SurfaceBoundary(paths=("src",)))
        )
        self._create_on_surface("u-svc", service_key, "What does S do?")
        self._record_verification_paths("req-one", ("src/a.py",))
        result = self.service.ask(
            m.AskRequest(
                repository_id="repo-1",
                surface=m.SurfaceReference(kind=m.SurfaceKind.SERVICE, locator="svc"),
            )
        )
        assert isinstance(result, m.Answer)
        self.assertEqual(result.verification, ())

    def test_cold_governed_path_returns_gap_with_governing_view(self) -> None:
        seen: list[m.EvidenceScope] = []

        def orientation(
            repository_id: str,
            surface: m.SurfaceKey,
            semantic_scope: m.EvidenceScope,
        ) -> m.FunctionalPyramidView:
            self.assertEqual(repository_id, "repo-1")
            self.assertEqual(surface.locator, "src/missing.py")
            seen.append(semantic_scope)
            return functional_pyramid_view(
                semantic_scope,
                pyramid_id="fp-cold",
            )

        service = AnswerService(
            store=self.store,
            support=self.support,
            understand=UnderstandService(store=self.store, support=self.support),
            evidence=EvidenceService(store=self.store, evidence=self.evidence),
            functional_pyramid=mock.MagicMock(
                spec=FunctionalPyramidService, orientation=orientation
            ),
        )
        before = self.store.list_understandings("repo-1")

        result = service.ask(
            m.AskRequest(repository_id="repo-1", reference="src/missing.py")
        )

        assert isinstance(result, m.Gap)
        self.assertEqual(result.reason, m.GapReason.UNASSESSED)
        self.assertIsInstance(result.functional_pyramid, m.FunctionalPyramidView)
        self.assertEqual(
            seen,
            [m.EvidenceScope(paths=("src/missing.py",))],
        )
        self.assertEqual(self.store.list_understandings("repo-1"), before)

    def test_mixed_answer_excludes_noncurrent_normative_conclusion(self) -> None:
        self.store.record_understanding(
            m.CreateUnderstandingCommand(
                identity=m.RecordingIdentity(
                    repository_id="repo-1",
                    request_id=m.RequestId("req-u-normative"),
                    context_id=CONTEXT_ID,
                ),
                surface=m.SurfaceKey(
                    repository_id="repo-1",
                    kind=m.SurfaceKind.FILE,
                    locator="src/a.py",
                ),
                target=m.ExplicitTarget(
                    question="What governs A?",
                    scope=m.EvidenceScope(paths=("src/a.py",)),
                ),
                conclusions=(
                    m.ProposedConclusion(
                        conclusion_id=m.ConclusionId("c-normative"),
                        statement="A conforms to the governing route.",
                        assertion_nature=m.AssertionNature.NORMATIVE,
                        scope=m.EvidenceScope(paths=("src/a.py",)),
                        support=(
                            m.SourceSupport(
                                observation_id=m.SourceObservationId("obs-a")
                            ),
                            m.FunctionalRouteSupport(
                                repository_id="repo-1",
                                pyramid_id=m.FunctionalPyramidId("fp-mixed"),
                                semantic_scope=m.EvidenceScope(paths=("src/a.py",)),
                                route_identity=m.FunctionalRouteIdentity(
                                    "route-unresolved"
                                ),
                            ),
                        ),
                        basis=_basis(),
                    ),
                ),
            ),
            understanding_id=m.UnderstandingId("u-normative"),
        )

        def unresolved(scope: m.EvidenceScope) -> m.FunctionalPyramidView:
            return functional_pyramid_view(
                scope,
                pyramid_id="fp-mixed",
                status=m.FunctionalPyramidRouteStatus.UNRESOLVED,
            )

        support = SupportService(
            store=self.store,
            evidence=self.evidence,
            authority=self.store,
            functional_route_resolver=lambda dependency, _surface: (
                unresolved(dependency.semantic_scope),
                None,
            ),
        )
        service = AnswerService(
            store=self.store,
            support=support,
            understand=UnderstandService(store=self.store, support=support),
            evidence=EvidenceService(store=self.store, evidence=self.evidence),
            functional_pyramid=mock.MagicMock(
                spec=FunctionalPyramidService,
                orientation=lambda _repository_id, _surface, scope: unresolved(scope),
            ),
        )

        result = service.ask(m.AskRequest(repository_id="repo-1", reference="src/a.py"))

        assert isinstance(result, m.Answer)
        statements = tuple(
            conclusion.statement
            for group in result.groups
            for conclusion in group.conclusions
        )
        self.assertIn("A does X number 1.", statements)
        self.assertNotIn("A conforms to the governing route.", statements)
        assert isinstance(result.functional_pyramid, m.FunctionalPyramidView)
        self.assertEqual(
            result.functional_pyramid.status,
            m.FunctionalPyramidRouteStatus.UNRESOLVED,
        )

    def test_descriptive_answer_survives_unresolved_governing_route(self) -> None:
        def orientation(
            repository_id: str,
            surface: m.SurfaceKey,
            semantic_scope: m.EvidenceScope,
        ) -> m.FunctionalPyramidView:
            self.assertEqual(repository_id, "repo-1")
            self.assertEqual(surface.locator, "src/a.py")
            return functional_pyramid_view(
                semantic_scope,
                pyramid_id="fp-mixed",
                status=m.FunctionalPyramidRouteStatus.UNRESOLVED,
            )

        service = AnswerService(
            store=self.store,
            support=self.support,
            understand=UnderstandService(store=self.store, support=self.support),
            evidence=EvidenceService(store=self.store, evidence=self.evidence),
            functional_pyramid=mock.MagicMock(
                spec=FunctionalPyramidService, orientation=orientation
            ),
        )

        result = service.ask(m.AskRequest(repository_id="repo-1", reference="src/a.py"))

        assert isinstance(result, m.Answer)
        self.assertEqual(
            result.groups[0].conclusions[0].statement, "A does X number 1."
        )
        assert isinstance(result.functional_pyramid, m.FunctionalPyramidView)
        self.assertEqual(
            result.functional_pyramid.status,
            m.FunctionalPyramidRouteStatus.UNRESOLVED,
        )

    def test_declared_symbol_boundary_is_exact_functional_pyramid_scope(self) -> None:
        seen: list[m.EvidenceScope] = []

        def orientation(
            repository_id: str,
            surface: m.SurfaceKey,
            semantic_scope: m.EvidenceScope,
        ) -> m.FunctionalPyramidParticipation:
            self.assertEqual(repository_id, "repo-1")
            self.assertEqual(surface.kind, m.SurfaceKind.SERVICE)
            seen.append(semantic_scope)
            return m.FunctionalPyramidParticipation(
                m.FunctionalPyramidParticipationState.EXCLUDED
            )

        service_key = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.SERVICE, locator="symbol-svc"
        )
        self.store.put_surface(
            m.Surface(
                key=service_key,
                boundary=m.SurfaceBoundary(symbols=("src/a.py::A",)),
            )
        )
        service = AnswerService(
            store=self.store,
            support=self.support,
            understand=UnderstandService(store=self.store, support=self.support),
            evidence=EvidenceService(store=self.store, evidence=self.evidence),
            functional_pyramid=mock.MagicMock(
                spec=FunctionalPyramidService, orientation=orientation
            ),
        )

        result = service.ask(
            m.AskRequest(
                repository_id="repo-1",
                surface=m.SurfaceReference(
                    kind=m.SurfaceKind.SERVICE, locator="symbol-svc"
                ),
            )
        )

        assert isinstance(result, m.Gap)
        self.assertEqual(result.source_pointers, (m.EvidenceRequest("src/a.py"),))
        self.assertEqual(
            seen,
            [m.EvidenceScope(paths=("src/a.py::A",))],
        )

    def test_service_wide_run_is_visible_on_service_and_files(self) -> None:
        service_key = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.SERVICE, locator="svc"
        )
        self.store.put_surface(
            m.Surface(key=service_key, boundary=m.SurfaceBoundary(paths=("src",)))
        )
        self._create_on_surface("u-svc", service_key, "What does S do?")
        self._record_verification_paths("req-service", ("src",))
        service_result = self.service.ask(
            m.AskRequest(
                repository_id="repo-1",
                surface=m.SurfaceReference(kind=m.SurfaceKind.SERVICE, locator="svc"),
            )
        )
        assert isinstance(service_result, m.Answer)
        self.assertEqual(len(service_result.verification), 1)
        file_result = self.service.ask(
            m.AskRequest(
                repository_id="repo-1",
                surface=m.SurfaceReference(kind=m.SurfaceKind.FILE, locator="src/a.py"),
            )
        )
        assert isinstance(file_result, m.Answer)
        self.assertEqual(len(file_result.verification), 1)

    def test_directory_scoped_run_covers_files_under_it(self) -> None:
        self._record_verification_paths("req-dir", ("src",))
        result = self._ask("src/a.py", "What does A do?", "req-dir-ask")
        assert isinstance(result, m.Answer)
        self.assertEqual(len(result.verification), 1)

    def _repeat_verifications(
        self, requests: tuple[str, ...], description: str = "Repeated scope"
    ) -> None:
        for age, request in enumerate(requests):
            self._record_verification_paths(
                request,
                ("src/a.py",),
                description=description,
                observed_at=NOW - datetime.timedelta(minutes=age),
            )

    def test_repeated_verification_is_selected_by_relevance(self) -> None:
        self._repeat_verifications(
            ("repeated-a", "repeated-b"), "Same verification scope"
        )
        result = self._ask("src/a.py", None)
        assert isinstance(result, m.Answer)
        self.assertEqual(len(result.verification), 1)
        self.assertEqual(result.verification[0].facts.observed_at, NOW)

    def test_verification_history_is_recoverable_through_bound_result_page(
        self,
    ) -> None:
        """FD-28 history is delivered, not discarded, through one ResultPage."""
        self._repeat_verifications(
            ("history-a", "history-b"), "Same verification scope"
        )
        answer = self._ask("src/a.py", None)
        assert isinstance(answer, m.Answer)
        self.assertEqual(len(answer.verification), 1)
        self.assertTrue(answer.continuation)
        page = self.service.ask(m.AskRequest(continuation=answer.continuation))
        self.assertIsInstance(page, m.ResultPage)
        self.assertEqual(page.result_kind, m.ResultKind.ANSWER)
        self.assertEqual(len(page.parts), 1)
        part = page.parts[0]
        self.assertIsInstance(part, m.VerificationHistoryPart)
        self.assertEqual(part.total, 1)
        self.assertTrue(part.items)
        continuation = self.service._continuation
        assert continuation is not None and answer.continuation is not None
        selection, _ = continuation.load(answer.continuation)
        assert isinstance(selection.binding, m.OrdinaryReadBinding)
        self.assertEqual(
            part.items[0].facts.run_id, selection.binding.history_run_ids[0]
        )
        token = page.continuation
        while token is not None:
            following = self.service.ask(m.AskRequest(continuation=token))
            assert isinstance(following, m.ResultPage)
            self.assertNotIsInstance(following.parts[0], m.VerificationHistoryPart)
            token = following.continuation

    def test_verification_history_later_position_delivers_only_suffix(self) -> None:
        self._repeat_verifications(tuple(f"suffix-{age}" for age in range(4)))
        answer = self._ask("src/a.py", None)
        assert isinstance(answer, m.Answer)
        assert answer.continuation is not None
        continuation = self.service._continuation
        assert continuation is not None
        selected, initial = continuation.load(answer.continuation)
        later = m.DeliveryPosition(initial.collection, 2, initial.state_fingerprint)
        token = continuation.issue_at(selected, later)
        page = self.service.ask(m.AskRequest(continuation=token))
        assert isinstance(page, m.ResultPage)
        part = page.parts[0]
        assert isinstance(part, m.VerificationHistoryPart)
        self.assertEqual((part.start, part.total, len(part.items)), (2, 3, 1))
        token = page.continuation
        while token is not None:
            following = self.service.ask(m.AskRequest(continuation=token))
            assert isinstance(following, m.ResultPage)
            self.assertNotIsInstance(following.parts[0], m.VerificationHistoryPart)
            page = following
            token = following.continuation
        self.assertFalse(page.truncated)
        self.assertEqual(page.omitted, ())

    def test_verification_history_rejects_changed_selection(self) -> None:
        self._repeat_verifications(("original-0", "original-1"))
        answer = self._ask("src/a.py", None)
        assert isinstance(answer, m.Answer)
        assert answer.continuation is not None
        self._record_verification_paths(
            "newer",
            ("src/a.py",),
            description="Repeated scope",
            observed_at=NOW + datetime.timedelta(minutes=1),
        )
        with self.assertRaises(RecordingValidationError):
            self.service.ask(m.AskRequest(continuation=answer.continuation))

    def test_addressed_history_binds_original_selection_and_rechecks_owner(
        self,
    ) -> None:
        from unittest.mock import Mock, patch

        self._repeat_verifications(("addressed-history-0", "addressed-history-1"))
        origin = m.AskRequest(repository_id="parent", reference="child/src/a.py")
        normalized = m.AskRequest(
            repository_id="repo-1",
            surface=m.SurfaceReference(m.SurfaceKind.FILE, "src/a.py"),
        )
        addressing = Mock()
        addressing.obtain.return_value = normalized
        with patch.object(self.service, "_addressing", addressing):
            initial = self.service.ask(normalized, original_selection=origin)
            assert isinstance(initial, m.Answer)
            assert initial.continuation is not None
            assert self.service._continuation is not None
            selection, _ = self.service._continuation.load(initial.continuation)
            assert isinstance(selection.binding, m.OrdinaryReadBinding)
            self.assertEqual(selection.binding.request, origin)
            self.assertEqual(selection.binding.repository_id, "repo-1")
            request = m.AskRequest(continuation=initial.continuation)
            self.assertIsInstance(self.service.ask(request), m.ResultPage)
            addressing.obtain.assert_called_once_with(origin)
            addressing.obtain.return_value = origin
            with self.assertRaises(RecordingValidationError):
                self.service.ask(request)

    def test_verification_history_ignores_unrelated_growth_and_live_clock(self) -> None:
        self._repeat_verifications(("stable-history-0", "stable-history-1"))
        answer = self._ask("src/a.py", None)
        assert isinstance(answer, m.Answer)
        assert answer.continuation is not None
        request = m.AskRequest(continuation=answer.continuation)
        before = self.service.ask(request)
        assert isinstance(before, m.ResultPage)
        self._record_verification_paths("unrelated-growth", ("src/b.py",))
        self.support._clock = lambda: NOW + datetime.timedelta(minutes=1)
        after = self.service.ask(request)
        assert isinstance(after, m.ResultPage)
        self.assertEqual(before.parts, after.parts)
        self.assertEqual(before.omitted, after.omitted)

    def test_verification_retains_current_failure_alongside_later_pass(self) -> None:
        failure = self._record_verification_paths(
            "current-failure",
            ("src/a.py",),
            description="Same scenario",
            observed_at=NOW - datetime.timedelta(minutes=1),
            outcome=m.VerificationOutcome.FAIL,
        )
        success = self._record_verification_paths(
            "later-pass",
            ("src/a.py",),
            description="Same scenario",
        )
        answer = self._ask("src/a.py", None)
        assert isinstance(answer, m.Answer)
        self.assertEqual(
            tuple(view.facts.run_id for view in answer.verification),
            (success.verification_run_ids[0], failure.verification_run_ids[0]),
        )
        self.assertIsNone(answer.continuation)

    def test_verification_selection_order_is_deterministic(self) -> None:
        first = self._record_verification_paths("req-order-a", ("src/a.py",))
        second = self._record_verification_paths("req-order-b", ("src/a.py",))
        result = self._ask("src/a.py", "What does A do?", "req-order-ask")
        assert isinstance(result, m.Answer)
        expected = [
            first.verification_run_ids[0].value,
            second.verification_run_ids[0].value,
        ]
        self.assertEqual(
            [view.facts.run_id.value for view in result.verification],
            expected,
        )

    def test_symbol_run_matches_through_containing_file(self) -> None:
        symbol_key = m.SurfaceKey(
            repository_id="repo-1",
            kind=m.SurfaceKind.SYMBOL,
            locator="src/a.py::A",
        )
        self._create_on_surface("u-sym", symbol_key, "What is A?")
        self._record_verification_paths("req-sym", ("src/a.py",))
        result = self.service.ask(
            m.AskRequest(
                repository_id="repo-1",
                surface=m.SurfaceReference(
                    kind=m.SurfaceKind.SYMBOL, locator="src/a.py::A"
                ),
            )
        )
        assert isinstance(result, m.Answer)
        self.assertEqual(len(result.verification), 1)

    def test_symbol_without_a_file_prefix_is_excluded(self) -> None:
        symbol_key = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.SYMBOL, locator="Money"
        )
        self._create_on_surface("u-money", symbol_key, "What is Money?")
        self._record_verification_paths("req-money", ("Money",))
        result = self.service.ask(
            m.AskRequest(
                repository_id="repo-1",
                surface=m.SurfaceReference(kind=m.SurfaceKind.SYMBOL, locator="Money"),
            )
        )
        assert isinstance(result, m.Answer)
        self.assertEqual(result.verification, ())

    def test_multiple_granularities_are_ambiguous(self) -> None:
        self.store.put_surface(
            m.Surface(
                key=m.SurfaceKey(
                    repository_id="repo-1",
                    kind=m.SurfaceKind.SERVICE,
                    locator="svc",
                ),
                boundary=m.SurfaceBoundary(paths=("src",)),
            )
        )
        result = self._ask("src/a.py", "What does A do?")
        assert isinstance(result, m.AmbiguousSurface)
        self.assertIn(m.SurfaceKind.SERVICE, [item.kind for item in result.candidates])

    def test_oversized_answer_states_every_omission(self) -> None:
        (self.root / "src/b.py").write_text("b\n", encoding="utf-8")
        self._observation("obs-b", "src/b.py")
        self._create(
            "u-wide",
            "src/b.py",
            "What does B do?",
            conclusions=14,
            observation_id="obs-b",
            request_id="req-wide",
        )
        result = self._service(3_000).ask(
            m.AskRequest(
                repository_id="repo-1",
                reference="src/b.py",
            )
        )
        assert isinstance(result, m.Answer)
        self.assertTrue(result.truncated)
        self.assertTrue(result.omitted)
        self.assertTrue(result.groups)
        self.assertTrue(result.groups[0].conclusions)
        self.assertIsNotNone(result.continuation)

    def test_enriched_status_and_gap_fit_the_default_budget(self) -> None:
        from span.service.answer import _encoded_size

        limit = DEFAULT_SERVICE_BOUNDS_POLICY.max_response_bytes
        refs = tuple(
            m.StaleConclusionRef(
                ref=m.ConclusionRevisionRef(
                    understanding_id=m.UnderstandingId("u-1"),
                    conclusion_id=m.ConclusionId(f"c-{index}"),
                    revision=m.ConclusionRevisionNumber(1),
                ),
                understanding_version=m.UnderstandingVersionNumber(1),
                state=m.SupportState.REASSESSMENT_REQUIRED,
            )
            for index in range(100)
        )
        status = m.SurfaceStatus(
            subject=m.SurfaceStatusSubject(
                m.SurfaceKey(
                    repository_id="repo-1", kind=m.SurfaceKind.FILE, locator="src/a.py"
                )
            ),
            unexamined=0,
            unexamined_limited=False,
            current=1,
            stale=len(refs),
            stale_refs=refs,
        )
        self.assertLessEqual(_encoded_size(status), limit)
        historical = m.HistoricalConclusion(
            ref=refs[0].ref,
            understanding_version=refs[0].understanding_version,
            statement="A does X.",
            state=m.SupportState.REASSESSMENT_REQUIRED,
            evidence=(
                m.EvidenceRef(
                    evidence_id=m.EvidenceId("ev-src/a.py"),
                    repository_id="repo-1",
                    source_kind=m.EvidenceSourceKind.SOURCE_CODE,
                    locator="src/a.py",
                ),
            ),
        )
        gap = m.Gap(
            surface=status.surface,
            status=status,
            functional_pyramid=m.FunctionalPyramidParticipation(
                m.FunctionalPyramidParticipationState.UNCONFIGURED
            ),
            reason=m.GapReason.INVALIDATED,
            recovery="re-read the cited evidence, then record against the current revision",
            historical=(historical,),
        )
        self.assertLessEqual(_encoded_size(gap), limit)

    def test_truncated_gap_preserves_nested_evidence_position(self) -> None:
        from span.service.answer import _encoded_size, _read_fingerprint

        surface = m.SurfaceKey(
            repository_id="repo-1", kind=m.SurfaceKind.FILE, locator="src/a.py"
        )
        historical = m.HistoricalConclusion(
            ref=m.ConclusionRevisionRef(
                understanding_id=m.UnderstandingId("u-1"),
                conclusion_id=m.ConclusionId("c-1"),
                revision=m.ConclusionRevisionNumber(1),
            ),
            understanding_version=m.UnderstandingVersionNumber(1),
            statement="A does X.",
            state=m.SupportState.REASSESSMENT_REQUIRED,
            evidence=(
                m.EvidenceRef(
                    evidence_id=m.EvidenceId("ev-src/a.py"),
                    repository_id="repo-1",
                    source_kind=m.EvidenceSourceKind.SOURCE_CODE,
                    locator="src/" + "nested/" * 80 + "a.py",
                ),
            ),
        )
        gap = m.Gap(
            surface=surface,
            status=m.SurfaceStatus(
                subject=m.SurfaceStatusSubject(surface),
                unexamined=0,
                unexamined_limited=False,
            ),
            functional_pyramid=m.FunctionalPyramidParticipation(
                m.FunctionalPyramidParticipationState.UNCONFIGURED
            ),
            reason=m.GapReason.INVALIDATED,
            recovery="base recovery",
            historical=(historical,),
        )
        service = self._service(_encoded_size(gap) - 1)
        result = service._fit(
            m.AskRequest(repository_id="repo-1", reference="src/a.py"), gap
        )
        assert isinstance(result, m.Gap) and result.continuation is not None
        delivery = service._continuation
        assert delivery is not None
        bound = delivery.load(result.continuation)
        self.assertEqual(bound[1].parent, historical.ref)
        page = delivery.resume_ordinary(
            bound, gap, (), _read_fingerprint(gap, ()), _encoded_size(gap) - 1
        )
        assert isinstance(page, m.ResultPage)
        self.assertEqual(
            page.parts, (m.EvidenceRefsPart(historical.ref, 0, 1, historical.evidence),)
        )
        self.assertFalse(page.truncated)

    def test_budget_below_minimum_is_refused(self) -> None:
        result = self._service(10).ask(
            m.AskRequest(
                repository_id="repo-1",
                reference="src/a.py",
            )
        )
        assert isinstance(result, m.Unavailable)
        self.assertIn("budget", result.failure)
        self.assertTrue(result.recovery)

    def _ordered(self, *paths: str) -> m.AskRequest:
        return m.AskRequest(
            selector=m.SurfaceSetSelector(
                "repo-1",
                tuple(m.SurfaceReference(m.SurfaceKind.FILE, path) for path in paths),
            )
        )

    def test_surface_set_preserves_pure_ordinary_outcomes(self) -> None:
        paths = ("src/a.py", "src/missing.py", "src/a.py")
        expected = [
            self.service.ask(
                m.AskRequest(
                    repository_id="repo-1",
                    surface=m.SurfaceReference(m.SurfaceKind.FILE, path),
                )
            )
            for path in paths
        ]
        self.assertIsInstance(expected[0], m.Answer)
        self.assertIsInstance(expected[1], m.Gap)
        for length in (1, 3):
            result = self.service.ask(self._ordered(*paths[:length]))
            assert isinstance(result, m.SurfaceSetResult)
            self.assertEqual(result.total, length)
            self.assertIsNone(result.continuation)
            self.assertEqual([item.index for item in result.items], list(range(length)))
            self.assertEqual([item.result for item in result.items], expected[:length])
            self.assertEqual(
                m.from_canonical(m.SurfaceSetResult, m.to_canonical(result)), result
            )

    def test_surface_set_cancellation_exits_shared_observation(self) -> None:
        events = []

        @contextlib.contextmanager
        def observe():
            events.append("enter")
            try:
                yield
            finally:
                events.append("exit")

        request = self._ordered("src/a.py", "src/missing.py")
        with (
            mock.patch.object(
                self.service._functional_pyramid, "route_observation", observe
            ),
            mock.patch.object(
                self.service, "read_surface", wraps=self.service.read_surface
            ) as calls,
        ):
            with (
                cancellation_scope(lambda: calls.call_count > 0),
                self.assertRaises(asyncio.CancelledError),
            ):
                self.service.ask(request)
            calls.assert_called_once()
            self.assertEqual(events, ["enter", "exit"])
            self.assertIsInstance(self.service.ask(request), m.SurfaceSetResult)
            self.assertEqual(events, ["enter", "exit"] * 2)

    def test_surface_set_scans_current_scopes_once_per_owner_per_call(self) -> None:
        request = self._ordered("missing.py", "src/other.py")
        with mock.patch.object(
            self.store,
            "current_revision_scopes",
            wraps=self.store.current_revision_scopes,
        ) as scopes:
            for count in (1, 2):
                result = self.service.ask(request)
                assert isinstance(result, m.SurfaceSetResult)
                self.assertTrue(
                    all(isinstance(item.result, m.Gap) for item in result.items)
                )
                self.assertEqual(scopes.call_args_list, [mock.call("repo-1")] * count)

    def test_surface_set_indivisible_answer_blocks_at_same_position(self) -> None:
        path = self.root / "src/b.py"
        path.write_text("b\n", encoding="utf-8")
        self._observation("obs-b", "src/b.py")
        self._create(
            "u-b",
            "src/b.py",
            "One large answer?",
            observation_id="obs-b",
            statement="x" * 8000,
        )
        service = self._service(5000)
        first = service.ask(self._ordered("first.py", "src/b.py", "last.py"))
        assert isinstance(first, m.SurfaceSetResult) and first.continuation
        self.assertEqual([item.index for item in first.items], [0])
        request = m.AskRequest(continuation=first.continuation)
        blocked = service.ask(request)
        self.assertIsInstance(blocked, m.Unavailable)
        self.assertEqual(service.ask(request), blocked)

    def test_surface_set_shares_placements_only_within_each_fitted_page(self) -> None:
        from dataclasses import replace

        view = self._governing_view(12)
        second = view
        budget = 6400
        service = self._service(budget)
        paths = [f"src/{i}.py" for i in range(8)]

        def orientation(_repository_id, surface, scope):
            status = (
                m.FunctionalPyramidRouteStatus.UNRESOLVED
                if surface.locator == paths[1]
                else m.FunctionalPyramidRouteStatus.RESOLVED
            )
            facts = functional_pyramid_view(scope, status=status)
            selected = second if surface.locator == paths[1] else view
            return replace(
                selected,
                semantic_scope=scope,
                status=status,
                unresolved=facts.unresolved,
            )

        self.enterContext(
            mock.patch.object(service._functional_pyramid, "orientation", orientation)
        )
        expected = [
            service.ask(
                m.AskRequest(
                    repository_id="repo-1",
                    surface=m.SurfaceReference(m.SurfaceKind.FILE, path),
                )
            )
            for path in paths
        ]
        pair = service.ask(self._ordered(*paths[:2]))
        assert isinstance(pair, m.SurfaceSetResult)
        self.assertFalse(pair.truncated)
        self.assertEqual(pair.items[1].placements_from, 0)
        self.assertLessEqual(encoded_size(pair), budget)
        first = service.ask(self._ordered(*paths))
        assert isinstance(first, m.SurfaceSetResult) and first.continuation
        self.assertLessEqual(encoded_size(first), budget)
        pages = [first.items]
        token = first.continuation
        while token:
            page = service.ask(m.AskRequest(continuation=token))
            assert isinstance(page, m.ResultPage)
            self.assertLessEqual(encoded_size(page), budget)
            part = page.parts[0]
            assert isinstance(part, m.SurfaceOutcomesPart)
            pages.append(part.items)
            token = page.continuation
        self.assertGreaterEqual(len(pages[0]), 2)
        self.assertGreaterEqual(len(pages[1]), 2)
        self.assertEqual(pages[0][:2], pair.items)
        self.assertEqual(
            [item.index for items in pages for item in items], list(range(len(paths)))
        )
        for items in pages:
            owner = items[0]
            self.assertIsNone(owner.placements_from)
            self.assertEqual(owner.result, expected[owner.index])
            for item in items[1:]:
                self.assertEqual(item.placements_from, owner.index)
                actual = item.result
                self.assertEqual(actual.functional_pyramid.placements, ())
                expanded = replace(
                    actual.functional_pyramid,
                    placements=owner.result.functional_pyramid.placements,
                )
                self.assertEqual(
                    replace(actual, functional_pyramid=expanded), expected[item.index]
                )
        # A placement change behind a former reference must invalidate the cursor.
        second = self._governing_view(11)
        with self.assertRaises(RecordingValidationError):
            service.ask(m.AskRequest(continuation=first.continuation))

    def test_surface_set_resume_sizes_only_pending_positions(self) -> None:
        service = self._service(5000)
        request = self._ordered("src/a.py", *(f"{n}.py" for n in range(8)))
        first = service.ask(request)
        assert isinstance(first, m.SurfaceSetResult) and first.continuation
        resume = m.AskRequest(continuation=first.continuation)
        with mock.patch(
            "span.service.continuation.encoded_size", wraps=encoded_size
        ) as sizes:
            page = service.ask(resume)
        assert isinstance(page, m.ResultPage)
        self.assertGreater(sizes.call_count, 0)
        for call in sizes.call_args_list:
            candidate = call.args[0]
            self.assertIsInstance(candidate, m.ResultPage)
            self.assertEqual(candidate.parts[0].start, len(first.items))
        self.assertEqual(service.ask(resume).parts, page.parts)
        with mock.patch.object(
            service._continuation,
            "_clock",
            return_value=NOW + RETENTION.context_lifetime,
        ):
            with self.assertRaises(RecordingValidationError):
                service.ask(resume)
        (self.root / "src/a.py").write_text(
            "already delivered changed\n", encoding="utf-8"
        )
        with self.assertRaises(RecordingValidationError):
            service.ask(resume)

    def test_surface_set_stale_when_later_capture_is_curated(self) -> None:
        self._create("pending", "src/a.py", "Another?", curate=False)
        service = self._service(5000)
        first = service.ask(self._ordered(*("missing.py",) * 8, "src/a.py"))
        assert isinstance(first, m.SurfaceSetResult) and first.continuation
        self.assertLess(len(first.items), first.total)
        self._curate("pending")
        with self.assertRaises(RecordingValidationError):
            service.ask(m.AskRequest(continuation=first.continuation))

    def test_surface_set_history_preserves_duplicate_parents_and_rejects_drift(
        self,
    ) -> None:
        self._repeat_verifications(("first", "second"))
        result = self.service.ask(self._ordered("src/a.py", "missing.py", "src/a.py"))
        assert isinstance(result, m.SurfaceSetResult)
        token = result.continuation
        self.assertIsNotNone(token)
        self.assertEqual(
            m.from_canonical(m.SurfaceSetResult, m.to_canonical(result)), result
        )
        parents = []
        while token:
            page = self.service.ask(m.AskRequest(continuation=token))
            assert isinstance(page, m.ResultPage)
            self.assertEqual(page.result_kind, m.ResultKind.SURFACE_SET)
            for part in page.parts:
                if isinstance(part, m.SurfaceOutcomePart) and isinstance(
                    part.part, m.VerificationHistoryPart
                ):
                    parents.append(part.parent)
            token = page.continuation
        self.assertEqual(parents, [0, 2])
        (self.root / "src/a.py").write_text("changed\n", encoding="utf-8")
        with self.assertRaises(RecordingValidationError):
            self.service.ask(m.AskRequest(continuation=result.continuation))

    def test_surface_set_oversize_answer_and_gap_advance_before_next_position(
        self,
    ) -> None:
        self._create("u-many", "src/a.py", "Additional details?", conclusions=9)
        path = self.root / "src/b.py"
        path.write_text("before\n", encoding="utf-8")
        self._observation("obs-b", "src/b.py")
        self._create(
            "u-b",
            "src/b.py",
            "Past details?",
            conclusions=10,
            observation_id="obs-b",
            statement="x" * 500,
        )
        path.write_text("after\n", encoding="utf-8")
        service = self._service(6200)
        result = service.ask(
            self._ordered("src/a.py", "src/missing.py", "src/b.py", "src/last.py")
        )
        assert isinstance(result, m.SurfaceSetResult)
        self.assertTrue(result.truncated)
        self.assertLessEqual(encoded_size(result), 6200)
        self.assertEqual(len(result.items), 1)
        answer = result.items[0].result
        assert isinstance(answer, m.Answer)
        self.assertTrue(answer.groups[0].conclusions)
        self.assertIsNone(answer.continuation)
        self.assertIsNone(answer.selection_id)
        with self.assertRaises(m.CanonicalDecodeError):
            m.from_canonical(m.Answer, m.to_canonical(answer))
        token = result.continuation
        seen = []
        retained = []
        while token:
            page = service.ask(m.AskRequest(continuation=token))
            assert isinstance(page, m.ResultPage)
            self.assertLessEqual(encoded_size(page), 6200)
            self.assertEqual(m.from_canonical(m.ResultPage, m.to_canonical(page)), page)
            for part in page.parts:
                if isinstance(part, m.SurfaceOutcomePart):
                    self.assertIn(part.parent, (0, 2))
                    if isinstance(part.part, m.HistoricalPart):
                        self.assertEqual(part.parent, 2)
                        retained.extend(part.items)
                    seen.append(part.parent)
                else:
                    assert isinstance(part, m.SurfaceOutcomesPart)
                    for item in part.items:
                        if item.index == 2:
                            assert isinstance(item.result, m.Gap)
                            self.assertTrue(item.result.truncated)
                            retained.extend(item.result.historical)
                    seen.extend(item.index for item in part.items)
            token = page.continuation
        self.assertEqual(seen, sorted(seen))
        self.assertEqual(set(seen), {0, 1, 2, 3})
        self.assertEqual(len(retained), 10)
        self.assertEqual(len({item.ref for item in retained}), 10)

    def test_no_question_groups_current_content(self) -> None:
        result = self._ask("src/a.py", None)
        assert isinstance(result, m.Answer)
        self.assertEqual(len(result.groups), 1)
        self.assertEqual(result.groups[0].question, "What does A do?")

    def test_file_match_query_count_is_independent_of_unrelated_history(self) -> None:
        request = m.AskRequest(
            repository_id="repo-1",
            surface=m.SurfaceReference(m.SurfaceKind.FILE, "src/a.py"),
        )

        def lookup() -> list[str]:
            statements: list[str] = []
            self.store._connection.set_trace_callback(statements.append)
            try:
                result = self.service.ask(request)
            finally:
                self.store._connection.set_trace_callback(None)
            assert isinstance(result, m.Answer)
            self.assertEqual(result.status.current, 1)
            self.assertEqual(result.status.unexamined, 0)
            self.assertFalse(result.status.unexamined_limited)
            self.assertEqual(result.status.descendants, ())
            return statements

        baseline = lookup()
        self._capture_pages(("other", "sibling"))
        after = lookup()
        self.assertEqual(len(after), len(baseline))
        self.assertFalse(any("u-other" in statement for statement in after))

    def test_file_miss_does_not_load_repository_history(self) -> None:
        self._capture_pages(("other", "sibling"))
        request = m.AskRequest(
            repository_id="repo-1",
            surface=m.SurfaceReference(m.SurfaceKind.FILE, "src/b.py"),
        )
        with (
            mock.patch.object(
                self.store,
                "get_conclusions",
                side_effect=AssertionError("history read"),
            ),
            mock.patch.object(
                self.store, "list_understandings", wraps=self.store.list_understandings
            ) as read,
        ):
            result = self.service.ask(request)
        assert isinstance(result, m.Gap)
        self.assertEqual(result.status.unexamined, 1)
        self.assertEqual(read.call_count, 1)

    def test_file_miss_distinguishes_coverage_on_another_surface(self) -> None:
        locator = "src/b.py"
        (self.root / locator).write_text("b\n", encoding="utf-8")
        request = m.AskRequest(
            repository_id="repo-1",
            surface=m.SurfaceReference(m.SurfaceKind.FILE, locator),
        )
        before = self.service.ask(request)
        assert isinstance(before, m.Gap)
        self.assertEqual(before.status.unexamined, 1)
        owner = m.SurfaceKey("repo-1", m.SurfaceKind.SERVICE, "svc")
        self.store.put_surface(
            m.Surface(key=owner, boundary=m.SurfaceBoundary(paths=("src",)))
        )
        self._observation("obs-b", locator)
        self._create(
            "u-svc", locator, "What covers B?", surface=owner, observation_id="obs-b"
        )
        after = self.service.ask(request)
        assert isinstance(after, m.Gap)
        self.assertEqual(after.status.unexamined, 0)
        self.assertEqual(after.status.current, 0)

    def test_exact_surface_resolves_by_identity(self) -> None:
        result = self.service.ask(
            m.AskRequest(
                repository_id="repo-1",
                surface=m.SurfaceReference(kind=m.SurfaceKind.FILE, locator="src/a.py"),
            )
        )
        assert isinstance(result, m.Answer)
        self.assertEqual(result.surface.locator, "src/a.py")
        self.assertEqual(
            result.groups[0].conclusions[0].ref.understanding_id.value,
            "u-a",
        )
        self.assertEqual(
            result.groups[0].conclusions[0].statement,
            "A does X number 1.",
        )

    def test_ambiguous_reference_is_resolved_by_exact_surface(self) -> None:
        self.store.put_surface(
            m.Surface(
                key=m.SurfaceKey(
                    repository_id="repo-1",
                    kind=m.SurfaceKind.SERVICE,
                    locator="svc",
                ),
                boundary=m.SurfaceBoundary(paths=("src",)),
            )
        )
        ambiguous = self._ask("src/a.py", "What does A do?")
        assert isinstance(ambiguous, m.AmbiguousSurface)
        selected = next(
            item for item in ambiguous.candidates if item.kind is m.SurfaceKind.FILE
        )
        resolved = self.service.ask(
            m.AskRequest(
                repository_id="repo-1",
                surface=m.SurfaceReference(
                    kind=selected.kind,
                    locator=selected.locator,
                ),
            )
        )
        self.assertIsInstance(resolved, m.Answer)

    def test_snapshot_selector_returns_history_not_an_answer(self) -> None:
        result = self.service.ask(
            m.AskRequest(selector=m.UnderstandingSnapshotSelector("repo-1", "u-a", 1))
        )
        self.assertIsInstance(result, m.RetrievedUnderstanding)
        self.assertNotIsInstance(result, m.Answer)

    def test_nested_challenge_history_and_receipt_reassemble(self) -> None:
        owner = "u-many-targets"
        self._create(
            owner, "src/a.py", "Review all targets?", conclusions=32, curate=False
        )
        refs = self.store.get_version(owner, 1).conclusions
        self._challenge("many", 1, refs)
        self.store.record_understanding(
            m.UpdateUnderstandingCommand(
                identity=m.RecordingIdentity(
                    repository_id="repo-1",
                    request_id=m.RequestId("settle-many"),
                    context_id=CONTEXT_ID,
                ),
                understanding_id=m.UnderstandingId(owner),
                expected_version=m.UnderstandingVersionNumber(1),
                challenge_dispositions=(
                    m.ResolvedChallengeDisposition(
                        m.ChallengeId("many"), m.ChallengeRevision(1), "all reviewed"
                    ),
                ),
            )
        )
        resolution = self.store.get_challenge("many").resolution
        assert resolution is not None
        self.assertEqual(resolution.conclusions, refs)
        for selector in (
            m.UnderstandingSnapshotSelector("repo-1", owner, 2),
            m.ReceiptRetrievalSelector("repo-1", "settle-many"),
        ):
            self._assert_audit_reassembly(m.AskRequest(selector=selector))

    def _assert_audit_reassembly(
        self, request: m.AskRequest
    ) -> m.RetrievedUnderstanding | m.RetrievedReceipt:
        full = self.service.ask(request)
        assert isinstance(full, (m.RetrievedUnderstanding, m.RetrievedReceipt))
        self.assertFalse(full.truncated)
        expected = collections(full, ())
        service = self._service(3500)
        first = service.ask(request)
        assert isinstance(first, (m.RetrievedUnderstanding, m.RetrievedReceipt))
        self.assertTrue(first.truncated)

        def key(part: m.ResultPart):
            return type(part), getattr(part, "parent", None)

        def coordinates(parts):
            return [
                (key(part), part.start + i, item)
                for part in parts
                for i, item in enumerate(part.items)
            ]

        totals = {key(part): part.total for part in expected}
        parts = list(collections(first, ()))
        token = first.continuation
        while token is not None:
            page = service.ask(m.AskRequest(continuation=token))
            assert isinstance(page, m.ResultPage)
            self.assertEqual(page.result_kind, result_kind(full))
            self.assertEqual(page.selection_id, first.selection_id)
            self.assertLessEqual(encoded_size(page), 3500)
            self.assertEqual(service.ask(m.AskRequest(continuation=token)), page)
            for part in page.parts:
                self.assertEqual(part.total, totals[key(part)])
            parts.extend(page.parts)
            token = page.continuation
        self.assertEqual(coordinates(parts), coordinates(expected))
        return full

    def test_receipt_selector_returns_history_not_an_answer(self) -> None:
        result = self.service.ask(
            m.AskRequest(selector=m.ReceiptRetrievalSelector("repo-1", "req-u-a"))
        )
        self.assertIsInstance(result, m.RetrievedReceipt)
        self.assertNotIsInstance(result, m.Answer)
        assert isinstance(result, m.RetrievedReceipt)
        self.assertEqual(result.receipt_selector.request_id, "req-u-a")
        self.assertEqual(result.committed_at, NOW)
        effect = result.accepted_effect
        assert isinstance(effect, m.AcceptedUnderstandingReceipt)
        self.assertEqual(effect.understanding_id, m.UnderstandingId("u-a"))
        self.assertEqual(effect.version, m.UnderstandingVersionNumber(1))
        self.assertEqual(len(effect.revision_effects), 1)
        self.assertEqual(
            effect.revision_effects[0].action, m.RevisionEffectAction.CREATE
        )
        payload = m.to_canonical(result)
        self.assertNotIn("content_digest", str(payload))
        self.assertNotIn("context_id", str(payload))

    def test_verification_receipt_retains_exact_execution_without_live_support(
        self,
    ) -> None:
        receipt = self._record_verification_paths("receipt-run", ("src/a.py",))
        run = self.store.get_verification_run(receipt.verification_run_ids[0].value)
        (self.root / "src/a.py").write_text("changed\n", encoding="utf-8")
        result = self.service.ask(
            m.AskRequest(selector=m.ReceiptRetrievalSelector("repo-1", "receipt-run"))
        )
        assert isinstance(result, m.RetrievedReceipt)
        self.assertEqual(
            result.accepted_effect,
            m.AcceptedVerificationReceipt((m.verification_view(run, None),)),
        )

    def test_verification_receipt_nested_pages_reassemble_recorded_limitations(
        self,
    ) -> None:
        limitations = tuple(
            f"Recorded execution constraint {index}: " + "x" * 180
            for index in range(40)
        )
        receipt = self._record_verification_paths(
            "nested-receipt", ("src/a.py",), environment_limitations=limitations
        )
        selector = m.ReceiptRetrievalSelector("repo-1", "nested-receipt")
        result = self._assert_audit_reassembly(m.AskRequest(selector=selector))
        assert isinstance(result, m.RetrievedReceipt)
        effect = result.accepted_effect
        assert isinstance(effect, m.AcceptedVerificationReceipt)
        run = effect.verification_runs[0]
        self.assertEqual(run.facts.run_id, receipt.verification_run_ids[0])
        self.assertEqual(run.environment_limitations, limitations)
        self.assertEqual(self.store.get_receipt(receipt.key), receipt)

    def test_receipt_read_failure_is_not_historical_loss(self) -> None:
        from unittest import mock

        receipt = self._record_verification_paths("receipt-fault", ("src/a.py",))
        selector = m.ReceiptRetrievalSelector(
            repository_id="repo-1", request_id="receipt-fault"
        )
        with mock.patch.object(
            self.store, "get_verification_run", side_effect=OSError("private failure")
        ):
            result = self.service.ask(m.AskRequest(selector=selector))
        self.assertIsInstance(result, m.Unavailable)
        self.assertNotIn("private failure", str(result))
        self.assertEqual(self.store.get_receipt(receipt.key), receipt)
        recovered = self.service.ask(m.AskRequest(selector=selector))
        self.assertIsInstance(recovered, m.RetrievedReceipt)

    def test_binding_conflict_is_not_converted_to_a_semantic_gap(self) -> None:
        from unittest import mock

        from span.core.recording import RecordingConflict
        from span.shell.sqlite_store.lifecycle import LifecycleStoreError

        request = m.AskRequest(
            repository_id="repo-1",
            request_id="req-failure",
            evidence=(m.EvidenceRequest("src/a.py"),),
            surface=m.SurfaceReference(m.SurfaceKind.FILE, "src/a.py"),
        )
        for owner, method, error in (
            (self.store, "resolve_context", RecordingConflict),
            (self.service._evidence, "_stage_admission", LifecycleStoreError),
        ):
            with (
                self.subTest(error=error),
                mock.patch.object(type(owner), method, side_effect=error("sentinel")),
                self.assertRaises(error),
            ):
                self.service.ask(request)

    def test_admission_replay_is_immutable_after_source_drift(self) -> None:
        kind = m.SurfaceKind
        symbol, literal = "src/a.py::A", "src/data:input.py"
        paths = ("src/a.py", "src/b.py", "src/data", literal)
        for path in paths[1:]:
            (self.root / path).write_text("b\n", encoding="utf-8")
        for name, boundary in (
            ("symbol-service", m.SurfaceBoundary(symbols=(symbol,))),
            ("mixed-service", m.SurfaceBoundary(paths=(literal,), symbols=(symbol,))),
        ):
            key = m.SurfaceKey("repo-1", kind.SERVICE, name)
            self.store.put_surface(m.Surface(key, boundary))
        requests = tuple(map(m.EvidenceRequest, paths))
        invalid = m.AskRequest(
            repository_id="repo-1",
            request_id="no-source-scope",
            evidence=requests,
            surface=m.SurfaceReference(kind.SYMBOL, "unresolved-symbol"),
        )
        with self.assertRaises(RecordingValidationError):
            self.service.ask(invalid)
        self.assertIsNone(
            self.store.find_context_by_request("repo-1", m.RequestId("no-source-scope"))
        )
        for surface, locator, expected in (
            (kind.FILE, "src/a.py", ("src/a.py",)),
            (kind.FILE, literal, (literal,)),
            (kind.SYMBOL, symbol, ("src/a.py",)),
            (kind.SERVICE, "symbol-service", ("src/a.py",)),
            (kind.SERVICE, "mixed-service", ("src/a.py", literal)),
        ):
            with self.subTest(surface=surface, locator=locator):
                request = m.AskRequest(
                    repository_id="repo-1",
                    request_id=f"req-admission-{surface.value}-{locator}",
                    evidence=requests,
                    surface=m.SurfaceReference(surface, locator),
                )
                first = self.service.ask(request)
                assert isinstance(first, (m.Answer, m.Gap))
                assert first.admission is not None
                self.assertEqual(
                    {item.request for item in first.admission.outcomes}, set(requests)
                )
                self.assertEqual(len(first.admission.outcomes), len(requests))
                for outcome in first.admission.outcomes:
                    admitted = (m.AdmittedEvidence, m.AlreadyAdmittedEvidence)
                    self.assertIsInstance(
                        outcome,
                        (
                            admitted
                            if outcome.request.locator in expected
                            else m.OmittedEvidence
                        ),
                    )
                context = first.admission.context.context_id.value
                retained = self.store.get_context(context)
                self.assertEqual(retained.scope, m.EvidenceScope(paths=expected))
                observations = self.store.list_context_evidence(context)
                for path in expected:
                    (self.root / path).write_text(locator, encoding="utf-8")
                replay = self.service.ask(request)
                assert isinstance(replay, (m.Answer, m.Gap))
                self.assertEqual(replay.admission, first.admission)
                retained = self.store.get_context(context)
                self.assertEqual(retained.admission_outcomes, first.admission.outcomes)
                self.assertEqual(
                    self.store.list_context_evidence(context), observations
                )

    def test_malformed_continuation_is_a_typed_rejection(self) -> None:
        for token in (
            "span1_not-base64",
            "bogus",
            "pg:7",
            "pg:-1",
            "pg:",
            "pgq:1:2:3",
            "pgv:v:1",
            "pgv:v:1:2:3",
            "pgv:v:1:2:3:4",
            "pgv:v:1:2:3:4:5",
            "pgv:v:-1:0:0:0",
            "pgv:v:1:x:0:0",
            "trunc:c:3",
        ):
            with (
                self.subTest(token=token),
                self.assertRaises(RecordingValidationError) as raised,
            ):
                self.service.ask(m.AskRequest(continuation=token))
            self.assertIs(
                raised.exception.cause_kind, m.RejectionCauseKind.CONTINUATION_INVALID
            )
