# Prospective integer-noise utility experiment

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.
Status: **prepared and frozen before measurement; not executed**.

This permits one later utility experiment on internally invented records using
the pinned actual integer mechanism. It does not approve real records, a private
release, generator fitting, target calibration or reuse of earlier scored runs.
The unresolved proof/vetting, host/side-channel and full accounting findings in
[study24](../24_weighted_sum_review/REVIEW.md) remain open.

## Purpose and fixed controls

Test whether projected midpoint's numerical benefit survives the actual
integer mechanism rather than the earlier seeded float simulator. Compare
unchanged midpoint, original adaptive and projected point rules on each identical
new noisy retained state. Keep the encoder, public N=20,000, 4,352-cell grid,
caps B=1,048,575 bytes and D=16,777,215 ms, sensitivity/scales, conservative
integer intervals, definedness and stabilized 50% error certificate unchanged.

Coverage equality and midpoint preservation are already mathematical properties;
they remain integrity checks rather than empirical novelty. The native-error
comparison is only within this new trial. Different cases and randomness prevent
a pooled or matched comparison against the earlier float studies.

## New public cases

The [catalogue](../../../configs/evaluation/integer_utility_v1/catalogue.json)
crosses supports0,3,40,400,4000,14000,19998; normalized means0,1/4000,3/100,1/2,
9/10,1; and near-constant/cap-spike shapes with equal exact totals. Each total
is`floor(n*theta*cap)`. This gives84 aligned cases for each target:84 defined
SUM and72 defined MEAN cases, with12 empty/undefined MEAN cases still reported.

Target rows have protocol6, destination3389 and source45678. Background rows
have protocol17, destination123, source22222, byte value`floor(B/9)` and duration
`floor(D/20)`. Every archive has at least two background rows. Its positive
protocol17/destination123 cell distinguishes its exact state from studies21/23.
The parameter grid includes analytically chosen certificate-boundary regimes;
it is deliberately structured, not a representative production workload.

Eight extra cases use supports3,400,14000,19998 at mean1/2, with either
destination9443 (partial OTHER) or an unretained-source45678 predicate. Include
two logical-empty protocol258 queries once. All186 query definitions differ
canonically from studies21/23, including empty controls. No new-network or
global semantic-independence claim follows from definition differences.

The92 case descriptors deduplicate to41 exact summary states. Both shapes and
any other equal states share their draw. The public [state manifest](../../../configs/evaluation/integer_utility_v1/state_manifest.json)
binds those identities without publishing a real input identity. Repeated shape
cases are correlated and cannot be treated as independent evidence.

## Exactly 1,230 unseeded vector invocations

Use five replicate IDs1..5, two allocations,41 states and three components:
`5*2*41*3=1230` vector invocations, each with4,352 output coordinates. Construct
six cached mechanism objects, not one mechanism/draw per query or point rule.
The [full invocation order](../../../configs/evaluation/integer_utility_v1/schedule.json)
is frozen: replicate, allocation, state and count/byte/duration component.
No adaptive stopping, replacement draw, retry, resume, fallback or seed option
is permitted. Replicate IDs are labels, not seeds.

Use only reviewed OpenDP0.16.0 vector-i64/L1 `make_geometric`, `bounds=None`,
with binary/version identities in the frozen [environment](../../../configs/evaluation/integer_utility_v1/environment.json).
Enable`contrib` only; do not opt into`idealized-numerics`. Scales are native
integers2,4B,4D for full summary and4,8B,8D for split summary. Check all six
library privacy maps before invoking. Never call the seeded float simulator.
Each call uses the library's entropy source, with no recorded or supplied seed.

Immediately before each call, write a durable ordinal-specific spent record.
Immediately afterward, store the returned signed-i64 vector, invocation metadata
and input identity. Preserve every draw, including tail or inconvenient draws.
An error or interruption closes the entire attempt, retaining all spent markers
and completed draws. Moving output directories does not reset the separate
permanent attempt marker. An invocation whose outcome was lost cannot be replaced.

Full allocations total2 and split allocations total1; no generator consumes the
reserved split budget here. Releasing all five independent full+split summaries
of one protected archive would compose to nominal epsilon15, not2. These actual
inputs are invented and spend no private-record budget. This bookkeeping does
not reset historical release costs, cover exact utility scores, or approve DP
for the whole pipeline.

## Source, environment and reference boundary

Commit the plan, definitions, schedule, environment and code before invocation.
Preparation reads public recipes and installed-package metadata/binary bytes;
it neither imports OpenDP nor constructs/invokes a sampler or computes query
truths. Manual-input software tests and fake backends are allowed before freeze,
and cannot execute the actual sampler or evaluate catalogue utility.

The run CLI requires the exact freeze commit at HEAD and verifies the freeze map
itself, all code/config bytes, public recipe regeneration and installed runtime/
binary/package identities. No dataset, sampler, seed or output-path override
exists. Spend the permanent attempt marker before constructing the actual backend.

After construction,10 fresh `-B -S` workers receive only opaque noisy-state
batches and public query/parameter inputs, with at most two concurrent workers.
Their serialized inputs and paths omit seeds, exact native vectors, labels and
n/theta/shape fields. They import no third-party sampler. A trusted-code Python
file audit restricts project reads, subprocesses and writes. Public recipes are
reconstructible in principle; this is not cryptographic blindness or an OS sandbox.

Before labels, verify the complete1230-call ledger, raw output/pre-call files,
batch vectors against their stored raw draws, source/input identities, all query
IDs, replayed policies, paired-shape equality, adaptive/projected acceptance,
midpoint preservation and resource caps. Seal all measurements and all ten
prediction batches before spending the invented-label marker and computing
one complete186-query reference batch. Reporting may read stored outputs but
cannot rerun noise, predictions or query truths.

## Fixed practical criteria

Full summary is primary. For **each target** in at least four of five replicates,
require all of:

1. Projected/adaptive answer sets match and every certified midpoint value stays
   unchanged. At least17/84 SUM and15/72 defined MEAN cases must be answered
   (at least20% defined coverage); undefined answers cannot inflate these counts.
2. At least20% lower matched-query native MAE for projected versus adaptive on
   their identical defined answer set. Compare exact sums with
   `5*projected_error<=4*adaptive_error`. A zero adaptive error makes improvement
   unavailable, not automatic success.
3. At least one additional defined answer beyond midpoint, with no MAE increase
   on that identical additional-answer subset. Report the subset even if it fails.
4. No increase in serious errors versus adaptive and projected observed serious
   rate<=5%. Any answered undefined MEAN is serious; defined serious error remains
   `abs(answer-truth)/max(truth,1)>1/2`.

Also require all invariants/caps and zero false certificates or interval misses
on states inside the declared component-noise envelopes. Actual outside-envelope
draws and their errors remain reported. A union bound for a summary is not a95%
joint guarantee for all archives/replicates. Measurement beta, DP delta and the
descriptive serious-error fraction are distinct. No thresholds may be waived.

Split results are diagnostics only and cannot rewrite study21's failed split-SUM
hurdle. Coverage and accuracy on new cases are not evidence that point selection
repaired missing information in an older retained state. No learned-gate or
generator benefit is tested by this experiment.

## Metrics, retention and open gates

Report all policies, targets, allocations and replicates: total/defined/answered
counts, serious errors and undefined answers, native MAE/median/max absolute and
stabilized errors, exact matched/additional errors, interval misses and reasons.
Retain support/mean/shape/zero/partial/unretained/public-empty strata, every raw
draw and its pre-call receipt, and all tail events. Do not pool repeated cases
as independent traffic observations or claim statistical significance.

Charge each candidate/archive/replicate for raw-draw and serving copies, its
queries, pre-call metadata and full conservative source closure against2MiB.
Charge measured constructor packages plus executable/stdlib with those components
against300MiB known staged disk; measure complete worker-batch RSS against256MiB.
Report whole experimental storage and all replicated releases separately. Do
not present a per-candidate cap as the cost of retaining all replicas or a full
deployable OS/API image. Record constructor/worker/validation and total times.

This setup is frozen **without results**. A later positive invented utility
result would not resolve the documented normalization-sign/proof-vetting findings,
entropy/build/host/side-channel assumptions, full release-channel accounting or
isolated real ingest requirements. No real-data constructor, API promotion or
private release is authorized here. All earlier studies and API attempts stay closed.
