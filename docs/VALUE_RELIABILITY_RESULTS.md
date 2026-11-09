# Value-aware reliability: fresh development results

**Research cycle on new query identities. No completed final was accessed for scoring or retuning.**

Calibration-only grouped selection chose **concentration**. Its fitted model, scaling and per-query thresholds were sealed before new test features were collected. All test scores/answer sets were then sealed before raw reference access. No point estimate changed.

## Primary: equal coverage and aggregate composition

| Rule/ranking | Answers /180 | Serious | Error rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: |
| baseline | 91/180 | 20 | 22.0% | 71 |
| candidate | 91/180 | 20 | 22.0% | 71 |

Fewer matched serious errors: **False**. Resource-follow-up gate passed: **False**. The latter additionally requires no worse matched SUM/MEAN MAE whenever both native values are defined.

The baseline is the original frozen reliability rule at its actual per-query answer set. Candidate rankings take exactly those per-aggregate quotas using scores only; canonical public definitions break ties. This is a batch diagnostic, separate from the fixed-threshold operating point.

| Aggregate | Answers each | Baseline serious | Candidate serious | Baseline MAE | Candidate MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| count | 40 | 2 | 2 | 470.49765625 | 470.49765625 |
| sum | 35 | 6 | 6 | 1054934.436607143 | 1054934.436607143 |
| mean | 16 | 12 | 12 | 225322.08877405847 | 225322.08877405847 |

Native units are flows, bytes and milliseconds; they are not pooled. MAEs use different answered subsets even at matched counts. Serious error remains absolute error/max(abs(truth),1)>0.5, with answered undefined truth counted as serious.

## Separately frozen per-query operating points

| Rule | Answers /180 | Coverage | Serious | Rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: | ---: |
| answer_all | 138/180 | 76.7% | 49 | 35.5% | 89 |
| consensus | 97/180 | 53.9% | 12 | 12.4% | 85 |
| baseline | 91/180 | 50.6% | 20 | 22.0% | 71 |
| candidate | 91/180 | 50.6% | 20 | 22.0% | 71 |

SUM/MEAN thresholds were fixed at50% requested calibration coverage per aggregate, including cutoff ties. COUNT retains the original baseline component and threshold exactly; fixed and matched COUNT answer sets are checked for equality before fresh truth access. Fresh coverage need not match the baseline. Undefined estimates always abstain and remain in coverage denominators.

## Calibration-only choice

| Feature mode | Out-of-fold answers /180 | Serious | Rate | Selected |
| --- | ---: | ---: | ---: | --- |
| disagreement | 98/180 | 26 | 26.5% | False |
| concentration | 98/180 | 25 | 25.5% | True |
| combined | 98/180 | 26 | 26.5% | False |

Five folds group all queries sharing a predicate-field family. Scaling/fitting exclude the held-out fold. All three fixed variants use the same quotas from the original baseline calibration operating point. Minimum out-of-fold serious count selects the mode; ties use disagreement, concentration, combined. These are adaptive calibration selection scores, not independent test results.

## Feature definitions and scope

The old ten features remain. Numerical disagreement adds the log1p estimate range across primary and saved outputs, maximum primary-to-auxiliary log1p gap and auxiliary undefined fraction. Concentration adds log1p effective contributor count, maximum contribution share and a missing-total indicator. For SUM/MEAN, effective contributors=(sum values)^2/sum squared values; all-zero/empty totals are explicitly missing. These are descriptive synthetic statistics, not an iid effective sample size. COUNT extras are zero, so no new COUNT-specific information is introduced.

The final COUNT component and threshold are copied exactly from the baseline, with zero padding for the added dimensions, so COUNT scores and decisions are unchanged. The out-of-fold COUNT fits are a constant-across-modes calibration control and do not determine which added group wins. Calibration primary features and auxiliary support match their original sealed files exactly. Calibration extraction uses the original sampling seeds. Fresh features use five new fixed seeds, each4096 rows, from one nonprivate seed42 checkpoint; seed43/44 remain full saved20k synthetic outputs. New features never read raw support, truth or error.

The180 reserved questions exclude all644 prior canonical identities and balance60 per aggregate and arity1/2/3. They use previously inspected field families and the same20k records used to train the model. This is neither an unseen-family/independent-record test nor a new final. Correlated queries, adaptive feature ideas and one retained model do not establish significance, calibrated probabilities, broad transfer or privacy. Shared omissions remain possible.

## Seals, stopping and reproduction

Source freeze: `f4fe698b2fd4cc60b404d5c2683311374fe4bfc7`. Candidate selection seal SHA256: `6ae356b5a96d6643043104f94c2ce1dcfd55b0faef6f98b40472ef75eb14a1d6`. Fresh pre-label decision seal SHA256: `e1d8dda67e0e64ddf6c7e174acae8ac1b53a103f0c6259f40a3d12de33c6a7bd`.

The plan binds source, reserved queries, baseline rule, trusted model/bundle, old calibration identities, intended raw reference and runtime. A raw/truth/final-denying worker extracts calibration features; the offline fitter uses only calibration labels. A selection seal precedes fresh inference, and a decision seal precedes new truth. Private files remain ignored and0600. Prior results, final, both API bundles/defaults and submission stay unchanged.

Executed once after the freeze:

```bash
/tmp/guardtel-calibration-runtime/bin/python -B scripts/run_value_reliability.py
```

Existing attempt/completion outputs now reject repetition. Do not retune after this result. Conditional resource work follows only the prespecified gate, with no new accuracy scoring or default promotion. Read [summary.json](results/value_reliability_v1/summary.json) for all comparisons, native errors, failure partitions, cutoff ties, optimizer diagnostics and fitted parameters. [Protocol](VALUE_RELIABILITY_PROTOCOL.md).
