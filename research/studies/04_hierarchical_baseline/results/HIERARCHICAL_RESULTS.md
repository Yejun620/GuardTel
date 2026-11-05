# Literature-grounded hierarchical baseline — November 4, 2026

A new frozen comparison adds an established measurement-strategy family, plus a
non-private exact reduced-table reference. This closes the minimum baseline
addition requested for the focused literature review; AIM/Private-PGM packages
have NOT been reproduced and no state-of-the-art superiority is claimed.

## Method provenance and adaptations
Hay, Rastogi, Miklau and Suciu, “Boosting the Accuracy of Differentially Private
Histograms Through Consistency,” PVLDB2010, §4.1/Theorem3, supplies the hierarchical
measurement and least-squares consistency idea.
[Original author-hosted paper](https://people.cs.umass.edu/~miklau/assets/pubs/social/hay2010boosting.pdf).

Our implementation uses a public quaternary tree on lexicographically flattened
four-field cells, not the original paper's workload/dataset experiment. The
public grid has9,504 real leaves, padded to16,384, with7 nonroot levels. Root
N=50,000 is public. Every nonroot count level is measured once; under replace-one
adjacency the complete count-vector sensitivity is at most2L=14. At epsilon_count1
Laplace scale is14. Bottom-up inverse-variance fusion and top-down fixed-root
reconciliation implement weighted least squares.

Adaptations are explicit: discard known padding before projecting real leaves
onto the nonnegative fixed-N simplex, and release a separate clipped byte-SUM
vector with sensitivity2×byte_cap,epsilon_sum1. Its signed sums are clamped to
byte-bin bounds times corrected counts. Total ideal epsilon is2,delta0. The
nonlinear padding/simplex/SUM extensions do not inherit the original estimator's
unbiasedness/BLUE claims. Fixed-seed experiments are not production DP releases.
See HIERARCHICAL_METHOD.md for the algorithm and tests.

The flat comparator uses one signed real-leaf count vector at epsilon1, followed
by the same simplex/bin-bound postprocessing, and a separate signed sum vector
at epsilon1. Both match the public schema, clipping, N and query definitions.
The measurement geometries differ; there is no same-noisy-count-vector claim.
All strategy/tree construction state can be discarded once corrected leaves are
serialized. Serving counts corrected leaf arrays, bins and metadata only.

## Fresh blocks and freeze
Use rows[100000,150000) of external weeks2/3/4 for development/validation/test.
Those row indices were not scored in prior experiments; all three CSV members
were verified to contain enough rows without computing query truths. They are
record-index disjoint blocks, not independent networks or necessarily temporally
disjoint windows. The same1,456 public templates are reused per block.

Five fixed seeds7/17/27/37/47, branching4 and both budgets were frozen before
oracle scoring. Validation selected flat_consistent; that selection remains
unchanged in test evaluation. No branch/order/constraint tuning used test truth.

Plan SHA-256:
0029c4e27309a302cc6ad91fae630b48964b508fd78a94830b9afda8b33b2342

## Test results
Errors average over728 queries per aggregate and five seeds. MB is decimal.

| Representation | Count MAE | SUM MAE | Combined objective | Complete retained bytes |
|---|---:|---:|---:|---:|
| Corrected flat private synopsis (selected)|18.11|0.483MB|3.292|7,352–7,935|
| Hay-inspired hierarchical private synopsis|76.09|1.270MB|13.057|5,469–6,093|
| Exact reduced table, **NONPRIVATE**|0|0|not privacy-comparable|86,787|

The hierarchy is smaller but less accurate here. Both private methods fit16KiB;
these are cap-feasible comparisons, not equal-used-byte optimization. The full
array dimensions/serialization format agree, but sparsity differs after
projection, changing compression. The hierarchy's noisier leaf estimates may
lose more support; a smaller file is not automatically a better archive.

The exact reference stores all50k reduced/clipped/grouped four-field rows in a
compressed array plus public schema metadata. It answers from retained rows,
not a cached oracle. It is exact for THIS reduced estimand, not exact recovery
of all original telemetry fields. It is non-private and excluded from private
validation selection. Development/validation exact sizes were65,716/111,164
bytes, illustrating dataset-dependent compression; no BtrBlocks implementation
or strongest possible lossless compression claim is made.

This experiment supports the usefulness of corrected flat synopses relative to
this fixed hierarchy adaptation. It cannot show superiority to all hierarchical
strategies, optimized matrix mechanisms, AIM, or Private-PGM. Lexicographic4D
ordering and a predominantly sparse conditional workload need not favor a
one-dimensional range hierarchy. Exact published numerical reproduction was
not attempted.

## Validation and artifacts
Six new tests pass: independent constrained weighted-least-squares solution,
noiseless identity, public-root handling, zero archive, neighbor sensitivity,
mass/bounds/determinism. All existing research/team checks plus these tests
pass (58 total). Source/config/workload/ZIP hashes are frozen. Retained leaves
are reloaded before predictions. No previous experiment files were changed.

Source: hierarchical_baseline.py; experiment: run_hierarchical.py; settings:
hierarchical_config.json; local artifacts: runs/hierarchical-v1; version-control
plan copy: protocols/hierarchical-v1. Source blocks, predictions and raw-derived
oracles remain Git-ignored. The local environment/data requirements are in
MIGRATION.md.

```
../.venv/bin/python -m research.run_hierarchical freeze --out research/runs/hierarchy-new
../.venv/bin/python -m research.run_hierarchical construct --out research/runs/hierarchy-new
../.venv/bin/python -m research.run_hierarchical development --out research/runs/hierarchy-new
../.venv/bin/python -m research.run_hierarchical validation --out research/runs/hierarchy-new
../.venv/bin/python -m research.run_hierarchical test --out research/runs/hierarchy-new
```

The third50k blocks are now scored. Further tuning requires a new protocol and
must not claim that these same blocks remain untouched.
