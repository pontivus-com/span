# Acceptance and evidence

> **Document role: current verification evidence.** This page records only what
> the active Beta-5 repository candidate has demonstrated. It does not define
> product requirements; those remain in the Functional Pyramid and its governing
> requirements pyramid.

> **What can we currently claim about the Beta-5 candidate, based on evidence?**

Superseded Beta-4 and earlier campaign evidence is retained in
[Historical acceptance evidence](acceptance-history.md).

## Current Beta-5 verification state

The governing functional acceptance authority is
[Functional Design §15](functional-design.md#15-version-1-beta-functional-acceptance).
The live requirement-to-test mapping is the
[functional-acceptance matrix](functional-acceptance.md), and the
[Invariant audit matrix](invariants.md) records architectural enforcement.
Neither matrix is a release receipt.

### Current public-boundary implementation candidate (2026-11-28)

Exact code head `053bc712e6bb5f113041dfedda04dbe114b56ddf` on the
canonical Beta-5 release branch failed
[CI run 46090133337](https://github.com/pontivus-com/span/actions/runs/46090133337).
Build/distribution job 140808905712 passed. Test job 140808905961 passed
diff hygiene, Ruff/Black and the zero-error typing ratchet, then reported
**1093 passed, 1 failed, 1 skipped, 252 subtests passed**. The failure was
`tests/unit/test_surface_conformance.py::SurfaceConformanceTest::test_result_union_declarations_agree`
(ask result union: five refreshed initial effect families absent and
retired EvidencePage still present). Plugin notice delivery and coverage
upload were skipped. This is failing diagnostic evidence, not acceptance.

The subsequent selective replacement-lineage/regression commit
`afd76fe4297dc7993c77963b305f7ce229dc2f77` and documentation/history
reconciliation require their own exact-head verification. No result from
the earlier run establishes these later changes. PUB-02–10 and S-FIELD-04
remain open under the single implementation plan.

**Reconciled candidate (2026-11-28).** The reconciled release head
`9b1560a7bf3b32ab94d9b27b3c1e1bdd929c58a9` ran
[CI run 46091917793](https://github.com/pontivus-com/span/actions/runs/46091917793)
(test job 140814617399, build job 140814617658). Build passed. The test job
failed at diff hygiene: one file required Black reformatting
(`src/span/shell/sqlite_store/lifecycle.py`), so Ruff/Black did not pass; the
zero-error typing ratchet held; pytest reported **1095 passed, 1 failed,
1 skipped, 252 subtests passed**. The failure was again
`SurfaceConformanceTest.test_result_union_declarations_agree` (ask union:
five refreshed initial effect families absent, retired `EvidencePage`
present). Plugin-notice delivery and coverage upload were skipped. This is
failing diagnostic evidence for the exact reconciled candidate, not
acceptance. The Black failure is corrected in the working tree; no later
exact-head CI run exists.

**Working-tree scope remediation (not an accepted candidate).** Governing
documents were amended before code to remove source-return provisions, then
the non-compliant functionality was deleted. `ask` binds exact source
references as support and returns no source bytes. Removed: `EvidencePage`,
the line-level source pager, source-content continuations, standalone evidence
start/extend/read paths, the context-inspection family, declaration inventories
on status and candidate results, the restart bundle, the `span1_` codec and
cursor-family routing. `member_declaration_refs` remains only on the immutable
FP receipt, which the installed governance journey needs to rebuild a revise
candidate. Local verification: full pytest green (1075 passed, 1 skipped,
253 subtests), Ruff, Black, `git diff --check` and zero-error typing. This is
local evidence only; it does not establish an exact-head acceptance gate. Still
OPEN: PUB-06 origin/owner transaction arbitration, PUB-07B preflight and
postcommit receipt recovery, PUB-08 nested challenge delivery and PUB-10's
exact-candidate gates.

**Boundary audit (2026-11-29).** Two independent read-only audits under the
declared Functional Pyramid checked the generated ask/record/reconsider
schemas, every reachable result field, every live source-read call site, the
binding service, all public guidance, the generated-artifact boundary and the
test/gate baseline. They confirmed no raw source text, source fragment or
source-content continuation is reachable from any public result; evidence
bytes are read only to compute line counts and digests for support currency.
The audits found stale public wording promising source bytes in the live `ask`
tool description, the continuation-invalid recovery message and the
before-you-read skill, plus stale design/guide prose. Those surfaces and the
deleted test coverage were corrected. The measured code budget was re-recorded
downward after deletion. Residual items that are not public MCP results: the
internal evidence-inventory paging carrier used by non-MCP operations, and the
ordinary Answer/Gap prefix fitter which still uses its own bounded drop loop
rather than the core prefix helper.

**Plan correction (2026-11-29).** Two further audits compared the governing
pyramid against the implementation plan and the functional/technical designs.
They found plan requirements that had become illegal after the scope
remediation: paging every variable collection, pinning source ranges for
delivery, a typed stale-effect restart token, a line-level delivery unit,
admission pages and source-content continuation, and a declaration-inventory
acceptance case. The governing layer itself still described the removed
restart in lifecycle §4.1 and technical design §13; that residue was removed
first, including the five effect families in `AskResult`, which had no
producer once the restart was gone. The plan was then narrowed: API-21 and
API-22 are discharged by removal, PUB-04 covers only contract-declared
pageable collections, PUB-09 is reduced to consumer/FA evidence
reconciliation, and §5 explicitly forbids source-content returns. The plan's
remaining open tasks are exactly PUB-06 origin/owner arbitration, PUB-07B
preflight and postcommit receipt recovery, PUB-08 nested challenge delivery,
PUB-09 evidence reconciliation and PUB-10 exact-head verification. No gate,
budget or acceptance case was weakened; the code-budget ratchet was again
re-recorded downward. Local verification after the correction: 1057 tests in
the unit and lifecycle-MCP integration scope, 251 subtests, Ruff, Black and
zero-error typing clean.

### Historical repository implementation candidate (Version 2)


Exact implementation head
`af0379f9b4f5234faa2814d642151ebc89733e3f` passed GitHub Actions CI run `45590632230`.

That run demonstrated:

- build, sdist/wheel inspection and distribution verification passed for
  `span-mcp==1.0.0b5`;
- `git diff --check`, Ruff and Black passed;
- the typing ratchet remained at **0 errors**;
- pytest reported **981 passed, 1 skipped, 155 subtests**;
- aggregate coverage was **84%** and the coverage artifact uploaded;
- standalone plugin-notice delivery passed **14/14**;
- the non-editable installed MCP lane passed, including fresh-process cold
  activation, the two-repository Version-2 Functional Pyramid journey, exact
  root and nested directory selection, additive document routes, retained
  normative route support and reconsider/re-establishment behavior;
- the public request/result schemas agreed with compact wire encoding for
  document-route carriers; and
- the schema-14 → 15 transition retained Functional Pyramid
  conclusion/pyramid route-dependency coordinates even when the historical
  support payload itself was intentionally undecodable, without fabricating a
  Version-2 placement graph.

This evidence closes the repository-internal implementation and verification
work in Beta-5 plan tasks 2–13. It does **not** establish adopter-specific
cutover correctness, managed-host preview delivery, authorization for a live
cutover, independent review, or release authorization.

Documentation-only reconciliation after this implementation run must still pass
the ordinary exact-head CI gates. Recording a prior run here does not exempt a
later candidate head from those gates.

## Release identity

| Surface | Identity |
| --- | --- |
| Package/PyPI | `1.0.0b5` |
| Git tag | `v1.0.0b5` |
| GitHub Release | `Span 1.0.0 Beta 5` |
| MCP Registry | `1.0.0-beta.5` |
| Repository lifecycle schema (active candidate target) | **16** |
| Installation Functional Pyramid schema (active candidate target) | **2** |

The historical Version-2 verification above used schema 15/1. The active
candidate uses Version-3 declarations and the schema-16/2 offline cutover.
The public MCP surface remains exactly ask, record and reconsider.
The active transition and public delivery acceptance remain open.

## Remaining gates

- PUB-02–10 and S-FIELD-04: complete the governing implementation plan and
  exact-head verification; no historical run substitutes for this gate;

- task 14: adopter-owned Version-2 declaration preparation and isolated cutover
  rehearsal outside the Span repository;
- task 15: unreleased preview installation and verification in isolated Codex
  and OpenCode host configuration;
- task 16: explicit operator authorization, verified backup, candidate
  revalidation and atomic live cutover; and
- task 17: independent design/code review, finding reconciliation and
  release-owner control.

## Authorization boundary

Implementation completion and green repository CI establish only the internal
candidate evidence above. Publication and live migration are separately owned
operations under [Contributing](contributing.md) and the
[Beta-5 implementation plan](implementation-plans/1.0.0-beta5.md).

**Beta 5 is not authorized for publication or live cutover by this evidence.**
