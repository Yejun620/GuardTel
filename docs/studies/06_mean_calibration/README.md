# MEAN calibration repair: completion and interpretation

Historical study-completion record; its statements describe that study’s completion.
Use the [study index](../README.md) for the current topic layout.

The calibration design now has meaningful rejection choices. The previous rule
required30 answers when only30 MEAN estimates were defined. This separate design
targets half of the defined estimates:15 accepted and15 rejected on calibration.
That is25% of all60 calibration MEAN questions, not50% overall coverage.

[Frozen results](../../MEAN_CALIBRATION_RESULTS.md),
[protocol](../../MEAN_CALIBRATION_PROTOCOL.md),
[aggregate evidence and parameters](../../results/mean_design_v1/summary.json), and
[verification](../../results/mean_design_v1/verification.json).

## What changed

Feature selection considers MEAN alone at an interior defined-answer quota,
without a constant COUNT term or an unrelated SUM advantage. It compares a
ten-feature baseline with disagreement, concentration and combined extensions.
The three old value-feature OOF predictions are reused with their original
seals; baseline OOF fits use the same family-grouped folds and fixed optimizer.
Selection uses calibration labels only, with the simpler basis preferred on ties.

At exactly15 of30 defined calibration answers, OOF serious-error counts are:

| Feature basis | Serious /15 |
| --- | ---: |
| Original ten features | 3 |
| Disagreement | 1 |
| Concentration | 2 |
| Combined, selected before fresh inference | 0 |

This confirms that the corrected objective can distinguish MEAN rankings. The
zero is a calibration selection result, not a guarantee or untouched accuracy
claim. Only30 defined examples remain, with small grouped training folds.

The per-query rule uses a strict score boundary just beyond the requested
accepted quota. Boundary ties abstain, so ties can underfill the quota but cannot
force full acceptance again. Both selected and baseline-control cutoffs accept
15 and reject15 on calibration. An all-tied score rejects everything and is
reported as uninformative. COUNT/SUM delegate to the unchanged original rule.

## Fresh-query evidence

Reserve180 new MEAN questions before selection, exclude824 earlier canonical
identities, freeze the candidate/control, then seal fresh decisions before truth.
Of these180 questions,105 have defined primary estimates. The primary batch
comparison answers53 with each score, half the defined pool rounded up:

| Score at matched coverage | Serious /53 | Error rate | MEAN MAE |
| --- | ---: | ---: | ---: |
| Original features, coverage control | 3 | 5.7% | 139,542ms |
| Selected combined features | 2 | 3.8% | 132,091ms |

Neither matched cutoff has a partial tie group. This is a modest one-error
development improvement; it does not establish statistical significance or broad
generalization. The test uses inspected field families and the same20k model-
training/reference records. Public categorical `ne` complements expand the old
single-field pool, so the predicate mix also differs from earlier studies.

## Remaining operating-point limitation

The fixed per-query cutoffs each answer only17/180 fresh questions, with1 serious
error and16 within tolerance. Their actual answer sets differ, but these aggregate
outcomes are identical. Coverage is9.4% overall and16.2% of defined estimates,
well below the calibration conditional target50%. No fresh-coverage guarantee
was promised or achieved. The original threshold answers97 with35 serious errors;
its62 within-tolerance answers exceed16, demonstrating the coverage cost.

The structural calibration flaw is fixed, and ranking shows a small gain, but
the new per-query rule is still too conservative for a general improvement claim.
The repair does not justify API promotion. More representative defined MEAN
calibration examples and a separately held-out cutoff-calibration stage are
reasonable next research targets, with a newly frozen test before further
accuracy claims. Do not retune this now-scored suite.

## Verification and preserved artifacts

All190 software tests ran:189 passed and one opt-in test was skipped. The11 new
invented-input tests cover denominator/headroom, boundary ties, informative
selection, simpler-model preference, unchanged COUNT/SUM, strict null behavior,
public query exclusion, repeat refusal and a complete labels-last controller
lifecycle. Source/input, selection, decision and result seals pass. Private files
remain0600 in a0700 directory, and another completed attempt is refused.

All5,606 pre-existing protected files and other branch refs retain their original
identities. Both APIs/defaults, the completed final, earlier scientific and
resource results, and the original submission remain unchanged and verify.
No generator training, calibration resampling, API promotion, resource benchmark,
archive replacement or remote mutation occurred. The final stays closed.

## Implementation map

- [Reserved public study](../../../configs/evaluation/mean_design_v1/study.json).
- [Defined-answer calibration](../../../src/guardtel/mean_calibration.py) and [pure policy](../../../src/guardtel/mean_policy.py).
- [Public workload builder](../../../src/guardtel/mean_workload.py).
- [Frozen controller](../../../scripts/run_mean_design.py) and [invented-data tests](../../../tests/test_mean_design.py).
