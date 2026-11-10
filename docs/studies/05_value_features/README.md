# Value-aware reliability: completed negative research result

Historical study-completion record; its statements describe that study’s completion.
Use the [study index](../README.md) for the current topic layout.

The parallel research cycle completed once. Three fixed added-feature variants
were compared using calibration-only grouped folds. Concentration was selected
and frozen before fresh test features; all new test decisions were then sealed
before truth access. The completed final was not rescored or retuned.

[Full frozen report](../../VALUE_RELIABILITY_RESULTS.md),
[protocol](../../VALUE_RELIABILITY_PROTOCOL.md),
[aggregate results and fitted parameters](../../results/value_reliability_v1/summary.json), and
[verification](../../results/value_reliability_v1/verification.json).

## Outcome

| Fresh180-query comparison | Answers | Serious errors | Within tolerance | Error rate |
| --- | ---: | ---: | ---: | ---: |
| Existing frozen score | 91 | 20 | 71 | 22.0% |
| Selected value-aware candidate | 91 | 20 | 71 | 22.0% |
| Existing consensus, its own operating point | 97 | 12 | 85 | 12.4% |

The candidate and baseline have identical fixed and matched answer sets, checked
against sealed identities. Their per-aggregate MAEs are also identical. The new
features did not improve this frozen design. The unchanged consensus has a
better overall operating point on this workload, including more answers and
fewer serious errors; it is not a matched-composition comparison or a claim that
consensus wins every native error metric. Consensus SUM MAE is5.50million bytes
versus1.05million for the learned rules on their different answered subsets.

The matched learned-rule quotas are COUNT40, SUM35 and MEAN16. Serious errors
are2,6 and12 respectively. MEAN therefore remains the largest failure source,
with12/16 serious answers. COUNT coefficients/scaling/intercept and threshold
were preserved exactly, with zero padding for the new feature dimensions.

## What was tested

- Numerical disagreement: primary versus full saved seed43/44 aggregate estimates,
  including explicit missing MEAN estimates.
- Concentration: effective contributor count, maximum value share and a missing-
  total flag computed entirely from qualifying synthetic values.
- Their combination, retaining the original ten features.

No raw labels/support are serving features. All three candidates used the same
fixed regularized optimizer and five family-grouped calibration folds. There was
no hyperparameter search, new generator training, post-test mode switch or
threshold adjustment. The selected full fit converged numerically; recorded fold
gradient residuals and class counts are in the verification record. Numerical
optimization diagnostics do not establish generalization.

## Important limitation of the selection design

Only30 of60 calibration MEAN estimates are defined. The predeclared OOF MEAN
quota is also30, so every variant must answer all defined MEAN estimates. Each
has9 serious MEAN errors; this selection objective cannot distinguish their MEAN
rankings. COUNT is a constant control with10 OOF serious errors for every variant.
Concentration wins solely through one fewer SUM error:6 versus7 for the other
two modes. Total calibration OOF serious counts are25 versus26.

This exposes a weak calibration design for the intended MEAN improvement. It
does not prove that numerical disagreement or concentration features are useless.
The same-data query transfer result also shows that the earlier learned-score
gain was not consistent across these workloads. Do not select another feature
mode or recalibrate MEAN using this now-scored test.

## Reservation and preservation

The180 new canonical identities were reserved from public constants before new
feature inspection. They exclude all644 earlier identities, with60 queries per
aggregate and arity. Field families were already inspected, and the same20k
training/reference records remain in use. This is a fresh-query development test,
not a new final, independent-record holdout or180 independent trials.

The feature agent, workload/protocol agent and tests agent worked on separate
new files, followed by independent read-only integration/result audits. Root
performed the single actual selection/evaluation. All179 software tests ran:
178 passed and one opt-in learned-generator test was skipped;24 new tests use
invented inputs. All5,573 pre-existing protected files retain their hashes.
Selection, decision, source and run seals pass. Private run files are0600 in a
0700 directory, and completed outputs reject another attempt before execution.

Both API bundles/defaults, completed final results, old research report, resource
records and original submission remain unchanged and verify. Nothing was pushed.

## Decision at the end of this cycle

The prespecified resource gate failed because matched serious errors did not
decrease. No resource benchmark or API integration was run for this candidate.
The current consensus default and existing opt-in score remain preserved.

A subsequent research cycle should first make MEAN calibration informative:
reserve enough defined examples and a rejection target that leaves meaningful
ranking choices, then freeze a new candidate and genuinely fresh query test.
Any stronger data-transfer claim needs separately held-out records or another
dataset. These are future experiments, not changes authorized or performed by
this completed run. The completed final stays closed.

## Implementation map

- [Public study config](../../../configs/evaluation/value_reliability_v1/study.json).
- [Synthetic value features](../../../src/guardtel/value_features.py) and [pure score](../../../src/guardtel/value_score.py).
- [Calibration-only fitting](../../../src/guardtel/value_fit.py) and [decision boundary](../../../src/guardtel/value_protocol.py).
- [Frozen controller](../../../scripts/run_value_reliability.py) and [invented-data tests](../../../tests/test_value_reliability.py).
