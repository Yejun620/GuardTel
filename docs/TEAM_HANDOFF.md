# GuardTel team handoff

**Later branch-local final update:** the [96-query final](GUARDTEL_FINAL_RESULTS.md)
is now complete and closed to reruns. The unchanged consensus candidate answers
51/96 queries, with20/51 serious errors, after a separately committed freeze.
This is a nonprivate single-primary-model evaluation, not a production/API release
or completed multi-training-seed benchmark. Earlier statements below that the
final was unscored describe the pre-final handoff. All earlier runs/snapshots
remain unchanged; the current work stays local on the user's personal branch.

November9 update: main already includes the merged model/inference handoff.
The separate `codex/bilol-guardtel-calibration` branch adds the
[development gate pipeline](GATE_CALIBRATION.md) and
[first development results](GATE_CALIBRATION_RESULTS.md). It uses one nonprivate
checkpoint; the96-query final and native-DP certification remain unfinished.
The [saved-output consensus probe](SAVED_ZERO_CONSENSUS_RESULTS.md) now reaches
52.2% calibration coverage with21.3% serious error among answers. This adaptive
development result uses two additional saved synthetic outputs, not fresh
checkpoint inference, and leaves all prior gates/results unchanged. It is not
the default serving policy. A separate
[frozen-rule validation extension](SAVED_CONSENSUS_VALIDATION_RESULTS.md) now
answers99/180 validation queries (55.0%) with28/99 serious errors (28.3%),
versus v1’s59.4% coverage and31.8% serious-error rate. Both fixed descriptive
criteria pass. This is previously inspected development-validation, not a final
test; no rule was refitted and the96-query final remains unscored.
The [local development API](SERVING_API.md) and
[consolidated evidence handoff](CONSENSUS_HANDOFF.md) are ready. Its isolated
bundle excludes raw/offline/final artifacts and passed real CPU HTTP checks;
it is separate from the historical replay demo below. Review the
[verification limits](SERVING_API_VALIDATION.md) before integration or release.
The original sharing-branch/pending-merge instructions below are historical.

## First five minutes

Before the handoff PR is merged, clone the sharing branch below. This provides the current code even while `main` still points to the initial workspace.

```bash
git clone --recurse-submodules --branch yejun/prvtel-pilot https://github.com/Yejun620/GuardTel.git
cd GuardTel
python3 scripts/team_demo.py
python3 scripts/evaluate_saved_outputs.py
python3 -m unittest discover -s tests -p test_team_demo.py -v
```

Python 3.10+ is the only requirement for this example. On Windows, `py -3` can replace `python3`. The full Linux/Python3.12/conda/GPU environment is optional for this first handoff. The script works from any current directory and does not import PyTorch or read `data/` or `runs/`.

`examples/nonprivate_demo/` contains 512 uniformly selected rows from a completed non-private generator's synthetic output, with a source/hash manifest. The fixture was selected exclusively from `synthetic.csv`; the raw archive was not used to build it. Non-private generated records are not a DP-safe release. The 512-row integration sample is not a performance benchmark.

## Saved-output experiments available now

`examples/development_evaluation/` contains six full 20,000-row synthetic outputs: native non-private 200-epoch seeds42/43/44 and the internal v2 noise-variant 100-epoch seeds42/43/44. Run `python3 scripts/evaluate_saved_outputs.py` to reproduce the five-query development scores. No raw records, neural weights, fresh inference or final-query answers are required.

The bundle includes exact answers for those five **already-inspected development queries**. They are offline evaluator inputs, not serving or gate inputs. Keep the entire offline evaluation bundle outside the serving container/allowed artifact list. These artifacts do not establish DP; the experimental groups differ in settings and are not a controlled DP-effect comparison.

Use this bundle to develop metrics, validate query semantics and investigate existing model outputs. The current five truths are too small for training/calibrating a credible reliability gate or establishing generalization. New query truths require the separate raw-data oracle. Resampling a saved CSV is not fresh VAE generation.

Existing clones can get this handoff with `git fetch origin`, `git switch yejun/prvtel-pilot`, then `git pull --ff-only`. Create your own feature branch from this shared revision; after it is merged, use `main` as the base for subsequent work.

## Shared starting interfaces

```python
import sys
from pathlib import Path

root = Path.cwd()  # run this example from the repository root
sys.path.insert(0, str(root / "src"))
from guardtel.team_demo import CsvReplayGenerator, execute_query

generator = CsvReplayGenerator(root / "examples/nonprivate_demo")
rows = generator.sample(seed=42, n_rows=512)
query = {
    "id": "udp",
    "aggregate": {"function": "count", "column": None},
    "predicates": [{"column": "PROTOCOL", "operator": "eq", "value": 17}],
}
result = execute_query(rows, query, archive_rows=20_000)
```

`sample` returns a list of numeric row dictionaries and exposes `artifact_version`. This temporary backend samples the fixed CSV with replacement. It does not load a trained model or generate new VAE output. The real `PrvTelGenerator` now provides the same logical sampling interface; see [MODEL_INFERENCE.md](MODEL_INFERENCE.md). Run CPU setup to install the verified model bundled in the checkout first.

`execute_query` implements the existing `configs/evaluation/query_split_v1/development.json` shape. It supports COUNT(*), SUM, MEAN and conjunctions of numeric `eq/ne/lt/le/gt/ge` predicates. COUNT/SUM scale by `archive_rows / sample_rows`; MEAN does not. Empty MEAN returns `estimate: null, defined: false`; an empty COUNT is zero. Output includes synthetic support, never true/raw support or a correctness guarantee. This small executor is an integration starting point for Bilol's fuller evaluator, not the completed evaluation framework.

Current demo responses explicitly state `backend: csv_replay`, `fresh_vae_inference: false`, `gate_implemented: false`, and `privacy_guarantee_claimed: false`. Preserve these distinctions in the API/UI.

## Owners and first PRs

| Owner | First deliverable | Initial input | Validation |
| --- | --- | --- | --- |
| Bilol | QuerySpec validation, development-query executor and a separate offline oracle | Existing development query specs; bundled synthetic CSV; official raw data acquired separately | Shared COUNT/SUM units and scaling; empty/zero cases; oracle truth stays outside serving |
| Sunghyun | Small query API using the replay adapter | `sample(seed, n_rows)`, QuerySpec and artifact version | No raw-data dependency; label replay/non-private mode; later replace backend with learned adapter |
| Yejun | Learned-generator adapter and artifact manifest; native DP preprocessing correction/validation; then risk gate | Existing school-server checkpoints and audit findings | Regeneration from retained artifacts; precise privacy scope; development-only calibration |

Use personal feature branches and PRs into `main`. Do not ask all teammates to rerun the same GPU training. Workload/API development can proceed using the dependency-free example. The pinned integration model archive is now in `artifacts/models/`; CPU setup verifies and installs it. School-server access is unnecessary.

## What is complete, and what remains

- Complete: school-server runtime, pinned upstream integration, data acquisition, train/save/reload/generate pipeline, repeated developmental experiments, source/artifact checks, detached queue and monitoring on the existing server.
- Shared now: reproducible code/configs/tests, the generated-only integration fixture, six saved model outputs with an offline evaluator, the minimal replay/query interface, compact results and the audit/protocol documents.
- Open: reviewed native-DP input and its accounting, Answer/Abstain gate, baselines and held-out final-query evaluation.

The native queue currently waits at ε=2 preprocessing input. It does not fix the audit automatically. Its ε=2 repeats and optional scaling/ablation/ε=5/10 jobs have not completed. Raw archive data, other model runs, signed dataset URLs, SSH credentials and training folders are not repository payloads.

## Full runtime, data and model work

Follow [SETUP.md](SETUP.md) for Linux/conda/Python3.12. `scripts/setup_environment.sh` configures the named `cse310` environment and does not start training. Run a CPU environment check first, then add `--gpu` on a GPU machine.

`scripts/acquire_nf_unsw.py` fetches the official open academic dataset and creates the 20k pilot. `scripts/prepare_overnight_100k.py` prepares the separate 100k input from the local archive. Keep the dataset's academic-use/citation conditions. Data is not needed for the bundled integration demo.

School-server experiment plans are frozen historical configurations, not portable automatic jobs: they require particular prior run folders and reviewed manifests. A new clone starts no tmux sessions, training or downloads. Keep the frozen final-query archive unscored until the team's evaluation freeze.

## Fresh inference handoff — November 3, 2026

The real adapter and its 33.3 MB model archive are included in the sharing branch.
Run `bash scripts/setup_inference.sh` to install the CPU environment and verified
model, then `scripts/sample_model.py` to generate fresh rows. No release upload,
raw data or GPU training is needed. Until the PR is merged, clone the sharing
branch rather than default `main`. See [MODEL_INFERENCE.md](MODEL_INFERENCE.md).
