# V2 CPU review results and GPU reservation — October 31, 2026

CPU steps 1–3 completed; all 16 regressions passed before launch. The selected internal research variant passed the predefined CPU admission gates. This is development-only selection on raw oracle diagnostics; no final-query or certified DP claim.

| Profile | Rows | Mean relative error, 5 queries | Maximum common COUNT error | IN_BYTES SUM error |
|---|---:|---:|---:|---:|
| wide_control | 2,048 | 791701.50% | 99.38% | 3958127.02% |
| wide_control | 20,000 | 281089.26% | 85.08% | 1405217.03% |
| grouped_16m | 2,048 | 39.13% | 77.80% | 50.65% |
| grouped_16m | 20,000 | 17.87% | 76.13% | 8.83% |
| grouped_1m | 2,048 | 26.09% | 40.43% | 52.26% |
| grouped_1m | 20,000 | 2.32% | 0.96% | 9.04% |
| grouped_16m_marginal | 2,048 | 18.11% | 25.62% | 45.88% |
| grouped_16m_marginal | 20,000 | 6.59% | 17.21% | 13.08% |

Selected: **grouped_1m**, 20k development score **2.32%**. The related 2,048-row case is used only for the two-epoch plumbing check.

## Selected preprocessing, before VAE training

| Development query | Original reference | Sanitized estimate | Relative error |
|---|---:|---:|---:|
| tcp | 15,311 | 15,458 | 0.96% |
| udp | 4,566 | 4,542 | 0.53% |
| udp_destination_53 | 3,063 | 3,088 | 0.82% |
| udp_in_bytes_under_1024 | 4,538 | 4,525 | 0.29% |
| sum_in_bytes | 98,737,474 | 89,816,083 | 9.04% |

The public IN_BYTES cap is 1,048,575. Clipping alone removes **13.87%** of the original sum. The score above uses the original unmodified reference, not clipped truth. Noise and postprocessing partially offset that clipping in this draw; this should not be interpreted as removal of clipping bias.

One fresh mechanism draw was run per profile/size. Selection among candidates using the same development score is optimistic. The 2.32% score is **preprocessing fidelity, not VAE accuracy** or a held-out result. Broad comparisons also change multiple design choices, so this is not a causal ablation. Rare-protocol fidelity is sacrificed by TCP/UDP/OTHER grouping.

## GPU queue

- Detached tmux session: `cse310-prvtel-v2-plan`.
- 4: 2,048-row, two-epoch smoke completed. Checkpoint reload, schema and finite checks passed; sampled process peak 292 MiB. Its developmental model error remains high (68.33% mean after only two epochs).
- 5: 20,000-row, 100-epoch seed42 training started after that smoke passed.
- 6: seed43 and then seed44 are queued, sequentially, using the same sanitized 20k CSV.
- The existing SDT research process remained active; both were observed concurrently. Initial current PrvTel memory was 236 MiB. Each job has a 1 GiB PyTorch allocator cap plus CUDA context and waits for >=2 GiB free memory.
- A failure stops the queue. No outputs are overwritten and no independent privacy preprocessing is repeated for the GPU seeds.
- Live machine state: `runs/nf_unsw_nb15_v2/privacy_v2_plan_2026-10-31/status.json`. GPU Monitor contains every stage.
- When all repetitions finish, `comparison.json` and `report.md` are written automatically in that run directory.

## Privacy review and next interpretation

Each candidate mechanism keeps the ideal conditional epsilon allocation at 2. The eight new trials total 16 in these conditional allocations; together with the preceding v1 variant the recorded subtotal is 18. This is not a global end-to-end DP guarantee: raw-oracle candidate selection is outside DP postprocessing, earlier native runs were not validated DP, and floating-point/RNG implementation review remains open. No result has been published externally.

Full domain, sensitivity derivation, budgets and execution policy: [PRIVACY_V2_PLAN_2026-10-31.md](PRIVACY_V2_PLAN_2026-10-31.md).
