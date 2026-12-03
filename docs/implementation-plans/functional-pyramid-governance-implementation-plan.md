# Functional Pyramid governance — Beta 5 implementation plan

**Rebaseline: 2026-12-03; domain coverage and field lifecycle corrections. Status: PY-01 reopened, PY/PUB implementation and amended format transition OPEN; prior live conversion completed, S-DOC-01 partial, release acceptance OPEN.** Sole active engineering plan for Beta 5. Canonical branch: `release/1.0.0-beta5`. The November planning baseline was `da50f46b9fe0655fb1c50ca974e0ef3209021fe4`; §3C records historical candidate `77250dd` and its subsequent repairs. Current candidate identity and verification belong in acceptance.md. Supersedes prior active execution ledgers, handovers and local plans. The S-INIT/S-PUBLIC/S-VERIFY/S-FIELD tasks are complete or absorbed; §3A maps each to its current PUB/FA owner and they are not kept as parallel instructions. Prior [plan and evidence history](https://github.com/pontivus-com/span/blob/da50f46b9fe0655fb1c50ca974e0ef3209021fe4/docs/implementation-plans/functional-pyramid-governance-implementation-plan.md) is historical, not a second task authority. Preserve established evidence, accepted decisions and every still-valid acceptance obligation; if a historical case has no current owner, map it at the audit gate before accepting dependent implementation. The release record owns release tasks 14–17 and authorization.

## 1. Objective and completion

Deliver maintained, governed semantic understanding, not a source/document repository. Agent-established conclusions and concerns remain at their semantic owner with scope, exact evidence identity, declared governing applicability, curation, support and lifecycle history. Canonical source and documentation contents remain at their sources. Transient observation for fingerprinting and strict declaration metadata decoding is not ingestion. Three MCP tools only. Governing authority: G1–G8, F1–F14, L1–L17, FD-1–102, TD and scope.md. The plan implements those documents; it does not originate product design.

**Mandatory product boundary:** no source-body submission/delivery, copied governing prose or substitute governing summaries, raw logs/transcripts in semantic fields, second semantic corpus, semantic classifier or automatic judgment. Only P2-declared public collections may be independently paged. Preserve whole-document canonical authority, domain-based explicit coverage under FD-62–75/86, route/authority separation, compact governance projection, one governed installer, shared lifecycle, canonical typed carriers and TD §14 schema/format target. No private graph or content inventory, new MCP tool, compatibility bridge, alternate writer, ad-hoc DTO, parallel store, or weakened test/limit.

## 2. Baseline and work classification

November 28/29 source-content removal is a valid scope correction, not proof of ingress, persistence or total public-contract compliance. PUB-01 is owner-confirmed complete; S-INIT/S-PUBLIC/S-VERIFY/S-FIELD evidence is historical at recorded revisions and its current owners are mapped in §3A. Field acceptance items remain open, and PUB-02 is task-local complete while PUB-03–10 release acceptance remains open, including PUB-03 retention, PUB-04 ordinary and accepted/completed delivery, PUB-05 history and PUB-06 routing/arbitration. API-21/22 are only partially discharged: removed source-delivery mechanisms stay removed, surviving support admission must work.

### Verified source findings at the pinned baseline

| Finding | Producing path (under src/span/) | Consequence / owner |
| --- | --- | --- |
| ING-01 | core/schema/record_wire.py:189,1007,1455–1482; core/model/understanding.py:68–110; shell/sqlite_store/lifecycle.py:1820–1837 | Semantic strings persist as authored, legitimate carrier but not a semantic fitness check. Actual corpus contamination not established. S-DOC-01 audit and PUB-09 guidance. |
| ING-02 | core/model/repository.py:106; service/discovery/inventory.py:100–143; ports/evidence.py; shell/evidence_source.py | Transient source-content carriers and apparent orphaned delivery byte-fitting; prove actual callers before removal. PUB-04/06. |
| ING-03 | shell/store_transition_schema10.py:204–264; shell/store_transition.py:792,857–920 | Legacy schema explicitly has an excerpt column; metadata import omits it, but offline archive/raw export preserves old rows. Inspect actual artifacts and prove clean active import; preserve isolated recovery custody. S-DOC-01/PUB-07A. |
| ING-04 | shell/structural/graft.py:160–176,483–548; docs/indexing.md | Installer-managed provider writes wiring plus extraction caches and Markdown cards under external data directory; only wiring is consumed, no deep/model flags. Operational signatures/cards confirmed; no active semantic consumer identified. Retire Graft without replacement per TD §9.2/17.2. PUB-04/06/09. |
| ING-05 | shell/install/repository_backup.py:113–175; backup_io.py:111–125; shell/mcp/adapter.py:232,263,514 | Deployable backup copies full database; exceptions logged, no direct raw request logger found in inspected MCP adapter/server. Inspect persisted artifacts/logging configuration and contaminated legacy backup exposure; no inferred cleanliness. S-DOC-01/PUB-07A/PUB-09. |
| ADM-01 | service/answer.py:503–541; service/evidence.py:74–183; service/contexts.py; shell/sqlite_store/lifecycle.py:620,832,867 | Context replay re-admits present bytes; canonicalized request order differs from input-order bound; separate context/observation/membership transactions. PUB-06/07A, API-21/22. |
| DEL-01 | service/answer.py:97–129,782–944; core/model/delivery.py:30–155; core/model/answers.py:375–589 | Ordinary/audit/effect delivery incomplete; separate drop loops and missing typed selections. PUB-04. |
| VER-01 | service/answer.py:585–630; service/continuation.py:405–465 | Count-only fingerprint, stored fingerprint echoed, lost semantic scope, wrong offset arithmetic and failure family. PUB-05. |
| OWN-01 | shell/mcp/adapter.py:160–199; service/addressing.py; shell/sqlite_store/functional_pyramid.py addressed_requests DDL | Continuation uses first registered repository; origin/owner arbitration not implemented. PUB-06. |
| RET-01 | core/model/recording.py:188; shell/sqlite_store/lifecycle.py:1748; shell/sqlite_store/functional_pyramid.py:769–790 | Ordinary receipt retains coordinate presence indefinitely; installation reaper expiry-only deletion risks undisposed obligation loss. PUB-03/07A. |
| ACC-01 | shell/mcp/adapter.py:510–525; service/lifecycle.py; service/understand.py | Postcommit encoding/recovery not sufficient; nested challenge delivery missing. PUB-07B/08. |

Source inspection establishes paths and risks; executable failure-before/fix-after and actual installed state remain required. No claim that arbitrary strings prove copied content or previous green CI establishes current acceptance.

## 3. Ordered implementation tasks

### S-DOC-01 — Close governing design and public workflow

**PARTIAL audit evidence; gate OPEN.** The amended P0–P4 define the target; establish evidence for any remaining uncertainty before altering their owners or implementing speculative fixes. Audit complete request/result schema reachability, every free-text field, decoding, semantic writers, receipts, selection manifests, logs, backups, migration, index/structural provider boundary and actual installed consumers. Trace every source-body carrier and source-read caller to legitimate observation or declaration-metadata purpose. Confirm no public/retained source or canonical prose ingestion, duplicate semantic bodies in operational state or unauthorized structural corpus. Inspect actual operational stores and available sanitized request evidence read-only (captured, curated, withdrawn/historical revisions, challenges, curation, gaps, verification and provenance). Classify original semantic understanding vs copied code/document text, substitute governing summaries, logs/transcripts, inappropriate task narration, or unsupported claims; record exact affected identities and producers without raw bodies in Git. Use existing external reviewer judgment; no automatic semantic classifier. Inspect the actual installed provider cache (wiring, extraction cache and Markdown cards), native/installer logs and failure output, active SQLite including WAL as applicable, legacy schema-10 excerpt custody, raw transition export/archive and deployable repository backup. Check actual current migration input/output and verify historical body fields are not imported into active knowledge or public delivery; isolated recovery artifacts must not be promoted as clean deployable knowledge. The provider disposition is settled by the evidence below: remove Span-managed Graft, not replace it. Inspect any remaining artifacts for verified ownership, historical custody and safe retirement, not to reopen the dependency decision. If stores/request traces/provider artifacts are unavailable, identify missing evidence, obtain authorized read-only inspection before claiming corpus acceptance; static schema review is not corpus evidence. No live writes, automatic purge, historical rewrite or new retention policy. If contaminated historical records exist, owner decides correction/withdrawal and separately authorized removal consistent with history and backup duties. Establish failure-before probes for confirmed defects; distinguish confirmed, disproved and not verified. The original S-INIT/S-PUBLIC/S-VERIFY obligations are mapped to their current PUB/FA owners in §3A, not delegated to a superseded plan. Reconcile any additional local-only obligations if accessible, without reinstating illegal source delivery or reverse-impact APIs. Do not redo owner-accepted PUB-01 baseline. Record audit scope and candidate in acceptance.md. **Gate:** apply §4's task-local prerequisites and release gate. Governing contradictions, unverified consumer necessity and incompatible formats hold only their affected implementation. Confirmed independent corrections may proceed with their existing failure-before/architecture gates while other audit work continues. Missing operational evidence, unresolved contamination or unverified retirement remains an OPEN release blocker; owner acknowledgment cannot waive it. Release requires actual inspection and satisfactory disposition of the installed candidate/adopter corpus and artifacts in acceptance scope, with verified clean active/deployable state and isolated authorized recovery custody. No dependent code for unresolved design questions.

**Readiness closure (IR-01–07):** The design-side review resolves exact consumer-purpose/parent permissions in P2 §4.1, effect qualification/offset rules in FD-55, minimum accepted envelope in P2 §4.2/FD-57, canonical admission equivalence in FD-2/TD §§9.2/17.1, and layer placement at the owners. Source evidence: answer.py:843–870 generates bare understanding-ID omission references only while dropping conclusions; answer.py:585–630 creates the independent history token; no unaffected inventory producer in service/effects.py or service/reconsider.py. Do not build those redundant delivery paths. Validate the closed P2 allowlist against actual installed agent lifecycle consumers, including which initial primary fact and recovery coordinate each collection serves. Test exact family/parent permission and rejection of every disallowed combination; no public collection solely because it exists in a retained model. If a genuinely required field is absent or a retained field lacks a consumer, correct P2 and derive P3/P4 before affected work. No runtime metadata registry, generalized inventory or new selector.

For IR-05, inspect the actual 16/2 candidate DDL and canonical JSON against the finalized design, including the existing admission_context_id column, current context outcome absence, delivery binding variants and receipt identity. Implement the complete target and exact input/output fixtures under TD §14. Actual preview store compatibility and any additional conversion remain operational acceptance obligations. No speculative version bump or same-version silent conversion.

For IR-06, the operational artifact inspection below confirms source-bearing provider artifacts and historical excerpts. Inspect the remaining actual request/corpus, backup, logs and migration artifacts as specified above. If any producer persists prohibited material, identify exact path, necessary legitimate function and root-cause change; settle its P4 mechanism and add executable task/acceptance at existing owner before implementation. No automatic content classifier or blanket provider rewrite. Verify the governed one-command administrative boundary, metadata publication/revision failure, authority ownership and semantic effect completion; check all derived guides for retired manual/materialise-only setup. Retain the still-valid FD/FA-13,23,31,33,43,67–72 obligations; the active public projection and bounds are owned by P2 §4.1, FD-54–57/74 and PUB-04/06. Owner confirms remaining evidence-backed design choices; unresolved ones hold affected tasks. Record findings in acceptance.md, not another plan.

**S-DOC-01 operational evidence (2026-11-29, connected workspace; source HEAD `0deab0f9a2164e9bbe20c97334718696da67a4d9`):** Installed receipt reports packaged Beta 5 at `fd571b4a9fc2d28dc4e9177537a590e5ab7490b1`, both repository schema versions 15 and installation schema 1 (receipt lines 78550, 78562, 78640–78653); this is historical receipt evidence, not a query of live schema. Actual structural cache wiring for both registered repositories contains non-null source-signature fields; generated cards contain source declarations, including defaults and type annotations. The two wiring files total 112,200,840 bytes (metadata and source signatures, not all copied source). Actual historical November 3 raw exports in both repositories have an `excerpt` column and nonempty values in each of ten examined observation rows; later exports from Nov 24 report 14→15 and 12→15 transitions. These are recovery artifacts, not proof of active excerpt persistence. Archived conclusion sample (11 rows, 4 distinct understanding identities, first export segment) contains investigator statements; the sample cannot certify the corpus. The installed receipt contains duplicated `dependent_effects`/context arrays across accepted participation histories; `governed.py:651,709–713` persists the entire returned result and repeats it per member. No conclusion-body copy was established in that receipt sample. Active semantic corpus, actual present schema/preview 16/2 stores, complete exports/logs/backups, installed consumer execution and failure-before tests remain OPEN. Do not infer cleanliness or incompatibility from historical receipt alone.

**Evidence-backed root corrections:** (1) retire Span-managed structural navigation/indexer under PUB-06 at F6/P2/TD; direct inspection of pinned context.py:119–128,150–218,274–321 shows graph is merely carried in runtime and required at provisioning, never consumed by semantic service construction. Workspace source-wide searches find locate/neighbors definitions and exports only, no production invocation; readiness.py:1306–1318 probes cache presence, not semantic readiness. No substitute index or filter-only correction. (2) PUB-07A/07B remove full participation result copies from administrative receipts (the retired S-INIT-02 receipt obligation) and preserve only verified canonical selector/provenance, including correct postcommit recovery. (3) PUB-04 trace/remove orphan source-content fitter/read_evidence path; preserve legitimate transient read_exact and complete reference inventory. (4) actual preview/archive compatibility and the amended format transition remain deployment gates under PUB-07A; the November 30 conversion is prior-format evidence only. Historical excerpt cleanup/retirement requires separately authorized recovery custody decision; no destructive work here. Record sanitized findings in acceptance.md.

## 3A. Retired tasks and field findings — 2026-11-30

The S-INIT, S-PUBLIC, S-VERIFY and S-FIELD tasks were complete or absorbed by
the PUB owners below. They are not active implementation tasks and are not kept
as parallel instructions. Their verified evidence remains in the pinned
historical plan and the [FA matrix](../functional-acceptance.md);
[acceptance.md](../acceptance.md) records the wider candidate/S-DOC-01
evidence. No obligation below is waived.

| Retired task | Disposition | Current owner |
| --- | --- | --- |
| S-INIT-01 | Complete: single strict classification ingress and derivation (`shell/install/arguments.py`, `shell/install/governed.py`) | FA-68/69 |
| S-INIT-02 | Complete: governed install, provider retirement at `0f3096c1`, administrative receipt correction | PUB-06 / PUB-07A; FA-70 |
| S-INIT-03 | Complete: participation establish/verify/report (`governed.py::establish`) | PUB-06 / PUB-07A; FA-69 |
| S-PUBLIC-01 | Absorbed: FD-88B public projection | PUB-02 / PUB-06 |
| S-PUBLIC-02 | Absorbed: FD-88C directory continuation | PUB-06; FA-72 |
| S-VERIFY-01 | Absorbed: guidance and FA reconciliation | PUB-09 |
| S-VERIFY-02 | Absorbed: installed end-to-end acceptance | PUB-10 |
| S-VERIFY-03 | Absorbed: full exact-candidate closeout | PUB-10 |
| S-FIELD-01 | Verified at `49f43b8`; exact validator is the production path | PUB-06; FA-68/69 |
| S-FIELD-02 | Implemented in candidate; recovery/restore acceptance | PUB-06 / PUB-07A; FA-70 |
| S-FIELD-03 | Implemented in candidate; readiness projection acceptance | PUB-06 / PUB-09; FA-70 |
| S-FIELD-04 | Absorbed: exact-candidate acceptance closeout | PUB-10 |
| S-FIELD-05 | Implemented in candidate; installed identity acceptance | PUB-10; FA-73 |
| S-FIELD-06 | Implemented in candidate; host reachability acceptance | PUB-10; FA-74 |
| S-FIELD-07 | Implemented in candidate; invocation/output acceptance | PUB-06 / PUB-09; FA-75 |

**Field findings (evidence, not tasks).** S-FIELD-01 is verified at
`49f43b8` (CI 45922217648); the exact-locator validator
(`service/administration.py::validate_authority_configuration`,
`shell/install/preflight.py::validate_authority_files`) is the production
path. S-FIELD-02/03/05/06/07 are implemented in the accumulated candidate and
are acceptance items. S-FIELD-04 is absorbed by PUB-10. Recorded runs and
sanitized results remain in the pinned historical plan and the FA case rows.

| Finding | Current owner | Acceptance |
| --- | --- | --- |
| FIELD-01 valid authority above the evidence page | PUB-06 / exact validator | FA-68/69 |
| FIELD-02 orphaned generated declarations, incomplete restore | PUB-06 / PUB-07A | FA-70 |
| FIELD-03 misleading activation guidance | PUB-06 / PUB-09 | FA-70 |
| F-01 continuous recovery isolation | PUB-07A | FA-70 |
| F-02 complete logical state proof | PUB-07A | FA-70 |
| F-03 exact affected scope | PUB-07A | FA-70 |
| F-04 finalized receipt agreement | PUB-06 / PUB-09 | FA-70 |
| F-05 per-instance membership observation | PUB-06 | FA-70 |
| F-06 durable interruption coverage | PUB-07A / PUB-10 | FA-70 |
| FIELD-04 installed build identity | PUB-07A / PUB-10 | FA-73 |
| FIELD-05 host reachability | PUB-10 | FA-74 |
| FIELD-06 invocation conflict | PUB-06 / PUB-09 | FA-75 |
| FIELD-07 administrative diagnostic leakage | PUB-09 | FA-71/75 |

Source-inspection findings at the field baseline remain risk evidence; they
are not current implementation instructions. Exact current behavior is in the
canonical code and the acceptance record.

## 3B. Public lifecycle boundary remediation — 2026-11-27

The following register retains original findings and authority traceability; source locations are original investigation coordinates, not target implementation. Amended tasks below supersede earlier incremental instructions and conflicting status reports.

### Anti-patterns

AP-01 over-fetch; AP-02 under-fetch; AP-03 private representation leakage;
AP-04 scope expansion; AP-05 duplication; AP-06 consumer reconstruction;
AP-07 unrecoverable truncation; AP-08 primary outcome displaced; AP-09
unbounded auxiliary growth; AP-10 ambiguous/misleading lifecycle outcome;
AP-11 private diagnostic leakage; AP-12 inconsistent lifecycle guarantees.
Apply these criteria transitively to all public request/result branches,
including errors, audit retrieval and installed delivery.

### Finding register and target correction

Paths below are under `src/span/` at the pinned baseline. The first 22 rows
consolidate the public-boundary investigation; API-23 is the new field report.

| ID / AP | Source evidence and producer | Required outcome / solution direction | Acceptance discriminator |
| --- | --- | --- | --- |
| API-01 / 01,03,09 | core/model/functional_pyramid.py:276–291,469–494; service/functional_pyramid.py:351–370 | Status returns participation, identity/version, health, member IDs and actionable findings, not declaration inventory. Retain source refs in internal state and justified audit. | Vary declaration count without unrelated status growth. |
| API-02 / 01,05 | service/functional_pyramid.py:644–693 | Candidate returns action, observed target/version, readiness and findings; no echoed resolved declaration collection or commit token. | Valid/invalid and stale multi-member candidates. |
| API-03 / 01,05,10 | service/functional_pyramid.py:1448–1463 | Accepted action, receipt, participation effects and recoverable dependent obligations; no complete member inventory. Preserve replay. | All actions, exact replay and effects. |
| API-04 / 07,09,12 | shell/mcp/adapter.py:397–450 | Bound installation-scoped results using existing delivery semantics; never lose committed identity or unresolved findings. | Large status/candidate/receipt/effects. |
| API-05 / 01,04,09 | service/surface_status.py:25–108; service/answer.py:99–170 | Status scoped to selected subject; exact selectors do not carry unrelated recursive status. Preserve truthful distribution and actionable pending/stale refs. | Unrelated descendant/sibling growth. |
| API-06 / 01,09 | service/answer.py:589–609 | Relevant verification evidence rather than all history; preserve conflicting failures, scope, time, outcome, limitations and qualification; history recoverable. | Repeated runs, distinct scenarios, later failure. |
| API-07 / 08 | service/answer.py:1008–1105 | Primary result before auxiliary data; page necessary remainder without losing mandatory qualification. | Large auxiliary payload cannot evict primary answer. |
| API-08 / 07,12 | service/answer.py:1022–1072 | Embedded multi-path governance continuation recovers exact original selection, not guessed directories. | Multi-path selection, deterministic complete paging. |
| API-09 / 04,07,09 | service/answer.py:611–701 | Exact historical retrieval bounded and pinned; distinguish later challenge events/live qualification. | Large history and later mutations. |
| API-10 / 03,05 | core/model/understanding.py:62–104,299–308; core/model/support.py:82–139 | Audit returns exact semantic content/withdrawal, evidence, premise/governing references and provenance, not stored content/support dependency unions. | Historical semantic equivalence and no transitive private type. |
| API-11 / 01,04 | service/lifecycle.py:823–898 | Qualify affected knowledge, separately identify dependent obligations; do not return entire owner state. | Narrow update in broad surface. |
| API-12 / 02,06,10 | core/model/outcomes.py:27–38; L17 | Explicit revision-bound CAPTURED/CURATED independent of support, with withdrawal distinct. | Create/correct/confirm/curate/withdraw/replay. |
| API-13 / 02,06,10 | core/model/outcomes.py:27–38; core/model/understanding.py:270–295 | Exact accepted challenge revision/disposition and remaining question; no inference from acceptance. | Resolved/unresolved/batched dispositions. |
| API-14 / 12 | service/lifecycle.py:201–246; ports/lifecycle.py:284–320; shell/sqlite_store/lifecycle.py:361–436; core/model/recording.py:76–111 | Surface write atomic request receipt and CAS/replay under L4; existing content idempotence is insufficient. No artificial investigation context. | Retry after intervening update, conflict, atomic crash/concurrency. |
| API-15 / 01,03,09 | core/model/answers.py:298–315; service/effects.py:412–448 | Change qualification uses public causes/evidence, exact revision/version and reasons, not full SupportEvaluation. | Direct/indirect/forced/non-current/unavailable. |
| API-16 / 02,07 | service/effects.py:300–410 | Complete discoverability of affected obligations independently of delivery bounds, including per-repo context and accepted effects on replay. | Deep/branching/cyclic cross-repo graph, all refs recoverable. |
| API-17 / 02,06 | service/reconsider.py:110–136; lifecycle §4.3 | Challenge returns exact disputed prior statements and evidence, challenge coordinates and context. | Older and multiple target revisions. |
| API-18 / 03,12 | core/model/support.py:36–80,178–272; core/model/functional_pyramid.py:751–760 | Correct existing qualification projection: DependencyFinding currently embeds internal SupportDependency even in compact results. Semantic causes and evidence/premise/governing coordinates only; all non-current causes retained. | Generated schema and installed wire across every nested consumer. |
| API-19 / 04,06,10 | service/lifecycle.py:858–898 | Return exact accepted effects rather than snapshot membership; semantic_effects computed then not used for normal updates. | One of two revisions, gap-only/no-op, confirm, withdraw, curate. |
| API-20 / 04,10 | service/effects.py:300–432 | Track change reasons per exact revision, separately aggregate surface reasons; no reason bleed. | Direct-only and indirect-only in one surface; true multi-reason case. |
| API-21 / 04,07,12 | service/answer.py:_with_admission; service/evidence.py:admit; service/continuation.py | Bind the exact selected source references and ranges as support at issuance; later context extensions must not alter the binding. There is no source-content continuation. | Reverse order, later context extension, source drift invalidating support currency. Source-content continuation removed; exact admission binding, replay and atomicity OPEN (PUB-06/PUB-07A). |
| API-22 / 01,07,08,09 | service/answer.py; service/evidence.py | Source content and line paging discharged by removal; explicit, bounded, recoverable admission outcomes OPEN (PUB-04/06/07A). No duplicate omission inventory or lost accepted context. | Large batch, failure/range metadata, explicit omission. No acceptance case for an oversized source line. |
| API-23 / 02,04,06,10 | service/functional_pyramid.py:404–449; shell/functional_pyramid.py:66–73; core/model/functional_pyramid.py:517–529,620–675; shell/mcp/adapter.py:60–99,397–450 | Correct directory address ownership before participation; FD-62/88C and TD §17.1. Same exact applicable governance and parent-root public locations via either address; directly usable in ordinary lifecycle; no namespace discovery preflight. | Nested registered roots, direct/parent-relative equivalence, explicit non-ACTIVE and ambiguous/unavailable cases, stable pages and no leak. |

### API-23 field evidence and decision

Owner-reported installed runtime (not independently reproduced): equivalent
parent-relative and member-relative directory selections returned different
governance sets (7 versus 47 and 74 placements). The pinned service passed
the supplied repository ID to participation and resolution without first
establishing canonical ownership. This established a separate addressing
defect, not the correctness of either authority set.

The November 27 decision is implemented by FD-62/88C and TD §17.1 at
PUB-06's existing registered-root owner. The December 3 domain-coverage
decision (§6) independently corrects applicability. Verify exact equivalent
owner selection, qualified public coordinates and complete coverage; do not
treat any historical document count as expected authority.

### Canonical traceability and execution gates

The following cross-reference is exhaustive for the session register. P2 is
lifecycle-contract.md; P3 is functional-design.md; P4 is technical-design.md.
Acceptance references are existing FA cases as amended in P3 §15, not
claims of already passing tests.

| Finding | P2 owner | P3 owner | P4 owner | Task / acceptance |
| --- | --- | --- | --- | --- |
| API-01 | §4.1 status | FD-83,88B | §§17.1,20.1 | PUB-06 / FA-01,36,71 |
| API-02 | §4.1 candidate | FD-84,88B | §§17.1,20.1 | PUB-06 / FA-02,71 |
| API-03 | §4.2 FP acceptance | FD-85,93 | §§19,20.4 | PUB-06 / FA-03,04,38,41 |
| API-04 | §4.1 continuation | FD-54–57 | §§13,17.1,20 | PUB-04,06 / FA-71,72 |
| API-05 | §4.1 status | FD-23,28,101 | §§11,24.1 | PUB-05 / FA-28,48,51 |
| API-06 | §4.2 verification scope, §4.1 | FD-28,29,55 | §§11,13 | PUB-05 / FA-28,66 |
| API-07 | §4.1 continuation | FD-29,54–57 | §§11,13 | PUB-04 / FA-28,72 |
| API-08 | §4.1 embedded orientation | FD-55,62,69,88C,90 | §§13,17.1,20.1 | PUB-04 / FA-10,14,72 |
| API-09 | §4.2 snapshot/receipt audit | FD-28,55 | §§11–13 | PUB-02,04 / FA-28,66,72 |
| API-10 | §4.2 audit basis/snapshot | FD-16,28 | §§9.2,11 | PUB-02 / FA-28,71 |
| API-11 | §4.2 acceptance | FD-37,60 | §§12,20.2 | PUB-07A/07B / FA-45,47,66 |
| API-12 | §4.2 accepted maturity | FD-60,95–98 | §§12,23–24 | PUB-07A/07B / FA-47,50,53–59 |
| API-13 | §4.2 accepted disposition | FD-37 | §12 | PUB-07A/07B / FA-62,66 |
| API-14 | §4.2 surface/receipt | FD-2–4,46–48 | §§12,14,25 | PUB-07A/07B / FA-28,66 |
| API-15 | §§4.2–4.3 qualification | FD-16,20 | §§9.2,20.3 | PUB-02 / FA-24,38,71 |
| API-16 | §§4.1,4.3 complete effects | FD-19–22,55,85,89 | §§13,20.3–4 | PUB-03,04 / FA-24,25,38,41 |
| API-17 | §4.3 challenge | FD-37 | §§11,12 | PUB-08 / FA-62,66 |
| API-18 | §4.2 public support | FD-16,27 | §§9,9.2,11 | PUB-02 / FA-65,66,71 |
| API-19 | §4.2 exact effects | FD-37,60 | §§12,24.2 | PUB-07A/07B / FA-47,53–59,66 |
| API-20 | §4.3 per-ref reasons | FD-20–21 | §§11,20.3 | PUB-03 / FA-24,25,38 |
| API-21 | §4.1 evidence support binding (continuation removed 2026-11-28) | FD-2,55,59 | §§9.2,13 | PUB-06,07A / FA-28,66,72 |
| API-22 | §4.1 admission outcomes (no source-content pages) | FD-29,54–57 | §§9.2,13 | PUB-04,06,07A / FA-28,72 |
| API-23 | §4.1 directory/location | FD-62,74,88B–C | §§17,17.1,20.1 | PUB-06 / FA-09,10,14,16,72 |

### Ordered implementation tasks and effective execution state

**PUB-01 — Executable baseline and conformance preflight: OWNER-CONFIRMED COMPLETE.** Preserve prior evidence and owner disposition; no repeated baseline campaign. Actual failure-before probes and exact-candidate acceptance remain required.

**PUB-02 — Public support and immutable audit (API-09/10/15/18): TASK-LOCAL COMPLETE.** For each confirmed consumer boundary, verify and finish exact public projections at existing support, understanding and verification owners. Share immutable canonical recorded fact components, not raw persistence aggregates. Preserve exact revision/version/withdrawal, basis, source/discovery observation references, authority applicability, premise/route coordinates, curation, run/challenge provenance and live qualification as distinct facts. No private SupportDependency or copied governing prose in recursive public results; no second snapshot or semantic writer. Compare all existing support variants and historical audit against canonical facts, including later changes, missing records, independent qualification and immutable accepted detail. Gate: exact audit equivalence and recursive generated schema/real wire evidence (FA-28/24/38/65/66/71).

**Detailed gate:** Preserve the original architecture gate I-01/04/06/15/18/43. Pure shared verification/challenge fact components and typed support projection, exact observation time/ranges, all five dependency kinds, mixed-loss precedence, unavailable basis, historical withdrawals and version-as-of curations/targeted challenges. Explicitly reject transitive DependencyFinding/SupportDependency, AuthorityBinding, FunctionalRouteIdentity and stored revision bodies in recursive public schemas. Pure projection tests use supplied facts without filesystem/SQL fixtures; no transport stripping or copied governing authority.

**PUB-03 — Exact complete effects (API-16/20): OPEN.** Keep shared traversal and premise closure, exact per-ref causes rather than surface reason bleed; compute complete affected membership before fitting and before issuing contexts; interrupted traversal is Unavailable, not partial success. Preserve accepted replacement lineage, exact successor/disposition and original per-ref reasons. Re-qualify pinned refs only, same position for ChangedConclusion/EffectDisposition with indivisible complete live qualification (FD-55), context per actionable repository. No unaffected inventory; retain exact considered/affected surfaces and causes. Investigate disputed field effect membership using exact revision support/premise/containment witnesses and independent reachability across historical and current reverse edges; test related pre-existing stale vs unrelated stale current revisions and containment-only surface. Prove any first divergence before changing membership. Preserve genuine inherited actionable obligations. Integrate PY-03 coverage-only, authority-content and member-availability effect tests. Normalize existing changed paths and exact declared-surface boundaries once at the shared effect-root owner (`_change_roots`/`_repository_root_scopes`): the registered root `.` is whole owned extent, not a literal locator prefix; declared SERVICE/DOMAIN boundaries and symbol owners must reach dependency discovery, not only context issuance. Use the existing qualified containment algebra and source/discovery/authority indexes for the exact changed extent, including retained evidence when source bytes are unavailable; distinguish scope intersection from exact locator lookup. Do not widen a parent-owned change into an independently registered child. Preserve historical reverse edges and current revision selection; if required dependency membership cannot be established, use the existing complete-or-Unavailable contract. Complete disposition-aware retention in ordinary and installation namespaces: service obtains exact expired candidates, evaluates shared support/disposition under existing transaction-bound owners, shell deletes only approved identities after recheck. Retain outstanding or unverifiable effects and exact accepted receipts needed by pending governed administrative handoff beyond expiry (FD-43); reap only elapsed window, verified no outstanding effects and no unresolved pending owner. Observe pending identity under TD §13 transaction/recheck; finalized provenance is not a pin. Context expiry removes membership only. Reconcile index/cursor/receipt retention. No expiry-only installation deletion or indefinite coordinate-presence proxy; no duplicate evaluator. Gate: complete branching/deep/cyclic cross-repo effects, distinct per-ref reasons, successor/current/noncurrent/unavailable/withdrawn dispositions, restart, expiry before/after settlement, fault/concurrent reaping, accepted pending with zero effects after expiry, missing/unreadable pending evidence, finalization race, finalized disposed expiry with valid provenance, finalized outstanding retention and no duplicate retry; FA-24/25/38/41/70.

**Detailed gate:** Preserve I-01/13/15/28/30/48: pure frontier/visited/reason decisions, direct seed reached as indirect dependent, genuine multi-reason ref, containment-only entry, legacy unknown cause, injected interruption before/during traversal and precommit participation failure. No context issuance on interrupted traversal; preview writes neither contexts nor delivery state. One traversal/projector for ordinary, participation, record effects and preview.

**PUB-07A — Canonical persisted contract and transaction prerequisites: OPEN.** Include the retired S-INIT-02 administrative receipt conversion/custody obligation: canonical receipt selector/provenance under TD §17.2, including finalized legitimately expired receipt with independent acceptance/disposition proof; unresolved pending/unknown history holds conversion. The retired S-FIELD-02/03 installer restore, recovery isolation, durable interruption and scoped abandonment acceptance remains with this owner under FA-70 (F-01–F-06). No duplicate rendered result histories or unverified loss. The prior live 16/2 coordinated cutover was completed: at `2026-11-30T02:12:39Z` the two live repositories reached schema 16 and the installation store schema 2, all three carrying `beta5-pub-contract-v1`, and `install.json` was converted to selector-only receipts. The live host venv was reinstalled from the working tree first, because the previous installed artifact was `TARGET_SCHEMA = 15` with no schema-15 reader. Complete the amended schema 16/2 format transition under TD §§12–14/19/21, including explicit retirement of prior-format pure-read selections/cursors on the staged copy only, preservation of accepted and completed-change bindings/positions/cursors, and `beta5-domain-coverage-v1` from the verified prior `beta5-pub-contract-v1` format. Preserve ordinary/installation receipt exact accepted facts, shared canonical selection branches and typed positions, admission binding and origin/owner arbitration prerequisites. Preserve supported historical identity and accepted effects; explicit unavailable for unrepresentable historical detail, never fabricate. Historical rendered copies may still carry removed `members`/`SupportEvaluation`; read only the immutable facts that prove the selector and accept exact retained effect refs, never reconstruct removed fields. Extend the existing `shell/store_transition.py` inspection, manifest, artifact ownership and transition predicates under TD §14 (same-schema format identity, coordinated recovery and mixed-state refusal); no parallel store or runtime compatibility grammar. Implement the complete target and verify the existing offline transition using isolated fixtures under TD §14's owner-directed separation. Distinguish the completed format from incompatible existing 16/2 previews; actual preview/archive compatibility and any additional authorized conversion remain deployment gates. Existing schema numbers do not establish compatibility. Install-main + attached owning repository transaction, no nested competing BEGIN IMMEDIATE. Gate: migration preservation of supported schema histories, prior 16/2 transition artifacts retained across the new 16/2 cutover, same-schema partial-publication restart and rollback/fault injection, CAS/replay/concurrency, cold activation, exact receipt/context identities, schema/typing and historical equivalence. PUB-02/03 pure facts/effect rules precede dependent cutover; implementation can proceed as one integrated increment.

**Detailed gate:** Preserve I-01/04/07/08/11/13/15/18/21/39/41/44. Test every supported source schema and installation 1→2, existing 16/2 candidate exact replay or approved offline conversion, refusal of incompatible candidate shapes before runtime, exact historical key/digest and accepted effect or HistoricalAcceptanceDetailUnavailable, original origin = canonical owner for pre-addressing records, no invented aliases. Check exact historical administrative conversion for retained, expired/disposed, missing pending and unknown-disposition receipt cases; interrupted atomic publication and preservation of sole surviving evidence. Check offline metadata-only source observation import, isolated archive/export and deployable backup custody; no legacy body becomes active. All affected persisted-carrier work is one integrated cutover, no incompatible committed runtime, SQL in service, shell semantic callback or nested independent writer.

**PUB-04 — Bound exact result delivery (API-04/07–09/16/21/22): OPEN.** Retire orphan `service/discovery/inventory.py::_read_units_within_bytes` and its export/unused `read_evidence` after reachability confirmation; keep `enumerate_target_inventory` and exact transient `read_exact` for support and administrative validation. Coordinate with the completed provider retirement for unused locate/neighbors/navigation models/ports/exports/codecs and provider-specific tests; preserve shared evidence/containment primitives and all legal lifecycle behavior. Complete core/model/answers.py, delivery.py, core/paging.py, service/continuation.py and existing persistence/encoder owners per P2 §4.1, FD-54–57 and TD §13. After the applicable S-DOC-01 consumer necessity check, establish full selection independent of response bounds; implement only P2 §4.1's closed consumer-purpose/family/parent allowlist. No generalized field inventory or recursive paging. Ordinary Answer/Gap, ambiguity, embedded governance, snapshot/receipt audit, governance status/candidate/receipt, accepted results and completed Changed/Challenged delivery use one typed selection/position/fitting mechanism; integrate PUB-05/06/07B/08. Initial minimum subject/classification/support/receipt/context and primary content first. All selected semantic items recoverable, nested canonical parents, deterministic complete order, constant omission metadata, no overlap/no progress, final cursor absent. Do not page admission outcomes or source content; admission metadata must fit before new binding, explicit narrower selection where necessary. Pure-read fingerprint includes exact selector, scope, version, ordered coordinates and semantic state (not clock); reject changed pure reads. Effect positions retain immutable selected membership and re-qualify whole live qualification at same owning position, including refreshed usable contexts and disposition; no nested mutable qualification positions. If indivisible unit too large, FD-57 names exact blocked coordinate and recovery, does not advance or dispose. No new traversal/restart token. Receipt recovery after manifest loss for accepted writes. Include PY-03 grouped unique-document projection in the existing placement collection; compare independently expected authority and complete reassembly. Measure equivalent correct mono/nested selections: canonical encoded text (existing bound), structured channel, full transport bytes, host model-visible content/tokens and repeated requests; distinguish owner-classification inflation, host alias repeats, duplicate presentation and legitimate coverage. MCP publishes text and structured representations of one canonical payload; preserve required consumer compatibility and do not treat full envelope bytes as the existing text-bound measurement. Correct only proved excess at its owner; no opt-out or raised limit. Replace pending-curation oversized-unit recovery that recommends increasing the response budget with the actual delivery limitation and supported recovery, preserving exact membership and no advancement. Persist only reference identities/coordinates, no copied semantic text or source bodies. Remove _fit_answer/_fit_gap/_fit_functional_pyramid/_replace_answer, bare Answer.references omission inventory, orphan Changed.unaffected, separate history binding/token and superseded history fitting as replaced; trace internal EvidenceUnit, EvidenceInventoryPage, read_evidence, _read_units_within_bytes, EvidenceLineRange and codecs, remove orphaned content-delivery mechanisms without removing legitimate observation/declaration reads. Gate: exact reassembly against canonical full selection across every P2-declared collection (including nested verification/challenge/support/effect/embedded governance), actual encoded size both MCP channels, large/indivisible units, unchanged replay/restart, stale pure state, changed effect qualification, lost accepted delivery, no forbidden content; FA-10/14/24/28/66/71/72.

**Detailed gate:** Preserve I-01/02/04/13/15/16/18/21/28/35/36/39. Test forged/missing/wrong cursor, every permitted and disallowed family/collection/parent, variant switches and growing/shrinking/reordered qualification at effect offset, oversized whole qualifier without progress, prior issued position reuse, pure read expiry vs retained effect obligation, unchanged complete-record round trip, single run with many observations/limitations and single challenge with many targets/dispositions, constant omission size, pure preview no writes, exact byte parity; accepted manifest receipt pointer only. Member declaration evidence only in immutable receipt, not unrelated status/candidate inventory. Test concurrent disposition/reaping under locked typed capabilities.

**PUB-05 — Select status and relevant verification (API-05/06): OPEN.** service/surface_status.py, answer.py and shared delivery owner. Report exact selected population, not unrelated descendant/owner inventory. Preserve relevant verification selection by semantic scope/scenario, conflicts/failures/limitations and applicable support. Replace locator/count fingerprint; independently recompute exact ordered verification membership and semantic-state fingerprint, retain original selector/scope. Shared position fitting uses remaining suffix, count=actual delivered length, next offset advances and final token absent; ordinary unavailable, not FunctionalPyramidUnavailable. No history-only second fitter. Correct the demonstrated exact-selection producer in `AnswerService._obtain`: the exact identity path must not enumerate unrelated understandings. In `_question_result`, evaluate verification only for a result family that consumes it; the Gap branch must not perform and discard verification/history. Preserve the shared status/support, exact scope and Answer verification owners. Correct `AnswerService._source_pointers` and its shared scope/locator selection at the producing owner: `_surface_paths` supplies declared boundary paths, not necessarily concrete source locators (P2 §4.1). Reuse existing containment/source capabilities; do not enumerate directories or guess ranges to manufacture pointers. Preserve exact admission scope independently (PUB-06). Test concrete FILE/SYMBOL and declared file/directory boundary controls, empty pointers where no concrete source is identified, and exact selection with unrelated inventory failure, exact and surface Gap with failing verification inventory, Answer with required verification failure, and missing/foreign/current/captured/curated/noncurrent controls. Compare original incident if exact identity/state evidence is obtainable; no presumed second backend or fallback selector. Gate: owner/surface/understanding scope, irrelevant growth, later failures, same-cardinality replacement, changed qualification, clock-only variation, multi-page last item/restart, primary-complete Answer retains its single enclosing continuation when only history remains; FA-28/48/51/66/72.

**Detailed gate:** Preserve I-01/04/12/15/18/42/43: exact StatusSubject for surface/question/understanding; boundary and immediate child summaries only for ordinary surface obtain; FD-28 latest recorded plus latest CURRENT per outcome, ties, earlier CURRENT FAIL vs later stale/unavailable PASS, narrower/wider complete run scope, empty exact selection. Pure selection/count/order over supplied facts; no SQL/transport filtering or duplicate evaluator.

**PUB-06 — Compact governance and end-to-end root addressing (API-01–04/21–23): OPEN.** With the completed provider retirement, keep the unused structural provider out of raw RepositoryRuntime/ServiceContext; retain filesystem evidence, canonical root and installation/owner resolution, no alternative provider or duplicate resolver. Preserve compact public governance outcome and internal route/authority identity under PY-03; the grouped canonical document/coverage projection changes in place. Verify native host completed orientation and registered-root parity using actual events/results; OpenCode V2 documents completed/error distinction and completed result at `execute.after`, but actual installed MCP result delivery/consumer shape must be verified; do not add a Span permission carrier or embed external host authorization. External host defect correction is §6.4. Use one registered-root capability; address before participation, unique deepest owner, outermost parent-root public coordinates with unrelated roots qualified; declared semantic IDs never interpreted as paths, identity/context-bound owner not rerouted, mixed owner write rejects. Correct the unconditional all-root resolution in `FilesystemRegisteredRoots.resolve` and `FunctionalPyramidService._root_coordinates` under FD-1/62 and TD §17.1: unrelated unresolvable roots must not defeat ownership or route evaluation when irrelevance can be established; required or indeterminate bindings remain explicit, never guessed or silently skipped. The retired S-FIELD-03 F-04/F-05 finalized-receipt agreement and per-instance membership acceptance remains with this owner under FA-70. Resolve durable selection owner before opening repository context; remove registered[0] fallback. Preserve original address and pretranslation canonical request digest (TD §§9.2/17.1), not raw-wire ordering for admission; lookup addressed_requests before new translation; atomically reserve origin and owner within existing installation/attached owner transaction for direct/addressed contention; index points to canonical context/receipt, not second digest/writer. Exact admission: canonical request selection and bounded decisions agree; bind immutable ordered outcomes and observation/range/digest identities with context/index atomically; equivalent retry recovers original outcomes before new routing/observation, later context extension independent, source drift changes currency only. Stage metadata and outcomes without mutation, commit via PUB-07A context transaction; no admission manifest. Preflight admission metadata and minimum initial result, distinguish new refusal from retained binding whose current Answer/Gap cannot fit. Test canonical order/range duplicates, distinct range/whole-file requests and origin/scope conflicts, immutable admitted/already-admitted/omitted/failure outcomes, expired retained context, growth/shrink of enclosing result and retry after blocker resolution. No re-admission or renewed expiry. Use same path ownership in hooks, record, verification and reconsider; deleted change paths use nearest existing ancestor per TD. Gate: parent/member equivalent root/nested/sibling/unrelated/ambiguous/non-ACTIVE results, required or potentially owning unresolvable root versus demonstrably unrelated root failure, stable pages, original-owner replay after registry change, concurrent direct/addressed write/admission, reversed/deduplicated equivalent selection, drift, interruptions, scope conflicts, context-bound and declared semantic IDs, installed host parity; FA-01–04/09/10/14/16/28/36/66/71/72.

**Detailed gate:** Preserve I-01/07/13/15/17/18/28/39/48. Test three nested roots, prefix-lookalikes, equal-root ambiguity, unavailable root, escape/symlink, symbol suffix, parent/child alias conflict, other-instance/EXCLUDED/UNCONFIGURED child. Member root '.' becomes parent prefix; direct document/scope references, shared ancestors, sibling/unrelated tree and embedded views recover exact complete coordinates. Installed parent obtain→native read/admit→child record→parent edit/reconsider→child receipt; no consumer rewrite. Vary declaration inventory, keep compact status/candidate/record independent of it. Pure root selection, port faults and direct/addressed arbitration; no FP-dependent generic routing.

**PUB-07B — Accurate write outcomes and safe bounded acceptance (API-11–14/19): OPEN.** Existing lifecycle/recording/receipt/transaction owners for all semantic, verification, surface, challenge and installation writes. Exact accepted revision/curation maturity/disposition/surface/participation effect, not owner snapshot; immutable facts and CAS, no fabricated context for surface. Preflight minimum safe acceptance envelope with canonical encoder before mutation; commit receipt/effect atomically, then compose detail from accepted facts. Postcommit detail/cursor/fitting/encoding failure, including an unexpected programming exception after known durable commitment, returns P2 §4.2 minimal AcceptedDetailUnavailable (receipt selector/time, bounded reason/recovery), directly from committed receipt identity without detailed projection. Never manufacture HistoricalAcceptanceDetailUnavailable for a new accepted operation; historical detail remains only in exact receipt audit. Preflight this actual fallback envelope, including final timestamp representation. Return it when a response is possible; disconnect recovered by identical request replay. Use one committed-identity delivery policy across ordinary addressed record/challenge and participation record/replay; retain unexpected diagnostic classification internally and precommit generic failure without acceptance. Inject expected and unexpected faults before commitment and after durable receipt, including fitting and encoding. Include atomic same-understanding multi-confirm with precommit rollback and postcommit receipt recovery controls; check original field confirm failure separately against exact request/CAS/receipt and diagnostic stage if evidence is obtainable; no claim that postcommit handling caused the original report. No false uncommitted rejection, repeat mutation or second writer. Gate: create/add/correct/confirm/replace/withdraw/curate, gap/no-op, challenge resolution, verification and surface replay after intervening state, all participation actions, precommit insufficiency, transaction/interruption/postcommit projection/cursor/encoding failure, transport loss and restart; FA-28/45/47/50/53–59/62/66.

**Detailed gate:** Preserve I-01/04/07/08/11/13/15/18/21/39/41/44: gap/disposition-only no revision effect, no-op confirm unchanged, exact replacement predecessor, accepted challenge disposition, surface boundary version, replay before present parent/version/support checks, conflict vs different-key CAS, postcommit unavailable support. One pure semantic transition yields immutable exact effect; compare canonical row/receipt/public projection.

**PUB-08 — Exact challenge opening (API-17): OPEN.** service/understand.py, reconsider.py and existing challenge/receipt owners. Preserve exact disputed prior target revisions/version, recorded basis/evidence/context and accepted opening, later disposition separately; use PUB-04 allowed immutable nested parts and PUB-07B recovery for targets/evidence/resolution and prior conclusions; do not add a curation inventory to challenge opening. Prior live qualification is indivisible. No separate challenge paginator, snapshot store or semantic evaluator. Gate: old and multiple target revisions, large nested target/evidence/disposition/resolution, later changes, replay/expiry/restart and failure recovery; FA-62/66/72.

**Detailed gate:** Preserve I-04/08/11/15/18/39: unavailable historical basis explicit, one transaction, exact retained target lookup on replay, no current-membership reconstruction or unrelated follow-up lookup.

**PUB-09 — Public contract integration: OPEN.** After substantive fixes, recursively compare canonical request/result models and generated schema/actual wire including nested parts, all error/recovery prose, strict typing and architecture. Reconcile `service/answer.py::gap_recovery`, record/before-read/router skills, AGENTS snippet, MCP reference, usage, hooks, installer and curation guidance: conditional capture only when supported meaning is established, separate exact reference admission, all four Gap reasons including pending_curation, exact revision/opaque-context use, no raise-budget recovery; semantic text only, not source or governing corpus; external curator assesses fitness. Verify exact authoritative document references, no source-content submission/delivery, no unauthorized declaration inventory, new result families or consumer reconstruction. Preserve existing tests, explicitly justify removal only for superseded illegal behavior. Extend existing FA mappings with actual test names/results, not hypothetical evidence; complete S-DOC-01 corpus disposition. Gate: AP-01–12 full audit, FA-01–75 as applicable, source-boundary negative and legitimate semantic lifecycle positive evidence.

**Detailed gate:** Preserve I-02/03/04/18/23–25/28/34/39; update actual glossary/operator and host guidance, runtime tool descriptions and generated request/result schemas at their existing owners, remove obsolete exports/call sites, reconcile actual FA and invariant test names. Verify distinct private/source sentinels never leak on reference-only paths, including provider failures and free-text recovery; do not treat arbitrary semantic-text strings as machine-classifiable. Record actual retained corpus and artifacts audit; no new matrix.

**PUB-10 — Full exact-candidate verification: OPEN.** Run original task gates, full CI, Ruff/Black, zero-error typing, architecture and measured code/test budgets, recursive schema conformance, plugin notices, distribution identity and installed MCP. Preserve the cold participation regression with two generic repositories: reproduce the published-baseline failure, validate in one MCP process, then exercise acceptance as the first call in a fresh process (using the supported governed-initialization/participation owner, not a new MCP activation path). Integrated non-editable journey from empty data dir: actual governed installer with only canonical docs/classification, no fixture-created participation/authority/receipts; root/nested/sibling/cross-repo, exact applicable references, independent source/authority currency, native source read + reference admission, descriptive/normative record and separate curation, verification, bounded ordinary and exact audit retrieval, source/governance change with complete pinned effect delivery and disposition, challenge, replay/restart/expiry/owner changes, changed input revision and idempotent rerun, binding-only changes and independent binding preservation, partial/degraded/excluded/unconfigured, interruption and same-input recovery, no-write modes. Preserve the retired S-VERIFY-02 installed journey and §3A field cases. Prove real inputs/retained stores and provider/backup artifacts meet the S-DOC-01 non-waivable custody gate with authorized evidence, not just acknowledged blockers; no private captures committed. Native Codex/OpenCode delivery, executable identity, preview and external adopter rehearsal separately evidenced. Record exact candidate, commands, results, budgets and blockers in acceptance.md. No release advance without the §3A field acceptance and independent review/owner authorization.

**Detailed gate:** Use existing scripts/typecheck.py and architecture/invariant guards, review actual annotation/dependency edges; zero errors and no new suppressions or invented ratchet values. Confirm no duplicate codec/writer/registry/evaluator/engine and no shell semantic logic, using real architecture tests rather than string-only checks. Prove all valid original per-task gates and all field cases; preserve exact historical CI scope and measure candidate's own changes.

## 3C. Development handover — 2026-11-28

Heading retains inbound historical links; the following is the sole current execution ledger (2026-11-30).

| Owner | Implementation state | Acceptance state |
| --- | --- | --- |
| S-DOC-01 | operational provider/signature, historical excerpt and receipt duplication defects confirmed; remaining corpus/consumer/format audit open | PARTIAL evidence; gate OPEN |
| Retired S-INIT/S-PUBLIC/S-VERIFY/S-FIELD | complete or absorbed; see §3A | evidence retained in FA/pinned historical plan; no implementation |
| PUB-01 | owner-confirmed baseline | historical accepted |
| PUB-02 | exact canonical support projection, mixed-loss/audit equivalence, recursive schema, historical stdio and exact membership verified at `1d67db00` | TASK-LOCAL COMPLETE; bounded delivery remains PUB-04 |
| PUB-03 | retained completed-selection/cursor regression added at `5b218474`; existing pinned effect/retention machinery preserved | regression passing in the working-tree suite; full matrix and exact candidate acceptance OPEN |
| PUB-07A | expired finalized receipt proof conversion and fail-closed fixture at `404ba0b5`/`4f7859d9`; nonempty retained source obligation and drift/restoration fixture at `74ea236c`; historical rendered-copy decode repaired in the working tree (removed `members`/`SupportEvaluation`, ref-only retained receipts) and a real 15/1 disposable copy applies/verifies at 16/2 | exact-candidate acceptance OPEN; rollback re-entry is refused and accepted as a documented forward-only limitation (owner decision 2026-11-30) |
| PUB-04 | initial blocked completed change retains first issued position; exact blocked effect identity at `d438630e`; oversized label preserves bound cursor and bounded failure at `29cd9f23`; parent-permission matrix (50 collections, accept/reject) added in the working tree | full collection/family matrix and exact-candidate acceptance OPEN |
| PUB-05 | history stability and conflicting current outcomes regressions at `68e847d4`; original obtain selector retained and owner rechecked at `36fa7608` | exact candidate acceptance OPEN |
| PUB-06 | registered-boundary alias rejection and exact declared/path ambiguity at `ff752fce`/`9a21f333`; evidence producer enforces registered ownership at `36fa7608`; `77250dd` registered-root test contract repaired in the working tree | accumulated candidate verification, owner/host matrix and actual custody OPEN |
| PUB-07B | preserve accepted receipt identity across contract/encoding/delivery projection failures at `61913695`; separate acceptance and projection, retain programming-error classification at `dc5fd96b`; participation replay isolates projection from evaluation | accumulated candidate verification and full failure/concurrency acceptance OPEN |
| PUB-08 | exact challenge opening replay after subsequent disposition regression at `527f5265`; addressed opening commits before projection at `dc5fd96b` | accumulated candidate verification and full challenge replay/large nested matrix OPEN |
| PUB-09 | qualified ambiguity consumer guidance and FA/invariant regression mappings reconciled | recursive contract/consumer and retained corpus audit OPEN |
| PUB-10 | previous candidate `24b27996`: CI 46318436156 failed Black and two programming-error classification regressions (1070 passed, 249 subtests); remediated candidate `658fc715`: CI 46320557408 passed build, diff hygiene, Ruff, 1078 tests and 250 subtests; Black and four typing diagnostics corrected at their owners; plugin/coverage steps were skipped by failed upstream gates; working-tree repairs (the `77250dd` test contract, the PUB-04 parent matrix and the PUB-07A historical decode) pass `.venv/bin/pytest -q tests/unit tests/integration` (1084 passed, 1050 subtests), Ruff/Black on the changed files and the typing ratchet; exact-head CI not yet run | exact-head full CI, comprehensive task gates, installed-journey and custody acceptance OPEN |

## 4. Execution sequence and gates (IR-08–11)

**Implementation readiness is task-local; release acceptance is not.** The
governing target for the confirmed corrections is established. Execute
independently specified tasks without waiting for original incident attribution.
For unresolved historical cases, run the task-local independent failure
controls and candidate acceptance discriminators; if they establish a new
defect, amend only its producing task and the exclusive governing owner if
necessary. Record unavailable original evidence separately from current
conformance. A passing candidate control does not establish the historical
cause. No actual conformance defect or custody gate is waived.

**Owner-directed serial execution and GitHub Actions (2026-11-29).**
Use the connected GitHub repository and its existing GitHub Actions CI
as the execution and verification environment for this campaign. Commit
coherent, signed-off increments directly to the canonical release branch.
Complete task-local implementation and regression-test additions in the serial
order below before advancing; integrate mutually dependent changes together. Do not repeatedly trigger,
poll, wait for, or debug full CI between implementation increments.
The existing push-triggered workflow may run automatically; do not
disable it or weaken any gate. At PUB-10, run the full GitHub Actions
verification against the accumulated candidate, resolve failures at
their producing owners, and repeat only as needed to establish an
exact green final candidate. Until then record implementation-complete
separately from acceptance-complete; a source-complete task is not
verified acceptance. No local checkout, Codex execution, or separate
approval for routine commits is required. Preserve explicit design,
persisted-format, and operational custody prerequisites.
Do not count later-task integration as an extra prerequisite for earlier
task-local closure: PUB-02 owns exact canonical projections and wire
equivalence; PUB-04 owns shared bounded delivery. Where the actual
implementation requires a mutually dependent persisted cutover, execute
that coherent cutover under PUB-07A with its existing TD §14 gate rather
than create a temporary implementation. Record the distinction between
task-local completion and cross-task/release acceptance in this ledger.
Use isolated CI fixtures for operational tests; actual adopter custody
and native-host release evidence remain separately required.

| Work | Authorization / prerequisite |
| --- | --- |
| S-DOC-01 remaining audit and historical incident evidence | Independent read-only evidence collection throughout. Record exact unavailable evidence; establish candidate behavior with the existing task-specific discriminators. Resolve actual new design defects at their exclusive owner before affected work. |
| PUB-06 residual raw-runtime + PUB-04 orphan removal | Provider retirement is historical evidence at `0f3096c1`; recheck remaining reachability and the registered-root/parent-permission controls. Verify TD §17.2 retirement in isolated fixtures, not live installations. |
| PUB-02/03 canonical facts/effects/retention; PUB-05 exact retrieval; PUB-07B committed-state handoff | PUB-02 task-local completion retained. Implement demonstrated independent producer corrections with focused failure-before tests, including PUB-05's inventory/Gap-verification dependencies and PUB-07B's known-commit recovery. Preserve existing carriers and transaction boundaries; integrate dependent parts below. |
| PY-01/02 | Implement and test coverage ingress, pure selection and validation under §6.3. Start PY-R1–03 owner classification and independent expected-set review alongside this work; actual owner corpus remains outside Span. |
| PUB-07A + PY-03 integrated cutover, with PUB-06 transaction/addressing and PUB-04/05 affected consumers | Execute one compatible increment for changed representation, persistence, authority resolution, support/effects and public delivery. Prior 15/1 evidence retained; verify TD §14's amended transition from prior 16/2. Do not publish incompatible intermediate runtime. |
| PUB-04/05/06/07B residual integration, PUB-08 | Finish existing dependent delivery, selection, admission, acceptance and challenge owners. PY-R4 external native-host correction proceeds at AWB's owner; installed result and continuation parity and model-visible cost measurements use the corrected integrated candidate, not historical placement counts. |
| PY-04, PUB-09 | Reconcile affected tests, generated schemas, guidance, invariants and FA mappings; record actual test identities. |
| PUB-10 / PY-05 | Single exact-candidate engineering acceptance, followed by existing release tasks 14–17. |

The table is the sole execution sequence; §§3B and 6.3–6.4 own task scope
and acceptance criteria. Preserve §3A retired-task acceptance mappings
and all existing valid focused/full gates. Do not reopen completed tasks
without demonstrated residual defects. Record task-local completion in the
existing task entry and executed evidence in acceptance.md, not another
status register. Correct superseded assertions only against governing
authority.

**Non-waivable release gate:** actual installed candidate/adopter corpus,
request and artifact custody, safe authorized retirement or verified isolated
historical recovery custody, migration integrity, actual installed consumer
behavior, exact-candidate and native-host acceptance all require affirmative
evidence. Incomplete or unverified SQLite/backup/log/host evidence and
unresolved contamination remain OPEN; no inferred cleanliness, waiver or live
mutation.
Release tasks 14–17, exact master/publication and explicit operator cutover
authorization remain separate. Do not perform real historical conversion,
artifact deletion or live migration without that authorization; the 2026-11-30
prior-format live cutover was performed under the operator authorization recorded in
acceptance.md; that authorization does not cover the amended candidate. If new
evidence changes a governing decision, stop only affected work and correct
the owning documents/tasks before proceeding.

## 5. Explicit non-scope

No source/content corpus or delivery, source-line pager, admission page, standalone history token, omission-ref or unaffected inventory, mutable-effect qualification cursor, stale-effect restart token, extra MCP operation, general search, inferred authority, automatic semantic interpretation/curation, source editor/test runner, second resolver/transaction writer/storage model, copied public result bodies, arbitrary thresholds, adopter-specific fixture or compatibility path. No live adopter modification, merge/tag/publication, release authorization or historical cleanup without explicit owner decision. Preserve FCIS/SoC/DRY/strict typing; correct defects at the producing owner. No re-opening of the retired S-INIT/S-PUBLIC/S-VERIFY/S-FIELD tasks; their acceptance evidence is mapped in §3A.

## 6. Addendum — domain-based Functional Pyramid (2026-11-30, amended 2026-12-03)

**Status: OPEN — PY-01 reopened.** Governing behavior is owned by F11/F12,
lifecycle §4.1/7.1/L13, FD-62–75/86–91/88A and TD §§14,17–18,20–21.
This addendum owns the work and acceptance, not another requirement layer.

### 6.1 Defect and decision

The November 30 nearest-group correction preserved only one declaration
bucket per directory. Independent broad applicable authority disappeared
unless an explicit derivation link happened to recover it; cross-member
edges could introduce out-of-scope documents. Finding relevance also compared
member-relative scopes across owners. The one-scope-per-document restriction
could not express a domain implemented in disjoint locations without false
omission, overbroad coverage or duplicate canonical documents. These are
producing design defects, not acceptable current-state behavior.

The December 3 investigation established the defects by source inspection,
controlled counterexamples and independent comparison against complete owner
inputs. The owner confirmed domain-based authority and exact per-directory
coverage. Correct the existing pyramid and all its consumers under the
amended governing layers. Semantic classification and approval of canonical
documents remain repository-owner work; no private adopter fixtures or
classification heuristics become Span authority.

### 6.2 Governing amendments, in order

| Layer | Owner | Change reference |
| --- | --- | --- |
| 1 | F11/F12 and domain definitions | Explicit multi-location domain coverage, one effective hierarchy, independent participation. |
| 2 | Lifecycle §4.1/7.1, L13 | Coverage declaration, grouped public references, totality and initialization contract. |
| 3 | FD-62–75/84–91/88A; cases 5–17/76/77 | Exact selection, validation, derivation, support and change effects. |
| 4 | TD §§14,17–18,20–21 | One classification/declaration graph and symbolic coverage mechanism, public projection and coordinated format transition. |

Implement only after the higher-layer authority is coherent. Goals G4/G7/G8
remain unchanged.

### 6.3 Span-side implementation tasks

| Task | Owner and change | Gate |
| --- | --- | --- |
| PY-01 — REOPENED 2026-12-03 | Replace scalar classification scope with Version-2 coverage entries; extend existing declaration entries with exclusions, derive Version-4 sources and existing stable placement keys. Replace nearest substitution in core `_direct_selection` and `_resolve` with FD-62/63/90 effective coverage. Use TD §17/17.2/18 shared root/coverage operations. No second resolver, registry or DTO. | Independent set equality: disjoint multi-root domain document, broader independent authority, point/subtree, exclusion and segment boundaries, sibling/unrelated negatives, legitimate absent layer, parent-wide/domain semantic scope vs independently registered child and inherited enclosing authority; exact branch-witness and canonical-document set equality. Public grouping is PY-03. |
| PY-02 | Correct complete-member validation/derivation, `_complete_membership_findings`, governing-witness admissibility, root-totality and ACTIVE health owners per FD-65–67/84/86. Allow empty root source for inherited coverage. Keep one binding/identity, reject conflicting layer or effective overlap, preserve independent bindings. Implement FD-86 through the same qualified symbolic union-containment predicate for single and nested participating repositories, without a per-member P0 rule. | FA-05/76 single-versus-nested totality parity (including inherited P0 and exact missing regions), EXCLUDED/UNCONFIGURED/other-instance nested nonmembers and a participating descendant beneath a nonmember, explicit missing coverage including carve-out, multi-parent witness union across explicitly referenced declaring members of the same canonical governing document, invalid per-document gap/out-of-tree relationship, malformed exclusions, exact duplicate vs legitimate reuse, unavailable sources and atomic refusal. |
| PY-03 | Correct `_relevant_findings` in shared qualified algebra; derive grouped public view, route identity and unique authority support from the same witnesses. Integrate `changed_route_identities` and shared effects with PUB-03/04/05/06; correct its unrelated registered-store enumeration under TD §18 before route-dependent access, preserving valid retained effects. Consume PUB-03's normalized changed extent in `changed_route_identities`: a member-root change must re-evaluate its retained affected route dependencies even without a named changed declaration; exact declaration changes still use the applicable member/source coordinates. Reuse FD-81 live route and FD-12 authority evaluation. Required inaccessible declaration/document/member produces typed non-current support; unchanged restored support may become CURRENT, while changed support and accepted membership removal retain their distinct dispositions. If required store/index access prevents complete discovery, return Unavailable rather than empty/partial Changed. Do not add an autonomous event, duplicate qualifier or suppress required cross-repository traversal. Keep the governed binding delta at the existing TD §20 owner. Apply TD §§14/21 explicit format transition with PUB-07A, including retained old route dependencies and stale pure-read selections. | Exact point/subtree and multi-path parity, unrelated same-name scope negative and applicable nested finding positive, equivalent branch partitions and ordering vs material coverage/relationship change and content-only change across all consumers, child-only authority change vs parent-owned understanding, unrelated registered-store failure does not enter route-impact selection, root `.` and declared boundary change discovery (including canonical authority and retained route dependencies), required declaration/document unavailable with readable retained stores, required store/index unavailable, restoration with identical versus changed authority, unaffected scope and independent child negatives, added broad authority without incoming edge, accepted historical facts unchanged and affected normative re-establishment. Bounded selection reassembles exact unique set. |
| PY-04 | Update affected pure resolver, service, strict decode/codec, generated schema, installer and installed-journey tests at their existing owners. Reconcile FA-02/05–17/19/21–27/29/34–36/68–72/76–77 with actual test names. | Correct tests that asserted nearest-wins or rejected legitimate same-document disjoint scope, with recorded reason; preserve all valid negative/positive checks, use independent expected set/coverage oracle and generic fixtures. |
| PY-05 | Exact-candidate acceptance under existing PUB-10 gates. | Full CI, strict typing, architecture and measured code/test budgets, non-editable installed cross-member journey, custody and independent owner authorization; no new ratchet or waived gate. |

**Historical PY-01 evidence:** on November 30 the nearest-group implementation
passed three focused regressions and the working-tree suite (1088 tests,
1050 subtests; Ruff/Black clean). Those checks established implementation
consistency with the former incorrect selection rule, not correctness of
domain authority. Retain the historical evidence; reopen the task and replace
only demonstrably invalid expectations. No current implementation or
installed acceptance is claimed by this amendment.

Execution prerequisites and integration order are owned by §4.

### 6.4 Repository-owner-side tasks

| Task | Owner-side change |
| --- | --- |
| PY-R1 | Review actual canonical content/authority, classify one layer and explicit multi-directory domain coverage per document, separate mixed-layer/ownership material only where genuinely needed; exclude nonauthority, temporary evidence, pointers and undecided material. Remove fallback pending→P1/evidence→P4/highest-layer promotion. Span never infers semantic classification. |
| PY-R2 | Advisory rubric and semantic review of layer, responsibility and actual coverage, including broad declarations and overlap. Mechanical validation remains Span's FD-65–67/86 responsibility. No extension, path or numerical heuristic grants authority. |
| PY-R3 | Independent declared-versus-resolved conformance oracle for all declared boundaries, representative child/sibling and cross-member points, exact semantic extents and relevant findings; verify grouped document identities and applicable support. Owner corpus stays outside Span. |
| PY-R4 | Correct external host orientation enforcement at its native preflight owner: successful completed result only, exact session identity and canonical repository-qualified scope, actual typed target extraction (search text is not a path), shared permission/execute coverage, no wildcard (including missing-session fallback) or suffix match, preserve separate task authorization. Apply AWB AGENTS.md's existing ask-before-source-access rule, including shell reads/searches; do not introduce persistent session-wide authorization, assumed reuse, arbitrary expiry or a new permission policy. Any relaxation of that rule belongs to the external owner. Move orientation establishment from `execute.before` to the documented OpenCode V2 `execute.after` completed/error union: only a successful exact `ask` with usable canonical result and completed required governing delivery qualifies ordinary source access, including a valid Gap; invocation, record/reconsider, typed Span failure and incomplete required continuation never qualify. Preserve the existing participation-specific governance-repair and descriptive-only paths; unresolved/operationally unavailable governance is not ordinary governed-work authorization. Bind pages to the original selection; use actual native resources rather than input search text. Replace the current before-only test helper with real completion/error fixtures. Enforce the same exact access predicate for every native permission resource and source-accessing shell operation; preserve task-card controls and explicit harness-state exemptions. First capture the installed native MCP event/result, resource and continuation shapes and verify the installed plugin identity; no guessed field or alias, no result inferred from transport completion alone. Test parent/member/native path parity, failure, missing session, multiple resources, shell access, repeated access under the existing rule, cross-session isolation and edits/governance changes without stale grants. No new Span permission API. |

Operator transition: TD §§14, 21 and release tasks 14–17.

## 7. Addendum — field lifecycle corrections (2026-12-03)

The independent field findings are incorporated into the existing PUB tasks
in §3B; this register records disposition and acceptance ownership only.

| Finding group | Existing task / disposition |
| --- | --- |
| Host aliases, read/search mismatch, invocation-based wildcard and new path | PUB-06 host interface parity; external PY-R4. New governed paths are not exempt. |
| Exact-current selector unavailability | PUB-05: proven unnecessary inventory and discarded Gap verification dependencies; exact-result correction and failure controls. Historical incident cause remains unverified; PUB-06/07A only for attributable defects. |
| Record failure and known postcommit handoff inconsistency | PUB-07B/08: current committed-state delivery correction; original failure attribution separate. |
| Reported overhead and oversized pending curation | PY-03/PUB-04/05/06: exact compact selection, distinct payload/transport/host measurements and actual budget recovery correction. |
| Gap recovery/reference and lifecycle guidance | PUB-05/06/09: concrete source-pointer producer and conditional recovery; no new intent flag, guessed evidence ranges, confirmation flags, context metadata or curation assignment schema. |
| Reconsideration breadth | PY-03/PUB-03: exact relevant route effects and disputed membership witnesses; shared root/declared-boundary change selection, live member-availability qualification and complete-or-Unavailable discovery; no materiality filter or removal of valid outstanding obligations. |

Historical attribution and current-candidate correction are distinct;
§4 owns their execution and closure discipline. The field register is a
traceability index, not an additional implementation sequence.
