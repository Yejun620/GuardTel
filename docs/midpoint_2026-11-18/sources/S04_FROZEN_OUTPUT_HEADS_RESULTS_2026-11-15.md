# Frozen output heads, conditional bytes and compact inference

## Completed work

Three 30-epoch head-training phases completed on the school server in about
25.7 minutes. Training continued inside tmux after the local session ended.
The native model's weights were frozen and its source-model hash is unchanged.
The six-mode evaluation and storage/operator checks are now complete.

Training started under the November 14 run directory; evaluation was connected
and completed on November 15. The earlier waiting-for-evaluator state is resolved.
This is **non-private exploratory development evidence**, not final performance.

## Controlled comparisons

All modes use the original seed42 backbone. A shared feature cache contains
two posterior samples for every one of the 20,000 archive training rows. The
categorical heads learn destination-port/protocol probabilities. Two separate
IN_BYTES heads use identical initialization, architecture, order, loss and
epochs, with category inputs disabled or enabled. Byte training uses actual
training categories; headline inference always uses sampled categories.

Generation uses purpose-separated random streams so all modes share latent
draws and original numeric/GMM sampling. Changing category output changes only
destination port/protocol. The byte arms change only IN_BYTES. All 15 protected
field comparisons across generation seeds passed.

The observed destination vocabulary has 5,764 labels and protocol vocabulary92.
A restricted dense-lookup control isolates this vocabulary restriction from
the effect of learning a categorical output. The histogram baseline retains
joint category frequencies explicitly and keeps original numeric generation;
its counts are not claimed as a learned model result.

## Development results

Three fresh 20k-row draws per mode are pooled and scaled to the 20k archive.
Assessment contains25 positive predicate groups,49 COUNT and49 SUM requests.
Unsafe means smoothed q-error>2 (COUNT smoothing1; SUM smoothing1024 bytes).

| Output mode | Positive groups absent /25 | Unsafe COUNT /49 | Unsafe SUM /49 | Unsafe with summary-first /98 |
|---|---:|---:|---:|---:|
| Frozen native decoder + dense lookup | 18 | 21 | 22 | 40 |
| Same decoder, observed-DST vocabulary only | 18 | 21 | 22 | 40 |
| Learned categorical output | 2 | 13 | 15 | 25 |
| Categorical output + unconditioned byte head | 4 | 13 | 13 | 23 |
| Categorical output + conditioned byte head | 2 | 8 | 9 | 14 |
| Explicit retained-frequency sampling | 2 | 11 | 17 | 27 |

This suggests an output-representation bottleneck in this setup: restricting
the old lookup vocabulary alone does not recover support, while learned
categorical sampling does. The byte-conditioned arm also has fewer unsafe
queries than the matched unconditioned arm. These observations are not a
universal causal claim or a statistical significance result.

## A remaining SUM tradeoff prevents final adoption

Fewer unsafe relative-error queries does **not** imply improvement in every
metric. Mean archive-normalized absolute SUM error changes as follows:

| Mode | Mean normalized absolute SUM error |
|---|---:|
| Native dense | 0.023495 |
| Categorical | 0.025475 |
| Unconditioned byte | 0.025960 |
| Conditioned byte | 0.028393 |

The conditioned result is about **20.8% worse** than native on this assessment
metric, despite fewer large-q-error answers. Large TCP byte aggregates are
underestimated more strongly: for TCP flows with IN_BYTES in[16384,65536),
smoothed q-error increases from about2.12 to10.85. Macro query-count and total
traffic-volume objectives therefore need separate reporting.

Calibration shows lower COUNT and SUM normalized absolute errors for the
conditioned arm, while this assessment does not. Queries within one family
are correlated and coarse no-port controls overlap finer contexts. Do not
select a final model or tune from this assessment until it looks favorable.
No new final workload or independent training-seed validation is claimed.

## Storage and operator checks

| Retained profile | Bytes | Notes |
|---|---:|---|
| Historical full same-artifact prototype | 43,702,612 | Decoder/encoder/covariance, large ANN, table, policies and metadata |
| Compact native bundle | 9,515,209 | Decoder base/categorical/mean only, dense codebooks, transforms and histogram |
| Compact full-head bundle | 14,310,474 | All three learned heads and the same serving metadata/histogram included |
| Saved three-training-seed 60k table + summary | 1,735,435 | Fixed-row comparison,29 unsafe /98 in earlier development control |

Compact controls are charged their full physical artifact even when a selected
mode does not use every head/histogram. These are not budget-optimized profiles.
The small20k diagnostic archive does not establish a million-row crossover.

The native decoder's categorical logits and continuous means were bitwise
equal before/after removing encoder and unused covariance layers on4,096 fixed
latent samples. Dense versus ANN lookup on the same4,096 vectors differed in
4 source-port cases,0 destination-port cases and0 protocol cases. Thus this is
**not claimed as universally lossless ANN compression**. Source-port predicates
are absent from the present assessment, but future workloads must account for
the difference. Lookup timing was measured separately under current shared load;
there is no isolated end-to-end speedup claim.

Six-mode serving succeeded with reads from the original source/training
folders and evaluator filenames blocked. No encoder, raw rows or training
arrays are needed by `HeadGenerator`. Pickled transforms are accepted only
from the explicitly checksum-pinned trusted local artifact.

## Fresh inference and restart recovery

```bash
cd ~/CSE310-yejun
source ~/miniforge3/etc/profile.d/conda.sh
conda activate cse310
python scripts/sample_output_heads.py --rows 2000 --out runs/demo/conditioned_fresh.csv
```

This executes the learned model on CPU and creates fresh rows; it does not
replay the saved evaluation CSVs. Use a new output path; existing files are
protected. A separate2k-row smoke generation completed successfully.

The executed experiment is complete; there is no need to keep an idle worker
running. During work, tmux keeps server processes alive when the local PC or
SSH connection closes. If the server itself loses power, computation stops.
After the server restarts, the evaluation can reuse verified completed draws:

```bash
bash ~/CSE310-yejun/scripts/resume_output_heads.sh
```

That command starts a detached recovery worker. It reuses the completed three
head checkpoints, verifies cached draw checksums/settings and regenerates only
missing draws. A file lock prevents concurrent duplicate evaluation. Orphan
final CSV files without completed metadata are preserved for inspection;
incomplete temporary writes can be regenerated. Corrupted or incompatible
completed caches are rejected.
This is recovery after power returns, not computation while a server is off;
no system startup service or cron entry is installed.

Human report: `runs/frozen_output_heads_2026-11-14/report.md`.
Full machine report: `runs/frozen_output_heads_2026-11-14/evaluation/report.json`.
Live/final state: `runs/frozen_output_heads_2026-11-14/index.json`.
All learned weights, generated rows and per-query truths stay outside Git.

## Next validation

Keep categorical support and compact serving as promising development findings.
Before adopting the conditioned numeric head, investigate the TCP mid/high-byte
underestimation and protect both COUNT and SUM objectives. Freeze the next
experiment before predictions, then evaluate original training seeds43/44 and
a fresh independent final workload. The method components are standard; any
contribution must be supported by the failure analysis and measured utility/cost
tradeoff rather than a claim that categorical/conditional heads are new.

[Aggregate machine-readable result](results/frozen_output_heads_2026-11-15.json)
