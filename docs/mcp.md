# MCP reference

This is the exact public protocol reference for Span's MCP server.

If you are trying to learn the normal workflow rather than look up a request,
result, selector, or error contract, start with [Using Span](usage.md).

Span runs over stdio:

```bash
span-mcp --data-dir DIR [--repo /path ...]
```

`--repo` registers repository identity for discovery. Setup and provisioning
belong to [Install and connect](install.md); MCP process startup does not perform
installation work.

## Find the contract you need

| Need | Section |
| --- | --- |
| Obtain current knowledge, gaps, exact history, evidence, or Functional Pyramid status | [`ask`](#ask) |
| Create/update understanding, record verification, declare surfaces, or change Functional Pyramid participation | [`record`](#record) |
| Reassess changed scope or challenge retained knowledge | [`reconsider`](#reconsider) |
| Understand typed failures and result egress | [Egress and errors](#egress-and-errors) |
| Recover/replay a recording safely | [Replay, identity, and retention](#replay-identity-and-retention) |
| Find repository IDs | [Repository discovery](#repository-discovery) |
| Check operational readiness | [Readiness](#readiness) |

## Public tool boundary

Exactly three core tools ship, one per lifecycle moment:

| Tool | Lifecycle verb | Job |
| --- | --- | --- |
| `ask` | obtain | Current understanding, gap, exact retrieval, or lifecycle status |
| `record` | retain | Create/update understanding, verification, surfaces, or Functional Pyramid state |
| `reconsider` | re-align | Changed scope or challenge |

The host supplies structural navigation and the installer owns setup. Neither is
another Span MCP operation.

**Working agents capture. Reviewers curate. Span maintains the lifecycle.**

Understanding create/change retains semantic meaning as `CAPTURED`. Ordinary
shared Answer content requires the exact revision to remain `CURRENT` under
the canonical support evaluator, to be `CURATED` by an explicit reviewer
act, and to have no applicable unresolved direct challenge. An unresolved
premise dispute qualifies reuse without changing support currency.

`ask(PendingCurationSelector)` discovers current, undisputed captures awaiting review.
`record(actions.curate)` records the immutable curation disposition without
changing semantic content, support, or Functional Pyramid authority. Span runs
no background curator and exposes no fourth curation tool. For the next pending
page, pass the returned `next_after` revision reference object unchanged as
`selector.after` (not a string).

`record` carries `kind` (`understanding`, `verification`, `surface`,
or `functional_pyramid`). An understanding create carries one conclusion with
dependency evidence from `locator`, `observation_id`, or non-empty
`support`; scope is supplied or derived independently. `actions` is used for
understanding updates and `action` for a surface or Functional Pyramid
lifecycle write.

Only `ask`, `record`, and `reconsider` are registered tool names. Any
other operation name follows the typed unknown-tool path and performs no work.

Every repository-scoped request carries the canonical `repository_id`.
Filesystem paths are never accepted as repository IDs.

## `ask`

Functional Pyramid selectors are additional `ask.selector` branches in the
same tool:

- `FunctionalPyramidSelector` names exactly one `repository_id` or `pyramid_id`
  and returns exact UNCONFIGURED/EXCLUDED/ACTIVE status.
- `FunctionalPyramidDirectorySelector` returns the exact governing hierarchy
  for an existing repository-relative directory (`.` for root). Each canonical
  document occurs once with its layer, usable source location and matching
  qualified coverage branches. It includes all applicable broader and
  domain-specific authority under FD-62–74, not a nearest-scope substitute.
  It reports declared/absent layers and unresolved findings. An oversized
  list returns `next_after`; use the same selector with that `after` token
  to recover the complete selection. Internal graph, reverse dependencies,
  per-path provenance, authority bindings and declaration locators are not
  returned.
- `FunctionalPyramidCandidateSelector` validates an ACTIVATE or REVISE proposal
  without persisting participation. Each member's `declaration_sources` name
  whole-document Version-4 sources; the optional bootstrap remains Version-2
  navigation only. Validation and graph findings use the public reason
  vocabulary; internal declaration-source reasons and locators are never
   returned. Governed initialization derives sources, authority and member
   intent from the supplied Functional Pyramid classification and invokes the
   existing lifecycle owners automatically; see [installation](install.md) and
   the [neutral worked example](functional-pyramid-example.md).
- `FunctionalPyramidReceiptSelector` retrieves the exact installation-scoped
  acceptance receipt for a Functional Pyramid write.

Ordinary surface/reference `Answer` and `Gap` results also carry the
`functional_pyramid` projection. Inactive repositories project participation;
ACTIVE repositories project the compact governing document list for the exact
selected semantic extent (FD-90), or an explicit Functional Pyramid
unavailability result.
Governance is never inferred from the question text.


Forms (exactly one):

```json
{"repository_id": "repo-1", "surface": {"kind": "FILE", "locator": "src/a.py"}}
{"selector": {"$type": "SurfaceSetSelector", "repository_id": "repo-1", "surfaces": [{"kind": "FILE", "locator": "src/a.py"}, {"kind": "FILE", "locator": "src/b.py"}]}}
{"repository_id": "repo-1", "reference": "src/a.py"}
{"selector": {"$type": "RecordedQuestionSelector", "repository_id": "repo-1", "surface": {"kind": "FILE", "locator": "src/a.py"}, "question": "What does it do?"}}
{"repository_id": "repo-1", "request_id": "evidence-1", "surface": {"kind": "FILE", "locator": "src/a.py"}, "evidence": [{"locator": "src/a.py", "ranges": []}]}
{"selector": {"$type": "CurrentUnderstandingSelector", "repository_id": "repo-1", "understanding_id": "u:..."}}
{"selector": {"$type": "UnderstandingSnapshotSelector", "repository_id": "repo-1", "understanding_id": "u:...", "version": 1}}
{"selector": {"$type": "ReceiptRetrievalSelector", "repository_id": "repo-1", "request_id": "write-1"}}
{"continuation": "cur-srv-..."}
```

- Pure `surface`/`reference` obtain is the normal reuse path. It takes no
  `question`, `request_id`, evidence, or context and returns the current surface
  document view grouped by recorded question.
- `SurfaceSetSelector` accepts a nonempty array of exact surfaces from one
  addressing repository. It preserves order and duplicates. Bind evidence
  separately using the singular form.
- `surface` is an exact `{kind, locator}` identity. It resolves by identity,
  never containment. `kind` is `FILE`, `SYMBOL`, `SERVICE`, or `DOMAIN`.
- `reference` must resolve to exactly one surface; otherwise the result is
  `AmbiguousSurface` with exact candidate identities.
- `RecordedQuestionSelector` is targeted reuse only when the exact recorded
  question is already known. Matching is exact within the supplied surface;
  Span performs no paraphrase, similarity, or semantic question matching. A
  non-match is `Gap/unassessed`.
- Explicit evidence binding reuses the surface/reference form with non-empty
  `evidence` and a caller-owned `request_id`. It returns the same Answer/Gap
  classification with the exact source references bound as support. Span does
  not return source content. Read the source with your own tools; Span records
  the reference and content identity so support currency can be checked later.
- `CurrentUnderstandingSelector` reads one understanding's current membership.
  Snapshot and receipt selectors are historical/audit retrieval and are never
  merged into current Answer content.
- Selectors and `continuation` carry their own repository namespace. Do not add
  a top-level `repository_id` override to those forms.
- `continuation` returns the next `ResultPage` for a selected result, including
  deferred applicable verification history at the end of the same Answer
  selection. There is no separate history token or source-content continuation.
  Only the lifecycle contract's named consumer collections and parents may
  be continued.

Pure obtain creates no context. A context reference is returned only by evidence
binding or by `reconsider`; treat it as an opaque
`InvestigationContextRef` and copy it only into a declared `context` field.

Results include `Answer`, `Gap`, `AmbiguousSurface`, `RetrievedUnderstanding`,
`RetrievedReceipt`, `ResultPage`, `PendingCuration`,
`FunctionalPyramidView`, `FunctionalPyramidParticipation`,
`FunctionalPyramidUnavailable`, `FunctionalPyramidStatus`,
`FunctionalPyramidCandidate`, `RetrievedFunctionalPyramidReceipt`, `Rejected`,
or `Unavailable`. Accepted/completed write and reconsideration results are
returned by their owning operations, not as new initial ask families.

- `SurfaceSetResult` carries `items` and `total`. Each item identifies a
  zero-based `index`, resolved `surface` (absent when addressing failed) and
  `result` of Answer, Gap, Rejected or Unavailable. Only the outer result
  issues a continuation. Append `SurfaceOutcomesPart` items in order and
  apply each `SurfaceOutcomePart.part` at its `parent` input index.
  Before appending a page, resolve any non-null `placements_from` against
  an earlier item's absolute `index` in the same initial `items` array
  or the same `SurfaceOutcomesPart`. Use that item's
  inline `result.functional_pyramid.placements` in place of the empty tuple.
  Keep every other field from the referring item. Never follow a chain or
  look in another page. Reject invalid references.
- `Answer` carries current `ConclusionView` content, surface status, recorded
  gaps, applicable `VerificationView` values and explicit truncation state.
  Surface document view content is grouped by recorded question. `admission`
  is absent unless explicit evidence admission ran.
- `Gap` carries one reason (`invalidated`, `unverifiable`, `unassessed`,
  `pending_curation`, or `disputed`), historical non-current content where applicable,
  missing items, recovery and concrete `source_pointers`. It does not imply
  source bytes were admitted. Investigate as needed and capture only supported
  meaning actually established. A pending-curation result requires review
  of the exact captured revision, not another speculative capture. A disputed
  revision is not ordinary Answer content; use each returned `challenges`
  reference's exact challenge ID and target version to retrieve its snapshot,
  then record a disposition. An
  unresolved premise limitation requires settlement before unqualified reliance.
  When explicit evidence admission ran, the same optional `admission` field is
  present. A non-matching exact recorded-question selector is `unassessed`.
- `AmbiguousSurface` carries exact repository-qualified `SurfaceKey` candidates.
  Copy the chosen candidate's `repository_id` into the enclosing request and its
  `kind` and `locator` into `surface`; do not re-resolve the path or put
  `repository_id` inside `surface`.
- `ResultPage` carries typed collection slices of a bound initial result, such
  as `VerificationHistoryPart` for deferred verification history. It never
  repeats an `Answer` or performs a new semantic decision.
- `Rejected` is caller-correctable invalid selection/binding/reference state.
  `Unavailable` is genuine operational inability or a response budget that
  cannot carry the minimum result.

### Continuation

A continuation is an opaque durable cursor bound to one selected result.
The same token against unchanged evaluation returns the same page across
restart. For a pure obtain, changed evaluated state rejects the old cursor;
repeat its original exact obtain. For completed change or accepted effects,
the cursor keeps the original selected item position and re-evaluates the
whole live qualification there; follow the returned continuation and use
that page's context handles. Do not repeat changed paths to recover an issued
selection, or reconstruct a write. A page advances by at least one item.
No source-content or separate verification-history continuation exists.

Malformed, wrong-binding, missing, expired, or out-of-position cursor rejects
with the applicable original pure obtain or exact accepted receipt recovery;
for a retained completed-change selection do not invent a new traversal as
recovery. Genuine operational failure or a required unit that cannot fit is
`Unavailable` naming the exact blocker; it does not advance past the item or
resolve its obligation. If a completed reconsideration cannot fit its initial
item, retain the issued continuation in the recovery guidance and retry it
rather than repeat the traversal.

## `record`

```json
{
  "repository_id": "repo-1",
  "request_id": "write-1",
  "kind": "understanding",
  "question": "What does it do?",
  "scope_paths": ["src/a.py"],
  "conclusion": "It does a thing.",
  "locator": "src/a.py"
}
```

A create carries one conclusion. Submit established semantic understanding, not
source code, document excerpts, copied or substitute governing prose, raw logs
or transcripts. Other text fields carry only their declared semantic or
execution meaning. Reference supporting artifacts; reviewers must not curate
copied material even when support is CURRENT. Its dependency evidence is a `locator`, an
`observation_id` returned by explicit evidence admission, or non-empty
`support`, which is the complete typed dependency set the agent already
holds. A locator may accompany explicit support as carried code scope; in that
combined form the locator adds no source dependency. An observation id may not
accompany either form because it would be ignored by the declared dependency
set. Scope is supplied or derived independently through
`scope_paths`, the bound context, or a single carried path. `surface` is
optional and derived from the carried scope. `assertion_nature` defaults to
`DESCRIPTIVE`. A create takes no caller-created conclusion identity, no
`action`, and no `actions`: `action` belongs to `kind="surface"` or
`kind="functional_pyramid"`, while `actions` belongs to understanding
updates. Sending any of them is a recognized lifecycle structural rejection; malformed
transport envelopes and unknown tools remain transport errors.

Updates use `actions` with `add`, `confirm`, `correct`, `replace`, or `withdraw`,
plus `understanding_id` and `expected_version`. Multiple keys apply atomically.
Actions are compact semantic deltas, not full conclusion snapshots. `add` takes
no identity; `confirm`, `correct`, `replace`, and `withdraw` name the
`conclusion_id` returned by Span for an existing lineage. Each action names
exactly one evidence mode — `locator`, `observation_id`, or non-empty
`support`:

```json
{"add":     [{"conclusion": "B performs Y.", "locator": "src/b.py"}]}
{"confirm": [{"conclusion_id": "<id returned by Span>", "locator": "src/a.py"}]}
{"correct": [{"conclusion_id": "<id returned by Span>", "conclusion": "A now performs Z.", "locator": "src/a.py"}]}
{"replace": [{"conclusion_id": "<id returned by Span>", "conclusion": "The replacement behaviour is Z.", "reason": "The prior implementation was superseded.", "locator": "src/a.py"}]}
{"withdraw":[{"conclusion_id": "<id returned by Span>", "reason": "The implementation no longer has this behaviour."}]}
```

`add` and `correct` take `conclusion`; `replace` takes `conclusion` and
`reason`; `confirm` preserves the current statement, assertion nature, and
scope; `withdraw` may supply one evidence mode or none. Span derives the new
lineage identity on `create`, `add`, and `replace`, the old revision identity,
unchanged content metadata, and the mechanical basis. Supply
`assertion_nature` or `scope_paths` only when overriding the current value on
`add`, `correct`, or `replace`. Do not send `statement`, `basis_*`, `old_*`,
`new_conclusion_id`, or a nested `new_conclusion`; those fields are not part of
the public grammar. `challenge_dispositions` settles a challenge raised by
`reconsider`. For a disposition-only update, supply `actions: {}` alongside
`understanding_id`, `expected_version`, and non-empty `challenge_dispositions`;
no semantic action is required. An unresolved disposition carries `challenge_id`,
`expected_challenge_revision`, `remaining_question`, and `basis`. A resolved
disposition carries `challenge_id`, `expected_challenge_revision`, `reasoning`,
optional `target_conclusion_ids`, and optional context-bound `evidence_refs`.
Omit targets to address the complete original challenged set, or supply that
exact set of original lineage IDs. If any remains unresolved, use the unresolved
disposition. Span follows accepted replacement/withdrawal relationships; the
caller never predicts resulting understanding/version/revision. See lifecycle
§4.2 for the settlement contract.

A create may supply the canonical `context` reference returned by explicit
evidence admission. Omit top-level `repository_id`: the context binds the owner.
Admission is evidence-only, so supply `question` and semantic scope explicitly,
for example `scope_paths` with an admitted `observation_id`. Only a persisted
question-origin context binds the semantic target; omit conflicting question
and scope inputs in that case. A reconsideration context supports updates.
Without a context, a create requires `question` and explicit or derived semantic
scope; Span issues its own evidence-only operational context.

Semantic scope describes what the conclusion is about; support identifies what
established it. Multiple support files do not create multiple owning surfaces.
Declare SERVICE/DOMAIN only when the conclusion describes that declared boundary.
Its semantic scope must fit that boundary. Support locators do not create
independent retained conclusions; author per-file conclusions when needed.

A supplied context has fixed scope. New source or discovery evidence can be
admitted during record inside that scope; it need not already be admitted.
Empty evidence scope means repository-wide. Discovery must fit completely:
a broader ancestor or repository-wide discovery cannot fit a restricted context.

When investigation expands, omit `context` and supply explicit semantic/run
scope and direct evidence. Span derives a new operational context. Repository-wide
discovery makes that context repository-wide while the semantic scope stays
narrow. Admitted evidence references and observation IDs remain context-bound; supply that context or use direct evidence.

```json
{
  "repository_id": "repo-1",
  "request_id": "plan-status-1",
  "kind": "understanding",
  "question": "Is this plan implemented?",
  "scope_paths": ["docs/implementation-plan.md"],
  "conclusion": "The implementation described by the plan is complete.",
  "support": [
    {"$type": "source", "locator": "src/a.py", "ranges": []},
    {"$type": "source", "locator": "tests/a.py", "ranges": []}
  ]
}
```

### Functional Pyramid record branch

`kind="functional_pyramid"` uses the generated Functional Pyramid action wire
for `activate`, `revise`, `deactivate`, or `exclude`. ACTIVATE/REVISE carry the
complete member intent; REVISE/DEACTIVATE use the exact pyramid/version
compare-and-set identity. The request uses the installation-level receipt
namespace rather than an ordinary understanding `RecordingIdentity`.
New ACTIVATE requests are accepted only through governed `span-install` with the
repository-owned classification document. MCP ACTIVATE is replay-only; it cannot
create participation. Explicit existing-member-set changes remain lifecycle actions,
not a second initialization mechanism.

Accepted ACTIVATE/REVISE/DEACTIVATE results return only actual durable
participation changes plus the live canonical affected projection and one
repository-bound re-establishment context per repository with actionable
effects. The immutable receipt stores the accepted dependent conclusion refs,
not live support state or context liveness. Replay preserves those immutable
refs and re-projects only their currently actionable effects.

EXCLUDE is valid only outside an ACTIVE instance and has no active-route
dependent effects. Candidate validation belongs to `ask` and writes nothing.

Surface declaration:

```json
{
  "repository_id": "repo-1",
  "request_id": "surface-1",
  "kind": "surface",
  "action": "create",
  "surface": {
    "kind": "SERVICE",
    "locator": "billing",
    "boundary": {"paths": ["src/billing/"], "symbols": []},
    "parent": null
  }
}
```

`SERVICE` and `DOMAIN` require a boundary; `FILE` and `SYMBOL` reject one.
`action="update"` requires `expected_boundary_version` and advances exactly one
version. A declared surface must exist before understanding is recorded against
it. A parent must be an existing declared surface in the same repository; self-
parent and cycles are rejected. A stale boundary version or a kind conflict is
`Rejected` with the current boundary version, not `Unavailable`.

Verification uses `kind="verification"` with a `run` carrying the command,
scope, outcome, observed time, observer, and the evidence it actually tested. A
run applies to the surfaces **within** its declared scope (a run scope path
covers a surface path when it is equal or an ancestor) and is not widened by a
broader question. A run requires at least one observation or evidence item; both may coexist.
Use context + run.observations only for observations admitted to that context.
Use context + run.evidence for new direct evidence inside its fixed scope.
For evidence beyond it, omit context and supply run.scope_paths/run.evidence.
Do not substitute scenario text for structural evidence.

```json
{
  "repository_id": "repo-1",
  "request_id": "verify-ui-1",
  "kind": "verification",
  "run": {
    "scope_description": "UI form suite",
    "scope_paths": ["ui/"],
    "evidence": [{"locator": "ui/tests/form.test.ts", "ranges": []}],
    "command": "pnpm exec vitest run tests/form.test.ts --pool=forks --maxWorkers=1 --no-file-parallelism",
    "scenario": "UI form suite",
    "outcome": "PASS",
    "observed_at": "2026-11-07T00:00:00Z",
    "observer": "agent"
  }
}
```

Support wires preserve source, admitted-source, authority, premise,
discovery-boundary, and admitted-discovery support. A discovery boundary is the
common path: the agent declares the scope it inspected and Span observes
membership internally.

Results: `UnderstandingRecorded`, `VerificationRecorded`, `SurfaceDeclared`,
`FunctionalPyramidRecorded`, `AcceptedDetailUnavailable`, `Rejected`, or
`Unavailable`. A rejection names the offending identity, the
stable server-owned public cause text, the required action, and the structured current version or
current boundary version when one exists; recognized lifecycle request-shape
failures are also `Rejected` with their public field coordinates. It is a
result, not a transport error.
An accepted write is never reported as a rejection because present support
could not be evaluated; that qualification is `SupportUnavailable`. Ordinary
acceptance carries a receipt selector and exact accepted effects, not full
owner status. If exact detail cannot be delivered after commit (including
projection/cursor failure or missing migrated historical detail), the minimum
`AcceptedDetailUnavailable` carries receipt_selector, committed_at, reason
and recovery. Follow the exact receipt selector; do not repeat the semantic
operation as a new request. Historical missing detail is represented only in
exact receipt audit. A lost transport response is recovered by identical retry.

## `reconsider`

```json
{"repository_id": "repo-1", "changed_paths": ["src/a.py"]}
```

```json
{
  "repository_id": "repo-1",
  "challenge": {
    "request_id": "ch-1",
    "understanding_id": "u:...",
    "target_version": 1,
    "target_conclusions": [
      {"understanding_id": "u:...", "conclusion_id": "<id returned by Span>", "revision": 1}
    ],
    "reason": "The cited source does not support this statement.",
    "evidence": []
  }
}
```

Changed-scope reconsideration is the after-edit operation. The challenge branch
is an explicit dispute and does not require an edit. A challenge may supply the
canonical context that already binds admitted evidence; in that branch the
context determines repository routing and there is no independent repository
override. When challenge evidence is direct, omit context and Span derives the
challenge context internally.
Results: `Changed`, `Challenged`, `Rejected`, or `Unavailable`.

`Changed` names every surface to re-examine, the reasons it was considered
(`containment`, `direct`, `indirect`), per-conclusion support state, the
understanding's current `expected_version`, and a context for re-establishment.
That is everything the subsequent compact `record` needs; no intervening `ask`
is required. `surfaces` is the complete containment set: a
surface with no `conclusions` is containment-only, not a finding. Act only on
conclusions whose support state is `REASSESSMENT_REQUIRED` or `UNVERIFIABLE`; a
`CURRENT` conclusion in the set needs no work. Inclusion is not a verdict.
Discovery dependents are part of the direct set. The order is deterministic;
do not re-sort it. `Challenged` carries the challenge and its derived context;
settle it through `record`.

For example, a `Changed` result may list `src/a.py` with one `CURRENT`
conclusion and `billing` with no `conclusions`. Neither is a finding by itself:
act only on conclusions whose `support.state` is `REASSESSMENT_REQUIRED` or
`UNVERIFIABLE`, and keep the returned surface order.

## Egress and errors

Every result is canonical JSON in both MCP text and structured content.
Expected caller or operational failures use the declared `Rejected` and
`Unavailable` result families where applicable. Transport/ingress failures
use the existing tool-error envelope; unexpected internal defects retain
private diagnostics. A known committed write whose detail fails returns
`AcceptedDetailUnavailable` under lifecycle §4.2, not a false rejection.
Supply the returned `receipt_selector` unchanged as `ask.selector`; if delivery
itself failed, retry the identical
request identity and content to recover the same acceptance.

No operation accepts a response-size budget or a caller-supplied traversal
bound. Layer 4 owns the default per host and applies it inside the composition
boundary.

## Replay, identity, and retention

A recording decision is identified by `(repository_id, request_id)`. The caller
owns and preserves that identity before dispatch. A context is not part of the
replay key; it may be omitted when the recording cites locators and ranges, in
which case the operation issues one internally. Retrying the same identity and
content returns the committed receipt. Retrying the same identity with different
content is a `conflict`. Replay is resolved before new-write dependency checks,
so a retained receipt recovers even after its context was reaped.

Contexts and pure-read continuations expire at access. A retained receipt
still owns replay. [Explicit maintenance](recovery.md#reclaim-expired-operational-state)
reclaims eligible operational records, including completed delivery state.
It preserves semantic history and records needed for outstanding obligations.
Ordinary lookups do not run installation-wide cleanup.

## Repository discovery

The repository ID is the registered name of a repository root — the basename
recorded by the installer — never a filesystem path. `span-install --verify-only`
prints it with store readiness. `tools/list` does not enumerate IDs; an unknown
ID fails closed with the registered names.

## Readiness

There is no status tool. Readiness is reported by the installer verification,
per-response availability, typed errors, and bounded lifecycle notices.
`READY` means the store and provider are operationally available. It never means
the repository is semantically understood or complete.
