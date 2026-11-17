# Summary point selection — rule specified and verified

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**The new rule preserves certified midpoint answers and the adaptive policy's
acceptance set. It also minimizes worst-case native absolute error over the
supplied interval among certified answers.** These are mathematical properties,
not a newly measured average-error improvement on records.

The rule takes the midpoint of the truth interval and moves it only if needed
to reach the nearest certified answer. It is standard one-dimensional constrained
postprocessing, not a new privacy mechanism or an algorithmic novelty claim.

Read the [rule and proofs](RULE.md), [public check plan](../../../configs/evaluation/point_selection_geometry_v1/plan.json),
[exact geometry results](results/geometry.json) and [verification](verification.md).
The [implementation](../../../src/guardtel/point_selection.py) is separate from
the frozen [SUM/MEAN prototype](../21_sum_mean_prototype/README.md). No completed
source, query, seed, prediction, score or policy was changed or replayed.

## What is established

| Property | Result |
| --- | --- |
| Same feasible-answer coverage as adaptive on the same interval/domain | Proved; zero finite-check mismatches |
| Already-certified midpoint is returned unchanged | Proved; 273 finite cases preserved |
| Feasible answers when midpoint itself is uncertified |63 finite test intervals projected |
| Best worst-case absolute error among certified points | Proved; 3,415 enumerated competitor comparisons passed |
| Smaller error for every individual truth | **False**; an explicit counterexample is included |
| Better mean error on fresh invented or real records | **Not tested** |

The proof assumes that the supplied interval contains every feasible truth,
lies inside the declared public domain and has guaranteed definedness. For MEAN,
that last requirement still needs a positive minimum feasible qualifying count
from valid count/sum bounds. Point selection cannot establish those assumptions.

## Verification scope

Eight tests passed. The exact checker covers 459 manually constructed interval/
domain cases: 336 admit a certified answer, 273 preserve a certified midpoint and
63 require projection. It checks 1,491 returned-answer/truth pairs and 3,415
certified competitors, with zero certificate failures, coverage mismatches or
minimax violations. The finite grid supplements the proof over real intervals;
these are not query-accuracy or statistical-coverage observations.

No records were analyzed, no noise was sampled, no old predictions were replayed
and no new query scores were computed. No API or production policy changed.
The failed split-budget SUM result in study21 remains failed and closed.
An unchanged acceptance set means point selection alone cannot fix that
coverage failure or supply information missing from the retained summary.

## Next bounded action

Freeze a **fresh invented-data comparison** of interval midpoint, the original
adaptive point and this projected midpoint, using new public cases/seeds. Verify
the proved coverage and midpoint-preservation properties, then measure native
errors on newly covered cases and other matched sets. Do not count the algebraic
properties themselves as an empirical contribution or claim error dominance.

That comparison is not started here. No generator/hybrid or real-data execution
is authorized by this rule specification; weighted-sum sampler/precision and
deployment accounting still require their separate review.
