"""MCP startup registration and lazy context opening.

``span-mcp --repo`` registers repository identity before serving MCP. It must
not provision, open a store, or build structural state. Contexts open lazily
on the first repository-scoped call. Setup is owned by the installer, not a
public lifecycle tool.
"""

from __future__ import annotations

import contextlib
import json
import pathlib
import datetime
import tempfile
import threading
import unittest
from unittest import mock

from span.core import model as m
from span.shell.context import (
    RepositoryRuntime,
    compose_context,
    open_repository_runtime,
)
from span.shell.filesystem_evidence import FilesystemEvidenceSource
from span.shell.mcp import TOOL_NAMES, McpAdapter, ServiceContext
from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
from span.shell.sqlite_store.functional_pyramid import (
    FunctionalPyramidInstallationStore,
    functional_pyramid_installation_path,
)
from span.shell.sqlite_store.lifecycle import (
    LifecycleStore,
    LifecycleStoreOperationalError,
)

REPO = "startup-svc"
FILES = {
    "README.md": "# startup-svc\n\nServes tools.\n",
    "src/tools.py": "run = True\n",
}


def _functional_pyramid():
    service = mock.Mock()
    participation = m.FunctionalPyramidParticipation(
        m.FunctionalPyramidParticipationState.UNCONFIGURED
    )
    service.orientation.return_value = participation
    service.route_observation.side_effect = contextlib.nullcontext
    service.route.return_value = participation
    service.support_route.return_value = (participation, None)
    service.changed_route_identities.return_value = ()
    service.registered_repository_ids.return_value = (REPO,)
    return service


def _open(tmp: str) -> tuple[pathlib.Path, ServiceContext]:
    root = pathlib.Path(tmp) / REPO
    root.mkdir()
    for path, body in FILES.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    data = pathlib.Path(tmp) / "data"
    data.mkdir()
    store = LifecycleStore(data / f"{REPO}.db", retention=DEFAULT_LIFECYCLE_RETENTION)
    store.register_repository(REPO, str(root.resolve()))
    runtime = RepositoryRuntime(
        repository_id=REPO,
        root=str(root.resolve()),
        evidence=FilesystemEvidenceSource(REPO, root),
        store=store,
    )
    context = compose_context(
        runtime=runtime,
        functional_pyramid=_functional_pyramid(),
        repository_runtime=lambda repository_id: (
            runtime
            if repository_id == REPO
            else (_ for _ in ()).throw(KeyError(repository_id))
        ),
    )
    return data, context


def _ask(adapter: McpAdapter):
    return adapter.dispatch(
        "ask",
        {
            "repository_id": REPO,
            "reference": "README.md",
        },
    )


class StartupRegistrationTest(unittest.TestCase):
    def test_cs01_startup_registration_does_not_provision(self):
        from span.shell import mcp_server

        captured = {}

        async def _fake_serve(adapter, worker):
            captured["adapter"] = adapter

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = pathlib.Path(tmp) / "data"
            with mock.patch.object(mcp_server, "_serve", side_effect=_fake_serve):
                mcp_server.main(
                    [
                        "--data-dir",
                        str(data_dir),
                        "--repo",
                        str(pathlib.Path(tmp) / REPO),
                    ]
                )
            adapter = captured["adapter"]
            self.assertEqual(adapter.contexts, {})
            self.assertEqual(adapter.registered_repository_ids(), (REPO,))
            self.assertFalse(data_dir.exists())

    def test_cs02_startup_registration_does_not_open_context(self):
        from span.shell import mcp_server

        loader = mock.Mock(
            side_effect=AssertionError("tools/list must not open a context")
        )
        adapter = McpAdapter(context_loader=loader)
        adapter.register_repository_locator(REPO, "/tmp/startup-svc")
        listed = mcp_server.handle_list_tools(adapter)
        loader.assert_not_called()
        self.assertEqual(adapter.contexts, {})
        descriptions = {spec["name"]: spec["description"] for spec in listed}
        for name in TOOL_NAMES:
            self.assertIn(REPO, descriptions[name])
        ask = next(spec for spec in listed if spec["name"] == "ask")
        defs = ask["inputSchema"]["$defs"]
        after = defs["PendingCurationSelector__tag"]["properties"]["after"]
        self.assertIn({"$ref": "#/$defs/ConclusionRevisionRef"}, after["anyOf"])
        self.assertEqual(defs["ConclusionRevisionRef"]["type"], "object")

    def test_cs03_first_repository_request_opens_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, context = _open(tmp)
            self.addCleanup(context.store.close)
            loader = mock.Mock(return_value=context)
            adapter = McpAdapter(context_loader=loader)
            adapter.register_repository_locator(REPO, "/tmp/startup-svc")

            first = _ask(adapter)
            self.assertFalse(first.is_error, first.content)
            loader.assert_called_once_with("/tmp/startup-svc")

            second = _ask(adapter)
            self.assertFalse(second.is_error, second.content)
            loader.assert_called_once_with("/tmp/startup-svc")
            self.assertIs(adapter.contexts[REPO], context)

    def test_pending_curation_selector_routes_repository_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, context = _open(tmp)
            self.addCleanup(context.store.close)
            loader = mock.Mock(return_value=context)
            adapter = McpAdapter(context_loader=loader)
            adapter.register_repository_locator(REPO, "/tmp/startup-svc")

            selector = {"$type": "PendingCurationSelector", "repository_id": REPO}
            after = {
                "understanding_id": {"value": "u"},
                "conclusion_id": {"value": "c"},
                "revision": {"value": 1},
            }
            for fields in (selector, {**selector, "after": after}):
                result = adapter.dispatch("ask", {"selector": fields})
                self.assertFalse(result.is_error, result.content)
                self.assertEqual(json.loads(result.content)["$type"], "PendingCuration")
            loader.assert_called_once_with("/tmp/startup-svc")
            invalid = adapter.dispatch("ask", {"selector": {**selector, "after": "c"}})
            self.assertEqual(json.loads(invalid.content)["$type"], "Rejected")

    def test_cs04_initialize_repository_is_not_public(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, context = _open(tmp)
            self.addCleanup(context.store.close)
            provisioner = mock.Mock()
            adapter = McpAdapter(provisioner=provisioner)

            dispatched = adapter.dispatch(
                "initialize_repository",
                {"repository_locator": "/tmp/startup-svc"},
            )

            self.assertTrue(dispatched.is_error)
            payload = json.loads(dispatched.content)
            self.assertEqual(payload["kind"], "unknown_tool")
            provisioner.assert_not_called()

    def test_cs05_provisioning_is_installer_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, lazy = _open(tmp)
            self.addCleanup(lazy.store.close)
            loader = mock.Mock(return_value=lazy)
            adapter = McpAdapter(context_loader=loader)
            adapter.register_repository_locator(REPO, "/tmp/startup-svc")

            initialized = adapter.dispatch(
                "initialize_repository",
                {"repository_locator": "/tmp/startup-svc"},
            )
            self.assertTrue(initialized.is_error)

            dispatched = _ask(adapter)
            self.assertFalse(dispatched.is_error, dispatched.content)
            loader.assert_called_once_with("/tmp/startup-svc")
            self.assertIs(adapter.contexts[REPO], lazy)

    def test_cs06_tools_list_performs_no_repository_io(self):
        from span.shell import mcp_server

        adapter = McpAdapter()
        adapter.register_repository_locator(REPO, "/tmp/startup-svc")
        forbidden = AssertionError("tools/list must not touch a repository")
        adapter.context_loader = mock.Mock(side_effect=forbidden)
        listed = mcp_server.handle_list_tools(adapter)

        self.assertEqual(len(listed), len(TOOL_NAMES))
        adapter.context_loader.assert_not_called()
        self.assertEqual(adapter.contexts, {})

    def test_cs07_uninitialized_context_creates_no_store(self):
        from span.shell.context import RepositoryNotInitialized

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / REPO
            root.mkdir()
            data_dir = pathlib.Path(tmp) / "data"
            data_dir.mkdir()
            with self.assertRaises(RepositoryNotInitialized) as raised:
                open_repository_runtime(data_dir, str(root))
            self.assertEqual(raised.exception.repository_id, REPO)
            self.assertEqual(list(data_dir.iterdir()), [])
            store = LifecycleStore(
                data_dir / f"{REPO}.db", retention=DEFAULT_LIFECYCLE_RETENTION
            )
            store.close()
            failure = LifecycleStoreOperationalError("private store diagnostic")
            with mock.patch.object(
                LifecycleStore, "require_repository", side_effect=failure
            ):
                with self.assertRaises(LifecycleStoreOperationalError) as raised:
                    open_repository_runtime(data_dir, str(root))
            self.assertIs(raised.exception, failure)

    def test_cs08_functional_pyramid_ask_is_installation_scoped(self):
        loader = mock.Mock(
            side_effect=AssertionError("must not open repository context")
        )
        service = mock.Mock()
        service.obtain_status.return_value = m.FunctionalPyramidStatus(
            state=m.FunctionalPyramidParticipationState.UNCONFIGURED
        )
        adapter = McpAdapter(
            context_loader=loader,
            functional_pyramid=service,
        )
        adapter.register_repository_locator(REPO, "/tmp/startup-svc")

        result = adapter.dispatch(
            "ask",
            {
                "selector": {
                    "$type": "FunctionalPyramidSelector",
                    "repository_id": REPO,
                }
            },
        )

        self.assertFalse(result.is_error, result.content)
        loader.assert_not_called()
        selector = service.obtain_status.call_args.args[0]
        self.assertEqual(selector.repository_id, REPO)

    def test_cs09_functional_pyramid_record_is_installation_scoped(self):
        loader = mock.Mock(
            side_effect=AssertionError("must not open repository context")
        )
        service = mock.Mock()
        service.record.return_value = m.FunctionalPyramidRecorded(
            receipt_selector=m.FunctionalPyramidReceiptSelector(
                m.RequestId("fp-exclude-1")
            ),
            committed_at=datetime.datetime(2026, 11, 21, tzinfo=datetime.timezone.utc),
            action=m.FunctionalPyramidAction.EXCLUDE,
            pyramid_id=None,
            version=None,
            participation_effects=(
                m.FunctionalPyramidParticipationEffect(
                    repository_id=REPO,
                    state=m.FunctionalPyramidParticipationState.EXCLUDED,
                ),
            ),
        )
        adapter = McpAdapter(
            context_loader=loader,
            functional_pyramid=service,
        )
        adapter.register_repository_locator(REPO, "/tmp/startup-svc")

        result = adapter.dispatch(
            "record",
            {
                "request_id": "fp-exclude-1",
                "kind": "functional_pyramid",
                "action": "exclude",
                "repository_id": REPO,
            },
        )

        self.assertFalse(result.is_error, result.content)
        loader.assert_not_called()
        self.assertEqual(
            service.record.call_args.kwargs["action"],
            m.FunctionalPyramidAction.EXCLUDE,
        )
        self.assertEqual(service.record.call_args.kwargs["repository_id"], REPO)

    def test_cs10_startup_does_not_create_missing_functional_pyramid_store(self):
        from span.shell import mcp_server

        captured = {}

        async def _fake_serve(adapter, worker):
            captured["adapter"] = adapter

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = pathlib.Path(tmp) / "data"
            root = pathlib.Path(tmp) / REPO
            root.mkdir()
            with mock.patch.object(mcp_server, "_serve", side_effect=_fake_serve):
                mcp_server.main(
                    [
                        "--data-dir",
                        str(data_dir),
                        "--repo",
                        str(root),
                    ]
                )

            self.assertIsNone(captured["adapter"].functional_pyramid)
            self.assertFalse(functional_pyramid_installation_path(data_dir).exists())

    def test_cs11_startup_opens_existing_functional_pyramid_store_without_repo_io(self):
        from span.shell import mcp_server
        from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION

        captured = {}
        owners = []
        open_runtime = mcp_server.open_installation_runtime

        @contextlib.contextmanager
        def track_runtime(*args, **kwargs):
            owners.append(threading.get_ident())
            with open_runtime(*args, **kwargs) as runtime:
                yield runtime
            owners.append(threading.get_ident())

        async def _fake_serve(adapter, worker):
            captured["adapter"] = adapter
            self.assertEqual(adapter.contexts, {})
            owners.append(worker.submit(threading.get_ident).result())

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = pathlib.Path(tmp) / "data"
            data_dir.mkdir()
            root = pathlib.Path(tmp) / REPO
            root.mkdir()
            store = FunctionalPyramidInstallationStore.create(
                functional_pyramid_installation_path(data_dir),
                retention=DEFAULT_LIFECYCLE_RETENTION,
            )
            store.close()

            with (
                mock.patch.object(mcp_server, "_serve", side_effect=_fake_serve),
                mock.patch.object(
                    mcp_server, "open_installation_runtime", track_runtime
                ),
            ):
                mcp_server.main(
                    [
                        "--data-dir",
                        str(data_dir),
                        "--repo",
                        str(root),
                    ]
                )

            self.assertIsNotNone(captured["adapter"].functional_pyramid)
            self.assertEqual(captured["adapter"].contexts, {})
            self.assertEqual(len(owners), 3)
            self.assertEqual(len(set(owners)), 1)
            self.assertNotIn(threading.get_ident(), owners)


if __name__ == "__main__":
    unittest.main()
