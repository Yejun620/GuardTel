# GuardTel team setup

- Team repository: https://github.com/Yejun620/GuardTel
- School server workspace: `/home/yjlee/CSE310`
- Python environment: `cse310` (Python 3.12)
- Upstream source: `external/PrvTel`, pinned as a Git submodule

## First checkout: no GPU or pip packages required

The current sharing branch is `yejun/prvtel-pilot`; use it until the handoff PR has been merged into `main`.

```bash
git clone --recurse-submodules --branch yejun/prvtel-pilot https://github.com/Yejun620/GuardTel.git
cd GuardTel
python3 scripts/team_demo.py
python3 scripts/evaluate_saved_outputs.py
python3 -m unittest discover -s tests -p test_team_demo.py -v
```

Python 3.10+ is sufficient for this first CPU example. It uses a bundled sample
of non-private synthetic output through a clearly labeled CSV replay adapter.
It does not load VAE weights or run training. See [TEAM_HANDOFF.md](TEAM_HANDOFF.md)
for the shared interface and the first task for each teammate.

## Full neural runtime (Linux/conda; NVIDIA GPU required for training)

Use your own GitHub account credentials to clone:

```bash
git clone --recurse-submodules --branch yejun/prvtel-pilot https://github.com/Yejun620/GuardTel.git
cd GuardTel
bash scripts/setup_environment.sh
source ~/miniforge3/etc/profile.d/conda.sh
conda activate cse310
python scripts/check_environment.py --gpu --out runs/environment/validation.json
```

The `source` command is needed only when conda shell integration is unavailable;
adapt its path if your conda installation is elsewhere.
The setup script updates only the `cse310` environment and starts no training.
For CPU import validation, omit `--gpu` from the environment check.
See [ENVIRONMENT.md](ENVIRONMENT.md) for version choices and validation scope.

## Existing server checkout

```bash
cd ~/CSE310
source ~/miniforge3/etc/profile.d/conda.sh
conda activate cse310
```

After a pull that changes the upstream pin:

```bash
git submodule update --init --recursive
```

The school server has a repository-specific deploy key configured in its local Git
settings. Team members should use their own credentials; the server private key
is not part of the repository.

## Team workflow

```bash
git fetch origin
git switch yejun/prvtel-pilot
git pull --ff-only
git submodule update --init --recursive
git switch -c bilol/query-workload
```

After this handoff is merged, use `main` as the base for future branches. Open a pull request to integrate a feature. Bilol and Sunghyun can use
`bilol/query-workload` and `sunghyun/serving` for their first branches.

- Yejun: PrvTel reproduction, privacy ledger, gate, integration.
- Bilol: accessible dataset, schema, query workload, isolated oracle, baselines.
- Sunghyun: serving boundary, dashboard, storage and latency metrics.

Code and wrappers go in `src/` and `scripts/`; settings go in `configs/`.
Datasets belong in `data/`, generated results in `runs/` (both ignored by Git).
A clone includes the small generated-only integration fixture and result summaries,
not the raw archive or full training folders. A compressed, verified integration checkpoint is included under `artifacts/models/`. Run `python scripts/acquire_nf_unsw.py`
after full setup to fetch the official research dataset when needed.
Record upstream modifications explicitly rather than changing the initial pin silently.

## Next milestone

Follow [PILOT.md](PILOT.md) for the first dataset-based reproduction. An environment
smoke check is not evidence of successful private telemetry reproduction.

## CPU inference from the trained model

Use [MODEL_INFERENCE.md](MODEL_INFERENCE.md) for the separate conda CPU environment,
bundled-model installation and fresh-generation command. No GPU or dataset is required.
The 33.3 MB model archive is in the sharing branch; setup installs it automatically.
