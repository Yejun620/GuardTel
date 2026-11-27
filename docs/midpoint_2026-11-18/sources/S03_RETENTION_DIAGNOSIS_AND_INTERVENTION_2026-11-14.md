# Retention diagnosis and controlled intervention — November 14

## Status

Stage analysis, model-free baselines and the paired GPU continuation are complete.
The fixed semantic-loss continuation did not recover any additional calibration
positive groups; the declared criterion failed and seed43/44 repeats were skipped.
This document preserves that experiment. The later frozen output-head and
conditional-byte results are in [the November 15 report](FROZEN_OUTPUT_HEADS_RESULTS_2026-11-15.md).

The entire track is **non-private, development-only**, using the archive that
trained the original models. No final query suite was read or scored.

## 1. Where support is lost

Same previously exposed v2 assessment: 25 positive predicate groups, with 49
COUNT and 49 SUM requests. Each existing model generated three fresh 20k-row
draws. Counts below measure finite-sample absence, not zero true probability.

| Training seed | Codec roundtrip absent /25 | Posterior-mean reconstruction absent /25 | Fresh 60k absent /25 | Of fresh absences: category / byte interval |
|---|---:|---:|---:|---:|
| 42 | 0 | 22 | 18 | 17 / 1 |
| 43 | 0 | 20 | 14 | 13 / 1 |
| 44 | 0 | 22 | 14 | 13 / 1 |

Raw and codec-roundtrip source ports, destination ports and protocols match
row-for-row at **100%** for all three models. Codec COUNT has 0 unsafe results
out of 49, but codec SUM has 2/49, so numeric transformation loss still exists.
Fresh COUNT/SUM unsafe requests are 21/21, 17/19 and 15/16 for seeds42/43/44.

Classification of an absent positive predicate first removes its IN_BYTES
filter: if the protocol/port context itself has no generated rows, the absence
is categorized as context loss; otherwise it is a missing byte interval. Most
observed absences are context losses after the learned model, rather than codec
token errors. This does not identify one exclusive architectural cause.

Posterior-mean reconstruction conditions on training rows and uses categorical
argmax. It is a diagnostic, not a generative accuracy upper bound. The generated
and reconstructed stages are nonlinear comparisons, not additive causal error shares.

Source inspection: native `VAE_corr.generate()` returns decoder means for the
continuous block, which includes semantic embeddings. Its unused noise branch
is not a learned conditional distribution. Covariance-network outputs receive
only a small L2 penalty in the implemented loss; they must not be advertised as
trained uncertainty. Mean embeddings followed by angular nearest-token decoding
are a plausible support-loss mechanism to investigate.

## 2. Genuine model-free serving controls

`NoModelProfile` loads only an allowlisted fixed generated table and compact
summary, or summary alone. It imports neither torch nor the learned generator.
Every retained file and metadata byte is charged. Separate processes executed
all 98 primary requests with raw/model/evaluator reads denied; 13 integrity and
boundary contracts passed.

| Fixed-source profile | Retained bytes | Answers /98 | Unsafe answers |
|---|---:|---:|---:|
| Compact summary only | 1,790 | 4 | 0 |
| Saved seed42 generated 20k table + summary | 564,851 | 98 | 40 |
| Saved three-training-seed 60k table + summary | 1,735,435 | 98 | 29 |
| Existing full model prototype, fixed route | 43,702,612 | 98 | 39 |

The 60k profile concatenates separate models' saved outputs, so its gain cannot
be attributed solely to sample count. Smaller profiles leave budget unused.
These are development fixed-source controls, not an optimized same-budget
frontier or a statistically established dominance result. Existing model plus
summary inference-file payload alone is 42,859,661 bytes before extra profile
metadata; changing that representation is a separate comparison.
The diagnostic archive has only 20k rows, while model/ANN costs are largely
fixed. This comparison does not establish a storage crossover or model value
for million-row archives; larger-scale controls remain necessary.

## 3. One controlled learning intervention

Hypothesis: an explicit semantic reconstruction objective can reduce category
support loss without changing the eight-column inference schema or adding a
query-time raw lookup. The objective is **standard prototype cross entropy**;
its use here is an experiment, not an established novel algorithm.

Each native checkpoint is continued with two arms:

- `native_control`: original implemented PrvTel loss, plus zero times auxiliary CE.
- `semantic_ce`: the same original loss plus **0.1 × mean(destination-port CE, protocol CE)**.

Both arms compute the same auxiliary graph from the same stochastic decoder
reconstruction inside the upstream native loss. It adds no extra latent draw.
Data order, seeds, optimizer reset, learning rate, beta, batch size and checkpoint
rule are matched. The source checkpoint hash is recorded for each job.

| Setting | Fixed value |
|---|---|
| Additional epochs | 30 |
| Learning rate / optimizer | 0.0001 / fresh Adam |
| Beta / batch size | 0.01 / 128 |
| Auxiliary coefficient / temperature | 0.1 / 0.1 |
| Checkpoint | Fixed last epoch |
| GPU execution | One training job at a time |
| PyTorch allocator cap | 1 GiB; CUDA context/library memory is additional |
| Evaluation | Three fresh 20k-row draws, generation seeds94001/94002/94003 |

The semantic targets are training-row labels. Predicted standardized embeddings
are inverted with the existing scaler, normalized in raw-vector coordinates,
then compared to **all deployed ANN prototypes** as negatives: 20,992 port
tokens and 92 protocols in seed42. This matches angular inference geometry;
cosine in standardized coordinates would be incorrect. Inference remains the
native model plus the unchanged ANN. Training codebooks/labels are not serving inputs.

The continued artifacts retain their original config byte-for-byte and add
`continuation.json` with the actual added schedule and a checksum manifest.
`PrvTelGenerator` preserves the original team manifest pin by default; an
explicit trusted `expected_manifest_sha256` loads a local experimental bundle.
For later reuse, the caller supplies a pin recorded by the trusted local
training run. The supervisor records its loaded hash in the run index; training
also records the manifest hash in final_status.json. A self-declared bundle
checksum is not third-party authenticity.

## 4. Automatic repeat decision

Seed42 runs first. Only **calibration** results decide whether to launch the
paired seed43 and seed44 continuations:

1. Missing positive predicate groups decrease by at least `ceil(0.10 × positive groups)`.
2. Mean normalized absolute COUNT error does not worsen by more than 5%.
3. Mean normalized absolute SUM error does not worsen by more than 5%.

Assessment results are reported but do not select repeats. Failure to pass
records an explicit skip; it does not silently relax the criterion. Each later
pair begins from its matching independently trained native seed checkpoint.
Continuation and generation seeds are separate from original training seeds.

## Live files and commands

Tmux session: `guardtel-semantic-nov14`. The experiment and a final-report watcher
survive local disconnection. The GPU Monitor queue registry includes the new chain.

```bash
cd ~/CSE310-yejun
tmux attach -t guardtel-semantic-nov14
# Detach without stopping: Ctrl+B, then D.

tail -f runs/semantic_ce_2026-11-14_logs/queue.log
cat runs/semantic_ce_2026-11-14/index.json
cat runs/semantic_ce_2026-11-14/seed42_native_control/progress.json
```

Final readable report is automatically written to
`runs/semantic_ce_2026-11-14/report.md` after completion or failure. Per-job
`metrics.json`, `training_protocol.json`, `final_status.json`, `evaluation.json`
and `artifact/` preserve the comparisons. Full stage and baseline results are
under `runs/retention_diagnosis_2026-11-14/` and stay out of Git.

Completed aggregate results: [stage audit](results/retention_stage_audit_2026-11-14.json),
[fixed-source controls](results/retention_profile_baselines_2026-11-14.json).

Regardless of the learning outcome, the next evaluation must compare model
value with these smaller controls. A final independent workload and demo are
still required; this development sequence does not establish final performance.
