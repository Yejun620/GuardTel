# Run the trained team model

The shared integration model is `native_nonprivate_seed42_v1`: the existing
200-epoch, seed42, 20,000-row NF-UNSW-NB15-v2 eight-field VAE. This is a fixed
integration reference, not a best-model selection or a certified DP model.
No retraining or raw-data download is required.

## First run (Linux or WSL2, Miniforge/conda)

The sharing branch includes the trained model archive:

```bash
git clone --recurse-submodules --branch yejun/prvtel-pilot https://github.com/Yejun620/GuardTel.git
cd GuardTel
bash scripts/setup_inference.sh
conda activate "$PWD/.conda-inference"
python scripts/sample_model.py --seed 42 --rows 2000 --out runs/demo/fresh.csv
```

After the PR is merged, a default `main` clone also works. The setup script installs
the included model archive automatically; no GitHub Release upload is required.
`setup_inference.sh` creates a separate CPU-only environment. It does not modify
an existing conda environment. Install Miniforge/conda first. The script installs
Python 3.12 and prebuilt gensim/Annoy packages, avoiding local C++ compilation.
If `conda activate` is unavailable, first source your own conda installation's
`etc/profile.d/conda.sh`. The script refuses to overwrite an existing environment;
activate it to continue, or set `GUARDTEL_ENV_DIR` to a new path.
Native Windows/macOS neural inference has not been validated; use Linux/WSL2.
The earlier dependency-free CSV demo remains available on other platforms.

The model archive is tracked at
`artifacts/models/native_nonprivate_seed42_v1.tar.gz` (33.3 MB). Git clone uses your
normal repository access, so there is no separate unauthenticated asset URL.
To install only the model in an already configured Python environment:

```bash
python scripts/download_team_model.py
```

This command uses the local archive and requires no network. The installer checks
the pinned archive SHA256, manifest and every file before installation, and refuses
to overwrite an existing bundle. Only load trusted project artifacts: the verified
preprocessing/model configuration uses Python pickle.

Expected output: a CSV with 2,000 newly generated rows and these eight columns:
`L4_SRC_PORT, L4_DST_PORT, PROTOCOL, IN_BYTES, OUT_BYTES, IN_PKTS, OUT_PKTS,
FLOW_DURATION_MILLISECONDS`. The command prints `fresh_vae_inference: true` and
`privacy_guarantee_claimed: false`. Choose a new output path on each run.
CPU is the default. `--device cuda` requires a separately installed CUDA-capable
runtime; it is unnecessary for the first integration run.

## API for Sunghyun

From the repository root:

```python
import sys
sys.path.insert(0, 'src')
from guardtel.generator import PrvTelGenerator

generator = PrvTelGenerator('runs/artifacts/native_nonprivate_seed42_v1')
rows = generator.sample(seed=42, n_rows=2000)
print(generator.artifact_version)
```

`rows` is a list of numeric dictionaries, like the replay adapter, but generated
by the trained decoder. Instantiate once per serving worker. Batch size defaults
to 512. Identical seed/device/batch size and environment reproduce a call; different
seeds produce fresh samples. Cross-device and cross-version bitwise equality is
not promised. Sampling calls are serialized across adapter instances to protect
RNG state; the API layer should also cap request size. The returned list scales
in memory with the requested number of rows.

This backend supplies samples, not a completed Answer/Abstain gate or DP guarantee.
Do not expose offline truth files to the serving process.

## Retained files

The archive contains the checkpoint, model-init parameters, fitted preprocessors,
resolved configuration, PORT/PROTOCOL ANN indices and vocabulary mappings, plus a
versioned SHA256 manifest. It excludes raw records, training parquet, logs and
saved generated CSVs. Word2Vec weights and its input-encoding nearest-neighbor
model are not needed: decoding uses the retained ANN indices and mappings.
The loader never uses the historical input path inside the resolved config.

See `configs/inference/team_model.json` for the bundled archive path and trusted checksums.
Do not rename unrelated model files to make them pass this manifest.

## Repository integration

The code and the single compressed integration model are committed together.
Full training folders and raw data remain ignored. Until the handoff PR is merged,
use `yejun/prvtel-pilot`. After merge, use `main` as the team base branch.
Open a PR from `yejun/prvtel-pilot` to `main`, wait for checks and required reviews,
then merge. No additional release publication is required for model inference.
