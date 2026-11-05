# NF-ToN-IoT count-retention: interrupted final attempt

**Step 6 is incomplete. Development, validation and selection are sealed; final is interrupted and closed.**

The final controller PID no longer exists. No final report or final seal exists. The cause of the stop is unconfirmed.
No phase was restarted, no final claim cleared, and no settings or validation choices changed.
The frozen protocol consumes the final block on its first attempt, including failure. All rows in that block must be treated as spent.

Plan SHA-256: `8651e02c9c24f0d6e39f850c114c11627615f62a96c1e04edab58347f24a2ce9`.
Selection SHA-256: `6384501894366a2c76e49f9cc0e07b35b46dcb985bff251ecae6c877863a830c`.

## Sealed execution

| Phase | Declared jobs | Successful | Cap-infeasible | Elapsed seconds |
| --- | ---: | ---: | ---: | ---: |
| development | 220 | 200 | 20 | 653.98 |
| validation | 220 | 200 | 20 | 680.94 |

The 20 cap-infeasible jobs in each sealed phase are width-16 hybrids at 16 KiB (two policies, two epsilons, five seeds).

## Final interruption inventory

Declared jobs: 220. Observed file statuses: `{'result_present_unsealed': 148, 'cap_infeasible_unsealed': 10, 'not_started': 62}`.

These final files have no phase seal. Their hashes are preserved in the export manifest; their errors are not aggregated, ranked or plotted.
Result presence is a file-status observation, not acceptance of a completed final evaluation.

## Frozen validation choices

MAE below is validation COUNT error averaged over five predetermined seeds and 135 validation queries. It is not a final result.

| Epsilon | Cap KiB | Validation choice | Validation MAE | Maximum validation bytes |
| --- | ---: | --- | ---: | ---: |
| 1 | 16 | flat (`flat-4fa78cdca99b747e`) | 26.0377 | 5576 |
| 1 | 32 | flat (`flat-4fa78cdca99b747e`) | 26.0377 | 5576 |
| 1 | 64 | flat (`flat-4fa78cdca99b747e`) | 26.0377 | 5576 |
| 1 | 128 | pgm_marginal (`pgm_marginal-735291decadbd537`) | 20.8432 | 72828 |
| 2 | 16 | flat (`flat-a2266cf899ad1b86`) | 14.2462 | 5881 |
| 2 | 32 | flat (`flat-a2266cf899ad1b86`) | 14.2462 | 5881 |
| 2 | 64 | flat (`flat-a2266cf899ad1b86`) | 14.2462 | 5881 |
| 2 | 128 | pgm_marginal (`pgm_marginal-bd113480dac70003`) | 11.3619 | 72847 |

Flat was selected at 16/32/64 KiB and marginal Private-PGM at 128 KiB for both epsilons. No generator or hybrid was selected.
This supports a validation-stage observation only. A final generalization claim or final winner is unavailable.

## Validation figure and evidence

![Validation accuracy and storage](report/ton_count_figures/validation_accuracy_storage.png)

Aggregate sealed evidence and hashes: `research/report/ton_count_figures/source_manifest.json`.
Local per-job results, raw source and oracles remain under ignored `research/runs/`; they are excluded from the Git review package.

## Boundaries and next decision

- Do not retry this attempt or reuse rows `[100000,150000)` as an untouched final, even under a new run name.
- A follow-up needs a new explicit protocol and unused evaluation block/data. Preserve this failed attempt and use a controller that survives chat interruption.
- No new DP algorithm, full PrvTel reproduction, AIM evaluation or certified end-to-end DP is established.
- The generator is an upstream-architecture categorical CE+KL adaptation. Full-grid controls share one noisy input; marginal strategies form a separate comparison axis.
- Fixed public N=50,000, seeded research noise and exact validation-error selection are not a deployable single-epsilon release.
- Record-index blocks are disjoint but are not necessarily chronological or independent; query-family/arity mixtures differ.
- Earlier CIDDS findings and team GuardTel evaluations remain separate and were not rerun.
