#!/usr/bin/env bash
# Launch this script in a detached tmux session, never as a foreground GPU job.
set -euo pipefail
PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"
export GUARDTEL_TMUX_SESSION=cse310-prvtel-sweep
BASE="$PROJECT_ROOT/runs/nf_unsw_nb15_v2"
mkdir -p "$BASE"
# Prevent parallel sweep launchers and refuse reused outputs before starting either run.
exec 9>"$BASE/epoch_sweep.lock"
flock -n 9 || { echo 'Epoch sweep already running' >&2; exit 1; }
for epochs in 50 100; do
  if [ -e "$BASE/pilot_nonprivate_seed42_e${epochs}" ]; then
    if [ "${GUARDTEL_SWEEP_RESUME:-0}" != 1 ]; then
      echo "Output for $epochs epochs exists; refusing duplicate/overwrite" >&2
      exit 1
    fi
    /usr/bin/python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); s=json.loads((p/"summary.json").read_text()); progress=json.loads((p/"progress.json").read_text()); assert progress["state"]=="completed" and s["epochs"]==int(sys.argv[2]) and s["privacy"]=="none" and all(s["checks"].values())' "$BASE/pilot_nonprivate_seed42_e${epochs}" "$epochs"
  fi
done
if [ -e "$BASE/epoch_comparison" ]; then
  echo 'Comparison output exists; refusing overwrite' >&2
  exit 1
fi
exec > >(tee -a "$BASE/epoch_sweep.tmux.log") 2>&1
say() { printf '[%s] [%s] %s\n' "$(date '+%F %T')" "$GUARDTEL_TMUX_SESSION" "$*"; }
finish() {
  code=$?
  trap - EXIT
  if [ "$code" -eq 0 ]; then say 'sweep completed'; else say "sweep FAILED exit=$code"; fi
  exit "$code"
}
trap finish EXIT
say 'sweep start: independent 50-epoch then 100-epoch non-private runs, seed 42'
for epochs in 50 100; do
  if [ -e "$BASE/pilot_nonprivate_seed42_e${epochs}" ]; then
    say "preprocessing done: recovered verified $epochs-epoch artifacts from previous attempt"
    say "training done: recovered verified $epochs-epoch artifacts from previous attempt"
    say "generation done: recovered verified $epochs-epoch artifacts from previous attempt"
  else
    GUARDTEL_EPOCHS="$epochs" GUARDTEL_RUN_NAME="pilot_nonprivate_seed42_e${epochs}" \
      bash scripts/run_prvtel_tmux.sh
  fi
done
say 'comparison start'
/usr/bin/python3 scripts/compare_epoch_sweep.py
say 'comparison done'
