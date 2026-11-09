# GuardTel branch-local submission and reproduction

This package records the completed nonprivate single-primary-model study,
resource audit and development API. It is local work on the user's branch;
it is not a remote publication, production release or DP certificate.

## Package map

| Path in submission | Contents |
| --- | --- |
| `source/docs/GUARDTEL_RESEARCH_REPORT.md` | Main write-up with results, costs and limitations |
| `source/docs/results/` | Aggregate evidence, figures, freeze/completion records and hashes |
| `source/src`, `source/scripts`, `source/tests`, `source/configs` | Committed implementation and software checks |
| `source/external/PrvTel` | Required pinned runtime/compatibility source, with revision marker |
| `source/artifacts/models` | Original verified model archive for installer regression/reproduction |
| `source/examples` | Existing synthetic fixtures and five old public offline development truths |
| `serving` | Exact49-file approved serving directory; no offline/raw/final artifacts |
| `MANIFEST.json`, `verify_submission.py` | File identities and standalone integrity check |

The source snapshot includes the96 public final definitions and their completed
ledger so the method is auditable and another final run is refused. It excludes
all raw records, private experiment runs, new180/180/96 oracle labels and per-query
evaluation outputs. The five pre-existing public truths in
`source/examples/development_evaluation/development_truth.json` remain solely an
offline regression fixture; they are never present in `serving` or admitted to
the query API. Historical retained-model state is nonprivate and data-derived;
excluding raw files is not a privacy guarantee.

## Verify before use

Extract the `.tar.gz` into a new directory, then run from any working directory:

```bash
python3 -B -S /absolute/path/to/GuardTel-submission-v1/verify_submission.py
```

Every payload file is checked for hash/size, unexpected files and unsafe paths.
The serving sub-inventory and final completion record are also checked. Hashes
provide integrity relative to the reviewed manifest, not external authentication.
Do not place logs, new environments, generated data or benchmark outputs inside
this immutable package. Store scratch outputs elsewhere. Launchers suppress
bytecode so ordinary serving does not add unlisted cache files.

## Verify software without private data

From `source`, use Python3.12 and the existing compatible inference environment
for the full suite; it requires the pinned dependencies in `requirements.txt`.
Keep that environment outside the submission. The lightweight CI suites run
with Python's site packages disabled and need no raw archive or installed model.
Their exact commands are in `.github/workflows/team-check.yml`.

```bash
cd /absolute/path/to/GuardTel-submission-v1/source
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest discover -s tests -v
python3 -B -S scripts/team_demo.py
```

Tests use invented records or the old public regression fixtures. The optional
learned-generator test is skipped by default. Source export includes required
upstream Python files but not submodule Git history. The included serving payload
is already built; rebuilding through `build_serving_bundle.py` additionally
requires the pinned submodule's Git metadata in a normal checkout. No training,
data acquisition or environment installation starts automatically.

## Run the development API

Use the compatible CPU environment; all neural dependencies remain external:

```bash
python -B /absolute/path/to/GuardTel-submission-v1/serving/scripts/serve_guardtel.py \
  --bundle /absolute/path/to/GuardTel-submission-v1/serving --port 8767
```

It binds localhost. Read `source/docs/SERVING_API.md` for the request/response
contract. Only360 approved calibration/validation query identities are admitted;
changing an ID does not admit a new/final definition. Response fields are
Answer/Abstain, estimate/null, reason and model/policy/artifact versions. The
model loads lazily; warm sampling caches are role-specific and process-local.
Stop the process with Ctrl-C after use.

## Reproduce checks and resource measurements

Read `source/docs/RESOURCE_AUDIT_PROTOCOL.md` and its result before considering
another measurement. The preserved resource numbers are available in public
aggregate JSON and can be checked without starting a server. An optional new
resource run uses only approved development queries, requires localhost binding
permission and writes to an absent scratch directory outside this package.
Use `source/scripts/benchmark_serving_resources.py` with the copied serving
directory outside the supplied `--deny-root`, then export from its sealed run.
Do not describe a new machine's timings as the original measurements.

The package preserves the code, package inventory and frozen result provenance,
not private raw records or a portable preinstalled environment. Exact reproduction
of private oracle values would require the checksum-matched source reference and
separate authorization; it is not performed by these verification commands.

## Final status

The96-query final completed once after its committed freeze. Its completion
record rejects a new execution, even without private run files. The source
catalogue's creation-time `not_evaluated` annotation remains immutable; the
completion ledger and final report are authoritative. Do not run the final
controller to regenerate/tune results, delete guards, or change seeds to repeat
this final. Earlier retention-study finals remain separate and unchanged.

The latest software/package verification summary and archive SHA256 are recorded
alongside the submission in the branch's `docs/results/submission_v1` record.
Large submission/serving payloads remain ignored; no push or team workflow is
part of this work.
