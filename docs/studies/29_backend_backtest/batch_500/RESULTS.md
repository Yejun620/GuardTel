# Results: 500 new queries, unchanged GuardTel methods

Completed December 2, 2026, on the personal branch
`codex/bilol-guardtel-calibration`. This separate batch uses 250 fresh
conditions, paired as COUNT/SUM, with no condition or one-atom complement
overlap with the earlier 100 conditions (200 queries).

The source snapshot, model outputs, summary artifacts, gate/chat rules and
error thresholds are identical to the earlier run. Predictions were sealed
before one offline scoring pass. No previous query was rescored.

| Method | Answered / 500 | Within tolerance | Incorrect | Exactly right | Withheld | Incorrect / answered |
|---|---:|---:|---:|---:|---:|---:|
| Generator alone | 500 | 312 | 188 | 168 | 0 | 37.6% |
| Frozen hybrid | 363 | 281 | 82 | 158 | 137 | 22.6% |
| Chat hybrid | 97 | 39 | 58 | 0 | 403 | 59.8% |
| Fine summary | 454 | 454 | 0 | 312 | 46 | 0.0% |

Incorrect means outside max(50% of truth, the unchanged absolute floor):
10 flows for COUNT and 49,368.737 bytes for SUM. Exactly right is a subset
of within tolerance. In particular, fine summary has 312 exact answers and
142 approximate answers inside tolerance; zero serious errors is not exactness.

## Findings

The larger fresh batch repeats the earlier qualitative pattern. The hybrid
reduces answered-error rate compared with generator alone, while sacrificing
coverage and some acceptable answers. Its error rate is 22.6% here versus
31.0% in the 200-query batch. The policy did not improve or change between
runs; these differences reflect the different question mixes.

The chat rule again removes many acceptable zero estimates. Compared with
the frozen hybrid, it withholds 266 additional answers: 242 were acceptable,
including 158 exact zeros, and 24 were incorrect. Among the returned SUM
answers, 33/39 are incorrect. No rule was altered after seeing this.

The fine summary answers 90.8% of questions with zero observed serious errors,
including both COUNT and SUM at 227/250. This strengthens the same-archive
structured-workload evidence for retained summary information. These are not
matched-storage/privacy methods or independently sampled traffic archives.

| Aggregate | Generator acceptable / incorrect | Hybrid | Chat hybrid | Fine summary |
|---|---:|---:|---:|---:|
| COUNT, 250 queries | 170 / 80 | 153 / 38 | 33 / 25 | 227 / 0 |
| SUM, 250 queries | 142 / 108 | 128 / 44 | 6 / 33 | 227 / 0 |

The omitted cases in each gated column were deliberately withheld. There
were zero unsupported inputs and zero runtime failures across all 2,000
method/query records.

## Verification and files

- [Frozen design](README.md).
- [Aggregate results and paired query-cluster intervals](results/summary.json).
- [Verification](results/verification.json): NumPy/Python integer execution
  and SQLite agree on all 500 truths; predictions preceded truth calculation;
  116 source/artifact files and 710 prior tracked/uncommitted/run files remain
  unchanged; there were no forbidden worker reads or old final queries scored.
- [Separate 200/500 comparison](results/batch_comparison.json), derived only
  from the saved aggregate results. The cohorts are not pooled or rescored.
- Local HTML: `runs/backend_backtest_500_v1/report.html`.
- Local per-query CSV: `runs/backend_backtest_500_v1/results.csv`.
- Frozen workload, manifest, source, labels and prediction seal remain in the
  same ignored attempt directory. Raw records are not embedded in the report.
- All 16 focused harness/batch tests pass on invented inputs. Browser checks
  cover the displayed 500-query totals, method/outcome/aggregate filters,
  search empty state and pagination; JavaScript syntax also passed.

This is a new-query replication on the same training archive, not independent
record validation or a future-risk guarantee. Natural-language parsing is
bypassed. All four methods are fixed controls; no default is promoted.

The batch is complete and closed. Use the report-only command in README to
rebuild the presentation from saved outcomes; do not rerun inference/scoring
or tune against these questions. The original 200-query attempt is untouched.
