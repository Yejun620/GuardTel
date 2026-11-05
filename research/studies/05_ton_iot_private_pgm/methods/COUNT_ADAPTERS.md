# Count-only comparison adapters: initial integration

November 5, 2026. **Synthetic-tested prototypes; no real-traffic benchmark.**

Code: [count_adapters.py](../../../count_adapters.py).
Public encoding: [nf_ton_iot.py](../../../nf_ton_iot.py).
Tests: [test_retention_count_adapters.py](../../../../tests/test_retention_count_adapters.py).

## Implemented arms

1. **Flat:** one noisy full-domain count vector, simplex correction to public N.
2. **Marginal route:** independently simplex-corrected marginal vectors, choosing
   a single covering table by public cell count/lexical tie-break. Unsupported
   cross-clique conditions return None; they are never scored as zero.
3. **Private-PGM:** actual pinned MBI UAM inference from those same noisy
   marginal vectors, with their real noise standard deviations. The PGM adapter
   accepts measurements, not records. Fitting it cannot make another raw query.

The flat arm measures a different strategy with its own complete budget. Route
and PGM share precisely the same measurements when comparing inference.
`measure()` implements public-weighted count-only Laplace vectors: each table
has replacement sensitivity 2, scale 2/epsilon_i, and stddev sqrt(2)*scale.
It checks public N, finite positive budgets, public categorical domains and
weights summing to one, and records an ideal accounting ledger. Fixed seeds
are experimental; these are not jointly publishable certified-DP alternatives.

Query interface: `answer(state, {field: [allowed_category_codes], ...})`, a
conjunction of membership predicates. Duplicates do not double count; empty
membership is zero; unknown fields/out-of-domain values fail. Empty conditions
return the explicitly public N. No numeric SUM or partial-bin reconstruction.
The real-workload compiler must map semantic filters to complete public bins.

## Explicit retained format

`save(state, new_directory, encoding=...)` writes exactly:

- `state.npz`: numeric arrays only, read with `allow_pickle=False`.
- `metadata.json`: format version, method, full domain, public N, caller-supplied
  decoding/encoding metadata, clique lists, state checksum and PGM source pin.

PGM archives include **both potentials and the fitted marginal cache** because
the fitted object's measured projections use the cache, while unmeasured
projections can use potentials. Dropping either silently could change answers.
Neither original rows nor noisy measurement vectors are retained in PGM output.
The route/flat arms retain only their corrected serving tables.

The numerical format is explicit and schema-versioned; serving still requires
the separately pinned MBI runtime for graphical inference. Only the direct
Git-pin install of MBI 2.0.0 at
`501b613142644e68eb2f80193dc034ea2d84045c` is accepted by PGM adapters.
Version 1 excludes structural-constraint models and nonfinite potential arrays.
This is a tested format for this pinned runtime, not a promise of future-library
compatibility, general hostile-file hardening or schema-migration support.

The returned retained byte count includes **both complete files**, including
NPZ headers/compression and JSON decoding metadata. Caller-supplied encoding
must be complete: use `serving_encoding()` for the proposed ToN-IoT encoding,
and record future routing/calibration state too. Omitting required dictionaries
would make a later byte comparison invalid. Shared package binaries are runtime
dependencies, not hidden per-archive models. The draft caps are not enforced by
an experiment runner yet; over-cap eligibility checks are still required.

## Validation

```bash
/tmp/guardtel-pgm-audit/locked-venv/bin/python -m unittest discover -s tests -p test_retention_count_adapters.py -v
/tmp/guardtel-pgm-audit/locked-venv/bin/python -m research.smoke --tests
```

For a portable environment setup, follow [PGM_FEASIBILITY.md](PGM_FEASIBILITY.md).

Six new tests cover public boundaries, clipping/exact integer parsing, invalid
input rejection, replacement sensitivity, budget ledger, deterministic seeded
noise, supported/unsupported predicates, exact file accounting, overwrite and
checksum rejection, and same-input PGM fitting. A **fresh subprocess** reconstructs
the explicit PGM archive and reproduces measured and cross-clique queries with
no measurement/source rows available to the subprocess.

All **67 selected tests passed** in the separate MBI environment. The original
research environment ran the same 67 with **66 passed and one MBI-only skip**;
its original runtime imports and all 47 frozen dependency hashes passed.

Additional synthetic four-binary-field integration evidence and saved prototype
archives are under `/tmp/guardtel-pgm-adapters-audit/synthetic-serving/`.
They demonstrate the supported-query distinction and round trips, not
comparative telemetry accuracy or a novel mechanism. The later
[development-loader step](../data/DEVELOPMENT_LOADER.md) validated and encoded only
rows `[0,50000)`, without profiling, fitting or scoring; no later block was parsed.

## Still required before a benchmark

- Development loading is now implemented and validated. The later experiment
  runner must still seal final-block access; this API exposes development only.
- The [new workload manifest/compiler](../protocols/TON_WORKLOAD.md) is now implemented,
  with disjoint constrained-field families and all four-field queries final-only.
  Integrating its eligibility/unsupported statuses into the runner remains open.
- Generator/hybrid/common-full-grid controls are now implemented and tested;
  see [GENERATOR_ADAPTERS.md](GENERATOR_ADAPTERS.md) for ledger and label limits.
- Cap eligibility, bounded optimization settings, structured run manifests,
  development/validation selection and a new frozen final protocol.

The old scored CIDDS archives and team final suite remain closed. This stage
does not establish the real-data comparison's readiness to freeze or score.
