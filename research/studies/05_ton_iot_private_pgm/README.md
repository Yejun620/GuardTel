# 05 · NF-ToN-IoT and actual Private-PGM comparison

**Question:** When do graphical inference from private marginals, corrected flat summaries or a compact generator best preserve conditional counts under complete storage caps?

**Finding:** Fixed validation choices stayed eligible on final: flat at16/32/64KiB scored8.8901 /4.7849 COUNT MAE at epsilon1 /2; marginal PGM at128KiB scored7.1845 /3.8332. No tested generator/hybrid beat flat on this frozen grid.

**Scope/status:** Completed count-only NF-ToN-IoT study under an explicit post-interruption recovery amendment. All220 final jobs are terminal:200 successful,20 cap-infeasible. Recovery reused158 terminal outputs and executed only62 previously absent jobs, with no tuning or reselection.

## Read in this order

1. [NF_TON_IOT_DATA.md](data/NF_TON_IOT_DATA.md) — source provenance and schema
2. [PGM_FEASIBILITY.md](methods/PGM_FEASIBILITY.md) — actual pinned MBI integration
3. [PGM_NEXT_PROTOCOL.md](protocols/PGM_NEXT_PROTOCOL.md) — comparison scope and current status
4. [COUNT_ADAPTERS.md](methods/COUNT_ADAPTERS.md) — flat, route and PGM serving formats
5. [GENERATOR_ADAPTERS.md](methods/GENERATOR_ADAPTERS.md) — categorical generator adaptation and common private input
6. [TON_WORKLOAD.md](protocols/TON_WORKLOAD.md) — public query-family splits
7. [COUNT_RUNNER.md](protocols/COUNT_RUNNER.md) — grid, caps, selection and gates
8. [COUNT_FREEZE_REVIEW.md](../../COUNT_FREEZE_REVIEW.md) — immutable pre-execution review
9. [COUNT_RECOVERY_PROTOCOL.md](../../COUNT_RECOVERY_PROTOCOL.md) — explicit recovery deviation and safeguards
10. [COUNT_RECOVERY_RESULTS.md](../../COUNT_RECOVERY_RESULTS.md) — completed final comparison
11. [README.md](results/README.md) — interruption and reporting-only history

## Associated implementation

These files retain their original paths because completed experiments bind their locations and bytes.

| File | Role |
| --- | --- |
| [nf_ton_iot.py](../../nf_ton_iot.py) | Source checks/encoding and bounded loader |
| [count_adapters.py](../../count_adapters.py) | Flat, route and actual MBI adapters |
| [generator_adapters.py](../../generator_adapters.py) | Categorical VAE/hybrid adaptation |
| [ton_workload.py](../../ton_workload.py) | Public workload compiler |
| [count_runner.py](../../count_runner.py) | Original frozen runner |
| [count_recovery.py](../../count_recovery.py) | Separately frozen no-replay continuation |
| [test_retention_count_recovery.py](../../../tests/test_retention_count_recovery.py) | Synthetic recovery/no-replay tests |

## Frozen records and shared context

- [plan.json](../../frozen/ton-count-real-v1/plan.json) — original public plan
- [amendment.json](../../frozen/ton-count-final-recovery-v1/amendment.json) — separate recovery binding
- [manifest.json](../../workloads/ton-count-v1/manifest.json) — public workload manifest
- [source_manifest.json](../../report/ton_count_recovery_figures/source_manifest.json) — completed final figures and aggregate provenance

The original final controller stopped after158 jobs; original parent elapsed/process timings remain unavailable. The recovery is explicitly amended, not a fresh independent final. AIM is unexecuted. This is not full PrvTel reproduction or certified end-to-end DP. The separate team GuardTel NF-UNSW project is outside this study.

Use these records to inspect completed work. Do not rerun scored final evaluations, retune settings or alter recorded claims while treating them as untouched.

[All studies](../README.md) · [Research index](../../README.md) · [File structure](../../FILE_STRUCTURE.md)
