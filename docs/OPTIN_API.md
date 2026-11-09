# Frozen reliability score: opt-in local API

This separate bundle wraps the original consensus bundle without changing its
bytes, source, launch command or defaults. It adds the already frozen reliability
score as an explicit process-level option. No fitting, truth lookup, accuracy
scoring, new final evaluation or automatic policy promotion occurs in serving.

Build and verify from the personal checkout, using an absent ignored path:

```bash
python3 -B -S scripts/build_optin_bundle.py --out runs/serving/reliability_optin_v1
```

Use the existing compatible Python3.12 inference environment outside the bundle.
The base includes required pinned upstream code; no environment is bundled.
The new bundle has an unchanged `base/`, three overlay modules, a launcher, the
frozen public rule/catalogue/config and this guide. It includes no fitter,
offline evaluator, raw records, oracle labels, result reports or final catalogue.
Its exact manifest and frozen parameter hashes are checked before model loading.

## Launch

Consensus remains the default, with its original360-query admission rule and
response metadata:

```bash
/tmp/guardtel-calibration-runtime/bin/python -B \
  runs/serving/reliability_optin_v1/scripts/serve_guardtel_optin.py \
  --bundle runs/serving/reliability_optin_v1 --port 8767
```

Explicitly opt in to the frozen aggregate-specific score:

```bash
/tmp/guardtel-calibration-runtime/bin/python -B \
  runs/serving/reliability_optin_v1/scripts/serve_guardtel_optin.py \
  --bundle runs/serving/reliability_optin_v1 --policy reliability --port 8767
```

Both bind localhost. Stop the process with Ctrl-C. There is no per-request mode
switch. The original `consensus_v1` bundle and launcher still work independently.
Use absolute paths when launching from another working directory.

## Requests and responses

The HTTP contract stays GET `/health` and POST `/query` with strict numeric
QuerySpec JSON. Unknown/malformed/duplicate-key requests use the original400/403
handling. Query IDs are labels, not authorization: admission checks the entire
canonical definition before loading a model or sampling. Changing an ID cannot
admit a final or new query, change its role, or select a policy.

The reliability mode admits exactly540 definitions:180 calibration,180 existing
validation and180 newly checked development queries. It still admits no final or
arbitrary definition. Consensus admits only the original360. Public definitions
are in `base/configs/evaluation/calibration_v1` and
`configs/evaluation/reliability_unseen_v1/queries.json` respectively.

Responses retain query ID, Answer/Abstain decision, estimate/null, reason, scope,
artifact/model/policy versions, backend names and `privacy_guarantee_claimed:false`.
Reliability adds `policy_mode:reliability_opt_in` and `operating_rule_sha256`.
Its policy version is `synthetic_reliability_score_v1`; its artifact version is
the outer bundle identity. Consensus retains the original base artifact/policy
identity. No raw support, truth, error or probability guarantee is returned.

The rule uses the exact previous per-aggregate coefficients, scaling and
calibration-derived thresholds. It accepts a defined estimate if its empirical
score is at or below that aggregate's threshold. Otherwise it returns a null
estimate with reason `reliability_score`; undefined estimates always abstain.
Scores are ranking heuristics, not calibrated probabilities. Estimates are never
corrected. The model and calibration process are nonprivate.

## Caches and costs

The model loads lazily. Both modes use the unchanged five4096-row primary batches
for each original role and two fixed20k saved auxiliary outputs. Reliability's
additional role uses seeds3104729,3130363,3155921,3181081,3206369. Role caches are
process-local; admitting that role can add a third cache. Warm queries recompute
primary features, auxiliary support and decisions; there is no response cache.

Separate methods/results for the paired resource comparison are recorded in
`docs/OPTIN_RESOURCE_PROTOCOL.md` and `docs/results/optin_api_v1`. Those records
are outside this serving payload. Measured runtime costs do not add accuracy or
final evidence, and a small local timing comparison is not a production SLO.
