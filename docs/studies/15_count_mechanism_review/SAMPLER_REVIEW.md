# Sampler, precision and encoding review

Review date: November 16, 2026. Selected source tag `v0.16.0`, immutable commit
`813ce5fa6efbeeda93e775aa7880e1a91207cfc9`. Exact file hashes/links are in the
[source evidence](data/source_review.json). No upstream code was copied into
the project or modified; prior project scientific source was not changed.

## Candidate and alternatives

| Option | Assessment for this COUNT path |
| --- | --- |
| Existing `random.Random` plus float inverse CDF | Keep only as the public synthetic diagnostic; do not use for private measurement |
| OpenDP 0.16.0 geometric, signed i64 vector, no bounds argument | Provisional integration candidate: fixed-domain vector, exact rational/integer sampling path, inspectable privacy map and tagged proof documents; `contrib` review remains incomplete |
| Google DP building-block noise | Credible alternative with secure-noise design; different integration/toolchain and caller-owned contribution/accounting responsibilities; no local runtime test performed |

OpenDP's [additive-noise documentation](https://docs.opendp.org/en/stable/api/user-guide/measurements/additive-noise-mechanisms.html)
describes integer geometric support and vector L1 input. Its
[limitations](https://docs.opendp.org/en/stable/api/user-guide/limitations.html)
distinguish incomplete vetting, idealized arithmetic and side channels. We use
`contrib` only, with fixed positive dyadic scales; no `idealized-numerics`
opt-in is requested. Google documents
[secure noise](https://github.com/google/differential-privacy/blob/main/common_docs/Secure_Noise_Generation.pdf)
and its [trusted-host attack model](https://github.com/google/differential-privacy/blob/main/common_docs/attack_model.md).

## OpenDP source path and actual smoke

The reviewed `make_geometric(..., bounds=None)` dispatches to discrete Laplace.
The integer path converts inputs to big integers, samples using the rational
CKS construction, then saturates to signed i64 as postprocessing. It does not
wrap overflowing integers. Public counts 0..20,000 are inside that range;
saturation cannot increase distance from an in-range true coordinate.
We do not select the separate bounded near-constant-time implementation.

The source's default `use-openssl` feature uses `RAND_priv_bytes`; the downloaded
binary contains corresponding symbols. The wheel SHA matches PyPI metadata.
These are evidence for the intended build, **not a reproducible-build
attestation or proof of live entropy quality**. No noise seed is supplied,
recorded or offered as a CLI argument. Draw outputs are not used to select a
sampler, scale or method by accuracy.

Actual checks on one fixed invented histogram per allocation:

| Property | Count epsilon=1 | Count epsilon=0.5 |
| --- | ---: | ---: |
| Noise scale | 2 | 4 |
| Library map at vector L1 distance 2 | 1.0 | 0.5 |
| Library budget check | True | True |
| Signed integer output coordinates | 4,352 | 4,352 |
| Integer confidence radius | 38 | 76 |

These two draws exercise construction, invocation and manifest compatibility.
They do not statistically validate the distribution, prove DP or measure utility.
The script also checks the exact library version before sampling. The temporary
environment does not change the project's existing conda environments or CI
dependencies. The lock is for **macOS arm64 CPython 3.12 only**; another platform
needs its own wheel identities and review.

## Precision and known-issue assessment

The selected scales 2 and 4 and sensitivity 2 are exactly representable. The
tagged privacy map uses rational division before conservative float conversion;
the observed maps equal the intended allocations. This is preferable to assuming
that a float scale automatically matches a declared budget.

The pinned source includes proof documents marked `contrib`, with historical
as-of commits. Their presence does not attest the entire release or dependency
graph. We inspected the dispatch, integer conversion/saturation, sampling,
randomness and privacy-map paths. We did not conduct an independent full Rust/
OpenSSL/FFI security audit.

Official issues [#2957](https://github.com/opendp/opendp/issues/2957) and
[#2958](https://github.com/opendp/opendp/issues/2958) discuss directed-rounding
edge cases and a cast/documentation discrepancy. The reporters did not identify
a privacy violation in those reports. Our chosen ordinary-size integer path
does not deliberately exercise the reported subnormal float cases; this is a
scope assessment, not proof all reachable library/dependency behavior is safe.
Issue closure is not proof that every tagged binary includes a fix. A deployment
review must bind fixes, affected paths and exact binary/toolchain identities.

The unbounded sampler is not constant-time. The intended central threat model
requires trusted compute and no attacker access to timing, memory/cache, entropy
state, crash dumps or raw logs. We have not implemented an OS-isolated real-data
ingest worker. The public smoke provides no side-channel guarantee.

## Exact integer confidence contract

For a symmetric geometric variable with scale b, the two-sided integer tail is

`P(|Z| > R) = 2 exp(-(R+1)/b) / (1 + exp(-1/b)) <= 2 exp(-R/b)`.

For K=4,352 cells, choose integer m such that `2K / 2^m <= 1/60`, using rational
arithmetic. Since exp(-m)<=2^-m, setting R=b*m conservatively bounds simultaneous
failure by 1/60. Here m=19, so R=38 or 76. This deliberately loose derivation
avoids relying on a numerically rounded logarithm. It is an application of a
known distribution and union bound, not a new mechanism or theorem.

Cell lower/upper limits and the public-N complement bounds use Python integers.
The acceptance contract compares integer/rational values after multiplying by
two, matching the stabilized 50% tolerance without a float guard. An actual
output rounding rule must preserve the rational value or be incorporated into
the acceptance check; arbitrary rounded output is not automatically certified.
Malformed/inconsistent confidence regions cause abstention, aside from public
domain answers. No noisy point projection is used to recenter an interval.

The previous float simulator's radii and measured coverage do not carry over.
The new contract has not been scored on a new real or synthetic workload, and
no old outcome was used to retune an evaluation.

## Total recordwise encoding

The draft public caps follow the prior feasibility plan: ports 65,535, protocol
255, bytes 2^20-1, packet counts 2^16-1, duration 2^24-1 milliseconds. No cap or
domain was fitted to source values.

Each selected input position maps to one eight-field tuple. Integer values are
clipped. ASCII decimal/scientific strings up to 128 characters are parsed
exactly, floored and clipped. Missing, malformed, nonfinite, negative, boolean,
non-ASCII, overlength or unsupported typed fields map to zero; extra keys are
ignored. A malformed record maps to an all-zero tuple. No row is dropped and
no invalid/missing-count statistic is emitted. Replacing one position still
changes at most two COUNT cells, for L1 sensitivity 2.

This is a deterministic record-level contract, **not a complete CSV parser**.
Quoting, structural corruption, source row selection and input binding still
need a fixed ingest protocol. Public mapping changes the estimand for invalid,
fractional or clipped fields. Reference answers must use the same declared
encoding; original-versus-encoded errors cannot be hidden as an improvement.
Any mapping change must precede the future freeze and cannot use scored results.
