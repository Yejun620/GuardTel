#!/usr/bin/env bash
# Linux / WSL2, conda. CPU inference; no CUDA, compiler or training required.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
CONDA_BIN="${CONDA_EXE:-$(command -v conda || true)}"
if [ ! -x "$CONDA_BIN" ]; then CONDA_BIN="$HOME/miniforge3/bin/conda"; fi
if [ ! -x "$CONDA_BIN" ]; then echo 'Install Miniforge/conda first.' >&2; exit 1; fi
ENV_DIR="${GUARDTEL_ENV_DIR:-$ROOT/.conda-inference}"
if [ -e "$ENV_DIR" ]; then
  echo "Refusing to modify existing environment $ENV_DIR; activate it or choose a new GUARDTEL_ENV_DIR." >&2
  exit 1
fi
"$CONDA_BIN" create -y -p "$ENV_DIR" -c conda-forge python=3.12 pip \
  numpy=1.26.4 scipy=1.12.0 pandas=2.2.3 scikit-learn=1.5.2 gensim=4.3.2 python-annoy=1.17.3
"$ENV_DIR/bin/python" -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
"$ENV_DIR/bin/python" -m pip install setuptools==75.6.0 wheel==0.45.1
"$ENV_DIR/bin/python" -m pip install -r "$ROOT/requirements.txt"
"$ENV_DIR/bin/python" -m pip check
"$ENV_DIR/bin/python" "$ROOT/scripts/download_team_model.py"
printf 'Activate with: conda activate "%s"\n' "$ENV_DIR"
