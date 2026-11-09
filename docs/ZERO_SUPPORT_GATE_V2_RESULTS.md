# Zero synthetic support gate v2: calibration ablation

**Post hoc calibration only. The original final queries remain unscored.**

One fixed additional rule abstains on zero total synthetic support. The original minimum batch support0 and relative SE threshold0.02 are unchanged. Estimates for retained answers are unchanged. This reuses the existing seed42 model samples; there is no new inference or fitting.

| Rule | Answered / all | Coverage | Serious / answered | Serious-error rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: | ---: |
| Answer-all (defined estimates) | 150/180 | 83.3% | 60/150 | 40.0% | 90 |
| Frozen v1 combined | 104/180 | 57.8% | 28/104 | 26.9% | 76 |
| Zero-support v2 | 34/180 | 18.9% | 6/34 | 17.6% | 28 |

V2 removes 70 formerly accepted answers: 22 serious errors and 48 answers within the original tolerance. Of the removed answers, 48 are exact correct zeros. These lost correct answers are part of the coverage cost.
Coverage changes by -38.9 percentage points. V2 reaches the original50% calibration target: **False**. That target was not enforced by refitting this ablation.

Serious error means stabilized relative error >50% with floor1 in each aggregate’s units, or an answered undefined truth. Within tolerance does not generally mean exact. Coverage includes all queries; undefined estimates remain abstentions. No-answer serious-error rate is undefined.

## Aggregate and reference-support strata

| Stratum | All queries | v1 answers | v1 serious | v2 answers | v2 serious | Newly abstained | Serious avoided | Within tolerance lost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| count | 60 | 50 | 17 | 15 | 4 | 35 | 13 | 22 |
| sum | 60 | 37 | 11 | 2 | 2 | 35 | 9 | 26 |
| mean | 60 | 17 | 0 | 17 | 0 | 0 | 0 | 0 |
| support_0 | 73 | 48 | 0 | 0 | 0 | 48 | 0 | 48 |
| support_1-9 | 22 | 15 | 13 | 2 | 0 | 13 | 13 | 0 |
| support_10-99 | 6 | 4 | 4 | 0 | 0 | 4 | 4 | 0 |
| support_100+ | 79 | 37 | 11 | 32 | 6 | 5 | 5 | 0 |

## Interpretation

Abstaining on zero synthetic support removes the known repeated-zero failure mechanism, including correct empty-group answers that the same features cannot distinguish from missed groups. This is a limited coverage-versus-error tradeoff. It does not recover missing probability mass, correct the generator, or make low-variance nonzero answers reliable.
There are still 6 accepted serious errors. The lower answered error rate cannot establish superiority at equal coverage. This version is an opt-in experiment and does not replace the frozen v1 gate or its recorded results.
A coverage-constrained release needs a stronger reliability signal or another answer source for the abstained queries. Further development should keep this result sealed, state the coverage requirement before another comparison, and avoid searching the original final. Cross-checkpoint inference still requires compatible seed43/44 weights; saved CSVs are insufficient.

## Scope and reproducibility

Calibration labels had already informed the preceding failure analysis. This experiment is adaptive development evidence, not an independent test or a new validation result. One nonprivate seed42 checkpoint, correlated query outcomes, and a20k retention reference limit the claim. No privacy or statistical accuracy guarantee is established. Raw reference support appears only in offline report strata.
The private plan binds the new protocol, implementation and baseline input hashes before this comparison. Baseline calibration metrics are checked against the sealed fit; saved policy application validates the original model, workload, seed and record-budget contract. Per-query decisions and versioned parameters remain in ignored runs; public exports contain aggregates and provenance hashes only.

With the preserved baseline run and oracle present, choose absent output paths:

```bash
python3 -B -S scripts/evaluate_zero_support_gate.py \
  --run runs/guardtel_calibration/fresh_v1 \
  --oracle runs/guardtel_calibration/oracle_v1 \
  --out runs/guardtel_calibration/zero_support_v2 \
  --public-out docs/results/zero_support_gate_v2 \
  --report docs/ZERO_SUPPORT_GATE_V2_RESULTS.md
```

The named outputs now exist; the command documents provenance, not a request to overwrite or rerun. The script verifies the baseline seal and source hashes, parses calibration values only, and hashes other sealed artifacts without parsing validation results. It never executes final queries, training, sampling or threshold fitting.

Protocol: [ZERO_SUPPORT_GATE_V2_PROTOCOL.md](ZERO_SUPPORT_GATE_V2_PROTOCOL.md). Machine-readable aggregate metrics: [summary.json](results/zero_support_gate_v2/summary.json).
