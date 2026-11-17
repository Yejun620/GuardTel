# Native weighted sums: precision, accounting and review findings

Scope: pinned OpenDP 0.16.0, macOS arm64 CPython 3.12 review environment,
invented-input API exercise only. No source data, scientific query scoring or
private deployment. The precise source paths/hashes and live upstream issue
metadata are in [source_binding.json](data/source_binding.json).

## Contribution and accumulation boundary

One protected unit would be one selected flow under fixed-size replacement at
public N=20,000. It is not a user/IP or all flows from one device. The total
recordwise encoder floors/clips to fixed public caps and maps invalid fields
to zero without dropping rows. Retain all 4,352 public protocol/destination
cells rather than observed keys. A different parsing or selection rule would
need another review; this API exercise does not validate arbitrary CSV ingest.

Replacing one flow can remove its value from one cell and add the replacement
to another. Counts change in L1 by at most2, byte sums by2B and duration sums
by2D. Moving a cap-valued flow between cells attains those weighted bounds.
Using the scalar fixed-size sum bound B or D for an entire grouped vector would
undercharge this mechanism. Exhaustive endpoint examples in the contract tests
attain all three intended sensitivities.

The new accumulator uses arbitrary-precision Python integers, never float sums
of normalized contributions or fixed-width wrap. True coordinate bounds are
N*B=20,971,500,000 bytes and N*D=335,544,300,000 ms, inside signed i64. Every
record position contributes to the qualifying count, including zero duration.
MEAN still requires valid positive-count bounds; its denominator is not a
free exact count or a regularized guess. A clipped statistic differs from the
original unbounded statistic, including on malformed/fractional inputs.

These are caller-side contribution arguments. The noise API accepts an i64
vector and L1 distance; it cannot inspect raw flow provenance or establish our
record-to-vector sensitivity. The Python implementation is not an independently
vetted OpenDP transformation with a complete end-to-end proof.

## Chosen scales and actual API exercise

For full allocations count1, byte1/2, duration1/2, use scales2,4B,4D. For split
allocations1/2,1/4,1/4, use4,8B,8D. Every native scale is an integer below2^53
and exactly representable as f64; the tests explicitly compare its rational
value before/after float conversion. The epsilons are also exact dyadics.

`make_geometric` receives vector-i64 domain, L1-i64 metric and `bounds=None`.
The six `.map` results were exactly1,0.5,0.5,0.5,0.25,0.25 at the respective
sensitivities, with all `.check` predicates true. Each mechanism was invoked
once on the fixed internally invented archive and returned the full signed
integer vector. No seed argument, fitted cap, utility score or retry exists.

Full and split sets would compose to nominal epsilon3 if they were independent
releases on one protected archive. The actual inputs here are invented, so this
does not spend a real private-data budget. It also does not reset earlier
historical releases or cover exact benchmark scores. Serving repeated queries
from one sanitized retained state is postprocessing only if every dependency
was already legitimately privatized.

## Pinned implementation path

The immutable source commit is
[`813ce5f`](https://github.com/opendp/opendp/tree/813ce5fa6efbeeda93e775aa7880e1a91207cfc9).
The existing pinned-source cache matched all eleven recorded source/proof/build
hashes. A live GitHub API copy of the integer vector path matched its prior hash;
the float scale helper and cast paths were additionally fetched from that commit.
The installed binary SHA-256 is
`b44e8ee7c965558fe7b810cb9ad1bcebbad41df09bc105c158ff8322567e4cf3`, identical
to the earlier pinned receipt. This is identity evidence, not reproducible-build
attestation or proof of all compiler/crypto/FFI dependencies.

- The [geometric dispatch](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/distribution/geometric/mod.rs)
  selects discrete Laplace for `bounds=None`; this avoids the separately bounded
  near-constant-time implementation. We do not assert constant-time execution.
- The [integer path](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/nature/integer/mod.rs)
  converts input to big integers, adds noise, then saturates to the requested
  signed type. Source inspection confirms saturation rather than wrapping.
- [Scale conversion](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/nature/float/utilities/mod.rs)
  converts the f64 scale to a rational; the integer path uses exponent k=0.
  Our exact integer parameters do not depend on rounded normalized weights.
- The [privacy map](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/distribution/laplace/mod.rs)
  divides rational sensitivity by scale and applies the conservative f64 cast.
  The observed dyadic results agree with the intended parameters; that is not
  a proof for all unrelated floating-point paths.
- The [CKS sampler](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/traits/samplers/cks20/mod.rs)
  uses integer/rational sampling primitives. The earlier binary/source evidence
  supports the intended OpenSSL private-randomness path; this review does not
  instrument or attest live entropy quality.

For in-range true coordinates, saturation cannot increase absolute distance
from truth. Thus post-sampling saturation does not invalidate a noise envelope
merely through integer wrap. That argument does not validate the distribution
or prove that every reachable library/FFI operation is safe.

## Documentation and known-issue findings

The [distribution comment](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/mod.rs)
and the [privacy-map proof](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/measurements/noise/distribution/laplace/NoisePrivacyMap_for_ZExpFamily1.tex)
write the factor `(exp(-1/s)-1)/(exp(-1/s)+1)`, which is negative for positive s.
The [sampler proof](https://github.com/opendp/opendp/blob/813ce5fa6efbeeda93e775aa7880e1a91207cfc9/rust/src/traits/samplers/cks20/sample_discrete_laplace.tex)
uses the positive normalization `(exp(1/s)-1)/(exp(1/s)+1)` instead. The executable
sampler does not evaluate the erroneous comment as a PMF. Record this as a
normalization-sign discrepancy requiring proof/documentation reconciliation,
not a demonstrated privacy attack. No upstream code was edited or issue posted.

Live GitHub API metadata on November17 reports issue
[#2957](https://github.com/opendp/opendp/issues/2957) closed November15, and
[#2958](https://github.com/opendp/opendp/issues/2958) open. Cached web snippets can
show older states; the machine record retains the API timestamps. Closure alone
does not establish that a fix is in the October pinned binary. The selected
normal integer scales and dyadic maps do not exercise the reported subnormal
arithmetic examples; no blanket absence-of-impact claim follows.

The proof-sign discrepancy, inherited proof `contrib` status and these
path-specific arithmetic questions prevent independent full-vetting approval.
Map checks and positive utility results cannot waive them.

## Dependencies, threat model and next gate

Pinned installed versions were OpenDP0.16.0, Deprecated3.0.1 and wrapt2.5.2.
Their measured installed file totals were236,964,419,144,500 and686,604 bytes
respectively, excluding complete interpreter/system-image closure. These are
constructor dependencies, not hidden zero-cost serving artifacts. The six-call
API exercise took0.34s locally; this is not a performance benchmark.

Only `contrib` was explicitly enabled; `idealized-numerics` was not requested.
OpenDP documents [incomplete vetting and side-channel limitations](https://docs.opendp.org/en/stable/api/user-guide/limitations.html).
Trusted-host timing/cache/memory/log/entropy assumptions, an isolated real-data
ingest boundary, all metadata/calibration/release channels, full dependency
closure and the independent weighted-sum proof remain open. No user-level
privacy or production hardening is claimed.

The review is complete within its bounded source/API scope. Before any real
experiment, resolve the proof/vetting findings and deployment/accounting scope,
and run a separate prospective utility check using the actual integer mechanism
on fresh invented inputs. Do not treat the earlier float simulator's utility
as validation of this discrete implementation. No real private release is
approved, and all completed evaluations and API attempts remain closed.
