# Saved-output zero-consensus probe: calibration results

**Adaptive development only; no validation or final scoring.**

The fixed candidate starts with v1 and accepts primary zero-support answers only when both saved seed43/44 outputs also have zero matching records. Every retained primary estimate and both original thresholds stay unchanged.

| Rule | Answered / all | Coverage | Serious / answered | Serious-error rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: | ---: |
| Answer-all | 150/180 | 83.3% | 60/150 | 40.0% | 90 |
| Frozen v1 | 104/180 | 57.8% | 28/104 | 26.9% | 76 |
| Sealed zero-support v2 | 34/180 | 18.9% | 6/34 | 17.6% | 28 |
| Saved-output consensus | 94/180 | 52.2% | 20/94 | 21.3% | 74 |

Observed >=50% coverage: **True**. Lower answered serious-error rate than v1: **True**. Both fixed development criteria met: **True**.

## Primary-zero signal separation

| Partition of formerly accepted primary-zero answers | Queries | Serious | Within tolerance | Exact correct zeros |
| --- | ---: | ---: | ---: | ---: |
| All primary zeros | 70 | 22 | 48 | 48 |
| Both auxiliary outputs zero: retained | 60 | 14 | 46 | 46 |
| At least one auxiliary match: abstained | 10 | 8 | 2 | 2 |

Compared with v2, consensus recovers 60 answers, including 14 serious errors. Compared with v1, it removes 8 serious errors and 2 exact correct zero answers.
Repeated absence across these synthetic outputs remains compatible with a shared model-family omission. Consensus is not proof of a true zero; shared misses directly test the limit of this signal.

## Aggregate-specific behavior

| Aggregate | All queries | v1 answers | v1 serious | Candidate answers | Candidate serious |
| --- | ---: | ---: | ---: | ---: | ---: |
| count | 60 | 50 | 17 | 44 | 12 |
| sum | 60 | 37 | 11 | 33 | 8 |
| mean | 60 | 17 | 0 | 17 | 0 |

## Cost, scope and interpretation

Auxiliary input: 40,000 fixed synthetic records, 1,170,534 CSV bytes; measured support extraction 1.704s on this machine. These are additional artifacts beyond the original model/features, so this is not a storage- or latency-matched comparison.
The source files are full saved outputs from nonprivate200epoch training seeds43/44. They are read without resampling; no corresponding weights are installed and no fresh inference was performed. Training data and model family are shared, so these results are not independent replications, confidence estimates or a cross-checkpoint fresh-inference study.
The calibration labels were already inspected. The fixed criterion is descriptive development evidence and does not authorize promotion or demonstrate generalization. Serious error retains >50% stabilized relative error with floor1; undefined truth answered is serious. Within tolerance does not imply exact, all queries remain in the coverage denominator, and no-answer risk is undefined. Aggregate errors are not pooled in native units.
Keep v1/v2 and this probe sealed. If consensus retains serious primary-zero errors, another evidence source is needed to distinguish shared omissions from true zeros. Do not respond by changing thresholds on the current results. The original96-query final remains closed until a separate complete release freeze.

## Provenance and reproduction

The protocol, public source allowlist and implementation were hash-bound in the new run plan before auxiliary extraction. A separate Python process blocks raw and offline-truth reads, including the truth file beside the synthetic CSVs. Its feature payload contains synthetic support only. The offline evaluator alone joins the existing calibration labels. These guards are engineering checks, not an OS sandbox or DP proof.

The runner verifies baseline source hashes and both existing run seals, checks that v1 metrics match the frozen fit and that positive-primary-support decisions match v2, and refuses existing output paths. Per-query features and decisions remain ignored. Public export contains aggregate metrics and provenance hashes only.

To reproduce from preserved inputs, choose absent output names:

```bash
python3 -B -S scripts/evaluate_saved_zero_consensus.py \
  --run runs/guardtel_calibration/fresh_v1 \
  --oracle runs/guardtel_calibration/oracle_v1 \
  --v2 runs/guardtel_calibration/zero_support_v2 \
  --out runs/guardtel_calibration/saved_zero_consensus_v1 \
  --public-out docs/results/saved_zero_consensus_v1 \
  --report docs/SAVED_ZERO_CONSENSUS_RESULTS.md
```

The named outputs now exist; these commands document provenance. Verification hashes sealed validation artifacts without parsing their values; no validation labels/results are analyzed.

Protocol: [SAVED_ZERO_CONSENSUS_PROTOCOL.md](SAVED_ZERO_CONSENSUS_PROTOCOL.md). Aggregate data: [summary.json](results/saved_zero_consensus_v1/summary.json).
