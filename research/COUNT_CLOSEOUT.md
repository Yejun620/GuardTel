# Step 6 reporting closeout: NF-ToN-IoT count retention

**Reporting complete · November 5, 2026. The final evaluation remains interrupted and incomplete.**

The user chose to finish reporting the interrupted run only. No replacement experiment, retry or new final block is authorized by this closeout.
Development, validation and selection are sealed. The final attempt is closed without a phase report/seal; its partial errors are not used here.

The useful result is a validation-stage comparison: flat summaries were selected at 16/32/64 KiB, and marginal Private-PGM at 128 KiB, for both epsilons.
No generator or hybrid was selected. This supplies no completed final generalization result and establishes no new algorithmic or end-to-end DP claim.

## Execution disposition

| Item | Disposition |
| --- | --- |
| Development | Complete sealed grid: 220 jobs; 200 successful, 20 cap-infeasible |
| Validation | Complete sealed grid: 220 jobs; 200 successful, 20 cap-infeasible |
| Selection | Sealed once, unchanged; eight epsilon/cap choices |
| Final | Interrupted: 148 unsealed result files, 10 cap-infeasible logs, 62 jobs not started |
| Final report/seal | Absent; no completed final winner or pooled partial-final result |
| Further evaluation | None; the original final block remains spent |

The cause of the controller stop is unconfirmed. The missing final report also means parent-recorded final process timings cannot be reconstructed faithfully.
The preserved [interruption report](COUNT_RESULTS.md) and its hash inventory record the observed failure. Its earlier “step 6 incomplete” wording describes execution, not this reporting closeout.

## Fixed scope and evidence

- Individual checksum-bound NF-ToN-IoT archive; four public grouped/clipped categorical fields, 8,568 cells, public N=50,000 per block.
- File-order rows: development `[0,50000)`, validation `[50000,100000)`, spent final `[100000,150000)`. These are record-index splits, not necessarily independent or chronological traffic.
- Public workload: 201 development, 135 validation, 864 final definitions. Field families are disjoint; all four-field definitions are final-only.
- Six arms, 44 configurations, epsilons 1 and 2, seeds 7/17/27/37/47; widths, policies, caps, iterations and training settings remain frozen.
- The pinned authors’ MBI estimator is actually executed in sealed development/validation. AIM is not executed. The neural arm is a categorical CE+KL adaptation of the upstream architecture, not full published PrvTel.
- This closeout reads stored sealed aggregate metrics only. Median error was not persisted by the frozen evaluator and is unavailable here; no per-query rescore is performed.

Plan SHA-256: `8651e02c9c24f0d6e39f850c114c11627615f62a96c1e04edab58347f24a2ce9`.
Selection SHA-256: `6384501894366a2c76e49f9cc0e07b35b46dcb985bff251ecae6c877863a830c`.

## Validation choices and storage tradeoff

All numbers in the remaining tables and figures are validation results. MAE is averaged over all 135 queries for each seed, then over all five seeds. N-normalized MAE is MAE/50,000.

| Epsilon | Selected at caps KiB | Method | Mean MAE | MAE/N | Seed MAE span | Max complete bytes |
| --- | --- | --- | ---: | ---: | --- | ---: |
| 1 | 128 | pgm_marginal | 20.8432 | 0.0004169 | 19.1464–22.0132 | 72828 |
| 1 | 16, 32, 64 | flat | 26.0377 | 0.0005208 | 23.5903–28.6796 | 5576 |
| 2 | 128 | pgm_marginal | 11.3619 | 0.0002272 | 10.1755–12.0653 | 72847 |
| 2 | 16, 32, 64 | flat | 14.2462 | 0.0002849 | 13.0687–15.7167 | 5881 |

Marginal PGM uses different private measurements from flat. Its validation advantage therefore concerns the full measurement strategy plus inference, not an isolated estimator improvement on identical inputs.
The full-grid PGM control shares the flat/generator/hybrid measurement axis and did not displace flat in the sealed selection.
The small fixed neural training settings were not retuned. These results cannot establish that generators or hybrids generally fail.

![Selected validation choices](report/ton_count_figures/selected_validation.png)

## All 44 predeclared validation configurations

`full` means the shared full-grid input; `marginal` means the separate low-dimensional strategy. Eligible caps apply the frozen all-seed, byte and public-schema requirements, not a new selection rule.
All successful route jobs answer validation queries, but triple-only routing fails the full public schema because it cannot answer four-field queries. It is diagnostic-only.
Failed jobs have no utility or retained-byte metric; “—” is unavailable, not zero.

| Epsilon | Configuration | Axis | Successful seeds | MAE | Max bytes | Query coverage | Eligible caps KiB |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| 1 | flat | full | 5/5 | 26.0377 | 5576 | 1.000 | 16, 32, 64, 128 |
| 1 | generator h8 | full | 5/5 | 3145.5419 | 9996 | 1.000 | 16, 32, 64, 128 |
| 1 | generator h16 | full | 5/5 | 1697.4389 | 16226 | 1.000 | 16, 32, 64, 128 |
| 1 | hybrid h8 uniform 16KiB | full | 5/5 | 987.5356 | 16376 | 1.000 | 16 |
| 1 | hybrid h8 uniform 32KiB | full | 5/5 | 26.0377 | 27601 | 1.000 | 32 |
| 1 | hybrid h8 uniform 64KiB | full | 5/5 | 26.0377 | 27601 | 1.000 | 64 |
| 1 | hybrid h8 uniform 128KiB | full | 5/5 | 26.0377 | 27602 | 1.000 | 128 |
| 1 | hybrid h8 discrepancy 16KiB | full | 5/5 | 1121.1399 | 16384 | 1.000 | 16 |
| 1 | hybrid h8 discrepancy 32KiB | full | 5/5 | 26.0377 | 27605 | 1.000 | 32 |
| 1 | hybrid h8 discrepancy 64KiB | full | 5/5 | 26.0377 | 27605 | 1.000 | 64 |
| 1 | hybrid h8 discrepancy 128KiB | full | 5/5 | 26.0377 | 27606 | 1.000 | 128 |
| 1 | hybrid h16 uniform 16KiB | full | 0/5 | — | — | — | none |
| 1 | hybrid h16 uniform 32KiB | full | 5/5 | 26.0377 | 32520 | 1.000 | 32 |
| 1 | hybrid h16 uniform 64KiB | full | 5/5 | 26.0377 | 33827 | 1.000 | 64 |
| 1 | hybrid h16 uniform 128KiB | full | 5/5 | 26.0377 | 33828 | 1.000 | 128 |
| 1 | hybrid h16 discrepancy 16KiB | full | 0/5 | — | — | — | none |
| 1 | hybrid h16 discrepancy 32KiB | full | 5/5 | 26.0377 | 32744 | 1.000 | 32 |
| 1 | hybrid h16 discrepancy 64KiB | full | 5/5 | 26.0377 | 33831 | 1.000 | 64 |
| 1 | hybrid h16 discrepancy 128KiB | full | 5/5 | 26.0377 | 33832 | 1.000 | 128 |
| 1 | pgm_full | full | 5/5 | 26.2954 | 123575 | 1.000 | 128 |
| 1 | route | marginal | 5/5 | 27.5463 | 7353 | 1.000 | none |
| 1 | pgm_marginal | marginal | 5/5 | 20.8432 | 72828 | 1.000 | 128 |
| 2 | flat | full | 5/5 | 14.2462 | 5881 | 1.000 | 16, 32, 64, 128 |
| 2 | generator h8 | full | 5/5 | 3144.0659 | 9995 | 1.000 | 16, 32, 64, 128 |
| 2 | generator h16 | full | 5/5 | 1690.6025 | 16227 | 1.000 | 16, 32, 64, 128 |
| 2 | hybrid h8 uniform 16KiB | full | 5/5 | 1192.0492 | 16253 | 1.000 | 16 |
| 2 | hybrid h8 uniform 32KiB | full | 5/5 | 14.2462 | 28515 | 1.000 | 32 |
| 2 | hybrid h8 uniform 64KiB | full | 5/5 | 14.2462 | 28515 | 1.000 | 64 |
| 2 | hybrid h8 uniform 128KiB | full | 5/5 | 14.2462 | 28516 | 1.000 | 128 |
| 2 | hybrid h8 discrepancy 16KiB | full | 5/5 | 1113.0643 | 16342 | 1.000 | 16 |
| 2 | hybrid h8 discrepancy 32KiB | full | 5/5 | 14.2462 | 28519 | 1.000 | 32 |
| 2 | hybrid h8 discrepancy 64KiB | full | 5/5 | 14.2462 | 28519 | 1.000 | 64 |
| 2 | hybrid h8 discrepancy 128KiB | full | 5/5 | 14.2462 | 28520 | 1.000 | 128 |
| 2 | hybrid h16 uniform 16KiB | full | 0/5 | — | — | — | none |
| 2 | hybrid h16 uniform 32KiB | full | 5/5 | 14.2462 | 32699 | 1.000 | 32 |
| 2 | hybrid h16 uniform 64KiB | full | 5/5 | 14.2462 | 34734 | 1.000 | 64 |
| 2 | hybrid h16 uniform 128KiB | full | 5/5 | 14.2462 | 34735 | 1.000 | 128 |
| 2 | hybrid h16 discrepancy 16KiB | full | 0/5 | — | — | — | none |
| 2 | hybrid h16 discrepancy 32KiB | full | 5/5 | 14.2462 | 32764 | 1.000 | 32 |
| 2 | hybrid h16 discrepancy 64KiB | full | 5/5 | 14.2462 | 34738 | 1.000 | 64 |
| 2 | hybrid h16 discrepancy 128KiB | full | 5/5 | 14.2462 | 34739 | 1.000 | 128 |
| 2 | pgm_full | full | 5/5 | 15.0381 | 124868 | 1.000 | 128 |
| 2 | route | marginal | 5/5 | 14.7859 | 7872 | 1.000 | none |
| 2 | pgm_marginal | marginal | 5/5 | 11.3619 | 72847 | 1.000 | 128 |

## Failures and coverage

Each sealed phase has exactly 20 cap-infeasible jobs: width-16 hybrids at 16 KiB, two policies × two epsilons × five seeds. Complete generator-plus-hybrid metadata cannot fit. They were not trimmed, replaced, retried or excluded from the grid.
The remaining 200 jobs per phase succeeded; no other failure or timeout classification is present in their sealed worker logs.
Eligibility requires all five seeds, finite answers to all role queries, full public query-schema coverage and complete retained bytes within the cap. Diagnostic route eligibility is denied independently of its validation coverage.

## Selected secondary metrics and timing

P95 is the average of five per-seed p95 errors, not the p95 of pooled errors. Stabilized relative error uses `abs(error)/max(true_count,1)`. Build time includes worker initialization and retained reload. Process time also includes interpreter startup. Serving times omit offline truths; steady serving excludes each seed’s first answer. Timings are descriptive measurements on this host.

| Epsilon | Method | Mean seed p95 | Stabilized relative MAE | Build s | Process s | Mean serving ms/query | Steady serving ms/query |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | pgm_marginal | 77.4093 | 6.5277 | 3.651 | 4.101 | 0.5237 | 0.3598 |
| 1 | flat | 100.3152 | 8.1637 | 0.620 | 0.882 | 0.0171 | 0.0168 |
| 2 | pgm_marginal | 40.5203 | 3.7349 | 3.574 | 4.025 | 0.5072 | 0.3504 |
| 2 | flat | 55.4598 | 4.5598 | 0.639 | 0.909 | 0.0173 | 0.0170 |

## Selected validation support and arity strata

Zero: true count 0; rare: 1–50; common: >50. Strata are post-hoc descriptive oracle diagnostics and did not choose query families or amend the frozen rule. Query counts repeat across seeds; displayed MAE averages the seed-level stratum MAEs. Empty strata have no error value.

| Epsilon | Method | Stratum | Queries | Covered | Mean MAE |
| --- | --- | --- | ---: | ---: | ---: |
| 1 | pgm_marginal | arity0 | 0 | 0 | — |
| 1 | pgm_marginal | arity1 | 7 | 7 | 54.2181 |
| 1 | pgm_marginal | arity2 | 48 | 48 | 29.3934 |
| 1 | pgm_marginal | arity3 | 80 | 80 | 12.7927 |
| 1 | pgm_marginal | arity4 | 0 | 0 | — |
| 1 | pgm_marginal | common | 31 | 31 | 50.4096 |
| 1 | pgm_marginal | rare | 29 | 29 | 14.0270 |
| 1 | pgm_marginal | zero | 75 | 75 | 11.2580 |
| 1 | flat | arity0 | 0 | 0 | — |
| 1 | flat | arity1 | 7 | 7 | 66.4926 |
| 1 | flat | arity2 | 48 | 48 | 38.0615 |
| 1 | flat | arity3 | 80 | 80 | 15.2835 |
| 1 | flat | arity4 | 0 | 0 | — |
| 1 | flat | common | 31 | 31 | 64.9016 |
| 1 | flat | rare | 29 | 29 | 15.1942 |
| 1 | flat | zero | 75 | 75 | 14.1667 |
| 2 | pgm_marginal | arity0 | 0 | 0 | — |
| 2 | pgm_marginal | arity1 | 7 | 7 | 27.8937 |
| 2 | pgm_marginal | arity2 | 48 | 48 | 15.9609 |
| 2 | pgm_marginal | arity3 | 80 | 80 | 7.1559 |
| 2 | pgm_marginal | arity4 | 0 | 0 | — |
| 2 | pgm_marginal | common | 31 | 31 | 26.5456 |
| 2 | pgm_marginal | rare | 29 | 29 | 7.8723 |
| 2 | pgm_marginal | zero | 75 | 75 | 6.4352 |
| 2 | flat | arity0 | 0 | 0 | — |
| 2 | flat | arity1 | 7 | 7 | 35.5169 |
| 2 | flat | arity2 | 48 | 48 | 20.8170 |
| 2 | flat | arity3 | 80 | 80 | 8.4426 |
| 2 | flat | arity4 | 0 | 0 | — |
| 2 | flat | common | 31 | 31 | 35.0345 |
| 2 | flat | rare | 29 | 29 | 8.3727 |
| 2 | flat | zero | 75 | 75 | 7.9248 |

## Selected validation seeds

Every predetermined seed is shown; no confidence interval or best-seed choice is inferred.

| Epsilon | Method | Seed | COUNT MAE | Complete bytes |
| --- | --- | ---: | ---: | ---: |
| 1 | pgm_marginal | 7 | 19.1464 | 72823 |
| 1 | pgm_marginal | 17 | 20.5718 | 72821 |
| 1 | pgm_marginal | 27 | 21.2116 | 72828 |
| 1 | pgm_marginal | 37 | 21.2729 | 72809 |
| 1 | pgm_marginal | 47 | 22.0132 | 72797 |
| 1 | flat | 7 | 23.5903 | 5520 |
| 1 | flat | 17 | 28.6796 | 5410 |
| 1 | flat | 27 | 24.4449 | 5496 |
| 1 | flat | 37 | 27.3009 | 5576 |
| 1 | flat | 47 | 26.1725 | 5409 |
| 2 | pgm_marginal | 7 | 10.1755 | 72847 |
| 2 | pgm_marginal | 17 | 11.2001 | 72790 |
| 2 | pgm_marginal | 27 | 11.5999 | 72781 |
| 2 | pgm_marginal | 37 | 11.7686 | 72785 |
| 2 | pgm_marginal | 47 | 12.0653 | 72813 |
| 2 | flat | 7 | 13.0687 | 5858 |
| 2 | flat | 17 | 15.7167 | 5804 |
| 2 | flat | 27 | 13.2562 | 5795 |
| 2 | flat | 37 | 14.8298 | 5881 |
| 2 | flat | 47 | 14.3597 | 5822 |

## Claims retained and claims unavailable

- Retained: fixed-cap validation favored simple summaries at smaller caps and marginal PGM at 128 KiB. No tested generator/hybrid was validation-selected.
- Unavailable: completed final performance, a final ranking, confirmation on four-field final queries, or a generalization claim based on this interrupted run.
- Unavailable: a new DP algorithm, state-of-the-art superiority, full original PrvTel numerical reproduction or an AIM comparison.
- Privacy: ideal primitive replacement sensitivity 2 and public fixed N underlie the epsilon ledger. Seeded offline releases, exact validation-error selection and oracle outputs do not constitute certified end-to-end DP. Alternative arms/seeds are not jointly publishable at one printed epsilon.
- Earlier CIDDS COUNT/SUM studies use different data blocks and estimands. Their findings remain separate from this count-only study and from the team’s GuardTel gate.

## Closeout and reproducibility

No further scoring is part of this step. The original final block stays consumed and all failed/infeasible outcomes remain in the record. Any future fresh evaluation requires a separately authorized and frozen protocol.
The frozen source/environment, earlier artifacts, original claim and selection are verified unchanged. Report/figure hashes and exact sealed input bindings are in `research/report/ton_count_figures/closeout_manifest.json`.
The candidate exporter supplies an exact research-only Git review package. It excludes raw source, serving artifacts, per-query truths/predictions and all ignored runs; it does not stage, commit or push.
Rebuilding these reports needs the preserved local run artifacts and exact combined environment. Public hashes alone cannot reconstruct omitted records/models/results; clean-checkout software tests do not demonstrate full real-result regeneration.
