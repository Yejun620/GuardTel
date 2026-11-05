# 01 · Generator plus summary retention

**Question:** Does a compact generator plus selected summaries improve conditional COUNT/SUM answers under a complete retained-state cap?

**Finding:** The original hybrid did not demonstrate an advantage. At32KiB it behaved like generator-only; at64KiB it behaved like summary-only. Counts and sums favored different representations.

**Scope/status:** Completed CIDDS week1 research, including reduced reproduction, attribution, representations, marginal diagnostics, hybrid selection and final scoring. It is separate from the later archive-block studies and the team GuardTel gate.

## Read in this order

1. [REPRODUCTION.md](methods/REPRODUCTION.md) — reduced CPU reproduction and explicit deviations
2. [ATTRIBUTION.md](results/ATTRIBUTION.md) — where distortion appeared before neural training
3. [REPRESENTATION_RESULTS.md](results/REPRESENTATION_RESULTS.md) — representation controls; FOUR_FIELD_RESULTS.md and MARGINAL_RESULTS.md add detail
4. [WORKLOAD.md](protocols/WORKLOAD.md) — public development/validation/final query-family rules
5. [HYBRID_V2_RESULTS.md](results/HYBRID_V2_RESULTS.md) — hybrid design and complete storage accounting
6. [VALIDATION_RESULTS.md](results/VALIDATION_RESULTS.md) — configuration selection
7. [FINAL_FREEZE.md](protocols/FINAL_FREEZE.md) — pre-final freeze record
8. [FINAL_RESULTS.md](results/FINAL_RESULTS.md) — final outcomes
9. [HYBRID_REPORT_2026-11-04.md](results/HYBRID_REPORT_2026-11-04.md) — topic-level synthesis

## Associated implementation

These files retain their original paths because completed experiments bind their locations and bytes.

| File | Role |
| --- | --- |
| [reproduce.py](../../reproduce.py) | Reduced upstream-family reproduction |
| [attribute_loss.py](../../attribute_loss.py) | Loss attribution controls |
| [representations.py](../../representations.py) | Alternative retained representations |
| [marginals.py](../../marginals.py) | Low-dimensional summaries |
| [hybrid.py](../../hybrid.py) | Hybrid routing |
| [run_hybrid_v2.py](../../run_hybrid_v2.py) | Historical hybrid experiment |
| [validation.py](../../validation.py) | Validation and selection |
| [final_evaluation.py](../../final_evaluation.py) | Closed final evaluator |

## Frozen records and shared context

- [plan.json](../../protocols/final-v1/plan.json) — public frozen final plan
- [manifest.json](../../workloads/v1/manifest.json) — public workload metadata
- [02_RETENTION_RESEARCH_PROPOSAL.md](../../docs/background/02_RETENTION_RESEARCH_PROPOSAL.md) — original research proposal

Additional results in `results/` include pilot, four-field, marginal and first-hybrid reports. `reviews/AUDIT.md` records the initial reproduction audit. Novelty and deployable end-to-end DP were not established.

Use these records to inspect completed work. Do not rerun scored final evaluations, retune settings or alter recorded claims while treating them as untouched.

[All studies](../README.md) · [Research index](../../README.md) · [File structure](../../FILE_STRUCTURE.md)
