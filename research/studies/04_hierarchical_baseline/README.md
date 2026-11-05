# 04 · Hierarchical histogram baseline

**Question:** Does a literature-grounded hierarchy provide a better retained-size/utility tradeoff than corrected flat summaries?

**Finding:** The hierarchy was smaller but less accurate: final COUNT MAE76.09 /SUM MAE1.270MB versus18.11 /0.483MB for corrected flat. The exact reduced-table reference was nonprivate.

**Scope/status:** Completed CIDDS weeks2/3/4 rows[100000,150000). This is a fixed-root,4D-order,nonnegative,count/SUM adaptation, not the original paper’s numerical reproduction or a general BLUE claim.

## Read in this order

1. [HIERARCHICAL_METHOD.md](methods/HIERARCHICAL_METHOD.md) — method and adaptation boundaries
2. [WORKLOAD_PRIOR_ART.md](../../literature/WORKLOAD_PRIOR_ART.md) — literature context
3. [HIERARCHICAL_RESULTS.md](results/HIERARCHICAL_RESULTS.md) — completed size/error comparison

## Associated implementation

These files retain their original paths because completed experiments bind their locations and bytes.

| File | Role |
| --- | --- |
| [hierarchical_baseline.py](../../hierarchical_baseline.py) | Hierarchy release/reconstruction |
| [run_hierarchical.py](../../run_hierarchical.py) | Frozen hierarchical runner |
| [hierarchical_config.json](../../hierarchical_config.json) | Original configuration path |
| [test_retention_hierarchical.py](../../../tests/test_retention_hierarchical.py) | Hierarchy and accounting tests |

## Frozen records and shared context

- [plan.json](../../protocols/hierarchical-v1/plan.json) — public frozen plan
- [REPORT.md](../../report/REPORT.md) — study-level interpretation

Use these records to inspect completed work. Do not rerun scored final evaluations, retune settings or alter recorded claims while treating them as untouched.

[All studies](../README.md) · [Research index](../../README.md) · [File structure](../../FILE_STRUCTURE.md)
