# First PrvTel pilot (target: November 1, 2026)

## Exit criterion

Run one small, documented dataset through private preprocessing, VAE training,
generation and a count-query evaluation. Log inputs, settings, seeds, artifacts
and measured error. No improvement or DP guarantee is claimed from setup alone.

## Ordered work

1. Bilol confirms one publicly accessible dataset and its actual schema, row count,
   categorical/numerical fields and timestamp semantics. Verify that the schema
   supports the intended query families; the Cisco helper alone does not establish this.
2. Run a small non-private smoke pilot if useful, clearly labeled as such. Match
   the schema to an upstream example configuration and use paths under `data/` and `runs/`.
3. Resolve the bundled PrivBayes dependency issue recorded in `ENVIRONMENT.md`.
   The paper's private preprocessing and the training code's optional Opacus DP-SGD
   flag are different mechanisms; record which path is actually used.
4. Run the private preprocessing and VAE/generation path. Keep raw records confined
   to development/evaluation; inspect retained preprocessing artifacts before serving.
5. Bilol's isolated evaluator computes one exact count and compares it with the
   generated-data estimate, including the scaling rule if row counts differ.
6. Save commands, seed, privacy settings, error, wall time, GPU memory and retained
   artifact sizes. Freeze a working baseline before implementing the multifeature gate.

## Subsequent scope

The initial gate is Answer/Abstain, compared with answer-all, support-only and
variance-only at matched coverage where applicable. Private-summary routing and
multiple independent generators are optional extensions, not pilot prerequisites.
