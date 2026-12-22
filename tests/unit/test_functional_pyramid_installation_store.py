"""Installation-scoped Functional Pyramid persistence tests (T07)."""

import asyncio
import dataclasses
import datetime
import json
import pathlib
import sqlite3
import tempfile
import threading
import unittest
from unittest import mock

from span.core.recording import RecordingConflict, RecordingValidationError
from span.service.cancellation import cancellation_scope
from span.shell.context import RepositoryRuntime, compose_context
from span.shell.filesystem_evidence import (
    FilesystemEvidenceSource,
    FilesystemRegisteredRoots,
)
from span.shell.functional_pyramid import compose_functional_pyramid_service

from span.core import model as m
from span.core.identity import functional_pyramid_record_digest
from span.shell.install.constants import INSTALL_VERSION
from span.shell.install.governed import PENDING, pending_participation
from span.shell.install.recovery import create_backup, restore_backup, verify_backup
from span.core.support_rules import receipt_reap_eligible
from span.service.continuation import ContinuationService
from span.service.bounds import encoded_size
from span.shell.install.repository_backup import create_repository_backup
from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
from span.shell.readiness import probe_functional_pyramid_installation_store
from span.shell.sqlite_store.functional_pyramid import (
    INSTALLATION_SCHEMA_VERSION,
    FunctionalPyramidInstallationSchemaError,
    FunctionalPyramidInstallationStore,
    FunctionalPyramidInstallationStoreError,
    InstallationStoreBusyError,
    _decode_member,
    ensure_functional_pyramid_installation_store,
    functional_pyramid_installation_path,
)
from span.shell.sqlite_store.lifecycle import LifecycleStore
from span.shell.sqlite_store.transactions import immediate_transaction

NOW = datetime.datetime(2026, 11, 21, 12, 0, tzinfo=datetime.timezone.utc)


class AddressedRetentionTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = pathlib.Path(tmp.name)
        self.now = NOW
        self.runtimes = {}
        roots = {"outer": base / "outer", "owner": base / "outer" / "owner"}
        for repo, root in roots.items():
            root.mkdir()
            (root / "a.py").touch()
            store = LifecycleStore(
                base / f"{repo}.db",
                retention=DEFAULT_LIFECYCLE_RETENTION,
                clock=lambda: self.now,
            )
            self.addCleanup(store.close)
            store.register_repository(repo, str(root))
            self.runtimes[repo] = RepositoryRuntime(
                repo, str(root), FilesystemEvidenceSource(repo, str(root)), store
            )
        self.state = FunctionalPyramidInstallationStore.create(
            functional_pyramid_installation_path(base),
            retention=DEFAULT_LIFECYCLE_RETENTION,
            clock=lambda: self.now,
        )
        self.addCleanup(self.state.close)
        self.paths = tuple((repo, str(base / f"{repo}.db")) for repo in roots)
        self.service = compose_functional_pyramid_service(
            state=self.state,
            repository_runtime=self.runtimes.__getitem__,
            registered_roots=FilesystemRegisteredRoots(
                lambda repo: str(roots[repo]), lambda: tuple(roots)
            ),
            repository_paths=lambda names: tuple(
                pair for pair in self.paths if pair[0] in names
            ),
            clock=lambda: self.now,
        )

    def _admit(self, origin: str, name: str) -> m.InvestigationContext:
        binding = m.RequestBinding(origin, m.RequestId(name), m.ContentDigest("digest"))
        context = m.InvestigationContext(
            context_id=m.InvestigationContextId("ctx-" + name),
            repository_id="owner",
            request_id=binding.request_id,
            binding_digest=binding.content_digest,
            origin=m.ContextOrigin.EVIDENCE_ONLY,
            state=m.ContextState.LIVE,
            scope=m.EvidenceScope(paths=("a.py",)),
            created_at=self.now,
            expires_at=self.now + datetime.timedelta(minutes=5),
            addressing=binding,
            admission_surface=m.SurfaceKey("owner", m.SurfaceKind.FILE, "a.py"),
            admission_outcomes=(),
        )
        kind = m.AddressBindingKind.ADMISSION
        with self.service.addressed_transaction(binding, kind, lambda: "owner") as (
            tx,
            owner,
            retained,
        ):
            self.assertIsNone(retained)
            tx.repository_store(owner).put_context(context)
            tx.bind_request(binding, owner, kind)
        return context

    def _no_route(self) -> str:
        self.fail("retained request rerouted")

    def test_admission_survives_lookup_until_atomic_release(self) -> None:
        kind = m.AddressBindingKind.ADMISSION
        runtime = self.runtimes["owner"]
        for origin in ("owner", "outer"):
            with self.subTest(origin=origin):
                context = self._admit(origin, origin)
                binding = context.addressing
                assert binding is not None
                with self.service.addressed_transaction(
                    binding, kind, self._no_route
                ) as (_, owner, retained):
                    self.assertEqual(owner, "owner")
                    self.assertEqual(retained, context)
                composed = compose_context(
                    runtime=runtime,
                    functional_pyramid=self.service,
                    repository_runtime=self.runtimes.__getitem__,
                )
                with mock.patch.object(
                    composed.evidence_service, "_clock", return_value=self.now
                ):
                    recovered = composed.answer.recover_admission(context)
                self.assertEqual(
                    recovered.admission,
                    m.EvidenceAdmissionView(
                        m.InvestigationContextRef(owner, context.context_id), ()
                    ),
                )
                changed = dataclasses.replace(
                    binding, content_digest=m.ContentDigest("other")
                )
                with self.assertRaises(RecordingConflict) as conflict:
                    with self.service.addressed_transaction(
                        changed, kind, self._no_route
                    ):
                        self.fail("changed admission accepted")
                self.assertEqual(
                    conflict.exception.cause_kind,
                    m.RejectionCauseKind.CONTEXT_BINDING_CONFLICT,
                )

                self.now += datetime.timedelta(hours=1)
                with (
                    mock.patch.object(self.service, "reap_expired") as installation,
                    mock.patch.object(runtime.store, "reap_expired") as local,
                ):
                    composed = compose_context(
                        runtime=runtime,
                        functional_pyramid=self.service,
                        repository_runtime=self.runtimes.__getitem__,
                    )
                    self.assertIsInstance(
                        composed.answer.ask(
                            m.AskRequest(
                                repository_id=owner,
                                surface=m.SurfaceReference(m.SurfaceKind.FILE, "a.py"),
                            )
                        ),
                        m.Gap,
                    )
                installation.assert_not_called()
                local.assert_not_called()
                with self.service.addressed_transaction(
                    binding, kind, self._no_route
                ) as (_, _, retained):
                    self.assertEqual(retained, context)
                    with (
                        mock.patch.object(
                            composed.evidence_service, "_clock", return_value=self.now
                        ),
                        self.assertRaisesRegex(RecordingValidationError, "expired"),
                    ):
                        composed.answer.recover_admission(retained)
                with self.assertRaisesRegex(RuntimeError, "rollback"):
                    with self.state.transaction(self.paths) as tx:
                        tx.reap_approved(self.now, ())
                        self.assertIsNone(
                            tx.addressed_owner(origin, binding.request_id)
                        )
                        raise RuntimeError("rollback")
                self.assertEqual(
                    runtime.store.find_context_by_request(owner, binding.request_id),
                    context,
                )
                self.assertEqual(
                    self.state.addressed_owner(origin, binding.request_id),
                    (owner, kind),
                )
                with self.state.transaction(self.paths) as tx:
                    tx.reap_approved(self.now, ())
                self.assertIsNone(
                    runtime.store.find_context_by_request(owner, binding.request_id)
                )
                self.assertIsNone(
                    self.state.addressed_owner(origin, binding.request_id)
                )
                self._admit(origin, origin + "-fresh")

    def test_receipt_outlives_admission(self) -> None:
        kind = m.AddressBindingKind.RECORD
        for origin in ("owner", "outer"):
            with self.subTest(origin=origin):
                context = self._admit(origin, origin)
                binding = m.RequestBinding(
                    origin, m.RequestId(origin + "-write"), m.ContentDigest("digest")
                )
                receipt = m.RecordReceipt(
                    m.RecordingKey("owner", binding.request_id),
                    origin,
                    binding.content_digest,
                    self.now,
                    m.InvestigationContextRef("owner", context.context_id),
                    m.AcceptedVerificationEffect(m.VerificationRunId("run")),
                    self.now + DEFAULT_LIFECYCLE_RETENTION.replay_retention,
                )
                with self.service.addressed_transaction(
                    binding, kind, lambda: "owner"
                ) as (tx, owner, _):
                    store = tx.repository_store(owner)
                    store._write_receipt(store._connection, receipt)
                    tx.bind_request(binding, owner, kind)
                self.now += datetime.timedelta(hours=1)
                with self.state.transaction(self.paths) as tx:
                    tx.reap_approved(self.now, ())
                    self.assertIsNone(tx.addressed_owner(origin, context.request_id))
                    self.assertEqual(
                        tx.addressed_owner(origin, binding.request_id), (owner, kind)
                    )
                with self.service.addressed_transaction(
                    binding, kind, self._no_route
                ) as (_, _, retained):
                    self.assertEqual(retained, receipt)
                changed = dataclasses.replace(
                    binding, content_digest=m.ContentDigest("other")
                )
                with self.assertRaises(RecordingConflict) as conflict:
                    with self.service.addressed_transaction(
                        changed, kind, self._no_route
                    ):
                        self.fail("changed write accepted")
                self.assertEqual(
                    conflict.exception.cause_kind, m.RejectionCauseKind.REPLAY_CONFLICT
                )
                self.assertEqual(
                    self.runtimes[owner].store.get_receipt(receipt.key), receipt
                )

    def test_orphan_fails_closed_until_coordinated_cleanup(self) -> None:
        kind = m.AddressBindingKind.ADMISSION
        empty_path = self.runtimes["owner"].store.path.with_name("restored.db")
        empty = LifecycleStore(empty_path, retention=DEFAULT_LIFECYCLE_RETENTION)
        empty.register_repository("owner", self.runtimes["owner"].root)
        empty.close()
        for origin in ("owner", "outer"):
            with self.subTest(origin=origin):
                context = self._admit(origin, origin)
                binding = context.addressing
                assert binding is not None
                # Simulate a legacy local purge by attaching an empty restored owner.
                paths = (self.paths[0], ("owner", str(empty_path)))
                self.paths, original = paths, self.paths
                try:
                    with self.assertRaisesRegex(
                        FunctionalPyramidInstallationStoreError,
                        "lost its canonical owner",
                    ):
                        with self.service.addressed_transaction(
                            binding, kind, self._no_route
                        ):
                            self.fail("orphan accepted")
                    with self.state.transaction(paths) as tx:
                        self.assertEqual(
                            tx.addressed_owner(origin, binding.request_id),
                            ("owner", kind),
                        )
                        tx.reap_approved(self.now, ())
                        self.assertIsNone(
                            tx.addressed_owner(origin, binding.request_id)
                        )
                finally:
                    self.paths = original

    def test_cancellation_after_attachment_prevents_yield(self) -> None:
        cancelled = threading.Event()

        def cancel_on_lock(sql: str) -> None:
            if 'UPDATE "repo_0".meta' in sql:
                cancelled.set()

        self.state._connection.set_trace_callback(cancel_on_lock)
        with (
            self.assertRaises(asyncio.CancelledError),
            cancellation_scope(cancelled.is_set),
        ):
            with self.state.transaction(self.paths):
                self.fail("yield after cancellation")
        self.state._connection.set_trace_callback(None)
        with self.state.transaction(self.paths):
            pass


class FunctionalPyramidInstallationStoreTest(unittest.TestCase):
    def test_busy_cursor_read_recovers_after_unlock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "installation.db"
            store = FunctionalPyramidInstallationStore.create(
                path, retention=DEFAULT_LIFECYCLE_RETENTION
            )
            writer = sqlite3.connect(path)
            try:
                store._connection.execute("PRAGMA busy_timeout=0")
                with writer:
                    writer.execute("BEGIN EXCLUSIVE")
                    with self.assertRaises(InstallationStoreBusyError):
                        store.load_delivery_cursor("absent")
                self.assertIsNone(store.load_delivery_cursor("absent"))
            finally:
                writer.close()
                store.close()

    def test_shared_cache_write_lock_preserves_sqlite_result_code(self) -> None:
        uri = f"file:installation-{id(self)}?mode=memory&cache=shared"
        first = sqlite3.connect(uri, uri=True)
        self.addCleanup(first.close)
        peer = sqlite3.connect(uri, uri=True)
        self.addCleanup(peer.close)
        with immediate_transaction(first, contention_error=InstallationStoreBusyError):
            with self.assertRaises(InstallationStoreBusyError) as busy:
                with immediate_transaction(
                    peer, contention_error=InstallationStoreBusyError
                ):
                    self.fail("second writer admitted")
            cause = busy.exception.__cause__
            assert isinstance(cause, sqlite3.OperationalError)
            self.assertEqual(cause.sqlite_errorcode, sqlite3.SQLITE_LOCKED_SHAREDCACHE)
        with immediate_transaction(peer, contention_error=InstallationStoreBusyError):
            with self.assertRaises(sqlite3.OperationalError):
                peer.execute("SELECT * FROM absent_table")

    def test_legacy_member_row_projects_only_version2_membership_identity(self) -> None:
        payload = json.dumps(
            {
                "$type": "FunctionalPyramidMemberView",
                "repository_id": "repo",
                "declaration_refs": [
                    {
                        "$type": "EvidenceRef",
                        "evidence_id": {
                            "$type": "EvidenceId",
                            "value": "decl-legacy",
                        },
                        "repository_id": "repo",
                        "source_kind": "CONFIGURATION",
                        "locator": ".span/functional-pyramid.json",
                        "revision_or_fingerprint": "legacy-digest",
                        "section_or_span": None,
                    }
                ],
                "functional_scope": {
                    "$type": "FunctionalScope",
                    "selectors": [
                        {
                            "$type": "FunctionalScopeSelector",
                            "kind": "REPOSITORY",
                            "path": None,
                            "locator": None,
                        }
                    ],
                },
                "coverage": "PARTIAL",
            }
        )

        member = _decode_member(payload)

        self.assertEqual(member.repository_id, "repo")
        self.assertEqual(
            tuple(ref.locator for ref in member.declaration_refs),
            (".span/functional-pyramid.json",),
        )
        self.assertFalse(hasattr(member, "functional_scope"))
        self.assertFalse(hasattr(member, "coverage"))

    def test_runtime_open_does_not_create_missing_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = functional_pyramid_installation_path(tmp)
            with self.assertRaises(FunctionalPyramidInstallationSchemaError):
                FunctionalPyramidInstallationStore(
                    path,
                    retention=DEFAULT_LIFECYCLE_RETENTION,
                )
            self.assertFalse(path.exists())

    def test_unidentified_preview_format_is_not_relabelled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = functional_pyramid_installation_path(tmp)
            store = FunctionalPyramidInstallationStore.create(
                path, retention=DEFAULT_LIFECYCLE_RETENTION
            )
            store.close()
            with sqlite3.connect(path) as connection:
                connection.execute("DELETE FROM meta WHERE key='format_identity'")
            for opener in (
                FunctionalPyramidInstallationStore,
                FunctionalPyramidInstallationStore.create,
            ):
                with self.assertRaisesRegex(
                    FunctionalPyramidInstallationSchemaError, "persisted format"
                ):
                    opener(path, retention=DEFAULT_LIFECYCLE_RETENTION)
            with sqlite3.connect(path) as connection:
                self.assertIsNone(
                    connection.execute(
                        "SELECT value FROM meta WHERE key='format_identity'"
                    ).fetchone()
                )

    def test_explicit_setup_creates_only_installation_owned_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ensure_functional_pyramid_installation_store(
                tmp,
                retention=DEFAULT_LIFECYCLE_RETENTION,
            )
            self.addCleanup(store.close)
            self.assertEqual(store.schema_version(), INSTALLATION_SCHEMA_VERSION)
            tables = {
                row["name"]
                for row in store._connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                    " AND name NOT LIKE 'sqlite_%'"
                )
            }
            self.assertEqual(
                tables,
                {
                    "meta",
                    "functional_pyramid_versions",
                    "functional_pyramids",
                    "functional_pyramid_active_members",
                    "functional_pyramid_exclusions",
                    "functional_pyramid_receipts",
                    "delivery_selections",
                    "delivery_cursors",
                    "addressed_requests",
                },
            )
            readiness = probe_functional_pyramid_installation_store(tmp)
            self.assertTrue(readiness["ready"])
            self.assertEqual(readiness["schema_version"], 3)

    def test_completed_change_continues_pinned_membership_after_restart(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "installation.db"
            retention = DEFAULT_LIFECYCLE_RETENTION
            state = FunctionalPyramidInstallationStore.create(path, retention=retention)
            surface = m.SurfaceKey("repo", m.SurfaceKind.FILE, "src/a.py")
            refs = tuple(
                m.ConclusionRevisionRef(
                    m.UnderstandingId("u"),
                    m.ConclusionId(f"c-{index}"),
                    m.ConclusionRevisionNumber(1),
                )
                for index in range(12)
            )
            reasons = (m.ChangeReason.DIRECT,)
            dispositions = tuple(
                m.EffectDisposition(
                    ref,
                    reasons,
                    m.EffectDispositionState.UNAVAILABLE,
                    "Unavailable retained evidence " + "detail " * 30,
                    "Restore the retained evidence",
                )
                for ref in refs
            )
            result = m.Changed(
                surfaces=(m.ChangedSurface(surface, reasons, dispositions),)
            )
            delivery = ContinuationService(state, lambda: NOW)
            limit = encoded_size(result) // 2
            first = delivery.initial_completed(result, limit)
            assert isinstance(first, m.Changed) and first.continuation is not None
            delivered = [item.ref for item in first.surfaces[0].conclusions]
            token = first.continuation
            state.close()
            state = FunctionalPyramidInstallationStore(path, retention=retention)
            try:
                delivery = ContinuationService(state, lambda: NOW)
                while token is not None:
                    selection, position = delivery.load(token)
                    assert isinstance(selection.binding, m.CompletedChangeBinding)
                    self.assertEqual(selection.binding.refs, refs)
                    page = delivery.resume_effect((selection, position), result, limit)
                    assert isinstance(page, m.ResultPage)
                    self.assertLessEqual(encoded_size(page), limit)
                    part = page.parts[0]
                    assert isinstance(part, m.AffectedConclusionsPart)
                    delivered.extend(item.ref for item in part.items)
                    token = page.continuation
                self.assertEqual(tuple(delivered), refs)
                with state.transaction() as transaction:
                    self.assertEqual(
                        len(transaction.retained_completed_selections()), 1
                    )
                    self.assertEqual(transaction.reap_approved(NOW, ()), 0)
            finally:
                state.close()

    def test_prior_format_retires_only_pure_reads(self) -> None:
        from span.shell.sqlite_store.schema import FORMAT_IDENTITY
        from span.shell.store_transition_schema15 import (
            stage_prior_format,
            stage_installation_schema2,
        )
        from span.shell.store_transition_types import (
            PRIOR_FORMAT_IDENTITY,
            TransitionPaths,
        )

        with tempfile.TemporaryDirectory() as tmp:
            paths = TransitionPaths(pathlib.Path(tmp), "installation", 2, True)
            paths.transition_dir.mkdir(parents=True)
            state = FunctionalPyramidInstallationStore.create(
                paths.archive, retention=DEFAULT_LIFECYCLE_RETENTION
            )
            digest = m.ContentDigest("prior-state")
            expires = NOW + DEFAULT_LIFECYCLE_RETENTION.context_lifetime
            pure = m.DeliverySelection(
                "pure",
                NOW,
                expires,
                digest,
                m.DirectoryReadBinding(
                    selector=m.FunctionalPyramidDirectorySelector("repo", "."),
                    owner_repository_id="repo",
                    placements=(
                        m.FunctionalPyramidPlacementView(
                            document_repository_id="repo",
                            layer=m.FunctionalPyramidLayer.P0,
                            document=m.FunctionalPyramidPath("repo", "docs/goals.md"),
                            coverage=(
                                m.FunctionalPyramidCoverageView(
                                    "repo", m.FunctionalPyramidPath("repo", "."), ()
                                ),
                            ),
                        ),
                    ),
                    unresolved_count=0,
                ),
            )
            surface = m.SurfaceKey("repo", m.SurfaceKind.FILE, "src/a.py")
            reasons = (m.ChangeReason.DIRECT,)
            refs = tuple(
                m.ConclusionRevisionRef(
                    m.UnderstandingId("u"),
                    m.ConclusionId(f"c-{index}"),
                    m.ConclusionRevisionNumber(1),
                )
                for index in range(12)
            )
            result = m.Changed(
                surfaces=(
                    m.ChangedSurface(
                        surface,
                        reasons,
                        tuple(
                            m.EffectDisposition(
                                ref,
                                reasons,
                                m.EffectDispositionState.UNAVAILABLE,
                                "Unavailable retained evidence " + "detail " * 30,
                                "Restore the retained evidence",
                            )
                            for ref in refs
                        ),
                    ),
                ),
            )
            accepted = m.DeliverySelection(
                "accepted",
                NOW,
                expires,
                digest,
                m.AcceptedWriteBinding(
                    selector=m.FunctionalPyramidReceiptSelector(m.RequestId("r")),
                    result_kind=m.ResultKind.FUNCTIONAL_PYRAMID_RECORDED,
                    ranges=(
                        m.DeliveryRange(
                            m.DeliveryCollection.PARTICIPATION_EFFECTS, 0, 2
                        ),
                    ),
                ),
            )
            with state.transaction() as transaction:
                transaction.write_delivery_selection(pure)
                transaction.issue_delivery_cursor(
                    "pure",
                    m.DeliveryPosition(m.DeliveryCollection.PLACEMENTS, 0, digest),
                    "pure-token",
                )
                transaction.write_delivery_selection(accepted)
                transaction.issue_delivery_cursor(
                    "accepted",
                    m.DeliveryPosition(
                        m.DeliveryCollection.PARTICIPATION_EFFECTS, 1, digest
                    ),
                    "accepted-token",
                )
            # Use the canonical completed-change producer, not invented effect data.
            completed = ContinuationService(state, lambda: NOW).initial_completed(
                result, encoded_size(result) // 2
            )
            assert isinstance(completed, m.Changed) and completed.continuation
            completed_token = completed.continuation
            pinned = state.load_delivery_cursor(completed_token)
            self.assertIsNotNone(pinned)
            state.close()
            with sqlite3.connect(paths.archive) as connection:
                payload = json.loads(
                    connection.execute(
                        "SELECT canonical_json FROM delivery_selections"
                        " WHERE selection_id='pure'"
                    ).fetchone()[0]
                )
                placement = payload["binding"]["placements"][0]
                witness = placement.pop("coverage")[0]
                placement["declaring_repository_id"] = witness[
                    "declaring_repository_id"
                ]
                placement["scope"] = witness["scope"]
                connection.execute(
                    "UPDATE delivery_selections SET canonical_json=?"
                    " WHERE selection_id='pure'",
                    (json.dumps(payload, sort_keys=True, separators=(",", ":")),),
                )
                connection.execute(
                    "ALTER TABLE functional_pyramid_versions DROP COLUMN declarations_json"
                )
                connection.execute(
                    "ALTER TABLE functional_pyramid_versions DROP COLUMN declarations_digest"
                )
                connection.execute(
                    "UPDATE meta SET value='2' WHERE key='schema_version'"
                )
                connection.execute(
                    "UPDATE meta SET value=? WHERE key='format_identity'",
                    (PRIOR_FORMAT_IDENTITY,),
                )
            before = paths.archive.read_bytes()
            with self.assertRaisesRegex(
                FunctionalPyramidInstallationSchemaError, "schema"
            ):
                FunctionalPyramidInstallationStore(
                    paths.archive, retention=DEFAULT_LIFECYCLE_RETENTION
                )
            self.assertEqual(stage_prior_format(paths), (1, 1))
            stage_installation_schema2(paths, (), 2, PRIOR_FORMAT_IDENTITY)
            self.assertEqual(paths.archive.read_bytes(), before)
            state = FunctionalPyramidInstallationStore(
                paths.staging, retention=DEFAULT_LIFECYCLE_RETENTION
            )
            try:
                self.assertIsNone(state.load_delivery_cursor("pure-token"))
                self.assertEqual(state.load_delivery_cursor(completed_token), pinned)
                assert pinned is not None
                assert isinstance(pinned[0].binding, m.CompletedChangeBinding)
                self.assertEqual(pinned[0].binding.refs, refs)
                self.assertEqual(
                    state.load_delivery_cursor("accepted-token"),
                    (
                        accepted,
                        m.DeliveryPosition(
                            m.DeliveryCollection.PARTICIPATION_EFFECTS, 1, digest
                        ),
                    ),
                )
                self.assertEqual(
                    state._connection.execute(
                        "SELECT value FROM meta WHERE key='format_identity'"
                    ).fetchone()[0],
                    FORMAT_IDENTITY,
                )
            finally:
                state.close()

    def test_bound_delivery_cursor_survives_reopen_and_reuses_position(self) -> None:
        selection = m.DeliverySelection(
            selection_id="selection",
            created_at=NOW,
            expires_at=NOW + DEFAULT_LIFECYCLE_RETENTION.context_lifetime,
            state_fingerprint=m.ContentDigest("digest"),
            binding=m.DirectoryReadBinding(
                selector=m.FunctionalPyramidDirectorySelector("repo", "."),
                owner_repository_id="repo",
                placements=(),
                unresolved_count=3,
            ),
        )
        position = m.DeliveryPosition(
            m.DeliveryCollection.UNRESOLVED, 1, selection.state_fingerprint
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = functional_pyramid_installation_path(tmp)
            store = FunctionalPyramidInstallationStore.create(
                path, retention=DEFAULT_LIFECYCLE_RETENTION
            )
            try:
                with store.transaction() as transaction:
                    transaction.write_delivery_selection(selection)
                    self.assertEqual(
                        transaction.issue_delivery_cursor(
                            "selection", position, "cur-1"
                        ),
                        "cur-1",
                    )
            finally:
                store.close()
            store = FunctionalPyramidInstallationStore(
                path, retention=DEFAULT_LIFECYCLE_RETENTION
            )
            try:
                self.assertEqual(
                    store.load_delivery_cursor("cur-1"), (selection, position)
                )
                self.assertIsNone(store.load_delivery_cursor("cur-unknown"))
                with store.transaction() as transaction:
                    self.assertEqual(
                        transaction.issue_delivery_cursor(
                            "selection", position, "cur-2"
                        ),
                        "cur-1",
                    )
                self.assertEqual(store.reap_expired(NOW), 0)
                self.assertEqual(
                    store.load_delivery_cursor("cur-1"), (selection, position)
                )
                self.assertEqual(store.reap_expired(selection.expires_at), 1)
                self.assertIsNone(store.load_delivery_cursor("cur-1"))
                self.assertEqual(
                    store._connection.execute(
                        "SELECT COUNT(*) FROM delivery_cursors"
                    ).fetchone()[0],
                    0,
                )
            finally:
                store.close()

    def test_pending_receipt_identity_requires_valid_administrative_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "install.json"
            self.assertEqual(
                pending_participation(path.parent, lambda _: None, lambda *_: ()),
                (False, None),
            )
            member = m.FunctionalPyramidMemberIntent(
                repository_id="repo",
                declaration_sources=(m.EvidenceRequest("decl.json"),),
            )
            candidate = m.FunctionalPyramidCandidateSelector(
                m.FunctionalPyramidAction.ACTIVATE, (member,)
            )
            receipt = m.FunctionalPyramidReceipt(
                request_id=m.RequestId("governed:original"),
                content_digest=functional_pyramid_record_digest(
                    action=candidate.action,
                    members=candidate.members,
                    pyramid_id=None,
                    expected_version=None,
                    repository_id=None,
                ),
                committed_at=NOW,
                action=candidate.action,
                pyramid_id=m.FunctionalPyramidId("fp:governed:original"),
                version=m.FunctionalPyramidVersion(1),
                members=(
                    m.FunctionalPyramidMemberView(
                        repository_id="repo",
                        declaration_refs=(
                            m.EvidenceRef(
                                evidence_id=m.EvidenceId("decl"),
                                repository_id="repo",
                                source_kind=m.EvidenceSourceKind.CONFIGURATION,
                                locator="decl.json",
                                revision_or_fingerprint="digest",
                            ),
                        ),
                    ),
                ),
                participation_effects=(),
                dependency_effects=m.AcceptedDependencyEffects(()),
            )
            selector = m.FunctionalPyramidReceiptSelector(receipt.request_id)
            outer = {
                "install_version": INSTALL_VERSION,
                "repos": [],
                "host_registration": {},
            }
            pending = {
                "repositories": {"repo": {}},
                "members": m.to_canonical((member,)),
                "candidate": m.to_canonical(candidate),
                "request_id": receipt.request_id.value,
                "prior_pyramid_id": None,
                "prior_version": None,
            }

            def observed(payload, retained=receipt, historical=None):
                path.write_text(json.dumps(payload), encoding="utf-8")
                return pending_participation(
                    path.parent,
                    lambda key: retained if key == receipt.request_id else None,
                    lambda *_: (
                        (() if retained is None else retained.members)
                        if historical is None
                        else historical
                    ),
                )

            self.assertEqual(observed(outer), (True, None))
            self.assertEqual(observed({**outer, PENDING: pending}), (True, selector))
            self.assertEqual(
                observed({**outer, PENDING: pending}, None), (True, selector)
            )
            self.assertEqual(
                observed({**outer, PENDING: pending}, None, receipt.members),
                (False, None),
            )
            self.assertEqual(
                observed({**outer, PENDING: pending}, receipt, ()),
                (False, None),
            )
            self.assertEqual(
                observed(
                    {**outer, PENDING: pending},
                    dataclasses.replace(
                        receipt, content_digest=m.ContentDigest("wrong")
                    ),
                ),
                (False, None),
            )
            for malformed in (
                None,
                {},
                {**pending, "members": []},
                {**pending, "repositories": {"other": {}}},
                {**pending, "accepted_version": 2},
                {**pending, "request_id": None},
                {**pending, "restore_intent": {}},
            ):
                self.assertEqual(observed({**outer, PENDING: malformed}), (False, None))
            self.assertEqual(
                observed({**outer, PENDING: {**pending, "accepted_version": 1}}, None),
                (False, None),
            )
            path.write_text("not JSON", encoding="utf-8")
            self.assertEqual(
                pending_participation(
                    path.parent, lambda _: receipt, lambda *_: receipt.members
                ),
                (False, None),
            )

    def test_installation_receipt_retention_is_not_repository_owned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = FunctionalPyramidInstallationStore.create(
                functional_pyramid_installation_path(tmp),
                retention=DEFAULT_LIFECYCLE_RETENTION,
                clock=lambda: NOW,
            )
            self.addCleanup(store.close)
            expired = NOW - datetime.timedelta(seconds=1)
            receipt = m.FunctionalPyramidReceipt(
                request_id=m.RequestId("req-1"),
                content_digest=m.ContentDigest("digest"),
                committed_at=NOW - datetime.timedelta(hours=1),
                action=m.FunctionalPyramidAction.EXCLUDE,
                pyramid_id=None,
                version=None,
                members=(),
                participation_effects=(),
                dependency_effects=m.AcceptedDependencyEffects(()),
            )
            with store.transaction() as transaction:
                transaction.write_receipt(receipt, replay_expires_at=expired)
            self.assertEqual(store.reap_expired(NOW), 0)
            self.assertEqual(store.receipt(receipt.request_id), receipt)
            with store.transaction() as transaction:
                self.assertEqual(
                    transaction.expired_receipts(NOW), ((receipt, expired),)
                )
                self.assertFalse(
                    receipt_reap_eligible(
                        receipt,
                        now=NOW,
                        replay_expires_at=expired,
                        dispositions=(),
                        pending_ownership_verified=True,
                        pending_request=m.FunctionalPyramidReceiptSelector(
                            receipt.request_id
                        ),
                    )
                )
                self.assertEqual(transaction.reap_approved(NOW, ()), 0)
            self.assertEqual(store.receipt(receipt.request_id), receipt)
            from span.shell.filesystem_evidence import FilesystemRegisteredRoots
            from span.shell.functional_pyramid import compose_functional_pyramid_service

            selector = m.FunctionalPyramidReceiptSelector(receipt.request_id)
            for before, after in (
                ((True, None), (True, selector)),
                ((True, selector), (True, None)),
                ((True, None), (False, None)),
            ):
                with self.subTest(before=before, after=after):
                    observations = iter((before, after))
                    service = compose_functional_pyramid_service(
                        state=store,
                        repository_runtime=lambda _: self.fail("unexpected store"),
                        registered_roots=FilesystemRegisteredRoots(
                            {}.__getitem__, lambda: ()
                        ),
                        repository_paths=lambda _: (),
                        clock=lambda: NOW,
                        pending_participation=lambda: next(observations),
                    )
                    self.assertEqual(service.reap_expired(), 0)
                    self.assertEqual(store.receipt(receipt.request_id), receipt)
            with store.transaction() as transaction:
                self.assertTrue(
                    receipt_reap_eligible(
                        receipt,
                        now=NOW,
                        replay_expires_at=expired,
                        dispositions=(),
                        pending_ownership_verified=True,
                    )
                )
                self.assertEqual(
                    transaction.reap_approved(NOW, ((receipt, expired),)), 1
                )
            self.assertIsNone(store.receipt(receipt.request_id))

    def test_full_backup_and_restore_carry_installation_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            source = base / "source"
            source.mkdir()
            installation = FunctionalPyramidInstallationStore.create(
                functional_pyramid_installation_path(source),
                retention=DEFAULT_LIFECYCLE_RETENTION,
            )
            installation.close()

            backup_root = base / "backups"
            artifact = pathlib.Path(
                create_backup(source, backup_root=backup_root, label="fp-state")
            )
            self.assertTrue(
                (artifact / "installation" / "functional-pyramid.db").is_file()
            )
            manifest = json.loads((artifact / "manifest.json").read_text())
            paths = {item["path"] for item in manifest["artifacts"]}
            self.assertIn("installation/functional-pyramid.db", paths)
            report = verify_backup(artifact)
            self.assertTrue(report.ok, report.failures)

            target = base / "target"
            target.mkdir()
            restored = restore_backup(
                artifact,
                target,
                confirm=artifact.name,
                backup_root=base / "pre-restore",
            )
            self.assertIn(
                str(target / "installation" / "functional-pyramid.db"),
                restored.restored,
            )
            reopened = FunctionalPyramidInstallationStore(
                functional_pyramid_installation_path(target),
                retention=DEFAULT_LIFECYCLE_RETENTION,
            )
            reopened.close()

    def test_attached_transaction_rolls_back_state_context_and_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            root = base / "repo"
            root.mkdir()
            repository_path = base / "repo.db"
            repository = LifecycleStore(
                repository_path,
                retention=DEFAULT_LIFECYCLE_RETENTION,
                clock=lambda: NOW,
            )
            self.addCleanup(repository.close)
            repository.register_repository("repo", str(root))

            installation = FunctionalPyramidInstallationStore.create(
                functional_pyramid_installation_path(base),
                retention=DEFAULT_LIFECYCLE_RETENTION,
                clock=lambda: NOW,
            )
            self.addCleanup(installation.close)

            pyramid_id = m.FunctionalPyramidId("fp-rollback")
            version = m.FunctionalPyramidVersion(1)
            member = m.FunctionalPyramidMemberView(
                repository_id="repo",
                declaration_refs=(
                    m.EvidenceRef(
                        evidence_id=m.EvidenceId("decl-fp-rollback"),
                        repository_id="repo",
                        source_kind=m.EvidenceSourceKind.CONFIGURATION,
                        locator=".span/functional-pyramid.json",
                        revision_or_fingerprint="sha256:decl-fp-rollback",
                    ),
                ),
            )
            context = m.InvestigationContext(
                context_id=m.InvestigationContextId("ctx-fp-rollback"),
                repository_id="repo",
                request_id=m.RequestId("effects:ctx-fp-rollback"),
                binding_digest=m.ContentDigest("digest-context"),
                origin=m.ContextOrigin.EVIDENCE_ONLY,
                state=m.ContextState.LIVE,
                scope=m.EvidenceScope(paths=("src/a.py",)),
                created_at=NOW,
                expires_at=NOW + datetime.timedelta(hours=1),
            )
            receipt = m.FunctionalPyramidReceipt(
                request_id=m.RequestId("fp-write"),
                content_digest=m.ContentDigest("digest-write"),
                committed_at=NOW,
                action=m.FunctionalPyramidAction.ACTIVATE,
                pyramid_id=pyramid_id,
                version=version,
                members=(member,),
                participation_effects=(
                    m.FunctionalPyramidParticipationEffect(
                        repository_id="repo",
                        state=m.FunctionalPyramidParticipationState.ACTIVE,
                    ),
                ),
                dependency_effects=m.AcceptedDependencyEffects(()),
            )

            with self.assertRaisesRegex(RuntimeError, "force rollback"):
                with installation.transaction(
                    (("repo", str(repository_path)),)
                ) as transaction:
                    transaction.write_pyramid_version(
                        pyramid_id=pyramid_id,
                        version=version,
                        content_digest=m.ContentDigest("digest-write"),
                        committed_at=NOW,
                        members=(member,),
                        declarations=(
                            (
                                "repo",
                                m.FunctionalPyramidDeclaration(
                                    4,
                                    "test",
                                    m.FunctionalPyramidSourceKind.REPOSITORY,
                                    ".",
                                    (),
                                ),
                            ),
                        ),
                    )
                    transaction.set_current_pyramid(
                        pyramid_id=pyramid_id,
                        version=version,
                        members=(member,),
                    )
                    transaction.write_reestablishment_context(context)
                    transaction.write_receipt(
                        receipt,
                        replay_expires_at=NOW + datetime.timedelta(hours=2),
                    )
                    raise RuntimeError("force rollback")

            self.assertIsNone(installation.active_pyramid_id("repo"))
            self.assertIsNone(installation.pyramid_version(pyramid_id))
            self.assertIsNone(installation.receipt(m.RequestId("fp-write")))
            self.assertIsNone(repository.find_context_by_id("ctx-fp-rollback"))

    def test_concurrent_overlapping_activation_serializes_to_one_active_instance(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = functional_pyramid_installation_path(tmp)
            created = FunctionalPyramidInstallationStore.create(
                path,
                retention=DEFAULT_LIFECYCLE_RETENTION,
                clock=lambda: NOW,
            )
            created.close()
            stores = (
                FunctionalPyramidInstallationStore(
                    path,
                    retention=DEFAULT_LIFECYCLE_RETENTION,
                    clock=lambda: NOW,
                ),
                FunctionalPyramidInstallationStore(
                    path,
                    retention=DEFAULT_LIFECYCLE_RETENTION,
                    clock=lambda: NOW,
                ),
            )
            self.addCleanup(stores[0].close)
            self.addCleanup(stores[1].close)
            member = m.FunctionalPyramidMemberView(
                repository_id="repo",
                declaration_refs=(
                    m.EvidenceRef(
                        evidence_id=m.EvidenceId("decl-concurrent"),
                        repository_id="repo",
                        source_kind=m.EvidenceSourceKind.CONFIGURATION,
                        locator="docs/functional-pyramid.json",
                        revision_or_fingerprint="sha256:decl-concurrent",
                    ),
                ),
            )
            barrier = threading.Barrier(3)
            successes: list[str] = []
            failures: list[BaseException] = []

            def activate(
                store: FunctionalPyramidInstallationStore, pyramid_value: str
            ) -> None:
                try:
                    barrier.wait()
                    pyramid_id = m.FunctionalPyramidId(pyramid_value)
                    version = m.FunctionalPyramidVersion(1)
                    with store.transaction() as transaction:
                        transaction.write_pyramid_version(
                            pyramid_id=pyramid_id,
                            version=version,
                            content_digest=m.ContentDigest(f"digest-{pyramid_value}"),
                            committed_at=NOW,
                            members=(member,),
                            declarations=(
                                (
                                    "repo",
                                    m.FunctionalPyramidDeclaration(
                                        4,
                                        "test",
                                        m.FunctionalPyramidSourceKind.REPOSITORY,
                                        ".",
                                        (),
                                    ),
                                ),
                            ),
                        )
                        transaction.set_current_pyramid(
                            pyramid_id=pyramid_id,
                            version=version,
                            members=(member,),
                        )
                    successes.append(pyramid_value)
                except BaseException as exc:
                    failures.append(exc)

            threads = (
                threading.Thread(target=activate, args=(stores[0], "fp-a")),
                threading.Thread(target=activate, args=(stores[1], "fp-b")),
            )
            for thread in threads:
                thread.start()
            barrier.wait()
            for thread in threads:
                thread.join(timeout=10)
                self.assertFalse(thread.is_alive())

            self.assertEqual(len(successes), 1)
            self.assertEqual(len(failures), 1)
            self.assertIsInstance(failures[0], FunctionalPyramidInstallationStoreError)
            active = stores[0].active_pyramid_id("repo")
            self.assertIsNotNone(active)
            assert active is not None
            self.assertEqual(active.value, successes[0])
            version = m.FunctionalPyramidVersion(1)
            self.assertEqual(
                stores[0].pyramid_declarations(active, version)[0][1].source_id, "test"
            )
            stores[0]._connection.execute(
                "UPDATE functional_pyramid_versions SET declarations_json='[]'"
            )
            with self.assertRaisesRegex(
                FunctionalPyramidInstallationStoreError, "declarations"
            ):
                stores[0].pyramid_declarations(active, version)
            self.assertEqual(
                stores[0]
                ._connection.execute("SELECT COUNT(*) FROM functional_pyramids")
                .fetchone()[0],
                1,
            )

    def test_repository_portable_backup_excludes_installation_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            root = base / "repo"
            root.mkdir()
            data = base / "data"
            data.mkdir()

            repository = LifecycleStore(
                data / "repo.db",
                retention=DEFAULT_LIFECYCLE_RETENTION,
                clock=lambda: NOW,
            )
            repository.register_repository("repo", str(root))
            repository.close()

            installation = FunctionalPyramidInstallationStore.create(
                functional_pyramid_installation_path(data),
                retention=DEFAULT_LIFECYCLE_RETENTION,
            )
            installation.close()

            artifact = pathlib.Path(create_repository_backup(root, data))
            self.assertTrue((artifact / "repo.db").is_file())
            self.assertFalse((artifact / "installation").exists())
            manifest = json.loads((artifact / "manifest.json").read_text())
            self.assertEqual(manifest["artifact"]["path"], "repo.db")


if __name__ == "__main__":
    unittest.main()
