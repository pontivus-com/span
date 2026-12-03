# Functional Pyramid Version-4 worked example

A neutral, installation-independent example of one domain implemented in
several subtrees. The owner supplies Version-2 classification under
[technical design §17.2](technical-design.md#172-functional-pyramid-initialization-import).
Span derives Version-4 declaration sources and the navigation bootstrap;
these are not additional authoring inputs.

The root source declares broad goals and foundations.

```json
{
  "version": 4,
  "source_id": "repo-a:repository",
  "kind": "repository",
  "scope": ".",
  "documents": [
    {"repository_id": "repo-a", "document_ref": "docs/goals.md"},
    {"repository_id": "repo-a", "document_ref": "docs/invariants.md"}
  ],
  "placements": [
    {
      "document": {"repository_id": "repo-a", "document_ref": "docs/goals.md", "layer": "P0"},
      "scope": ".",
      "excluded_subtrees": [],
      "governing_placements": ["ROOT"]
    },
    {
      "document": {"repository_id": "repo-a", "document_ref": "docs/invariants.md", "layer": "P1"},
      "scope": ".",
      "excluded_subtrees": [],
      "governing_placements": [
        {
          "declaring_repository_id": "repo-a",
          "document": {"repository_id": "repo-a", "document_ref": "docs/goals.md", "layer": "P0"},
          "scope": "."
        }
      ]
    }
  ]
}
```

One functional design document governs the billing domain implemented in
backend and frontend directories. Its owner declares two coverage entries in
one classification row. The derived area sources both reference the same
canonical document; the backend entry excludes an independent legacy subtree.

```json
{
  "version": 4,
  "source_id": "repo-a:src/billing",
  "kind": "area",
  "scope": "src/billing",
  "documents": [
    {"repository_id": "repo-a", "document_ref": "docs/billing-design.md"}
  ],
  "placements": [
    {
      "document": {"repository_id": "repo-a", "document_ref": "docs/billing-design.md", "layer": "P3"},
      "scope": "src/billing",
      "excluded_subtrees": ["src/billing/legacy"],
      "governing_placements": [
        {
          "declaring_repository_id": "repo-a",
          "document": {"repository_id": "repo-a", "document_ref": "docs/invariants.md", "layer": "P1"},
          "scope": "."
        }
      ]
    }
  ]
}
```

```json
{
  "version": 4,
  "source_id": "repo-a:web/billing",
  "kind": "area",
  "scope": "web/billing",
  "documents": [
    {"repository_id": "repo-a", "document_ref": "docs/billing-design.md"}
  ],
  "placements": [
    {
      "document": {"repository_id": "repo-a", "document_ref": "docs/billing-design.md", "layer": "P3"},
      "scope": "web/billing",
      "excluded_subtrees": [],
      "governing_placements": [
        {
          "declaring_repository_id": "repo-a",
          "document": {"repository_id": "repo-a", "document_ref": "docs/invariants.md", "layer": "P1"},
          "scope": "."
        }
      ]
    }
  ]
}
```

## Initialization ingress

Supply the Version-2 Functional Pyramid classification document for each
explicitly selected member, using the exact grammar in
[technical design §17.2](technical-design.md#172-functional-pyramid-initialization-import).
The examples above are produced by Span, not additional inputs. The existing
Version-2 navigation bootstrap and direct member intent name the derived
whole-document sources; initialization constructs both automatically. See
[Install](install.md) for the governed initialization command and its status.

## Exact applicable hierarchy

| Directory | Applicable documents |
| --- | --- |
| `.` | Goals, invariants |
| `src/billing` or `src/billing/persistence` | Goals, invariants, billing design |
| `src/billing/legacy` | Goals, invariants |
| `web/billing/components` | Goals, invariants, billing design |
| `src/search` | Goals, invariants |

A semantic scope covering both billing locations returns the billing document
once with both applicable coverage witnesses. No P2 or P4 documents were
declared in this example; absent layers are not manufactured.

## Verify the example

- The structural validator returns no finding for this source set.
- Exact directory and multi-path selections match the table and deduplicate
  canonical authority without losing applicable witnesses.
- Unsupported pre-Version-4 declarations are candidate validation failures.
- The corrected source, installer and runtime acceptance remain open under
  PY-01–05; this worked example is target design, not executed evidence.
