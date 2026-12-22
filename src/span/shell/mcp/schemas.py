"""MCP tool vocabulary: the three lifecycle moments and their schemas.

The surface is exactly ``ask``, ``record``, and ``reconsider``. Action fields
inside ``record`` are semantic content, not separate tools. Every tool decodes
one canonical request and returns one canonical result.
"""

from __future__ import annotations

import dataclasses as _dataclasses

from span.core import model as m
from span.core.schema import record_wire as rw
from span.core.schema import schema_for_request, schema_for_result

__all__ = [
    "TOOL_DESCRIPTIONS",
    "TOOL_EXAMPLES",
    "TOOL_NAMES",
    "TOOL_OUTPUT_SCHEMAS",
    "TOOL_OUTPUT_TYPES",
    "TOOL_REQUEST_TYPES",
    "TOOL_SCHEMAS",
]


@_dataclasses.dataclass(frozen=True)
class ToolSpec:
    """One tool's canonical request/result pair and operator description."""

    name: str
    description: str
    request: object
    result: object


TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "ask",
        "Call this before reading or grepping source to reuse maintained knowledge. "
        "Ordinary obtain is surface-first: supply repository_id plus surface or "
        "reference, with no question, request_id, or context. For related exact "
        "surfaces use SurfaceSetSelector with repository_id and a nonempty surfaces "
        "array. Check each indexed outcome and follow only the outer continuation. "
        "Ordinary obtain returns CURRENT + "
        "CURATED, undisputed shared Answer content grouped by recorded question, "
        "plus pending/stale status and applicable verification. Captured-only or "
        "directly disputed meaning is not ordinary Answer content. Gap/disputed "
        "names challenge and target snapshot coordinates for explicit settlement. "
        "Resolve named premise limitations before unqualified reliance. For reviewer "
        "discovery, use PendingCurationSelector with repository_id; it returns "
        "deterministic CURRENT, undisputed captures. Pass next_after unchanged as selector.after "
        "(a ConclusionRevisionRef object, not a string). For an exact question, use "
        "RecordedQuestionSelector; matching is exact and surface-scoped, never "
        "semantic or paraphrase matching. For a known understanding, use "
        "CurrentUnderstandingSelector. Exact selectors, including "
        "PendingCurationSelector, carry their own repository identity. A genuinely "
        "unassessed surface returns a "
        "small Gap with source_pointers. Read the selected source with your "
        "own tools; repeat the surface/reference form with non-empty evidence "
        "and a request_id to bind those exact references as support. Span does "
        "not return source content. "
        "Continuation and exact selectors carry their own namespace and therefore "
        "take no repository override. FunctionalPyramidSelector, "
        "FunctionalPyramidDirectorySelector, FunctionalPyramidCandidateSelector "
        "and FunctionalPyramidReceiptSelector use the same ask tool for "
        "installation-scoped governance lifecycle state. Use the directory selector "
        "for one exact existing repository-relative directory; '.' selects root. "
        "ASK TEMPLATE: "
        '{"repository_id":"<id>","surface":{"kind":"FILE","locator":"<path>"}}',
        m.AskRequest,
        m.AskResult,
    ),
    ToolSpec(
        "record",
        "Required when you establish supported semantic meaning from source or "
        "tests. Semantic create/change records CAPTURED meaning; it is not shared "
        "publication. A separate reviewer uses actions.curate on an exact stable "
        "CURRENT revision to qualify it for shared reuse. After edits, call "
        "reconsider before revising affected conclusions; "
        "use its returned identities/version for the update. Creates, updates, or "
        "verifies understanding, or declares a "
        "service/domain surface and its boundary. `kind` selects what is "
        "recorded: understanding, verification, surface, or functional_pyramid. "
        "An understanding create is flat: no action and no actions; action belongs "
        "to kind=surface or kind=functional_pyramid. Functional Pyramid recording "
        "is installation-scoped and uses activate/revise/deactivate/exclude without "
        "an investigation context. State the evidence you already hold; Span "
        "derives context, ids, and revisions. "
        "Explicit evidence admission returns an evidence-only context. Use that "
        "context with question and semantic scope; omit top-level repository_id. "
        "CREATE TEMPLATE (copy and fill): "
        '{"repository_id":"<id>","request_id":"<new id>",'
        '"kind":"understanding","question":"<exact question>",'
        '"scope_paths":["<path>"],"conclusion":"<statement>",'
        '"locator":"<path>"} '
        "Create dependency evidence is locator, observation_id, or non-empty support; "
        "scope is supplied or derived independently. A locator may accompany "
        "support only as carried semantic scope and then adds no dependency. Use "
        "observation_id when explicit evidence admission returned one; it is "
        "exclusive with locator/support. Use support when you already hold the "
        "complete dependency set. Omit surface; Span derives it from one "
        "scope_path. Only an existing question-origin context binds the semantic "
        "target; omit question and scope_paths only for that context. "
        "Semantic scope describes the conclusion's subject; support names what "
        "established it. Multiple support files do not create owners. A supplied "
        "context has fixed complete scope: new in-scope evidence may be admitted "
        "during record. Empty scope means repository-wide. Discovery boundaries "
        "must fit completely. When investigation expands, omit context and "
        "supply direct scope/evidence; Span derives a new operational context. "
        "Repository-wide discovery makes it repository-wide without widening "
        "semantic scope. Admitted references remain context-bound. "
        "When revising an existing conclusion, update its returned understanding/version; "
        "do not create it again. UPDATE TEMPLATE (copy and fill): "
        '{"repository_id":"<id>","request_id":"<new id>",'
        '"kind":"understanding","understanding_id":"<returned id>",'
        '"expected_version":1,"actions":{"correct":[{"conclusion_id":"<returned id>",'
        '"conclusion":"<updated statement>","locator":"<path>"}]}} '
        "actions is an object whose values are lists. Omit top-level action, "
        "question, scope_paths and conclusion on updates. Curate is a separate review "
        "action and cannot share an update with semantic add/confirm/correct/replace/"
        "withdraw mutation. Span derives new lineage identities, old "
        "revisions, unchanged content, and the mechanical basis. Each action "
        "names exactly one evidence mode: locator, observation_id, or support. "
        "add takes conclusion; confirm, correct, replace, and withdraw name the "
        "existing conclusion_id returned by Span; replace takes conclusion and "
        "reason; withdraw takes reason and optional evidence; confirm preserves "
        "the current content. Do not send conclusion_id on add or "
        "new_conclusion_id on replace. CURATION TEMPLATE (copy and fill): "
        '{"repository_id":"<id>","request_id":"<new id>",'
        '"kind":"understanding","understanding_id":"<returned id>",'
        '"expected_version":2,"actions":{"curate":[{"conclusion_id":"<returned id>",'
        '"reasoning":"<review reasoning>"}]},"provenance":"<reviewer>"} '
        "Curation requires CURRENT support and no unresolved direct challenge, "
        "changes no semantic content/support or Functional Pyramid authority, "
        "and does not certify semantic truth. Challenge settlement uses "
        "challenge_dispositions; for disposition-only settlement supply actions: {} "
        "with understanding_id and expected_version. A resolved disposition supplies challenge_id, "
        "expected_challenge_revision, reasoning, optional target_conclusion_ids, "
        "and optional context-bound evidence_refs. Omit targets or supply the complete "
        "original challenged lineage set; use an unresolved disposition for partial "
        "settlement. Span follows accepted successor relationships and derives resulting "
        "understanding/version/revision coordinates; never send them. "
        "FUNCTIONAL PYRAMID TEMPLATE (explicit exclusion): "
        '{"request_id":"<new id>","kind":"functional_pyramid",'
        '"action":"exclude","repository_id":"<id>"} '
        "Use FunctionalPyramidCandidateSelector through ask before activate/revise; "
        "accepted activate/revise/deactivate results may carry dependent effects "
        "that must be re-established before lifecycle completion. "
        "SURFACE TEMPLATE (only when the conclusion describes that declared boundary): "
        '{"repository_id":"<id>","request_id":"<new id>","kind":"surface",'
        '"action":"create","surface":{"kind":"SERVICE","locator":"<name>",'
        '"boundary":{"paths":["<path>"],"symbols":[]},"parent":null}} '
        'Then record against it with surface {"kind":"SERVICE",'
        '"locator":"<name>"}. '
        "VERIFICATION TEMPLATE (copy and fill): "
        '{"request_id":"<new id>","context":{"repository_id":"<id>",'
        '"context_id":{"value":"<context id>"}},"kind":"verification",'
        '"run":{"scope_description":"<what was tested>",'
        '"scope_paths":["<path>"],"observations":["<obs id from explicit admission>"],'
        '"command":"<command>","scenario":"<scenario>","outcome":"PASS",'
        '"observed_at":"<ISO 8601>","observer":"<agent>"}} '
        "A run requires at least one observation or evidence item; both may coexist. "
        "run.observations requires the context that admitted those IDs. "
        "run.evidence may admit new locators inside that context's fixed scope. "
        "For evidence beyond it, omit context and supply run.scope_paths and "
        "run.evidence. A run applies to surfaces within its declared scope "
        "and is not widened by a broader question, so record it against the "
        "surface it verifies. "
        "Do not choose a record variant; kind is a field.",
        rw.RecordRequestWire,
        m.RecordResult,
    ),
    ToolSpec(
        "reconsider",
        "Required after editing files or when disputing a conclusion. Investigate "
        "affected non-current conclusions and record supported dispositions before "
        "completing the work. "
        "Returns every surface that must be re-examined, why, what to "
        "re-establish, and the context for doing so. `surfaces` is the complete "
        "containment set: a surface with no `conclusions` is containment-only, "
        "not a finding. Act only on conclusions whose support state is "
        "`REASSESSMENT_REQUIRED` or `UNVERIFIABLE`; a `CURRENT` conclusion in "
        "the set needs no work. The order is deterministic and must not be "
        "re-sorted. Start from `examples` in the input schema.",
        m.ReconsiderRequest,
        m.ReconsiderResult,
    ),
)

TOOL_NAMES: tuple[str, ...] = tuple(spec.name for spec in TOOL_SPECS)
TOOL_DESCRIPTIONS: dict[str, str] = {spec.name: spec.description for spec in TOOL_SPECS}
TOOL_REQUEST_TYPES: dict[str, object] = {spec.name: spec.request for spec in TOOL_SPECS}
TOOL_OUTPUT_TYPES: dict[str, object] = {spec.name: spec.result for spec in TOOL_SPECS}
TOOL_SCHEMAS: dict[str, dict] = {
    spec.name: schema_for_request(spec.request, description=spec.description)
    for spec in TOOL_SPECS
}
TOOL_OUTPUT_SCHEMAS: dict[str, dict] = {
    spec.name: schema_for_result(spec.result) for spec in TOOL_SPECS
}

#: Exact minimal call shapes. A host that copies one of these succeeds; the
#: prose description alone is not enough on a real task.
TOOL_EXAMPLES: dict[str, list[dict]] = {
    "ask": [
        {
            "repository_id": "repo-1",
            "surface": {"kind": "FILE", "locator": "src/a.py"},
        },
        {
            "repository_id": "repo-1",
            "reference": "src/a.py",
        },
        {
            "selector": {
                "$type": "SurfaceSetSelector",
                "repository_id": "repo-1",
                "surfaces": [
                    {"kind": "FILE", "locator": "src/a.py"},
                    {"kind": "FILE", "locator": "src/b.py"},
                ],
            },
        },
        {
            "selector": {
                "$type": "RecordedQuestionSelector",
                "repository_id": "repo-1",
                "surface": {"kind": "FILE", "locator": "src/a.py"},
                "question": "What does A do?",
            }
        },
        {
            "selector": {
                "$type": "PendingCurationSelector",
                "repository_id": "repo-1",
            }
        },
        {
            "selector": {
                "$type": "FunctionalPyramidSelector",
                "repository_id": "repo-1",
            }
        },
        {
            "selector": {
                "$type": "FunctionalPyramidDirectorySelector",
                "repository_id": "repo-1",
                "directory": ".",
            }
        },
    ],
    "record": [
        {
            "repository_id": "repo-1",
            "request_id": "rec-1",
            "kind": "understanding",
            "question": "What does A do?",
            "scope_paths": ["src/a.py"],
            "conclusion": "The value is loaded from config/settings.yaml.",
            "locator": "src/a.py",
        },
        {
            "repository_id": "repo-1",
            "request_id": "rec-add",
            "kind": "understanding",
            "understanding_id": "u:rec-1",
            "expected_version": 1,
            "actions": {
                "add": [
                    {
                        "conclusion": "B performs Y.",
                        "locator": "src/b.py",
                    }
                ]
            },
        },
        {
            "request_id": "rec-confirm",
            "context": {
                "repository_id": "repo-1",
                "context_id": {"value": "ctx-from-reconsider"},
            },
            "kind": "understanding",
            "understanding_id": "u:rec-1",
            "expected_version": 2,
            "actions": {
                "confirm": [
                    {
                        "conclusion_id": "<id returned by Span>",
                        "locator": "src/a.py",
                    }
                ]
            },
        },
        {
            "request_id": "rec-correct",
            "context": {
                "repository_id": "repo-1",
                "context_id": {"value": "ctx-from-reconsider"},
            },
            "kind": "understanding",
            "understanding_id": "u:rec-1",
            "expected_version": 2,
            "actions": {
                "correct": [
                    {
                        "conclusion_id": "<id returned by Span>",
                        "conclusion": "A now performs Z.",
                        "locator": "src/a.py",
                    }
                ]
            },
        },
        {
            "repository_id": "repo-1",
            "request_id": "rec-replace",
            "kind": "understanding",
            "understanding_id": "u:rec-1",
            "expected_version": 2,
            "actions": {
                "replace": [
                    {
                        "conclusion_id": "<id returned by Span>",
                        "conclusion": "The replacement behaviour is Z.",
                        "reason": "The prior implementation was superseded.",
                        "locator": "src/a.py",
                    }
                ]
            },
        },
        {
            "repository_id": "repo-1",
            "request_id": "rec-withdraw",
            "kind": "understanding",
            "understanding_id": "u:rec-1",
            "expected_version": 2,
            "actions": {
                "withdraw": [
                    {
                        "conclusion_id": "<id returned by Span>",
                        "reason": "The implementation no longer has this behaviour.",
                    }
                ]
            },
        },
        {
            "repository_id": "repo-1",
            "request_id": "curate-1",
            "kind": "understanding",
            "understanding_id": "u:rec-1",
            "expected_version": 2,
            "actions": {
                "curate": [
                    {
                        "conclusion_id": "<id returned by Span>",
                        "reasoning": "Reviewed for shared reuse.",
                    }
                ]
            },
            "provenance": "reviewer-session",
        },
        {
            "repository_id": "repo-1",
            "request_id": "settle-1",
            "kind": "understanding",
            "understanding_id": "u:rec-1",
            "expected_version": 3,
            "actions": {},
            "challenge_dispositions": [
                {
                    "$type": "resolved",
                    "challenge_id": "ch-1",
                    "expected_challenge_revision": 1,
                    "reasoning": "The reviewed evidence supports the unchanged meaning.",
                }
            ],
        },
        {
            "repository_id": "repo-1",
            "request_id": "surf-1",
            "kind": "surface",
            "action": "create",
            "surface": {
                "kind": "SERVICE",
                "locator": "billing",
                "boundary": {"paths": ["src"], "symbols": []},
                "parent": None,
            },
        },
        {
            "request_id": "fp-exclude-1",
            "kind": "functional_pyramid",
            "action": "exclude",
            "repository_id": "repo-1",
        },
        {
            "request_id": "ver-1",
            "context": {
                "repository_id": "repo-1",
                "context_id": {"value": "ctx-1"},
            },
            "kind": "verification",
            "run": {
                "scope_description": "src/a.py behaviour",
                "scope_paths": ["src/a.py"],
                "observations": ["obs:..."],
                "command": "pytest tests/test_a.py",
                "scenario": "configured override",
                "outcome": "PASS",
                "observed_at": "2026-11-03T00:00:00Z",
                "observer": "agent",
            },
        },
        {
            "repository_id": "repo-1",
            "request_id": "rec-3",
            "kind": "understanding",
            "surface": {"kind": "SERVICE", "locator": "billing"},
            "question": "How is the value determined?",
            "scope_paths": ["src/a.py"],
            "conclusion": "The value is loaded from config/settings.yaml.",
            "locator": "src/a.py",
        },
    ],
    "reconsider": [
        {
            "repository_id": "repo-1",
            "changed_paths": ["src/a.py"],
        }
    ],
}

for _name, _examples in TOOL_EXAMPLES.items():
    TOOL_SCHEMAS[_name]["examples"] = _examples
