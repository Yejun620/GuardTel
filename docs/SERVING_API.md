# Frozen consensus development API

This local API applies the fixed consensus candidate to the360 approved
calibration/development-validation queries. It returns Answer/Abstain, estimate,
reason, model/policy version and content-based bundle version. It has no raw
archive, truth-file or oracle dependency. It is not the final team release.

## Build from GuardTel

Use the initialized pinned PrvTel submodule and tracked model archive. Building
needs Python's standard library and Git, not a data download, oracle, private
run, training job or neural-runtime installation:

```bash
python3 -B -S scripts/build_serving_bundle.py --out runs/serving/consensus_v1
```

Existing output paths are refused. The builder copies an explicit file list,
verifies model/CSV hashes and the pinned upstream revision, and packages only
runtime Python code, public development definitions, approved parameters,
the retained model and two saved synthetic CSVs. It never copies a source
directory wholesale. Offline labels, report evaluators, final definitions,
raw data, research runs and all other saved outputs are excluded.

## Launch the isolated bundle

Use an environment compatible with the existing CPU inference requirements.
The neural dependencies are not bundled. The original Linux setup is documented
in the repository's MODEL_INFERENCE guide; the separate macOS CPU runtime used
for this handoff is recorded in its validation document. No installation occurs
automatically and no frozen research environment is changed.

Copy the entire generated bundle to an empty location if desired, then run:

```bash
python -B /absolute/path/to/bundle/scripts/serve_guardtel.py \
  --bundle /absolute/path/to/bundle --port 8767
```

The launcher imports code from that bundle, verifies every file before model
deserialization, and binds only `127.0.0.1`. No repository/data/runs directory is
needed at runtime. `GET /health` returns the bundle/model/policy versions and
whether the model has been loaded. It verifies the package at startup; model
initialization is lazy and the first query can be slow.

## Query interface

`POST /query`, `Content-Type: application/json`, accepts exactly a QuerySpec:

```json
{
  "id": "duration_development_demo",
  "aggregate": {"function": "count", "column": null},
  "predicates": [
    {"column": "FLOW_DURATION_MILLISECONDS", "operator": "ge", "value": 10000}
  ]
}
```

For example:

```bash
curl -s http://127.0.0.1:8767/health
curl -s http://127.0.0.1:8767/query \
  -H 'Content-Type: application/json' \
  --data '{"id":"duration_development_demo","aggregate":{"function":"count","column":null},"predicates":[{"column":"FLOW_DURATION_MILLISECONDS","operator":"ge","value":10000}]}'
```

The response contains `query_id`, `decision` (`answer` or `abstain`), `estimate`
(null on abstention), `reason`, `artifact_version`, `model_artifact_version`,
`policy_version`, `scope`, both backend names and `privacy_guarantee_claimed:false`.
There are no truth, raw-support or measured-error fields. Abstention reasons are
the original undefined/support/uncertainty reasons or
`saved_output_support_disagreement`. An answer is a heuristic decision, not an
accuracy certificate.

Only logical query identities already in the approved development catalogue
are admitted. Predicate ordering, numeric spelling and a client-supplied ID do
not bypass this check. Final and new query definitions return403 before model
sampling. Malformed JSON/QuerySpec returns400; an unsupported content type
returns415; an internal execution failure returns500. Request bodies are capped
at16KiB. No file paths, URL fetches, uploaded records or tuning parameters are
accepted. Stop the local process with Ctrl-C when finished.

## Fixed behavior and artifact boundaries

The seed42 model produces five4096-record batches with the original role-specific
seeds. Batches are cached separately for calibration and validation until process
exit; repeated queries do not change the sampling budget or use fresh seeds.
COUNT/SUM scale to public N=20,000; MEAN pools qualifying rows and may be
undefined. The original relative-SE/support policy and `decide_consensus` code
are reused unchanged. Auxiliary support uses the full saved20k seed43 and20k
seed44 outputs without resampling or new checkpoint inference.

The serving directory includes the retained nonprivate model's verified pickles,
Annoy indexes and metadata because the existing trusted adapter requires them.
Only the pinned project model is deserialized. The exact bundle inventory and
hashes reject missing, changed, symlinked or added files. Hashes establish
integrity relative to the reviewed bundle, not external publisher authentication.
The launcher suppresses bytecode files so startup does not change the inventory.

Extra synthetic artifacts cost1,170,534 CSV bytes beyond the retained model and
runtime code. The Python environment and in-memory caches add further costs;
the package size is not a complete deployed storage/RAM measurement. This is a
local single-process development interface, without a public-service deployment.

The model and auxiliary outputs are nonprivate. The exact-label calibration is
also outside a private-system claim. Shared model omissions and substantial
remaining development errors persist. Previous development-validation was
already inspected; it is not an untouched final. The96 final queries remain
unscored and are not present in this package. No accuracy/DP certification,
policy promotion or final-release authorization follows from API integration.
