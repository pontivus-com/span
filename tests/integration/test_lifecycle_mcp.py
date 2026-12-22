"""Installed-stdio three-tool journey: ask, record, reconsider."""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.shared.memory import create_client_server_memory_streams

from span.core import model as m
from span.service.cancellation import checkpoint
from span.shell import mcp_server
from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
from span.shell.sqlite_store.functional_pyramid import (
    ensure_functional_pyramid_installation_store,
)
from span.shell.sqlite_store.lifecycle import LifecycleStore

SPAN = pathlib.Path(__file__).resolve().parents[2]
REPOSITORY_ID = "repo-lifecycle"


def _write(root: pathlib.Path, relative: str, content: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class TransportTest(unittest.IsolatedAsyncioTestCase):
    def test_surface_set_rejects_malformed_calls_before_repository_dispatch(
        self,
    ) -> None:
        from jsonschema import Draft202012Validator
        from span.shell.mcp.schemas import TOOL_SCHEMAS

        adapter = mcp_server.McpAdapter()
        schema = Draft202012Validator(TOOL_SCHEMAS["ask"])
        surface = {"kind": "FILE", "locator": "src/app.py"}
        selector = {
            "$type": "SurfaceSetSelector",
            "repository_id": REPOSITORY_ID,
            "surfaces": [surface],
        }
        schema.validate({"selector": selector})
        for arguments in (
            {"selector": {**selector, "surfaces": []}},
            {"selector": {**selector, "surfaces": [surface, {"reference": "a.py"}]}},
            {
                "selector": {
                    **selector,
                    "surfaces": [{**surface, "repository_id": "other"}],
                }
            },
            {"selector": selector, "reference": "src/app.py"},
            {"selector": selector, "surface": surface},
            {
                "selector": selector,
                "request_id": "write",
                "evidence": [{"locator": "src/app.py"}],
            },
            {"selector": selector, "continuation": "token"},
            {"selector": selector, "repository_id": REPOSITORY_ID},
            {"selector": selector, "context": "other"},
        ):
            with self.subTest(arguments=arguments):
                self.assertFalse(schema.is_valid(arguments))
                result = adapter.dispatch("ask", arguments)
                self.assertEqual(result.structured_content["$type"], "Rejected")

    async def test_listing_and_cancellation_during_held_call(self):
        await self._held_call(disconnect=False)

    async def test_disconnect_cancels_active_and_queued_calls(self):
        await self._held_call(disconnect=True)

    async def _held_call(self, *, disconnect: bool):
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        waiting = asyncio.Event()
        release = threading.Event()
        calls = []
        cancelled = threading.Event()

        class ObservedLock(asyncio.Lock):
            async def acquire(self):
                if self.locked():
                    waiting.set()
                return await super().acquire()

        def dispatch(name, arguments):
            calls.append(name)
            if name == "ask":
                loop.call_soon_threadsafe(entered.set)
                try:
                    # Watchdog only. Progress is determined by the SDK cancellation.
                    deadline = time.monotonic() + 5
                    while not release.wait(0.01):
                        checkpoint()
                        if time.monotonic() > deadline:
                            raise AssertionError("dispatch outlived listing barrier")
                    checkpoint()
                except asyncio.CancelledError:
                    cancelled.set()
                    raise
            return original(name, arguments)

        adapter = mcp_server.McpAdapter()
        original = adapter.dispatch
        with (
            ThreadPoolExecutor(max_workers=1) as worker,
            mock.patch.object(adapter, "dispatch", side_effect=dispatch),
        ):
            with mock.patch.object(asyncio, "Lock", ObservedLock):
                server = mcp_server.build_server(adapter, worker)
            async with create_client_server_memory_streams() as (client, streams):
                running = asyncio.create_task(
                    server.run(*streams, server.create_initialization_options())
                )
                try:
                    async with ClientSession(*client) as session:
                        await session.initialize()
                        active = asyncio.create_task(session.call_tool("ask", {}))
                        await asyncio.wait_for(entered.wait(), 5)
                        queued = asyncio.create_task(session.call_tool("record", {}))
                        await asyncio.wait_for(waiting.wait(), 5)
                        listed = await session.list_tools()
                        self.assertEqual(len(listed.tools), 3)
                        self.assertEqual(calls, ["ask"])
                        self.assertFalse(active.done())
                        if disconnect:
                            await client[1].aclose()
                            await asyncio.wait_for(asyncio.shield(running), 5)
                            self.assertTrue(cancelled.is_set())
                            self.assertEqual(calls, ["ask"])
                            active.cancel()
                            queued.cancel()
                            await asyncio.gather(active, queued, return_exceptions=True)
                            return
                        queued.cancel()
                        with self.assertRaises(asyncio.CancelledError):
                            await queued
                        active.cancel()
                        with self.assertRaises(asyncio.CancelledError):
                            await active
                        await session.list_tools()
                        release.set()
                        response = await session.call_tool("reconsider", {})
                        self.assertEqual(
                            response.structured_content["$type"], "Rejected"
                        )
                        self.assertTrue(cancelled.is_set())
                        self.assertEqual(calls, ["ask", "reconsider"])
                finally:
                    release.set()
                    await client[1].aclose()
                    await running


class LifecycleMcpTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = pathlib.Path(self._tmp.name)
        self.repo = base / REPOSITORY_ID
        self.repo.mkdir()
        _write(self.repo, "src/app.py", "line1\nline2\nline3\n")
        _write(self.repo, "styles/site.css", "body { color: red; }\n")
        self.data = base / "data"
        self.data.mkdir()
        store = LifecycleStore(
            self.data / f"{REPOSITORY_ID}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        store.register_repository(REPOSITORY_ID, str(self.repo.resolve()))
        store.close()
        installation = ensure_functional_pyramid_installation_store(
            self.data,
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        installation.close()
        self.env = {
            **os.environ,
            "PYTHONPATH": str(SPAN / "src"),
        }

    async def _call(self, session: ClientSession, name: str, arguments: dict) -> dict:
        result = await session.call_tool(name, arguments)
        if result.is_error:
            self.fail(f"{name} failed: {result.content}")
        payload = json.loads(result.content[0].text)
        self.assertEqual(payload, result.structured_content)
        return payload

    async def _session(
        self,
        callback,
        *,
        budget: int | None = None,
        extra_repos: tuple[pathlib.Path, ...] = (),
    ):
        args = [
            "-m",
            "span.shell.mcp_server",
            "--data-dir",
            str(self.data),
            "--repo",
            str(self.repo),
        ]
        for repository in extra_repos:
            args.extend(["--repo", str(repository)])
        if budget is not None:
            args.extend(["--response-budget-bytes", str(budget)])
        params = StdioServerParameters(
            command=sys.executable,
            args=args,
            env=self.env,
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await callback(session)

    def _qualification_ids(self, recorded: dict) -> set[str]:
        return {
            item["effect"]["ref"]["conclusion_id"]["value"]
            for item in recorded["revision_effects"]
        }

    def _created_conclusion_id(self, recorded: dict) -> str:
        return next(iter(self._qualification_ids(recorded)))

    def _answer_conclusions(self, answer: dict) -> list[dict]:
        direct = list(answer.get("conclusions", []))
        if direct:
            return direct
        return [
            conclusion
            for group in answer.get("groups", [])
            for conclusion in group["conclusions"]
        ]

    async def _curate_recorded(
        self,
        session: ClientSession,
        recorded: dict,
        request: str,
        *,
        conclusion_ids: set[str] | None = None,
    ) -> dict:
        selected = conclusion_ids or self._qualification_ids(recorded)
        return await self._call(
            session,
            "record",
            {
                "repository_id": REPOSITORY_ID,
                "request_id": request,
                "kind": "understanding",
                "understanding_id": recorded["understanding_id"]["value"],
                "expected_version": recorded["version"]["value"],
                "actions": {
                    "curate": [
                        {
                            "conclusion_id": conclusion_id,
                            "reasoning": "reviewed for shared reuse",
                        }
                        for conclusion_id in sorted(selected)
                    ]
                },
                "provenance": "integration-reviewer",
            },
        )

    async def _record_create(self, session: ClientSession, request: str) -> dict:
        return await self._call(
            session,
            "record",
            {
                "repository_id": REPOSITORY_ID,
                "request_id": request,
                "kind": "understanding",
                "surface": {"kind": "FILE", "locator": "src/app.py"},
                "question": "What happens in the app?",
                "scope_paths": ["src/app.py"],
                "conclusion": "The app emits line1.",
                "locator": "src/app.py",
            },
        )

    async def test_large_ranged_support_survives_restart_and_reconsiders(self) -> None:
        _write(self.repo, "src/app.py", "line1\n" + "outside\n" * 20_000)

        async def create(session):
            recorded = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "large-range-create",
                    "kind": "understanding",
                    "question": "What is the first line?",
                    "scope_paths": ["src/app.py"],
                    "conclusion": "The first line is line1.",
                    "support": [
                        {
                            "$type": "source",
                            "locator": "src/app.py",
                            "ranges": [{"start_line": 1, "end_line": 1}],
                        }
                    ],
                },
            )
            self.assertEqual(recorded["$type"], "UnderstandingRecorded")
            self.assertEqual(
                recorded["revision_effects"][0]["qualification"]["state"], "CURRENT"
            )
            curated = await self._curate_recorded(
                session, recorded, "large-range-curate"
            )
            self.assertEqual(curated["$type"], "UnderstandingRecorded")

        async def reuse(session):
            answer = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "FILE", "locator": "src/app.py"},
                },
            )
            self.assertEqual(answer["$type"], "Answer")
            self.assertEqual(answer["status"]["current"], 1)

        async def changed(session):
            result = await self._call(
                session,
                "reconsider",
                {
                    "repository_id": REPOSITORY_ID,
                    "changed_paths": ["src/app.py"],
                },
            )
            states = [
                c["support"]["state"]
                for surface in result["surfaces"]
                for c in surface["conclusions"]
            ]
            self.assertIn("REASSESSMENT_REQUIRED", states)

        await self._session(create)
        _write(self.repo, "src/app.py", "line1\n" + "changed\n" * 20_000)
        await self._session(reuse)
        _write(self.repo, "src/app.py", "changed\n" + "outside\n" * 20_000)
        await self._session(changed)

    async def test_withdrawn_revision_remains_retrievable_without_statement_projection(
        self,
    ) -> None:
        async def journey(session):
            created = await self._record_create(session, "withdraw-create")
            uid = created["understanding_id"]["value"]
            result = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "withdraw-update",
                    "kind": "understanding",
                    "understanding_id": uid,
                    "expected_version": 1,
                    "actions": {
                        "withdraw": [
                            {
                                "conclusion_id": self._created_conclusion_id(created),
                                "reason": "The explanation is retracted.",
                            }
                        ]
                    },
                },
            )
            self.assertEqual(result["$type"], "UnderstandingRecorded")
            answer = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "FILE", "locator": "src/app.py"},
                },
            )
            self.assertEqual(answer["$type"], "Gap")
            self.assertEqual(answer["historical"], [])
            self.assertEqual(answer["surface"]["locator"], "src/app.py")
            snapshot = await self._call(
                session,
                "ask",
                {
                    "selector": {
                        "$type": "UnderstandingSnapshotSelector",
                        "repository_id": REPOSITORY_ID,
                        "understanding_id": uid,
                        "version": 2,
                    },
                },
            )
            self.assertEqual(snapshot["$type"], "RetrievedUnderstanding")
            self.assertIn("The explanation is retracted.", str(snapshot))
            withdrawn = snapshot["conclusions"][0]
            self.assertEqual(withdrawn["content"]["$type"], "WithdrawnAuditContent")
            self.assertNotIn("qualification", withdrawn["content"])
            self.assertNotIn("maturity", withdrawn["content"])
            original = await self._snapshot(session, uid, 1)
            self.assertEqual(original["conclusions"][0]["ref"]["revision"]["value"], 1)
            self.assertEqual(
                original["conclusions"][0]["content"]["statement"],
                "The app emits line1.",
            )
            self.assertEqual(original["curations"], [])

        await self._session(journey)

    async def test_three_tool_journey_and_restart(self) -> None:
        async def first(session: ClientSession) -> dict:
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            self.assertEqual(names, {"ask", "record", "reconsider"})

            cold = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "reference": "src/app.py",
                },
            )
            self.assertEqual(cold["$type"], "Gap")
            self.assertEqual(cold["reason"], "unassessed")
            self.assertEqual(cold["source_pointers"][0]["locator"], "src/app.py")
            self.assertIsNone(cold["admission"])

            created = await self._record_create(session, "sub-create-1")
            self.assertEqual(created["$type"], "UnderstandingRecorded")
            await self._curate_recorded(session, created, "sub-create-1-curate")

            warm = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "FILE", "locator": "src/app.py"},
                },
            )
            self.assertEqual(warm["$type"], "Answer")
            self.assertEqual(
                self._answer_conclusions(warm)[0]["statement"], "The app emits line1."
            )
            self.assertTrue(self._answer_conclusions(warm)[0]["evidence"])
            return warm

        async def second(session: ClientSession) -> dict:
            return await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "reference": "src/app.py",
                },
            )

        await self._session(first)
        again = await self._session(second)
        self.assertEqual(again["$type"], "Answer")
        self.assertEqual(
            self._answer_conclusions(again)[0]["ref"]["understanding_id"]["value"],
            "u:sub-create-1",
        )

    async def test_exact_recorded_question_selector_through_stdio(self) -> None:
        async def journey(session: ClientSession) -> dict:
            created = await self._record_create(session, "sub-exact-selector")
            self.assertEqual(created["$type"], "UnderstandingRecorded")
            await self._curate_recorded(session, created, "sub-exact-selector-curate")
            exact = await self._call(
                session,
                "ask",
                {
                    "selector": {
                        "$type": "RecordedQuestionSelector",
                        "repository_id": REPOSITORY_ID,
                        "surface": {
                            "kind": "FILE",
                            "locator": "src/app.py",
                        },
                        "question": "What happens in the app?",
                    }
                },
            )
            self.assertEqual(exact["$type"], "Answer")
            self.assertEqual(
                self._answer_conclusions(exact)[0]["statement"],
                "The app emits line1.",
            )
            return exact

        result = await self._session(journey)
        self.assertEqual(result["surface"]["locator"], "src/app.py")

    async def _admission_create(self, session: ClientSession, key: str) -> dict:
        gap = await self._call(
            session,
            "ask",
            {
                "repository_id": REPOSITORY_ID,
                "request_id": f"req-{key}",
                "reference": "src/app.py",
                "evidence": [{"locator": "src/app.py"}],
            },
        )
        self.assertEqual(gap["$type"], "Gap")
        admission = gap["admission"]
        return {
            "request_id": f"sub-{key}",
            "context": admission["context"],
            "kind": "understanding",
            "surface": {"kind": "FILE", "locator": "src/app.py"},
            "question": "What happens in the app?",
            "scope_paths": ["src/app.py"],
            "conclusion": "The app emits line1.",
            "observation_id": admission["outcomes"][0]["observation_id"]["value"],
        }

    async def test_cold_gap_context_is_accepted_by_record(self) -> None:
        async def journey(session: ClientSession) -> dict:
            request = await self._admission_create(session, "context-bound")
            for field, omitted in (
                ("question", ("question",)),
                ("scope_paths", ("scope_paths", "surface")),
            ):
                invalid = {k: v for k, v in request.items() if k not in omitted}
                rejected = await self._call(session, "record", invalid)
                self.assertEqual(rejected["$type"], "Rejected")
                self.assertIn(field, rejected["cause"])
                self.assertIn(field, rejected["required_action"])
            recorded = await self._call(session, "record", request)
            self.assertEqual(recorded["$type"], "UnderstandingRecorded")
            return recorded

        recorded = await self._session(journey)
        self.assertEqual(recorded["understanding_id"]["value"], "u:sub-context-bound")

    async def test_evidence_context_accepts_an_explicit_target(self) -> None:
        async def journey(session: ClientSession) -> dict:
            request = await self._admission_create(session, "context-conflict")
            del request["observation_id"]
            request["locator"] = "outside.py"
            rejected = await self._call(session, "record", request)
            self.assertEqual(rejected["$type"], "Rejected")
            self.assertEqual(rejected["identity"], f"{REPOSITORY_ID}/outside.py")
            self.assertIn("outside the admitted context scope", rejected["cause"])
            request["locator"] = "src/app.py"
            recorded = await self._call(session, "record", request)
            self.assertEqual(recorded["$type"], "UnderstandingRecorded")
            return recorded

        recorded = await self._session(journey)
        self.assertEqual(recorded["version"]["value"], 1)

    async def test_exact_surface_resolves_ambiguity(self) -> None:
        async def journey(session: ClientSession) -> dict:
            created = await self._record_create(session, "sub-create-1")
            await self._curate_recorded(session, created, "surface-ambiguity-curate")
            declared = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "surface-1",
                    "kind": "surface",
                    "action": "create",
                    "surface": {
                        "kind": "SERVICE",
                        "locator": "app",
                        "boundary": {"paths": ["src"], "symbols": []},
                        "parent": None,
                    },
                },
            )
            self.assertEqual(declared["$type"], "SurfaceDeclared")

            ambiguous = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "reference": "src/app.py",
                },
            )
            self.assertEqual(ambiguous["$type"], "AmbiguousSurface")
            candidate = next(
                item for item in ambiguous["candidates"] if item["kind"] == "FILE"
            )
            return await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {
                        "kind": candidate["kind"],
                        "locator": candidate["locator"],
                    },
                },
            )

        result = await self._session(journey)
        self.assertEqual(result["$type"], "Answer")

    async def test_surface_boundary_update(self) -> None:
        async def journey(session: ClientSession) -> dict:
            created = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "surface-1",
                    "kind": "surface",
                    "action": "create",
                    "surface": {
                        "kind": "SERVICE",
                        "locator": "app",
                        "boundary": {"paths": ["src"], "symbols": []},
                        "parent": None,
                    },
                },
            )
            self.assertEqual(created["boundary_version"], 1)
            return await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "surface-2",
                    "kind": "surface",
                    "action": "update",
                    "expected_boundary_version": 1,
                    "surface": {
                        "kind": "SERVICE",
                        "locator": "app",
                        "boundary": {"paths": ["src", "styles"], "symbols": []},
                        "parent": None,
                    },
                },
            )

        updated = await self._session(journey)
        self.assertEqual(updated["$type"], "SurfaceDeclared")
        self.assertEqual(updated["boundary_version"], 2)

    async def test_verification_run_is_returned_with_qualification(self) -> None:
        async def journey(session: ClientSession) -> dict:
            created = await self._record_create(session, "sub-create-1")
            await self._curate_recorded(session, created, "verify-answer-curate")
            recorded = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "verify-1",
                    "kind": "verification",
                    "run": {
                        "scope_description": "app tests",
                        "scope_paths": ["src/app.py"],
                        "observations": [],
                        "evidence": [
                            {
                                "$type": "source",
                                "locator": "src/app.py",
                                "ranges": [],
                            }
                        ],
                        "command": "pytest -q",
                        "scenario": None,
                        "outcome": "PASS",
                        "observed_at": "2026-11-02T12:00:00Z",
                        "observer": "tester",
                    },
                },
            )
            self.assertEqual(recorded["$type"], "VerificationRecorded")
            selector = {
                "$type": "ReceiptRetrievalSelector",
                "repository_id": REPOSITORY_ID,
                "request_id": "verify-1",
            }
            missing = await self._call(
                session, "ask", {"selector": {**selector, "request_id": "unknown"}}
            )
            self.assertEqual(missing["$type"], "Rejected")
            self.assertIn("request_id", missing["cause"])
            self.assertIn("receipt selector", missing["required_action"])
            receipt = await self._call(session, "ask", {"selector": selector})
            answer = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "FILE", "locator": "src/app.py"},
                },
            )
            self.assertEqual(receipt["$type"], "RetrievedReceipt")
            run = receipt["accepted_effect"]["verification_runs"][0]
            live = answer["verification"][0]
            self.assertEqual(run["facts"], live["facts"])
            self.assertEqual(run["observations"], live["observations"])
            self.assertEqual(
                run["environment_limitations"], live["environment_limitations"]
            )
            self.assertIsNone(run["qualification"])
            _write(self.repo, "src/app.py", "changed\n")
            after = await self._call(session, "ask", {"selector": selector})
            self.assertEqual(after, receipt)
            return answer

        answer = await self._session(journey)
        self.assertEqual(answer["$type"], "Answer")
        self.assertEqual(len(answer["verification"]), 1)
        self.assertEqual(answer["verification"][0]["facts"]["outcome"], "PASS")
        self.assertEqual(answer["verification"][0]["qualification"]["state"], "CURRENT")

    async def test_invalidated_ask_returns_historical_content(self) -> None:
        async def journey(session: ClientSession) -> dict:
            await self._record_create(session, "sub-historical")
            _write(self.repo, "src/app.py", "changed\n")
            return await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "FILE", "locator": "src/app.py"},
                },
            )

        result = await self._session(journey)
        self.assertEqual(result["$type"], "Gap")
        self.assertEqual(result["reason"], "invalidated")
        historical = result["historical"][0]
        self.assertEqual(historical["statement"], "The app emits line1.")
        self.assertEqual(historical["state"], "REASSESSMENT_REQUIRED")
        self.assertEqual(historical["understanding_version"]["value"], 1)
        self.assertTrue(historical["evidence"])

    async def test_stale_sibling_is_referenced_in_status(self) -> None:
        async def journey(session: ClientSession) -> dict:
            declared = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "status-service-declare",
                    "kind": "surface",
                    "action": "create",
                    "surface": {
                        "kind": "SERVICE",
                        "locator": "app-and-style",
                        "boundary": {
                            "paths": ["src/app.py", "styles/site.css"],
                            "symbols": [],
                        },
                    },
                },
            )
            self.assertEqual(declared["$type"], "SurfaceDeclared")
            created = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "sub-status",
                    "kind": "understanding",
                    "surface": {"kind": "SERVICE", "locator": "app-and-style"},
                    "question": "What happens in the app?",
                    "scope_paths": ["src/app.py", "styles/site.css"],
                    "conclusion": "The app emits line1.",
                    "locator": "src/app.py",
                },
            )
            understanding_id = created["understanding_id"]["value"]
            existing_ids = self._qualification_ids(created)
            added = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "sub-status-add",
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": 1,
                    "actions": {
                        "add": [
                            {
                                "conclusion": "The site styles are red.",
                                "scope_paths": ["styles/site.css"],
                                "locator": "styles/site.css",
                            }
                        ]
                    },
                },
            )
            self.assertEqual(added["$type"], "UnderstandingRecorded", added)
            added_id = (self._qualification_ids(added) - existing_ids).pop()
            curated = await self._curate_recorded(
                session,
                added,
                "sub-status-curate",
                conclusion_ids=existing_ids | {added_id},
            )
            self.assertEqual(curated["$type"], "UnderstandingRecorded")
            _write(self.repo, "styles/site.css", "body { color: blue; }\n")
            answer = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "SERVICE", "locator": "app-and-style"},
                },
            )
            return {"answer": answer, "added_id": added_id}

        outcome = await self._session(journey)
        result = outcome["answer"]
        self.assertEqual(result["$type"], "Answer")
        self.assertEqual(result["status"]["stale"], 1)
        stale = result["status"]["stale_refs"][0]
        self.assertEqual(stale["ref"]["conclusion_id"]["value"], outcome["added_id"])
        self.assertEqual(stale["understanding_version"]["value"], 3)
        self.assertEqual(stale["state"], "REASSESSMENT_REQUIRED")

    async def test_multi_file_verification_run_is_visible_on_each_file(self) -> None:
        async def journey(session: ClientSession) -> dict:
            app_created = await self._record_create(session, "sub-multi-app")
            await self._curate_recorded(session, app_created, "sub-multi-app-curate")
            _write(self.repo, "src/other.py", "other\n")
            other = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "sub-multi-other",
                    "kind": "understanding",
                    "surface": {"kind": "FILE", "locator": "src/other.py"},
                    "question": "What happens in the other module?",
                    "scope_paths": ["src/other.py"],
                    "conclusion": "The other module emits other.",
                    "locator": "src/other.py",
                },
            )
            self.assertEqual(other["$type"], "UnderstandingRecorded")
            await self._curate_recorded(session, other, "sub-multi-other-curate")
            verified = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "verify-multi",
                    "kind": "verification",
                    "run": {
                        "scope_description": "both modules",
                        "scope_paths": ["src/app.py", "src/other.py"],
                        "observations": [],
                        "evidence": [
                            {
                                "$type": "source",
                                "locator": "src/app.py",
                                "ranges": [],
                            }
                        ],
                        "command": "pytest -q",
                        "scenario": None,
                        "outcome": "PASS",
                        "observed_at": "2026-11-02T12:00:00Z",
                        "observer": "tester",
                    },
                },
            )
            self.assertEqual(verified["$type"], "VerificationRecorded")
            app = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "FILE", "locator": "src/app.py"},
                },
            )
            other_answer = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "FILE", "locator": "src/other.py"},
                },
            )
            return {"app": app, "other": other_answer}

        result = await self._session(journey)
        self.assertEqual(len(result["app"]["verification"]), 1)
        self.assertEqual(len(result["other"]["verification"]), 1)

    async def test_malformed_continuation_is_rejected_without_internal_state(
        self,
    ) -> None:
        async def journey(session: ClientSession) -> dict:
            return await self._call(
                session,
                "ask",
                {"continuation": "span1_not-base64"},
            )

        result = await self._session(journey)
        self.assertEqual(result["$type"], "Rejected")
        self.assertEqual(result["cause_kind"], "continuation_invalid")
        self.assertNotIn("base64", result["cause"].lower())
        self.assertIn("repeat the original obtain", result["required_action"])

    async def test_reconsider_record_succeeds_without_an_intervening_ask(self) -> None:
        async def journey(session: ClientSession) -> dict:
            created = await self._record_create(session, "sub-create-reconsider")
            understanding_id = created["understanding_id"]["value"]
            target_id = self._created_conclusion_id(created)
            _write(self.repo, "src/app.py", "changed\n")
            changed = await self._call(
                session,
                "reconsider",
                {
                    "repository_id": REPOSITORY_ID,
                    "changed_paths": ["src/app.py"],
                },
            )
            self.assertEqual(changed["$type"], "Changed", changed)
            surface = next(
                item
                for item in changed["surfaces"]
                if item["surface"]["locator"] == "src/app.py"
            )
            conclusion = next(
                item
                for item in surface["conclusions"]
                if item["ref"]["understanding_id"]["value"] == understanding_id
            )
            self.assertEqual(conclusion["expected_version"]["value"], 1)
            updated = await self._call(
                session,
                "record",
                {
                    "request_id": "sub-correct-reconsider",
                    "context": changed["reestablishment_contexts"][0],
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": conclusion["expected_version"]["value"],
                    "actions": {
                        "correct": [
                            {
                                "conclusion_id": target_id,
                                "conclusion": "The app emits changed.",
                                "locator": "src/app.py",
                            }
                        ]
                    },
                },
            )
            self.assertEqual(updated["$type"], "UnderstandingRecorded", updated)
            await self._curate_recorded(
                session,
                updated,
                "sub-correct-reconsider-curate",
                conclusion_ids={target_id},
            )
            return await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "FILE", "locator": "src/app.py"},
                },
            )

        answer = await self._session(journey)
        self.assertEqual(answer["$type"], "Answer")
        self.assertEqual(
            self._answer_conclusions(answer)[0]["statement"], "The app emits changed."
        )

    async def test_reconsider_race_rejects_on_stale_expected_version(self) -> None:
        async def journey(session: ClientSession) -> dict:
            created = await self._record_create(session, "sub-race")
            understanding_id = created["understanding_id"]["value"]
            target_id = self._created_conclusion_id(created)
            _write(self.repo, "src/app.py", "changed\n")
            changed = await self._call(
                session,
                "reconsider",
                {
                    "repository_id": REPOSITORY_ID,
                    "changed_paths": ["src/app.py"],
                },
            )
            surface = next(
                item
                for item in changed["surfaces"]
                if item["surface"]["locator"] == "src/app.py"
            )
            expected = surface["conclusions"][0]["expected_version"]["value"]
            advanced = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "sub-race-advance",
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": expected,
                    "actions": {
                        "add": [
                            {
                                "conclusion": "The app also emits line2.",
                                "locator": "src/app.py",
                            }
                        ]
                    },
                },
            )
            self.assertEqual(advanced["$type"], "UnderstandingRecorded", advanced)
            rejected = await self._call(
                session,
                "record",
                {
                    "request_id": "sub-race-correct",
                    "context": changed["reestablishment_contexts"][0],
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": expected,
                    "actions": {
                        "correct": [
                            {
                                "conclusion_id": target_id,
                                "conclusion": "The app emits race.",
                                "locator": "src/app.py",
                            }
                        ]
                    },
                },
            )
            return {"rejected": rejected, "expected": expected}

        outcome = await self._session(journey)
        rejected = outcome["rejected"]
        self.assertEqual(rejected["$type"], "Rejected")
        self.assertEqual(rejected["cause_kind"], "version_conflict")
        self.assertEqual(rejected["current_version"], outcome["expected"] + 1)

    async def test_service_context_binds_the_scope_of_a_support_create(self) -> None:
        paths = ["src/a.py", "src/b.py", "src/c.py", "src/d.py"]
        for path in paths:
            _write(self.repo, path, f"{path} content\n")

        async def journey(session: ClientSession) -> dict:
            declared = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "svc-ctx-declare",
                    "kind": "surface",
                    "action": "create",
                    "surface": {
                        "kind": "SERVICE",
                        "locator": "pipeline",
                        "boundary": {"paths": paths, "symbols": []},
                        "parent": None,
                    },
                },
            )
            self.assertEqual(declared["$type"], "SurfaceDeclared")
            gap = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "svc-ctx-ask",
                    "surface": {"kind": "SERVICE", "locator": "pipeline"},
                    "evidence": [{"locator": path} for path in paths],
                },
            )
            self.assertEqual(gap["$type"], "Gap", gap)
            self.assertIsNotNone(gap.get("admission"))
            created = await self._call(
                session,
                "record",
                {
                    "request_id": "svc-ctx-support",
                    "context": gap["admission"]["context"],
                    "kind": "understanding",
                    "surface": {"kind": "SERVICE", "locator": "pipeline"},
                    "question": "How does the pipeline move data?",
                    "scope_paths": paths,
                    "conclusion": "The pipeline flows A through D.",
                    "support": [
                        {
                            "$type": "source",
                            "locator": path,
                            "ranges": [],
                        }
                        for path in paths
                    ],
                },
            )
            self.assertEqual(created["$type"], "UnderstandingRecorded", created)
            understanding_id = created["understanding_id"]["value"]
            await self._curate_recorded(session, created, "svc-ctx-curate")
            answer = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "SERVICE", "locator": "pipeline"},
                },
            )
            return {"understanding_id": understanding_id, "answer": answer}

        outcome = await self._session(journey)
        self.assertEqual(outcome["answer"]["$type"], "Answer")
        store = LifecycleStore(
            self.data / f"{REPOSITORY_ID}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        self.addCleanup(store.close)
        understanding = store.get_understanding(outcome["understanding_id"])
        self.assertEqual(understanding.scope.paths, tuple(paths))

    async def test_declared_service_owns_a_four_file_conclusion_lifecycle(
        self,
    ) -> None:
        paths = ["src/a.py", "src/b.py", "src/c.py", "src/d.py"]
        for path in paths:
            _write(self.repo, path, f"{path} content\n")

        async def journey(session: ClientSession) -> dict:
            ambiguous = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "svc-ambiguous",
                    "kind": "understanding",
                    "question": "How does the pipeline move data?",
                    "scope_paths": paths,
                    "conclusion": "The pipeline flows A through D.",
                    "locator": "src/a.py",
                },
            )
            self.assertEqual(ambiguous["$type"], "Rejected")
            self.assertEqual(ambiguous["cause_kind"], "surface_ambiguous")

            declared = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "svc-declare",
                    "kind": "surface",
                    "action": "create",
                    "surface": {
                        "kind": "SERVICE",
                        "locator": "pipeline",
                        "boundary": {"paths": paths, "symbols": []},
                        "parent": None,
                    },
                },
            )
            self.assertEqual(declared["$type"], "SurfaceDeclared")
            created = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "svc-create",
                    "kind": "understanding",
                    "surface": {"kind": "SERVICE", "locator": "pipeline"},
                    "question": "How does the pipeline move data?",
                    "scope_paths": paths,
                    "conclusion": "The pipeline flows A through D.",
                    "support": [
                        {
                            "$type": "source",
                            "locator": path,
                            "ranges": [],
                        }
                        for path in paths
                    ],
                },
            )
            self.assertEqual(created["$type"], "UnderstandingRecorded", created)
            understanding_id = created["understanding_id"]["value"]
            target_id = self._created_conclusion_id(created)
            await self._curate_recorded(session, created, "svc-create-curate")
            before = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "SERVICE", "locator": "pipeline"},
                },
            )
            self.assertEqual(before["$type"], "Answer", before)

            _write(self.repo, "src/b.py", "src/b.py changed\n")
            changed = await self._call(
                session,
                "reconsider",
                {
                    "repository_id": REPOSITORY_ID,
                    "changed_paths": ["src/b.py"],
                },
            )
            surface = next(
                item
                for item in changed["surfaces"]
                if item["surface"]["locator"] == "pipeline"
            )
            self.assertIn("direct", [reason for reason in surface["reasons"]], surface)
            conclusion = surface["conclusions"][0]
            self.assertEqual(
                conclusion["ref"]["understanding_id"]["value"], understanding_id
            )
            self.assertEqual(conclusion["support"]["state"], "REASSESSMENT_REQUIRED")
            updated = await self._call(
                session,
                "record",
                {
                    "request_id": "svc-correct",
                    "context": changed["reestablishment_contexts"][0],
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": conclusion["expected_version"]["value"],
                    "actions": {
                        "correct": [
                            {
                                "conclusion_id": target_id,
                                "conclusion": "The pipeline flows A through D.",
                                "scope_paths": paths,
                                "support": [
                                    {
                                        "$type": "source",
                                        "locator": path,
                                        "ranges": [],
                                    }
                                    for path in paths
                                ],
                            }
                        ]
                    },
                },
            )
            self.assertEqual(updated["$type"], "UnderstandingRecorded", updated)
            await self._curate_recorded(
                session,
                updated,
                "svc-correct-curate",
                conclusion_ids={target_id},
            )
            return await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "SERVICE", "locator": "pipeline"},
                },
            )

        after = await self._session(journey)
        self.assertEqual(after["$type"], "Answer", after)
        self.assertEqual(
            self._answer_conclusions(after)[0]["statement"],
            "The pipeline flows A through D.",
        )
        self.assertEqual(
            self._answer_conclusions(after)[0]["support"]["state"],
            "CURRENT",
        )

    async def _snapshot(self, session: ClientSession, uid: str, version: int) -> dict:
        selector = dict(
            repository_id=REPOSITORY_ID, understanding_id=uid, version=version
        )
        selector["$type"] = "UnderstandingSnapshotSelector"
        return await self._call(session, "ask", dict(selector=selector))

    def _challenge_request(self, created: dict, request_id: str, reason: str) -> dict:
        uid = created["understanding_id"]["value"]
        target = dict(
            understanding_id=uid,
            conclusion_id=self._created_conclusion_id(created),
            revision=1,
        )
        challenge = dict(
            request_id=request_id,
            understanding_id=uid,
            target_version=1,
            target_conclusions=[target],
            reason=reason,
            evidence=[],
        )
        return dict(repository_id=REPOSITORY_ID, challenge=challenge)

    async def _assert_disputed(
        self, session: ClientSession, uid: str, cid: str
    ) -> None:
        exact = dict(repository_id=REPOSITORY_ID, understanding_id=uid)
        exact["$type"] = "CurrentUnderstandingSelector"
        surface = dict(repository_id=REPOSITORY_ID, reference="src/app.py")
        for args in (surface, dict(selector=exact)):
            result = await self._call(session, "ask", args)
            self.assertEqual((result["$type"], result["reason"]), ("Gap", "disputed"))
            status = result["status"]
            self.assertEqual(
                [status[k] for k in ("current", "pending", "stale", "disputed")],
                [0, 1, 0, 1],
            )
            pending = status["pending_refs"][0]
            self.assertTrue(pending["curated"])
            self.assertEqual(
                pending["challenges"],
                [{"challenge_id": {"value": cid}, "target_version": {"value": 1}}],
            )
            self.assertNotIn("challenge_ids", pending)
            self.assertNotIn("challenge_target_versions", pending)

    async def test_challenge_raised_by_reconsider_is_settled_by_record(self) -> None:
        async def journey(session: ClientSession) -> dict:
            created = await self._record_create(session, "sub-challenge")
            self.assertEqual(created["$type"], "UnderstandingRecorded")
            understanding_id = created["understanding_id"]["value"]
            target_id = self._created_conclusion_id(created)
            curated = await self._curate_recorded(session, created, "curate-challenge")
            self.assertEqual(curated["$type"], "UnderstandingRecorded")
            request = self._challenge_request(
                created, "ch-1", "The cited source does not support the statement."
            )
            challenged = await self._call(session, "reconsider", request)
            self.assertEqual(challenged["$type"], "Challenged")
            challenge = challenged["challenge"]
            challenge_id = challenge["facts"]["challenge_id"]["value"]
            challenge_revision = challenge["facts"]["challenge_revision"]["value"]
            await self._assert_disputed(session, understanding_id, challenge_id)
            settled = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "sub-challenge-settle",
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": 2,
                    "actions": {
                        "confirm": [
                            {
                                "conclusion_id": target_id,
                                "locator": "src/app.py",
                            }
                        ]
                    },
                    "challenge_dispositions": [
                        {
                            "$type": "unresolved",
                            "challenge_id": challenge_id,
                            "expected_challenge_revision": challenge_revision,
                            "remaining_question": ("What evidence settles this?"),
                            "basis": "The dispute remains open.",
                        }
                    ],
                },
            )
            await self._assert_disputed(session, understanding_id, challenge_id)
            historical = await self._snapshot(session, understanding_id, 1)
            self.assertEqual(historical["$type"], "RetrievedUnderstanding")
            self.assertEqual(len(historical["challenges"]), 1)
            self.assertEqual(
                historical["challenges"][0]["facts"]["state"], "UNRESOLVED"
            )
            self.assertEqual(
                historical["challenges"][0]["facts"]["target_version"]["value"], 1
            )
            current = await self._snapshot(session, understanding_id, 3)
            self.assertEqual(current["challenges"], [])
            replay = await self._call(session, "reconsider", request)
            self.assertEqual(replay["$type"], "Challenged")
            self.assertEqual(replay["receipt_selector"], challenged["receipt_selector"])
            self.assertEqual(replay["committed_at"], challenged["committed_at"])
            self.assertEqual(replay["challenge"], challenged["challenge"])
            self.assertEqual(
                [item["ref"] for item in replay["prior_conclusions"]],
                [item["ref"] for item in challenged["prior_conclusions"]],
            )
            return {
                "challenge_id": challenge_id,
                "challenge_revision": challenge_revision,
                "settled": settled,
            }

        outcome = await self._session(journey)
        settled = outcome["settled"]
        self.assertEqual(settled["$type"], "UnderstandingRecorded")
        self.assertEqual(settled["version"]["value"], 3)
        store = LifecycleStore(
            self.data / f"{REPOSITORY_ID}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        self.addCleanup(store.close)
        challenge = store.get_challenge(outcome["challenge_id"])
        self.assertEqual(
            challenge.facts.challenge_revision.value,
            outcome["challenge_revision"] + 1,
        )
        self.assertEqual(challenge.facts.state, m.ChallengeState.UNRESOLVED)

    async def test_resolved_challenge_reestablishes_with_new_external_support(
        self,
    ) -> None:
        _write(
            self.repo,
            "docs/adr.md",
            "Decision: the app emits line1.\n",
        )

        async def journey(session: ClientSession) -> dict:
            created = await self._record_create(session, "sub-challenge-resolved")
            self.assertEqual(created["$type"], "UnderstandingRecorded")
            understanding_id = created["understanding_id"]["value"]
            target_id = self._created_conclusion_id(created)
            request = self._challenge_request(
                created,
                "ch-resolved",
                "The current support does not settle the dispute.",
            )
            challenged = await self._call(session, "reconsider", request)
            self.assertEqual(challenged["$type"], "Challenged")
            challenge = challenged["challenge"]
            rejected = await self._curate_recorded(session, created, "curate-disputed")
            self.assertEqual(rejected["$type"], "Rejected")
            resolved = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "sub-challenge-resolve",
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": 1,
                    "actions": {
                        "confirm": [
                            {
                                "conclusion_id": target_id,
                                "support": [
                                    {
                                        "$type": "source",
                                        "locator": "src/app.py",
                                    },
                                    {
                                        "$type": "source",
                                        "locator": "docs/adr.md",
                                    },
                                ],
                            }
                        ]
                    },
                    "challenge_dispositions": [
                        {
                            "$type": "resolved",
                            "challenge_id": challenge["facts"]["challenge_id"]["value"],
                            "expected_challenge_revision": challenge["facts"][
                                "challenge_revision"
                            ]["value"],
                            "reasoning": (
                                "The ADR supplies the additional support required "
                                "to settle the challenge."
                            ),
                            "target_conclusion_ids": [target_id],
                        }
                    ],
                },
            )
            curated = await self._curate_recorded(session, resolved, "curate-resolved")
            self.assertEqual(curated["$type"], "UnderstandingRecorded")
            answer = await self._call(
                session,
                "ask",
                dict(repository_id=REPOSITORY_ID, reference="src/app.py"),
            )
            self.assertEqual(answer["$type"], "Answer")
            self.assertEqual(answer["status"]["disputed"], 0)
            return {
                "understanding_id": understanding_id,
                "target_id": target_id,
                "challenge_id": challenge["facts"]["challenge_id"]["value"],
                "resolved": resolved,
            }

        outcome = await self._session(journey)
        resolved = outcome["resolved"]
        self.assertEqual(resolved["$type"], "UnderstandingRecorded")
        self.assertEqual(resolved["version"]["value"], 2)

        store = LifecycleStore(
            self.data / f"{REPOSITORY_ID}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        self.addCleanup(store.close)
        challenge = store.get_challenge(outcome["challenge_id"])
        self.assertEqual(challenge.facts.state, m.ChallengeState.RESOLVED)
        assert challenge.resolution is not None
        self.assertEqual(challenge.resolution.facts.resulting_version.value, 2)
        self.assertEqual(len(challenge.resolution.conclusions), 1)
        self.assertEqual(
            challenge.resolution.conclusions[0].conclusion_id.value,
            outcome["target_id"],
        )
        self.assertEqual(challenge.resolution.conclusions[0].revision.value, 2)
        self.assertEqual(challenge.resolution.withdrawn, ())

        context = store.find_context(REPOSITORY_ID, "sub-challenge-resolve")
        self.assertIsNotNone(context)
        assert context is not None
        self.assertEqual(set(context.scope.paths), {"src/app.py", "docs/adr.md"})

        revision = next(
            item
            for item in store.get_conclusions(outcome["understanding_id"])
            if item.conclusion_id.value == outcome["target_id"]
            and item.revision.value == 2
        )
        assert isinstance(revision.content, m.SupportedConclusion)
        self.assertEqual(revision.content.scope, m.EvidenceScope(paths=("src/app.py",)))
        locators = {
            store.get_source_observation(
                dependency.observation_id.value
            ).evidence.locator
            for dependency in revision.content.support
            if isinstance(dependency, m.SourceSupport)
        }
        self.assertEqual(locators, {"src/app.py", "docs/adr.md"})

    async def test_structural_rejections_and_unknown_tool_through_stdio(
        self,
    ) -> None:
        async def journey(session: ClientSession) -> dict:
            surface_rejections = []
            for nested_repository in (REPOSITORY_ID, None):
                rejected = await self._call(
                    session,
                    "ask",
                    {
                        "repository_id": REPOSITORY_ID,
                        "surface": {
                            "kind": "FILE",
                            "locator": "src/app.py",
                            "repository_id": nested_repository,
                        },
                    },
                )
                self.assertEqual(rejected["$type"], "Rejected")
                self.assertEqual(rejected["cause_kind"], "validation")
                self.assertIn("repository_id", rejected["cause"])
                surface_rejections.append(rejected)

            verification_rejected = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "structural-verification",
                    "kind": "verification",
                    "run": {
                        "repository_id": REPOSITORY_ID,
                        "scope_description": "probe",
                        "scope_paths": ["src/app.py"],
                        "observations": [],
                        "evidence": [
                            {
                                "$type": "source",
                                "locator": "src/app.py",
                                "ranges": [],
                            }
                        ],
                        "command": "pytest -q",
                        "scenario": None,
                        "outcome": "PASS",
                        "observed_at": "2026-11-19T00:00:00Z",
                        "observer": "tester",
                    },
                },
            )
            self.assertEqual(verification_rejected["$type"], "Rejected")
            self.assertIn("run.repository_id", verification_rejected["cause"])

            created = await self._record_create(session, "structural-challenge-create")
            understanding_id = created["understanding_id"]["value"]
            target_id = self._created_conclusion_id(created)
            challenged = await self._call(
                session,
                "reconsider",
                {
                    "repository_id": REPOSITORY_ID,
                    "challenge": {
                        "request_id": "structural-challenge",
                        "understanding_id": understanding_id,
                        "target_version": 1,
                        "target_conclusions": [
                            {
                                "understanding_id": understanding_id,
                                "conclusion_id": target_id,
                                "revision": 1,
                            }
                        ],
                        "reason": "Exercise structural disposition rejection.",
                        "evidence": [],
                    },
                },
            )
            challenge = challenged["challenge"]
            disposition_rejected = await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "structural-disposition",
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": 1,
                    "actions": {
                        "confirm": [
                            {
                                "conclusion_id": target_id,
                                "locator": "src/app.py",
                            }
                        ]
                    },
                    "challenge_dispositions": [
                        {
                            "$type": "resolved",
                            "challenge_id": challenge["facts"]["challenge_id"]["value"],
                            "expected_challenge_revision": challenge["facts"][
                                "challenge_revision"
                            ]["value"],
                            "reasoning": "This payload must reject before the write.",
                            "resulting_version": 2,
                        }
                    ],
                },
            )
            self.assertEqual(disposition_rejected["$type"], "Rejected")
            self.assertIn("resulting_version", disposition_rejected["cause"])

            unavailable_requests = (
                (
                    "ask",
                    {
                        "repository_id": "repo-not-registered",
                        "surface": {"kind": "FILE", "locator": "src/app.py"},
                    },
                ),
                (
                    "record",
                    {
                        "repository_id": "repo-not-registered",
                        "request_id": "unavailable-record",
                        "kind": "understanding",
                        "surface": {"kind": "FILE", "locator": "src/app.py"},
                        "question": "What does the app do?",
                        "scope_paths": ["src/app.py"],
                        "conclusion": "The app emits line1.",
                        "locator": "src/app.py",
                    },
                ),
                (
                    "reconsider",
                    {
                        "repository_id": "repo-not-registered",
                        "changed_paths": ["src/app.py"],
                    },
                ),
            )
            for tool_name, arguments in unavailable_requests:
                unavailable = await self._call(session, tool_name, arguments)
                self.assertEqual(unavailable["$type"], "Unavailable", unavailable)
                self.assertIn("repo-not-registered", unavailable["failure"])
                self.assertIn("register or initialize", unavailable["recovery"])

            unknown = await session.call_tool("span_unknown_tool", {})
            self.assertTrue(unknown.is_error)
            return {
                "understanding_id": understanding_id,
                "challenge_id": challenge["facts"]["challenge_id"]["value"],
                "surface_rejections": surface_rejections,
            }

        outcome = await self._session(journey)
        store = LifecycleStore(
            self.data / f"{REPOSITORY_ID}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        self.addCleanup(store.close)
        self.assertEqual(
            store.get_understanding(outcome["understanding_id"]).current_version.value,
            1,
        )
        self.assertEqual(
            store.get_challenge(outcome["challenge_id"]).facts.state,
            m.ChallengeState.OPEN,
        )

    async def test_reconsider_context_reuses_unchanged_admitted_support(
        self,
    ) -> None:
        _write(self.repo, "src/b.py", "support b\n")

        async def create(session: ClientSession) -> dict:
            return await self._call(
                session,
                "record",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "multi-support-create",
                    "kind": "understanding",
                    "surface": {"kind": "FILE", "locator": "src/app.py"},
                    "question": "What does the app emit?",
                    "scope_paths": ["src/app.py"],
                    "conclusion": "The app emits line1 using B.",
                    "support": [
                        {"$type": "source", "locator": "src/app.py"},
                        {"$type": "source", "locator": "src/b.py"},
                    ],
                },
            )

        created = await self._session(create)
        understanding_id = created["understanding_id"]["value"]
        target_id = self._created_conclusion_id(created)

        store = LifecycleStore(
            self.data / f"{REPOSITORY_ID}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        version_one = store.get_version_conclusions(understanding_id, 1)
        revision_one = next(
            item for item in version_one if item.conclusion_id.value == target_id
        )
        assert isinstance(revision_one.content, m.SupportedConclusion)
        by_locator = {
            store.get_source_observation(
                dependency.observation_id.value
            ).evidence.locator: dependency.observation_id.value
            for dependency in revision_one.content.support
            if isinstance(dependency, m.SourceSupport)
        }
        unchanged_observation = by_locator["src/b.py"]
        store.close()

        _write(self.repo, "src/app.py", "changed\n")

        async def reconsider(session: ClientSession) -> dict:
            return await self._call(
                session,
                "reconsider",
                {
                    "repository_id": REPOSITORY_ID,
                    "changed_paths": ["src/app.py"],
                },
            )

        changed = await self._session(reconsider)
        affected = next(
            item
            for item in changed["surfaces"]
            if item["surface"]["locator"] == "src/app.py"
        )
        conclusion = next(
            item
            for item in affected["conclusions"]
            if item["ref"]["understanding_id"]["value"] == understanding_id
        )
        context_id = changed["reestablishment_contexts"][0]["context_id"]["value"]

        store = LifecycleStore(
            self.data / f"{REPOSITORY_ID}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        self.assertTrue(
            store.has_admitted_observation(context_id, unchanged_observation)
        )
        store.close()

        async def reestablish(session: ClientSession) -> dict:
            return await self._call(
                session,
                "record",
                {
                    "request_id": "multi-support-reestablish",
                    "context": changed["reestablishment_contexts"][0],
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": conclusion["expected_version"]["value"],
                    "actions": {
                        "confirm": [
                            {
                                "conclusion_id": target_id,
                                "support": [
                                    {
                                        "$type": "source",
                                        "locator": "src/app.py",
                                    },
                                    {
                                        "$type": "admitted_source",
                                        "observation_id": unchanged_observation,
                                    },
                                ],
                            }
                        ]
                    },
                },
            )

        updated = await self._session(reestablish)
        self.assertEqual(updated["$type"], "UnderstandingRecorded")
        self.assertEqual(updated["version"]["value"], 2)

        store = LifecycleStore(
            self.data / f"{REPOSITORY_ID}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        self.addCleanup(store.close)
        version_two = store.get_version_conclusions(understanding_id, 2)
        revision_two = next(
            item for item in version_two if item.conclusion_id.value == target_id
        )
        assert isinstance(revision_two.content, m.SupportedConclusion)
        support_ids = {
            dependency.observation_id.value
            for dependency in revision_two.content.support
            if isinstance(dependency, m.SourceSupport)
        }
        self.assertIn(unchanged_observation, support_ids)

    async def test_parent_address_admits_evidence_at_registered_child(self) -> None:
        child_id = "repo-child"
        child = self.repo / "projects" / child_id
        _write(child, "src/child.py", "child source\n")
        (self.repo / "alias-to-child").symlink_to(child, target_is_directory=True)
        store = LifecycleStore(
            self.data / f"{child_id}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        store.register_repository(child_id, str(child.resolve()))
        store.close()
        parent_store = LifecycleStore(
            self.data / f"{REPOSITORY_ID}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        try:
            parent_store.put_surface(
                m.Surface(
                    key=m.SurfaceKey(
                        REPOSITORY_ID,
                        m.SurfaceKind.SERVICE,
                        f"projects/{child_id}/src/child.py",
                    ),
                    boundary=m.SurfaceBoundary(paths=("src/app.py",)),
                )
            )
        finally:
            parent_store.close()

        async def journey(session: ClientSession) -> dict:
            member = await self._call(
                session,
                "ask",
                {
                    "repository_id": child_id,
                    "surface": {"kind": "FILE", "locator": "src/child.py"},
                },
            )
            parent_path = f"projects/{child_id}/src/child.py"
            parent = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "surface": {"kind": "FILE", "locator": parent_path},
                },
            )
            self.assertEqual(parent["surface"], member["surface"])
            ambiguous = await self._call(
                session,
                "ask",
                {"repository_id": REPOSITORY_ID, "reference": parent_path},
            )
            self.assertEqual(ambiguous["$type"], "AmbiguousSurface")
            self.assertEqual(
                {
                    (item["repository_id"], item["kind"], item["locator"])
                    for item in ambiguous["candidates"]
                },
                {
                    (REPOSITORY_ID, "SERVICE", parent_path),
                    (child_id, "FILE", "src/child.py"),
                },
            )
            rejected = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "cross-owner-admission",
                    "surface": {"kind": "FILE", "locator": parent_path},
                    "evidence": [{"locator": "src/app.py"}],
                },
            )
            self.assertEqual(rejected["$type"], "Rejected")
            self.assertIn(REPOSITORY_ID, rejected["cause"])
            self.assertIn(child_id, rejected["cause"])
            for invalid_path in (
                str(child / "src/child.py"),
                "../outside.py",
                "alias-to-child/src/child.py",
            ):
                invalid = await self._call(
                    session,
                    "ask",
                    {
                        "repository_id": REPOSITORY_ID,
                        "reference": invalid_path,
                    },
                )
                self.assertEqual(invalid["$type"], "Rejected")
            return await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "nested-admission",
                    "surface": {"kind": "FILE", "locator": parent_path},
                    "evidence": [{"locator": parent_path}],
                },
            )

        result = await self._session(journey, extra_repos=(child,))
        self.assertEqual(result["admission"]["context"]["repository_id"], child_id)

    async def test_surface_set_mixed_owners_errors_and_ordinary_answers(self) -> None:
        child = self.repo / "projects" / "child"
        _write(child, "src/child.py", "child\n")
        store = LifecycleStore(
            self.data / "child.db", retention=DEFAULT_LIFECYCLE_RETENTION
        )
        store.register_repository("child", str(child.resolve()))
        store.close()
        (self.repo / "alias").symlink_to(child, target_is_directory=True)
        surfaces = [
            {"kind": "FILE", "locator": path}
            for path in (
                "src/app.py",
                "projects/child/src/child.py",
                "../outside.py",
                "alias/src/child.py",
                "projects/child/src/child.py",
            )
        ]
        selector = {
            "$type": "SurfaceSetSelector",
            "repository_id": REPOSITORY_ID,
            "surfaces": surfaces,
        }

        async def journey(session):
            created = await self._record_create(session, "group-create")
            await self._curate_recorded(session, created, "group-curate")
            grouped = await self._call(session, "ask", {"selector": selector})
            self.assertEqual(grouped["$type"], "SurfaceSetResult")
            self.assertEqual(grouped["total"], len(surfaces))
            self.assertFalse(grouped["truncated"])
            items = grouped["items"]
            self.assertEqual(
                [item["index"] for item in items], list(range(len(surfaces)))
            )
            self.assertEqual(
                [item["result"]["$type"] for item in items],
                ["Answer", "Gap", "Rejected", "Rejected", "Gap"],
            )
            self.assertEqual(items[0]["surface"]["repository_id"], REPOSITORY_ID)
            self.assertEqual(items[1]["surface"]["repository_id"], "child")
            self.assertEqual(items[1]["surface"]["locator"], "src/child.py")
            self.assertIsNone(items[2].get("surface"))
            self.assertIsNone(items[3].get("surface"))
            self.assertEqual(items[1]["result"], items[4]["result"])
            singular = await self._call(
                session,
                "ask",
                {
                    "repository_id": "child",
                    "surface": {"kind": "FILE", "locator": "src/child.py"},
                },
            )
            self.assertEqual(items[1]["result"], singular)

        await self._session(journey, extra_repos=(child,))

    async def test_surface_set_resume_after_restart_rejects_owner_drift(self) -> None:
        child = self.repo / "projects" / "child"
        _write(child, "src/child.py", "child\n")
        store = LifecycleStore(
            self.data / "child.db", retention=DEFAULT_LIFECYCLE_RETENTION
        )
        store.register_repository("child", str(child.resolve()))
        store.close()
        surface = {"kind": "FILE", "locator": "projects/child/src/child.py"}
        selector = {
            "$type": "SurfaceSetSelector",
            "repository_id": REPOSITORY_ID,
            "surfaces": [surface] * 12,
        }
        budget = 4200

        async def initial(session):
            return await self._call(session, "ask", {"selector": selector})

        result = await self._session(initial, budget=budget)
        self.assertEqual(result["$type"], "SurfaceSetResult")
        self.assertTrue(result["truncated"])

        async def resume(session):
            token = result["continuation"]
            indices = [item["index"] for item in result["items"]]
            while token:
                page = await self._call(session, "ask", {"continuation": token})
                self.assertEqual(page["$type"], "ResultPage")
                self.assertEqual(page["selection_id"], result["selection_id"])
                for part in page["parts"]:
                    if part["$type"] == "SurfaceOutcomesPart":
                        indices.extend(item["index"] for item in part["items"])
                token = page.get("continuation")
            self.assertEqual(indices, list(range(12)))

        await self._session(resume, budget=budget)

        async def drift(session):
            rejected = await self._call(
                session, "ask", {"continuation": result["continuation"]}
            )
            self.assertEqual(rejected["$type"], "Rejected")

        await self._session(drift, budget=budget, extra_repos=(child,))

    async def test_addressed_request_identity_survives_registry_change(self) -> None:
        child = self.repo / "projects" / "child"
        _write(child, "src/child.py", "child source\\n")
        nested = child / "src"
        for repository in (child, nested):
            store = LifecycleStore(
                self.data / f"{repository.name}.db",
                retention=DEFAULT_LIFECYCLE_RETENTION,
            )
            store.register_repository(repository.name, str(repository.resolve()))
            store.close()
        path = "projects/child/src/child.py"
        admission = {
            "repository_id": REPOSITORY_ID,
            "request_id": "addressed-admission",
            "surface": {"kind": "FILE", "locator": path},
            "evidence": [{"locator": path}],
        }
        recording = {
            "repository_id": REPOSITORY_ID,
            "request_id": "addressed-recording",
            "kind": "understanding",
            "question": "What is in the child?",
            "scope_paths": [path],
            "locator": path,
            "conclusion": "The child source contains text.",
        }

        async def initial(session):
            admitted = await self._call(session, "ask", admission)
            recorded = await self._call(session, "record", recording)
            self.assertEqual(admitted["admission"]["context"]["repository_id"], "child")
            self.assertEqual(recorded["$type"], "UnderstandingRecorded")
            self.assertEqual(recorded["receipt_selector"]["repository_id"], "child")
            return admitted["admission"], recorded["receipt_selector"]

        original_admission, original_receipt = await self._session(
            initial, extra_repos=(child,)
        )

        async def retry(session):
            # A deeper registered owner is now available. Neither accepted
            # identity may be translated again, or issue a replacement.
            admitted = await self._call(
                session,
                "ask",
                {**admission, "evidence": admission["evidence"] * 2},
            )
            self.assertEqual(admitted["admission"], original_admission)
            replay = await self._call(session, "record", recording)
            self.assertEqual(replay["receipt_selector"], original_receipt)
            changed = await self._call(
                session, "record", {**recording, "conclusion": "Different content."}
            )
            self.assertEqual(changed["$type"], "Rejected")
            other_origin = await self._call(
                session,
                "ask",
                {
                    **admission,
                    "repository_id": "child",
                    "surface": {"kind": "FILE", "locator": "src/child.py"},
                    "evidence": [{"locator": "src/child.py"}],
                },
            )
            self.assertEqual(other_origin["$type"], "Rejected")
            cross_operation = await self._call(
                session,
                "record",
                {**recording, "request_id": admission["request_id"]},
            )
            self.assertEqual(cross_operation["$type"], "Rejected")

        await self._session(retry, extra_repos=(child, nested))
        store = LifecycleStore(
            self.data / "child.db", retention=DEFAULT_LIFECYCLE_RETENTION
        )
        try:
            receipt = store.get_receipt(
                m.RecordingKey("child", m.RequestId("addressed-recording"))
            )
            assert receipt is not None
            self.assertEqual(receipt.original_addressing_repository_id, REPOSITORY_ID)
            context = store.find_context_by_request(
                "child", m.RequestId("addressed-admission")
            )
            assert context is not None and context.addressing is not None
            self.assertEqual(context.addressing.repository_id, REPOSITORY_ID)
        finally:
            store.close()

    async def test_live_context_cannot_be_misrouted_to_another_repository(self) -> None:
        other_id = "repo-other"
        other = self.repo.parent / other_id
        other.mkdir()
        _write(other, "src/app.py", "line1\nline2\n")
        store = LifecycleStore(
            self.data / f"{other_id}.db",
            retention=DEFAULT_LIFECYCLE_RETENTION,
        )
        store.register_repository(other_id, str(other.resolve()))
        store.close()

        async def journey(session: ClientSession) -> dict:
            gap = await self._call(
                session,
                "ask",
                {
                    "repository_id": REPOSITORY_ID,
                    "request_id": "wrong-route-ask",
                    "surface": {"kind": "FILE", "locator": "src/app.py"},
                    "evidence": [{"locator": "src/app.py"}],
                },
            )
            self.assertEqual(gap["$type"], "Gap")
            context = gap["admission"]["context"]
            result = await self._call(
                session,
                "record",
                {
                    "request_id": "wrong-route-record",
                    "context": context,
                    "kind": "understanding",
                    "question": "What happens here?",
                    "scope_paths": ["src/app.py"],
                    "conclusion": "The app has content.",
                    "locator": "src/app.py",
                },
            )
            return result

        result = await self._session(journey, extra_repos=(other,))
        self.assertNotEqual(result["$type"], "Unavailable")
        self.assertNotIn("unknown context", json.dumps(result).lower())


if __name__ == "__main__":
    unittest.main()
