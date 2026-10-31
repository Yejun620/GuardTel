#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"
mkdir -p runs/nf_unsw_nb15_v2
export PYTHONUNBUFFERED=1
exec /usr/bin/python3 scripts/run_prvtel_overnight.py >> runs/nf_unsw_nb15_v2/overnight_plan_v1.tmux.log 2>&1
