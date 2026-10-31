# Privacy review and 2,048-row pipeline smoke — October 30, 2026

1. The native default privacy path did not pass the audit. See [the source findings and conditional variant derivation](PRIVACY_AUDIT_2026-10-30.md).
2. The explicit public-schema PrivBayes variant completed preprocessing, native covariance-VAE training for two epochs, checkpoint reload and 2,048-row generation. This was an internal pipeline smoke, not paper-number reproduction or a certified private release.

| Check | Result |
|---|---|
| CPU regressions | 10 passed |
| Input/generated rows | 2,048 / 2,048 |
| Training epochs | 2 |
| Model pipeline time | 7.42 seconds |
| Sampled GPU process peak | 268 MiB (8 one-second samples; not an exact peak) |
| PyTorch allocated peak | 24.58 MiB; excludes CUDA context |
| Retained candidate | 2,934,918 bytes |
| Training raw-read attempts | 0; boundary-denial regressions passed |
| Finite input/output, schema, checkpoint reload | Passed |
| Frozen final queries | Not evaluated; file hash unchanged |
| Analytical mechanism budget | epsilon 2.0 = 0.5 + 0.5 + 1.0, delta 0, conditional on audit assumptions |
| Certified end-to-end DP guarantee | Not established |

## Utility finding: preprocessing already loses important statistics

The pipeline succeeds as software, but its statistical quality is poor. The following are private offline development diagnostics against the selected 2,048-record reference, not release-safe metrics and not final evaluation. Values below are local research evidence only.

| Development COUNT query | Reference | After PrivBayes variant | After VAE |
|---|---:|---:|---:|
| tcp | 1570 | 56 | 0 |
| udp | 467 | 23 | 0 |
| udp_destination_53 | 324 | 3 | 0 |
| udp_in_bytes_under_1024 | 464 | 8 | 0 |

Incoming-byte sum: reference 7,535,224; after the variant 340,156,165,490; after VAE 110,657,362,508.

The 2,048-row sample is small compared with the full public protocol domain and many possible joint cells. Noisy empty cells gain probability; the deliberately broad uint32 log bins can assign mass to very large byte values. The loose MI sensitivity bound also weakens structure learning. These are mechanisms suggested by the design and results, not an isolated causal ablation. The VAE is additionally only trained for two epochs. Increasing epochs cannot recover statistics already lost before training.

## Next work, before a longer training run

- Review the public domain/clipping policy using domain knowledge or public auxiliary material; learning it from protected raw records needs accounting.
- Inspect the tightness and implementation of the MI sensitivity bound and budget split before trying to improve utility.
- Independently review the mechanism, floating-point/RNG assumptions and record-level privacy definition before making a DP guarantee claim.
- Use development queries only for permitted calibration. Do not select settings on the frozen final suite or silently publish raw offline metrics.
- Freeze any revised mechanism/configuration before another independent preprocessing run; compose releases over the same protected records.

## Local artifacts

- Experiment: `runs/nf_unsw_nb15_v2/privacy_smoke_v1_2026-10-30/`.
- Logs: adjacent `privacy_smoke_v1_2026-10-30.tmux.log`.
- Status and summary: `status.json`, `summary.json`.
- Mechanism/ledger: `preprocess/manifest.json`.
- Model: `vae_seed42_e2/`; minimal internal artifact set: `retained_candidate/`.
- Raw reference and oracle diagnostics: `private/`; excluded from retained candidate.
- Detached session was `cse310-prvtel-privacy-smoke` and exited normally at 15:39:55 KST. GPU Monitor retains its completed queue entry. No further training was queued.
