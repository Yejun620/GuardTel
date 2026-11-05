# 03 · Workload-aware privacy allocation

**Question:** Do public-workload frequency or cell-count heuristics allocate a fixed privacy budget better than a corrected full-grid release?

**Finding:** The tested heuristics did not beat corrected full-grid. On the final block, full-grid scored19.40 COUNT MAE /0.687MB SUM MAE versus24.17 /2.923MB for uniform triples.

**Scope/status:** Completed CIDDS weeks2/3/4 rows[50000,100000). These fixed heuristics are not AIM or an optimized matrix mechanism; their failure does not refute workload-aware methods generally.

## Read in this order

1. [PRIVACY_ALLOCATION_PROTOCOL.md](protocols/PRIVACY_ALLOCATION_PROTOCOL.md) — budget ledger and policies
2. [WORKLOAD_PRIOR_ART.md](../../literature/WORKLOAD_PRIOR_ART.md) — broader literature and claim boundaries
3. [PRIVACY_ALLOCATION_REVIEW.md](reviews/PRIVACY_ALLOCATION_REVIEW.md) — review findings
4. [PRIVACY_ALLOCATION_RESULTS.md](results/PRIVACY_ALLOCATION_RESULTS.md) — completed outcomes

## Associated implementation

These files retain their original paths because completed experiments bind their locations and bytes.

| File | Role |
| --- | --- |
| [privacy_allocation.py](../../privacy_allocation.py) | Public weighting and releases |
| [run_privacy_allocation.py](../../run_privacy_allocation.py) | Frozen allocation runner |
| [privacy_allocation_config.json](../../privacy_allocation_config.json) | Original configuration path |
| [test_retention_allocation.py](../../../tests/test_retention_allocation.py) | Accounting/strategy regression tests |

## Frozen records and shared context

- [plan.json](../../protocols/privacy-allocation-v2/plan.json) — current completed frozen plan
- [REPORT.md](../../report/REPORT.md) — cross-study context; different source blocks stay separate

Allocation-v1 was superseded before final-oracle scoring; preserve its historical local artifacts. The completed study is allocation-v2.

Use these records to inspect completed work. Do not rerun scored final evaluations, retune settings or alter recorded claims while treating them as untouched.

[All studies](../README.md) · [Research index](../../README.md) · [File structure](../../FILE_STRUCTURE.md)
