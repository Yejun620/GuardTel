# Fresh point-rule comparison — completed and closed

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**Projected midpoint passed the predeclared practical-value criteria in all
five replicates for both SUM and MEAN.** It preserved the old adaptive answer
set while substantially reducing native average absolute error. This is a
positive engineering result on fresh invented archives, not real-traffic
accuracy, a new algorithm, a better generator or a certified private pipeline.

The [protocol](PROTOCOL.md), [catalogue](../../../configs/evaluation/point_comparison_v1/catalogue.json)
and code were committed at `8960355f12a5ce25ab58a92af3e91b97077e6d6d` before
simulation. Read the byte-identical stored [aggregate](results/summary.json)
and [verification](verification.md). All ten prediction batches were sealed
before one invented-reference batch; no scored source or result was retuned.

## Primary full-summary result

Each seed answers 26/84 SUM cases and 26/72 defined MEAN cases for both adaptive
and projected rules. Midpoint alone answers 24 per target. All three policies
have zero observed serious errors, where serious means greater than50% stabilized
relative error. The projected rule leaves all24 midpoint answers exactly unchanged.

| Native MAE across five seeds, identical26-case answer sets | Original adaptive | Projected midpoint | Reduction |
| --- | ---: | ---: | ---: |
| SUM | 598.71–601.34 million bytes | 10.39–12.72 million bytes | **97.9–98.3%** |
| MEAN | 2,021,417–2,065,111 ms | 452,002–516,545 ms | **75.0–77.6%** |

The criterion required at least20% lower matched-query MAE, a nonempty additional
answer subset whose MAE did not increase, no increase in serious errors and an
observed serious rate<=5%, separately for both targets in at least four of five
seeds. It passed5/5 for each target. Structural and cost conditions passed too.
All comparisons use exact rational error sums for the pass/fail decision.

On the two additional cases per target (one paired-shape group) where midpoint abstains, projected
answers also improve over adaptive in every seed. Additional-subset MAE ranges
from5.81–26.99 million bytes versus26.72–48.06 million for SUM, and2,084,215–
2,785,309 ms versus3,558,690–3,909,237 ms for MEAN. These are ranges across seeds,
not uncertainty intervals. The JSON retains each paired seed rather than
comparing arbitrary endpoints of these ranges.

Projected points have smaller individual absolute errors than adaptive on all
26 primary cases in each seed. However, shapes are paired duplicates in
sufficient statistics, and the public grid deliberately stresses boundary and
certificate cases. The general counterexample in study22 still applies:
projection can be worse for a particular truth on other inputs. Neither these
counts nor five seeds establish universal, independent-network or future-error
dominance. The large gains partly correct the original adaptive point's known
boundary bias; they are not a comparison against optimized external methods.

## Controls, limits and split diagnostic

Coverage equality and midpoint preservation are algebraic invariants, not
empirical novelty. Compared with midpoint, projection returns two additional
harder answers per target; its own answered-set MAE is therefore higher than
midpoint's24-case MAE. The shared24 values are unchanged, so no matched-midpoint
accuracy regression is hidden by that different-set comparison.

The split-summary axis also passes the new point-quality criterion in all five
seeds for both targets. Its adaptive/projected answer counts vary from20 to22
on this new grid, with zero observed serious errors. It is diagnostic only:
different archives/supports/means were used, and **study21's failed split-SUM
coverage hurdle remains failed and closed**. Point selection has not changed
the acceptance set or repaired missing retained information.

The experiment includes92 descriptors,186 queries per batch and410 distinct
state/axis/seed simulations. No simulated state left its declared noise envelope.
All stored bounded-event certificate and interval checks passed. Public-domain
empties, undefined means, zero/support/mean/shape strata and partial/unretained
queries are retained in the aggregate. No query/case or tail event was filtered
by its outcome. No old archive, prediction, label or noise draw was replayed.

Full summary allocations remain1,1/2,1/2; split allocations1/2,1/4,1/4. There is
no generator or learned calibration in this trial. It uses seeded float
simulation of geometric noise, **not a secure/private sampler**. Original
versus clipped estimands, large inherited caps and deployment limitations remain.

## Resources and decision

Maximum charged per-archive input/source components:315,022 bytes. Known staged
disk:30,025,447 bytes. Peak full-batch worker RSS:62,259,200 bytes. All caps passed.
The whole multi-archive experiment's inputs occupy97,073,094 bytes, reported
separately from a single archive's components. Construction took4.87s, worker
collection2.85s, and total experiment12.25s locally. This is not a production
latency or complete OS-image benchmark.

The conditional next step is justified: review the native weighted-sum sampler
and precision path on invented inputs. No real-data construction or private
deployment is approved by these accuracy results. Preserve this completed
comparison as a fixed record and keep the earlier split-budget hybrid on hold.
