# Step 3: shared-input generator and hybrid count adapters

November 5, 2026. **Implemented and synthetic-tested.** No real records loaded,
queries scored, or models fit on telemetry. The full experiment is still draft.

Code: [generator_adapters.py](../../../generator_adapters.py), integrated through the
existing `count_adapters.answer/save/load` interface. Reproducible synthetic
integration entry point: [generator_smoke.py](../../../tools/generator_smoke.py).

## Two comparison questions, kept distinct

**Shared-release compression control:** measure one full-grid count vector at
the chosen total epsilon, then compare representations of that same information.

1. `common_input(measured, encoding=...)` checks the full-grid strategy and
   public encoding, simplex-corrects to public N, and retains its source ledger.
2. Flat answers directly from the corrected release.
3. `fit_generator(source, ...)` samples training rows only from that corrected
   distribution. It never accepts raw telemetry or an oracle.
4. `fit_hybrid(source, generator, development_queries, byte_cap=...)` derives
   all candidate summaries from the same corrected release.
5. Optional `fit_pgm_shared(measured, source)` estimates a PGM from the exact
   same original noisy full-grid measurement. It is a full-grid inference
   control, not the low-dimensional Private-PGM strategy comparison.

Every state records the original noisy-measurement digest, corrected-input
digest, public domain/N/encoding and source privacy ledger. The measurement
digest matters: different signed noisy vectors can produce the same simplex
projection. Matching only corrected counts would not establish identical inputs.
Digests are provenance checks, not proof that a caller used a valid DP mechanism.

**Measurement-strategy comparison:** the earlier independent marginal-route /
Private-PGM adapters measure low-dimensional vectors with a separately complete
budget. They are different private strategies from full-grid measurement.
Compare their matched total privacy/storage resources and supported queries;
do not label those measurements identical to the shared full-grid input.
The future runner must explicitly record which comparison axis each row uses.

## Generator implementation and deviations

The training adapter checks the pinned, clean upstream PrvTel revision
`87750339670b63a9568036fdc607df623b47bf71` and reuses its `VAE_corr.Encoder`
and categorical `Decoder` classes on CPU. All four fields are categorical bin
codes, with one-hot training inputs. The explicit adapted objective is summed
categorical cross entropy plus beta-weighted diagonal-Gaussian KL.

This is a **categorical VAE using upstream architecture**, not reproduction of
published PrvTel: no PrivBayes path, GMM/port embeddings, continuous covariance
head or original correlation loss is used. Do not attribute these new adapter
results to the full PrvTel method or silently substitute this for that baseline.
Adding an original continuous/correlation baseline would require a separately
specified adapter and fair encoding/input comparison before protocol freeze.

Default, untuned adapter settings are hidden width16, latent4, 20 epochs,
2,048 sampled private-input rows, batch256, learning rate0.0005, beta0.01.
These are implementation defaults, **not a frozen search grid or selected
configuration**. Torch CPU randomness is locally seeded and restored. The
training sample, encoder and optimizer are not serving dependencies.

Serving uses the retained decoder in **NumPy only**, without Torch, PrvTel or
the upstream checkout. A fixed public seed generates transient latent draws;
per-field categorical probabilities are combined conditionally and averaged
across those draws, then scaled by public N. This integrates categorical
sampling variance conditional on the latent draws; latent Monte Carlo error
and model approximation remain. No generated-row cache is persisted. Empty
conditions return public N; empty memberships return zero.

## Hybrid selection and routing

Public candidates are all proper 1D/2D/3D projections of the corrected input.
Policies: a seeded uniform permutation, or development-only private-input /
generator discrepancy divided by complete serialized marginal overhead.
Discrepancy is a heuristic, not observed original-data error or guaranteed
utility improvement. The selector accepts no oracle argument.

Only queries tagged development **and** belonging to the recorded development
field-family partition are accepted. Relabeling a held-out family does not
bypass this check. All selection references are postprocessing of the private
input; public final definitions or final answers are not used for selection.

Candidate acceptance measures the actual compressed state plus JSON metadata
for each trial. Generator-plus-hybrid metadata exceeding the cap fails before
saving. At serving time choose one smallest covering retained summary (lexical
tie-break); otherwise use the generator. Never add overlapping summary counts.
The generator-only archive returns its complete byte size; enforcing global
per-cap eligibility for every arm remains step-4 runner work.

## Serving archive and privacy ledger

Exactly `state.npz` plus `metadata.json`, both fully counted. Numerical NPZ arrays
are loaded with `allow_pickle=False`. Metadata contains explicit decoder field
order, architecture/version/source pin, category domain, full caller-supplied
encoding, public N, training/serving settings, routing/selection policy, source
fingerprints, privacy ledger and state checksum. Hybrid arrays include selected
corrected count summaries. Decoder-only arrays omit the unused continuous head,
encoder, optimizer, training samples and original input-release vectors.

Explicit field order is essential: a fresh-process test found that JSON key
sorting otherwise reorders decoder heads. Format version2 stores and restores
that order; NumPy output is also checked against the actual upstream Torch
decoder on identical latent inputs. Source fingerprint/encoding substitution,
checksum, unexpected arrays, architecture and cap checks reject mismatches.

For a valid initial Laplace count measurement with fixed public N and replacement
sensitivity2, scale=2/epsilon_total. Flat, generator, hybrid and shared-input PGM
are downstream postprocessing and each records **additional epsilon0**. Model
and summary do not each spend the original epsilon again. Joint postprocessing
of one valid release does not create a new measurement budget, although each
retention option's storage is counted separately in the experiment.

This does not establish deployed DP: the source uses seeded research noise,
there are offline diagnostics, and no end-to-end privacy audit is complete.
Independent strategies/seeds/new record accesses require their own accounting;
record privacy is not user/IP privacy. Public postprocessing seeds alone are
not the privacy problem; the initial release/accounting and publication scope
must be valid. No new privacy split or raw-data summary was introduced here.

## Reproduce and verification

Create a new environment from `requirements-count-comparison-lock.txt`, which
includes the original 34-package research lock and separate 14-package MBI lock.
Their overlapping pins agree; **43 packages** installed and passed dependency
checking. Neither old environment or lock was modified. The new combined env
is tested only on the existing macOS arm64 / CPython3.13.9 CPU host.

```bash
uv venv --python 3.13.9 /tmp/new-count-comparison-env
uv pip install --python /tmp/new-count-comparison-env/bin/python -r research/requirements-count-comparison-lock.txt
/tmp/new-count-comparison-env/bin/python -m research.smoke --tests --runtime-imports
/tmp/new-count-comparison-env/bin/python -m research.generator_smoke --out /tmp/new-generator-smoke
```

The upstream architecture constructs an unused zero-width continuous head and
emits a PyTorch zero-element initialization warning; it is not retained or used.

All **91 selected tests passed**, including eight new generator/hybrid tests,
original runtime imports and 47 frozen dependency checks. Tests verify seeded
training/global RNG restoration, ledger identity, NumPy/Torch equivalence,
summary/fallback routing, exact byte accounting, cap failure, later-family
rejection, checksums and fresh-process serving with Torch/PrvTel imports blocked.
The PGM-control test also rejects a different noisy vector even if its corrected
projection is identical.

A separate **invented 48-record fixture** on the real public 8,568-cell domain
produced these complete serving sizes (illustration only, no real-data utility
or general storage claim): flat3,273B, generator9,910B, hybrid16,331B under16KiB,
and full-grid PGM control121,020B. All four share the exact measurement/input
fingerprints and ledger epsilon2, downstream0. The PGM control is legitimately
over the smaller proposed caps; do not prune caches or change its label to make
it fit after scoring. Saved models/results are temporary under
`/tmp/guardtel-generator-audit/synthetic-arms-final/`, outside Git.

Next is step4: executable cap/runtime/seed/selection rules and sealed later-split
access. Then step5 freezes the full plan, followed by authorized development,
validation selection and one final pass. No real-data training or scoring was
performed in step3; all earlier evaluations and source artifacts remain intact.
