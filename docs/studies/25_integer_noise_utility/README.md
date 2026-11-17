# Actual integer-noise utility — completed and closed

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**The precision benefit survived the actual pinned integer mechanism on fresh
invented archives.** Projected midpoint passed the frozen full-budget criteria
for both SUM and MEAN in all five unseeded replicates, with unchanged adaptive
coverage and zero observed serious errors. This is a positive engineering result
against the original adaptive point, not a real-traffic result, new generator,
novel algorithm or certified private release.

Read the immutable [protocol](PROTOCOL.md), byte-identical stored
[completion](results/summary.json) and [completion verification](completion_verification.md).
The code, [cases](../../../configs/evaluation/integer_utility_v1/catalogue.json),
[criteria](../../../configs/evaluation/integer_utility_v1/plan.json), environment
and exact call schedule were committed at
`b28c89d2b4fbf1e3411b73d5fcabe38cc639b27a` before measurement. Frozen setup files
and the [preparation verification](verification.md) describe the earlier zero-call
state; the completion record is authoritative for the finished run.

## Primary full-summary outcome

All five replicates produced the same coverage: adaptive and projected answered
28/84 SUM cases (33.3%) and 28/72 defined MEAN cases (38.9%). Midpoint alone
answered 26 per target. Projected preserves each of those 26 answers exactly and
adds the same two cases as adaptive. The additional cases are a paired-shape
group, not two independent observations.

| Matched-query MAE across five replicates, same 28-case answer sets | Original adaptive | Projected midpoint | Reduction |
| --- | ---: | ---: | ---: |
| SUM | 704.13–705.85 million bytes | 9.63–11.98 million bytes | **98.3–98.6%** |
| MEAN | 2,143,248–2,184,096 ms | 354,269–405,317 ms | **81.4–83.6%** |

The frozen criterion required at least 20% lower matched MAE, at least 20% defined
coverage, a nonempty additional-answer subset whose MAE did not increase,
no serious-error increase and an observed serious fraction ≤5%. Both targets
passed all conditions 5/5, exceeding the required 4/5. Exact rational error sums,
not rounded table values, decided the comparison. Errors on the additional pair
also decreased in every replicate for each target; every paired value is retained
in the JSON rather than inferred from separately rounded ranges.

All three controls had zero observed serious errors. Serious means greater
than 50% stabilized relative error, so zero serious errors does not mean exact
or uniformly precise answers. Projected mean-duration MAE still corresponds to
roughly six to seven minutes on this deliberately large-cap toy mix. The old
adaptive rule has an analytically known point-selection/boundary weakness;
these gains are not a comparison against an optimized external estimator.

Compared with midpoint, projected answers two additional harder cases. Its
own answered-set MAE is therefore higher than midpoint's 26-case MAE; the shared
26 point values remain identical. Coverage and midpoint preservation are proven
properties and integrity checks, not empirical novelty. No universal or
individual-truth error dominance follows, as study 22's counterexample shows.

## Actual mechanism and draw ledger

The fixed schedule completed **1,230 vector invocations**, from six cached
OpenDP 0.16.0 geometric mechanism objects on 410 state/allocation/replicate
combinations. Every call had a durable pre-call record and every 4,352-coordinate
signed-i64 draw was stored. No seed, replacement draw, retry or float fallback
was used. The library/scales/binary/package identities matched the frozen review.

Ten retained-only point workers shared those stored vectors across all three
controls. All inputs, draws, pre-call records, query IDs, replayed rules,
paired-shape decisions, source hashes and caps were validated before the
measurement and prediction seals. One invented 186-query reference batch followed.
All draws, decisions and query truths are now closed to reruns or retuning.

There were no observed outside-envelope states, bounded-event false certificates
or interval misses. This does not validate entropy or distribution security,
prove DP, or supply an iid confidence guarantee across these correlated cases.
All support/mean/shape/zero/public-empty/partial/unretained strata are reported.

## Remaining information and workload limits

No policy answered the nonpublic zero cases, supports 0, 3 or 40, or the
normalized-mean 1/4000 cases. All tested partial-OTHER and unretained-source-port
queries were declined. The same interval information limit remains; a better
point cannot supply missing predicates or make wide bounds informative.

The 92 descriptors share 41 exact states. Shapes intentionally share sufficient
statistics and noise, and cases were chosen publicly around certificate regimes.
This is not a representative telemetry workload, independent network, training
replication or held-out-record accuracy test. The caps and error tolerance are
large. Different cases from the earlier float experiments prevent a pooled
comparison or a claim that 28 answers here improve on 26 there.

The split axis is diagnostic. Adaptive/projected answer 26 per target in all
five replicates; midpoint answers 22–24 SUM and 22 MEAN cases. Its point-quality
conditions pass on this grid, but study 21's different failed split-SUM experiment
remains failed and closed. No generator, learned gate or calibration was tested.

## Measured components and complete stored experiment

| Measurement | Observation |
| --- | ---: |
| Maximum per-candidate/archive/replicate retained components | 610,133 bytes |
| Known staged disk including constructor dependencies/runtime | 268,116,081 bytes |
| Maximum full-batch point-worker RSS | 62,128,128 bytes |
| All stored raw draws | 64,147,877 bytes |
| All point-worker batch input copies | 97,071,059 bytes |
| Whole completed local run, including metadata/predictions/seals | 164,330,030 bytes across 2,507 files |
| Native construction time | 24.48 s |
| Worker collection wall time | 2.84 s |
| Total experiment time | 32.48 s |

All common caps passed. Candidate accounting includes raw and serving copies,
pre-call metadata and conservative source closure; entire replicated experimental
storage is shown separately. These local measurements are not production latency
or a complete deployable OS/API-image footprint. System-library closure remains
incomplete. No historical learned-model prior was consumed or hidden as free cost.

Full and split summaries would compose to nominal epsilon 3 per protected archive
per replicate; all five pairs would compose to 15, not 2. Here all records are
invented, so no actual private-record budget or real-data utility channel was
used. This bookkeeping does not cover historical outputs or exact real scores.

## Decision after this run

The actual integer path now has bounded invented-data utility evidence supporting
the projected point rule. Keep this result, caps, criteria, code, draws and labels
fixed. Stored artifacts and repeatable software checks support audit; fresh
unseeded noise cannot reproduce this particular realization and must not replace it.

Before considering real SUM/MEAN research, address study 24's proof/documentation
and component-vetting questions, define the trusted host/isolated ingest boundary,
and complete retained-state, dependency and release-channel accounting under a
separate prospective protocol. These findings were not waived by a positive
utility result. **Private release remains unapproved**, and no real-data run,
production policy change or new generator claim is made here.
