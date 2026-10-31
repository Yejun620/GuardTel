# PrvTel native-core reference queue — 2026-10-31

Yejun requested seven reference runs and explicitly included five conditional extras. All twelve are registered as a single sequential queue after the existing v2 queue. This document describes reservations, not completed training.

## Execution order

| Order | Job | Input rows | Epochs | Seed | Prerequisite |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | Native-core nonprivate smoke | 2,048 | 2 | 42 | All v2 jobs complete |
| 2 | Nonprivate reference | 20,000 | 200 | 42 | Smoke passes |
| 3 | Nonprivate repeat | 20,000 | 200 | 43 | Previous job passes |
| 4 | Nonprivate repeat | 20,000 | 200 | 44 | Previous job passes |
| 5 | Native-input DP ε=2 reference | 20,000 | 200 | 42 | Reviewed native preprocessing input exists and passes its contract |
| 6 | Native-input DP ε=2 repeat | 20,000 | 200 | 43 | Same reviewed input as seed42 |
| 7 | Native-input DP ε=2 repeat | 20,000 | 200 | 44 | Same reviewed input as seed42 |
| 8 | Extra: 100k scaling | 100,000 | 200 | 42 | Prior required jobs pass; existing 100k file hash matches |
| 9 | Extra: complete-archive scaling | 2,390,275 | 200 | 42 | Raw archive provenance/hash, CPU extraction and row count pass |
| 10 | Extra: no correlation penalties | 20,000 | 200 | 42 | Original loss hash and runtime ablation checks pass |
| 11 | Extra: native-input DP ε=5 | 20,000 | 200 | 42 | Separate reviewed ε=5 input exists |
| 12 | Extra: native-input DP ε=10 | 20,000 | 200 | 42 | Separate reviewed ε=10 input exists |

The queue pauses at an unmet prerequisite; later jobs do not bypass it. In particular, the native-DP input is **not prepared yet**, so completion of all twelve is conditional on resolving that preprocessing work. A failed job stops the queue. No existing output is overwritten and no failed run is retried automatically.

The complete-archive run can be much longer than the 20k runs. The queue does not reserve a completion date. Each job generates 20,000 synthetic rows; 100k/full refers to training size.

## Reference profile and limits

- Pinned upstream: `87750339670b63a9568036fdc607df623b47bf71`.
- Current input: NF-UNSW-NB15-v2, eight selected fields. This is an adaptation, **not the paper's identical NF-IoT dataset/schema or a claim to reproduce its published numbers**.
- Native `VAE_corr` encoder, decoder, model loss and training/generation code are called through the existing local engine. Its floating embedding inversion and current data adapter remain in use. Word2Vec and transforms are fitted only to the declared input.
- Hidden dimension 512 and latent dimension 32 follow the pinned `examples/nfiot_config.json`. The 200 epochs and learning rate 0.0005 follow Table 5 of the [paper](https://www.usenix.org/system/files/nsdi26-zhou-yajie.pdf). That example's learning rate is 0.005; this queue deliberately records a combined reference profile rather than calling it an unchanged example invocation.
- Batch size 128 is a single-server resource adaptation. Ordinary VAE optimization is used; the privacy noise belongs in preprocessing, not DP-SGD.
- Correlation ablation changes exactly the two loss coefficients multiplying the native continuous/categorical correlation penalties to zero **inside that one child process**. The covariance regularizer and on-disk upstream code remain unchanged.

## Native-DP input gate

Expected manifests are:

```
runs/prvtel_native_inputs/epsilon2_20k/manifest.json
runs/prvtel_native_inputs/epsilon5_20k/manifest.json
runs/prvtel_native_inputs/epsilon10_20k/manifest.json
```

The current native preprocessing audit has unresolved findings about mechanism randomness, observed domains/metadata/binning, sensitivity and budget composition. Adding epochs cannot resolve these. A future preprocessing implementation and review must produce real sanitized CSVs and matching manifests; this queue does not fabricate them or accept grouped v1/v2 artifacts in their place.

The manifest contract requires `state: completed`, mechanism `native_prvtel_privbayes_reviewed_v1`, exact rows/columns/raw-reference hash/epsilon, finite nonnegative named `epsilon_allocations` summing to that epsilon, reviewed source file hashes, and the sanitized CSV name/hash. It also requires all of these review checks to be true:

```
budget_composition, fresh_mechanism_rng, domains_accounted,
metadata_accounted, binning_accounted, original_schema_preserved,
no_unaccounted_raw_state, no_raw_oracle_release_selection
```

The CSV header, actual row count and finite numeric values are verified before training. Source/artifact drift is rejected. Seeds42/43/44 reuse one fixed ε=2 sanitized table; changing optimization seed does not add another preprocessing release. Separate ε=5/10 preprocessing releases require their own accounting. These engineering gates are not an independent DP proof; summaries retain `privacy_guarantee_claimed: false` and do not assert a certified global budget.

DP training runs install the existing raw-read boundary before importing the GPU engine. Parent-process raw-oracle development metrics are stored under the queue's `private/` directory and are not a DP-safe public release. The engine's own diagnostics on sanitized input are labeled separately. The five existing development queries are used for comparisons; final queries remain frozen and unused. Three-seed mean and sample standard deviation are written automatically after each complete seed group.

## Detached execution and monitoring

- tmux session: `cse310-prvtel-native-reference`.
- Frozen plan: `configs/nf_unsw_nb15_v2/native_reference_queue_v1/plan.json`.
- Queue status/results: `runs/nf_unsw_nb15_v2/native_reference_queue_2026-10-31/`.
- Main log: the same path with `.tmux.log` appended.
- Dependency: `privacy_v2_plan_2026-10-31/status.json` must report `completed`; a failed predecessor holds the new queue for diagnosis.
- At most one CSE310 GPU child from this queue. It waits for at least 2,048 MiB free and sets a 1 GiB PyTorch allocator cap; CUDA context/runtime memory is additional. The first smoke measures actual per-process memory. Waiting for v2 or DP input uses no CUDA context.
- GPU Monitor contains this queue and its twelve jobs. It reads new queue configuration without a UI restart. Each child writes live epoch progress and sampled GPU memory.
- Closing the local computer or disconnecting SSH does not stop the detached tmux session. A server reboot is not covered by tmux persistence.

## Validation at registration

Six CPU tests passed: missing/unreviewed native inputs remain gated, current variants are rejected, budget/review checks and artifact/source drift are enforced, and the runtime ablation is finite and leaves upstream files unchanged. Nonprivate validation-only execution passed without starting training. Frozen-file checks passed for both the new plan and the running v2 plan.
