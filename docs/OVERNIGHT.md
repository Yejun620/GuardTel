# Scheduled non-private experiments

Session: `cse310-prvtel-overnight`. This is a detached server-side tmux process,
independent of the client computer. It waits for successful completion of
`cse310-prvtel-sweep`, including the 20/50/100 epoch comparison, then runs:

1. CPU artifact audit on all three original runs: finite/schema/domain checks,
   full vocabulary and embedding roundtrips, and numeric inverse-transform errors.
2. Validate the explicit `log_minmax` configuration variant. Preflight detected
   significant numeric inverse loss under `GMM_log` (the native GMM clips values).
   Port/protocol roundtrips passed. Original source and original results remain
   unchanged. `log_minmax` plus standardization of embeddings passed inverse
   tolerances on the original 20k rows. This is an experimental configuration,
   not a claim that the original GMM has been repaired or the paper reproduced.
3. Train a new 20k-row, 100-epoch `log_minmax` baseline at learning rate .001,
   audit its actual saved artifacts, then train .0003 and .0001 at the same budget.
4. Select a learning rate by the fixed development score; prepare a separate
   uniform nested 100k-row sample from the local raw CSV after checksum verification.
   Train that sample for 100 epochs and audit its saved artifacts.
5. Choose between the selected 20k run and the 100k run by development score.
   Freeze that setting and repeat using seeds 43 and 44 (seed42 already exists).
6. Write a comparison report, mean and sample standard deviation across three seeds.

At most **six new training runs**, sequentially, batch128, hidden128, latent16,
20k generated rows per run, 1 GiB PyTorch allocator cap plus CUDA overhead.
Each run waits for at least 2 GiB free GPU memory. Other research sessions remain
untouched. Plan duration is several hours and depends on shared GPU load; no
precise completion time is promised. There is no unbounded optimization loop.

The predefined score is mean absolute relative error on TCP count, UDP count,
UDP destination53 count, UDP incoming-bytes<1024 count, and summed incoming bytes.
Exclude trivial total-count and rare count=1 queries from selection. All queries
are developmental archive fidelity, not final held-out evaluation or classification
accuracy. No DP guarantee. A better score is not proof of generalization.

At equal epochs the 100k run gets about 5x more optimizer updates: the comparison
changes both sample amount and compute. Seeds vary the entire preprocessing and
training pipeline. Learning-rate selection uses seed42 and may be optimistic.
Native continuous generation uses decoder means; correlated noise is commented
out in the upstream implementation. This limitation is recorded and not silently changed.

Any training failure, missing dependency result, unknown audit failure, or failure
of the alternative transform audit stops the queue and records the error. Original
numeric inverse audit failures are retained and only bypassed by explicitly
validating the configuration variant. Existing outputs are never overwritten.

## Monitor

```bash
tmux attach -t cse310-prvtel-overnight
# Detach without stopping: Ctrl+B, D
tail -f ~/CSE310/runs/nf_unsw_nb15_v2/overnight_plan_v1.tmux.log
cat ~/CSE310/runs/nf_unsw_nb15_v2/overnight_plan_v1/status.json
```

The existing GPU Monitor registers the dependency, audit and each scheduled stage.
Reopen an already running monitor once to load the updated argument parser.
Every training output also includes progress.json and sampled per-process GPU memory.
Final outputs: `runs/nf_unsw_nb15_v2/overnight_plan_v1/report.md` and `results.json`.
Configurations, selections, audit results and failure details stay in that directory.

Start once (already scheduled for this session):

```bash
cd ~/CSE310
tmux new-session -d -s cse310-prvtel-overnight -c "$HOME/CSE310" "bash scripts/run_prvtel_overnight_tmux.sh"
```
