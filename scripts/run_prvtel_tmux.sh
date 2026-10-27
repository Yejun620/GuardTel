#!/usr/bin/env bash
# This script is run by the detached server-side tmux session cse310-prvtel.
set -euo pipefail
PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export GUARDTEL_TMUX_SESSION=cse310-prvtel PYTHONUNBUFFERED=1
OUT="$PROJECT_ROOT/runs/nf_unsw_nb15_v2/pilot_nonprivate_seed42"
LOG="$PROJECT_ROOT/runs/nf_unsw_nb15_v2/pilot_nonprivate_seed42.tmux.log"
STOP="$PROJECT_ROOT/runs/nf_unsw_nb15_v2/pilot_nonprivate_seed42.monitor-stop"
mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1
say() { printf '[%s] [%s] %s\n' "$(date '+%F %T')" "$GUARDTEL_TMUX_SESSION" "$*"; }
monitor_pid=''
cleanup() {
  code=$?
  trap - EXIT
  touch "$STOP"
  if [ -n "$monitor_pid" ]; then wait "$monitor_pid" || true; fi
  if [ "$code" -eq 0 ]; then say 'run completed'; else say "run FAILED exit=$code"; fi
  exit "$code"
}
trap cleanup EXIT
if [ -e "$OUT" ]; then
  say 'run FAILED: output directory already exists; refusing duplicate or overwrite'
  exit 1
fi
say 'run start: non-private pilot, 20000 rows, 20 epochs, PyTorch allocator cap 1 GiB'
while true; do
  free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -n 1)
  if [ "$free" -ge 2048 ]; then break; fi
  say "GPU free ${free} MiB < 2048 MiB; waiting 1 min"
  sleep 60
done
say "GPU ready: ${free} MiB free"
if [ -e "$STOP" ]; then
  /usr/bin/python3 -c 'import pathlib,sys; pathlib.Path(sys.argv[1]).unlink()' "$STOP"
fi
/usr/bin/python3 "$PROJECT_ROOT/scripts/monitor_prvtel_gpu.py" --out "$OUT" --stop "$STOP" &
monitor_pid=$!
bash "$PROJECT_ROOT/scripts/train_nf_unsw_pilot.sh"
