# GuardTel development gate comparison

**Development-validation only. The original96 final queries remain unscored.**

Backend: `fresh`; fresh VAE inference: `True`.
Model artifact: `native_nonprivate_seed42_v1`; training seeds represented: `[42]`.
The public workload has180 calibration and180 validation queries on disjoint predicate-field families. Exact identities exclude the original8 development and96 final definitions. The reference pilot checksum matches the original20k selected archive.
Thresholds use calibration labels only. Validation uses five separate fresh sampling seeds,4096 rows each, on the same fixed retained model. Same-model sampling variability does not establish model bias bounds or variability across training seeds.
Serious error is stabilized relative error >.5 with floor1 in each aggregate’s units. An answered undefined truth is a failure. Zero-truth ordinary relative error is undefined; empty estimates reduce achieved coverage instead of being removed from the denominator. No-answers risk is undefined.

## Answer-all reference

Achieved coverage: 78.3%; serious-error rate among answered: 42.6%.
Undefined model estimates: 39/180. Undefined oracle truths: 24/180. Answered undefined truths: 2.

## Fixed calibration policies on validation

Requested coverage constrains the calibration fit. Validation coverage may differ; infeasible calibration targets remain explicitly unavailable. Thresholds are never selected again from validation errors.

| Policy | Calibration target | Min batch support | Max relative SE | Validation coverage | Serious error / answered | Answered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answer_all | 25.0% | 0 | unbounded | 78.3% | 42.6% | 141/180 |
| answer_all | 50.0% | 0 | unbounded | 78.3% | 42.6% | 141/180 |
| answer_all | 75.0% | 0 | unbounded | 78.3% | 42.6% | 141/180 |
| answer_all | 90.0% | — | — | unavailable | — | — |
| answer_all | 100.0% | — | — | unavailable | — | — |
| support_only | 25.0% | 0 | unbounded | 78.3% | 42.6% | 141/180 |
| support_only | 50.0% | 0 | unbounded | 78.3% | 42.6% | 141/180 |
| support_only | 75.0% | 0 | unbounded | 78.3% | 42.6% | 141/180 |
| support_only | 90.0% | — | — | unavailable | — | — |
| support_only | 100.0% | — | — | unavailable | — | — |
| variance_only | 25.0% | 0 | 0.02 | 59.4% | 31.8% | 107/180 |
| variance_only | 50.0% | 0 | 0.02 | 59.4% | 31.8% | 107/180 |
| variance_only | 75.0% | 0 | 0.1 | 71.7% | 37.2% | 129/180 |
| variance_only | 90.0% | — | — | unavailable | — | — |
| variance_only | 100.0% | — | — | unavailable | — | — |
| combined | 25.0% | 0 | 0.02 | 59.4% | 31.8% | 107/180 |
| combined | 50.0% | 0 | 0.02 | 59.4% | 31.8% | 107/180 |
| combined | 75.0% | 0 | 0.1 | 71.7% | 37.2% | 129/180 |
| combined | 90.0% | — | — | unavailable | — | — |
| combined | 100.0% | — | — | unavailable | — | — |

## Matched batch-coverage comparison

Each method ranks the same answerable query pool using features only and answers the same fixed quota. This is an offline batch comparison, not a deployable per-query threshold gate. Query-ID tie breaks are public and deterministic; validation truths do not rank/select queries. Requested quotas above the answerable pool are capped and flagged.

| Requested coverage | Method | Achieved coverage | Serious error / answered | Answered | Quota limited |
| --- | --- | ---: | ---: | ---: | --- |
| 25.0% | support_only | 25.0% | 46.7% | 45/180 | False |
| 25.0% | variance_only | 25.0% | 37.8% | 45/180 | False |
| 25.0% | combined | 25.0% | 37.8% | 45/180 | False |
| 50.0% | support_only | 50.0% | 54.4% | 90/180 | False |
| 50.0% | variance_only | 50.0% | 27.8% | 90/180 | False |
| 50.0% | combined | 50.0% | 27.8% | 90/180 | False |
| 75.0% | support_only | 75.0% | 44.4% | 135/180 | False |
| 75.0% | variance_only | 75.0% | 40.0% | 135/180 | False |
| 75.0% | combined | 75.0% | 40.0% | 135/180 | False |
| 90.0% | support_only | 78.3% | 42.6% | 141/180 | True |
| 90.0% | variance_only | 78.3% | 42.6% | 141/180 | True |
| 90.0% | combined | 78.3% | 42.6% | 141/180 | True |
| 100.0% | support_only | 78.3% | 42.6% | 141/180 | True |
| 100.0% | variance_only | 78.3% | 42.6% | 141/180 | True |
| 100.0% | combined | 78.3% | 42.6% | 141/180 | True |

![Coverage and serious-error curves](results/gate_calibration_v1/coverage_error.png)

## Boundaries and reproducibility

- Only the supplied nonprivate seed42 checkpoint is represented. No model retraining, native-DP fix, full PrvTel reproduction or final-performance result is claimed.
- Synthetic support and sampling uncertainty can miss systematic model bias. Low estimated variance is not proof of accuracy; raw truths/support are forbidden serving inputs.
- Feature collection runs in a separate Python process with raw/truth read guards. These checks are not an OS sandbox or end-to-end DP guarantee. Gate parameters contain thresholds and public metadata, not raw labels.
- The original pilot is an archive-retention reference, not an independent chronological test set. Query-family separation does not make all query outcomes independent.
- The downloaded source, raw labels, generated records/features and per-query errors remain under ignored data/runs. The public export contains aggregate metrics, thresholds, plots and provenance hashes only.
- Fresh macOS CPU inference is exercised in this development run if marked fresh above. The separate temporary runtime preserves the existing research environment. This does not certify other platforms.
- Validation has now been inspected as development evidence. Additional changes must be labeled as further development; keep the original96-query final untouched until an explicit freeze.

Code/protocol: [GATE_CALIBRATION_PROTOCOL.md](GATE_CALIBRATION_PROTOCOL.md).
Aggregate metrics and hashes: `docs/results/gate_calibration_v1/summary.json`.
