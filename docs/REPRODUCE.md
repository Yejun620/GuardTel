# Reproducing the GuardTel paper results

This guide covers the results in `paper/GuardTel Final.pdf` (source `paper/main.tex`): getting the data,
building the archives, preparing the models, building the summaries and questions, and running the evaluation.
Steps marked **[smoke-verified 2026-12-09]** were run on 2026-12-09. The log is
`docs/results/paper_review_cpu_2026-12-09_v1/reproduce_smoke.json`, produced by
`scripts/paper_review_cpu_reproduce_smoke.py`. Generator training needs a CUDA GPU and was **not**
re-run.

The models are non-private. This study adapts PrvTel without its differential-privacy (DP) mechanism. It is not a
reproduction of the PrvTel paper's numbers and makes no DP claim. Never read or run
`configs/evaluation/query_split_v1/final_queries.json`; see `docs/reports/10_EVAL_CONTRACT.md`.

## 0. Environment

```bash
git clone --recurse-submodules https://github.com/Yejun620/GuardTel.git && cd GuardTel
git switch yejun/team-integration-2026-11-21        # branch holding the paper pipeline
bash scripts/setup_environment.sh                   # conda env "cse310": Python 3.12, torch 2.5.1+cu121, pinned requirements
conda activate cse310
python scripts/check_environment.py --out runs/environment/validation.json   # add --gpu before training
```

- `external/PrvTel` is pinned to upstream commit `87750339670b63a9568036fdc607df623b47bf71`.
- TVAE, CTGAN and Gaussian Copula use a separate SDV environment: sdv 1.22.1, ctgan 0.13.0, rdt 1.17.0,
  copulas 0.15.0 and torch 2.5.1. The exact pins are in `runs/paper_benchmark_2026-12-02/baseline_environment.freeze.txt`.
  Create it with `python -m venv <dir> && <dir>/bin/pip install -r <that freeze file>`.
  Then point `BASELINE_PYTHON` in `scripts/paper_common.py` at it; the original runs used `/tmp/guard-paper-baselines-20261202`.
- Most scripts refuse to overwrite their outputs: they write with `exclusive=True`, verify hashes in a frozen `protocol.json`,
  or keep earlier incomplete attempts. On a machine that already has the `runs/` folders, re-running a stage is either refused
  or skipped as done. To reproduce from scratch, use a fresh clone. On a machine other than the original, the GPU queue
  scripts also need their fixed GPU ID and the external `gpu_admission` import edited; the per-job scripts below avoid both.

Set `CUDA_VISIBLE_DEVICES=''` for every CPU stage. The evaluation scripts require it to be set to the empty string.

## 1. Data acquisition (CPU, internet)

| Archive | Command | Result |
|---|---|---|
| NF-UNSW-NB15-v2 | `python scripts/acquire_nf_unsw.py` | `data/raw/nf_unsw_nb15_v2/` (2,390,275 rows; zip/CSV SHA-256 in `manifest.json`) **[smoke-verified: checksums]** |
| NF-ToN-IoT-v2 | `python -B scripts/paper_conditional_external.py` | `data/raw/nf_ton_iot_v2/NF-ToN-IoT-v2.zip`, plus the 100k sample in step 2 |
| NF-CSE-CIC-IDS2018-v2 | `CUDA_VISIBLE_DEVICES='' python -B scripts/paper_cpu_extension_worker.py --stage 15` | `runs/paper_cpu_extension_2026-12-06_v1/external/{selected.csv,source_rows.npy}` (100k of 18,893,708 rows, seed 2026120615) |

Sources and licences are listed in `docs/datasets/` and the manifests. The datasets are free for academic use with citation.

## 2. The 100k-row archives (CPU)

```bash
python scripts/prepare_overnight_100k.py          # earlier project archive; its rows are excluded below
python -B scripts/paper_followup_prepare.py       # UNSW nested 50k/100k/200k row-disjoint samples (seed 2026120301)
```

- **UNSW:** the archive used is `data/processed/nf_unsw_nb15_v2/followup_disjoint_2026-12-03/100000/selected.csv`
  (SHA-256 `ced6577b…`). **[smoke-verified]** It equals `raw[source_rows.npy]`, and it shares 0 rows with `overnight_100k`.
- **ToN:** `data/processed/nf_ton_iot_v2/paper_100k_2026-12-04/selected.csv` (seed 2026120402).
- **CIC:** comes from step 1.

The SHA-256 of all three archives is recorded in `runs/paper_cic_five_seed_2026-12-08_v2/cpu/final5seed/config/protocol.json`.
**[smoke-verified]**

## 3. Generators (GPU; about 1.3–1.7 h per native seed, 13–25 min per TVAE seed on a TITAN RTX)

Each archive has PrvTel-adapted native VAE and TVAE models for seeds 42, 43, 44, 48 and 49. Gaussian Copula is one fit with
five sampling repeats. Each fit produces one 100k-row generated table (`bank.npz`, key `values`, int64, 100000×8).

| Archive | Queue (as originally run) | Per-job command |
|---|---|---|
| UNSW seeds 42–44 | `python -B scripts/paper_followup_queue.py` | `python scripts/paper_followup_job.py --id fresh_native_42` (TVAE: `fresh_tvae_42` under the SDV env) |
| UNSW seeds 48/49 | `python -B scripts/paper_five_seed_queue.py` | `python -B scripts/paper_five_seed_queue.py --worker extra_native_48` |
| ToN | `python -B scripts/paper_ton_queue.py` | `python scripts/paper_ton_job.py --id ton_native_42`; Copula: `--copula` (CPU) |
| CIC seeds 42–44 | `python -B scripts/paper_cic_gpu_queue.py` | `python scripts/paper_cic_gpu_worker.py --id cic_native_42`; `--copula` |
| CIC seeds 48/49 | `python -B scripts/paper_cic5_queue.py` | `python scripts/paper_cic5_worker.py --id cic_native_48` |

To train one native model by hand:

```bash
python scripts/run_prvtel_pilot.py --config configs/paper_cic_five_seed_2026-12-08_v2/native/cic_native_48.json --out <new dir>
```

- `--epochs N`, `--limit-rows N` and `--generate-rows N` shrink the run for a smoke test.
- The script refuses to start without CUDA. The 2026-12-09 smoke attempt on a CPU-only process stopped at this check
  (`CUDA is unavailable`), so training was **not** smoke-verified.

The banks and weights are not in Git. A user without a GPU must obtain the banks from the authors; with them, every later
step runs on CPU. **[smoke-verified]** Re-executing all 2,754 questions on every 100k bank reproduces the sealed model
points for all three archives.

## 4. Retained summaries and the question workload (CPU, under 2 min each)

- **Small grid and histogram summaries:** `python -B scripts/submission_cpu_study.py --stage features`, which calls
  `scripts/build_submission_synopses.build_candidates`.
  - Output: `runs/paper_submission_cpu_2026-12-05/{summaries,synopses}/`.
  - **[smoke-verified]** Rebuilding the public fine grid for UNSW gives arrays identical to the retained `cells.npz`.
- **Larger refined histograms (the "large histogram" in the paper):**
  - UNSW and ToN: `paper_cpu_extension_worker.py --stage 12`.
  - CIC: `python -B scripts/paper_closeout_worker.py --stage 4`.
  - The 1 MiB-cap picks are recorded in each `selection.json`.
- **Questions:** `scripts.paper_cpu_extension_common.fresh_queries()` generates the questions without reading data or
  labels. They are registered in `configs/paper_cic_five_seed_2026-12-08_v2/queries.json`: 2,754 questions, of which 864
  form the evaluation split. **[smoke-verified: exact regeneration]**

## 5. Evaluation (CPU)

```bash
CUDA_VISIBLE_DEVICES='' python -B scripts/paper_cpu_extension_queue.py          # stages 1-15, original 2-archive study
CUDA_VISIBLE_DEVICES='' python -B scripts/paper_cic5_evaluate.py --phase final5seed
```

The second command produces `runs/paper_cic_five_seed_2026-12-08_v2/cpu/final5seed/`, in this order:

1. `features/`: generated-table features.
2. `synopsis_features/`: retained-summary features.
3. `calibration/`: rules fitted on calibration labels only.
4. `serving/`: decisions, sealed with SHA-256 before grading.
5. `evaluation/`: scoring with offline references.
6. `resources/`: latency and memory, via GNU time.

Offline references are computed on the archive, cross-checked by an independent SQLite implementation, and stored under
`offline_labels/`.

To check the paper's numbers without re-running serving, re-score the sealed decisions:

```bash
cd scripts && python -B paper_review_cpu_rescore.py    # also re-scores at stricter tolerances
```

**[smoke-verified]** At rho=0.5 this reproduces all 69 method rows behind Table III and Fig. 4.

## 6. Figures and paper (CPU, needs LaTeX)

```bash
cp -r paper /tmp/paper_copy && cd /tmp/paper_copy && python figures/build_figures_final2.py   # run on a COPY; it overwrites outputs
python -B scripts/paper_figures_final2.py            # full build and verification (needs tectonic/pdflatex, pdftotext, pdftoppm)
```

**[smoke-verified]** `build_figures_final2.py` on a copy regenerates plot data identical to `paper/results/final2_plot_data.csv`.

## 7. Unit tests

```bash
python -B -m unittest discover -s tests              # 324 tests, 7 skipped (2026-12-09)
python -B -m unittest tests.test_app_cpu_extension tests.test_app_cic5 tests.test_app_cic5_evaluation tests.test_app_cic_gpu
```

**[smoke-verified]**

## Known gaps

- Training is GPU-only and takes about 30 GPU-hours across 3 archives × 2 neural families × 5 seeds. It was not re-run.
- Generated banks, weights, raw archives and per-question labels are not in Git.
- Three files pinned in `configs/release/release_v1.json`
  (`runs/oracle/calibration_v1_truth.json` and `runs/pools/native_nonprivate_seed42_v1_k20_n20000.{npz,json}`)
  are missing from this working copy, so `verify_release` fails here. They belong to the earlier contract-v1 release, not
  to the paper pipeline above.
- Run-to-run determinism of GPU training was not tested. The sealed banks are the reference artifacts.
