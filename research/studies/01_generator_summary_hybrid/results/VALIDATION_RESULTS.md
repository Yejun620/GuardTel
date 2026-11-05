# Frozen allocation validation — November 4, 2026

Completed 276 validation aggregate queries on the original archived window.
This is the first evaluation of these validation families. Final-test answers
remain uncomputed. All methods have full coverage on this validation set.

## Rules frozen before oracle access
The plan compares five methods at each of 32/64KiB: width16 generator-only,
uniform hybrid, discrepancy hybrid, uniform summary-only and discrepancy
summary-only. Models/releases use seeds7/17/27; fresh serving draws use seeds
7001/7002/7003 with 100,000 generated rows per draw. No model is retrained.
The candidate shortlist was declared before validation scoring; widths8/24
are not part of this selection. Thus this is not global architecture optimization.

Primary objective = 0.5×mean COUNT stabilized-relative error + 0.5×mean SUM
stabilized-relative error. Denominators are max(abs(truth),1 flow) and
max(abs(truth),1,048,576 bytes), fixed from the workload. Eligibility requires
full validation coverage for every seed/draw; unsupported is never zero error.
Tie-break: objective, maximum retained size, lexical method ID. The same
configuration applies across model seeds; no lucky-seed selection is allowed.

validation.py first writes plan.json and SHA-256, including code/workload and
all serving-bundle file hashes. Retained-only prediction then writes and hashes
predictions.json. Only the subsequent score phase reads raw reduced source
records, computes validation oracles and applies the frozen objective. It
filters split=validation before computing truths. These are procedural barriers,
not OS sandboxing or external preregistration.

## Validation results at 32KiB
Errors average uniformly over each aggregate's 138 queries and all nine
seed/draw combinations. Serving draws are repeated observations within model
seeds, not nine independent trained models. MB denotes decimal million bytes.

| Method | COUNT MAE | Byte SUM MAE | Primary objective (lower better) |
|---|---:|---:|---:|
| Generator-only | 1,645.98 | 4.09 MB | 91.05 |
| Uniform hybrid | 1,488.99 | 6.71 MB | 98.17 |
| Discrepancy hybrid | 1,577.94 | 6.02 MB | 102.22 |
| Uniform summary-only | 821.27 | 13.80 MB | 103.37 |
| Discrepancy summary-only | 821.27 | 13.80 MB | 103.37 |

At 64KiB, hybrids retain enough summaries to reproduce intermediate-table
answers across all validation queries. Both hybrid and summary-only objectives
are 103.37, versus 91.05 for generator-only. The frozen selector therefore
chooses width16-generator_only at BOTH caps. Its bundle is at most29,857 bytes;
extra unused capacity is not a benefit by itself.

The objective is a ratio, not a percentage accuracy. Values around91 indicate
large stabilized relative errors, heavily influenced by small/zero groups.
Lower absolute count MAE need not mean lower relative count error: summaries
can improve large groups yet make empty groups worse. No post-hoc metric or
threshold change was made after observing this result.

## Rare/zero support and sampling
The validation set contains 88 zero-support,70 rare (1..50),118 common (>50)
aggregate queries. COUNT/SUM share predicates, so these totals duplicate the
138 predicate instances and are not independent strata samples.

At32KiB, zero-group mean count error is393.45 for generator-only versus531.70
for summary-only. Zero-group mean sum error is0.171MB versus20.16MB. Rare-group
mean count error is772.42 versus450.68. This reinforces the tradeoff rather
than an overall summary win.

For generator-only, mean per-query sample standard deviation across the three
serving draws, reported separately by units, is14.02–22.59 flows and
11,527–19,446 bytes across model seeds. These are sample-variation diagnostics,
not model-bias bounds or confidence intervals. They are small compared with
many observed errors. Summary-only draws are deterministic and have zero
sampling variation; that does not remove bias.

The machine-readable evaluation's earlier generic sampling field averages
COUNT and SUM query standard deviations together and has mixed units; do not
interpret it. Use sampling_by_aggregate.json for unit-separated diagnostics.

## Interpretation and next step
The original discrepancy heuristic does not show a validation accuracy advantage
under the declared combined objective. Retain the negative result. Construction
from a distorted private table cannot recover the original conditional sums;
generator smoothing may partly cancel that distortion.

Validation has now been used for selection. Do not tune more policies on it and
still call it untouched. Next freeze the complete final comparison manifest:
selected generator baseline plus predeclared uniform/discrepancy and summary-
only comparators, all model/serving seeds, byte accounting, metrics, code hashes
and bundle hashes. Final evaluation should occur only after this freeze and
must report all methods/seeds and coverage, including failures. Any further
algorithm changes need a new development/validation protocol or clear reuse
labeling; do not choose configurations from final truths.

No end-to-end DP certification or generalization to other archives is claimed.
The experiment continues to use the same seeded research private release with
previously documented limitations.

## Artifacts and checks
research/runs/validation-v1 contains plan.json/plan.sha256, predictions.json and
its hash, offline_oracle.json, evaluation.json and sampling_by_aggregate.json.
The entire tree is Git-ignored and contains offline raw-derived truths.
Evaluation records per-aggregate errors, support strata, coverage and p95.
The selector and scorer refuse overwriting existing artifacts.

```
../.venv/bin/python -m research.validation freeze --out research/runs/validation-new
../.venv/bin/python -m research.validation predict --out research/runs/validation-new
../.venv/bin/python -m research.validation score --out research/runs/validation-new
```

41 tests pass, including the frozen objective's denominator floors, equal
aggregate weighting, exact-answer zero score and unsupported ineligibility.
All retained bundle hashes and workload hash were checked before predictions.

## Follow-up completed
The final comparison manifest and scoring code are now frozen; see
FINAL_FREEZE.md. Validation choices are fixed and final scoring remains pending.
