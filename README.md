# GuardTel

CSE310 team project by **Yejun, Bilol and Sunghyun**. GuardTel studies whether a lightweight **Answer / Abstain** gate can reduce serious query errors from a retained PrvTel telemetry generator when serving cannot read raw records.

## Start here: studies organized by topic

Try the [interactive research demo](docs/report/mini_demo.html), with a guided
walkthrough, stored comparisons and numerical controls. The
[local demo launcher](docs/report/DEMO_RUNBOOK.md) also supports genuine inference
from the existing frozen development API on approved questions.

Open the [complete HTML results report](docs/report/results_overview.html) for
interactive comparisons, charts, costs and a searchable ledger of all 28 GuardTel
topics plus the earlier retention and foundation studies. Download/open the HTML
file locally; it works offline.

Read the [study index](docs/studies/README.md),
[documentation entry point](docs/README.md), and
[file structure map](docs/FILE_STRUCTURE.md).
The [real-data SUM/MEAN design](docs/studies/28_ton_sum_mean_design/README.md)
freezes a disjoint source-position reservation, 360 fresh queries, four summary
policies and preset criteria. A joint consistency-based control provides a
stronger comparison. This is a design freeze only; no real trial has run.

The [deployment and cost audit](docs/studies/27_deployment_accounting/README.md)
defines the trusted ingest/serving boundary and adds missing native dependency
costs. The expanded known subtotal is 281,199,569 bytes; full image and complete
process-memory costs remain unresolved, and private deployment is unapproved.

The [mechanism proof reconciliation](docs/studies/26_mechanism_reconciliation/README.md)
resolves the normalization-sign confusion and confirms the rounding fix in the
pinned source. Component vetting remains incomplete; the subsequent boundary
and accounting specification is recorded in study27.

The [actual integer-noise utility experiment](docs/studies/25_integer_noise_utility/README.md)
is completed and closed after exactly 1,230 stored native-vector invocations.
Projected midpoint preserves all 28 adaptive answers per target while reducing
matched SUM MAE by 98.3–98.6% and MEAN MAE by 81.4–83.6% across five unseeded
replicates. Both targets pass the frozen criteria 5/5, with zero observed serious
errors. These are invented-data results; private-release gates remain open.

The fresh [point-rule comparison](docs/studies/23_point_comparison/README.md)
passes its precision criterion in all five invented-data replicates. Projected
midpoint keeps the adaptive rule's 26 answers per target while reducing matched
SUM MAE by 97.9–98.3% and MEAN MAE by 75.0–77.6%. These are structured synthetic
results, with zero observed serious errors; no real-data or private-release gain is claimed.
The subsequent [weighted-integer review](docs/studies/24_weighted_sum_review/README.md)
passed all six invented-input library-map/type checks. Source proof documentation,
component vetting and deployment conditions remain unresolved; no private release
or real-data construction is approved.

The new [summary point-selection rule](docs/studies/22_summary_point_selection/README.md)
is specified and verified with exact interval checks. It preserves certified
midpoints and adaptive acceptance, while minimizing worst absolute interval error
among certified points. No new record accuracy result or simulation is claimed.

The latest [invented SUM/MEAN prototype](docs/studies/21_sum_mean_prototype/README.md)
passes the full-summary feasibility hurdle: adaptive answers18/84 SUM and18/72
defined MEAN cases in every replicate, with zero observed serious errors.
The split-summary allocation fails SUM. Adaptive coverage comes with much larger
matched-query errors than midpoint answers; no generator or real-data gain was tested.

The preceding [SUM/MEAN feasibility specification](docs/studies/20_sum_mean_feasibility/README.md)
fixes clipping, joint count/sum budgets, denominator checks and strong summary
controls. Public arithmetic flagged low-mean feasibility risk; study21 records
the subsequent invented prototype. The specification itself used no records or draws.

The latest [one-shot ToN COUNT comparison](docs/studies/19_ton_count_evaluation/README.md)
is completed and closed: simple and learned hybrids each answer 39/180 queries
with zero observed serious errors; the adaptive summary answers 47/180 with zero.
Neither hybrid meets the improvement criterion, and learned gating adds no answers.
Generator-alone answers all 180 with 86 serious errors. Native error and coverage
tradeoffs remain explicit; this is a structured benchmark, not a private release.

The new [privacy and second-source feasibility audit](docs/studies/13_private_transfer_feasibility/README.md)
finds that private retention requires a fresh ingest mechanism; current artifacts
remain nonprivate. NF-ToN-IoT-v2 is compatible at the header/dictionary level,
but conservative private MEAN bounds are a feasibility concern. That audit
proposed a COUNT-first draft; subsequent construction and evaluation are
recorded in studies18–19 below.

The subsequent [synthetic COUNT prototype](docs/studies/14_synthetic_count_prototype/README.md)
tests noisy summary intervals on invented archives. Excluding public-domain
answers, strict certification answers 488/1,760 query instances at count epsilon=1
and 480/1,760 at epsilon=0.5, with no observed serious errors; unretained source-port
queries remain unanswered. These are engineering diagnostics, not real-traffic
accuracy, a full model comparison or a certified private release.

The [COUNT mechanism review](docs/studies/15_count_mechanism_review/README.md)
adds fixed recordwise encoding, exact integer confidence contracts and a pinned
OpenDP API smoke on invented input. OpenDP remains a provisional candidate;
component vetting and whole-pipeline release gates are still open. No new
real-data evaluation or private deployment is claimed.

The [full ToN V2 source admission](docs/studies/16_ton_v2_source_ingest/README.md)
now verifies all 16,940,496 source records, archive/member integrity and the eight
numeric query fields, and prepares a fixed local 20,000-row cohort. Raw data and
selection details remain ignored. This completes acquisition/validation only;
subsequent candidate construction is recorded below.

The [COUNT comparison infrastructure](docs/studies/17_count_comparison_infrastructure/README.md)
now implements the generator, summary, four arms, resource caps and retained-only
workers, tested on invented target rows. A stronger same-summary interval diagnostic can match every hybrid
certificate answer; the future comparison must include it before claiming that
the generator adds useful coverage.

The [ToN COUNT candidates](docs/studies/18_ton_count_candidates/README.md) have
now been constructed once on the fixed 20,000-row cohort, with full-budget
generator/summary artifacts and a shared split-budget hybrid pair. They remain
ignored and unapproved for private release. Construction itself produced no query
predictions or labels; the subsequent frozen comparison is recorded in study19.

The preceding mixed-aggregate [simple/evidence comparison](docs/studies/12_simple_gate_and_evidence/README.md)
tests the previously missing simpler combination on fresh queries. Simple fallback
answers219/360 with4 serious errors, versus learned220/3, using about84% less
declared retained component state (shared Python runtime excluded). Both meet
the descriptive5% error target, but learned gating has more MEAN coverage while
the simple option has more SUM coverage. No equivalence or generalization is claimed.

The earlier [generator/evidence comparison](docs/studies/11_generator_and_evidence/README.md)
tests whether another generator makes learned GuardTel unnecessary. On its
declared360-query workload, a tree plus simple variance gate answers141 with5
serious errors, versus137/7 for the tree plus frozen learned GuardTel. The tested
tree/GuardTel/retained-evidence fallback answers202 with2, while evidence alone
answers132 with0. These are development tradeoffs on a structured workload;
the missing simple-variance/evidence arm is now tested in the latest study.
No default is promoted.

The [separate MEAN cutoff study](docs/studies/07_mean_cutoff_transfer/README.md)
uses a fixed combined score model and a separate calibration cohort. On its new
180-query test, it answers54 queries within tolerance with no serious errors
observed, versus17 for the old cutoff. This is bounded development evidence on a
new public query mix, not a new final, error guarantee or API-default promotion.
The subsequent [record-transfer check](docs/studies/10_record_transfer/README.md)
preserved those exact predictions and decisions and again found54 answers with
no observed serious errors on20k source rows outside training. This is known-query,
same-source development;363 cohort rows share modeled eight-field values with
training. It does not establish independent traffic or a future error guarantee.

Reading guides now live in topic folders. Frozen source, protocols, reports and
evidence retain their exact paths and hashes; old guide paths point to the new
locations. All completed final evaluations remain closed.

## Branch-local final completed — November 9

The fixed nonprivate consensus candidate has completed one96-query final on
`codex/bilol-guardtel-calibration`. It answers51/96 queries (53.1%) with20/51
serious errors (39.2%), versus frozen v1’s54/96 answers and23/54 serious errors
(42.6%). It removes three serious COUNT errors without losing a correct zero
answer. Both predeclared descriptive criteria pass, but errors remain substantial;
this is not a uniform improvement across error metrics or a production guarantee.

Read the [final report](docs/GUARDTEL_FINAL_RESULTS.md),
[frozen protocol](docs/GUARDTEL_FINAL_PROTOCOL.md) and
[completion record](docs/results/guardtel_final_v1/completion.json).
The final is now scored and closed to reruns/retuning. Earlier development and
serving reports retain their dated pre-final statements and hashes. This is one
primary retained model, not a full multi-training-seed or certified-DP benchmark.
All earlier retention-study finals remain unchanged. No publication is involved.

## Research write-up, resource audit and submission

The [research report](docs/GUARDTEL_RESEARCH_REPORT.md) consolidates the methods,
development/final outcomes, failure analysis and limitations. A separate
[resource audit](docs/RESOURCE_AUDIT_RESULTS.md) used development queries only:
median first query6.02s, warm median91.12ms/p9594.11ms, and sampled peak RSS about
580–585MiB across three local CPU processes. The44.4MB serving bundle and1.16GB
environment-prefix content are measured separately, with sharing/measurement
limits documented. These are local resource observations, not new accuracy scores.

See the [submission/reproduction guide](docs/SUBMISSION_GUIDE.md). From a clean
committed checkout with the verified serving bundle already built:

```bash
python3 -B -S scripts/build_submission.py --out runs/submission/GuardTel-submission-v1
python3 -B -S runs/submission/GuardTel-submission-v1/verify_submission.py
```

Large package payloads stay ignored. The package contains source/public evidence
and the isolated serving artifact, with a manifest; private raw/new oracle/run
files are excluded. The completed final remains closed and nothing is published.

## GuardTel calibration development — November 9

The separate `codex/bilol-guardtel-calibration` branch adds a development-only
Answer/Abstain pipeline:360 public queries, an exact offline oracle, fresh-model
sampling features, calibrated support/variance/combined rules and coverage/error
reporting. Read [the runbook](docs/GATE_CALIBRATION.md),
[protocol](docs/GATE_CALIBRATION_PROTOCOL.md) and
[first development results](docs/GATE_CALIBRATION_RESULTS.md).
Those development results represent one nonprivate seed42 checkpoint and are
separate from the now-completed limited final linked above. The original query
definitions and their hashes remain unchanged; no certified-DP claim is made.

## Local frozen-consensus query API

The calibration branch now includes a local development API and an explicit
serving-bundle builder. Read the [API runbook](docs/SERVING_API.md),
[integration checks](docs/SERVING_API_VALIDATION.md) and
[consolidated handoff](docs/CONSENSUS_HANDOFF.md).

```bash
python3 -B -S scripts/build_serving_bundle.py --out runs/serving/consensus_v1
python -B runs/serving/consensus_v1/scripts/serve_guardtel.py \
  --bundle runs/serving/consensus_v1 --port 8767
```

Building uses tracked inputs and the initialized pinned submodule; serving
requires the compatible CPU inference environment. Existing bundle paths are
refused. The API binds localhost and admits only the360 approved development
queries. It returns Answer/Abstain, estimate/null, reason and artifact versions.
Raw data, offline truths, research runs and final-query definitions are excluded.
The fixed candidate is experimental/nonprivate. Its separate numerical final is
complete; the HTTP API still blocks final and new query definitions.

## Run the trained model

The trained seed42 model archive (33.3 MB) is included in this checkout. On Linux
or WSL2 with Miniforge/conda, setup installs both the CPU runtime and the verified
model; no release download or training is needed:

```bash
git clone --recurse-submodules https://github.com/Yejun620/GuardTel.git
cd GuardTel
bash scripts/setup_inference.sh
conda activate "$PWD/.conda-inference"
python scripts/sample_model.py --rows 2000 --out runs/demo/fresh.csv
```

The merged `main` branch contains the inference handoff and bundled model.
See [MODEL_INFERENCE.md](docs/MODEL_INFERENCE.md) for the serving API and
[validation](docs/INFERENCE_VALIDATION.md) for tested scope.

## Clone and run your first experiments

The default `main` checkout contains these examples. Check out the separate
calibration branch for the November9 development pipeline above.

```bash
git clone --recurse-submodules https://github.com/Yejun620/GuardTel.git
cd GuardTel
python3 scripts/team_demo.py
python3 scripts/evaluate_saved_outputs.py
```

The first example needs **Python 3.10+ only**. It runs on CPU, with no pip packages, CUDA, conda, dataset download or training. It prints estimates for the eight already-inspected development queries using a bundled 512-row sample of generated data.

**This example replays a fixed non-private synthetic CSV. It does not run fresh VAE inference, implement the risk gate, or establish privacy.** Its purpose is to let the team agree on the sampling and query interfaces immediately after cloning. See [the handoff guide](docs/TEAM_HANDOFF.md) for code examples and owners.

Run the same dependency-free checks as CI:

```bash
python3 -m unittest discover -s tests -p test_team_demo.py -v
python3 -m unittest discover -s tests -p test_saved_evaluation.py -v
```

On Windows, use `py -3` in place of `python3` if that is your Python launcher. If you cloned without submodules, run `git submodule update --init --recursive` before using the full PrvTel runtime.

## Reproduce the saved experiment results

`python3 scripts/evaluate_saved_outputs.py` evaluates all six bundled 20,000-row synthetic outputs against five inspected development-query answers. It reproduces the per-seed errors and group means below using only Python 3.10+; no GPU, pip packages or dataset download is needed. Integrity checks cover the CSVs, workload and truth file.

The outputs are frozen results from the existing models, not fresh decoder samples. Subsampling/replaying these CSVs does not measure fresh VAE sampling variability. The development truths are **offline evaluator inputs** and must not be included in serving/gating. This small workload is a starting regression benchmark, not gate calibration or final performance validation.

## Current evidence — October 31, 2026

| Completed group | Input | Epochs per seed | Seeds | Mean development relative error | Seed sample SD |
| --- | --- | ---: | --- | ---: | ---: |
| Non-private native-core reference | 20k raw selected flows | 200 | 42, 43, 44 | 32.88% | 2.93 percentage points |
| Internal noise-preprocessing v2 variant | One selected 20k sanitized table | 100 | 42, 43, 44 | 34.72% | 2.37 percentage points |

Each group also passed its two-epoch smoke. Checkpoint reload, finite decoded output and schema checks passed. [Machine-readable results](docs/results/development_2026-10-31.json) contain per-seed/query results. These are five-query developmental scores, not accuracy or final evaluation. The two groups use different model/input settings and do not isolate the effect of DP or epoch count.

The native-core reference is an **NF-UNSW-NB15-v2 eight-field adaptation**, not the paper's identical NF-IoT dataset/schema or published numerical reproduction. **The native DP path remains unresolved; no certified DP guarantee is claimed.** The detached school-server queue has completed four of twelve reservations and is waiting for reviewed native-DP input. Later conditional jobs have not run. Queue snapshots in this repository are historical; they do not auto-start on a new clone.

The learned-generator adapter and its pinned model bundle are included. The
development gate prototype is described above. Its branch-local numerical final
is complete; a production model/gate/API release remains future work. Preserve
the scored final queries and do not reuse them as an untouched test.

## Full PrvTel environment and training

The neural runtime is separately supported on **Linux, conda and Python 3.12**. GPU training additionally needs a compatible NVIDIA driver/GPU. Creating this environment does not start training:

```bash
bash scripts/setup_environment.sh
conda activate cse310
python scripts/check_environment.py --out runs/environment/validation.json
```

If conda activation is unavailable, first source your own conda installation's `etc/profile.d/conda.sh`. Use `--gpu` on the environment check when you intend to train. Full setup installs pinned dependencies; the CPU handoff example above does not require them.

Raw data and full training folders stay outside Git. One verified, compressed integration model is included under `artifacts/models/`. To prepare the official dataset after full setup:

```bash
python scripts/acquire_nf_unsw.py
python scripts/prepare_overnight_100k.py
```

See [dataset provenance](docs/datasets/NF_UNSW_NB15_V2.md), [setup](docs/SETUP.md), [training](docs/PILOT.md) and [tmux monitoring](docs/TMUX_MONITORING.md). Existing long experiment plans refer to school-server prerequisite artifacts; do not treat them as checkout smoke tests.

## Team workflow

Create a personal feature branch after cloning:

```bash
git switch -c bilol/query-workload
# or: git switch -c sunghyun/serving
```

The general team workflow uses feature branches and PRs into `main`; this user's
current research work stays on `codex/bilol-guardtel-calibration`; pushing that
personal branch does not merge or publish a team release. Use development
queries for implementation/calibration. The96-query final has been scored once
after its freeze and is closed to further tuning or reruns. Bilol owns query
semantics and offline evaluation, Sunghyun owns serving, and Yejun owns
generator/privacy/gate integration. [TEAM_HANDOFF.md](docs/TEAM_HANDOFF.md)
records the earlier handoff context.

## Documentation

- [Study folders and reading order](docs/studies/README.md)
- [Full file structure](docs/FILE_STRUCTURE.md)
- [Verified branch-local submission and archive checksum](docs/results/submission_v1/README.md)
- [Team handoff and immediate next tasks](docs/TEAM_HANDOFF.md)
- [Python/GPU environment](docs/ENVIRONMENT.md)
- [Pinned official PrvTel source](docs/UPSTREAM.md)
- [PrivBayes compatibility repair](docs/PRIVBAYES_COMPATIBILITY.md)
- [Privacy audit](docs/PRIVACY_AUDIT_2026-10-30.md)
- [Evaluation protocol](docs/EVALUATION_PROTOCOL.md)
- [Reference queue and conditional prerequisites](docs/NATIVE_REFERENCE_QUEUE_2026-10-31.md)
- [First meeting plan](docs/team_meeting_plan_2026-10-28.html) — dated October 28; its experiment status is historical.

Final presentation/demo: **December 7, 2026**, per the proposal.
