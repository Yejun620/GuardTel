# Weighted-sum implementation review — complete, release gate open

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**All six pinned native-integer API checks passed on the fixed invented input.**
The weighted-sum path used the intended grouped sensitivities, exact scales and
library budget maps. This completes the bounded implementation review following
the positive [point comparison](../23_point_comparison/README.md). It does not
certify the component or approve real-data construction/private deployment.

Read the [review and open findings](REVIEW.md), [pre-invocation protocol](PROTOCOL.md),
[source binding](data/source_binding.json), byte-identical [API receipt](results/api_smoke.json)
and [verification](verification.md). Review sources/parameters were committed at
`1f72c7b13fbb86c53ba6af3d901892577119c7d0` before any API invocation.

## What passed

| Native vector | Grouped L1 sensitivity | Full scale / library epsilon | Split scale / library epsilon |
| --- | ---: | ---: | ---: |
| Counts | 2 | 2 / 1 | 4 / 0.5 |
| Incoming-byte sums | 2,097,150 | 4,194,300 / 0.5 | 8,388,600 / 0.25 |
| Duration sums | 33,554,430 | 67,108,860 / 0.5 | 134,217,720 / 0.25 |

Each invocation returned 4,352 signed-i64 coordinates. Output hashes and durable
pre-call markers preserve the six attempts. No noise seed was supplied and no
utility score or favorable draw was selected. No real records were accessed.
Five no-library contract tests passed; CI does not invoke the sampler.

The review inspected the pinned integer-to-big-integer path, exact scale
conversion, rational privacy map, CKS sampler and saturating i64 conversion.
Eleven prior source/proof/build fingerprints matched, and three additional
scale/cast source paths were retrieved from the same immutable commit. The
installed library binary matched the prior verified fingerprint.

## What remains unresolved

- The tagged distribution comment and one privacy-map proof write a geometric
  normalization factor with a negative sign at positive scale. The sampler
  proof uses the positive form. This is a documentation/proof-review discrepancy;
  it is not evidence from these checks of a sampling privacy violation.
- `contrib` vetting remains incomplete. Source/binary fingerprints and six map
  checks are not an independent security proof, entropy audit or build attestation.
- The central trusted-host model, timing/cache exposure, full OS/dependency
  closure, encoder/histogram sensitivity obligations and complete release-channel
  accounting remain separate requirements. OpenDP documents these general
  [vetting and side-channel limits](https://docs.opendp.org/en/stable/api/user-guide/limitations.html).
- The successful utility study used seeded float simulation. This API smoke
  does not establish utility under the actual discrete implementation.

Keep all scored studies and this API attempt closed. The next evidence should
be a separately frozen **discrete-noise utility check on fresh invented inputs**,
with a fixed invocation count and stored draws, while resolving the documented
proof/vetting and deployment gates. No real evaluation or private release starts
as part of this review.
