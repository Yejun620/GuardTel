# Public SUM/MEAN feasibility specification v1

Date: November 17, 2026. Scope: public specification and deterministic arithmetic.
Machine contract: [plan.json](../../../configs/evaluation/sum_mean_feasibility_v1/plan.json).
This adds no real-data runner and invokes no noise mechanism. It does not modify
study19's code, protocol, queries, candidate vectors, scores or spent markers.

## 1. Scientific question and estimands

Can budgeted count and weighted-sum summaries produce useful SUM/MEAN answers
under a conservative all-truth certificate? Test that before asking whether a
generator or learned gate contributes anything additional. The study19 negative
COUNT result remains evidence against assuming learned-gate necessity.

Use public N=20,000, one selected flow under fixed-size replace-one adjacency,
and no user/IP guarantee or sampling amplification. Reuse the **public encoding
definition**, not real records or existing noisy measurements: eight fields,
recordwise floor/clip, invalid/missing/negative values mapped to zero, no row
dropping. The unchanged definition is in
[count_privacy_contract.py](../../../src/guardtel/count_privacy_contract.py).

| Target | Encoded quantity | Unit | Per-record cap |
| --- | --- | --- | ---: |
| SUM | Sum of IN_BYTES | bytes | B=2^20-1=1,048,575 |
| MEAN | Sum of FLOW_DURATION_MILLISECONDS / qualifying count | ms | D=2^24-1=16,777,215 |

Every matching encoded row counts, including zero-valued or mapped-invalid
durations. SUM of an empty group is zero. MEAN of an empty group is undefined;
answering an undefined truth counts as a serious error. Never silently exclude
zero/invalid rows from the denominator or change incoming bytes to total bytes.

These are statistics of the **encoded, clipped archive**, not original values.
Public synthetic clipping fixtures separately compare pre-encoding and encoded
truths; retained-state error is measured against the encoded truth. Cap reduction
changes the target and cannot be advertised as improving the original statistic.
No raw maximum, fitted decoder mean, exact-zero mask or clipping diagnostic is
a serving input. No source outcomes set these inherited engineering caps.

Restrict predicates to PROTOCOL, L4_DST_PORT and L4_SRC_PORT with public integer
atoms. Do not add target-value numeric predicates in this revision. Preserve
the fixed 256 protocols x (16 singleton destination ports + OTHER) grid,
K=4,352, using the public ports in the machine plan. Partial OTHER membership
and unretained source-port predicates use conservative certain/possible cells;
never assume their matching values are uniformly distributed inside a bucket.

## 2. Joint measurements and candidate budgets

For each cell i retain three noisy native-integer vectors corresponding to
`c_i`, `b_i=sum(clipped incoming bytes)`, `d_i=sum(clipped duration)`.
True state obeys `sum_i c_i=N`, `0<=b_i<=B*c_i`, `0<=d_i<=D*c_i`.
Integer accumulation avoids rounding normalized fractional contributions.

Replacing a flow can remove one contribution and add another cell's contribution.
The vector L1 sensitivities are therefore at most **2, 2B and 2D**. The weighted
bounds are attainable by moving a cap-valued flow between different cells;
using scalar fixed-size sum sensitivity B for the whole histogram would be wrong.
The fixed full-eight-field seven-table generator retains sensitivity 14.
These are applications of standard sensitivity/accounting, not new theorems.

| Main candidate | Generator epsilon | Count epsilon | Byte-sum epsilon | Duration-sum epsilon | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Generator alone, later control | 2 | 0 | 0 | 0 | 2 |
| Summary alone | 0 | 1 | 1/2 | 1/2 | 2 |
| Simple gate + summary, later control | 1 | 1/2 | 1/4 | 1/4 | 2 |
| Learned gate + summary, later control | 1 | 1/2 | 1/4 | 1/4 | 2 |

The two hybrids share one generator/summary set. Midpoint and adaptive summary
policies alias the corresponding measurements at **both** summary allocations.
Views, repeated synthetic samples and ratio calculations add no measurement.
Independent generator-only, summary-only and shared-hybrid artifact sets would
compose to nominal epsilon=6, not jointly 2. This excludes all earlier releases;
it does not reset their cost or establish a project-wide privacy budget.

Candidate noise is integer-vector geometric/discrete Laplace with scale
`sensitivity/epsilon`, unbounded sampling then saturating signed-i64 output.
The earlier OpenDP 0.16.0 review covered COUNT. A **new weighted-sum review** must
check exact scales, vector L1 privacy maps, randomness, saturation and binary
identity before any real mechanism invocation. This stage neither invokes nor
certifies that implementation. Exact true sums fit signed i64: at most
20,971,500,000 bytes or 335,544,300,000 ms. Use arbitrary-precision integer
aggregation; no fixed-width wrap or floating summation.

## 3. Simultaneous uncertainty and joint feasibility

Allocate beta=1/60 to each of the three vectors, at most 1/20 per summary set.
Use the existing conservative geometric-tail derivation: for scale s,
`P(|Z|>R)<=2*exp(-R/s)`; choose smallest integer m with
`2K/2^m<=1/60` and use integer R=s*m. Here m=19. The exact union bound is
17/1024 per vector and 51/1024 per summary, below 0.05. Across two independently
measured summary sets the bound is 51/512, below 0.1, **not** below 0.05.
Shared policy views do not add events. No independence assumption is needed
for these union bounds. DP delta=0, measurement beta and the descriptive 5%
answered-error target remain three distinct quantities.

| Summary allocation | Count radius | Byte-sum radius | Duration-sum radius |
| --- | ---: | ---: | ---: |
| Full | 38 | 76B=79,691,700 bytes | 76D=1,275,068,340 ms |
| Split with generator | 76 | 152B=159,383,400 bytes | 152D=2,550,136,680 ms |

Intersect preprojection intervals with nonnegativity, public N and the count/sum
couplings above. Never center an unchanged radius on a projected estimate.
For example `c_low>=ceil(b_low/B)` and `c_low>=ceil(d_low/D)` are valid lower
count tightenings; positive sum evidence can rule out an empty group even when
the count-only lower bound is zero. `b_high<=B*c_high` and its duration analogue
are also valid. Tightening must preserve every feasible state. Empty or
contradictory regions fail closed; do not substitute a fitted point.

For a query use conservative integer count bounds `[C_l,C_u]` with public-N
complement tightening. For weighted sums, summing lower bounds of certainly
matching cells and upper bounds of possibly matching cells gives an outer
interval `[S_l,S_u]`. Tighten it with query-level count/cap coupling. A rigorous
joint optimizer may improve bounds in a later version, but cannot be silently
introduced after an evaluation. No sample-derived subcell fractions are bounds.

For SUM, certify against `[S_l,S_u]`. For MEAN, first require `C_l>=1` after
valid coupling. A conservative outer interval is
`[S_l/C_u, min(D,S_u/C_l)]`, using exact rationals. If the feasible region still
permits count zero, abstain even if a regularized noisy ratio looks stable.
Returning zero for uncertain/undefined MEAN is not a certificate. The initial
prototype must enumerate tiny-domain feasible states to verify these enclosures.

## 4. Answers, strong controls and the structural limit

For nonnegative feasible truths `[L,U]`, a returned exact rational x must satisfy

`U - (1/2)*max(U,1) <= x <= L + (1/2)*max(L,1)`.

This certifies stabilized relative error at most 1/2 for every feasible truth.
Keep returned fractions exact; if display/output rounds, certify the rounded
value too. MEAN also requires the definedness check above. Record abstention
separately from exact public-domain answers and never inflate useful coverage
with logically empty queries.

Implement two controls at each summary allocation in the next prototype:

1. **Midpoint then certify:** choose `(L+U)/2` and apply the same certificate.
2. **Adaptive summary:** intersect the certificate's allowable answer interval
   with `[0,N*B]` for SUM or `[0,D]` for MEAN. If nonempty, return its midpoint;
   otherwise abstain. No truth/support labels enter this choice.

Any generator point certified on the identical `[L,U]` lies in that same
allowable interval. Thus **no gate or generator can add certified coverage beyond
the adaptive summary on the same region**. Treat this as an invariant, not an
empirical success criterion. Across different allocations this containment is
not a claim of overall accuracy or noise dominance. Greater point accuracy on
matched queries or a changed retained-information tradeoff could still matter,
but requires a later prospective comparison. Do not implement learned scoring
merely to repeat this known coverage limitation.

## 5. Public arithmetic: warning, not a utility experiment

For hypothetical true support n and native mean mu>0, bounded-noise ratio-point
error is at most `(R_s+mu*R_c)/(n-R_c)` for n>R_c. Requiring this to be at most
`0.5*max(mu,1)` gives sufficient support

`ceil(R_c + (R_s+mu*R_c)/(0.5*max(mu,1)))`, with `n>R_c`.

The [checker](../../../scripts/check_sum_mean_spec.py) evaluates public hypothetical
means mu=theta*D. At theta=0.001 the sufficient support is 152,114 for the full
summary and 304,228 for the split, both beyond N. At theta=0.1 the numbers are
1,634 and 3,268. This highlights low-mean risk. It is not an impossibility lower
bound, a necessary support threshold or a prediction of certificate acceptance.
The true hypothetical parameters are for planning only, never serving features.
Multi-cell queries may have wider bounds. This revision does not optimize the
cap, grid, allocations or draws against real or scored outcomes.

## 6. Invented-data prototype to build next

Before any simulation, separately freeze its implementation and exact public
definitions. Current plan flags forbid even synthetic sampling in this stage.
The next-stage design is fully public and contains no real source rows:

- N=20,000; designated query group PROTOCOL=6 and L4_DST_PORT=443, with supports
  `0,1,10,100,1000,10000,20000`. Remaining records use PROTOCOL=17 and port=53.
- Target total for each field is `floor(n*theta*cap)` for
  `theta=0,0.001,0.01,0.1,0.5,1`. A near-constant construction distributes that
  exact total as evenly as integers allow. A cap-spike construction uses as
  many cap-valued records as possible, one remainder, then zeros. Both shapes
  share exact per-cell counts/sums; equal summary inputs must give equal
  deterministic postprocessing for a shared noise vector.
- These give 84 archives and 84 aligned cases per target. All 84 SUM truths are
  defined; 72 MEAN truths are defined. Empty/duplicate-statistic cases remain
  reported and are not independent observations. The factory's n/theta/shape
  and invented labels must not enter the retained-only answer worker.
- Add a distinct partial-OTHER suite using port 8443, an unretained-source-port
  suite, logical public-domain empties, inconsistent regions, malformed/fractional
  encoding and above-cap fixtures. Report them separately from the core hurdle.
- Freeze five simulation seeds from the plan; report every draw and every case,
  no best-seed selection. Seeded simulation is permitted **only on invented
  records** and is not a private mechanism or future private noise source.
- Exhaustively enumerate tiny integer state spaces and adversarial noise at
  zero, both radius endpoints and inconsistent extremes. Check interval
  enclosure, count/sum coupling, definedness and certificate correctness, not
  merely agreement with the implementing function. Separate bounded-event
  failures from actual simulation tail events; do not hide either.

## 7. Advancement criteria and complete reporting

Before another real experiment, the invented prototype must pass:

1. **Soundness:** zero false certificates, missed feasible truths or undefined
   MEAN answers in exact exhaustive/adversarial bounded-event checks. Any failure
   blocks advancement and must be fixed on invented data.
2. **Useful coverage:** the full-budget adaptive summary must answer at least
   17/84 nonpublic aligned SUM cases and 15/72 defined MEAN cases (at least20%)
   in at least four of the five replicates, separately for each target. This is
   a predeclared engineering hurdle, not a statistical power/risk guarantee.
   An all-abstaining method does not pass. A hybrid study additionally requires
   the split-summary allocation to pass the same hurdle; it is reported even
   if it fails. No result may waive or lower these thresholds silently.
3. **Costs:** inventory actual retained bytes, source/metadata/public-prior state,
   runtime dependencies, construction/serving time and worker RSS. Keep the
   2 MiB retained, 300 MiB known staged disk and 256 MiB worker RSS caps.
   Three raw i64 vectors alone use104,448 bytes; this is not a full-bundle cost.
   Historical prior compute and unmeasured OS closure are unknown, not zero.

Report all seeds, axes, targets and strata: answered/total, definedness, serious
errors, within-tolerance count, native MAE/max error and stabilized relative
error; zero/nonzero, rare/dense and unsupported queries; interval misses and
abstention reasons; original-versus-encoded synthetic truth shifts. Compare
matched-query point errors as well as each policy's answered-set error. Do not
equate zero observed serious errors with a future guarantee or equate beta
with the observed serious-error fraction.

Passing supports another design review, not automatic private/real execution.
A later real comparison needs its own fresh definitions excluding all previous
catalogues, frozen code/criteria/input bindings, accounted artifacts, permanent
attempt guard and all predictions sealed before one reference batch. It must
not reuse scored study19 queries to select caps or methods, or reconstruct its
once-created measurements. All previous branches/finals stay closed.

Exact public-benchmark utility outputs are a nonprivate channel. Conditional
artifact accounting does not make the complete publication private. OpenDP
`contrib`, trusted-host/process boundaries, side channels, historical public
priors and full deployment closure remain unresolved. No algorithmic novelty,
independent-network transfer or production approval follows from this spec.

## Primary references and derivation boundaries

- [Dwork and Roth, 2014](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf):
  standard sensitivity, postprocessing and composition. The grouped 2B/2D
  bounds and query/ratio applications here are our derivations.
- [OpenDP bounded sums](https://docs.opendp.org/en/stable/api/user-guide/transformations/aggregation-sum.html):
  integer versus floating aggregation and input-distance assumptions.
- [OpenDP additive noise](https://docs.opendp.org/en/stable/api/user-guide/measurements/additive-noise-mechanisms.html):
  integer support and vector L1 interfaces. These live documentation links,
  checked November17, are background, not a new pinned-binary review.
- [Existing tagged sampler review](../15_count_mechanism_review/SAMPLER_REVIEW.md):
  geometric tail derivation and COUNT-only implementation limits. No new
  weighted-sum implementation guarantee is inferred from it.
