# Functional Pyramid governance — Beta 5 implementation plan

**Rebaseline: 2026-11-29; readiness amendments IR-01–11. Status: DEFINED INDEPENDENT REFACTORING READY; evidence-dependent work held at its own prerequisites (§4); S-DOC-01 partial, release acceptance OPEN.** Sole active engineering plan for Beta 5. Source baseline: `da50f46b9fe0655fb1c50ca974e0ef3209021fe4` on `release/1.0.0-beta5`. Supersedes prior active execution ledgers, handovers and local plans. Prior [plan and evidence history](https://github.com/pontivus-com/span/blob/da50f46b9fe0655fb1c50ca974e0ef3209021fe4/docs/implementation-plans/functional-pyramid-governance-implementation-plan.md) is historical, not a second task authority. Preserve established evidence, accepted decisions and every still-valid acceptance obligation; if a historical case has no current owner, map it at the audit gate before accepting dependent implementation. The release record owns release tasks 14–17 and authorization.

## 1. Objective and completion

Deliver maintained, governed semantic understanding, not a source/document repository. Agent-established conclusions and concerns remain at their semantic owner with scope, exact evidence identity, declared governing applicability, curation, support and lifecycle history. Canonical source and documentation contents remain at their sources. Transient observation for fingerprinting and strict declaration metadata decoding is not ingestion. Three MCP tools only. Governing authority: G1–G8, F1–F14, L1–L17, FD-1–102, TD and scope.md. The plan implements those documents; it does not originate product design.

**Mandatory product boundary:** no source-body submission/delivery, copied governing prose or substitute governing summaries, raw logs/transcripts in semantic fields, second semantic corpus, semantic classifier or automatic judgment. Only P2-declared public collections may be independently paged. Preserve V3 whole-document resolver, root P0, additive scoped applicability, route/authority separation, compact governance projection, one governed installer, shared lifecycle, canonical typed carriers and schema 16/2 target. No private graph or content inventory, new MCP tool, compatibility bridge, alternate writer, ad-hoc DTO, parallel store, or weakened test/limit.

## 2. Baseline and work classification

November 28/29 source-content removal is a valid scope correction, not proof of ingress, persistence or total public-contract compliance. PUB-01 is owner-confirmed complete; S-INIT/S-PUBLIC historical successes and S-FIELD-01 and -01–03 prior CI are evidence only at recorded revisions. S-FIELD-02–07 exact candidate acceptance remains open. PUB-02–10 remain open, including PUB-03 retention, PUB-04 ordinary and accepted/completed delivery, PUB-05 history and PUB-06 routing/arbitration. API-21/22 are only partially discharged: removed source-delivery mechanisms stay removed, surviving support admission must work.

### Verified source findings at the pinned baseline

| Finding | Producing path (under src/span/) | Consequence / owner |
| --- | --- | --- |
| ING-01 | core/schema/record_wire.py:189,1007,1455–1482; core/model/understanding.py:68–110; shell/sqlite_store/lifecycle.py:1820–1837 | Semantic strings persist as authored, legitimate carrier but not a semantic fitness check. Actual corpus contamination not established. S-DOC-01 audit and PUB-09 guidance. |
| ING-02 | core/model/repository.py:106; service/discovery/inventory.py:100–143; ports/evidence.py; shell/evidence_source.py | Transient source-content carriers and apparent orphaned delivery byte-fitting; prove actual callers before removal. PUB-04/06. |
| ING-03 | shell/store_transition_schema10.py:204–264; shell/store_transition.py:792,857–920 | Legacy schema explicitly has an excerpt column; metadata import omits it, but offline archive/raw export preserves old rows. Inspect actual artifacts and prove clean active import; preserve isolated recovery custody. S-DOC-01/PUB-07A. |
| ING-04 | shell/structural/graft.py:160–176,483–548; docs/indexing.md | Installer-managed provider writes wiring plus extraction caches and Markdown cards under external data directory; only wiring is consumed, no deep/model flags. Operational signatures/cards confirmed; no active semantic consumer identified. Retire Graft without replacement per TD §9.2/17.2. S-INIT-02/PUB-04/06/09. |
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

**PARTIAL audit evidence; gate OPEN.** The amended P0–P4 define the target; establish evidence for any remaining uncertainty before altering their owners or implementing speculative fixes. Audit complete request/result schema reachability, every free-text field, decoding, semantic writers, receipts, selection manifests, logs, backups, migration, index/structural provider boundary and actual installed consumers. Trace every source-body carrier and source-read caller to legitimate observation or declaration-metadata purpose. Confirm no public/retained source or canonical prose ingestion, duplicate semantic bodies in operational state or unauthorized structural corpus. Inspect actual operational stores and available sanitized request evidence read-only (captured, curated, withdrawn/historical revisions, challenges, curation, gaps, verification and provenance). Classify original semantic understanding vs copied code/document text, substitute governing summaries, logs/transcripts, inappropriate task narration, or unsupported claims; record exact affected identities and producers without raw bodies in Git. Use existing external reviewer judgment; no automatic semantic classifier. Inspect the actual installed provider cache (wiring, extraction cache and Markdown cards), native/installer logs and failure output, active SQLite including WAL as applicable, legacy schema-10 excerpt custody, raw transition export/archive and deployable repository backup. Check actual current migration input/output and verify historical body fields are not imported into active knowledge or public delivery; isolated recovery artifacts must not be promoted as clean deployable knowledge. The provider disposition is settled by the evidence below: remove Span-managed Graft, not replace it. Inspect any remaining artifacts for verified ownership, historical custody and safe retirement, not to reopen the dependency decision. If stores/request traces/provider artifacts are unavailable, identify missing evidence, obtain authorized read-only inspection before claiming corpus acceptance; static schema review is not corpus evidence. No live writes, automatic purge, historical rewrite or new retention policy. If contaminated historical records exist, owner decides correction/withdrawal and separately authorized removal consistent with history and backup duties. Establish failure-before probes for confirmed defects; distinguish confirmed, disproved and not verified. The original S-INIT/S-PUBLIC/S-VERIFY obligations are retained below at their existing owners, not delegated to a superseded plan. Reconcile any additional local-only obligations if accessible, without reinstating illegal source delivery or reverse-impact APIs. Do not redo owner-accepted PUB-01 baseline. Record audit scope and candidate in acceptance.md. **Gate:** apply §4's task-local prerequisites and release gate. Governing contradictions, unverified consumer necessity and incompatible formats hold only their affected implementation. Confirmed independent corrections may proceed with their existing failure-before/architecture gates while other audit work continues. Missing operational evidence, unresolved contamination or unverified retirement remains an OPEN release blocker; owner acknowledgment cannot waive it. Release requires actual inspection and satisfactory disposition of the installed candidate/adopter corpus and artifacts in acceptance scope, with verified clean active/deployable state and isolated authorized recovery custody. No dependent code for unresolved design questions.

**Readiness closure (IR-01–07):** The design-side review resolves exact consumer-purpose/parent permissions in P2 §4.1, effect qualification/offset rules in FD-55, minimum accepted envelope in P2 §4.2/FD-57, canonical admission equivalence in FD-2/TD §§9.2/17.1, and layer placement at the owners. Source evidence: answer.py:843–870 generates bare understanding-ID omission references only while dropping conclusions; answer.py:585–630 creates the independent history token; no unaffected inventory producer in service/effects.py or service/reconsider.py. Do not build those redundant delivery paths. Validate the closed P2 allowlist against actual installed agent lifecycle consumers, including which initial primary fact and recovery coordinate each collection serves. Test exact family/parent permission and rejection of every disallowed combination; no public collection solely because it exists in a retained model. If a genuinely required field is absent or a retained field lacks a consumer, correct P2 and derive P3/P4 before affected work. No runtime metadata registry, generalized inventory or new selector.

For IR-05, inspect the actual 16/2 candidate DDL and canonical JSON against the finalized design, including the existing admission_context_id column, current context outcome absence, delivery binding variants and receipt identity. Implement the complete target and exact input/output fixtures under TD §14. Actual preview store compatibility and any additional conversion remain operational acceptance obligations. No speculative version bump or same-version silent conversion.

For IR-06, the operational artifact inspection below confirms source-bearing provider artifacts and historical excerpts. Inspect the remaining actual request/corpus, backup, logs and migration artifacts as specified above. If any producer persists prohibited material, identify exact path, necessary legitimate function and root-cause change; settle its P4 mechanism and add executable task/acceptance at existing owner before implementation. No automatic content classifier or blanket provider rewrite. Verify the governed one-command administrative boundary, metadata publication/revision failure, authority ownership and semantic effect completion; check all derived guides for retired manual/materialise-only setup. Retain FD/FA-13,23,31,33,43,67–72 and R-1–R-6 decisions. Owner confirms remaining evidence-backed design choices; unresolved ones hold affected tasks. Record findings in acceptance.md, not another plan.

**S-DOC-01 operational evidence (2026-11-29, connected workspace; source HEAD `0deab0f9a2164e9bbe20c97334718696da67a4d9`):** Installed receipt reports packaged Beta 5 at `fd571b4a9fc2d28dc4e9177537a590e5ab7490b1`, both repository schema versions 15 and installation schema 1 (receipt lines 78550, 78562, 78640–78653); this is historical receipt evidence, not a query of live schema. Actual structural cache wiring for both registered repositories contains non-null source-signature fields; generated cards contain source declarations, including defaults and type annotations. The two wiring files total 112,200,840 bytes (metadata and source signatures, not all copied source). Actual historical November 3 raw exports in both repositories have an `excerpt` column and nonempty values in each of ten examined observation rows; later exports from Nov 24 report 14→15 and 12→15 transitions. These are recovery artifacts, not proof of active excerpt persistence. Archived conclusion sample (11 rows, 4 distinct understanding identities, first export segment) contains investigator statements; the sample cannot certify the corpus. The installed receipt contains duplicated `dependent_effects`/context arrays across accepted participation histories; `governed.py:651,709–713` persists the entire returned result and repeats it per member. No conclusion-body copy was established in that receipt sample. The live DB files exist but the workspace connector rejects binary reads; no SQL execution tool is available. Active semantic corpus, actual present schema/preview 16/2 stores, complete exports/logs/backups, installed consumer execution and failure-before tests remain OPEN. Do not infer cleanliness or incompatibility from historical receipt alone.

**Evidence-backed root corrections:** (1) retire Span-managed structural navigation/indexer at S-INIT-02/PUB-06 under F6/P2/TD; direct inspection of pinned context.py:119–128,150–218,274–321 shows graph is merely carried in runtime and required at provisioning, never consumed by semantic service construction. Workspace source-wide searches find locate/neighbors definitions and exports only, no production invocation; readiness.py:1306–1318 probes cache presence, not semantic readiness. No substitute index or filter-only correction. (2) S-INIT-02/PUB-07A/07B remove full participation result copies from administrative receipts and preserve only verified canonical selector/provenance, including correct postcommit recovery. (3) PUB-04 trace/remove orphan source-content fitter/read_evidence path; preserve legitimate transient read_exact and complete reference inventory. (4) inspect actual 15/1 and any 16/2 candidate stores before persisted changes; TD §14 decision remains required. Historical excerpt cleanup/retirement requires separately authorized recovery custody decision; no destructive work here. Record sanitized findings in acceptance.md.

### S-INIT-01 — Complete one strict classification ingress and pure derivation

The S-INIT/S-PUBLIC/S-VERIFY sections through S-VERIFY-03 retain original
implementation obligations as exact-candidate verification and demonstrated
remaining corrections, not authorization to reimplement working mechanisms.
Their existing authority/acceptance owners govern; PUB tasks own shared
public delivery and lifecycle changes. No superseded behavior is reinstated.

**Single ingress correction:** the earlier flat own-repository-only classification
could not express the existing FD-66 shared-document placement capability.
The sole classification grammar now includes exact declaring/owning repository
coordinates and resolves parent placements by both. Do not introduce a raw
bootstrap or manual initial activation alternative. Preserve the existing V3
resolver and canonical authority identity. The new cross-repository ingress
tests require executable verification.

**Historical implementation obligations; exact current verification OPEN.** Prior candidate evidence remains at original commits in acceptance.md and plan history. The following are binding verification obligations; implement only demonstrated remaining defects.

1. Extend `FunctionalPyramidClassificationRow` using the existing canonical authority-kind/status enums. Place rows require both, explicit `ROOT` for P0, nonempty distinct qualified governing identities otherwise; exclude rows carry no placement or authority fields and a nonblank reason. Use existing strict canonical path and scope validators; reject unknown/missing/mixed fields, unsupported version, duplicate rows, duplicate mappings, noncanonical paths, repository mismatch and malformed identities. No permissive parser or compatibility grammar.
2. Decode one Version-1 classification file for each selected governed member; map each file to its explicit repository ID and root. Each row belongs to the mapped repository. Resolve parent identities over the entire combined member set. Every selected governed member must produce a valid root source/P0, including members with no place rows. Reject unselected parent references, absent/unreadable files, invalid edges, duplicate placements and invalid authority coverage before effects. Use actual repository source access, not guessed existence or semantic interpretation.
3. Extend the existing derivation owner, not a new parallel resolver: derive V3 sources, canonical binding inputs and V2 navigation bootstrap/member-intent references. Preserve deterministic source IDs based on repository and scope; locate source bytes by the content identity prescribed in TD §17.2. Bindings use the existing `AuthorityBinding` and `EvidenceRef` shapes; use the canonical evidence identity/digest conventions, exact whole-document location, source kind and row authority status/kind. Evidence content identity is observed from source, never supplied or guessed by the row. No DTOs or new semantic carriers.
4. Reuse existing structural validation; require one whole-document binding for each placement. Reconcile ordinary bindings per amended FD-88A. Previously FP-derived bindings removed from the placed set must be removed from the FP-derived portion only. Reuse a unique equivalent existing whole-document binding per FD-88A/TD §17.2 without changing its evidence identity or taking ownership. Preserve independently owned bindings; conflict if replacement/removal ownership or identity cannot be established, or a classified placement has a competing whole-document binding. Preserve independently owned section/span bindings; they cannot satisfy a whole-document placement but their presence must not invalidate an otherwise valid unique whole-document binding. Do not silently discard ordinary authority or infer ownership by prefix alone. Capture exact pre-provisioning old/new binding changes, including removed identities, for S-INIT-03.

**Gate:** strict ingress and pure derivation tests prove exact results, multi-repository resolution, all-excluded member rejection, non-default authority kind/status, malformed inputs, explicit ROOT, deterministic output, equivalent existing whole-document identity reuse and ordinary binding preservation (including ancillary section/span bindings). Existing V3 validation remains green. No production shell mutation in pure tests.

### S-INIT-02 — Compose governed initialization within the existing installer

**Additional confirmed custody correction (S-DOC-01):** Remove the Span-managed structural indexer at the producer and runtime composition owners before dependent installer/runtime integration. In `shell/install/cli.py`, `indexer.py`, constants/exports, `shell/context.py`, `shell/mcp/models.py`, `shell/readiness.py` and `shell/install_verify.py`, remove Graft provisioning/loading, provider-only prerequisites/pointer/receipt/status/probes and unused navigation runtime capability. Retain root identity helper at its existing canonical owner (relocate without duplicate implementation if needed), explicit evidence/authority validation, ordinary/governed installation, strict executable/schema/root/store/participation/provenance checks and existing lock/backup/pending/restore guarantees. PUB-06 owns shared runtime/addressing composition; PUB-04 owns residual unused navigation/content-delivery model/port/codec cleanup. No replacement graph, fake provider-ready state, general host navigation, or semantic interpretation. Audit all direct imports, scripts, distribution/pin checks, host integrations and derived guidance; retain Node/npm only where host/test requirements actually need them. Implement TD §17.2's scoped `span-install --retire-legacy-index` maintenance option at the existing CLI/ownership and provider-artifact retirement owner, not as a semantic operation. Existing `--data-dir`, `--venv-dir`, `--dry-run`; conflict validation before effects; actual operation uses administrative then exclusive store-use ownership and verified legacy quiescence. Prove exact cache/tool/pointer ownership and safe paths, resolve pending setup first, remove verified artifacts only, pointer last, no store/host mutation or new journal. Test dry-run/absent repeat, interrupted partial removal, unknown or unreceipted artifacts, invalid paths/symlinks, collisions/override binaries, competing legacy/current processes, pending accepted/unaccepted setup, and unchanged semantic/authority/provenance state. Implement and exercise on isolated fixtures; real retirement remains separately authorized. No automatic live deletion or host-owned changes. Gate: fresh ordinary and governed installed setup with no provider package or artifacts, no provider execution on all three MCP tools/hook/verify-only; identical semantic/authority/effect results and strict readiness for real failures; no raw signatures/cards/cache; legacy ownership conflict/restore proof, no lost semantic or administrative facts. Replace obsolete provider-specific checks with governing host-ownership/content-boundary assertions at existing invariant/FA owners; no relaxed valid gate.

**Administrative receipt correction:** `governed.establish/finalize` must retain exact accepted receipt selector and required administrative provenance, not copied live participation_result(s) per member. Existing pending/accepted receipt owner only; no second journal. Historical conversion is owned by PUB-07A under TD §17.2: retained canonical receipt or verified finalized provenance/disposition proof; missing pending receipt or unverified surviving obligations holds conversion. Finalized provenance is not a perpetual receipt pin (FD-43). PUB-07B owns AcceptedDetailUnavailable handling: retain committed identity and recover exact receipt rather than treating it as uncommitted failure (current `recorded.detail.recovery` path). Gate: large effects, repeated identical setup, multiple members, changed input, postcommit failure, retained previous provenance, exact original receipt retrieval and unresolved obligations across restart and migration; installer receipt size independent of live effect cardinality. No synthetic accepted facts or silent retirement.

1. Implement `--functional-pyramid-classification-file REPOSITORY_ID PATH` (repeatable) on the normal `span-install` path. Its explicit presence requests governed initialization for the mapped members. Do not introduce a separate `--materialize-functional-pyramid` command or require an additional activation command. Retire the user-facing raw bootstrap setup option for governed installation; keep the V2 bootstrap and V3 declaration carriers internal to Span. Ordinary authority input remains available for repositories outside the governed set; reject simultaneous conflicting authority-binding input for a governed member before mutation.
2. Extend preflight to decode all inputs, derive the complete candidate source and authority set in memory, validate repository identities/locators, membership intent and ownership of generated metadata. Use existing `evaluate_functional_pyramid_source_structure`, existing authority validation and existing backup owner. Invalid input must not mutate repositories, authority stores or participation. Dry-run and verify-only remain non-mutating.
3. Implement the metadata publication mechanism in TD §17.2 using the existing shell filesystem/evidence owner. Stage immutable content-addressed declaration files; generate the canonical bootstrap/binding payloads internally. Keep accepted source locators intact until the new participation write succeeds. Do not use a stable filename overwrite as an atomic set commit. Keep ordinary install backup and exact failure reporting; no assertion of atomicity across filesystem, multiple repository provisions and participation. Only owned artifacts may be written; reject path escapes, symlinks, unmanaged collisions or unverifiable ownership. No canonical document edits or user commits of generated files. Implement TD §17.2 pending-intent recovery in the existing installer receipt owner: atomically persist the exact preflight input, planned artifact digests/paths, old/new binding evidence and original canonical action/member payload and request ID before first metadata/binding mutation, retaining prior accepted provenance and the existing backup. Recognize only evidenced owned artifacts; no separate journal, authority registry or database schema. Update the existing receipt writer to atomic replacement and make incomplete governed setup explicit to observational verification. At the installer entry/composition boundary implement TD §17.2's exclusive administrative ownership of the canonical data directory, held before mutable preflight reads through finalization or failure. Use one stable OS advisory lock distinct from receipt and databases; keep existing SQLite ownership/CAS. All competing mutating administrative paths share it; pending intent blocks ordinary installation and unrelated maintenance, allowing only same-input governed recovery or explicitly authorized existing recovery. Observation modes remain non-mutating.
4. Use `provision_repository_runtime(InitializeRepositoryRequest)` once per selected repository through the existing installer owner. Supply the derived/reconciled canonical bindings directly; derive member intents from exact generated source references. Preserve omitted/empty/replace semantics for non-governed authority configuration and existing schema handling. Do not reimplement repository registration; do not provision a structural index. The governed installation flow automatically proceeds to S-INIT-03; reporting ordinary installation complete before that is incorrect.
5. Test failure injection before mutation, after pending intent but before/after staged sources, after provisioning and after participation acceptance before final receipt. A failed later setup may leave explicitly reported operational state; retain backup, pending evidence and prior accepted receipt identity and do not claim successful initialization. Same-input retry resumes the recorded intent and original receipt selector; mismatched input/observed state is an explicit recovery conflict. No fallback to the manual workflow or blind rollback of an accepted participation write. Test competing governed/ordinary installs and mutating maintenance against a held owner, canonical path aliases, rejection without receipt/binding mutation, and process exit followed by same-input recovery. No lock bypass through receipt replacement or pending intent.

**Gate:** installed CLI receives repository paths plus the approved input only. It creates exact artifacts and provisions exact bindings without fixture injection; generated content is deterministic and operator never needs to supply it. Test unsafe paths, owned revision versus collision, partial failure, no-write modes and ordinary descriptive install regression.

### S-INIT-03 — Establish, verify and report participation automatically

1. In the governed installer orchestration, use the existing installation runtime/service composition. Resolve status for the complete explicitly selected governed member set. Fresh eligible members use ACTIVATE; exactly one existing ACTIVE instance with identical selected membership uses REVISE when the actual applied canonical governance configuration differs from the requested one, including binding-only changes. An identical valid installed configuration is a no-op for participation (preserve pyramid version and receipt); raw classification formatting alone cannot force a revision. An identical but operationally degraded configuration must be repaired/verified, not falsely accepted. Any actual binding mutation must be included in the accepted effect projection. Conflicting active instances, partial member selections or implicit removal reject; explicit member-set change remains the existing separately authorized lifecycle action. Never infer membership from document references or merge active instances silently. Explicit governed initialization authorizes adoption of explicitly selected UNCONFIGURED/EXCLUDED members only when they form a fresh eligible member set.
2. Derive canonical member intent, action and exact existing pyramid/version from the initialization request and observed state; allocate the canonical request ID once in the pending installer receipt. Use the canonical candidate service and the same `FunctionalPyramidService.record` owner as MCP, including transactional revalidation, CAS, replay and dependent effects. Resume pending intent before selecting any new action/version; query/replay the original receipt/payload, preserve existing canonical record digest semantics and never issue another revision for an already accepted pending operation. No second writer, direct SQL, new MCP operation or subprocess-specific semantic path. Extend the existing participation effect composition internally as required by FD-89/TD §20.3: union changed old/new repository-qualified AUTHORITY dependency identities (including removed bindings) with existing route/participation effects in the same `DependencyEffectService` projection, evaluate through existing support rules, close premises once and retain the affected refs in the canonical participation receipt. No change to public write grammar, route identity, structural health, forced-route logic or authority qualification semantics.
3. After acceptance publish navigation metadata, then strictly verify exact accepted identity, version and membership, ACTIVE/VALID and actual governed provenance against the pending expected configuration using the existing verifier. Atomically finalize the existing installer receipt only after verification; retain administrative provenance and the canonical receipt selector; return the dependent-effect handoff from the canonical owner, not a serialized second result history. Keep the original pending request until verified finalization (FD-43/88A). No new semantic result carrier. Report invalid input, candidate rejection, operational failure and post-commit verification failure explicitly. A successful administrative setup with outstanding semantic effects is not full lifecycle completion; return exact effects/contexts/receipt selector for ordinary agent re-establishment without a second participation reconsideration. The installer does not interpret source meaning or write semantic conclusions.
4. Verify Version-2→Version-3 cutover against retained route/support changes using the existing engine; preserve historical receipts and descriptive understanding, no old graph translation. Verify fresh-process use, idempotent rerun, changed input revision, stale expected-version conflict, partial/multiple active-member conflicts, post-commit recovery, and actual affected semantic support. Exercise binding-only kind/status changes, removed bindings, unchanged bindings, equivalent pre-existing binding reuse, explicit authority support in descriptive conclusions and cross-repository premise closure. Assert existing route identity and structural health do not change solely because authority currency changes; do not force unaffected support stale. Do not conflate runtime health with authority-support currency or semantic completeness.

**Gate:** one installed command executes fresh governed setup and a second invocation with changed input performs the correct revision; unchanged input does not increment version. Exact public status, provenance, receipt replay, route selection and dependent effects are verified. Ordinary installation, hooks and runtime open remain non-activating.

### S-PUBLIC-01 — Close FD-88B public projection

Reuse existing internal FD-71 and candidate findings. Implement the fixed public vocabulary and service-boundary projection in FD-88B/TD §17.1; public results must not serialize internal reason enums, declaration locators, routes, authority payload or per-path provenance. Cover status, candidate graph/validation, directory/semantic view and unavailable results, including detail/recovery text. Regenerate the public schema from canonical types. Keep internal reasons available for resolver/effects and do not change the graph semantics. Do not add a public operation. Test mapping completeness, structural status invariants and generated-schema absence of internal details.

### S-PUBLIC-02 — Close FD-88C directory continuation

Use existing paging conventions and exact directory resolution. Retain `after`/`next_after` on the existing directory selector/view, backed by the single PUB-04 selection and ResultPage; bind exact repository, directory, selection and declaration version/identity, return next fitting page, reject stale or mismatched continuation, retain complete unresolved state and constant-size omission. No second resolver or impact API. Ensure response budget remains measured, no arbitrary ceiling increases, no zero-progress continuation, and semantic orientation remains bounded. Test all placements recovered once in order, stale token and budget cases. The corrected TD §17.1 response example must satisfy the existing model invariants; no model-validation loosening. Preserve closed over-fetch remediation and deferred public impact scope.

### S-VERIFY-01 — Reconcile acceptance and deliverable guidance

Preserve corrected FA-13's Version-3 invariant and sibling exclusion evidence, and FA-23's internal reverse-dependency traversal and compact public surface; do not reinstate the deferred impact API or retired V2 declaration grammar. Implement or extend executable FA-67–72 as specified by amended FD §15, preserve live tests for other rows, reconcile installer and host skill instructions, regenerate only through canonical generation tooling. The skill invokes governed initialization once and handles actual input defects or semantic handoffs; it does not ask an agent to build Span's metadata or manually ACTIVATE. Public examples clearly identify planned syntax until implemented. Record exact test names and status only after evidence. Run focused suites on modified owners.

### S-VERIFY-02 — Installed end-to-end acceptance

Use the existing non-editable installed-MCP lane and neutral temporary repositories. Fixture setup may author canonical documents and valid classification files only; it must not create declarations, authority bindings, bootstrap, candidate payloads, store registration or participation. Start from an empty data directory; invoke installed `span-install` with the declared input once, then use the installed public API only to inspect the result and perform ordinary runtime verification. Include a root P0, shared ancestor, sibling scope, cross-repository governing reference, exclusion and non-default authority. Prove exact derived governance and bindings/provenance; root/nested/sibling retrieval and paging; public finding vocabulary; a fresh process; unchanged rerun; changed-input revision; previously ACTIVE V2 revision; affected and unaffected normative support; binding-only kind/status/removal effects including explicit descriptive authority dependencies and premise closure; equivalent independently owned binding reuse, ancillary section/span preservation and exclusion preservation; raw input formatting changes with identical derived configuration do not increment the version; receipt handoff; invalid input before mutation; interruption at each pending-intent/provisioning/acceptance/final-receipt boundary and same-input recovery without duplicate participation; stale/mismatched recovery conflict; concurrent governed and ordinary installer/maintenance ownership with non-mutating rejection and recovery after owner exit; unchanged route identity and structural health for authority-only currency changes. Verify ordinary install without input and no-write modes do not activate. No manual activation hidden in a fixture or a probe. Lower-layer tests may use constructed carriers only when that layer is the subject.

### S-VERIFY-03 — Full exact-candidate closeout

Run repository-prescribed full Python suite, Ruff, Black, typing ratchet, plugin suite, generated schema conformance, distribution build and installed-MCP acceptance. Record exact command, commit/tree, results, measured budget change and sanitized evidence in the existing acceptance/release record; no raw captures in Git. Do not lower a valid gate or mark planned rows complete. Check all old manual setup instructions and obsolete options have been removed from governed installation; check no new parallel carrier, writer, resolver, compatibility route, semantic interpretation or fourth MCP tool. Independent review and tasks 14–17 of the release programme remain open until their own evidence/authorization. No publication or live adopter mutation authorized here.

## 3A. Field-remediation amendment — 2026-11-27

**Evidence and disposition.** The original S-DOC/S-INIT/S-PUBLIC/S-VERIFY
programme delivered the one-input initialization and passed [full CI run
45907630622](https://github.com/pontivus-com/span/actions/runs/45907630622)
at `261d055b4c2b` (1,021 passed, 1 skipped, 186 subtests; typing, lint,
format, distribution and host plugin gates passed). This is prior candidate
evidence, not proof of the new amendment. The adopter agent reports final
version 8 ACTIVE/VALID, strict acceptance, 30/30 directory checks and
idempotency. These local observations are reported, not independently
verified. Its inferred scope/layer/parent decisions and self-referential
verification were repository-input errors; no change to the semantic boundary
or classification grammar is justified. A placement may have multiple
governing references. The reported obsolete Pontivus-local guide and independent
semantic reconciliation remain adopter work, not Span production tasks.

**Owner-reported field scale (2026-11-27).** The report attributed to
`card.2026-11-27-span-beta5-local-install.json` describes the approved
`261d055b4c2b` Legal installation failing with
`unknown authority binding locator` for a readable existing path, followed
by pending intent and generated declarations requiring recovery. Legal
requires well over 1,100 authority bindings according to the owner; the
card and exact distinct-locator count have not been independently inspected.
Source inspection confirms that `inventory_evidence` paginates distinct
locators using `max_evidence_units=96`, not `max_results=250`; the latter
is another query bound but does not control this inventory path. The defect
is the administrative first-page consumer, not the query policy. This
corroborates FIELD-01 and FIELD-02, not a new implementation task. Neither
a configurable installation cap nor a higher retrieval bound is authorized.

**Follow-up adopter feedback (2026-11-27).** The owner reports a successful
168-placement Legal installation at `8d6548d71f49`, previously failing at
101 placements; healthy ACTIVE reports `not_required`, and directory retrieval
worked with up to 99 placements per page. These are reported field observations,
not independently captured evidence or distinct authority-locator counts.
Exact candidate [CI 45924871018](https://github.com/pontivus-com/span/actions/runs/45924871018)
passed 1,035 tests, 1 skipped, 218 subtests, zero typing errors and distribution
verification. The prior recovery boundary evidence obligations remain open.
The reported whole-document classification correction is adopter-owned;
the Legal document was not retrievable from its default branch. Do not infer
authority or alter the classification contract to compensate.

Follow-up source findings at the exact green candidate: FIELD-04, checkout
`venv.py` omits the existing build generator and synchronization hashes only
Python sources; version-only distribution checks are insufficient for exact
identity. FIELD-05, OpenCode `span-hooks.js` prompt readiness latches on an
`_ask` suffix without complete current intended-tool observation. FIELD-06,
`cli.py` checks classification/one-shot compatibility after receipt-dependent
checks and discards conflicting option names. FIELD-07, administrative
`readiness.py` emits raw graph reason values (lines 381/493/677) and interpolates
exceptions in actions (716/729). These are source-supported output boundary
risks, not evidence that MCP currently leaks them. FD-27/88B and lifecycle §5
remain binding; administrative guidance is corrected under FD-88A. G5/G8,
A2/A8/A9, F6/F8/F10/F12, L8 and lifecycle §7.1 justify the follow-up;
Layers 0–2 require no new requirement.

Static inspection of the exact field baseline confirms three distinct defects:

| Finding | Root cause at field baseline | Governing correction | Task |
|---|---|---|---|
| FIELD-01 | `service/administration.py:20–85` consumes the first page of `inventory_evidence`; `service/bounds.py:50–57` and `shell/evidence_source.py:137–169` establish the 96-unit evidence page, not an installation limit. Both seed and binding consumers can reject valid later locators. | FD-54, FD-88A; TD §20 | S-FIELD-01 |
| FIELD-02 | `shell/install/governed.py:461–501` records pending ownership and publishes generated files outside the data directory; `shell/install/recovery.py:335–405` restores only listed data artifacts. Restoring the prior receipt loses pending ownership without reconciling generated paths or absence. | FD-88A; TD §17.2 | S-FIELD-02 |
| FIELD-03 | `shell/readiness.py:817–844` always reports `requires_governed_install`, irrespective of actual state. | FD-94; TD §17.2 | S-FIELD-03 |

**Session finding traceability (acceptance closeout OPEN).** The following
maps the reported defects and their review refinements to their existing
design owners and executable work; it is not another task or acceptance
programme. The owner-reported Legal-scale failure is part of FIELD-01/02.
The adopter's classification decisions, obsolete local guidance and semantic
reconciliation remain repository-owner work as noted above.

| Finding | Functional authority | Technical mechanism | Task and acceptance |
|---|---|---|---|
| FIELD-01: valid authority rejected above evidence page, including Legal scale | FD-54, FD-88A | TD §20 exact validation, no administrative cap | S-FIELD-01.1–4; FA-68/69 |
| FIELD-02: orphaned generated declarations and incomplete restore | FD-88A | TD §17.2 preimages, absence, scoped restore and accepted-intent recovery | S-FIELD-02.1–7; FA-70 |
| FIELD-03: misleading activation guidance | FD-94 | TD §17.2 observational guidance | S-FIELD-03; FA-70 |
| F-01: ownership check releases before restore | FD-88A | TD §17.2 continuous recovery isolation | S-FIELD-02.5; FA-70 |
| F-02: independent-write proof insufficient | FD-88A | TD §17.2 complete logical affected-state proof | S-FIELD-02.6; FA-70 |
| F-03: unrelated stores at risk | FD-88A | TD §17.2 exact affected scope | S-FIELD-02.6; FA-70 |
| F-04: stale pending guidance in final receipt | FD-94 | TD §17.2 final receipt composition | S-FIELD-03 F-04; FA-70 |
| F-05: incomplete or combined instance observation | FD-82/83/94 | TD §17.2 complete per-instance observation | S-FIELD-03 F-05; FA-70 |
| F-06: insufficient interruption coverage | FD-88A, acceptance 70 | TD §17.2 durable recovery transitions | S-FIELD-02.7; FA-70 |
| FIELD-04: installed build identity incomplete | FD-88A; acceptance 73 | TD §20 installed identity | S-FIELD-05; FA-73 |
| FIELD-05: stale or partial host reachability | FD-49/52/53/58; acceptance 74 | TD §§15, 22.3 | S-FIELD-06; FA-74 |
| FIELD-06: late/ambiguous invocation conflict | FD-88A; acceptance 75 | TD §20 argument owner | S-FIELD-07; FA-75 |
| FIELD-07: private diagnostic values in administrative readiness | FD-27/88A/88B; acceptance 75 | TD §20 output projection | S-FIELD-03/07; FA-71/75 |

S-FIELD-04 closes the entire mapping with executable evidence, not historical
CI or a successful count-only installation.

### S-FIELD-01 — Exhaustive exact administrative authority validation

**Status:** VERIFIED at `49f43b8798fd` ([CI 45922217648](https://github.com/pontivus-com/span/actions/runs/45922217648): 1,024 passed, 1 skipped, 186 subtests; zero-error typing and distribution passed). **Owner:** existing
`service/administration.py` and installer preflight/provisioning composition,
existing EvidenceSource port. The exact-locator validator and installer
preflight are implemented; unit and installed field-scale regressions added.
Test-line ratchet records the measured added regression lines (189); no
delivery or semantic budget changed. S-FIELD-02–04 remain open.

1. Implement the exact unbounded-by-delivery validation mechanism in TD §20.
   Replace first-page inventory consumption for both ordinary seeds and bindings.
   Reuse the canonical observed reference for seeds, preserve supplied canonical
   binding identity and every binding attribute. Distinguish actual missing,
   unreadable, wrong-repository, duplicate and provider-failure outcomes.
2. Validate every explicit ordinary replacement and the entire final
   reconciled governed authority configuration in read-only installer preflight
   before pending publication or setup mutation, and reuse the same validator
   at provisioning. No shell duplicate, larger query bound, caller batching
   or partial registration. Omitted ordinary families preserve existing state;
   explicit empty families clear it.
3. Add service and installed tests with more than the existing maximum
   evidence-page count of distinct locators, including both ordinary seed/
   binding input and document-only governed setup. Exercise duplicate
   locators with distinct section/span binding identities, invalid locator
   beyond the old first page, foreign identity, unreadable/provider failure,
   identity retention, and complete rejection before repository-state or
   generated-artifact mutation. Preserve the surviving admission-bound and scope tests.

4. Add a synthetic installed governed initialization fixture with more than
   1,100 distinct valid authority locators and their canonical bindings,
   exceeding both numerical query bounds without changing either. This is
   owner-reported field-scale regression evidence, not a capacity threshold
   or assertion about the adopter's distinct-locator count. Verify the exact
   complete persisted binding set by canonical identity and attributes and
   the complete placed document coverage, not by an admission count or a response bound alone. Repeat identical
   input without a duplicate participation write; test a missing/unreadable
   locator late in the large set and prove rejection before pending intent,
   generated declarations or repository-state mutation. Use the existing
   installed acceptance lane; the real adopter corpus retest remains the
   separate owner-authorized gate in S-FIELD-04.

**Gate:** exact valid set registered and retrieved, no truncation and no
delivery-budget change; exact invalid input diagnosed before setup mutation.

### Review closure — 2026-11-27

Independent static review at `8066997d18f2` confirmed FIELD-01–03 and
identified six implementation-contract gaps. F-01 continuous isolation
(`recovery.py::_assert_quiescent` releases its lease), F-02 complete store
proof (`backup_io.py::database_facts` is not a write-history oracle), F-03
affected scope (full backup includes unrelated stores), F-04 pending versus
final receipt (`cli.py::_build_receipt` embeds pre-finalization verification),
F-05 instance-qualified membership (`readiness.py::probe_active_functional_pyramid`
iterates CLI roots), and F-06 durable-boundary fault injection are closed at
design/task level below; no production correction or executable proof yet.

### S-FIELD-02 — Restore pending governed setup without orphaned ownership

**Status:** IMPLEMENTED IN CANDIDATE, VERIFICATION OPEN. **Owner:** existing installer receipt, governed artifact
publication and full installation backup/restore owners. Focused diagnostic run
[45923069189](https://github.com/pontivus-com/span/actions/runs/45923069189)
passed 154 tests and 21 subtests on the formatted working tree; two typing
diagnostics and formatting were corrected before the full CI candidate.
The measured test-line increase is 459 and the lifecycle module increases by
four lines (1913) to bind connection lifetime to ownership; the existing
AST gate records those measurements, not delivery limits. Depends on S-FIELD-01
for the corrected preflight boundary, not for ownership semantics.

1. Implement TD §17.2's verified pre-setup artifact/absence protection in the
   existing backup manifest, including fresh setup with no existing DBs.
   Capture all planned generated-path preimages, exact root identity and
   absence, and bind backup identity/digest to pending intent before mutations.
   Reuse existing manifest/carriers, atomic publication and administrative lock.
2. Extend the existing `--restore-backup` confirmed operation. For an
   unaccepted pending request, verify the exact baseline backup, all path/
   digest/ownership and store-state preconditions, including no independent
   writes to newly created stores. Take the verified pre-restore snapshot
   with generated bytes. Persist restore intent in the pending receipt, then
   reconcile only proven generated paths and affected data artifacts; restore
   present/absent state, verify, and publish the restored receipt last. Preserve
   previous accepted sources and independently owned material. A modified,
   unknown, missing required preimage, wrong backup, or unverifiable write
   history is a named conflict. Never blindly delete or adopt files.
3. Resume the same restore after interruption before final receipt replacement,
   without reconstructing intent or choosing another backup. Accepted pending
   participation is a separate branch: query its original receipt and preserve
   accepted effects, complete/replay rather than abandoning it. Retain ordinary
   recovery scope outside pending governed setup; do not introduce another
   recovery operation or receipt.
4. Exercise installed failures after pending intent, after generated sources
   and after one member provisions but before participation acceptance, both
   fresh and existing installations. Prove changed-input initialization can
   proceed after verified abandonment without manual generated-file cleanup,
   and that prior bootstrap bytes, prior authority, active membership,
   historical sources and independent bindings are preserved. Inject restore
   interruption before final receipt and prove idempotent continuation. Test
   modified/unowned artifacts, symlinks, wrong backup, unrelated/new store
   activity, missing preimage and accepted-but-incomplete recovery. Verify
   the competing-mutator and same-input replay tests remain green.

5. F-01: implement TD §17.2's shared runtime/exclusive restore store-use lease
   in the existing ownership shell; cover context and installation runtime,
   hooks and provisioning, with stable canonical lock identity, lock order
   and lifetime. Keep SQLite handles through inspection/snapshot/in-place
   restore; test idle runtime, racing admission after quiescence, absent
   store retirement and alias paths. Existing ordinary installation semantics
   remain unchanged; no runtime can enter an exclusively held recovery.
6. F-02/F-03: record exact prior/planned canonical seed/binding configuration
   and selected store scope in pending, including ordinary selected members.
   Protect baseline/pending before the first remaining protected mutation in `cli.py`; remove provider-pointer publication and its current-format planned/preimage fields. Preserve verified legacy pointer preimages only for original pending recovery per TD §17.2;
   reuse baseline on retry. Implement complete logical state proof at
   the existing SQLite/backup owner as defined in TD §17.2. Test independent
   writes to existing and fresh stores (including same counts/max revision),
   unrelated repository C modified after A/B setup, independent shared-store
   changes, missing/reaped acceptance receipt, unchanged-request/no-op and
   unexplained store creation. Preserve unrelated state or conflict before
   effects; no whole-backup copy loop for abandonment.
7. F-06: inject interruption after baseline capture before pending, after
   pending before protected effects, after each generated-file
   publication, after each store creation/registration, after restore snapshot
   before restore intent, after restore intent, after each generated-file
   restore/removal, after each store restore/removal, before and after final
   receipt publication. Resume in a fresh process; assert allowed states,
   unchanged original backup/snapshot identity, absence, exact restored
   state, preserved ownership and no duplicate participation write. Wrong
   backup, unexpected bytes or competing state must fail closed. Include
   fresh and existing installations, and accepted-but-incomplete replay.
   Do not accept dependent recovery work if proof or isolation cannot be established. Independently test the retired-provider maintenance path under S-INIT-02; no new pointer-write checkpoint.

**Gate:** exact restored state and ownership verified or explicit recoverable
conflict; no orphaned generated files, lost accepted obligations or duplicate
participation write. No operator reconstruction of internal provenance.

### S-FIELD-03 — Correct observational initialization guidance

**Status:** IMPLEMENTED IN CANDIDATE, VERIFICATION OPEN. **Owner:** existing readiness and installed verifier
projection; depends on S-FIELD-02 for restore-intent guidance.

Diagnostic run [45924116947](https://github.com/pontivus-com/span/actions/runs/45924116947)
passed 165 focused tests and 30 subtests on the formatted tree. Its six
Black corrections and both collection typing fixes were applied in
`5884e4a1f251`; the temporary workflow was removed. An additional source
review consolidates live registration and recovery's isolated expected-state
registration in the existing service owner, and both readiness projections
in one composition helper. These extractions preserve the canonical carriers,
store writer, core graph evaluator and public bounds (FD-88A/94; TD §17.2).
The measured test-line ratchet grows from 34,759 to 35,091 (+332 lines),
covering readiness, finalized receipt agreement and restore interruption tests;
no architectural gate or delivery limit changes. Full installed CI is required.

Implement the TD §17.2 projection using existing observed state and complete
active membership, with the exact documented status/action behavior. Remove
the unconditional hint, preserve the ordinary descriptive installation
contract and strict acceptance checks. Reuse the projection for doctor,
installed verification and receipt; no additional semantic state or graph
algorithm. Test every defined state, including mismatched provenance,
incomplete membership observation, healthy ACTIVE, pending setup/restore,
EXCLUDED, eligible UNCONFIGURED and unavailable. Assert observational
verification does not mutate stores, receipts or generated files and that
healthy ACTIVE never requests another initialization.

F-05: in the existing readiness/installed verifier composition, expand the
retained membership by exact ACTIVE instance/version from the existing store
and registered roots, not CLI target selection; evaluate independent instances
separately through the existing graph owner. Cover partial selection,
missing/inaccessible members, changing version, cross-repository graph and two
independent ACTIVE instances. Assert no synthetic combined graph.

F-04: retain actual pending guidance in pre-finalization strict verification.
Build the candidate finalized receipt through `governed.finalize`, then use
the same diagnostic projection and observed facts with that candidate
receipt/provenance context before atomic publication, per TD §17.2. Do not
override status in CLI or publish success for an incomplete state. Test a
healthy completed receipt against fresh doctor and strict verification;
inject failure before publication and confirm pending guidance persists.
Test descriptive UNCONFIGURED with and without explicit governed intent.

**Gate:** coherent observed guidance and verification result across all
administrative outputs; no false initialization requirement or false readiness.

### S-FIELD-05 — Verifiable installed runtime identity

**Status:** IMPLEMENTED IN CANDIDATE; VERIFICATION OPEN. Authority FD-88A, acceptance 73; mechanism TD §20.

- Reuse the existing build generation and package-data owner in checkout and
  distribution paths; prove actual installed identity, not requested checkout
  revision or package-version equality. Detect missing, stale, changed and
  unverifiable identity before claiming exact install acceptance. Keep clean/
  dirty source provenance honest. No generated identity edits, new identity
  carrier or copied receipt value as proof.
- Exercise fresh and reused environments, same-version different builds,
  generated identity missing/stale, dirty and unknown source, distribution
  installation, and read-only verification. Assert observed identity agrees
  with the installed artifact and requested build where verifiable. Expose
  only meaningful operator-facing provenance and actionable failure; do not
  expose build internals in MCP or require an agent to correlate receipt internals.

### S-FIELD-06 — Correct host reachability observation and reconnection guidance

**Status:** IMPLEMENTED IN CANDIDATE; NATIVE DELIVERY EVIDENCE OPEN. Authority FD-49/52/53/58, acceptance 74; TD §§15, 22.3.

- Correct the existing adapter observation of the intended installation's
  complete native L8 tool set. A partial or foreign catalogue, lost connection,
  re-registration or stale prior observation is not readiness. Use documented
  native host capabilities; unsupported refresh requires explicit restart or
  fresh-session guidance. Do not own transport lifecycle, add discovery tools,
  increase polling limits as a fix or introduce persistent readiness state.
- Test cold start, partial/foreign catalogue, disconnect after readiness,
  re-registration, reconnect, unavailable native refresh and fresh-session
  delivery. The notice identifies unavailable capability and supported user
  action, never raw transport exception, private event state or internal names.
  Record native authenticated delivery evidence separately under FD-53; adapter
  simulation is not that evidence.

### S-FIELD-07 — Deterministic invocation validation and public administrative guidance

**Status:** CANDIDATE IMPLEMENTED; OUTPUT AUDIT AND VERIFICATION OPEN. Authority FD-27/88A/88B, acceptance 75; TD §20.

- Move compatibility validation into the existing argument-validation owner
  before state-dependent checks or effects. Cover every incompatible operation
  with classification input and applicable related options; name the actual
  public flags, conflict and supported next invocation. Preserve valid modes,
  dry-run and read-only behavior. No duplicate checks or new command grammar.
- Close FIELD-07 at the readiness/projection owner: inspect all affected
  verifier/doctor, install, recovery and host notice outputs for internal
  finding codes, raw exceptions, private generated paths and bookkeeping.
  Reuse canonical public findings and expected failure projection; retain
  detailed diagnostic evidence internally. Do not remove a public user-input
  coordinate or supported backup/receipt reference necessary for recovery.
  The retained on-disk receipt is internal recovery evidence, not a new API.
- Exercise structured and human-readable output, including nested detail,
  recovery/action fields and errors before final publication; assert stable
  actionable causes and absence of private diagnostics with deliberately
  distinctive internal test values. Preserve existing FD-27/88B MCP schema
  and installed negative leak tests. No new carrier/DTO, aliases, semantic
  state, writer or public API. Run the complete existing CI unchanged.

Follow-up diagnostic [45935760895](https://github.com/pontivus-com/span/actions/runs/45935760895)
passed 157 focused tests, 14 subtests, 15 plugin tests and zero-error typing
on the formatted candidate. Measured test lines increase from 35,091 to
35,140 (+49 lines), recording the added and consolidated identity, invocation,
verification and recovery regressions; no architectural limit is raised.
The longest function is 131 lines, below the existing 141-line ceiling.
The temporary diagnostic workflow is removed before final full CI. Simulated
host catalogue observations do not establish live authenticated delivery.

**Preview executable-selection investigation (release programme follow-up).**
S-FIELD-05 owns the reported custom binary-directory collision; S-FIELD-06
and the managed-host preview gate consume its verified outcome. Reproduce in
an isolated GitHub Actions fixture with an existing Span executable earlier
on PATH and a distinct verified preview executable in the configured binary
directory. Inspect the actual registration executable for each selected host
and the launched build identity; do not infer either from the requested
version or install receipt. If registration resolves the wrong executable,
correct the existing registration/verified-install identity owner, not host
launch behavior with a second resolver or fallback. Require failure-before
and fix-after evidence, preserve ordinary install and custom-directory
behavior, and record exact source/run evidence against FA-73/74. No defect
cause or completion is asserted before reproduction; isolated native host
preview remains separately required.

**Source increment (verification OPEN).** At `9b784118afd0` registration
and doctor no longer resolve the managed executable from PATH; the
configured exposed console-script path is shared with the existing link
owner, and doctor rejects an exposed path resolving to a different runtime.
The existing OpenCode registration regression now exercises a competing
PATH executable and the shared Codex/Claude command construction; the
installed cross-repository journey launches the registered OpenCode command
under an isolated competing PATH. Native authenticated host delivery and
exact-candidate verification remain open; no gate is closed by these changes.

Closeout review of `6d66e89ad222`: [CI 45935891140](https://github.com/pontivus-com/span/actions/runs/45935891140)
passed 1,035 tests with 2 failed acceptance-matrix checks (FA-73–75 were
unmapped and the ordinal assertion stopped at FA-72). It did not establish
acceptance. Review findings F01–F12 also identified inconsistent exact-build
proof, unproven host reachability, private administrative diagnostics and lost
public coordinates. The follow-up retains the initial requested identity until
receipt publication, requires identical installed sources without obsolete
files, reports catalogue uncertainty rather than live readiness, uses existing
typed rejection/public finding owners, and retains public document coordinates.
The matrix now requires all 75 cases with live executable references. The
prior discriminator test now requires rejection plus file/item coordinates and
exclusion of internal type names; its rejection contract is not relaxed.

[Diagnostic 45943190670](https://github.com/pontivus-com/span/actions/runs/45943190670)
passed 196 focused tests, 41 subtests, 15 host tests, Ruff and zero-error
typing on `aab049f3426b`. Test lines measured 35,221; the added authority
provider diagnostic regression contributes 19 lines, for a candidate
ratchet of 35,240 (+100 over 35,140).
All other architectural ceilings remain unchanged; longest function measured
131 lines. Final CI must establish the exact candidate and confirm the
measured ratchet. The temporary workflow is removed. The adapter cannot
attest a live authenticated connection from catalogue names; native delivery
evidence remains OPEN. Exhaustive operator-output and recovery-boundary
acceptance, independent review and DCO sign-off remain OPEN.

### S-FIELD-04 — Exact-candidate regression and acceptance closeout

**Status:** OPEN. Depends on S-FIELD-01–03 and S-FIELD-05–07.

- Extend the existing FA-68 and FA-70 evidence mappings (and FA-67/69
  installed evidence where exercised) in `docs/functional-acceptance.md`
  with the actual executable test names; do not create a parallel acceptance
  matrix or claim new evidence before execution.
- Reconcile affected installation, recovery and host guidance in their
  existing derived owners (`docs/install.md`, `docs/recovery.md`, relevant
  onboarding/skill references). Describe the single input, exact validation,
  actual recovery choices and observed readiness. Do not document 96 as an
  authority cap. Do not introduce a second grammar or activation command.
- Run focused tests and the existing non-editable installed-MCP lane, then
  full CI on the exact candidate per S-VERIFY-03. Retain original green
  acceptance, public pagination, route/authority separation, CAS/replay,
  and semantic effects; no weakened gate, increased delivery ceiling or
  invented ratchet value. Record exact revision and sanitized results.
- Map F-01–F-06 to exact executable tests in FA-70 (and FA-68/69 where
  applicable); record failure-before/fix-after evidence for continuous
  ownership, independent writes, scoped restoration, finalized receipt,
  per-instance membership and every durable interruption boundary. Retain
  original tests and prove no newly introduced administrative deadlock.
- Independent review checks FIELD-01–07 and F-01–F-06 against the amended
  design. Map FA-73–75 to executable tests and native delivery evidence where
  required; audit public outputs including free text against FD-27/88B/88A.
  Preserve existing FA-71 schema and installed-wire evidence.
  A controlled local retest of the real adopter corpus is the next adopter
  gate; no publication, release tag, merge or live adopter mutation is
  authorized by this amendment.

**Gate:** all field fixes demonstrated by executable evidence; complete
candidate CI green, then owner-authorized local Beta-5 retest. Prior green
CI and the adopter's reported version 8 are not closure of FIELD-01–03.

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

Owner-reported installed runtime (not independently reproduced): parent-relative
queries into two nested member directories returned 7 root placements, versus
47 and 74 from equivalent member-relative queries. This is a plausible but
mis-scoped RESOLVED answer, not proof of a missing declaration or a graph defect.
The directory service currently calls _active_participation on the supplied ID,
then passes the same ID and relative path to the pure resolver. The filesystem
existence check permits nested paths but does not establish owner. Registry
roots already exist; no new metadata or adopter shim is required.

Adopt existing directory selector with server-side ownership resolution, not
a new root-relative selector, root map in status, or adopter path rewrite.
Strict nested roots are intentionally supported; only non-unique deepest
ownership is ambiguous. Registered ownership precedes participation (including
a nested registered repository in another instance or UNCONFIGURED/EXCLUDED);
never combine ancestor and child governance merely by filesystem nesting.
Owner decision (2026-11-27): return the resolved owner and all governance
locations in the outermost registered parent root's coordinates, regardless
of whether the parent or member addressed the directory. This includes the
selected directory, every document path, placement scope and finding directory;
the member-root scope is its prefix from the parent, not `.`. The public
placement/path carriers in lifecycle §4.1 are the sole projection; keep
canonical owner-relative identities internal, never publish duplicate local
and translated paths. Explicitly qualify references outside that root tree
by their own registered root; never use absolute paths or traversal. The
directory contract is distinct from automatic rewrites of semantic identity:
audit ordinary surface/reference obtain, evidence admission, record scope,
changed-scope reconsideration and hooks for the same namespace assumption;
document exact ownership semantics for each before any broader change. Do not
silently reroute a retained revision or split a write across owners. Existing
classification scope and document authority remain independent.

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

**PUB-03 — Exact complete effects (API-16/20): OPEN.** Keep shared traversal and premise closure, exact per-ref causes rather than surface reason bleed; compute complete affected membership before fitting and before issuing contexts; interrupted traversal is Unavailable, not partial success. Preserve accepted replacement lineage, exact successor/disposition and original per-ref reasons. Re-qualify pinned refs only, same position for ChangedConclusion/EffectDisposition with indivisible complete live qualification (FD-55), context per actionable repository. No unaffected inventory; retain exact considered/affected surfaces and causes. Complete disposition-aware retention in ordinary and installation namespaces: service obtains exact expired candidates, evaluates shared support/disposition under existing transaction-bound owners, shell deletes only approved identities after recheck. Retain outstanding or unverifiable effects and exact accepted receipts needed by pending governed administrative handoff beyond expiry (FD-43); reap only elapsed window, verified no outstanding effects and no unresolved pending owner. Observe pending identity under TD §13 transaction/recheck; finalized provenance is not a pin. Context expiry removes membership only. Reconcile index/cursor/receipt retention. No expiry-only installation deletion or indefinite coordinate-presence proxy; no duplicate evaluator. Gate: complete branching/deep/cyclic cross-repo effects, distinct per-ref reasons, successor/current/noncurrent/unavailable/withdrawn dispositions, restart, expiry before/after settlement, fault/concurrent reaping, accepted pending with zero effects after expiry, missing/unreadable pending evidence, finalization race, finalized disposed expiry with valid provenance, finalized outstanding retention and no duplicate retry; FA-24/25/38/41/70.

**Detailed gate:** Preserve I-01/13/15/28/30/48: pure frontier/visited/reason decisions, direct seed reached as indirect dependent, genuine multi-reason ref, containment-only entry, legacy unknown cause, injected interruption before/during traversal and precommit participation failure. No context issuance on interrupted traversal; preview writes neither contexts nor delivery state. One traversal/projector for ordinary, participation, record effects and preview.

**PUB-07A — Canonical persisted contract and transaction prerequisites: OPEN.** Include S-INIT-02 administrative receipt conversion/custody: canonical receipt selector/provenance under TD §17.2, including finalized legitimately expired receipt with independent acceptance/disposition proof; unresolved pending/unknown history holds conversion. No duplicate rendered result histories or unverified loss. Existing actual deployment receipt indicates 15/1, not verified live schema or 16/2 candidate compatibility. Complete existing schema 16/2 cutover under TD §§12–14/19, including ordinary/installation receipt exact accepted facts, shared canonical selection branches and typed positions, admission binding and origin/owner arbitration prerequisites. Preserve supported historical identity and accepted effects; explicit unavailable for unrepresentable historical detail, never fabricate. Use existing staged coordinated migration, publication/rollback and mixed-state refusal; no parallel store or runtime compatibility grammar. Implement the complete target and verify the existing offline transition using isolated fixtures under TD §14's owner-directed separation. Distinguish the completed format from incompatible existing 16/2 previews; actual preview/archive compatibility and any additional authorized conversion remain deployment gates. Existing schema numbers do not establish compatibility. Install-main + attached owning repository transaction, no nested competing BEGIN IMMEDIATE. Gate: migration preservation of supported schema histories, rollback/fault injection, CAS/replay/concurrency, cold activation, exact receipt/context identities, schema/typing and historical equivalence. PUB-02/03 pure facts/effect rules precede dependent cutover; implementation can proceed as one integrated increment.

**Detailed gate:** Preserve I-01/04/07/08/11/13/15/18/21/39/41/44. Test every supported source schema and installation 1→2, existing 16/2 candidate exact replay or approved offline conversion, refusal of incompatible candidate shapes before runtime, exact historical key/digest and accepted effect or HistoricalAcceptanceDetailUnavailable, original origin = canonical owner for pre-addressing records, no invented aliases. Check exact historical administrative conversion for retained, expired/disposed, missing pending and unknown-disposition receipt cases; interrupted atomic publication and preservation of sole surviving evidence. Check offline metadata-only source observation import, isolated archive/export and deployable backup custody; no legacy body becomes active. All affected persisted-carrier work is one integrated cutover, no incompatible committed runtime, SQL in service, shell semantic callback or nested independent writer.

**PUB-04 — Bound exact result delivery (API-04/07–09/16/21/22): OPEN.** Retire orphan `service/discovery/inventory.py::_read_units_within_bytes` and its export/unused `read_evidence` after reachability confirmation; keep `enumerate_target_inventory` and exact transient `read_exact` for support and administrative validation. Coordinate with S-INIT-02 removal of unused locate/neighbors/navigation models/ports/exports/codecs and provider-specific tests; preserve shared evidence/containment primitives and all legal lifecycle behavior. Complete core/model/answers.py, delivery.py, core/paging.py, service/continuation.py and existing persistence/encoder owners per P2 §4.1, FD-54–57 and TD §13. After the applicable S-DOC-01 consumer necessity check, establish full selection independent of response bounds; implement only P2 §4.1's closed consumer-purpose/family/parent allowlist. No generalized field inventory or recursive paging. Ordinary Answer/Gap, ambiguity, embedded governance, snapshot/receipt audit, governance status/candidate/receipt, accepted results and completed Changed/Challenged delivery use one typed selection/position/fitting mechanism; integrate PUB-05/06/07B/08. Initial minimum subject/classification/support/receipt/context and primary content first. All selected semantic items recoverable, nested canonical parents, deterministic complete order, constant omission metadata, no overlap/no progress, final cursor absent. Do not page admission outcomes or source content; admission metadata must fit before new binding, explicit narrower selection where necessary. Pure-read fingerprint includes exact selector, scope, version, ordered coordinates and semantic state (not clock); reject changed pure reads. Effect positions retain immutable selected membership and re-qualify whole live qualification at same owning position, including refreshed usable contexts and disposition; no nested mutable qualification positions. If indivisible unit too large, FD-57 names exact blocked coordinate and recovery, does not advance or dispose. No new traversal/restart token. Receipt recovery after manifest loss for accepted writes. Persist only reference identities/coordinates, no copied semantic text or source bodies. Remove _fit_answer/_fit_gap/_fit_functional_pyramid/_replace_answer, bare Answer.references omission inventory, orphan Changed.unaffected, separate history binding/token and superseded history fitting as replaced; trace internal EvidenceUnit, EvidenceInventoryPage, read_evidence, _read_units_within_bytes, EvidenceLineRange and codecs, remove orphaned content-delivery mechanisms without removing legitimate observation/declaration reads. Gate: exact reassembly against canonical full selection across every P2-declared collection (including nested verification/challenge/support/effect/embedded governance), actual encoded size both MCP channels, large/indivisible units, unchanged replay/restart, stale pure state, changed effect qualification, lost accepted delivery, no forbidden content; FA-10/14/24/28/66/71/72.

**Detailed gate:** Preserve I-01/02/04/13/15/16/18/21/28/35/36/39. Test forged/missing/wrong cursor, every permitted and disallowed family/collection/parent, variant switches and growing/shrinking/reordered qualification at effect offset, oversized whole qualifier without progress, prior issued position reuse, pure read expiry vs retained effect obligation, unchanged complete-record round trip, single run with many observations/limitations and single challenge with many targets/dispositions, constant omission size, pure preview no writes, exact byte parity; accepted manifest receipt pointer only. Member declaration evidence only in immutable receipt, not unrelated status/candidate inventory. Test concurrent disposition/reaping under locked typed capabilities.

**PUB-05 — Select status and relevant verification (API-05/06): OPEN.** service/surface_status.py, answer.py and shared delivery owner. Report exact selected population, not unrelated descendant/owner inventory. Preserve relevant verification selection by semantic scope/scenario, conflicts/failures/limitations and applicable support. Replace locator/count fingerprint; independently recompute exact ordered verification membership and semantic-state fingerprint, retain original selector/scope. Shared position fitting uses remaining suffix, count=actual delivered length, next offset advances and final token absent; ordinary unavailable, not FunctionalPyramidUnavailable. No history-only second fitter. Gate: owner/surface/understanding scope, irrelevant growth, later failures, same-cardinality replacement, changed qualification, clock-only variation, multi-page last item/restart, primary-complete Answer retains its single enclosing continuation when only history remains; FA-28/48/51/66/72.

**Detailed gate:** Preserve I-01/04/12/15/18/42/43: exact StatusSubject for surface/question/understanding; boundary and immediate child summaries only for ordinary surface obtain; FD-28 latest recorded plus latest CURRENT per outcome, ties, earlier CURRENT FAIL vs later stale/unavailable PASS, narrower/wider complete run scope, empty exact selection. Pure selection/count/order over supplied facts; no SQL/transport filtering or duplicate evaluator.

**PUB-06 — Compact governance and end-to-end root addressing (API-01–04/21–23): OPEN.** With S-INIT-02 remove the unused structural provider from raw RepositoryRuntime/ServiceContext; retain filesystem evidence, canonical root and installation/owner resolution, no alternative provider or duplicate resolver. Preserve compact public governance outcome and internal route/authority identity. Use one registered-root capability; address before participation, unique deepest owner, outermost parent-root public coordinates with unrelated roots qualified; declared semantic IDs never interpreted as paths, identity/context-bound owner not rerouted, mixed owner write rejects. Resolve durable selection owner before opening repository context; remove registered[0] fallback. Preserve original address and pretranslation canonical request digest (TD §§9.2/17.1), not raw-wire ordering for admission; lookup addressed_requests before new translation; atomically reserve origin and owner within existing installation/attached owner transaction for direct/addressed contention; index points to canonical context/receipt, not second digest/writer. Exact admission: canonical request selection and bounded decisions agree; bind immutable ordered outcomes and observation/range/digest identities with context/index atomically; equivalent retry recovers original outcomes before new routing/observation, later context extension independent, source drift changes currency only. Stage metadata and outcomes without mutation, commit via PUB-07A context transaction; no admission manifest. Preflight admission metadata and minimum initial result, distinguish new refusal from retained binding whose current Answer/Gap cannot fit. Test canonical order/range duplicates, distinct range/whole-file requests and origin/scope conflicts, immutable admitted/already-admitted/omitted/failure outcomes, expired retained context, growth/shrink of enclosing result and retry after blocker resolution. No re-admission or renewed expiry. Use same path ownership in hooks, record, verification and reconsider; deleted change paths use nearest existing ancestor per TD. Gate: parent/member equivalent root/nested/sibling/unrelated/ambiguous/non-ACTIVE results, stable pages, original-owner replay after registry change, concurrent direct/addressed write/admission, reversed/deduplicated equivalent selection, drift, interruptions, scope conflicts, context-bound and declared semantic IDs, installed host parity; FA-01–04/09/10/14/16/28/36/66/71/72.

**Detailed gate:** Preserve I-01/07/13/15/17/18/28/39/48. Test three nested roots, prefix-lookalikes, equal-root ambiguity, unavailable root, escape/symlink, symbol suffix, parent/child alias conflict, other-instance/EXCLUDED/UNCONFIGURED child. Member root '.' becomes parent prefix; direct document/scope references, shared ancestors, sibling/unrelated tree and embedded views recover exact complete coordinates. Installed parent obtain→native read/admit→child record→parent edit/reconsider→child receipt; no consumer rewrite. Vary declaration inventory, keep compact status/candidate/record independent of it. Pure root selection, port faults and direct/addressed arbitration; no FP-dependent generic routing.

**PUB-07B — Accurate write outcomes and safe bounded acceptance (API-11–14/19): OPEN.** Existing lifecycle/recording/receipt/transaction owners for all semantic, verification, surface, challenge and installation writes. Exact accepted revision/curation maturity/disposition/surface/participation effect, not owner snapshot; immutable facts and CAS, no fabricated context for surface. Preflight minimum safe acceptance envelope with canonical encoder before mutation; commit receipt/effect atomically, then compose detail from accepted facts. Postcommit detail/cursor/encoding failure returns P2 §4.2 minimal AcceptedDetailUnavailable (receipt selector/time, bounded reason/recovery), directly from committed receipt identity without detailed projection. Never manufacture HistoricalAcceptanceDetailUnavailable for a new accepted operation; historical detail remains only in exact receipt audit. Preflight this actual fallback envelope, including final timestamp representation. Return it when a response is possible; disconnect recovered by identical request replay. No false uncommitted rejection, repeat mutation or second writer. Gate: create/add/correct/confirm/replace/withdraw/curate, gap/no-op, challenge resolution, verification and surface replay after intervening state, all participation actions, precommit insufficiency, transaction/interruption/postcommit projection/cursor/encoding failure, transport loss and restart; FA-28/45/47/50/53–59/62/66.

**Detailed gate:** Preserve I-01/04/07/08/11/13/15/18/21/39/41/44: gap/disposition-only no revision effect, no-op confirm unchanged, exact replacement predecessor, accepted challenge disposition, surface boundary version, replay before present parent/version/support checks, conflict vs different-key CAS, postcommit unavailable support. One pure semantic transition yields immutable exact effect; compare canonical row/receipt/public projection.

**PUB-08 — Exact challenge opening (API-17): OPEN.** service/understand.py, reconsider.py and existing challenge/receipt owners. Preserve exact disputed prior target revisions/version, recorded basis/evidence/context and accepted opening, later disposition separately; use PUB-04 allowed immutable nested parts and PUB-07B recovery for targets/evidence/resolution and prior conclusions; do not add a curation inventory to challenge opening. Prior live qualification is indivisible. No separate challenge paginator, snapshot store or semantic evaluator. Gate: old and multiple target revisions, large nested target/evidence/disposition/resolution, later changes, replay/expiry/restart and failure recovery; FA-62/66/72.

**Detailed gate:** Preserve I-04/08/11/15/18/39: unavailable historical basis explicit, one transaction, exact retained target lookup on replay, no current-membership reconstruction or unrelated follow-up lookup.

**PUB-09 — Public contract integration: OPEN.** After substantive fixes, recursively compare canonical request/result models and generated schema/actual wire including nested parts, all error/recovery prose, strict typing and architecture. Reconcile record/before-read/router skills, AGENTS snippet, MCP reference, usage, hooks, installer and curation guidance: semantic text only, not source or governing corpus; external curator assesses fitness. Verify exact authoritative document references, no source-content submission/delivery, no unauthorized declaration inventory, new result families or consumer reconstruction. Preserve existing tests, explicitly justify removal only for superseded illegal behavior. Extend existing FA mappings with actual test names/results, not hypothetical evidence; complete S-DOC-01 corpus disposition. Gate: AP-01–12 full audit, FA-01–75 as applicable, source-boundary negative and legitimate semantic lifecycle positive evidence.

**Detailed gate:** Preserve I-02/03/04/18/23–25/28/34/39; update actual glossary/operator and host guidance, runtime tool descriptions and generated request/result schemas at their existing owners, remove obsolete exports/call sites, reconcile actual FA and invariant test names. Verify distinct private/source sentinels never leak on reference-only paths, including provider failures and free-text recovery; do not treat arbitrary semantic-text strings as machine-classifiable. Record actual retained corpus and artifacts audit; no new matrix.

**PUB-10 — Full exact-candidate verification: OPEN.** Run original task gates, full CI, Ruff/Black, zero-error typing, architecture and measured code/test budgets, recursive schema conformance, plugin notices, distribution identity and installed MCP. Integrated non-editable journey from empty data dir: actual governed installer with only canonical docs/classification, no fixture-created participation/authority/receipts; root/nested/sibling/cross-repo, exact applicable references, independent source/authority currency, native source read + reference admission, descriptive/normative record and separate curation, verification, bounded ordinary and exact audit retrieval, source/governance change with complete pinned effect delivery and disposition, challenge, replay/restart/expiry/owner changes, changed input revision and idempotent rerun, binding-only changes and independent binding preservation, partial/degraded/excluded/unconfigured, interruption and same-input recovery, no-write modes. Preserve S-VERIFY-02 and field cases. Prove real inputs/retained stores and provider/backup artifacts meet the S-DOC-01 non-waivable custody gate with authorized evidence, not just acknowledged blockers; no private captures committed. Native Codex/OpenCode delivery, executable identity, preview and external adopter rehearsal separately evidenced. Record exact candidate, commands, results, budgets and blockers in acceptance.md. No release advance without S-FIELD-04 and independent review/owner authorization.

**Detailed gate:** Use existing scripts/typecheck.py and architecture/invariant guards, review actual annotation/dependency edges; zero errors and no new suppressions or invented ratchet values. Confirm no duplicate codec/writer/registry/evaluator/engine and no shell semantic logic, using real architecture tests rather than string-only checks. Prove all valid original per-task gates and all field cases; preserve exact historical CI scope and measure candidate's own changes.

## 3C. Development handover — 2026-11-28

Heading retains inbound historical links; the following is the sole current execution ledger (2026-11-29).

| Owner | Implementation state | Acceptance state |
| --- | --- | --- |
| S-DOC-01 | operational provider/signature, historical excerpt and receipt duplication defects confirmed; remaining corpus/consumer/format audit open | PARTIAL evidence; gate OPEN |
| S-INIT/S-PUBLIC | provider-free runtime and isolated retirement verified at `0f3096c1`; canonical receipt conversion and dependent integration held at §4 prerequisites | provider slice green; remaining OPEN |
| S-FIELD-01–03,05–07 | candidate increments; audit/fix only demonstrated gaps | OPEN exact candidate |
| PUB-01 | owner-confirmed baseline | historical accepted |
| PUB-02 | exact canonical support projection, mixed-loss/audit equivalence, recursive schema, historical stdio and exact membership verified at `1d67db00` | TASK-LOCAL COMPLETE; bounded delivery remains PUB-04 |
| PUB-03 | retained completed-selection/cursor regression added at `5b218474`; existing pinned effect/retention machinery preserved | new regression unexecuted; full matrix and exact candidate acceptance OPEN |
| PUB-07A | expired finalized receipt proof conversion and fail-closed fixture at `404ba0b5`/`4f7859d9`; nonempty retained source obligation and drift/restoration fixture at `74ea236c` | accumulated candidate verification and actual historical custody/conversion OPEN |
| PUB-04 | initial blocked completed change retains first issued position; exact blocked effect identity at `d438630e`; oversized label preserves bound cursor and bounded failure at `29cd9f23` | accumulated candidate verification and full family/parent matrix OPEN |
| PUB-05 | history stability and conflicting current outcomes regressions at `68e847d4`; original obtain selector retained and owner rechecked at `36fa7608` | exact candidate acceptance OPEN |
| PUB-06 | registered-boundary alias rejection and exact declared/path ambiguity at `ff752fce`/`9a21f333`; evidence producer enforces registered ownership at `36fa7608` | accumulated candidate verification, owner/host matrix and actual custody OPEN |
| PUB-07B | preserve accepted receipt identity across contract/encoding/delivery projection failures at `61913695`; separate acceptance and projection, retain programming-error classification at `dc5fd96b`; participation replay isolates projection from evaluation | accumulated candidate verification and full failure/concurrency acceptance OPEN |
| PUB-08 | exact challenge opening replay after subsequent disposition regression at `527f5265`; addressed opening commits before projection at `dc5fd96b` | accumulated candidate verification and full challenge replay/large nested matrix OPEN |
| PUB-09 | qualified ambiguity consumer guidance and FA/invariant regression mappings reconciled | recursive contract/consumer and retained corpus audit OPEN |
| PUB-10 / S-FIELD-04 | previous candidate `24b27996`: CI 46318436156 failed Black and two programming-error classification regressions (1070 passed, 249 subtests); remediated candidate `658fc715`: CI 46320557408 passed build, diff hygiene, Ruff, 1078 tests and 250 subtests; Black and four typing diagnostics corrected at their owners; plugin/coverage steps were skipped by failed upstream gates | exact-head full CI, comprehensive task gates, installed/native-host and custody acceptance OPEN |

## 4. Execution sequence and gates (IR-08–11)

**Implementation readiness is task-local; release acceptance is not.** The
governing target for the confirmed corrections is established. Do not wait
for unrelated operational audit evidence before starting independently
specified refactoring. Equally, do not interpret implementation readiness as
evidence that any code, installed artifact or release has passed acceptance.

**Owner-directed serial execution and GitHub Actions (2026-11-29).**
Use the connected GitHub repository and its existing GitHub Actions CI
as the execution and verification environment for this campaign. Commit
coherent, signed-off increments directly to the canonical release branch;
Complete the implementation and regression-test additions of each task
in serial order before advancing to the next. Do not repeatedly trigger,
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
| S-DOC-01 remaining audit | Continue in parallel, read-only. Record exact missing evidence and scope; settle any newly discovered design gap at its owning layer before affected work. |
| S-INIT-02 provider retirement + PUB-06 provider-free raw runtime + PUB-04 orphan removal | Ready for isolated engineering after targeted reachability and failure-before checks. Remove provisioning/loading/presence readiness and unused navigation/source-delivery machinery as one coherent increment; preserve actual installation, evidence and governance. Implement and test TD §17.2's retirement option without running it on live installations. |
| PUB-02/03 pure canonical facts/effect/retention rules and independently specified PUB-05/06/07B pure decisions | Ready for the already confirmed governing behavior, following focused failure-before probes and applicable consumer checks. No persisted format or new public behavior assumed. |
| PUB-07A persistence, historical administrative conversion and PUB-06 persisted arbitration/admission prerequisites | Proceed under amended TD §14 with canonical target and isolated transition fixtures; preserve unverifiable historical facts explicitly and refuse incompatible preview formats. Actual conversion/custody remains an operational gate. Use one coherent cutover, no temporary incompatible runtime. |
| PUB-04 shared delivery and PUB-02/05 public integration | Hold affected collection work until exact consumer purpose/parent confirmation, then integrate with canonical facts, persistence and owner binding. |
| PUB-05/06/07B integration, S-INIT-03/field recovery, PUB-08 | Integrate shared mechanisms after respective prerequisites; no duplicate writer/receipt or alternate recovery path. |
| PUB-09, PUB-10, S-FIELD-04 | Close guidance/schema/invariant/FA reconciliation and exact installed candidate acceptance. |

Preserve S-FIELD-01→02→03 and 05–07 owner dependencies. Within the dependent
public-lifecycle stream, PUB-02/03 precede PUB-07A with PUB-06 transaction
prerequisites, then PUB-04, PUB-05/06/07B, PUB-08 and PUB-09/10. Combine
mutually dependent edits in one coherent increment; do not commit incompatible
intermediate runtime. Verify the accumulated candidate at PUB-10. Existing focused/full gates remain in force until
obsolete provider-specific assertions are replaced with their governing
boundary tests; never lower legitimate checks. The above table interprets
the existing task definitions, not a second execution ledger or new workstream.

**Non-waivable release gate:** actual installed candidate/adopter corpus,
request and artifact custody, safe authorized retirement or verified isolated
historical recovery custody, migration integrity, actual installed consumer
behavior, exact-candidate and native-host acceptance all require affirmative
evidence. Unavailable SQLite/backup/log/host evidence and unresolved
contamination remain OPEN; no inferred cleanliness, waiver or live mutation.
Release tasks 14–17, exact master/publication and explicit operator cutover
authorization remain separate. Do not perform real historical conversion,
artifact deletion or live migration without that authorization. If new
evidence changes a governing decision, stop only affected work and correct
the owning documents/tasks before proceeding.

## 5. Explicit non-scope

No source/content corpus or delivery, source-line pager, admission page, standalone history token, omission-ref or unaffected inventory, mutable-effect qualification cursor, stale-effect restart token, extra MCP operation, general search, inferred authority, automatic semantic interpretation/curation, source editor/test runner, second resolver/transaction writer/storage model, copied public result bodies, arbitrary thresholds, adopter-specific fixture or compatibility path. No live adopter modification, merge/tag/publication, release authorization or historical cleanup without explicit owner decision. Preserve FCIS/SoC/DRY/strict typing; correct defects at the producing owner.
