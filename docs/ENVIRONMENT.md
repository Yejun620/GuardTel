# PrvTel reproduction environment

This is a focused runtime based on the pinned upstream `prvtel.yml`, not a full copy of the authors' workstation.

## Install (Linux GPU)

```bash
git submodule update --init --recursive
bash scripts/setup_environment.sh
source ~/miniforge3/etc/profile.d/conda.sh
conda activate cse310
python scripts/check_environment.py --gpu --out runs/environment/validation.json
```

Python 3.12, NumPy 1.26.4, SciPy 1.12.0, pandas 2.2.3, scikit-learn 1.5.2,
gensim 4.3.2 and Annoy 1.17.3 are installed with conda. Remaining runtime packages
are pinned in `requirements.txt`. PyTorch 2.5.1 uses its official CUDA 12.1 wheel on
this TITAN RTX server. The authors' exported environment lists CUDA 12.6; this is a
recorded runtime difference. No server driver or research environment is modified.

The bootstrap pins setuptools 75.6.0 and wheel 0.45.1 both for the runtime and
isolated builds (`build-constraints.txt`): visdom 0.2.4 requires `pkg_resources`,
which is absent from the newer setuptools initially selected by pip. These pins
match the authors' exported environment. Pip 25.3+ is required for build constraints.

Primary references:
- https://github.com/Froot-NetSys/PrvTel/blob/87750339670b63a9568036fdc607df623b47bf71/prvtel.yml
- https://pytorch.org/get-started/previous-versions/#v251

## Validation boundary

The environment check imports runtime modules and runs a tiny upstream covariance-VAE
and decoder forward pass. It does not train a model, download data, test statistical
fidelity, validate differential privacy or reproduce the paper's results.

Non-private dataset pilots have now completed. The bundled PrivBayes missing-`lib/`
issue was resolved on October 30 through an explicit project-local adapter: PrvTel's
bundled modules (including its 100-bin customization) plus only the missing `lib`
from pinned DataSynthesizer 0.1.13. Versions, source hashes and loaded paths are checked.
The submodule and installed packages remain unchanged. `check_environment.py` now
checks this same resolved runtime; it does not execute the noise stage.

Five CPU regression tests and a 256-row NF-UNSW native noise/generation check passed.
See [dependency repair, commands and validation scope](PRIVBAYES_COMPATIBILITY.md).
A successful compatibility check is not a DP guarantee. Internal noise-variant
smoke/main runs have subsequently completed; reviewed native-DP preprocessing
and a certified privacy claim remain open. See the current [handoff](TEAM_HANDOFF.md).

## School-server check (2026-10-27)

- Python: 3.12.15
- PyTorch: 2.5.1+cu121, packaged CUDA runtime 12.1
- GPU: NVIDIA TITAN RTX, compute capability 7.5
- Runtime imports: all 20 passed
- Tiny upstream VAE and decoder forward pass on CUDA: passed
- Peak PyTorch allocated memory during the check: 9.15 MiB (excludes CUDA context)
- `python -m pip check`: passed

See `environment-validation.json` and `environment-packages.txt` for the recorded
check and full installed package snapshot. The snapshot is diagnostic; the bootstrap
and pinned direct dependencies define installation. No dataset training was started.

## Clone-ready CPU integration path

`python3 scripts/team_demo.py` requires only standard-library Python 3.10+.
It replays the bundled non-private synthetic fixture and does not import this
neural runtime. CI checks this path without PyTorch, conda, raw data or CUDA.
The full learned-generator adapter remains a separate integration milestone.
