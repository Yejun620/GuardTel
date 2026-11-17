# SUM/MEAN feasibility — specification complete

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**The next experiment is specified, but has not run.** This stage fixes the
clipped estimands, joint count/sum budget, definedness rule, strong controls and
engineering criteria before building an invented-data prototype. The only
execution here is deterministic public arithmetic: no archive-record analysis, synthetic
draws, private measurements, model fitting, query predictions or reference labels.
The [completed COUNT comparison](../19_ton_count_evaluation/README.md) stays closed.

Read the [specification](SPECIFICATION.md), [machine-readable plan](../../../configs/evaluation/sum_mean_feasibility_v1/plan.json),
[public arithmetic](results/public_arithmetic.json) and [verification](verification.md).
This is not a scientific real-data execution freeze or a private-release approval.

## What we will test next

- **SUM of clipped incoming bytes**, in bytes, with public cap 1,048,575 per flow.
- **MEAN of clipped flow duration**, in milliseconds, with public cap 16,777,215.
- Retain noisy counts and both weighted sums on the existing 4,352 public cells.
  A MEAN answer requires a strictly positive minimum feasible qualifying count.
- Compare midpoint and adaptive summary answers at both summary allocations.
  Generator/learned comparisons are deferred until these summaries are useful.

Under the same interval certificate, the adaptive summary can answer whenever
any generator point can be certified. Therefore greater hybrid coverage on the
identical interval is not a valid success claim. A later generator comparison
would need to demonstrate better point accuracy or justify a different retained
information/cost tradeoff under a separate freeze.

## Initial arithmetic finding

For one cell, the conservative integer-noise envelope is 38 count units and
76 cap units for each sum at the full summary allocation. Splitting the budget
with a generator doubles those envelopes. For hypothetical true means:

| Mean / public cap | Full-summary sufficient support | Split-summary sufficient support |
| --- | ---: | ---: |
| 0.001 | 152,114 | 304,228 |
| 0.01 | 15,314 | 30,628 |
| 0.1 | 1,634 | 3,268 |
| 0.5 | 418 | 836 |
| 1 | 266 | 532 |

These are sufficient supports for a bounded-noise **ratio-point error calculation**,
not necessary conditions, observed accuracy or predictions that a serving
certificate will accept. They use hypothetical true means for planning only.
Actual certificates must use retained noisy inputs alone. Low normalized means
remain a serious feasibility risk; no clipping or budget was selected by
real-data outcomes. Native-unit calculations and all qualifications are in the spec.

## Concrete next action

Build a separate invented-data prototype under this plan, freeze its exact
definitions/code before any simulation, and report all five fixed simulation
replicates. The proposed core has 84 archives, with empty/rare/dense groups,
zero-to-cap means and two distributions sharing the same exact totals. Add
partial-OTHER, missing-source-port, clipping and exhaustive boundary checks.

Advance only if soundness checks pass and each target reaches the predeclared
20% defined-case coverage hurdle in at least four of five replicates. A split-
budget hybrid study additionally needs its summary allocation to pass. Passing
this engineering hurdle would not authorize a real run or establish hybrid
value, production risk or certified privacy. If it fails, preserve the failure
and reconsider the design before another real experiment.
