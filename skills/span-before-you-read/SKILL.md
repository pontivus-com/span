---
name: span-before-you-read
description: Ask Span before reading or grepping source when the question is about understanding rather than syntax. Use when orienting in unfamiliar code, checking a saved explanation, or deciding whether source inspection is still needed.
---

# Before you read: ask

Complete the applicable lifecycle before task completion; report named operational
blockers explicitly. [Lifecycle authority](https://github.com/pontivus-com/span/blob/master/docs/lifecycle-contract.md#required-agent-completion).


For governed work, Functional Pyramid participation is resolved first. If
status is UNCONFIGURED, use `span-functional-pyramid` before relying on
governing orientation; ACTIVE + DEGRADED requires governance repair. EXCLUDED
continues with the descriptive lifecycle.

Then call `ask` with the surface and no question or request identity. This is
both the reuse path and the cold-start probe:

```json
{
  "repository_id": "repo-1",
  "surface": {"kind": "FILE", "locator": "src/service.py"}
}
```

For related exact surfaces, use one ordered read from the addressing repository.
For a non-null `placements_from`, use the inline governance placements at
that earlier input index on this page. Keep this item's own scope and findings.
The referring item's empty placement list still represents shared coverage.

```json
{"selector":{"$type":"SurfaceSetSelector","repository_id":"repo-1","surfaces":[{"kind":"FILE","locator":"src/service.py"},{"kind":"FILE","locator":"src/model.py"}]}}
```

Match each outcome by zero-based index and check its resolved owner and result.
Follow the outer continuation for omitted outcomes or details. Handle failures
at their positions. Bind any evidence in a separate singular call.

When you already know an exact recorded question and want only that membership,
use `RecordedQuestionSelector`; it performs exact equality within the supplied
surface and is not semantic search.

Use `reference` instead of `surface` only when a path or declared name resolves
to exactly one surface. If the result is `AmbiguousSurface`, copy one candidate
into `surface`; do not re-resolve the same path.

Read the surface document view and select the current curated conclusion that
answers the task. Ordinary Answer content is shared reusable knowledge only when
the exact semantic revision is CURRENT, CURATED and free of applicable
unresolved direct challenges. A genuinely unassessed
surface returns `Gap/unassessed`; exact recorded question lookup is optional
and never relies on paraphrase or similarity matching.

## Read the result

- `Answer` — eligible CURRENT + CURATED conclusions without unresolved direct
  challenges, with statement, nature, scope,
  support, and evidence, plus surface status. For ACTIVE Functional Pyramid participation,
  the same result also carries governing orientation for the selected semantic
  scope; use `span-functional-pyramid` for status/candidate/participation work. `status.stale_refs` names each stale
  conclusion by exact revision, understanding version, and present state. Reuse current conclusions; investigate stale references
  through their historical content and current evidence.
- `Gap` — no shared reusable conclusion. It carries status, the reason,
  historical non-current conclusions where applicable, source pointers, and
  recovery. CURRENT captured-only meaning is reported as Gap/pending_curation
  rather than ordinary Answer content. `Gap/disputed` names unresolved direct
  challenges as paired `challenge_id` and `target_version` references; retrieve
  the exact snapshots and settle each dispute explicitly. Do not rely unqualifiedly
  on a conclusion carrying an unresolved premise limitation. Source
  bytes are not dumped automatically. Select only the evidence you need through
  an explicit evidence-admission `ask`, then `record` what you establish.
- `AmbiguousSurface` — choose the file, symbol, service, or domain surface.
- `Unavailable` — an operational failure or a response too small for the
  minimum result. Follow its recovery.
- `ResultPage` — a typed slice of the bound selection, such as deferred
  verification history. Nested parts carry their exact parent and collection-local
  offset. Follow the same continuation until complete; never infer omitted facts.
  A stale pure-read cursor requires the original exact obtain. There is no
  source-content page.

Read source with your own tools. An explicit evidence `ask` binds exact
references as support; it does not deliver source bytes and has no source
continuation. Treat returned context references as opaque handles: copy them
only into operations that declare a context field.

## Reviewer / curator obtain

A reviewer who is selecting captured knowledge for shared reuse uses
PendingCurationSelector with the repository identity. It returns only CURRENT,
undisputed captured exact revisions in deterministic order. The queue is bounded: when the
result is truncated, continue with `after=<next_after>` until
`truncated=false`; the cursor is the exact returned revision reference, not a
semantic search token. Retrieve and inspect the exact
capture and relevant retained knowledge/governance before curation; if the
meaning is wrong or incomplete, repair it through the ordinary semantic
lifecycle first.

## Then

When the investigation establishes supported meaning, capture it with `record`.
A read that establishes no new conclusion does not require a capture. Do not
record source text as a conclusion; record the supported statement established. A new or
semantically changed conclusion is capture, not self-publication, and may remain
pending separate review after the engineering task is complete.

Detail: [MCP reference](https://github.com/pontivus-com/span/blob/master/docs/mcp.md), [queries](https://github.com/pontivus-com/span/blob/master/docs/queries.md).
