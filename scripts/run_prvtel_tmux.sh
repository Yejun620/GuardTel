#!/usr/bin/env bash
# This script is run by the detached server-side tmux session cse310-prvtel.
set -euo pipefail
PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export GUARDTEL_TMUX_SESSION="${GUARDTEL_TMUX_SESSION:-cse310-prvtel}" PYTHONUNBUFFERED=1
EPOCHS="${GUARDTEL_EPOCHS:-20}"
RUN_NAME="${GUARDTEL_RUN_NAME:-pilot_nonprivate_seed42}"
[[ "$EPOCHS" =~ ^[1-9][0-9]*$ ]] || { echo "Invalid epochs" >&2; exit 1; }
[[ "$RUN_NAME" =~ ^[a-zA-Z0-9_-]+$ ]] || { echo "Invalid run name" >&2; exit 1; }
OUT="$PROJECT_ROOT/runs/nf_unsw_nb15_v2/${RUN_NAME}"
LOG="$PROJECT_ROOT/runs/nf_unsw_nb15_v2/${RUN_NAME}.tmux.log"
STOP="$PROJECT_ROOT/runs/nf_unsw_nb15_v2/${RUN_NAME}.monitor-stop"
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
say "run start: $RUN_NAME, non-private, 20000 rows, $EPOCHS epochs, PyTorch allocator cap 1 GiB"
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
bash "$PROJECT_ROOT/scripts/train_nf_unsw_pilot.sh" --out "$OUT" --epochs "$EPOCHS" --config "${GUARDTEL_CONFIG:-$PROJECT_ROOT/configs/nf_unsw_nb15_v2/pilot_nonprivate.json}"
