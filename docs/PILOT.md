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
3. Use the [audited PrivBayes dependency adapter](PRIVBAYES_COMPATIBILITY.md)
   resolved on October 30; the CPU compatibility check passed, while privacy review remains open.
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

## Data and smoke status (October 27, 2026)

The official NF-UNSW-NB15-v2 archive is acquired and checksummed. A uniform 20,000-row,
8-field candidate input is ready. A 2,048-row, two-epoch non-private pilot completed
preprocessing, GPU training, checkpoint reload, generation and diagnostic queries.
See [dataset and run instructions](datasets/NF_UNSW_NB15_V2.md). The private-stage
and held-out evaluation milestones above remain open; this is not full paper reproduction.

## October 30 review and smoke

The native default path did not pass the [privacy audit](PRIVACY_AUDIT_2026-10-30.md).
An explicit public-schema PrivBayes variant completed a 2,048-row, two-epoch
GPU pipeline smoke. This validates execution and data separation, with a
conditional analytical budget; it does not satisfy a certified DP-reproduction
claim. Utility is poor already after preprocessing. See
[results and follow-up work](PRIVACY_SMOKE_2026-10-30.md) before longer training.
