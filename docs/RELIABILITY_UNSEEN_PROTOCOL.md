# Frozen per-query reliability rule on unused development families

This is a separately authorized development check on the personal branch. The
completed96-query final, prior experiments, API and submission stay unchanged.
No final labels/results are read, and no scored final is rerun or tuned against.

## Frozen candidate and workload

Use exactly the aggregate-specific model and calibration-derived per-query
thresholds from reliability-score v1. Copy them into a checksum-bound public
operating-rule file before this run. No fitting, threshold change, pooled-model
selection or new training is part of this experiment.

Before accessing new features or truth, build180 public queries from seed
2026110910. Exclude every predicate-field family appearing in the prior180/180
development queries, the old8 development definitions and the96 final public
definitions. The last catalogue is read only for exclusion; no final outcome
values or per-query results are accessed. Only three families remain:

- IN_PKTS + PROTOCOL (arity2);
- IN_BYTES + L4_DST_PORT + L4_SRC_PORT (arity3);
- L4_DST_PORT + L4_SRC_PORT + PROTOCOL (arity3).

Each family has20 public conjunctions, each asked as COUNT, SUM(IN_BYTES) and
MEAN(FLOW_DURATION_MILLISECONDS):60 questions per family and per aggregate,
180 total. Ten conjunctions use selective public constants; ten use public range
predicates. The code lists all constants and chooses them without record, output
or label access. The same conjunction is shared across the three aggregates;
these queries are correlated. There are no arity1 queries. This workload tests
these remaining combinations only and does not represent the old query mix.

The generated definitions, study config, exclusion identities and operating rule
are committed with this protocol and implementation before sampling/scoring.
The input loader checks hashes, identities, roles, family balance and budgets.

## Generation and separation

Retain primary nonprivate training seed42 and the same trusted model, schema,
preprocessing and public reference N=20,000. Draw five fresh4096-row batches
with new fixed inference seeds3104729,3130363,3155921,3181081,3206369. These
are sampling seeds, not additional training replications. Use the two unchanged
full20k saved synthetic outputs from training seeds43/44 as auxiliary support.
Their legacy source allowlist still has a calibration role tag; only its
checksum-bound synthetic CSV collector is reused for the new public queries.

A separate worker denies raw data, all `*_truth.json`, old experiment results,
final definitions, final runs and all other private runs. It reads the verified
serving artifact, new public inputs and frozen scoring code, then produces
primary/auxiliary features and every answer set. The worker cannot fit a model
or read offline labels. Python guards are engineering checks, not an OS sandbox
or a privacy proof.

The worker runs from an empty temporary working directory, with Python user-site
and bytecode disabled and its plotting cache confined to temporary scratch.

The controller writes a permanent attempt marker and plan binding source,
workload, candidate, bundle and reference identities before launching the worker.
It validates and seals all features and decisions before opening raw records.
Only then does a separate offline step open the same checksum-matched20k pilot
reference and compute labels for these180 new queries once. That reference was
used for model training; this is a new-family development check, not a held-out
record test or a new final evaluation. No new data acquisition is needed.

## Fixed comparisons and interpretation

Primary operating points: answer-all defined estimates, original fixed v1,
unchanged saved-output consensus, and the frozen aggregate-specific score with
its existing per-query thresholds. There are no batch quotas in the candidate
operating rule. Report coverage, serious-error rate, within-tolerance count,
undefined estimates/truths, native MAE by aggregate, and family/aggregate strata.
All queries remain in coverage denominators. Undefined estimates always abstain;
answered undefined truth counts as serious. Serious error remains absolute
error/max(abs(truth),1)>0.5. Estimates are never corrected or replaced.

Prespecified descriptive success criterion: candidate coverage>=50%, coverage
at least that of frozen consensus, and serious-error rate strictly below frozen
consensus. Undefined risks fail this criterion. It is a useful operating-point
check, not a significance test or an accuracy guarantee. Report mixed native
errors even if this criterion passes.

Secondary diagnostic only: before labels, use consensus's actual per-aggregate
answer counts as quotas and rank all primary-defined estimates by frozen score,
then canonical definition for ties. Compare this exact coverage/composition with
the original consensus set. Report boundary tie-group sizes and selected counts.
This label-free batch diagnostic is not the per-query operating rule and cannot
be selected to replace it after scoring.

## One attempt and stopping

Refuse any existing attempt or output before inference, truth access or Git
checks. A failed attempt stays preserved; do not automatically retry inference or
labels. Recheck source/input identities and result seals. Keep raw labels and
per-query features/decisions under ignored runs, all0600; publish aggregates,
hashes and an honest outcome only. Tests use invented records and parameters.
Verify all protected prior files, branch refs and submission bytes unchanged.

Run this frozen check once. No retuning, API promotion, archive replacement or
remote action follows automatically. The rule was designed after earlier
development findings, and this one workload/model shares records/model family
with them. Do not claim independent replications, formal risk bounds, privacy,
or generalization beyond these unused public families. Preserve a negative or
mixed result and leave the completed final closed.

Software verification uses invented inputs only:

```bash
python3 -B -S -m unittest discover -s tests -p test_unseen_development.py -v
```
