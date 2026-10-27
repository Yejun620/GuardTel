# GuardTel team setup

- Team repository: https://github.com/Yejun620/GuardTel
- School server workspace: `/home/yjlee/CSE310`
- Python environment: `cse310` (Python 3.12)
- Upstream source: `external/PrvTel`, pinned as a Git submodule

## New checkout (Linux with an NVIDIA GPU)

Use your own GitHub account credentials to clone:

```bash
git clone --recurse-submodules https://github.com/Yejun620/GuardTel.git
cd GuardTel
bash scripts/setup_environment.sh
source ~/miniforge3/etc/profile.d/conda.sh
conda activate cse310
python scripts/check_environment.py --gpu --out runs/environment/validation.json
```

The `source` command is needed only when conda shell integration is unavailable;
adapt its path if your conda installation is elsewhere.
The setup script updates only the `cse310` environment and starts no training.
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
git switch main
git pull --ff-only
git submodule update --init --recursive
git switch -c yejun/prvtel-pilot
```

Open a pull request to integrate a feature. Bilol and Sunghyun can use
`bilol/query-workload` and `sunghyun/serving` for their first branches.

- Yejun: PrvTel reproduction, privacy ledger, gate, integration.
- Bilol: accessible dataset, schema, query workload, isolated oracle, baselines.
- Sunghyun: serving boundary, dashboard, storage and latency metrics.

Code and wrappers go in `src/` and `scripts/`; settings go in `configs/`.
Datasets belong in `data/`, generated results in `runs/` (both ignored by Git).
Record upstream modifications explicitly rather than changing the initial pin silently.

## Next milestone

Follow [PILOT.md](PILOT.md) for the first dataset-based reproduction. An environment
smoke check is not evidence of successful private telemetry reproduction.
