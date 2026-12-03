# Span Beta 5 — field investigation working record

**Date:** 2026-12-03  
**Status:** OPEN — ephemeral investigation, not product authority, not an implementation plan, not release acceptance.  
**Canonical working location:** `investigations/2026-12-03-beta5-field-investigation.md` on `release/1.0.0-beta5` (tracked temporary investigation, not a governing document).  
**Target:** `pontivus-com/span`, `release/1.0.0-beta5`; separate AWB host integration where applicable.

## 1. Purpose and custody

Investigate the December 3 field report to causal closure before incorporating justified corrections into the existing Beta 5 programme. Maintain one working record of investigation tasks, raw observations, counterevidence, unresolved questions, reproducible probes and candidate resolutions. This record may be rewritten freely as evidence changes; it confers no authority to implement, alter governance, publish, migrate or change live state. Maintain this single shared working record on the canonical Beta 5 GitHub branch; subsequent sessions read its current revision first and update the same file with sanitized observations, counterevidence and outcomes. Keep original incident captures, transcripts, receipts, manifests, private diagnostics and adopter-specific installation data outside Git and distributions; refer to them by evidence ID and private custody reference only. Use generic fixtures for committed regression work. Keep this record outside the published documentation and remove it from the branch before release/distribution once its reviewed outcomes are promoted. Removal does not erase Git history. No agreement contents, private provider traces, internal credentials or adopter-specific fixtures in Span's committed corpus.

The official implementation owner is `docs/implementation-plans/functional-pyramid-governance-implementation-plan.md`, not `docs/implementation-plans/1.0.0-beta5.md` (the latter explicitly identifies itself as a release programme record). Use existing PUB/PY tasks for overlaps; add a single dated addendum to the active implementation plan only for verified residual work and exact acceptance deltas. The programme record receives at most the necessary release decision/history reference. Do not create a parallel implementation plan. The functional design and solution design are respectively `docs/functional-design.md` and `docs/technical-design.md`; the latter is Span's canonical Layer 4 owner, not a new solution-design document.

## 2. Baseline and evidence hierarchy

| Ref | Source actually inspected | Coordinates / evidence quality |
| --- | --- | --- |
| E01 | Private adopter developer-experience report (AWB), 2026-12-03 | Full 357 lines inspected; original location retained with operator. Session report, not raw traces. |
| E02 | Span `AGENTS.md` | Git default branch and local `span-beta5-fixed/AGENTS.md` inspected. Local file adds single release-branch rule. Re-read canonical release ref before edits. |
| E03 | Beta 5 active implementation plan | release ref, blob `0b74e7e036fb12ee28d32c61f1a85a78e58aec83`, 453 lines. §§3B, 3C, 4, 6; PUB-01–10, PY-01–05, PY-R1–03. |
| E04 | Beta 5 programme record | release ref, blob `5d8ac9fc49aee3330e27fd0231ba5440dbebbb92`; opening ownership declaration, existing over-fetch history and release gates. |
| E05 | Beta 5 requirements pyramid | release ref, blob `b5c43a3e388dba12848330bd0e3c99ea68ec6b30`; §§2–7. |
| E06 | Beta 5 foundations | release ref, blob `3476f72aad8d89f2ff726da3810f4421af1d9ba0`; F2/F4–F14, especially F11/F12. |
| E07 | Beta 5 lifecycle contract | release ref, blob `2df03e5368d3eef8305cfdd20a9e4a3210649d33`; §4.1, §4.2, §4.3, §7, L1–17. |
| E08 | Beta 5 functional design | release ref, blob `3d515cfea54a0a03ea768ff5d1ffcead9ca7f015`; FD identifiers below. |
| E09 | Beta 5 technical design | release ref, blob `491e129502ef5152b2b34a6b193b3370a3eec7b9`; §17.1 and existing delivery/transaction/host owners. |
| E10 | AWB `scripts/opencode/preflight/preflight.ts` | Connected workspace, source lines 200–252, 1318–1355, 1423–1441, 1581–1589, 1723–1734 inspected in preceding review. Static evidence; installed hook identity not yet verified. |
| E11 | AWB `scripts/opencode/preflight/preflight.test.ts` | Lines 300–400 inspected; existing before-hook tests. Full fixture/test audit pending. |
| E12 | Beta 5 local checkout `.gitignore` | `.context/`, `tests/.artifacts/`, `**/acceptance-evidence/` ignored in `span-beta5-fixed`. Local checkout differs from release-ref programme record; do not use it as authoritative target without provenance. |
| E13 | Beta 5 immutable investigation baseline | `9487537e14088a25fb27660ba4297fde30f17986` (`Beta 5: one-pyramid directory resolution and governing alignment`). E03–E09 blob SHAs reverified at this commit. This is the source baseline, not a demonstrated installed incident build. |

Use release-ref links rooted at `https://github.com/pontivus-com/span/blob/release/1.0.0-beta5/`. Re-resolve one immutable commit and compare the above blob identities before further investigation. Read the exact current branch `AGENTS.md`, goals, affected authority passages, plan and acceptance mapping; check the existing branch and worktree, without resetting or merging historical trees. Master and local checkout are not interchangeable with Beta 5. The earlier assessment used master authority in part; the following corrections supersede those obsolete assumptions for this campaign.

### 2.1 Current Beta 5 constraints and corrections to earlier review

- **Current pyramid model:** whole-document placements, Version 3 declarations, whole-repository participation, root-P0 totality. FD-62/63 and the 2026-11-30 plan §6 specify one pyramid at the directory or nearest declared ancestor, in composed working-tree coordinates. Do not reintroduce retired `FunctionalScope`, `OUTSIDE_FUNCTIONAL_SCOPE`, `UNCOVERED_PATH`, rule-ID graphs or additive ancestor-pyramid union. Governing closure and semantic multi-path union are distinct from selecting multiple ancestor pyramids. F11/F12/FD-68 wording needs the explicit coherence investigation I-01, not a guessed correction.
- **New artifacts:** absence of retained knowledge is not absence of governing applicability. A new path within an ACTIVE repository is still subject to declared directory governance. No general new-file exemption; the owning host determines independent task/write policy. A `.tmp` suffix or document class is not an exclusion.
- **Evidence:** Beta 5 P2 §4.1 (E07, 222–260) binds explicit locator/range references; the agent reads via native tools. Span delivers no source bodies, source-content continuation or line pager. The earlier master-based suggestion to obtain bytes via admission/continuation is withdrawn for Beta 5. Use exact existing admission metadata and no guessed ranges.
- **Public orientation:** FD-74 and TD §17.1 return applicable placements, layers, route status and unresolved findings; internal edges, reverse dependencies, provenance and authority-support payloads are not public. Preserve complete *applicable* information and existing exact continuation, not an indiscriminate internal graph dump.
- **Failure/replay:** public typed `Rejected`/`Unavailable`, contained unexpected internal failure, atomic accepted receipts, exact identity and `AcceptedDetailUnavailable` for committed detail failure (PUB-07B). No false failure after commitment; no new error family or retry-as-fix.
- **Three operations only.** Preserve F6/L8, FCIS, canonical carriers and typed owner boundaries. No second registry, writer, resolver, receipt, support evaluator, compatibility grammar, DTO or semantic inference. No new arbitrary thresholds, release branch or test weakening. Host gate policy is not Span's Functional Pyramid policy.

## 3. Raw intake register

**Evidence state vocabulary (working notes only):** REPORTED = field narrative only; STATIC = inspected source supports mechanism; REPRODUCED = actual controlled failure with capture; VERIFIED = causal proof plus counterexample/control; EXPECTED = observed behaviour conforms to current authority; BLOCKED = missing evidence/decision; CLOSED = investigated and disposition reviewed. These are document labels, not new Span runtime states. Distinguish actual observed behavior from report authors' hypotheses and proposed enhancements.

### 3.1 Session accounting (E01 §0)

| Call type | Reported count | Reported outcome |
| --- | ---: | --- |
| surface `ask` | 14 | 14 Gap/unassessed, with pyramid projection |
| exact current selectors | 5 | 2 retained results, 3 Unavailable |
| `record` confirm | 3 | 2 UnderstandingRecorded, 1 ToolError |
| `reconsider` | 1 | Changed |
| total | 23 | Inventory not reconciled with SME-003/011 |

Reported pyramid v16, RESOLVED; two registered members (parent and nested child). Exact installation identity remains with the adopter. Pyramid version is not software version. SME-003 says surface obtain returned four retained conclusions, SME-011 says pending_curation; reconcile exact 23 calls, including whether results were historical or ordinary Answer, and whether either was outside inventory. No percentages or causal release conclusions until reconciled. Record original source for each call and preserve counterevidence: co-located orientation, nested owner resolution, precise effects, optimistic concurrency, two successful confirmations.

| Field ID | Raw observation / hypothesis | Initial disposition | Investigation |
| --- | --- | --- | --- |
| SME-001 | Parent-relative ask resolves child; grep absolute path denied until child-relative ask. | STATIC host weakness; actual event sequence unverified | I-02 |
| SME-002 | Read accepted, grep denied for purported same file. | STATIC host weakness; compare actual event target extraction | I-02 |
| SME-003 | Exact child understanding selector Unavailable; surface ask works. | REPORTED, root cause unknown | I-03 |
| SME-004 | Three-confirm record returns generic internal ToolError. | REPORTED, commit/exception stage unknown | I-04 |
| SME-005 | Typical Gap 4–8 KB; repeated placement arrays. | REPORTED cost; no proven over-fetch | I-05 |
| SME-006 | Recovery says read then record; admission misunderstood. | REPORTED guidance friction; verify producer | I-06 |
| SME-007 | Empty ranges in pointers, 1,249-line test file. | EXPECTED for unassessed whole-file pointer unless exact known range lost | I-06 |
| SME-008 | CONFIRM changed:true, revision/version 5→6 after reassessment. | EXPECTED for real support re-establishment; no-op still verify | I-07 |
| SME-009 | project_hooks.py direct/containment and previously stale audit refs. | REPORTED; exact dependency/selection proof missing | I-08 |
| SME-010 | Two opaque re-establishment contexts, unclear next action. | REPORTED usability; opaque IDs correct | I-09 |
| SME-011 | pending_curation with two refs; wants reviewer/role/deadline. | REPORTED; exact revision projection verify; work allocation external | I-09 |
| SME-012 | New evidence file write blocked until ask. | No proven Span defect; host scope/orientation investigation | I-02 |
| DX-X01 | Host registers *all* Span invocations before execution; empty locator becomes wildcard. | STATIC additional correctness risk, discovered in source | I-02 |
| DX-X02 | F11/FD-62 nearest declared pyramid vs F12/FD-68 ancestor-composition language. | STATIC text discrepancy; semantic intent/implementation coherence open | I-01 |

## 4. Investigation execution sequence

Run I-00 first (do not repeat the already owner-confirmed PUB-01 baseline campaign; this pins this incident only). I-01 is authority coherence before any affected correction. I-02–I-09 may investigate independently once incident and authority baselines are established; I-03 and I-04 may share observations but retain separate first-divergence proof. I-10 consolidates outcomes and proposes precise in-place document changes. No code implementation or canonical edit is authorized by this scratch record. If blocked, document missing item, owner and exact next recovery; do not turn hypothesis into a task promising a fix. Run only read-only incident inspection and isolated, disposable replay/fixtures. No live migration, record replay against production, classification rewrite, publication or custody bypass.

### I-00 — Establish incident identity and reproducible evidence

**Owner:** investigation lead / adopter operator. **Status:** OPEN. **Links:** PUB-01 historical completion; PUB-10 installed identity and custody; FA-73–75.

Tasks:
1. Pin original session timestamps, host build/plugin/config identity (sanitized), Span executable path and package/build commit, repository/installation schemas and format, registered canonical roots and pyramid version/health at each relevant call. Capture release-ref candidate SHA and document blobs; identify whether incident build is old preview, current candidate or divergent checkout. Do not infer from a directory name or pyramid v16.
2. Recover the exact 23 request/result pairs and native tool event fields/denials under private operator custody (preserve discriminators, owner/scope, exact refs, result type, ordering and request identities); enter only sanitized classifications and evidence IDs in this record. Reconcile counts in §3.1. Record whether response was a complete result or page, and classify historic/current/pending population.
3. Preserve original logs and safe disposable snapshot under operator-approved local custody. Correlate failing calls with internal diagnostics and receipt evidence, not raw exception strings sent to agents. Verify immutable starting state; use generic synthetic fixtures in committed tests, not the adopter corpus.
4. Document original-build and candidate-build matrix. Original fail → candidate pass can establish a historical issue already corrected; candidate failure needs first-divergence evidence. If original unavailable, record limitation, do not claim reproduced.

**Raw result R-00.1:** report and release documents read; actual executable/build SHA, schema/format, raw call/event trace and logs not supplied. Session inventory conflict unresolved. **Next:** operator supply/locate captures. No dynamic run completed here.

### I-01 — Establish governing model coherence before interpreting any route defect

**Owner:** design reviewer; unresolved authority choice to product owner. **Status:** STATIC discrepancy, OPEN. **Links:** S-DOC-01, §6 PY-02/03/04; F11/F12, L12/L13, FD-62/63/68/86/87/90, TD §§17–18.

Raw result R-01.1 (E03 §6, E06 lines 317–435, E08 lines 176–230, 335–359, 660–699): §6 and F11 specify nearest declared pyramid exclusively. F12 also says a directory with no own placement resolves through “every declared ancestor scope”; FD-68 step 1 says “selects every placement whose scope contains it under FD-62”; FD-86 says stop at first declared pyramid. FD-87 wording about member-local applicability and explicit edges also needs comparison against composed working-tree selection. These may be residual contradictory prose or an implementation/authority discrepancy; do not choose an interpretation by precedence within the same layer. The latest §6 owner decision is strong evidence for nearest selection, not permission to ignore remaining contradictions. Distinguish per-member root totality from nested-member applicability and declared governing closure from implicit ancestor union.

Tasks:
1. Read exact F11/F12, P2 totality/location/L13, FD-62/63/67/68/69/70/86/87/90 and TD §§17–18 at pinned head. Trace unique owner of selection, root-totality predicate, layer-summary and closure. Inspect `_direct_selection` and every consumer, including normative support and reconsideration, before labeling a code defect.
2. Compare two sibling ancestor declarations, a nested root with its own pyramid, a descendant with no own pyramid, parent fallback where permitted, cross-member governing edges, repository-wide and multi-path semantic selection. Use small generic declarations, independent expected selected placements, full closure and public/retained support equivalence. Verify unresolved vs absent layer, participation vs health and scope vs semantic owner distinctions.
3. Determine whether existing PY-02/03/04 already cover the mismatch. Establish one normative statement at its proper layer; record contradictory exact passages to replace, not a new section that attempts to override them. If genuine governing decision is missing or inconsistent, stop affected work and obtain owner decision.

**Closure discriminator:** one coherent selected pyramid rule, one closure, one support/effect model, exact agreement between public projection and server-derived authority, no retired rule graph or invented classification. No design edit or execution claimed yet.

### I-02 — Canonical host identity and reliable preflight (SME-001/002/012, DX-X01)

**Owner:** AWB preflight integration for custom enforcement; Span only for proven registered-root/public projection defect. **Status:** STATIC mechanism confirmed, actual event reproduction OPEN. **Links:** API-23/PUB-06, FD-1/49/58/62/90, F6/F9–F12, TD §17.1/22, existing FA-09/10/14/16/72 plus actual host acceptance mapping.

Raw result R-02.1 — AWB source `scripts/opencode/preflight/preflight.ts`:

```ts
// 1318–1328: per-session locator set
const asked = new Map(); // session -> Set<string> of asked locators
// …
asked.get(session).add(locator || "*");
// 1423–1435: execute.before
if (isSpanTool(tool)) {
  record(session, locatorFrom(input));
  return;
}
```

Other raw facts: 200–204 recognizes ask/record/reconsider names; 217–252 string normalize and mixed target fields (`path`, `pattern`, `include`, etc.); 1331–1355 accepts empty target, wildcard, prefix and suffix matching; 1581–1589 and 1723–1734 gate tool and permission events. The cache is not keyed by canonical repository-qualified subject and is populated before result. This demonstrates a producing design weakness, not proof that every hypothetical bypass was exercised. Both false rejection and false acceptance are possible. Report's claim of different gate functions is unproven: inspected source calls shared `covered`, but event inputs may differ.

Tasks:
1. Recover actual parent/member/absolute-path requests and returned canonical subjects, and read/grep/edit native tool + permission event scopes. Compare real path/pattern/include behavior and multi-target calls. Inspect installed preflight version; compare E10 to installed code. Establish first divergence (addressing, output extraction, event scope, or coverage owner).
2. Isolated host matrix: same physical file via valid path forms; equal suffix across unrelated roots; nested root, prefix-lookalike, deleted path, symlink/escape, ambiguous/unknown owner, missing/multiple targets; failed/truncated ask, selector with no locator, record/reconsider only, wrong-session and changed governing state. Distinguish valid pure Gap orientation from required explicit evidence selection; exact selector without a locator must not imply wildcard. Test permission and execute event consistency and ordinary task-card restrictions.
3. Probe candidate's existing registered-root capability (TD §17.1, PUB-06) separately through installed MCP, including parent/member address equivalence, exact identity selector direct route, unrelated/EXCLUDED/UNCONFIGURED owner, outermost public coordinates. Do not rewrite retained identities or substitute parent governance. Verify no private root or alternative path array leaked.
4. Determine host ability to observe successful completed ask result and actual selected scope. If the host cannot reliably establish the necessary facts, expose the limitation to the host policy owner; no invented event fields, heuristic wildcard or relaxation of independent write authorization. Span managed hooks remain advisory (FD-58); custom gate is AWB policy.
5. New path: derive containing directory and declared governance through the existing current addressing model. Test active root/nested, no prior semantic surface, empty Gap, existing orientation at sufficient exact scope, and a separate host authorization denial. Never assume `.tmp` is outside ACTIVE participation. Identify redundant prompts only where the same actual orientation obligation was satisfied.

**Provisional solution direction:** consume existing canonical subject/owner/scope from completed results; remove invocation-based and raw suffix/wildcard approval; normalize actual event targets with registered-root semantics at the host's owning boundary. No `satisfies` response, alternate path list, permission list, `ask_many`, second registry or Span permission system. If current Span result is defective, correct the existing public owner at PUB-06 only after proof. Independent AWB correction must be tracked by AWB, with sanitized interface/acceptance evidence in Beta 5 only as needed.

**Outcome fields still needed:** native event captures, actual false-accept and false-denial tests, stale orientation policy decision, exact producing symbols, owning patch coordinates, result of installed candidate probe. No host changes made.

### I-03 — Exact-current selector failure (SME-003)

**Owner:** Span lifecycle/registered-root/persistence, after attribution. **Status:** REPORTED; OPEN. **Links:** PUB-05/06, PUB-07A if historical state, FD-25/27/28/90, L1–3, TD §17.1.

Raw R-03.1 (E01 SME-003): sanitized request shape (illustrative placeholders; not a runnable captured request):
```json
{"selector":{"$type":"CurrentUnderstandingSelector","repository_id":"<child repository>","understanding_id":"<exact retained understanding ID>"}}
```
Reported result `Unavailable`, failure `the repository lifecycle state is unavailable`, recovery `continue without retained lifecycle state until repository availability is restored`. A surface ask reportedly returned four conclusions; exact equivalence not demonstrated. Two other exact calls succeeded, three failed. No evidence of two independent backends.

Tasks:
1. Recover exact failed IDs and successful controls, original selection and actual returned understanding identities, ownership, current membership, support/maturity/history, request time and diagnostic event. Verify field inventory inconsistency before comparing.
2. Trace decoded exact selector → repository-qualified identity owner (no path rebasing for retained identity) → runtime/store → exact lookup → canonical support/curation evaluator → StatusSubject membership → applicable orientation → bounded result/encoding. Capture earliest mismatching fact at each boundary. Distinguish missing caller identity vs missing accepted internal record, operational failure, support loss, unexpected invariant and delivery failure.
3. Compare original build, candidate, disposable restored state and minimal generic reproducer. Probe exact known child identity, unknown ID, wrong owner, parent/member path addressing, stale/pending current content, missing retained internal history, store unavailable, and healthy descriptive result with separate governance failure. Compare *selected* membership, not identical whole surface text.
4. Determine whether existing PUB-05/06/07A task covers first divergence; record exact affected owner and failing test. If unavailable state is legitimate, retain explicit blocker and existing recovery rather than introduce fallback selector.

**Expected discriminator:** same selected membership and canonical composition where equivalent; unknown caller identity Rejected, true operational inability Unavailable, non-current support explicit, unexpected defect contained. No search across repositories or speculative migration. **Root cause:** unknown. **Needed:** exact trace, exception category, state proof, minimal reproduction, candidate result.

### I-04 — Record failure and commitment integrity (SME-004)

**Owner:** actual record producer/transaction/store/projection owner. **Status:** REPORTED; OPEN. **Links:** PUB-07A/07B and PUB-06 if addressing; A2/A3/A8, L4/L7/L17, FD-3/27/31/40/41/46/57/60, P2 §4.2, FA-47/53–59/66.

Raw R-04.1 (E01 SME-004): three `actions.confirm` for child-repository conclusions just marked REASSESSMENT_REQUIRED; generic `ToolError`, `kind: internal`, `Span could not complete the operation`. Two parent confirmations reportedly succeeded. Full original action payload, request identity, expected version, context and exception not supplied. Generic error may correctly contain an unexpected defect. Do not assume input invalid or store unavailable; no evidence yet that SME-003 shares cause.

Tasks:
1. Recover original immutable request, canonical owner, evidence/observation context, CAS and action targets, correlation with internal logs and receipt selector. Inspect exact receipt/audit via authorized read-only path; determine committed/not committed/unknown. Do not reissue with new identity on live state.
2. Trace strict ingress → address/identity binding → receipt lookup → context/evidence/CAS validation → pure confirmation transition → atomic store/index/receipt commit → qualification → public accepted effects → encoder/host delivery. Identify first divergence and whether thrown before or after commit. Record exact private exception class locally and public classification separately.
3. Reproduce in isolated copy and generic fixture; distinguish single vs batched actions, legitimate same-understanding targets vs unrelated identity, wrong CAS, binding conflict, unavailable store, internal invariant, source support failure, postcommit detail/cursor/encoding failure, disconnect and replay. Verify all-or-nothing for rejection; actual accepted effects, exact replay and live qualification for accepted writes. Use existing `AcceptedDetailUnavailable` where correct; no false rejection after commit.
4. Verify candidate's already implemented PUB-07B recovery before proposing residual code. Evaluate whether state/cutover or addressed-request ownership connects to I-03; only merge root cause when shared producer demonstrated.

**Closure discriminator:** failure-before evidence, producing defect fixed in existing owner, classification unchanged unless owner-approved authority defect, proof of no duplicate mutation and stable recovery on identical request. **Current outcome:** no causal or commit-state proof. Do not add public diagnostic fields or parallel error taxonomy.

### I-05 — Measure and attribute response overhead (SME-005)

**Owner:** existing result composition / delivery owners; adopter classification owner for excessive legitimate applicability. **Status:** REPORTED; OPEN. **Links:** API-01/04/05/07/08/23, PUB-04/05/06, PY-03/04, FD-28/29/54–57/62/74/86/88C/90, TD §§13/17.1/20, FA-10/14/28/71/72.

Raw R-05.1: report estimates 4–8 KB per typical Gap and repeated placement arrays. Multiplication across 14 calls suggests 56–112 KB only if that range applies to all 14; actual encoded byte counts, tokens and repeated vs unique content unknown. Existing 2026-11-26 over-fetch correction and PUB-04/06 already own compact projection and exact continuation. The 44-document/78,151-byte historical case is not new evidence for the December 3 incident.

Tasks:
1. Capture actual complete wire sizes per result and host envelope, token measurements if available, repeated asks per canonical scope, result reason, placements selected/returned, per-item identity, unresolved findings, semantic status/history, omitted counts and continuation. Separate mandatory data from genuinely irrelevant content; do not count needed authority references as defects merely because repeated across separate legitimate asks.
2. Compare canonical full selection with actual returned public placements for each scope. Distinguish wrong ancestor/sibling selection (I-01), duplicate placement identity, redundant host asks (I-02), inappropriate auxiliary status/history (PUB-05), and legitimate large selection. Inspect existing fit/continuation and generated schema owners; no transport stripping.
3. Reproduce with generic corpora varying unrelated declaration inventory, relevant placements, large history and unresolved branches, multi-path scope, pure-state changes and repeated unchanged requests. Assert exact reassembly of authorized collections, primary result and qualification retained, no unauthorized internal graph fields, explicit bounded omissions and minimum safe failure. Reuse existing budgets, do not increase them to obtain a pass.
4. If legitimate declaration scope dominates, refer classification quality to repository owner under PY-R1–03; Span must not infer/prune authority. Measure benefits after eliminating proven excess or redundant calls; compare same semantic/authority population, same host/build and encoding.

**Outcome required:** component-level size table before/after, causal attribution, exact unchanged full selection or documented selection correction, repeatable acceptance fixture. **No solution yet:** reject agent-managed `include_pyramid`, `include_history`, arbitrary byte ceiling, hidden summary-only responses, cross-call cache that could mask changed applicability or suppress required recovery.

### I-06 — Gap guidance and exact evidence selection (SME-006/007)

**Owner:** existing Gap recovery producer, evidence owner and public guidance. **Status:** REPORTED guidance friction; whole-file empty ranges provisionally EXPECTED. **Links:** PUB-06/09, API-21/22, F5–F7/F10/F14, L3/L7, P2 §4.1/§7, FD-2/25/27/59, TD §§9.2/13/17.1.

Raw R-06.1: reported recovery literal “read the cited evidence, then record the conclusion”; all observed pointers reportedly `ranges: []`; one 1,249-line test file. The quoted guidance source and current candidate text not yet located. Empty ranges are not evidence of incorrect selection where only whole-file identity is known. Beta 5 explicit evidence admission binds support metadata and delivers no bytes; native host read is required. No semantic conclusion need be manufactured merely because an ask/read occurs.

Tasks:
1. Locate exact recovery producer(s), generated public descriptions, MCP reference, router/before-read/record skills and AGENTS snippet. Compare actual result for unassessed, invalidated, unverifiable and pending-curation causes; verify guidance is actionable for each without treating them identically. Preserve obligations for genuinely established conclusions and outstanding dispositions.
2. Exercise pure surface ask (no question/request identity), native source navigation/read, explicit locator/range admission with its required request identity, actual support-bound recording when meaning established, and read-only intake without new conclusion. Confirm admission result contains exact context and outcomes, not source bytes or content continuation; actual current supported request shape must come from P2 and generated schema.
3. Trace `source_pointers` generation. Compare unassessed known locator (whole-file permissible), no concrete locator, prior precise supported range, stale/invalidated evidence, native selected range, malformed/unavailable range and bounded omissions. If exact previously applicable ranges are lost, prove where; never guess a candidate symbol span or imply an unadmitted pointer is an observation.
4. If guidance is incorrect, draft a replacement at existing producer and update relevant usage example in place; remove stale master-based instructions in delivered assets if present. Check all guidance consumers and exact installed wire, not just prose.

**Provisional direction:** conditional recovery says investigate cited source as needed, record only established understanding, follow appropriate re-establishment/curation lane; no `intent`, `read_only`, `--slice`, relevance index or new operation. **Outcome pending:** actual candidate recovery text, exact range behavior, owning source symbols, necessary replacement text and tests.

### I-07 — Confirm semantics and accepted effects (SME-008)

**Owner:** existing semantic transition and accepted-effect owners; host consumer if misunderstanding. **Status:** EXPECTED for reported stale confirmation, implementation no-op/replay evidence OPEN. **Links:** API-12/19, PUB-07B/09, FD-3/31/37/46/60/95–98, F2/F4/F13, L4/L17, FA-47/53–59/66.

Raw R-07.1: reported predecessor revision/version 5, successor 6, `effect.action=CONFIRM`, `changed:true`, qualification CURRENT after non-semantic source edit; two parent confirmations successful. FD-31 explicitly distinguishes a real support re-establishment from an already-current unchanged confirmation. The report's proposed prohibition on revision advancement for unchanged wording is rejected. No evidence that a downstream consumer actually over-triggered review; locate such consumer if it exists.

Tasks:
1. Recover exact predecessor/successor refs, statement/assertion nature/scope equality, evidence/support change, maturity/curation, accepted receipt and qualified state. Check current Beta 5 accepted-effect contract before interpreting `changed`; verify whether that field is still present in the candidate and exactly what it denotes. Do not preserve legacy shape just because incident build reported it.
2. Test stale curated and stale captured confirmation with checked support, already-current unchanged confirmation with a new valid request identity/CAS, identical accepted request replay after later state, and semantic correction/replacement. Check actual durable revision/version/maturity and exact accepted effects; support-only confirm may inherit curation, semantic changes must not.
3. Identify any consumer that treats lifecycle mutation as meaning change. Correct that consumer's interpretation at its owner if demonstrated; only consider contract wording if actual ambiguity remains. No duplicate `support_refreshed`/`reestablished` flags without demonstrated consumer necessity and owning-layer decision.

**Closure discriminator:** exact semantic continuity, truthful support and revision history, no redundant version on current unchanged confirmation, identical replay one act, correct maturity and disposition. **Outcome:** reported behavior is consistent with FD-31; no code defect established. Route any real residual into PUB-07B or guidance PUB-09, not new confirm semantics.

### I-08 — Affected-set membership and exact causes (SME-009)

**Owner:** existing shared effect traversal and public projection owners. **Status:** REPORTED; OPEN. **Links:** API-15/16/20, PUB-02/03/04, PY-03, F4/F9/F11, FD-18–22/89, L10, P2 §4.3, TD §§13/20.3–4, FA-24/25/38/41.

Raw R-08.1: only `execution_service.py` reportedly edited; returned `project_hooks.py` surface reasons containment/direct, concern-ownership conclusion REASSESSMENT_REQUIRED, and audit topology stale refs including UNVERIFIABLE. File names alone cannot establish irrelevance; a conclusion owned elsewhere may cite that source or authority, or depend on a premise. Distinguish surface status/historical refs from the actual affected-revision set. Exact per-ref reasons already required by API-20/PUB-03.

Tasks:
1. Obtain exact original changed-scope request, repository-qualified paths, pre-change/current support facts, selected revision refs and versions, per-ref causes, surface aggregate reasons, stale-status refs, governing selection and contexts. Preserve proof of membership independently of result fitting.
2. Reconstruct the dependency path from actual source/discovery/authority/route/premise evidence for every disputed returned ref. Check containment, direct seed, indirect closure, current membership, prior stale state, and whether item is only status/historical material. Verify no reason bleed from one revision to a sibling.
3. Use generic branching/cyclic and cross-repository graph fixture with containment-only surface, true direct/indirect/multi-reason, pre-existing stale related and unrelated revision, unaffected current conclusion, interrupted traversal and bounded effect pages. Compare complete canonical affected membership, exact reason provenance, per-owner re-establishment context and order. No partial Changed on interrupted traversal, no advancing blocked item, no skipping actionable obligations.
4. Determine whether PUB-03 already corrects incident behavior. If a ref has no valid relationship, fix membership/reason producer; if legitimately included, retain it. No materiality-based filtering, chronology guess, or global suppression of inherited debt.

**Outcome required:** exact dependency witness or proof of unsupported inclusion for every challenged ref; original/candidate comparison; shared owner and test. **Current outcome:** unknown, no generalized blast-radius defect proven.

### I-09 — Actionable context and curation guidance (SME-010/011)

**Owner:** existing effect/pending projections and public guidance; external team for assignment. **Status:** REPORTED; OPEN. **Links:** PUB-03/04/09, F5/F7/F10/F13/F14, FD-2/45/95–102, L17, P2 §4.1/4.3/7, FA-48/50/59/66/72.

Raw R-09.1: report quotes an opaque context ID; full repository-qualified `InvestigationContextRef` and surrounding changed effect not supplied. It may be a report excerpt, not a missing repository coordinate. Raw R-09.2: pending_curation reportedly contains two refs without reviewer assignment. Inventory inconsistency remains I-00. Exact revision identity is already required; organisation-specific curator scheduling/role is not Span semantic authority.

Tasks:
1. Inspect actual complete Changed/paged effect results for correct repository-qualified context, exact actionable ref, version, reasons, support and disposition. Verify association to owning repository and lifecycle instructions; test expired context recovery under existing rules, cross-member contexts and already-disposed effects. Treat handles as opaque, never decode their ID or add context inspection.
2. Inspect actual pending refs and `PendingCurationSelector` response. Test exact CURRENT CAPTURED membership, stale CAPTURED exclusion from pending, current CURATED Answer reuse, version/CAS and stable exact queue ordering/continuation, separate external review and curation act. Verify no inferred curation or approval from a tool response.
3. Audit existing MCP reference, lifecycle, router and after-change skills for next action clarity; compare guidance with actual results and consumer ability to perform existing actions. If essential exact coordinates missing, correct their owning canonical projection; if wording alone is misleading, replace guidance, not payload.
4. Leave reviewer allocation, roles, author assignment, deadlines and review prioritization outside Span unless product owner explicitly revises higher goals. No self-describing context IDs, duplicated revision fields, synthetic owner or curation workflow service.

**Outcome required:** actual result proof, missing-coordinate or guidance diagnosis, exact producer/guide anchor if changed. **Current outcome:** no structural defect established; usability feedback retained.

### I-10 — Consolidate investigation and prepare canonical promotion

**Owner:** design reviewer, then release owner for scope/acceptance. **Status:** BLOCKED on unresolved investigation records. **Links:** requirements-pyramid §§3–7, S-DOC-01, PUB-09/10 and PY-05.

Tasks:
1. Reconcile every SME and DX-X ID to one disposition and existing task owner or a justified residual task. Require exact build/evidence provenance and first divergence for code defects. Explicitly retract disproven proposals; no silent deletion of counterevidence. Distinguish incident historical defect, current candidate residual, compliant behavior, guidance problem and external ownership.
2. Classify each established correction at its exclusive owning layer. If existing authority is correct, the design documents need no new rule: change the implementation or test and cite existing authority. If authority is contradictory/incomplete, resolve highest owning layer first, remove lower-layer duplication and preserve unrelated text. Owner decision is required to change a binding principle.
3. Prepare an exact edit manifest (see §6), including a single Beta 5 plan addendum or amendment of the existing task where sufficient. Keep completed tasks closed unless a concrete regression is established; preserve existing status, gates and evidence. Avoid raw incident details in official text. The plan owns tasks/gates, not product behavior.
4. Independently review the full proposed diff against governing layer ownership, no-restatement, existing task coverage, canonical carriers, source boundaries, host independence and current release topology. Only after approved disposition proceed to coordinated in-place canonical updates, then implementation on the single release branch. No canonical design/plan write, implementation commit, live cutover or release authorization here; commits updating this working record are permitted for investigation continuity.

## 5. Raw outcome log — editable during investigation

For every investigation keep sanitized raw observations and outcomes in this document; keep the underlying restricted captures under private operator custody and reference them by evidence ID, not private paths, payloads or receipts. Append only actual sanitized execution results under the corresponding task's working log. Do not overwrite original observed inputs with a proposed solution. These fields are documentation conveniences, not runtime contracts.

| Outcome ID | Task | Evidence type | Actual observation | Interpretation / uncertainty | Status |
| --- | --- | --- | --- | --- | --- |
| R-00.1 | I-00 | Report/document inspection | 23 calls reported; inventory inconsistent; build not established | cannot identify exact incident executable | BLOCKED |
| R-01.1 | I-01 | Text comparison | nearest ancestor exclusively in F11/FD-62/plan §6; ancestor-composition wording remains in F12/FD-68 | investigate actual semantic conflict and owning-layer repair | STATIC |
| R-02.1 | I-02 | Source inspection | pre-execution locator-only cache; empty wildcard; suffix/prefix; shared covered checks | concrete mechanism defect; exact installed failure/bypass not reproduced | STATIC |
| R-03.1 | I-03 | Reported result | exact child selector Unavailable | first divergence unknown | REPORTED |
| R-04.1 | I-04 | Reported result | three-confirm internal ToolError | exception/commit state unknown | REPORTED |
| R-05.1 | I-05 | Reported size | 4–8 KB typical response | necessity/duplication/actual size unknown | REPORTED |
| R-06.1 | I-06 | Reported recovery and pointer | quoted wording; empty ranges | guidance likely unclear; whole-file valid absent exact range | REPORTED / EXPECTED |
| R-07.1 | I-07 | Report + FD-31 | stale confirmation advances revision | expected, no no-op/candidate proof yet | EXPECTED |
| R-08.1 | I-08 | Report | cross-file effects and stale refs | dependency membership unproven | REPORTED |
| R-09.1 | I-09 | Report | opaque re-establishment context IDs | full result coordinates not inspected | REPORTED |
| R-09.2 | I-09 | Report | pending-curation two refs | exact refs and inventory need reconciliation | REPORTED |

### Execution entry (copy under the relevant task for each actual probe)

- Probe ID, task, investigator, timestamp:
- Repository role / immutable public commit / sanitized executable and host identity / schema / format:
- Generic fixture or private evidence ID; sanitized pre-state and request shape:
- Generic command or sanitized native/MCP event sequence:
- Expected result and authority IDs (before run):
- Sanitized observed result, response type, generic refs, public error class, sizes and relevant state delta (exact private captures retained separately):
- Control/counterexample and comparison:
- First divergent producer (file/symbol/line; trace producer → carrier → consumer):
- Outcome: reproduced / not reproduced / expected / blocked; causal conclusion and confidence basis:
- Proposed owning correction (only when proved), alternatives rejected and why:
- Regression/acceptance proof still needed; canonical destinations and exact anchor candidates:

## 6. Canonical promotion register — investigation output, NOT approved edits

This table identifies real existing owners and **candidate search anchors**, not yet final replacement wording. Re-read each at immutable target SHA. A row is not permission to add text: prove need, check unique match and determine replace/add/delete/NO CHANGE. Do not put the raw logs, duplicate design rationale, field report's proposed APIs or new parallel task tables into the canonical corpus.

| Investigation | Existing implementation-plan owner / anchor | Governing design anchor candidates | Solution-design / mechanism anchor candidates | Promotion condition |
| --- | --- | --- | --- | --- |
| I-01 | §6.2 `Governing amendments, in order`; PY-02/03/04 | F11 `Governing applicability`; F12 `Functional Pyramid participation`; P2 L12/L13; FD-62, FD-68, FD-86, FD-87, FD-90 | TD §17, §17.2, §18; `_direct_selection` consumer mechanism | Resolve actual contradiction; replace exact stale wording and coherent derivation only, not new design section. |
| I-02 | `PUB-06 — Compact governance and end-to-end root addressing`; PY-03/04 if applicable; §6.4 external owner | FD-1/49/58/62/90; no change expected to existing authority | TD §17.1 `Shared registered-root address capability`; §22 `Host delivery`; AWB preflight separate owner | Only verified Span interface gap enters Span tasks; AWB gate correction remains external. |
| I-03 | `PUB-05 — Select status and relevant verification`; PUB-06/07A if cause | FD-25/27/28; P2 §4.1 exact current obtain | TD §17.1 and current selection/lookup/storage owner, exact anchor after trace | First divergence and residual vs already-fixed determination. |
| I-04 | `PUB-07B — Accurate write outcomes and safe bounded acceptance`; PUB-07A/06 when attributable | FD-27/31/40/46/57/60; P2 §4.2 accepted-detail recovery | TD §§12/19/20; actual receipt/transaction/encoder owner | Exact exception and commitment proof; no new error taxonomy. |
| I-05 | `PUB-04 — Bound exact result delivery`; PUB-05/06; PY-03 if selection wrong | FD-54–57, FD-74, FD-90 | TD §13, §17.1 `Functional Pyramid read API` | Demonstrated irrelevant content, repetition, incorrect selection or bounded-delivery defect; measured relevant-cost case. |
| I-06 | `PUB-09 — Public contract integration`; PUB-06 for exact admission defect | P2 §4.1 `Explicit evidence`; FD-25/59; F7/§7 | TD §§9.2/13/17.1; existing recovery producer, MCP reference and skills | Confirm current wording or range loss; correct guidance/producer only. |
| I-07 | PUB-07B / PUB-09 | FD-31 `confirm`; FD-98 | TD §§12/24.2; existing accepted effect transition/consumer | No promotion if expected; exact no-op or consumer failure must be proven. |
| I-08 | `PUB-03 — Exact complete effects`; PUB-04 if delivery; PY-03 if route | FD-18–22/89; P2 §4.3 | TD §§13/20.3–4; shared effect producer | Invalid membership/cause witness; never remove valid dependency effects. |
| I-09 | PUB-03/04/09 | FD-2/45/95–102, P2 §4.1/4.3/7 | TD §§22/26, existing context/pending producers and guidance | Real missing coordinates or guidance defect, not external assignment policy. |

### 6.1 Required exact-edit record for each promoted change

Complete the following only after the owning investigation closes. Use one record per unique target passage; multiple investigations may reference the same edit record. Use exact anchor-based replacement, not a corrective appendix that coexists with stale text.

```text
Edit ID:
Investigation IDs / proved evidence IDs:
Disposition: verified current defect | guidance correction | owner-approved authority correction
Target repo / branch / immutable base commit / blob SHA:
Target exact file and layer / exclusive owner:
Operation: REPLACE | INSERT AT UNIQUE ANCHOR | DELETE | NO CHANGE
Exact existing anchor (verbatim, include sufficient surrounding text; one match):
Exact old passage (verbatim for replacement/deletion):
Exact new passage (ready to apply; no duplicate requirement or rationale):
Authority IDs preserved / changed; owner decision reference if needed:
Downstream derived statements or duplicate passages to remove/reconcile:
Existing task IDs amended; residual task ID only if necessary:
Exact acceptance test/FA mapping and failure-before/pass-after evidence:
Independent review disposition:
```

Before approval, simulate each edit against the pinned blobs: match exactly once, validate insertion location, verify unrelated content unchanged, detect overlapping or conflicting edits, inspect cumulative diff for authority order and duplicate semantics. When later authorized to edit Git, stage coordinated changes through canonical release-branch blobs/tree, audit diff before commit, use the repository's required signed-off commit discipline and expected-head protection. No generated artifact edits, no separate branch, no release publication or live state changes. Record sanitized outcomes through the repository's existing acceptance record, not this raw ledger.

### 6.2 Proposed shape of the eventual Beta 5 addendum

Placement: after existing §6 in `docs/implementation-plans/functional-pyramid-governance-implementation-plan.md` **if** the investigation proves residual work that merits a dated addendum. Suggested title: `## 7. Addendum — field lifecycle and host-integration findings (2026-12-03)`; recheck current last section before applying. This is a planning outline, not proposed canonical wording or additional requirements.

- Brief verified field defect summary, sanitized and keyed to the original investigation/accepted findings (no raw captures).
- Existing task amendments and residual tasks only; identify the original PUB/PY owner and exact change in scope, evidence and gate. Do not reopen completed work without a verified regression; do not duplicate already-open work or call its completion established from historical CI.
- Separate repository-owner/AWB actions from Span-side work. State what evidence the Span release needs from host delivery, not adopter-specific rules or code in Span.
- Cross-reference governing in-place design edits by IDs; the plan must not re-declare product behavior.
- Exact acceptance additions or replacements under existing FA/PUB-10/PY-05 gates. Release programme record gets necessary link or decision only; no duplicate implementation register.

## 7. Investigation exit and hold points

Investigation is complete only when each SME-001–012 and DX-X01–02 is disposed, all source/probe results are recorded or explicitly blocked, root causes distinguish proven current defects from historical failures, and the approved edit manifest identifies exact necessary changes at their exclusive owners. A lack of evidence is a blocker, not evidence of conformance. A compliant observation is not an implementation task. No design or code change should be justified by an untested hypothesis, an old build, a field-report enhancement suggestion or lower-layer convenience.

Keep the existing release gates and non-waivable custody obligations: PUB-10 exact candidate, independent review, existing architecture/typing/code/test budget controls, installed non-editable journey, native host parity, external rehearsal, and separate release-owner authorization. Acceptance tests must assert current canonical behavior rather than preserving mistaken report expectations. Span lifecycle applies throughout: consult before source investigation, capture established supported conclusions, separate curation, and reconsider actual changed paths after edits. This scratch document is not a substitute for those obligations.

**Initial working status:** based on the complete field report, pinned Beta 5 plan and governing passages, and source inspection of AWB preflight. This tracked investigation document is the single shared work surface for current and follow-up sessions. No runtime reproduction, canonical amendments, retained lifecycle mutations, test execution or release acceptance performed. Exact incident build, original logs, raw payloads and receipt evidence remain open under private custody. The proposed task grouping, promotion anchors and addendum section number are working choices for reviewer verification. After investigation closure and reviewed promotion, delete this file from the canonical branch in an ordinary audited change.
