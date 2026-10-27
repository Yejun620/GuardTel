# Server-side PrvTel training and monitoring

The prepared 20,000-row / 20-epoch non-private pilot runs in the detached tmux
session `cse310-prvtel`. It continues if the local computer or SSH connection closes.

## Start once

```bash
cd ~/CSE310
tmux new-session -d -s cse310-prvtel -c "$HOME/CSE310" "bash scripts/run_prvtel_tmux.sh"
```

The launcher refuses to overwrite an existing output directory. Do not launch a
second copy of this experiment. It waits for at least 2 GiB free reported GPU
memory, then uses the existing 1 GiB PyTorch allocator cap (CUDA context is extra).
The tmux session exits normally when training and generation finish.

## View a running session

```bash
tmux attach -t cse310-prvtel
```

Detach while keeping it running: Ctrl+B, then D.

Read the persistent log without attaching:

```bash
tail -f ~/CSE310/runs/nf_unsw_nb15_v2/pilot_nonprivate_seed42.tmux.log
```

## Live status and GPU memory

- `runs/nf_unsw_nb15_v2/pilot_nonprivate_seed42/progress.json`: atomic phase,
  completed/current epoch, batch counts, process PID, timestamps, completion/error state.
- `gpu_memory.csv` in the same directory: this process's actual nvidia-smi GPU
  memory in MiB, sampled every second. Includes runtime/context allocations visible
  to nvidia-smi; separate from PyTorch's allocated-memory counter.
- `gpu_monitor_summary.json`: maximum sampled process memory and sample count.
- `summary.json`: final model/generation checks and experiment metadata.

The school-server GPU Monitor at `~/Main/tools/gpudash/gpudash` is registered for
this queue and recognizes PrvTel's progress file. GPU data refresh every second;
training/queue progress is reread every five seconds. Reopen a preexisting monitor
once to load the added PrvTel parser; registry additions themselves hot-reload.
No classification accuracy is fabricated for this generative model.

The model, loss and native training loop remain unchanged; an iterable wrapper
reports epoch/batch progress and the launcher adds logs and process-memory sampling.
This run is non-private; private-stage and held-out fidelity validation remain open.
