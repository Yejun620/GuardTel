# 02 · Consistency-aware postprocessing

**Question:** How much does enforcing public mass and feasible byte sums improve an existing signed private release?

**Finding:** Sequential constraints reduced final COUNT MAE313.76→19.36 and SUM MAE84.877MB→0.627MB against elementary clamping. Joint weighted projection was worse than sequential on this query workload.

**Scope/status:** Completed CIDDS weeks2/3/4 rows[0,50000), with method selected on validation. These are established consistency ideas applied empirically, not a new DP algorithm.

## Read in this order

1. [CONSISTENCY_PROTOCOL.md](protocols/CONSISTENCY_PROTOCOL.md) — methods, accounting and frozen selection
2. [CONSISTENCY_PRIOR_ART.md](../../literature/CONSISTENCY_PRIOR_ART.md) — prior art and novelty boundaries
3. [CONSISTENCY_REVIEW.md](reviews/CONSISTENCY_REVIEW.md) — numerical/method review
4. [CONSISTENCY_RESULTS.md](results/CONSISTENCY_RESULTS.md) — completed findings

## Associated implementation

These files retain their original paths because completed experiments bind their locations and bytes.

| File | Role |
| --- | --- |
| [consistency.py](../../consistency.py) | Projection and feasibility constraints |
| [consistency_experiment.py](../../consistency_experiment.py) | Frozen experiment runner |
| [consistency_config.json](../../consistency_config.json) | Original configuration path |
| [consistency_analysis.py](../../report/consistency_analysis.py) | Historical supplementary analysis; do not rescore during browsing |
| [test_retention_consistency.py](../../../tests/test_retention_consistency.py) | Numerical regression tests |

## Frozen records and shared context

- [plan.json](../../protocols/consistency-v1/plan.json) — public frozen plan
- [source_manifest.json](../../report/consistency_figures/source_manifest.json) — figure provenance
- [test_errors.png](../../report/consistency_figures/test_errors.png) — completed figure

Use these records to inspect completed work. Do not rerun scored final evaluations, retune settings or alter recorded claims while treating them as untouched.

[All studies](../README.md) · [Research index](../../README.md) · [File structure](../../FILE_STRUCTURE.md)
