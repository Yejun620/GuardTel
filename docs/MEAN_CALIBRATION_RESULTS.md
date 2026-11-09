# MEAN calibration redesign: results

**The calibration denominator is repaired; empirical accuracy is evaluated separately. No completed final was rerun.**

Selection now ranks **15 of30 defined calibration MEAN estimates**, leaving15 rejections. The old design required all30 defined estimates. Selected feature basis: **combined**.

| Calibration OOF basis | Answers / defined | Overall answers /60 | Serious | Rate |
| --- | ---: | ---: | ---: | ---: |
| baseline | 15/30 | 15/60 | 3 | 20.0% |
| disagreement | 15/30 | 15/60 | 1 | 6.7% |
| concentration | 15/30 | 15/60 | 2 | 13.3% |
| combined | 15/30 | 15/60 | 0 | 0.0% |

The selected strict per-query calibration cutoff accepts **15/30 defined estimates** and rejects15. Boundary ties abstain; quota shortfall from ties:0. This is conditional coverage among defined estimates, not a50% all-question promise.

## Fresh MEAN ranking at equal coverage

| Score | Answers | Serious | Rate | MEAN MAE (ms) |
| --- | ---: | ---: | ---: | ---: |
| coverage_control | 53 | 3 | 5.7% | 139541.60797900902 |
| candidate | 53 | 2 | 3.8% | 132090.9678783322 |

Ranking comparison informative: **True**. Fewer candidate serious errors: **True**. Both select half of fresh defined estimates (rounded up), with public canonical tie order; boundary ties are recorded in the JSON. This batch diagnostic is separate from the per-query cutoff.

## Fixed per-query operating points

| Rule | Answers /180 | Overall coverage | Defined-estimate coverage | Serious | Rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answer_all | 105/180 | 58.3% | 100.0% | 43 | 41.0% | 62 |
| consensus | 24/180 | 13.3% | 22.9% | 2 | 8.3% | 22 |
| legacy_score | 97/180 | 53.9% | 92.4% | 35 | 36.1% | 62 |
| coverage_control | 17/180 | 9.4% | 16.2% | 1 | 5.9% | 16 |
| candidate | 17/180 | 9.4% | 16.2% | 1 | 5.9% | 16 |

Coverage control keeps original feature scores and changes only the cutoff denominator/tie handling. The candidate may change the feature basis, selected using calibration only. Legacy score retains its original threshold; consensus is unchanged. Lower error rate with fewer answers is a coverage tradeoff, not automatic ranking improvement. Undefined estimates always abstain; answered undefined truth is serious. Error remains absolute error/max(abs(truth),1)>0.5.

## Interpretation and scope

The calibration repair is structural: an interior quota creates rejection choices, and the strict cutoff cannot silently accept every defined calibration point through a boundary tie. It does not guarantee correctness. Calibration still has only30 defined MEAN examples, with small family-grouped training folds. Old three-mode OOF predictions are reused with their original seals; the baseline OOF control is fitted on the same held-out-family split. Scaling/fitting exclude each held-out fold. Minimum serious count selects the basis; ties prefer baseline, disagreement, concentration, combined.

COUNT and SUM delegate to the original frozen score and thresholds. No data augmentation, generator training, new feature definitions, hyperparameter search, probability calibration or API integration occurred. This is a separately versioned calibration design, not a modification or repeat of the earlier negative result.

The180 new MEAN definitions exclude824 prior identities and balance arities. Public categorical not-equal predicates expand the exhausted single-field pool, so this workload has a changed predicate mix. Field families and20k training/reference records are reused; identities are not semantically independent. No new final, unseen-family/record-level holdout, statistical significance or privacy guarantee is claimed.

Frozen source revision: `c8df2dc946c4f54dfbab2009a7afcfd47acb1a69`. Selection seal: `e31edac77dde4d92673e41bf69aae6b8d44d859b57a8302ab27a18ebe0eea7e8`. Decision seal: `c46a33177bdcf1e369f1b6947f9da6afa51e0f61d2c23d67491debde477229d9`.

Candidate/control cutoffs were sealed before fresh synthetic inference, and every new score/decision was sealed before raw-reference access. Labels were computed once. Private records remain ignored and0600. Existing outputs and permanent attempt marker reject repetition. Preserve positive, negative or mixed findings without retuning this suite.

The completed final, both APIs/defaults, prior results, resource records and submission remain unchanged. No resource measurement, promotion or remote action is part of this focused repair.

[Protocol](MEAN_CALIBRATION_PROTOCOL.md). [Aggregate evidence](results/mean_design_v1/summary.json).
