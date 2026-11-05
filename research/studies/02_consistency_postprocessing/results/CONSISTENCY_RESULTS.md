# Consistency-aware private summaries — November 4, 2026

## Outcome
The fresh-archive experiment is complete. Enforcing a public count total and
public byte-bin sum bounds substantially improves the tested noisy synopsis.
The simpler sequential correction is selected on the validation archive and
remains better than joint weighted projection on the held-out archive.

On the first50,000 external-server week4 flows, mean errors over728 queries per
aggregate and five paired release seeds are:

| Method | COUNT MAE (flows) | SUM MAE (MB) | Frozen combined objective |
|---|---:|---:|---:|
| Baseline: nonnegative counts, global-cap sum bounds |313.76|84.877|97.148|
| Count simplex, global-cap sum bounds |19.36|5.847|5.045|
| **Count simplex, byte-bin sum bounds (selected)** |**19.36**|**0.627**|**3.456**|
| Joint noise-weighted consistency projection |19.48|0.904|3.552|

Compared with baseline, the selected method reduces count MAE93.83%, SUM
MAE99.26% and the combined objective96.44%. These are descriptive reductions
for this archive/workload and baseline, not a general guarantee or a significance
test. Relative-error objectives remain large for some small groups.

This is a positive result for the private-synopsis direction of the proposal.
It does not overturn the previous negative/mixed generator-plus-summary result
or establish that consistency projection is a new research contribution.

![Fresh archive test errors](../../../report/consistency_figures/test_errors.png)

Bars average five release seeds; points are their means. Both axes are logarithmic.
There are no neural training seeds or synthetic-serving draws in this experiment.
The test set is a fresh ARCHIVE with reused public query templates, not a claim
of new unseen query identities.

## Implementation and agent roles
Three agents worked in parallel: method implementation/tests, protocol design/
archive verification, and independent numerical/methodological review. The
parent integrated the runner, enforced the phase separation and ran/reported
the experiments. Independent review found no substantive numerical error and
recorded limitations in CONSISTENCY_REVIEW.md.

- consistency.py: deterministic simplex and joint projection, feasibility tests.
- consistency_experiment.py: freeze, signed release construction, predictions,
  separate development/validation/test oracle evaluation.
- consistency_analysis.py: supplementary descriptive metrics, size/cap checks,
  retained-only reload/timing checks and figure generation.
- consistency_config.json and CONSISTENCY_PROTOCOL.md: fixed protocol.
- tests/test_retention_consistency.py: eight numerical/method correctness tests.

## Fixed fresh-archive protocol
The prior scored week1 retention final set is not used to select these methods.
Each archive has public fixed N50,000; use its first50,000 rows in file order:

| Role | Official CIDDS external-server member | Actual timestamp span |
|---|---|---|
| Development | week2 |2017-03-22 to2017-03-24|
| Validation | week3 |2017-04-05 to2017-04-08|
| Held-out test | week4 |2017-04-12 to2017-04-14|

Each archive uses all1,456 existing public COUNT/SUM query definitions. Schema
and clipping are unchanged: four protocol categories, six destination-port
groups, byte cap1,048,576 and packet cap65,536. Public16-base log bins include
endpoints from the original development query definitions only. All queries
are covered by disjoint full cells, including packet and triple-field filters.
The archives are partly emulated CIDDS traffic from one external server, not
independent networks or representative production samples.

The plan and code/config/workload/ZIP hashes were frozen before any new archive
query truths were scored. Phase1 constructs a signed noisy release and all
method predictions; phase2 separately reads raw data for offline scoring.
Development then validation were scored without changing the frozen methods.
Validation picked sequential (objective3.936 vs joint4.054). Its result hash was
checked before week4 truths were computed; selection was not repeated on test.

Plan SHA-256:
9d9ae9fe54fd290594f43db90a8ee358174e066a8c6afa15aed9299754eda408

The embedded plan/config is controlling; protocol Markdown is descriptive and
was not included in the code-hash map. This is a local engineering freeze,
not external preregistration. It is an honest new archive replication following
previous experimentation, not a fresh untouched literature benchmark.

## Paired measurements and postprocessing
For each archive and seed7/17/27/37/47, form one4D count vector and one clipped
byte-sum vector on a fixed public Cartesian grid. Keep SIGNED noisy counts and
sums, before nonnegative clipping. All four methods use that same pair; release
hashes verify pairing. No method sees original rows or oracle answers.

Under ideal Laplace arithmetic/randomness, replace-one adjacency gives count
L1 sensitivity2 and sum L1 sensitivity<=2×byte_cap. Allocate epsilon1 to each
vector, ideal total2,delta0. Correction is deterministic postprocessing of that
one release, adding no measurements or privacy budget. Fixed public N is an
explicit assumption; deriving a confidential N from raw data would require its
own treatment. Public cell domains/bounds are not learned from observed support.

The same experimental RNG seed coordinates are reused across windows, creating
common random numbers and correlated noise effects. Fixed seeded NumPy runs
and shared randomness across archived releases are NOT a jointly private
publication mechanism. Floating-point and secure-randomness behavior are not
hardened or independently certified. Five seed alternatives on the same real
archive cannot all be published as though their total cost were epsilon2.

### Sequential correction
Project signed counts c0 onto the nonnegative simplex sum(c)=N using Euclidean
projection. Given corrected count c in integer byte bin[lo,upper), clamp its
signed noisy byte sum to[lo*c,(upper-1)*c]. The global-only ablation instead
uses[0,byte_cap*c]. This isolates the benefit of cell-specific byte information.

### Joint correction
Minimize the convex weighted squared measurement discrepancy, with count and
sum residuals divided by their respective Laplace noise scales, subject to
count nonnegativity, sumcounts=N and the same cell-specific sum constraints.
In normalized coordinates, each cell's feasible set is a2D wedge. Closed-form
wedge projection plus scalar-dual bisection enforces total mass.

This inverse-noise-variance L2 objective is NOT the Laplace L1 maximum-likelihood
objective. Its better measurement-space fit does not guarantee better query
utility. The simpler sequential method has better average query errors here.
Projected counts are fractional: feasibility is a convex relaxation, not a
claim that the arrays realize an integer-valued original table.

All overlapping summaries are marginals of ONE corrected joint array. Shared
counts and sums therefore agree algebraically. This does not solve the separate
problem of reconciling independently measured noisy marginal tables.

## Additional results and limitations
On week4, sequential per-query count median absolute error is8.13 flows and
sum median17,430 bytes, versus baseline137.97 flows and37.91MB. By source support,
the same728 predicate instances comprise448 zero,135 rare(1..50),145 common.

| Stratum | Baseline count MAE | Sequential count MAE | Baseline SUM MAE | Sequential SUM MAE |
|---|---:|---:|---:|---:|
| Zero |205.46|10.18|53.91MB|0.242MB|
| Rare |353.27|13.82|92.89MB|1.237MB|
| Common |611.57|52.89|173.08MB|1.246MB|

Thus enforcing constraints does not make empty/rare-group answers reliable by
itself. Every seed improves markedly against baseline, but five repeats and
one held-out archive do not support broad statistical/generalization claims.
No post-test hyperparameter tuning, novelty claim or generator retraining was
performed. We have not compared against optimized graphical, AIM-style or
other existing consistency mechanisms; prior-art positioning remains open.

## Storage, numerical checks and runtime
Across all three archives, complete retained sizes (array file plus full serving
schema/metadata) are:

| Method | Retained bytes | Fits all seeds at16KiB? |
|---|---:|---|
| Baseline clamp |62,159–65,324|No (fits64KiB)|
| Simplex + global bounds |6,408–7,869|Yes|
| Sequential bin bounds |7,682–9,644|Yes|
| Joint projection |8,003–9,834|Yes|

Same dense array shapes and compressed format are used. Simplex correction
sets many noisy empty cells to zero, improving compression. No original rows,
signed measurements, seeds, oracle, solver diagnostics or persisted synthetic
cache are needed in a serving bundle. Serialized size reduction is format/
sparsity-dependent, not a claim about arbitrary retention encodings.

All60 releases passed pairing/full-query coverage and finite-output checks.
Constrained releases have count-total residual at most1.46e-11 and reported
zero cell-bound violations. Joint weighted objective is no larger than the
sequential objective on each paired input. Independently derived marginals
agree with joint-array query answers within numerical tolerance.

Mean in-process correction time across15 inputs is about0.14ms for baseline,
0.48ms for count-only,0.58ms sequential and5.18ms joint. These timings exclude
source construction, serialization and query execution. A retained-only seed7
batch of all1,456 queries takes approximately23–24ms on week4, with three repeats
per method. This is a single-process local microbenchmark, not an API latency
or total-memory study. Supplementary records retain all timings.

49 tests pass, including independent small dense-search verification of joint
projection, large9,504-cell/N50k numerical checks, identity, no mutation,
singleton bins, zero N, negative measurements and deterministic outputs. An
independent100-case randomized review found no substantive algorithm error.

## Reproduction and next decision
From GuardTel root, with the local CIDDS ZIP and environment described in
MIGRATION.md, choose a NEW output directory:

```
../.venv/bin/python -m research.consistency_experiment freeze --out research/runs/consistency-new
../.venv/bin/python -m research.consistency_experiment construct --out research/runs/consistency-new
../.venv/bin/python -m research.consistency_experiment development --out research/runs/consistency-new
../.venv/bin/python -m research.consistency_experiment validation --out research/runs/consistency-new
../.venv/bin/python -m research.consistency_experiment test --out research/runs/consistency-new
MPLCONFIGDIR=/private/tmp/guardtel-mpl ../.venv/bin/python -m research.consistency_analysis --run research/runs/consistency-new
```

The current local run is research/runs/consistency-v1. It contains plan/hash,
paired signed measurements, retained releases, predictions, per-role offline
oracle files, hashed evaluations, supplementary metrics and source provenance.
The tree is Git-ignored and must stay outside serving. Version-control plan
copies are under protocols/consistency-v1; PNG/SVG figures and source hashes
are under report/consistency_figures. No frozen earlier experiment is changed.

The consistency feature and fresh-window test are complete. Next research work
should compare these corrected summaries with strong alternative private
representations and, only under a new protocol, test whether they improve the
retention hybrid. Weeks2/3/4 have now been used and must not be described as
untouched test archives for further tuning. The positive finding belongs to
this constraint-aware synopsis experiment, not retroactively to the failed
hybrid hypothesis or the GuardTel Answer/Abstain gate.
