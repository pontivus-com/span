# Span lifecycle contract — layer 2

**Status: binding target for Span 1.0 Beta.** This is the second foundational layer, beneath the
[goals](goals.md) (layer 0) and layer 1 ([foundations](foundations.md)). Layer 1
states the axioms about the agent and the principles of the system. This layer
turns them into functional requirements: the operations that exist, what the
agent sends and receives, and what is deliberately not the agent's job. The
[functional design](functional-design.md) (layer 3) and the implementation
(layer 4) must be derivable from this document.

Authority and derivation between layers are defined in the
[requirements pyramid model](requirements-pyramid.md).

**1.0 Beta contract.** This document states the binding public lifecycle
requirements. Implementation and delivery conformance are evidenced separately
in [acceptance](acceptance.md); conformance evidence never changes this contract.

## 1. Position in the pyramid

This document owns Layer-2 public lifecycle requirements: operations, public
state/transitions, agent inputs/results, contract laws, and the agent/internal
boundary. The [requirements pyramid](requirements-pyramid.md) owns placement and
derivation; this layer references rather than restates Layers 0–1.

## 2. Terminology

| Term | Meaning |
| --- | --- |
| **Surface** | Defined in [foundations](foundations.md) §1. A **declared surface** (`SERVICE`, `DOMAIN`) has an explicit name and boundary. A **path surface** (`FILE`, `SYMBOL`) is identified by its path or canonical locator and is created on first reference, with no separate declaration step. |
| **Request identity** | The caller's stable identifier for one request that writes or issues a context. A retry reuses it; a new intentional act uses a new one. It carries no Span state and is not a token. A pure change-scope `reconsider` is a read and carries none. |
| **Boundary** | The paths or symbols that a surface covers. Used for discovery, change mapping, and the `unexamined` count. |
| **Granularity** | The kind of surface being asked about. The same question at file scope and at service scope is a different question with a different answer. |
| **Understanding** | The retained, versioned unit: one question over one surface, with supported conclusions. |
| **Answer** | What `ask` returns when usable understanding exists for the surface. |
| **Conclusion** | One supported statement inside an understanding. |
| **Curation state** | Reuse maturity of one exact semantic revision: `CAPTURED` until an explicit curation disposition exists for that revision, then `CURATED`. It is independent of support currency and governing authority. |
| **Curation disposition** | An immutable reviewer-authored acceptance of one exact conclusion revision for shared reuse, with non-empty reasoning and provenance. It does not change semantic content or governing authority. |
| **Evidence** | Exact source reference — locator, range, content identity. Span does not deliver source content. |
| **Support** | The typed dependency of a conclusion on evidence, a discovery boundary, an authority, or another conclusion. |
| **Surface status** | The distribution over a surface's own conclusions and its boundary: current, stale, unassessed, and unexamined, with descendant status reported separately. |
| **Gap** | The absence of usable understanding, with its cause and the means to resolve it. |
| **Challenge** | An explicit dispute against a conclusion revision. |
| **Verification** | An independent run recorded against the observations or evidence actually tested. |
| **Functional Pyramid placement** | The domain concept defined in [foundations §1](foundations.md#1-what-span-is); its typed coordinates are specified in §4.1. |
| **Functional Pyramid** | The governing hierarchy defined in [foundations §1](foundations.md#1-what-span-is) and F11. |
| **Functional Pyramid instance** | One explicit, versioned set of registered repositories whose repository-owned declarations may resolve together. Membership makes cross-repository references reachable. Applicability follows from declarations. |
| **Functional Pyramid participation state** | Durable repository participation is exactly `UNCONFIGURED`, `EXCLUDED`, or `ACTIVE`. Only an accepted Functional Pyramid `record` changes it. |
| **Functional Pyramid health** | Live qualification of an ACTIVE pyramid: `VALID` or `DEGRADED`, computed from present declarations/member availability and never persisted by a hidden read-time transition. |
| **Functional Pyramid totality** | For F11–F12, every directory in an ACTIVE working tree has a governing result; structural and operational failure remain explicit. FD-86 owns foundational coverage validation. |
| **Functional Pyramid view** | The governing projection for one directory or semantic scope: the applicable canonical documents with coverage, the declared/absent layer summary and unresolved public findings. A truncated directory selection is continued through its `after` token; embedded orientation uses the enclosing result continuation. Governing edges, reverse dependencies, per-path provenance, internal findings and authority-binding payloads are internal resolution state, not part of this projection. |
| **Route support** | Server-derived support binding a normative conclusion to the exact Functional Pyramid route that applied when the conclusion was established. |

An understanding may be unsupported or captured-but-uncurated. An **Answer is
neither**: ordinary shared Answer content is both supported and curated.

## 3. The three public lifecycle operations

F6 fixes the lifecycle boundary and L8 fixes the public MCP surface: exactly
`ask`, `record`, and `reconsider`. Section 4 owns their public contract.

Repository installation/registration remains setup rather than another MCP
operation. General structural navigation remains host-owned. Installation must not require,
build, load or maintain a structural-navigation index on behalf of the host.
Repository identity, exact observation and declared-governance resolution
remain Span responsibilities (F1, F6, F7, F11). Functional Pyramid
orientation and participation are branches of the same lifecycle rather than a
parallel public API.

## 4. Public lifecycle operations

### 4.0 Answer boundary

State this before the operations, because everything else depends on it.

- Span answers from **retained, curated understanding scoped to a surface**. It
  does not synthesise an answer from first principles.
- A supported `CAPTURED` revision remains retained and auditable but is not
  ordinary Answer content. Pending curation is explicit state, never a warning
  attached to content the agent is expected to ignore.
- A first-contact question on an unassessed surface returns a **gap**, not a
  generated answer.
- When code changes, Span **marks containment and enumerates support loss, direct
  and indirect**; it never rewrites meaning. The answer is restored by the agent
  through `record`.
- Every answer reports the explicitly selected population's status (L1/L9).
- For an ACTIVE Functional Pyramid repository, ordinary current surface obtain also reports
  the Functional Pyramid view for the selected semantic scope. The view may be
  fully resolved while semantic understanding is a Gap, or unresolved while
  descriptive understanding remains usable.
- Governing route state never substitutes for semantic understanding, and
  semantic support never substitutes for governing applicability.

### 4.1 `ask` — obtain

Exactly one form is supplied:

| Form | Inputs | Effect |
| --- | --- | --- |
| Surface obtain | `repository_id` and exactly one of `surface` / `reference` | Read current grouped understanding and status; no request ID or context |
| Ordered surface obtain | `selector=SurfaceSetSelector{repository_id: str, surfaces: tuple[SurfaceReference, ...]}` | Nonempty ordered exact surfaces from one addressing repository. Pure read with no admission, context or request ID. |
| Exact recorded-question obtain | `selector=RecordedQuestionSelector{repository_id, surface, question}` | Read current membership for that exact recorded question on that exact surface; no similarity matching, request ID or context |
| Explicit source admission | Surface obtain inputs, non-empty `evidence` selection and `request_id` | Admit selected sources/ranges into a recoverable evidence-only context |
| Exact current obtain | `selector=CurrentUnderstandingSelector{repository_id, understanding_id}` | Read that understanding's current membership with live support, curation and status |
| Pending curation | `selector=PendingCurationSelector{repository_id}` | Read the deterministic bounded reviewable membership under FD-99; no semantic ranking or mutation |
| Historical/audit obtain | `selector=UnderstandingSnapshotSelector{repository_id, understanding_id, version?}`, `ReceiptRetrievalSelector{repository_id, request_id}`, or `FunctionalPyramidReceiptSelector{request_id}` | Retrieve the exact snapshot or receipt in its owning namespace; never current-answer content |
| Functional Pyramid state | `selector=FunctionalPyramidSelector{repository_id? , pyramid_id?}`, exactly one identity | Read durable participation/instance state, current version/members and live health; no semantic conclusion is generated |
| Functional Pyramid directory lookup | `selector=FunctionalPyramidDirectorySelector{repository_id, directory, after?}` | Read the governing projection for a directory, including the repository root; `after` continues a truncated page; no semantic surface or mutation |
| Functional Pyramid candidate validation | `selector=FunctionalPyramidCandidateSelector{action="activate", members}` or `FunctionalPyramidCandidateSelector{action="revise", pyramid_id, expected_version, members}` | Purely validate the exact intended activation/revision against current registered repositories and repository-owned declarations; return complete public findings without mutation |
| Result continuation | `continuation` | Recover the next page of an exact bound result, audit or verification-history selection; never source content |

An ordered obtain returns `SurfaceSetResult{items: tuple[SurfaceOutcome, ...],
total: int, selection_id: str | None, continuation: str | None,
omitted: tuple[str, ...], truncated: bool}`. Each `SurfaceOutcome`
carries zero-based `index`, resolved `surface: SurfaceKey | None` and
`result: Answer | Gap | Rejected | Unavailable`. The key is absent only
when addressing failed. Preserve duplicate positions. Reject malformed input
as a whole. Return shared operational failures as Unavailable. Isolate
failures specific to one position there. Each successful position has ordinary
surface semantics. Only the outer result can issue a continuation.

Only an ordered `SurfaceOutcome` may carry `placements_from: int | None`
(omission decodes as null). A non-null value names the absolute input index of an
earlier outcome in this same initial result or `SurfaceOutcomesPart`. Its
complete inline placement tuple supplies the referring view's placements.
The referring view encodes an empty tuple in that field. This is shared
coverage, never absent coverage. All other fields stay with each position.
FD-29 owns eligibility and expansion. Singular results are unchanged.

A surface is an exact `{kind, locator}` identity, never containment. A reference
must resolve to exactly one surface; otherwise return `AmbiguousSurface` with
exact candidates, each a repository-qualified SurfaceKey. Ordinary surface/reference obtain accepts no free `question`
field. Recorded questions remain metadata grouped in the document view, and F3's
targeted question reachability is the explicit
`RecordedQuestionSelector{repository_id, surface, question}`. The `surface` input in both ordinary obtain and this selector uses
`SurfaceReference`. In each form `repository_id: str` is the addressing origin for path-based
requests and canonical namespace for identity-based requests; the surface
carries `kind` and `locator`; its optional nested `repository_id` must be absent
(including no explicit null). A nested repository input is a structural rejection,
not an override or a second matching rule. `question: str` is non-empty. The selector
matches the stored question exactly within the supplied surface; it performs no
normalisation, paraphrase matching, similarity search, or cross-surface lookup.
If no membership matches the exact recorded question, return `Gap/unassessed`,
not a separate
`no_match` reason. Exact selectors and continuation carry their own repository
binding; a separate repository override is forbidden. Unknown exact identities
have an explicit lookup rejection and public recovery, not an invented surface
or generated answer.

**Registered-root addressing (F6, F7, F9–F12).** The existing enclosing
repository plus path is one public location address. For path-based surface/
reference obtain, source admission, direct record evidence/scope, verification
scope and changed paths, Span resolves the registered owning repository and
canonical owner-relative locator before semantic evaluation. FILE/SYMBOL paths
are addresses; SERVICE/DOMAIN names, understanding/revision IDs, contexts,
receipts, declaration references and retained EvidenceRefs are canonical
identities, not paths to reinterpret. A returned FunctionalPyramidPath
supplies the enclosing repository and path directly to ordinary obtain/
admission. For a semantic write or explicit admission, target and local
path-based scope/evidence must resolve to one repository; reject mixed-owner
requests before admitting or mutating anything, naming offending paths and
owners. Explicit repository-qualified authority/premise references retain
their existing semantics. No cross-repository context or split semantic write.
For changed_scope, partition path roots by owner within one analysis; exact
surfaces retain identity. The result is the existing Changed family.
Path ownership does not imply governance or broaden scope.

Path-addressed request identity binds the original addressing repository and
request_id to the resolved canonical owner at first acceptance/admission.
Retry resolves that original binding before current routing; no duplicate
write after registry change. Canonical owner/request identity remains unique.
A different payload using either bound key conflicts. Original content
replays the decision at its original owner. Pure read has no request binding
write except delivery state. Identity-addressed operations retain exact owners.

**Functional Pyramid obtain and candidate validation.** A
`FunctionalPyramidSelector` identifies exactly one registered repository or one
existing pyramid instance and returns its durable participation state and, for
ACTIVE participation, current live health.

The `FunctionalPyramidDirectorySelector` addresses one exact existing directory
relative to the supplied registered repository. `.` addresses its root. Span
resolves the registered repository owning that directory before determining
participation and applicable governance; the caller need not translate a
nested registered repository's path or discover its identifier first. The
result is `FunctionalPyramidView`, `FunctionalPyramidParticipation` or
`FunctionalPyramidUnavailable`. A successful directory result names the
resolved repository and the selected directory in the outermost registered
parent repository's coordinates (the repository itself if standalone).
Every governing document location, placement scope and applicable finding
directory in the same registered root tree uses that common root basis,
including when the caller addresses the nested repository directly. Span
returns usable root-relative paths, not member-relative fragments requiring
caller concatenation. A governing reference outside that tree retains an
explicit registered root basis of its own; no fictitious parent-relative
path, absolute filesystem root or escape path is returned. Invalid or ambiguous addresses are
rejected; inability to establish the owning registered repository is explicit
unavailability, never a parent-governance fallback. Directory addressing is
a point selection, not a request to enumerate nested members. Registration and
directory containment never establish participation or governing authority.

A `FunctionalPyramidCandidateSelector` validates the exact intended write.
`action="activate"` carries the complete proposed member intents.
`action="revise"` additionally carries the target `pyramid_id` and
`expected_version`; validation therefore sees removals, current membership and
version conflicts instead of validating an anonymous replacement set. Each
member names its registered `repository_id` and its exact repository-owned
declaration source requests. It declares no member functional boundary:
participation is whole-repository.

A Version-4 declaration source carries its own `source_id`, kind
(`repository` or `area`), one normalized repository-relative directory
`scope` (`.` for the sole repository-kind source), its explicit whole-document
membership set, and its placements. Each declaration entry names a canonical
document, layer, source scope, excluded descendant subtrees and governing
placements. Several distinct coverage branches may reference one canonical
document. Candidate validation is pure, validates the complete submitted graph
and foundational coverage under FD-84/86, and never changes participation.
A later `record` revalidates present state; validation is not acceptance.

**Pure obtain.** Surface/reference obtain returns all conclusions on that
surface satisfying F2, grouped by recorded question, with status, gaps,
verification, limitations and explicit omissions. CURRENT-support captured or
disputed revisions remain outside Answer content and are exposed through pending
status/references. For an ACTIVE Functional Pyramid repository, the same obtain resolves the
selected scope's declared Functional Pyramid and returns it as orientation state. An exact recorded-question selector first
restricts membership by surface and exact recorded question; a current selector
restricts membership to its returned understanding identity. Both then use the
same support/status owners as the grouped view. These pure forms create no
investigation context and require no caller request identity. A genuinely
unassessed surface or selected recorded question remains a Gap. Recovery
identifies the missing investigation and available source pointers as
`Gap.source_pointers: tuple[EvidenceRequest, ...]` without pretending they are
admitted observations or fingerprinted proof. The field is always present, empty
when no concrete source locator can be identified; it is not an admission result.
Each pointer has the existing EvidenceRequest locator/ranges shape. Recover
omitted pointers through the exact bound selection and bounded omission
metadata below; no directory is misrepresented as an observed file. Source
bodies are never delivered, whether solicited or not.

**Explicit evidence.** `evidence` is a non-empty selection of exact source
locators and ranges. It is bound as support for the resolved surface after
registered-root addressing; Span does not return source content. The agent
reads the selected source with its own tools and remains responsible for its
interpretation. A valid selection returns the same Answer/Gap classification
with the exact `EvidenceRef` selection recorded as support. `EvidenceRequest`
is the exact source-pointer and selection carrier; `EvidenceRef` remains the
canonical observed/cited source identity. Source identities and ranges remain
exact. Missing, unreadable and omitted sources remain explicit. Source or store
failure is not semantic absence. The request identity binds the complete
canonical selection and its admitted observation identities and outcomes;
equivalent retries recover that binding, not a fresh admission. Equivalence
means the same addressing origin, request identity, operation, exact selected
surface and scope, and same set of exact locator/range requests in canonical
order (duplicates and order alone have no meaning). Other semantic inputs must
agree; different origin/path aliases are not silently equated. Later context
additions do not change the original binding. One outcome per canonical request
identifies admitted/already admitted observation or typed failure/omission;
omitted refs are not admitted. A new admission whose complete outcome metadata
and minimum enclosing result cannot fit is refused before binding. Recover
with a smaller explicit selection under a new identity; no admission page.
A retained, live binding is recovered before fresh observation or new routing;
its outcomes remain unchanged, but Answer/Gap is evaluated now. Fit the
original admission view and safe minimum current result first; continue only
other authorized collections. If that minimum no longer fits or detail/cursor delivery fails after binding,
return ordinary Unavailable naming the original request/context as already
bound and the real blocker, not rejection, fresh admission or an empty Answer. Retry the identical
request when the blocker is resolved; a separate narrower admission is a new
act, never replacement of the old binding. Expired bindings follow FD-2/45 and
are not silently renewed. No source-content continuation.
Binding evidence
does not imply the agent read the bytes or established meaning. The host owns
structural navigation; Span never guesses relevant symbols/ranges. Evidence is
support, not a public product: there is no source-content result, no
source-content continuation and no line-level source pager. The shared
projection is `EvidenceAdmissionView{context: InvestigationContextRef,
outcomes: tuple[EvidenceAdmissionOutcome, ...]}`; it carries no source bytes.

**Context reference.** A returned `context` is one canonical
`InvestigationContextRef{repository_id, context_id}`, emitted by its owning
persisted context. It is not an unqualified ID. Context-bound operations derive
routing from that reference and reject independent repository overrides. The
reference grants no authority; liveness, scope and membership are checked at the
owner. Pure obtains have no context. Context inspection remains internal/admin.

**Continuation and delivery completeness (L1–L4, L10, L12, L15).**
The initial result retains its semantic family. Subsequent collection delivery
through existing `ask.continuation` returns
`ResultPage{selection_id: str, result_kind: ResultKind, parts: tuple[ResultPart, ...],
continuation: str | None, omitted: tuple[str, ...], truncated: bool,
reestablishment_contexts: tuple[InvestigationContextRef, ...]}`.
The context tuple is empty unless this page delivers actionable dependent
effects; then it contains exactly one usable handle per such owner, ordered
by repository identity. It is companion metadata, not a pageable collection;
a handle may repeat across pages, never a second obligation.
Selection IDs/tokens are opaque. Initial results with more data carry
selection_id, continuation, omitted, truncated; directory initial result
uses next_after instead of continuation (after returns ResultPage). An
embedded directory/semantic view does not carry a second continuation. Pending curation retains
exact keyset PendingCuration pages. EvidencePage is retired; the initial
admission retains its context. No continued write, empty Answer or second
copy of an initial result. ResultKind names only initial families that own
an independently pageable collection: SurfaceSetResult, Answer, Gap, RetrievedUnderstanding,
RetrievedReceipt, FunctionalPyramidView, FunctionalPyramidStatus,
FunctionalPyramidCandidate, FunctionalPyramidRecorded,
RetrievedFunctionalPyramidReceipt, UnderstandingRecorded, Changed,
Challenged, AmbiguousSurface. VerificationRecorded is a single accepted run
with indivisible live qualification; SurfaceDeclared is scalar;
AcceptedDetailUnavailable is the bounded receipt handoff (§4.2), not a page
source. No independently issued verification-history token; history is the
last authorized collection of the enclosing Answer selection.

ResultPart is a closed typed collection slice. Its variant discriminator
identifies one public collection below (the collection identity is not a
second free string discriminator). `parent` identifies the containing public
semantic item when nested, `start: int` is its zero-based offset, `total: int`
is its full selected count, and `items` is a tuple of that variant's named
canonical item type.
Top-level parent is absent. Nested parent is the ordered chain of public
coordinates, using tagged surface key, exact question/understanding ID,
revision ref, run ID, observation ID, challenge ID, member repository ID,
placement identity/address, receipt selector or ordinal within its parent's
canonical ordered collection where no semantic ID exists. These are public
selection coordinates, not internal storage/JSON paths. The discriminator
binds the collection to its item type and allowed parent; no untyped item.

The following closed delivery table is the consumer-purpose and parent allowlist,
not an inventory of everything present in storage. A collection may be split
only at the named public occurrence and only if needed to deliver that
operation's selected semantic facts (A7–A9, F6–F8, L1–L4, L9–L17). Names in
this table identify canonical part variants, not additional query selectors.
P3 FD-29 owns priority and order. The initial family/parent must actually
contain the named collection; no implicit recursive expansion.

| Collection / item type | Exact public owner and consumer purpose |
| --- | --- |
| surface_outcomes / SurfaceOutcome | SurfaceSetResult in input order. Existing ordinary Answer and Gap collections below also apply under each outcome, prefixed by its input ordinal. |
| groups / AnswerGroup (nonempty conclusion prefix); group_conclusions / ConclusionView | Ordinary surface Answer: reuse selected questions and conclusions; nested conclusions only under their exact group. |
| conclusions / ConclusionView | Exact question/current-understanding Answer: reuse the selected conclusions, not unrelated surface knowledge. |
| gaps / RecordedQuestionGap | Answer or RetrievedUnderstanding: identify unresolved recorded questions in the selected membership. |
| historical / HistoricalConclusion; changed_evidence / EvidenceRef; missing / str; source_pointers / EvidenceRequest | Gap only: investigate exact missing or non-current knowledge; pointers are not admitted evidence or source delivery. |
| pending_refs / PendingConclusionRef; stale_refs / StaleConclusionRef | Answer/Gap SurfaceStatus: recover exact selected maturity/support membership and owning update coordinates. |
| descendants / SurfaceStatusSummary | Ordinary surface Answer/Gap SurfaceStatus only: choose an immediate child surface to investigate; no descendant refs or recursive tree. |
| verification, verification_history / VerificationView | Answer only: applicable latest/current run set, then older applicable history in the same selection; no repository run inventory. |
| verification_runs / VerificationView | RetrievedReceipt verification branch only: immutable accepted runs (no live qualification). |
| verification_observations / SourceObservationId; environment_limitations / str | VerificationView within Answer or RetrievedReceipt: inspect exact recorded evidence IDs and execution constraints. |
| observation_qualifications / ObservationQualification; support_findings / SupportFinding; limitations / str | Live qualification inside pure Answer or RetrievedUnderstanding only, including exact run/observation or conclusion parent as applicable: establish usability and causes. Not independently pageable in accepted/completed effect results or challenge opening. |
| evidence_refs / EvidenceRef | Actual evidence tuple of ConclusionView, HistoricalConclusion or AuditConclusion: locate the cited source; exact parent only. |
| audit_basis / SupportBasis | AuditConclusion in RetrievedUnderstanding or Challenged prior conclusion: inspect exact recorded support relationships. |
| placements / FunctionalPyramidPlacementView; unresolved / FunctionalPyramidPublicFinding | FunctionalPyramidView, standalone or embedded in Answer/Gap: locate applicable authority and repair unresolved applicability. |
| validation_findings / FunctionalPyramidValidationFinding; graph_findings / FunctionalPyramidPublicFinding | FunctionalPyramidCandidate only: repair proposed participation before acceptance. |
| status_findings / FunctionalPyramidPublicFinding | FunctionalPyramidStatus only: repair present participation health. |
| member_repository_ids / str | FunctionalPyramidStatus or RetrievedFunctionalPyramidReceipt: identify present members or exact accepted members, respectively. |
| member_declaration_refs / EvidenceRef | RetrievedFunctionalPyramidReceipt only: recover accepted declaration inputs for governed revision. No status/candidate inventory. |
| audit_conclusions / AuditConclusion; challenges / ChallengeView; curations / CurationDisposition | RetrievedUnderstanding: inspect exact selected revision membership, targeted challenge history, and version-as-of curation. |
| challenge_dispositions / AcceptedChallengeDisposition; challenge_targets / ConclusionRevisionRef; challenge_evidence / EvidenceRef | ChallengeView under RetrievedUnderstanding or Challenged: inspect the named challenge's recorded disposition history, disputed refs and evidence. The challenge_targets variant also serves the exact accepted opening target tuple of RetrievedReceipt, not a live ChallengeView there. |
| resolution_conclusions, resolution_withdrawn / ConclusionRevisionRef; resolution_evidence / EvidenceRef | Exact ChallengeResolutionView under the named challenge or accepted disposition in RetrievedUnderstanding, RetrievedReceipt, UnderstandingRecorded or Challenged: recover recorded resolution, not inferred later state. |
| historical_understanding_versions / UnderstandingVersionRef; historical_verification_run_ids / VerificationRunId; historical_challenge_ids / ChallengeId; dependent_effect_refs / ConclusionRevisionRef | HistoricalAcceptanceDetailUnavailable within exact RetrievedReceipt or RetrievedFunctionalPyramidReceipt only, where that historical branch owns the coordinates: recover precisely the surviving accepted identities. |
| accepted_revision_effects / AcceptedRevisionEffect | RetrievedReceipt understanding branch: audit exact accepted actions. |
| recorded_revision_effects / RecordedRevisionEffect | UnderstandingRecorded only: identify accepted actions and present qualification; each revision effect includes its complete live qualification. |
| accepted_challenge_dispositions / AcceptedChallengeDisposition | UnderstandingRecorded or RetrievedReceipt understanding branch: recover exact accepted dispositions. |
| affected_surfaces / ChangedSurface; affected_conclusions / ChangedConclusion or EffectDisposition | Changed, UnderstandingRecorded or FunctionalPyramidRecorded dependent effects: complete selected obligations; nested conclusions only under their exact owning surface. |
| participation_effects / FunctionalPyramidParticipationEffect | FunctionalPyramidRecorded or RetrievedFunctionalPyramidReceipt: recover exact accepted participation changes. |
| accepted_dependency_effects / AcceptedDependencyEffect | RetrievedReceipt or RetrievedFunctionalPyramidReceipt: inspect immutable accepted dependency coordinates and causes. |
| ambiguous_candidates / SurfaceKey | AmbiguousSurface only: select among exact repository-qualified candidate kinds/locators; initial prefix includes at least two distinct candidates, not a general surface search. |
| prior_conclusions / AuditConclusion | Challenged only: inspect precisely disputed retained revisions, with complete present qualification if supported. |

A context handle is required companion metadata on a page with an actionable
effect for that owner, not a separately pageable inventory. Omission references
from the former Answer drop loop are not an independent collection; use the
existing bounded omission/continuation. No public unaffected-surface
inventory: completed traversal reports considered/affected surfaces and exact
obligations; an interrupted traversal never asserts a negative result.
No collection or part not justified above is authorized by a stored field.
Retained records are complete; never emit a fabricated partial retained
VerificationRun, Challenge, ChallengeDispositionRecord or member record.
Their public semantic results below use canonical recorded facts and their
independently pageable observation, target, disposition and declaration-ref
collections. A field not in the table remains indivisible with its containing
semantic fact, including a CurationDisposition. FD-57 applies only when a
required individual semantic fact and its minimum envelope cannot
fit, not because an entire record contains many pageable facts. No omitted
recorded fact is silently discarded. Omission metadata is bounded:
name the first remaining collection/parent and total remaining units, not
an inventory of every later parent. Each part names its exact count and
position, not a reconstructed internal object.

Initial prefixes and subsequent parts are ordered non-overlapping slices of
the bound selection. Public parent results that permit partial delivery carry their required
scalar facts and valid initial collection prefixes before nested collections
are continued. Their completeness is explicit under the enclosing bound
selection; complete-record invariants remain unchanged. Omitted nested
collections are identified by the first remaining parent/collection and
remaining count, not a second full inventory. A page with actionable conclusions also carries their owner's usable context;
the handle may repeat, not the effect. A complete individual conclusion is
usable when required evidence and qualification are delivered; if those
collections are deferred, obtain them before relying on that conclusion.
Initial selection_id is present whenever the enclosing result has a continuation,
including when only applicable verification history remains. Counts are totals, not page lengths. Each page advances by an item;
an empty page with next token is invalid. Final
page has no token and truncated=false. Original classification never changes
because of delivery. Nonpageable minimum fields remain complete.

Pure and audit reads bind original selection/version and evaluated public
qualification state; identical replay against unchanged binding returns the
same page across restart. Changed state rejects stale continuation with the
original exact obtain recovery. Evidence binds exact source references as
support; later context additions cannot alter the binding. Source drift
invalidates support currency, not a content delivery. Complete affected sets
are fixed before Changed or accepted-write delivery. Unlike a stale pure read,
an effect cursor remains a coordinate into that retained immutable selection:
resume at its exact position and re-qualify only pinned refs against present
state. Return the fitting slice and next position under that evaluation; an
unchanged evaluation replays the same slice. Changed qualification does not
invalidate the obligation coordinate or require repeating changed paths. Prior
pages describe their own evaluation, not a frozen live verdict; consumers use
the returned continuation and current qualification for action. No new restart
token, initial effect-family response in ask, or traversal is added. An affected revision retains its original surface/ref position,
whether represented by a ChangedConclusion or EffectDisposition. Every
live qualification attached to an accepted/completed effect or accepted
challenge opening is indivisible with its owning item; no nested cursor may
address a mutable finding, limitation or observation-qualification list in
these families. Immutable recorded evidence/basis and disposition collections
may still use their explicitly allowed positions. Refresh expired contexts
only for still-actionable refs. A previously issued item position remains
valid even if its live variant or qualification changes. If its complete
current unit cannot fit, return FD-57 Unavailable identifying that ref and
its existing continuation recovery/blocker; do not advance past it or claim
completion. Earlier pages remain observations at their evaluation time. No
new write, silent rescan or lost obligation.

Pure reads expire after existing context lifetime; evidence admission expires
with its context. Accepted-effect and completed reconsider selections remain
recoverable for the existing replay period and beyond it while any identified
obligation remains undisposed. Expiry of live qualification does not discard
immutable acceptance/obligation coordinates. Receipts with outstanding
effects cannot be reaped until disposed, even after the replay window.
No new duration or authority grant.

Reserve the minimum safe initial envelope before a write. After commit
return exact accepted identity and receipt even if further delivery fails;
receipt lookup recovers accepted detail. If a required indivisible unit
cannot fit even on an otherwise empty page, return explicit unavailability
identifying the exact public unit and real recovery (narrower existing
selector where it actually helps); otherwise a named blocker remains.
No omission discharges an obligation; no raised budget, stale substitution,
or misleading fragment.

**The agent receives** exactly one of the following (ResultPage is valid only
for bound continuation of an exact selected result):

| Result | Meaning |
| --- | --- |
| `SurfaceSetResult` | Ordered results of exact surface obtains with one bounded delivery |
| `Answer` | F2-eligible understanding for the selected membership |
| `Gap` | No conclusion eligible for shared reuse for the selected membership, with status and recovery |
| `PendingCuration` | Deterministic references to current-membership semantic revisions awaiting curation |
| `AmbiguousSurface` | A reference resolves to more than one exact surface |
| `RetrievedUnderstanding` | Exact historical/audit understanding retrieval |
| `RetrievedReceipt` | Exact immutable repository-scoped ordinary receipt retrieval |
| `RetrievedFunctionalPyramidReceipt` | Exact immutable installation-scoped Functional Pyramid receipt retrieval |
| `ResultPage` | Exact typed collection slices of a bound initial selection; no new semantic decision or write |
| `FunctionalPyramidStatus` | Exact durable participation/instance state and live health for a Functional Pyramid selector |
| `FunctionalPyramidView` | Applicable document placements and the declared/absent layer summary for a directory or semantic-scope lookup |
| `FunctionalPyramidParticipation` | UNCONFIGURED or EXCLUDED participation for a directory lookup |
| `FunctionalPyramidUnavailable` | Operational inability to resolve the directory's governance |
| `FunctionalPyramidCandidate` | Pure action-aware ACTIVATE/REVISE validation with complete validation/graph findings and activation readiness |
| `Rejected` | An actionable invalid selector/reference/binding request |
| `Unavailable` | An operational failure that prevented evaluation |

Surface/current-understanding `Answer` and `Gap` carry
`functional_pyramid: FunctionalPyramidView | FunctionalPyramidUnavailable |
FunctionalPyramidParticipation`. A registered repository that has never been
configured returns `FunctionalPyramidParticipation(state=UNCONFIGURED)`; an
explicitly non-participating repository returns `state=EXCLUDED`. An ACTIVE
member returns a `FunctionalPyramidView` carrying its route status, applicable
documents and unresolved findings, or explicit operational unavailability. A
route's unresolved governance remains inside the view and is
not mislabeled as operational failure.

`FunctionalPyramidView` carries the pyramid identity/version, route
`status: RESOLVED | UNRESOLVED`, the resolved repository/directory or selected
semantic scope, all applicable whole-document placements, the declared/absent layer
summary and the unresolved findings. It does not carry governing edges, reverse
dependencies, per-path provenance or authority-binding payloads; those are
internal resolution state. Each applicable canonical document occurs once in the view with its matching
coverage branches. Applicability follows F11 and FD-62–70, not governing-edge
reachability.

The nested carriers are exact:

- `FunctionalDocumentRef` carries `repository_id: str`,
  `document_ref: str`, and
  `layer: P0 | P1 | P2S | P2W | P3 | P4`. `document_ref` is the normalized
  repository-relative whole-file locator of the canonical document. It resolves
  to exactly one `AuthorityBinding` for the same repository and locator, whose
  `EvidenceRef.section_or_span` is absent.
- `FunctionalDocumentPlacement` carries `declaring_repository_id: str`,
  `document: FunctionalDocumentRef`, and `scope: str`. The scope is normalized
  relative to the declaring repository, with `.` permitted for the inclusion
  root. These coordinates are the placement identity.
- `FunctionalDocumentDeclaration` pairs a placement with
  `excluded_subtrees: tuple[str, ...]` and
  `governing_placements: tuple[FunctionalDocumentPlacement | ROOT, ...]`.
  Exclusions are normalized descendant scopes in the same declaring repository;
  they and the governing references are declaration facts, not additional
  document identities.
- `FunctionalDocumentRoute` is internal resolution state, not a public view
  field. It pairs one placement with its `authority`, `governing_placements` and
  `downstream_placements` for record-time authority support, directory
  resolution and reconsideration.
- `FunctionalRouteProvenance` is internal resolution state. It carries one exact
  selected directory or `EvidenceScope`, the applicable placement identities
  and, for a multi-path semantic scope, the path or boundary that selected them.
  It is not serialized into a public answer.
- `FunctionalPyramidPath` is the public location coordinate:
  `repository_id: str` names the registered root from which `path: str` is
  directly readable or selectable. File paths are normalized relative
  whole-file locators; directory paths use the same normalization with
  `.` permitted only for the basis root. It is an address, not a declaration
  or authority identity.
- `FunctionalPyramidPlacementView` carries
  `document_repository_id: str`, `layer: FunctionalPyramidLayer`,
  `document: FunctionalPyramidPath`, and
  `coverage: tuple[FunctionalPyramidCoverageView, ...]`.
  Each `FunctionalPyramidCoverageView` carries
  `declaring_repository_id: str`, `scope: FunctionalPyramidPath` and
  `excluded_subtrees: tuple[FunctionalPyramidPath, ...]`. The coverage tuple
  is nonempty and contains only branches applicable to the selected extent.
  It is part of the indivisible document entry; existing placement collection
  paging and FD-57 refusal apply, not independent branch paging.
  A finding attached to one placement uses this same document projection
  with that branch alone when its coordinates are available; it does not
  assert that the document is applicable or valid. Otherwise retain the
  available finding coordinates without inventing a path. No owner-relative
  duplicate paths or declaration graph are returned.
- `FunctionalPyramidView` carries exactly one selection. For directory lookup,
  `resolved_repository_id: str` identifies the owner and
  `directory: FunctionalPyramidPath` identifies the selected directory in
  the common root coordinates. For ordinary surface obtain,
  `semantic_scope` is set and the enclosing surface identifies the repository;
  directory-only coordinates are absent. Its governing placements use the
  same root-relative public path projection. `placements` contains
  `FunctionalPyramidPlacementView`; `unresolved`, `declared_layers` and
  `absent_layers` retain their meanings. Canonical semantic scope and retained
  identities are not re-keyed by presentation.

An unresolved finding identifies a repository plus available placement or
whole-document coordinates. FD-68 determines its relevance to the selected
extent. An unaffected route may remain RESOLVED while ACTIVE health is DEGRADED.
No rule identifiers, anchors or downstream traversal are public.

A directory or semantic-scope view is complete only when its applicable
authority and unresolved findings have been delivered under §4.1.
`RESOLVED` requires no relevant unresolved structural relationship;
`UNRESOLVED` carries explicit relevant findings. Absent layers alone do not
make a route unresolved. Substantive authority remains at its canonical source.

`FunctionalPyramidUnavailable` carries exactly non-empty
`failure: str` and `recovery: str` when the declared graph could not be
evaluated operationally. A descriptive Answer
may coexist with this state. A normative conclusion whose required route cannot
be evaluated is not CURRENT because route support is independently
`UNVERIFIABLE`.

**Functional Pyramid public carriers.** The lifecycle uses one canonical member
intent and the public semantic projections below; no parallel setup grammar.

- `FunctionalPyramidMemberIntent` carries
  `repository_id: str` and
  `declaration_sources: tuple[EvidenceRequest, ...]` (non-empty).
- The retained member's declaration evidence is retrieved through exact
  receipt audit; routine results do not carry a member-record projection.
- `FunctionalPyramidParticipation` carries `state: UNCONFIGURED | EXCLUDED`.
  For directory lookup it also carries `resolved_repository_id: str` and
  `directory: FunctionalPyramidPath`; for ordinary surface obtain those
  coordinates are absent because the enclosing surface identifies the subject.
- `FunctionalPyramidParticipationEffect` carries
  `repository_id: str` and
  `state: UNCONFIGURED | EXCLUDED | ACTIVE`; it is the canonical per-repository
  durable effect of an accepted Functional Pyramid write.
- `FunctionalPyramidStatus` carries
  `state: UNCONFIGURED | EXCLUDED | ACTIVE`,
  `health: VALID | DEGRADED | None`,
  `pyramid_id: FunctionalPyramidId | None`,
  `version: FunctionalPyramidVersion | None`,
  `member_repository_ids: tuple[str, ...]`, and
  `findings: tuple[FunctionalPyramidPublicFinding, ...]`, plus result-page fields.
  Declaration source inventory is not status content.
  Pyramid identity/version and member_repository_ids are absent/empty and health is `None`
  for UNCONFIGURED and EXCLUDED. ACTIVE always reports present live health.
  `health=VALID` requires an empty complete finding set; `health=DEGRADED`
  requires a non-empty complete structural finding set across pages. Health
  is independent of page length.
- `FunctionalPyramidCandidate` carries
  the requested `action: ACTIVATE | REVISE`,
  target `pyramid_id/version` when revising,
  with `version=None` only when `UNKNOWN_PYRAMID` means no observed target
  version exists; stale revisions carry the observed current version in
  `version` and the requested/current pair in their validation finding,
  `activation_ready: bool`,
  `validation_findings: tuple[FunctionalPyramidValidationFinding, ...]`, and
  `graph_findings: tuple[FunctionalPyramidPublicFinding, ...]`, plus result-page
  fields. Candidate member intent is already in the request; do not echo
  resolved declaration inventory.
- `FunctionalPyramidPublicReason` is exactly
  `DECLARATION_INVALID | DOCUMENT_SET_INCOMPLETE | DOCUMENT_UNAVAILABLE |
  DOCUMENT_AMBIGUOUS | GOVERNANCE_UNAVAILABLE | UNREGISTERED_MEMBER |
  DUPLICATE_MEMBER | MEMBER_ALREADY_ACTIVE | UNKNOWN_PYRAMID |
  STALE_PYRAMID_VERSION`. The fixed internal-to-public mapping is FD-88B.
- `FunctionalPyramidPublicFinding` carries
  `reason: FunctionalPyramidPublicReason`, optional `repository_id`, optional
  `directory: FunctionalPyramidPath`, optional
  `placement: FunctionalPyramidPlacementView` coordinates, plus non-empty
  `detail` and `recovery`. It never carries a
  `declaration_locator`, an internal reason enum, copied governing content,
  route, provenance or authority payload. Unused coordinates are absent.
- `FunctionalPyramidValidationFinding` carries
  `reason: FunctionalPyramidPublicReason` restricted to `DECLARATION_INVALID`
  and the five lifecycle reasons, optional `repository_id`, `pyramid_id`,
  `directory: FunctionalPyramidPath`, `expected_version`, and `current_version`, plus non-empty
  `detail` and `recovery`. It never carries `declaration_locator`.
  Unused coordinates are absent.
- The internal `FunctionalPyramidFinding`,
  `FunctionalPyramidFindingReason` and `FunctionalPyramidValidationReason` are
  server-side resolution carriers; they are never serialized.
- `FunctionalPyramidReceiptSelector` carries only `request_id` and addresses
  the installation-level Functional Pyramid write namespace.
- `RetrievedFunctionalPyramidReceipt` carries
  `request_id`, `committed_at`,
  `action: ACTIVATE | REVISE | DEACTIVATE | EXCLUDE`,
  `pyramid_id: FunctionalPyramidId | None`,
  `version: FunctionalPyramidVersion | None`,
  `member_repository_ids: tuple[str, ...]`,
  `member_declaration_refs: tuple[EvidenceRef, ...]` (exact accepted audit
  evidence, not live configuration),
  `participation_effects: tuple[FunctionalPyramidParticipationEffect, ...]`,
  and `dependency_effects: AcceptedDependencyEffects | HistoricalAcceptanceDetailUnavailable`,
  plus result-page fields. `AcceptedDependencyEffects` contains exactly
  `effects: tuple[AcceptedDependencyEffect, ...]`; the closed alternate
  is used only for migrated receipts with missing original causes (§4.2).
  Replay digest remains private.
  It has no investigation-context binding or repository receipt owner. For
  ACTIVATE/REVISE, member_repository_ids is the resulting ACTIVE member set.
  For DEACTIVATE/EXCLUDE it is empty. The effects tuple records every repository
  whose durable participation changed.

**Beta-3 curation carriers.** The public curation grammar is exact:

- `CurationState = CAPTURED | CURATED` is a derived reuse-maturity projection;
  it is never a substitute for `SupportState`.
- `CurateConclusion` carries exactly
  `conclusion_id: ConclusionId` and non-empty `reasoning: str`.
- `PendingCurationSelector` carries
  `repository_id: str` and optional
  `after: ConclusionRevisionRef | None`. Pending order is the ascending tuple
  `(understanding_id, conclusion_id, revision)`; `after` is an exact
  keyset cursor, not an opaque semantic ranking token.
- `PendingCurationItem` carries exactly
  `ref: ConclusionRevisionRef`,
  `understanding_version: UnderstandingVersionNumber`,
  `surface: SurfaceKey`, and
  `question: str`. It never copies the conclusion statement.
- `PendingCuration` carries
  `repository_id: str`,
  `items: tuple[PendingCurationItem, ...]`,
  `next_after: ConclusionRevisionRef | None`,
  `omitted: tuple[str, ...]`, and
  `truncated: bool`. When truncated, `next_after` is the last returned
  item's exact revision ref; otherwise it is absent.
- historical/current exact understanding retrieval carries the immutable
  curation dispositions applicable to that snapshot so audit can distinguish
  capture from later curation without reading storage internals.

`PendingCuration` is an `AskResult`; it is pure/read-only and has no request
identity or investigation context. The selector admits only current-membership
CAPTURED revisions whose live required support is `CURRENT`. Captured revisions
with non-current support follow the existing stale/re-establishment path and
become pending only after support is re-established. *(F2, F13, L2, L17)*

Malformed selector structure is `Rejected`, not a validation finding.
`MEMBER_ALREADY_ACTIVE` means ACTIVE in a different pyramid; a retained member
of the target REVISE pyramid is valid. Operational inability to evaluate an
otherwise valid candidate is `Unavailable`.
`activation_ready=true` requires empty complete validation and structural
finding sets; an empty page alone proves nothing. An ancestor-scoped
placement covering a directory without a narrower placement is normal
declaration practice, not a candidate graph finding or activation blocker.
Authority status/content currency is not a candidate-graph condition
and therefore does not prevent structural activation.

`FunctionalPyramidId` and `FunctionalPyramidVersion` are opaque server-owned
identities. `FunctionalPyramidReceiptSelector{request_id}` is the installation-
local audit/replay selector for Functional Pyramid writes. It deliberately has no
repository coordinate because activation/revision can atomically own several
repositories. Candidate validation returns no reusable authority or commit token;
a later record revalidates current declaration source state.

Answer carries only F2-eligible statements, nature, scope,
per-conclusion support, evidence references, surface status and applicable
verification. Gap carries status, cause
(invalidated/unverifiable/unassessed/pending_curation/disputed), changed evidence,
historical content, pending references, missing items and actionable recovery. `Answer.admission` and
`Gap.admission` are absent unless explicit evidence admission ran; when present
they contain the one shared `EvidenceAdmissionView` above. All bounded results
preserve omission and recovery. Historical retrieval includes live support
qualification of the exact revisions but is never served as Answer. Compact
qualification and audit retrieval follow §4.2; no evidence is invented merely
to populate a cheap result. *(L1–L3, L7, L9, L11)*

A `Gap`'s `historical` list is historical **content**, not a pointer: each entry
carries the exact conclusion revision, the understanding version that holds it,
the statement, the evidence references it cites, and the present non-current
state that made it historical. It stays structurally separate from
`conclusions`; historical content never becomes current answer content. The list
is bounded with the rest of the response using the exact selection continuation
in §4.1; snapshot retrieval remains an independent exact audit obtain, not a
substitute for recovering omitted members (FD-54–FD-57). *(L2, L3)*

**Surface status** is a distribution, not a verdict:

| Component | Meaning |
| --- | --- |
| `current` | F2-eligible conclusions in the selected membership |
| `pending` | CURRENT-support revisions awaiting curation or challenge settlement; counted and returned as `pending_refs`, never as answer content |
| `disputed` | subset of pending/stale revisions with an unresolved challenge; not an additional population count |
| `stale` | conclusions whose support no longer holds, directly or through a premise; counted and returned as `stale_refs`, never as answer content |
| `unassessed` | recorded gaps or declared questions with no supported conclusion |
| `unexamined` | boundary members with no understanding at all; computed from the boundary and reported with explicit enumeration limits (F9) |
| `descendants` | immediate contained surface distributions, no recursive children or revision inventories; ordinary surface obtain only |

Ordinary surface obtain reports its own distribution and immediate child
summaries separately. Exact question/current-understanding obtain reports only
the selected membership's distribution and pending/stale refs, not unrelated
surface/descendant status. For exact membership `unexamined` and descendants
are absent: boundary coverage is not a question property. Each child summary carries its exact surface key and distribution, obtainable
through ordinary ask. `SurfaceStatus` carries `subject: StatusSubject`, exactly one of
SURFACE{surface: SurfaceKey}, QUESTION{surface: SurfaceKey, question: str},
UNDERSTANDING{surface: SurfaceKey, understanding_id: UnderstandingId,
version: UnderstandingVersionNumber}. It carries
`current`, `pending`, `stale`, `unassessed`, `disputed` (non-negative counts),
`pending_refs: tuple[PendingConclusionRef, ...]`,
`stale_refs: tuple[StaleConclusionRef, ...]`, and, on ordinary surface obtain,
`unexamined: int`, `unexamined_limited: bool`, and
`descendants: tuple[SurfaceStatusSummary, ...]`. `SurfaceStatusSummary` carries
`surface`, `current`, `pending`, `stale`, `unassessed`, `disputed`, `unexamined`,
`unexamined_limited` and no nested refs or descendants. The enclosing result
page owns omission and continuation. The complete distribution requires
exact unique pending/stale refs matching its counts; a delivered prefix
may be shorter only with a bound continuation and explicit omission of
those collections. Every delivered ref belongs to the selected population;
completion across pages restores the exact count/ref equality. A count is
never the length of a page. L1/L9 refer to this explicitly
selected population, not a broader surface when a question/understanding
was requested.

`pending_refs` names each CURRENT-support, current-membership non-servable
conclusion by exact revision identity and owning understanding version, with
`curated` recording its independent curation status. Revisions with non-current
support are stale, not simultaneously pending. `stale_refs` names each non-current conclusion by exact revision
identity, the understanding version
that holds it, and its present non-current support state
(`REASSESSMENT_REQUIRED` or `UNVERIFIABLE`). Both reference families carry
`challenges: tuple[ChallengeTargetRef, ...]`, where each exact domain reference
pairs `challenge_id: ChallengeId` with `target_version: UnderstandingVersionNumber`
in the understanding identified by the enclosing conclusion ref. Each pair
identifies one applicable unsettled challenge and its original target snapshot;
an empty tuple means none. Recover it using the exact snapshot selector.
The pairs are indivisible parts of the owning reference, not independently
paged collections. `disputed` counts these references once, including across
bound pages. Each count and reference set describes the same population across all pages;
pending/stale references are never Answer content. Child summaries do not
carry their refs; ask the exact child surface for those refs. A reference is not
answer content: to read the statement, `ask` with
`UnderstandingSnapshotSelector{understanding_id, version}`. The status never
auto-withdraws or auto-corrects a conclusion (FD-23, FD-35, FD-36). *(L2, L9)*


### 4.2 `record` — retain

**Input ownership (F1, F5, F7, F11, F13).** The caller submits a supported
semantic conclusion and its concern/scope, not source or canonical document
content. `question`, `conclusion`, gap basis, challenge/withdrawal/disposition
reasoning, provenance, verification scenario, scope description and limitations
carry only their declared semantic or execution meaning. They are not channels
for source fragments, copied governing prose (including substitute summaries),
raw logs, transcripts or document bodies. Verification records identify the
execution and outcome; artifact bodies stay at their source and are referenced.
Evidence is supplied by declared references/ranges or admitted identities;
governing applicability is derived from declared placements. A conformance
judgment may identify a requirement and explain observed conformance or
violation without copying the requirement. These are caller and reviewer
obligations, not a request for Span to classify natural language. Structural
acceptance establishes neither semantic fitness nor authority. An inappropriate
capture must not be curated; use existing correction, challenge or withdrawal,
preserving historical identity. *(F5, F7, L17)*

```text
record(kind="understanding", conclusion, locator|observation_id|support, surface?, question?|context)
record(kind="understanding", understanding_id, expected_version, actions)
record(kind="verification", run)
record(kind="surface", action="create"|"update", surface)
record(kind="functional_pyramid", request_id, action="activate", members)
record(kind="functional_pyramid", request_id, action="revise", pyramid_id, expected_version, members)
record(kind="functional_pyramid", request_id, action="deactivate", pyramid_id, expected_version)
record(kind="functional_pyramid", request_id, action="exclude", repository_id)
```

`kind` selects the record kind. It is not a tool variant. For understanding,
a first version is the flat create above. An update carries `actions`, an object
whose keys are `add`, `confirm`, `correct`, `replace`, `withdraw`, `curate`.
Semantic mutation keys may be combined under their existing atomic rules;
`curate` is a separate reuse-qualification act and may not be combined with
`add`, `confirm`, `correct`, `replace` or `withdraw` in the same update.
A gap-only or disposition-only update carries an empty `actions` object and
its `gaps` or non-empty `challenge_dispositions`. The agent never selects a
separate record tool; `create` is not an action.

**Functional Pyramid recording.** This record kind changes only Span's
Functional Pyramid participation/binding state; it never edits repository
sources. It is installation-scoped rather than repository-scoped because one
accepted write may change several member repositories atomically.
`request_id` is keyed within the Functional Pyramid write namespace: same
request identity + same canonical content is replay; same identity + different
content is conflict. Accepted writes return
`FunctionalPyramidReceiptSelector{request_id}`; ordinary repository-scoped
recording and `ReceiptRetrievalSelector{repository_id, request_id}` are
unchanged.

`members` is the same canonical member-intent shape used by candidate
validation: registered repository identity and exact declaration source
requests. A declaration source request denotes one complete declaration
document; a non-empty `EvidenceRequest.ranges` selection is partial and
therefore invalid for Functional Pyramid declaration validation.

- `activate` creates one new pyramid instance from UNCONFIGURED/EXCLUDED
  repositories after revalidating every member and declaration. Fresh activation
  is exclusively invoked by governed installation (§7.1); MCP record can replay
  an already accepted exact activation receipt, but must reject a new activation
  intent. Candidate inspection is non-mutating and is not an installer.
- `revise` compare-and-sets one existing instance version and atomically
  replaces its complete member intent. Repositories removed by an accepted
  revision become UNCONFIGURED; removal does not invent an explicit
  non-participation decision.
- `deactivate` compare-and-sets an existing instance and makes all of its
  members EXCLUDED.
- `exclude` records explicit non-participation for one repository that is not a
  member of an ACTIVE instance.

Activation/revision accepts only a candidate that would return
`activation_ready=true` under the corresponding action-aware candidate
selector: member identity/uniqueness, declaration sources, document placement
identity, governing edges, repository bindings and foundational coverage
under FD-86 must validate. A failed candidate changes no durable state. One
repository may not be ACTIVE in another Functional Pyramid instance.

Participation is whole-repository; there is no member coverage mode or member
functional boundary. `activation_ready` requires foundational totality under
FD-86, not a local P0 declaration per nested member. Absent layers other than
missing required foundational coverage do not change readiness or health.
Authority content/status currency is evaluated separately by authority support.
Activation and revision atomically retain the complete validated declaration
facts with their version and source identities, excluding canonical document
content. Only acceptance changes effective declarations. Changes to working
declaration files are candidate inputs. Explicit health checks report source
drift separately from route selection. Member availability, registered roots,
document availability and authority support remain live. A route checks
whether the exact eligible document can be opened without consuming bytes.
Binary classification and read-time content errors belong to evidence checks.

The accepted result is `FunctionalPyramidRecorded`, carrying the receipt,
accepted action/identity/version, exact per-repository durable participation effects,
`dependent_effects: tuple[ChangedSurface, ...]`, and
`reestablishment_contexts: tuple[InvestigationContextRef, ...]`. The dependent
effects use the same canonical affected-surface/conclusion projection as
`reconsider`; no Functional-Pyramid-specific duplicate shape exists. Exactly one
repository-bound re-establishment context is returned for each repository with
an actionable dependent effect. Candidate findings remain owned by
`FunctionalPyramidCandidate`; a successful write has already revalidated
`activation_ready=true` and does not duplicate empty validation projections.

ACTIVATE/REVISE carry the live pyramid identity/resulting version. DEACTIVATE
retains the affected pyramid identity and the deactivated version in the
acceptance/receipt for audit even though no live instance remains. EXCLUDE carries
no pyramid identity/version. ACTIVATE/REVISE/DEACTIVATE derive semantic dependent
effects from the participation/route change before the acceptance transaction is
committed; EXCLUDE has no active-instance route effects. The immutable receipt
retains the accepted durable participation effects and
the AcceptedDependencyEffects set (exact surface, revision ref and cause
facts). Its audit exposes those facts. A
replay never changes or expands the accepted set; the live projection uses
only those refs and original per-revision reasons. No-longer-actionable refs occupy their original position as
EffectDisposition, not silently erased. Fresh contexts are
issued only for effects actionable now. It is receipted/replay-safe under L4. The server
derives the pyramid identity on first activation; callers never choose a stable
internal identity.

**Surface declaration.** A declared surface (`SERVICE`, `DOMAIN`) carries a
stable name, a boundary, and an optional parent; its identity is the declared
name, so the boundary may evolve without losing its understanding. A path
surface (`FILE`, `SYMBOL`) needs no declaration: it is identified by the path or
canonical locator and is created on first reference.

`record(kind="surface", action="create")` declares a service or domain with a
boundary and optional parent. `action="update"` requires
`expected_boundary_version` and advances exactly one boundary version. A
declared surface must exist before an understanding is recorded against it;
the service never auto-declares a surface from an understanding. The result is
`SurfaceDeclared` with accepted surface identity/boundary version, action, receipt
selector and committed time. Surface writes use ordinary repository-scoped
request receipt/CAS without investigation context. An identical retry returns
the originally accepted boundary even after later updates.

A parent must be an existing declared surface in the same repository;
self-parent and cycles are rejected. A `create` with a changed boundary under an
existing version is a `Rejected` conflict; an `update` with a stale
`expected_boundary_version` is a `Rejected` naming the current boundary version,
not `Unavailable`. *(A2, A8, L4)*

**Understanding request** carries one conclusion, the evidence that supports it,
the question or the context that binds the target, the surface or the scope
that derives it, and any gaps. A create names exactly one evidence mode —
`locator`, `observation_id`, or non-empty `support` — where `support` is the
complete caller-supplied dependency set the agent already holds. Server-derived
normative governance dependencies are added independently under F11/L12. A locator may
accompany explicit support as the carried code scope, but an observation id may
not: it would be ignored by the dependency set. A create's scope is supplied or
derived independently of its evidence mode, from explicit `scope_paths`, the
bound context, or a single carried path; a multi-file conclusion names its
owning surface and supplies its scope, or uses a context that binds that scope.
An update carries the expected
version and the action set instead. A create is one conclusion; a second
conclusion is a second request. *(F5, F7, L7)*

A create may supply the admitting `context` reference. A persisted question-origin
context binds the target; supplying `question` or non-empty `scope_paths` as well
is a Rejected conflict, not an override. New explicit ask admission is evidence-only:
its context does not supply the semantic question or independently determine an
owner. Such creates supply question and semantic scope through the declared
direct inputs. Without a supplied context, Span derives its operational context
from those inputs and complete support requirements. *(F7, L7)*

A create may also omit `surface`. Span derives it from the scope the request
already carries: the question context's bound scope when a context is supplied,
otherwise the effective scope derived from `scope_paths`, a direct locator, or
an explicit FILE surface. If the carried scope names more than one
path, the create is `Rejected` with the candidate surfaces. When the agent does
supply a surface, every semantic member must agree with that owner; a mismatch
is `Rejected`. FILE/SYMBOL agreement follows path-surface membership (FD-5),
not the presence of just one matching member.
*(F7, L7)*

Semantic scope describes what the conclusion is about; support identifies what
established it. Multiple support files do not create additional owning surfaces.

For `assertion_nature=NORMATIVE` in an ACTIVE Functional Pyramid member, the
caller's support is not the complete governance dependency set. Span resolves
the effective semantic scope through the Functional Pyramid and derives one
route support dependency plus authority support for every applicable canonical
document. The caller cannot suppress, replace or narrow those server-derived
governance dependencies.

An unresolved route or presently unsupported applicable authority is **not an
input rejection merely because it is non-current governance**. If the semantic
record request is otherwise valid, Span retains the new/revised conclusion and
returns its live qualification as `UNVERIFIABLE` or
`REASSESSMENT_REQUIRED` under the owning support rules. F2 then prevents that
revision from appearing as CURRENT Answer content. Structural request defects,
invalid evidence/context, stale semantic CAS and other ordinary recording
violations remain rejections. Explicit caller support may still include
additional empirical, premise, discovery or external authority dependencies that
are not substitutes for the derived route.

For `DESCRIPTIVE` conclusions, Functional Pyramid state is returned as
orientation but is not automatically a support dependency. An investigator may
still cite explicit authority where the descriptive conclusion genuinely
depends on it.

Span has exactly two assertion natures: `DESCRIPTIVE` and `NORMATIVE`. A
conformance judgment is represented as a NORMATIVE conclusion; there is no third
`CONFORMANCE` assertion nature. Consequently every conformance judgment in an
ACTIVE Functional Pyramid repository receives the same server-derived
route/authority support as any other NORMATIVE conclusion.

The effective semantic scope is a complete `EvidenceScope`: paths, exact evidence
references, or an empty scope denoting the whole repository. A supplied
SERVICE/DOMAIN must already exist and contain the complete semantic scope.

**Recording contexts.** A supplied context retains its complete issued scope.
New source evidence may be admitted inside it; a newly cited discovery boundary
must be wholly contained by it. Evidence membership may grow, but scope never
widens. A supplied `context` is the bound reference defined in §4.1; the
context-bound branch forbids a separate repository override. Direct-evidence
branches carry their repository explicitly. The same alternatives apply to
verification, update and challenge inputs that use admitted observations.
When investigation expands, omit `context` and provide direct
scope/evidence. Span derives an evidence-only operational context sufficient for
all required evidence, including repository-wide discovery when cited. This
operational scope never replaces the semantic scope of an understanding.
Admitted evidence references and observation IDs remain context-bound; supply
the admitting context or express dependencies through direct evidence.

**Request identity.** Every write and explicit source-admission request carries
the caller's request identity. Retained receipt resolution precedes context
issuance, evidence admission, and command construction. Ordinary semantic,
verification, surface and challenge recording use the existing
`repository_id + request_id` namespace. Functional Pyramid recording uses the
distinct installation-level Functional Pyramid namespace because one write may
atomically change several repositories and no member is an artificial owner.

Within either namespace, the same request identity with the same canonical
content is a replay; the same identity with different content is a conflict; a
new identity with identical content is a new intentional act.
Across a grammar upgrade, retained accepted ordinary receipts remain retrievable
by their original repository/request identity and Functional Pyramid receipts by
their original `FunctionalPyramidReceiptSelector{request_id}` for their promised
retention period. A new
grammar does not authorize translating a historical write into another write or
blindly repeating it. Recover the accepted outcome first; old input acceptance
and immutable history retrieval are different promises.

| Action | Meaning |
| --- | --- |
| `add` | add a conclusion lineage while retaining the rest of the membership |
| `confirm` | the same conclusions still hold after substantive reassessment |
| `correct` | a conclusion's content changes; a new revision is created |
| `replace` | one conclusion is superseded by another |
| `withdraw` | a conclusion is retracted, with its basis |
| `curate` | accept the exact current semantic revision for shared reuse, with non-empty reviewer reasoning; semantic content and support are unchanged |

Update actions are compact deltas, not full conclusion snapshots.
The caller supplies semantic intent and evidence it already holds; Span derives
new conclusion lineage identities and all mechanical bookkeeping. `add` carries
`conclusion`; `confirm`, `correct`, `replace`, and `withdraw` carry the existing
`conclusion_id` returned by Span. `correct` also carries `conclusion`;
`replace` carries `conclusion` and `reason`; `withdraw` carries `reason`. No
action accepts a caller-created new lineage identity, and `replace` has no
`new_conclusion_id`. Every action that supplies evidence names exactly one
evidence mode: `locator`, `observation_id`, or non-empty `support`; `withdraw`
may supply one or none. Span derives the old revision identity, any unchanged
assertion nature or scope, the mechanical basis, and the submission digest.
`expected_version` stays mandatory and compare-and-set. *(F5, F7, F13, L4, L7)*

**Curation.** A `curate` action supplies one or more
`CurateConclusion{conclusion_id, reasoning}` values. Span resolves each exact
current revision from the expected understanding version, evaluates its required
support and applicable challenges under FD-97. Reject a non-current or directly
disputed target with its exact identity and required re-establishment or
settlement action; curation is a separate subsequent review. Span then records one immutable
curation disposition per exact revision. The action does not change statement,
assertion nature, semantic scope, support or Functional Pyramid state. It
advances the understanding version so history shows when each exact semantic
revision became eligible for shared reuse.

Create, add, correct and replace produce CAPTURED semantic revisions. A
support-only confirm of semantically unchanged meaning preserves prior curation
when the confirmed predecessor was CURATED; confirm of a CAPTURED revision
remains CAPTURED. Withdrawal is never reusable. If curation review finds the
meaning wrong, incomplete, duplicated or wrongly scoped, the reviewer uses the
existing challenge/correct/replace/withdraw lifecycle first and curates only the
resulting stable revision. Curation is reviewer judgment, not support evidence,
authority or semantic truth certification. *(A10, F2, F5, F13)*

**Challenge dispositions.** An understanding update may settle a named challenge
in the same atomic `record`. An unresolved disposition carries exactly
`challenge_id`, `expected_challenge_revision`, `remaining_question`, and
`basis`. A resolved disposition carries exactly `challenge_id`,
`expected_challenge_revision`, `reasoning`, optional `target_conclusion_ids`,
and optional `evidence_refs`. `target_conclusion_ids` are semantic lineage
identities already returned by Span; they never contain a version or revision.
When omitted, the targets are the challenge's original target lineages.
When supplied, the set must equal those original lineage identities: neither a
subset nor an unrelated or substitute lineage settles the challenge. A resolved
disposition accounts for every original target by its resulting current member
or explicit accepted replacement/withdrawal relationship (FD-37); otherwise
reject invalid input or report unavailable required history, never resolve the
challenge on partial evidence. Partial investigation uses the existing
unresolved disposition. Span derives the resulting understanding/version and
exact resulting revision references, classifying withdrawal under `withdrawn`
and supported resulting members under `conclusions`. The reviewer supplies
settlement reasoning; Span verifies identity coverage, not semantic truth.
A caller never predicts an identity, version or revision created by the update.

`evidence_refs` are optional opaque evidence handles already admitted in the
recording context. New source evidence that supports the resulting conclusion is
supplied through that conclusion action's ordinary evidence mode and therefore
participates in the context-free recording path; the resolved disposition may
omit `evidence_refs` in that case. Evidence used only for disposition reasoning
must already be admitted in the supplied context. There is no portable evidence
handle and no separate disposition-admission operation. Challenge settlement,
conclusion effects, and the receipt commit atomically; any invalid target,
challenge revision, or evidence membership rejects the whole write. *(F5, F7,
L4, L7)*

A first version is not an action. It is the flat create
(`conclusion`, one of `locator`, `observation_id`, or `support`, and the target)
stated above. The caller does not supply a conclusion identity; Span derives the
first lineage identity. *(F7, L7)*

**Structural grammar.** Kind/action selection, field presence, evidence-mode
exclusion and syntactic target/scope inputs have one canonical typed declaration
used by decoding and advertised schema projection. Null, omitted, empty and
unknown fields have the same meaning at both boundaries. Stateful context origin,
liveness/membership, surface containment and version checks remain with their
canonical runtime owners. Conflicting structural inputs are rejected before
admission, with all independently determinable conflicts and corrective fields;
validation never continues source work merely to collect more errors.

Omission is not deletion. Withdrawal is explicit, and history is preserved.

Evidence arrives in whichever form the agent already has it:

- locators and ranges it just read — Span re-reads and fingerprints them, or
- the bound `context` from explicit ask admission or a challenge — Span reuses
  its admitted evidence. Pure obtain/change analysis never implies admission.

Discovery support follows the same rule: the agent declares the boundary it
inspected and Span derives the observation, or it supplies a discovery
observation from a preceding answer. There is no separate discovery admission
call.

**Verification scope.** A recorded run applies to the selected semantic scope **within** its declared
scope. Routine Answer returns a relevant set per distinct applicable declared scope,
description, command, scenario and environment-limitation group. Include
latest recorded run(s) and latest still-CURRENT run(s) of each distinct
outcome, with all ties and explicit live qualification. A later stale or
unavailable PASS must not hide a still-supported FAIL. Remaining runs are
recoverable as the final verification_history collection through the same
Answer continuation (absent when nothing remains); history never masquerades
as current verification.
FD-28 determines selection and ordering. A narrow run does not verify a broader
service or unrelated question.
Record the run against the surface it actually verifies. A run requires
at least one observation or evidence item; both may coexist. Observations require
their admitting context. Direct evidence may be newly admitted inside a supplied
context, or recorded without one against explicit run scope/evidence. *(A8, F4)*

There is no separate evidence-admission call. This is F7's test: recording
requires nothing the agent does not already hold.

**The agent receives** exactly one of `UnderstandingRecorded`,
`VerificationRecorded`, `SurfaceDeclared`, `FunctionalPyramidRecorded`,
`AcceptedDetailUnavailable`, `Rejected` or `Unavailable`. Accepted outcomes remain accepted when live
qualification or further delivery fails, including an unexpected defect after
known durable commitment. The minimum accepted-detail handoff below carries
that fact; internal diagnostics are not returned. Rejection names the exact
offending identity, typed cause, current version/boundary version when
applicable and public corrective action, never raw diagnostic text.

**Compact public acceptance and exact detail.** Exact operation-specific
fields, plus result-page fields for variable collections:

| Result | Exact public fields |
| --- | --- |
| `UnderstandingRecorded` | `receipt_selector: ReceiptRetrievalSelector`, `committed_at: datetime`, `understanding_id: UnderstandingId`, `version: UnderstandingVersionNumber`, `surface: SurfaceKey`, `revision_effects: tuple[RecordedRevisionEffect, ...]`, `challenge_dispositions: tuple[AcceptedChallengeDisposition, ...]`, `dependent_effects: tuple[ChangedSurface, ...]`, `reestablishment_contexts: tuple[InvestigationContextRef, ...]` |
| `VerificationRecorded` | `receipt_selector: ReceiptRetrievalSelector`, `committed_at: datetime`, `run_id: VerificationRunId`, `command: str \| None`, `scenario: str \| None`, `outcome: VerificationOutcome`, `qualification: VerificationQualification \| SupportUnavailable` |
| `SurfaceDeclared` | `receipt_selector: ReceiptRetrievalSelector`, `committed_at: datetime`, `action: create \| update`, `surface: SurfaceKey`, `boundary_version: int` |
| `FunctionalPyramidRecorded` | `receipt_selector: FunctionalPyramidReceiptSelector`, `committed_at: datetime`, `action: ACTIVATE \| REVISE \| DEACTIVATE \| EXCLUDE`, `pyramid_id: FunctionalPyramidId \| None`, `version: FunctionalPyramidVersion \| None`, `participation_effects: tuple[FunctionalPyramidParticipationEffect, ...]`, `dependent_effects: tuple[ChangedSurface, ...]`, `reestablishment_contexts: tuple[InvestigationContextRef, ...]` |

`AcceptedRevisionEffect` is the immutable fact: `ref: ConclusionRevisionRef`,
`action: CREATE | ADD | CONFIRM | CORRECT | REPLACE | WITHDRAW | CURATE`,
`changed: bool` (false only for accepted no-op confirmation),
`maturity: CurationState | None` (absent for withdrawal), and
`replaced_ref: ConclusionRevisionRef | None` (required only for REPLACE).
`RecordedRevisionEffect` carries `effect: AcceptedRevisionEffect` and
`qualification: SupportQualification | SupportUnavailable | None` (absent
for withdrawal).
Maturity is at the accepted understanding version, independent of live support.
The receipt retains exact accepted action/ref facts including no-op confirmation;
gap-only/disposition-only updates have no revision effect. Unchanged membership
is not an effect. The dependent set names other affected revisions using §4.3 shared effect
projection, with owner/version, causes, support and context; no follow-up
namespace reconstruction. Owner-wide status and full membership are not
acceptance content.

`AcceptedChallengeDisposition` is the closed public disposition result:
UNRESOLVED carries `challenge_id: ChallengeId` and the complete existing
`UnresolvedChallengeRecord`; RESOLVED carries `challenge_id`,
`decision: ChallengeDispositionDecision` (exact challenge_revision and
recorded_at), and `resolution: ChallengeResolutionView`.
`ChallengeResolutionView` carries `facts: ChallengeResolutionFacts`
(reasoning, resulting_understanding_id, resulting_version) and independently
pageable `conclusions: tuple[ConclusionRevisionRef, ...]`, `withdrawn:
tuple[ConclusionRevisionRef, ...]`, `evidence: tuple[EvidenceRef, ...]`.
The discriminator states the accepted disposition. The complete recorded
facts are those of the exact accepted challenge revision, not later state.

**Public qualification and audit basis.** Preserve the one support evaluator.
`SupportQualification` contains `state: SupportState`, `observed_at: datetime`,
`reason: str`, `limitations: tuple[str, ...]`,
`findings: tuple[SupportFinding, ...]`. `SupportFinding` contains
`basis: SupportBasis`, non-CURRENT `state: SupportState`, public `reason: str`.
`SupportBasis` is a closed semantic union:
SOURCE with `evidence: EvidenceRef`, `observation_id: SourceObservationId`,
`ranges: tuple[SourceRange, ...]`; DISCOVERY with `scope: EvidenceScope`;
AUTHORITY with `evidence: EvidenceRef`; PREMISE with
`ref: ConclusionRevisionRef`; GOVERNANCE with `pyramid_id: FunctionalPyramidId`,
`scope: EvidenceScope`. An UNAVAILABLE basis carries the semantic kind,
public reason and recovery if recorded coordinates cannot be recovered.
Never serialize AuthorityBinding, private dependency union, route identity,
discovery fingerprint or evaluator diagnostics. All non-current findings are
recoverable. The same projection describes all retained dependencies in exact audit,
without another evaluator or stored support representation. SOURCE empty
ranges mean whole file. DISCOVERY additionally names repository_id and
captured_at; SOURCE also names captured_at and whole_file, preserving the
actual observation boundary. AUTHORITY carries recorded authority_kind,
status, applicability (existing AuthorityApplicability) and declared_precedence
(existing DeclaredPrecedence or absent). These are semantic facts, not a raw
AuthorityBinding or private evaluator. GOVERNANCE includes repository_id;
PREMISE identifies the exact canonical revision. Discovery membership and
route fingerprints are private. UNAVAILABLE includes exact public reference
when known; never invent one.

`ObservationQualification` carries `observation_id` and `evaluation: SupportQualification`.
`VerificationQualification` carries `state`, `observed_at`, `limitations`,
`observations: tuple[ObservationQualification, ...]`.
`VerificationView` carries `facts: VerificationRunFacts` (run_id,
repository_id, scope: VerificationScope, command, scenario, outcome,
observed_at, observer, provenance), `observations: tuple[SourceObservationId, ...]`,
`environment_limitations: tuple[str, ...]` and `qualification:
VerificationQualification | SupportUnavailable | None`. Qualification is
absent only for exact immutable receipt audit; routine verification always
has its live qualification or explicit unavailability. The observation and
environment-limitation collections are independently pageable. These are
exact recorded execution facts, not a partially populated VerificationRun.
Do not duplicate run facts inside qualification. `ConclusionView` carries
exact ref, statement, assertion nature, scope, evidence and support; F2
eligibility is implicit. Missing evaluation is SupportUnavailable,
not a manufactured verdict.

**Historical snapshot.** `RetrievedUnderstanding` carries repository and
surface, understanding_id, selected version, question, scope, selected
version created_at/provenance, previous_version, surface_boundary_version,
gaps, `conclusions: tuple[AuditConclusion, ...]`, `challenges: tuple[ChallengeView, ...]`,
`curations: tuple[CurationDisposition, ...]` and result-page fields.
`AuditConclusion` carries exact revision ref, originating_version, and a
closed supported/withdrawn content union: supported statement, nature, scope
and evidence, or withdrawal reason. Both carry complete projected
`basis: tuple[SupportBasis, ...]`; supported carries maturity at the selected
version and live qualification or SupportUnavailable. Withdrawal has neither
reusable maturity nor live support verdict. Retain the existing semantic derivation facts `derivation: DerivationKind`,
`summary: str` and `input_refs: tuple[ClaimRef | RelationshipRef | EvidenceRef, ...]`
from SemanticBasis for supported and withdrawn revisions. Reuse canonical
semantic types; no private stored revision/dependency carrier. Retain version
and revision provenance, exact predecessor/version membership and recorded
support facts; never reconstruct them from live state. Include only
challenges targeting the selected version, explicitly presenting their current
state and disposition history as live history, not state at the selected
version. `ChallengeView` carries `facts: ChallengeFacts` (challenge_id,
understanding_id, target_version, reason, provenance, challenge_revision,
state, created_at), exact `target_conclusions: tuple[ConclusionRevisionRef, ...]`,
`evidence: tuple[EvidenceRef, ...]`, `dispositions: tuple[AcceptedChallengeDisposition, ...]`
and `resolution: ChallengeResolutionView | None`. The latter is present for
recorded RESOLVED state only when its exact resolution is not already present
as a matching disposition in the retained history; otherwise the exact
current challenge_revision selects that disposition. Historical missing
history remains explicit and the existing resolution is preserved, never
fabricated. Only collections declared pageable in §4.1 are paged; other facts
stay with their parent and are never turned into parallel inventories. Retain
separately recorded facts where they differ rather than infer correction. Curations are applicable
as of that version, never later dispositions attached retroactively. Live
qualification does not rewrite the snapshot.

**Receipt audit.** Returned receipt selectors retain their public discriminator
and can be supplied unchanged as the selector of an `ask` request.
`RetrievedReceipt` carries receipt_selector, committed_at,
a closed accepted-effect branch and result-page fields: understanding
ID/version, `revision_effects: tuple[AcceptedRevisionEffect, ...]` (no live
qualification), accepted challenge dispositions and AcceptedDependencyEffects;
`verification_runs: tuple[VerificationView, ...]` exactly named by the
receipt, qualification absent; surface action and accepted boundary; or accepted
challenge opening identity and target refs. Use the existing canonical accepted
facts, not raw RecordReceipt. A usable context reference may accompany challenge
opening handoff. Private digest, recording identity internals, context binding
digest and replay expiry are not public audit requirements. Missing referenced
history is explicit unavailability; no fabricated or empty success. Receipt
lookup never re-executes the operation. Functional Pyramid receipt follows §4.1.
For migrated acceptance where exact detail was not retained,
`HistoricalAcceptanceDetailUnavailable` is an explicit accepted-effect
alternative (never an empty successful effect set). It carries exactly
`understanding_versions: tuple[UnderstandingVersionRef, ...]`, where
UnderstandingVersionRef is exactly `{understanding_id: UnderstandingId,
version: UnderstandingVersionNumber}` (paired accepted facts), `verification_run_ids: tuple[VerificationRunId, ...]`,
`challenge_ids: tuple[ChallengeId, ...]`, `dependent_effect_refs: tuple[ConclusionRevisionRef, ...]`,
`reason: str`, `recovery: str`. For a historical Functional Pyramid receipt,
retain its exact action/identity/version/member/participation facts; only
unretained dependent cause detail uses this alternative. For accepted writes whose required detail cannot be delivered (including an
original retry), return the existing `AcceptedDetailUnavailable` result in
record/reconsider unions, with exactly `receipt_selector:
ReceiptRetrievalSelector | FunctionalPyramidReceiptSelector`, `committed_at:
datetime`, `reason: str`, `recovery: str`. Both strings are nonempty fixed
public messages derived from the closed failure categories, never diagnostics
or a duplicate of the receipt selector. Reason distinguishes temporarily unavailable
delivery from historical detail not retained; recovery names the exact receipt
obtain or an actual blocker. The receipt's historical-detail alternative stays
in exact receipt audit only. A new committed write has exact retained facts;
projection/encoding failure never manufactures historical loss. This minimum
accepted envelope contains no detail collection or live qualification and
requires no reconstruction of the failed projection. It asserts acceptance,
not completion or rejection; never replay a new write. Exact receipt recovery
is available for its retention period.
All exact audit collections remain recoverable; neither audit becomes Answer.

### 4.3 `reconsider` — re-align

```text
reconsider(changed_scope, since?)
reconsider(challenge, understanding_ref, conclusions, reason, evidence)
```

**`changed_scope`** takes the paths the agent just edited, or exact surfaces.
It is an after-edit operation, not a before-edit planning call. Before editing,
use `ask` for current understanding. The result includes every surface that must
be re-examined or repaired, and says why it appears:

- every surface whose boundary contains the change — **containment**;
- every surface that owns a conclusion with direct source, discovery,
  authority or Functional Pyramid route support loss — **direct**;
- every surface that owns a conclusion with indirect support loss, including a
  surface whose boundary does not contain the change — **indirect**.

Discovery dependents are part of the direct set: a changed path maps to every
discovery observation whose scope contains it, and the conclusions supported by
those observations are included before the premise walk.

Functional Pyramid dependents are likewise part of the direct set. A change to an
accepted placement or document declaration, canonical authority source,
accepted status, governing edge, member availability or active pyramid
membership causes Span to re-resolve the affected route dependencies. The walk
uses the complete Functional Pyramid instance, so a governance change in one
repository may directly affect normative understanding owned by another member
repository. A changed route or authority is reported as direct support loss for
the normative conclusions that depended on it; premise propagation remains
indirect. Implementation source need not change for governance-driven
reassessment to be required. The result groups affected surfaces by their owning
repository while preserving one change analysis; the caller is not required to
predict cross-repository dependents.

For each included surface:

- the affected conclusions, each with its own support state,
- the checked differences,
- the dependency effects, including descendant effects,
- the current evidence,
- the reason or reasons it appears,
- and exact update coordinates/source references for re-establishment.

A surface can appear for more than one reason, and the reasons are never
collapsed into one "stale" set. Reasons mean **considered**, not stale: a
conclusion may be included because its surface was considered and still be
`CURRENT`. Only `REASSESSMENT_REQUIRED` and `UNVERIFIABLE` mean actual loss and
require re-establishment. Inclusion is not limited to containment: as F4
requires, a conclusion in one surface can depend on a conclusion in another, and
its owning surface must appear even when the changed file is outside its
boundary.

When `since` is absent, the comparison is present source against each recorded
observation's identity. That is the default and needs no caller input.
Change-scope reconsider requires no caller request identity, but F4 requires
bounded re-establishment context for every affected repository. Span therefore
returns `reestablishment_contexts: tuple[InvestigationContextRef, ...]` with
exactly one live context for each repository that owns at least one actionable
affected conclusion. The context's existing `repository_id` is the mapping key;
the tuple is deterministically ordered by repository identity. A single-repository
change remains the degenerate one-context case. No multi-repository investigation
context is introduced.

Repeating the same changed paths is a new read and must return current change
analysis with fresh usable per-repository contexts even when prior contexts have
expired; this does not renew or lengthen those prior contexts.
Re-establishment in each repository may use that repository's returned context
with the returned update version, or use direct evidence when the investigation
no longer fits that context.

**`challenge`** raises an explicit dispute and returns the prior answer, the
evidence, and a context. Challenges are raised here and settled through `record`
with named dispositions. They never settle implicitly, and a matching
fingerprint never settles one.
The context is the canonical bound reference from §4.1. Challenge is a write
with stable request identity; a supplied context determines routing, without an
independent repository override. Direct challenge evidence derives its context
internally. This write branch is distinct from pure change-scope reconsider.

Results are a closed union: `Changed`, `Challenged`, `AcceptedDetailUnavailable`,
`Rejected`, `Unavailable`.
Changed is emitted only after complete traversal; interrupted discovery returns
Unavailable with the exact original changed-scope retry action, no partial
success or actionable subset. An interrupted precommit write commits nothing.
`Changed` is keyed by surface; each entry carries its reasons (`containment`,
`direct`, `indirect`) and its affected conclusions with per-conclusion support
state. The result also carries the bounded
`reestablishment_contexts: tuple[InvestigationContextRef, ...]` required by
F4, exactly one for each repository with actionable affected conclusions. Each affected conclusion carries the understanding's
current `expected_version`, so a continuation into `record` needs no
intervening `ask`; only a conclusion in current membership is returned as
actionable, while historical revisions remain traversable as dependencies.
`AcceptedDependencyEffect` carries `surface: SurfaceKey`, `ref:
ConclusionRevisionRef`, `reasons: tuple[ChangeReason, ...]` (nonempty exact
per-revision causes). This immutable coordinate is shared by accepted receipts
and completed selection binding. `ChangedSurface` carries `surface: SurfaceKey`, aggregate
`reasons: tuple[ChangeReason, ...]`, and `conclusions: tuple[ChangedConclusion |
EffectDisposition, ...]`. `ChangedConclusion` carries `ref: ConclusionRevisionRef`,
`expected_version: UnderstandingVersionNumber`, own `reasons`, and
`support: SupportQualification | SupportUnavailable`. `EffectDisposition`
carries `ref: ConclusionRevisionRef`, own `reasons`,
`state: CURRENT | SUPERSEDED | WITHDRAWN | UNAVAILABLE`,
`reason: str`, `recovery: str | None` (required for UNAVAILABLE), and
`support: SupportQualification | None` (required and CURRENT for CURRENT,
otherwise absent). No manufactured support verdict. Both variants use the
same pinned affected_conclusions position and owning surface. A pinned ref remains actionable if it is still
current membership and support is non-current or unavailable; return the
ordinary ChangedConclusion with version/context when obtainable. If exact
owner/version cannot be established, report UNAVAILABLE disposition; it
remains an obligation, not a discharged one. CURRENT/SUPERSEDED/WITHDRAWN are no-longer-actionable states only when
verified. SUPERSEDED requires an evidenced accepted successor/disposition;
if successor support is non-current or cannot be established, UNAVAILABLE
names exact current target/recovery and remains outstanding. `Changed`
carries result-page fields. Initial complete analysis can include CURRENT
considered conclusions; replay/continuation retains one entry per pinned ref.
A context is issued once per actionable repository for the bound evaluation;
any page with actionable refs for that owner carries the same usable handle.
Do not repeat the whole installation's context list on each page. If context
expires, recover the pinned affected selection with a fresh usable context
for still-actionable refs, not a newly guessed effect set.
`Challenged` carries `receipt_selector: ReceiptRetrievalSelector`,
`committed_at: datetime`, `challenge: ChallengeView` at accepted opening,
derived context, and
`prior_conclusions: tuple[AuditConclusion, ...]` for exactly the disputed refs,
plus result-page fields. Prior content and basis are retained facts; live
qualification is labeled as such. Opening identity/context remain recoverable
via receipt; challenges settle through record with named dispositions.


## 5. The internal boundary

**Public result boundary (F6–F8, L1–L17).** Each request branch returns the
minimum sufficient semantic outcome of its consumer intent: exact subject,
requested content or accepted decision, applicable qualification, material
limitations, necessary evidence and outstanding obligations, with usable public
references for subsequent actions. Do not return unrelated scope or history,
duplicate facts, or require the caller to reconstruct an outcome Span owns.
The boundary is transitive through nested carriers, unions and failure text.
Audit retrieval preserves exact retained semantic content and evidence; it does
not grant access to private dependency/resolution, persistence, identity
construction or diagnostic representations. Opaque handles and evidence
identity may be public where required by a supported consumer action or audit.
Delivery limits do not change semantic truth or erase obligations (FD-54–57).

**Administrative boundary (F1, F5, F10–F12, L4).** Installation, upgrade,
repair, recovery and removal may mutate only artifacts authorized for the
selected installation and established as within its administrative ownership.
Repository-owned canonical authority and classification are inputs, including
ordinary registered authority and previously accepted governance; administrative
operations never change those inputs. The operator selects integration scope
and intended installation; a host or product name, marker, or incidental
filesystem presence is not authorization to replace another installation.
An affected ownership conflict or unavailable required evidence is a named
blocker. Observational verification never writes. Administrative outcomes
distinguish completed requested effects, accepted participation, operational
verification, outstanding recovery/semantic obligations and native host
reachability. Disabled integration is not failed integration; actual failure
of a requested effect is not completion. No administration implicitly changes
participation or discards required recovery evidence.

Everything in this table exists. None of it is the agent's job. The right-hand
column is the law that forces it inward.

| Internal | Why it is not public |
| --- | --- |
| Context issuance mechanics | Span owns issuance keys, origin and binding; when continuation/re-establishment needs context, the agent receives only the opaque `InvestigationContextRef` (F7) |
| Evidence admission | a step inside `ask`/`record`/`reconsider`, not a task (F7) |
| Observation identity generation | derived by Span from source; any returned observation identifier is only an opaque contract handle (A5, F7) |
| Submission identity | derived from the caller's request identity and content; receipts make retry safe (A2, F7) |
| Support evaluation | an attribute of every returned answer (F2, F6) |
| Surface status computation | an attribute of every returned answer (F9) |
| Retrieval by reference | no separate operation; exact snapshots and receipts fold into `ask`, and context inspection remains internal/admin (F6) |
| Exact understanding membership and surface document view | inside `ask` (F6) |
| Challenge persistence | `reconsider` raises; `record` settles (F5, F6) |
| Status, digest, notices | host-surface notices use the same computation; answer safety remains server-owned (A4, F6) |
| Functional Pyramid declaration discovery and route resolution | deterministic server-owned orientation/support, folded into `ask`/`record`/`reconsider` rather than an agent bookkeeping operation (F6, F11) |
| Functional Pyramid candidate validation and graph identity | server-owned checks over explicit repository-owned declaration references; the agent supplies intended membership and declaration intent but not derived identities or validity (F7, F12) |
| Functional route dependency derivation for normative conclusions | server-owned because allowing the caller to omit an applicable governing document would make support unsound (F7, F11) |
| Store migration | explicit offline administration (A2) |

Internal does not mean unimportant. It means **not the agent's work**. An API
that promotes any of these to an operation has charged the agent for Span's
bookkeeping, which is the specific failure this layer exists to prevent.

## 6. Contract laws

| Law | Statement | From |
| --- | --- | --- |
| **L1** | Every `Answer` carries per-conclusion support, evidence, and status of its explicitly selected population. | F1, F2, F9 |
| **L2** | Unsupported, uncurated or directly disputed content is never in Answer `conclusions`; non-current content appears as history/stale references and current captured or disputed content appears as pending references/status. Unsettled premise disputes qualify dependent support without manufacturing evidence drift. | F2, F13, A7 |
| **L3** | Every `Gap` carries cause, status, changed evidence, missing items and public recovery; explicit evidence admission also carries its bound context and source outcomes. | F4, A8 |
| **L4** | Every write is atomic, receipted, retry-safe, and compare-and-set on update. | A2, A3 |
| **L5** | An operation accepts its declared inputs without an unrelated API preflight; this does not waive the agent lifecycle in §7. | F7, A8 |
| **L6** | Evidence identity is computed by Span from source, never accepted from a description. | A5 |
| **L7** | The agent supplies semantic or curation intent; Span derives identity, context and mechanical support qualification. Span never infers the curation judgment. | F5, F7, F13 |
| **L8** | The public operations are exactly `ask`, `record`, and `reconsider`. | F6 |
| **L9** | Obtain reports the explicitly selected population's status as a distribution, never a single stamp or a misleading wider scope. Write acceptance reports its own effects. | F9 |
| **L10** | `reconsider` returns every containing surface for a changed path, reports direct and premise-dependent support loss separately, and supplies the bounded re-establishment context F4 requires. | F4, F9 |
| **L11** | A surface's F2-eligible conclusions are readable as its shared documentation; captured-only or disputed revisions remain retained pending knowledge, not a second document artifact. | G2, G6, F2, F3, F13 |
| **L12** | For an ACTIVE repository, directory lookup and current surface obtain through `ask` return the applicable Functional Pyramid document branches or explicit operational unavailability. Normative understanding automatically depends on the route for its semantic scope and its applicable authorities. A semantically valid normative record whose derived governance support is non-current may be retained but is qualified non-current and never served as CURRENT Answer content. No separate authority operation exists. | G1, G3, G7, F2, F6, F7, F11 |
| **L13** | Functional Pyramid participation is explicit and versioned: registration alone means UNCONFIGURED; EXCLUDED is an explicit decision; ACTIVE belongs to exactly one instance at a time and covers the whole participating repository. Candidate readiness requires complete declared foundational coverage (FD-86). ACTIVE health is computed from present graph/member state and does not change durable participation. | G1, G4, G7, G8, F11, F12 |
| **L14** | Functional Pyramid candidate validation is pure and action-aware: activation validates a proposed member set; revision additionally validates target pyramid/version and removals. Activation/revision/deactivation/exclusion are atomic installation-scoped receipted `record` writes that revalidate repository-owned declarations, never use a member repository as an artificial receipt owner, and never copy canonical document content. Accepted activation/revision/deactivation writes also return the semantic dependent effects caused by their participation/route change through the same affected-conclusion projection used by `reconsider`. | G3, G6, G8, A2, A3, F1, F4, F7, F12 |
| **L15** | Governance change analysis crosses repository boundaries within the affected Functional Pyramid instance and returns every directly or indirectly affected retained conclusion without requiring the caller to predict dependent repositories. Every repository with actionable affected conclusions receives its own existing repository-bound re-establishment context; no cross-repository context carrier is invented. | G3, F4, F11, F12 |
| **L16** | Governed software work uses the same effective semantic scope for retained understanding and Functional Pyramid orientation; completion of work that makes a normative claim, including a conformance judgment, requires all affected governance/support dispositions to be current or an explicit named blocker. | G1, G3, G7, F2, F4, F11 |
| **L17** | Capture and curation are distinct. Semantic create/add/correct/replace retain CAPTURED revisions; a separate accepted curation disposition establishes revision-bound maturity; ordinary Answer eligibility follows F2. Curation never changes support or Functional Pyramid authority and never shares an atomic write with semantic mutation. | G2, A10, F2, F5, F7, F13 |

## 7. Lifecycle mapping

Span has two related lifecycles in Version 1.

1. **Functional Pyramid initialization/adoption** is new. It establishes or
   revises explicit pyramid participation and validates repository-owned
   governance declarations.
2. **Span runtime** is the existing obtain/retain/re-align lifecycle. Version 1
   does not replace it. Functional Pyramid orientation, support and change
   propagation are composed into its existing moments.

The public MCP surface remains `ask`, `record` and `reconsider`. Repository
installation/registration is administrative setup. Explicit Functional Pyramid
initialization composes that setup with the existing participation lifecycle;
it adds neither a public MCP operation nor a participation writer.

### 7.1 Functional Pyramid initialization/adoption lifecycle

**Governed initialization contract.** The repository supplies one valid
Functional Pyramid classification document per explicitly selected participating
repository and requests governed initialization. The complete selected member
set is explicit. The document is the Version-2 classification contract:
`declaring_repository_id`, `repository_id`, `document_ref`, `disposition`
and, for a `place` row, `layer`, `coverage`, `authority_kind`,
`authority_status`. Each coverage entry has `scope`, `excluded_subtrees`
and `governing_documents`. An `exclude` row carries `exclusion_reason`
and no placement/authority fields. The exact JSON grammar is TD §17.2.
`ROOT` is the sole P0 governing terminal; other entries name qualified
canonical governing documents. The repository user supplies only this
classification and explicit member intent, not derived declarations,
bindings, bootstrap or an additional MCP selector.

Span owns the complete mechanical journey, including installation, derivation,
provisioning, participation establishment and verification, within §5's
administrative boundary. Required owner preparation is reported before
establishment; the owner does not create derived metadata. Ordinary installation
without governed input does not activate participation. The same explicitly
requested governed initialization can revise an existing instance; it cannot
silently remove members, merge instances or infer participation from a file's
presence. The existing candidate and participation `record` owners remain the
sole validation/write path. Their canonical input and output contracts are
unchanged by administrative orchestration.

```mermaid
stateDiagram-v2
    [*] --> INPUT: explicit governed initialization
    INPUT --> BLOCKED: invalid or incomplete input
    INPUT --> ESTABLISH: validated input and explicit member intent
    ESTABLISH --> BLOCKED: operational or candidate failure
    ESTABLISH --> VERIFY: accepted activation/revision or identical applied state
    VERIFY --> BLOCKED: verification failure
    VERIFY --> REESTABLISH: actionable semantic effects
    VERIFY --> COMPLETE: verified required effects, ACTIVE + VALID, no outstanding obligations
    REESTABLISH --> COMPLETE: dispositions complete and verification holds
    REESTABLISH --> BLOCKED: unresolved semantic/operational obligation
```

| Phase | Responsibility | Output gate |
| --- | --- | --- |
| INPUT | Repository owner supplies the classification and requests initialization; Span validates the complete input and selected membership | Invalid, ambiguous or incomplete governance is reported to the owner; no inferred authority |
| ESTABLISH | Span composes its installation, derived-input provisioning, candidate validation and existing ACTIVATE/REVISE writer | Accepted receipt or verified identical state; rejection/unavailability is explicit |
| VERIFY | Span verifies exact applied identity/version/membership, live health, operational readiness, input provenance and requested integration effects under §5 | ACTIVE + VALID, verified required administrative effects and no outstanding operational failure; preserve accepted receipt if verification fails; separately report native reconnection still required |
| REESTABLISH | Span reports canonical dependent effects and contexts; agent performs only semantic investigation/disposition where required | No outstanding actionable effect, or explicit blocker; no automatic semantic judgments |
| COMPLETE | Requested administrative journey and required semantic handoff are complete | Native connection is independently observed; ordinary §7.2 runtime needs that connection. COMPLETE is a workflow outcome, not a participation state |

Explicit deactivation/exclusion remain existing lifecycle `record` actions,
with their ordinary dependent-effect obligations. Governance document edits
outside initialization remain subject to ordinary changed-scope reconsideration.

A failed validation never changes participation. Post-write VERIFY is exact
state/health verification, not sampling: candidate validation already owns graph
correctness and foundational totality, so no undefined "representative
route" set is part of the completion contract. Successful participation recording is also not by
itself initialization completion: ACTIVATE/REVISE/DEACTIVATE may return
actionable semantic dependent effects under F4/L14, and those returned effects
must be disposed through their supplied repository-bound contexts before the
initialization/revision/deactivation task is complete. No extra `reconsider`
call is required for the participation write itself because the write already
returns that canonical affected projection.

If verification/recovery requires another initialization attempt or a later
participation write, an earlier accepted write's immutable
accepted dependency coordinates remain outstanding until their verified
disposition is no longer actionable or has been re-established CURRENT. The installer retains the
accepted receipt identity for the agent's existing `FunctionalPyramidReceiptSelector`
handoff.
`ask(FunctionalPyramidReceiptSelector)` retrieves immutable accepted
dependency coordinates; it does not manufacture live contexts. When the agent
still has the original canonical write payload, replaying that same accepted
write re-evaluates only those refs and can issue a fresh live
`dependent_effects` projection/contexts. Otherwise the exact retained refs may
be re-established through ordinary direct-evidence recording, which does not
require the expired context. A later accepted pyramid write may add new effect
obligations but does not silently erase an earlier accepted effect identity.

At every MCP phase, `Rejected` means the submitted selector/write is invalid for
its declared contract and the agent follows the returned corrective action before
retrying; it is not a lifecycle success. `Unavailable` means the valid operation
could not be evaluated operationally and is a named blocker until that dependency
recovers. Neither result is silently converted into another state-machine edge. An accepted activation/revision does not certify document
content or semantic truth; it establishes only the explicit
membership/declaration graph. ACTIVE health is evaluated from current state:

- `VALID` — the active graph/member state is presently structurally evaluable;
- `DEGRADED` — an active member/declaration/relationship required for some
  graph evaluation is unavailable or structurally invalid.

A pre-Version-4 candidate declaration is rejected with public reason
`DECLARATION_INVALID` (internal `INVALID_DECLARATION_SOURCE`). An ACTIVE
member naming an unsupported declaration remains durably ACTIVE and structurally
DEGRADED until accepted current-format revision. FD-88B owns projection; no
runtime declaration translation or hidden participation write.

Health may change from VALID to DEGRADED and back as current source/member state
changes without any participation-state write. Per-scope
`RESOLVED | UNRESOLVED` remains separate again: an ACTIVE/DEGRADED pyramid may
still resolve unaffected routes. A directory without local declarations resolves through its applicable coverage;
an absent layer is reported by the view and does not itself make a route unresolved. A structural defect may
leave a returned route `UNRESOLVED`, but a participating directory never
receives an absence of governance.

The initialization skill guides the owner to the governed initialization entry
point and handles genuine input or semantic-effect obligations. It never
reconstructs the derived configuration or repeats the mechanical setup phases
as agent-managed MCP calls. Explicit lower-level lifecycle operations retain
their existing contracts for separately authorized participation changes.

### 7.2 Span runtime and curation lifecycle with Functional Pyramid integration

The working-agent runtime remains obtain/retain/re-align. Functional Pyramid
behavior is additive at those moments. Curation is a separate semantic-review
lane over retained captures, not another MCP operation and not a requirement
that the task-performing agent self-publish its own conclusion. No
`READY_TO_CHANGE`, `CLASSIFY_CHANGE`, `CURATE` tool or other new public
operation is introduced.

```mermaid
stateDiagram-v2
    [*] --> ORIENT

    ORIENT --> REUSE: current retained understanding is sufficient
    ORIENT --> INVESTIGATE: gap / non-current state / evidence needed
    ORIENT --> CONCLUDE: supported conclusion already established with held evidence
    ORIENT --> EDIT: current understanding is sufficient before external edit
    ORIENT --> DISPUTE: existing conclusion explicitly challenged

    INVESTIGATE --> CONCLUDE: supported new conclusion established
    INVESTIGATE --> REESTABLISH: investigation resolves returned non-current understanding
    INVESTIGATE --> EDIT: investigation supports external edit

    CONCLUDE --> COMPLETE: supported capture accepted + required qualification CURRENT
    CONCLUDE --> INVESTIGATE: accepted but required qualification non-current
    REUSE --> COMPLETE

    EDIT --> REALIGN: external edit then reconsider(changed_scope)
    REALIGN --> COMPLETE: no affected non-current disposition remains
    REALIGN --> REESTABLISH: affected understanding needs reassessment
    REALIGN --> INVESTIGATE: more evidence is required

    REESTABLISH --> COMPLETE: accepted + affected required dispositions CURRENT
    REESTABLISH --> INVESTIGATE: accepted but qualification/effects remain non-current

    DISPUTE --> REESTABLISH: reconsider(challenge) returns explicit context

    COMPLETE --> ORIENT: later start / resume / reuse / change
```

| Existing Span moment | Existing Span behavior preserved | Functional Pyramid addition |
| --- | --- | --- |
| Orient | `ask` returns current semantic Answer/Gap and surface status | for ACTIVE participation, the same call resolves the governing projection for the exact same effective semantic scope; UNCONFIGURED/EXCLUDED remain explicit participation results |
| Investigate | explicit evidence admission + source reading establishes empirical understanding | follow returned canonical owner references only when governing meaning is needed; governing prose stays at its source and is not copied into Span |
| Conclude | `record(kind="understanding")` retains agent-authored meaning as CAPTURED when semantic meaning is created or changed | a conformance judgment is NORMATIVE, and every NORMATIVE conclusion in an ACTIVE repository automatically receives route support and every applicable authority dependency; capture does not itself publish shared knowledge |
| Reuse | `ask(surface/reference)` or exact recorded-question/current selectors reuse retained understanding only when the exact revision satisfies F2 | governing applicability is re-resolved on read so curation, semantic currency and governing currency remain independent |
| Edit | the agent edits externally; Span never predicts or authors the change; after edit use `reconsider(changed_scope)` | before an authority-source edit, use the ordinary Orient/Investigate moments above; the same reconsider call evaluates authority/route effects |
| Re-align | `reconsider` preserves containment/direct/indirect semantics and returns bounded re-establishment context | direct support evaluation additionally includes authority and Functional Pyramid route support; dependency traversal may cross member repositories while returned surfaces remain repository-owned |
| Re-establish | existing `confirm/correct/replace/withdraw/add` recording and history/CAS/replay semantics | refreshed normative revisions receive freshly server-derived route/authority support; support-only confirm may preserve prior curation, while semantic correction/replacement becomes CAPTURED and requires later curation for shared reuse |
| Dispute | `reconsider(challenge)` then `record` disposition | normative challenged conclusions retain the same governing-support rules; no Functional-Pyramid-specific dispute operation exists |
| Start / resume / compact | `ask` when semantic work begins or resumes | ACTIVE repositories regain the current governing projection without conversation memory |
| Complete | applicable records and re-establishment are accepted; current reuse requires no duplicate record | governed work may not silently leave an affected required route/authority disposition unresolved; an operational blocker is reported as a blocker, not converted into a successful governance conclusion |

**Curation lane.** A reviewer or curator obtains
`PendingCurationSelector{repository_id}`, retrieves the exact semantic revision
and relevant existing knowledge/governance, and either repairs the meaning
through the ordinary challenge/correct/replace/withdraw lifecycle or records
`actions.curate` for the stable exact revision. Curation may run at task
completion, review time or asynchronously. Span stores the pending state and
accepted disposition but does not schedule or run a curator model.

**Runtime I/O gating.** The lifecycle transition is determined from the returned
public result, not merely from whether a call was accepted.

| Moment | Agent input | Span derives | Result → next lifecycle state |
| --- | --- | --- | --- |
| ORIENT / REUSE | pure `ask(surface|reference|exact selector)` | semantic membership/support/status and, for ACTIVE participation, governing projection for the same effective scope | current `Answer` sufficient for task → REUSE/EDIT/DISPUTE; `Gap` or required non-current state → INVESTIGATE; a descriptive Answer may coexist with unresolved/unavailable governing orientation, but normative interpretation cannot treat that governance as current |
| INVESTIGATE | explicit-evidence `ask` plus source reads, including canonical owner refs when governing meaning is needed | source observations/evidence context; no semantic or conformance verdict | sufficient evidence → CONCLUDE or REESTABLISH; more evidence → remain INVESTIGATE; `Rejected` corrects request; `Unavailable` is a blocker |
| CONCLUDE | `record(kind="understanding", ...)` with `assertion_nature=DESCRIPTIVE|NORMATIVE`; conformance uses NORMATIVE | semantic scope/owner, caller support and, for ACTIVE NORMATIVE content, server-derived route/authority support; new/changed meaning is CAPTURED | `UnderstandingRecorded` after complete delivery with all required revision effects qualified CURRENT and dependent obligations disposed → working-task COMPLETE with pending curation when CAPTURED; accepted but REASSESSMENT_REQUIRED/UNVERIFIABLE → INVESTIGATE/REESTABLISH; post-commit `SupportUnavailable` requires recovery and is not COMPLETE; `Rejected` fixes request/CAS |
| EDIT / REALIGN | external edit then repository-scoped `reconsider(changed_scope)` for each directly edited repository | containment, direct source/discovery/authority/route effects, cross-member dependents, premise closure and per-repository contexts | `Changed` after complete delivery with no actionable non-current conclusions → COMPLETE; actionable effects → REESTABLISH or INVESTIGATE; `Rejected` fixes request; `Unavailable` blocks |
| REESTABLISH | returned `expected_version` + owning repository context/direct evidence + `record` confirm/correct/replace/withdraw/add | CAS, updated semantic content/support and freshly derived NORMATIVE governance support | accepted with all required affected dispositions CURRENT → COMPLETE; accepted but still non-current → INVESTIGATE; stale CAS → ORIENT/REALIGN; operational inability blocks |
| DISPUTE | `reconsider(challenge,...)` then `record` named disposition | challenge context/history plus ordinary support evaluation | `Challenged` → REESTABLISH; disposition acceptance completes only when its required resulting support/dispositions are current; otherwise INVESTIGATE |
| START / RESUME / COMPACT | pure `ask` | reconstructs retained semantic understanding plus current ACTIVE governance without transcript memory | same ORIENT gates above |

A named operational/authority blocker may terminate the current task from any
phase where required work cannot proceed; it is reported explicitly and is not a
new Span operation or a successful COMPLETE transition.

The ordinary runtime integration therefore adds only three product behaviors to
the existing semantic lifecycle; Functional Pyramid participation writes use the
same support-change machinery when they themselves alter governance:

1. **governing orientation on `ask`** for the same semantic scope;
2. **server-derived route/authority support on normative `record`**;
3. **authority/route and cross-member dependency propagation in
   `reconsider`**.

Surface identity, Answer/Gap threshold, semantic action meaning, independent
verification, challenge lifecycle, CAS, receipt guarantees, history and the
three-tool public surface remain the same semantic contract. Public delivery
and accepted-effect corrections are governed by §§4–5, not historical
result shapes.

When a task edits paths in one registered root tree, one changed_scope
request may address them from the root; Span resolves and partitions owners
as in §4.1. For disjoint root trees use one request per addressing tree.
Each analysis follows the complete dependency relationships; no new request
shape or agent namespace mapping.

### Required agent completion

Before deriving semantic understanding, consult Span for the relevant surface.
For ACTIVE Functional Pyramid members, inspect the returned governing projection
for the same effective semantic scope before interpreting implementation against
requirements. Follow canonical owner references only when their substantive
meaning is needed; Span does not copy that content into the view. A DEGRADED
health result or unresolved route remains explicit rather than being filled by
inference.

Investigate returned gaps/evidence and record supported conclusions exactly as
in the existing lifecycle. After editing, call `reconsider` with the changed
paths/surfaces for each directly edited repository, follow explicit
omissions/recovery, and investigate returned `REASSESSMENT_REQUIRED` or
`UNVERIFIABLE` conclusions across every affected member repository. Record the
supported confirmation, correction, replacement, withdrawal, new conclusion or
verification as applicable.

Complete the applicable lifecycle before claiming the work complete. An accepted
write is not sufficient when its returned qualification or dependent-effect
projection still contains a required non-current disposition. Engineering-task
completion does not imply that a newly captured conclusion has been curated;
that separate review remains visible as pending knowledge. Reuse of an F2-eligible conclusion needs no duplicate record. Preserve genuine
uncertainty and premise-dispute limitations; report a named operational blocker when the lifecycle
cannot complete. A rejected call is not retained understanding. Acceptance with
unavailable qualification preserves its receipt and requires explicit recovery.
Direct `record` ingress remains supported; its API capability does not waive
consultation before deriving understanding.


## 8. One round trip

Worked user examples belong to [First investigation](onboarding-runbook.md),
[Using Span](usage.md), and the exact [MCP reference](mcp.md). This binding
layer does not maintain a second tutorial representation of the contract.

## 9. Decisions recorded

The normative decisions are the operation contracts in §4 and laws L1–L17 in
§6. Historical design decisions remain available through repository history and
programme records; they do not form a parallel Layer-2 decision catalogue.

## 10. Constraints on the functional design and implementation

Layer 3 must derive deterministic behavior from §4 and L1–L17. Layer 4 must
realize that behavior without adding public requirements or promoting internal
bookkeeping into agent work.

No additional restatement list is maintained here: if a downstream design
cannot cite the owning Layer-2 requirement directly, the requirement is missing
or the downstream design is unjustified.

## 11. What this layer does not define

Field serialization, wire schemas, storage layout, transport framing, installer
behaviour, and host-specific integration. Those are layer 4 and must satisfy
this layer and the functional design.
