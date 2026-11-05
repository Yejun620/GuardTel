# Public-bin and bounded-sum experiment — 2026-10-28

Completed 25 releases: five candidate representations × five noise seeds on
the same 50,000-flow source window. All 24 queries remain development queries.
This tests alternative representations, not repaired PrivBayes or an improved
VAE. The previous PrivBayes results are diagnostic context, not a matched-
privacy comparator because its privacy accounting remains unresolved.

## Experimental controls
Configuration: representation_config.json, copied and hashed into each run.
100 bins for both layouts. Uniform edges span integer bytes 0..1,048,576.
Log layout has 16 unit-width bins followed by 84 geometric-width bins; all
edges are public integers, independent of data. Reconstruction uses the exact
mean of integer values in each half-open bin. This differs slightly from the
upstream continuous-uniform-then-round decoder; comparisons here share the
same decoder. Clipping and original source are identical across methods.

Five seeds: 7,17,27,37,47. Two independent count/sum RNG streams are spawned per
seed. Each sum method receives the same sum-noise vector for paired comparisons.
Shared count-cell draws likewise pair the two bin layouts. The initial v1 run
used sequential RNG draws and is retained for traceability but superseded by
representations-paired. No final-test queries were used to revise candidates.

Mechanism: fixed public supports, fixed public N, replace-one adjacency.
Count-vector sensitivity <=2; group clipped-sum-vector sensitivity <=2*cap.
Count-only methods spend epsilon=2 on counts. Count+sum methods split 1+1.
Noise scales are sensitivity/epsilon. Clamp counts and sums nonnegative, then
bound each sum by cap times its noisy group count (post-processing). The
ideal Laplace mechanisms compose to epsilon=2, delta=0 under those assumptions;
this seeded NumPy implementation and its oracle outputs are not production
private releases. Floating-point/secure-randomness issues remain unaudited.
No learned domains or data-dependent candidate selection occur in these methods.

The count+sum variants retain binned counts plus 24 group sums, not sums per
byte bin. Group-only retains 24 counts and 24 sums. They support aggregating
protocol/port groups but do not support arbitrary byte-range SUM predicates.
Group-only is therefore a narrow-workload baseline, not a general substitute.

## Results
Mean absolute errors below average over the 11 nonzero groups and five seeds.
Sizes include compressed array files and full serving metadata for each run.
No source rows, private training table or synthetic cache are required to serve.

| Representation | Retained bytes across seeds | Count MAE | Byte-sum MAE |
|---|---:|---:|---:|
| Uniform binned counts, reconstructed sums | 11,619–11,860 | 49.32 | 44.95 MB |
| Log binned counts, reconstructed sums | 12,153–12,411 | 42.32 | 3.30 MB |
| Uniform binned counts + group sums | 11,929–12,166 | 99.05 | 1.03 MB |
| Log binned counts + group sums | 12,402–12,684 | 86.35 | 1.03 MB |
| Group counts + group sums | 1,417–1,475 | 2.02 | 1.02 MB |

At the declared caps of 4,096 / 16,384 / 65,536 bytes, only group-only fits the
smallest; all methods fit the other two. These are feasibility checks, not
fully optimized accuracy/storage curves at equal used sizes.

Without noise, replacing original bytes by integer-bin expectations gives
nonzero-group sum MAE 18.61 MB for uniform bins and 0.180 MB for log bins
(about 104× smaller on this development window). With count noise, log bins
still reduce reconstructed-sum MAE substantially, but remaining error is large.

Empty groups expose the positive bias introduced by clipping noisy cells:
uniform and log count-only methods both average 48.29 false flows per zero
query because each query aggregates 100 clipped cells. Their zero-group byte
MAEs differ: 25.24 MB versus 3.60 MB. Group-only averages 0.73 false flows and
0.151 MB per zero query. Count+sum binned methods spend less budget on counts,
which approximately doubles the false count contribution.

Group-only nonzero sum MAE ranges from 0.355 to 1.747 MB across five seeds.
Thus even the better mean result is not a reliable accurate answer for every
small group. The global byte cap induces large sum noise. These are five
realizations on one window, not confidence intervals or generalization proof.

## Decision
Use public log bins as a candidate encoding for further development. Keep
bounded group counts/sums as a mandatory strong baseline. Do not claim a
hybrid is necessary or superior: for these supported queries, the compact
summary-only baseline is strong. Broader held-out predicate templates and
byte-range queries are needed to test where generator flexibility helps.

Next: freeze richer development/validation/test query families, specify query
coverage for every representation, then evaluate log encoding in the model
pipeline with fair storage/privacy accounting. Any extra summaries from raw
records require explicit budget composition; they are not free postprocessing
of an existing release. Reducing the clipping cap changes the estimand and
must never be presented as improvement against the old uncapped truth.

## Reproduce and artifacts

```
.venv/bin/python -m research.compare_representations --out research/runs/representations-new
.venv/bin/python -m unittest discover -s tests -v
```

Machine-readable results: research/runs/representations-paired/results.json.
Includes every seed/query prediction, zero/rare/nonzero metrics, cap feasibility,
configuration/source hashes, construction+I/O duration and single-batch query
time. Timing is instrumentation only, not a repeated latency benchmark.
Serialized per-method releases are reloaded before query evaluation.

11 tests pass, including public-bin boundaries/clipping, exact noiseless group
sums, replace-one sensitivity edge cases and postprocessed sum bounds.

## Follow-up completed
Broader query families and strict coverage rules are frozen in WORKLOAD.md.
Current compact summaries cover few multi-field queries, so coverage and
common-supported query sets must accompany future accuracy comparisons.
