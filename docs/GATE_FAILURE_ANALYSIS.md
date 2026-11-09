# Calibration failure analysis

Post hoc diagnosis of the existing calibration run only. No threshold search, new inference, validation-label analysis or final scoring.

The recorded `combined;target=0.5` policy is unchanged: minimum batch support 0, maximum relative SE 0.02.
It answers 104/180 (57.8%); serious errors among its answers are 28/104 (26.9%).
Answer-all defines 150/180 estimates, with 60/150 (40.0%) serious errors. Undefined estimates remain coverage failures.

These are calibration diagnostics on the same labels used in the earlier fit, not new generalization evidence. Serious error retains the original >50% stabilized relative-error definition with floor1; an answered undefined truth is serious.

## Aggregate

| Group | All queries | Defined estimates | Serious / defined | Fixed gate answers | Serious / accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| count | 60 | 60 | 23/60 (38.3%) | 50 | 17/50 (34.0%) |
| mean | 60 | 30 | 9/30 (30.0%) | 17 | 0/17 (0.0%) |
| sum | 60 | 60 | 28/60 (46.7%) | 37 | 11/37 (29.7%) |

## Reference support

| Group | All queries | Defined estimates | Serious / defined | Fixed gate answers | Serious / accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 73 | 50 | 2/50 (4.0%) | 48 | 0/48 (0.0%) |
| 1-9 | 22 | 17 | 15/17 (88.2%) | 15 | 13/15 (86.7%) |
| 10-99 | 6 | 5 | 5/5 (100.0%) | 4 | 4/4 (100.0%) |
| 100+ | 79 | 78 | 38/78 (48.7%) | 37 | 11/37 (29.7%) |

## Relative sampling SE

| Group | All queries | Defined estimates | Serious / defined | Fixed gate answers | Serious / accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| (0,0.02] | 26 | 26 | 6/26 (23.1%) | 26 | 6/26 (23.1%) |
| (0.02,0.1] | 40 | 40 | 26/40 (65.0%) | 0 | 0/0 (undefined) |
| (0.1,0.5] | 6 | 6 | 6/6 (100.0%) | 0 | 0/0 (undefined) |
| 0 | 78 | 78 | 22/78 (28.2%) | 78 | 22/78 (28.2%) |
| unavailable | 30 | 0 | 0/0 (undefined) | 0 | 0/0 (undefined) |

## Predicate count

| Group | All queries | Defined estimates | Serious / defined | Fixed gate answers | Serious / accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 60 | 58 | 30/58 (51.7%) | 33 | 14/33 (42.4%) |
| 2 | 60 | 47 | 18/47 (38.3%) | 33 | 9/33 (27.3%) |
| 3 | 60 | 45 | 12/45 (26.7%) | 38 | 5/38 (13.2%) |

## Descriptive outcome

| Group | All queries | Defined estimates | Serious / defined | Fixed gate answers | Serious / accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| correct_zero | 55 | 55 | 0/55 (0.0%) | 55 | 0/55 (0.0%) |
| defined_estimate_undefined_truth | 1 | 1 | 1/1 (100.0%) | 0 | 0/0 (undefined) |
| exact_nonzero | 1 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| missed_nonzero_group | 22 | 22 | 22/22 (100.0%) | 22 | 22/22 (100.0%) |
| overprediction | 29 | 29 | 19/29 (65.5%) | 12 | 5/12 (41.7%) |
| undefined_estimate_empty_reference | 23 | 0 | 0/0 (undefined) | 0 | 0/0 (undefined) |
| undefined_estimate_nonempty_reference | 7 | 0 | 0/0 (undefined) | 0 | 0/0 (undefined) |
| underprediction | 41 | 41 | 17/41 (41.5%) | 14 | 1/14 (7.1%) |
| zero_truth_positive_estimate | 1 | 1 | 1/1 (100.0%) | 0 | 0/0 (undefined) |

## Predicate-field family

| Group | All queries | Defined estimates | Serious / defined | Fixed gate answers | Serious / accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| FLOW_DURATION_MILLISECONDS | 19 | 19 | 0/19 (0.0%) | 13 | 0/13 (0.0%) |
| FLOW_DURATION_MILLISECONDS+IN_BYTES | 5 | 5 | 1/5 (20.0%) | 3 | 0/3 (0.0%) |
| FLOW_DURATION_MILLISECONDS+IN_BYTES+IN_PKTS | 2 | 2 | 1/2 (50.0%) | 1 | 0/1 (0.0%) |
| FLOW_DURATION_MILLISECONDS+IN_BYTES+PROTOCOL | 4 | 3 | 0/3 (0.0%) | 3 | 0/3 (0.0%) |
| FLOW_DURATION_MILLISECONDS+IN_PKTS | 4 | 4 | 1/4 (25.0%) | 2 | 0/2 (0.0%) |
| FLOW_DURATION_MILLISECONDS+IN_PKTS+L4_DST_PORT | 4 | 4 | 3/4 (75.0%) | 4 | 3/4 (75.0%) |
| FLOW_DURATION_MILLISECONDS+IN_PKTS+OUT_PKTS | 2 | 2 | 1/2 (50.0%) | 1 | 0/1 (0.0%) |
| FLOW_DURATION_MILLISECONDS+IN_PKTS+PROTOCOL | 2 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| FLOW_DURATION_MILLISECONDS+L4_DST_PORT | 4 | 4 | 3/4 (75.0%) | 4 | 3/4 (75.0%) |
| FLOW_DURATION_MILLISECONDS+L4_DST_PORT+L4_SRC_PORT | 4 | 2 | 0/2 (0.0%) | 2 | 0/2 (0.0%) |
| FLOW_DURATION_MILLISECONDS+L4_DST_PORT+OUT_BYTES | 1 | 1 | 1/1 (100.0%) | 0 | 0/0 (undefined) |
| FLOW_DURATION_MILLISECONDS+L4_DST_PORT+OUT_PKTS | 2 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| FLOW_DURATION_MILLISECONDS+L4_SRC_PORT | 8 | 8 | 2/8 (25.0%) | 8 | 2/8 (25.0%) |
| FLOW_DURATION_MILLISECONDS+L4_SRC_PORT+OUT_BYTES | 4 | 4 | 0/4 (0.0%) | 4 | 0/4 (0.0%) |
| FLOW_DURATION_MILLISECONDS+L4_SRC_PORT+PROTOCOL | 3 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| FLOW_DURATION_MILLISECONDS+OUT_BYTES | 3 | 2 | 0/2 (0.0%) | 1 | 0/1 (0.0%) |
| FLOW_DURATION_MILLISECONDS+OUT_BYTES+PROTOCOL | 1 | 1 | 1/1 (100.0%) | 0 | 0/0 (undefined) |
| IN_BYTES+IN_PKTS+L4_SRC_PORT | 2 | 0 | 0/0 (undefined) | 0 | 0/0 (undefined) |
| IN_BYTES+IN_PKTS+OUT_BYTES | 2 | 2 | 1/2 (50.0%) | 2 | 1/2 (50.0%) |
| IN_BYTES+IN_PKTS+OUT_PKTS | 2 | 2 | 2/2 (100.0%) | 0 | 0/0 (undefined) |
| IN_BYTES+L4_DST_PORT | 6 | 2 | 1/2 (50.0%) | 2 | 1/2 (50.0%) |
| IN_BYTES+L4_SRC_PORT+OUT_BYTES | 4 | 2 | 0/2 (0.0%) | 2 | 0/2 (0.0%) |
| IN_BYTES+L4_SRC_PORT+OUT_PKTS | 4 | 3 | 0/3 (0.0%) | 3 | 0/3 (0.0%) |
| IN_BYTES+L4_SRC_PORT+PROTOCOL | 3 | 3 | 0/3 (0.0%) | 3 | 0/3 (0.0%) |
| IN_BYTES+OUT_BYTES | 6 | 5 | 3/5 (60.0%) | 4 | 2/4 (50.0%) |
| IN_BYTES+OUT_BYTES+OUT_PKTS | 1 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| IN_BYTES+OUT_BYTES+PROTOCOL | 1 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| IN_BYTES+OUT_PKTS | 2 | 1 | 0/1 (0.0%) | 0 | 0/0 (undefined) |
| IN_PKTS+L4_DST_PORT+L4_SRC_PORT | 2 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| IN_PKTS+L4_DST_PORT+OUT_PKTS | 2 | 2 | 1/2 (50.0%) | 1 | 0/1 (0.0%) |
| IN_PKTS+OUT_BYTES | 7 | 5 | 3/5 (60.0%) | 1 | 0/1 (0.0%) |
| IN_PKTS+OUT_PKTS+PROTOCOL | 1 | 1 | 1/1 (100.0%) | 1 | 1/1 (100.0%) |
| L4_DST_PORT+L4_SRC_PORT+OUT_BYTES | 2 | 2 | 0/2 (0.0%) | 2 | 0/2 (0.0%) |
| L4_DST_PORT+OUT_BYTES | 3 | 3 | 2/3 (66.7%) | 1 | 0/1 (0.0%) |
| L4_DST_PORT+OUT_BYTES+PROTOCOL | 1 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| L4_DST_PORT+OUT_PKTS+PROTOCOL | 1 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| L4_DST_PORT+PROTOCOL | 2 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| L4_SRC_PORT+OUT_BYTES | 3 | 3 | 1/3 (33.3%) | 3 | 1/3 (33.3%) |
| L4_SRC_PORT+OUT_BYTES+OUT_PKTS | 2 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| L4_SRC_PORT+PROTOCOL | 4 | 1 | 0/1 (0.0%) | 1 | 0/1 (0.0%) |
| OUT_BYTES | 20 | 18 | 14/18 (77.8%) | 5 | 4/5 (80.0%) |
| OUT_BYTES+OUT_PKTS+PROTOCOL | 1 | 0 | 0/0 (undefined) | 0 | 0/0 (undefined) |
| OUT_BYTES+PROTOCOL | 3 | 3 | 1/3 (33.3%) | 2 | 0/2 (0.0%) |
| OUT_PKTS | 10 | 10 | 7/10 (70.0%) | 5 | 2/5 (40.0%) |
| PROTOCOL | 11 | 11 | 9/11 (81.8%) | 10 | 8/10 (80.0%) |

## Interpretation and next development step

Zero estimated sampling SE occurs in 78 defined estimates. The fixed gate accepts 78 of these, including 22 serious errors. Of all 28 accepted serious errors, 22 are COUNT/SUM answers that miss a nonzero group in every synthetic batch.
Repeated zero COUNT/SUM estimates have zero observed dispersion. A threshold on dispersion alone therefore cannot distinguish a correct zero from missing probability mass. Rejecting every zero would also discard correct empty-group answers; this analysis does not select or evaluate a replacement rule.
There are 29 queries with nonempty reference support and zero matches in all sampled records (including undefined MEAN estimates). Their ideal-reference zero-match probabilities range from 0 to 0.359.
For context only, this calculation is `(1 - k/20000)^20480`: iid sampling with replacement from the empirical reference with k matching rows. A singleton would be missed about35.9% of the time. Rare-group misses alone do not prove generator bias; a reference group with many rows but no synthetic matches is stronger evidence of a distribution mismatch. This is not a calibrated significance test, accuracy bound, or serving input. A floating-point result of0 can reflect numerical underflow.

| Reference support | Queries with no synthetic matches | Accepted serious COUNT/SUM misses |
| --- | ---: | ---: |
| 1-9 | 18 | 13 |
| 10-99 | 5 | 4 |
| 100+ | 6 | 5 |

Next, design a separately versioned development rule that treats all-zero support as unknown reliability and reports its coverage cost, using calibration only. Keep this baseline and its thresholds sealed. Any later changes use the already inspected validation set only as development evidence; the original96-query final stays closed until a complete release freeze.

## Checkpoint availability and limits

Only `native_nonprivate_seed42_v1` has locally installed trained weights. The available seed43/44 CSVs are saved outputs, so they cannot supply fresh inference for a cross-checkpoint stability study. Obtain corresponding trained checkpoints and compatible manifests before that study; no additional training or checkpoint acquisition was performed here.
Queries share fields and can have equivalent outcomes on this data. Counts describe this catalogue, not independent trials; no confidence intervals or causal bias estimates are claimed. Raw reference support is an offline diagnostic only. Public exports contain aggregate counts and hashes; per-query details stay in ignored runs. COUNT/SUM/MEAN native absolute errors are not pooled.

## Reproduce the diagnosis

With the preserved ignored run and oracle present, choose absent output paths:

```bash
python3 -B -S scripts/analyze_gate_failures.py \
  --run runs/guardtel_calibration/fresh_v1 \
  --oracle runs/guardtel_calibration/oracle_v1 \
  --private-out runs/guardtel_calibration/failure_analysis_v1 \
  --out docs/results/gate_failure_analysis_v1 \
  --report docs/GATE_FAILURE_ANALYSIS.md
```

The command verifies source hashes and sealed run hashes, parses calibration features and labels only, and checks the diagnostic totals against the already recorded calibration metrics. It never calls fitting, model sampling, or query execution against raw records. Verification hashes other sealed artifacts without parsing validation results.

Baseline: [GATE_CALIBRATION.md](GATE_CALIBRATION.md). Aggregate machine-readable counts and source/output hashes: [summary.json](results/gate_failure_analysis_v1/summary.json).
