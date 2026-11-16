# Generator replacement and retained evidence v1

This separately frozen nonprivate development study addresses two priorities:
try to make the current PrvTel-specific gate unnecessary with a distinct model,
and test whether a small retained aggregate adds information missing from
synthetic outputs. A negative result, including a standalone-summary win, is a
valid outcome. Preserve all previous finals, source bindings, APIs and archives.

## Models and scope

Compare the existing verified nonprivate seed42 PrvTel adaptation with an
adapted classical Chow–Liu dependence-tree generator. Both represent the same
original20k-row eight-field archive. This is a model-family comparison, not an
assertion that the classical comparator is stronger, a new PrvTel version or
state of the art. No original VAE retraining or model selection occurs.

The tree maximizes summed pairwise empirical mutual information using a
deterministic maximum spanning tree rooted at PROTOCOL. Protocol IDs are exact.
Ports use16 public singleton service ports plus OTHER. Noncategorical fields use
public power-of-two bins with a zero singleton. Decoding uses fitted marginal
bin means with exact stochastic integer rounding; OTHER ports are drawn from
the public remainder. These are explicit coarsening/decoder adaptations, not a
published numerical reproduction. No parameter grid is searched. Reference
queries apply to original integer records, not a coarsened truth.

Method source: [Chow and Liu,1968](https://cs.nyu.edu/home/people/in_memoriam/roweis/csc2515-2006/readings/chowliu.pdf).
It is not PrivBayes and has no DP noise mechanism. The earlier retention
branch's negative hybrid results motivate strict standalone baselines; that
branch is read only and is not merged or rerun.

## Retained evidence and policies

At ingest, build one fixed public256-protocol ×17-destination-port-cell table:
16 exact service ports and their complement. Store count, IN_BYTES sum,
duration sum and maximum duration per cell, in an exclusive binary artifact.
Maximum serialized evidence is192KiB. No query catalogue or per-query oracle
label enters its construction. Public cells can answer aligned predicates
exactly; partial and unretained predicates receive conservative bounds or no
exact answer. A range bound is not a calibrated confidence interval.

This exact summary is raw-derived nonprivate state. Do not publish it as a DP
artifact or add arbitrary noise and call the resulting bounds certified. All
generators, summaries, existing auxiliary outputs and learned parameters in this
study are nonprivate. A genuinely private extension needs separately specified
measurements, sensitivity, composition and noisy-bound semantics. Privacy status
is held equally nonprivate here; no epsilon comparison is claimed.

For each generator freeze these six policies:

1. Answer every defined synthetic estimate.
2. Simple synthetic relative-SE gate, threshold0.02, no auxiliary model outputs.
3. Current frozen GuardTel: original COUNT/SUM rule and latest combined MEAN
   model/cutoff0.34026770985999927.
4. GuardTel plus evidence veto: reject an accepted estimate only when retained
   bounds prove it outside the original50% tolerance, or prove undefined truth.
5. Evidence fallback: use exact defined summary answers where available;
   otherwise retain the evidence-vetoed GuardTel decision and estimate.
6. Summary alone: answer only when evidence determines an exact, defined answer.

Both GuardTel instances use the same original saved PrvTel seed43/44 synthetic
outputs, explicitly charged to each gate arm. This measures frozen policy
transfer; it is not an independently optimized tree-specific gate. No new gate
fitting, threshold selection or error-label calibration is allowed. The simple
gate supplies a model-native auxiliary-free control. Summary-only is mandatory
and must not be hidden when it dominates a hybrid.

## New queries and fixed sampling

Reserve360 previously unused public canonical definitions,120 each COUNT,
SUM(IN_BYTES), MEAN(duration). Each aggregate has40 definitions in each of three
declared slices: summary-aligned protocol/destination-port predicates, partial
destination-port thresholds cutting OTHER, and predicates on unretained fields.
All queries have two distinct predicate fields. The mix intentionally probes
evidence capabilities; it is not a representative production workload.

Construction uses seed2026111601 and public constants only. Exclude every
earlier canonical definition, including the latest360/180 cutoff catalogues.
Original final definitions may be read for exclusion; never open their outcomes.
Numeric predicate thresholds are powers of two and therefore align with the
tree's declared log bins. This is a favorable, explicit workload restriction
for that representation, not evidence of arbitrary numeric-predicate transfer.
No synthetic support, source value or outcome filters query identities. Commit
queries, exact parameters, protocol, implementation and input/runtime hashes
before training the new tree, building actual evidence or collecting features.

Each generator produces five fresh4096-row batches with seeds11104729,
11130363,11155921,11181081,11206369. PrvTel uses verified checkpoint inference;
the tree uses ancestral sampling. Replaying or bootstrapping a saved primary CSV
is not an acceptable substitute. Auxiliary CSVs remain explicitly saved outputs.
All COUNT/SUM estimates scale to publicN20,000; MEAN does not scale.

## Lifecycle and costs

Validate the new runtime with invented-data and opt-in learned-generator
integration checks before freezing. The previous temporary runtime is incomplete
and must not be repaired in place. Bind the replacement interpreter, installed
distribution versions and platform; preserve its package inventory.

Require a clean committed checkout and absent attempt/output paths. Write one
permanent exclusive attempt marker. Ingest may read the original archive solely
to fit the tree and fixed evidence; do not compute per-query labels yet. Seal
plan, tree, evidence and frozen parameters before feature collection. Independent
workers deny raw, oracle, old-result and final-value access. They read retained
artifacts, produce synthetic features and freeze every policy decision.

Verify exact feature-to-decision recomputation, both workers and all source
bindings; seal all decisions before one new360-query oracle batch. Do not
rerun failed or interrupted scientific stages, change settings, inspect a
replacement test, or silently omit a failed generator. Keep private files0600
under a0700 directory and publish only aggregates and hashes.

Report actual retained bytes per policy by components: primary model, auxiliary
CSVs, learned parameters, evidence and conservative common serving-source payload.
Use one48MiB ceiling and report cap eligibility; an equal ceiling is not equal
artifact size or individual model optimization. Summary-only must not be charged
for an unused generator. Record the shared runtime-prefix content separately.
No cache or original raw table counts as serving state. No new release is built.

Measure new tree fit and evidence-build times. Existing VAE/auxiliary training
and historical oracle calibration are sunk costs with incomplete timing: disclose
them as unavailable, never zero. GuardTel's historical labeled calibration used
180 queries; its latest cutoff used360 separate synthetic-score questions,
without their labels selecting the cutoff. Record these dependencies rather
than claim a label-free system. Workers time model loading/sampling and the full
all-policy batch, with peak process RSS. These are local batch observations,
not isolated per-policy latency or HTTP service benchmarks.

## Outcomes and interpretation

Report zero/nonzero/undefined truth and reference-support strata as well as
every fixed arm, aggregate and slice: answered/total, coverage, serious
error count/rate, within-tolerance count, answered undefined truths and native
COUNT/SUM/MEAN MAE. Serious error stays abs(error)/max(abs(truth),1)>0.5,
including answered undefined truth. Within tolerance is not exact correctness.
Zero answers cannot qualify as a successful policy.

A prespecified descriptive5% answered-error target is reported for each fixed
operating point, alongside coverage. It is not a population risk guarantee,
confidence bound, or permission to choose a new threshold from the test.
Report pairwise coverage/error/usefulness tradeoffs, including cases where
the alternative generator alone or standalone evidence removes the reason to
use GuardTel. Do not declare universal superiority from unequal answer sets,
select a winning slice, or claim a new algorithm from these adapted baselines.

This is fresh-query development over an already inspected training/archive
reference. Families and records were previously inspected, and query outcomes
are correlated. There is no independent-record, unseen-dataset, training-seed
replication, certified privacy or statistical-significance claim. The completed
96-query final and all retention-study finals remain closed. No API promotion,
submission replacement or further scientific stage follows automatically.
