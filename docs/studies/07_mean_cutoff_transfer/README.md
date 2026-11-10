# Separate MEAN cutoff calibration: completed outcome

Historical study-completion record; its statements describe that study’s completion.
Use the [study index](../README.md) for the current topic layout.

The exact combined score model stayed fixed. A larger independent query cohort
calibrated its cutoff, followed by one untouched query test. This improved the
observed per-query operating point on this new public mix; no weights, features
or point estimates changed.

[Full frozen report](../../MEAN_CUTOFF_TRANSFER_RESULTS.md),
[protocol](../../MEAN_CUTOFF_TRANSFER_PROTOCOL.md),
[aggregate evidence](../../results/mean_cutoff_v1/summary.json), and [verification](../../results/mean_cutoff_v1/verification.json).

## What changed

Reserve360 cutoff-calibration and180 test questions before any new features.
Both roles have identical declared proportions across arity1/2/3 and categorical
equality/complement cells. Each cell is randomly split from a shared public
candidate pool; no synthetic support or outcome filters queries. All1,004 prior
canonical identities are excluded. Pools are definition-disjoint, with reused
field families and overlapping predicates, not semantically independent records.

The calibration cohort supplies194 defined MEAN estimates, up from30. Its new
strict cutoff is0.34026770985999927 versus0.14038985178587995 originally.
The quantile targets97 accepted calibration estimates; a boundary tie excludes
four additional points, giving93/194 (47.9%). Reported calibration serious errors
are2/93. These labels were computed after cutoff/test decisions were sealed and
did not set the quantile. There was no risk-target search or model refitting.

## Untouched test: fixed per-query decisions

There are79 defined estimates among180 test questions. No test quota or test
score quantile chooses the cutoff.

| Rule | Answers /180 | Defined coverage | Serious errors | Within tolerance |
| --- | ---: | ---: | ---: | ---: |
| Original cutoff, same combined model | 17 | 21.5% | 0 | 17 |
| Separately calibrated cutoff | 54 | 68.4% | 0 | 54 |
| Unchanged consensus, contextual point | 20 | 25.3% | 0 | 20 |
| Answer all defined estimates | 79 | 100.0% | 18 | 61 |

The new answer set contains every old answer plus37 additional within-tolerance
answers, verified against the sealed sets. No serious error was observed among
the54 answers. That is not a zero-error guarantee: sample size, correlated
queries, shared records/model family and one checkpoint limit the evidence.
Within tolerance is not exact correctness; serious error retains the original
>50% stabilized relative-error definition, including answered undefined truths.

MEAN MAE is123,177ms for the new answered set versus221,497ms for the old set.
These are different subsets, not corrected point estimates or a matched-query
estimator improvement. At identical quotas the score rankings are exactly
identical, as required by the fixed-model experiment.

## What remains uncertain

Conditional coverage targets50% on calibration but reaches68.4% on this test,
so transfer remains approximate. It is not a coverage guarantee. The common
public mix uses wider protocol/port grids and power-of-two thresholds than
earlier studies. Do not pool it with old results or assume it represents every
real query distribution. The same20k generator-training/reference records remain
in use; this is separate-query development, not an independent-record holdout,
new final, significant population effect or privacy guarantee.

This is encouraging evidence that a separate cutoff-calibration stage can reduce
the previous excessive abstention on a declared new mix. It does not justify an
automatic API/default promotion, guarantee an acceptable future error rate, or
resolve shared model omissions. Keep the model/cutoff frozen for any next study.

## Verification and preservation

The model fingerprint is unchanged:
`ac7ca61042f8f084d9510e4aabb492b48e822dfdaa2c4c34a784ddcc9eb01898`.
Source, model, cutoff, pre-truth decision and complete result seals pass. Test
features were collected only after the cutoff freeze. Both oracle batches were
computed once, after all test decisions were sealed. Workers denied raw/truth,
old-result and final reads. Private files remain0600 in a0700 directory, and
completed outputs reject repeat execution before inference or labels.

All198 software tests ran:197 passed and one opt-in test was skipped. Eight new
tests use invented inputs and check shared public mix, disjoint identities,
unchanged model/rankings, calibration-only quantiles, tampering, repeat refusal
and the complete cutoff-before-test/labels-last lifecycle.

All5,635 pre-existing protected files and other branch refs retain their hashes.
Both APIs/defaults, completed final, earlier research/resource results and original
submission remain unchanged and verify. No training, feature selection, resource
benchmark, API integration, archive replacement or remote action occurred.

## Implementation map

- [Reserved calibration/test config](../../../configs/evaluation/mean_cutoff_v1/study.json) and [fixed model/rule](../../../configs/evaluation/mean_cutoff_v1/fixed_rule.json).
- [Public workload partition](../../../src/guardtel/cutoff_workload.py) and [cutoff-only policy](../../../src/guardtel/cutoff_policy.py).
- [Guarded collector](../../../scripts/collect_cutoff_features.py) and [frozen controller](../../../scripts/run_cutoff_transfer.py).
- [Invented-data lifecycle checks](../../../tests/test_cutoff_transfer.py).
