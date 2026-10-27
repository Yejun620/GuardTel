# NF-UNSW-NB15-v2 pilot dataset

## Provenance and intended use

- Official page: https://rdm.uq.edu.au/files/8c6e2a00-ef9c-11ed-827d-e762de186848
- DOI: https://doi.org/10.48610/ffbb0c1
- Citation: Sarhan, Layeghy and Portmann (2022), Towards a Standard Feature Set for Network Intrusion Detection System Datasets, doi:10.1007/s11036-021-01843-0
- License label: Permitted Re-Use with Commercial Use Restriction
- Academic research use requires citation; commercial use needs author agreement.
- This is a component of the NF-UQ-NIDS-v2 family linked by PrvTel. It is a
  pilot choice, not a claim to match the PrvTel paper's exact dataset or reported numbers.

## Files acquired on October 27, 2026

- Original CSV: `data/raw/nf_unsw_nb15_v2/NF-UNSW-NB15-v2.csv`
- Official ZIP: 33,877,423 bytes
- Extracted CSV: 441,867,785 bytes
- Rows: **2,390,275**
- Columns: **45** (43 features plus Label and Attack)
- CSV SHA-256: `05019e3ac8d55b3f074f9f042623bbbb1af2527b8b78558c69353ccb2ccefa3f`
- Provider URL, checksums and permitted use are recorded in `nf_unsw_nb15_v2_manifest.json`.

## Reproducible pilot selection

- Uniform sample of **20,000 rows**, seed 42, over the entire original CSV.
- Sampling uses the smallest random priorities, not the first rows. Original row order is then restored.
- Full sampled schema: `data/processed/nf_unsw_nb15_v2/pilot_raw.csv`
- Model input: `data/processed/nf_unsw_nb15_v2/pilot_selected.csv`
- Source row indices: `data/processed/nf_unsw_nb15_v2/pilot_source_rows.npy`
- Selected fields: L4_SRC_PORT, L4_DST_PORT, PROTOCOL, IN_BYTES, OUT_BYTES, IN_PKTS, OUT_PKTS, FLOW_DURATION_MILLISECONDS.
- No missing or non-finite values were found in these selected fields over the full CSV.
- IP addresses, attack labels and other fields are not inputs to the initial 8-field model.
- V2 provides durations but no validated absolute event timestamps here. Do not claim
  calendar-time queries, chronological train/test splits or later-window generalization.

Run from the repository root in `cse310`:

```bash
python scripts/acquire_nf_unsw.py --sample-rows 20000 --seed 42
```

Existing archives are checksum-verified before reuse. Only official OPEN delivery links
are used. Data files and model outputs stay in ignored `data/` and `runs/` directories;
team members reproduce the download rather than committing the CSV to Git.

## Ready-to-run non-private pilot

```bash
cd ~/CSE310
tmux new-session -d -s cse310-prvtel -c "$HOME/CSE310" "bash scripts/run_prvtel_tmux.sh"
```

This uses all 20,000 sampled rows, 20 epochs, batch 128, hidden size 128 and latent
size 16. It caps PyTorch's allocator at 1 GiB and refuses to start below 1.5 GiB free GPU
memory. The cap excludes the CUDA context; it is not a hardware reservation.
The launcher selects `cse310` automatically. Set another `--out` for later runs so
previous results are not overwritten, e.g.:

Additional experiments need a separate output path and tmux session. Changing the
output name alone does not change the training seed; record configuration changes
before interpreting independent runs.

## What this runs

The official Word2Vec/nearest-neighbor helpers, GMM-log preprocessing, covariance VAE,
loss, training loop and generator are reused from the pinned source. A bounded
single-process DataLoader replaces the upstream Dask/DDP entry point for this small
single-GPU pilot. Word2Vec uses fixed field order, seed and one CPU worker. Float
embeddings are preserved during inversion (the upstream CLI casts them to int).
The upstream repository itself remains unchanged. These wrapper choices and the
reduced schema/model must be reported as experimental differences.

**This launcher performs no differential-private preprocessing and makes no DP claim.**
PrivBayes, retained preprocessing artifact privacy, held-out query evaluation and
GuardTel's gate are separate next steps. Do not deploy these non-private artifacts
as private retained state.

## Completed plumbing smoke test

- Uniform subset of the pilot: 2,048 rows
- Epochs: 2
- Generated rows: 2,048
- Encoded input features: 68
- CUDA peak allocated memory: 24.43 MiB (excludes context)
- Pipeline wall time: 6.14 seconds (excludes imports/download)
- Checkpoint saved and reloaded; generated values finite and decoded schema matches.
- Files: `runs/nf_unsw_nb15_v2/smoke_nonprivate_seed42/`
- `query_diagnostics.csv` compares a few development counts/sums against the training
  archive. It is not a held-out fidelity or GuardTel risk/coverage evaluation.
- This short run validates execution, not quality; no reproduction improvement is claimed.
