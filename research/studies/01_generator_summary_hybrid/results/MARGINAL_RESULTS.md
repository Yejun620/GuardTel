# Lower-dimensional retention summaries — November 4, 2026

Completed 12 configurations: two marginal bundles × direct/projected variants
× seeds 7,17,27, on the same CIDDS archive. All 92 development aggregate queries
are covered; validation and final-test oracle answers were not evaluated.

The development bundle contains protocol×port, byte-bin and packet-bin tables.
The all-pairs bundle contains all six two-field combinations. Public log edges
are reused from the four-field experiment. Each table stores counts and bounded
byte sums. Serving selects one fully covering table with fewest cells and a
lexical tie-break, based only on public shape; it never adds overlapping tables.

For each direct alternative, total epsilon=2 is split evenly between count and
sum vectors and then evenly across tables. Each vector's replace-one sensitivity
is at most 2 or 2×byte_cap respectively. Counts/sums are clamped nonnegative;
sums are bounded by cap×noisy count. This is ideal-mechanism accounting under
public fixed N and public domains, not production DP certification of the
seeded experimental implementation. Multiple alternative releases from the
same real private archive would compose; they cannot all be published at cost 2.

Projected alternatives are deterministic marginals of the existing noisy full
4D releases. They spend zero additional privacy budget and require no raw data.
They serve as an explicit check of the original proposal's limitation: summaries
computed after a lossy release cannot restore information already destroyed.

| Alternative | Complete bytes | Mean COUNT absolute error | Mean SUM absolute error |
|---|---:|---:|---:|
| Direct development marginals | 3,259–3,282 | 10.25 | 5.23 MB |
| Direct all-pairs marginals | 10,690–10,834 | 38.90 | 20.81 MB |
| Projected development marginals | 3,599–3,605 | 1,479.25 | 407.42 MB |
| Projected all-pairs marginals | 16,937–16,954 | 1,479.25 | 407.42 MB |

Errors average over 46 queries per aggregate and three seeds, including empty
and overlapping queries. Sizes include compressed arrays, bins, schema labels,
clipping, budgets and serving metadata. The direct development bundle fits 4KB;
direct all-pairs fits 16KB; projected all-pairs needs the 64KB cap.

Projection preserves the covered full-grid answers numerically, while reducing
retained size. It therefore does not improve their accuracy. Direct marginals
substantially reduce the noise/empty-cell penalty on this development workload.
The bundle tailored to development families covers no validation or final
triple-filter family; all-pairs can cover validation pairs but not final triples.
Those are schema observations, not scoring. Better development errors are not
proof of generalization or of superiority at matched full-workload coverage.

This strengthens the summary-only baseline and shows that privacy-stage workload
allocation matters. It does NOT establish a successful generator+summary hybrid.
Any hybrid must compare the same released input/total privacy budget and count
all retained state; adding fresh raw-derived summaries costs privacy budget.

Artifacts: research/runs/marginals-v1/results.json and per-run marginals.npz plus
metadata.json. Config/source/workload hashes and per-query routes/answers are
recorded. Tests check budget subdivision, exact noiseless sums, deterministic
single-summary aggregation, unsupported combinations and projection invariance.

Next: implement the original uniform/discrepancy-selected retention comparison
as postprocessing of one common release, with a generator fallback and byte-cap
accounting. Retain these stronger direct-marginal controls as separately budgeted
mechanisms, rather than presenting their extra raw access as free information.

## Follow-up completed
The first same-input retention hybrid comparison is implemented and scored on
development only; see HYBRID_RESULTS.md. It improves counts but worsens sums
relative to generator-only and does not establish overall hybrid superiority.
