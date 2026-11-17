# Integer-noise utility — prepared and frozen, not executed

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**The next experiment is concrete and ready for its separate run step.** This
stage freezes new invented cases, the exact invocation order, pinned environment,
three controls, criteria, costs and one-attempt safeguards. It produces no new
accuracy result: no OpenDP import/invocation, query scoring or real-record
analysis occurred during preparation.

Read the [protocol](PROTOCOL.md), [public plan](../../../configs/evaluation/integer_utility_v1/plan.json),
[case/query catalogue](../../../configs/evaluation/integer_utility_v1/catalogue.json),
[state manifest](../../../configs/evaluation/integer_utility_v1/state_manifest.json),
[invocation schedule](../../../configs/evaluation/integer_utility_v1/schedule.json),
[environment binding](../../../configs/evaluation/integer_utility_v1/environment.json),
[zero-execution record](../../../configs/evaluation/integer_utility_v1/preparation.json)
and [verification](verification.md).

## What is frozen

| Item | Prospective design |
| --- | --- |
| Source | Internally invented 20,000-row archives; no dataset input path |
| Targets | Clipped incoming-byte SUM and duration MEAN; unchanged native caps |
| Cases | 84 aligned plus 8 partial/source-port descriptors; 186 queries |
| Shared exact states | 41 after pairing/deduplication |
| Replicates | Five unseeded replicate IDs, not five chosen seeds |
| Allocations | Full count/sums1,1/2,1/2; split1/2,1/4,1/4 |
| Controls | Midpoint, original adaptive and projected midpoint on identical draws |
| Backend | Pinned reviewed OpenDP0.16.0 integer-vector geometric path |
| Mechanism objects | Six cached constructors |
| Future vector invocations | **1,230**, in a fixed public order |
| Current actual invocations/query scores | **0 / 0** |

Every case has a different exact state from studies21/23 through its distinct
positive protocol17/destination123 background. Query definitions are also
canonically disjoint from those two studies. This is a structured analytical
test design, not a new independent network or representative traffic sample.

The planned call count is `41 states * 5 replicates * 2 allocations * 3 vectors`.
One raw draw is shared across all three point rules and paired shapes. Every
call gets a durable spent record before invocation, and every returned vector
is retained. No seed, float fallback, favorable-draw replacement, retry or resume
option exists. The independent attempt marker survives output-directory moves.

## Criteria before seeing outcomes

For the primary full allocation, both targets must pass in at least four of five
replicates: at least20% defined coverage (17 SUM and15 MEAN answers), at least20%
lower matched native MAE than original adaptive, a nonempty additional-answer
subset that does not worsen, and no increase in serious errors with observed
serious fraction<=5%. Exact rational error sums decide the comparison.

Adaptive/projected answer sets must match, all certified midpoint values must
remain unchanged, caps must pass, and no false certificate or interval miss
is permitted on bounded-noise states. All tail events and failed criteria are
reported. Split results are diagnostic and cannot rewrite the earlier failed
split-SUM study. No guarantee of empirical success is implied by the setup.

## Boundaries and accounting

Before scoring, verify all1,230 stored draws/pre-call markers against the frozen
schedule, each worker's vectors against its raw draws, all policies/identities
and all ten complete prediction batches. Only then open one invented reference
batch. The sampler uses actual library entropy with no noise seed; software
tests use manual fixtures/fake callbacks and do not exercise it.

The per-candidate2MiB limit charges raw and serving copies plus source/metadata;
300MiB known staged disk also includes constructor dependencies and runtime.
Worker-batch RSS is capped at256MiB. Report complete experimental storage
separately. If all five full+split sets on one protected archive were released,
their hypothetical composition would be epsilon15, not2. Here all inputs are
invented; this is not a private-data release or a project-wide historical budget.

Study24's proof-documentation/vetting, entropy/build, host/side-channel and full
deployment/accounting findings remain open. Preparation does not resolve them
or approve real ingest, production integration or a private release.

## Safe current verification and next step

```bash
python3 -B -S -m unittest discover -s tests -p test_integer_utility.py -v
```

The separate run phase is implemented but has **not been invoked**. It requires
the exact committed freeze and pinned environment, spends the permanent attempt
before construction and closes on interruption/failure. The next bounded action
is that one invented-data run, followed by reporting from its stored outputs.
Do not invoke any earlier closed runner to reproduce this setup.
