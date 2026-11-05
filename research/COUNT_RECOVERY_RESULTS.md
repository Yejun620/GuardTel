# Step 6 completed under an explicit recovery amendment

**November 5, 2026. All 220 final jobs now have terminal outcomes; original scored jobs were not rerun.**

The user explicitly authorized “restart it - finish it as needed” after the reporting-only closeout. The separately sealed amendment reuses158 terminal jobs and executes only62 originally absent jobs.
This completes an **amended recovered evaluation**, not the original single uninterrupted attempt or a new untouched final. The original run, claim, reports and artifacts remain byte-identical.
See [recovery protocol](COUNT_RECOVERY_PROTOCOL.md), the preserved [interruption report](COUNT_RESULTS.md) and earlier [reporting-only closeout](COUNT_CLOSEOUT.md).

## Execution outcomes

| Phase | Declared jobs | Successful | Failure classifications |
| --- | ---: | ---: | --- |
| development | 220 | 200 | {'cap_infeasible': 20} |
| validation | 220 | 200 | {'cap_infeasible': 20} |
| final | 220 | 200 | {'cap_infeasible': 20} |

Final provenance: 158 original terminal jobs + 62 newly executed, previously unstarted jobs.
New execution segment elapsed: 337.85 seconds. Original parent process timings and continuous elapsed time remain unavailable.
The original four-hour continuous-phase limit cannot be verified after interruption. The disclosed continuation has its own14,400-second budget and unchanged300-second per-job bound. No final-error-driven settings, stopping, retries or reselection were used.
All cap-infeasible jobs remain terminal failures. Original failures were not retried. The actual status counts above, not a claim that every job succeeded, define completion.

## Frozen validation choices evaluated on final

Every choice was sealed before any final scoring and remains unchanged. MAE averages all864 final queries for each seed and then all five seeds, for full-coverage methods. Validation uses135 queries on different records/families; phase mean differences combine both changes.

| Epsilon | Cap KiB | Fixed method | Validation MAE | Final MAE | Seed MAE span | Final bytes max | Final eligible |
| --- | ---: | --- | ---: | ---: | --- | ---: | --- |
| 1 | 16 | flat | 26.0377 | 8.8901 | 8.2978–9.9070 | 5626 | True |
| 1 | 32 | flat | 26.0377 | 8.8901 | 8.2978–9.9070 | 5626 | True |
| 1 | 64 | flat | 26.0377 | 8.8901 | 8.2978–9.9070 | 5626 | True |
| 1 | 128 | pgm_marginal | 20.8432 | 7.1845 | 6.6942–7.4223 | 72850 | True |
| 2 | 16 | flat | 14.2462 | 4.7849 | 4.5053–5.3168 | 5829 | True |
| 2 | 32 | flat | 14.2462 | 4.7849 | 4.5053–5.3168 | 5829 | True |
| 2 | 64 | flat | 14.2462 | 4.7849 | 4.5053–5.3168 | 5829 | True |
| 2 | 128 | pgm_marginal | 11.3619 | 3.8332 | 3.5274–4.0035 | 72866 | True |

![Selected validation and recovered final](report/ton_count_recovery_figures/selected_validation_final.png)

## All 44 predeclared final comparators

The shared-full-grid controls use identical private input per epsilon/seed. Marginal routing/PGM form a separate measurement strategy. A cross-axis difference does not isolate inference alone.
Coverage below is the minimum across successful seeds. Covered-only route error excludes unsupported queries and must not be ranked against full-workload error. Failed configurations have unavailable errors, not zero. No final comparator replaces a sealed validation choice.

| Epsilon | Configuration | Axis | Successful seeds | Query coverage | Mean COUNT MAE | Max bytes |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 1 | flat | full | 5/5 | 1.000 | 8.8901 | 5626 |
| 1 | generator h8 | full | 5/5 | 1.000 | 1138.0642 | 9997 |
| 1 | generator h16 | full | 5/5 | 1.000 | 672.1264 | 16237 |
| 1 | hybrid h8 uniform 16KiB | full | 5/5 | 1.000 | 796.7169 | 16305 |
| 1 | hybrid h8 uniform 32KiB | full | 5/5 | 1.000 | 349.2776 | 27654 |
| 1 | hybrid h8 uniform 64KiB | full | 5/5 | 1.000 | 349.2776 | 27654 |
| 1 | hybrid h8 uniform 128KiB | full | 5/5 | 1.000 | 349.2776 | 27655 |
| 1 | hybrid h8 discrepancy 16KiB | full | 5/5 | 1.000 | 519.0419 | 16384 |
| 1 | hybrid h8 discrepancy 32KiB | full | 5/5 | 1.000 | 349.2776 | 27658 |
| 1 | hybrid h8 discrepancy 64KiB | full | 5/5 | 1.000 | 349.2776 | 27658 |
| 1 | hybrid h8 discrepancy 128KiB | full | 5/5 | 1.000 | 349.2776 | 27659 |
| 1 | hybrid h16 uniform 16KiB | full | 0/5 | — | — | — |
| 1 | hybrid h16 uniform 32KiB | full | 5/5 | 1.000 | 331.0926 | 32652 |
| 1 | hybrid h16 uniform 64KiB | full | 5/5 | 1.000 | 240.0323 | 33873 |
| 1 | hybrid h16 uniform 128KiB | full | 5/5 | 1.000 | 240.0323 | 33874 |
| 1 | hybrid h16 discrepancy 16KiB | full | 0/5 | — | — | — |
| 1 | hybrid h16 discrepancy 32KiB | full | 5/5 | 1.000 | 240.0323 | 32727 |
| 1 | hybrid h16 discrepancy 64KiB | full | 5/5 | 1.000 | 240.0323 | 33877 |
| 1 | hybrid h16 discrepancy 128KiB | full | 5/5 | 1.000 | 240.0323 | 33878 |
| 1 | pgm_full | full | 5/5 | 1.000 | 9.0727 | 122388 |
| 1 | route | marginal | 5/5 | 0.352 | 18.6199 | 7536 |
| 1 | pgm_marginal | marginal | 5/5 | 1.000 | 7.1845 | 72850 |
| 2 | flat | full | 5/5 | 1.000 | 4.7849 | 5829 |
| 2 | generator h8 | full | 5/5 | 1.000 | 1137.6329 | 9998 |
| 2 | generator h16 | full | 5/5 | 1.000 | 681.7608 | 16238 |
| 2 | hybrid h8 uniform 16KiB | full | 5/5 | 1.000 | 795.2180 | 16369 |
| 2 | hybrid h8 uniform 32KiB | full | 5/5 | 1.000 | 346.2582 | 28358 |
| 2 | hybrid h8 uniform 64KiB | full | 5/5 | 1.000 | 346.2582 | 28358 |
| 2 | hybrid h8 uniform 128KiB | full | 5/5 | 1.000 | 346.2582 | 28359 |
| 2 | hybrid h8 discrepancy 16KiB | full | 5/5 | 1.000 | 516.5530 | 16301 |
| 2 | hybrid h8 discrepancy 32KiB | full | 5/5 | 1.000 | 346.2582 | 28362 |
| 2 | hybrid h8 discrepancy 64KiB | full | 5/5 | 1.000 | 346.2582 | 28362 |
| 2 | hybrid h8 discrepancy 128KiB | full | 5/5 | 1.000 | 346.2582 | 28363 |
| 2 | hybrid h16 uniform 16KiB | full | 0/5 | — | — | — |
| 2 | hybrid h16 uniform 32KiB | full | 5/5 | 1.000 | 393.9598 | 32568 |
| 2 | hybrid h16 uniform 64KiB | full | 5/5 | 1.000 | 239.7015 | 34580 |
| 2 | hybrid h16 uniform 128KiB | full | 5/5 | 1.000 | 239.7015 | 34581 |
| 2 | hybrid h16 discrepancy 16KiB | full | 0/5 | — | — | — |
| 2 | hybrid h16 discrepancy 32KiB | full | 5/5 | 1.000 | 239.7015 | 32718 |
| 2 | hybrid h16 discrepancy 64KiB | full | 5/5 | 1.000 | 239.7015 | 34584 |
| 2 | hybrid h16 discrepancy 128KiB | full | 5/5 | 1.000 | 239.7015 | 34585 |
| 2 | pgm_full | full | 5/5 | 1.000 | 4.9587 | 123075 |
| 2 | route | marginal | 5/5 | 0.352 | 9.8849 | 7876 |
| 2 | pgm_marginal | marginal | 5/5 | 1.000 | 3.8332 | 72866 |

![Final accuracy versus retained bytes](report/ton_count_recovery_figures/accuracy_storage.png)

## Selected secondary metrics

P95 is the mean of per-seed p95 errors, not a pooled p95. Stabilized-relative MAE uses `abs(error)/max(true_count,1)`. Build/reload and serving times are stored worker measurements. Process means remain unavailable if any original seed lacks parent timing. Steady serving excludes each seed’s first answer; it excludes offline truth computation.

| Epsilon | Method | Mean seed p95 | Stabilized relative MAE | Build s | Mean serving ms/query | Steady serving ms/query | Process-timed seeds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | flat | 44.6436 | 3.6948 | 0.751 | 0.0146 | 0.0146 | 0/5 |
| 1 | pgm_marginal | 35.9013 | 3.0083 | 3.727 | 0.2179 | 0.1970 | 0/5 |
| 2 | flat | 23.7446 | 2.0005 | 0.758 | 0.0146 | 0.0145 | 0/5 |
| 2 | pgm_marginal | 18.5461 | 1.6409 | 4.351 | 0.2465 | 0.2213 | 5/5 |

## Selected final support and arity strata

Zero: true count0; rare:1–50; common:>50. These are post-hoc diagnostics of fixed queries, not inputs to selection. Empty strata have no MAE. Median error was not persisted and is not recomputed.

| Epsilon | Method | Stratum | Queries | Covered | Mean MAE |
| --- | --- | --- | ---: | ---: | ---: |
| 1 | flat | arity0 | 0 | 0 | — |
| 1 | flat | arity1 | 4 | 4 | 132.3601 |
| 1 | flat | arity2 | 48 | 48 | 40.3229 |
| 1 | flat | arity3 | 252 | 252 | 12.1720 |
| 1 | flat | arity4 | 560 | 560 | 3.8370 |
| 1 | flat | common | 82 | 82 | 46.3439 |
| 1 | flat | rare | 77 | 77 | 11.4330 |
| 1 | flat | zero | 705 | 705 | 4.2560 |
| 1 | pgm_marginal | arity0 | 0 | 0 | — |
| 1 | pgm_marginal | arity1 | 4 | 4 | 97.4889 |
| 1 | pgm_marginal | arity2 | 48 | 48 | 30.7242 |
| 1 | pgm_marginal | arity3 | 252 | 252 | 9.8712 |
| 1 | pgm_marginal | arity4 | 560 | 560 | 3.3128 |
| 1 | pgm_marginal | common | 82 | 82 | 36.3380 |
| 1 | pgm_marginal | rare | 77 | 77 | 10.3608 |
| 1 | pgm_marginal | zero | 705 | 705 | 3.4467 |
| 2 | flat | arity0 | 0 | 0 | — |
| 2 | flat | arity1 | 4 | 4 | 70.9766 |
| 2 | flat | arity2 | 48 | 48 | 21.5666 |
| 2 | flat | arity3 | 252 | 252 | 6.5589 |
| 2 | flat | arity4 | 560 | 560 | 2.0754 |
| 2 | flat | common | 82 | 82 | 24.5247 |
| 2 | flat | rare | 77 | 77 | 6.4698 |
| 2 | flat | zero | 705 | 705 | 2.3049 |
| 2 | pgm_marginal | arity0 | 0 | 0 | — |
| 2 | pgm_marginal | arity1 | 4 | 4 | 50.5859 |
| 2 | pgm_marginal | arity2 | 48 | 48 | 16.0276 |
| 2 | pgm_marginal | arity3 | 252 | 252 | 5.2827 |
| 2 | pgm_marginal | arity4 | 560 | 560 | 1.8018 |
| 2 | pgm_marginal | common | 82 | 82 | 18.6109 |
| 2 | pgm_marginal | rare | 77 | 77 | 5.9945 |
| 2 | pgm_marginal | zero | 705 | 705 | 1.8783 |

## Selected final seeds

| Epsilon | Method | Seed | COUNT MAE | Complete bytes | Provenance |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | flat | 7 | 8.2978 | 5560 | reused_original_terminal |
| 1 | flat | 17 | 9.9070 | 5486 | reused_original_terminal |
| 1 | flat | 27 | 8.4684 | 5597 | reused_original_terminal |
| 1 | flat | 37 | 9.0382 | 5626 | reused_original_terminal |
| 1 | flat | 47 | 8.7390 | 5466 | reused_original_terminal |
| 1 | pgm_marginal | 7 | 6.6942 | 72844 | reused_original_terminal |
| 1 | pgm_marginal | 17 | 7.3824 | 72827 | reused_original_terminal |
| 1 | pgm_marginal | 27 | 7.3414 | 72839 | reused_original_terminal |
| 1 | pgm_marginal | 37 | 7.0822 | 72829 | reused_original_terminal |
| 1 | pgm_marginal | 47 | 7.4223 | 72850 | reused_original_terminal |
| 2 | flat | 7 | 4.5053 | 5829 | reused_original_terminal |
| 2 | flat | 17 | 5.3168 | 5738 | reused_original_terminal |
| 2 | flat | 27 | 4.5518 | 5748 | reused_original_terminal |
| 2 | flat | 37 | 4.8350 | 5795 | reused_original_terminal |
| 2 | flat | 47 | 4.7155 | 5770 | reused_original_terminal |
| 2 | pgm_marginal | 7 | 3.5274 | 72802 | new_previously_unstarted |
| 2 | pgm_marginal | 17 | 3.8593 | 72790 | new_previously_unstarted |
| 2 | pgm_marginal | 27 | 3.9567 | 72866 | new_previously_unstarted |
| 2 | pgm_marginal | 37 | 3.8192 | 72803 | new_previously_unstarted |
| 2 | pgm_marginal | 47 | 4.0035 | 72810 | new_previously_unstarted |

## Evidence and claim boundaries

Original plan SHA-256: `8651e02c9c24f0d6e39f850c114c11627615f62a96c1e04edab58347f24a2ce9`.
Unchanged selection SHA-256: `6384501894366a2c76e49f9cc0e07b35b46dcb985bff251ecae6c877863a830c`.
Recovery amendment SHA-256: `558ddd80ec33b24c457a48f6e10ca35eea35b70fbc8e5e5ab7bf9b936b674c9a`.
Recovered final report SHA-256: `cd4e73e4c47e320dde1083b04b5a9a9221326fa2ff9d6819129dcb388f13c0ea`.

- The post-interruption protocol amendment is explicit. Earlier interrupted outputs were not phase-sealed at the time; their bytes were captured and bound before remaining jobs ran. This is not a new independent final.
- Count-only four-field categorical encoding, public clipping/grouping, public fixed N=50,000 and record-index-disjoint blocks do not establish chronological/independent traffic or user/IP privacy.
- Pinned MBI is actual Private-PGM-family inference; AIM is unexecuted. The categorical CE+KL generator reuses upstream architecture with fixed small widths/training, not the full PrvTel pipeline. Its observed Torch zero-element warnings remain in logs; architecture/settings were not repaired or retuned after scoring.
- Seeded research releases, exact validation-error selection and offline oracles do not establish certified end-to-end DP. Alternative arms/seeds are not jointly publishable at one printed epsilon. No new DP algorithm or state-of-the-art claim follows.
- All final records/queries are now spent. Future tuning must acknowledge reuse and use an honestly new protocol for any fresh evaluation claim.
- Earlier CIDDS COUNT/SUM studies and team GuardTel evaluations remain separate and were not rerun.
- The export uses saved metrics and hashes only, without new fitting, predictions or rescoring. Public manifests omit raw data, models and per-query truths/predictions. Fresh-checkout full-result regeneration remains unproven.
