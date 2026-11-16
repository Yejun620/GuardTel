# COUNT mechanism and retained-state review

Completed November 16, 2026 on `codex/bilol-guardtel-calibration`.
**Step 2 review is complete; the private-release gate has not passed.** No real
traffic, second-source records, old oracle labels or scored evaluations were
opened. No model was trained and no private accuracy comparison was performed.

## Decision

Use **OpenDP 0.16.0's integer-vector geometric mechanism as a provisional
integration candidate**, replacing the seeded float simulator only in future
separately reviewed development. We installed a hash-pinned wheel in an isolated
temporary environment and exercised the full 4,352-coordinate API on invented
input. Its library privacy map returned epsilon 1 and 0.5 at L1 sensitivity 2.
That verifies API/configuration compatibility, not independent privacy proof.

The component requires `contrib`; OpenDP's documentation says this denotes an
incomplete component-vetting process. Source proof documents and library-level
audits do not turn our integration into a fully vetted private system. We do
not enable idealized numerics or promote the current pipeline to production.
See [OpenDP's limitations](https://docs.opendp.org/en/stable/api/user-guide/limitations.html).

## What we resolved in code

| Review finding | New review-stage contract | Remaining limit |
| --- | --- | --- |
| Malformed records were rejected by the synthetic prototype | One input position maps to one public eight-field bounded tuple; invalid/missing fields become zero | Full CSV parser/source binding still unbuilt; encoded answers can differ from original raw semantics |
| Confidence depended on a float logarithm and heuristic arithmetic guard | Conservative integer radii **38 / 76**, integer interval sums and exact rational acceptance | Wider than the old 24.95 / 49.89 radii; no new coverage comparison was run |
| A serving bundle could accidentally retain raw metadata | Strict COUNT-only metadata allowlist and full signed-integer support | A shape validator cannot prove that its input counts were privatized |
| The noise source was ordinary seeded inverse-CDF simulation | Pinned OpenDP geometric API exercised without a supplied seed | `contrib`, trusted-host assumptions, build/entropy assurance and whole-pipeline review remain conditions |

The new code is [count_privacy_contract.py](../../../src/guardtel/count_privacy_contract.py).
It performs no sampling, source reading or private release. The separate
[public smoke command](../../../scripts/review_count_mechanism.py) generates
its own invented input; it has no dataset/model input option. Neither replaces
the old prototype or changes its results.

## Evidence and scope

- [Sampler source/build/proof review](SAMPLER_REVIEW.md)
- [Whole retained-state and output-channel inventory](RETAINED_STATE_REVIEW.md)
- [Pinned source identities, wheel hashes and issue triage](data/source_review.json)
- [Actual OpenDP public smoke results](results/opendp_public_smoke.json)
- [Platform-specific review dependency lock](dependencies/requirements-macos-arm64-review.txt)
- [Contract tests](../../../tests/test_count_privacy_contract.py)
- [Verification and next action](verification.md)

We reviewed Google DP's secure-noise building blocks as an alternative; they
still require application-level contribution/budget control and a separate
integration. They were not installed or benchmarked here. This is a scoped
candidate selection, not a ranking of libraries or a certification claim.

## What remains

The next data task is **full NF-ToN-IoT-v2 acquisition and validation** under
ignored storage. Public source acquisition does not require calling our
pipeline private. Before any protected-data release or scientific comparison,
resolve the component/known-issue and threat-model conditions, implement the
archive's own sanitized generator/summary, complete accounting and process
boundaries, then freeze queries, costs and success criteria separately.

All previous studies remain closed and byte-identical. The earlier synthetic
coverage numbers are historical diagnostics, not validation of this new discrete
path. SUM/MEAN and a full matched privacy/storage comparison remain future work.
