# Budgeted retention for conditional telemetry analytics

**Research progress report · November 4, 2026 · Bilol's retention study**

## Executive finding
The tested generator-plus-summary archive did not establish an advantage over
simpler representations. On the frozen final workload, summaries reduced count
error but increased byte-sum error. At the smaller storage cap the hybrids
behaved exactly like generator-only; at the larger cap they behaved exactly
like summary-only, while retaining an additional model.

A useful contribution of this work is the diagnosis: substantial conditional
byte distortion appeared before neural training. Public log bins improved
reconstruction, while noisy empty cells and workload dimensionality remained
important limits. Selecting summaries by agreement with private intermediate
data could not establish that they were accurate against the original records.

## 1. Question and intended mechanism
Given a fixed complete retained-size cap and a stated privacy mechanism, should
an archive retain a generator, summaries, or a combination? The proposed hybrid
uses a smaller generator and selected conditional count/byte-sum histograms.
It serves a covered query from one histogram and otherwise samples the model.

The proposed selector ranks reusable summaries using development-query
private-input versus generator discrepancies, normalized by public scales and
serialized cost. The experiment tests this heuristic; it does not assume it is
novel or that combining a generator and histograms is itself a contribution.

This study is separate from the GuardTel team's Answer/Abstain gate. Its dataset,
query suite, mechanisms and conclusions must not be substituted for that project.

## 2. Scope and experimental contract
The source window is the first 50,000 records in CIDDS-001 external-server week1.
CIDDS contains emulated traffic; this contiguous subset is not representative
of arbitrary production telemetry. Four fields are retained: public protocol
category, public destination-port group, bytes, and packets. Bytes are clipped
to 1,048,576 per flow; packets to 65,536. Query predicates apply after clipping.
Port OTHER is a group rather than an individual port. Absolute timestamps and
exact flow reconstruction are outside the experiment.

The implementation began from official PrvTel commit
`87750339670b63a9568036fdc607df623b47bf71`. A reduced CPU reproduction used the
repository's PrivBayes describer/generator and unmodified correlation-aware VAE.
Missing library support is supplied by pinned DataSynthesizer 0.1.13. Later
controlled retention experiments replace PrivBayes with explicit public-support
histogram releases. They use public one-hot categoricals/log-scaled continuous
features rather than the complete paper's embedding/GMM pipeline. The work does
not reproduce the paper's numerical results.

The archive row count is assumed public. Synthetic COUNT/SUM estimates scale
by N/M; SUM always uses the same clipped byte estimand as the oracle. Serving
bundles exclude original records, private training tables and oracle answers.
Offline evaluation can read the source window. File separation and retained-only
reload checks establish dependency sufficiency, not operating-system isolation.

## 3. Locate the loss before changing retention
The initial PrivBayes controls compared original answers, empirical bin
reconstruction, no-noise Bayesian-network expectations, noisy-network
expectations, intermediate draws and model draws. Exact enumeration of the
small four-field network avoided attributing sampling noise to representation
error. The no-noise control is explicitly non-private debugging evidence.

For TCP/port80, the clipped source byte sum is 414,520. Uniform-bin reconstruction
raises its expectation to 19,917,701; the no-noise network gives the same answer.
The noisy network expectation is 102,427,776, versus a sampled estimate of
101,413,208. This query's largest distortions therefore precede model fitting.
The learned noisy/no-noise network edges happen to agree for this seed; this
is not evidence that structure selection is harmless generally.

![Pre-training byte distortion](../../../report/figures/stage_distortion.png)

**Figure 1.** One development query/seed. Specified controls reveal pre-training
loss. Signed differences along these controls do not make absolute errors
additive, and a model's smaller final error can reflect bias cancellation.

Public log-spaced bins reduced noiseless reconstruction SUM MAE on the early
11-nonzero-group development workload from18.61MB to0.180MB. Subsequent lower-
dimensional direct summaries also avoided much of the empty-cell penalty of
full4D histograms. However, freshly measuring different raw-data marginals is a
separate budgeted mechanism; such improvements are not free postprocessing of
an already lossy release.

## 4. Retention mechanisms and accounting
Final candidates share one saved log-layout private intermediate table per
release seed. Its upstream histogram construction used count and clipped-sum
Laplace vectors with nominal epsilon1+1 under replace-one adjacency, public
supports and fixed N. The generator consumes the count-derived intermediate
table; the nominal construction cost is conservatively charged in full.

Each candidate summary is exact postprocessing of that intermediate table.
The catalog contains four one-field, six two-field and four three-field
count/sum marginals. The uniform control uses a seeded public catalog order.
The discrepancy policy ranks private-input disagreement per serialized byte;
its scales are N for counts and N×byte_cap for sums. Static ranking does not
optimize redundant coverage or know whether a discrepancy corrects model bias.

Serving selects one fully covering retained summary with fewest cells and a
lexical tie-break. Partial cells are unsupported. Hybrids fall back to the
generator; summary-only returns null rather than inventing zero. Summary-only
discrepancy selection uses width16 as a construction-time reference, but retains
no neural model.

Complete size counts all retained weights, summaries, bins, label maps and
model/decoding/routing metadata. Persisted generated caches are absent. The
full encoder plus decoder is counted conservatively. Configurations exceeding
the byte cap are recorded as infeasible. Caps are equal, but used bytes and
coverage can differ; these are not globally optimized baseline curves.

Mathematical Laplace sensitivities are explicitly bounded, but fixed seeded
NumPy research randomness, floating-point behavior, prior upstream problems
and oracle-bearing research outputs preclude claiming a deployable end-to-end
DP release. No user/IP-level privacy or sampling amplification is claimed.

## 5. Evaluation freeze and validation choice
The retention workload was generated from public categories and thresholds:
92 development,276 allocation-validation and1,088 final aggregate queries.
Predicate-field families are disjoint across splits; prior inspected queries
remain development. Numeric thresholds are shared, predicates overlap, and
answers can imply related aggregates. This is template holdout on the SAME
archive, not independent records or external-benchmark generalization.

The final shortlist contains generator-only, uniform/discrepancy hybrids and
uniform/discrepancy summary-only at32/64KiB. Generator-containing methods use
width16; broader width sweeps were development work. Release/model seeds are
7,17,27. Each neural estimate uses100,000 rows, with serving seeds7001–7003.
Three draws per model quantify sampling; they are not nine independent models.

The objective fixed before validation oracle access equally weights stabilized
relative MAE for COUNT and SUM, using floors1 flow and1,048,576 bytes. A method
requires full coverage to receive a full-workload objective. Otherwise its
coverage and supported-subset error are reported separately. Tie-breaks are
objective, maximum retained bytes, then lexical method ID.

Validation selected generator-only at both caps. The final manifest froze that
choice, all comparators/seeds/metrics, source/workload hashes and every serving
bundle/code hash before final inference and oracle scoring. Selection was never
changed after final results. This local engineering freeze is not external
preregistration or a full environment attestation.

## 6. Frozen final results
Errors average over544 queries of each aggregate and the predetermined seeds/
draws. MB denotes decimal million bytes. The combined objective is a ratio,
not a percentage accuracy.

| Full-coverage method | COUNT MAE | SUM MAE | Combined objective |
|---|---:|---:|---:|
| Generator-only,32 or64KiB |497.54|0.998MB|58.70|
| Uniform/discrepancy hybrid,32KiB |497.54|0.998MB|58.70|
| Discrepancy summary-only,32KiB |224.27|2.965MB|44.56|
| All hybrid/summary-only methods,64KiB |224.27|2.965MB|44.56|

At32KiB, uniform summary-only covers94.12% across seeds/draws, so it has no
full-workload score. On the explicit common-supported query set, count MAE is
522.99 for generator/hybrids versus239.70 for both summary-only methods; sum
MAE is1.015MB versus2.713MB. The improvement/tradeoff remains, without comparing
different query subsets as though they were identical.

![Final accuracy and storage](../../../report/figures/accuracy_storage.png)

**Figure 2.** Full-coverage representative configurations. Points average
model-seed means after averaging their serving draws; whiskers show the three
model-seed range, not confidence intervals. Storage is the maximum complete
size across seeds. A hybrid at64KiB retains more bytes without changing the
summary-only answers; an accuracy–storage frontier is not established by
connecting these configurations with an interpolated curve.

At32KiB, width16 hybrid summaries cannot cover final triple-field templates;
all final answers use generator fallback. At64KiB, all final answers route to
summaries. Thus these hybrids never outperform both simpler representations.
The generator bundle uses at most29,857 bytes; the32KiB discrepancy summary-only
bundle32,741; the64KiB hybrids61,762, versus33,273 for summary-only.

![Validation and final objective](../../../report/figures/validation_final.png)

**Figure 3.** The combined ranking reverses on the held-out templates. Generator-
only remains the validation-selected configuration; the report does not replace
it with the better-scoring final comparator. Summary-only's count advantage and
sum disadvantage are both material.

The final workload has752 zero,170 rare (1..50),166 common aggregate queries;
these duplicate544 predicate instances across two aggregates. Approximately69%
of predicate instances are empty. Generator-only zero-group count MAE is164.84
and sum MAE0.060MB; summary-only gives119.14 and3.278MB respectively. Neither is
reliably accurate for every filtered group. Model-seed-specific mean sampling
SD is only6.81–9.16 flows and4,315–6,862 bytes, showing why repeated draws alone
cannot diagnose these large systematic errors.

## 7. Conclusions, limits and next decision
The tested static discrepancy-per-byte retention heuristic has no demonstrated
hybrid advantage on this experiment. It helps preserve agreement with a private
input, but that input is itself distorted. Compact summaries are a mandatory
strong baseline, and coverage/cell dimensionality matter as much as model size.
The validation-to-final reversal also shows that the chosen combined objective
and query mix affect configuration selection.

The evidence is limited to one50k CIDDS window, grouped port/protocol domains,
public clipping, a reduced upstream model and three releases. Missing baselines
include optimized private graphical/workload mechanisms and a compressed exact
non-private reference under an equally complete size convention. Construction
latency, repeated serving latency and total worker-memory measurements are not
fully benchmarked. The project does not yet establish publishable novelty,
privacy certification or a general accuracy–storage optimum.

The final set is now used. Further method design must label reuse honestly and
adopt a new versioned development/validation plan with fresh archive replications
before another claimed held-out result. Aggregate-specific routing, different
privacy allocation or a stronger private representation are future hypotheses,
not improvements justified by retuning against this final set.

## 8. Reproducible deliverables
- [Original proposal](../../../docs/background/02_RETENTION_RESEARCH_PROPOSAL.md) and [context](../../../docs/background/01_PRVTEL_CONTEXT.md).
- [Migration/environment instructions](../../../docs/reproducibility/MIGRATION.md) and dependency lock.
- [Attribution controls](ATTRIBUTION.md), [representation tests](REPRESENTATION_RESULTS.md), [four-field pipeline](FOUR_FIELD_RESULTS.md).
- [Marginal baselines](MARGINAL_RESULTS.md), [hybrid v1](HYBRID_RESULTS.md), [expanded hybrids](HYBRID_V2_RESULTS.md).
- [Frozen workload](../protocols/WORKLOAD.md), [validation](VALIDATION_RESULTS.md), [final freeze](../protocols/FINAL_FREEZE.md), [final results](FINAL_RESULTS.md).
- `figure_manifest.json`: hashed inputs and seed-level plotted values.
- `build_figures.py`: regenerate PNG/SVG figures from saved local results.

Run from GuardTel root:

```
MPLCONFIGDIR=/private/tmp/guardtel-mpl ../.venv/bin/python research/report/build_figures.py
```

Use the separately installed research environment on other machines. Local raw
CIDDS data, model bundles, predictions and oracle outputs are intentionally
Git-ignored under `research/runs/`; a source clone alone does not contain them.
Do not distribute the offline oracle tree as part of serving. Historical tests
reached41 passing checks; report generation also verifies frozen input hashes.

## Follow-up: consistency-aware private summaries
A subsequent fresh-archive experiment is complete; see
[CONSISTENCY_RESULTS.md](../../02_consistency_postprocessing/results/CONSISTENCY_RESULTS.md). It finds strong gains from
public-N count projection and byte-bin sum bounds against the tested clamping
baseline. That positive result belongs to a new synopsis experiment; it does
not alter the frozen hybrid results above. Its archive roles, measurements,
selection and limitations are documented separately.
