#!/usr/bin/env bash
# Start the prepared non-private pilot in cse310. This is not the audited DP pipeline.
set -euo pipefail
PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
CONDA_EXE_PATH="$(command -v conda || true)"
if [ -z "$CONDA_EXE_PATH" ] || [ ! -x "$CONDA_EXE_PATH" ]; then
  CONDA_EXE_PATH="$HOME/miniforge3/bin/conda"
fi
if [ ! -x "$CONDA_EXE_PATH" ]; then
  echo 'Conda was not found. Set up the environment using docs/SETUP.md.' >&2
  exit 1
fi
export PYTHONHASHSEED="${GUARDTEL_SEED:-42}" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$PROJECT_ROOT"
"$CONDA_EXE_PATH" run --no-capture-output -n cse310 python scripts/run_prvtel_pilot.py \
  --config configs/nf_unsw_nb15_v2/pilot_nonprivate.json \
  --out runs/nf_unsw_nb15_v2/pilot_nonprivate_seed42 "$@"
