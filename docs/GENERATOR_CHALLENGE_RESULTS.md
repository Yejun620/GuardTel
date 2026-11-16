# Generator replacement and retained evidence: results

A fixed nonprivate development comparison. All decisions were sealed before the new query oracle.

| Generator | Fixed policy | Answers /360 | Serious errors | Within tolerance | Retained bytes |
| --- | --- | ---: | ---: | ---: | ---: |
| prvtel | answer_all | 304 | 134 | 170 | 43,056,702 |
| prvtel | frozen_guardtel | 191 | 42 | 149 | 44,236,505 |
| prvtel | simple_variance | 208 | 65 | 143 | 43,056,702 |
| prvtel | summary_fallback | 219 | 19 | 200 | 44,375,914 |
| prvtel | summary_only | 132 | 0 | 132 | 337,747 |
| prvtel | summary_veto | 168 | 19 | 149 | 44,375,914 |
| chow_liu | answer_all | 334 | 84 | 250 | 237,205 |
| chow_liu | frozen_guardtel | 137 | 7 | 130 | 1,417,008 |
| chow_liu | simple_variance | 141 | 5 | 136 | 237,205 |
| chow_liu | summary_fallback | 202 | 2 | 200 | 1,556,417 |
| chow_liu | summary_only | 132 | 0 | 132 | 337,747 |
| chow_liu | summary_veto | 132 | 2 | 130 | 1,556,417 |

## Native errors on each answered set

| Generator | Policy | COUNT MAE (flows) | SUM MAE (bytes) | MEAN MAE (ms) |
| --- | --- | ---: | ---: | ---: |
| prvtel | answer_all | 1,316.61 | 12,998,690.96 | 199,250.40 |
| prvtel | frozen_guardtel | 1,219.36 | 7,997,066.13 | 106,218.96 |
| prvtel | simple_variance | 1,156.73 | 9,519,989.78 | 218,001.16 |
| prvtel | summary_fallback | 702.33 | 2,639,995.96 | 34,198.01 |
| prvtel | summary_only | 0.00 | 0.00 | 0.00 |
| prvtel | summary_veto | 854.30 | 5,389,051.57 | 106,218.96 |
| chow_liu | answer_all | 188.06 | 5,428,026.32 | 183,248.09 |
| chow_liu | frozen_guardtel | 251.71 | 66,610.87 | 24,211.73 |
| chow_liu | simple_variance | 255.86 | 63,704.83 | 4.62 |
| chow_liu | summary_fallback | 210.35 | 38,063.36 | 6,917.64 |
| chow_liu | summary_only | 0.00 | 0.00 | 0.00 |
| chow_liu | summary_veto | 251.71 | 66,610.87 | 24,211.73 |

## Zero versus nonzero reference answers

| Generator | Policy | Zero: answered / serious | Nonzero: answered / serious | Undefined: answered / serious |
| --- | --- | ---: | ---: | ---: |
| prvtel | answer_all | 88 / 0 | 215 / 133 | 1 / 1 |
| prvtel | frozen_guardtel | 85 / 0 | 106 / 42 | 0 / 0 |
| prvtel | simple_variance | 88 / 0 | 120 / 65 | 0 / 0 |
| prvtel | summary_fallback | 89 / 0 | 130 / 19 | 0 / 0 |
| prvtel | summary_only | 61 / 0 | 71 / 0 | 0 / 0 |
| prvtel | summary_veto | 85 / 0 | 83 / 19 | 0 / 0 |
| chow_liu | answer_all | 100 / 25 | 224 / 49 | 10 / 10 |
| chow_liu | frozen_guardtel | 75 / 0 | 57 / 2 | 5 / 5 |
| chow_liu | simple_variance | 76 / 1 | 62 / 1 | 3 / 3 |
| chow_liu | summary_fallback | 86 / 0 | 116 / 2 | 0 / 0 |
| chow_liu | summary_only | 61 / 0 | 71 / 0 | 0 / 0 |
| chow_liu | summary_veto | 75 / 0 | 57 / 2 | 0 / 0 |

## Interpretation boundaries

The alternative is an adapted classical Chow–Liu tree with declared public coarsening, not a new PrvTel paper or a claim to represent the best available generator. GuardTel weights/cutoffs were previously calibrated for PrvTel and remain unchanged; this tests frozen transfer, not a separately optimized gate for the tree. Both use the same saved PrvTel auxiliary outputs, charged to each gate arm. The simple variance baseline needs no auxiliary outputs.

The exact nonprivate summary retains counts, byte sums, duration sums and maximum duration over public protocol/destination-port cells. Its standalone arm is mandatory. Aligned, partial and unsupported predicate slices were declared before values; report all slices and native aggregate errors, not only the easiest cases. Exact summary answers are not new synthetic estimates.

All methods share the original 20k training/archive reference, with new query definitions. This is fresh-query development, not independent-record or unseen-dataset generalization, new final, significance claim, calibrated risk bound or certified DP. Exact summaries and historical oracle-calibrated parameters are nonprivate retained state.

Costs include model, auxiliary tables, parameters, summary and conservative common source payload under one48MiB ceiling. Equal ceilings do not mean equal artifact sizes or individually optimized models. The shared runtime is recorded separately. Worker timings measure all-policy batches with fresh generation, not per-policy HTTP latency. Historical VAE/auxiliary training costs are not recovered or treated as zero; new tree fit and summary-build times are recorded separately.

Source freeze: `d0163a92deb8c29729aeda7ab4aabe1d6d31e29d`. All scientific attempts stay closed after completion.

[Protocol](GENERATOR_CHALLENGE_PROTOCOL.md) · [Aggregate results](results/generator_challenge_v1/summary.json)
