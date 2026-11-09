# Serving API integration checks

November 9, 2026. Artifact:
`guardtel-dev-consensus-5c10d3f5a60c77e10111`.
The directory has49 files and44,395,977 bytes, including its manifest. The two
auxiliary CSVs account for1,170,534 bytes. Python dependencies and memory caches
are outside that directory measurement.

## Ready artifact and interface

The local verified directory is `runs/serving/consensus_v1`. It is ignored by
Git; the builder/specification, code and aggregate verification records are
tracked. From this checkout, the existing isolated CPU environment can launch it:

```bash
/tmp/guardtel-calibration-runtime/bin/python -B \
  runs/serving/consensus_v1/scripts/serve_guardtel.py \
  --bundle runs/serving/consensus_v1 --port 8767
```

That runtime path is specific to the development machine and may be temporary.
Other machines need the compatible CPU environment described in the
[API runbook](SERVING_API.md) and existing inference setup. The test server was
stopped; this handoff leaves no background API running.

## Checks performed

- **Explicit package inventory.** Only49 approved files are present: model,
  required Python/upstream code, public definitions, fixed parameters and two
  synthetic CSVs. No raw archives, oracle modules/labels, evaluation bundles,
  research runs, other synthetic outputs or final-query definitions are shipped.
  The retained model is checked against its pinned trusted manifest before its
  required pickles are deserialized.
- **Private-input-free build.** A second build ran with Python reads denied for
  workspace data/runs/research and known raw/oracle filenames. It produced the
  identical inventory, hashes and content-based artifact version. The model came
  from the tracked verified archive; upstream code came from the pinned Git
  revision. No private experiment input or new model download was needed.
- **Actual isolated CPU/HTTP execution.** A copied bundle ran from an empty
  temporary working directory. Its child process denied Python file opens under
  the entire original workspace and denied known offline/raw filenames anywhere.
  It used only its own code/artifacts plus the existing Python environment.
  No oracle values or measured query errors were read or scored.
- **Real API paths.** Three already-inspected calibration queries exercised an
  accepted estimate, sampling-uncertainty abstention and the actual
  `saved_output_support_disagreement` abstention. Abstentions returned null.
  A repeated request returned an identical response. An unapproved definition
  returned403 while `model_loaded` was still false. The bounded expanded check
  took about6.9 seconds on this machine; this is not a latency benchmark.
- **Invented-record regression tests.** Eleven new dependency-free tests cover
  strict inventory, extra truth-file rejection even if a manifest is rewritten,
  model/hash/symlink/policy changes, frozen catalogue identity, role-specific
 4096x5 budgets and caching, final-query ID spoofing, undefined means, null
  estimates, JSON errors and HTTP status/response behavior. HTTP unit tests use
  in-memory transport; the separate learned check exercises real localhost TCP.
- **Broader checks.** The full suite ran100 tests:99 passed and one opt-in
  learned-generator test was skipped. The actual learned API check above passed
  separately. The same dependency-free CI suites also run from tracked files
  without private data, run artifacts or an installed model.

The initial two-query learned check was expanded to exercise consensus-specific
abstention; its first output was preserved. This was additional integration
coverage with unchanged model/rule/seeds, not a threshold change, performance
evaluation or final rerun. All test servers were stopped afterward.

## Reproduce checks without changing studies

The standard API regression test needs only Python:

```bash
python3 -B -S -m unittest discover -s tests -p test_query_api.py -v
```

For the optional bounded learned check, copy a verified bundle outside the
workspace and choose an absent output directory. It requires the CPU inference
environment and permission to bind a localhost socket:

```bash
python -B scripts/smoke_serving_bundle.py \
  --bundle /absolute/path/to/copied/bundle \
  --out /absolute/path/to/new/smoke-output \
  --deny-root /absolute/path/to/original/workspace
```

The output contains per-query API responses and must stay outside tracked
reports. It is not an oracle evaluator. Only calibration-role learned requests
were exercised live here; validation-role budget/dispatch was checked with
invented records and the previously sealed validation study. No new serving
quality score, Linux/GPU result or production load test is claimed.

Python audit hooks are not an OS sandbox; bundle hashes are integrity checks
relative to the reviewed artifact, not external publisher authentication.
Dependencies and native library reads remain outside that boundary. The model
and outputs are nonprivate, and no DP or accuracy guarantee is established.
The original final96 catalogue, old source bindings and all prior study/run
bytes were preserved. There was no final scoring, training, remote publishing
or default-policy promotion.

Public records: [bundle inventory](results/serving_api_v1/inventory.json) and
[aggregate verification](results/serving_api_v1/summary.json).
Consolidated evidence/next decision: [CONSENSUS_HANDOFF.md](CONSENSUS_HANDOFF.md).
