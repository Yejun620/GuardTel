# PrvTel: compact technical context

Prepared: 2026-10-28. Read alongside `02_RETENTION_RESEARCH_PROPOSAL.md`.

## Purpose and architecture

PrvTel, **Lightweight Models for Private and Accurate Telemetry Data Retention** (NSDI 2026), retains a compact generative representation of network/cloud telemetry. It supports approximate historical statistics when the original table is unavailable to serving.

The pipeline is:

1. Collect telemetry, such as protocols, ports, packet counts and byte counts.
2. Use a PrivBayes-based mechanism to privately model field dependencies and perturb statistical tables under a privacy budget.
3. Sample a private intermediate training table from that representation.
4. Encode heterogeneous fields and train a lightweight variational autoencoder (VAE).
5. Retain the generator and required generation/decoding state.
6. Generate synthetic records later and evaluate aggregate queries on them.

Its main design choices are noise **before neural training**, telemetry-specific encoding (including log/Gaussian-mixture treatment of traffic volumes and categorical embeddings), and correlation-aware modeling/losses.

The paper reports maxima of 60% better query accuracy over prior private generators and 50× lower ownership cost than lossless retention. These are authors' results, not results reproduced by this project.

## What must not be assumed

- Statistical similarity does not imply accurate answers for every filtered group.
- This is approximate retention, not exact recovery of original flows.
- Repeated synthetic draws expose sampling variation, not all model bias or privacy-stage loss.
- Count **all** retained state. The paper mentions a decoder and latent vectors in its implementation discussion; inspect what the actual code saves and needs, rather than assuming weights alone.
- Privacy depends on the entire data-dependent path. Audit preprocessing, bin boundaries, embeddings, hyperparameter choices and metadata before making an end-to-end DP claim.

## Starting implementation audit

Official code: <https://github.com/Froot-NetSys/PrvTel>

The repository listing exposes `examples/`, `prvtel/`, `scripts/`, `dist_train.py`, `generate.py`, `download_cisco_data.sh`, and `prvtel.yml`. Its README refers to some different paths, including `experiments/`; verify the current tree instead of copying instructions blindly.

The README reports CPU testing and an RTX 4090/CUDA environment. This does not establish runtime or compatibility on our hardware. Discover available Python/PyTorch versions, device support and actual GPU memory. The team recently mentioned a GPU server; do not assume either CPU-only execution or a particular GPU.

Listed datasets include Appraise, NF-UQ-NIDS-v2, CAIDA, CIC-DDoS2019, NERC and Cisco IE. Verify access, schema, units and timestamps. **Cisco IE is cloud/interface telemetry, not a substitute for protocol/port flow queries.**

First reproduce one small end-to-end run: private intermediate data, training, generation, one exact offline query and one synthetic estimate. Record commit, configuration, runtime and artifacts. Inspect existing project work before starting over.

## Sources

- [Paper and author material](https://www.usenix.org/conference/nsdi26/presentation/zhou-yajie)
- [Full paper](https://www.usenix.org/system/files/nsdi26-zhou-yajie.pdf), especially §§3–4, §6 and Table 3.
- [Official repository](https://github.com/Froot-NetSys/PrvTel), checked 2026-10-28.

