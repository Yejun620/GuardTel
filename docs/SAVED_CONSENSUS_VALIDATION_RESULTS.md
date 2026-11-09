# Frozen consensus: development-validation results

**Previously inspected development-validation; the original 96 final queries remain unscored.**

The exact calibration candidate was fixed before this comparison. It keeps v1’s minimum batch support 0 and relative SE threshold 0.02, then abstains on a primary-zero answer if either saved seed43/44 output has matching records. Every retained estimate is unchanged. Decisions were saved and hash-sealed before validation label values were parsed.

| Rule | Answered / all | Coverage | Serious / answered | Serious-error rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: | ---: |
| Recorded v1 (exact metric check) | 107/180 | 59.4% | 34/107 | 31.8% | 73 |
| Frozen consensus candidate | 99/180 | 55.0% | 28/99 | 28.3% | 71 |

At least 50% coverage: **True**. Serious-error rate strictly below recorded v1: **True**. Both fixed criteria met: **True**.

## Remaining primary-zero failures and lost answers

| Formerly accepted primary-zero partition | Queries | Serious | Within tolerance | Exact correct zeros |
| --- | ---: | ---: | ---: | ---: |
| All v1 accepted primary zeros | 76 | 21 | 55 | 55 |
| Both auxiliary outputs zero: retained | 68 | 15 | 53 | 53 |
| At least one auxiliary match: abstained | 8 | 6 | 2 | 2 |

The rule avoids 6 serious errors and loses 2 exact correct zero answers. It retains 15 serious primary-zero answers despite agreement across all three models. These shared omissions remain a failure of this signal.

## Aggregate, arity and reference-support strata

| Stratum | All queries | v1 answers | v1 serious | Candidate answers | Candidate serious |
| --- | ---: | ---: | ---: | ---: | ---: |
| count | 60 | 50 | 16 | 45 | 12 |
| sum | 60 | 49 | 14 | 46 | 12 |
| mean | 60 | 8 | 4 | 8 | 4 |
| arity1 | 60 | 39 | 17 | 35 | 13 |
| arity2 | 60 | 34 | 11 | 33 | 11 |
| arity3 | 60 | 34 | 6 | 31 | 4 |
| support_0 | 83 | 57 | 2 | 55 | 2 |
| support_1-9 | 25 | 11 | 11 | 11 | 11 |
| support_10-99 | 11 | 8 | 8 | 6 | 6 |
| support_100+ | 61 | 31 | 13 | 27 | 9 |

## Interpretation and limits

These are achieved coverage/risk comparisons, not comparisons at equal coverage or artifact cost. A lower error rate can partly reflect the change in answered queries. Passing the two descriptive criteria does not authorize deployment or establish independent generalization. No thresholds were relaxed and no alternative candidate was selected from validation.
The validation queries were already inspected in prior development. They remain development evidence, not a new untouched test. One retained seed42 model and fixed saved seed43/44 outputs share training data/model family. No new VAE inference, training, resampling, confidence interval or cross-checkpoint fresh-inference claim is made. Consensus does not certify true zeros or correct shared model bias.
Extra auxiliary input: 40,000 fixed synthetic records, 1,170,534 CSV bytes; measured extraction 1.693s on this machine. This timing excludes training and original output generation.
Serious error retains absolute error/max(abs(truth),1) >0.5, with an answered undefined truth counted as serious. All queries remain in the coverage denominator; no-answer risk is undefined. Within tolerance does not imply exact. Reference support is an offline diagnostic only; native COUNT/SUM/MEAN absolute errors are not pooled.
Keep this result and the candidate sealed. Any later release decision needs integration, artifact/accounting review and an explicit complete release freeze. The original 96-query final stays closed. No private-system guarantee or default-policy promotion is claimed.

## Provenance and execution

A separate validation protocol authorizes this extension; the earlier calibration-only protocol and its run remain unchanged. The source allowlist and its historical calibration role tag were preserved. The new worker truthfully emits validation-role features and calls only the original synthetic CSV support collector.
The plan binds the original candidate parameters, gate implementation, workload and source identities before extraction. A separate guarded process reads synthetic CSVs and public definitions, blocking raw/offline-truth access. The decision seal binds parameters, plan, auxiliary features and all decisions before offline scoring. These Python guards are not an OS sandbox or DP proof.
The archived v1 validation metrics match exactly. Public exports contain aggregate metrics/hashes; per-query features, decisions and labels remain ignored. No old result, final catalogue, or completed retention-study evaluation was modified.

Executed once under the new plan:

```bash
python3 -B -S scripts/validate_saved_zero_consensus.py \
  --run runs/guardtel_calibration/fresh_v1 \
  --oracle runs/guardtel_calibration/oracle_v1 \
  --calibration runs/guardtel_calibration/saved_zero_consensus_v1 \
  --out runs/guardtel_calibration/saved_consensus_validation_v1 \
  --public-out docs/results/saved_consensus_validation_v1 \
  --report docs/SAVED_CONSENSUS_VALIDATION_RESULTS.md
```

This completed command documents provenance; existing outputs are refused. Do not repeat or retune the comparison after reading these results.

Protocol: [SAVED_CONSENSUS_VALIDATION_PROTOCOL.md](SAVED_CONSENSUS_VALIDATION_PROTOCOL.md). Aggregate data: [summary.json](results/saved_consensus_validation_v1/summary.json).
