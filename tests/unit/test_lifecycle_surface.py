"""Shipped MCP surface: three tools, exact routing, and typed rejections."""

from __future__ import annotations

import dataclasses
import datetime
import json
import pathlib
import unittest
from unittest import mock

from span.core import model as m
from span.core.schema import record_wire as rw
from span.shell.mcp import (
    TOOL_NAMES,
    TOOL_OUTPUT_SCHEMAS,
    TOOL_SCHEMAS,
    McpAdapter,
    ServiceContext,
    decode_request,
)
from span.shell.mcp import adapter as adapter_module

REPO = "surface-repo"
EXPECTED = {"ask", "record", "reconsider"}


def _context():
    return ServiceContext(
        repository_id=REPO,
        root="/repo",
        evidence=mock.Mock(),
        store=mock.Mock(),
        lifecycle=mock.Mock(),
        evidence_service=mock.Mock(),
        understand=mock.Mock(),
        support=mock.Mock(),
        reconsider=mock.Mock(),
        answer=mock.Mock(),
    )


def _adapter(context):
    return McpAdapter(contexts={REPO: context})


class AcceptedEgressTest(unittest.TestCase):
    def _accepted(self, command="pytest"):
        return m.VerificationRecorded(
            receipt_selector=m.ReceiptRetrievalSelector("repo", "request"),
            committed_at=datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc),
            run_id=m.VerificationRunId("run"),
            command=command,
            scenario=None,
            outcome=m.VerificationOutcome.PASS,
            qualification=m.SupportUnavailable("support unavailable"),
        )

    def _assert_handoff(self, result, accepted):
        self.assertFalse(result.is_error)
        payload = json.loads(result.content)
        self.assertEqual(result.structured_content, payload)
        self.assertEqual(payload["$type"], "AcceptedDetailUnavailable")
        request = decode_request("ask", {"selector": payload["receipt_selector"]})
        self.assertEqual(request.selector, accepted.receipt_selector)
        self.assertEqual(payload["committed_at"], accepted.committed_at.isoformat())
        self.assertEqual(
            set(payload),
            {"$type", "receipt_selector", "committed_at", "reason", "recovery"},
        )
        self.assertNotIn("private failure", result.content)

    def test_oversized_accepted_detail_preserves_receipt_identity(self):
        accepted = self._accepted(command="x" * 4096)
        result = adapter_module._encoded_result(
            accepted, grammar=m.RecordResult, limit=512
        )
        self._assert_handoff(result, accepted)
        self.assertLessEqual(len(result.content.encode("utf-8")), 512)

    def test_accepted_projection_failure_uses_identity_only(self):
        accepted = self._accepted()
        original = adapter_module.canonical_result_payload

        def project(value, grammar):
            if value is accepted:
                raise ValueError("private failure")
            return original(value, grammar)

        with mock.patch.object(
            adapter_module, "canonical_result_payload", side_effect=project
        ):
            result = adapter_module._encoded_result(accepted, grammar=m.RecordResult)
        self._assert_handoff(result, accepted)

    def test_accepted_serialization_failure_uses_identity_only(self):
        accepted = self._accepted()
        original = adapter_module.encode_result_payload

        def encode(payload):
            if payload["$type"] == "VerificationRecorded":
                raise RuntimeError("private failure")
            return original(payload)

        with mock.patch.object(
            adapter_module, "encode_result_payload", side_effect=encode
        ):
            result = adapter_module._encoded_result(accepted, grammar=m.RecordResult)
        self._assert_handoff(result, accepted)

    def test_uncommitted_encoding_defect_is_not_acceptance(self):
        with (
            mock.patch.object(
                adapter_module,
                "canonical_result_payload",
                side_effect=RuntimeError("private failure"),
            ),
            self.assertLogs("span.service.continuation", level="ERROR"),
        ):
            result = adapter_module._encoded_result(
                m.Unavailable("ask", "unavailable", "retry"), grammar=m.AskResult
            )
        self.assertTrue(result.is_error)
        self.assertNotIn("private failure", result.content)
        self.assertNotIn("AcceptedDetailUnavailable", result.content)

    def test_wrong_operation_result_is_not_delivered_as_acceptance(self):
        context = _context()
        context.answer.ask.return_value = self._accepted()
        with self.assertLogs("span.shell.mcp.adapter", level="ERROR"):
            result = _adapter(context).dispatch(
                "ask", {"repository_id": REPO, "reference": "src/a.py"}
            )
        self.assertTrue(result.is_error)
        self.assertNotIn("VerificationRecorded", result.content)
        self.assertNotIn("AcceptedDetailUnavailable", result.content)

    def test_private_nested_result_is_not_delivered(self):
        accepted = self._accepted()
        object.__setattr__(accepted, "qualification", m.VerificationRunId("private"))
        with self.assertLogs("span.service.continuation", level="ERROR"):
            result = adapter_module._encoded_result(accepted, grammar=m.RecordResult)
        self._assert_handoff(result, accepted)
        self.assertNotIn("private", result.content)

    def test_accepted_detail_that_fits_is_not_replaced(self):
        accepted = self._accepted()
        result = adapter_module._encoded_result(accepted, grammar=m.RecordResult)
        self.assertFalse(result.is_error)
        self.assertEqual(json.loads(result.content)["$type"], "VerificationRecorded")


class BoundContinuationRoutingTest(unittest.TestCase):
    def _bound(self, binding):
        now = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
        fingerprint = m.ContentDigest("fingerprint")
        selection = m.DeliverySelection(
            "selection",
            now,
            now + datetime.timedelta(hours=1),
            fingerprint,
            binding,
        )
        position = m.DeliveryPosition(m.delivery_extents(binding)[0][0], 0, fingerprint)
        return selection, position

    def test_history_routes_to_exact_bound_owner_before_context_open(self):
        owner = "z-owner"
        bound = self._bound(
            m.OrdinaryReadBinding(
                owner,
                m.AskRequest(repository_id=owner, reference="src/a.py"),
                m.ResultKind.ANSWER,
                (m.DeliveryRange(m.DeliveryCollection.VERIFICATION_HISTORY, 0, 1),),
                (m.VerificationRunId("run-1"),),
            )
        )
        selected = dataclasses.replace(_context(), repository_id=owner)
        selected.answer.resume_ordinary.return_value = m.Unavailable(
            "ask", "fixture result", "retry"
        )
        installation = mock.Mock()
        installation.continuation_service.return_value.load.return_value = bound
        loader = mock.Mock(side_effect=AssertionError("unrelated repository opened"))
        adapter = McpAdapter(
            contexts={owner: selected},
            repository_locators={"a-first": "/first"},
            context_loader=loader,
            functional_pyramid=installation,
        )
        result = adapter.dispatch("ask", {"continuation": "issued-token"})
        self.assertFalse(result.is_error)
        selected.answer.resume_ordinary.assert_called_once_with(
            *bound, surface_reader=adapter._read_surface
        )
        installation.continuation_service.return_value.load.assert_called_once_with(
            "issued-token"
        )
        loader.assert_not_called()
        installation.resume_delivery.assert_not_called()

    def test_installation_continuation_needs_no_repository_context(self):
        bound = self._bound(
            m.PyramidStatusReadBinding(
                m.FunctionalPyramidSelector(repository_id="repo-a"),
                m.FunctionalPyramidId("pyramid"),
                m.FunctionalPyramidVersion(1),
                ("repo-a",),
                1,
            )
        )
        installation = mock.Mock()
        installation.continuation_service.return_value.load.return_value = bound
        installation.resume_delivery.return_value = m.FunctionalPyramidUnavailable(
            failure="fixture result", recovery="retry"
        )
        loader = mock.Mock(side_effect=AssertionError("repository opened"))
        adapter = McpAdapter(
            repository_locators={"a-first": "/first"},
            context_loader=loader,
            functional_pyramid=installation,
        )
        result = adapter.dispatch("ask", {"continuation": "issued-token"})
        self.assertFalse(result.is_error)
        installation.resume_delivery.assert_called_once_with(bound)
        loader.assert_not_called()

    def test_unknown_bound_owner_does_not_fall_back_to_another_repository(self):
        bound = self._bound(
            m.OrdinaryReadBinding(
                "missing",
                m.AskRequest(repository_id="missing", reference="src/a.py"),
                m.ResultKind.ANSWER,
                (m.DeliveryRange(m.DeliveryCollection.VERIFICATION_HISTORY, 0, 1),),
                (m.VerificationRunId("run-1"),),
            )
        )
        installation = mock.Mock()
        installation.continuation_service.return_value.load.return_value = bound
        loader = mock.Mock(side_effect=AssertionError("wrong owner opened"))
        adapter = McpAdapter(
            repository_locators={"a-first": "/first"},
            context_loader=loader,
            functional_pyramid=installation,
        )
        result = adapter.dispatch("ask", {"continuation": "issued-token"})
        self.assertFalse(result.is_error)
        self.assertEqual(
            json.loads(result.content)["cause_kind"], "continuation_invalid"
        )
        loader.assert_not_called()


class ToolListTest(unittest.TestCase):
    def test_exact_shipped_tool_list(self):
        self.assertEqual(set(TOOL_NAMES), EXPECTED)
        self.assertEqual(len(TOOL_NAMES), len(EXPECTED))

    def test_every_output_schema_is_json_serializable(self):
        for name, schema in TOOL_OUTPUT_SCHEMAS.items():
            self.assertIsInstance(json.dumps(schema), str, name)

    def test_reconsider_description_states_the_filter_rule(self):
        description = TOOL_SCHEMAS["reconsider"]["description"]
        self.assertIn("complete containment set", description)
        self.assertIn("containment-only", description)
        self.assertIn("REASSESSMENT_REQUIRED", description)
        self.assertIn("UNVERIFIABLE", description)
        self.assertIn("must not be re-sorted", description)

    def test_ask_output_schema_carries_historical_content_and_stale_refs(self):
        ask = json.dumps(TOOL_OUTPUT_SCHEMAS["ask"])
        self.assertIn("HistoricalConclusion", ask)
        self.assertIn("understanding_version", ask)
        self.assertIn("StaleConclusionRef", ask)
        self.assertIn("stale_refs", ask)

    def test_record_exposes_the_closed_result_union(self):
        text = json.dumps(TOOL_OUTPUT_SCHEMAS["record"])
        for variant in (
            "SurfaceDeclared",
            "VerificationRecorded",
            "AcceptedDetailUnavailable",
            "Rejected",
            "Unavailable",
        ):
            self.assertIn(variant, text)
        ask = json.dumps(TOOL_OUTPUT_SCHEMAS["ask"])
        # The ask union follows lifecycle §4.1 as amended: no EvidencePage,
        # no source-content result and no effect-family restart result.
        for variant in (
            "ResultPage",
            "Answer",
            "Gap",
            "UnderstandingRecorded",
            "RetrievedUnderstanding",
        ):
            self.assertIn(variant, ask)
        for variant in (
            "EvidencePage",
            "VerificationRecorded",
            "SurfaceDeclared",
            "AcceptedDetailUnavailable",
        ):
            self.assertNotIn(variant, ask)
        reconsider = json.dumps(TOOL_OUTPUT_SCHEMAS["reconsider"])
        for variant in ("Changed", "Challenged", "Rejected", "Unavailable"):
            self.assertIn(variant, reconsider)

    def test_every_tool_has_object_request_and_result_schema(self):
        for name in EXPECTED:
            self.assertEqual(TOOL_SCHEMAS[name]["type"], "object", name)
            self.assertEqual(TOOL_OUTPUT_SCHEMAS[name]["type"], "object", name)

    def test_non_current_name_uses_unknown_tool_path(self):
        context = _context()
        adapter = _adapter(context)
        result = adapter.dispatch("understand_question", {"repository_id": REPO})
        self.assertTrue(result.is_error)
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "ToolError")
        self.assertEqual(payload["kind"], "unknown_tool")
        self.assertIsNone(payload["replacement"])
        context.answer.ask.assert_not_called()

    def test_unknown_tool_rejects(self):
        for name in ("nope", "locate", "neighbors"):
            with self.subTest(name=name):
                result = _adapter(_context()).dispatch(name, {})
                self.assertTrue(result.is_error)
                self.assertEqual(json.loads(result.content)["kind"], "unknown_tool")


class ResponseBudgetTest(unittest.TestCase):
    def test_server_config_applies_the_installed_budget(self):
        from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY
        from span.shell.mcp_server import ServerConfig, _policy

        default = _policy(ServerConfig(data_dir=pathlib.Path("/tmp/span")))
        self.assertEqual(
            default.max_response_bytes,
            DEFAULT_SERVICE_BOUNDS_POLICY.max_response_bytes,
        )
        configured = _policy(
            ServerConfig(data_dir=pathlib.Path("/tmp/span"), response_budget_bytes=1234)
        )
        self.assertEqual(configured.max_response_bytes, 1234)


class RoutingTest(unittest.TestCase):
    def test_tools_map_to_one_service_method_each(self):
        requests = {
            "ask": {"reference": "src/a.py"},
            "record": {
                "kind": "understanding",
                "request_id": "write",
                "question": "What does it do?",
                "scope_paths": ["src/a.py"],
                "locator": "src/a.py",
                "conclusion": "It does a thing.",
            },
            "reconsider": {"changed_paths": ["src/a.py"]},
        }
        for tool, fields in requests.items():
            with self.subTest(tool=tool):
                context = _context()
                adapter = _adapter(context)
                operations = {
                    "ask": context.answer.ask,
                    "record": context.lifecycle.record,
                    "reconsider": context.reconsider.reconsider,
                }
                operations[tool].return_value = m.Unavailable(tool, "fixture", "retry")
                arguments = {"repository_id": REPO, **fields}
                result = adapter.dispatch(tool, arguments)
                self.assertFalse(result.is_error)
                request = decode_request(tool, arguments)
                for name, operation in operations.items():
                    if name != tool:
                        operation.assert_not_called()
                    elif tool == "ask":
                        operation.assert_called_once_with(
                            request,
                            original_selection=None,
                            surface_reader=adapter._read_surface,
                        )
                    else:
                        operation.assert_called_once_with(request)

    def test_ask_accepts_an_exact_surface(self):
        request = decode_request(
            "ask",
            {
                "repository_id": REPO,
                "surface": {"kind": "FILE", "locator": "src/a.py"},
            },
        )
        assert isinstance(request, m.AskRequest)
        self.assertEqual(request.surface.kind, m.SurfaceKind.FILE)
        self.assertEqual(request.surface.locator, "src/a.py")

    def test_ask_accepts_a_continuation_without_request_id(self):
        request = decode_request("ask", {"continuation": "span1_token"})
        assert isinstance(request, m.AskRequest)
        self.assertEqual(request.continuation, "span1_token")
        self.assertIsNone(request.request_id)

    def test_record_accepts_the_flat_identity_and_actions(self):
        request = decode_request(
            "record",
            {
                "repository_id": REPO,
                "request_id": "write-1",
                "kind": "understanding",
                "surface": {"kind": "FILE", "locator": "src/a.py"},
                "question": "What does it do?",
                "scope_paths": ["src/a.py"],
                "conclusion": "It does a thing.",
                "assertion_nature": "DESCRIPTIVE",
                "locator": "src/a.py",
            },
        )
        assert isinstance(request, rw.RecordRequestWire)
        self.assertEqual(request.kind, m.RecordKind.UNDERSTANDING)
        self.assertEqual(request.request_id, "write-1")
        self.assertEqual(request.conclusion, "It does a thing.")
        self.assertEqual(request.locator, "src/a.py")

    def test_record_accepts_a_surface_declaration(self):
        request = decode_request(
            "record",
            {
                "repository_id": REPO,
                "request_id": "surface-1",
                "kind": "surface",
                "action": "create",
                "surface": {
                    "kind": "SERVICE",
                    "locator": "billing",
                    "boundary": {"paths": ["src/billing"], "symbols": []},
                    "parent": None,
                },
            },
        )
        assert isinstance(request, rw.RecordRequestWire)
        self.assertEqual(request.kind, m.RecordKind.SURFACE)
        self.assertEqual(request.action, m.SurfaceAction.CREATE)

    def test_ask_rejects_context_id(self):
        with self.assertRaisesRegex(ValueError, "unknown field"):
            decode_request(
                "ask",
                {
                    "repository_id": REPO,
                    "request_id": "req-1",
                    "reference": "src/a.py",
                    "context_id": "ctx-1",
                    "question": "What?",
                },
            )

    def test_no_public_operation_accepts_a_response_budget(self):
        for name, schema in TOOL_SCHEMAS.items():
            self.assertNotIn("max_evidence_bytes", json.dumps(schema), name)
            self.assertNotIn('"bounds"', json.dumps(schema), name)


class ErrorEnvelopeTest(unittest.TestCase):
    def _dispatch(self, context, exc):
        context.lifecycle.record.side_effect = exc
        adapter = _adapter(context)
        with (
            mock.patch.object(adapter_module, "decode_request", return_value=object()),
            mock.patch.object(adapter_module, "strip_route", return_value=({}, None)),
            mock.patch.object(adapter_module, "repository_route", return_value=REPO),
        ):
            return adapter.dispatch("record", {})

    def test_validation_and_source_drift_are_distinct(self):
        from span.core.recording import RecordingValidationError
        from span.core.rejection import RejectionCauseKind

        result = self._dispatch(
            _context(),
            RecordingValidationError(
                "support is not current: REASSESSMENT_REQUIRED: changed",
                cause_kind=RejectionCauseKind.SOURCE_DRIFT,
            ),
        )
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Rejected")
        self.assertFalse(result.is_error)
        self.assertEqual(payload["cause_kind"], "source_drift")
        self.assertEqual(payload["cause"], "recorded support is not current")

    def test_exact_lookup_rejection_names_public_identity(self):
        from span.core.recording import RecordingValidationError

        result = self._dispatch(
            _context(),
            RecordingValidationError(
                "internal lookup text",
                public_identity="u:missing",
                public_cause="the exact understanding 'u:missing' does not exist",
            ),
        )
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Rejected")
        self.assertEqual(payload["identity"], "u:missing")
        self.assertEqual(
            payload["cause"],
            "the exact understanding 'u:missing' does not exist",
        )

    def test_version_conflict_names_the_current_version(self):
        from span.core.recording import RecordingConflict

        result = self._dispatch(
            _context(),
            RecordingConflict(
                "expected understanding version 1 does not match current 3",
                current_version=3,
            ),
        )
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Rejected")
        self.assertEqual(payload["cause_kind"], "version_conflict")
        self.assertEqual(payload["current_version"], 3)
        self.assertIn("current version", payload["required_action"])

    def test_surface_conflict_is_rejected_with_the_current_boundary_version(self):
        from span.core.rejection import Rejection, RejectionCauseKind

        result = self._dispatch(
            _context(),
            Rejection(
                "surface 'billing' is at boundary version 2, not 1",
                cause_kind=RejectionCauseKind.SURFACE_CONFLICT,
                current_boundary_version=2,
            ),
        )
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Rejected")
        self.assertFalse(result.is_error)
        self.assertEqual(payload["cause_kind"], "surface_conflict")
        self.assertEqual(payload["current_boundary_version"], 2)
        self.assertIsNone(payload["current_version"])

    def test_untyped_programming_value_error_is_internal(self):
        sentinel = "private semantic evaluator contract defect"
        result = self._dispatch(_context(), ValueError(sentinel))
        payload = json.loads(result.content)
        self.assertTrue(result.is_error)
        self.assertEqual(payload["kind"], "internal")
        self.assertNotIn(sentinel, result.content)

    def test_store_invariant_is_internal_not_unavailable(self):
        from span.shell.sqlite_store.lifecycle import LifecycleStoreInvariantError

        result = self._dispatch(
            _context(), LifecycleStoreInvariantError("private invariant detail")
        )
        payload = json.loads(result.content)
        self.assertTrue(result.is_error)
        self.assertEqual(payload["kind"], "internal")
        self.assertNotIn("private invariant detail", json.dumps(payload))

    def test_schema_version_failure_is_unavailable_not_rejected(self):
        from span.shell.sqlite_store.lifecycle import SchemaVersionError

        result = self._dispatch(_context(), SchemaVersionError("schema 9 is newer"))
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Unavailable")
        self.assertFalse(result.is_error)

    def test_unavailable_does_not_leak_internal_exception_text(self):
        from span.shell.sqlite_store.lifecycle import SchemaVersionError

        sentinel = "/private/span/SECRET.db table=investigation_contexts"
        result = self._dispatch(
            _context(),
            SchemaVersionError(f"schema mismatch at {sentinel}"),
        )
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Unavailable")
        self.assertNotIn(sentinel, json.dumps(payload))

    def test_rejected_does_not_leak_internal_exception_text(self):
        from span.core.recording import RecordingConflict
        from span.core.rejection import RejectionCauseKind

        sentinel = "/private/span/SECRET.db binding_digest=deadbeef"
        result = self._dispatch(
            _context(),
            RecordingConflict(
                f"internal conflict at {sentinel}",
                cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
            ),
        )
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Rejected")
        self.assertNotIn(sentinel, json.dumps(payload))

    def test_unexpected_exception_is_contained_without_internal_text(self):
        sentinel = "/private/span/SECRET.db traceback=internal"
        result = self._dispatch(_context(), RuntimeError(sentinel))
        payload = json.loads(result.content)
        self.assertTrue(result.is_error)
        self.assertNotIn(sentinel, json.dumps(payload))

    def test_replay_conflict_carries_its_own_cause(self):
        from span.core.recording import RecordingConflict
        from span.core.rejection import RejectionCauseKind

        result = self._dispatch(
            _context(),
            RecordingConflict(
                "this request identity already committed different content",
                cause_kind=RejectionCauseKind.REPLAY_CONFLICT,
            ),
        )
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Rejected")
        self.assertEqual(payload["cause_kind"], "replay_conflict")
        self.assertIsNone(payload["current_version"])

    def test_structural_lifecycle_ingress_is_a_rejected_result(self):
        adapter = _adapter(_context())
        result = adapter.dispatch(
            "record",
            {
                "repository_id": REPO,
                "request_id": "req-structural",
                "kind": "verification",
                "run": {
                    "repository_id": REPO,
                    "scope_description": "probe",
                    "scope_paths": ["src/a.py"],
                    "observations": ["obs-1"],
                    "command": "pytest",
                    "scenario": None,
                    "outcome": "PASS",
                    "observed_at": "2026-11-19T00:00:00+00:00",
                    "observer": "test",
                },
            },
        )
        payload = json.loads(result.content)
        self.assertFalse(result.is_error)
        self.assertEqual(payload["$type"], "Rejected")
        self.assertEqual(payload["cause_kind"], "validation")
        self.assertIn("run.repository_id", payload["cause"])
        self.assertIn("run.repository_id", payload["required_action"])
        self.assertNotIn("VerificationRunWire", json.dumps(payload))

    def test_structural_ingress_reports_independent_sibling_faults(self):
        adapter = _adapter(_context())
        result = adapter.dispatch(
            "record",
            {
                "repository_id": REPO,
                "request_id": "req-siblings",
                "kind": "verification",
                "run": {
                    "scope_paths": ["src/a.py"],
                    "observations": ["obs-1"],
                    "command": "pytest",
                    "scenario": None,
                    "outcome": "PASS",
                    "observed_at": "2026-11-19T00:00:00+00:00",
                    "observer": "test",
                    "extra": True,
                },
            },
        )
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Rejected")
        self.assertIn("run.scope_description", payload["cause"])
        self.assertIn("run.extra", payload["cause"])

    def test_store_invariant_failure_is_internal_not_unavailable(self):
        from span.shell.sqlite_store.lifecycle import LifecycleStoreInvariantError

        context = _context()
        adapter = _adapter(context)
        with mock.patch.object(
            context.lifecycle,
            "record",
            side_effect=LifecycleStoreInvariantError("internal invariant detail"),
        ):
            result = adapter.dispatch(
                "record",
                {
                    "repository_id": REPO,
                    "request_id": "req-invariant",
                    "kind": "understanding",
                    "question": "What happens?",
                    "conclusion": "A does X.",
                    "locator": "src/a.py",
                },
            )
        payload = json.loads(result.content)
        self.assertTrue(result.is_error)
        self.assertEqual(payload["kind"], "internal")
        self.assertNotIn("invariant detail", result.content)
        self.assertNotIn("unavailable", result.content)

    def test_malformed_ingress_is_a_transport_error(self):
        adapter = _adapter(_context())
        result = adapter.dispatch("record", json.loads("[]"))
        self.assertTrue(result.is_error)
        self.assertEqual(json.loads(result.content)["kind"], "ingress")
        self.assertIn("must be an object", result.content)

    def test_ingress_reason_names_no_internal_carrier(self):
        with self.assertRaises(ValueError) as raised:
            decode_request(
                "record",
                {
                    "repository_id": REPO,
                    "request_id": "r-1",
                    "kind": "understanding",
                    "action": "create",
                    "question": "What does it do?",
                    "scope_paths": ["src/a.py"],
                    "conclusion": "It does a thing.",
                    "locator": "src/a.py",
                },
            )
        message = str(raised.exception)
        self.assertNotIn("RecordRequestWire", message)
        self.assertIn("action", message)

    def test_ask_operational_failure_is_an_unavailable_result(self):
        context = _context()
        context.answer.ask.return_value = m.Unavailable(
            operation="ask", failure="store down", recovery="retry"
        )
        result = _adapter(context).dispatch(
            "ask", {"repository_id": REPO, "reference": "src/a.py"}
        )
        payload = json.loads(result.content)
        self.assertEqual(payload["$type"], "Unavailable")
        self.assertEqual(payload["failure"], "store down")
        self.assertFalse(result.is_error)

    def test_challenge_rejection_names_the_string_understanding_id(self):
        request = m.ReconsiderRequest(
            repository_id=REPO,
            challenge=m.ChallengeRaise(
                request_id="ch-1",
                understanding_id="u-1",
                target_version=1,
                target_conclusions=(
                    m.ChallengeConclusionRef(
                        understanding_id="u-1",
                        conclusion_id="c-1",
                        revision=1,
                    ),
                ),
                reason="the cited source does not support the statement",
            ),
        )
        self.assertEqual(
            adapter_module._request_identity(request),
            f"{REPO}/ch-1/u-1",
        )


if __name__ == "__main__":
    unittest.main()
