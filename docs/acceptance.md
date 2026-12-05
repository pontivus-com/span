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
The [functional-acceptance matrix](functional-acceptance.md) maps live test
owners; [the implementation plan](implementation-plans/functional-pyramid-governance-implementation-plan.md)
owns the task scope and gates. Neither substitutes for actual verification.

**Repository engineering verification — 2026-12-05/06.**
[Actions 47311186435](https://github.com/pontivus-com/span/actions/runs/47311186435)
at `8d147a7` passed all 1,114 tests and 1,160 subtests and both jobs.
Ordinary setup now reuses verified pre-setup store ownership and recovery
through the existing receipt and initialization owners. Its interruption
regression exercises an owned empty SQLite store followed by host interruption
and exact same-intent resume. [Actions 47317078523](https://github.com/pontivus-com/span/actions/runs/47317078523)
at `a84f6d2` passed 1,113 tests and 1,160 subtests; the test-line budget and
Black checks failed. ACTIVE diagnostic projection and compact doctor output
at `c1b8b99` passed 1,114 tests and 1,160 subtests, including unchanged
architecture budgets, build and typing, in [Actions 47318017044](https://github.com/pontivus-com/span/actions/runs/47318017044);
Black alone failed. Revision `b226818` corrected the formatting, tightened
pending-store provenance and named the offending challenge evidence. Full
[CI 47318865450](https://github.com/pontivus-com/span/actions/runs/47318865450)
passed 1,114 tests, 1,160 subtests, 85% coverage and both jobs; focused
[47318865544](https://github.com/pontivus-com/span/actions/runs/47318865544)
and [47318865221](https://github.com/pontivus-com/span/actions/runs/47318865221)
also passed. Full [CI 47322810553](https://github.com/pontivus-com/span/actions/runs/47322810553)
and [focused acceptance 47322810532](https://github.com/pontivus-com/span/actions/runs/47322810532)
passed at `7fc2ba2`. The ordinary-input custody change at `cf3e14f`
passed 1,113 tests and 1,161 subtests but failed the unchanged test-line
budget in [CI 47325732112](https://github.com/pontivus-com/span/actions/runs/47325732112).
Revision `a6d8da9` consolidated test setup, exercised partial SQLite creation
and post-publication interruption/retry, and retained only build identity and
acceptance in the finalized verification snapshot. Full
[CI 47326643460](https://github.com/pontivus-com/span/actions/runs/47326643460)
passed 1,114 tests and 1,161 subtests, including the unchanged budgets.
At `8683044`, full [CI 47327230586](https://github.com/pontivus-com/span/actions/runs/47327230586)
and [field-scale measurement 47327225457](https://github.com/pontivus-com/span/actions/runs/47327225457)
passed. Equivalent installed journeys at `b226818` and `8683044` retained
1,105 authority bindings each. Private receipt size changed from 2,045,950 to
2,041,407 bytes (52,318 to 52,159 lines); verify-only remained 912 bytes/16
lines, MCP status payload 314 bytes, and full JSON-RPC response 753 bytes.
Both journeys exercised late invalid-input rejection. This comparison does not
measure native-host model-visible cost or establish that the remaining private
binding/ownership custody is redundant. Native parity and amended acceptance
remain open. Revision `0eee196` further names exact public rejection
coordinates for context, surface, observation, conclusion and challenge
validation. The stdio evidence-context regression exercises a refused
out-of-scope locator and corrected retry. Full
[CI 47327970784](https://github.com/pontivus-com/span/actions/runs/47327970784)
passed 1,114 tests, 1,161 subtests and 85% coverage; focused
[retrieval 47327970842](https://github.com/pontivus-com/span/actions/runs/47327970842)
passed 95 tests/13 subtests, and
[acceptance 47327970800](https://github.com/pontivus-com/span/actions/runs/47327970800)
passed 228 tests/64 subtests. Documentation-only revision `1e7a1f7` passed
Actions 47328831878 and 47328831840. At `546d9eb`, Actions 47331719325 passed
1,113 functional tests/1,161 subtests but failed formatting and the unchanged
39,399 test-line budget (39,412 lines); focused administration 47331719259
passed. Revision `00deaf8` corrected both failures without raising the budget,
validated retained input custody against exact repository/root coordinates,
rejected missing, excluded and wrong-path required repository guidance, and
reconciled active lifecycle guidance. Actions 47332538702 passed 1,114 tests,
1,161 subtests, 86% coverage, typing and architecture checks. Field-scale
Actions 47332538551 reproduced the previous 1,105-binding receipt, verify-only
and MCP measurements. At `7793508`, Actions 47333728530 and 47333728434
failed the expanded premise-dispute regression because its expected Answer
omitted the existing unrelated curated fixture conclusion (`u-a`); the
unrelated conclusion is a required negative control, not a product defect.
Full CI reported 1,113 passed, one failed, and 1,161 subtests; the committed
acceptance, qualified coverage, package build and field-scale lanes passed.
Actions 47333728444 measured 2,040,741 receipt bytes/52,137 lines at the
same 1,105 bindings; verify-only and MCP sizes were unchanged. The corrected
expectation requires all three conclusions and no dispute limitation on the
unrelated conclusion. [CI 47453289309](https://github.com/pontivus-com/span/actions/runs/47453289309)
at `71882b4` passed 1,114 tests and 1,161 subtests, 86% coverage, zero typing
errors, lint, formatting, architecture/test budgets, plugin notices and package
build. The installed cross-repository premise probe exercises capture, curation,
challenge, CURRENT support with a dispute limitation and disposition-only
settlement restoring unqualified reuse. The preceding failed probe omitted the
required empty actions object; the corrected probe uses the existing grammar.
Revision `9f667cd` reconciled disposition-only schema/guidance and passed
[CI 47454690664](https://github.com/pontivus-com/span/actions/runs/47454690664)
(1,114 tests/1,161 subtests, 86% coverage). Subsequent uninstall preflight,
ownership recheck, scoped doctor verification and installed schema-drift
controls passed integrated [CI 47456885177](https://github.com/pontivus-com/span/actions/runs/47456885177)
at `eff84a8` (1,114/1,177, 86%, zero typing errors, unchanged budgets,
plugin notices and build). The `55c8f06` increment exercises actual coordinated
receipt reaping, independent unresolved challenge pins, withdrawn replacement
successors, settlement replay and eventual receipt release; it fingerprints
both advertised schema directions and independently compares the installed
tools/list digest with the verified receipt. CI 47458434322 passed all
1,114 tests/1,177 subtests and typing but failed Black formatting on two
test calls. Revision `2d29f84` corrects that formatting and keeps the full
retained host command scope when doctor observes explicitly selected
repository readiness. Full [CI 47459073033](https://github.com/pontivus-com/span/actions/runs/47459073033) at `2d29f84` passed 1,114 tests/1,177 subtests, 86% coverage, zero typing errors, lint, format, architecture/test budgets, plugin notices and distribution build.
Exact-candidate [focused acceptance 47459073043](https://github.com/pontivus-com/span/actions/runs/47459073043)
passed schema/guidance/challenge (152/108) and committed producers/consumers
(278/64, including the actual reaping controls and unchanged code budgets).
[Qualified coverage 47459072974](https://github.com/pontivus-com/span/actions/runs/47459072974)
passed 102/102. [Administration 47459073001](https://github.com/pontivus-com/span/actions/runs/47459073001)
passed ownership/recovery/transition (239/69), installed governed setup,
interrupted restore and cross-repository governance (3/6), and equivalent
field-scale measurement (baseline `b226818`, candidate `2d29f84`): 1,105
bindings, receipt 2,045,950 to 2,040,741 bytes and 52,318 to 52,137 lines;
verify-only unchanged at 912 bytes/16 lines, canonical MCP payload 314 bytes
and transport 753 bytes. Subsequent completed-removal ownership release,
interrupted uninstall, atomic OpenCode registration publication and exact
missing-repository recovery controls passed at `297ab10` in
[CI 47466418480](https://github.com/pontivus-com/span/actions/runs/47466418480):
1,114 tests/1,177 subtests, 86% coverage, zero typing errors, unchanged
budgets, plugin notices and distribution build.
[Administration 47466418458](https://github.com/pontivus-com/span/actions/runs/47466418458)
passed 239/69 administrative and 4/6 installed controls, reproducing the
1,105-binding measurements above. At `27ee827`,
[committed acceptance 47466262083](https://github.com/pontivus-com/span/actions/runs/47466262083)
passed 152/108 public schema/guidance and 291/64 committed controls;
[dependency effects 47466262149](https://github.com/pontivus-com/span/actions/runs/47466262149)
passed 86/40. The intervening failures were formatting and test-selection
errors; they were corrected without changing the gates. Installed probes check decoded text against structured results.
The sibling and nested installed governance journeys now exercise explicit
owned extents, exact document/declaring-member identities, parent/member
alias parity, normative support and revision effects. At `c4ed59f`,
[CI 47467695485](https://github.com/pontivus-com/span/actions/runs/47467695485)
passed 1,114 tests/1,179 subtests, 86% coverage, zero typing errors, unchanged
budgets, plugin notices and distribution build.
[Administration 47467695479](https://github.com/pontivus-com/span/actions/runs/47467695479)
passed 239/69 administrative and 4/8 installed controls and reproduced the
1,105-binding measurements. The preceding qualified coverage lane
[47467556524](https://github.com/pontivus-com/span/actions/runs/47467556524)
passed at `e4affe7`; its successor corrected only probe formatting.
At `dd9636d`, [CI 47469588345](https://github.com/pontivus-com/span/actions/runs/47469588345)
passed 1,114 tests/1,179 subtests, 86% coverage, typing, unchanged budgets,
plugin notices and build. [Administration 47469588393](https://github.com/pontivus-com/span/actions/runs/47469588393)
passed 239/69 administrative and 4/8 installed controls. Ordinary seed
and binding provenance now retains reviewed input coordinates and fingerprints,
including explicit empty inputs, pending replacement, omitted-input reuse and
seed-only removal custody. Governed generated inputs are not re-censused as
ordinary preflight facts. The 1,105-binding fixture receipt measured 2,038,865
bytes/52,090 lines against `b226818` (2,045,950 bytes/52,318 lines);
verify-only stayed 912 bytes/16 lines and MCP payload/transport stayed 314/753
bytes. The preceding administrative formatting failure was corrected without
altering a gate. At `2f61332`, [focused acceptance 47470359834](https://github.com/pontivus-com/span/actions/runs/47470359834)
passed 152/112 schema/guidance and 291/64 committed controls; [CI 47470359855](https://github.com/pontivus-com/span/actions/runs/47470359855)
passed 1,114 tests/1,183 subtests, 86% coverage, typing, budgets, plugin
notices and build. Unexpected decoder and route ValueError/RuntimeError now
use the existing internal failure envelope without exposing private details;
actual malformed non-object input retains the ingress classification.
The earlier focused failure was an obsolete untyped decoder mock, replaced
by actual malformed ingress; both failure categories are tested.
At `db80642`, [CI 47471998904](https://github.com/pontivus-com/span/actions/runs/47471998904)
passed 1,114 tests/1,183 subtests and 86% coverage;
[administration 47471998879](https://github.com/pontivus-com/span/actions/runs/47471998879)
passed 239/69 administrative and 4/8 installed controls. Governed pending
reviewed input custody now rejects changed bytes with actionable same-intent
recovery. At `be3dd21`, [retrieval 47473047595](https://github.com/pontivus-com/span/actions/runs/47473047595)
passed 95/26 and [committed acceptance 47473047521](https://github.com/pontivus-com/span/actions/runs/47473047521)
passed 152/112 schema/guidance and 291/67 committed controls, including
multi-target settlement rollback and rejection of retired cursor grammars.
[CI 47473047509](https://github.com/pontivus-com/span/actions/runs/47473047509)
passed 1,098 tests/1,199 subtests but failed one invariant-matrix test: I-39
still named the retired PageTokenTest. Its evidence reference was corrected to
the live bound-cursor rejection and maximal-prefix tests, without changing the gate.
At `c927bbe`, [CI 47473810415](https://github.com/pontivus-com/span/actions/runs/47473810415)
passed 1,099 tests/1,199 subtests, 86% coverage, and the unchanged engineering
gates; [administration 47473810434](https://github.com/pontivus-com/span/actions/runs/47473810434)
passed 239/69 administrative and 4/8 installed controls, including native
registration/skill no-op byte preservation. The field-scale fixture retained
1,105 exact bindings; receipt 2,038,865 bytes/52,090 lines, verify-only 912
bytes/16 lines, MCP payload/transport 314/753 bytes. Complete original-target
settlement, prior replacement/withdrawal, missing retained history, independent
challenge custody and exact replay passed.
At `10e3b96`, [CI 47474753438](https://github.com/pontivus-com/span/actions/runs/47474753438)
passed 1,099 tests/1,199 subtests with 86% coverage, typing, budgets, formatting,
plugin notices and build. [Retrieval 47474753444](https://github.com/pontivus-com/span/actions/runs/47474753444)
passed 95/26; [committed acceptance 47474753459](https://github.com/pontivus-com/span/actions/runs/47474753459)
passed 152/112 schema/guidance and 291/67 committed controls. All ordinary
selectors now exercise mixed eligible, captured, stale and disputed siblings,
paired challenge coordinates, exact bounded reassembly and unchanged-meaning
versus changed-meaning replacement successors.
[Committed acceptance 47475341655](https://github.com/pontivus-com/span/actions/runs/47475341655)
at `e5e80a7` exposed untyped invalid record-action target rejection.
`5a91fa8` corrected membership, withdrawn-target and ambiguous add-scope
validation at the record-wire producer, preserving the existing rejection
family. The subsequent test failed on an incorrect effect-carrier accessor and
14 excess test lines; `7aa2cbc` corrected the accessor and consolidated
identical creation fixtures without changing assertions or the budget.
[Committed acceptance 47475824764](https://github.com/pontivus-com/span/actions/runs/47475824764)
at `7aa2cbc` passed 152/112 schema/guidance and 291/67 committed controls,
including actionable multi-confirm rejection, unchanged precommit membership,
postcommit failure handoff, exact receipt replay and the original code budget.
At `cc13896` all six workflows passed against the same revision:
[CI 47487587175](https://github.com/pontivus-com/span/actions/runs/47487587175)
(1,100 tests/1,199 subtests, 86% coverage, 15 plugin controls and distribution);
[coverage 47487587174](https://github.com/pontivus-com/span/actions/runs/47487587174),
[effects 47487587148](https://github.com/pontivus-com/span/actions/runs/47487587148),
[committed acceptance 47487587195](https://github.com/pontivus-com/span/actions/runs/47487587195),
[administration 47487587156](https://github.com/pontivus-com/span/actions/runs/47487587156)
and [retrieval 47487587181](https://github.com/pontivus-com/span/actions/runs/47487587181).
The installed field-scale measurement job at `62a05a0` passed all 1,105
placements through the public MCP cursor contract including restart recovery,
wrong-selection and malformed-token refusal; the receipt, verify-only and MCP
measurements remained unchanged from `cc13896`. The initial expanded
real-source run at `1e28891` correctly rejected a verification probe missing
the required scenario. The test input was corrected at its caller in
`dd6f505a`; [administration 47496574893](https://github.com/pontivus-com/span/actions/runs/47496574893)
then passed the field-scale measurement and 239 administrative tests/69
subtests but exposed a missing discriminator in a returned receipt selector
when reused unchanged by the installed client. The fix at `2467ef26`
preserves reusable selector discriminators in the canonical wire and schema
owners. [CI 47497171763](https://github.com/pontivus-com/span/actions/runs/47497171763)
passed 1,100 tests/1,199 subtests, including both installed governed journeys,
typing, lint, formatting, unchanged budgets, plugin notices and distribution.
At `813c8426` all six workflows passed, including unchanged returned participation
receipt selector ingress. At `2f60067c506a5ba9b838dd7d03e304d10826498c`, all six
workflows completed successfully on their first attempt:
[CI 47518075733](https://github.com/pontivus-com/span/actions/runs/47518075733)
(1,100 tests/1,199 subtests, 86% coverage, zero typing errors, unchanged
budgets, lint/format/diff hygiene, 15 plugin tests and distribution);
[coverage 47518075695](https://github.com/pontivus-com/span/actions/runs/47518075695)
(102 tests/102 subtests);
[effects 47518075713](https://github.com/pontivus-com/span/actions/runs/47518075713)
(86/40);
[committed acceptance 47518075714](https://github.com/pontivus-com/span/actions/runs/47518075714)
(152/112 schema/guidance/challenge and 291/67 committed controls);
[retrieval 47518075693](https://github.com/pontivus-com/span/actions/runs/47518075693)
(96/26); and
[administration 47518075740](https://github.com/pontivus-com/span/actions/runs/47518075740)
(239/69 recovery/transition, 4/8 installed journeys and field-scale measurement).
Focused counts overlap the general suite and are not additional unique tests.
The expanded controls exercise unchanged returned correction and failure-handoff
selectors, immutable correction receipt replay after subsequent curation, exact
historical page replay, and canonical input bytes after fresh and repeated
installation. The equivalent field-scale fixture retained 1,105 bindings and
complete public placement recovery across restart: baseline `b226818` versus
`2f60067c` private receipt 2,045,950 → 2,038,865 bytes (52,318 → 52,090 lines),
verify-only 912 bytes/16 lines unchanged, MCP payload 314 and transport 753 bytes
unchanged. This measures the fixture, not the actual field receipt or native
model-visible cost. All six workflows also passed at the documentation-reconciled
candidate `a8abc27a8ade325c3d69d515e3d8833f4e174cda`:
[CI 47520493268](https://github.com/pontivus-com/span/actions/runs/47520493268),
[coverage 47520493324](https://github.com/pontivus-com/span/actions/runs/47520493324),
[effects 47520493271](https://github.com/pontivus-com/span/actions/runs/47520493271),
[committed 47520493284](https://github.com/pontivus-com/span/actions/runs/47520493284),
[retrieval 47520493390](https://github.com/pontivus-com/span/actions/runs/47520493390)
and [administration 47520493234](https://github.com/pontivus-com/span/actions/runs/47520493234).

The December 6 isolated MCP evaluation reports passes for exercised
capture/curation, replay/CAS, challenge settlement, source invalidation,
historical retrieval, restart continuation and generic field-scale reassembly.
The subsequent local causal assessment closed B5-13: the original fixture's
first activation preceded the normative capture, which already carried route
support when the original receipt was replayed. Equivalent genuine uncured and
curated pre-activation controls both included the required direct effect. This
agrees with the existing installed regression in administration job
[145675547883](https://github.com/pontivus-com/span/actions/runs/47520493234/job/145675547883).
The local team inspected the original backups/receipts; raw artifacts remain
external and were not independently inspected in the connected GitHub review.
No production correction or contract amendment is justified. A historical
non-current verification fact is not itself a lifecycle failure; establish
new verification only where required. CI also passed at `fc1c38d` in
[47578953982](https://github.com/pontivus-com/span/actions/runs/47578953982).
The release-preparation candidate `db19d5243a5a05e6381ee163cdf13db3fccecf76`
passed [CI 47583345490](https://github.com/pontivus-com/span/actions/runs/47583345490),
[coverage 47583345534](https://github.com/pontivus-com/span/actions/runs/47583345534),
[effects 47583345538](https://github.com/pontivus-com/span/actions/runs/47583345538),
[committed 47583345512](https://github.com/pontivus-com/span/actions/runs/47583345512),
[retrieval 47583345558](https://github.com/pontivus-com/span/actions/runs/47583345558)
and [administration 47583345514](https://github.com/pontivus-com/span/actions/runs/47583345514).
CI reports 1,100 tests and 1,199 subtests passed, 86% coverage, zero typing
errors and 15 passing plugin tests. The distribution job built and installed
`span_mcp-1.0.0b5` as sdist and wheel; its archive checks and version check
passed. Build logs include canonical skills, lifecycle guidance, OpenCode
plugin, generated build identity, LICENSE and NOTICE. These are build/log
observations, not a separate binary artifact inspection or publication attestation.
The exact candidate had 307 tracked paths; a scoped scan of 77 documentation
and fixture texts found no working artifacts or known private adopter markers.
This does not establish complete content provenance or actual operational custody.
Actual adopter custody, native-host and independent conformance evidence remain
separate release gates; reconcile existing real-use evidence before repeating
work.

**Prior integrated engineering verification — 2026-12-03.**
[Actions 47108687042](https://github.com/pontivus-com/span/actions/runs/47108687042)
at `40406229c33f6bcc72b259a63a5428b2f22b488b` on
`release/1.0.0-beta5` passed both jobs: 1,109 tests, 1,094 subtests, zero
failures, 85% measured coverage, diff hygiene, Ruff, Black, the zero-error
typing ratchet, unchanged architecture/test budgets, installed MCP journeys,
distribution build/inspection, and 15 plugin notice tests. The prior integrated
run at `6902176` (Actions 47107196108) passed 1,108 tests and 1,092
subtests; the subsequent increment adds an independent nested-owner expected
set and cross-member governing-witness union control. Focused Actions
[47108687236](https://github.com/pontivus-com/span/actions/runs/47108687236)
passed 103 tests and 66 subtests, including the unchanged architecture budgets.
The former nearest-group and scalar-scope evidence is historical, not amended
design acceptance. Documentation reconciliation at
`fbd6d8100572ca200ccabb1f27fb735fa4dd636b` passed normal
[Actions 47109753320](https://github.com/pontivus-com/span/actions/runs/47109753320):
1,109 tests, 1,094 subtests, 85% coverage and both jobs successful.
A subsequent FD-65/68/71 source review identified a duplicate-placement
selection defect: first-entry indexing discarded conflicting coverage
claims, allowing a route to resolve when only a discarded claim covered
the selection. The correction removes ambiguous identities from the
canonical placement index and qualifies the finding against every decoded
claim, leaving genuinely unrelated extents unaffected. FA-17 checks both
declaration orders, each conflicting extent and unrelated/excluded controls.
That candidate passed
[Actions 47235182345](https://github.com/pontivus-com/span/actions/runs/47235182345)
at `6f6b8da980769dd77e60a634d631029e6bd35d9c`: 1,110 tests, 1,102
subtests, 85% coverage, both jobs successful. Focused Actions 47234854017
passed 104 tests and 74 subtests at `7aefc7ad`; the subsequent Black-only
correction passed integrated CI. Further FD-66/68 review found that repeated
area source identities were reported without scope, incorrectly degrading
unaffected routes. Qualify each duplicate identity finding at its actual
source scope; the FA-17 route-relevance control exercises both affected
areas and unrelated root/area selections. The subsequent FD-65/68/70
correction retains DUPLICATE_DOCUMENT_PLACEMENT rather than UNKNOWN_DOCUMENT
for a required ambiguous governing placement, even when the selected child
lies outside every disputed parent claim. The FA-17 fixture distinguishes
truly absent parents. FD-1/2/59 admission now projects
physical coordinates from the typed surface and boundary: FILE and declared
paths remain literal; only SYMBOL and declared symbols yield containing files.
A missing physical extent refuses admission rather than issuing an unrestricted
context. Concrete source pointers share the projection without requiring a
source extent. Typed file, source and boundary addressing preserve literal
paths. The immutable replay control checks exact scope, omitted unrelated
sources, unchanged outcomes and membership after drift for FILE, SYMBOL,
symbol-only and mixed declared boundaries, including a literal colon path.
The registered-root control covers a literal colon in a nested root.
The nested totality and addressing controls additionally exercise inherited
and missing foundation across an intermediate registered nonmember,
unaffected parent-owned extent, and exact UNCONFIGURED/EXCLUDED/distinct
ACTIVE directory outcomes; retired declaration versions 1–3 remain refused
or DEGRADED at their respective owners. FD-55 bounded delivery also
accounts for a smaller omission envelope at a collection transition: the
shared fitter searches exact monotone segments after bounding the candidate
range with a byte lower bound. A completed-change regression selects the
larger fitting prefix across a long parent coordinate rather than refusing
the result. The 2026-12-04 field evaluation installed and verified
`b0cfb08` in isolation but exercised MCP against a different dirty runtime.
Its functional passes are historical evidence, not exact-candidate acceptance.
Current source confirms host exclusion was ignored by Codex hook wiring and
skill deployment; apply the resolved host enablement to both. Evidence-only
creation now rejects missing question/scope with their public corrective
coordinates, and bundled guidance distinguishes evidence admission from
question-bound targeting. Both administrative declaration reports share a
complete source check and retain each distinct public diagnostic once.
Pending-curation pagination retains its canonical revision-reference keyset
object; server schema/ingress controls and guidance are reconciled, while
native-host schema parity remains unverified. F3 challenge-aware reuse now
retains support currency and curation independently, excludes directly disputed
meaning from shared Answers, names unresolved challenges in status and Gap,
requires settlement before curation, and exposes unsettled premise limitations. The stale
runtime and skills require adopter-side coordinated installation. These
corrections and controls are implemented; exact accumulated-candidate
execution and complete task-specific acceptance remain open.

The accumulated candidate demonstrates:

- PY-01–04: Version-2 classification and Version-4 declarations, cumulative
  qualified coverage, exact nested ownership and governing-witness union,
  inherited root coverage, disjoint document reuse, grouped projection and
  equivalent-partition route identity. The earlier algebra control passed
  Actions 47088113959 at `a987293c`; the route-impact control passed
  Actions 47091426096 at `854f9c0c`. The integrated implementation and
  consumer reconciliation are now exercised in the current suite.
- PUB-03/07A: complete normalized extent discovery, retained effect positions,
  disposition-aware retention and pending-handoff protection. Isolated
  populated prior-format retirement, accepted/completed position preservation,
  incompatible-format refusal and coordinated publication/interruption/rollback
  execute against the amended 16/2 format; no actual live adopter transition
  is established by these fixtures.
- PUB-04/05/06: exact bound owner, immutable admission, ordered result
  selection, history suffix/replay, concrete source pointers, grouped route
  delivery and blocked continuation recovery. Focused retrieval
  [47107087475](https://github.com/pontivus-com/span/actions/runs/47107087475)
  passed 94 tests and 4 subtests at `2acd897`; the prior exact-selection and
  source-pointer controls passed Actions 47076214257 at `bb880035`.
- PUB-07B/08/09: known-commit handoff, exact accepted challenge history,
  conditional capture/recovery, strict operation-result grammar and recursive
  carrier/field projection. Focused committed acceptance
  [47107087533](https://github.com/pontivus-com/span/actions/runs/47107087533)
  passed 230 tests, 56 subtests and unchanged architecture budgets at
  `2acd897`; the integrated suite verifies the accumulated corrections.
- S-DOC-01 source reachability: the December 3 audit at `b015ea5f`
  inspected all 112 production and 73 other Python files for the exact
  removed evidence carriers. No `_read_units_within_bytes`,
  `read_evidence` or `EvidenceInventoryPage` caller/definition remains.
  The obsolete `EvidenceLineRange` and `content_range` are removed; the
  transient `EvidenceUnit` remains necessary for support, admission and
  declaration validation, not public source delivery. Residual codec
  controls ran in Actions 47076214257 and the current integrated suite.
  Source reachability is not actual corpus/custody evidence.

The current engineering run does not by itself discharge the complete
task-specific acceptance matrices, actual installed/adopter corpus and
artifact custody, native host/model-visible measurements, independent
owner-side conformance or release authorization. See Remaining gates.
The previous current-state record is retained at `be012d0` in Git history.

### Working-tree HEAD repair (2026-11-30)

HEAD `77250dd` made `registered_roots` a required keyword on
`validate_authority_files` and forwarded it from
`provision_repository_runtime`; three unit-test call sites still used the
pre-change contract, so the suite failed 33 tests. The uncommitted
working-tree repair updates only those test call sites and a Black reformat of
`test_administrative_readiness.py`. Verification on the working tree:
`.venv/bin/pytest -q tests/unit tests/integration -p no:cacheprovider`
(1079 passed, 250 subtests), `ruff check .`, `black --check .`,
`scripts/typecheck.py` (0 errors) and `test_code_budget.py` all pass. No commit
or exact-head CI exists yet; this is working-tree evidence, not candidate
acceptance.

### PUB-07A historical participation decode (2026-11-30)

A disposable copy (repository schema 15, installation
schema 1, no `beta5-pub-contract-v1` marker) failed `span-install
--transition-phase apply` with `historical participation copy cannot be
decoded`. The historical `FunctionalPyramidRecorded` copies still carry
`members`, which the current model no longer accepts, and one copy still
carries `SupportEvaluation` support. The retained installation receipt also
holds only exact effect refs (`HistoricalAcceptanceDetailUnavailable`), which
the verifier rejected as "not fully retained".

`store_transition_schema15._participation_copy` now reads the historical facts
needed for selector verification directly (selector, committed time, action,
pyramid/version, participation effects, per-conclusion refs and reasons) and
ignores removed fields rather than reconstructing them.
`_verify_participation_copy` accepts exact retained refs. Regression:
`test_historical_copy_ignores_removed_members_and_support_evaluation`.

After the fix, `apply` and `verify` on the disposable copy both exit 0 and
report `VERIFIED`: the repository stores become schema 16, the installation
store schema 2, all three carry `beta5-pub-contract-v1`, and `install.json`
drops `participation_results` while retaining two selector-only
`participation_receipts`. Full working-tree suite: 1084 passed, 1050 subtests;
Ruff and Black on the two changed files, and the typing ratchet, clean. That
was disposable-copy evidence.

### Accumulated public-lifecycle implementation (2026-11-29)

Candidate `a7015713ac1d6f61057ad0ea8ff84ad5680600a4` ran
[CI 46251066823](https://github.com/pontivus-com/span/actions/runs/46251066823).
Distribution build, diff hygiene, zero-error typing and the full Python suite
passed: 1,065 tests, 246 subtests, including the new nested verification receipt
and completed-change restart regressions. Black reported formatting defects in
three files; the workflow was not green and plugin notices/coverage upload were
not executed. The following formatting correction preserves tested semantics.

This candidate implements durable ordinary, accepted and completed-effect
selections, typed nested parent positions, exact receipt audit, atomic addressed
admission and effect-context refresh. The concrete carrier count is 309
(previously 291), reflecting the sixteen typed nested parts and two public
receipt projections; hard architecture checks remain unchanged. This evidence
does not certify all PUB/FA gates, expired historical administrative conversion,
actual adopter corpus and artifact custody, or native-host release readiness.
No real conversion, deletion, publication or release authorization occurred.

### Provider-free verification (2026-11-29)

Commit `d6eba80d86fe559f28856c2ff34e710fd414a0bf` passed
[CI 46221591072](https://github.com/pontivus-com/span/actions/runs/46221591072):
1,004 Python tests and 243 subtests, no skips; 15 plugin tests, no
skips; 85% coverage; strict typing, lint, formatting, distribution build
and inspection all passed without provisioning Graft. This establishes
provider-free runtime and installed lifecycle evidence, not actual legacy
artifact custody or release acceptance. The separate retirement operation is
exercised only against isolated fixtures; unverified legacy contents or
package metadata remain conflicts, not deletion authorization.

The initial offline retirement commit `f94f4a35cd6dc8e6159809d29062c0fe037c5968`
[CI 46222143027](https://github.com/pontivus-com/span/actions/runs/46222143027)
built successfully, but had two typing/format defects and two test failures
(1,016 passed, 243 subtests). The installer bootstrap stdlib allowlist omitted
`stat`; the process fixture encountered an unrelated unreadable runner process.
Correct the typed variable collision, preserve the lazy store ownership import,
format per the CI diagnostics, and restrict the subprocess fixture to its real
child while preserving fail-closed production behavior on unreadable processes.

The second retirement candidate `26d1c329172c3fc68f075968532a27206c8b5324`
[CI 46222499290](https://github.com/pontivus-com/span/actions/runs/46222499290)
passed typing and build; pytest: 1017 passed, one failed, 243 subtests.
The remaining test encountered an unrelated unreadable process; Black
also reported one fixture formatting defect. No acceptance claim.

The retirement ownership refinement preserves the conservative process
quiescence requirement. Real fixture-child enumeration tests isolate only the
process census; unreadable process metadata remains a conflict. The canonical S-DOC-01 evidence and historical provider source identify
the managed wiring and generated Markdown-card layout. A supplementary
read-only connected-workspace inspection was outside this campaign's
GitHub-only mandate and is not accepted as additional custody evidence. The candidate recognizes those verified shapes
and rejects arbitrary Markdown, unknown graph entries and unverified cache
formats; no speculative extraction-cache deletion. Dry-run explicitly does
not certify quiescence. No live deletion or release acceptance is inferred.
The installed governed journey now includes the real packaged maintenance
entry and post-retirement verify-only. Its successful deletion fixture
isolates only the process census; the real child and unreadable metadata
probes remain independently tested. This is not full deployment quiescence
or adopter custody evidence; those gates remain open.

The combined installed retirement candidate
`e5d867f7928f7527d4ff0f506fd8a9e81b3b26f7` ran
[CI 46222931249](https://github.com/pontivus-com/span/actions/runs/46222931249).
Build, diff hygiene, Ruff, zero-error typing and all Python tests passed
(1022 passed, 243 subtests, no skips). Black reported one formatting-only
defect in the installed retirement test; plugin notices and coverage upload
were skipped. Apply the exact Black-reported formatting change without
changing behavior. Exact-head full CI remains required.

The corrected exact head `0f3096c11ba48e728b7dfb887aba87ba7aab05fd` passed
[CI 46223214688](https://github.com/pontivus-com/span/actions/runs/46223214688):
1022 Python tests, 243 subtests, 15 plugin tests, no skips; 85% coverage,
zero typing errors, diff hygiene, Ruff, Black, coverage upload, sdist/wheel
and distribution verification all passed. The S-INIT-02 provider-free runtime,
isolated retirement and corresponding PUB-04 orphan/PUB-06 runtime slices
have exact-candidate repository evidence. Actual adopter quiescence, custody,
historical conversion and dependent public/persistence gates remain OPEN.
No deployment action or release authorization follows.

### PUB-05 pure verification identity selection

The failure-before probe `ee7f2703c03b535d81a4789b50e8b3c3b723ab81`
ran [CI 46223604122](https://github.com/pontivus-com/span/actions/runs/46223604122).
Exactly the new duplicate-run assertion failed; 1022 tests and 243 subtests
passed, typing and build passed. The existing FD-28 selection owner appended
the same run twice. Correct that owner to deduplicate exact run identities
before grouping and reject inconsistent facts at one identity instead of
arbitrarily selecting one. Preserve chronological selection, current outcome
ties and applicable history. No persistence or public-carrier change;
remaining PUB-05 delivery/selection binding integration is OPEN.

The correction at `84e58f8b5ead37258967d1a69b1c29784ef12658`
passed [CI 46223897597](https://github.com/pontivus-com/span/actions/runs/46223897597)
(test job 141224502274, build job 141224502491): 1025 Python tests,
243 subtests, 15 plugin tests, no failures or skips; 85% coverage,
zero typing errors, diff hygiene, Ruff, Black, coverage upload, distribution
build and verification all passed. The pure FD-28 verification selection
now deduplicates run identities, rejects conflicting facts and preserves
an earlier CURRENT failure and ties despite a later non-current pass.
This evidence closes only the pure selection correction. The history
selector/scope, exact semantic-state fingerprint, enclosing continuation
and remaining-suffix fitting work remains OPEN under PUB-04/05 and §4's
persistence/consumer prerequisites. No release or custody acceptance.

### PUB-02 exact recorded support projection (2026-11-29)

Candidate `c350ad7a8a244eac213fdfd39d9a157247ed0401`,
[CI 46229888467](https://github.com/pontivus-com/span/actions/runs/46229888467):
build/distribution, diff hygiene, Ruff/Black and zero-error typing passed;
1047 tests, 246 subtests and 15 plugin tests passed; coverage 86%.
The former SupportService constructed all public basis variants itself
instead of supplying facts to the core/model support projection owner
(TD §2, P2 §4.2). The existing service now loads only exact recorded
observations and delegates to `project_support_basis`; the core preserves
all five dependency variants and explicit unavailable coordinates, rejects
a supplied observation of the wrong kind or identity, and neither reads
source nor evaluates live support. The new pure fixture exercises exact
source ranges/time, discovery scope/time, recorded authority applicability,
premise and governance coordinates and missing/wrong observations.
No persisted shape or public result schema changed. This is exact-commit
verification, not closure of PUB-02. The failure-before ownership finding
is source inspection, not a separately executed pre-change test.

Commit `90e28833f7873d4f7d454c2c10e2202acdb2ee5b` passed
[CI 46230280606](https://github.com/pontivus-com/span/actions/runs/46230280606):
1048 tests, 246 subtests, 15 plugin tests; 86% coverage, zero typing
errors, build, diff hygiene and Ruff/Black green. The pure audit and
canonical wire/schema coverage exercises mixed loss, retained derivation,
separate maturity and live qualification, historical withdrawal and
exclusion of private identifiers. The next increment checks exact stored
membership and real MCP stdio equivalence of historical withdrawals,
verification receipts after source drift, and targeted challenge history.
Candidate `aa4a621c95354446b7573d4ef082e11073e529b0` passed 1049 tests,
246 subtests and zero typing errors; its CI failed only on Black formatting
(run 46231052341). Corrected head `1d67db0086c649943f21379f9f34b838af95d24c`
passed [CI 46231313807](https://github.com/pontivus-com/span/actions/runs/46231313807):
1049 tests, 246 subtests, 15 plugin tests, 86% coverage, zero typing errors,
full build, lint, formatting and diff hygiene. PUB-02 task-local projection
and immutable audit gate is complete. Shared bounded delivery remains PUB-04;
actual adopter/native-host evidence remains a release obligation. PUB-03 is
now the sole active implementation task.

### PUB-03 transaction-bound retention — 2026-11-29

Candidate `4f6212ffe73756dc095f02d38179fe0ac0ee3128` passed
[CI 46233613828](https://github.com/pontivus-com/span/actions/runs/46233613828).
The preceding run at `fa0ad523` passed 1050 tests and 246 subtests with
zero typing errors and 85% coverage, but failed formatting. The corrected
candidate changes only that formatting and its measured test-line delta.
The integrated reaper evaluates both receipt namespaces under attached
write reservations, protects pending receipt identity and retains
unavailable/actionable dispositions without issuing new contexts.
The subsequent changes validate pending administrative evidence against
the canonical command digest and protect replacement lineage required
by other retained receipts. Those changes remain unverified until the
owner-directed combined candidate verification at PUB-10. No persisted
format transition or live migration is authorized by these changes.

### PUB-03 pure retention decisions and persisted-format gate

At `d9b30fd8930a97a217a195a65fbc1a708d3adb18`,
[CI 46225402446](https://github.com/pontivus-com/span/actions/runs/46225402446)
passed all 1030 Python tests, 243 subtests, zero-error typing and build.
Black reported two formatting-only differences; notices and coverage upload
were skipped. The next commit applies the exact reported formatting.
Five pure tests exercise FD-43 receipt eligibility, including pending
handoff without effects, unknown pending ownership/history, exact complete
terminal dispositions, accepted replacement lineage, exact challenge
resolution and the replay deadline. No transaction-bound retention caller
or persisted contract changed. The existing ordinary coordinate-presence
proxy and installation expiry-only deletion remain open; this is not
integrated retention acceptance.

The source-side TD §14 comparison confirms the current 16/2 preview
format cannot be assumed equivalent to the target: repository
`InvestigationContext` retains admitted evidence but not the immutable
original ordered admission outcomes; installation `delivery_selections`
still has `admission_context_id`; `AnswerHistoryReadBinding` stores only
repository, surface and count; `DeliveryPosition` has no nested parent
coordinates; the manifest union only represents the current pure reads.
The target requires exact origin/admission facts, one closed selection
union (including accepted/completed effects), exact semantic selection
and typed parent coordinates. Existing canonical decode rejects unknown
fields and missing required fields. Current migration tests construct
synthetic 7–15/1 fixtures and test 16/2 target staging; they are not a
custody/compatibility proof for actual existing 16/2 stores. The GitHub
tree contains no actual preview-store database or archived store bytes.
The exact source-to-target mapping, treatment of live bindings and
historical lost detail, and owner-approved distinguishable transition
remain prerequisites. No version bump, same-number conversion or runtime
compatibility fallback is authorized by this audit.

The formatting correction `41ec44222f17425f24a590444953d9fc6ee3dc72`
passed [CI 46225744099](https://github.com/pontivus-com/span/actions/runs/46225744099).
This verifies the pure FD-43 increment, not transaction-bound retention.

### PUB-07B minimum accepted-detail envelope

The former public `AcceptedDetailUnavailable.detail` duplicated retained
effect coordinates and misclassified operational projection failure as
historical loss. P2 §4.2 specifies four scalar/selector fields. The candidate
now projects that exact envelope at the shared pure receipt owner for
ordinary, challenge and installation accepted outcomes; the governed
installer consumes its recovery field. A temporary verification receipt
read failure returns ordinary Unavailable without altering the retained
acceptance facts. Exact public shape and constant size tests plus receipt
read recovery tests are included. No persisted carrier changes. Minimum
precommit fit using the actual commit-time representation and comprehensive
postcommit/cursor/encoding fault recovery remain OPEN under PUB-07B.

The exact envelope commit `d6ae0a5ddc2711b0036dd61c0c7e024f2260dbed`
passed [CI 46227715172](https://github.com/pontivus-com/span/actions/runs/46227715172).
This next increment preflights the same real encoder for the largest fixed
reason and ISO-aware commit-time representation, after retained receipt
replay and before new admission/write/participation transaction. Tests
exercise both namespaces at the byte boundary and ordinary, verification,
surface, challenge and installation new-write refusal. This does not yet
claim comprehensive postcommit encoding/transport recovery.

The preflight candidate `6b1e6b4ccbfc303b9e3dc48915ed79b46ad14cab`
[CI 46228081582](https://github.com/pontivus-com/span/actions/runs/46228081582)
passed build and typing, with 1037 Python tests and 243 subtests passing.
Two tests failed before reaching the behavior under test: a fixture attempted
to declare a derived FILE surface, and the concurrency fixture still patched
the renamed replay/capacity method. Correct the fixture to a legal SERVICE
declaration with its boundary and preserve the concurrency interception at
the actual method; apply Black's two reported line wraps. Neither semantic
assertions nor verification gates are weakened.

### PUB-06 durable owner routing and PUB-07B acceptance preflight

Candidate `3f6453aa080e3ca0a84c8dd8f67f6eed756dd2a9`, [CI 46228630105](https://github.com/pontivus-com/span/actions/runs/46228630105): build, formatting, lint, strict typing (zero errors), 1042 tests, 246 subtests, 15 plugin tests; coverage 86%. Exact durable cursor ownership now resolves before repository context loading; installation selections need no repository context, and absent owners cannot fall back to an unrelated root. New acceptance capacity checks measure the maximum legal timestamp representation and both fixed reason variants using the canonical wire encoder, before admission or mutation and after exact replay lookup. The new capacity regression uses a legal SERVICE declaration; the existing surface mismatch and concurrency regressions retain their original intent. Earlier intermediate runs were superseded or failed on fixture/format corrections, not credited as passing evidence.

The next increment adds transport encoding/size recovery for already accepted outcomes using only receipt selector and committed time, under the same configured response budget. This is not complete nested pagination or proof of all postcommit projection failures. PUB-06 origin/owner arbitration and immutable admission remain held on PUB-07A; PUB-07B installer provenance and comprehensive postcommit recovery remain OPEN.

### Exact pre-retirement baseline (2026-11-29)

Canonical head `28ffc3a2bc586fb0338a3b9753df0e9d95eb3efa` passed
[push CI run 46216690222](https://github.com/pontivus-com/span/actions/runs/46216690222)
(attempt 1; test job 141202310111, build job 141202309958).
Diff hygiene, Ruff/Black, zero-error typing, Python tests, plugin notice
delivery, coverage upload and distribution checks all passed. Python:
1077 passed, 1 skipped, 253 subtests passed; coverage 84%. The skipped
test has not been dispositioned by this record. CI still provisions Graft;
this is baseline evidence, not S-INIT-02/PUB-04/06 or release acceptance.

The next serial increment introduces a failure-before probe into the real
installed document-only governed initialization/recovery journey (F6,
P2, TD §§9.2/17.2): successful setup and recovery must not create
a managed structural cache or indexer pointer in the fresh data directory.
At probe commit `cf96becb94275d4a3c3a9f55e261e476da22f1e4`,
[CI run 46218875677](https://github.com/pontivus-com/span/actions/runs/46218875677)
confirmed both forbidden artifacts were created (test job 141208964168,
build job 141208964357). Diff hygiene, Ruff/Black, zero-error typing and
build passed; pytest reported 2 failed, 1077 passed, 1 skipped, 253 subtests
passed. Plugin notices and coverage upload were skipped. The two failures
are the new installed governed initialization regression assertions.
This is failure-before evidence, not acceptance.

The active runtime/installer correction removes provider construction,
provisioning, pointer publication, artificial status and readiness fields.
New governed pending setup no longer claims the pointer as a planned write;
verified legacy pointer preimages remain recoverable under the original
pending intent. Existing provider ownership evidence is retained for the
separately governed retirement. No actual adopter artifacts are touched;
S-DOC-01 and all outstanding implementation and release gates remain open.
Exact correction commit `c62d9e45c03c8130eeedf414639de20ca09902e0`
ran [CI 46219890594](https://github.com/pontivus-com/span/actions/runs/46219890594).
Build, diff hygiene, lint/format and zero-error typing passed; pytest:
1076 passed, 1 failed, 255 subtests passed (no skips). Both installed
failure-before subtests now pass. The sole failure is the superseded
`test_failed_binary_is_actionable_setup_failure` expectation that
missing Graft must reject setup. F6/P2 and TD §§9.2/17.2 instead require
provider-independent setup. Replace that test with an explicit forbidden
provider-resolution probe, retaining canonical root and store assertions.
Plugin notices and coverage upload were skipped; full gate still open.

The replacement regression commit `f2ea5e2b7637428c5ffae69ff0fb1618279ae53e`
passed [CI 46220303713](https://github.com/pontivus-com/span/actions/runs/46220303713)
(test job 141213252692, build job 141213252487): 1077 passed,
255 subtests passed, no skips, coverage 84%. The installed absence
probe and provider-independent setup now pass. CI at that head still
provisions the obsolete provider; this is not the final retirement gate.
The following increment removes the orphan provider/ports/navigation,
source-delivery inventory/selection, and installer/CI provisioning code.
Tests specific to the retired graph contract are replaced by the installed
absence probe, host ownership, exact evidence and root binding tests;
the semantic lifecycle tests and ordinary CI gates remain in force.
Scoped offline artifact retirement and adopter custody remain open.

The provider-free code/CI removal commit
`ce0ee00d637801064630afdc4e6f5ff9924a90b3` ran
[CI 46221009393](https://github.com/pontivus-com/span/actions/runs/46221009393):
build and typing passed; 1002 tests and 243 subtests passed without skips
and without provisioning Graft. Diff hygiene failed on one extra blank
line at EOF in the fixture evidence source; lint/format, plugin notices
and coverage upload were skipped. The next correction preserves the
explicitly required `enumerate_target_inventory` through the existing
metadata-only membership port (not the orphan source-delivery pager),
tests complete membership without source reads and identity conflicts,
and corrects EOF hygiene. Exact-head CI remains required.

The inventory correction at `16c59c1e189cfd1874bbcfeaf6f13dfc0b258a8f`
ran [CI 46221283080](https://github.com/pontivus-com/span/actions/runs/46221283080):
1004 tests and 243 subtests passed, no skips, distribution build,
diff hygiene, Ruff and zero-error typing passed. Black reported two
import-line formatting defects in `install_verify.py` and
`installation_runtime.py`; plugin notices and coverage were skipped.
The exact Black-reported import changes follow; no semantic change.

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
the earlier run establishes these later changes. PUB-02–10 remain open under
the single implementation plan.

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
downward after deletion. The audit reported two residuals: internal evidence-inventory paging and the
ordinary Answer/Gap drop loop. The latter is a public ask-path defect, not an
internal residual; the former's actual surviving consumer still requires proof.

**Plan correction (2026-11-29).** Two further audits compared the governing
pyramid against the implementation plan and the functional/technical designs.
They found plan requirements that had become illegal after the scope
remediation: paging every variable collection, pinning source ranges for
delivery, a typed stale-effect restart token, a line-level delivery unit,
admission pages and source-content continuation, and a declaration-inventory
acceptance case. The governing layer itself still described the removed
restart in lifecycle §4.1 and technical design §13; that residue was removed
first, including the five effect families in `AskResult`, which had no
producer once the restart was gone. The plan was then narrowed to remove illegal source delivery and restart
mechanisms. Its reported five-task remainder and full API-21/22 discharge are
superseded by the rebaseline below; exact admission and legitimate semantic
delivery remain required. No gate,
budget or acceptance case was weakened; the code-budget ratchet was again
re-recorded downward. Local verification after the correction: 1057 tests in
the unit and lifecycle-MCP integration scope, 251 subtests, Ruff, Black and
zero-error typing clean.

**Independent source review and rebaseline (2026-11-29).** At pushed
`da50f46b9fe0655fb1c50ca974e0ef3209021fe4`, direct inspection confirms context replay calls fresh admission
(service/answer.py:503–541), history fingerprints bind locator/count and reuse
stored fingerprint (585–630), history paging uses total rather than remaining
length (service/continuation.py:405–465), continuation routes via first
registered repository (shell/mcp/adapter.py:160–199), and installation receipt
reaping deletes by expiry alone (shell/sqlite_store/functional_pyramid.py:769–790).
The canonical record maps caller conclusion text to semantic statement and
persists revision JSON; this is legitimate but does not establish fitness of
actual payloads. Additional repository audit: schema-10 transition reads legacy
source_observations.excerpt but imports metadata only; store_transition.py
preserves raw archive/export rows for recovery. repository_backup.py copies the
full database into the operator-deployable artifact. graft.py:160–176 and
483–548 provision an external provider cache with wiring, extraction caches
and Markdown cards; only wiring is consumed, no deep/model flags. Actual
provider cache/legacy archive/backup/log contents remain unverified. The full
tracked Git tree contains no database, JSONL export or repository backup;
this is not evidence about external installed state. S-DOC-01 and PUB-07A/09
own these additional custody checks; no cleanup or provider change presumed. No dedicated source/document-body field was found in inspected
evidence and governing models; actual retained corpus, request traces, residual
content-carrier consumers, migration and installed/host behavior remain to be
audited. No new tests executed, live corpus inspected or compliance accepted
by this documentation rebaseline. The single implementation plan owns all
remaining audit and implementation work (PUB-02–10, S-DOC-01).
Previous local/CI evidence is retained at its original scope and revision.

**Implementation readiness reconciliation (IR-01–07, 2026-11-29).** Review
of `d247dfbbf762775f54a7fcdd69f865e3440ada75` identified unresolved consumer scope, mutable nested effect
qualification, postcommit fallback shape, admission equality, candidate-store
format and custody gates. The design-side amendments establish the closed
P2 family/parent/consumer table and one enclosing history continuation; the
former Answer omission-reference inventory is produced only by the drop loop
(answer.py:843–870), and the separate history token by answer.py:585–630.
The affected-result producers inspected (effects.py/reconsider.py) contain
no unaffected inventory producer. Retire these redundant outputs, not
legitimate semantic content. Live effect qualification is indivisible; exact
accepted fallback carries selector/time/reason/recovery, never false
historical loss. FD-2/TD §§9.2/17.1 specify admission normalization and
original outcome replay. Actual repository schema 16 and installation 2 are
already declared; current installation DDL includes admission_context_id
and current context schema does not explicitly retain original admission
outcomes. TD §14 therefore requires evidence of final format compatibility or
an authorized offline transition before persisted changes. Historical task
obligations are restored at their original owners, with PUB-07A/07B mapping.
No test run or installed artifact inspection was performed by this Git-only
review. S-DOC-01 remains OPEN for actual corpus/provider/backup/log/consumer
inspection and candidate-format decision; acknowledging missing evidence
cannot satisfy the gate. Affected implementation is held until its governing
audit/decision closes; no release authorization.

**S-DOC-01 operational evidence — partial (2026-11-29).** Historical external inspection established source-declaration text in structural caches/cards, retained excerpts in historical transition exports and repeated effect/context projections in administrative receipt history. These are mechanism findings, not proof of active semantic contamination or current store compatibility. Pinned Span `shell/context.py:150–218` shows the graph is not consumed by semantic services; installer/readiness presence checks were remaining consumers. `governed.py:651,709–713` copied full results into per-member history. F6/P2/TD and PUB-06/07A/07B own provider retirement and canonical receipt custody. No conclusion-body copy was demonstrated in the receipt sample. Raw evidence and adopter-specific measurements remain outside Span. Actual active corpus, current format, complete backup/log/export custody and native consumer execution remain OPEN; no live mutation or release authorization.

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

The historical Version-2 verification above used schema 15/1. The
previous candidate used Version-3 declarations and schema 16/2. The amended
unreleased target uses Version-4 declarations, Version-2 classification and
TD §14's explicit schema-16/2 format transition.
The public MCP surface remains exactly ask, record and reconsider.
The amended format transition and public delivery pass the isolated repository suite; operational transition and complete acceptance remain open.

## Remaining gates

**Owner decision (2026-11-29):** unavailable actual preview/adopter-store
and archive evidence no longer blocks implementation of PUB-07A or its
dependents. TD §14 requires isolated GitHub Actions transition fixtures,
strict distinguishable format identity and refusal of incompatible previews.
Actual conversion, custody and release acceptance remain unverified; no live
store, receipt or backup is altered by this decision.

**IR-08–11 documentation reconciliation:** confirmed independent refactoring
may proceed under the implementation plan §4 task-local gates. The provider
retirement now uses TD §17.2's scoped offline maintenance option; obsolete
pointer-publication tasks are retired, not ownership/recovery guarantees.
FD-43 protects accepted pending administrative handoff independently of
semantic effects; finalized provenance does not perpetually pin receipts.
Historical conversion requires verified canonical acceptance/disposition or
explicit unresolved custody. These are design decisions, not executed proof.

- S-DOC-01: continue actual installed corpus/provider/migration/backup/log and
  consumer-boundary audit in parallel. Implement the confirmed P2 collection
  allowlist and TD §14 canonical target using isolated fixtures. Verify actual
  candidate formats and historical acceptance/disposition before operational
  conversion.
  Missing evidence, unverified retirement/custody or unresolved contamination
  remains a non-waivable release blocker, not a blanket hold on independently
  specified engineering or a release waiver;
- Engineering dispositions and remaining task-specific evidence, including the
  repository-backup pre-load format finding, are owned by the [implementation
  plan §3C](implementation-plans/functional-pyramid-governance-implementation-plan.md#3c-development-handover--2026-11-28).
  Use existing real-use evidence where sufficient; do not repeat unrelated passing probes;

- task 14: adopter-owned approved classification input and isolated governed cutover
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
