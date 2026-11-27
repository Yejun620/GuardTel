# First integrated-retention development pilot — 2026-11-12

**Outcome: the initial learned gate provides no additional coverage beyond exact summaries.**

One trained non-private model (seed42); three fresh 20k-row CPU draws (generation seeds 91001, 91002, 91003). No new training and no GPU job.

480 public-template queries / 160 predicate groups: 264 fit, 93 calibration, 123 development-assessment queries. The source archive overlaps model training; this is not final or record-held-out performance.

| Same-artifact policy | Answered / 123 | Unsafe answers | Unsafe / answered |
|---|---:|---:|---:|
| model_only | 89 | 18 | 20.2% |
| table_only | 89 | 19 | 21.3% |
| summary_only | 12 | 0 | 0.0% |
| fixed_summary_model | 90 | 13 | 14.4% |
| selection_only | 90 | 13 | 14.4% |
| guardtel | 12 | 0 | 0.0% |

Unsafe = smoothed q-error > 2. These rows have different answer coverage; **they do not establish superiority at matched coverage**. Undefined MEAN answers are withheld. The support/variance/count-projection baselines all abstained at the fixed calibration target.

## What the negative result means

- Calibration had only 24 positive-support, defined queries out of 93 for each approximate source. The best learned-score prefix accepting at least 8 queries still had 75.0% (table) / 73.9% (model) unsafe answers. The 10% empirical target yielded no eligible cutoff.
- This is not evidence that rejecting everything is a successful gate. The gate matches summary-only coverage and retains substantially more state.
- Source selection without abstention kept the same 13 unsafe answers as fixed summary-first → model routing. Its source switches did not establish incremental value.
- Many answers are true zeros or undefined means; median q-error=1 conceals poor behavior on the remaining positive cases. See local diagnostics.json for aggregate and support strata.
- Exact non-private summary answers are expected by construction and are not claimed as a contribution.

## Concrete raw-free example

| UDP + destination port 53: SUM(IN_BYTES) | Value |
|---|---:|
| Fixed generated table | 15,140,694 |
| Three fresh model draws, average estimate | 15,492,259 |
| Retained exact summary selected by router | 430,535 |

The online check blocked reads from the original CSE310 checkout and reference/evaluator filenames. It used only the personal clone, retained profile and frozen runtime.

## Resources

- Full same-artifact profile: **43,462,930 bytes (41.45 MiB)**, including all decoder/ANN files, table, summary, policy and metadata; cap 48 MiB.
- Compact summary: 1,297 bytes; fixed table: 562,848 bytes. Independent budget-optimized profiles remain future work.
- CPU model/profile load: 5.77s; 60k fresh generation: 22.36s in the benchmark. A second boundary-check session generated the same estimates independently.
- After startup, all-source evidence plus policy took about 1.65 ms median per query in this one run. This excludes cold startup and must not be reported as end-to-end cold inference time.
- Startup amortized across this 480-query session adds about 58.6 ms/query. A single cold CLI query pays the whole startup.
- All sources are scanned eagerly. No execution-cost reduction has been established by source selection.

## Next steps before more training

1. Improve development workload balance and distinguish COUNT, SUM, MEAN, positive support and true zero strata.
2. Test related retained byte-sum residuals. The current first implementation uses only a protocol-count projection, which misses the proposal's key count-versus-byte discrepancy.
3. Compare individual signals and combined scores at matched coverage; require gains on summary-unsupported queries.
4. Reuse existing training seeds 43/44 before launching new GPU training. Design a new independent final workload and record split.

[Machine-readable summary](results/yejun_retention_pilot_2026-11-12.json). Full local outputs: runs/yejun_retention_v1/evaluation/. Existing results and frozen policy are preserved; no assessment-driven threshold adjustment was made.
