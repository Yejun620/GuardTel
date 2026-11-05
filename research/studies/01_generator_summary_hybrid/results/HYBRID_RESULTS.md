# First budgeted retention hybrid — November 4, 2026

Implemented the original proposal's first uniform versus discrepancy-selected
retention comparison. This is a development experiment, not a demonstrated
improvement in final-query accuracy or a new privacy mechanism.

## Experimental design
For each of seeds 7,17,27, reuse the SAME saved log-layout private intermediate
table from four-field-v1. No raw source records are read by run_hybrid.py.
Construct ten public candidates: all four single-field and six pairwise count/
bounded-byte-sum marginals of that intermediate table. They support multiple
queries; they are not cached oracle answers. Projection/sample error inherited
from the privacy stage is preserved.

Use the upstream VAE_corr with hidden widths 8,16,24 and latent width 4. Width16
reuses the existing checkpoint; widths8/24 train for 20 epochs on the same
intermediate table. Each width uses its own regenerated development estimates,
so discrepancies are recomputed for the model actually retained. The feature
encoding and known upstream model limitations are unchanged.

Compare generator-only, uniform and discrepancy-selected allocations under
16,384, 32,768 and 65,536 bytes. Smaller-model configurations allow more room
for summaries. No single best width is selected on final data.

Uniform uses one seeded random permutation of the public candidate catalog,
shared across widths and caps for a release. Discrepancy selection ranks each
candidate by the sum of absolute differences between its private-input answers
and the generator's development answers, divided by public scale and serialized
candidate cost. Scales are N for COUNT and N×byte_cap for SUM; they are fixed in
hybrid_config.json. This weights maximum-domain error fractions, not relative
error to private or true answers. Greedily retain candidates that fit in that
order. This is a static heuristic; overlapping coverage is not reoptimized.

Serving selects one fully covering retained summary with fewest cells, with a
lexical tie-break, otherwise falls back to generated samples. It never sums
answers from overlapping summaries and never interpolates a partial bin.
Every method uses a 100,000-row generation budget, with seed=release_seed+1000.

Summary construction and selection are postprocessing of the already-released
intermediate data. They make no additional raw measurements. They do not repair
privacy limitations of the upstream seeded research release or erase its budget.
The original construction spent nominal epsilon2; the intermediate data used
here came from its epsilon1 count component. This experiment does not reclaim
or reallocate that earlier construction budget.

## Separation of selection and scoring
run_hybrid.py reads private tables, public queries/configs and model artifacts;
it never loads the raw/oracle report. It first writes selection.json and its
SHA-256. score_hybrid.py verifies that hash before separately loading previously
inspected development truths. The scoring file does not change selection.
All 92 query IDs are checked to belong to development. Validation and final-test
truths remain untouched. This separation is procedural, not OS sandboxing.

Selection SHA-256 for this run:
d138dd4639a0e2741ce22f6d1140fc77facc66ba0594f277efc9cc99463076e4

## Results at 32 KiB, width16
Errors average across 46 queries per aggregate and three seeds, including empty
and overlapping queries. MB means decimal million bytes, not MiB.

| Strategy | Maximum retained bytes | Mean summary-routed queries /92 | COUNT MAE | Byte SUM MAE |
|---|---:|---:|---:|---:|
| Generator-only | 29,829 | 0 | 2,050.06 | 10.19 MB |
| Uniform summaries | 32,717 | 53.33 | 1,398.92 | 39.76 MB |
| Discrepancy-selected summaries | 32,287 | 32 | 1,352.75 | 35.38 MB |

The discrepancy heuristic slightly improves both metrics relative to uniform
in this constrained case, but neither hybrid dominates generator-only: counts
improve while sums worsen substantially. The selector has no access to truth
and cannot know whether a generator discrepancy corrects or cancels upstream
bias. Private-input agreement is not original-data accuracy.

At width8 and 32 KiB, all candidates fit; both hybrid strategies answer every
development query using summaries and become identical (count MAE1198.51,
sum MAE48.39 MB). At 64 KiB all candidates fit for all widths, so the ranking
has no effect. More retained summaries is therefore not automatically better.

81 allocation configurations were attempted, 45 feasible. All 27 configurations
at 16KiB are infeasible: even width8 model state is 17,113 bytes before metadata.
Width24 at 32KiB is also infeasible. They remain recorded, not silently dropped.

## Complete artifacts
Each serving bundle includes model.pt, decoding/routing metadata with public
bins and label maps, and only the selected compressed summary files. Actual
serialized bytes are measured after writing and asserted <= cap. No input
private table, full 4D release, synthetic cache, oracle or selection-score trace
is required for serving. Construction/evaluation files outside the bundle are
not counted as serving state. Full encoder+decoder is counted conservatively.

A fresh load of seed7/width16/discrepancy/32KiB reproduces all 92 answers and
routes from its bundle and public queries. The check includes generator fallback.
This confirms dependency sufficiency, not enforced access isolation.

## Limits and next step
These candidates contain at most two fields. None can directly cover a frozen
final three-field template; those would all use the generator. This is a
coverage limitation established without scoring final answers. Do not claim
this first hybrid has been validated on the final workload.

This run has one archive, three seeds and one serving draw per model. It lacks
repeated serving-latency measurements, a fully optimized generator-only privacy
allocation, and a same-input summary-only allocation curve. Existing direct-
marginal alternatives are separate budgeted mechanisms and cannot be silently
mixed into this postprocessing comparison.

Next development revision: include public three-field candidate families and a
same-input summary-only baseline; consider count-only versus sum-only routing
as explicit, predeclared variants. Check coverage/cost and recompute selections
using development only. Freeze the final candidate/model/allocation policy
before allocation-validation, and only later score final queries. Report the
negative sum result rather than tuning against final truth.

## Reproduce

```
../.venv/bin/python -m research.run_hybrid --out research/runs/hybrid-new
../.venv/bin/python -m research.score_hybrid research/runs/hybrid-new
```

Use research/.venv/bin/python if using the independent research environment.
The current run is research/runs/hybrid-v1; selection.json records every feasible
and infeasible configuration, scores, selected tables and routes. evaluation.json
contains development errors. Full model/allocation build took 41.96 seconds
inside the runner. The existing source archive/model outputs were not overwritten.

## Follow-up completed
The three-field catalog and same-input summary-only baseline are implemented;
see HYBRID_V2_RESULTS.md. This expands structural coverage without establishing
a universal hybrid win or evaluating final truths.
