# Frozen saved-output consensus: development-validation plan

November 9, 2026. The user authorized this separate validation extension after
the calibration probe. Earlier calibration-only protocols and runs remain
unchanged. The 180 validation queries have already been inspected in earlier
development; this is further development evidence, not an untouched final test.

## Fixed candidate and criteria before execution

Use the exact candidate sealed in `saved_zero_consensus_v1/parameters.json`
and its original `decide_consensus` implementation. Start with v1 combined,
minimum batch support 0 and maximum relative SE 0.02. Keep every v1 abstention
and accepted positive-primary-support answer. For a v1 accepted primary-zero
answer, require zero matches in both full saved seed43/44 synthetic outputs;
otherwise abstain. Retained primary estimates never change.

Both descriptive success criteria must hold:

1. At least 50% of all 180 validation queries receive answers.
2. Serious-error rate among answered queries is strictly below the recorded
   v1 `combined;target=0.5` validation result (34/107, about31.8%).

Do not change either threshold, choose query exceptions, rank quotas, fit any
parameters, compare alternative candidate rules, or repeat after seeing this
result. Report failure if a criterion fails. Different achieved coverage and
artifact costs prevent a claim of superiority at equal coverage or cost.

## Inputs and sequence

- Reuse `fresh_v1/validation_features.json`: seed42's existing five independent
  validation sampling seeds (calibration seeds plus1,000,000),4096 records each,
  public reference N=20,000. Do not generate new VAE samples or train models.
- Use only `calibration_v1/validation.json`, whose public catalogue and original
  split manifest remain checksum-bound. No final-query scoring is authorized.
- Read the same two allowlisted full nonprivate200epoch seed43/44 synthetic
  CSVs without resampling. The old source config is immutable; its historical
  calibration role tag stays intact. This new protocol authorizes validation
  queries; the worker's actual output role is explicitly validation. Reuse its
  pure CSV support collector, not the calibration-only worker or validator.
- Freeze a new plan binding code, protocol, original parameters, query definitions,
  primary features, oracle identities and source CSV hashes before collection.
  Verify all original run seals and source bindings. Refuse existing outputs.
- A separate guarded process computes auxiliary support using synthetic data
  only. It cannot open raw data or offline truth, including labels beside the
  CSVs. Python checks are engineering boundaries, not an OS sandbox or DP proof.
- Apply the unchanged rule using primary/auxiliary synthetic features only.
  Save and hash-seal all baseline/candidate decisions **before parsing validation
  label values**. Integrity hashing is permitted without analyzing those values.
  Only then may the offline evaluator load existing checksum-bound
  validation labels and score the frozen decisions once.
- Verify that recomputed v1 aggregate metrics exactly match its archived report.
  No v2 validation evaluation or calibration re-evaluation is part of this run.

## Metrics and reporting

Keep the original serious-error convention: absolute error divided by
max(abs(truth),1) >0.5, in each aggregate's native units; an answered undefined
truth is serious. Undefined estimates remain abstentions and all180 queries
remain in the coverage denominator. No-answer risk is undefined. Within
tolerance does not mean exact. Do not pool native COUNT/SUM/MEAN absolute errors.

Report v1 and candidate coverage, serious counts/rates, within-tolerance counts,
and both criteria. Partition formerly accepted primary-zero queries into
auxiliary consensus and disagreement; count serious errors and exact correct
zeros retained/lost, including residual shared misses. Report aggregate, arity
and raw-reference-support strata; raw support is offline reporting only.
Record the extra40k saved synthetic records, CSV bytes and extraction time.

Store per-query features/decisions and versioned parameters only under a new
ignored run. Export aggregates and provenance hashes. Preserve prior artifacts,
the final96 catalogue, and all completed retention-study evaluations. The
comparison itself neither promotes the policy nor authorizes the final pass.
Shared model/data bias, previously inspected validation, and fixed saved outputs
remain limitations even if both descriptive criteria pass. No fresh checkpoint
replication, independent generalization, calibrated accuracy or privacy claim
follows. No push or production release is part of this step.
