# Invented SUM/MEAN prototype — completed and closed

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**The full-budget summary passed the engineering feasibility hurdle for SUM and
MEAN in all five replicates. The split-budget summary failed SUM in all five.**
This supports further summary-only development on invented data, not advancing
the planned split-budget hybrid or starting a real-data release. No generator,
learned gate, target calibration or real-traffic accuracy was tested.

Read the [frozen protocol](PROTOCOL.md), byte-identical aggregate
[results](results/summary.json) and [verification](verification.md).
The [catalogue](../../../configs/evaluation/sum_mean_prototype_v1/catalogue.json),
[criteria](../../../configs/evaluation/sum_mean_prototype_v1/study.json) and code
were committed at `b75dd9d562fb3cac4618709813f84d26b32681ed` before simulation.
All ten retained-only prediction batches were sealed before one invented
reference batch. All existing real evaluations and the study20 specification
remain unchanged.

## Coverage and the declared hurdle

Counts below are identical in each of the five simulation replicates. SUM has
84 defined aligned cases; MEAN has72 defined cases plus12 undefined cases that
must abstain. The hurdle requires at least17 SUM and15 defined MEAN answers in
at least four of five replicates, with soundness and cost checks passed.

| Summary allocation and policy | SUM answered /84 | MEAN answered /72 defined | Serious errors | Both targets meet hurdle? |
| --- | ---: | ---: | ---: | --- |
| Full, interval midpoint | 16 (19.0%) | 16 (22.2%) | 0 | No; diagnostic control |
| Full, adaptive | 18 (21.4%) | 18 (25.0%) | 0 | **Yes, 5/5 replicates** |
| Split, interval midpoint | 16 (19.0%) | 14 (19.4%) | 0 | No; diagnostic control |
| Split, adaptive | 16 (19.0%) | 16 (22.2%) | 0 | **No: SUM 0/5, MEAN 5/5** |

Full summary uses hypothetical count/byte-sum/duration-sum allocations1,1/2,1/2
(total2). Split summary uses1/2,1/4,1/4 (total1), reserving another1 for a future
generator that was **not constructed** here. These are different summary budgets,
not a completed privacy-matched generator/summary comparison. All actual inputs
are invented, so no private measurement or private-data release was performed.

The full adaptive policy gains two answers per target over the midpoint. The
split policy falls below the SUM hurdle by one case, but the criterion remains
unchanged. A near miss is not a pass and does not justify retuning this run.

## Coverage does not mean high numerical accuracy

Serious means stabilized relative error **greater than50%**. Zero observed
serious errors therefore does not mean exact or uniformly precise answers.
The adaptive policy has substantially higher numerical error, including when
compared on exactly the same queries both policies answered.

For the full-budget summary, across the five seeds:

| Matched-query MAE | Interval midpoint | Adaptive answer |
| --- | ---: | ---: |
| SUM, same16 answered queries per seed | 9.80–16.70 million bytes | 688.97–694.03 million bytes |
| MEAN, same16 answered queries per seed | 131,516–159,274 ms | 1,676,724–1,715,025 ms |

All seed-level native/max/stabilized errors, both allocations and the matched
sets are retained in the JSON. The comparison above is descriptive, with repeated
statistics and correlated queries, not an independence or significance claim.

The point-selection rule explains an avoidable source of bias: it takes the
midpoint of all certified answers after intersecting with the public answer
domain. For the limiting example `[L,U]=[D,D]`, that allowed set is `[D/2,D]`,
whose midpoint is`3D/4`, despite the truth being pinned atD. This is the frozen
policy's behavior, not a post-score correction. Its coverage capability and its
choice of point must be judged separately.

## Where information and conservative bounds still fail

There are84 aligned archives plus eight additional partial-OTHER/source-port
cases and two logical-empty queries, for186 target queries per batch. Both
shapes share exact totals; identical states share noise. Deduplication gives
40 distinct states per seed/allocation and400 simulated states overall.

- All certified methods decline every nonpublic tested group with support0,1,10 or100.
- All decline the nonpublic zero-value cases and normalized means0.001.
- All decline the four partial-OTHER and four unretained-source-port cases per
  target. No uniform-within-bucket assumption fills the missing information.
- Logical public-domain SUM zero answers and empty MEAN abstentions are reported
  separately and cannot inflate the core coverage hurdle.

These are intentionally structured public cases, with large engineering caps
and many duplicates in sufficient statistics. Passing at roughly one fifth of
defined cases is a limited engineering result, not broad telemetry usefulness.

## Soundness and resources

Exact checks cover43 tiny histograms,3,311 bounded-noise regions and206,052
decision/truth comparisons over the declared77 extreme-noise patterns. They
found zero false certificates or missed feasible truths. The simulator's400
states all remained inside the declared envelopes; all stored query strata
had zero interval misses or serious errors. Those observations do not prove
the float simulator's distribution, DP, or a future error guarantee.

All component cost caps passed:

| Observation | Measured value |
| --- | ---: |
| Maximum per-archive serialized inputs + conservative source/metadata | 281,717 bytes |
| Known per-archive staged disk including Python/standard library | 29,992,142 bytes |
| Maximum full-batch worker RSS | 60,850,176 bytes |
| Input storage for the entire multi-archive experiment | 94,731,416 bytes |
| Public factory/simulation construction time | 4.98 s |
| Concurrent worker collection wall time | 2.84 s |
| Policy validation/sealing time | 4.25 s |
| Total experiment elapsed time | 12.18 s |

These are local measurements. Per-archive component closure is not a deployable
API/system image; total experimental batch storage is separate. OS/shared-library
closure remains incomplete. No historical learned model/prior was consumed.

The simulator uses seeded float logarithms to generate integer geometric noise.
It is deliberately restricted to invented records and is **not a secure or
certified private sampler**. No new OpenDP weighted-sum path was reviewed or
invoked. Synthetic clipping fixtures separately report original and encoded
truths; a clipped-statistic certificate does not cover the original values.

## Decision and next bounded step

Keep this prototype, seeds, criteria and scored outputs closed. Do not promote
a learned gate or proceed with the failed split-budget hybrid.

Next specify a **summary-only point-selection diagnostic** on fresh invented
cases/seeds. A candidate should preserve a midpoint that is already certified
and change it only when needed to enter the allowed answer interval. This is
standard constrained postprocessing, not a novelty claim or a result already
tested here. Freeze it separately and judge matched-query numerical error as
well as certified coverage, retaining this run as a fixed control.

Even if point selection improves, a real SUM/MEAN experiment still requires the
separate weighted-sum sampler/precision review, honest clipping/workload design,
full dependency/accounting checks and a new prospective one-shot protocol.
