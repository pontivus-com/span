# Span foundations

**Status: binding target for Span 1.0 Beta.** Layer 1 of the pyramid. The [goals](goals.md) above it state
why Span exists; this document states what must hold for those goals to be met.
It defines the constraints that every Span design, contract, implementation,
test, prompt, and release must satisfy. It is not a guide, a proposal, or a
snapshot of current behaviour. Where any plan, ADR, changelog, guide, skill, or
instruction conflicts with the goals or this document, they govern, and the
conflicting statement is superseded in that respect.

## 1. What Span is

Span maintains auditable understanding of a software system.

There are two distinct sources of maintained understanding.

**Empirical understanding** describes observed implementation: source code,
configuration, tests, executions and the semantic conclusions an investigator
establishes from them. Its support can be checked against present evidence.

**Governing understanding** describes what the implementation is intended to
satisfy: purpose, invariants, contracts, functional design and technical design.
Its authority comes from explicit canonical ownership, accepted status,
applicability and derivation, not from execution.

A **surface** remains the semantic unit of retained understanding: a file, symbol,
service or domain boundary. One conclusion belongs to exactly one surface.

A **document placement** is different. A canonical authority document has one
identity and one governing layer. Its functional responsibility may span
disjoint implementation locations. A placement declares one coverage branch:
a repository-qualified directory subtree, optionally excluding explicitly named
descendant subtrees, and its governing relationships. One document can occupy
several such branches without becoming several authorities. Several documents
can govern the same directory. Applicability is not semantic-surface ownership.

The **Functional Pyramid** is the hierarchy of applicable canonical authority
from first principles to domain-specific design. Explicit coverage maps that
authority to physical implementation locations; the derivation graph relates
documents across layers. Neither a directory's name nor a document's location
determines its authority.

Span is a local MCP server. It never selects a model, calls a model provider,
edits a target repository, runs application tests, or originates repository or
professional authority. It owns evidence identity, declared-authority identity,
Functional Pyramid resolution, support qualification, retention, retrieval and
re-alignment. Repository owners supply authority. The agent or human investigator
owns semantic and conformance judgment.

Surface-bound understanding is retained and checked. A captured semantic
revision becomes ordinary shared reusable knowledge only after explicit
curation; canonical governing sources remain canonical sources rather than
becoming copied Span conclusions.

## 2. Axioms about the agent

These are facts about the thing that uses Span. They cannot be changed by
design, only accommodated. Each one constrains a different part of the system.

**A1 — The agent forgets.** Sessions end, context compacts, pruning drops
detail. Nothing survives unless it is written outside the model.
*Therefore* durability lives in Span, and every answer must be reconstructable
from Span alone, without the originating transcript.

**A2 — Failure is normal.** Tool errors, restarts, dropped connections, and
retries are ordinary operation, not edge cases.
*Therefore* capture must be idempotent, receipts replayable, and a lost
response must not cost duplicated work.

**A3 — There are several agents.** Parallel sessions, subagents, and worktrees
touch the same repository.
*Therefore* understanding is versioned with compare-and-set semantics; no
conclusion is silently overwritten.

**A4 — The agent does not remember to do bookkeeping.** A rule that depends on
the agent calling the right tool at the right time will be violated.
*Therefore* the server owns every invariant that keeps returned understanding
safe. Returned support and reuse eligibility are checked automatically.
Required capture and re-alignment are integrated into ordinary work, and
forgetting a later curation step cannot cause captured-only content to be served
as shared knowledge (F2, F3, F7, F10, F13).

**A5 — The agent's account of its own work is unreliable.** It misremembers
what it read and paraphrases inaccurately; the file does not.
*Therefore* bind to source bytes and their content identity, never to the
agent's description of them.

**A6 — The agent's confidence is not evidence.** Self-reported certainty
correlates poorly with correctness.
*Therefore* store support, never self-assessment. No confidence scores, no
scored thresholds.

**A7 — The agent believes what the tool returns.** A warning label does not
neutralise stale content; it is read, then acted on.
*Therefore* the default response must be safe. Safety cannot be opt-in through
a flag the agent may skim past.

**A8 — The agent takes the cheapest path.** If Span costs more than reading the
code, it will not be used; if it blocks without a way forward, it will be worked
around.
*Therefore* Span must beat re-derivation on effort, and every refusal must
carry the evidence, the cause, and the context needed to proceed.

**A9 — The agent follows the instructions it receives.** Ambiguous exemptions
and competing procedures lead to omitted or incorrect lifecycle actions.
*Therefore* delivered guidance must state the required action at its moment of
use and derive it from the same governing contract.

**A10 — The task agent's objective is narrower than shared knowledge maintenance.**
A working agent is primarily optimizing for the task it is performing. It may
establish a locally supported conclusion without establishing that the same
statement is the right abstraction, granularity or durable shared knowledge for
future agents. *Therefore* evidence-near capture and shared-reuse qualification
are distinct acts. Span must not infer curation from support currency, task
completion, confidence or authorship.

## 3. Principles of the system

Each principle is a requirement, not an aspiration, and each serves one or more
of the [goals](goals.md); the goal table records which. Each names how adherence
is demonstrated. A principle without a test remains binding; the missing test is
debt, never permission.

### F1 — Evidence and authority are distinct

Observed source establishes what was present in the implementation. Declared
governing authority establishes what the repository requires. Neither proof type
substitutes for the other.

A descriptive conclusion is bound to the exact evidence on which it rests. A
normative conclusion—including a conformance judgment, which is recorded as
`assertion_nature=NORMATIVE`—that depends on repository governance is also
bound to the applicable declared authority and Functional Pyramid route.
Canonical governing rules remain at their owning sources; Span records
references and support, not a competing copy of their meaning. Source and
canonical documentation remain at their owners: the retained unit is the
investigator's established semantic concern and conclusion, not the material
read to establish it. Source bodies, excerpts and raw execution artifacts are
not retained semantic content, even when placed in a free-text field.

*Demonstration:* a current source observation can coexist with a changed
governing route, and an unchanged governing rule can coexist with changed source.
Span reports those states independently and never promotes one to proof of the
other.

### F2 — Only supported and curated understanding is an answer

A conclusion may be returned as ordinary shared Answer content only while its
exact semantic revision has been explicitly curated, every dependency
required by its support contract remains usable, and no unresolved challenge
targets that revision or its unchanged meaning. Source, discovery, authority,
Functional Pyramid route and premise dependencies are evaluated by their own
rules. Captured-only, disputed and non-current content remains auditable but
is not served as shared Answer content. An unsettled challenge is a review
obligation, not evidence drift or withdrawal of curation. Premise-dependent
support exposes the exact unresolved premise dispute as a limitation; actual
premise supersession or withdrawal follows the existing support rules.

```text
servable(conclusion, t)
    ⇔ curation(conclusion.revision) = CURATED
    ∧ unresolved_challenges(conclusion.revision) = ∅
    ∧ ∀ d ∈ deps_required(conclusion):
          state(d, t) = CURRENT
```

**Supported** means that every required dependency currently passes its owning
check. **Curated** means only that an explicit external reviewer accepted that
exact semantic revision for shared reuse. Neither means the interpretation is
intrinsically correct. For ordinary descriptive conclusions, completeness of
explicitly supplied empirical support remains the investigator's responsibility.
For normative conclusions in an ACTIVE Functional Pyramid repository, the
applicable governing route and its authority dependencies are server-derived and
cannot be omitted by the caller.

*Demonstration:* a newly recorded CURRENT conclusion remains non-servable until
curated; changing a cited byte makes a curated conclusion non-servable; changing
an uncited file does not.

### F3 — Established understanding is retained and addressable

Supported semantic understanding established during work is retained through
Span as part of that work, whether or not it is yet curated for shared reuse.
Understandings survive the session, are versioned, and are reachable by surface,
question or reference without the originating conversation. Ordinary reuse is
governed by F2.
*Demonstration:* an agent retains a captured conclusion during its investigation;
a later reviewer can retrieve it without the transcript, curate the exact
revision, and a fresh session can then reuse it.

### F4 — Change is an obligation, not a notification

When support changes, Span must produce the affected set, the cause, the current
evidence or governing state, and a bounded context for re-establishment. Source
changes and governance changes are equally capable of invalidating dependent
understanding. A change has distinct effects, and they must not be conflated:

- **Containment** — every surface whose boundary contains the changed path is
  marked for re-examination. This is an audit-scope effect; it does not by itself
  invalidate that surface's conclusions.
- **Direct support** — conclusions that cite changed evidence or declared
  authority, or whose server-derived Functional Pyramid route changed, lose
  support.
- **Indirect support** — conclusions whose premises depend on an unsupported
  conclusion lose support transitively.

Governance effects follow the Functional Pyramid instance rather than stopping
at a repository boundary. A changed authority, placement, governing edge or
repository availability in one member repository can therefore directly affect
normative understanding retained in another member repository when the declared
graph connects them.

Marking something stale and stopping does not satisfy this.
*Demonstration:* after a commit, one operation returns the impacted surfaces and
conclusions without re-asking the original questions, including a
cross-repository normative dependent when the declared governing route crosses
repository boundaries; a premise-dependent conclusion is likewise reported as
unsupported even though its own cited file is unchanged.

### F5 — Span composes; the agent means

Span never originates semantic or governing judgment. It validates, stores,
qualifies, retrieves, resolves declared applicability and re-aligns. Semantic
conclusions, including normative conformance judgments, are authored by an agent
or human investigator; curation decisions are authored by an external agent or
human reviewer; governing meaning is authored by the repository's declared
authority owner. Span records the curation act but does not decide that a
semantic statement is good enough to publish. The investigator owns the
fitness of the submitted content for semantic capture; the reviewer owns its
fitness for reuse, including whether it is original understanding rather than
copied source or a competing representation of governing authority. Span does
not infer that distinction from textual similarity, syntax or length.
*Demonstration:* no semantic answer exists without an investigator-recorded,
curated conclusion, and no governing rule exists merely because Span found
relevant prose.

### F6 — The lifecycle is the API

The public API is **obtain, retain, re-align**. Repository binding belongs to
installation; general structural navigation belongs to the host. Declared
Functional Pyramid resolution is Span-owned orientation and support computation,
folded into the lifecycle rather than exposed as another operation. Storage
transitions are private. Validity and governing applicability are attributes of
the lifecycle result, never separate calls the agent must remember to make.
*Demonstration:* every advertised operation maps to a lifecycle verb, and every
answer carries its support state.

### F7 — Capture is part of ordinary work

Span must attach to artifacts the agent already produces — reads, edits, test
runs, conclusions, retries — and must derive everything else itself. Recording
one conclusion may require no information the agent does not already hold at the
moment it concluded.

The agent records its conclusion when established, using the evidence it
already holds; Span derives identity, context and qualification. Capture is
required within the investigation that produces the understanding. Capture does
not itself publish the conclusion as shared knowledge: a semantic create or
change begins captured and requires a separate curation act before ordinary
reuse. Curation cannot be bundled into the same semantic write that creates or
changes meaning.

*Demonstration:* recording a conclusion needs no internal identity lookup,
source-body re-submission or separate evidence-admission step, and a newly
accepted CURRENT capture remains absent from ordinary Answer content until
curated.

### F8 — Reuse must justify its overhead in real work

Span adds lifecycle work: obtaining context, capturing and curating useful
conclusions, and re-aligning them after change. That overhead is justified only
when the resulting working context is useful enough to improve real engineering
work over time.

Beta evaluates that product value through sustained adopter use on real tasks,
including cold investigation, fresh-session reuse, implementation changes,
governance changes, recovery, and ordinary failure. Friction, omissions, and
incorrect assumptions found in that use become product defects or follow-up
improvements and are corrected in Beta patch releases.

Synthetic equivalent-task scoring is not a release gate. Time, token, or cost
comparisons may still be measured when useful, but Span makes no universal
saving claim without evidence for that specific claim.

*Demonstration:* an adopter can use Span as part of normal software work, the
working context remains usable across the lifecycle, and real-world defects can
be identified and corrected without weakening F1–F7 or the rest of the product
contract.

### F9 — Scope is a surface, and status is reported at its granularity

Understanding is always bound to a surface with a boundary and a kind — either a
declared surface or a path surface. Currency is per conclusion; a surface's
status is a distribution over its conclusions and its boundary, never a single
stamp. A larger surface may contain both current and stale understanding, and
that is expected rather than a defect. Span reports the status of the selected semantic population; surface obtains describe the whole surface, narrower obtains identify their narrower population. Acceptance of a write reports its own effects, not an unrelated surface distribution.

Functional Pyramid applicability (F11) is independent of semantic ownership.

Status is not an optional feature. If the product's job is to distinguish current
from stale, it must report which is which, or the reader cannot determine it. If
the scope being described varies, the report is necessarily a distribution,
because an entire domain can hold both current and stale answers at once.

*Demonstration:* the same change produces different, correct status at file and
service granularity, and a surface with no understanding reports its absence
rather than silence.

### F10 — The surface is reachable at the moment of need

The public surface is derived from the agent's lifecycle moments. Every public
operation must be reachable at the moment the agent already recognizes, without
learning Span's internals, and the surface is the smallest set that lets the
agent act. (F6, F7, A4, A8)

*Demonstration:* an agent that has not used Span before, on the product as
delivered, reaches for the lifecycle operation before reading source and the
operation succeeds. F10 is demonstrated on the delivered product; a bare server
registration is not the product.

### F11 — Governing applicability is explicit and mechanically composable

For every directory in a participating working tree, there is one effective
hierarchy of all applicable canonical documents. A domain may span multiple
directory subtrees or repositories, and domains may overlap. The declaring
owner maps each document's functional responsibility to its exact coverage.
Coverage is independent of the canonical document's physical location.

Applicable broader authority remains in force when more specific authority is
declared. An explicit exception limits only the coverage of the document that
declares it. Derivation establishes why lower-layer authority is governed by
higher-layer authority; it cannot confer applicability outside declared
coverage. Layer expresses functional breadth, from first principles to
domain-specific solution design, not filesystem depth or document count.

Span never infers applicability or precedence from file names, directory
placement, document class, prominence, similarity, source age or structural
adjacency. It resolves the declared hierarchy and relationships deterministically,
retaining missing, unavailable or conflicted authority explicitly.

Normative understanding depends on all applicable declared authority for its
semantic scope. Span derives this dependency; the investigator cannot omit or
override it.

*Demonstration:* one domain document governs disjoint implementation subtrees;
both receive their applicable first principles and shared domain authority
without including unrelated siblings. A relevant coverage or derivation change
requires dependent normative understanding to be reassessed even when its
source bytes did not change.

### F12 — Functional Pyramid participation is explicit lifecycle state

Registration makes a repository available to Span; it does not place that
repository into a Functional Pyramid. One explicitly declared instance names
the registered repositories whose governance may resolve together. A repository
belongs to at most one ACTIVE instance. Membership supplies reachability,
not applicability.

Participation changes only through explicit accepted lifecycle decisions.
Registration, observation and hooks do not change it. Health is a live
qualification of declared governance, not a second participation state.

Participation is whole-repository. Each independent participating working tree
must have foundational coverage throughout; a nested member can inherit
applicable authority from its enclosing participating tree. Repository boundaries
do not manufacture or terminate domain authority. A missing foundational
coverage branch or invalid declaration is explicit, not an absence of
participation. Documentation completeness and semantic quality remain the
declaring owner's responsibility.

Participation, health and per-selection route state remain distinct. An ACTIVE
pyramid may be DEGRADED while an unaffected route resolves. Activation and
revision consume explicit repository-owned governance decisions; Span derives
and manages their mechanical representation, not the decisions themselves.
Changes to participation carry their exact dependent obligations.

*Demonstration:* registering a repository alone changes no applicable route;
an explicitly accepted coverage change requalifies the genuinely dependent
understanding.

### F13 — Capture and curation are distinct, revision-bound facts

Every supported semantic conclusion revision projects exactly one reuse-maturity
state: `CAPTURED` or `CURATED`. CAPTURED means the revision is retained but
has no accepted curation disposition; CURATED means an explicit curation
disposition exists for that exact revision.

Create, add, correct and replace produce CAPTURED semantic revisions. Withdrawal
produces no reusable semantic content. A substantive support-only confirmation
may preserve prior curation only because the statement, assertion nature and
semantic scope remain unchanged; curation never transfers across a semantic
content change. Curation never substitutes for evidence, authority, support
currency or challenge settlement. An unresolved challenge remains applicable to
later revisions of its target, including explicit replacement successors,
whose statement, assertion nature and semantic scope are unchanged.
Neither revision, replacement nor inherited curation settles a challenge;
resolution requires an explicit disposition accounting for its complete
target set.

*Demonstration:* a correction to a curated conclusion is retained as a new
CAPTURED revision and cannot be served as shared Answer content until separately
curated; a support-only confirmation of unchanged curated meaning can become
servable again without manufacturing another semantic review.

### F14 — Public documentation starts from the user's problem and discloses detail progressively

Public documentation is part of the delivered product. Each public document has
one reader job and begins at the level of abstraction required for that job.
Front-door documentation starts from the user's problem, the outcome Span
provides, and credible evidence or context for why the problem matters. It
introduces Span mechanisms only to the degree needed for the reader to
understand, trust, or act on that outcome.

Information order follows product dependency order. A prerequisite state,
initialization step, or orientation must appear before the workflow that depends
on it. Where a governed runtime depends on prior Functional Pyramid
initialization/adoption, public guidance presents that prerequisite before the
ordinary runtime lifecycle that consumes governing orientation. Exact lifecycle
states and transition rules remain owned by Layer 2 rather than being restated
here.

Detail is disclosed progressively. User guidance explains the task and next
action; concept documentation explains the product model; reference
documentation owns exact operational mechanics; contributor documentation
explains implementation ownership; and the Functional Pyramid remains the
single owner of binding product authority. A public guide may explain the
consequence of a canonical rule for its reader, but it links to that rule rather
than reproducing the normative contract.

Public documentation does not narrate its own information architecture or
editorial method. Headings, sequence, links, and document boundaries perform
that work. Self-referential commentary such as why a document is organized a
certain way, that it uses progressive disclosure, or that it is intentionally
high-level is omitted unless the statement is itself operationally necessary,
for example to distinguish authority, verification evidence, or historical
material.

External sources may establish industry context, evidence, or credibility for a
problem or practice. They do not become Span product authority and do not import
another product's architecture or requirements into Span.

*Demonstration:* a new reader can understand the problem Span solves, follow the
required setup in dependency order, and reach the first successful workflow
without learning implementation internals. A governed first-use path completes
the required Functional Pyramid initialization/adoption before ordinary governed
runtime work. Exact mechanics and authority remain reachable at the next
appropriate depth; public pages do not explain the documentation strategy
itself; and the corpus contains no competing copy of a normative rule.

## 4. Lifecycle responsibilities

The agent's required actions and task-completion boundary are owned by
[lifecycle contract §7](lifecycle-contract.md#required-agent-completion),
derived from F3, F7, F10–F13. The contract owns the procedure; these principles
govern it.

## 5. Non-goals

Non-goals are scope decisions, not invariants. They are stated once in
[goals](goals.md) §4; this layer adds none of its own.

## 6. Adherence and precedence

- These axioms and principles bind design, contracts, code, tests, prompts,
  skills, documentation, and releases equally.
- A change that cannot satisfy a principle is rejected, not deferred.
- If a principle is wrong, amend this document first, explicitly, with the
  owner's decision. It is never worked around, weakened, or contradicted in
  silence.
- Every change identifies the principle IDs it preserves or affects. Review
  checks the final diff against this document, not only against the change's own
  goals.
- Code and observed execution remain the source of truth for what the software
  does. Canonical governing sources remain the source of truth for what the
  repository declares must hold. When implementation, governing authority and a
  retained normative conformance conclusion disagree, preserve the disagreement and fix
  the owning defect rather than allowing one proof type to overwrite another.

## 7. What this document does not define

The operation names and their functional behaviour are defined in the second
layer, [lifecycle contract](lifecycle-contract.md). The behaviour that makes them
deterministic is the [functional design](functional-design.md), layer 3. Wire
schemas, storage model, transport, and host integration are layer 4. Both are
consequences of this document, not inputs to it, and must remain derivable from
the axioms and principles above. When they stop being derivable, they are wrong
even if they are internally consistent.
