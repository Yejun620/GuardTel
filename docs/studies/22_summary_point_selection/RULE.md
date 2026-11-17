# Project the midpoint into the certified-answer interval

Status: step1 complete, specification and exact arithmetic verification only.
This is separate from every scored study. It neither changes study21's point
rule nor evaluates a candidate on its stored inputs or reference labels.

## Inputs and rule

Assume a valid nonnegative outer truth interval `[L,U]`, a public answer domain
`[0,M]` containing it (`0<=L<=U<=M`), and guaranteed truth definedness.
The error contract remains `abs(x-t)<=0.5*max(t,1)` in native units. SUM keeps
byte units and MEAN keeps milliseconds; changing the unit changes the stabilizer's
meaning and is not allowed silently. The caller must prove the interval and
definedness independently; for MEAN, noisy denominator stabilization is not proof.

Define, using exact rationals:

```text
A = max(0, U - 0.5*max(U,1))
B = min(M, L + 0.5*max(L,1))
m = (L+U)/2

If definedness is uncertain, the region is missing/inconsistent,
the interval exceeds its public domain, or A>B: abstain.
Otherwise return x = min(max(m,A),B).
```

Malformed numeric inputs, booleans and floats are rejected. Int/Fraction inputs
produce an exact Fraction output. Undefined MEAN cannot be represented as zero.
For a valid defined zero interval, the returned point is exactly zero.
No raw value, support label, trained gate, randomness or outcome-dependent
parameter appears in this rule. It does not narrow or fit the supplied bounds.

## Certificate and coverage proof

For each nonnegative truth t, the certificate is equivalent to

`t - 0.5*max(t,1) <= x <= t + 0.5*max(t,1)`.

Both endpoint functions are increasing in t, including across the kink at 1.
The intersection for every t in `[L,U]`, also intersected with `[0,M]`, is exactly
`F=[A,B]` when A<=B, and empty otherwise. Thus a returned x in F is certified
for all feasible truths on the assumed valid-bound event.

The original adaptive control returns the midpoint of F when F exists. The
proposed rule also accepts exactly when F exists. Therefore their coverage is
identical for identical valid intervals, public domains and definedness. No new
measurement or greater certificate coverage is being claimed.

If the truth-interval midpoint m already belongs to F, clamping leaves it
unchanged. Every previously certified midpoint answer therefore remains the
same exact number. On that shared answer set, errors equal the original midpoint
policy's errors for every possible truth; this is identity, not measured evidence.

## Constrained minimax absolute-error proof

For any real answer z, the worst native absolute error over the outer interval is

`W(z) = max(abs(z-L),abs(z-U)) = (U-L)/2 + abs(z-m)`.

Consequently minimizing W(z) over certified z in F is equivalent to finding
the nearest point in the closed interval F to m. That point is precisely
`x=min(max(m,A),B)`. Hence W(x)<=W(z) for every certified competitor, including
the old adaptive midpoint of F. This proof covers continuous intervals; finite
enumeration tests only check an implementation sample of the mathematics.

The optimization is over the **outer interval**, which may be looser than the
full joint count/sum region. It is not a globally optimal estimator, a minimax
relative-error rule, an expected-error guarantee or a claim about real traffic.

## Important limitation and manual examples

For `[L,U]=[2,4]` with M=6, the allowable set is `[2,3]`. The proposed point is 3;
the original adaptive point is 2.5. Worst absolute errors are 1 and 1.5 respectively,
but when the true value is 2 their individual errors are 1 and 0.5. Thus **lower
worst-case interval error does not imply lower error at every truth**, or a lower
average on a data distribution. Both points satisfy the 50% certificate.

For `[2,5]`, M=6, the raw midpoint 3.5 is uncertified. The feasible set is`[2.5,3]`,
so projection returns 3 and retains feasibility beyond the midpoint-only rule.

For a sharp interval `[D,D]` at its public upper domain D, projection returns D.
The old allowable-set midpoint returns 3D/4. This removes that structural boundary
bias algebraically; it is not a new dataset accuracy result. Sub-unit and zero
intervals are checked under the same stabilized error definition, without floats.

## Implementation and finite verification

[point_selection.py](../../../src/guardtel/point_selection.py) is a new pure
module. It imports only Fraction, performs no I/O and is not wired into any
existing evaluator or API. The required boolean definedness is a caller contract,
not a user-supplied substitute for denominator validation.

The [checker](../../../scripts/verify_point_selection.py) reads only the new
public plan and constructs 459 manual interval/domain combinations. Endpoints
are quarters from 0 through 4; domain maxima are U, U+1/2 and U+2. It independently
enumerates eighth-grid candidate answers and all quarter-grid truths between
the endpoints. This grid includes the certificate boundaries and midpoints for
these inputs, so feasible answers cannot be missed merely by its answer grid.

Direct error inequalities at enumerated truths establish an independent finite
reference. Returned points are compared with every certified grid competitor;
the closed-form worst-error identity is checked too. Separate tests include
non-grid rationals, arbitrary-size integers, zero/upper boundaries, undefined
truths, missing/inconsistent/out-of-domain regions and malformed inputs.

Safe repeatable checks, without records, third-party libraries or RNG:

```bash
python3 -B -S scripts/verify_point_selection.py
python3 -B -S -m unittest discover -s tests -p test_point_selection.py -v
```

These checks are mathematical software verification, not a synthetic archive
simulation or a scientific query test. The new plan explicitly forbids record
access, sampling, old-prediction replay and query scoring.

## Accounting and subsequent experiment boundary

The rule needs no extra ingest statistic or private measurement beyond its
already-valid interval/domain/definedness inputs. Conditional DP postprocessing
does not repair unfunded or nonprivate upstream state. New source bytes and
serving arithmetic still have storage/compute costs that a later complete
comparison must charge; no measured runtime or full-bundle saving is claimed.

Before claiming average-error benefits, freeze a fresh invented-data comparison
with new cases/seeds, unchanged comparator definitions and criteria covering
native errors on matched and additionally answered cases. All previous data,
criteria and scores stay fixed. No cap/allocation change or failed split-budget
waiver follows from these algebraic properties.

This is standard projection onto an interval, presented as a practical policy
correction. No new algorithm, privacy theorem, real-data success, private-release
certification or production integration is claimed. The next empirical stage
and any real weighted-sum mechanism remain separate work.
