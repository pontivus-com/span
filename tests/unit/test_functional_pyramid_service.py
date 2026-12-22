"""Functional Pyramid Version-4 source/service orchestration tests."""

import asyncio
import contextlib
import dataclasses
import datetime
import unittest
from unittest import mock

from span.core import model as m
from span.core.recording import RecordingConflict, RecordingValidationError
from span.core.schema import record_wire as rw
from span.ports.functional_pyramid import (
    FunctionalPyramidDeclarationInvalid,
    FunctionalPyramidRepositoryUnavailable,
)
from span.service.addressing import AddressingService
from span.service.cancellation import cancellation_scope
from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY, encoded_size
from span.service.functional_pyramid import FunctionalPyramidService
from span.shell.filesystem_evidence import FilesystemRegisteredRoots
from span.shell.sqlite_store.functional_pyramid import (
    FunctionalPyramidInstallationStore,
    InstallationStoreBusyError,
)
from span.shell.sqlite_store.lifecycle import (
    LifecycleStoreDataError,
    LifecycleStoreInvariantError,
    LifecycleStoreOperationalError,
    SchemaVersionError,
)


def _ref(repository_id: str, locator: str) -> m.EvidenceRef:
    return m.EvidenceRef(
        evidence_id=m.EvidenceId(f"ev-{repository_id}-{locator}"),
        repository_id=repository_id,
        source_kind=m.EvidenceSourceKind.CONFIGURATION,
        locator=locator,
        revision_or_fingerprint=f"digest-{repository_id}-{locator}",
    )


def _binding(repository_id: str, locator: str) -> m.AuthorityBinding:
    return m.AuthorityBinding(
        evidence_ref=m.EvidenceRef(
            evidence_id=m.EvidenceId(f"authority-{repository_id}-{locator}"),
            repository_id=repository_id,
            source_kind=m.EvidenceSourceKind.DOCUMENTATION,
            locator=locator,
            revision_or_fingerprint=f"authority-digest-{repository_id}-{locator}",
        ),
        authority_kind=m.AuthorityKind.REPOSITORY_RULE,
        status=m.AuthorityStatus.ACCEPTED,
    )


def _placement(
    repository_id: str,
    locator: str,
    layer: m.FunctionalPyramidLayer,
    scope: str,
) -> m.FunctionalDocumentPlacement:
    return m.FunctionalDocumentPlacement(
        declaring_repository_id=repository_id,
        document=m.FunctionalDocumentRef(
            repository_id=repository_id,
            document_ref=locator,
            layer=layer,
        ),
        scope=scope,
    )


def _declaration(
    repository_id: str,
    *,
    local_scope: str | None = None,
) -> tuple[m.FunctionalPyramidDeclaration, ...]:
    root = _placement(
        repository_id,
        "docs/foundation.md",
        m.FunctionalPyramidLayer.P0,
        ".",
    )
    sources = [
        m.FunctionalPyramidDeclaration(
            version=4,
            source_id=f"{repository_id}:repository",
            kind=m.FunctionalPyramidSourceKind.REPOSITORY,
            scope=".",
            documents=(root.document.identity,),
            placements=(
                m.FunctionalDocumentDeclaration(
                    placement=root,
                    governing_placements=("ROOT",),
                    excluded_subtrees=(),
                ),
            ),
        )
    ]
    if local_scope is not None:
        local = _placement(
            repository_id,
            "docs/design.md",
            m.FunctionalPyramidLayer.P3,
            local_scope,
        )
        sources.append(
            m.FunctionalPyramidDeclaration(
                version=4,
                source_id=f"{repository_id}:{local_scope}",
                kind=m.FunctionalPyramidSourceKind.AREA,
                scope=local_scope,
                documents=(local.document.identity,),
                placements=(
                    m.FunctionalDocumentDeclaration(
                        placement=local,
                        governing_placements=(root,),
                        excluded_subtrees=(),
                    ),
                ),
            )
        )
    return tuple(sources)


class _Declarations:
    def __init__(self) -> None:
        self.bootstrap: tuple[m.EvidenceRef, m.FunctionalPyramidBootstrap] | None = None
        self.results: dict[
            tuple[str, str],
            (
                tuple[
                    m.EvidenceRef,
                    m.FunctionalPyramidDeclaration,
                    tuple[m.FunctionalPyramidFinding, ...],
                ]
                | m.EvidenceSourceFailure
                | Exception
            ),
        ] = {}
        self.calls: list[tuple[str, m.EvidenceRequest]] = []
        self.roots = {"repo-a": "/repos/repo-a", "repo-b": "/repos/repo-b"}
        self.directories: dict[str, set[str]] = {
            "repo-a": {".", "src", "src/service"},
            "repo-b": {".", "src"},
        }

    def read_bootstrap(
        self, repository_id: str
    ) -> tuple[m.EvidenceRef, m.FunctionalPyramidBootstrap] | None:
        del repository_id
        return self.bootstrap

    def directory_exists(self, repository_id: str, directory: str) -> bool:
        return directory in self.directories.get(repository_id, set())

    def declaration_pass(self, verified):
        return contextlib.nullcontext()

    def read_declaration(self, repository_id: str, request: m.EvidenceRequest):
        self.calls.append((repository_id, request))
        result = self.results[(repository_id, request.locator)]
        if isinstance(result, Exception):
            raise result
        return result


class _Authority:
    pass


class _State:
    operational_errors: tuple[type[Exception], ...] = ()

    def __init__(self) -> None:
        self.retention = m.LifecycleRetention(
            context_lifetime=datetime.timedelta(hours=1),
            replay_retention=datetime.timedelta(hours=2),
        )
        self.active: dict[str, m.FunctionalPyramidId] = {}
        self.versions: dict[m.FunctionalPyramidId, m.FunctionalPyramidVersion] = {}
        self.members: dict[
            tuple[m.FunctionalPyramidId, m.FunctionalPyramidVersion],
            tuple[m.FunctionalPyramidMemberView, ...],
        ] = {}
        self.facts = {}
        self.excluded: set[str] = set()
        self.receipts: dict[str, m.FunctionalPyramidReceipt] = {}
        self.transaction_paths: list[tuple[tuple[str, str], ...]] = []
        self.selections: dict[str, m.DeliverySelection] = {}
        self.cursors: dict[str, tuple[str, m.DeliveryPosition]] = {}
        self.repository_stores: dict[str, mock.Mock] = {}

    def repository_store(self, repository_id: str):
        return self.repository_stores[repository_id]

    def load_delivery_cursor(self, cursor_id):
        bound = self.cursors.get(cursor_id)
        if bound is None:
            return None
        selection_id, position = bound
        return self.selections[selection_id], position

    def write_delivery_selection(self, selection):
        self.selections[selection.selection_id] = selection

    def issue_delivery_cursor(self, selection_id, position, cursor_id):
        for issued, value in self.cursors.items():
            if value == (selection_id, position):
                return issued
        self.cursors[cursor_id] = (selection_id, position)
        return cursor_id

    def active_pyramid_id(self, repository_id: str) -> m.FunctionalPyramidId | None:
        return self.active.get(repository_id)

    def pyramid_version(
        self, pyramid_id: m.FunctionalPyramidId
    ) -> m.FunctionalPyramidVersion | None:
        return self.versions.get(pyramid_id)

    def pyramid_members(
        self,
        pyramid_id: m.FunctionalPyramidId,
        version: m.FunctionalPyramidVersion | None = None,
    ) -> tuple[m.FunctionalPyramidMemberView, ...]:
        selected = version or self.versions.get(pyramid_id)
        if selected is None:
            return ()
        return self.members.get((pyramid_id, selected), ())

    def is_excluded(self, repository_id: str) -> bool:
        return repository_id in self.excluded

    def receipt(self, request_id: m.RequestId) -> m.FunctionalPyramidReceipt | None:
        return self.receipts.get(request_id.value)

    @contextlib.contextmanager
    def transaction(self, repository_paths=()):
        paths = tuple(repository_paths)
        self.transaction_paths.append(paths)
        yield self

    def pyramid_declarations(self, pyramid_id, version):
        return self.facts[pyramid_id, version]

    def write_pyramid_version(
        self,
        *,
        pyramid_id,
        version,
        content_digest,
        committed_at,
        members,
        declarations,
    ) -> None:
        self.facts[pyramid_id, version] = declarations
        del content_digest, committed_at
        self.versions[pyramid_id] = version
        self.members[(pyramid_id, version)] = members

    def set_current_pyramid(self, *, pyramid_id, version, members) -> None:
        for repository_id, active_id in tuple(self.active.items()):
            if active_id == pyramid_id:
                del self.active[repository_id]
        for member in members:
            self.active[member.repository_id] = pyramid_id
            self.excluded.discard(member.repository_id)
        self.versions[pyramid_id] = version

    def clear_current_pyramid(self, pyramid_id) -> None:
        for repository_id, active_id in tuple(self.active.items()):
            if active_id == pyramid_id:
                del self.active[repository_id]
        self.versions.pop(pyramid_id, None)

    def set_excluded(self, repository_id: str, excluded: bool) -> None:
        if excluded:
            self.excluded.add(repository_id)
        else:
            self.excluded.discard(repository_id)

    def write_receipt(self, receipt, *, replay_expires_at) -> None:
        del replay_expires_at
        self.receipts[receipt.request_id.value] = receipt

    def write_reestablishment_context(
        self,
        context,
        *,
        source_observation_ids=(),
        discovery_observation_ids=(),
    ) -> None:
        del context, source_observation_ids, discovery_observation_ids


class FunctionalPyramidServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.declarations = _Declarations()
        self.state = _State()
        self.runtime_stores = self.state.repository_stores
        self.runtimes: dict[str, mock.Mock] = {}
        for repository_id in ("repo-a", "repo-b"):
            store = mock.Mock()
            store.operational_errors = (LifecycleStoreOperationalError,)
            store.retention = self.state.retention
            store.require_repository.return_value = f"/repos/{repository_id}"
            store.list_understandings.return_value = ()
            store.current_functional_route_dependents.return_value = ()
            store.support_dependents.return_value = ()
            store.load_authority_bindings.return_value = ()
            evidence = mock.Mock()
            evidence.read_exact.return_value = mock.Mock()
            self.runtime_stores[repository_id] = store
            self.runtimes[repository_id] = mock.Mock(
                repository_id=repository_id,
                root=f"/repos/{repository_id}",
                store=store,
                evidence=evidence,
            )

        self.service = FunctionalPyramidService(
            declarations=self.declarations,
            authority=_Authority(),
        )
        self.admin_service = FunctionalPyramidService(
            declarations=self.declarations,
            authority=_Authority(),
            state=self.state,
            registered_roots=FilesystemRegisteredRoots(
                self.declarations.roots.__getitem__,
                lambda: tuple(sorted(self.declarations.roots)),
            ),
            repository_paths=lambda repository_ids: tuple(
                (repository_id, f"/stores/{repository_id}.db")
                for repository_id in sorted(repository_ids)
            ),
            repository_runtime=lambda repository_id: self.runtimes[repository_id],
            clock=lambda: datetime.datetime(
                2026, 11, 21, 0, 0, tzinfo=datetime.timezone.utc
            ),
        )

    def _install_v3(
        self,
        repository_id: str,
        *,
        local_scope: str | None = None,
        locator: str = "decl.json",
    ) -> m.FunctionalPyramidMemberIntent:
        declarations = _declaration(repository_id, local_scope=local_scope)
        requests = []
        for index, declaration in enumerate(declarations):
            source = locator if index == 0 else f"{locator}.area"
            self.declarations.results[(repository_id, source)] = (
                _ref(repository_id, source),
                declaration,
                (),
            )
            requests.append(m.EvidenceRequest(source))
        bindings = [_binding(repository_id, "docs/foundation.md")]
        if local_scope is not None:
            bindings.append(_binding(repository_id, "docs/design.md"))
        self.runtime_stores[repository_id].load_authority_bindings.return_value = tuple(
            bindings
        )
        return m.FunctionalPyramidMemberIntent(
            repository_id=repository_id,
            declaration_sources=tuple(requests),
        )

    def _active_member(
        self, repository_id: str, locator: str = "decl.json"
    ) -> m.FunctionalPyramidMemberView:
        return m.FunctionalPyramidMemberView(
            repository_id=repository_id,
            declaration_refs=(_ref(repository_id, locator),),
        )

    def test_route_change_uses_index_and_retained_member_owners(self) -> None:
        pyramid_id = m.FunctionalPyramidId("fp-change")
        version = m.FunctionalPyramidVersion(2)
        self.state.active["repo-a"] = pyramid_id
        self.state.versions[pyramid_id] = version
        self.state.members[(pyramid_id, m.FunctionalPyramidVersion(1))] = (
            self._active_member("repo-a"),
            self._active_member("repo-b"),
        )
        self.state.members[(pyramid_id, version)] = (self._active_member("repo-a"),)
        self.declarations.roots["unrelated"] = "/repos/unrelated"
        owner = "repo-b"
        store = self.runtime_stores[owner]
        surface = m.SurfaceKey(owner, m.SurfaceKind.FILE, "src/code.py")
        scope = m.EvidenceScope(paths=("src/code.py",))
        ref = m.ConclusionRevisionRef(
            m.UnderstandingId("u-route"),
            m.ConclusionId("c-route"),
            m.ConclusionRevisionNumber(1),
        )
        dependency = m.FunctionalRouteSupport(
            owner, pyramid_id, scope, m.FunctionalRouteIdentity("route")
        )
        revision = m.ConclusionRevision(
            ref.understanding_id,
            ref.conclusion_id,
            ref.revision,
            m.UnderstandingVersionNumber(1),
            m.SupportedConclusion(
                "governed behavior", m.AssertionNature.NORMATIVE, scope, (dependency,)
            ),
            m.SemanticBasis(m.DerivationKind.EXPLICIT_EVIDENCE, "read", ()),
        )
        store.current_functional_route_dependents.return_value = (ref,)
        store.get_understanding.return_value = m.Understanding(
            ref.understanding_id,
            owner,
            surface,
            "question",
            scope,
            m.UnderstandingVersionNumber(1),
            datetime.datetime(2026, 11, 21, tzinfo=datetime.timezone.utc),
        )
        store.get_version_conclusions.return_value = (revision,)
        with mock.patch.object(
            self.admin_service,
            "support_route",
            return_value=(
                m.FunctionalPyramidParticipation(
                    m.FunctionalPyramidParticipationState.UNCONFIGURED
                ),
                None,
            ),
        ) as qualify:
            self.assertEqual(
                self.admin_service.changed_route_identities(
                    "repo-a", m.EvidenceScope(paths=("decl.json-other",))
                ),
                (),
            )
            store.current_functional_route_dependents.assert_not_called()
            self.assertEqual(
                self.admin_service.changed_route_identities(
                    "repo-a", m.EvidenceScope(paths=("decl.json",))
                ),
                (),
            )
            qualify.assert_not_called()
            for changed in (
                m.EvidenceScope(),
                m.EvidenceScope(paths=(".",)),
            ):
                with self.subTest(changed=changed):
                    self.assertEqual(
                        self.admin_service.changed_route_identities("repo-a", changed),
                        (dependency.route_identity,),
                    )
            qualify.assert_called_with(dependency, surface)
        store.list_understandings.assert_not_called()
        store.get_conclusions.assert_not_called()
        store.get_version_conclusions.assert_called_with("u-route", 1)
        store.get_version_conclusions.return_value = ()
        with self.assertRaisesRegex(OSError, "indexed current route revision"):
            self.admin_service.changed_route_identities("repo-a", m.EvidenceScope())
        store.current_functional_route_dependents.side_effect = OSError("index")
        with self.assertRaisesRegex(OSError, "index"):
            self.admin_service.changed_route_identities("repo-a", m.EvidenceScope())

    def _candidate_for_decl(self) -> m.FunctionalPyramidCandidate:
        intent = m.FunctionalPyramidMemberIntent(
            "repo-a", (m.EvidenceRequest("decl.json"),)
        )
        return self.admin_service.candidate(
            m.FunctionalPyramidCandidateSelector(
                action=m.FunctionalPyramidAction.ACTIVATE, members=(intent,)
            )
        )

    def test_optional_bootstrap_absence_does_not_imply_exclusion(self) -> None:
        self.assertIsNone(self.service.discover_bootstrap("repo-a"))

    def test_ranged_candidate_source_is_validation_only(self) -> None:
        intent = m.FunctionalPyramidMemberIntent(
            repository_id="repo-a",
            declaration_sources=(
                m.EvidenceRequest(
                    "decl.json",
                    ranges=(m.SourceRange(1, 3),),
                ),
            ),
        )
        members, declarations, available, validation, graph = (
            self.service.load_candidate_members((intent,))
        )
        self.assertEqual(self.declarations.calls, [])
        self.assertEqual(members, ())
        self.assertEqual(declarations, ())
        self.assertEqual(available, frozenset({"repo-a"}))
        self.assertEqual(
            {item.reason for item in validation},
            {m.FunctionalPyramidValidationReason.INVALID_DECLARATION_SOURCE},
        )
        self.assertEqual(graph, ())

    def test_candidate_retired_source_is_validation_error_only(self) -> None:
        for version in (1, 2, 3):
            with self.subTest(version=version):
                self.declarations.results[("repo-a", "decl.json")] = (
                    FunctionalPyramidDeclarationInvalid(
                        "unsupported", unsupported_version=version
                    )
                )
                candidate = self._candidate_for_decl()
                self.assertFalse(candidate.activation_ready)
                self.assertEqual(
                    {item.reason for item in candidate.validation_findings},
                    {m.FunctionalPyramidPublicReason.DECLARATION_INVALID},
                )
                self.assertEqual(candidate.graph_findings, ())

    def test_recoverable_bad_scope_is_graph_only(self) -> None:
        finding = m.FunctionalPyramidFinding(
            reason=m.FunctionalPyramidFindingReason.INVALID_PLACEMENT_SCOPE,
            repository_id="repo-a",
            declaration_locator="decl.json",
            detail="bad scope",
            recovery="declare canonical scope",
        )
        self.declarations.results[("repo-a", "decl.json")] = (
            _ref("repo-a", "decl.json"),
            _declaration("repo-a")[0],
            (finding,),
        )
        self.runtime_stores["repo-a"].load_authority_bindings.return_value = (
            _binding("repo-a", "docs/foundation.md"),
        )
        candidate = self._candidate_for_decl()
        self.assertFalse(candidate.activation_ready)
        self.assertEqual(candidate.validation_findings, ())
        self.assertEqual(
            {item.reason for item in candidate.graph_findings},
            {m.FunctionalPyramidPublicReason.DECLARATION_INVALID},
        )

    def test_repository_unavailability_is_graph_state(self) -> None:
        self.declarations.results[("repo-a", "decl.json")] = (
            FunctionalPyramidRepositoryUnavailable("offline")
        )
        candidate = self._candidate_for_decl()
        self.assertEqual(candidate.validation_findings, ())
        self.assertIn(
            m.FunctionalPyramidPublicReason.GOVERNANCE_UNAVAILABLE,
            {item.reason for item in candidate.graph_findings},
        )

    def test_valid_candidate_is_pure_and_ready(self) -> None:
        intent = self._install_v3("repo-a")
        candidate = self.admin_service.candidate(
            m.FunctionalPyramidCandidateSelector(
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(intent,),
            )
        )
        self.assertTrue(candidate.activation_ready)
        self.assertEqual(candidate.validation_findings, ())
        self.assertEqual(candidate.graph_findings, ())
        self.assertEqual(self.state.active, {})
        self.assertEqual(self.state.versions, {})
        self.assertEqual(self.state.receipts, {})

    def test_status_keeps_active_retired_instance_active_but_degraded(self) -> None:
        pyramid_id = m.FunctionalPyramidId("fp-retired")
        version = m.FunctionalPyramidVersion(1)
        self.state.active["repo-a"] = pyramid_id
        self.state.versions[pyramid_id] = version
        self.state.members[(pyramid_id, version)] = (self._active_member("repo-a"),)
        selector = m.FunctionalPyramidSelector(repository_id="repo-a")
        for retired in (1, 2, 3):
            with self.subTest(retired=retired):
                self.declarations.results[("repo-a", "decl.json")] = (
                    FunctionalPyramidDeclarationInvalid(
                        "unsupported", unsupported_version=retired
                    )
                )
                status = self.admin_service.status(selector)
                self.assertEqual(
                    status.state, m.FunctionalPyramidParticipationState.ACTIVE
                )
                self.assertEqual(status.health, m.FunctionalPyramidHealth.DEGRADED)
                self.assertIn(
                    m.FunctionalPyramidPublicReason.DECLARATION_INVALID,
                    {finding.reason for finding in status.findings},
                )

    def test_status_projects_unconfigured_excluded_and_rejects_unknown(self) -> None:
        self.assertEqual(
            self.admin_service.status(
                m.FunctionalPyramidSelector(repository_id="repo-a")
            ),
            m.FunctionalPyramidStatus(
                state=m.FunctionalPyramidParticipationState.UNCONFIGURED
            ),
        )
        self.state.excluded.add("repo-a")
        self.assertEqual(
            self.admin_service.status(
                m.FunctionalPyramidSelector(repository_id="repo-a")
            ),
            m.FunctionalPyramidStatus(
                state=m.FunctionalPyramidParticipationState.EXCLUDED
            ),
        )
        with self.assertRaises(RecordingValidationError):
            self.admin_service.status(
                m.FunctionalPyramidSelector(repository_id="unknown")
            )

    def test_directory_lookup_rejects_non_directory(self) -> None:
        result = self.admin_service.record(
            request_id=m.RequestId("activate-dir"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a", local_scope="src/service"),),
        )
        assert result.pyramid_id is not None
        with self.assertRaises(RecordingValidationError):
            self.admin_service.directory(
                m.FunctionalPyramidDirectorySelector("repo-a", "not-a-directory")
            )

    def test_directory_lookup_returns_document_placements(self) -> None:
        self.admin_service.record(
            request_id=m.RequestId("activate-dir-view"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a", local_scope="src/service"),),
        )
        view = self.admin_service.directory(
            m.FunctionalPyramidDirectorySelector("repo-a", "src/service")
        )
        assert isinstance(view, m.FunctionalPyramidView)
        self.assertEqual(
            tuple(placement.document.path for placement in view.placements),
            ("docs/foundation.md", "docs/design.md"),
        )

    def test_cancelled_route_stops_before_accepted_lookup(self) -> None:
        service = self.admin_service
        service.record(
            request_id=m.RequestId("cancel-route"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a", local_scope="src"),),
        )
        surface = m.SurfaceKey("repo-a", m.SurfaceKind.FILE, "src/code.py")
        scope = m.EvidenceScope(paths=(surface.locator,))
        self.declarations.calls.clear()
        with (
            cancellation_scope(lambda: True),
            self.assertRaises(asyncio.CancelledError),
        ):
            service.route("repo-a", surface, scope)
        self.assertEqual(len(self.declarations.calls), 0)
        self.assertIsInstance(
            service.route("repo-a", surface, scope), m.FunctionalPyramidResolution
        )

    def test_matching_support_and_orientation_share_only_one_obtain(self) -> None:
        service = self.admin_service
        service.record(
            request_id=m.RequestId("shared-observation"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a", local_scope="src"),),
        )
        surface = m.SurfaceKey("repo-a", m.SurfaceKind.FILE, "src/code.py")
        scope = m.EvidenceScope(paths=(surface.locator,))
        self.declarations.calls.clear()
        loader = self.runtime_stores["repo-a"].load_authority_bindings
        loader.reset_mock()
        with (
            service.route_observation(),
            mock.patch.object(
                self.state, "pyramid_members", wraps=self.state.pyramid_members
            ) as membership,
        ):
            route = service.route("repo-a", surface, scope)
            assert isinstance(route, m.FunctionalPyramidResolution)
            self.assertEqual(service.orientation("repo-a", surface, scope), route.view)
            sibling = m.SurfaceKey("repo-a", m.SurfaceKind.FILE, "src/sibling.py")
            with mock.patch(
                "span.core.functional_pyramid._direct_selection",
                side_effect=AssertionError("repeated directory selection"),
            ):
                other = service.route(
                    "repo-a", sibling, m.EvidenceScope(paths=(sibling.locator,))
                )
            membership.assert_called_once()
            loader.assert_called_once_with("repo-a")
            self.assertEqual(other.view.placements, route.view.placements)
            self.assertIs(other.view.placements, route.view.placements)
            self.assertEqual(
                other.provenance[0].semantic_scope, other.view.semantic_scope
            )
            self.assertEqual(other.identity, route.identity)
            self.assertNotEqual(other.view.semantic_scope, route.view.semantic_scope)
            self.assertEqual(len(self.declarations.calls), 0)
            other_scope = m.EvidenceScope(paths=("other.py",))
            self.assertEqual(
                service.route("repo-a", surface, other_scope).view.semantic_scope,
                other_scope,
            )
            outside = m.SurfaceKey("repo-a", m.SurfaceKind.FILE, "other.py")
            changed = service.route(
                "repo-a", outside, m.EvidenceScope(paths=("other.py",))
            )
            self.assertNotEqual(changed.identity, route.identity)
            self.assertNotEqual(changed.view.placements, route.view.placements)
            self.assertEqual(len(self.declarations.calls), 0)
        self.runtime_stores["repo-a"].load_authority_bindings.side_effect = (
            LifecycleStoreOperationalError("offline")
        )
        with service.route_observation():
            self.assertIsInstance(
                service.orientation("repo-a", surface, scope),
                m.FunctionalPyramidUnavailable,
            )
        self.assertEqual(len(self.declarations.calls), 0)

    def test_observation_shares_members_but_separates_repository_roots(self) -> None:
        service = self.admin_service
        service.record(
            request_id=m.RequestId("mixed-owners"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=tuple(self._install_v3(owner) for owner in ("repo-a", "repo-b")),
        )
        scope = m.EvidenceScope(paths=("README.md",))
        with mock.patch.object(
            self.state, "pyramid_members", wraps=self.state.pyramid_members
        ) as members:
            for expected in (1, 2):
                with service.route_observation():
                    views = [
                        service.orientation(
                            owner,
                            m.SurfaceKey(owner, m.SurfaceKind.FILE, "README.md"),
                            scope,
                        )
                        for owner in ("repo-a", "repo-b")
                    ]
                    self.assertNotEqual(views[0].placements, views[1].placements)
                    self.assertEqual(members.call_count, expected)

    def test_working_declarations_do_not_replace_accepted_facts(self) -> None:
        service = self.admin_service
        service.record(
            request_id=m.RequestId("projection"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a", local_scope="src"),),
        )
        surface = m.SurfaceKey("repo-a", m.SurfaceKind.FILE, "src/code.py")
        scope = m.EvidenceScope(paths=(surface.locator,))
        self.declarations.calls.clear()
        first = service.route("repo-a", surface, scope)
        assert isinstance(first, m.FunctionalPyramidResolution)
        initial = service._verified
        self.assertIsNotNone(initial)
        self.assertEqual(service.route("repo-a", surface, scope), first)
        self.assertIs(service._verified, initial)
        self.assertEqual(len(self.declarations.calls), 0)
        service.discard_structure()
        self.assertEqual(service.route("repo-a", surface, scope), first)
        self.assertIsNot(service._verified, initial)
        self._install_v3("repo-a", local_scope="lib")
        ref, decl, issues = self.declarations.results["repo-a", "decl.json.area"]
        import dataclasses

        self.declarations.results["repo-a", "decl.json.area"] = (
            dataclasses.replace(ref, revision_or_fingerprint="different"),
            decl,
            issues,
        )
        service.discard_structure()
        changed = service.route("repo-a", surface, scope)
        self.assertEqual(first, changed)
        self.assertEqual(self.declarations.calls, [])
        self.assertEqual(
            service.status(m.FunctionalPyramidSelector(repository_id="repo-a")).health,
            m.FunctionalPyramidHealth.DEGRADED,
        )
        self.declarations.results["repo-a", "decl.json"] = (
            FunctionalPyramidDeclarationInvalid("broken")
        )
        status = service.status(m.FunctionalPyramidSelector(repository_id="repo-a"))
        self.assertEqual(status.health, m.FunctionalPyramidHealth.DEGRADED)
        _, findings = service.health(self.state.pyramid_members(status.pyramid_id))
        self.assertEqual(
            {
                f.declaration_locator
                for f in findings
                if f.reason is m.FunctionalPyramidFindingReason.INVALID_DECLARATION
                and f.declaration_locator
            },
            {"decl.json", "decl.json.area"},
        )
        self.declarations.calls.clear()
        self.declarations.results["repo-a", "decl.json"] = (
            FunctionalPyramidRepositoryUnavailable("repo-a")
        )
        self.assertEqual(service.route("repo-a", surface, scope), changed)
        self.assertEqual(self.declarations.calls, [])
        self.assertEqual(
            service.status(m.FunctionalPyramidSelector(repository_id="repo-a")).health,
            m.FunctionalPyramidHealth.DEGRADED,
        )

    def test_scoped_binding_preserves_full_membership_and_health(self) -> None:
        self.admin_service.record(
            request_id=m.RequestId("scoped-authority"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(
                self._install_v3("repo-a", local_scope="src"),
                self._install_v3("repo-b"),
            ),
        )
        self.declarations.calls.clear()
        local = self.runtimes["repo-a"].evidence.is_available
        remote = self.runtimes["repo-b"].evidence.is_available
        local.reset_mock()
        remote.reset_mock()
        remote.return_value = False
        loader = self.runtime_stores["repo-b"].load_authority_bindings
        loader.reset_mock()
        loader.side_effect = LifecycleStoreDataError("corrupt unrelated bindings")
        surface = m.SurfaceKey("repo-a", m.SurfaceKind.FILE, "README.md")
        scope = m.EvidenceScope(paths=("README.md",))
        semantic = self.admin_service.orientation("repo-a", surface, scope)
        directory = self.admin_service.directory(
            m.FunctionalPyramidDirectorySelector("repo-a", ".")
        )
        for view in (semantic, directory):
            assert isinstance(view, m.FunctionalPyramidView)
            self.assertEqual(view.status, m.FunctionalPyramidRouteStatus.RESOLVED)
        self.assertEqual(
            [repo for repo, _ in self.declarations.calls].count("repo-b"), 0
        )
        self.assertEqual(
            local.call_args_list, [mock.call("repo-a", "docs/foundation.md")] * 2
        )
        remote.assert_not_called()
        loader.assert_not_called()

        loader.side_effect = None
        status = self.admin_service.status(
            m.FunctionalPyramidSelector(repository_id="repo-a")
        )
        self.assertEqual(status.health, m.FunctionalPyramidHealth.DEGRADED)
        remote.assert_called_once_with("repo-b", "docs/foundation.md")
        loader.assert_called_once_with("repo-b")
        required = self.runtime_stores["repo-a"].load_authority_bindings
        required.side_effect = LifecycleStoreOperationalError("offline")
        self.assertIsInstance(
            self.admin_service.orientation("repo-a", surface, scope),
            m.FunctionalPyramidUnavailable,
        )
        self.assertIsInstance(
            self.admin_service.route("repo-a", surface, scope),
            m.FunctionalPyramidUnavailable,
        )
        required.side_effect = LifecycleStoreDataError("malformed binding")
        self.assertIsInstance(
            self.admin_service.orientation("repo-a", surface, scope),
            m.FunctionalPyramidUnavailable,
        )
        required.side_effect = LifecycleStoreInvariantError("invalid store use")
        with self.assertRaises(LifecycleStoreInvariantError):
            self.admin_service.orientation("repo-a", surface, scope)

    def test_scoped_binding_follows_document_owner_across_members(self) -> None:
        local = self._install_v3("repo-a")
        remote = self._install_v3("repo-b")
        ref, declaration, _ = self.declarations.results[("repo-a", "decl.json")]
        root = declaration.placements[0]
        document = dataclasses.replace(root.placement.document, repository_id="repo-b")
        placement = dataclasses.replace(root.placement, document=document)
        self.declarations.results[("repo-a", "decl.json")] = (
            ref,
            dataclasses.replace(
                declaration,
                documents=(document.identity,),
                placements=(dataclasses.replace(root, placement=placement),),
            ),
            (),
        )
        self.admin_service.record(
            request_id=m.RequestId("foreign-owner"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(local, remote),
        )
        local_loader = self.runtime_stores["repo-a"].load_authority_bindings
        remote_loader = self.runtime_stores["repo-b"].load_authority_bindings
        local_loader.reset_mock()
        remote_loader.reset_mock()
        selector = m.FunctionalPyramidDirectorySelector("repo-a", ".")
        view = self.admin_service.directory(selector)
        assert isinstance(view, m.FunctionalPyramidView)
        self.assertEqual(view.status, m.FunctionalPyramidRouteStatus.RESOLVED)
        self.assertEqual(view.placements[0].document_repository_id, "repo-b")
        local_loader.assert_not_called()
        remote_loader.assert_called_once_with("repo-b")
        # A readable declaration does not guarantee that its owner's store
        # can still be opened when this route first needs the document.
        from span.shell.context import RepositoryNotInitialized
        from span.shell.functional_pyramid import compose_functional_pyramid_service

        open_owner = mock.Mock(side_effect=RepositoryNotInitialized("repo-b"))
        with mock.patch(
            "span.shell.functional_pyramid.FilesystemFunctionalPyramidDeclarations",
            return_value=self.declarations,
        ):
            service = compose_functional_pyramid_service(
                state=self.state,
                repository_runtime=open_owner,
                registered_roots=FilesystemRegisteredRoots(
                    self.declarations.roots.__getitem__,
                    lambda: tuple(self.declarations.roots),
                ),
                repository_paths=mock.Mock(),
            )
        orientation = service.orientation(
            "repo-a",
            m.SurfaceKey("repo-a", m.SurfaceKind.FILE, "README.md"),
            m.EvidenceScope(paths=("README.md",)),
        )
        open_owner.assert_called_once_with("repo-b")
        self.assertIsInstance(orientation, m.FunctionalPyramidUnavailable)
        open_owner.side_effect = SchemaVersionError("offline transition required")
        with self.assertRaises(SchemaVersionError):
            service.directory(selector)

        remote_loader.return_value *= 2
        ambiguous = self.admin_service.directory(selector)
        assert isinstance(ambiguous, m.FunctionalPyramidView)
        self.assertEqual(ambiguous.status, m.FunctionalPyramidRouteStatus.UNRESOLVED)

    def test_unavailable_document_affects_every_disjoint_coverage_branch(self) -> None:
        intent = self._install_v3("repo-a", local_scope="src")
        self.declarations.results[("repo-a", "ui.json")] = (
            _ref("repo-a", "ui.json"),
            _declaration("repo-a", local_scope="ui")[1],
            (),
        )
        self.declarations.directories["repo-a"].add("ui")
        self.admin_service.record(
            request_id=m.RequestId("shared-document"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(
                dataclasses.replace(
                    intent,
                    declaration_sources=(
                        *intent.declaration_sources,
                        m.EvidenceRequest("ui.json"),
                    ),
                ),
            ),
        )
        self.runtimes["repo-a"].evidence.is_available.side_effect = (
            lambda _, locator: locator != "docs/design.md"
        )
        for directory in ("src", "ui"):
            with self.subTest(directory=directory):
                view = self.admin_service.directory(
                    m.FunctionalPyramidDirectorySelector("repo-a", directory)
                )
                assert isinstance(view, m.FunctionalPyramidView)
                self.assertEqual(view.status, m.FunctionalPyramidRouteStatus.UNRESOLVED)

    def test_unrelated_unresolvable_registered_root_does_not_block_route(self) -> None:
        import pathlib
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            unrelated = pathlib.Path(tmp) / "unrelated"
            unrelated.symlink_to(unrelated)
            self.declarations.roots["repo-b"] = str(unrelated)
            self.admin_service.record(
                request_id=m.RequestId("activate-independent"),
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(self._install_v3("repo-a", local_scope="src"),),
            )
            view = self.admin_service.directory(
                m.FunctionalPyramidDirectorySelector("repo-a", "src")
            )
            assert isinstance(view, m.FunctionalPyramidView)
            self.assertEqual(view.status, m.FunctionalPyramidRouteStatus.RESOLVED)
            self.assertEqual(
                tuple(item.document.path for item in view.placements),
                ("docs/foundation.md", "docs/design.md"),
            )

    def test_nested_directory_uses_child_participation(self) -> None:
        self.declarations.roots["repo-b"] = "/repos/repo-a/nested"
        enclosing = self.admin_service.record(
            request_id=m.RequestId("activate-parent"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a"),),
        )
        alias = m.FunctionalPyramidDirectorySelector("repo-a", "nested/src")
        direct = m.FunctionalPyramidDirectorySelector("repo-b", "src")
        for state in (
            m.FunctionalPyramidParticipationState.UNCONFIGURED,
            m.FunctionalPyramidParticipationState.EXCLUDED,
        ):
            if state is m.FunctionalPyramidParticipationState.EXCLUDED:
                self.admin_service.record(
                    request_id=m.RequestId("exclude-child"),
                    action=m.FunctionalPyramidAction.EXCLUDE,
                    repository_id="repo-b",
                )
            with self.subTest(state=state):
                result = self.admin_service.directory(alias)
                self.assertEqual(result, self.admin_service.directory(direct))
                self.assertEqual(
                    result,
                    m.FunctionalPyramidParticipation(
                        state,
                        resolved_repository_id="repo-b",
                        directory=m.FunctionalPyramidPath("repo-a", "nested/src"),
                    ),
                )
        separate = self.admin_service.record(
            request_id=m.RequestId("activate-child"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-b", local_scope="src"),),
        )
        self.assertNotEqual(enclosing.pyramid_id, separate.pyramid_id)
        parent = self.admin_service.directory(alias)
        child = self.admin_service.directory(direct)
        self.assertIsInstance(child, m.FunctionalPyramidView)
        self.assertEqual(parent, child)
        assert isinstance(child, m.FunctionalPyramidView)
        self.assertEqual(child.resolved_repository_id, "repo-b")
        self.assertEqual(
            child.directory, m.FunctionalPyramidPath("repo-a", "nested/src")
        )
        self.assertEqual(
            tuple(item.document for item in child.placements),
            (
                m.FunctionalPyramidPath("repo-a", "nested/docs/foundation.md"),
                m.FunctionalPyramidPath("repo-a", "nested/docs/design.md"),
            ),
        )
        self.assertEqual(
            tuple(item.document_repository_id for item in child.placements),
            ("repo-b", "repo-b"),
        )

    def test_record_addressing_keeps_semantic_ids_and_checks_nested_paths(self):
        roots = {"parent": "/repos/parent", "child": "/repos/parent/nested"}
        addressing = AddressingService(
            FilesystemRegisteredRoots(roots.__getitem__, lambda: tuple(roots))
        )
        roots["literal"] = "/repos/parent/nested:member"
        request = m.AskRequest(
            repository_id="parent",
            request_id="literal",
            surface=m.SurfaceReference(m.SurfaceKind.FILE, "nested:member/a.py"),
            evidence=(m.EvidenceRequest("nested:member/a.py"),),
        )
        addressed_file = addressing.obtain(request)
        self.assertEqual(addressed_file.repository_id, "literal")
        self.assertEqual(
            addressed_file.surface, m.SurfaceReference(m.SurfaceKind.FILE, "a.py")
        )
        self.assertEqual(addressed_file.evidence, (m.EvidenceRequest("a.py"),))
        create = rw.RecordRequestWire(
            request_id="child-create",
            kind=m.RecordKind.UNDERSTANDING,
            repository_id="parent",
            question="What does this file do?",
            scope_paths=("nested/src/a.py",),
            conclusion="A supported conclusion.",
            support=(rw.SourceSupportWire("nested/src/a.py"),),
        )
        addressed = addressing.record(create)
        self.assertEqual(addressed.repository_id, "child")
        self.assertEqual(addressed.scope_paths, ("src/a.py",))
        self.assertEqual(addressed.support, (rw.SourceSupportWire("src/a.py"),))
        with self.assertRaises(RecordingValidationError):
            addressing.record(
                dataclasses.replace(
                    create, support=(rw.SourceSupportWire("src/parent.py"),)
                )
            )
        with self.assertRaises(RecordingValidationError):
            addressing.record(
                dataclasses.replace(
                    create, surface=rw.SurfaceWire(m.SurfaceKind.SERVICE, "nested")
                )
            )
        update = rw.RecordRequestWire(
            request_id="parent-update",
            kind=m.RecordKind.UNDERSTANDING,
            repository_id="parent",
            understanding_id="u-parent",
            expected_version=1,
            actions=rw.RecordActionsWire(
                correct=(
                    rw.CorrectConclusionWire(
                        conclusion_id="c",
                        conclusion="Corrected content.",
                        support=(rw.SourceSupportWire("nested/src/a.py"),),
                    ),
                ),
            ),
        )
        with self.assertRaises(RecordingValidationError):
            addressing.record(update)
        bound = dataclasses.replace(
            update,
            repository_id=None,
            context=m.InvestigationContextRef(
                "parent", m.InvestigationContextId("ctx")
            ),
        )
        with self.assertRaises(RecordingValidationError):
            addressing.record(bound)

    def test_equal_registered_roots_are_ambiguous(self) -> None:
        self.declarations.roots["repo-b"] = self.declarations.roots["repo-a"]
        with self.assertRaises(RecordingValidationError):
            self.admin_service.directory(
                m.FunctionalPyramidDirectorySelector("repo-a", "src")
            )

    def test_directory_continuation_recovers_every_placement(self) -> None:
        intent = self._install_v3("repo-a")
        ref, declaration, _ = self.declarations.results[("repo-a", "decl.json")]
        root = declaration.placements[0].placement
        extra = tuple(
            _placement(
                "repo-a", f"docs/rule-{i:03d}.md", m.FunctionalPyramidLayer.P1, "."
            )
            for i in range(20)
        )
        declaration = dataclasses.replace(
            declaration,
            documents=declaration.documents
            + tuple(item.document.identity for item in extra),
            placements=declaration.placements
            + tuple(
                m.FunctionalDocumentDeclaration(
                    placement=item, governing_placements=(root,), excluded_subtrees=()
                )
                for item in extra
            ),
        )
        self.declarations.results[("repo-a", "decl.json")] = (ref, declaration, ())
        store = self.runtime_stores["repo-a"]
        store.load_authority_bindings.return_value += tuple(
            _binding("repo-a", item.document.document_ref) for item in extra
        )
        self.admin_service.record(
            request_id=m.RequestId("paged-activation"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(intent, self._install_v3("repo-b")),
        )
        remote = self.runtime_stores["repo-b"].load_authority_bindings
        remote.reset_mock()
        remote.side_effect = LifecycleStoreOperationalError("unrelated")
        selector = m.FunctionalPyramidDirectorySelector("repo-a", ".")
        full = self.admin_service.directory(selector)
        assert isinstance(full, m.FunctionalPyramidView)
        self.assertEqual(len(full.placements), 21)
        self.admin_service._policy = dataclasses.replace(
            DEFAULT_SERVICE_BOUNDS_POLICY, max_response_bytes=2500
        )
        first = self.admin_service.directory(selector)
        assert isinstance(first, m.FunctionalPyramidView)
        self.assertTrue(first.truncated)
        self.assertIsNotNone(first.selection_id)
        self.assertIsNotNone(first.next_after)
        self.assertLessEqual(encoded_size(first), 2500)
        collected = list(first.placements)
        token = first.next_after
        while token is not None:
            current = self.admin_service.directory(
                dataclasses.replace(selector, after=token)
            )
            assert isinstance(current, m.ResultPage)
            self.assertEqual(current.selection_id, first.selection_id)
            self.assertLessEqual(encoded_size(current), 2500)
            self.assertEqual(self.admin_service.continue_delivery(token), current)
            for part in current.parts:
                assert isinstance(part, m.PlacementsPart)
                self.assertEqual(part.start, len(collected))
                self.assertEqual(part.total, len(full.placements))
                collected.extend(part.items)
            token = current.continuation
        self.assertEqual(tuple(collected), full.placements)
        remote.assert_not_called()
        self.assertEqual(len(self.state.selections), 1)
        with self.assertRaises(RecordingValidationError) as mismatch:
            self.admin_service.directory(
                m.FunctionalPyramidDirectorySelector("repo-a", "src", first.next_after)
            )
        self.assertIs(
            mismatch.exception.cause_kind, m.RejectionCauseKind.CONTINUATION_INVALID
        )
        assert first.next_after is not None
        with self.assertRaises(RecordingValidationError):
            self.admin_service.continue_delivery("cur-srv-forged")
        self.declarations.roots["repo-a"] = "/moved/repo-a"
        with self.assertRaises(RecordingValidationError):
            self.admin_service.continue_delivery(first.next_after)

    def test_candidate_continuation_recovers_complete_validation_findings(self) -> None:
        selector = m.FunctionalPyramidCandidateSelector(
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=tuple(
                m.FunctionalPyramidMemberIntent(
                    repository_id=f"unknown-{index:03d}",
                    declaration_sources=(m.EvidenceRequest("decl.json"),),
                )
                for index in range(30)
            ),
        )
        full = self.admin_service.candidate(selector)
        self.admin_service._policy = dataclasses.replace(
            DEFAULT_SERVICE_BOUNDS_POLICY, max_response_bytes=2000
        )
        first = self.admin_service.obtain_candidate(selector)
        assert isinstance(first, m.FunctionalPyramidCandidate)
        self.assertFalse(first.activation_ready)
        self.assertTrue(first.truncated)
        collected = list(first.validation_findings)
        token = first.continuation
        while token is not None:
            current = self.admin_service.continue_delivery(token)
            assert isinstance(current, m.ResultPage)
            self.assertLessEqual(encoded_size(current), 2000)
            self.assertEqual(current.selection_id, first.selection_id)
            for part in current.parts:
                assert isinstance(part, m.ValidationFindingsPart)
                self.assertEqual(part.start, len(collected))
                self.assertEqual(part.total, len(full.validation_findings))
                collected.extend(part.items)
            token = current.continuation
        self.assertEqual(tuple(collected), full.validation_findings)
        self.assertFalse(self.state.active)
        self.admin_service._policy = dataclasses.replace(
            DEFAULT_SERVICE_BOUNDS_POLICY, max_response_bytes=400
        )
        blocked = self.admin_service.obtain_candidate(selector)
        self.assertIsInstance(blocked, m.Unavailable)

    def test_duplicate_unregistered_and_other_active_members_accumulate(self) -> None:
        intent = self._install_v3("repo-a")
        unknown = m.FunctionalPyramidMemberIntent(
            repository_id="repo-x",
            declaration_sources=(m.EvidenceRequest("decl.json"),),
        )
        self.state.active["repo-a"] = m.FunctionalPyramidId("other")
        candidate = self.admin_service.candidate(
            m.FunctionalPyramidCandidateSelector(
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(intent, intent, unknown),
            )
        )
        self.assertEqual(
            {finding.reason for finding in candidate.validation_findings},
            {
                m.FunctionalPyramidPublicReason.DUPLICATE_MEMBER,
                m.FunctionalPyramidPublicReason.UNREGISTERED_MEMBER,
                m.FunctionalPyramidPublicReason.MEMBER_ALREADY_ACTIVE,
            },
        )

    def test_revision_candidate_reports_unknown_and_stale_target(self) -> None:
        intent = self._install_v3("repo-a")
        unknown = self.admin_service.candidate(
            m.FunctionalPyramidCandidateSelector(
                action=m.FunctionalPyramidAction.REVISE,
                members=(intent,),
                pyramid_id=m.FunctionalPyramidId("missing"),
                expected_version=m.FunctionalPyramidVersion(1),
            )
        )
        self.assertIn(
            m.FunctionalPyramidPublicReason.UNKNOWN_PYRAMID,
            {finding.reason for finding in unknown.validation_findings},
        )

        pyramid_id = m.FunctionalPyramidId("fp-1")
        self.state.versions[pyramid_id] = m.FunctionalPyramidVersion(2)
        self.state.active["repo-a"] = pyramid_id
        stale = self.admin_service.candidate(
            m.FunctionalPyramidCandidateSelector(
                action=m.FunctionalPyramidAction.REVISE,
                members=(intent,),
                pyramid_id=pyramid_id,
                expected_version=m.FunctionalPyramidVersion(1),
            )
        )
        finding = next(
            item
            for item in stale.validation_findings
            if item.reason is m.FunctionalPyramidPublicReason.STALE_PYRAMID_VERSION
        )
        self.assertEqual(finding.current_version, m.FunctionalPyramidVersion(2))

    def test_invalid_activation_is_atomic(self) -> None:
        intent = self._install_v3("repo-a")
        self.declarations.results[("repo-a", "decl.json")] = m.EvidenceSourceFailure(
            request=m.EvidenceRequest("decl.json"),
            kind=m.EvidenceSourceFailureKind.MISSING,
            reason="missing",
        )
        with self.assertRaises(ValueError):
            self.admin_service.record(
                request_id=m.RequestId("activate-invalid"),
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(intent,),
            )
        self.assertEqual(self.state.active, {})
        self.assertEqual(self.state.versions, {})
        self.assertIsNone(self.state.receipt(m.RequestId("activate-invalid")))

    def test_activation_interrupted_effect_discovery_commits_nothing(self) -> None:
        intent = self._install_v3("repo-a")
        store = self.runtime_stores["repo-a"]
        request_id = m.RequestId("activate-interrupted")
        store.list_understandings.side_effect = OSError("retained state unavailable")
        with self.assertRaises(OSError):
            self.admin_service.record(
                request_id=request_id,
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(intent,),
            )
        self.assertEqual(self.state.active, {})
        self.assertEqual(self.state.versions, {})
        self.assertEqual(self.state.members, {})
        self.assertIsNone(self.state.receipt(request_id))

        store.list_understandings.side_effect = None
        accepted = self.admin_service.record(
            request_id=request_id,
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(intent,),
        )
        self.assertEqual(accepted.version, m.FunctionalPyramidVersion(1))
        self.assertIsNotNone(self.state.receipt(request_id))

    def test_activation_commits_members_effects_and_receipt(self) -> None:
        result = self.admin_service.record(
            request_id=m.RequestId("activate-1"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a"), self._install_v3("repo-b")),
        )
        self.assertEqual(result.pyramid_id, m.FunctionalPyramidId("fp:activate-1"))
        self.assertEqual(result.version, m.FunctionalPyramidVersion(1))
        self.assertEqual(
            tuple(effect.repository_id for effect in result.participation_effects),
            ("repo-a", "repo-b"),
        )
        receipt = self.state.receipt(m.RequestId("activate-1"))
        assert receipt is not None
        self.assertEqual(
            tuple(item.repository_id for item in receipt.members),
            ("repo-a", "repo-b"),
        )
        public = self.admin_service.receipt(
            m.FunctionalPyramidReceiptSelector(m.RequestId("activate-1"))
        )
        assert public is not None
        self.assertEqual(public.member_repository_ids, ("repo-a", "repo-b"))
        self.assertEqual(public.dependency_effects, receipt.dependency_effects)
        status = self.admin_service.status(
            m.FunctionalPyramidSelector(repository_id="repo-a")
        )
        self.assertEqual(status.member_repository_ids, ("repo-a", "repo-b"))
        self.assertEqual(
            self.state.transaction_paths[-1],
            (("repo-a", "/stores/repo-a.db"), ("repo-b", "/stores/repo-b.db")),
        )

    def test_receipt_continuation_preserves_exact_accepted_members(self) -> None:
        request_id = m.RequestId("receipt-pages")
        self.admin_service.record(
            request_id=request_id,
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a"), self._install_v3("repo-b")),
        )
        retained = self.state.receipt(request_id)
        assert retained is not None
        members = tuple(
            m.FunctionalPyramidMemberView(
                member.repository_id,
                tuple(
                    dataclasses.replace(ref, locator=f"docs/declaration-{index}.json")
                    for index in range(20)
                    for ref in member.declaration_refs
                ),
            )
            for member in retained.members
        )
        self.state.receipts[request_id.value] = dataclasses.replace(
            retained, members=members
        )
        selector = m.FunctionalPyramidReceiptSelector(request_id)
        full = self.admin_service.receipt(selector)
        assert full is not None
        self.admin_service._policy = dataclasses.replace(
            DEFAULT_SERVICE_BOUNDS_POLICY, max_response_bytes=2000
        )
        first = self.admin_service.obtain_receipt(selector)
        assert isinstance(first, m.RetrievedFunctionalPyramidReceipt)
        self.assertTrue(first.truncated)
        ids = list(first.member_repository_ids)
        refs = list(first.member_declaration_refs)
        participation = list(first.participation_effects)
        token = first.continuation
        while token is not None:
            page = self.admin_service.continue_delivery(token)
            assert isinstance(page, m.ResultPage)
            self.assertLessEqual(encoded_size(page), 2000)
            self.assertEqual(page.selection_id, first.selection_id)
            for part in page.parts:
                if isinstance(part, m.MemberRepositoryIdsPart):
                    self.assertEqual(part.start, len(ids))
                    ids.extend(part.items)
                elif isinstance(part, m.MemberDeclarationRefsPart):
                    self.assertEqual(part.start, len(refs))
                    refs.extend(part.items)
                elif isinstance(part, m.ParticipationEffectsPart):
                    self.assertEqual(part.start, len(participation))
                    participation.extend(part.items)
                else:
                    self.fail(f"unexpected receipt part: {part!r}")
            token = page.continuation
        self.assertEqual(tuple(ids), full.member_repository_ids)
        self.assertEqual(tuple(refs), full.member_declaration_refs)
        self.assertEqual(tuple(participation), full.participation_effects)

    def test_committed_participation_projection_failure_recovers_receipt(self) -> None:
        request = m.RequestId("activation-detail-failure")
        member = self._install_v3("repo-a")
        with mock.patch.object(
            self.admin_service,
            "_recorded",
            side_effect=RuntimeError("projection failed"),
        ):
            result = self.admin_service.record(
                request_id=request,
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(member,),
            )
            assert isinstance(result, m.AcceptedDetailUnavailable)
            retained = self.state.receipt(request)
            assert retained is not None
            self.assertEqual(result.committed_at, retained.committed_at)
            self.assertEqual(
                result.receipt_selector, m.FunctionalPyramidReceiptSelector(request)
            )
            replay = self.admin_service.record(
                request_id=request,
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(member,),
            )
            self.assertEqual(replay, result)
        with (
            mock.patch.object(
                self.state,
                "operational_errors",
                FunctionalPyramidInstallationStore.operational_errors,
            ),
            mock.patch.object(
                self.admin_service,
                "_recorded",
                side_effect=InstallationStoreBusyError(),
            ),
            self.assertNoLogs("span.service.continuation", level="ERROR"),
        ):
            busy = self.admin_service.record(
                request_id=request,
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(member,),
            )
        self.assertEqual(busy, result)
        self.assertEqual(self.state.receipt(request), retained)
        with (
            mock.patch.object(
                self.admin_service,
                "fit_accepted",
                side_effect=RuntimeError("fit failed"),
            ),
            self.assertLogs("span.service.continuation", level="ERROR") as logs,
        ):
            blocked = self.admin_service.record(
                request_id=request,
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(member,),
            )
        self.assertEqual(blocked, result)
        self.assertIn("fit failed", "\n".join(logs.output))
        recovered = self.admin_service.record(
            request_id=request,
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(member,),
        )
        assert isinstance(recovered, m.FunctionalPyramidRecorded)
        self.assertEqual(recovered.version, m.FunctionalPyramidVersion(1))
        self.assertEqual(self.state.receipt(request), retained)

    def test_activation_replay_is_idempotent_and_conflict_is_rejected(self) -> None:
        intent = self._install_v3("repo-a")
        first = self.admin_service.record(
            request_id=m.RequestId("activate-replay"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(intent,),
        )
        replay = self.admin_service.record(
            request_id=m.RequestId("activate-replay"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(intent,),
        )
        self.assertEqual(replay.receipt_selector, first.receipt_selector)
        self.assertEqual(replay.committed_at, first.committed_at)

        other_intent = self._install_v3("repo-b")
        with self.assertRaises(RecordingConflict):
            self.admin_service.record(
                request_id=m.RequestId("activate-replay"),
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(other_intent,),
            )

    def test_activation_cannot_reuse_expired_historical_identity(self) -> None:
        request = m.RequestId("expired-activation")
        intent = self._install_v3("repo-a")
        first = self.admin_service.record(
            request_id=request,
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(intent,),
        )
        assert first.pyramid_id is not None and first.version is not None
        self.admin_service.record(
            request_id=m.RequestId("deactivate-expired"),
            action=m.FunctionalPyramidAction.DEACTIVATE,
            pyramid_id=first.pyramid_id,
            expected_version=first.version,
        )
        del self.state.receipts[request.value]
        with self.assertRaisesRegex(RecordingConflict, "retained history"):
            self.admin_service.record(
                request_id=request,
                action=m.FunctionalPyramidAction.ACTIVATE,
                members=(intent,),
            )
        self.assertNotIn(request.value, self.state.receipts)
        self.assertIsNone(self.state.active_pyramid_id("repo-a"))

    def test_proposed_structure_discarded_on_revision_failure_and_success(self) -> None:
        service = self.admin_service
        first = service.record(
            request_id=m.RequestId("initial-projection"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a"),),
        )
        assert first.pyramid_id is not None
        surface = m.SurfaceKey("repo-a", m.SurfaceKind.FILE, "src/code.py")
        dependency = m.FunctionalRouteSupport(
            "repo-a",
            first.pyramid_id,
            m.EvidenceScope(paths=(surface.locator,)),
            m.FunctionalRouteIdentity("route"),
        )

        def revise(fail: bool) -> None:
            def dependencies():
                yield surface, dependency
                self.assertIsNotNone(service._verified)
                if fail:
                    raise OSError("interrupted revision")

            with mock.patch.object(
                service, "_indexed_route_dependencies", return_value=dependencies()
            ):
                service.record(
                    request_id=m.RequestId("revise-projection"),
                    action=m.FunctionalPyramidAction.REVISE,
                    pyramid_id=first.pyramid_id,
                    expected_version=first.version,
                    members=(self._install_v3("repo-a", local_scope="src"),),
                )

        with self.assertRaisesRegex(OSError, "interrupted revision"):
            revise(True)
        self.assertIsNone(service._verified)
        revise(False)
        self.assertIsNone(service._verified)

    def test_revision_compare_and_set_and_deactivate(self) -> None:
        first = self.admin_service.record(
            request_id=m.RequestId("activate-revise"),
            action=m.FunctionalPyramidAction.ACTIVATE,
            members=(self._install_v3("repo-a"),),
        )
        assert first.pyramid_id is not None
        assert first.version is not None
        revised = self.admin_service.record(
            request_id=m.RequestId("revise-1"),
            action=m.FunctionalPyramidAction.REVISE,
            pyramid_id=first.pyramid_id,
            expected_version=first.version,
            members=(
                self._install_v3("repo-a", local_scope="src"),
                self._install_v3("repo-b"),
            ),
        )
        self.assertEqual(revised.version, m.FunctionalPyramidVersion(2))
        with self.assertRaises(ValueError):
            self.admin_service.record(
                request_id=m.RequestId("revise-stale"),
                action=m.FunctionalPyramidAction.REVISE,
                pyramid_id=first.pyramid_id,
                expected_version=m.FunctionalPyramidVersion(1),
                members=(self._install_v3("repo-a"),),
            )
        deactivated = self.admin_service.record(
            request_id=m.RequestId("deactivate-1"),
            action=m.FunctionalPyramidAction.DEACTIVATE,
            pyramid_id=first.pyramid_id,
            expected_version=m.FunctionalPyramidVersion(2),
        )
        self.assertTrue(
            all(
                effect.state is m.FunctionalPyramidParticipationState.EXCLUDED
                for effect in deactivated.participation_effects
            )
        )
        self.assertIn("repo-a", self.state.excluded)
        self.assertIn("repo-b", self.state.excluded)

    def test_participation_capacity_preflight_precedes_transaction(self) -> None:
        self.admin_service._policy = dataclasses.replace(
            DEFAULT_SERVICE_BOUNDS_POLICY, max_response_bytes=1
        )
        with self.assertRaisesRegex(
            RecordingValidationError, "minimum accepted receipt"
        ):
            self.admin_service.record(
                request_id=m.RequestId("exclude-budget"),
                action=m.FunctionalPyramidAction.EXCLUDE,
                repository_id="repo-a",
            )
        self.assertFalse(self.state.excluded)
        self.assertFalse(self.state.receipts)
        self.assertFalse(self.state.transaction_paths)

    def test_exclude_is_explicit_nonparticipation(self) -> None:
        result = self.admin_service.record(
            request_id=m.RequestId("exclude-1"),
            action=m.FunctionalPyramidAction.EXCLUDE,
            repository_id="repo-a",
        )
        self.assertIn("repo-a", self.state.excluded)
        self.assertEqual(
            result.participation_effects,
            (
                m.FunctionalPyramidParticipationEffect(
                    repository_id="repo-a",
                    state=m.FunctionalPyramidParticipationState.EXCLUDED,
                ),
            ),
        )


if __name__ == "__main__":
    unittest.main()
