#!/usr/bin/env bash
# Linux GPU setup. Updates only the cse310 conda environment; never starts training.
set -euo pipefail
PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export PIP_BUILD_CONSTRAINT="$PROJECT_ROOT/build-constraints.txt"
CONDA_EXE_PATH="$(command -v conda || true)"
if [ -z "$CONDA_EXE_PATH" ] || [ ! -x "$CONDA_EXE_PATH" ]; then
  CONDA_EXE_PATH="$HOME/miniforge3/bin/conda"
fi
if [ ! -x "$CONDA_EXE_PATH" ]; then
  echo 'Install conda first or activate its shell integration.' >&2
  exit 1
fi
if "$CONDA_EXE_PATH" run -n cse310 python --version >/dev/null 2>&1; then
  "$CONDA_EXE_PATH" env update -n cse310 -f "$PROJECT_ROOT/environment.yml"
else
  "$CONDA_EXE_PATH" env create -f "$PROJECT_ROOT/environment.yml"
fi
"$CONDA_EXE_PATH" run --no-capture-output -n cse310 python -m pip install \
  torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121
"$CONDA_EXE_PATH" run --no-capture-output -n cse310 python -m pip install \
  setuptools==75.6.0 wheel==0.45.1
"$CONDA_EXE_PATH" run --no-capture-output -n cse310 python -m pip install \
  -r "$PROJECT_ROOT/requirements.txt"
"$CONDA_EXE_PATH" run --no-capture-output -n cse310 python -m pip check
echo 'Dependencies installed. Run python scripts/check_environment.py --gpu in the cse310 environment.'
