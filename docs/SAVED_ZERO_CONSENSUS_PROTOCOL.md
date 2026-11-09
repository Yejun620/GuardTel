# Saved-output zero-consensus feasibility probe

## Question and fixed criterion

Can support in two other trained models' saved synthetic outputs distinguish
missed groups from correct primary zeros while retaining at least50% coverage?
The benchmark remains the frozen v1 combined policy; the completed zero-support
v2 ablation is a second reference. An observed development improvement requires
coverage >=0.5 and serious-error rate strictly below v1, with its existing
definition and denominator. No thresholds or alternative policies are searched.

This is post hoc development: calibration labels and previous failure counts
are already known. The new rule, inputs, code and this protocol are hash-bound
before computing the auxiliary signal or the new calibration comparison.
This is not a preregistered or independent performance test.

## One additional signal and rule

Use the complete saved `native_nonprivate_seed43.csv` and
`native_nonprivate_seed44.csv` outputs,200epochs and20k synthetic rows each.
The allowlist config copies only their public provenance from the existing
bundle manifest; it contains no truth file, truth values or development scores.
Verify both CSV hashes and exact schema/row counts. Read the files once without
resampling. They are fixed outputs, not fresh VAE samples, fresh checkpoints,
independent repeated trials or a variability estimate. They share training data
and model family; their errors need not be independent.

For every calibration query compute matching synthetic counts in each auxiliary
output. Begin with the unchanged v1 combined policy (support0, relative SE0.02):

1. Preserve every v1 abstention and every accepted positive-primary-support answer.
2. If v1 accepts a zero-total-primary-support answer, retain it only if **both**
   auxiliary outputs also have zero matching rows. Otherwise abstain with reason
   `saved_output_support_disagreement`.
3. Keep the original primary estimate for every retained answer. Do not average
   estimates, replace them with auxiliary answers or use raw support to decide.

Consensus is a heuristic. All models can omit the same real group. Two auxiliary
zeros therefore cannot establish an accurate zero, a bias bound or confidence.
This probe measures whether the signal is useful before any serving integration.

## Boundaries and reporting

- Calibration only: the same180 public queries, original primary five batches,
  seed42 checkpoint and20k reference. No validation/final query scoring, no
  model training, checkpoint downloads or new VAE inference. Old runs are sealed.
- Collect auxiliary features in a separate guarded process. It may read only
  synthetic CSVs, the public allowlist and public query definitions. The offline
  truth bundled beside those CSVs is explicitly forbidden; copying its directory
  into serving is not allowed. Python read guards are not an OS sandbox.
- The gate accepts validated primary and auxiliary synthetic features only.
  The offline evaluator alone joins checksum-bound calibration labels.
- Report answer-all, frozen v1, sealed v2 and this one candidate with coverage,
  serious-error counts/rates and within-tolerance counts. New abstentions reduce
  coverage; no-answer risk remains undefined. Report aggregate-specific strata.
- Partition the70 formerly accepted primary-zero answers into auxiliary
  consensus and disagreement. Count serious errors and exact correct zeros
  retained/removed in each partition. Report residual shared misses honestly.
- The v2 fallback coverage result is not optimized again. No quota ranking,
  threshold adjustment, label-based per-query exceptions or winner selection.
- Record the extra40k fixed synthetic records, their byte size and feature
  extraction time. This has a larger artifact budget than the single-model gate;
  it cannot establish a cost-matched improvement.
- Export only aggregate counts and provenance hashes. Per-query synthetic
  features/decisions remain under a new ignored run. Refuse existing outputs.
  Preserve every previous source binding, report and evaluation artifact.

This is a nonprivate offline feasibility probe, not an approved production gate,
cross-checkpoint fresh-inference study, DP release or final benchmark. If the
models share the same misses, record the negative result and seek an evidence
source outside this generator family instead of relaxing thresholds again.
