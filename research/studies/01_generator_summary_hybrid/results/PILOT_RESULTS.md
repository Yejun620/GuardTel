# First CPU pilot — 2026-10-28

A complete baseline-variant run succeeded on 50,000 CIDDS-001 external-server
flows, with 20 epochs of the upstream basic VAE. This is not full PrvTel
reproduction and does not establish an end-to-end privacy guarantee.

Configuration/deviations: research/README.md. Locked packages:
research/requirements-lock.txt. Actual Python in .venv: 3.13.9 (uv selected the
installed Anaconda interpreter); PyTorch 2.14.1. MPS availability returned False
in this execution context; CPU was explicitly selected.

Run: research/runs/pilot-7-fixed/results.json and summary.json.
The first attempt stopped before training because the source column is Dst Pt,
not Dst Port. The corrected adapter completed successfully.

Measured wall time inside pilot: 3.42 seconds, excluding imports/download.
Peak process RSS: 492,552,192 bytes. One seed only.

| Representation | Complete retained bytes | Median count absolute error | p95 count absolute error |
|---|---:|---:|---:|
| Private joint histogram | 2,674 | 3.87 | 7.11 |
| Compressed sampled private table | 45,601 | 5.01 | 92.61 |
| Basic VAE, 100k generated rows | 17,953 | 44.81 | 188.75 |

All sizes include the shared metadata file; these are separate baseline
representations, not matched-size competitors. No allocation rule has been
validated. The model file includes encoder and decoder weights.

The 24 public protocol/port-group diagnostic queries contain 13 zero groups
and 5 nonzero groups with at most 50 original rows. Thus pooled median errors
can be misleading, especially byte-sum errors. Per-query truth and predictions,
including five 5,000-record serving draws, are in results.json. Relative error
floors are one flow and 1,048,576 bytes and were specified before summarization.

For this narrow workload, the VAE adds count error compared with retaining the
histogram directly, despite occupying more bytes. This is evidence against
assuming the generator is automatically the best retention format. It does not
establish the outcome for richer predicates or the original PrvTel model.
Byte results also reflect coarse midpoint reconstruction in the sampled table;
no clean additive attribution of error is claimed.

Validation: four evaluator tests passed; fresh model reload using retained
files alone generated 100 finite rows with valid one-hot categories. This checks
artifact sufficiency, not operating-system enforcement of serving isolation.

Remaining work: actual PrivBayes/correlation-aware reproduction; richer public
query workload with held-out templates; stage comparisons with exact synopsis
expectations; query latency and seed variation; fair byte-cap baselines; then
uniform and discrepancy-selected histograms if diagnosis supports them.
