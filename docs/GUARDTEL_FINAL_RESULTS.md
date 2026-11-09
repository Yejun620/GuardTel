# GuardTel 96-query final: frozen retained configuration

**The reserved96-query final has now been evaluated once. It is closed to reruns and retuning.**

This is the branch-local nonprivate, single-primary-model retained-archive evaluation defined in [the final protocol](GUARDTEL_FINAL_PROTOCOL.md). The numerical model/gate components were fixed before scoring; the HTTP API remains development-only and still rejects final queries.

| Fixed configuration | Answered /96 | Coverage | Serious /answered | Serious-error rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: | ---: |
| Answer-all defined points | 79/96 | 82.3% | 46/79 | 58.2% | 33 |
| Frozen v1 combined | 54/96 | 56.2% | 23/54 | 42.6% | 31 |
| Zero-support v2 diagnostic | 29/96 | 30.2% | 10/29 | 34.5% | 19 |
| Chosen saved-output consensus | 51/96 | 53.1% | 20/51 | 39.2% | 31 |

Candidate coverage >=50%: **True**. Serious-error rate strictly below frozen v1: **True**. Both predeclared descriptive criteria met: **True**.
These are achieved coverage/risk points, not equal-coverage or equal-cost claims. No configuration is selected or promoted from this final result. Serious error retains absolute error/max(abs(truth),1) >0.5, or an answered undefined truth. Within tolerance does not imply exact. No-answer risk is undefined.

## Error metrics and undefined answers

| Configuration | COUNT MAE (flows) | SUM MAE (bytes) | MEAN MAE (ms) | COUNT MAE /20k | Mean relative error, nonzero truth |
| --- | ---: | ---: | ---: | ---: | ---: |
| Answer-all | 1460.8 | 2.54411e+07 | 227547 | 0.07304 | 8.13612 |
| v1 | 1604.94 | 2.40297e+07 | 305081 | 0.080247 | 1.79571 |
| v2 | 2676.53 | 4.76381e+07 | 305081 | 0.133827 | 2.20948 |
| Consensus | 1638.44 | 2.40297e+07 | 305081 | 0.0819218 | 1.86391 |

Undefined primary estimates: 17/96. Undefined reference truths: 8/96. Candidate answers to undefined truths: 0. All96 queries remain in coverage denominators. MAE/relative errors above describe only answered queries with defined truth; answered undefined truths are counted in serious-error risk instead.
Zero-truth ordinary relative error is undefined and is excluded only from that named metric, not from coverage or serious-error counts. Native absolute units are never pooled across aggregates.

## Primary-zero failure partition

| V1 accepted primary-zero group | Queries | Serious | Within tolerance | Exact correct zeros |
| --- | ---: | ---: | ---: | ---: |
| All | 25 | 13 | 12 | 12 |
| Both auxiliary outputs zero: retained | 22 | 10 | 12 | 12 |
| Auxiliary match: abstained | 3 | 3 | 0 | 0 |

## Aggregate, arity and reference-support strata

| Stratum | All | V1 answered | V1 serious | Consensus answered | Consensus serious |
| --- | ---: | ---: | ---: | ---: | ---: |
| count | 48 | 39 | 14 | 36 | 11 |
| sum | 24 | 14 | 9 | 14 | 9 |
| mean | 24 | 1 | 0 | 1 | 0 |
| arity1 | 32 | 21 | 8 | 21 | 8 |
| arity2 | 32 | 14 | 5 | 13 | 4 |
| arity3 | 32 | 19 | 10 | 17 | 8 |
| support_0 | 27 | 16 | 4 | 16 | 4 |
| support_1-9 | 8 | 3 | 3 | 3 | 3 |
| support_10-99 | 11 | 7 | 7 | 7 | 7 |
| support_100+ | 50 | 28 | 9 | 25 | 6 |

Reference support is offline reporting only, never a gate or ranking input.

## Original calibration-selected fixed policies

All policies retain their original thresholds. Unavailable targets were infeasible during calibration and were not refitted from final answers.

| Policy and calibration target | Min batch support | Max relative SE | Final answered | Coverage | Serious-error rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| answer_all;target=0.25 | 0 | unbounded | 79 | 82.3% | 58.2% |
| answer_all;target=0.5 | 0 | unbounded | 79 | 82.3% | 58.2% |
| answer_all;target=0.75 | 0 | unbounded | 79 | 82.3% | 58.2% |
| answer_all;target=0.9 | — | — | unavailable | — | — |
| answer_all;target=1.0 | — | — | unavailable | — | — |
| support_only;target=0.25 | 0 | unbounded | 79 | 82.3% | 58.2% |
| support_only;target=0.5 | 0 | unbounded | 79 | 82.3% | 58.2% |
| support_only;target=0.75 | 0 | unbounded | 79 | 82.3% | 58.2% |
| support_only;target=0.9 | — | — | unavailable | — | — |
| support_only;target=1.0 | — | — | unavailable | — | — |
| variance_only;target=0.25 | 0 | 0.02 | 54 | 56.2% | 42.6% |
| variance_only;target=0.5 | 0 | 0.02 | 54 | 56.2% | 42.6% |
| variance_only;target=0.75 | 0 | 0.1 | 69 | 71.9% | 52.2% |
| variance_only;target=0.9 | — | — | unavailable | — | — |
| variance_only;target=1.0 | — | — | unavailable | — | — |
| combined;target=0.25 | 0 | 0.02 | 54 | 56.2% | 42.6% |
| combined;target=0.5 | 0 | 0.02 | 54 | 56.2% | 42.6% |
| combined;target=0.75 | 0 | 0.1 | 69 | 71.9% | 52.2% |
| combined;target=0.9 | — | — | unavailable | — | — |
| combined;target=1.0 | — | — | unavailable | — | — |

## Matched batch-quota baseline curves

The three original feature rankings use the same defined-estimate pool and answer the same capped quota at each requested coverage. Ranking and public-ID ties were sealed before labels. These are offline batch comparisons, not new deployable per-query thresholds or a quota version of consensus.

| Requested coverage | Ranking | Actual answered | Actual coverage | Serious-error rate | Quota capped |
| --- | --- | ---: | ---: | ---: | --- |
| 25.0% | support_only | 24 | 25.0% | 37.5% | False |
| 25.0% | variance_only | 24 | 25.0% | 50.0% | False |
| 25.0% | combined | 24 | 25.0% | 50.0% | False |
| 50.0% | support_only | 48 | 50.0% | 56.2% | False |
| 50.0% | variance_only | 48 | 50.0% | 43.8% | False |
| 50.0% | combined | 48 | 50.0% | 43.8% | False |
| 75.0% | support_only | 72 | 75.0% | 62.5% | False |
| 75.0% | variance_only | 72 | 75.0% | 54.2% | False |
| 75.0% | combined | 72 | 75.0% | 54.2% | False |
| 90.0% | support_only | 79 | 82.3% | 58.2% | True |
| 90.0% | variance_only | 79 | 82.3% | 58.2% | True |
| 90.0% | combined | 79 | 82.3% | 58.2% | True |
| 100.0% | support_only | 79 | 82.3% | 58.2% | True |
| 100.0% | variance_only | 79 | 82.3% | 58.2% | True |
| 100.0% | combined | 79 | 82.3% | 58.2% | True |

![Final coverage/error curves](results/guardtel_final_v1/coverage_error.png)

## Frozen provenance and limits

Bundle: `guardtel-dev-consensus-5c10d3f5a60c77e10111`. Primary training seed42; auxiliary training seeds43/44 use the same fixed saved20k synthetic outputs each. Primary fresh inference seeds: `[2104729, 2130363, 2155921, 2181081, 2206369]`,4096 rows each; pooled20,480 rows. No final training-seed choice, model retraining or auxiliary fresh inference occurred.
This is one fixed primary model. A mean/SD across primary training seeds was not estimated, and the original broad multi-training-seed benchmark remains unfulfilled. The five inference seeds measure sampling dispersion on the same model, not variation across trained models.
The reference is the original20k training archive. The held-out unit is query identity, not rows/time/dataset. Query outcomes can be correlated; no independent-trial confidence interval, external generalization, chronological benchmark, broad PrvTel reproduction, new DP mechanism or state-of-the-art claim is justified.
The candidate uses40k extra saved synthetic records and1,170,534 CSV bytes beyond the primary model/features. The retained development bundle contains49 files/44,395,977 bytes; its Python environment and memory caches are additional. Comparisons do not isolate inference at equal retained storage or latency.
Raw reference labels/support and per-query outputs remain in ignored runs. The feature process blocked raw/offline-truth reads, and every answer set was hash-sealed before the oracle computed final labels. Python guards are engineering checks, not an OS sandbox. The model, auxiliary outputs and exact-label calibration are nonprivate; no certified DP or accuracy guarantee is claimed.
All previous development and retention-study runs/source bindings were preserved. The original query catalogue still carries its immutable creation-time `not_evaluated` annotation; [completion.json](results/guardtel_final_v1/completion.json) and this report now record the completed final. Do not regenerate or rewrite that old catalogue to change its annotation.
This final is now closed. Further development cannot reuse these scored queries as an untouched final. The global attempt marker and tracked completion record reject another execution. Report export reads sealed aggregate results only and does not rerun queries, sample, train or fit.

Pre-scoring source revision: `3d27210abea17874d65c114757fb88e5611f12ee`. Branch: `codex/bilol-guardtel-calibration`.
Frozen inputs/runtime/policies: [freeze.json](results/guardtel_final_v1/freeze.json). Aggregate metrics and output hashes: [summary.json](results/guardtel_final_v1/summary.json).
