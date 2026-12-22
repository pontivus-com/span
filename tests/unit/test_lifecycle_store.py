"""Schema-15 lifecycle store tests."""

from __future__ import annotations

import dataclasses
import asyncio
import datetime
import pathlib
import sqlite3
import tempfile
import threading
import unittest
from unittest import mock

from span.core import model as m
from span.core.recording import (
    RecordingConflict,
    RecordingValidationError,
    create_challenge,
)
from span.core.support_rules import RetainedChallengeHistoryUnavailable
from span.service.cancellation import cancellation_scope, checkpoint
from span.shell.sqlite_store.functional_pyramid import (
    FunctionalPyramidInstallationStore,
    functional_pyramid_installation_path,
)
from span.shell.sqlite_store.lifecycle import (
    LifecycleStore,
    LifecycleStoreBusyError,
    LifecycleStoreDataError,
    LifecycleStoreError,
    SchemaVersionError,
    SourceObservationRecord,
    UnknownRepository,
)

NOW = datetime.datetime(2026, 10, 31, 12, 0, tzinfo=datetime.timezone.utc)
LATER = datetime.datetime(2026, 10, 31, 13, 0, tzinfo=datetime.timezone.utc)
RETENTION = m.LifecycleRetention(
    context_lifetime=datetime.timedelta(hours=1),
    replay_retention=datetime.timedelta(hours=4),
)


def _evidence(
    evidence_id: str = "ev-1",
    repository_id: str = "repo-1",
    locator: str = "src/a.py",
) -> m.EvidenceRef:
    return m.EvidenceRef(
        evidence_id=m.EvidenceId(evidence_id),
        repository_id=repository_id,
        source_kind=m.EvidenceSourceKind.SOURCE_CODE,
        locator=locator,
    )


def _observation() -> SourceObservationRecord:
    return SourceObservationRecord(
        observation_id=m.SourceObservationId("obs-1"),
        repository_id="repo-1",
        evidence=_evidence(),
        content_digest=m.ContentDigest("sha256:abc"),
        captured_at=NOW,
        total_lines=1,
        whole_file=True,
    )


def _basis() -> m.SemanticBasis:
    return m.SemanticBasis(
        derivation=m.DerivationKind.EXPLICIT_EVIDENCE,
        summary="read source",
        input_refs=(_evidence(),),
    )


def _authority_binding(evidence_id: str = "auth-ev-1") -> m.AuthorityBinding:
    return m.AuthorityBinding(
        evidence_ref=_evidence(evidence_id, "repo-1", "docs/rule.md"),
        authority_kind=m.AuthorityKind.REPOSITORY_RULE,
        status=m.AuthorityStatus.ACCEPTED,
    )


def _proposed_with(
    conclusion_id: str,
    statement: str,
    support: tuple[m.SupportDependency, ...],
) -> m.ProposedConclusion:
    return m.ProposedConclusion(
        conclusion_id=m.ConclusionId(conclusion_id),
        statement=statement,
        assertion_nature=m.AssertionNature.DESCRIPTIVE,
        scope=m.EvidenceScope(paths=("src/a.py",)),
        support=support,
        basis=_basis(),
    )


def _content(statement: str = "A does X") -> dict[str, object]:
    return {
        "statement": statement,
        "assertion_nature": m.AssertionNature.DESCRIPTIVE,
        "scope": m.EvidenceScope(paths=("src/a.py",)),
        "support": (m.SourceSupport(observation_id=m.SourceObservationId("obs-1")),),
        "basis": _basis(),
    }


def _identity(submission: str = "sub-1") -> m.RecordingIdentity:
    return m.RecordingIdentity(
        repository_id="repo-1",
        context_id=m.InvestigationContextId("ctx-1"),
        request_id=m.RequestId(submission),
    )


def _context(
    *,
    created_at: datetime.datetime = NOW,
    expires_at: datetime.datetime | None = None,
) -> m.InvestigationContext:
    return m.InvestigationContext(
        context_id=m.InvestigationContextId("ctx-1"),
        repository_id="repo-1",
        request_id=m.RequestId("req-1"),
        binding_digest=m.ContentDigest("sha256:request"),
        origin=m.ContextOrigin.EVIDENCE_ONLY,
        state=m.ContextState.LIVE,
        scope=m.EvidenceScope(paths=("src/a.py",)),
        created_at=created_at,
        expires_at=expires_at,
    )


def _create_command(
    *, submission: str = "sub-1", statement: str = "A does X"
) -> m.CreateUnderstandingCommand:
    return m.CreateUnderstandingCommand(
        identity=_identity(submission),
        surface=m.SurfaceKey(
            repository_id="repo-1",
            kind=m.SurfaceKind.FILE,
            locator="src/a.py",
        ),
        target=m.ExplicitTarget(
            question="What does A do?",
            scope=m.EvidenceScope(paths=("src/a.py",)),
        ),
        conclusions=(
            m.ProposedConclusion(
                conclusion_id=m.ConclusionId("c-1"),
                **_content(statement),
            ),
        ),
    )


def _update_command(
    *, expected: int = 1, submission: str = "sub-2"
) -> m.UpdateUnderstandingCommand:
    return m.UpdateUnderstandingCommand(
        identity=_identity(submission),
        understanding_id=m.UnderstandingId("u-1"),
        expected_version=m.UnderstandingVersionNumber(expected),
        confirm=(
            m.ConfirmConclusion(
                conclusion_id=m.ConclusionId("c-1"),
                **_content("A does X"),
            ),
        ),
    )


def _curate_command(
    *,
    expected: int,
    submission: str,
    reasoning: str = "stable for shared reuse",
) -> m.UpdateUnderstandingCommand:
    return m.UpdateUnderstandingCommand(
        identity=_identity(submission),
        understanding_id=m.UnderstandingId("u-1"),
        expected_version=m.UnderstandingVersionNumber(expected),
        curate=(
            m.CurateConclusion(
                conclusion_id=m.ConclusionId("c-1"),
                reasoning=reasoning,
            ),
        ),
        provenance="reviewer-session",
    )


def _same_confirm_command(
    *,
    expected: int,
    submission: str,
) -> m.UpdateUnderstandingCommand:
    return m.UpdateUnderstandingCommand(
        identity=_identity(submission),
        understanding_id=m.UnderstandingId("u-1"),
        expected_version=m.UnderstandingVersionNumber(expected),
        confirm=(
            m.ConfirmConclusion(
                conclusion_id=m.ConclusionId("c-1"),
                **_content("A does X"),
            ),
        ),
        provenance="engineering-session",
    )


def _verification_command(submission: str = "sub-v") -> m.RecordVerificationCommand:
    return m.RecordVerificationCommand(
        identity=_identity(submission),
        run=m.ProposedVerificationRun(
            repository_id="repo-1",
            scope=m.VerificationScope(
                description="probe",
                scope=m.EvidenceScope(paths=("src/a.py",)),
            ),
            observations=(m.SourceObservationId("obs-1"),),
            command="python3 -m unittest",
            scenario=None,
            outcome=m.VerificationOutcome.PASS,
            observed_at=NOW,
            observer="test",
        ),
    )


def _challenge(
    challenge_id: str = "ch-1",
    *,
    target_revision: int = 1,
    evidence: tuple[m.EvidenceRef, ...] | None = None,
) -> m.Challenge:
    return create_challenge(
        challenge_id=m.ChallengeId(challenge_id),
        understanding_id=m.UnderstandingId("u-1"),
        target_version=m.UnderstandingVersionNumber(target_revision),
        target_conclusions=(
            m.ConclusionRevisionRef(
                understanding_id=m.UnderstandingId("u-1"),
                conclusion_id=m.ConclusionId("c-1"),
                revision=m.ConclusionRevisionNumber(target_revision),
            ),
        ),
        reason="the conclusion is disputed",
        evidence=(_evidence(),) if evidence is None else evidence,
        provenance="test",
        now=NOW,
    )


def _challenge_command(
    submission: str = "sub-ch-create",
    reason: str = "the conclusion is disputed",
) -> m.CreateChallengeCommand:
    return m.CreateChallengeCommand(
        identity=_identity(submission),
        understanding_id=m.UnderstandingId("u-1"),
        target_version=m.UnderstandingVersionNumber(1),
        target_conclusions=_challenge().target_conclusions,
        reason=reason,
        evidence=(_evidence(),),
        provenance="test",
    )


def _unresolved(challenge_id: str, expected: int) -> m.ChallengeDisposition:
    return m.UnresolvedChallengeDisposition(
        challenge_id=m.ChallengeId(challenge_id),
        expected_challenge_revision=m.ChallengeRevision(expected),
        remaining_question="what evidence settles this?",
        basis="the dispute remains open",
    )


def _resolved(challenge_id: str, expected: int) -> m.ChallengeDisposition:
    return m.ResolvedChallengeDisposition(
        challenge_id=m.ChallengeId(challenge_id),
        expected_challenge_revision=m.ChallengeRevision(expected),
        reasoning="checked the recorded source",
        target_conclusion_ids=(m.ConclusionId("c-1"),),
    )


def _disposition_command(
    expected_version: int,
    submission: str,
    dispositions: tuple[m.ChallengeDisposition, ...],
) -> m.UpdateUnderstandingCommand:
    return m.UpdateUnderstandingCommand(
        identity=_identity(submission),
        understanding_id=m.UnderstandingId("u-1"),
        expected_version=m.UnderstandingVersionNumber(expected_version),
        confirm=(
            m.ConfirmConclusion(
                conclusion_id=m.ConclusionId("c-1"),
                **_content("A does X"),
            ),
        ),
        challenge_dispositions=dispositions,
    )


class LifecycleStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = pathlib.Path(self._tmp.name) / "lifecycle.db"
        self.store = LifecycleStore(self.path, retention=RETENTION, clock=lambda: NOW)
        self.addCleanup(self.store.close)
        self.store.register_repository("repo-1", "/repo/one")
        self.store.put_source_observation(_observation())

    def test_schema_version_is_fifteen(self) -> None:
        row = self.store._connection.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()
        self.assertEqual(row["value"], "16")

    def test_schema_fifteen_adds_only_curation_to_repository_lifecycle(self) -> None:
        tables = {
            row["name"]
            for row in self.store._connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
                " AND name LIKE 'functional_%'"
            )
        }
        self.assertEqual(tables, {"functional_route_dependency_index"})
        curation_tables = {
            row["name"]
            for row in self.store._connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
                " AND name LIKE '%curation%'"
            )
        }
        self.assertEqual(curation_tables, {"conclusion_curations"})
        self.assertEqual(
            self.store._connection.execute(
                "SELECT COUNT(*) FROM functional_route_dependency_index"
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            self.store._connection.execute(
                "SELECT COUNT(*) FROM conclusion_curations"
            ).fetchone()[0],
            0,
        )

    def test_busy_open_and_read_recover_after_unlock(self) -> None:
        writer = sqlite3.connect(self.path)
        self.addCleanup(writer.close)
        self.store._connection.execute("PRAGMA busy_timeout=0")
        connect = sqlite3.connect
        with (
            writer,
            mock.patch.object(
                sqlite3,
                "connect",
                side_effect=lambda *a, **kw: connect(*a, timeout=0, **kw),
            ),
        ):
            writer.execute("BEGIN EXCLUSIVE")
            with self.assertRaises(LifecycleStoreBusyError):
                LifecycleStore(self.path, retention=RETENTION, initialize_schema=False)
            with self.assertRaises(LifecycleStoreBusyError):
                self.store.require_repository("repo-1")
        self.assertEqual(self.store.require_repository("repo-1"), "/repo/one")
        with self.assertRaises(sqlite3.OperationalError):
            self.store._connection.execute("SELECT * FROM absent_table")

    def test_busy_commit_rolls_back_and_releases_writer(self) -> None:
        reader = sqlite3.connect(self.path)
        self.addCleanup(reader.close)
        self.store._connection.execute("PRAGMA busy_timeout=0")
        with reader:
            reader.execute("BEGIN")
            reader.execute("SELECT root FROM repositories").fetchall()
            with self.assertRaises(LifecycleStoreBusyError) as busy:
                self.store.rebind_repository(
                    "repo-1", "/repo/two", expected_root="/repo/one"
                )
            self.assertEqual(
                busy.exception.__cause__.sqlite_errorcode, sqlite3.SQLITE_BUSY
            )
            self.assertFalse(self.store._connection.in_transaction)
            self.assertEqual(self.store.require_repository("repo-1"), "/repo/one")
        self.store.rebind_repository("repo-1", "/repo/two", expected_root="/repo/one")
        self.assertEqual(self.store.require_repository("repo-1"), "/repo/two")

    def test_rebind_repository_moves_only_the_root(self) -> None:
        self.store.rebind_repository("repo-1", "/repo/two", expected_root="/repo/one")
        row = self.store._connection.execute(
            "SELECT root FROM repositories WHERE repository_id='repo-1'"
        ).fetchone()
        self.assertEqual(row["root"], "/repo/two")
        with self.assertRaises(LifecycleStoreError):
            self.store.register_repository("repo-1", "/repo/three")

    def test_rebind_refuses_a_third_root(self) -> None:
        with self.assertRaises(LifecycleStoreError):
            self.store.rebind_repository(
                "repo-1", "/repo/two", expected_root="/repo/other"
            )

    def test_rebind_unknown_repository(self) -> None:
        with self.assertRaises(UnknownRepository):
            self.store.rebind_repository(
                "missing", "/repo/two", expected_root="/repo/one"
            )

    def test_bound_authorities_decode_once_and_refresh_on_write_and_rollback(
        self,
    ) -> None:
        install, _ = self._retention_service(self.store, [NOW])
        first, second = _authority_binding(), _authority_binding("second")
        self.store.register_repository(
            "repo-1", "/repo/one", authority_bindings=(first,)
        )
        owners = (("repo-1", str(self.path)),)
        with self.assertRaisesRegex(RuntimeError, "abort"):
            with install.transaction(owners) as transaction:
                store = transaction.repository_store("repo-1")
                with mock.patch.object(
                    m, "from_canonical", wraps=m.from_canonical
                ) as decode:
                    self.assertEqual(
                        store.resolve_authority("repo-1", "auth-ev-1"), first
                    )
                    other = transaction.repository_store("repo-1")
                    self.assertEqual(other.load_authority_bindings("repo-1"), (first,))
                    self.assertIsNone(other.find_authority("repo-1", "missing"))
                    self.assertEqual(decode.call_count, 1)
                store.register_repository(
                    "repo-1", "/repo/one", authority_bindings=(second,)
                )
                self.assertEqual(other.resolve_authority("repo-1", "second"), second)
                raise RuntimeError("abort")
        with install.transaction(owners) as transaction:
            self.assertEqual(
                transaction.repository_store("repo-1").load_authority_bindings(
                    "repo-1"
                ),
                (first,),
            )

    def test_unbound_authorities_observe_external_updates_and_owner_changes(
        self,
    ) -> None:
        first, second = _authority_binding(), _authority_binding("second")
        self.store.register_repository(
            "repo-1", "/repo/one", authority_bindings=(first,)
        )
        self.store.register_repository("other", "/repo/other")
        peer = LifecycleStore(self.path, retention=RETENTION)
        self.addCleanup(peer.close)
        with mock.patch.object(m, "from_canonical", wraps=m.from_canonical) as decode:
            self.assertEqual(self.store.resolve_authority("repo-1", "auth-ev-1"), first)
            self.assertEqual(self.store.load_authority_bindings("repo-1"), (first,))
            self.assertEqual(decode.call_count, 1)
            peer.register_repository(
                "repo-1", "/repo/one", authority_bindings=(second,)
            )
            self.assertIsNone(self.store.find_authority("repo-1", "auth-ev-1"))
            self.assertEqual(self.store.resolve_authority("repo-1", "second"), second)
            self.assertEqual(decode.call_count, 2)
            self.assertIsNone(self.store.find_authority("other", "second"))
            # Identical payload under another owner must still undergo validation.
            peer.register_repository(
                "other", "/repo/other", authority_bindings=(second,)
            )
            self.assertEqual(self.store.resolve_authority("repo-1", "second"), second)
            with self.assertRaises(LifecycleStoreDataError):
                self.store.find_authority("other", "second")

    def test_exact_authority_rejects_duplicate_identity_and_foreign_tail(self) -> None:
        binding = _authority_binding()
        self.store.register_repository(
            "repo-1", "/repo/one", authority_bindings=(binding, binding)
        )
        self.assertEqual(
            self.store.load_authority_bindings("repo-1"), (binding, binding)
        )
        with self.assertRaises(LifecycleStoreDataError):
            self.store.find_authority("repo-1", "auth-ev-1")
        self.store.register_repository(
            "other", "/repo/other", authority_bindings=(binding,)
        )
        with self.assertRaises(LifecycleStoreDataError):
            self.store.find_authority("other", "missing")

    def test_exact_revision_and_current_scopes(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        ref = self.store.get_version("u-1", 1).conclusions[0]
        revision = self.store.get_conclusions("u-1")[0]
        self.assertEqual(self.store.find_conclusion_revision(ref), revision)
        self.assertIsNone(
            self.store.find_conclusion_revision(
                m.ConclusionRevisionRef(
                    m.UnderstandingId("other"), ref.conclusion_id, ref.revision
                )
            )
        )
        self.assertEqual(
            self.store.current_revision_scopes("repo-1"), (revision.content.scope,)
        )
        self.assertEqual(self.store.current_revision_scopes("other"), ())

    def test_cancelled_waiter_releases_reservation_without_mutating(self) -> None:
        from concurrent.futures import ThreadPoolExecutor

        waiting = threading.Event()
        cancelled = threading.Event()

        def write() -> None:
            peer = LifecycleStore(
                self.path, retention=RETENTION, initialize_schema=False
            )
            try:

                def observe(statement: str) -> None:
                    if statement == "BEGIN IMMEDIATE":
                        waiting.set()

                peer._connection.set_trace_callback(observe)
                with cancellation_scope(cancelled.is_set), peer.transaction():
                    self.fail("cancelled waiter entered transaction body")
            finally:
                peer.close()

        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.store.transaction():
                waiter = pool.submit(write)
                self.assertTrue(waiting.wait(timeout=5))
                cancelled.set()
            with self.assertRaises(asyncio.CancelledError):
                waiter.result(timeout=5)
        self.store.put_context(_context())

    def test_cancellation_before_commit_rolls_back_and_releases_store(self) -> None:
        cancelled = threading.Event()
        with (
            self.assertRaises(asyncio.CancelledError),
            cancellation_scope(cancelled.is_set),
        ):
            with self.store.transaction() as writer:
                writer.put_context(_context())
                cancelled.set()
        self.assertIsNone(self.store.find_context("repo-1", "req-1"))
        self.store.put_context(_context())

    def test_cancelled_delivery_preserves_exact_committed_receipt(self) -> None:
        self.store.put_context(_context())
        command = _create_command()
        owner = m.UnderstandingId("u-1")
        cancelled = threading.Event()
        with (
            self.assertRaises(asyncio.CancelledError),
            cancellation_scope(cancelled.is_set),
        ):
            receipt = self.store.record_understanding(command, understanding_id=owner)
            cancelled.set()
            checkpoint()
        self.assertEqual(
            self.store.record_understanding(command, understanding_id=owner), receipt
        )
        self.assertEqual(len(self.store.get_conclusions(owner.value)), 1)

    def test_create_replay_and_conflict(self) -> None:
        self.store.put_context(_context())
        command = _create_command()
        receipt = self.store.record_understanding(
            command, understanding_id=m.UnderstandingId("u-1")
        )
        self.assertEqual(receipt.understanding_versions[0].version.value, 1)
        self.assertEqual(receipt.replay_expires_at, NOW + RETENTION.replay_retention)
        replay = self.store.record_understanding(
            command, understanding_id=m.UnderstandingId("u-1")
        )
        self.assertEqual(replay.committed_at, receipt.committed_at)
        with self.assertRaises(RecordingConflict):
            self.store.record_understanding(
                _create_command(statement="different content"),
                understanding_id=m.UnderstandingId("u-1"),
            )

    def test_noop_acceptance_rechecks_expected_version_and_replays(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        command = _same_confirm_command(expected=1, submission="sub-noop")
        version = self.store.get_version("u-1", 1)
        current = frozenset(version.conclusions)
        receipt = self.store.record_understanding(
            command, current_confirmations=current
        )
        self.assertEqual(
            tuple(item.version for item in receipt.understanding_versions),
            (version.version,),
        )
        self.assertEqual(self.store.get_version("u-1", 1), version)
        self.store.record_understanding(_update_command())
        self.assertEqual(
            self.store.record_understanding(command, current_confirmations=current),
            receipt,
        )
        with self.assertRaises(RecordingConflict):
            self.store.record_understanding(
                _same_confirm_command(expected=1, submission="sub-stale-noop"),
                current_confirmations=current,
            )

    def test_update_cas_and_history(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        receipt = self.store.record_understanding(
            _update_command(), understanding_id=m.UnderstandingId("u-1")
        )
        self.assertEqual(receipt.understanding_versions[0].version.value, 2)
        understanding = self.store.get_understanding("u-1")
        self.assertEqual(understanding.current_version.value, 2)
        version = self.store.get_version("u-1", 2)
        self.assertEqual(len(version.conclusions), 1)
        self.assertEqual(version.conclusions[0].revision.value, 2)
        self.assertEqual(len(self.store.get_conclusions("u-1")), 2)
        with self.assertRaises(RecordingConflict):
            self.store.record_understanding(
                _update_command(expected=1, submission="sub-3"),
                understanding_id=m.UnderstandingId("u-1"),
            )
        self.assertEqual(self.store.get_understanding("u-1").current_version.value, 2)

    def test_curate_update_is_atomic_versioned_and_replay_safe(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        command = _curate_command(expected=1, submission="sub-curate")

        receipt = self.store.record_understanding(command)

        self.assertEqual(receipt.understanding_versions[0].version.value, 2)
        self.assertEqual(self.store.get_understanding("u-1").current_version.value, 2)
        self.assertEqual(len(self.store.get_conclusions("u-1")), 1)
        version = self.store.get_version("u-1", 2)
        self.assertEqual(version.conclusions[0].revision.value, 1)
        disposition = self.store.find_curation(version.conclusions[0])
        self.assertIsNotNone(disposition)
        assert disposition is not None
        self.assertIs(disposition.origin, m.CurationOrigin.EXPLICIT)
        self.assertEqual(disposition.accepted_in_version.value, 2)
        self.assertEqual(disposition.reasoning, "stable for shared reuse")
        self.assertEqual(disposition.provenance, "reviewer-session")

        replay = self.store.record_understanding(command)
        self.assertEqual(replay, receipt)
        self.assertEqual(self.store.get_understanding("u-1").current_version.value, 2)
        self.assertEqual(len(self.store.get_curations("u-1")), 1)

        with self.assertRaises(RecordingConflict):
            self.store.record_understanding(
                _curate_command(
                    expected=1,
                    submission="sub-curate",
                    reasoning="different review",
                )
            )
        self.assertEqual(self.store.get_understanding("u-1").current_version.value, 2)
        self.assertEqual(len(self.store.get_curations("u-1")), 1)

    def test_curate_stale_expected_version_is_atomic_conflict(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        self.store.record_understanding(
            _curate_command(expected=1, submission="sub-curate")
        )

        with self.assertRaises(RecordingConflict):
            self.store.record_understanding(
                _curate_command(expected=1, submission="sub-curate-stale")
            )

        self.assertEqual(self.store.get_understanding("u-1").current_version.value, 2)
        self.assertEqual(len(self.store.get_curations("u-1")), 1)

    def test_confirm_inherits_curation_but_semantic_change_does_not(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        self.store.record_understanding(
            _curate_command(expected=1, submission="sub-curate")
        )

        confirm_receipt = self.store.record_understanding(
            _same_confirm_command(expected=2, submission="sub-confirm")
        )
        self.assertEqual(confirm_receipt.understanding_versions[0].version.value, 3)
        confirmed_ref = self.store.get_version("u-1", 3).conclusions[0]
        self.assertEqual(confirmed_ref.revision.value, 2)
        inherited = self.store.find_curation(confirmed_ref)
        self.assertIsNotNone(inherited)
        assert inherited is not None
        self.assertIs(
            inherited.origin,
            m.CurationOrigin.INHERITED_CONFIRMATION,
        )
        self.assertEqual(inherited.inherited_from.revision.value, 1)
        self.assertEqual(inherited.reasoning, "stable for shared reuse")
        self.assertEqual(inherited.provenance, "reviewer-session")

        correct = m.UpdateUnderstandingCommand(
            identity=_identity("sub-correct-after-curate"),
            understanding_id=m.UnderstandingId("u-1"),
            expected_version=m.UnderstandingVersionNumber(3),
            correct=(
                m.CorrectConclusion(
                    conclusion_id=m.ConclusionId("c-1"),
                    **_content("A does Y"),
                ),
            ),
            provenance="engineering-session",
        )
        self.store.record_understanding(correct)
        corrected_ref = self.store.get_version("u-1", 4).conclusions[0]
        self.assertEqual(corrected_ref.revision.value, 3)
        self.assertIsNone(self.store.find_curation(corrected_ref))
        self.assertEqual(len(self.store.get_curations("u-1")), 2)

    def test_confirm_of_captured_predecessor_remains_uncurated(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )

        self.store.record_understanding(
            _same_confirm_command(expected=1, submission="sub-confirm-captured")
        )

        confirmed_ref = self.store.get_version("u-1", 2).conclusions[0]
        self.assertEqual(confirmed_ref.revision.value, 2)
        self.assertIsNone(self.store.find_curation(confirmed_ref))
        self.assertEqual(self.store.get_curations("u-1"), ())

    def test_curation_storage_is_exact_version_aware_and_immutable(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        self.store.record_understanding(
            _update_command(), understanding_id=m.UnderstandingId("u-1")
        )
        ref2 = m.ConclusionRevisionRef(
            understanding_id=m.UnderstandingId("u-1"),
            conclusion_id=m.ConclusionId("c-1"),
            revision=m.ConclusionRevisionNumber(2),
        )
        explicit = m.CurationDisposition(
            ref=ref2,
            accepted_in_version=m.UnderstandingVersionNumber(2),
            reasoning="stable for shared reuse",
            provenance="reviewer",
            recorded_at=NOW,
            origin=m.CurationOrigin.EXPLICIT,
        )

        self.assertIsNone(self.store.find_curation(ref2))
        self.assertEqual(
            self.store.pending_curation_candidates("repo-1"),
            (
                m.PendingCurationItem(
                    ref=ref2,
                    understanding_version=m.UnderstandingVersionNumber(2),
                    surface=m.SurfaceKey(
                        repository_id="repo-1",
                        kind=m.SurfaceKind.FILE,
                        locator="src/a.py",
                    ),
                    question="What does A do?",
                ),
            ),
        )
        with self.store._connection:
            self.store._insert_curation_in(self.store._connection, explicit)

        self.assertIsNone(
            self.store.find_curation(
                ref2, as_of_version=m.UnderstandingVersionNumber(1)
            )
        )
        self.assertEqual(
            self.store.find_curation(
                ref2, as_of_version=m.UnderstandingVersionNumber(2)
            ),
            explicit,
        )
        self.assertEqual(
            self.store.get_curations(
                "u-1", as_of_version=m.UnderstandingVersionNumber(1)
            ),
            (),
        )
        self.assertEqual(self.store.get_curations("u-1"), (explicit,))
        self.assertEqual(self.store.pending_curation_candidates("repo-1"), ())

        with self.assertRaises(LifecycleStoreError):
            with self.store._connection:
                self.store._insert_curation_in(self.store._connection, explicit)

    def test_curation_read_fails_closed_on_structural_drift(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        ref = m.ConclusionRevisionRef(
            understanding_id=m.UnderstandingId("u-1"),
            conclusion_id=m.ConclusionId("c-1"),
            revision=m.ConclusionRevisionNumber(1),
        )
        disposition = m.CurationDisposition(
            ref=ref,
            accepted_in_version=m.UnderstandingVersionNumber(1),
            reasoning="reviewed",
            provenance="reviewer",
            recorded_at=NOW,
            origin=m.CurationOrigin.EXPLICIT,
        )
        with self.store._connection:
            self.store._insert_curation_in(self.store._connection, disposition)
            self.store._connection.execute(
                "UPDATE conclusion_curations SET origin='INHERITED_CONFIRMATION',"
                " inherited_from_revision=1"
                " WHERE understanding_id='u-1' AND conclusion_id='c-1'"
                " AND revision=1"
            )

        with self.assertRaises(LifecycleStoreDataError):
            self.store.find_curation(ref)
        with self.assertRaises(LifecycleStoreDataError):
            self.store.get_curations("u-1")

    def test_inherited_curation_and_candidate_keyset_are_exact(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        self.store.record_understanding(
            _update_command(), understanding_id=m.UnderstandingId("u-1")
        )
        ref2 = m.ConclusionRevisionRef(
            understanding_id=m.UnderstandingId("u-1"),
            conclusion_id=m.ConclusionId("c-1"),
            revision=m.ConclusionRevisionNumber(2),
        )
        explicit = m.CurationDisposition(
            ref=ref2,
            accepted_in_version=m.UnderstandingVersionNumber(2),
            reasoning="reviewed once",
            provenance="reviewer",
            recorded_at=NOW,
            origin=m.CurationOrigin.EXPLICIT,
        )
        with self.store._connection:
            self.store._insert_curation_in(self.store._connection, explicit)

        self.store.record_understanding(
            _update_command(expected=2, submission="sub-3"),
            understanding_id=m.UnderstandingId("u-1"),
        )
        ref3 = m.ConclusionRevisionRef(
            understanding_id=m.UnderstandingId("u-1"),
            conclusion_id=m.ConclusionId("c-1"),
            revision=m.ConclusionRevisionNumber(3),
        )
        self.assertEqual(self.store.pending_curation_candidates("repo-1"), ())
        inherited = self.store.find_curation(ref3)
        self.assertIsNotNone(inherited)
        assert inherited is not None
        self.assertIs(
            inherited.origin,
            m.CurationOrigin.INHERITED_CONFIRMATION,
        )
        self.assertEqual(inherited.inherited_from, ref2)
        self.assertEqual(inherited.reasoning, explicit.reasoning)
        self.assertEqual(inherited.provenance, explicit.provenance)
        self.assertEqual(inherited.accepted_in_version.value, 3)
        self.assertEqual(
            self.store.get_curations("u-1"),
            (explicit, inherited),
        )

    def test_verification_run(self) -> None:
        self.store.put_context(_context())
        receipt = self.store.record_verification(_verification_command())
        self.assertEqual(len(receipt.verification_run_ids), 1)
        run = self.store.get_verification_run(receipt.verification_run_ids[0].value)
        self.assertEqual(run.facts.outcome, m.VerificationOutcome.PASS)

    def _seed_understanding(self) -> None:
        self.store.put_context(_context())
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )

    def test_exact_surface_filter_precedes_paging_in_id_order(self) -> None:
        from dataclasses import replace

        self._seed_understanding()
        command = _create_command(submission="sub-other")
        assert isinstance(command.target, m.ExplicitTarget)
        self.store.record_understanding(
            replace(command, target=replace(command.target, question="Why A?")),
            understanding_id=m.UnderstandingId("u-0"),
        )
        surface = command.surface
        page = self.store.list_understandings
        self.assertEqual(
            [u.understanding_id.value for u in page("repo-1", surface=surface)],
            ["u-0", "u-1"],
        )
        self.assertEqual(
            page("repo-1", surface=surface, limit=1, offset=1),
            (self.store.get_understanding("u-1"),),
        )
        for other in (
            replace(surface, kind=m.SurfaceKind.SYMBOL),
            replace(surface, locator="src/b.py"),
        ):
            self.assertEqual(page("repo-1", surface=other), ())
        with self.assertRaisesRegex(ValueError, "another repository"):
            page("repo-1", surface=replace(surface, repository_id="repo-2"))

    def test_source_observation_is_immutable(self) -> None:
        self.store.put_source_observation(_observation())
        changed = SourceObservationRecord(
            observation_id=m.SourceObservationId("obs-1"),
            repository_id="repo-1",
            evidence=_evidence(),
            content_digest=m.ContentDigest("sha256:changed"),
            captured_at=NOW,
            total_lines=1,
            whole_file=True,
        )
        with self.assertRaises(LifecycleStoreError):
            self.store.put_source_observation(changed)

    def test_cross_repository_context_evidence_rejected(self) -> None:
        self.store.register_repository("repo-2", "/repo/two")
        self.store.put_source_observation(
            SourceObservationRecord(
                observation_id=m.SourceObservationId("obs-2"),
                repository_id="repo-2",
                evidence=_evidence("ev-2", "repo-2", "src/b.py"),
                content_digest=m.ContentDigest("sha256:def"),
                captured_at=NOW,
                total_lines=1,
                whole_file=True,
            )
        )
        self.store.put_context(_context())
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.add_context_evidence("ctx-1", "obs-2")

    def test_discovery_observation_admission(self) -> None:
        self.store.put_context(_context())
        observation = m.DiscoveryObservation(
            observation_id=m.DiscoveryObservationId("disc-1"),
            repository_id="repo-1",
            scope=m.EvidenceScope(paths=("src",)),
            membership_fingerprint="sha256:members",
            captured_at=NOW,
        )
        self.store.put_discovery_observation(observation)
        self.assertEqual(self.store.get_discovery_observation("disc-1"), observation)
        self.assertFalse(self.store.has_admitted_discovery("ctx-1", "disc-1"))
        self.store.add_context_discovery_evidence("ctx-1", "disc-1")
        self.assertTrue(self.store.has_admitted_discovery("ctx-1", "disc-1"))
        changed = m.DiscoveryObservation(
            observation_id=m.DiscoveryObservationId("disc-1"),
            repository_id="repo-1",
            scope=m.EvidenceScope(paths=("src",)),
            membership_fingerprint="sha256:other",
            captured_at=NOW,
        )
        with self.assertRaises(LifecycleStoreError):
            self.store.put_discovery_observation(changed)

    def test_discovery_admission_is_repository_bound(self) -> None:
        self.store.register_repository("repo-2", "/repo/two")
        self.store.put_context(_context())
        observation = m.DiscoveryObservation(
            observation_id=m.DiscoveryObservationId("disc-2"),
            repository_id="repo-2",
            scope=m.EvidenceScope(paths=("src",)),
            membership_fingerprint="sha256:members",
            captured_at=NOW,
        )
        self.store.put_discovery_observation(observation)
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.add_context_discovery_evidence("ctx-1", "disc-2")

    def test_verification_observations_are_recorded(self) -> None:
        self.store.put_context(_context())
        self.store.record_verification(_verification_command())
        rows = self.store._connection.execute(
            "SELECT repository_id, observation_id" " FROM verification_observations"
        ).fetchall()
        self.assertEqual([(row[0], row[1]) for row in rows], [("repo-1", "obs-1")])

    def test_concurrent_challenge_disposition_advances_once(self) -> None:
        self._seed_understanding()
        self.store.create_challenge(_challenge("ch-1"))
        second = LifecycleStore(self.path, retention=RETENTION, clock=lambda: NOW)
        self.addCleanup(second.close)
        outcomes: list[str] = []
        barrier = threading.Barrier(2)

        def run(store: LifecycleStore, submission: str) -> None:
            barrier.wait()
            try:
                store.record_understanding(
                    _disposition_command(1, submission, (_unresolved("ch-1", 1),))
                )
                outcomes.append("committed")
            except RecordingConflict:
                outcomes.append("conflict")

        threads = [
            threading.Thread(target=run, args=(self.store, "sub-c1")),
            threading.Thread(target=run, args=(second, "sub-c2")),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(outcomes), ["committed", "conflict"])
        self.assertEqual(
            self.store.get_challenge("ch-1").facts.challenge_revision.value, 2
        )
        self.assertEqual(self.store.get_understanding("u-1").current_version.value, 2)

    def test_challenge_create_replay_and_conflict(self) -> None:
        self._seed_understanding()
        command = _challenge_command()
        receipt = self.store.record_challenge(command)
        self.assertEqual(receipt.challenge_ids[0].value, "ch:sub-ch-create")
        replay = self.store.record_challenge(command)
        self.assertEqual(replay.committed_at, receipt.committed_at)
        self.assertEqual(len(self.store.get_challenges("u-1")), 1)
        with self.assertRaises(RecordingConflict):
            self.store.record_challenge(_challenge_command(reason="different content"))

    def test_challenge_unresolved_disposition(self) -> None:
        self._seed_understanding()
        self.store.create_challenge(_challenge("ch-1"))
        self.assertEqual(self.store.get_challenge("ch-1"), _challenge("ch-1"))
        with self.assertRaises(RecordingValidationError) as raised:
            self.store.create_challenge(_challenge("ch-1"))
        self.assertIs(
            raised.exception.cause_kind,
            m.RejectionCauseKind.ALREADY_EXISTS,
        )
        receipt = self.store.record_understanding(
            _disposition_command(1, "sub-ch-1", (_unresolved("ch-1", 1),))
        )
        self.assertEqual(receipt.understanding_versions[0].version.value, 2)
        updated = self.store.get_challenge("ch-1")
        self.assertEqual(updated.facts.challenge_revision.value, 2)
        self.assertEqual(updated.facts.state, m.ChallengeState.UNRESOLVED)
        replay = self.store.record_understanding(
            _disposition_command(1, "sub-ch-1", (_unresolved("ch-1", 1),))
        )
        self.assertEqual(replay.committed_at, receipt.committed_at)
        self.assertEqual(
            self.store.get_challenge("ch-1").facts.challenge_revision.value, 2
        )

    def test_challenge_resolved_disposition(self) -> None:
        self._seed_understanding()
        self.store.create_challenge(_challenge("ch-1"))
        receipt = self.store.record_understanding(
            _disposition_command(1, "sub-ch-r", (_resolved("ch-1", 1),))
        )
        self.assertEqual(receipt.understanding_versions[0].version.value, 2)
        updated = self.store.get_challenge("ch-1")
        self.assertEqual(updated.facts.state, m.ChallengeState.RESOLVED)
        self.assertEqual(updated.facts.challenge_revision.value, 2)
        self.assertIsNotNone(updated.resolution)
        assert updated.resolution is not None
        self.assertEqual(updated.resolution.facts.resulting_version.value, 2)

    def test_mixed_resolved_and_unresolved_challenges(self) -> None:
        self._seed_understanding()
        self.store.create_challenge(_challenge("ch-1"))
        self.store.create_challenge(_challenge("ch-2"))
        self.store.record_understanding(
            _disposition_command(
                1,
                "sub-mixed-status",
                (_resolved("ch-1", 1), _unresolved("ch-2", 1)),
            )
        )
        self.assertEqual(
            self.store.get_challenge("ch-1").facts.state, m.ChallengeState.RESOLVED
        )
        self.assertEqual(
            self.store.get_challenge("ch-2").facts.state,
            m.ChallengeState.UNRESOLVED,
        )
        self.assertEqual(
            self.store.get_challenge("ch-1").facts.challenge_revision.value, 2
        )
        self.assertEqual(
            self.store.get_challenge("ch-2").facts.challenge_revision.value, 2
        )

    def test_multi_challenge_mismatch_rejects_all(self) -> None:
        self._seed_understanding()
        self.store.create_challenge(_challenge("ch-1"))
        self.store.create_challenge(_challenge("ch-2"))
        with self.assertRaises(RecordingConflict):
            self.store.record_understanding(
                _disposition_command(
                    1,
                    "sub-mixed",
                    (_unresolved("ch-1", 1), _unresolved("ch-2", 9)),
                )
            )
        self.assertEqual(
            self.store.get_challenge("ch-1").facts.challenge_revision.value, 1
        )
        self.assertEqual(
            self.store.get_challenge("ch-2").facts.challenge_revision.value, 1
        )
        self.assertEqual(self.store.get_understanding("u-1").current_version.value, 1)

    def test_multiple_challenge_settlement_advances_each_once(self) -> None:
        self._seed_understanding()
        self.store.create_challenge(_challenge("ch-1"))
        self.store.create_challenge(_challenge("ch-2"))
        command = _disposition_command(
            1,
            "sub-multi",
            (_unresolved("ch-1", 1), _unresolved("ch-2", 1)),
        )
        receipt = self.store.record_understanding(command)
        self.assertEqual(receipt.understanding_versions[0].version.value, 2)
        self.assertEqual(
            self.store.get_challenge("ch-1").facts.challenge_revision.value, 2
        )
        self.assertEqual(
            self.store.get_challenge("ch-2").facts.challenge_revision.value, 2
        )
        replay = self.store.record_understanding(command)
        self.assertEqual(replay.committed_at, receipt.committed_at)
        self.assertEqual(
            self.store.get_challenge("ch-1").facts.challenge_revision.value, 2
        )
        self.assertEqual(
            self.store.get_challenge("ch-2").facts.challenge_revision.value, 2
        )

    def test_duplicate_challenge_ids_reject(self) -> None:
        with self.assertRaises(ValueError):
            _disposition_command(
                1,
                "sub-dup",
                (_unresolved("ch-1", 1), _unresolved("ch-1", 1)),
            )

    def test_challenge_cross_repository_evidence_rejected(self) -> None:
        self._seed_understanding()
        with self.assertRaises(RecordingValidationError):
            self.store.create_challenge(
                _challenge("ch-x", evidence=(_evidence("ev-x", "repo-2"),))
            )

    def test_challenge_target_revision_must_exist(self) -> None:
        self._seed_understanding()
        with self.assertRaises(LifecycleStoreError):
            self.store.create_challenge(_challenge("ch-x", target_revision=5))

    def test_expired_context_rejects(self) -> None:
        self.store.put_context(
            _context(
                created_at=NOW - datetime.timedelta(hours=2),
                expires_at=NOW - datetime.timedelta(hours=1),
            )
        )
        with self.assertRaises(Exception):
            self.store.record_understanding(
                _create_command(), understanding_id=m.UnderstandingId("u-1")
            )

    def test_reaping_removes_context_but_not_receipt(self) -> None:
        self.store.put_context(_context(expires_at=NOW + datetime.timedelta(hours=1)))
        receipt = self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        self.store.reap_expired(NOW + datetime.timedelta(hours=2))
        with self.assertRaises(RecordingValidationError) as raised:
            self.store.get_context("ctx-1")
        self.assertIs(
            raised.exception.cause_kind, m.RejectionCauseKind.CONTEXT_REQUIRED
        )
        self.assertEqual(self.store.get_receipt(receipt.key), receipt)

    def test_reaping_preserves_accepted_history(self) -> None:
        self.store.put_context(_context(expires_at=NOW + RETENTION.context_lifetime))
        self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        self.store.create_challenge(_challenge())
        verification = self.store.record_verification(_verification_command())
        run_id = verification.verification_run_ids[0]
        self.store.reap_expired(
            NOW + RETENTION.context_lifetime + datetime.timedelta(minutes=1)
        )
        with self.assertRaises(RecordingValidationError):
            self.store.get_context("ctx-1")
        self.assertEqual(self.store.get_understanding("u-1").current_version.value, 1)
        self.assertEqual(len(self.store.get_challenges("u-1")), 1)
        self.assertEqual(
            self.store.get_verification_run(run_id.value).facts.run_id, run_id
        )

    def test_restart_recovers_context_and_receipt_by_identity(self) -> None:
        path = pathlib.Path(self._tmp.name) / "restart.db"
        first = LifecycleStore(path, retention=RETENTION, clock=lambda: NOW)
        first.register_repository("repo-1", "/repo/one")
        first.put_source_observation(_observation())
        first.put_context(_context())
        receipt = first.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        first.close()
        second = LifecycleStore(path, retention=RETENTION, clock=lambda: NOW)
        self.addCleanup(second.close)
        self.assertEqual(second.get_context("ctx-1").context_id.value, "ctx-1")
        self.assertEqual(
            second.get_receipt(
                m.RecordingKey(repository_id="repo-1", request_id=m.RequestId("sub-1"))
            ),
            receipt,
        )

    def test_failure_before_commit_rolls_back_every_effect(self) -> None:
        self.store.put_context(_context())
        with mock.patch.object(
            self.store,
            "_write_receipt",
            side_effect=RuntimeError("injected failure before commit"),
        ):
            with self.assertRaises(RuntimeError):
                self.store.record_understanding(
                    _create_command(), understanding_id=m.UnderstandingId("u-1")
                )
        for table in (
            "understandings",
            "understanding_versions",
            "conclusions",
            "understanding_membership",
            "record_receipts",
        ):
            count = self.store._connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            self.assertEqual(count, 0, table)
        receipt = self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        self.assertEqual(receipt.understanding_versions[0].version.value, 1)

    def test_local_cleanup_never_removes_addressed_contexts(self) -> None:
        for origin in ("repo-1", "repo-2"):
            with self.subTest(origin=origin):
                original = _context(expires_at=LATER)
                request = m.RequestId(f"request-{origin}")
                addressed = dataclasses.replace(
                    original,
                    context_id=m.InvestigationContextId(f"ctx-{origin}"),
                    request_id=request,
                    addressing=m.RequestBinding(
                        origin, request, original.binding_digest
                    ),
                    admission_surface=m.SurfaceKey(
                        "repo-1", m.SurfaceKind.FILE, "src/a.py"
                    ),
                    admission_outcomes=(),
                )
                self.store.put_context(addressed)
                self.assertFalse(self.store.abandon_context(addressed.context_id.value))
                self.assertEqual(
                    self.store.reap_expired(LATER + datetime.timedelta(seconds=1)), 0
                )
                self.assertEqual(
                    self.store.find_context_by_request("repo-1", request), addressed
                )

    def test_abandon_context_keeps_accepted_state(self) -> None:
        self.store.put_context(_context())
        self.store.add_context_evidence("ctx-1", "obs-1")
        receipt = self.store.record_understanding(
            _create_command(), understanding_id=m.UnderstandingId("u-1")
        )
        self.assertTrue(self.store.abandon_context("ctx-1"))
        with self.assertRaises(RecordingValidationError):
            self.store.get_context("ctx-1")
        remaining = self.store._connection.execute(
            "SELECT COUNT(*) FROM context_evidence"
        ).fetchone()[0]
        self.assertEqual(remaining, 0)
        self.assertEqual(self.store.get_receipt(receipt.key), receipt)
        self.assertEqual(
            self.store.record_understanding(
                _create_command(), understanding_id=m.UnderstandingId("u-1")
            ),
            receipt,
        )
        self.assertFalse(self.store.abandon_context("ctx-1"))

    def test_concurrent_different_content_rejects_one(self) -> None:
        self.store.put_context(_context())
        second = LifecycleStore(self.path, retention=RETENTION, clock=lambda: NOW)
        self.addCleanup(second.close)
        outcomes: list[str] = []
        barrier = threading.Barrier(2)

        def run(store: LifecycleStore, statement: str) -> None:
            barrier.wait()
            try:
                store.record_understanding(
                    _create_command(statement=statement),
                    understanding_id=m.UnderstandingId("u-1"),
                )
                outcomes.append("committed")
            except RecordingConflict:
                outcomes.append("conflict")

        threads = [
            threading.Thread(target=run, args=(self.store, "first content")),
            threading.Thread(target=run, args=(second, "second content")),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(outcomes), ["committed", "conflict"])
        self.assertEqual(len(self.store.get_conclusions("u-1")), 1)

    def test_old_schema_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "old.db"
            connection = sqlite3.connect(str(path))
            with connection:
                connection.execute(
                    "CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)"
                )
                connection.execute(
                    "INSERT INTO meta(key, value) VALUES('schema_version', '9')"
                )
            connection.close()
            with self.assertRaises(SchemaVersionError):
                LifecycleStore(path, retention=RETENTION)
            check = sqlite3.connect(str(path))
            try:
                tables = {
                    row[0]
                    for row in check.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
            finally:
                check.close()
            self.assertEqual(tables, {"meta"})

    def test_unknown_existing_store_rejected_without_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "foreign.db"
            connection = sqlite3.connect(str(path))
            with connection:
                connection.execute("CREATE TABLE subjects(id TEXT PRIMARY KEY)")
            connection.close()
            with self.assertRaises(SchemaVersionError):
                LifecycleStore(path, retention=RETENTION)
            check = sqlite3.connect(str(path))
            try:
                tables = {
                    row[0]
                    for row in check.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
            finally:
                check.close()
            self.assertEqual(tables, {"subjects"})

    def test_declared_authority_resolution(self) -> None:
        binding = _authority_binding()
        self.store.register_repository(
            "repo-1", "/repo/one", authority_bindings=(binding,)
        )
        self.assertEqual(self.store.resolve_authority("repo-1", "auth-ev-1"), binding)
        with self.assertRaises(RecordingValidationError):
            self.store.resolve_authority("repo-1", "auth-missing")

    def test_accepted_dependents_traverse_historical_premises(self) -> None:
        self._seed_understanding()
        root = self.store.get_version("u-1", 1).conclusions[0]
        for index, lineage in enumerate(("c-2", "c-3"), start=1):
            self.store.record_understanding(
                m.UpdateUnderstandingCommand(
                    identity=_identity(f"chain-{lineage}"),
                    understanding_id=root.understanding_id,
                    expected_version=m.UnderstandingVersionNumber(index),
                    add=(
                        _proposed_with(
                            lineage,
                            lineage,
                            (
                                m.PremiseSupport(
                                    premise=m.ConclusionRevisionRef(
                                        root.understanding_id,
                                        m.ConclusionId(f"c-{index}"),
                                        m.ConclusionRevisionNumber(1),
                                    )
                                ),
                            ),
                        ),
                    ),
                )
            )
        # Replace the intermediate revision's support; the historical edge
        # must still lead to the current third conclusion.
        self.store.record_understanding(
            m.UpdateUnderstandingCommand(
                identity=_identity("change-intermediate"),
                understanding_id=root.understanding_id,
                expected_version=m.UnderstandingVersionNumber(3),
                correct=(
                    m.CorrectConclusion(
                        conclusion_id=m.ConclusionId("c-2"),
                        **_content("new intermediate"),
                    ),
                ),
            )
        )
        receipt = self.store.record_understanding(
            _update_command(expected=4, submission="change-root")
        )
        self.assertEqual(
            receipt.dependency_refs,
            (
                m.ConclusionRevisionRef(
                    root.understanding_id,
                    m.ConclusionId("c-3"),
                    m.ConclusionRevisionNumber(1),
                ),
            ),
        )

    def test_support_dependency_index(self) -> None:
        self._seed_understanding()
        binding = _authority_binding()
        self.store.record_understanding(
            m.UpdateUnderstandingCommand(
                identity=_identity("sub-auth"),
                understanding_id=m.UnderstandingId("u-1"),
                expected_version=m.UnderstandingVersionNumber(1),
                add=(
                    _proposed_with(
                        "c-2",
                        "A is governed by the rule",
                        (m.AuthoritySupportDependency(authority=binding),),
                    ),
                ),
            )
        )
        self.assertEqual(
            self.store.support_dependents("AUTHORITY", "auth-ev-1"),
            (
                m.ConclusionRevisionRef(
                    understanding_id=m.UnderstandingId("u-1"),
                    conclusion_id=m.ConclusionId("c-2"),
                    revision=m.ConclusionRevisionNumber(1),
                ),
            ),
        )
        self.assertEqual(
            self.store.support_dependents("SOURCE", "obs-1"),
            (
                m.ConclusionRevisionRef(
                    understanding_id=m.UnderstandingId("u-1"),
                    conclusion_id=m.ConclusionId("c-1"),
                    revision=m.ConclusionRevisionNumber(1),
                ),
            ),
        )
        premise = m.ConclusionRevisionRef(
            understanding_id=m.UnderstandingId("u-1"),
            conclusion_id=m.ConclusionId("c-1"),
            revision=m.ConclusionRevisionNumber(1),
        )
        self.store.record_understanding(
            m.UpdateUnderstandingCommand(
                identity=_identity("sub-premise"),
                understanding_id=m.UnderstandingId("u-1"),
                expected_version=m.UnderstandingVersionNumber(2),
                add=(
                    _proposed_with(
                        "c-3",
                        "A depends on the earlier conclusion",
                        (m.PremiseSupport(premise=premise),),
                    ),
                    _proposed_with(
                        "c-4",
                        "A was inspected completely",
                        (
                            m.DiscoverySupport(
                                observation_id=m.DiscoveryObservationId("disc-1")
                            ),
                        ),
                    ),
                ),
            )
        )
        self.assertEqual(
            self.store.support_dependents("PREMISE", "u-1/c-1@1"),
            (
                m.ConclusionRevisionRef(
                    understanding_id=m.UnderstandingId("u-1"),
                    conclusion_id=m.ConclusionId("c-3"),
                    revision=m.ConclusionRevisionNumber(1),
                ),
            ),
        )
        self.assertEqual(
            self.store.support_dependents("DISCOVERY", "disc-1"),
            (
                m.ConclusionRevisionRef(
                    understanding_id=m.UnderstandingId("u-1"),
                    conclusion_id=m.ConclusionId("c-4"),
                    revision=m.ConclusionRevisionNumber(1),
                ),
            ),
        )
        route = m.FunctionalRouteSupport(
            repository_id="repo-1",
            pyramid_id=m.FunctionalPyramidId("fp-1"),
            semantic_scope=m.EvidenceScope(paths=("src/a.py",)),
            route_identity=m.FunctionalRouteIdentity("route-1"),
        )
        self.store.record_understanding(
            m.UpdateUnderstandingCommand(
                identity=_identity("sub-route"),
                understanding_id=m.UnderstandingId("u-1"),
                expected_version=m.UnderstandingVersionNumber(3),
                add=(
                    m.ProposedConclusion(
                        conclusion_id=m.ConclusionId("c-5"),
                        statement="A conforms to the governing route",
                        assertion_nature=m.AssertionNature.NORMATIVE,
                        scope=m.EvidenceScope(paths=("src/a.py",)),
                        support=(route,),
                        basis=_basis(),
                    ),
                ),
            )
        )
        route_ref = m.ConclusionRevisionRef(
            understanding_id=m.UnderstandingId("u-1"),
            conclusion_id=m.ConclusionId("c-5"),
            revision=m.ConclusionRevisionNumber(1),
        )
        self.assertEqual(
            self.store.support_dependents("FUNCTIONAL_ROUTE", "route-1"),
            (route_ref,),
        )
        row = self.store._connection.execute(
            "SELECT pyramid_id, repository_id, route_identity"
            " FROM functional_route_dependency_index"
            " WHERE understanding_id=? AND conclusion_id=? AND revision=?",
            ("u-1", "c-5", 1),
        ).fetchone()
        self.assertEqual(
            (row["pyramid_id"], row["repository_id"], row["route_identity"]),
            ("fp-1", "repo-1", "route-1"),
        )

    def test_repository_rebind_rejected(self) -> None:
        self.store.register_repository("repo-1", "/repo/one")
        with self.assertRaises(LifecycleStoreError):
            self.store.register_repository("repo-1", "/repo/two")
        with self.assertRaises(LifecycleStoreError):
            self.store.require_repository("repo-unknown")

    def test_admitted_evidence_resolves_by_observation_or_evidence_id(self) -> None:
        evidence = _evidence()
        self.store.put_source_observation(
            SourceObservationRecord(
                observation_id=m.SourceObservationId("obs-1"),
                repository_id="repo-1",
                evidence=evidence,
                content_digest=m.ContentDigest("sha256:abc"),
                captured_at=NOW,
                total_lines=1,
                whole_file=True,
            )
        )
        self.store.put_context(_context())
        self.assertIsNone(self.store.find_admitted_evidence("ctx-1", "ev-1"))
        self.store.add_context_evidence("ctx-1", "obs-1")
        self.assertEqual(self.store.find_admitted_evidence("ctx-1", "ev-1"), evidence)
        self.assertEqual(self.store.find_admitted_evidence("ctx-1", "obs-1"), evidence)
        self.assertTrue(self.store.has_admitted_observation("ctx-1", "obs-1"))

    def test_concurrent_distinct_updates_one_version_yield_one_conflict(
        self,
    ) -> None:
        self._seed_understanding()
        second = LifecycleStore(self.path, retention=RETENTION, clock=lambda: NOW)
        self.addCleanup(second.close)
        outcomes: list[str] = []
        barrier = threading.Barrier(2)

        def run(store: LifecycleStore, submission: str) -> None:
            barrier.wait()
            try:
                store.record_understanding(
                    _update_command(expected=1, submission=submission),
                    understanding_id=m.UnderstandingId("u-1"),
                )
                outcomes.append("accepted")
            except RecordingConflict:
                outcomes.append("conflict")

        threads = [
            threading.Thread(target=run, args=(self.store, "sub-race-a")),
            threading.Thread(target=run, args=(second, "sub-race-b")),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(sorted(outcomes), ["accepted", "conflict"])
        self.assertEqual(self.store.get_understanding("u-1").current_version.value, 2)

    def test_concurrent_same_submission_commits_once(self) -> None:
        self.store.put_context(_context())
        second = LifecycleStore(self.path, retention=RETENTION, clock=lambda: NOW)
        self.addCleanup(second.close)
        receipts: list[m.RecordReceipt] = []
        errors: list[BaseException] = []
        barrier = threading.Barrier(2)

        def run(store: LifecycleStore) -> None:
            barrier.wait()
            try:
                receipts.append(
                    store.record_understanding(
                        _create_command(), understanding_id=m.UnderstandingId("u-1")
                    )
                )
            except BaseException as exc:  # noqa: BLE001 - surfaced in assertion
                errors.append(exc)

        threads = [
            threading.Thread(target=run, args=(self.store,)),
            threading.Thread(target=run, args=(second,)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(receipts), 2)
        self.assertEqual(receipts[0].committed_at, receipts[1].committed_at)
        self.assertEqual(len(self.store.get_conclusions("u-1")), 1)

    def _retention_store(self, name, now, expires_at=NOW + RETENTION.context_lifetime):
        store = LifecycleStore(
            self.path.with_name(name), retention=RETENTION, clock=lambda: now[0]
        )
        self.addCleanup(store.close)
        store.register_repository("repo-1", "/repo/one")
        store.put_context(_context(expires_at=expires_at))
        return store

    def _retention_service(self, store, now):
        from span.service.functional_pyramid import FunctionalPyramidService
        from span.shell.filesystem_evidence import FilesystemRegisteredRoots

        installation = FunctionalPyramidInstallationStore.create(
            functional_pyramid_installation_path(self._tmp.name), retention=RETENTION
        )
        self.addCleanup(installation.close)
        return installation, FunctionalPyramidService(
            declarations=mock.Mock(),
            authority=store,
            state=installation,
            registered_roots=FilesystemRegisteredRoots(
                store.require_repository, lambda: ("repo-1",)
            ),
            repository_paths=lambda _: (("repo-1", str(store.path)),),
            clock=lambda: now[0],
        )

    def test_replay_survives_context_expiry_within_replay_retention(self) -> None:
        now = [NOW]
        store = self._retention_store("replay.db", now)
        command = _create_command()
        receipt = store.record_understanding(
            command, understanding_id=m.UnderstandingId("u-1")
        )
        now[0] = NOW + RETENTION.context_lifetime + datetime.timedelta(minutes=1)
        with self.assertRaises(Exception):
            store.record_understanding(
                _create_command(submission="sub-2", statement="new"),
                understanding_id=m.UnderstandingId("u-2"),
            )
        self.assertEqual(
            store.record_understanding(
                command, understanding_id=m.UnderstandingId("u-1")
            ),
            receipt,
        )

    def test_receipt_expires_only_after_authorized_reaping(self) -> None:
        now = [NOW]
        store = self._retention_store("expiry.db", now)
        command = _create_command()
        owner = m.UnderstandingId("u-1")
        receipt = store.record_understanding(command, understanding_id=owner)
        now[0] = NOW + RETENTION.replay_retention + datetime.timedelta(minutes=1)
        # Expiry alone cannot hide acceptance or permit reuse of an occupied key.
        self.assertEqual(store.get_receipt(receipt.key), receipt)
        self.assertEqual(
            store.record_understanding(command, understanding_id=owner), receipt
        )
        installation, service = self._retention_service(store, now)
        with installation.transaction((("repo-1", str(store.path)),)) as transaction:
            self.assertEqual(
                transaction.expired_receipts(now[0]),
                ((receipt, receipt.replay_expires_at),),
            )
        service.reap_expired()
        self.assertIsNone(store.get_receipt(receipt.key))
        with self.assertRaises(Exception):
            store.record_understanding(command, understanding_id=owner)

    def test_expired_replacement_receipt_survives_reaping(self) -> None:
        """FD-37/43: real coordinated reaping preserves unresolved lineage."""
        now = [NOW]
        store = self._retention_store("replacement-expiry.db", now, None)
        owner = m.UnderstandingId("u-1")
        created = store.record_understanding(_create_command(), understanding_id=owner)
        opening = store.record_challenge(_challenge_command())
        challenge = opening.challenge_ids[0].value
        store.create_challenge(_challenge("ch-independent"))
        old = created.accepted_effect.revision_effects[0].ref

        def update(version, submission, **actions):
            return m.UpdateUnderstandingCommand(
                identity=_identity(submission),
                understanding_id=owner,
                expected_version=m.UnderstandingVersionNumber(version),
                **actions,
            )

        successor = m.ConclusionId("c-2")
        replacement = m.ReplaceConclusion(
            old=old,
            new_conclusion_id=successor,
            replacement_basis=_basis(),
            **_content("A is replaced"),
        )
        replaced = store.record_understanding(
            update(1, "sub-replace", replace=(replacement,))
        )
        withdrawal = m.WithdrawConclusion(conclusion_id=successor, basis=_basis())
        withdrawn = store.record_understanding(
            update(2, "sub-withdraw", withdraw=(withdrawal,))
        )
        self.assertTrue(replaced.has_obligations)
        _, service = self._retention_service(store, now)
        now[0] = NOW + RETENTION.replay_retention + datetime.timedelta(minutes=1)
        service.reap_expired()
        self.assertIsNone(store.get_receipt(created.key))
        self.assertEqual(store.get_receipt(opening.key), opening)
        self.assertEqual(store.get_receipt(replaced.key), replaced)
        effects = store.accepted_understanding_effects(owner)
        self.assertIn(replaced.accepted_effect, effects)
        prior_challenge = store.get_challenge(challenge)
        with (
            mock.patch.object(store, "accepted_understanding_effects", return_value=()),
            self.assertRaises(RetainedChallengeHistoryUnavailable) as missing,
        ):
            store.record_understanding(
                update(3, "settle-3", challenge_dispositions=(_resolved(challenge, 1),))
            )
        self.assertEqual(missing.exception.challenge_id.value, challenge)
        self.assertEqual(missing.exception.target, old)
        self.assertEqual(store.get_understanding(owner.value).current_version.value, 3)
        self.assertEqual(store.get_challenge(challenge), prior_challenge)
        self.assertEqual(
            store.get_version(owner.value, 3).conclusions,
            (withdrawn.accepted_effect.revision_effects[0].ref,),
        )
        for version, challenge_id in ((3, challenge), (4, "ch-independent")):
            command = update(
                version,
                f"settle-{version}",
                challenge_dispositions=(_resolved(challenge_id, 1),),
            )
            settled = store.record_understanding(command)
            self.assertEqual(store.record_understanding(command), settled)
            resolution = store.get_challenge(challenge_id).resolution
            self.assertEqual(resolution.conclusions, ())
            self.assertEqual(
                resolution.withdrawn,
                (withdrawn.accepted_effect.revision_effects[0].ref,),
            )
            service.reap_expired()
            if version == 3:
                self.assertEqual(store.get_receipt(replaced.key), replaced)
                self.assertIsNone(store.get_receipt(opening.key))
        self.assertIsNone(store.get_receipt(replaced.key))


if __name__ == "__main__":
    unittest.main()
