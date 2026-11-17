# Real-data SUM/MEAN design — frozen, execution not admitted

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**The prospective comparison is specified before any new record extraction or
measurement.** It reserves 20,000 ToN V2 source positions disjoint from the old
COUNT cohort, fixes 360 queries and adds an exact consistency-based summary
control. The reserved records have not been materialized or scored.

- [Immutable prospective protocol](PROTOCOL.md)
- [Methods, budgets, success criteria and resource caps](../../../configs/evaluation/ton_sum_mean_v1/plan.json)
- [Frozen queries](../../../configs/evaluation/ton_sum_mean_v1/queries.json)
- [Prior-definition exclusions](../../../configs/evaluation/ton_sum_mean_v1/exclusions.json)
- [Cohort recipe and private-reservation commitment](../../../configs/evaluation/ton_sum_mean_v1/cohort_recipe.json)
- [Design freeze map](../../../configs/evaluation/ton_sum_mean_v1/freeze.json)
- [Verification](verification.md)

The four policies are certified midpoint, original adaptive, joint constrained
weighted-least-squares plug-in projected onto the certificate set, and projected
interval midpoint. The consistent baseline uses count/sum feasibility and the
same noisy inputs; it gets no extra privacy budget, raw values or calibration.
Its exact rational solver has KKT, degeneracy and permutation checks. This is
standard consistency postprocessing, not a new optimization contribution.

The 360 queries pair 180 new predicate patterns with byte SUM and duration MEAN.
Each target has 60 aligned, 60 partial-OTHER and 60 unretained-source-port queries.
All 2,031 prior predicate patterns are excluded across aggregates, including
patterns used in COUNT and unscored drafts. Source/queries are chosen without
new support, zero/nonzero, raw-value or noise inspection.

Primary success requires at least 20% lower matched aligned-query MAE than **both**
adaptive and consistency controls, adequate defined coverage, an additional
defined midpoint answer, and no worse reliability/additional-subset error, for
each target in 4/5 future replicates. A stronger baseline eliminating the gain is
a negative result to retain. All split/missing-information strata remain reported.

The plan permits exactly 30 future vector invocations across five full/split
pairs; no invocation occurred. The source was previously profiled globally,
and row-position separation is not independent traffic, user or temporal transfer.
Primary references use fixed clipped encoding; original-versus-encoded effects
must be reported separately after all predictions are sealed.

This is a **design freeze**, not an execution-ready final. The new linux/arm64
image, native-wheel binding, isolated source adapter/serving lifecycle, complete
resource supervision and release ledger still need implementation and validation
on invented fixtures, then a separate committed execution freeze. This design's
cohort rule, queries, mathematical methods and criteria must not change in that
process. No run/scoring phase exists in the preparation CLI.

All previous scientific artifacts remain closed and byte-identical. Raw records,
selection positions and the commitment salt stay ignored and owner-private.
Private deployment and a real-data run are not approved by this design alone.
