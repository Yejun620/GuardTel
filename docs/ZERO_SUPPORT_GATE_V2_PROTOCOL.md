# Zero synthetic support gate, development version 2

This is one post hoc calibration ablation motivated by the already inspected
v1 failure analysis. The calibration labels and the broad failure counts were
already known. This document and the implementation are hash-bound before the
new comparison is computed; this is not a preregistered or independent test.

## Fixed change

Start with the recorded `combined;target=0.5` v1 policy: minimum per-batch
synthetic support0, maximum relative sampling SE0.02. Preserve its decisions,
then additionally abstain if `support_total == 0` across all five batches.
Return no estimate and reason `zero_synthetic_support` for these new abstentions.
Retained estimates are identical to v1. Previously abstained queries stay
abstained, including undefined MEAN estimates.

The check is on total synthetic support, not zero estimated value, zero
reference support, or an empty individual batch. A zero SUM with matching
synthetic records is still eligible under the original policy. Neither raw
truth nor reference support is an input to the gate. This v2 refers to the
development gate only, not the separate native privacy-v2 implementation.

## Comparison and boundaries

- Reuse the sealed `fresh_v1` calibration features: one nonprivate seed42 model,
  five existing inference seeds,4096 records per seed,20k reference rows.
  No new inference, training, raw-record query execution or threshold fitting.
- Compare answer-all, the frozen v1 policy, and this single v2 rule on all180
  calibration queries. Parse no validation labels or results. Hashing sealed
  validation files for preservation checks is permitted.
- Keep coverage denominators at all180 queries. Serious error keeps the v1
  definition: stabilized relative error >0.5 with floor1 in native aggregate
  units; an answered undefined truth is serious. No-answer risk is undefined.
- Report accepted counts, coverage, serious errors among accepted answers,
  and accepted within-tolerance answers. Describe every newly removed answer
  as either serious or within tolerance; separately count exact correct zeros.
  Report COUNT/SUM/MEAN and reference-support strata without pooling native
  absolute-error units. Reference support is offline reporting only.
- The old50% calibration target is a benchmark, not a constraint on this
  ablation. Report whether v2 still reaches it. Do not relax any thresholds
  to recover coverage, search alternatives, or select a winner from these data.
- Save versioned parameters and a sealed comparison under a new ignored run
  directory. Export aggregate metrics and provenance hashes only. Refuse
  overwrites of existing plans, runs and report exports.
- Preserve all prior runs, code bound to them, and the original96-query final.
  This experiment provides no new validation/final evidence, cross-checkpoint
  replication, accuracy guarantee, or privacy guarantee.

The follow-up decision should depend on both the serious errors avoided and
the useful answers lost. A lower answered error rate at much lower coverage
does not establish a better gate at matched coverage or a deployable release.
