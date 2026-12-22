# Beta 6 acceptance and evidence

## Candidate testing, 22 December 2026

The designated tester exercised installed `1.0.0b6` builds with isolated
copies of a working two-repository installation. The owner accepted the
functional results, including the corrected contention cases. This evidence
precedes the final release-branch commit. Verify that build separately. These
measurements describe that workload. Timings include queue time and exclude
instrumentation.

| Check | Observed result |
|---|---|
| Responsiveness | Warm lookups took 35–60 ms and queued warm lookups 83–141 ms, within the 250 ms target. Cold lookups took 399–499 ms. |
| Batch delivery | Five related lookups took 61–80 ms grouped versus 138–306 ms separately. All 20 comparisons matched after expanding shared placements. Reduced page budgets preserved order and references. |
| Governance | Placements matched the accepted declaration version. Separate instrumentation found no document body reads for orientation and detected explicit evidence reads. |
| Knowledge lifecycle | A controlled source change invalidated a curated Answer. Recording and replay preserved the original receipt across maintenance. |
| Transport | Tool listing completed during a slow ask. The session remained usable after cancellation. |
| Storage | Offline upgrade advanced installation schema 2 to 3 without changing either repository database. A rollback rehearsal restored the originals. Ordinary lookups left expired records in place. Two explicit cleanup runs removed 30 records and then zero. |

The first contention test exposed an internal error. On the corrected
installed adapter, opening a locked repository and reading an already-open
locked repository both returned `Unavailable` with retry guidance. Both
lookups recovered in the same session after unlock. The initial corrected
run did not verify those two cases over stdio.

See the [functional acceptance matrix](functional-acceptance.md) for test
owners. The [release record](implementation-plans/1.0.0-beta6.md) separates
candidate checks from publication. Commit-specific results belong with
the CI run and pull request. Prior evidence is in [acceptance history](acceptance-history.md).
