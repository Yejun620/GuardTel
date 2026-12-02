# Results: 200 fresh GuardTel backend queries

Completed December 1, 2026, on `codex/bilol-guardtel-calibration`. Source under
test: `sunghyun/final` at `c011dcbb0b898eb29e8c1e4968e64af86a8b9345`.
The existing raw source reproduced the backend's exact 100,000-row training
archive checksum. The workload contains 100 fresh conditions, each asked as
COUNT and SUM(IN_BYTES), with predictions sealed before offline scoring.

| Fixed method | Answered / 200 | Within tolerance | Incorrect | Exactly right | Withheld | Incorrect / answered |
|---|---:|---:|---:|---:|---:|---:|
| Generator alone | 200 | 121 | 79 | 56 | 0 | 39.5% |
| Frozen hybrid | 145 | 100 | 45 | 52 | 55 | 31.0% |
| Chat hybrid, zero-support rule | 49 | 17 | 32 | 0 | 151 | 65.3% |
| Fine summary alone | 174 | 174 | 0 | 128 | 26 | 0.0% |

All 800 method/query records completed without runtime failures or unsupported
inputs. Coverage always uses all 200 queries. Incorrect means **outside the
unchanged tolerance**, not merely different from the exact truth: absolute
error > max(50% of truth, 10 flows for COUNT or 49,368.737 bytes for SUM).
Exactly right is a subset of within tolerance, not another disjoint category.

## What the results establish

The frozen hybrid lowers answered-error rate relative to generator alone on
this workload, while returning fewer acceptable answers overall (100 versus
121). This is a coverage/error tradeoff, not a uniform improvement.

The chat's extra zero-support rule is harmful on this query mix. Relative to
the hybrid, it withholds 96 additional answers: 83 were within tolerance and
13 were incorrect. This includes rejecting 52 exact correct zeros. Its remaining
answers therefore have a much higher error fraction. The rule is preserved;
this backtest does not retune it or promote a different default.

The fine-summary control answers more queries than the other gated methods,
with zero observed serious errors and 128 exact answers. This supports the value
of retained statistical information for these structured questions. It does
not establish exactness for the other 46 returned values, performance on arbitrary
traffic, matched-budget superiority, differential privacy, or a future-error bound.

| Aggregate | Generator acceptable / incorrect | Hybrid | Chat hybrid | Fine summary |
|---|---:|---:|---:|---:|
| COUNT, 100 queries | 67 / 33 | 55 / 22 | 15 / 14 | 91 / 0 |
| SUM, 100 queries | 54 / 46 | 45 / 23 | 2 / 18 | 83 / 0 |

The remaining queries in each gated column were withheld. SUM is particularly
weak in the current chat variant: 18 of its 20 returned SUM answers miss the
tolerance. No policy was chosen after observing these results.

## Evidence and limits

- [Aggregate results](results/summary.json), including aggregate/grid/zero-truth
  breakdowns and paired condition-cluster bootstrap intervals.
- [Verification](results/verification.json): independent NumPy/Python and SQLite
  truth calculations agree on every query; 565 existing tracked files and
  116 exported source/artifact files remain unchanged.
- [Frozen design and run instructions](README.md).
- Full local report: `runs/backend_backtest_200_v1/report.html`.
- Per-query CSV and JSON: `runs/backend_backtest_200_v1/results.csv` and
  `runs/backend_backtest_200_v1/scored_rows.json`.
- Frozen queries, exclusion provenance, source/artifact hashes and prediction
  seal are in the same ignored attempt directory. Historical definition inputs
  comprise 46 files and 22,327 excluded predicate sets/complement siblings.
- Report filters, empty states, pagination and visual layout were checked in
  the browser. JavaScript syntax passed Node's check.

This is a fresh-query same-training-archive backtest with a schema-designed
distribution. It is not an independent record holdout or a new final test.
The structured query executor is tested; Gemini and natural-language parsing
are bypassed. Additional summary information and retained bytes are explicit,
not storage-matched. There were no training jobs, no prior final queries scored,
and no forbidden worker accesses. Original scored studies remain closed.

The attempt is now complete and closed. Rebuild its HTML from saved outcomes
with `--report-only`; do not rerun predictions, scoring, or tune against it.
