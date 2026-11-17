# ToN COUNT comparison — completed and closed

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**Neither hybrid beat the stronger summary-only policy, and the learned gate
added no answers over the simple gate.** Both hybrids answered 39/180 fresh
queries with zero observed serious errors. The adaptive summary answered 47/180
with zero observed serious errors. Generator-alone answered all 180 with 86
serious errors. This is a bounded negative result for adding the generator or
learned gate under this COUNT certificate and structured workload.

Read the [protocol](PROTOCOL.md), aggregate [completion record](results/summary.json)
and [verification](verification.md). The [public queries](../../../configs/evaluation/ton_count_evaluation_v1/queries.json)
and [criteria](../../../configs/evaluation/ton_count_evaluation_v1/study.json)
were committed with the evaluator at
`fec9f7a7870586915427ad7ccc50385f84b7cdac` before any real query inference.
All six decision payloads were sealed before one reference batch. No measurement,
seed, model, operating threshold or target calibration was rerun or changed.

## Coverage and error together

Serious error means `abs(answer-truth)/max(truth,1) > 0.5`. Within tolerance
does not mean an exact count. MAE and maximum error use native count units
among each method's own answered queries.

| Method | Answered | Within tolerance | Serious / answered | Answered MAE | Maximum abs. error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Generator alone | 180/180 (100.0%) | 94 | 86/180 | 1272.29 | 10789.80 |
| Summary, fixed point | 37/180 (20.6%) | 37 | 0/37 | 340.35 | 3863.78 |
| Simple + summary | 39/180 (21.7%) | 39 | 0/39 | 389.40 | 3855.41 |
| Learned + summary | 39/180 (21.7%) | 39 | 0/39 | 389.40 | 3855.41 |
| Adaptive summary, epsilon=1 | 47/180 (26.1%) | 47 | 0/47 | 1628.01 | 7815.00 |
| Adaptive summary, epsilon=2 | 47/180 (26.1%) | 47 | 0/47 | 1576.87 | 7718.25 |

The adaptive summaries answer eight more queries than either hybrid, but have
higher answered MAE. Different answer sets and point choices prevent an overall
numerical-error dominance claim. The generator has 94 within-tolerance answers
alongside 86 serious errors; abstention exchanges coverage for reliability.
All summary-bearing methods have zero observed interval misses across 180
intervals. One snapshot does not establish future interval coverage or risk.

The primary criterion required at least **nine additional within-tolerance
answers** over the better eligible full-budget summary, at <=5% observed serious
errors and within all caps. Neither hybrid passes: each has 39 versus 47.
The learned-versus-simple criterion also fails: 39 versus 39. The two hybrids'
sealed acceptance choices and returned answers match. Both meet the descriptive error target while
the generator does not, satisfying the predeclared reliability-tradeoff condition.
That does not establish hybrid necessity.

## Where coverage stops

Each cell gives answered/total; serious errors.

| Method | Aligned grid | Partial OTHER | Source port |
| --- | ---: | ---: | ---: |
| Generator alone | 60/60; 28 | 60/60; 25 | 60/60; 33 |
| Summary, fixed point | 24/60; 0 | 13/60; 0 | 0/60; 0 |
| Simple + summary | 24/60; 0 | 15/60; 0 | 0/60; 0 |
| Learned + summary | 24/60; 0 | 15/60; 0 | 0/60; 0 |
| Adaptive summary, epsilon=1 | 24/60; 0 | 23/60; 0 | 0/60; 0 |
| Adaptive summary, epsilon=2 | 24/60; 0 | 23/60; 0 | 0/60; 0 |

There are 67 true-zero and 113 nonzero queries. Every certified method declines
all true zeros and all counts below 100; its answers are among the 82 queries
with support at least 100. The generator makes 41 serious errors among 67 zeros
and 45 among 113 nonzeros. Its serious counts in support bins 1–9, 10–99 and
100+ are respectively 11/11, 15/20 and 19/82. Full support bins, zero/nonzero
and six-subgroup counts, including empty answered groups, are in the JSON.

No certified method answers any of the 60 source-port queries. That information
is absent from the summary; a generated point cannot pass its wide all-truth
certificate. More samples or a different gate cannot supply missing information
under this unchanged certificate. This is a limit of the retained state and
acceptance rule, not a universal impossibility for telemetry generators.

The same-state adaptive-summary containment check passed before labels. It is
an algebraic certificate property, not an empirical contribution. Equal coverage
of the epsilon=1 and epsilon=2 adaptive summaries on this one snapshot does not
establish privacy-budget equivalence.

## Costs and interpretation limits

All roles passed the common 2 MiB retained, 300 MiB known staged disk and 256 MiB
serving-worker RSS caps. Retained bytes include the bundle and conservative
source closure. Staged disk also charges the measured interpreter, standard
library and constructor packages. Worker times are individual local observations
with up to two concurrent workers, not a latency benchmark.

| Method | Candidate epsilon | Retained bytes | Staged MiB | Peak RSS MiB | Worker seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Generator alone | 2 | 492,902 | 255.58 | 42.30 | 2.50 |
| Summary, fixed point | 2 | 251,237 | 255.35 | 88.59 | 1.96 |
| Simple + summary | 2 | 527,911 | 255.62 | 94.22 | 4.54 |
| Learned + summary | 2 | 1,702,357 | 256.74 | 104.67 | 6.98 |
| Adaptive summary, epsilon=1 | 1 | 251,248 | 255.35 | 89.00 | 1.97 |
| Adaptive summary, epsilon=2 | 2 | 251,246 | 255.35 | 86.72 | 1.93 |

The learned role charges 1,174,167 historical public-prior bytes; historical
prior-training compute remains unknown. Controller elapsed time was 16.58 seconds,
including workers and the oracle batch. Equal caps do not mean equal bytes.

The full eight-field fixed-star generator spends budget on numeric tables unused
by this catalogue. It is a fixed retention baseline, not an optimized COUNT-only
or state-of-the-art generator. The structured same-archive comparison is not a
representative deployment workload, held-out-record test or independent network.
One noisy construction and fixed sampling seeds do not establish replication,
statistical significance or generalization.

The four existing measurement channels compose to nominal epsilon=6 as a
collection; each main candidate uses epsilon=2. Adaptive controls add no
measurement. Exact scores are a **nonprivate benchmark output channel**: the
complete publication is not epsilon=2 or 6 private. OpenDP `contrib`, trusted-host
and Python file-boundary assumptions, incomplete OS-image closure and historical
public outputs prevent a certified private-release claim. Raw records, candidate
state, reference labels and private bindings remain ignored.

## Next research direction

Keep this scored catalogue, snapshot and methods closed. Do not tune toward
these outcomes or promote the learned gate as necessary.

Next conduct a **public, synthetic-only SUM/MEAN feasibility audit**: fix clipping
and adjacency, account jointly for count and sum, and determine whether noisy
denominator bounds leave useful MEAN answers. Include simple and adaptive
summary-only controls from the start. A later real experiment needs its own
prospective catalogue, criteria, artifacts and one-shot seal. Sparse-count and
missing-source-port coverage remain separate retained-information questions;
any extra summary must earn its privacy and storage costs.
