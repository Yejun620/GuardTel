# Development gate pipeline: runbook and handoff

**Latest branch-local status:** the [96-query final](GUARDTEL_FINAL_RESULTS.md)
has completed once under a separately committed freeze. Consensus answers51/96
(53.1%) with20/51 serious errors (39.2%), versus v1’s54/96 and23/54 (42.6%).
Three serious COUNT errors are removed with no correct zero answers lost. Both
descriptive criteria pass, but COUNT MAE and nonzero-truth mean relative error do
not improve; SUM still has9/14 serious answers and MEAN answers only1/24 queries.
This is a limited coverage/risk tradeoff, not uniform reliability or a full
multi-training-seed benchmark. The final is now closed to reruns and retuning.
The HTTP API remains development-only; earlier study/serving snapshots stay
byte-identical. The remainder records the earlier development-stage handoff.

November9,2026. Branch: `codex/bilol-guardtel-calibration`, based on main
`5e360e649dc3e1ce2d9ad10d96dd292f20428e57`. The published retention-study branch
is unchanged. This work implements the next team GuardTel milestone.

Read [protocol](GATE_CALIBRATION_PROTOCOL.md) before
[development results](GATE_CALIBRATION_RESULTS.md).

## What is implemented

| Component | File |
| --- | --- |
| Strict numeric QuerySpec and shared COUNT/SUM/MEAN semantics | `src/guardtel/query_spec.py` |
| Public development catalogue and checksum/family checks | `src/guardtel/calibration_workload.py` |
| Separate exact development oracle | `src/guardtel/offline_oracle.py` |
| Synthetic-only support and replicate-uncertainty features | `src/guardtel/gate_features.py` |
| Feature-worker raw/truth read boundary | `src/guardtel/feature_boundary.py` |
| Per-query Answer/Abstain policies | `src/guardtel/gating.py` |
| Calibration fit, fixed-policy validation and matched batch quotas | `src/guardtel/calibration.py` |
| Saved-policy adapter enforcing model/budget metadata | `src/guardtel/gate_policy.py` |
| Fixed saved-output zero-consensus signal | `src/guardtel/saved_zero_consensus.py` |
| Guarded auxiliary feature extraction | `scripts/collect_saved_zero_support.py` |
| Frozen-rule validation wrapper and guarded worker | `src/guardtel/consensus_validation.py`, `scripts/collect_consensus_validation.py` |
| One development-validation comparison and pre-label decision seal | `scripts/validate_saved_zero_consensus.py` |
| New unit/leakage/selection tests | `tests/test_gate_calibration.py` |

The saved-policy adapter was added after the development run; it calls the
unchanged decision rule and checks model/backend/public N, sampling seeds and
budget before applying thresholds. Its decisions match the recorded fixed
validation-policy answer counts. It does not refit, load truth or rescore queries.

## First development observation

Using fresh CPU samples from the fixed nonprivate seed42 checkpoint:

- Answer-all produces defined estimates for141/180 validation queries (78.3%);
  60/141 answered queries have serious errors (42.6%). Undefined estimates are
  retained in the coverage denominator, not discarded from the workload.
- At exactly50% batch coverage, support ranking answers90 queries with49 serious
  errors (54.4%). Variance and combined ranking each answer90 with25 serious
  errors (27.8%). These are offline feature-rank quotas, not per-query guarantees.
- The fixed combined policy fitted for a50% calibration target selects minimum
  support0 and relative-SE threshold.02, identical to variance-only. On validation
  it answers107/180 (59.4%) with34/107 serious errors (31.8%). This is lower
  achieved coverage than answer-all; it is not a matched-coverage comparison.
- No additional benefit from the combined support rule is established. The
  nonmonotonic quota curves also show that sampling uncertainty is not a model
  correctness guarantee. No post-validation threshold or metric change was made.

These results are development evidence for one training seed, not a final
benchmark, multi-checkpoint result or certified private system. The original96
final queries remain unscored. The protocol's stabilized50% error criterion and
native-unit floor1 are declared conventions, not a universal severity definition.

## Environment

Fresh macOS arm64 CPU inference passed in an isolated Python3.12 runtime under
`/tmp/guardtel-calibration-runtime`. The original frozen research environments
were not modified. The main `requirements.txt` pins were retained. A prebuilt
conda environment supplied numpy/scipy/pandas/scikit-learn/gensim/Annoy; pinned
setuptools75.6.0 and wheel.45.1 were installed before the remaining requirements
with `--no-build-isolation` because visdom's isolated build lacked pkg_resources.
`pip check` passed. This does not make the original Linux setup script a tested
cross-platform installer; the runtime's complete inventory is in the local run plan.
An aggregate-safe copy with its sealed-plan hash is available in
[runtime.json](results/gate_calibration_v1/runtime.json).

Verification: the initial full suite ran51 tests, with50 passing and the opt-in
learned-inference test skipped. That learned test passed separately in the fresh
runtime. All20 new calibration/policy tests also pass with site packages
disabled. Added saved-policy checks do not alter the sealed gate rules or
numerical results. This is local verification, not a clean-clone GPU audit.

For the supported Linux setup, follow [MODEL_INFERENCE.md](MODEL_INFERENCE.md).
Use a separate environment; do not install into the retention experiment's
frozen runtime. No new model training is needed for this seed42 checkpoint.

## Commands from GuardTel root

Public query JSON files are already included. Verify them without loading data:

```bash
PYTHONPATH=src python -c "from guardtel.calibration_workload import load; load(enforce_reserved=True)"
```

To regenerate into an absent catalogue directory only:
`python scripts/build_calibration_workload.py`. It refuses overwrites.

Reconstruct the original reference with the dataset acquisition script. The new
oracle refuses any selected-pilot checksum other than the model's recorded one.
Use new output paths or reuse preserved artifacts explicitly; do not overwrite.

```bash
python scripts/acquire_nf_unsw.py
python scripts/build_calibration_oracle.py \
  --reference data/processed/nf_unsw_nb15_v2/pilot_selected.csv \
  --out runs/guardtel_calibration/oracle_v1
python scripts/download_team_model.py
python scripts/run_gate_calibration.py \
  --backend fresh \
  --artifact runs/artifacts/native_nonprivate_seed42_v1 \
  --oracle runs/guardtel_calibration/oracle_v1 \
  --out runs/guardtel_calibration/fresh_v1
python scripts/report_gate_calibration.py \
  --run runs/guardtel_calibration/fresh_v1 \
  --out docs/results/gate_calibration_v1 \
  --report docs/GATE_CALIBRATION_RESULTS.md
```

Those named artifacts already exist on the development machine; the commands
document provenance, not a request to rerun them. Choose new names for an
explicitly labeled later development run. The report exporter reads stored
metrics and hashes only. Its public summary omits labels and per-query results.

`--backend replay` is available solely as a labeled software check. Resampling
the512-row fixture is not fresh VAE variability or scientific gate validation.
Raw/oracle data remain outside the feature process; the Python guard is not an
OS sandbox or end-to-end DP proof.

## Apply a recorded per-query policy

```python
import json
from guardtel.gate_policy import apply_saved_policy

features = json.load(open('runs/guardtel_calibration/fresh_v1/validation_features.json'))
parameters = json.load(open('runs/guardtel_calibration/fresh_v1/gate_parameters.json'))
decisions = apply_saved_policy(features, parameters, name='combined', target=.5)
```

An abstention returns `estimate=None` with its reason. This development adapter
admits only the recorded feature-budget/model contract; it is not the final
team API or a statistical accuracy guarantee. Never pass oracle labels/support.

## Remaining work before the final

The [calibration-only failure analysis](GATE_FAILURE_ANALYSIS.md) describes the
fixed gate's remaining errors without refitting: 22 of28 accepted serious errors
are COUNT/SUM answers with no synthetic matches despite nonzero reference
answers. The five-batch zero dispersion accepts these missing groups. Five of
the22 have at least100 matching reference rows; rare sampling misses alone do
not explain the whole pattern. This is an empirical diagnosis, not a bias bound.

The separate [zero-support gate v2 ablation](ZERO_SUPPORT_GATE_V2_RESULTS.md)
is complete. It keeps the v1 thresholds and additionally abstains on zero total
synthetic support. On the same calibration queries, it removes22 serious errors
and48 exact correct zero answers. Coverage falls from104/180 (57.8%) to34/180
(18.9%); serious errors among answered queries fall from28/104 (26.9%) to6/34
(17.6%). It misses the original50% coverage target. The two remaining SUM
answers are both serious errors, so the aggregate rate must not be read as
uniform improvement across query types. This is adaptive calibration evidence,
not new validation or final evidence. V1 remains the frozen baseline.

The optional serving adapter takes only the existing synthetic feature payload
and separately versioned parameters:

```python
from guardtel.zero_support_gate import apply_zero_support_policy

parameters_v2 = json.load(open('runs/guardtel_calibration/zero_support_v2/gate_parameters_v2.json'))
calibration_features = json.load(open('runs/guardtel_calibration/fresh_v1/calibration_features.json'))
decisions_v2 = apply_zero_support_policy(calibration_features, parameters_v2)
```

The next [saved-output consensus feasibility probe](SAVED_ZERO_CONSENSUS_RESULTS.md)
is also complete. Its protocol fixed >=50% coverage and lower answered serious
error than v1 as descriptive development criteria. The sole new rule accepts
a primary-zero answer only when the full saved nonprivate seed43 and44 outputs
also contain no matching records. All other v1 decisions and thresholds stay
unchanged. A guarded worker reads only the two synthetic CSVs and public config;
it does not read the offline labels in their source bundle.

The candidate answers94/180 queries (52.2%) with20/94 serious errors (21.3%).
Compared with v1, it removes eight serious errors and two exact correct zeros.
Compared with v2, it recovers60 answers, including46 exact correct zeros and14
serious errors. Those14 shared misses show that model agreement does not prove
accuracy. Both fixed descriptive criteria are met, but achieved coverage and
artifact budgets differ, so no superiority at matched coverage/cost or new
generalization result is established. It uses an extra40k saved synthetic
records (1,170,534 CSV bytes), not additional fresh VAE samples.

The exact candidate has now completed one separate
[development-validation comparison](SAVED_CONSENSUS_VALIDATION_RESULTS.md),
under a new protocol with both criteria fixed before execution. All baseline
and candidate decisions were saved and hash-sealed before label values were
parsed. Its original decision function and calibration parameters are unchanged;
the earlier calibration-only study remains sealed with its original scope.

Validation v1 reproduces exactly:107/180 answers (59.4%),34/107 serious errors
(31.8%). Consensus answers99/180 (55.0%), with28/99 serious errors (28.3%).
It removes six serious errors and two exact correct zeros. Both descriptive
criteria pass: coverage >=50% and serious-error rate below v1. Fifteen serious
primary-zero answers still survive model agreement. MEAN remains4/8 serious,
so the pooled rate does not imply reliability for every aggregate. This is a
comparison at different achieved coverages and costs, not a matched comparison.

Preserve all studies and the frozen candidate. The validation queries were
already inspected earlier, so this remains development evidence and is not a
new untouched test. There was no rule/threshold reselection or default serving
policy promotion. The [local API/artifact integration](SERVING_API.md) and
[consolidated handoff](CONSENSUS_HANDOFF.md) are now complete, with an explicit
approved-file bundle, a frozen development-only query interface and actual
isolated CPU/HTTP checks. See [verification scope](SERVING_API_VALIDATION.md).
The earlier replay demo and all scored study artifacts remain unchanged. No
further threshold tuning or new quality evaluation was performed in this step.
That was the pre-final API handoff state. A separately authorized branch-local
numerical final has since completed; see the latest status above. A production
API release remains separate, and the scored final must not be repeated.
Only the seed42 weights are installed; saved seed43/44 CSVs cannot provide fresh
cross-checkpoint inference. Obtain the compatible weights/manifests first.
Keep follow-up work on the user's branch and preserve the completed final.
Resolve native-DP accounting separately before any private end-to-end claim.
The initial prototype was packaged locally on
`codex/bilol-guardtel-calibration` in three focused commits: public workload and
oracle; gate implementation and tests; aggregate results and documentation.
The completed development run remains sealed and no new training was performed.
Final evaluation is recorded separately; nothing has been pushed or moved to a
team workflow as part of this branch-local continuation.
