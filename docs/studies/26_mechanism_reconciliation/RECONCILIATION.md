# Normalization, privacy argument and component status

November 17, 2026. This is a new source/algebra review following studies 24–25.
Their frozen code, protocols, draws, scores and historical reviews remain intact.
All source links below bind OpenDP 0.16.0 commit
`813ce5fa6efbeeda93e775aa7880e1a91207cfc9`; the
[evidence manifest](data/source_evidence.json) records 19 live-retrieved files,
exact hashes and line locations. Twelve match hashes in the earlier review.

## The normalization error and its local reconciliation

For positive scale s, set q=exp(-1/s), so 0<q<1. The required integer probability
mass function is

```text
C = (1-q)/(1+q) = (exp(1/s)-1)/(exp(1/s)+1)
p(z) = C q^|z|, for z in Z.
```

The total unnormalized mass is the convergent geometric series
`1 + 2q/(1-q) = (1+q)/(1-q)`. Therefore C is positive and the total mass is one.
The printed factor `(q-1)/(q+1)` is its negative: it assigns negative scalar
masses and its scalar sum is minus one. It cannot be used as a PMF.

The same error occurs in three pinned places:

| Location | Finding and proposed documentation correction |
| --- | --- |
| [Distribution definition](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/mod.rs#L61) | Replace the negative prefactor with `(1-exp(-1/scale))/(1+exp(-1/scale))`. |
| [Sampler comment](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/traits/samplers/cks20/mod.rs#L147) | The additional occurrence found in this review needs the same correction. |
| [Privacy-map proof](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/distribution/laplace/NoisePrivacyMap_for_ZExpFamily1.tex) | Correct both numerator and denominator PMFs in the substitution line before cancelling their common positive constants. Use one output variable consistently. |

These are proposed local errata, not an upstream patch, accepted upstream
correction or completed vetting. No upstream file or issue was changed.

## Why the selected sampler has the positive normalization

The [executable loop](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/traits/samplers/cks20/mod.rs)
draws a fair sign and a nonnegative geometric magnitude, then rejects the
negative-zero proposal. It does not evaluate the negative formula in its comment.
Assuming the underlying primitives deliver the stated independent laws,

```text
P(Y=k) = (1-q)q^k, k>=0
P(accept) = 1 - (1-q)/2 = (1+q)/2
P(output=z and accept) = (1-q)q^|z| / 2
P(output=z | accept) = (1-q)q^|z| / (1+q).
```

The zero output has one accepted sign, and every nonzero output has its unique
sign. Repeating rejected proposals gives exactly this conditional law. This
agrees with the positive formula and derivation in the
[sampler proof](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/traits/samplers/cks20/sample_discrete_laplace.tex).
That proof has notation slips, including sign labels, but the accepted-zero
convention is symmetric and does not change the resulting law.

This argument audits the final sign/rejection step, conditional on the geometric
and random-bit primitives. It does not re-prove every CKS subroutine, entropy
source, failure channel or compiled dependency. The proof references historical
as-of commits; its presence is not a release-wide code/proof equivalence audit.

## Corrected vector privacy argument

Let a public fixed-length integer vector f(D) have L1 sensitivity at most Delta
under the declared adjacency. For fixed positive public scale s, add independent
noise with the corrected PMF to each coordinate. For any output vector y,

```text
log(P[M(D)=y] / P[M(D')=y])
  = sum_i (|y_i-f_i(D')| - |y_i-f_i(D)|) / s
 <= sum_i |f_i(D)-f_i(D')| / s
 <= Delta/s.
```

Both masses are positive, and their identical normalization factors cancel.
The reverse triangle inequality proves the middle bound. Summing the pointwise
inequality over any output event gives the pure-epsilon DP inequality with
epsilon=Delta/s, conditional on the stated mechanism model and sensitivity.
Cancelling two invalid negative expressions alone would not justify a
probability statement; the positive-law reconciliation supplies that missing step.

The [integer-vector wrapper](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/nature/integer/mod.rs)
converts exact integers to big integers, samples there, and saturates the result
back to the signed type. Saturation is a fixed deterministic postprocessor:
apply the same event inequality to the preimage of any saturated output event.
Endpoint probability includes all collapsed tail mass, not a truncated or
renormalized distribution. For an in-range truth, saturation also cannot
increase absolute error. This statement does not confer any timing guarantee.

For fixed public full-grid grouped statistics, replacing one bounded flow
removes at most one contribution and adds at most another: sensitivities are
2, 2B and 2D. This requires total recordwise encoding, public caps/grid and fixed
selection semantics; the noise constructor itself cannot establish them.
Those caller obligations remain subject to the later ingest review.

| Component | Sensitivity | Full scale / epsilon | Split scale / epsilon |
| --- | ---: | ---: | ---: |
| Count | 2 | 2 / 1 | 4 / 1/2 |
| Byte sum | 2,097,150 | 4,194,300 / 1/2 | 8,388,600 / 1/4 |
| Duration sum | 33,554,430 | 67,108,860 / 1/2 | 134,217,720 / 1/4 |

All six scales are positive integers exactly representable in f64. The integer
path calls `integerize_scale(scale, 0)`; its rational conversion and the
[privacy map](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/distribution/laplace/mod.rs)
use exact rational division followed by a conservative f64 cast. The declared
map values are exact dyadics. This is a parameter-specific source/algebra
assessment, not approval of all float scales or every library conversion.
At scale zero the noise degenerates to zero; nonzero sensitivity then has
infinite privacy loss. None of these six configurations uses that case.

The [repeatable checker](verify_math.py) verifies normalization, rejection
conditioning, exact tails, scalar and saturated privacy inequalities on public
rational grids, and all six parameter ratios. Its
[stored output](results/math_checks.json) supplements this general argument;
finite examples do not prove native correctness or independently certify DP.
It imports neither OpenDP nor project runtime modules and performs no sampling.

## Known rounding and cast issues: stronger triage

[Issue 2957](https://github.com/opendp/opendp/issues/2957) is closed. A maintainer
[identifies PR 2801 as its fix](https://github.com/opendp/opendp/issues/2957#issuecomment-6886818626).
The merged [upgrade](https://github.com/opendp/opendp/pull/2801) has commit
`16cfbd7fe6ff261b42c36b86716197e9db62c226`, dated September 29, 2026. GitHub's
[immutable compare](https://github.com/opendp/opendp/compare/16cfbd7fe6ff261b42c36b86716197e9db62c226...813ce5fa6efbeeda93e775aa7880e1a91207cfc9)
returns `ahead`, 18 ahead, zero behind, with the fix as the merge base.
The pinned [Cargo manifest](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/Cargo.toml)
requires dashu 0.6.1, and its cast/CKS source has the upgraded form.

**The fix is included in the reviewed source ancestry.** The earlier uncertainty
about source inclusion is resolved. This is stronger than relying on closure
or release dates alone. It does not attest which dependency revisions were
resolved into the existing wheel or independently validate the upstream fix.
There is no committed Cargo.lock at the reviewed `rust/Cargo.lock` path; this
review obtains no complete wheel build manifest. Keep that binary-provenance
question in deployment accounting rather than alleging an unpatched source bug.

[Issue 2958](https://github.com/opendp/opendp/issues/2958) remains open as checked
November 17. It concerns float-to-integer `RoundCast` semantics and documentation.
The selected integer path uses integer-to-bigint conversion, rational scale
conversion, rational-to-f64 `InfCast` for its map and big-integer saturation for
output. The reported float-to-integer `RoundCast` operation is not identified
on this inspected path. This is a bounded source-trace assessment, not a
whole-program reachability proof or claim that every dependency is unaffected.
We did not execute issue reproducers or make additional native calls.

## Vetting is still incomplete

The pinned [Python constructor](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/python/src/opendp/measurements.py#L650)
still requires `contrib`. The dispatch, vector wrapper, sampler and privacy-map
proofs carry `\contrib`. The pinned
[macro definition](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/lib.sty#L31)
explicitly means the proof has not completed vetting. This agrees with the
[official limitations](https://docs.opendp.org/en/stable/api/user-guide/limitations.html).
The `#[proven]` source annotations associate code with proof paths; they do not
override that status or supply independent approval of this integration.

| Obligation | Result of this review | Evidence still needed |
| --- | --- | --- |
| Positive normalization and Delta/s argument | Reconciled locally under explicit distribution/adjacency assumptions | Upstream erratum and code/proof vetting remain distinct |
| Issue 2957 fix in pinned source | Verified by ancestry and source contents | Exact wheel dependency/build provenance and fix validation |
| Issue 2958 relevance | Open issue; reported cast not found on inspected integer path | Broader reachable-path review if required for deployment |
| Component proof/code vetting | Incomplete; `contrib` still required | Completed upstream process or qualified independent review with explicit scope |
| Full application privacy | Not established | Ingest sensitivity, entropy/FFI/build, host/error channels and complete release accounting |

The general mathematics is standard discrete-Laplace analysis, not a new privacy
mechanism. This review resolves the local sign confusion and source-fix
inclusion question. It cannot manufacture independent vetting or establish
security from the earlier five utility replicates. Continue with a bounded
deployment/accounting specification; no private release or real-data experiment
is approved by this review.
