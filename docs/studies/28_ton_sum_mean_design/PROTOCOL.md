# Frozen prospective ToN SUM/MEAN comparison design

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.
**Design freeze only: no records extracted, measurements, predictions or labels.**
This freezes the cohort rule/reservation, query definitions, mathematical methods,
budgets and success criteria before new source-record access. It is not an
execution-ready controller or runtime admission. A separate implementation/image
freeze must conform to these bytes before any real construction or scoring.
Study 27's unresolved boundary/cost items and study 26's vetting limits are not waived.

## Scientific question and estimands

Does the interval-projected midpoint improve real archive-query precision over
both the original adaptive point and a credible consistency-based summary point,
while preserving certification coverage and midpoint answers at equal budgets?
No generator or learned gate is included. This is not a new sampler, a claim
against PrvTel-v2, a state-of-the-art comparison or a novel optimization method.

Primary targets are fixed-encoding IN_BYTES SUM and FLOW_DURATION_MILLISECONDS
MEAN under the previous total floor/clip/invalid-zero encoder, public N=20,000,
byte cap 1,048,575 and duration cap 16,777,215 ms. All query predicates use protocol
and source/destination ports; their domains/caps are fixed before target access.
SUM is defined at zero support. MEAN at zero support is undefined, not zero.
Any answered undefined MEAN is serious; report it without inflating coverage.

This is an archive-query system: the retained statistics and later references
describe the same selected archive. There is no training/held-out-record prediction
claim. After all predictions are sealed, compute one complete paired raw/encoded
reference batch and report clipping/mapping effects separately. Primary policy
errors are against the encoded truth. Raw-versus-encoded distortion is not a
method gain, cannot change caps and cannot filter queries after scoring.

## Fresh but honestly characterized source cohort

Use the exact previously admitted NF-ToN-IoT-v2 archive/member, with 16,940,496
logical data records. Reserve the lowest 20,000 zero-based source positions absent
from the fixed study 16 selected-position list, sorted in source order. Selection
uses only prior index metadata, never values, labels, support, noise or utility.
Its new private reservation and integrity commitment precede new record extraction.
Keep positions, prior selection identities and source bindings out of serving.

The old 20,000-row study 16–19 cohort is not reused. All newly reserved positions
are disjoint from it. The full source was already structurally/numerically inspected
in study 16, and ToN V1 was used earlier elsewhere. Therefore this is not a wholly
unseen/unprofiled dataset, independent network, independent user/device cohort,
deduplicated-flow cohort or temporal transfer. Ascending source positions are
not claimed representative random sampling. No new record values are inspected
to characterize or improve the selected cohort before execution.

The source adapter must later validate framing and the fixed selection, preserve
exactly one encoded position per logical record, and bind the original archive
identity before construction. Missing/changed source or failed framing blocks
the attempt; it cannot trigger cohort replacement. Raw source and numeric metadata
remain local. Dataset provenance/admission are recorded in study 16; no dataset
or selected raw records are redistributed by this design.

## Workload frozen without source values

The public catalogue has 180 predicate patterns, paired with both targets to give
360 queries. Each target has 60 aligned protocol/destination-singleton queries,
60 partial-OTHER destination queries and 60 unretained-source-port queries.
Each slice has two fixed 30-pattern subgroups. Protocol equality and inequality,
port equality/inequality and public range thresholds are specified in code.
Hash ordering with a fixed public salt chooses definitions, not mechanism seeds.

Exclude all 2,467 canonical QuerySpec definitions and, more strongly, all 2,031
predicate patterns in 17 prior public config catalogues, including unscored drafts.
Their 3,106 query objects are hash-bound. Replacing COUNT with SUM or SUM with
MEAN does not qualify an old predicate pattern as fresh. Within this new study,
the SUM/MEAN pairing is intentional and correlated. Canonical uniqueness does
not imply semantic/statistical independence; complementary/overlapping queries
and repeated-noise evaluations are not iid traffic observations.

No private supports, exact-zero masks, source labels or outcomes select queries.
Do not replace undefined or difficult cases. Primary comparison is the aligned
60-query slice per target. Partial/unretained information limits and all 360-query
results are mandatory secondary reports; they cannot rescue a failed primary.

## Four fixed summary policies and stronger control

All policies use the exact same three noisy vectors and unchanged integer
confidence-region/query-bound logic. The outer truth intervals, positive-count
MEAN requirement and stabilized 50% certificate are those of the earlier controls.

1. **Midpoint:** the existing truth-interval midpoint, answered only if certified.
2. **Adaptive:** the existing midpoint of the allowable certificate-answer set.
3. **Consistent WLS certified point:** solve the joint convex problem below, form
   its aggregate plug-in point for fully identified cell membership, then project
   that point onto the same allowable certificate-answer set.
4. **Projected midpoint:** the unchanged interval midpoint projected onto that set.

The stronger control minimizes, over all 4,352 cells,

```text
sum_i [(c_i-z_count_i)^2/s_count^2
       +(b_i-z_byte_i)^2/s_byte^2
       +(d_i-z_duration_i)^2/s_duration^2]
subject to c_i>=0, sum_i c_i=N, 0<=b_i<=B*c_i, 0<=d_i<=D*c_i.
```

All scales/weights are public; no query/label selects them. The strictly convex
objective has a unique minimizer. Given c, b and d are their noisy values clipped
to the per-cell feasible intervals. The count optimum is computed by an exact
rational sweep of the common Lagrange multiplier, with breakpoints at zero and
positive noisy-sum/cap thresholds. There is no iterative tolerance, solver search
or floating fallback. The code and KKT/degeneracy fixtures are frozen with this design.

For an aligned query, sum the projected byte values for SUM; for MEAN use the
projected duration total divided by the projected qualifying count if positive.
For partial/unidentified membership or a zero plug-in denominator, use the truth
interval midpoint as a declared fallback. If the conservative interval/definedness
condition fails, abstain. Otherwise clip the chosen point to the certificate's
allowable answer interval. Thus adaptive, consistent and projected answer sets
must match. Midpoint preservation/coverage equality are integrity properties,
not new empirical contributions or evidence of average-error superiority.

Consistency postprocessing is established prior art, including
[Hay et al.](https://people.cs.umass.edu/~miklau/assets/pubs/social/hay2010boosting.pdf).
This is a specified joint count/moment comparator, not a reproduction of their
hierarchical mechanism or a claim that WLS optimizes real-query MAE. If it removes
our numerical advantage, retain that result and reject the proposed primary gain.

## Matched budgets and exactly 30 future mechanism invocations

Use five unseeded replicate IDs 1..5, full then split, counts/bytes/duration in
that order: 5*2*3=30 native vector invocations, each with 4,352 signed-i64 outputs.
Use OpenDP 0.16.0, source commit 813ce5fa6efbeeda93e775aa7880e1a91207cfc9,
integer-vector L1 geometric with `bounds=None`, `contrib` only, no seed/fallback.
Each policy shares the same release per axis/replicate; no policy gets extra data,
calibration, draws or tuning. Do not reuse any old measurement.

Full epsilon allocations 1,1/2,1/2 give total 2; split 1/2,1/4,1/4 gives 1. Scales
and integer radii are exact in plan.json. Conditional DP delta is 0, distinct from
joint-summary confidence beta 1/20. Ten independently measured releases on the
same cohort compose to nominal epsilon 15, not 2. Exact public benchmark scores
are a separate nonprivate channel, not a jointly private research publication.
No global/historical privacy, sampling-amplification or user-level claim follows.

## Success fixed before outcomes

For each target, require all following full-budget conditions in at least 4/5
replicates on its aligned slice; both targets must pass for overall success:

- At least 12 defined answers and at least 20% of defined queries answered.
- At least 20% lower exact matched-query native MAE than **each** adaptive and
  consistent-WLS control. Their answer sets match the candidate's. If either
  control has zero baseline error, improvement is unavailable, not automatic.
- At least one additional defined answer beyond midpoint. On this identical
  additional subset, candidate MAE must not exceed either control's MAE.
- No more serious errors than either control and observed serious fraction ≤5%.
  Serious means `abs(answer-truth)/max(truth,1)>1/2`, using exact rational values.
- All answer-set/midpoint invariants, cost caps and source/worker integrity pass;
  no bounded-noise-event false certificate or interval miss is allowed.

Empty/undefined groups, zero-error controls, insufficient coverage and no extra
midpoint answers cannot be relabeled as success. Report all policies, replicas,
axes and targets, matched/native errors and undefined/zero/support/clipping strata.
Tail events are retained, never rerolled/dropped, and count toward observed error.
Split is diagnostic; it cannot rewrite the earlier failed split-SUM result.
No iid significance or independent-network/generalization claim is permitted.

## Resource, lifecycle and execution freeze requirements

Common new caps: 2 MiB per-candidate retained component state; 2 GiB complete immutable
uncompressed execution-image file bytes; 512 MiB full-job concurrent process-tree
RSS; 256 MiB complete serving-process lifetime RSS; 1,800 s total attempt wall time.
Count serialization, all native/runtime dependencies, metadata/source closure,
actual copies and OS/runtime configuration files within the image. Share one
identical image across policies, report actual per-policy CPU/wall time and
incremental memory, and include shared construction once. Report host kernel/OS
baseline, private source staging and private audit archival storage separately.
These are new prospective scopes, not retuned versions of old cap results.

Use an isolated linux/arm64 OCI image, with a source-compatible pinned native
wheel, complete hashed file inventory and image digest. These are **not yet built
or reviewed**; the macOS wheel does not approve that platform. Verify full-lifetime
supervision on invented fixtures before any real call. Missing required costs,
failed image/memory checks or unresolved execution prerequisites block admission.

Implement framing/selection, separate ingest/release/serving access, strict release
allowlist and a durable composition ledger. Bind all implementation/wheel/image
identities in a second committed execution freeze; it may fill identity/evidence
fields in a separate execution manifest, but cannot change these methods, cohort
rule, workload, budgets or criteria. The null runtime identities in this design
remain unchanged; the later manifest binds their resolved identities separately.
If implementation cannot conform, record the design as blocked and propose another
prospective protocol without opening this evaluation or choosing by outcomes.

Spend a permanent attempt marker before construction and an ordinal pre-call
charge before each invocation. Store every output; interruption/lost draws close
the attempt without retry, replacement or resume. Produce and seal all ten release
states and all four-policy predictions before spending the reference marker.
Compute one complete encoded/raw paired reference batch only afterward. A started
or interrupted reference remains spent. Reporting reads stored results only.

There is no real-run command in this design package. No real-data extraction,
construction, prediction, scoring, private deployment or API promotion is admitted
by this freeze alone. Keep all old finals, noisy snapshots and negative outcomes
closed and unchanged.
