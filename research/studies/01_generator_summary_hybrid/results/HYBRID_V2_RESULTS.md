# Expanded retention comparison — November 4, 2026

Completed the public three-field candidate expansion and a same-private-input
summary-only baseline. 99 configurations attempted, 63 feasible. Existing
models and their exact 100k-row development predictions were reused; no new
training, raw-data measurement or network access was required.

## What changed
The catalog now has 14 reusable count/bounded-byte-sum marginals: four singles,
six pairs and four triples. All are exact postprocessing of the same saved
private intermediate table for each seed. Three-field summaries can cover the
frozen final predicate structures when retained and aligned to public bins.

Hybrid policies remain generator-only, seeded uniform ordering and static
private-discrepancy-per-serialized-byte ranking. Widths8/16/24 and 16/32/64KiB
caps remain unchanged. The expanded catalog changes the uniform permutation,
so its previous small numerical advantage/disadvantage is not expected to persist.

Summary-only retains zero model bytes and uses the same uniform/discrepancy
selector. Discrepancy scores use the already-trained width16 model as a
construction-time reference; that model is not retained or needed at serving.
This is a learned selection reference, not a model-free construction method.
An uncovered summary-only query returns null/unsupported, never generator
fallback or an invented zero. Supported query IDs are recorded by aggregate.

Construction reads only prior private tables/models/public definitions. Selection
is written and hashed before the separate scoring script reads inspected
DEVELOPMENT truths. The final query definitions are used only to report public
schema coverage; no final or validation oracle is computed. Existing privacy
and seeded-research limitations remain unchanged. There is zero additional raw
measurement/privacy budget for this postprocessing step.

## Development results at 32KiB
Mean error over 46 development queries per aggregate and three seeds. All
methods in this table cover the same 92 development query IDs.

| Method | Max retained bytes | COUNT MAE | Byte SUM MAE |
|---|---:|---:|---:|
| Width16 generator-only | 29,857 | 2,050.06 | 10.19 MB |
| Width16 uniform hybrid | 32,730 | 1,324.26 | 39.72 MB |
| Width16 discrepancy hybrid | 32,315 | 1,352.75 | 35.38 MB |
| Uniform summary-only | 32,672 | 1,198.51 | 48.39 MB |
| Discrepancy summary-only | 32,741 | 1,198.51 | 48.39 MB |

Thus discrepancy selection has lower sum error than uniform here, but slightly
higher count error. Neither dominates generator-only. Summary-only has stronger
count results and worse sums, again reflecting private-input distortion and
possible generator bias cancellation. Equal caps do not mean identical used
bytes or equal final-query coverage. No universal winner is established.

Both summary-only policies also cover all development queries at 16KiB, where
all generator-containing configurations are infeasible. Their maximum sizes
are 16,191 and 14,967 bytes respectively. Development errors are unchanged
because stored summaries reproduce the same intermediate-table answers on
covered queries. These are not original-record exact answers.

## Held-out structure coverage, without scoring
Of 1,088 final-test aggregate definitions:
- At 32KiB, discrepancy summary-only covers 1,088 in every seed.
- Uniform summary-only covers 1,088 / 1,088 / 896 across seeds7/17/27.
- Width8 discrepancy hybrids cover 336 per seed, then have generator fallback.
- Width16 hybrids at 32KiB retain no triples and cover zero final queries through
  summaries; the generator still supports their schema.
- At 64KiB, width8/16 hybrids retain the full catalog and cover all final queries
  through summaries. Both summary-only policies also cover all.

These counts establish feasibility of evaluating new predicates, not accuracy
or generalization. Coverage is not used to retune selections. Each candidate
supports public dimensions/bins rather than one cached test answer.

## Artifact accounting and verification
Actual serving bundle bytes include serialized summaries, public bins, label
maps, model/decoding/routing metadata and model weights when present. There
is no saved synthetic cache or oracle in a serving bundle. All written bundles
are asserted within the cap. Model/metadata overhead makes 16KiB hybrids and
32KiB width24 hybrids infeasible; they remain in selection.json.

Cold serving reloads of a width16 hybrid AND a model-free summary-only bundle
reproduce all 92 saved development answers/routes. The summary-only path returns
before initializing a neural model; the current Python module still imports
PyTorch at import time, so its runtime dependency has not been minimized.
38 research/team regression tests pass. New checks cover three-field sums/counts,
partial-bin rejection, model-free byte accounting and unsupported-null semantics.

## Reproduce
From GuardTel root, with local artifacts described in MIGRATION.md:

```
../.venv/bin/python -m research.run_hybrid_v2 --out research/runs/hybrid-v2-new
../.venv/bin/python -m research.score_hybrid_v2 research/runs/hybrid-v2-new
```

Results are under research/runs/hybrid-v2/selection.json and evaluation.json.
Config: hybrid_v2_config.json. Prior models/selection hash, workload hash, chosen
candidates, held-out coverage counts and all feasible/infeasible allocations
are retained. No previous experiment or frozen workload file was overwritten.

## Next decision
The original proposed heuristic is now implementable and has a fair same-input
summary-only control. Its development evidence does not show a clean accuracy
win. Before allocation-validation, declare the primary selection objective:
count and sum errors cannot be collapsed into an unannounced winner. Keep a
small predeclared candidate set, repeated serving seeds and a precise coverage/
error report. Freeze validation selection rules before reading validation truths;
keep final scoring for the final frozen comparison. Any new aggregate-specific
routing policy must be an explicit development revision, not retroactive tuning.

## Follow-up completed
The candidate shortlist, objective and coverage/seed rules were frozen and
validation was scored; see VALIDATION_RESULTS.md. Generator-only was selected
at both caps. Do not retune against validation while calling it untouched.
