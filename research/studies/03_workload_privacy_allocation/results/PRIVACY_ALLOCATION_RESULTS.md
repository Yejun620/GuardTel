# Workload-aware privacy allocation — November 4, 2026

## Outcome of the five-minute experiment
Implemented, independently reviewed and evaluated three marginal privacy-budget
policies against the corrected full4D synopsis baseline.60 policy/seed/archive
releases completed;52 research/team tests pass. Validation selected full_grid,
and that choice was preserved for the held-out block. The public-workload
heuristics did not improve this experiment's utility or storage.

| Test policy | COUNT MAE | SUM MAE | Combined objective |
|---|---:|---:|---:|
| Uniform marginal allocation |24.17|2.923MB|4.916|
| Workload-frequency allocation |24.35|2.924MB|5.013|
| Workload×cell allocation |25.05|3.581MB|5.056|
| **Corrected full4D baseline (selected)** |**19.40**|**0.687MB**|**3.441**|

Errors average over728 queries per aggregate and five fixed release seeds.
MB denotes decimal million bytes. The frozen objective averages stabilized
relative MAE equally across COUNT and SUM, with floors1 flow/1,048,576 bytes.
It is a ratio, not accuracy percent. These are descriptive results, not proof
that workload-aware allocation cannot help in general.

## Parallel work and scope
One agent implemented allocation formulas, mechanisms and tests; another froze
the archive protocol and verified source-block availability; a third independently
reviewed budget arithmetic, constraints and limitations. The parent integrated
the phased runner, executed selection/evaluation and verified artifact reload.
No network download or neural training was needed.

This is a bounded first implementation of the workload-aware direction, not a
full AIM-style private adaptive workload optimizer or a literature novelty claim.
It keeps the existing corrected4D synopsis as a strong comparator rather than
only comparing with the earlier weak nonnegative-clamping baseline.

## Source blocks and freeze
The completed consistency experiment already scored the first50k records in
external weeks2/3/4. This experiment uses the NEXT50k: zero-based CSV data rows
[50000,100000) of each member, with roles development/validation/test respectively.
The blocks are record-index disjoint from prior data. They are NOT temporally
independent: file order is not strictly chronological, and timestamp spans
can overlap prior first50k windows. All1,456 public query definitions are reused
as archive replication; no unseen-query-identity claim is made.

Public schema: four protocol categories, six port groups, byte cap1,048,576,
packet cap65,536, public log16-base bins plus original development endpoints.
N=50,000 is explicitly public. The same query clipping/units are used for all
methods and the offline oracle. Five seeds7/17/27/37/47 are all reported.

Frozen plan SHA-256:
62b3cf53b6ea04b6adffb819d31688ebdbe0e8c3d723af0db0fa0daf4a4dc752

The first construction attempt stopped on a strict integer-equality assertion:
converting decimal M-suffixed bytes to integers can leave floating-point residue.
Before ANY new oracle scoring, parsing was changed to accept only residue within
1e-6 byte and round to the intended integer. A new v2 plan/code freeze was made.
The partialv1 run is retained locally as superseded; it has no oracle evaluations.
No policy was tuned from this repair or from new test errors.

## Mechanisms and public allocations
The marginal catalog contains four triples of the four schema fields, covering
all queries with up to three predicate fields. Route to ONE covering table with
fewest public cells and lexical tie-break; never add overlapping answers.

Each marginal mechanism spends total epsilon2: half for counts and half for
bounded byte sums, divided across the four tables by positive public weights.
Under ideal replace-one fixed-N accounting, count vector sensitivity<=2 and
byte-sum vector sensitivity<=2×byte_cap. Per table, both count and sum receive
weight_j×2/2. The ledger sums exactly to2 within numerical tolerance.

The allocation functions use ONLY public query definitions, routing and table
cell counts, with a positive one-query pseudocount. Let q_j be routed frequency
and k_j table cell count:
- uniform: weights1/4.
- frequency: weights proportional to sqrt(q_j+1).
- cell_weighted: weights proportional to cbrt((q_j+1)*k_j).

These are explicit heuristics, not optimal-allocation guarantees. Noise scales
change with allocated budgets. Stable per-table RNG streams provide common
standard noise draws across the three policies for controlled comparisons.
The full4D baseline is a different measurement geometry, so its noise vector
cannot be identical; it has the same total budget, schema, clipping and queries.

Every table projects its signed noisy counts to publicN and clamps sums to its
byte-bin bounds when bytes are a dimension, otherwise to globalcap×count.
This is deterministic postprocessing. Independently measured marginals may
still disagree on overlapping subsets; only their total counts necessarily
agree. No global cross-marginal consistency solver was added.

Execution policy names frequency/cell_weighted correspond to the descriptive
public_workload/workload_cells aliases in the config. The frozen executable
plan and engine formulas control the actual comparison.

## Selection, storage and validation
Selection/predictions are constructed before scoring new oracles. Development
and then validation are evaluated in separate phases. Validation mean objectives
are5.167 uniform,5.269 frequency,5.356 cell_weighted and3.536 full_grid, selecting
full_grid. Test scoring checks the validation result hash and keeps that choice.
No raw-dependent allocation weights, final reselection or lucky-seed choice occurs.

Across all three blocks, complete sizes (compressed retained arrays, public bins,
label/schema/budget/routing metadata) are:

| Policy | Retained bytes |
|---|---:|
| Uniform |11,328–12,547|
| Frequency |11,320–12,589|
| Cell-weighted |11,518–12,774|
| Corrected full4D |7,726–8,507|

All fit16KiB. This is a same-privacy-budget feasibility comparison, not optimized
equal-used-size curves. Direct marginal measurement incurs budget fragmentation
across four overlapping tables. In this case, consistency-corrected full4D
measurement avoids that split and remains both smaller and more accurate.

Verified all60 releases cover all1,456 queries with finite outputs; every marginal
ledger totals2; a cold retained-array/metadata reload reproduces all1,456 answers.
Agent tests check normalized positive budgets, deterministic public allocation,
constraint bounds and routing. Independent review found no blocking issue.
The existing49 tests plus3 allocation tests all pass.

## Privacy and interpretation limits
The ideal per-policy budget ledger is not a production DP certification.
Fixed seeded NumPy experiments and common randomness across alternatives cannot
be published jointly while claiming a single epsilon2 guarantee. Multiple seed/
policy measurements of the same raw archive require appropriate composition
and secure independent randomness for a real release. No user/IP-level privacy,
sampling amplification or protection of the complete CIDDS source is claimed.

There is one external-server dataset, three record-block roles and five noise
realizations, not five independent traffic archives. Test data have now been
scored and cannot remain untouched for later tuning. No statistical significance
or universal allocation superiority claim is made. Stronger adaptive/private
workload optimizers, additional datasets and global marginal reconciliation
remain future comparisons.

## Artifacts and reproduction
- privacy_allocation.py: allocation/measurement engine.
- run_privacy_allocation.py: freeze, construction, isolated oracle scoring.
- privacy_allocation_config.json / PRIVACY_ALLOCATION_PROTOCOL.md: public plan.
- PRIVACY_ALLOCATION_REVIEW.md: independent review.
- tests/test_retention_allocation.py: allocation correctness checks.
- protocols/privacy-allocation-v2/: version-control freeze copies.
- runs/privacy-allocation-v2/: local ignored releases, hash records, predictions,
  raw-derived offline oracles and per-role metrics/strata.

From GuardTel root with the local environment/data, use a NEW output directory:

```
../.venv/bin/python -m research.run_privacy_allocation freeze --out research/runs/allocation-new
../.venv/bin/python -m research.run_privacy_allocation construct --out research/runs/allocation-new
../.venv/bin/python -m research.run_privacy_allocation development --out research/runs/allocation-new
../.venv/bin/python -m research.run_privacy_allocation validation --out research/runs/allocation-new
../.venv/bin/python -m research.run_privacy_allocation test --out research/runs/allocation-new
```

The timeboxed implementation/comparison is complete. A broader claim about the
whole workload-allocation literature, certified privacy or universally optimal
allocation is outside this five-minute experiment.
