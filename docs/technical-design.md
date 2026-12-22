# Span technical design — layer 4

**Binding Layer-4 mechanism authority.** See §14 for the active storage format.

This document chooses the implementation mechanisms that realize Layers 0–3. It
adds no product requirement. Where it conflicts with a higher layer, the higher
layer governs.

Current reading path:

- **Part B** — generic semantic-lifecycle mechanisms retained by Version 1;
- **Part C (§17–§22)** — Functional Pyramid mechanisms; and
- **Part D (§23–§27)** — Beta-3 capture/curation and schema-15 mechanisms.

Historical baseline comparison, old work packages, resolved open items, and
pre-Version-1 implementation archaeology are retained separately in
[History: technical design before Version 1](history/technical-design-pre-version1.md).

Implementation/release conformance is recorded in
[Acceptance and evidence](acceptance.md), not in this authority document.
The [requirements pyramid](requirements-pyramid.md) governs placement and
precedence.

## Part B — Core semantic-lifecycle mechanisms

Part B records the Layer-4 mechanisms for the pre-existing semantic lifecycle
that Version 1 retains. Parts C and D amend or supersede these mechanisms where
the Functional Pyramid or Beta-3 capture/curation contract changes the boundary.

Historical baseline selection, refactoring work packages, resolved O-* items,
and source-comparison evidence have moved to
[Historical technical-design record](history/technical-design-pre-version1.md).
References in older Part-B prose to O-* identifiers refer to that historical
record and do not create current technical requirements.

## 9. Canonical carriers and generated wire

**Authority:** FD-1–FD-4, FD-9–FD-16, FD-23–FD-29, FD-38–FD-41; L8.

Continue using the canonical dataclass model and schema generator. Put surface
carriers in `core/model/`, operation commands/results beside existing lifecycle
carriers, and persistence interfaces in `ports/lifecycle.py`. Keep canonical internal support; implement the distinct semantic
SupportBasis/SupportFinding projection from lifecycle §4.2 in the existing
core/model support owner, never a transport-only model or second evaluator. Naming decision: reserve `Gap` for the public
operation result. Rename the existing recorded question/basis carrier to
`RecordedQuestionGap` in the canonical model, preserving its meaning and fields.
Update its references and generated schema through the same owner; the persisted
type-name treatment belongs to O-4's migration mapping. Do not retain a runtime
alias, shape adapter, or second writer. These are implementation targets, not
names already changed in code.

`core/schema/` owns strict ingress and generated schemas. Adapt the current
reference-only wire where the new contract needs locator/range or retained-context
inputs; do not wrap the old context/submission protocol in a new public tool.
Freeze each variant's required fields, result union, examples, malformed-input
cases, and serialization through that same owner. O-7 blocks the independent-run
variant. O-5 blocks its named support-state case, not unrelated carrier work.

`shell/mcp/schemas.py` registers the host-delivered projections of those carriers;
`shell/mcp/adapter.py` routes them. Family-variant splitting shares the canonical
command/result grammar. Host-specific duplicate semantic DTOs are excluded.
The deliverable is an executable schema/example set, not this prose table.

### 9.1 Historical delivered-surface evidence

Dated public-surface captures and candidate-specific delivery evidence are
retained in the
[historical technical-design record](history/technical-design-pre-version1.md#historical-part-b-material-removed-from-active-layer-4).
The current public contract is owned by lifecycle §4 and the current generated
wire mechanism by §9.2/Parts C–D.

### 9.2 Contract implementation decisions (amended 2026-11-14)

This section selects the mechanisms for the layer-2/3 statements in
`lifecycle-contract` §4.1–§4.2 and `functional-design` FD-25/28/30/39/41/46.
It adds no requirement; each paragraph names the binding statement it realises,
and that statement remains in its owning layer.

**FCIS / SoC / DRY.**

| Concern | Owner | Decision |
| --- | --- | --- |
| Obtain membership | `core` + `service` | Surface/current understanding identity/exact surface-scoped recorded question; retained questions are metadata; no similarity matching |
| Rejection cause kind | `core` | Typed enum; no text classification |
| Current version / boundary version | `shell/sqlite_store` + `service` | Structured values carried through the result; no regex extraction |
| `Gap.recovery` composition | `service` | One builder keyed by gap reason; reuse the `Unavailable.recovery` shape |
| Surface document view | `service` | Reuse the existing composer; no second render or stored document |
| Adapter | `shell/mcp` | Transport only; copies typed results; no semantic or keyword logic |
| Surface conflicts | `shell/sqlite_store` + `service` | Typed conflict with current boundary version; mapped to `Rejected` |
| Parent validation | `service` | One validator for create and update; declared-parent, same-repo, no cycle |
| Descriptions and snippet | `shell/docs` | Layer-4 delivery; no semantic decisions |
| Tests | `tests` | One rejection case per cause; one surface case per conflict; shared fixtures only |

**Remediation construction ownership (PUB-01–10).** The existing architecture
and I-01/I-04/I-13/I-15/I-18/I-21/I-28/I-39/I-40–I-48 in the invariant matrix
remain the design constraints. Apply the following mechanism allocation to
§§9.2–14 and 17–22; it is the construction contract, not a new product layer.

| Decision or capability | Sole owner / implementation boundary |
| --- | --- |
| Root selection, rebasing, canonical identity, containment and request binding decisions | `core/identity.py` / `core/containment.py`; pure rules over supplied typed root/path facts; no filesystem, store or service import |
| Dependency closure bookkeeping, reason union, status distribution, verification group/selection and effect disposition | existing `core` semantic rule owners; pure functions over typed facts; `service/effects.py`, `service/surface_status.py`, `service/answer.py` acquire facts and orchestrate those decisions |
| Semantic revision/action acceptance and curation/receipt decisions | existing `core/recording.py` and semantic transition owner; one immutable transition result consumed by lifecycle composition and transaction writer |
| Qualification and audit composition | existing `service/support.py` obtains exact typed observations/authority/premises; canonical `core/model/support.py` projection consumes those facts and the one evaluator's result; answer/effects/record reuse it |
| Public result selection, fitting, continuation | existing `service/continuation.py` composes one common delivery path; pure selection/position/fitting rules under `core`, exact encoding under `core/schema`, not an MCP adapter or Functional Pyramid service |
| Cross-repository capability composition | existing `shell/installation_runtime.py` and `shell/context.py`; mandatory typed capability injection into repository services |
| Persistence | existing lifecycle/installation SQLite store owners and transaction primitives (§§10,12–14,19); SQL, ATTACH, clocks, IDs and filesystem are shell effects |
| Host transport and native hooks | existing `shell/mcp` and hook composition; strict ingress/egress and advisory event translation only |

Core never reads ports or invokes effect callbacks; pass immutable typed
facts in, typed decisions out. For incremental graph discovery the service
requests adjacency through existing repository-qualified ports and feeds
pure frontier/reason transitions; no full-graph materialization requirement,
second evaluator or second walker. Services do not use SQL, filesystem,
MCP SDK or serialized dicts as domain input. Shell transaction scopes expose
transaction-bound typed ports to the service, never invoke semantic callbacks
inside SQL writers. Keep domain and result dataclasses frozen, use nominal
IDs and closed unions; every field/variant with a semantic meaning belongs
to the existing canonical owner. No DTO classes, mirrored persistence/wire
records, generic payload bags, duck-typed `getattr` routing, `Any`, unchecked
casts or dynamic schema-specific dispatch to evade exhaustive typing. Raw
JSON exists only at the existing codec or offline migration boundary and is
validated into canonical types before use. Reuse semantic values/types rather
than duplicate definitions, not by forcing unlike invariants into one type.
No generic framework, base-class hierarchy or new service/store façade just
to share code; extract only the actual common pure rule or typed capability.

Do not add a parallel `ToolError` cause path, a second free-text question
matcher/projection, or a second surface-declaration path. The exact
`RecordedQuestionSelector` is part of the one obtain grammar, not another
semantic writer. The document-view composer and the rejection builder are single
owners.

**Typed rejection.** Replace adapter text classification with one typed carrier
and one typed cause enum:

```python
class RejectionCauseKind(enum.Enum):
    VALIDATION = "validation"
    SOURCE_DRIFT = "source_drift"
    VERSION_CONFLICT = "version_conflict"
    SURFACE_CONFLICT = "surface_conflict"
    SURFACE_REQUIRED = "surface_required"
    SURFACE_AMBIGUOUS = "surface_ambiguous"
    SURFACE_MISMATCH = "surface_mismatch"
    CONTEXT_TARGET_CONFLICT = "context_target_conflict"
    CONTEXT_BINDING_CONFLICT = "context_binding_conflict"
    CONTEXT_SCOPE_CONFLICT = "context_scope_conflict"
    CONTEXT_REQUIRED = "context_required"
    CONTINUATION_INVALID = "continuation_invalid"
    OBSERVATION_NOT_ADMITTED = "observation_not_admitted"
    REPLAY_CONFLICT = "replay_conflict"
    ALREADY_EXISTS = "already_exists"


class Rejection(ValueError):
    cause_kind: RejectionCauseKind
    public_cause: str                # contract vocabulary, never raw exception text
    required_action: str             # one function of cause_kind only
    current_version: int | None = None
    current_boundary_version: int | None = None
```

Every raise site selects its kind; one cause-to-action function is the only place
that maps a kind to a remedy. `SOURCE_DRIFT`, `CONTEXT_REQUIRED`,
`CONTINUATION_INVALID`, `OBSERVATION_NOT_ADMITTED`, and `ALREADY_EXISTS`
exist because the prior text
classifier distinguished them and folding any into `VALIDATION` would misname the
conflict. `CONTINUATION_INVALID` owns malformed, missing, wrong-binding,
non-live, expired, exhausted, or out-of-position continuation references. The
single service rejection builder uses the typed bound selection kind to give
its actual recovery: original exact obtain, source admission, or immutable
accepted/changed-effect recovery (§13); unknown token has no invented bound
selection. No text classification or evidence-only default. `OBSERVATION_NOT_ADMITTED` is the remedy gap a flat-create host hit:
the field was right and the value was an id `ask` never returned, so “correct the
named field” sent it back to the same call.

Stateful service/store validation raises `Rejection`. Structural decoding uses
one internal `StructuralFault{coordinate, rule, message}` and aggregated
`StructuralValidationError`; canonical branch rules and the strict decoder
preserve that carrier instead of flattening it into exception text. For a
recognized lifecycle tool the adapter projects those typed public coordinates
into the existing `Rejected.identity/cause/required_action` fields with
`VALIDATION`; it does not add another public result shape. Malformed transport
envelopes and unknown tools stay on the protocol error path. The adapter copies
stateful `public_cause`, typed kind, structured versions and required action
without parsing exception text. Internal diagnostics stay with the owning
exception/log path.

**Store failure taxonomy (0.11.0).** SQLite uses distinct
`LifecycleStoreConfigurationError`, `LifecycleRecordNotFound`,
`LifecycleStoreDataError`/`LifecycleStoreOperationalError`, and
`LifecycleStoreInvariantError` classes. Caller-supplied exact identities are
checked through the corresponding `find_*` owner and become `Rejected` with
safe public identity/cause coordinates when absent. An exact retained record
missing behind already-accepted history remains an operational unavailability;
persisted-data/schema failures are operational; configuration follows the setup
or repository-access boundary; invariant failures are logged and contained as
generic internal tool failure. The generic `LifecycleStoreError` is no longer
the operational catch-all.

**Public failure boundary.** Expected operational exceptions are classified by
their typed owner and mapped by one shell-level table to stable public
`Unavailable.failure` and recovery text. No expected public result is built
from `str(exc)`. Unexpected exceptions are logged with their internal
diagnostics and cross the MCP transport only as a stable generic tool failure;
the transport never serializes their message, traceback, module/class name,
filesystem/store path or database detail. This containment is an egress safety
boundary, not a semantic fallback: it does not turn a programming defect into
Gap, Rejected or ordinary operational state.

**Gap recovery.** Keep one service-owned gap_recovery builder implementing
FD-25/FD-41 and lifecycle §4.1. Typed lookup/operational failures reach the
existing result mapper; exception text is not used as a classifier.

**Closed result unions.** `TOOL_OUTPUT_SCHEMAS` projects FD-38;
`test_result_union_declarations_agree` asserts the reference and the runtime
union. There is no second declaration.

**Obtain implementation.** Extend the existing core/model selector union and
schema projection for lifecycle §4.1. Membership selection stays in AnswerService;
reuse its document/view composition and shared support/status evaluators. No
additional resolver/index or stored document is introduced.

**Delivered surface (F10).** The product surface tested for F10 is the MCP
server plus the installer-managed pre-read notice in `docs/agents-snippet.md`.
The bare server is a component, not the product: the evidence records zero of
five first-move use with bare registration and five of five with the installed
notice. F10 states the condition; this section owns the configuration that
demonstrates it.

**Canonical branch constraints.** Put one typed set of conditional branch rules
in core/schema beside the wire owner. Decode/construction validation and schema
projection consume it; services do not restate structural field combinations.
Keep null/default/empty/unknown-field behavior equivalent. Context origin,
membership, owner containment and CAS still consult their canonical state owners.
Do not use a root tagged union merely to evade hosts that cannot deliver the
approved grammar; test the real packaged schema through each claimed host.

**Public discriminator vocabulary.** Where structural ambiguity genuinely
requires a discriminator, declare its wire value explicitly beside the canonical
branch rule and make both schema projection and decoding consume that declaration.
Never derive a public tag, schema branch name or accepted-value list from
`type.__name__`, module paths or another runtime implementation identifier.
Internal carrier renames therefore cannot change the protocol. Where branch
structure is already unambiguous, omit the tag rather than exposing implementation
shape for convenience.

**Bound context implementation.** Put the lifecycle §4.1 reference carrier in
core/model. Parse its canonical wire branch once, then route through the typed
request's bound namespace in shell/mcp/wire and adapter. Migrate existing public
context constructor/reader sites together; internal stored InvestigationContext,
RecordingIdentity and receipt keys are retained. Existing store/port lookup
errors supply typed failures for the mapper; no secondary context lookup exists.

**Reconsider issuance implementation.** `ReconsiderService._reconsider_context`
allocates a new internal request key through the existing UUID identity utility
for each evaluation and delegates creation/recovery to
`service/contexts.issue_context` with explicit `CHANGED_SUPPORT` origin. The
changed-scope digest remains binding content, not the issuance key. Challenge
issuance uses the same owner with explicit `CHALLENGE` origin when no context is
supplied; an already supplied context is preserved. Other caller-identified
operations continue using their existing keys through the same issuance owner.
This implements FD-2/FD-45 without a second context constructor or origin
heuristic; lifecycle §4.3 owns the public guarantee.

**Admission implementation (FD-2/57).** Use the canonical context-binding
and §17.1 request arbitration owners. For new explicit ask admission, stage
exact observation metadata and ordered typed outcomes through EvidenceService
without writing. In the existing installation main + owning repository
transaction arbitrate original and owner keys; preflight the complete admission
view and minimum result; commit context, immutable original admission outcomes
(reference/range coordinates, observation IDs and typed failure/omission facts
inside the canonical context), observation rows and membership atomically.
A concurrent accepted binding wins before staged observation is used; replay
or conflict performs no observation write. Later extensions use existing
membership rows, not replacement of original outcomes. Already-admitted
status records issuance, never recomputed on replay. Operational observation
bounds are independent of wire budget; justify any surviving bound, not by
a former source-delivery limit. No admission selection manifest or second
outcome store. AnswerService._with_admission retrieves original outcomes,
independently evaluates current Answer/Gap and fits or refuses per FD-2/57.

**Content custody (F1, F5, P2 §4.2).** Decode only declared typed fields.
Keep semantic statements at their canonical owner; receipts, manifests,
indexes and continuations use exact reference coordinates. Do not persist
transient source reads in logs or caches; observation computes identity and
strict declaration decoding projects declared metadata. Under F6 and P2,
retire the Span-managed Graft index entirely: the observed installer-managed
wiring and Markdown cards contain source signatures, and no active semantic
service consumes the graph. The retained locate/neighbors entry points are
not public lifecycle operations; installer provisioning and presence probes
are the remaining active index consumers, not semantic requirements. Do not
replace Graft with a different index or retain a reduced provider graph.
Preserve repository-qualified locators, declared surfaces/symbol coordinates,
filesystem evidence/range fingerprints, inventory membership fingerprints,
route resolution and premise/effect traversal at their existing owners.
Remove the dead navigation operations, their carriers/exports/codecs/ports
and source-content fitting helper only after checking reachability of each
shared primitive; filesystem inventory for discovery/authority and exact
transient read remain required. Host navigation is independent of Span.

Remove provider provisioning, index loading, structural status/presence
probes, and provider-only prerequisites from the installer/runtime/host
readiness owners. Do not replace them with an invented success state. Strict
readiness must still establish actual executable identity, canonical root,
schema, store access, declared authority/provenance, participation and pending
recovery state. Preserve host tooling dependencies required by actual host
integration, not those used only to install the index. Fresh install must
create no provider graph, signature/card/extraction cache or indexer pointer.
For existing installations, retire obsolete provider artifacts only through
the explicitly authorized offline maintenance procedure in §17.2; until
verified retirement or isolated recovery custody, report the custody blocker.
Historical backup material is not an active runtime dependency.

The existing offline transition archive/raw export and verified rollback
backup preserve historical bytes for recovery, not active understanding or
public delivery. A historical source-observation excerpt is not an active
schema field; import only the exact observation metadata and references.
Audit both active and preserved artifacts for historical copied content; keep
recovery artifacts isolated from semantic reads and distribution. Do not
silently purge them or rewrite immutable records. Known contaminated deployable
backups must not be promoted as clean knowledge; any cleanup or retention
change requires owner disposition under the existing recovery procedure. Apply
F5's investigator/reviewer ownership; no new semantic validation subsystem.

**Administrative receipt custody (§17.2).** The installed receipt and
`governed.establish/finalize` demonstrate copied participation-result histories
per repository. The installer retains its exact accepted request/receipt
selector, instance/version and provenance/owned-artifact digests required for
recovery, not serialized FunctionalPyramidRecorded results, live effect
qualification or context histories. The canonical participation receipt in the installation SQLite store remains
the sole accepted semantic-effect owner (not administrative `install.json`); recover live effects through that owner
and the common delivery/evaluation mechanism. Preserve pending-intent identity
and original accepted facts across failures. Historical administrative copies are converted under §17.2's exact
pending/finalized distinction and FD-43; never discard sole surviving
obligation evidence or manufacture acceptance. Historical backups stay isolated. An AcceptedDetailUnavailable from participation is committed
acceptance, not candidate rejection: retain the accepted selector/time, recover
exact receipt, and report blocked handoff until verification and obligations
are satisfied; no repeat ACTIVATE/REVISE. Do not change the semantic writer.

**Compact implementation.** Implement only lifecycle §4.2's public field sets
and qualification projections in core/model. Service composition projects the
existing support evaluator's results once; detailed support stays internal.
Extend durable receipt effects where required by §12. Project typed dependency
coordinates in core/model/support.py with service-owned evidence lookup; reuse
for audit and changed effects. No reason-text parsing. Exact audit retrieval reads verification runs through accepted-run IDs and
store owner. For source/discovery support, look up exact immutable observation
rows by their existing IDs, copy recorded evidence/range/time/scope facts;
for authority reuse existing AuthorityApplicability and DeclaredPrecedence
semantic types, not AuthorityBinding; premise/route project exact public refs
and scope. AuditConclusion maps SemanticBasis derivation, summary, input_refs
without dropping any semantic facts. Preserve missing-row reason as typed
unavailable basis with known coordinate. No second stored support model. The wire generator
serializes those canonical results; the adapter does not rewrite JSON.

**Context-bound create.** The service chooses `ContextBoundTarget` or
`ExplicitTarget` once from the context origin (FD-30). The adapter does not
infer it.

**Derived create surface.** `_resolve_create_surface` is the one resolver; the
service passes its key to `record_command` as `derived_surface`. The three
surface rejection causes are the FD-30 cases.

**Flat create.** The service derives one complete semantic `EvidenceScope` from
the question context or explicit paths/locator/FILE surface and passes it to
`flat_conclusion`, owner resolution, and `record_command(derived_scope=...)`.
The canonical `ExplicitTarget` uses that carrier, never raw wire scope again.
Owner agreement projects the complete semantic scope through
`containment.scope_surfaces` and validates every member with
`containment.surface_contains`, including path-surface self-membership (FD-5).
Support dependencies never participate in owner agreement.

**Reconsider scope preservation (FD-17, FD-59).** Discovery impact checks use
`evidence_scope_contains` over the complete observation scope. Challenge contexts
union the complete version scope with actual owner/evidence requirements through
`evidence_scope_union`; exact references are never flattened into paths.

**Scope algebra and context derivation (FD-59).** Canonical pure
`evidence_scope_contains` and `evidence_scope_union` live alongside
`evidence_scope_allows` in `core/model/primitives.py`. Empty scope is
repository-wide; it absorbs union and cannot fit inside a restricted outer
scope. Union deterministically preserves paths and exact references. Only
actual requirements participate; absent optional data is not an empty operand.
`_resolve_record_request` remains the sole context builder. It unions complete
semantic/version scopes, direct evidence, action scopes, and complete discovery
boundaries. Context-free discovery with context-admitted reference strings
rejects before context issuance; references are never globally resolved.
Source admission checks locator membership for restricted contexts. Discovery
checks full containment before inventory. EvidenceService keeps its admission
backstop. Neither path widens a supplied context.

**Canonical context binding (FD-2–FD-4, FD-59; 0.11.0).** One internal
`ContextBinding` carrier owns the digest projection used by every
`issue_context` caller. Repository and caller request identity remain the
store key and are not duplicated inside the digest. The binding contains the
explicit `ContextOrigin`, the effective complete `EvidenceScope`, the exact
source requests as locator plus inclusive ranges, the exact discovery scopes
selected for admission, and `question` when it is part of caller-owned binding
identity. One pure canonical selection function sorts/deduplicates exact
inclusive range pairs within each request (no range merging or whole-file
substitution), then sorts/deduplicates requests and discovery scopes by
canonical value. Use that same projection before translation for §17.1
original admission comparison and after translation for context scope and
owner binding; no raw-wire order comparison for admission. Origin is never inferred
from question presence. The binding excludes conclusion wording, update
actions, challenge disposition text, verification outcome, submission digest,
and every other semantic write field. `payload_digest(ContextBinding)` is the
sole `binding_digest`.

`issue_context` receives that typed binding rather than an arbitrary payload.
The persisted context stores `binding_digest`; repository/request uniqueness
plus that digest is the recovery/conflict boundary. The complete canonical write wire is hashed at the receipt owner before
context/evidence work; do not extend admission set-equivalence to ordered
write actions.
Explicit ask/source admission is `EVIDENCE_ONLY`. A context-free record is also
`EVIDENCE_ONLY`; for a create its question participates in the binding digest so
a changed semantic request under the same caller identity conflicts, but the
operational context does not become a question-bound semantic target and does
not persist that question. A genuine question-bound start is `QUESTION`.
Changed-scope reconsider is `CHANGED_SUPPORT`, and a challenge context issued by
reconsider is `CHALLENGE`; when the caller already supplies a valid context,
reconsider preserves that context rather than manufacturing a second one.
Context-free record derives source requests and discovery scopes from the same
direct-evidence fields that admission consumes. Challenge issuance binds its
effective scope and direct challenge evidence selection. Changed-scope
reconsider continues to use a fresh Span-owned request identity on every read,
so it does not reuse caller request identity.

**Surface conflicts.** `SurfaceConflict` carries the current boundary version.
`put_surface` and `update_surface` raise it for a kind conflict, a changed
boundary under the existing version, and a stale compare-and-set. The service
maps it to `Rejected` with `current_boundary_version`. `LifecycleStoreError`
stays for operational store failures and maps to `Unavailable`.

**Parent validation.** `_require_valid_parent` is the single validator for
create and update; it enforces the parent rule in `lifecycle-contract` §4.2
(declared parent, same repository, no self-parent or cycle).

**Verification scope.** The run's `scope_paths` remains the applicability key.
`AnswerService` selects runs whose scope matches the asked surface. No new
carrier and no widening by a broader question.

**Test ownership.** Typed rejection cases live in
`tests/unit/test_lifecycle_surface.py` and
`tests/unit/test_lifecycle_service.py`; `Gap.recovery` and document-view cases
live in `tests/unit/test_answer_service.py`; context-bound and surface-conflict
cases live in `tests/unit/test_lifecycle_service.py` and
`tests/integration/test_lifecycle_mcp.py`; description and snippet cases live in
`tests/unit/test_surface_conformance.py`, `tests/unit/test_agents_snippet.py`,
and `tests/unit/test_skills.py`.

### 9.3 Historical compatibility evidence

The 0.10.3 compatibility disposition is historical evidence and is retained in
the [historical technical-design record](history/technical-design-pre-version1.md#historical-part-b-material-removed-from-active-layer-4).
Current compatibility and release boundaries are stated by the active contract,
current transition design, and release workflow.

## 10. Repository lifecycle layout and indexes

**Authority:** FD-1–FD-8, FD-30, FD-35–FD-36, FD-42–FD-48,
FD-95–FD-102.

SQLite and `shell/sqlite_store/lifecycle.py` remain the repository transaction
owner. The remediation target is repository schema **16** (§14). It retains
schema-15 semantic/curation tables, adapting only request/receipt payloads
their lookup contracts and the canonical recorded-fact factoring in §13.
§25 is the historical schema-15 transition.

Canonical JSON remains the payload; relational columns/indexes project its
stable lookup keys. The current ownership model is:

| Storage owner | Key/index change | Canonical payload / treatment |
| --- | --- | --- |
| `surfaces` (new) | repository plus canonical surface key; declared-name uniqueness and kind-conflict validation | `Surface`, including boundary and parent reference; no persistent currency flag |
| `understandings` | add owning surface reference and unique repository/surface/question index | adapt `Understanding`; preserve stable IDs and version pointers |
| `understanding_versions`, `conclusions`, `understanding_membership` | retain immutable revision and membership keys; bind ownership through the understanding | adapt canonical payload references; no duplicated conclusion bodies |
| `investigation_contexts` | retain repository/request uniqueness; rename the persisted digest column to `binding_digest` | `InvestigationContext.binding_digest` commits the canonical context binding; scope/question remain canonical context fields |
| `record_receipts` | retain (repository_id, request_id) PK | schema-16 closed accepted-effect branch, original addressing origin/digest, optional context ref, commit/replay metadata; §12/14 |
| `support_dependencies` | retain reverse index and exact revision keys | project dependencies from canonical revisions in the acceptance transaction |
| source/discovery observations, challenges, verification runs | retain canonical records and their reference integrity | required ownership/identity adaptations only; verification ingestion remains owned by §12 |
| `conclusion_curations` | exact understanding/conclusion/revision key | schema-15 curation disposition owned by §23; no copied semantic content |
| `meta` | expected schema is 16 | runtime format check only; no migration on ordinary open |

Resolve path containment from canonical boundaries and existing inventory/locator
capabilities. Compute surface status on read; do not add a second maintained
containment graph, status ledger, or document store. Indexes can accelerate exact
lookups but cannot define semantic ownership.

**Boundary updates.** The update input is the declared surface carrying the
new boundary and `expected_boundary_version`; a mismatch rejects the write with
the current version (FD-46). One transaction appends an immutable
`surface_boundary_versions` row `(surface, boundary_version, boundary_json,
digest)` and advances the surface's current pointer. Each understanding version
records the `surface_boundary_version` it was assessed against, so a historical
reference identifies the boundary it describes. FD-35–FD-36 govern history, and
no second containment graph or status ledger is introduced.

Schema fixtures must exercise foreign/cross-repository references, overlapping
boundaries, conflicting kinds, duplicate creates, and referenced history. Historical source-schema mapping is owned by the explicit offline transition path, not by nullable runtime backfill. Exact DDL is verified with transition fixtures before activation.

## 11. Read composition and change traversal

**Authority:** FD-5–FD-29, FD-54–FD-57.

Implement lifecycle §4.1 membership selection in the existing AnswerService
using canonical store surface/understanding membership and the exact-question
predicate. Reuse _document/_view and the shared evaluator under FD-25/28.
EvidenceService constructs the reference binding; the agent reads source with
its own tools. Neither transport nor an added resolver constructs evidence
identity or semantic relevance.

The read composer returns historical `Gap` content through
`HistoricalConclusion` and stale surface references through
`StaleConclusionRef`; both are read-time projections over stored revisions, not
a second stored shape. Verification applicability uses the shared containment
rule: a run applies when the asked surface is within its declared scope, and a
single-file run is not widened to a broader service. In AnswerService select
exact membership and semantic scope before status/verification composition;
service/surface_status.py constructs StatusSubject from resolved selection
and exact version, computes its distribution/ordinary immediate children per
FD-28. Reuse canonical containment index/predicate; no recursive status tree.
For verification evaluate candidate support once, group and select latest
recorded and latest CURRENT per outcome according to FD-28; include remaining
applicable run IDs last in the enclosing Answer selection (§13), not a
separate history-binding branch/token.
Exact snapshot reads get_version_conclusions, version-scoped curation and
challenges targeting that version; construct AuditConclusion from retained
content and typed basis via the same support projection, not store dataclass
serialization. Return explicit unavailable historical basis when lookup fails.

Implement one containment resolver shared by query resolution, status, and
change mapping. Add `service/reconsider.py` for the operation composition. Use
`source_observation_ids_for_locator` and `support_dependents` as lookup building
blocks; expand premise references through a visited-set worklist to a fixed
point. Resolve owning surfaces after dependency traversal, not only through the
changed path's boundaries. Group the result by canonical surface key, collecting
per-revision reason sets and separate surface aggregates with stable recorded
sequence information. No swallowed lookup failure
becomes an empty affected set. The unresolved state selection is O-5.

Represent individual failing dependency evaluations in the canonical support
carrier. Reuse the core precedence calculation after collecting those results;
do not recover dependency identities by parsing `_revision_eval`'s reason text.
Use the same evaluator for reads, writes, verification qualification, and notices.
Range binding follows FD-18; delivered ranges alone do not prove a reliable
range identity and do not justify widening the implementation into a new parser.

## 12. Acceptance, replay, and transition composition

**Authority:** FD-2–FD-4, FD-30–FD-41, FD-46–FD-48; L4, L7.

Extend `RecordingIdentity`, its wire ingress, receipt selectors, and store port
together. Retain `receipt_decision` and the existing `BEGIN IMMEDIATE`
transaction. Both service lookup and in-transaction lookup address the adapted
request key; neither derives a new retry identity from a fresh context. Derive
understanding IDs through the core identity owner, while the surface/question
unique index enforces creation arbitration.

**Compact update grammar.** `RecordActionsWire` carries action-specific compact
deltas (`AddConclusionWire`, `ConfirmConclusionWire`, `CorrectConclusionWire`,
`ReplaceActionWire`, `WithdrawActionWire`) rather than a full conclusion
snapshot. The public caller supplies no new conclusion lineage identity on
create, `add`, or `replace`; `span.core.identity.conclusion_identity` derives it
from `(repository_id, request_id, role, ordinal)` for roles `create`, `add`,
and `replace`, projected as `c:<digest>`. The function is pure and replay-stable;
no database allocator, counter, context, version, or source content participates.
`LifecycleService.record()` reads the exact understanding version the caller
names, derives the old revision identity, the unchanged assertion nature or
scope, the mechanical basis, and the complete supplied support, and builds the
existing canonical action carriers and `UpdateUnderstandingCommand`. The
existing atomic store transition and compare-and-set remain the only acceptance
owner; no second command representation, grammar, or writer is introduced.

Compute the original wire digest and call `_replay` before any context or
evidence work, for understanding, verification, surface and challenge writes. Reuse
`receipt_decision`. Surface `_declare_surface` uses existing repository
transaction owner, extending RecordReceipt and RecordingIdentity to represent
surface effects without context; preserve boundary history and CAS.
Commit exact accepted Surface and receipt together; replay before current
boundary/parent checks. Migrate old receipts without fabricating historical
accepted surface requests.
`CONTEXT_BINDING_CONFLICT` and `CONTEXT_SCOPE_CONFLICT` have canonical actions;
context binding is not a version conflict.

Compose internal context issuance and `EvidenceService` admission inside the
operation service, after receipt lookup. There is no required public admission
or context-fetch step. Host identity preservation remains part of host-delivery verification. On conflicting updates, carry the observed current version as structured
rejection data rather than requiring the caller to parse an exception sentence.

**Verification ingestion.** A run cites the `SourceObservationId`s the
independent run actually exercised. Those are the observations admitted for the
operation's context: the bound reference returned by explicit ask admission or
a challenge, or
the locators/ranges the operation admits internally before recording. The service
stores those exact IDs with the run, so the run names what it actually exercised.
The wire accepts `run.observations` and/or `run.evidence`; evidence locators are
admitted before the same command path. No separate public admission step and no
inferred run provenance is introduced.

Split the core confirm/correct branches in `_apply_action`. The service supplies
the prior and newly observed support needed by FD-31; the core transition selects
the appropriate effect. The store can persist a receipt for a no-op result without
writing an unnecessary revision/version. Test that path with both identical retry
identity and a new intentional identity. Preserve challenge dispositions through
the existing atomic transition owner.

**Exact accepted effects (FD-37/60).** The core transition determines exact
action/result refs including no-op confirm, replacement predecessor and
curation, and exact challenge disposition accepted revisions. Extend existing
receipt in core/model/recording.py and SQLite lifecycle transaction to retain
those immutable facts. Do not derive affected refs from full snapshot or live
challenge state. LifecycleService.qualify_understanding projects these refs,
maturity as of accepted version and live qualification via shared evaluator;
no surface_status traversal. Support/store operational error classification
remains owned by LifecycleStorePort. Catch declared operational errors at
that owner; do not reinterpret arbitrary programming errors as operational. Exact receipt audit uses a closed
accepted-effect branch in RetrievedReceipt, not raw RecordReceipt. Private digests/context internals stay with replay. Schema-16 RecordReceipt
uses RecordingKey as canonical owner, original_addressing_repository_id,
original content_digest, committed_at, replay_expires_at, optional canonical
InvestigationContextRef (absent for surface), and a closed accepted-effect
union: understanding (id/version, AcceptedRevisionEffect tuple, accepted
challenge ID/revision coordinates, accepted dependency coordinates); verification (accepted run ID);
surface (action, SurfaceKey, accepted boundary_version); challenge opening
(exact accepted challenge identity/revision, target version/refs). Use the
existing immutable surface_boundary_versions row for audit/replay, never
current surface pointer. Store these facts in the same BEGIN IMMEDIATE as
the effect, including no-op decisions. No parallel receipt table or semantic
writer. §14 owns the offline conversion and legacy historical-detail state. Challenge opening uses ReconsiderService's
existing atomic receipt and target revision lookup, then same audit projection
for exact prior content.

Use the reverse dependency index to compose FD-37 effects against the accepted
transition. Store immutable acceptance facts in the receipt, and expose the
affected references through the canonical recorded result. Live support and
surface status remain freshly qualified, not cached truth inside that receipt.
The committed-identity owner handles detail composition, fitting and encoding
under FD-57, including unexpected exceptions after durable acceptance. Reuse
`accepted_detail_unavailable(receipt)` from immutable accepted facts; retain
unexpected diagnostics internally. Unify the existing ordinary addressed
`InstallationRuntime._deliver_committed` and Functional Pyramid
`_committed_record`/`_replay_record` delivery policy, including challenge,
verification and surface acceptance. A committed identity is carried through
encoding independently of detail. The writer and precommit error classification
remain unchanged; the semantic core does not swallow programming defects.
A transmission failure uses the existing identical-request receipt recovery.
No second receipt or transport inference of commitment.

## 13. Operational lifetime and bounded results

**Authority:** FD-42–FD-45, FD-54–FD-57.

`LifecycleRetention` and injected clocks remain the single operational
retention mechanism. The shipped policy is derived from the supported recovery
promise and currently sets:

- investigation-context lifetime: **1 day**; and
- recording-receipt replay retention: **7 days**.

Operational reaping removes expired context/replay state only. Accepted
understanding, challenge, verification, and curation history are not subject to
that operational TTL.

**Bound delivery mechanism (FD-29, FD-43/45, FD-54–57).**
Consolidate the duplicated JSON serialization in `service/bounds.py::encoded_size`
and `shell/mcp/wire.py::canonical_result_payload`/`encode_result` into the
existing `core/schema` canonical encoder: one typed canonical root-to-wire
projection and exact JSON text encoding. Size is derived from those exact
bytes; MCP uses the same projection/text, not a second serializer. The
service owns the shared fitting/delivery composition, pure core rules choose
prefix/position from supplied typed items, encoded sizes and existing policy.
Replace the stateless evidence-only cursor and per-result fitting loops with
`service/continuation.py` as the common composition owner; existing
`service/bounds.py` remains policy/size access, not another fitter. Implement
P2 §4.1 ResultPage and ResultPart as canonical result semantics in the existing
`core/model/answers.py` owner. Each variant is a frozen, concretely annotated
collection slice of the existing canonical item type and its exact allowed
parent coordinate type. The existing canonical union tag is the discriminator;
no duplicate string `collection` tag, broad parent union plus untyped items,
manual schema registry, reflective field-path traversal, generic JSON envelope
or result-specific DTO family. Use the existing schema generator for every
variant and strict round-trip; no second serializer. Only the public result
collection owners identified by P2 permit prefixes; preserve their initial
minimum and explicit partial-delivery state. Never `replace()` a persisted
VerificationRun/Challenge/member/curation/disposition with truncated fields.
For verification, challenge and member audit, factor the actual canonical
recorded fact components at their existing core/model owners, not new DTOs.
`core/model/verification.py` owns VerificationRunFacts (the fixed recorded
execution facts in lifecycle §4.2); complete VerificationRun composes those
facts with observations and environment limitations. Existing VerificationView
uses the very same facts and its public pageable collections. Command grammar
and the existing semantic execution validation remain singular. In
`core/model/understanding.py`, complete Challenge composes ChallengeFacts plus
target/evidence/history; complete ChallengeResolution composes
ChallengeResolutionFacts plus resulting/withdrawn/evidence refs;
ResolvedChallengeRecord composes ChallengeDispositionDecision plus its
complete resolution. Share these actual immutable fact types with
ChallengeView, AcceptedChallengeDisposition and ChallengeResolutionView;
those public results carry delivery, not stored-record validity. Reuse the
existing UnresolvedChallengeRecord unchanged. The receipt stores the accepted
challenge ID/revision coordinate and resolves the exact retained disposition,
not a copied disposition body. In FP receipt audit, project member IDs and
exact retained declaration refs; status and candidate carry no declaration
inventory. No second member-record type or
modified retained member payload. No indivisible retained aggregate is used to
hide a pageable collection.
Page subsequent typed parts using exact run/observation, challenge/revision,
receipt or other existing public semantic coordinates. Apply FD-29/55's ordering and P2 §4.1 exact family/parent permission.
The one ResultPage model carries only the re-establishment handles required
by that page's actionable effects; derive them from the same bound evaluation,
not a separately pageable inventory. Untyped or unknown collection
and parent/offset pairs reject. Use exact encoded size including the cursor,
all part metadata and context handles; test both delivery channels. Strings
and fields not independently pageable by P2 are indivisible semantic units;
apply FD-57, never truncate their meaning.

The existing installation SQLite owner (§19) stores one typed
DeliverySelection manifest for every paged selection, not a second semantic
store. Two tables:

- delivery_selections(selection_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
  owner_repository_id TEXT NULL, created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL, canonical_json TEXT NOT NULL).
  The canonical manifest is an internal closed typed selection union owned by
  the continuation model, not a serialized public result or copied semantic
  record. Pure-read branch holds normalized selector, exact selected version/
  ordered coordinates, evaluated-state fingerprint and observed_at, including
  exact Answer scope and ordered applicable verification identities when
  selected; no separate history branch or copied history bodies. Evidence
  admission has no delivery manifest: it binds exact source
  references/ranges and outcomes in the context transaction. Accepted-write
  branch holds only the canonical receipt selector and position binding:
  accepted effect facts are read from that receipt, never copied into the
  manifest. Completed-change branch holds the exact original selected surface/
  revision coordinates, immutable per-ref reasons and context coordinates, not
  copied statements or live qualification. All branches share selection identity/lifetime
  semantics; no nullable superset of incompatible state. Pure installation
  selectors have no repository owner. No copied evidence bytes, statements,
  semantic history, current qualification or accepted-effect authority.
- delivery_cursors(cursor_id TEXT PRIMARY KEY, selection_id TEXT NOT NULL
  REFERENCES delivery_selections ON DELETE CASCADE, position_json TEXT NOT NULL,
  UNIQUE(selection_id, position_json)). The typed position is collection
  identity, parent coordinates and item offset. There is no source-content or
  line-level position. Use the existing server UUID identity utility for opaque
  cursor IDs; get-or-create by position within the selection makes identical
  replay issue the identical next token. Do not expose encoded binding
  digests, storage keys, roots or path maps. The externally returned token
  is only the opaque issued cursor ID; unknown or wrong selector/position
  rejects via the existing continuation rejection taxonomy.

Before returning a first truncated read (including when only history remains),
commit the manifest and issued cursor; without durable binding do not claim recoverability. Bind evidence
references in the existing context transaction, using installation main plus
owning repository ATTACH under §19, with context lifetime. Bind exact reference
range coordinates and observation identities, never source bytes or a source
line delivery position. For pure read manifests, re-open
the exact normalized selection on continuation, compare complete ordered
selection and semantic state signature (canonical public state with
evaluation timestamps excluded; evidence fingerprints, curation/status,
root bindings, scope and membership included); if equal, use initial
observed_at for unchanged evaluations and same page; if different, stale
rejection names original obtain. Do not serve frozen CURRENT after drift.
Version-less exact snapshot binds the concrete selected version. Support
currency re-reads source bytes to verify recorded identity; no source copy and
no source content is delivered.
For completed Changed retain the full selected effect coordinates, per-ref
reasons and contexts before delivering first page. Re-qualify pinned refs on each resume; the tagged ChangedConclusion /
EffectDisposition entry occupies its original surface/ref position, never a
separate live list with shifted offsets. Verify disposition including successor
support before reaping; unknown/non-current successor stays outstanding.
Pure-read positions bind the evaluated-state fingerprint used to fit them
(excluding clock-only variation); independently recompute it on resume and
reject changed pure reads with their original exact obtain recovery. Effect
positions instead bind immutable selection and exact parent/offset; on resume
evaluate current qualification and context liveness at that same position,
then fit the remaining suffix using shared pure fitting rules. Validate
collection/parent against P2 §4.1's exact allowlist; no position under
mutable effect qualification. The live qualifier is part of its owning
item; fit its whole current representation or refuse without advancing
(FD-55/57). Immutable nested positions remain stable. Unchanged
evaluation yields the same slice/next position; changed evaluation can change
the fitting prefix but never selected membership or starting position. Retain
earlier effect positions while the selection is retained. The next position
is offset plus actually delivered item count; final position has no cursor.
No restart token, refreshed initial-family carrier, second effect copy or
semantic write. Ordinary position cursors return ResultPage.
Refresh expired contexts only for actionable owners. For accepted writes
persist complete immutable effect refs in receipt in the commit transaction;
manifest may be composed after commit, because receipt recovery reconstructs
that exact selection without a new mutation. Failure to create cursor then
returns accepted receipt identity and explicit recovery; no rejection.

Use existing LifecycleRetention policy: pure read manifest expires at
creation + context_lifetime; evidence binding lives with its context;
changed/accepted effect manifests at creation/commit + replay_retention
and retain beyond expiry while any pinned required obligation is not
disposed (FD-43).

**Operational disposal (F8, FD-37, FD-42–45).** Enforce context and pure-read
expiry at use even when physical deletion is deferred. A retained receipt
continues to own replay. An ordinary lookup qualifies its own selection
without initiating disposal of unrelated historical effects.

The [operator command](recovery.md#reclaim-expired-operational-state)
uses the one-shot installer path after §17.2 administrative and pending
checks. Hold administrative ownership and shared store-use admission while
opening the existing installation with all registered roots. Run
`FunctionalPyramidService.reap_expired` once and close the runtime before
releasing ownership. Reclamation depends on operator invocation. Context
construction, allocation and shutdown do not trigger an installation sweep.

Keep one installation retention owner. Expired investigation contexts and
pure-read manifests can be reclaimed from their deadlines without resolving
semantic support. For receipts and completed change selections, the service
reads typed candidates and applies core retention rules to the recorded
identities and effects. Obtain any required live facts through the shared
evaluator. The SQLite shell deletes only approved identities after an exact
identity, version and expiry recheck. For reference-dependent eligibility,
acquire the §19 transaction-bound repository capabilities before final qualification and
keep the relevant semantic versions locked through deletion. Service owns
that final evaluation; shell checks and deletes the approved identities.
For installation participation receipts, the same eligibility decision also
consumes the exact pending administrative request identity observed through
an existing installation/receipt shell capability (§17.2). Read the current
atomically published pending entry after acquiring the transaction-bound
capabilities and before final eligibility/deletion; validate the pending
request against the installation identity and canonical receipt key. Pending
intent is durable before its new request can commit and remains until verified
finalization, so an eligible old receipt cannot acquire a new pending owner:
new intents allocate new request identities, resume preserves the original.
No receipt lock acquired in reverse administrative order from runtime. Shared
store-use ownership excludes administrative restore/retirement; an atomic
finalization concurrent with reaping may conservatively retain a receipt.
Pending receipt identity, malformed/unreadable administrative state, changed
candidate or unavailable qualification retains affected receipts; never infer
absence from unreadable state. Finalized provenance alone is not a retention
hold (FD-43). The existing service decides; no duplicate receipt body, extra
pin table, second retention policy or semantic evaluator in the SQL reaper.
Delete cursor rows with their manifest. In the same attached transaction
that deletes an addressed context or receipt, remove the request binding
only when neither owner remains. If coordination fails, leave the linked
records intact. A repository-local purge cannot decide installation ownership.
No new clock, independent reaper or arbitrary TTL.
Hooks/readiness preview are observational:
use the same complete semantic selection, no context, delivery manifest,
receipt or cursor write for rendering a bounded advisory notice.
Repository-portable backups retain receipts, not transient delivery state;
a restored receipt remains sufficient to reconstruct its exact accepted set.
No runtime migration or schema fallback. Restore/reconcile the addressed
request index only during explicit provisioning/recovery using original
origin and key retained in canonical context/receipt; verify collisions
before opening restored state. No runtime scan or silent missing-index
fallback for an already bound request.

Budget fitting does not constrain semantic traversal or administrative
authority validation (§20). Preflight the minimal P2 §4.2 accepted-unavailable
envelope using the same canonical encoder, receipt key and largest encoded
size of its fixed reason/recovery variants and commit-time representation;
no invented budget or unbounded diagnostic string. Once committed,
compose this envelope directly from committed selector/time on detail or
cursor failure, or failure encoding the richer result. Do not call the failed
projection or historical migration branch to construct it. If even minimal
transport delivery fails, receipt lookup/identical retry recovers the
committed effect. Preserve accepted receipt and never reject a committed act. A single
oversize indivisible semantic fact yields FD-57 unavailable with exact public
coordinate; do not fabricate a progress token or raise the ceiling.

## 14. Offline schema transition

**Owner-directed separation of implementation and operational verification (2026-11-29).**
Complete PUB-07A and every dependent implementation task using the canonical
contracts and isolated GitHub Actions fixtures. The unavailable actual-store
audit is not an implementation prerequisite. Do not defer source changes,
fixture-based transition verification, or public delivery integration on that
account. Retain the existing staged archive, mapping, verification,
activation/rollback and runtime refusal mechanisms. Verify historical
preservation against representative supported source formats. A pushed
schema-16/2 preview is not proof of compatibility with the completed contract.
The Beta 5 source format kept the schema-16/2 numbers and used the shared
`meta.format_identity = beta5-domain-coverage-v1` marker, written only during
new provisioning or verified offline staging and checked on open and attached
transactions. The prior `beta5-pub-contract-v1` schema-16/2 format is an
explicit offline source, not a compatible runtime format. Extend the existing
typed inspection and transition manifest in `shell/store_transition.py` to
identify each source and target by schema version and format identity. Legacy
supported pre-marker schemas retain their existing explicit source
classification; an unidentified 16/2 preview is not a supported source.
Derive the coordinated group and member artifact namespaces from target format
as well as schema; preserve earlier manifests, archives and exports without
reuse or overwrite. Use the same identity in source admissibility, manifest
binding, stage/mapping selection, already-current, publication, verification,
resume and rollback decisions. Unidentified or incompatible previews are
refused, never silently relabeled, defaulted, reset, or converted at runtime. Actual preview/development and
archived-store inspection, exact mapping for any incompatible existing
preview, and operational conversion authorization remain deployment/acceptance
requirements. No actual store is changed by this engineering authorization.
No lost admission outcome or outstanding obligation may be invented or
discarded. Use the existing offline owner and §19 transaction mechanism.
The owner has authorized proceeding with implementation and fixture-based
verification without actual adopter-store evidence; this is not a release,
custody, or destructive-maintenance authorization.

**Beta 6 installation transition.** Advance installation schema 2 to 3
through the existing offline transition owner. Repository schema remains 16.
Fresh installations use schema 3 with the same format marker. Earlier
installation schema 2 instructions below describe the input format.
Quiesce writers, preserve a verified restorable original and stage all changes
before atomic replacement. For each ACTIVE version reconstruct only from the
complete exact matching source fingerprints, strict decode and full validation.
Missing, changed or invalid inputs block conversion with exact recovery
coordinates. Restore verified sources before retry. Preserve prior receipts,
historical identities, pending obligations and resumable selections. Verify
round trips and candidate routes before switching. On failure discard staging
or restore the verified original before admitting writes. After new writes
require explicit reconciliation before rollback. No runtime migration.

**Prior target (PUB and PY remediation): repository schema 16, installation schema 2.**
The explicit offline owner remains shell/store_transition.py, target
SCHEMA_VERSION=16. Support source schemas 7–15 and the verified prior
schema-16/2 format identified above. Existing mappings for
7–14 retain their documented preservation/classification and additionally
produce schema-16 receipts; add store_transition_schema15.py for lossless
15→16 mapping. No legacy decoder or migration on runtime open. Existing
schema-15 curation rows and all semantic/support/authority/verification/
surface boundary history, IDs, contexts and exact canonical evidence are
preserved without semantic change. In the schema-15 offline mapping, factor
VerificationRun's fixed execution fields into VerificationRunFacts, Challenge's
fixed fields into ChallengeFacts, ChallengeResolution's reasoning/result
identity into ChallengeResolutionFacts and ResolvedChallengeRecord's revision/
recorded_at into ChallengeDispositionDecision. Preserve all original ordered
observation, limitation, target, evidence, resulting/withdrawn and disposition
collections and exact state; reconstruct the source facts for migration
comparison, not a runtime compatibility reader. Existing IDs, timestamps and
historical missing/contradictory detail remain exact. Preserve every legacy
receipt key, original digest,
commit/expiry and recorded context/effect identities. Use one current
closed accepted-effect union; if old action/target details are absent and
not uniquely evidenced, map to HistoricalAcceptanceDetailUnavailable
(containing exact recorded accepted IDs/versions/effect refs and fixed
public reason/recovery). Never infer action from snapshot differences or
fabricate surface receipts. Replay compares original digest and returns
accepted identity with unavailable detail, not new mutation, conflict or
invented empty effects. New schema-16 receipts must contain exact typed
effects (§12); migrated incomplete details cannot be created by runtime
write. Preserve curation and receipt references even when contexts expired.

Extend the same explicit inspect/archive/stage/verify/activate/rollback
administrative transition to installation schema 1→2 (existing
shell/sqlite_store/functional_pyramid.py DDL and ports). Installation 2
preserves every pyramid version/member/exclusion/receipt including raw
digest and immutable dependent refs, migrates missing original cause facts
as historical-detail unavailable (never DIRECT by default), adds §13 delivery tables and §17.1
addressed-request binding table, initially empty. The prior-format
schema-16/2 directory read binding persists the scalar placement projection
(`DirectoryReadBinding.placements`); it cannot decode as the grouped
projection. On the staged copy only, validate the prior delivery binding
classification, retire all prior-format pure-read selections and their
cursor rows, and preserve accepted-write and completed-change bindings,
positions and cursors. Retire pure reads because their old evaluation and
positions cannot be guaranteed across the changed projection and route
identity contract; an old pure-read continuation receives the existing
invalid/stale result and the client repeats the original pure selection.
Verify exact classification and retained identities before publication;
refuse unknown or contradictory binding shapes rather than dropping them.
Keep receipts, route dependency digests, outstanding effects, observations,
curation and provenance intact. Keep old declarations explicitly degraded
until owner-approved Version-2 classification is supplied and Version-4
sources are generated and accepted through governed revision (§21).
Stage and verify every affected registered repository
and the installation DB before publication; acquire existing exclusive
sqlite ownership for the full installation and affected stores, reject
live runtime, reuse the format-aware transition manifest and rollback
protocol. Activate as one explicit administrative transition with restart-safe
manifest and compensation from verified archive if interrupted; runtime
refuses mixed schema or format sets until completion. Recognize a partially
published target only through its exact current-transition manifest and verified
staged/published digest, never numeric schema equality or a prior completed
manifest. No automatic installation migration on startup or ordinary read.
The Beta 5 installer created the 16/2 format for fresh setup. Preserve
post-transition writes and the existing rollback/re-entry restrictions.
The existing schema-14→15 curation derivation (§25) is historical and is
composed into the current offline target without intermediate runtime.

Verification: all prior supported source versions plus 15/1 and the prior
identified schema-16/2 format with its earlier completed transition manifests,
archives and exports present; reconcile retired pure-read selection/cursor
counts separately and preserve all other applicable row counts, identities,
curation, support indexes, exact boundary history,
receipt digest/replay and accepted obligations; prove legacy missing
detail stays explicitly unavailable, no fabricated historical effects.
Failure injection at archive, stage, verify, activation and rollback
boundaries, including restart after partial same-schema publication; preserve
prior artifact identities/digests, refuse unidentified previews and mixed
schema/format runtime sets; same original request replays after migration. Repository-portable artifacts remain repository state,
installation configuration/delivery state remains installation-local.

## 15. Host delivery and managed assets

**Authority:** FD-38–FD-41, FD-49–FD-58; F7, F8, F10; L8.

Keep stdio transport and the existing host adapters. Generated MCP schemas come
from the canonical model/schema owners; host adapters may project transport but
may not create a second semantic grammar.

Installer-owned assets include managed skills/instructions and supported host
registration/hook/plugin integration. Generated or managed copies are derived
from their canonical sources and foreign host configuration is preserved.

The OpenCode integration includes the bounded prompt-admission readiness wait
needed so the first model turn can see Span tools. Host-specific lifecycle-hook
composition and notice behavior are owned by §22; this section owns only the
general host/managed-asset boundary.

OpenCode plugin scope and host-specific configuration are installer mechanisms
documented operationally in [Install and connect](install.md). Codex, Claude
Code and OpenCode hook registration must preserve the exact configured Span
installation identity, including a non-default data directory, rather than
silently falling back to another installation. A configured host integration is
not by itself evidence that an authenticated model received the behavior;
delivery claims belong to [Acceptance and evidence](acceptance.md).

Product-value measurement remains governed by G5/F8. No universal time/token
claim or synthetic release threshold is created by this technical layer.

## 16. Verification ownership

Mechanism conformance is demonstrated by the executable
[functional-acceptance matrix](functional-acceptance.md),
[invariant audit matrix](invariants.md), installed/package lanes, and
[Acceptance and evidence](acceptance.md).

This Layer-4 document does not maintain a second table of test status or
candidate completion. Test names and release evidence may change without
changing the mechanism authority they verify.

## Part C — Version 1 Functional Pyramid mechanisms

Part C implements the binding Version-1 behavior in lifecycle §4/§7 and
FD-61–FD-94. It does not redefine those requirements. Part B remains mechanism
authority for the pre-existing semantic lifecycle unless a Part-C decision
explicitly adapts that mechanism; former Part-A baseline evidence is historical.

### Part-C derivation map

This is the canonical Layer-3 → Layer-4 association for Version 1. Layer 3
remains mechanism-independent; this table points downward from each functional
owner to its primary technical mechanism and verification owner. Supporting
sections may contribute plumbing, but they do not create another functional
owner.

| Functional authority | Primary technical mechanism | Verification owner |
| --- | --- | --- |
| FD-61 | §19 participation persistence + §20.1 projection | lifecycle store/service + ask integration |
| FD-62–FD-69 | §17 directory-scope/placement representation + §18 resolver | pure scope/graph tests + ask integration |
| FD-70–FD-74 | §17 declaration/identity carriers + §18 resolution; FD-74 projection in §20.1 | graph/source-binding + ask integration |
| FD-75–FD-77 | §18 support evaluation + §20.2 understanding record composition | support + lifecycle record tests |
| FD-78 | §20.1 ask composition | answer-service/MCP tests |
| FD-79 | §20.3 shared effect engine + §20.4 participation write composition | reconsider + pyramid-write tests |
| FD-80 | §17 strict declarations + §18 resolver | graph validation tests |
| FD-81 | §18 FunctionalRouteSupport evaluation | support-service tests |
| FD-82 | §19 versioned membership persistence + §20.4 write composition | store/service CAS tests |
| FD-83 | §18 health evaluator + §20.1 status projection | health/status tests |
| FD-84 | §17 complete declaration input + §20.1 pure candidate validation | candidate-validation tests |
| FD-85 | §19 receipt/transaction mechanics + §20.4 accepted/replay projection | store/service replay and atomicity tests |
| FD-86–FD-87 | §17 directory-scope containment/root invariant + §18 resolver | totality/reachability tests |
| FD-88 | §18 reverse graph traversal + §20.3 impact traversal | graph/reconsider tests |
| FD-89 | §20.3 shared effect engine + §20.4 Functional Pyramid projection | reconsider/pyramid-write tests |
| FD-90 | §20.1 same-scope ask composition + §20.2 normative derivation | ask/record tests |
| FD-91 | §18 independent support/health evaluation + §20.1/§20.2 composition | support/ask/record tests |
| FD-92 | §20.1 lifecycle projection separation + §22 generated wire | MCP schema/integration tests |
| FD-93 | §20.4 Functional Pyramid record composition | lifecycle service/MCP tests |
| FD-94 | §22 skill/hook/host delivery | hook/skill/host-contract tests |

Version 1 also adapts established mechanisms whose functional ownership remains
in FD-1–FD-60:

| Existing functional owner | Version-1 adaptation |
| --- | --- |
| FD-2–FD-4 | §19 separates repository-scoped receipt/context identity from installation-scoped Functional Pyramid writes |
| FD-9–FD-16 | §18 adds FunctionalRouteSupport to the one existing support evaluator |
| FD-17–FD-22 | §20.3 extends the one reconsider/effect traversal across governance dependencies |
| FD-23–FD-29 | §20.1 composes Functional Pyramid orientation into existing Answer/Gap behavior |
| FD-30–FD-37 | §20.2 derives governance support inside the existing understanding writer |
| FD-38–FD-41 | §20/§22 extend existing closed public result/failure unions without another operation |
| FD-43–FD-48 | §19/§21 extend retention, replay, CAS and offline transition mechanics |
| FD-49–FD-58 | §22 extends generated wire, hooks, skills and managed-host delivery |


### 17. Canonical carriers, directory scope and declaration boundary

**Authority:** F1, F6, F7, F11, F12; L7–L8, L12–L14; FD-62–FD-74,
FD-80, FD-82, FD-84, FD-86–FD-88.

Add one canonical core model module for Functional Pyramid domain carriers and
export those carriers through the existing `span.core.model` package. Do not
create setup/runtime DTO variants. The canonical family contains the Layer-2
identities, member intent/view, participation/effect, status/view/candidate,
findings, receipt selector/retrieval, document placement/declaration, directory
selector, route identity and `FunctionalRouteSupport`. Existing `EvidenceRequest`,
`EvidenceRef`, `EvidenceScope`, `AuthorityBinding`, `SurfaceKey`,
`ChangedSurface`/`ChangedConclusion` and `InvestigationContextRef` remain
their current owners and are reused.

The public read projection uses the exact Layer-2 carriers
`FunctionalPyramidPath`, `FunctionalPyramidPlacementView`, `FunctionalPyramidCoverageView`,
`FunctionalPyramidPublicFinding`, `FunctionalPyramidValidationFinding`,
`FunctionalPyramidView` and `FunctionalPyramidUnavailable`; their field sets are not re-decided in the
wire/shell layer. `FunctionalDocumentRoute` and `FunctionalRouteProvenance` are
internal resolution carriers used by directory resolution, record-time authority
support and reconsideration; they are never serialized into an answer.
Declaration carriers remain distinct from resolved route carriers:
declarations hold repository-owned whole-document placements, while resolved
routes reuse the existing `AuthorityBinding`.

`FunctionalPyramidDirectorySelector` is the public exact-directory selection
inside `ask`. It carries `repository_id` and normalized repository-relative
`directory`, with `.` as the repository root. The corresponding view sets
`directory` and leaves `semantic_scope` absent. Ordinary surface obtain sets
`semantic_scope` and leaves `directory` absent. The response carries exactly
one selection.

The new support union gains exactly one branch:
`FunctionalRouteSupport`. Its canonical payload contains the repository whose
semantic conclusion owns the dependency, the Functional Pyramid identity that
governed the revision, the exact persisted semantic `EvidenceScope`, and the
server-derived route identity. The route identity is a canonical digest/value of
FD-73 applicability state; canonical document content is never part of that digest or
carrier. Existing authority dependencies continue to carry each applicable
`AuthorityBinding` separately.

**Directory scope representation.** Implement one strict
`FunctionalDirectoryScope` carrier: one normalized repository-relative directory
string, with `.` as the repository root and widest scope. Its algebra is
deterministic and symbolic:

- `.` contains every scope;
- a scope contains itself;
- scope `a` contains scope `b` iff `a == "."`, `b == a`, or `b` begins
  with `a` followed by `/`;
- two scopes intersect iff either contains the other;
- otherwise they are disjoint.

There is no PATH, PREFIX, SYMBOL, REPOSITORY, glob, regex, suffix match or
free-form selector kind. A declaration's finite excluded-subtree tuple is
an explicit FD-66 coverage operation, not a selector language. The exact string `.` is the sole root
sentinel and is valid. Every non-root value must already be canonical POSIX
relative-directory form: non-empty, not absolute, no empty segment, no `.` or
`..` segment, no trailing separator and no non-POSIX separator. Invalid input
is rejected rather than rewritten into another scope.
The scope constructor serves the coverage entries of §17.2 and their derived
declarations. Runtime resolution consumes those declared coordinates, not
classification prose or document metadata (FD-62/66).

Use the existing registered-root mapping and `public_pyramid_path` coordinate
owner to compose inclusion roots and excluded subtrees. Extend the existing
pure scope algebra in `src/span/core/functional_pyramid.py`, not the host or
public projector. Compute intersection, difference and union-containment
symbolically: the finite canonical prefix boundaries of all input subtrees
partition the extent into root regions minus their immediate descendant
boundary regions. Membership is constant in each region. Compare qualified
roots first, use segment containment, and discard redundant boundaries for
equal effective sets. Exact point selection uses direct membership.
Do not enumerate filesystem directories, create a parallel coverage registry
or materialize semantic scopes as file inventories. FD-62–70/86 own the
selection and structural predicates.

**Placement carriers.** Keep `FunctionalDocumentIdentity` as repository plus
canonical document locator. `FunctionalDocumentRef` adds its authoritative
layer. `FunctionalDocumentPlacement` remains the stable declaring-repository,
document and inclusion-scope key. Extend the existing
`FunctionalDocumentDeclaration` with required
`excluded_subtrees: tuple[str, ...]`; retain its typed
`governing_placements` tuple. The declaration facts do not change the
placement key. The classification row owns all coverage entries for one
document; derived declarations represent those entries, not independent
classification decisions. No new competing placement or document identity.

Resolution performs one exact authority lookup by the document's repository and
locator. Exactly one `AuthorityBinding` must match, its evidence repository and
locator must be identical, and `section_or_span` must be absent. No anchor,
section key, opaque alias or similarity lookup is permitted. Strict decoding
rejects an invalid locator as `INVALID_DOCUMENT_REFERENCE`. Resolution reports
`MISSING_DOCUMENT_AUTHORITY` for no exact binding,
`AMBIGUOUS_DOCUMENT_AUTHORITY` for more than one,
`NONCANONICAL_DOCUMENT_AUTHORITY` for a repository/locator mismatch or
section-bound evidence, and `DOCUMENT_UNAVAILABLE` when the exact canonical
source fails the FD-66 ownership and open check. Use the filesystem path
port without the text probe or a content fingerprint. Binding status and content currency continue through
the existing authority-support evaluator.

**Declarations and bootstrap.** Add the canonical domain carriers in
`src/span/core/model/functional_pyramid.py`, the pure resolver in
`src/span/core/functional_pyramid.py`, the orchestration service in
`src/span/service/functional_pyramid.py`, and the external source capability
in `src/span/ports/functional_pyramid.py`. The existing package exports remain
the public import boundary.

Span maintains the conventional navigation bootstrap at
`.span/functional-pyramid.json` as derived configuration (FD-88A), not authority
or another user-supplied initialization input. Its strict JSON shape is:

```text
{
  "version": 2,
  "declaration_sources": [EvidenceRequest, ...]
}
```

The installer derives this bootstrap and canonical member intent from the same
source set; the public candidate/write carries explicit member intent. Absence
of a bootstrap is not exclusion. Lower-level lifecycle operations retain their
explicit input contract, not a second governed installation workflow.

Each named declaration source uses the strict Version-4 grammar (FD-66);
Version 2 above is the navigation bootstrap, not a declaration:

```text
{
  "version": 4,
  "source_id": str,
  "kind": "repository" | "area",
  "scope": "." | "relative/directory",
  "documents": [
    { "repository_id": str, "document_ref": str }
  ],
  "placements": [
    {
      "document": {
        "repository_id": str,
        "document_ref": str,
        "layer": FunctionalLayer
      },
      "scope": "." | "relative/directory",
      "excluded_subtrees": [str, ...],
      "governing_placements": [
        {
          "declaring_repository_id": str,
          "document": { "repository_id": str, "document_ref": str, "layer": FunctionalLayer },
          "scope": "." | "relative/directory"
        } | "ROOT"
      ]
    }
  ]
}
```

The source-owning member supplies each placement's declaring repository.
The document may be owned by another instance member. Compose each coverage
entry's inclusion and exclusions in the existing root coordinate owner;
FD-65–70 govern membership, P0 ROOT and grouped parent-witness validity.
Governing references use the stable fully qualified placement key, including
for local references. Exclusions remain declaration facts resolved through
that key, not copied into each edge. The derived root source exists even
when its membership and placements are empty.

Duplicate non-identical placement identities or document relationships are
structural findings. A reference whose repository is not an instance member is
`INVALID_DECLARATION`; a reference into an unavailable member is
`REPOSITORY_UNAVAILABLE`; a missing identity in an available member is
`UNKNOWN_DOCUMENT`. Declarations contain no rule IDs, rule anchors, section
placements or copied canonical document content.

Pre-Version-4 sources are rejected as `INVALID_DECLARATION_SOURCE` for
candidate input; §21 owns the explicit replacement journey. No runtime
compatibility declaration parser or graph translation.

Strict declaration decoding remains two-stage without a second carrier.
The source decoder establishes JSON, `version: 4`, source ID, kind,
canonical source scope, membership and recoverable placement entries.
Unknown fields/version/kind, empty source ID or invalid source scope are
source decoding failures. For recoverable entries, validate inclusion and
excluded subtree coordinates with the existing `FunctionalDirectoryScope`
constructor and FD-66's pure branch predicate. A malformed branch emits
`INVALID_PLACEMENT_SCOPE` at available coordinates without constructing
an invalid declaration. Shell does not own classification.

The `FunctionalPyramidDeclarationPort` reads only the exact bootstrap/declaration
sources named by member intent across registered repositories. Version-4
declaration sources are whole documents: each member
`EvidenceRequest.ranges` must be empty. A non-empty ranges tuple is rejected as
`INVALID_DECLARATION_SOURCE` before declaration parsing; the port never treats
a selected fragment as a complete declaration document.

Its shell implementation resolves repository roots through the existing
`LifecycleStorePort.require_repository` owner and existing exact source
capability. Strict whole-document decoding creates the canonical carriers;
semantic graph validation remains pure core/service behavior. No directory
scan, similarity search, file-name inference or model call participates.

Source-set topology, membership consistency, placement-scope equality,
placement-identity uniqueness, governing-edge legality, cycles and root totality
are pure structural checks over decoded sources. The complete instance validator owns cross-source document/layer and effective
coverage conflicts; the source-local validator owns membership and placement
consistency. FD-65/66 distinguish legitimate disjoint placement reuse. Installation
preflight consumes the decoder's structural findings and performs every pure
structural check that does not require installed authority bindings; it does not
implement a partial candidate validator.

The declaration port reads working inputs during candidate validation,
acceptance, explicit health checks and verified offline transition. For lookup
and support use the accepted version facts. Rebuild derived structure from
them on restart. Keep at most the verified active projection per instance.
Invalidate it on membership, version, root or availability changes and
discard on failure or close. Observe live document accessibility per lookup.
Never cache support decisions or read working declarations to select a route.

**Ordered surface obtain.** Extend the existing typed selector, result and
delivery unions and canonical schema. Address through AddressingService
before owner dispatch. AnswerService evaluates each position before fitting,
sharing one consistent instance observation and equivalent directory selection
per call. Key selection by active bindings, owner and exact effective extent.
Keep surface-specific scope, evidence and route identity separate. Use the
existing continuation service once, with outcome ordinals as parent coordinates.
Bind order, addressing and evaluated fingerprints under FD-55. Preserve
singular manifests, release per-call observations on failure and cancellation,
and issue no admission context or receipt.

Use one pure `share_placements` projection on each ordered outcome tuple
before exact sizing and delivery, including initial prefixes and resumed
outcome parts. Validate local references at the containing tuple boundary.
Use the expanded selection for fingerprints, collection ranges and live
requalification. No persisted reference table or change to ordinary views.

**Runtime composition boundary.** Version 1 has two construction levels and
they must not be collapsed.

A repository runtime is the raw registered-repository capability set: canonical
repository identity/root, its repository-scoped `LifecycleStore`, exact
filesystem evidence source. It contains no structural-navigation provider
or composed
`AnswerService`, `LifecycleService`, `SupportService`,
`ReconsiderService` or `ServiceContext`.

The installation runtime owns the registry/resolver of those raw repository
runtimes, the installation-scoped Functional Pyramid store, declaration and
repository-qualified authority/evidence access, one
`FunctionalPyramidService`, and the factory that composes ordinary repository
`ServiceContext` instances with those installation capabilities. The
Functional Pyramid service may depend on raw repository-runtime capabilities;
it must not obtain repository access through an already-composed
`ServiceContext`. MCP transport is downstream of this graph and never becomes
a semantic owner.

This split is required to avoid a composition cycle in which the Functional
Pyramid service depends on repository services that themselves require
Functional Pyramid orientation/support. No second repository-runtime DTO family
is introduced: the shell may use one internal typed capability object/port for
the raw runtime and the existing `ServiceContext` remains the composed
operation context.

**Version-1 service-construction contract.** Mandatory installation capabilities
are constructor invariants for the semantic services used by production
operations, not optional feature switches. The canonical production
`ServiceContext` composition supplies all of the following together:

- `AnswerService` receives the installation Functional Pyramid orientation
  projection;
- `LifecycleService` receives the installation Functional Pyramid route
  projection;
- `SupportService` receives both the Functional Pyramid route evaluator and
  the repository-runtime resolver used for repository-qualified authority and
  evidence access;
- `DependencyEffectService` receives the Functional Pyramid route-impact
  resolver, repository-runtime resolver, registered-repository resolver and
  repository-qualified support resolver; and
- `ReconsiderService` receives that already-composed
  `DependencyEffectService`.

No production semantic constructor may interpret an omitted capability as a
valid operating mode. In particular, `ReconsiderService` must not manufacture
a repository-local effect engine when the installation engine is absent,
`DependencyEffectService.repository_change` must not skip Functional Pyramid
route-impact traversal because a callback is absent, and `SupportService` must
not evaluate a cross-repository authority dependency through its local store
because the repository-runtime resolver is absent. If a constructor retains an
optional seam solely for isolated unit testing, invoking semantics that require
that seam must raise an invariant/programming error before a domain result is
created. Production composition and installed acceptance must never exercise
such a partial construction.

Unit tests that do not need a real installation may inject explicit typed
deterministic capabilities representing the intended participation state. They
must not obtain legacy behavior by omitting Functional Pyramid dependencies.

### 17.1 Functional Pyramid read API

**Authority:** G1, G7, G8; F11, F12; L11–L13; FD-54–FD-57, FD-74, FD-86, FD-88.

One operation answers one question. A field is public only when the consumer
question requires it. Internal resolution state is never serialized into an
answer, and no read result carries another read result's data.

| Operation | Question | Answer |
| --- | --- | --- |
| `ask` + `FunctionalPyramidSelector` | Is this repository governed? | participation state, version, live health, member repository IDs and actionable findings |
| `ask` + `FunctionalPyramidDirectorySelector` | Which documents govern this directory? | route `status`, ordered `placements`, `declared_layers`, `absent_layers`, `unresolved` |
| `ask` + `FunctionalPyramidCandidateSelector` | Would this activation or revision be valid? | validation findings, graph findings, activation readiness |
| `ask` + `FunctionalPyramidReceiptSelector` | What was accepted for this write? | exact immutable accepted effects/member evidence, no private replay digest |
| `record` (functional_pyramid) | Change participation | receipt selector, action/identity/version, participation and dependent effects |
| `reconsider` | What must be re-established? | changed surfaces and conclusions |

**Shared registered-root address capability (FD-1/62; lifecycle §4.1).**
Use the existing registered locator callback from shell/mcp_server.py and
installation_runtime.py to compose a mandatory typed registered-root
capability at the installation runtime, not inside Functional Pyramid
service/declaration parsing. Extend the existing filesystem evidence/root
adapter and port owner for canonical root/nearest-existing-ancestor facts;
core identity/containment owns deepest-root selection and rebasing. Service
composition owns request normalization/operation scope validation before
runtime selection. The adapter decodes and hands the typed request to that
owner; remove path/continuation routing decisions and duck-typed field
inspection from MCP wire. Ordinary services, FP directory and hooks consume
the same capability and canonical normalized identities. No second registry,
private path output, or route normalization in downstream service branches.
Address requests before selecting the repository runtime; identities/context
selectors route directly as today. Normalize every local path in a request,
validate one semantic owner before evidence/context or write; for reconsider
union repository-qualified changed roots in one shared effect-engine call.
Do not reinterpret retained EvidenceRefs or declarations. Native hook paths
use this same capability. Directory path existence is checked only after
owner resolution; deleted change paths use the nearest existing ancestor.

For request retry routing, retain the installation index introduced in schema 2,
addressed_requests(addressing_repository_id TEXT NOT NULL, request_id TEXT
NOT NULL, owner_repository_id TEXT NOT NULL, binding_kind TEXT NOT NULL,
PRIMARY KEY(addressing_repository_id, request_id)). This is a lookup index of
existing canonical admission or receipt owners, not a second receipt or
request digest. Resolve it before path translation; verify original content
against canonical owner's receipt/context binding. For explicit ask admission,
compute the original semantic request digest from decoded origin-relative
selector/scope and the §9 canonical locator/range set, before root translation.
Include operation and all other semantic fields; preserve addressing origin
and request key. Equivalent reorder/duplicates hash identically; changed
selection or other semantic inputs conflict. Resolve retained origin first
without re-resolving paths; only a new request derives the owner-relative
context binding. Context binding_digest describes that effective selection,
not a second competing origin digest. Keep the original digest at canonical
context/receipt owner, never in the routing index. For existing ordered
recording commands preserve their canonical action order and receipt identity. For new addressed
admission/write, reserve the origin key and canonical owner key within the
existing installation main + attached owning repository BEGIN IMMEDIATE
transaction; check both origin binding and existing owner receipt/context.
Conflicting binding rejects; commit the index row and context/receipt effect
atomically, including no-op acceptance. Replay reads original accepted state,
not another write. Canonical direct requests retain existing owner namespace;
serialize arbitration for direct and addressed requests that contend for the
same origin key through the same installation transaction reservation before
opening a repository write. Ordinary pure reads and previews do not acquire
write locks. The transaction-bound repository port reuses existing canonical
receipt/context/surface transition writers; do not invoke a second independent
repository BEGIN IMMEDIATE on another connection while holding ATTACH locks. Store original address origin and request
payload digest in canonical context/receipt, preserving pretranslation
content identity and allowing index reconciliation after recovery; no
second writer or copied digest in index. For migrated pre-addressing
contexts/receipts original origin is the canonical owner; no invented
aliases. Do not open unrelated stores for path resolution; transaction owner
opens only selected origin/owner stores needed for request arbitration.

Directory address resolution precedes `_active_participation` in
`FunctionalPyramidService.directory`. Reuse the registered repository ID/root
mapping supplied by the installation/runtime composition and the existing
filesystem containment owner (`FilesystemFunctionalPyramidDeclarations`); the
pure segment-containment/unique-root selection belongs in the core. The existing `registered_locator` callback in `shell/mcp_server.py` reads
`McpAdapter.repository_locators`; `shell/installation_runtime.py` already
receives it and the registered IDs. Inject that same installation-owned capability through
`open_functional_pyramid_service` in `shell/functional_pyramid.py`; declaration
reading consumes resolved canonical repository coordinates only, never owns
another root resolver. Do not use
`FunctionalPyramidService._repository_paths`: it addresses attached lifecycle
stores for transactions, not repository roots. Resolve roots without opening
every member store, crawling directories or creating a second registry. Pass the resolved repository and relative directory
to the existing `resolve_functional_pyramid_directory_route`. Keep canonical
`FunctionalDocumentRef`/`FunctionalDocumentPlacement` and route identity
owner-relative. At the existing public projection owner, derive the root basis
and `FunctionalPyramidPath` values through one pure registered-root coordinate
function (FD-62). The canonical `FunctionalPyramidPlacementView` groups selected witnesses by
canonical document identity and projects the P2 coverage tuple through the
same coordinate function, including exclusions. Do not copy owner-relative
paths or declaration carriers into the public result.
Reuse the projection for findings, ordinary orientation and non-ACTIVE
selection. Construct the public view before encoded-size fitting. Bind
`_directory_page` to the original address, resolved selection and projected
root/path bindings (FD-62, FD-88C); no independent route or authority resolver. The status API
is not a member-root discovery API. Do not expose absolute roots, namespace
maps or private path-resolution state. All path-addressed lifecycle consumers follow the shared resolver above;
identity-addressed requests retain their exact canonical owner.

The directory answer is exactly (complete page):

```json
{
  "pyramid_id": "...",
  "version": 5,
  "resolved_repository_id": "member",
  "directory": {
    "repository_id": "workspace",
    "path": "projects/member/workflows/contract_integrity_audit"
  },
  "status": "RESOLVED",
  "placements": [
    {
      "document_repository_id": "member",
      "layer": "P0",
      "document": {
        "repository_id": "workspace",
        "path": "projects/member/AGENTS.md"
      },
      "coverage": [
        {
          "declaring_repository_id": "member",
          "scope": {"repository_id": "workspace", "path": "projects/member"},
          "excluded_subtrees": []
        }
      ]
    }
  ],
  "declared_layers": ["P0"],
  "absent_layers": ["P1", "P2S", "P2W", "P3", "P4"],
  "unresolved": [],
  "truncated": false,
  "omitted": [],
  "next_after": null
}
```

Public findings use exactly `reason`, `detail`, `recovery`, optional
`repository_id`, optional `directory` and optional `placement` using the
canonical public path/placement coordinates in lifecycle §4.1. The public
reason vocabulary and its fixed mapping are FD-88B. A public finding contains no
`declaration_locator`, no internal reason enum and no authority payload. The
service projects internal FD-71 findings into this carrier at the boundary; the
internal finding remains server-side.

Candidate results use the same public finding for `graph_findings`.
`validation_findings` use the public lifecycle reasons plus
`DECLARATION_INVALID` for missing or invalid declaration sources; the internal
`MISSING_DECLARATION_SOURCE` and `INVALID_DECLARATION_SOURCE` are not serialized.
The public validation finding keeps `expected_version` and `current_version` and
drops `declaration_locator`. Status results use the public finding for
`findings`. Unavailable results carry public `failure` and `recovery` text that
contains no internal reason code or internal locator.

The wire schema contains only public carriers. A conformance test asserts that
no internal finding carrier, internal reason enum or `declaration_locator`
appears in the generated schema; the installed-MCP journey asserts that only
public reasons are returned.

It contains no `routes`, `downstream_placements`, `governing_placements`,
`authority` binding payload, per-path `provenance` or instance `health`. An
ordinary surface or reference `ask` carries this same compact projection for the
surface's directory; it never carries internal resolution carriers.

Internal-only, never serialized:

- the selected coverage witnesses and applicable governing edges, used by `record` to
  derive authority-support dependencies;
- the reverse index of dependent placements, used by `reconsider` and
  Functional Pyramid change propagation;
- per-path provenance, retained to preserve multi-path identity and route
  support;
- internal FD-71 findings, internal validation reasons and declaration source
  locators;
- `AuthorityBinding` payloads, evaluated through ordinary support rules.

A future document-impact selection (`document → dependents`) is a separate API.
It has no consumer today and is not implemented or required for Beta-5
acceptance; FD-88 defines its non-predictive semantics. Preserve the compact
projection and internal reverse traversal established by the completed
read-API over-fetch remediation. Do not reintroduce its retired public fields.

Directory selection uses the §13 fitter and manifest. Bind original address,
resolved owner/directory, projected root/path bindings and declaration version;
`after` resolves the issued cursor for this exact selection and returns
ResultPage. Embedded governing selections use the enclosing result cursor.
Refer to FD-88C and P2 §4.1 for guarantees, not a separate paging grammar.

### 17.2 Functional Pyramid initialization import

**Authority:** G7–G8, F11–F12, lifecycle §7.1, FD-66–FD-68, FD-86–FD-88A, FD-93.

One classification file is supplied per participating repository. Its exact
Version-2 grammar is illustrated below; `coverage` is required and nonempty
for each place row:

```json
{
  "version": 2,
  "rows": [
    {
      "declaring_repository_id": "repo-a",
      "repository_id": "repo-a",
      "document_ref": "docs/goals.md",
      "disposition": "place",
      "layer": "P0",
      "coverage": [
        {"scope": ".", "excluded_subtrees": [], "governing_documents": ["ROOT"]}
      ],
      "authority_kind": "REPOSITORY_RULE",
      "authority_status": "ACCEPTED"
    },
    {
      "declaring_repository_id": "repo-a",
      "repository_id": "repo-a",
      "document_ref": "docs/billing-design.md",
      "disposition": "place",
      "layer": "P3",
      "coverage": [
        {
          "scope": "src/billing",
          "excluded_subtrees": ["src/billing/legacy"],
          "governing_documents": [
            {"declaring_repository_id": "repo-a", "repository_id": "repo-a", "document_ref": "docs/goals.md"}
          ]
        },
        {
          "scope": "web/billing",
          "excluded_subtrees": [],
          "governing_documents": [
            {"declaring_repository_id": "repo-a", "repository_id": "repo-a", "document_ref": "docs/goals.md"}
          ]
        }
      ],
      "authority_kind": "REPOSITORY_RULE",
      "authority_status": "ACCEPTED"
    },
    {
      "declaring_repository_id": "repo-a",
      "repository_id": "repo-a",
      "document_ref": "docs/legacy.md",
      "disposition": "exclude",
      "exclusion_reason": "superseded authority"
    }
  ]
}
```

The top level has exactly `version` and `rows`. Each place row has
exactly `declaring_repository_id`, `repository_id`, `document_ref`,
`disposition`, `layer`, `coverage`, `authority_kind`, `authority_status`.
Each coverage entry has exactly `scope`, `excluded_subtrees`,
`governing_documents`; all scope strings are relative to the declaring
member. P0 entries have exactly ["ROOT"]; other entries carry nonempty
qualified document references with precisely the three repository/document
fields illustrated above. Exclude rows have only the three identity fields,
`disposition` and `exclusion_reason`. Unknown fields, unsupported versions,
mixed dispositions or repeated declaring-member/document pairs fail.
An empty row list is allowed for an explicitly selected member if totality
holds under FD-86. Source owner matches the mapped member; document
owner is a selected member.

Extend the canonical typed classification row in
`core/model/classification.py` to carry one tuple of coverage entries (a
typed coverage entry holds the inclusion scope, exclusions and existing
qualified governing-document identities). No alternate scalar-scope grammar.
Index the complete member set by declaring-member/document identity and
derive stable placements per branch. Resolve each qualified governing-document
reference to all its intersecting applicable parent branches at the named
declaring member, then group the explicitly referenced witnesses by canonical
document identity and apply FD-67's union-containment relation once per group.
Reject ambiguous coverage, unknown parents and conflicting canonical
layer/kind/status before mutation.
An excluded row creates no placement; independently owned bindings remain
subject to FD-88A. A shared document placed elsewhere retains its unique
canonical binding.

Reuse `derive_functional_pyramid_declarations` in `src/span/core/functional_pyramid.py`
and the canonical model in `src/span/core/model/classification.py`. Extend the
existing derivation to supply the exact `AuthorityBinding`, `EvidenceRef`,
`EvidenceRequest` and `FunctionalPyramidBootstrap` values consumed by the existing
owners. Group sources by declaring repository and inclusion scope; derive one root
source per member even if empty. Source identity is a stable function of those
coordinates, independent of its address. Derive exclusions and branch-specific
parent-placement keys from the classification; do not hand-edit generated files. New whole-document
binding evidence uses the exact repository/locator, `DOCUMENTATION` source kind,
row kind/status and the existing stable `authority-document-` identity convention.
Observe source content identity through existing evidence access. Reconcile binding
ownership under FD-88A using the prior accepted derivation/provenance and existing
canonical authority configuration, not an inferred prefix or new authority registry.
A unique existing whole-document binding with the same required kind/status,
empty applicability and no declared precedence satisfies the placement without
replacing its evidence identity or assuming ownership. Its live fingerprint and
support remain evaluated by the existing evidence/support owners. A competing whole-document
binding or a required replacement/removal of uncertain ownership is rejected.
Independently owned section/span bindings are preserved; only an exact
whole-document binding satisfies FD-66, without narrowing the existing
canonical resolver's treatment of ancillary authority.
Compare the actual pre-provisioning and reconciled canonical binding tuples;
retain the changed old/new identities and values for the shared effect engine
(§20.3), including old identities when a binding is removed.

`span-install --functional-pyramid-classification-file REPOSITORY_ID PATH`
(repeatable with the existing repository selection) requests governed
initialization as part of the normal installation path. The mapped members are
the explicit intended governed member set. The separate materialise-only mode
is not a governed initialization operation. No generated file is an additional
user input. The classification is repository-owned and never rewritten.
Ordinary installation without this option is non-activating. A separate raw
bootstrap installer option is not retained as an alternative governed setup path.
Explicit ordinary authority binding files may not compete with derived bindings
for a governed member; reject a simultaneous authority-binding input for that
member before mutation. Other members' ordinary authority configuration and
seed ingress retain their existing semantics.

**Preflight and publication.** Reuse the installer preflight and canonical source
structure evaluator. Decode all mapped classifications, resolve the complete
member set and governing identities, observe exact documents, derive and validate
all source and binding payloads in memory, and validate owned destinations before
mutating anything. Take the existing verified backup before changing an existing
installation. Dry-run and verify-only perform no mutation.

Span owns generated metadata under `.span/functional-pyramid/` and the generated
`.span/functional-pyramid.json` navigation bootstrap. Write canonical declaration
bytes to immutable content-addressed paths under the owned directory; stable
source identity remains repository/scope based. Never overwrite a declaration
referenced by an accepted member intent in place. Generate the canonical binding
payload and bootstrap internally; pass the exact reconciled binding tuple directly
to canonical provisioning. Record actual classification bytes/digests, repository
revision, derived source/binding/bootstrap digests and installed provenance in
the existing receipt/preflight ownership. Retain the canonical derived binding payload in the existing installer receipt
provenance as exact configuration evidence; it is not authority or additional
ingress. The runtime authority store remains the sole registered binding owner.
Use existing evidence/authority stores, not a new semantic store.

**Administrative ownership.** Before reading mutable preflight state, a mutating
installer invocation acquires exclusive administrative ownership of the
canonical installation data directory and retains it through preflight,
backup, pending-intent publication, provisioning, participation, verification
and final receipt replacement (or failure). Implement this once at the
existing installer entry/composition boundary as a shell-owned OS advisory
exclusive lock on a stable installation-local lock file distinct from the
atomically replaced receipt and databases. Canonicalize the data directory so
path aliases cannot bypass ownership. Hold the open lock handle for the whole
operation; process exit releases ownership, not the pending intent. Do not
unlink or replace the lock file while ownership can be held, including during
maintenance. A competing invocation fails explicitly before modifying state;
it does not wait indefinitely, steal ownership or retry as a fix. Reuse existing
store ownership and participation CAS for their respective boundaries; do not
hold a SQLite exclusive transaction across service calls or invent a second
semantic writer.

Ordinary installation and mutating maintenance that can change the same
receipt, repository/installation stores or governed metadata participate in the
same administrative ownership rule. With pending intent, only same-input
governed recovery or explicitly authorized existing backup/restore recovery
may proceed; other mutating administrative paths reject before mutation.
Read-only verification, inspection and dry-run do not acquire a mutating
lease or clear pending intent; they report incomplete setup rather than
certifying a partial state. An operator recovery uses the same exclusive
ownership boundary and existing verified backup contract. The lock does not
authorize overriding concurrent MCP participation changes: existing CAS,
candidate revalidation and observed-state checks still govern; a conflicting
participation or authority state is a named recovery conflict. No new
persistence schema, semantic store or lock framework is introduced.

**Interrupted initialization.** Reuse the existing installer receipt owner
(`install.json`) and its verified backup/recovery path. After read-only
preflight and backup, but before any generated-file or authority mutation,
atomically persist a pending governed-setup entry in that administrative
receipt. Preserve the last accepted configuration and host information; for a
fresh install the receipt explicitly describes incomplete setup, not readiness.
Retain the exact selected repository identities/roots, input and derived
payload digests, planned owned artifact paths/digests, canonical reconciled
bindings and their changed old/new values, and the original canonical
participation action/member intent, target identity/expected version and one
fresh canonical request ID allocated once for this operation. This is recovery
provenance, not a new authority or participation store. The existing receipt
owner must write by temporary sibling and atomic replacement; do not use the
end-of-install receipt as the first durable record of the intent. The existing
backup already includes this receipt. Do not introduce a second receipt file,
request-identity algorithm, public operation, or database schema for setup.

A subsequent explicit initialization first checks for a pending entry. For the
same input, validate its recorded identities/digests, permitted artifacts and
actual authority state against the recorded preflight or intended configuration;
reuse the original canonical request ID and payload. Query the existing
participation receipt before choosing any new action/version. If accepted,
verify the exact accepted instance and finish publication/verification without a
new participation write; if not accepted, complete the remaining provisioning
and submit the original intent through ordinary CAS and candidate validation.
Mismatch, competing mutation, missing evidence or different pending input is an
explicit recovery conflict, not permission to overwrite unowned data or create a
new revision. Preserve the previous receipt and backup; use the existing
recovery path when the original operation cannot be safely completed. Same-input
recovery does not require the operator to reconstruct a payload. The exclusive administrative
ownership defined above and existing store/CAS rules remain in force; no claim
of atomicity across repository provisioning and participation is made.

After acceptance, retain its receipt selector before finalization; on
interruption it remains discoverable via the original pending request ID.
Apply FD-43/§13 to the existing pending intent, including a committed write
whose detailed response was unavailable or never delivered. An unaccepted
pending request has no receipt to protect. Before retry, establish
nonacceptance using the existing exact state and original request evidence;
a missing receipt alone does not prove it. Do not clear pending identity via
uninstall, restore, reinstall or administrative receipt conversion while its
accepted handoff remains unresolved. Finalization atomically releases only
the administrative retention dependency; semantic obligations remain governed
by FD-43. Verify finalized installation from canonical applied membership,
root, authority and owned-artifact provenance, not from the continued presence
of a replay receipt. A historical selector may legitimately cease resolving.

**Historical administrative receipt conversion (FD-43).** In the existing
verified offline transition/receipt owner, under administrative and exclusive
store-use ownership, inspect all existing pending and finalized participation
copies. Validate exact original request/accepted instance/version, applied
provenance, canonical receipt where retained and outstanding effect coordinates.
If retained canonical facts cover the copied facts, retain only exact receipt
selector and required administrative provenance; retain unresolved pending
intent, never copy live qualification. For a finalized entry whose receipt is
absent, permit reference-only historical provenance only when independent
retained canonical acceptance/version/provenance and verified disposition
(or a verified retention/deletion record) establish no pending handoff or
unresolved/unverifiable obligations. Mere elapsed time, empty copied results,
current ACTIVE status or absent receipt are insufficient. Independent acceptance
can be recovered from a manifest-verified backup of the same installation (the
recorded backup or an existing managed backup), using only its exact canonical
receipt and replay expiry. Compare its acceptance with the surviving version
digest, commit time, membership and the rendered copy. Reuse the ordinary
FD-43 disposition evaluator on the verified staged stores and verify pending
ownership before conversion. Legacy receipt coordinates without exact accepted
causes do not prove the rendered detail. The offline backup verifier may admit
installation schema 1 as transition evidence; ordinary restore verification is
unchanged. No backup is altered or promoted. Where exact proof
is unavailable, hold affected conversion, retain the existing copy in isolated
recovery custody and obtain owner disposition before any destructive change;
never synthesize a receipt, replay a new write or erase sole surviving facts.
Keep the verified preimage, atomically publish the corrected administrative
receipt only after verification; test restart at every durable boundary.
No new journal, permanent retention of all receipts or compatibility decoder
in ordinary semantic runtime. Only
after publication and strict verification of the intended configuration against
observed state promote that configuration to the accepted installer provenance
and clear the pending entry by atomic receipt replacement. Preserve outstanding
accepted semantic-effect receipt references. The verification phase compares
against pending expected provenance during initialization; standalone
`--verify-only` is observational and reports incomplete governed setup if a
pending entry remains. A final receipt or an existing ACTIVE/VALID status alone
cannot establish successful governed setup.

Use temporary sibling files and atomic individual renames, reject symlinks,
escapes, unmanaged collisions or unverifiable ownership. Publish the conventional
navigation bootstrap only after the corresponding participation is accepted;
keep sources referenced by the previous accepted intent and historical obligations.
An identical owned artifact is reused. Do not claim the bootstrap is an atomic
commit point for the filesystem, multiple repository provisions and participation.
A failure before the participation write preserves its previous durable state;
a later provisioning failure may leave explicitly reported operational changes,
protected by the existing backup/recovery path. A failure after acceptance
retains the accepted receipt and reports incomplete verification. Recovery must
verify/replay the accepted intent, never blindly issue another revision. No
canonical document edits or user Git commits of generated files are required.

**Restore of an unaccepted governed setup (FD-88A).** Extend the existing
`shell/install/recovery.py` backup/verify/restore owner and the existing
`install.json` pending entry; do not add an abort command, separate recovery
registry, parallel receipt or semantic writer. The existing `--restore-backup`
and `--restore-confirm` path is the explicit authorization. Same-input resume
remains the default while the pending request can complete. A restore which
abandons a pending operation is eligible only against its exact verified
pre-setup backup, before its participation request has been accepted. Resolve
the original request through the canonical participation receipt owner before
any destructive action; an accepted request must finish/replay with its
receipt/effects intact, not be silently discarded by pre-setup restoration.

Before publishing any governed artifacts or provisioning stores, protect the
exact pre-setup state in the existing full installation backup. A fresh
governed setup must receive a verified recovery artifact even when no databases
exist. Record present/absent state for the selected repository stores,
installation store and installer receipt; preserve
other stores under the ordinary backup contract. Capture exact preimages
(bytes and digest, or explicit absence) of every planned generated path that
may change, including the mutable bootstrap, under the existing verified
backup manifest. Use the existing `BackupArtifact` and absence entries with
a reserved artifact-relative namespace
`governed-targets/<repository-id>/<repository-relative-generated-path>`;
these are backup content, not destinations beneath the data directory.
Bind the namespace to the exact canonical roots and permitted generated
paths in pending intent. Keep prior accepted artifact ownership and source
identities; no arbitrary target-tree snapshot or general target-file writer.
Capture the preimage before publication; for a legacy installer's pending
operation, include any already recorded managed-indexer pointer preimage in
its offline recovery proof, not a new provider mutation. Verify the backup, retain its
manifest digest and canonical identity in the existing pending entry. A
legacy pending entry lacking necessary evidence is a named recovery conflict,
not permission to infer ownership.

**Continuous recovery isolation.** The existing `_assert_quiescent` releases
SQLite ownership on return; SQLite file locks also cannot protect absent or
replaced paths. Extend the existing shell ownership owner
(`shell/sqlite_ownership.py`, reusing the stable advisory lock primitive of
`shell/install/receipt.py`) with a stable installation-local store-use lock,
distinct from `.install.lock`, receipts and databases. Runtime composition in
`shell/context.py` and `shell/installation_runtime.py` (MCP, hooks and
provisioning) takes shared store-use ownership before opening/creating stores
and retains it until all handles close; nested composition reuses the lease.
Governed restore takes exclusive store-use ownership after administrative
ownership, before receipt/state inspection, and holds both until final receipt
publication or failure. A live runtime, even idle, or a racing admission
conflicts explicitly. Ordinary installation retains its existing administrative
lock plus shared store-use ownership; ordinary runtimes never acquire the
administrative lock. Canonicalize the installation path, use stable
no-symlink lock files, never remove them while they can be held. This is shell
isolation, not another recovery registry or semantic writer. Retain existing
SQLite exclusive checks for nonparticipating SQLite holders; keep required
ownership through inspection, snapshot and in-place database restoration
using the held connection, not a second source connection. Do not unlink a
store while an uncontrolled handle can write. Unsupported legacy runtime
quiescence that cannot be proved is a conflict. The stable lease protects
absent paths and remains held across retirement/replacement. Observation may
report pending/unavailable without store mutation.

While holding the existing exclusive administrative lock and with the
installation runtimes quiesced, the existing restore owner verifies the
selected manifest and pending binding, root identities, complete generated
path set, current file digests and observed store state before mutation.
Reuse the same safe-path and digest checks as governed publication, rejecting
symlinks, escapes, unmanaged files and unexpected bytes. A planned immutable
source absent before setup and now exactly equal to the pending digest may
be retired; a previously existing source is retained, and a changed owned
bootstrap is restored from its verified preimage. Never remove a prior
accepted or still-referenced source.

**Affected scope and store proof.** Bind the complete selected initialization
set (including ordinary selected repositories), canonical roots, selected
store paths, prior and planned canonical seeds/bindings (including resolved
seeds and preserve/clear/replace) and planned generated paths in the existing
pending entry before mutation. Capture the verified baseline before any protected state changes; publish pending before the
first such change. Same-input resume reuses that baseline, not a later
reinstall backup. Although the full backup captures other stores, abandonment
selects only pending-owned effects: selected stores, affected generated paths,
receipt and, only when necessary, installation store. Legacy provider-pointer
preimages are recovery evidence only; no active provider restoration is
required for the new runtime. Resolve any pre-existing pending setup under
its original verified recovery contract before retiring its owned artifacts.
Never restore unrelated repository stores from that backup.

**Explicit legacy navigation retirement (F6/P2; S-INIT-02).** No existing
maintenance verb removes only this obsolete capability: `--purge` also
removes semantic stores and `--uninstall` removes host integration. Extend the
existing installer maintenance dispatcher with one scoped administrative
option `span-install --retire-legacy-index`, using the existing `--data-dir`,
`--venv-dir` and `--dry-run` configuration. This is offline retirement, not
an MCP operation, new installer or general deletion facility. Invocation
is installation-wide and explicitly authorizes deletion of the verified
Span-managed legacy index artifacts only; no arbitrary path argument.
Reject combinations with setup, registration, restore, transition, purge,
uninstall or other maintenance actions before effects. Dry-run reports exact
managed paths, evidence and conflicts without writes (including no lock-file
creation); it is advisory and never authorizes a later unchecked deletion.

For actual retirement, require stopped old/new runtime and hook processes;
acquire existing administrative then exclusive store-use ownership and
verify legacy quiescence (§17.2), never infer that unsupported older runtimes
honor those leases. Resolve pre-existing pending setup by verified resume or
eligible restore first; unresolved, invalid or unverifiable pending blocks
retirement. Under both leases identify the selected installation from its
canonical roots, existing installer receipt/pointer, bound repository
identities and managed tool installation metadata. Enumerate only
`<data-dir>/structural/<verified legacy repository-id>` (using the legacy
exact cache-path mapping; reject collisions), `<data-dir>/structural-indexer.json`
and the Graft-owned package/bin artifacts under the verified installer-managed
tools directory. Never traverse a target tree, an override binary path,
global npm installation or host index. Validate all roots and descendants
with no-follow safe-path checks; reject symlink escapes, unexpected entries,
unknown ownership, conflicting mappings, or concurrent mutation before
removal. Presence or a name alone is not ownership; an unreceipted cache
requires separately established ownership or remains an explicit conflict.
Retain existing verified recovery backups separately; do not create another
copy of source-bearing cache content or use repository purge as retirement.

Remove only verified managed cache/package artifacts (including their owned
bin link without following it), with directory fsync at durable boundaries;
retain the verified pointer and managed-package ownership metadata until
their owned artifact sets are removed and verified; remove package metadata
last within its package, then durably unlink the pointer last. A retry may
use remaining independent ownership evidence, never assume a partially
removed path is owned merely because it appeared in the initial inventory. Do not remove
shared tools, unrelated packages, stores, semantic receipts, generated pyramid
metadata, authority, or host registrations. A partial failure reports exact
remaining/removed paths and retry of the same maintenance option, which
rechecks ownership of the remaining subset; already absent verified paths
are a no-op. A missing pointer with surviving unproved artifacts is a conflict,
not authority to infer ownership; fully absent retired artifacts are an
idempotent no-op. No separate retirement ledger. Verify absence of the
retired artifacts and unchanged logical store/provenance/host state; then
verify the corrected installed runtime without Graft using ordinary
`--verify-only` and the installed lifecycle gate. Do not claim release
acceptance from retirement alone. Historical provider-pointer recovery is
limited to the original authorized preimage proof; never rebuild the index
or republish its pointer as a new runtime prerequisite.

**Pending-setup store proof (continued).** At the current schema,
`sqlite_store/lifecycle.py::register_repository` changes
only the selected `repositories` row (root, canonical seed and binding JSON).
Fresh initialization can create the canonical schema/meta but not semantic
rows. Under both leases compare the complete logical SQLite state against the
verified baseline plus only these permitted changes: compare schema, metadata
and every table's typed rows without depending on row order or physical
database layout. Include observations, contexts, understandings, revisions,
curation, support, challenges, verification, receipts and route dependencies.
Counts, max revision, mtime, integrity and missing participation receipt are
not sufficient proof. Existing stores may be at the baseline or exact
post-registration state; fresh stores may be absent, canonical empty schema,
or contain only their planned registration. Fresh-store retirement requires
the absent baseline, pending path reservation and controlled creation by
this operation; matching contents alone do not establish ownership. Ordinary
runtime must remain non-provisioning. Use the existing schema and canonical
registration owner, not a second writer or new ledger. Unexpected schema,
rows or unverifiable attribution are conflicts.

Resolve original participation receipt and exact retained instance/version/
members through the existing owner. Missing or reaped receipt alone is not
proof of nonacceptance; changed or unverifiable participation history conflicts.
Request-less unchanged setup cannot roll back the prior accepted instance.
Before acceptance the shared installation store may only be unchanged or
newly created with canonical empty state. Preserve independent installation
changes without restoring that store only if nonacceptance and the affected
participation state are independently proved; otherwise conflict. Never
replace shared state to discard unrelated versions, exclusions, receipts or
effects. If retained facts cannot establish that discarded effects belong
only to this setup, reject before destructive mutation. Complete logical-state
comparison does not prove historical writes which left no retained trace;
do not fabricate that evidence or introduce a semantic history ledger.
Restore explicit receipt/support-file absence; never delete arbitrary files,
directories, databases or independent authority.

Take the existing verified pre-restore snapshot, including the current pending
receipt and exact affected generated bytes, before destructive changes.
Persist restoration intent (selected manifest identity/digest and pre-restore
snapshot identity) within the existing pending entry; it takes precedence
over setup resumption until resolved. Bind the pre-restore snapshot digest and exact selected effect set in the
retained restore intent. On every resume accept only each selected artifact's
verified pre-restore or restored state (complete logical comparison for
databases); recheck acceptance and competing-write evidence under both leases.
Never replace the original pre-restore snapshot after partial restoration. Reconcile generated files and
restore the exact affected data artifacts, verify restored bytes/absence and
store/participation identity against the selected backup, then publish the
restored receipt last (atomic replacement, or durable removal for an
explicitly absent receipt). Use the existing atomic publication owner and
durable directory updates for removal. If interrupted before final receipt
publication, the same restore invocation resumes from the retained intent
and verifies already restored entries; it cannot choose a different backup
or restart setup. If reconciliation or verification cannot complete, retain
pending recovery, report actual state and conflicting repository/locator and
the named permitted next operation. Preserve the pre-restore snapshot as
evidence. Restoration never claims cross-store/filesystem transaction
atomicity, and verification never declares success before reconciliation.
Ordinary backup/restore outside a pending governed operation retains its
existing scope. No new public lifecycle action, storage schema or external
classification grammar is introduced.

**Composition.** The existing normal installer orchestration (§20) performs the
following in one invocation:

1. Preflight and validate the input, member/action intent, derived source set and
   binding coverage. Apply FD-88A action selection; do not infer membership.
2. Prepare the runtime and protected metadata; provision each repository through
   `provision_repository_runtime(InitializeRepositoryRequest)` using the derived
   bindings. Record pending intent and old/new authority evidence before any
   changes, as specified above. Do not introduce a second registration or
   authority writer.
3. Construct member intent from exact generated source references. Use existing
   `FunctionalPyramidService.candidate` and `.record` through the installation
   runtime composition used by MCP. The explicit governed setup request is the
   authorization; derive exact current pyramid/version and allocate the
   canonical request identity once before effects. Keep existing CAS,
   transactional revalidation, receipt replay, effect propagation and the single
   participation writer. Include the pre-provisioning old/new binding delta in
   the same accepted effect projection (§20.3). No second MCP tool.
4. After participation acceptance, publish derived navigation metadata and
   verify the exact accepted instance, version, member set, ACTIVE/VALID,
   operational readiness and actual input/binding/source provenance through the
   existing verifier, against the pending expected configuration. Complete the
   installer receipt only after verification; retain the participation receipt
   identity and its canonical effect/contexts handoff in the existing installer
   result/receipt composition. Do not signal governed setup success while
   verification fails or silently clear outstanding semantic obligations.

An unchanged canonical applied configuration is verified without a new
participation version. A material difference in the requested and actual
applied governance configuration, including a changed registered binding,
requires REVISE. Compare canonical derived declarations and reconciled bindings,
not raw classification formatting; preserve raw input digests for provenance.
Do not misreport a differing configuration as already applied. A provenance
difference alone must not manufacture a governance delta. Changes to governing content continue
through the existing live evidence/support and reconsideration owners. A V2
revision follows §21; the declaration format alone is not a semantic route change.
No user assembles candidate/member payloads or invokes ACTIVATE after installation.

The installed acceptance lane for FD §15 cases 67–72 begins with canonical
source documents, the classification files and an empty data directory, then
runs the installed `span-install` once. It must not pre-create declarations,
authority bindings, bootstrap, repository state or participation. Inspect the
result through the existing public API. Reuse the installed test infrastructure;
exercise exact bindings, root/area/shared-ancestor resolution, cross-repository
parents, exclusions, invalid input, owned revision, interruption, idempotence,
V2 revision, binding-only changes/removals with unchanged route identity,
dependent effects, equivalent existing authority reuse, provenance, public
findings and continuation. Interrupt before publication/provisioning, after
provisioning and after acceptance but before final receipt; prove the same
pending intent can complete without an extra participation version or lost
ownership/effect evidence. Exercise competing governed and ordinary installers,
mutating maintenance, and process exit/recovery: exactly one administrative
owner may mutate; a loser cannot replace pending intent, backup or receipt or
change bindings. Standalone verification remains observational.

**Operational verification guidance (FD-94).** The existing
`shell/readiness.py` repository projection and `shell/install_verify.py`
composition are the sole diagnostic owners. Remove the unconditional
`activation_readiness` assignment; retain this administrative field as a
projection, not a new stored state or MCP carrier. Compose once from the
existing observed participation, complete active graph report, declaration
validity, store readiness, provenance and actual pending intent. A pending
entry for the installation takes precedence over setup guidance; a recovery
intent reports the existing authorized restore action rather than initialization.
Without pending intent, unavailable store/graph access reports unavailable;
EXCLUDED reports no activation action; ACTIVE with invalid graph/declarations
or provenance mismatch reports the existing named repair; ACTIVE with valid
complete graph and matching required provenance reports no action; eligible
UNCONFIGURED reports governed installation only when intended. For ordinary
descriptive installation without governed intent, no mandatory activation
is manufactured. Incomplete active-member observation is unavailable, not
VALID. Resolve each relevant ACTIVE instance by retained pyramid ID and current
version, using the existing participation owner and registered roots. Expand
to its complete retained member set regardless of CLI targets; evaluate each
instance separately through the existing graph owner. Never merge independent
instances or use only selected roots. Missing root, member, version or
incomplete observation is unavailable. Check identity/version consistency
through observation; conflicting or changing observations are unavailable. Derive one consistent guidance value
from these observed facts for doctor, strict installed verifier and receipt
report; no new resolver, independent health classifier or persistent readiness
state. Use the existing administrative field with status values
`pending_recovery`, `unavailable`, `not_required`, `requires_repair` and
`requires_governed_install`; `action` is null for `not_required`, otherwise
the exact supported action/blocker from the observed result. For UNCONFIGURED,
the last status is conditional guidance for intended governed use, not a
failed ordinary installation. Keep existing acceptance gates and distinguish
structural validity from semantic currency. Tests cover actual pending state
(including accepted-but-incomplete and interrupted restore), healthy ACTIVE,
degraded/provenance mismatch, EXCLUDED, UNCONFIGURED and unavailable, plus
non-mutation and agreement between verification outputs.

**Final receipt composition.** The current `cli.py` embeds the pending
verification report into the completed receipt. Preserve strict installed
acceptance with the real pending receipt; its guidance remains pending and
cannot declare completion. After acceptance succeeds, `governed.finalize`
constructs the candidate final receipt with accepted provenance, no pending
entry and retained effects. Reuse the same observational facts and single
pure diagnostic projection in `readiness.py` for the candidate committed
receipt context; verify the candidate's provenance/identity and compose its
final report before atomic receipt publication. The candidate projection is
not an externally observable success until publication; on failure keep the
pending receipt. Never copy pending guidance to a completed receipt, override
a status string in the CLI, or write a success receipt merely to re-probe it.
For descriptive UNCONFIGURED use existing explicit governed input/intent;
where not supplied, present no mandatory activation, not inferred intent.
Tests compare the embedded finalized projection with a subsequent independent
doctor/strict observation for the same state; pending and interrupted
finalization must still report recovery.

### 18. Pure resolver, health and support evaluation

**Authority:** G1, G3, G4, G7; F1, F2, F11, F12; L12–L16; FD-9–FD-16,
FD-62–FD-73, FD-75, FD-79–FD-81, FD-83, FD-86–FD-88, FD-91.

Add one pure Functional Pyramid resolver in `src/span/core/` with service
orchestration in `src/span/service/`. It accepts:

1. one ACTIVE instance/member view;
2. either an exact `FunctionalPyramidDirectorySelector` or the existing
   semantic owner `SurfaceKey` plus its fixed `EvidenceScope`;
3. strict-decoded declarations/member availability.

`SurfaceKey` is not copied into FunctionalRouteSupport: a retained conclusion
already has one owning surface under FD-6, so support re-evaluation recovers that
canonical owner from the retained understanding and combines it with the
dependency's persisted semantic EvidenceScope.

It returns one internal resolution — the selected coverage witnesses, routes, per-path
provenance and route identity — from which the service composes the public
compact view (technical design §17.1). FD-62 and
FD-68 exclusively own the resolver decision procedure and ordering; this layer
does not duplicate that procedure.

Replace the nearest-group branch of `_direct_selection` with FD-63 over the
qualified coverage algebra in §17. Use exact semantic point/subtree portions
from FD-90. For each selected portion retain the effective coverage
intersection and applicable parent witnesses. `_resolve` uses this one
selection for routes, findings, public view, authority support and route
identity; the graph closure validates derivation and does not add authority.
`_relevant_findings` receives the same qualified extent and roots; exact
placement/required-parent findings stay explicit. No member-relative suffix
or unrelated repository comparison. For missing foundational coverage,
evaluate the FD-86 missing extent against the actual selection.

Group document entries by canonical identity only at the existing public
projection and binding-dependency owners, preserving matching branch facts
internally. Compute FD-86 summaries from the complete selection. Encode route
identity deterministically from normalized selected portions, canonical
document/layer and declaring-member witnesses, effective intersections and
applicable parent-document relationships on those portions, plus relevant root
bindings. Use §17's canonical region union for equal effective intersections
under the same document/layer, declaring member and governing relationships;
raw branch partitions and declaration order are not digest inputs. Exclude
unrelated coverage boundaries and instance version from that digest; keep
prose/content currency in authority support. Use the existing
`changed_route_identities` owner to compare affected retained route
dependencies under FD-79/89, including additions with no existing reverse
edge. Establish relevant instance/declaration-change membership before
accessing dependency owners; use the existing route dependency index (§19)
without enumerating unrelated registered repository stores. Preserve ordinary
source, authority and premise traversal and required retained obligations.
No second support/effect engine.

**Governing-edge admissibility.** Implement FD-67 with one pure closed relation
owned by `src/span/core/functional_pyramid.py`. The core structural validator
and ordinary document traversal both delegate governing-edge classification to that
same relation; candidate validation and ACTIVE health continue to consume the
structural finding set produced from it. The relation encodes FD-67 directly and
is never derived from an integer rank, enum declaration order, presentation
order, joint applicability, membership, document class or another inferred
property.

The same pure validator groups explicitly referenced parent placements by
canonical governing-document identity (not declaring-member identity) and
tests FD-67's effective union containment and layer relation. Reuse §17's qualified coverage operations for every
member. Missing/invalid/unavailable parents remain typed findings. Runtime
traversal follows only witnesses relevant to each selected extent; validation
checks entire declared child coverage. Do not infer required parents from
coverage alone.

The route-order helper (whether retained as `_layer_rank` or renamed) is a
presentation mechanism for FD-72 only. Its fixed P0/P1/P2S/P2W/P3/P4 order must
not decide whether a governing edge is valid. P0/`ROOT` remains the existing
separate terminal. Do not add another graph validator or route-specific
exception.

The same declaration graph owns reverse navigation. Reverse traversal derives
dependent documents/placements from the forward declaration edges; no second
impact registry is stored.

For FD-88 change/impact navigation, an exact canonical document reference seeds
reverse traversal through the existing authority and placement graph even when
its physical location has no applicable placement of that document. This is an
impact seed, not an applicability seed for FD-62/90 obtain. Use the same graph,
not source scanning or a second authority-to-document registry.

**Health.** One health evaluator consumes current ACTIVE member/declaration graph
state and returns `VALID` when the FD-83 structural finding set is empty,
otherwise `DEGRADED` with exactly those findings. The structural set includes a
missing foundational coverage under FD-86, an illegal governing edge including
coverage containment, duplicate placement ownership, a document cycle, an unknown or
unavailable required member/document, and FD-71 `INVALID_DECLARATION` when a
required working declaration fails the explicit FD-83 source check.
Candidate-only `MISSING_DECLARATION_SOURCE` and
`INVALID_DECLARATION_SOURCE` are never inserted into
`FunctionalPyramidStatus.findings`. Do not persist health. Do not include
authority currency, absent documentation layers or semantic support in health.

**Support.** Extend the existing support evaluator rather than creating a
Functional-Pyramid evaluator. Its dependency dispatch gains
`FunctionalRouteSupport`; evaluation re-runs the same resolver for the recorded
semantic scope/current participation state:

- repository deliberately no longer ACTIVE in the recorded governing instance →
  `REASSESSMENT_REQUIRED`;
- ACTIVE but route/member/declaration evaluation operationally unavailable →
  `UNVERIFIABLE`;
- resolved route identity changed → `REASSESSMENT_REQUIRED`;
- current functional route contains a structural unresolved branch →
  `UNVERIFIABLE`;
- identical complete resolved route → `CURRENT`.

Authority dependencies remain evaluated through the existing authority-support
branch. FD-15/FD-16 remain the sole combined-state owner.

**Repository-qualified support access.** The existing support evaluator is the
single evaluator, but its external capabilities are repository-qualified.
Evaluating an `AuthoritySupportDependency` or evidence reference uses the
repository id carried by that canonical dependency/reference to obtain the
registered repository runtime that owns the authority/evidence. A semantic
revision owned by repository A may therefore be governed by canonical authority
owned and re-read from repository B without copying B's authority/evidence into
A. Repository-local stores remain the owners of their own authority bindings and
observations.

Functional Pyramid route evaluation is likewise a required installation
capability of the Version-1 runtime. Absence of the production composition is
not a domain state: a missing route/orientation/effect capability must fail as a
program/invariant error and must never be converted to UNCONFIGURED, empty
governance, skipped route propagation or an operational UNVERIFIABLE result.
Operational unavailability after correct composition remains the explicit
UNVERIFIABLE/Unavailable behavior defined above. Unit tests may supply typed
deterministic fakes at these ports; production assembly may not omit them.

### 19. Installation-level persistence, receipts and concurrency

**Authority:** A1–A3; F3, F12; L4, L13–L15; FD-3–FD-4, FD-43–FD-48,
FD-61, FD-82, FD-85.

The existing `LifecycleStore` is repository-scoped: the shell opens
`<data_dir>/<repository_id>.db` and ordinary semantic/audit state remains owned
there. Version 1 must not pretend that one of those files is installation-wide
or select one member repository as the Functional Pyramid coordinator.

Add one installation-scoped SQLite owner,
`FunctionalPyramidInstallationStore`, at
`<data_dir>/installation/functional-pyramid.db`. It is the sole durable owner
of Functional Pyramid participation, instance versions, exclusions and
installation-scoped receipts. It stores no ordinary understanding, source
observation, verification or repository-owned governing prose.

The repository-local `functional_route_dependency_index` introduced with the
Version-1 Functional Pyramid remains part of repository schema
**16**:

| repository-store table | key / purpose |
| --- | --- |
| `functional_route_dependency_index` | conclusion revision key + `pyramid_id` + owning `repository_id` + route identity; derived lookup projection over canonical FunctionalRouteSupport |

Schema 16 preserves the schema-15 curation persistence defined by §23/§25.

The installation store target is schema 3 (§14), and owns the following
semantic participation tables plus operational delivery and request routing
indexes defined in §§13,17.1:

| installation-store table | key / purpose |
| --- | --- |
| `functional_pyramids` | `pyramid_id PRIMARY KEY`, current live version; row exists only for a live ACTIVE instance |
| `functional_pyramid_versions` | `(pyramid_id, version) PRIMARY KEY`; immutable canonical complete member intent + digest/commit time and typed validated declaration facts for new and migrated ACTIVE versions, committed with membership and effects. Historical pre-transition rows require no invented facts |
| `functional_pyramid_active_members` | `repository_id PRIMARY KEY`; current `pyramid_id`, version and canonical member intent projection; this key enforces one ACTIVE instance per repository |
| `functional_pyramid_exclusions` | `repository_id PRIMARY KEY`; explicit EXCLUDED state; absence from both active-members and exclusions means registered repository state UNCONFIGURED |
| `functional_pyramid_receipts` | `request_id PRIMARY KEY`; digest, action, commit/replay times, pyramid/version, resulting members, participation effects and immutable accepted dependency coordinates |

Repository registration/root/authority configuration remains owned by each
repository LifecycleStore and the installed repository routing configuration;
the installation store does not duplicate that configuration. Candidate/write
service composition revalidates member registration before committing an
installation record.

Canonical `FunctionalRouteSupport` remains inside each conclusion's existing
canonical support dependency set. The schema-16
`support_dependencies` projection retains dependency kind
`FUNCTIONAL_ROUTE`; its `dependency_ref` is the canonical route identity.
`functional_route_dependency_index` is only a rebuildable repository-local
lookup projection and never a second support model.

The immutable Functional Pyramid receipt stores the canonical write digest,
action, committed time, affected pyramid/version, resulting ACTIVE member set,
actual durable participation changes, and immutable semantic dependent-effect
coordinates. It does not store live support qualification, health or
investigation-context liveness. Public
`RetrievedFunctionalPyramidReceipt` projects this exact acceptance excluding
private digest and other replay bookkeeping; routine status/record/candidate
never serialize the accepted member declaration collection.

Functional Pyramid receipt decision uses the same core replay/conflict algorithm
as ordinary recording but the installation store owns its distinct request-id
namespace. Do not coerce the write into `RecordingIdentity`.

**Atomic cross-repository participation writes.** The installation store opens
its real file as SQLite `main` and ATTACHes the affected repository lifecycle
databases under generated internal schema aliases. The transaction is permitted
only when the installation database and every attached repository database use a
rollback-journal mode that preserves SQLite multi-database atomicity; WAL/OFF/
MEMORY journal modes or `synchronous=OFF` are explicit operational blockers,
never silently downgraded at runtime. Installation/provisioning establishes the
supported rollback-journal configuration.

Use one `BEGIN IMMEDIATE` transaction across `main` plus all affected
attached repository databases. This acquires the write reservation before
effect computation, so ordinary repository writers cannot change semantic state
between the accepted effect decision and commit. The service-owned shared effect
engine runs while those locks are held; shell SQL does not classify effects.

Opening a raw repository runtime validates the existing schema and repository
binding without writing. This allows declaration revalidation and effect
evaluation to open a member on demand while the installation transaction holds
the write reservation. Explicit provisioning owns schema creation.
Repository service-context construction and cache reuse have no disposal
side effects. The installation service owns operational disposal under §13.

The transaction boundary and semantic-decision boundary remain distinct. Shell
persistence acquires/holds the installation plus repository locks and exposes
repository-qualified transaction capabilities. Service composition evaluates
the old/new Functional Pyramid delta through the one shared effect engine while
those locks are held. The transaction writer persists only the resulting
participation/version state, immutable accepted dependency coordinates, canonical context rows and receipt. Shell code must not compute changed route identities, group
semantic effect refs by repository, instantiate a semantic support evaluator for
projection, merge `ChangedSurface` semantics or classify activation/deactivation
effects. Replay projects only the retained immutable refs through the same
service-owned support/effect capabilities.

ACTIVATE/REVISE/DEACTIVATE then commit atomically:

1. installation receipt replay/conflict decision;
2. target pyramid CAS and unique-ACTIVE-member checks;
3. current dependent-effect calculation against the locked repository stores;
4. immutable pyramid version/current membership and participation effects;
5. immutable dependent-effect refs in the installation receipt;
6. initial repository-bound re-establishment contexts in the affected attached
   repository stores; and
7. the installation receipt.

The context row writer is factored from the existing LifecycleStore persistence
mechanism and reused for both ordinary and attached-database context creation;
there is no second context format or writer rule. A context-issuance failure
rolls back the entire multi-database transaction.

EXCLUDE uses the same installation receipt/participation transaction but has no
active-route semantic effects and therefore need not attach repository stores
for effect/context writes after registration/state validation.

Replay keeps the immutable accepted effect refs. Service composition re-evaluates
only those retained refs against current repository support/membership and
issues fresh repository-bound contexts when they remain actionable; it never
adds later effects to the accepted receipt.

Concurrent REVISE/DEACTIVATE use pyramid-version CAS. Concurrent
ACTIVATE/REVISE serialize on the installation store and the unique ACTIVE-member
key; affected repository databases are locked in deterministic repository-id
order before effect computation. SQLite ATTACH capacity is an operational
environment limit: inability to attach the required member set returns
Unavailable and never changes product semantics or partially commits.

### 20. Operation composition and governance-change propagation

Authority is split by operation below; §20 does not create a second functional
owner.

**Installation composition.** The shell constructs one installation runtime
before it composes ordinary repository services. Its repository-runtime resolver
opens raw registered repository capabilities independently of
`ServiceContext`. The installation Functional Pyramid service uses those raw
capabilities for declaration, authority/evidence and state access. The repository
context factory then supplies that same installation capability set to the
ordinary support, lifecycle, answer and reconsider/effect services.

Production Functional Pyramid dependencies are mandatory, not optional
behavioral callbacks. A Version-1 process therefore has one coherent state
projection: the same repository cannot be ACTIVE through
`FunctionalPyramidSelector` while an ordinary ask treats it as UNCONFIGURED,
and an ACTIVE NORMATIVE record cannot silently omit route/authority support
because a callback was absent.

Every shell consumer that needs semantic services enters through the same
installation composition root. The MCP server may register repository locators
without opening repository stores, but the first repository-scoped operation
must obtain its `ServiceContext` from `InstallationRuntime`. Read-only host
hooks that evaluate support or changed dependents must likewise open a bounded
installation runtime for the hook invocation and compose the target repository
through it. Hooks must not call a repository-context helper that requires
Functional Pyramid capabilities they do not own, and must not recreate a local
support/effect graph.

Explicit installer/provisioning code is the only exception because it is not a
semantic runtime operation: it may create/verify the installation store and
open the raw repository runtime needed to initialize a repository, but it must
not fabricate a partially composed `ServiceContext`. Provisioning ownership
remains in the installer/context setup path; MCP startup registration does not
restore a public or implicit provisioning path.

**Administrative initialization mechanism (B3-D01/B3-D02 correction).**
`span-install` uses the canonical
`provision_repository_runtime(InitializeRepositoryRequest)` owner rather than
manufacturing repository/binding state through a parallel setup path.

The historical Beta-3 correction was schema-neutral. The current provisioning
path creates/opens repository schema 16 and installation schema 3, with
explicit older-store transition under §14. Historical defect evidence is retained in the Beta-3
programme record and technical-design history.

The exact mechanism is:

1. `span-install` remains the sole mutating administrative entry point. Ordinary
   runtime MCP calls do not initialize stores; host startup, `--dry-run` and
   `--verify-only` remain non-initializing.
2. Explicit ordinary authority input retains the repeatable
   `--authority-seeds-file REPOSITORY_ID PATH` and
   `--authority-bindings-file REPOSITORY_ID PATH` forms, strict canonical
   `EvidenceRef`/`AuthorityBinding` lists. Governed initialization instead
   derives its authority and declaration inputs under §17.2.
3. The repository-id argument is shell routing metadata only. Validate every
   repository-qualified mapping and canonical item; duplicate mappings,
   unselected repositories, identity disagreement and malformed content fail
   before mutation.
4. Preserve `InitializeRepositoryRequest` tri-state semantics for ordinary
   authority families: absent = `None`/preserve, explicit empty = `()`/clear,
   non-empty = replace. Governed member binding reconciliation is FD-88A.
5. All deterministic configuration decoding/validation completes before
   repository-state mutation. The existing data-directory backup is taken
   before initialization mutates an existing installation; governed backup
   and restore also cover the exact §17.2 pre-setup state.
   In `service/administration.py`, replace the shared first-page
   `_inventory_locators` path with exact, repository-qualified evidence
   validation through the existing `EvidenceSource` port. For seeds, resolve
   each distinct locator with `read_exact(repository_id, EvidenceRequest(locator),
   None)` and reuse its canonical observed `EvidenceRef`, retaining requested
   ordering and existing seed resolution semantics. For bindings, validate
   every distinct locator through the same exact-source validation path (reuse
   the resolved result), validate repository identity and duplicate evidence
   identities, and return the original canonical bindings unchanged. Do not
   replace supplied binding identities, anchors, fingerprints, kind, status,
   applicability or precedence with observed seed references. Distinguish
   `EvidenceSourceFailure` missing/unreadable outcomes and provider errors;
   preserve the repository and locator in the administrative diagnostic.
   The former inventory path paginates distinct locators by
   `max_evidence_units` (96 at the field baseline); `max_results` (250)
   does not control this path. Neither value limits administrative authority
   capacity. These are admission ingress bounds for the read-only inventory;
   they are not response-delivery budgets. Keep them out of administrative
   validation and state any omitted remainder explicitly.
   No bounded inventory, numeric ceiling or configurable override, caller
   batching, parallel evidence identity or alternate provider path is
   authorized. Cache/deduplicate
   within this operation by repository-qualified locator, not by bare evidence
   id. Validate all explicit non-empty ordinary replacements and the complete
   final reconciled governed binding set across all selected members before
   pending publication or repository-state mutation by invoking this same
   read-only validation owner during installer preflight; provisioning reuses
   it for final validation before the single registration write. An omitted
   ordinary family preserves its existing state without becoming a new
   replacement/validation request; an explicit empty family clears it. Do not
   duplicate validation rules in the shell. Preserve exact owner-provided
   authority; invalid input cannot be made valid by truncation, silent
   omission or semantic inference. Verify the field-scale installed
   journey with more than 1,100 distinct valid locators, exact complete
   canonical bindings and placed document coverage, identical-input replay,
   and a late invalid locator rejected before pending publication or
   generated/repository effects (FD acceptance 68; S-FIELD-01). This is a
   synthetic regression workload, not a new limit or an assertion about
   the adopter's distinct-locator count.
6. After runtime preparation, the installer invokes
   `provision_repository_runtime` exactly once for each selected repository
   with one canonical `InitializeRepositoryRequest`, retains the returned
   `InitializeRepositoryResult`, and closes the raw runtime. Governed
   initialization continues through §17.2 before final installer verification.
7. `provision_repository_runtime` remains the sole owner of
   installation-store creation/verification, repository-store creation/open,
   evidence-locator validation and
   `initialize_repository` dispatch. The installer does not reproduce those
   mechanics or fabricate a partial `ServiceContext`.
8. Ordinary repository provisioning remains repository-local administration;
   registration alone never changes participation. For explicitly requested
   governed initialization, normal installer orchestration continues through
   §17.2 using the existing installation-scoped candidate and participation
   service. The governed installation is not complete at registration, nor at
   derived metadata creation. No separate administrative participation writer
   or caller-driven materialisation/activation sequence is introduced.
9. The install receipt reports observed `InitializeRepositoryResult`
   projections for each successfully initialized repository (repository id,
   canonical root, current repository schema, store readiness and
   resulting seed/binding counts). Input presence is not success evidence.
10. A later operational failure names the repository that failed and preserves
    the pre-mutation backup. It does not silently continue or claim all-or-nothing
    cross-repository setup.

**Acceptance escape-hatch correction.** At least one non-editable installed
production-topology lane must begin with target repositories plus an empty data
directory and establish both repository lifecycle stores and declared authority
state through the installed `span-install`. That lane may not call
`LifecycleStore.register_repository` or inject `AuthorityBinding` directly
for setup. Lower-level store/service tests may still construct state directly
when that lower layer is the subject under test.

**Installed identity and invocation preflight (FD-88A; acceptance 73/75).**
Reuse the existing `scripts/build_identity.py` generation and package-data
owner for all supported builds, including the source-checkout installer.
Generate identity from the actual source used for packaging; include identity
in existing synchronization and post-install proof. A changed build at the
same version, stale/missing identity, a source change between generation and
publication, or unverified runtime must not pass exact-candidate proof.
Use the installed runtime's existing build-identity observation; keep requested
checkout identity distinct from observed installed revision/digest. Handle
clean, dirty and unavailable source identity honestly. Do not hand-edit or
commit generated identity, add a provenance registry, or make verification
mutate state. Keep source digest/probe mechanics private except existing
operator-facing provenance evidence required to verify the chosen build.

Validate invocation compatibility through the existing argument owner
(`shell/install/arguments.py`) before administrative ownership and receipt
inspection. Derive conflict names from actual supplied options, including
classification mappings and the incompatible one-shot operations; remove
the duplicate dispatch-level compatibility check. Reuse existing error/output
boundaries. Keep expected operational causes typed at their owner; project
stable user-facing cause, affected public input and supported action rather
than serializing exceptions, internal enums or implementation coordinates.
For administrative readiness, use the existing public graph-finding projection
where applicable (FD-88B) and retain detailed diagnostics at their owner.
Do not add public carrier shapes or expose pending/restore bookkeeping as
API fields; the existing on-disk receipt and backup manifest retain their
internal recovery role. Preserve public recovery references needed by
operators. Existing MCP serializers and public schema stay unchanged.

#### 20.1 `ask`

**Authority:** F6, F10, F11, F12; L1–L3, L8, L12–L14, L16;
FD-23–FD-29, FD-61, FD-74, FD-78, FD-83–FD-84, FD-90–FD-92.

Extend the existing `AskRequest` selector union and generated wire from its
canonical model declaration with:

- `FunctionalPyramidSelector`;
- `FunctionalPyramidDirectorySelector`;
- `FunctionalPyramidCandidateSelector`;
- `FunctionalPyramidReceiptSelector`.

Extend the Ask result union with `FunctionalPyramidStatus`,
`FunctionalPyramidCandidate` and
`RetrievedFunctionalPyramidReceipt`. Extend ordinary `Answer`/`Gap` with
the Layer-2 `functional_pyramid` projection. Do not add another tool or a
second answer composer.

`AnswerService` keeps semantic membership/Answer/Gap composition unchanged.
The Functional Pyramid projection first resolves exact repository participation.
UNCONFIGURED/EXCLUDED project participation directly and do not require
ACTIVE-only semantic-scope conversion. For ACTIVE members, AnswerService supplies
the exact semantic scope and the Functional Pyramid service invokes the resolver
from §18 on that scope. If a current semantic surface cannot be converted to the
required exact Functional Pyramid scope, the ACTIVE overlay projects
`FunctionalPyramidUnavailable`; it does not widen the surface, invent
repository-wide scope, or discard otherwise-current descriptive semantic
content. ACTIVE operational graph failure likewise projects
`FunctionalPyramidUnavailable`.

Candidate validation is a pure service call over the proposed member intent plus
current registered/declaration state. It uses the FD-84 reason taxonomy and the
same placement-graph and root-invariant validators as activation. It persists
nothing and does not enumerate the repository directory inventory.

Status selectors are exact identities. A registered repository absent from both
active membership and exclusion is UNCONFIGURED; an explicitly excluded
registered repository is EXCLUDED; an active registered repository is ACTIVE.
An unknown repository identity is an exact-lookup rejection, never
UNCONFIGURED. A pyramid-id selector resolves only a known live/current pyramid
identity; an unknown or non-live pyramid identity follows the existing exact
public lookup-failure taxonomy and is never coerced into repository
participation state.

Candidate evaluation accumulates every deterministic finding that can be
established from the submitted candidate. A lifecycle-invalid member may be
uninspectable itself, but its finding must not short-circuit declaration,
authority or placement-graph validation for the other validly inspectable
members. The ordered validation/graph finding sets are therefore the complete
deterministic result available for that candidate.

#### 20.2 understanding `record`

**Authority:** F2, F5, F7, F11; L7, L12, L16; FD-30–FD-37,
FD-75–FD-77, FD-90–FD-91.

Keep the existing create/update command owners and transaction path. After
semantic scope and assertion nature are fixed and before a NORMATIVE revision is
accepted in an ACTIVE repository, service composition resolves the governing
route and adds one `FunctionalRouteSupport` plus every applicable
`AuthoritySupportDependency` once per distinct applicable canonical binding to
the canonical dependency set. A missing foundational region remains explicit
under FD-86, not current normative support. DESCRIPTIVE recording remains
unchanged unless the caller explicitly cites authority.

If derived governance is non-current, acceptance still follows the existing
semantic write path; live qualification is non-current and F2 keeps the revision
out of CURRENT Answer content. The service does not manufacture a second
"completed" result: agent lifecycle guidance consumes the returned
`UnderstandingRecorded.revision_effects` qualification and dependent-effect
completion; only complete delivery and CURRENT required support permit
successful CONCLUDE/REESTABLISH completion.

#### 20.3 `reconsider` and shared effect engine

**Authority:** G3; F4, F11, F12; L10, L15–L16; FD-17–FD-22,
FD-79, FD-88–FD-89.

Keep the existing changed-path/surface request grammar; §17.1 resolves
path addresses to ordered canonical repository roots before the shared engine.
Refactor the current reconsider dependency traversal into one service-owned
effect engine with two internal root types:

- repository changed scope;
- Functional Pyramid old/new participation/route delta.

Both roots produce the same canonical affected conclusion/surface projection,
then premise closure, deterministic grouping and one context specification per
repository with actionable effects. The public `reconsider` operation projects
that as `Changed`; Functional Pyramid write composition projects the same
`ChangedSurface` family inside `FunctionalPyramidRecorded`.

The effect engine is genuinely installation-aware while remaining service-owned.
It receives repository-qualified store/support/context capabilities, not one
repository `LifecycleStore` treated as if it represented the installation. Its
constructor has no single-store/single-support operating mode: repository access
is always through the repository-runtime resolver, support qualification is
always through the repository-qualified support resolver, and the registered
repository resolver defines the search boundary. A one-repository unit test uses
a one-entry resolver/registry; it does not switch the service into another
architecture.

The engine uses the repository that owns each canonical dependency index to
discover direct dependents, resolves the semantic owner of each affected
conclusion, re-evaluates support through the repository-qualified support
capability, performs premise closure once without delivery max_depth/max_nodes cutting
the semantic set, tracks reasons per exact revision (record indirect cause
before visited-set dedup, so a direct seed reached as a dependent retains
both), groups canonical `ChangedSurface`
results by owning repository, and produces exactly one context specification for
each repository with actionable effects. Complete the walk before context
issuance/manifest commit; an interrupted walk returns typed Unavailable and
original changed-scope retry, not a partial Changed. For participation,
raise before commit and roll back the existing transaction. §13 owns delivery
of completed effects. Ordinary reconsider and Functional
Pyramid writes invoke this same engine. A shell-side loop over per-repository
semantic effect engines or a second Functional-Pyramid-specific effect
coordinator is forbidden.

For an ordinary changed-scope root, Functional Pyramid route-impact traversal is
unconditional. The engine always asks the installation route-impact capability
for changed route identities, including when the repository is currently
UNCONFIGURED or EXCLUDED; those states yield the canonical empty impact set.
Absence of the capability is not equivalent to an empty set and must fail as a
composition invariant. `ReconsiderService` therefore never has authority to
construct a reduced repository-local `DependencyEffectService`.

For a repository newly becoming ACTIVE, the Functional Pyramid root additionally
selects every current NORMATIVE revision in that repository that lacks
`FunctionalRouteSupport`; those revisions are direct
`REASSESSMENT_REQUIRED` effects. This is the mechanism for FD-79 and avoids
fabricating historical support.

Existing authority-source edits continue to use changed-scope reconsider.
Governed initialization additionally provides the exact old/new registered
binding delta from §17.2 to the existing Functional Pyramid write composition,
as an internal service input only. Capture that delta before provisioning;
do not rediscover old bindings from the post-replacement authority store.
Use the existing repository-qualified AUTHORITY support-dependency index for
the union of changed old/new evidence identities, including removed bindings.
Combine its direct dependents with the existing changed-route and participation
roots before the single premise closure and grouping in
`DependencyEffectService`. Re-evaluate affected authority support through the
existing `SupportService` and FD-12 rules, not forced route reassessment. Record
the union of affected immutable conclusion revision refs in the existing
participation receipt; replay projects those retained refs, not a new scan.
Apply the same support rules to descriptive conclusions that explicitly depend
on changed authority as to normative ones. Do not alter route identity, graph
health, ordinary changed-scope behavior, the public record payload or the
canonical record-content digest to carry an administrative delta. The pending
installer provenance binds the original operation and exact binding evidence;
a replay uses that intent and the existing receipt. No second support evaluator,
effect registry, per-repository shell loop or forced blanket invalidation.

#### 20.4 Functional Pyramid `record`

**Authority:** G3, G8; F4, F6, F7, F12; L4, L8, L14–L15;
FD-82, FD-84–FD-85, FD-89, FD-93.

Add the Layer-2 `functional_pyramid` branch to the existing record decoder and
service dispatcher; do not create a fourth MCP operation. It does not use
`RecordingIdentity` or an evidence investigation context. It uses the
installation-level request namespace from §19, strict action-aware candidate
revalidation, the shared effect engine above, and one atomic store transaction.

On first acceptance, the result contains the accepted action/identity/version,
not member configuration, and only actual durable `FunctionalPyramidParticipationEffect` transitions, the
canonical dependent `ChangedSurface` projection and one live repository-bound
context per repository with actionable effects. The receipt stores immutable AcceptedDependencyEffect coordinates (owner
surface/ref/original per-ref causes), not live support. Change the existing
functional_pyramid_receipts dependent_effect_refs_json payload to the
canonical accepted-effect union introduced in schema 2. Ordinary receipts use the
same coordinates and replay projector. In service/effects.py replay resolves
only the retained set, uses original reasons and projects dispositions under
P2 §4.3; no blanket DIRECT, no swallowed store error or silent absent ref.
Re-issue contexts only for still-actionable owners; replay never expands the
accepted set. Legacy cause absence is explicit §14 unavailable detail. Receipt selectors from accepted participation
writes remain the durable public handoff across subsequent DEGRADED repair or
revision loops so earlier accepted effect refs cannot disappear from lifecycle
completion merely because a later pyramid write occurs.

### 21. Offline transition and compatibility boundary

**Authority:** F2–F4, F12; L4, L12–L15; FD-35–FD-48, FD-73, FD-79,
FD-81, FD-85.

Part C's historical installation schema 1 and Part D's repository schema 15
are superseded by the explicit offline transition in §14. That section
owns active target and supported sources.

No transition fabricates Functional Pyramid participation, authority support, or
curation approval. Repository registration and Functional Pyramid participation
remain separate. Repository-portable backups carry repository lifecycle state,
not installation-level participation state.

The declaration cutover is explicit and version-local. The owner supplies
the approved Version-2 classification; §17.2 derives Version-4 sources and
validates the complete replacement under the existing governed initialization
journey. No prior declaration graph is decoded or translated into current
authority. An unsupported ACTIVE declaration keeps its durable membership,
with current DEGRADED health and affected routes UNRESOLVED until an accepted
revision. Unsupported candidate sources are rejected.

For replacement of an older route-identity format, FD-85 determines old-side
effects from retained canonical route dependencies bound to the target instance,
not a reconstructed obsolete graph. Commit the new member intent and exact
dependent effect coordinates atomically. Preserve immutable historical
receipts, evidence, semantic revisions and curation. Re-establish old route
support; do not relabel it CURRENT or fabricate missing scope/relationships.

The revised declaration and grouped public projection use the existing
stores and §14's explicit format transition. Old pure-read
positions are retired there; accepted receipts and effect bindings remain
recoverable. Operational conversion and actual custody remain separate owner
gates.

The former Beta-1 package/release identity and schema-13→14 transition are
historical and are retained in the
[technical-design history](history/technical-design-pre-version1.md#historical-part-c-beta-1-transition-and-release-identity).

### 22. Host delivery, lifecycle hooks, skills and verification ownership

**Authority:** A4, A8, A9; F6–F8, F10, F12; L8, L12–L16; FD-38–FD-58,
FD-92–FD-94 and functional acceptance §15.

Generate selector/result branches from the canonical model/schema owner. The
shell MCP adapter remains transport-only and may not classify Functional
Pyramid semantics from strings, paths, or runtime class names. Exactly three
advertised tools remain `ask`, `record`, and `reconsider`.

Managed skills/notices are generated or maintained from the same lifecycle
contract. They may guide the agent through Functional Pyramid participation,
capture/curation, and post-change disposition, but they do not create another
operation, semantic writer, support evaluator, governance model, or hook-owned
lifecycle state.

#### 22.1 Hook execution architecture

A managed hook is an attention interrupt for host-observable activity that can
leave a required Span lifecycle action omitted. Its execution path is:

```text
native host event
  -> normalize registered repository + event scope
  -> obtain canonical readiness / Functional Pyramid status / effect projection
  -> determine semantic-understanding obligation
  -> determine Functional Pyramid obligation
  -> select the smallest existing public lifecycle action(s)
  -> render and deliver one bounded advisory notice
```

The two obligation decisions are conceptual projections over existing canonical
results only. Do not introduce a hook-state DTO, enum, persistence model or
parallel state machine for `NONE | SEMANTIC | FUNCTIONAL_PYRAMID | BOTH`.
Where the existing public lifecycle already composes both concerns into one
operation, the notice names that operation rather than inventing two calls.

Hooks attach only to external host moments covered by FD-58: session
start/resume/compact; a pre-investigation source-access event when the host
exposes one reliably; external edit/write; and idle/stop/completion for
outstanding obligations already observed in that session. Do not infer a
pre-investigation event from arbitrary shell text or command semantics. A
transition communicated by an accepted/rejected/unavailable
`ask`/`record`/`reconsider` result is result-owned and is not re-evaluated
by a hook.

#### 22.2 Canonical read-only projections

Session participation/health notices obtain
`FunctionalPyramidStatus` through the installation composition root. Change
notices construct the existing repository-scoped `ReconsiderRequest` from the
complete normalized changed scope and invoke a read-only projection of the same
installation-aware `DependencyEffectService` used by ordinary
`reconsider(changed_scope)`.

The preview may suppress re-establishment-context issuance and public receipt
creation, but it may not change dependency traversal, support qualification,
containment, premise closure, route/authority analysis or cross-repository
projection. It performs no semantic, curation, verification, participation,
authority or support-current write. There is one canonical affected-set owner.

The entry notice composes health from the complete registered member set of the
installation: project scoping selects the member the notice is about and its
root, never the members the health projection evaluates. Passing a
project-scoped repository set to the status projection manufactures
`GOVERNANCE_UNAVAILABLE` findings for other registered members and reports a
false `DEGRADED` (FD-103).

Operational bounds apply after canonical lifecycle evaluation. A diagnostic may
show only a bounded subset of affected identities, but the hook must not slice
changed paths, drop already observed edits or otherwise reduce semantic input
before effect computation. Changed paths observed for one session are
deduplicated and accumulated until the corresponding lifecycle obligation is
handed off or the session is explicitly discarded. If a host event itself is
known to be incomplete, that fact is surfaced as incomplete input and the subset
is never represented as the complete changed scope.

#### 22.3 Host wiring and delivery

Every managed hook invocation must resolve the same installed Span runtime as
the associated MCP registration. Installer-managed Codex and Claude commands and
the OpenCode wrapper/plugin therefore carry the exact configured data-directory
identity; a non-default installation may not fall through to the default data
directory.

Realize FD-88A's ownership and scope decisions at the existing installer
orchestration boundary. In `shell/install/cli.py`, resolve scope with
`hosts.resolve_opencode_scope` and select the actual MCP path before
`governed.prepare` publishes pending intent. Bind the selected scope/path and
authorized artifact effects to the existing pending/receipt provenance;
remove the no-hooks global substitution in `_mcp_selection_scope`. Retain
scope in the existing host-registration receipt branch even when wiring is
skipped. Use the existing administrative lease and observed-state recheck;
do not introduce another ownership registry. Use registered-root/authority
lookup and the approved classification to check the exact guidance target
before `skills.ensure_agents_rule` or `remove_agents_block`; protect existing
and proposed canonical documents and classification, including ordinary
authority. Compute the candidate managed-block change without writing, compare
bytes and the published snippet. Establish receipt ownership for an absent
authorized noncanonical artifact when creating it; existing correct owner
guidance is read-only and confers no mutation/removal permission. Report owner
preparation when FD-88A prohibits a required write.
All install/repair/remove paths consume this same decision. Do not normalize
authority content or refresh fingerprints to hide a write.

Use `hosts.py` native inspection and retained installation command/data/path
binding before registration, relocation, hook changes and removal. The
selected installation is identified by its canonical data directory and
configured runtime location, not merely the tool name. For skill/guidance
artifacts whose contents do not carry that command, retain the exact owned
target and observed artifact identity in the existing receipt provenance
and existing origin marker where applicable. Product markers alone are
insufficient; independently owned or unprovable artifacts remain intact.
Preflight required effects before writes, recheck exact identities immediately
before applying them, and leave an unchanged host configuration byte-identical.
Pass the selected installation's proven effects to `uninstall.py` and existing
removers instead of scanning/removing by product name. Keep the receipt
and needed pending/accepted identities on a blocked or interrupted removal;
remove only administrative metadata no longer required by recovery or
outstanding obligations. Reuse FD-88A/§17.2 recovery ownership, not a new
semantic transition.

Compose final installation verification in the existing CLI/readiness/
`install_verify.py`/doctor and receipt owners: exact observed runtime and
governance verification plus the results of the requested integration
effects and observed owned assets, with native reachability separate.
Do not print unconditional completion on a failed required effect; retain
accepted participation and report the outstanding operational action. A
verify-only invocation checks observed facts and does not repair them.
Use one shared declaration-validation report; project distinct public
diagnostics and necessary summary at the existing operator-facing composition
boundary instead of emitting the same source inventory under each member,
instance and receipt. Keep only recovery-required provenance in the private
receipt. No second evaluator, installer or health operation.

Host adapters translate only documented native event fields. Unsupported or
ambiguous event shapes are skipped or diagnosed rather than guessed into a
repository/path set. OpenCode may retain transient per-session changed paths and
notice text solely for next-context/idle delivery; that host-local memory is not
Span semantic state and is discarded with the host session.

Hook failure must not make unsafe understanding servable: FD-52 remains the
correctness boundary. It may reduce lifecycle adherence and therefore cannot be
promoted into a successful delivery claim. A configured host integration,
source-level invocation test, or installer wiring test is not proof of
authenticated model delivery; FD-53/Acceptance own that evidence boundary.

For FD-49 reachability, replace the OpenCode plugin's permanently latched
single-tool observation with a current observation of the intended registered
installation's exact L8 tool set through documented host capabilities.
Registration changes, missing members of that set and loss of availability
must not preserve a successful readiness claim. Use a documented native
reconnect/refresh action only where supported; otherwise report the supported
host restart or fresh-session action. No Span-owned transport manager,
persistent readiness state, speculative event parsing, polling extension as a
fix, or alternate tool-discovery API. Keep transport failures and raw host
diagnostics at the adapter owner; deliver one actionable user-facing notice
at the relevant lifecycle moment. Acceptance 74 includes native host evidence
under FD-53, not just simulated catalogue tests.

#### 22.4 Result-owned lifecycle transitions

No hook replays or rediscovers transitions already made explicit by a Span
result. In particular:

- semantic `record` qualification and pending curation are result/queue owned;
- challenge disposition remains `reconsider(challenge)` + `record` owned;
- Functional Pyramid candidate validation is `ask` owned; and
- accepted activate/revise/deactivate already returns its canonical
  `dependent_effects` and `reestablishment_contexts`, so the hook neither
  recomputes that projection nor asks for a second changed-scope
  `reconsider`.

Mechanism verification is owned by the executable
[functional-acceptance matrix](functional-acceptance.md), the
[invariant audit matrix](invariants.md), installed/package lanes, and
[Acceptance and evidence](acceptance.md). This Layer-4 section does not maintain
a candidate-specific test checklist or dated delivery verdict.

## Part D — Beta 3 capture/curation mechanisms

Part D realizes the Beta-3 capture/curation contract in F13, L17 and
FD-95–FD-102. It does not change Functional Pyramid authority, the three-tool
surface, or semantic authorship. Part C remains the mechanism authority for the
Functional Pyramid except where Part D composes curation into ordinary semantic
reuse.

### Part-D derivation map

| Functional authority | Primary technical mechanism | Verification owner |
| --- | --- | --- |
| FD-95, FD-101 | §24 ask/status composition | answer/status service + MCP integration |
| FD-96, FD-98 | §24.2 understanding-writer transition rules | lifecycle service/store tests |
| FD-97 | §23 immutable curation persistence + §24.2 record composition | lifecycle store/service CAS/replay tests |
| FD-99 | §24.1 deterministic pending-curation query | store/query + MCP selector tests |
| FD-100 | §24.3 composition boundary reusing Part-C governance support | support/Functional Pyramid isolation tests |
| FD-102 | existing challenge/update owners + §24.2 curation exclusivity | lifecycle/challenge integration tests |
| functional acceptance 45–64 | §24–§27 | unit/integration/transition/installed-MCP lanes |

### 23. Canonical curation carriers and persistence

**Authority:** G2; A10; F2, F3, F5, F7, F13; L4, L7, L17;
FD-95–FD-102.

Use the existing canonical model modules rather than creating a curation DTO
family:

- `src/span/core/model/commands.py` owns
  `CurateConclusion{conclusion_id: ConclusionId, reasoning: str}` and adds
  `curate: tuple[CurateConclusion, ...]` to `UpdateUnderstandingCommand`;
- `src/span/core/model/understanding.py` owns
  `CurationState = CAPTURED | CURATED`,
  `CurationOrigin = EXPLICIT | INHERITED_CONFIRMATION`,
  `CurationDisposition`,
  `PendingCurationSelector`,
  `PendingCurationItem`, and `PendingCuration`;
- `src/span/core/model/surfaces.py` owns
  `PendingConclusionRef{ref, understanding_version}` beside
  `StaleConclusionRef` and extends `SurfaceStatus` with
  `pending`/`pending_refs`;
- `src/span/core/model/answers.py` adds `PENDING_CURATION` to `GapReason`
  and `PendingCuration` to `AskResult`;
- `RetrievedUnderstanding` gains
  `curations: tuple[CurationDisposition, ...]` for exact historical/current
  audit projection.

The exact public carriers are those fixed by lifecycle §4.1. In particular,
`PendingCurationSelector.after` is an optional exact
`ConclusionRevisionRef` keyset cursor and `PendingCuration.next_after` is
the exact last returned ref when truncation requires another page. No independent delivery implementation: §13 owns ResultPage, while pending
curation retains its exact domain keyset.

`CurationDisposition` has exactly:

```text
ref: ConclusionRevisionRef
accepted_in_version: UnderstandingVersionNumber
reasoning: str
provenance: str
recorded_at: datetime
origin: EXPLICIT | INHERITED_CONFIRMATION
inherited_from: ConclusionRevisionRef | None
```

`origin=EXPLICIT` requires `inherited_from=None`.
`origin=INHERITED_CONFIRMATION` requires `inherited_from` to name the
immediate confirmed predecessor in the same understanding/conclusion lineage.
The inherited record preserves the predecessor's reviewer reasoning/provenance
as historical facts but records the confirmation transaction time/version and
the inherited origin explicitly; it never pretends another reviewer acted.

Do not add a mutable `curated` boolean to `SupportedConclusion` and do not
copy semantic content into a second approval record. Current `CurationState`
is derived from exact-revision disposition existence.

Schema 15 adds exactly one repository table:

```sql
CREATE TABLE conclusion_curations(
    understanding_id TEXT NOT NULL,
    conclusion_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    accepted_in_version INTEGER NOT NULL,
    origin TEXT NOT NULL
        CHECK(origin IN ('EXPLICIT', 'INHERITED_CONFIRMATION')),
    inherited_from_revision INTEGER,
    canonical_json TEXT NOT NULL,
    PRIMARY KEY(understanding_id, conclusion_id, revision),
    FOREIGN KEY(understanding_id, conclusion_id, revision)
        REFERENCES conclusions(understanding_id, conclusion_id, revision),
    FOREIGN KEY(understanding_id, accepted_in_version)
        REFERENCES understanding_versions(understanding_id, version),
    FOREIGN KEY(understanding_id, conclusion_id, inherited_from_revision)
        REFERENCES conclusions(understanding_id, conclusion_id, revision),
    CHECK(
        (origin='EXPLICIT' AND inherited_from_revision IS NULL)
        OR
        (origin='INHERITED_CONFIRMATION'
         AND inherited_from_revision IS NOT NULL)
    )
)
```

`canonical_json` is the canonical serialization of
`CurationDisposition`; the indexed structural columns must agree with that
carrier on write/read. No second curation table or approval column is allowed.
The primary key is sufficient for exact-revision lookup and the pending query's
left join; add no speculative index without measured query evidence.

Historical projection is version-aware: a snapshot at understanding version V
considers a revision curated only when its disposition has
`accepted_in_version <= V`. This preserves capture → later curation without
rewriting prior snapshots.

### 24. Ask, record and re-alignment composition

**Authority:** F2, F5–F7, F13; L2–L8, L11, L17; FD-23–FD-37,
FD-95–FD-102.

#### 24.1 `ask`

Extend the existing canonical selector/result union with
`PendingCurationSelector` and `PendingCuration`. The repository-local queue
uses FD-99 at the existing pending-curation selection owner.
Resolve support and applicable direct challenges through the shared
qualification mechanism; do not maintain a second review queue.

The query order is exactly ascending
`(understanding_id, conclusion_id, revision)`. When
`selector.after` is present, resume strictly after that exact tuple. Apply the
existing response budget to whole `PendingCurationItem` values. If truncated,
return `next_after` equal to the last emitted item's exact ref; if not
truncated, `next_after=None`. The item's statement is not copied: the reviewer
uses its exact snapshot coordinates to retrieve content.

The one AnswerService uses `core/selection.status_distribution` and
`service/surface_status.py` for F2 eligibility and FD-101 population composition;
both ordinary surface and exact question/current selectors consume the same
qualified refs. Extend the existing canonical primitive identity package with
the indivisible `ChallengeTargetRef` specified in P2 §4.1; replace the parallel
ID/version tuples in ConclusionSupport and Pending/StaleConclusionRef in
place. One typed reference per actual challenge, with stable deterministic
ordering; no detached version set, second projection carrier or compatibility
grammar. `service/support.py` obtains applicable exact disputes from
`core/support_rules.unsettled_challenges` using retained target and explicit
replacement facts under FD-37. Recursive premise evaluation propagates exact
limitations under FD-28 without changing evidence state. The shared Gap
composer follows FD-25; the shared delivery owner preserves whole reference
units, selected counts, safe omission and replay. Reconcile generated schemas
through their canonical source, never edit generated files.

Do not create a curation-specific answer composer or support evaluator.

#### 24.2 understanding `record`

Extend the existing `UpdateUnderstandingCommand`/understanding-writer owner
with `curate`. The action resolves every supplied lineage against
`expected_version`, derives each exact current revision, then runs the existing
support evaluator and canonical challenge applicability check before mutation.
Apply FD-97 and FD-37 through the existing typed rejection/operational failure
owners. At `core/recording.py::_resolved_challenge_effect`, derive the complete
target mapping from original challenge refs, current membership, proposed
replacement actions and retained accepted revision effects; pass typed
facts from the existing lifecycle/store composition, not SQL or shell
decisions inside the core. Reject invalid target sets atomically. The existing
receipt/revision-effect owner retains exact replacement witnesses under FD-43
until the challenge obligation is disposed; do not infer a missing edge or
invent a parallel lineage store. For legacy retained gaps report Unavailable
with existing history/recovery coordinates, not successful settlement. Apply
the same successor facts to qualification. Preserve one accepted transition,
receipt, CAS and replay path; no new semantic writer.

On acceptance the one existing understanding CAS transaction:
1. creates version `expected_version + 1` with unchanged conclusion membership;
2. inserts one EXPLICIT `conclusion_curations` row per target, with
   `accepted_in_version` equal to that new version;
3. writes the ordinary recording receipt; and
4. composes `UnderstandingRecorded` from exact accepted effects and live
   qualification, not a surface status inventory.

The curation action:
- changes no semantic conclusion content or support;
- creates no conclusion revision;
- cannot contain add/confirm/correct/replace/withdraw actions;
- uses the existing repository-scoped request identity, content digest, replay
  and conflict semantics;
- reports the curated exact refs through the existing
  `UnderstandingRecorded.revision_effects` with CURATE action and accepted
  CURATED maturity.

Semantic create/add/correct/replace commit without a curation disposition for
their new revisions. Withdrawal remains non-reusable.

Confirm keeps its existing semantic identity rule. If the predecessor revision
is CURATED, the same confirmation transaction creates the new revision and one
INHERITED_CONFIRMATION curation row that points to the exact predecessor; both
belong to the new understanding version. If the predecessor is CAPTURED, no
curation row is created. This is a mechanical carry-forward of an existing
publication decision, not a new reviewer judgment.

#### 24.3 reconsider and Functional Pyramid composition

The existing effect engine continues to traverse retained revisions regardless
of curation state. Changed-scope reconsideration qualifies support without
mutating curation; challenge opening and settlement use the existing
challenge/understanding owners and FD-37, not the evidence-drift transition.

Part-C Functional Pyramid route/authority derivation and evaluation are reused
unchanged. Curation storage has no participation, graph, route, authority or
health writer. A query may therefore observe any combination allowed by Layer 3,
including CURATED + non-current governance and CAPTURED + current governance;
ordinary Answer eligibility is F2 through §24.1.

### 25. Historical Beta-3 repository schema 15 transition

**Authority:** A1–A3; F2–F4, F13; L4, L17; FD-42–FD-48,
FD-95–FD-102.

Beta 3 is a persisted-contract change and therefore advances the repository
lifecycle store:

- Beta-1 repository schema: 14;
- Beta-3 repository schema: **15**;
- installation Functional Pyramid schema remains **1**.

The canonical transition owner remains `src/span/shell/store_transition.py`.
The Beta-3 transition set its target to schema 15 and added schema 14 to the
supported source set with mapping module `src/span/shell/store_transition_schema14.py`. Do not create
another transition command or runtime migration path.

The schema-14 mapping copies every existing repository table and relationship
into a fresh schema-15 staging store under the same preservation/reconciliation
rules used by the current transition architecture. In particular it preserves
repositories (including authority seeds/bindings), surfaces/boundary versions,
source/discovery observations, contexts and memberships, understandings and
versions, conclusions, support dependencies, challenges, verification state,
ordinary receipts, and `functional_route_dependency_index`. The new
`conclusion_curations` table remains empty.

Consequently every migrated Beta-1 semantic revision begins CAPTURED under the
Beta-3 reuse contract. A migrated revision enters the pending queue only when it
is current membership and its existing support evaluates CURRENT; non-current
captures remain stale until re-established. No migration step may invent an
independent review that never occurred.

Runtime open remains exact-version only; no in-place implicit migration exists.
Archive/stage/verify/activate/rollback ownership remains the existing transition
path. Transition verification proves:
- source semantic/audit counts and canonical identities are preserved;
- source schema-14 `functional_route_dependency_index` rows are preserved;
- `conclusion_curations` exists and has zero rows;
- ordinary exact/historical retrieval still resolves;
- installation schema-1 Functional Pyramid state is unchanged;
- rollback restores the exact archived schema-14 store.

The transition smoke lane then curates one migrated CURRENT capture in the
staged schema-15 store and proves it becomes reusable without rewriting the
migrated conclusion revision.

Beta-3 release identity is:

- Python/PyPI/changelog: `1.0.0b3`;
- Git tag: `v1.0.0b3`;
- GitHub Release: `Span 1.0.0 Beta 3`;
- MCP Registry server: `1.0.0-beta.3`;
- MCP Registry PyPI package: `1.0.0b3`.

### 26. Host guidance and generated public schema

**Authority:** A4, A8–A10; F6–F8, F10, F13; L7–L8, L17;
FD-49–FD-58, FD-95–FD-102.

Generate the pending-curation selector/result and curation action from the
canonical model/schema owner. The MCP adapter remains transport-only. Exactly
three tools are advertised: `ask`, `record`, `reconsider`.

Update working-agent guidance only after the wire is implemented:
- investigate and record supported meaning while evidence is fresh;
- semantic create/change is capture, not self-publication;
- task completion may leave a pending curation item.

Add reviewer/curator guidance using the same three operations:
`ask(PendingCurationSelector)` → exact retrieval/investigation →
challenge/correct/replace/withdraw when needed → `record(actions.curate)` for
the stable revision.

Span schedules no background model and imposes no model provider. A team may run
the reviewer at task completion, PR review, before first cross-session reuse or
asynchronously.

### 27. Beta-3 verification

Extend functional acceptance and installed-MCP coverage through cases 47–66.
Verification must prove at least:

- capture is retained but not Answer content;
- `Gap/pending_curation` and pending selector behavior;
- curation advances understanding history without a semantic revision;
- F2-qualified reuse and explicit unresolved dispute controls;
- support still gates curated content;
- correct/replace/add reset to CAPTURED;
- confirm inheritance rules;
- curation/semantic-mutation exclusivity;
- Functional Pyramid state is unchanged by curation;
- schema-14 → 15 preserves all prior data and fabricates zero curation;
- migrated current Beta-1 knowledge is pending, not auto-published;
- exactly three MCP tools remain;
- a non-editable installed journey covers capture → curate → fresh-session reuse
  → change → reconsider → confirm/reuse and semantic-change → re-curation.

The Beta-3 installed-candidate acceptance composes this Part-D lifecycle proof
with Part-C §20's corrected production-topology setup proof in the **same
candidate**: repositories plus an empty data directory are initialized through
the installed `span-install`; the resulting governed runtime then exercises
Functional Pyramid orientation and the capture/curation lifecycle. Direct store
registration or direct authority-binding injection may remain lower-layer test
fixtures but cannot satisfy that installed-candidate gate.

The existing architecture guards remain binding: one canonical carrier per
boundary, no shell semantic writer, no duplicate support evaluator, no
curation-specific Functional Pyramid path and no fallback that treats absence of
curation data as approval. PUB architecture verification extends the existing
invariant/architecture guard tests, not a second gate framework: I-01 pure
imports/effect-free decisions; I-04/I-18 closed typed carriers and generated
schema/codec equivalence; I-13/I-15 single semantic/data owner; I-21
reference-safe cleanup; I-28 read-only canonical hook composition; I-39 stable
request/continuation binding. Exercise real composed runtimes and inspect
source call graphs/dependency directions, not just matching class names. The
existing typecheck ratchet and zero-error target remain unchanged; changed
production functions have complete concrete annotations, no new Any, type
ignores, casts used to silence errors, schema exceptions or widened unions.
Add negative tests for impossible states and forbidden bypasses at their
existing boundary tests. Remove superseded active mechanisms and imports in
the same task; no retained compatibility implementation or deferred cleanup.

Part D is implementation-complete only when these mechanisms and the extended
functional acceptance surface pass on the exact Beta-3 candidate.
