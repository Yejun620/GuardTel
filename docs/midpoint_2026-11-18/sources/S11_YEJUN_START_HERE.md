# Yejun: integrated retention experiment

This is an **isolated personal experiment**, on `yejun/integrated-retention-pilot`.
It starts from team `main` at `5e360e649dc3e1ce2d9ad10d96dd292f20428e57`.
The original `/home/yjlee/CSE310` checkout and teammates' branches are preserved.

**Latest November 16 follow-up:** [conservation diagnosis, context-only byte head, corrected Gate and retained budgets](docs/CONSERVATION_FOLLOWUP_2026-11-16.md). All three GPU/CPU seeds completed. Raw development SUM error fell23.7% relative to the prior distribution head; only seed43 passed full admission. Gate reliability remains unresolved. A fixed draw bank reproduced the current fixed-seed serving evidence and decisions with92–93% less retained storage; it does not provide new independent generation.

**Earlier November 16:** [SUM diagnosis, fixed three-seed repair queue, retained-budget controls and fresh GuardTel serving](docs/RETENTION_REPAIR_2026-11-16.md). All three GPU/CPU seed runs completed. [Combined results](docs/results/retention_repair_2026-11-16/report.md): SUM error improved versus the previous conditional head, but no repair passed every admission guardrail and useful gate improvement remains unproven. New final labels remain uncomputed.

**November 15:** [completed output-head, conditional-byte and compact-serving results](docs/FROZEN_OUTPUT_HEADS_RESULTS_2026-11-15.md). Three frozen-backbone training phases and all six output-mode evaluations completed. Missing support and unsafe-query counts improved; mean absolute SUM error still worsened, so no final model is selected.

**Earlier: [November 13 v2 results](docs/YEJUN_RETENTION_V2_2026-11-13.md).** Workload balancing, byte evidence and matched-coverage comparison are implemented and executed. No incremental byte-feature gain was observed; missing synthetic support limits the comparison.

**November 14:** [stage diagnosis, model-free controls and controlled GPU experiment](docs/RETENTION_DIAGNOSIS_AND_INTERVENTION_2026-11-14.md). That continuation finished without meeting its calibration criterion; seed43/44 repeats were skipped. The later output-head experiment is reported in the November 15 link below.

## What works now

- Verified native non-private seed42 model, with actual fresh CPU generation.
- Three answer sources: model Monte Carlo, one fixed generated table, and a compact protocol × destination-port summary.
- Summary support checks, fixed routing, learned source selection, and answer/abstain.
- Offline reference evaluation separated from online source selection.
- Full retained-file accounting, generation settings pinned to the fitted policy, and query-domain guard.
- Development-only fit/calibration/assessment groups and a first negative result.

Read [implementation and commands](docs/YEJUN_RETENTION_PILOT.md),
[first results](docs/YEJUN_RETENTION_PILOT_RESULTS_2026-11-12.md),
and [next experiment protocol](configs/retention/next_development_plan.json).

## Open this folder

In remote VS Code, choose **File → Add Folder to Workspace…**, then
`/home/yjlee/CSE310-yejun`. Open this file as the entry point. The original
`CSE310` and undergraduate `Main/Research` folders need no changes.

## Query the prepared server profile

```bash
cd ~/CSE310-yejun
source ~/miniforge3/etc/profile.d/conda.sh
conda activate cse310
python scripts/retention_pilot.py query --profile runs/yejun_retention_v1/profile
```

The example asks for `SUM(IN_BYTES)` for UDP/destination port 53. The retained
non-private summary returns **430535**. The model and fixed-table estimates
are also displayed. Startup includes actual model loading and three new
20k-row generations; subsequent queries in the same Python session reuse those
draws. A new CLI invocation starts a new session. No GPU is requested.

This profile is a local ignored experiment output, not a second model release.
The existing Git-tracked seed42 model remains the team integration artifact.

## Earlier gate result and remaining validation

The first gate adds **no coverage beyond the exact summary**. This is not a
demonstrated improvement over fixed routing. Inspect the workload and the
positive-support calibration errors before spending time on more training.
The November 13 follow-up added related byte-sum evidence with a new development
profile and fixed settings. It did not add safe coverage in this diagnostic.
The later diagnosis and output-head experiments are complete. The remaining
priority is the SUM absolute-error tradeoff, independent training-seed repeats,
and comparison with smaller fixed-table/summary profiles.
