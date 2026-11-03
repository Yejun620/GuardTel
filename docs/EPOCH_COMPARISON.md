# Non-private training-budget comparison

The initial 20-epoch pilot passed execution checks, but archive diagnostic errors
were 34.0% for TCP count, 83.9% for UDP count, 148.6% for UDP destination 53,
and 47.7% for summed incoming bytes. The training loss also fluctuated late in
training. These results do not establish adequate fidelity or convergence.

Run independent 50- and 100-epoch experiments sequentially on the identical
20,000-row input, model configuration and initialization seed. Preserve all
20-epoch artifacts. These are fresh runs, not continued checkpoints. The native
beta schedule depends on total epochs; comparisons include that schedule effect.
The upstream loop selects checkpoints by lowest training reconstruction loss.
No private pipeline or final held-out evaluation is being run.

Launch once:

```bash
cd ~/CSE310
tmux new-session -d -s cse310-prvtel-sweep -c "$HOME/CSE310" "bash scripts/run_epoch_sweep_tmux.sh"
```

Follow with `tmux attach -t cse310-prvtel-sweep` (detach: Ctrl+B, D) or
`tail -f ~/CSE310/runs/nf_unsw_nb15_v2/epoch_sweep.tmux.log`.
Outputs are `pilot_nonprivate_seed42_e50` and `pilot_nonprivate_seed42_e100`,
each with progress, model, diagnostics and sampled process GPU memory.
The school GPU Monitor has one sequential queue for both experiments.
After both succeed, `epoch_comparison/report.md` and `comparison.json` compare
the 20/50/100 budgets automatically. Allow roughly 25-30 minutes at the pilot
speed; shared GPU load may increase runtime. Process GPU memory was about
0.3 GiB in the initial pilot; the allocator cap remains 1 GiB plus CUDA overhead.

Do not select a final model using the eventual held-out query suite. These few
development queries can reveal improvement or persistent problems; they do not
establish broad quality. If errors remain high, inspect transforms, embedding
decoding, generation and hyperparameters before increasing epochs again.
