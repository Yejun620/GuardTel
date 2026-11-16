# Simple versus learned gate with retained evidence: results

Fresh query development on one fixed tree and exact summary; no refitting or rebuilding.

| Fixed policy | Answers /360 | Serious | Within tolerance | Error rate | Retained bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| answer_all | 335 | 82 | 253 | 24.48% | 95,204 |
| simple_summary_fallback | 219 | 4 | 215 | 1.83% | 234,613 |
| simple_summary_veto | 156 | 4 | 152 | 2.56% | 234,613 |
| simple_variance | 160 | 8 | 152 | 5.00% | 95,204 |
| summary_only | 133 | 0 | 133 | 0.00% | 195,746 |
| learned_guardtel | 167 | 12 | 155 | 7.19% | 1,319,500 |
| learned_summary_fallback | 220 | 3 | 217 | 1.36% | 1,458,909 |
| learned_summary_veto | 158 | 3 | 155 | 1.90% | 1,458,909 |

## Native errors on each answered set

| Policy | COUNT MAE (flows) | SUM MAE (bytes) | MEAN MAE (ms) |
| --- | ---: | ---: | ---: |
| answer_all | 187.13 | 3,711,180.40 | 79,894.41 |
| simple_summary_fallback | 196.30 | 80,266.39 | 25,314.05 |
| simple_summary_veto | 249.72 | 132,933.20 | 43,083.26 |
| simple_variance | 246.97 | 130,322.38 | 56,201.65 |
| summary_only | 0.00 | 0.00 | 0.00 |
| learned_guardtel | 235.08 | 271,493.93 | 42,713.72 |
| learned_summary_fallback | 183.77 | 144,171.48 | 23,409.55 |
| learned_summary_veto | 237.76 | 279,332.24 | 33,239.08 |

## Scope and costs

All1,904 previous canonical definitions are excluded. The public mix again has aligned, partial and unsupported slices, with powers-of-two numeric thresholds favoring the tree bins. The archive and families were previously inspected. This is fresh-query development, not an independent-data final, arbitrary workload generalization, statistical significance or privacy guarantee.

Primary comparison: simple_summary_fallback versus learned_summary_fallback. Both use identical fresh samples verified by five batch hashes and exact primary-feature equality. Fixed thresholds, tree, evidence and learned parameters are unchanged. The5% answered-error target is descriptive, not a future risk bound. Serious error remains more than50% stabilized relative error or answered undefined truth. Within tolerance is not exact correctness. All policies/slices and native errors are reported.

The simple process runs with site packages disabled and is forbidden from opening learned parameters or auxiliary tables. The learned process additionally reads the fixed PrvTel seed43/44 outputs. Per-arm byte accounting uses explicit source-file inventories and artifact bytes, unlike the prior conservative all-source charge; do not interpret cross-study byte differences as model compression. All policies share a48MiB ceiling. The simple process reports five arms; the learned control reuses the prior six-arm freezer internally and reports three. One process per role provides local batch time/peak-RSS observations, not a repeated latency benchmark. Historical training/calibration costs remain sunk and unavailable, not zero.

The exact nonprivate summary is valid only for its original archive. Neither API nor any previous final is changed. The completed attempt is closed to repetition or retuning.

Source freeze: `871b64823a96d40950f873d5e5b6eb8a0429a173`.

[Protocol](SIMPLE_EVIDENCE_PROTOCOL.md) · [Aggregate evidence](results/simple_evidence_v1/summary.json)
