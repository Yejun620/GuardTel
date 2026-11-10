# Separate MEAN cutoff calibration: results

**The combined score model is unchanged. Only the cutoff was recalibrated on separate query identities.**

The new cutoff uses **194 defined estimates** from360 calibration questions, versus the old cutoff's30. It accepts93 and rejects101 calibration estimates using a strict boundary. No error labels chose that quantile.

## Untouched test operating points

| Rule | Answers /180 | Overall coverage | Defined coverage | Serious | Error rate | Within tolerance | MEAN MAE (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| answer_all | 79/180 | 43.9% | 100.0% | 18 | 22.8% | 61 | 299213.7854180751 |
| consensus | 20/180 | 11.1% | 25.3% | 0 | 0.0% | 20 | 193570.54471911743 |
| old_cutoff | 17/180 | 9.4% | 21.5% | 0 | 0.0% | 17 | 221497.3986728422 |
| new_cutoff | 54/180 | 30.0% | 68.4% | 0 | 0.0% | 54 | 123176.85566752059 |

Useful answers (within tolerance) change from **17 to54**, while serious errors change from **0 to0**. These are different operating points; increased coverage is not an automatic accuracy improvement.

## Calibration diagnostics, after the cutoff freeze

| Rule | Answers /360 | Defined coverage | Serious | Rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: | ---: |
| answer_all | 194/360 | 100.0% | 45 | 23.2% | 149 |
| consensus | 38/360 | 19.6% | 2 | 5.3% | 36 |
| old_cutoff | 34/360 | 17.5% | 1 | 2.9% | 33 |
| new_cutoff | 93/360 | 47.9% | 2 | 2.2% | 91 |

## Isolation and interpretation

The score coefficients, scaling, features and point estimates are exactly the previously selected combined model. No model or generator was fitted. Old and new score rankings at identical quotas are exactly identical, as required: this experiment changes the operating cutoff, not the ranking algorithm. No matched-ranking accuracy gain is claimed.

The new calibration and test pools share a declared arity/category-regime mix and were randomly split from common public candidate pools. Neither pool was filtered by synthetic support or truth. They exclude all1,004 prior canonical identities. Larger public categorical grids and power-of-two thresholds avoid pool exhaustion; overlapping predicates and shared records still create correlations. This new mix does not reproduce the old test distribution or represent every real query workload.

Fresh features were collected from independent fixed sampling seeds for the two roles, using the same nonprivate seed42 checkpoint and saved seed43/44 outputs. The20k reference was also the model-training data. This is separate-query development on the same data/model, not a new final, independent-record holdout, formal risk/coverage guarantee or privacy claim.

The cutoff targets half the defined calibration estimates, rounded up; boundary ties abstain. Calibration success does not guarantee the same conditional test coverage. No error budget was promised. Serious error remains absolute error/max(abs(truth),1)>0.5, with answered undefined truth counted as serious. Undefined estimates always abstain; MAE uses each rule’s answered subset with defined truth. Report the coverage/error tradeoff, not an unqualified improvement.

## Seals and stopping

Frozen source revision: `0c17d5d7c284150045233dfa49e14ce93e893746`. Exact combined-model identity: `ac7ca61042f8f084d9510e4aabb492b48e822dfdaa2c4c34a784ddcc9eb01898`. Cutoff seal: `8d89d8f13b56d9f60dc8d5cf8cab6d8ea89f7eecd34daa2aa2bed91ca25d96be`. Pre-truth decision seal: `6649caa56454af92d1c2a16694611659ff9aa1230ce50d3e84b161a51ab5fdba`.

Both public pools and fixed model were committed before new features. A model seal preceded calibration generation; the cutoff and calibration decisions were sealed before test generation; all test decisions were sealed before reference access. Labels for each pool were computed once afterward and never selected the cutoff. Private per-query files remain ignored and0600; existing attempts/outputs reject repeats.

No API promotion, resource benchmarking, archive replacement, remote mutation or scored final execution occurred. COUNT/SUM, both API defaults and all old scientific outputs remain unchanged. Preserve negative/mixed results without retuning this test.

[Protocol](MEAN_CUTOFF_TRANSFER_PROTOCOL.md). [Aggregate evidence](results/mean_cutoff_v1/summary.json).
