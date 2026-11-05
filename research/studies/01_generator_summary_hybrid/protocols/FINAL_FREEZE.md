# Final comparison freeze — November 4, 2026

Manifest SHA-256:
3546b58de8852a9b4985ae8ca278c62fbdbba1b6cfb993babfbc1040a97b555c

Version-control copies: protocols/final-v1/plan.json and plan.sha256.
Local execution copy: research/runs/final-v1/plan.json. These match byte-for-byte.
The execution tree remains ignored because later oracle/prediction files belong
only in offline evaluation. The manifest contains paths/hashes, not raw records,
oracle answers, neural weights or synthetic sample caches.

## Frozen comparison
- Data: original fixed 50k CIDDS archive, same clipped estimand and public N.
- Queries: 1,088 frozen retention final queries. GuardTel's separate gate final
  suite is outside this experiment and is not accessed by this runner.
- Caps: 32,768 and65,536 bytes.
- Methods per cap: width16 generator-only, uniform hybrid, discrepancy hybrid,
  uniform summary-only, discrepancy summary-only.
- Model/release seeds:7,17,27; fresh serving seeds:7001,7002,7003;100k rows/draw.
- 30 serving bundles total;90 prediction passes. Summary-only predictions repeat
  deterministically across draw seeds; repetitions are not independent evidence.
- Validation-selected configuration: width16-generator_only at BOTH caps.
  Final results cannot change that selection or choose the best seed.

Primary objective remains the equal aggregate stabilized-relative MAE with
floors1 flow/1,048,576 bytes. A full-workload objective is undefined for incomplete
coverage, rather than assigning zero error to missing queries. Secondary
reports include COUNT/SUM MAE/p95, zero/rare/common strata, coverage, unit-
separated sampling SD and errors on explicit common-supported query IDs.
Different supported subsets must not be compared as identical workloads.

Final scoring code exists in final_evaluation.py. It retains validation choices
and never selects a winner from final truths. It filters final_test before
computing the offline oracle. The frozen file/workload/code hashes are checked
at each phase; actual model/summary/metadata bytes and cap compliance were
verified before freezing. The raw source hash is taken from the completed
validation oracle manifest and will be checked before final scoring.

The dependency lock file is hashed, but this is not a full environment/container
attestation. Privacy limitations, same-archive template holdout, three model
seeds and the known upstream generator behavior still apply. This is an
engineering freeze after development/validation, not external preregistration.

## State at freeze
No final predictions or final truths have been computed. The final execution
directory contains only plan.json and plan.sha256.41 regression tests pass;
a separate freeze check verifies all hashes,30 bundles,1,088 query definitions,
fixed selections and absence of result/oracle files.

## Next execution step
From GuardTel root, using the locally preserved environment/artifacts:

```
../.venv/bin/python -m research.final_evaluation predict --out research/runs/final-v1
../.venv/bin/python -m research.final_evaluation score --out research/runs/final-v1
```

Those are separate future phases. The predict phase uses retained bundles and
public query definitions only. The score phase reads the raw source only in
the offline evaluator. Both phases refuse result overwrite. Keep all generated
truths, predictions and evaluation artifacts outside the serving bundles.

Once final results are viewed, report them without retuning against this set.
If hashed code must change, document the reason and create a new versioned
freeze; do not silently update the existing digest or call a reused test pristine.

## Execution completed
The frozen predict/score phases have now completed without changing this plan.
See FINAL_RESULTS.md. Statements above describe the historical freeze state;
the retention final set is now scored and no longer untouched.
