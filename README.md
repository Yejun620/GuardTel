# GuardTel

CSE310 AI-Augmented Networking team project by Yejun, Bilol and Sunghyun.

GuardTel studies whether a lightweight query-risk gate can reduce seriously wrong
answers from a retained PrvTel telemetry generator when serving has no access to
raw records. The initial decisions are **Answer / Abstain**; private-summary routing
is an optional extension. Benefits remain a research hypothesis until evaluated.

## Start here

- [Team setup and Git workflow](docs/SETUP.md)
- [Python/GPU environment and validation scope](docs/ENVIRONMENT.md)
- [Pinned official PrvTel source](docs/UPSTREAM.md)
- [First dataset pilot](docs/PILOT.md)

## Existing school-server environment

```bash
cd ~/CSE310
source ~/miniforge3/etc/profile.d/conda.sh
conda activate cse310
python scripts/check_environment.py --gpu --out runs/environment/validation.json
```

For a new checkout, follow `docs/SETUP.md` and run `bash scripts/setup_environment.sh`.

## Layout

```text
external/PrvTel/  Official upstream source (Git submodule)
src/             GuardTel implementation
scripts/         Setup, validation and experiment entry points
configs/         Dataset and experiment settings
docs/            Setup, reproduction notes and design decisions
data/            Local datasets (ignored)
runs/            Generated artifacts, checkpoints and logs (ignored)
```

Final demo: December 7, 2026. The first milestone is a small end-to-end PrvTel
reproduction; setup validation alone does not establish private query fidelity.

## First dataset pilot

The official NF-UNSW-NB15-v2 release and a uniform 20,000-row sample are available
on the school server. See [dataset provenance and training instructions](docs/datasets/NF_UNSW_NB15_V2.md).

```bash
cd ~/CSE310
tmux new-session -d -s cse310-prvtel -c "$HOME/CSE310" "bash scripts/run_prvtel_tmux.sh"
```

This is an explicitly **non-private** reduced-size pilot. A two-epoch plumbing
smoke test passed; private preprocessing and paper-fidelity evaluation remain open.
