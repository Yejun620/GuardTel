# Development and final archive-query evaluation

The project summarizes a retained network-telemetry archive. Comparing synthetic
answers to the same archive used for model training is valid for this task.
The held-out unit in this protocol is **query identity**, not a previously unseen
data row or timestamp. No absolute event timestamp is validated in this dataset.

`configs/evaluation/query_split_v1/development.json` contains the eight queries
already inspected. The primary development score remains mean absolute relative
error over TCP count, UDP count, UDP-destination53 count, UDP-incoming-bytes<1024
count and summed incoming bytes. Trivial all-flows count and the two count=1 port443
queries are diagnostics and are excluded from configuration selection.

`final_queries.json` freezes 96 new query identities: 32 each at predicate
complexity 1, 2 and 3. Aggregations are 48 COUNT, 24 SUM(IN_BYTES), and 24
MEAN(FLOW_DURATION_MILLISECONDS). Predicates use protocol, source/destination
ports, bytes, packets and duration. Values are schema-defined fixed thresholds;
no input rows, oracle answers or synthetic outputs were read to select them.
SHA256 hashes are recorded in `manifest.json`. The files are created once and
refuse overwrites; exact canonical query identities do not overlap development.
All simple COUNT-by-protocol and COUNT-by-destination-port queries are also excluded: their answers are exposed by development distribution tables. Queries may share predicates, so disjoint identities do not establish independence. The unscored draft is retained separately and is not an evaluation suite.

This split was made after initial experimentation. It is not a preregistration
or a new external benchmark. Rare and zero-support queries can occur; their
answers have intentionally not been computed. Current analyses and automatic
training-completion diagnostics must not read or evaluate this final suite.

Before final evaluation, freeze the model settings, how seeds are aggregated,
synthetic sampling budget, gate code and gate thresholds using development only.
The GuardTel gate and all baselines still need implementation/validation; this
protocol does not claim they exist. Freeze a release manifest with code/config
hashes before running final queries. Do not choose a seed by final results.

The offline oracle may read raw archive data; serving/gating must not. For COUNT
and SUM, scale synthetic answers by reference_rows/synthetic_rows; MEAN is not
scaled. For nonempty predicates, compute mean over qualifying rows. If either
sample has no matching rows, MEAN is undefined and must not silently become zero.

Report absolute error, relative error only where a nonzero truth makes it defined,
and count absolute error normalized by archive size. Report zero/low-support
queries separately; do not divide by zero or remove them after looking at errors.
Define support bins before evaluation: 0, 1–9, 10–99, 100+. Raw support is an
offline analysis label, never a gate input in serving.

For GuardTel, report coverage (answered/all queries), answered-query error and
failure/undefined rates, by predicate complexity and support. Compare answer-all,
support-only, variance-only and the combined gate at matched coverage, including
the full coverage/error curve. Threshold selection uses development only. Report
all predetermined model seeds, their mean and variability; do not present a lucky
seed as the final result. Generated-sample seeds are distinct from training seeds.

Non-private reference runs and internal noise-preprocessing variant runs now
exist. None establishes a certified DP guarantee. Reviewed native-DP input and
system privacy accounting remain separate work. Neither this split nor CPU
diagnostics establishes full PrvTel paper reproduction.

The frozen GuardTel evaluation contract (serious-error label, calibration workload v1,
metrics and decision rules) is `docs/reports/10_EVAL_CONTRACT.md` (v1.0, 2026-11-08).
Where it is more specific it takes precedence; in particular, gate fitting and thresholds use
the development and calibration suites, never the final suite.
