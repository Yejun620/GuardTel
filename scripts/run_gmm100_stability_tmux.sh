#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"
export PYTHONUNBUFFERED=1
exec /usr/bin/python3 scripts/run_gmm100_stability.py >> runs/nf_unsw_nb15_v2/gmm100_stability_v1.tmux.log 2>&1
