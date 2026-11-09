# GuardTel development and calibration pipeline

November9,2026. Development work on a separate branch from main. No final-query
scoring or native-DP claim is authorized by this protocol. Earlier retention
research and its completed final evaluations stay unchanged and separate.

## Public choices before any new labels

- Add360 schema-defined queries:180 calibration and180 development-validation,
  each balanced across COUNT/SUM(IN_BYTES)/MEAN(duration) and1/2/3 predicates.
  Fixed public constants and seed20261109 determine them. Entire predicate-field
  families stay in one development role; exact identities exclude the original8
  development and96 final definitions. Reading final definitions for exclusion
  is allowed; evaluating them is not. The original catalogue bytes stay fixed.
- Reference is exactly the original20,000-row NF-UNSW-NB15-v2 selected pilot,
  SHA256 `f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30`.
  Reconstructing/downloading it must reproduce that identity before new oracle
  labels are accepted. Raw support/truth stay in ignored offline output.
- Default fresh backend is the existing nonprivate seed42 retained model.
  Five independent sampling seeds104729/130363/155921/181081/206369,4096 rows
  each; validation uses the same seeds plus1,000,000. No new model training.
  Replay is permitted only as an explicitly labeled software demonstration;
  resampling saved CSVs is not fresh VAE variability or model validation.
- Point answers pool all generated rows. COUNT/SUM scale to public N=20,000;
  MEAN pools qualifying rows without archive scaling. Empty mean is undefined.
  Features use synthetic support and replicate dispersion only, never raw truth.
- Relative standard error is sample-SD/sqrt(5) divided by max(abs(point),1),
  in each aggregate's native units. It is a heuristic sampling feature, not a
  bound on model bias or a calibrated confidence interval. Any undefined
  replicate mean makes its uncertainty unavailable rather than silently zero.
- Support thresholds:0/1/2/5/10/20/50/100. Uncertainty thresholds:
  0/.02/.05/.1/.2/.5/1/2/unbounded. Policies:answer-all/support-only/variance-only/
  combined. Coverage targets:.25/.5/.75/.9/1. Thresholds use calibration only.
- Serious error means stabilized absolute relative error >.5, floor1 in the
  native COUNT/byte/ms unit. Answered undefined truth counts as a failure.
  Ordinary relative error remains undefined at zero truth; report zero/rare
  support separately. Absence of answers gives undefined risk, not perfect risk.
- Validation reports fixed policies' achieved coverage and error without
  reselection. An additional predeclared top-k feature-rank comparison enforces
  matched batch coverage without reading validation labels to rank queries.
  These quota curves are an offline comparison, not deployable per-query gates.

## Deliverables and boundary

Public workload, strict query semantics, bounded offline oracle, a separate
feature-collection process, calibrated policies and coverage/error reporting
are development tooling. The serving gate must accept no raw truths/support.
Python-level read guards are engineering checks, not an OS sandbox or DP proof.
The published model is nonprivate; threshold selection from exact labels is
also outside any private-system claim. Source data, generated rows, labels and
per-query errors remain in ignored data/runs directories.

No final evaluation is part of this work. A later explicit release must freeze
model/artifact, inference seeds/budget, code, gate parameters and metrics before
the one96-query final pass. Development-validation is not a new untouched final.
Chronology, sampling and label selection do not establish independent queries
or chronological generalization.
