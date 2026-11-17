# Frozen invented-data SUM/MEAN prototype

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

This protocol implements step2 of the unchanged [feasibility specification](../20_sum_mean_feasibility/SPECIFICATION.md).
It permits **public invented-data simulation only**. It has no real-record file,
CSV/archive reader, private sampler, model-fitting or calibration option. Existing
COUNT protocols, vectors, decisions, labels and spent markers remain untouched.
The specification's arithmetic-only flags remain unchanged; this separately
versioned prototype provides the new, limited simulation scope.

## Before simulation

Commit the code, [case/query definitions](../../../configs/evaluation/sum_mean_prototype_v1/catalogue.json),
[study contract](../../../configs/evaluation/sum_mean_prototype_v1/study.json),
exact [soundness record](../../../configs/evaluation/sum_mean_prototype_v1/soundness.json),
and freeze map before the first seeded simulation draw. Deterministic unit checks
with manually supplied integer states/noise endpoints are allowed before that
freeze; they are not simulations of catalogue utility. No seeded draw is used
to choose a cap, grid, allocation, threshold, case or method.

The runner requires the exact freeze commit at HEAD, verifies committed and
working source/definition bytes and runtime, and spends a permanent attempt
marker before simulation. An interruption/failure preserves and closes this
attempt. There is no resume, output-path override or best-seed rerun. Software
tests remain repeatable on invented manual inputs and do not invoke simulation.

## Invented archives and all cases

Public N=20,000, native-unit clipped IN_BYTES SUM and duration MEAN, existing
caps B=1,048,575 bytes and D=16,777,215 ms. Eight-field encoding and denominator
semantics are unchanged. A compressed row with multiplicity represents repeated
invented flows, not one privacy unit. Each expanded archive has exactly N rows.

The 84 aligned cases cross seven supports, six normalized means and two shapes
specified in study20. Matching records have protocol6, destination443 and
source40000. Remaining rows use protocol17, destination53, source12345 and zero
byte/duration values. Each target total is `floor(n*theta*cap)`.
Near-constant and cap-spike constructions have identical exact sufficient totals.

Eight additional cases use supports0,10,1000,10000, theta=0.1 and the near-constant
shape: four substitute destination8443 (partial OTHER), and four query unretained
source40000. Two logical empty queries use protocol256, once on the first case.
There are **92 case descriptors and 186 target queries**. Query IDs remain
distinct even where semantics/statistics repeat. There is no independence claim.

Deduplicate identical exact summary vectors across cases before simulation.
For each seed/axis one shared draw supplies every view of that exact state,
including both shapes. Hash the exact invented vectors to derive their public
state key; derive a deterministic simulation RNG from `(seed,axis,state_key)`.
This is a paired diagnostic, not independent shape or query replications.
Every case and all five seeds are reported regardless of outcome.

## Mechanism simulation and fixed budgets

Only three summary vectors are simulated. Full summary allocations are
count1, byte-sum1/2, duration-sum1/2 (total2); the split summary has
count1/2, byte-sum1/4, duration-sum1/4 (total1), reserving the other1 for a future
generator. No generator or learned gate is implemented or scored here.
The two simulated summary sets are separate; their hypothetical combined
artifact accounting is3, not2. They add **no actual private-data release**, since
all inputs are invented. The future three-candidate epsilon6 ledger remains
separate and conditional, not an execution performed by this prototype.

Use five frozen seeds2026111701 through2026111705 at both allocations.
For each native-unit coordinate, simulate the difference of two zero-based
geometric variables using midpoint 52-bit uniforms and float logarithms:
`floor(-scale*log(U))-floor(-scale*log(V))`. In ideal arithmetic this is discrete
Laplace noise; ordinary floating arithmetic and seeded RNG make this an
**engineering simulator, not a secure finite-precision DP sampler**. Saturate
outputs to signed i64 rather than wrapping. No OpenDP or third-party noise
library is invoked, reviewed or certified by this stage.

Use scale sensitivity/epsilon with sensitivities2,2B,2D and integer radii19*scale.
Full radii are38,76B,76D; split radii76,152B,152D. Compare actual simulated
coordinate errors with these envelopes and report all outside-event states
separately. Do not describe simulator tail checks as proving the distribution
or the ideal beta guarantee. The exact tail/union arithmetic remains in study20.

## Retained-only decisions and labels last

Ten fresh `-B -S` workers (two axes x five seeds, at most two concurrent) consume
only noisy full-grid vectors, opaque state IDs, public parameters and query
definitions. Their inputs contain no exact vectors, n/theta/shape fields,
simulation seed, source rows or labels. A trusted-code Python file audit restricts
project reads to the bundle and hashed source and denies subprocesses/extra
writes. This is not an OS sandbox or cryptographic blindness: public recipes
make invented truths reconstructible in principle.

All interval arithmetic and returned fractions are exact. Intersect raw-noise
intervals with nonnegativity, public N and count/sum couplings. Use certain/
possible membership, never a uniform subcell fraction. SUM uses its sum outer
interval. MEAN requires a positive minimum feasible count after valid sum/count
tightening, then uses the conservative ratio interval. Inconsistent regions
abstain; logical public-domain SUM zero remains available and public empty
MEAN abstains.

The two controls are interval midpoint then certify, and midpoint of the
allowable answer interval intersected with the public answer domain. Both use
the same all-truth 50% stabilized-error certificate and definedness rule.
Adaptive containment is an invariant, not a newly discovered advantage.

Verify complete query IDs, source/input provenance, policy replay and shape
pairing. Seal all ten payloads and inputs before computing one invented query-
truth batch. Preserve the batch, decisions and completion hashes. A bounded-
noise false certificate or interval miss fails the soundness condition.

## Soundness, utility and cost criteria

Exact checks enumerate all unordered records of sizes0,1,2 on two cells with
binary byte/duration values; all 3^2 public membership patterns and all compatible
partial-cell qualifying subsets supply independent truths. Noise patterns are
zero, every all-endpoint sign combination, and every single-coordinate signed
endpoint:77 patterns. Check count/sum/MEAN enclosure, positive definedness,
certificate correctness and adaptive containment. This exhausts that tiny record
space and stated noise set, not all possible noise or general-size states.
Additional tests cover clipping/invalid encoding, sub-unit rational boundaries,
inconsistency, empty groups, paired totals, lifecycle and the fresh worker.

Use the unchanged engineering hurdle: for full adaptive summary, at least
17/84 defined SUM cases and15/72 defined MEAN cases answered in at least four
of five replicates **per target**. Undefined MEAN cases and all extra/public-domain
queries stay reported but cannot inflate that coverage denominator. Report the
same hurdle for the split allocation; later hybrid work requires it to pass both
targets. No observed coverage may waive a failed criterion or justify retuning.
All-abstention is not success. Report errors outside the noise event too.

Report all core seeds/controls/targets, support/mean/shape/zero strata, partial
and unsupported cases, native and stabilized errors, interval misses, undefined
answers, abstention reasons and matched-query point errors. Original-versus-
encoded values are separately illustrated on invented clipping/fractional/
invalid fixtures, never silently equated.

Charge each archive's actual serialized noisy input/queries, full conservative
source/manifest and public runtime metadata against2MiB; report that as component
closure, not a deployable full system. Each worker processes a diagnostic batch
of multiple distinct archives: report total batch storage separately, and measure
its full peak RSS against256MiB. Charge measured Python executable/standard-
library disk against300MiB together with the per-archive closure. Third-party
packages are not invoked; OS/shared-library closure remains incomplete. No
historical model or calibration compute is consumed or counted as a free future
dependency. Record construction, serving and total experiment time separately.

Passing indicates bounded invented-data feasibility only. It does not establish
real-traffic accuracy, learned-gate value, certified privacy, deployment approval
or a reason to reopen any scored experiment. Any next real execution needs a
separate prospective review/freeze, fresh definitions/artifacts, accounted
weighted-sum sampler and its own one-shot boundary.
