# Four-field log encoding and broader summaries — 2026-10-28

Completed six training runs: uniform/log layouts × seeds 7,17,27. Each trains
on 50,000 intermediate rows for 20 epochs and serves 100,000 generated rows.
Only the 92 frozen development queries were scored. No validation or final-
test oracle was accessed. All 18 tests pass; serialized models reload and
produce finite samples, including a separate-process reload for log seed 7.

## Design and departures
The experiment uses a public four-dimensional joint histogram of protocol,
port group, byte bin and packet bin. This replaces PrivBayes and its unresolved
support/accounting problems for this experiment; it is not a repair of upstream
PrivBayes or a reproduction of the full paper.

The configured 16 public uniform/log base bins are augmented with endpoints
from development predicates only. This gives 4×6×23×19 = 10,488 cells for
uniform and 4×6×22×18 = 9,504 for log. Hence the comparison changes both bin
locations and cell count; it is not a pure equal-cell-count ablation. The
summaries now cover every development query, including packet and byte ranges.
Each cell contains a noisy count and noisy bounded byte sum. Querying sums
uses disjoint full cells; arbitrary partial-cell predicates remain unsupported.
This summarizes reusable domains rather than caching oracle answers.

Replace-one adjacency and public fixed N=50,000 are assumed. Count-vector
sensitivity is 2 and sum-vector sensitivity at most 2×1,048,576. Independent
Laplace vectors use epsilon 1 each, total 2 in the ideal mathematical mechanism.
Counts/sums are clipped nonnegative, then sums bounded by cap×noisy cell count.
Seeded NumPy research randomness and oracle reports are not private releases.

For each layout/seed one count/sum release is reused across direct summary,
sampled table and VAE comparisons. Models see only a 50k-row sample drawn from
noisy counts, with integers sampled uniformly within bins. All neural inputs
use one-hot categories plus log1p(value)/log1p(cap). Thus 'log' changes upstream
bin geometry; the neural transform is log-scaled in BOTH conditions.

The upstream VAE_corr is unchanged: hidden=16, latent=4, lr=0.0005, beta=0.01,
batch=512, CPU, final-epoch saving. Generated numeric values are inverse-mapped,
clipped and rounded. The known categorical argmax/covariance-head limitations
remain. No architecture or loss improvement is claimed.

## Development results
MAE averages over the 46 queries of each aggregate and three seeds, including
zero-result and overlapping aggregate queries. These are descriptive averages,
not independent observations or confidence intervals. Per-query predictions
and median/p95 errors are retained in results.json.

| Layout / representation | Count MAE | Byte-sum MAE |
|---|---:|---:|
| Uniform full-cell stored sums | 1,444.7 | 385.36 MB |
| Uniform normalized count reconstruction | 1,660.8 | 411.36 MB |
| Uniform intermediate sample | 1,672.7 | 415.79 MB |
| Uniform VAE | 2,197.1 | 181.62 MB |
| Log full-cell stored sums | 1,479.3 | 407.42 MB |
| Log normalized count reconstruction | 1,197.6 | 49.56 MB |
| Log intermediate sample | 1,198.5 | 48.39 MB |
| Log VAE | 2,047.9 | 10.19 MB |

Normalization distinction: direct released cell counts sum to roughly 59k–61k
because clipping thousands of empty noisy cells creates positive mass. Sampling
normalizes that mass into probabilities, and N/M scales query estimates to the
public 50k total. The normalized reconstruction row computes the exact
expectation of this sampled representation. It is the appropriate comparator
for sampling/model attribution. Raw count-based reconstruction results are
also retained; they must not be conflated with normalized expectations.

The normalized-expectation and intermediate-sample results are close. The log
VAE has lower sum error here but worse count error. This can involve bias
cancellation; it does not demonstrate recovery of original telemetry. Log bins
help relative to uniform under this design, but the resulting errors remain
large. Per-cell bounded sums perform poorly: thousands of noisy sum cells and
nonnegative clipping overwhelm the signal. Broader coverage has a material cost.

## Complete sizes and feasibility
Each alternative size includes its array/model artifact plus shared decoding
metadata, with label maps, clipping, dimensions and privacy assumptions.

| Artifact | Uniform bytes | Log bytes |
|---|---:|---:|
| Full count/sum summary | 68,685–70,259 | 62,565–64,539 |
| VAE, full encoder+decoder | 29,208 | 29,208 |
| Compressed intermediate table | 257,755–258,809 | 216,797–217,793 |

At caps 4,096 and 16,384 bytes none fit. At 65,536 bytes both VAEs and log
summaries fit; uniform summaries and all intermediate tables are oversized.
This is feasibility accounting, not equal-used-size optimization. The previous
1.5 KB group summary remains a strong narrow-query baseline but cannot cover
packet/byte conditions and is not directly comparable on the full workload.

Construction charged total epsilon 2 to all derived methods for conservative
comparison. The VAE only uses the epsilon-1 count release and never uses the
sum vector; a future generator-only mechanism could allocate more budget to
counts, but that configuration has not been tested here. Similarly, count-only
summary sizes here conservatively include unused sum artifacts. Do not call
these fully optimized baseline curves.

Combined in-run construction/training/evaluation time was 40.48 seconds across
six runs, excluding initial imports. Timing includes repeated queries and
artifact writes; it is not an isolated serving-latency benchmark. No generated
serving cache is retained.

## Validation and artifacts
Configuration frozen before scoring: four_field_config.json, copied/hashed in
research/runs/four-field-v1/config.json. Source and workload hashes and query
IDs are in results.json. diagnostics.json adds normalized-expectation contrasts
and explicit cap feasibility without retraining or changing the releases.

Tests cover full-cell sums with byte and packet predicates, partial-cell
rejection, agreement with the independent count/sum evaluator, sampling support
and N/M scaling, plus the previous split/privacy-boundary correctness tests.
These tests do not constitute a formal DP proof.

```
.venv/bin/python -m research.train_four_field --out research/runs/four-field-new
.venv/bin/python -m research.analyze_four_field research/runs/four-field-new
.venv/bin/python -m unittest discover -s tests -v
```

## Next decision
Keep log encoding as the development candidate, but do not select a final model
from this evidence. Before allocation validation, test lower-dimensional
private marginals with an explicit shared epsilon budget and reusable query
coverage. They may avoid the large empty-cell penalty of the full 4D grid.
Retain full-grid and generator baselines. Tune on development only; selected
hybrid histograms are still not justified as an improvement.
