# GuardTel

CSE310 team project by **Yejun Lee, Sunghyun Choo, Bilol Meliboev, and Jungu Kang**. GuardTel studies per-query **Answer / Summary / Abstain** decisions when serving cannot read the original network flow records.

## Final manuscript — December 8, 2026

[GuardTel Final.pdf](paper/GuardTel%20Final.pdf) is the six-page report after the figure review. [Final Overleaf ZIP](paper/GuardTel%20Final%20Overleaf.zip) contains editable main.tex, authors.tex, vector figures and optional supplementary source. Every body paragraph and all four tables are preserved from the preceding validated Final. The architecture now separates certified outputs, empirical estimates and abstention, including the conditional nonemptiness check. Coverage whiskers show the actual min–max across five repeats, **not confidence intervals**. The residual-risk figure reports both percentages and unsafe/added counts; **N/A (0 added)** is distinct from zero observed errors among actual additions. The retention figure is unchanged.

[Final validation](paper/results/final_validation.json) independently rebuilds the source ZIP and checks 132 printed table values, all 138 original plot values, 120 newly aggregated repeat counts, eight caption placements, reference distances, embedded fonts and protected source hashes. All six pages were visually reviewed. Architecture is on page 2; coverage on page 4; retention on page 5; residual-model risk on page 6. Tables I/II are on page 3, III on page 4 and IV on page 6. [Finalization manifest](paper/finalization.json) records PDF/source/evidence hashes. The [previous Final](paper/archive/final_before_figure_review_2026-12-08/GuardTel%20Final.pdf), [Draft9](paper/GuardTel%20Draft9.pdf) and earlier versions are preserved. No new training, query execution, error scoring or model selection was performed.

For Overleaf, select main.tex as the main document and use pdfLaTeX. Figures regenerate from bundled aggregates with `python figures/build_figures_final2.py` (NumPy, Matplotlib and Liberation Serif required). The current manuscript input is `paper/final2_template.tex`; historical Draft9 builders intentionally reproduce the older revision. The supplement is optional supporting material, not a confirmed CSE310 requirement. Raw archives, weights and generated tables remain separate dependencies; the package reproduces the paper, not training. The research remains exploratory and non-private, with no DP or full PrvTel numerical reproduction claimed.

## Completed third-source experiments — December 8, 2026

The [five-seed CIC aggregate export](docs/results/paper_cic_five_seed_2026-12-08_v2/manifest.json) includes the final policy evaluation, four additional training jobs (PrvTel and TVAE seeds 48/49), and 45 fresh-process serving measurements across all three corpora. The earlier seeds 42/43/44 are reused, for five PrvTel and five TVAE fits on CIC in total. Gaussian Copula uses one deterministic fit with five sampling repeats. All jobs and CPU follow-ups are complete. [Protocol](configs/paper_cic_five_seed_2026-12-08_v2/protocol.json); [training costs](docs/results/paper_cic_five_seed_2026-12-08_v2/training_costs.json).

On CIC's 774 nonempty evaluation questions, pooled over five repeats, PrvTel alone has 75.50% coverage and 61.91% serious-error risk among shown numbers. The unchanged grid-first policy with both auxiliary checks has 36.85% coverage and 0.35% risk. The small histogram has 43.80% coverage and zero observed serious errors. Its both-check extension adds only eleven model answers across repeats, five unsafe (45.45% residual-model risk). The larger 481.3KiB histogram certifies 90.31% (82.17% under the stricter contract); adding both model checks supplies no additional number. These are explored data and questions; zero serious errors means within the stated tolerance, not exact equality or a deployment guarantee.

All [eight earlier CPU closeout stages](docs/results/paper_cpu_closeout_2026-12-08_v1/manifest.json) are complete. Their 24 sampling banks use 120 disjoint batch RNG seeds on 12 fixed checkpoints; they are sampling repeats with fixed peers/auxiliaries/calibration, not new training runs or independent networks. The new CIC 48/49 checkpoints are not part of that diagnostic. The [historical three-seed export](docs/results/paper_cic_gpu_2026-12-07_v2/evaluation_summary.json) remains available and is superseded by the final five-seed comparison for current CIC claims.

The [five-seed aggregate exporter](scripts/paper_publish_cic5.py) and [earlier closeout exporter](scripts/paper_publish_closeout.py) omit scored question examples. Raw archives, checkpoints and generated banks remain separate hash-verified local dependencies; sharing the sources and aggregates does not reproduce training from a fresh clone.

## Draft5 manuscript snapshot — December 6, 2026

[GuardTel Draft5 PDF](paper/GuardTel%20Draft5.pdf) and [editable Overleaf ZIP](paper/GuardTel%20Draft5%20Overleaf.zip) incorporate all 15 completed CPU follow-up stages and the completed GPU portfolio. The [supplement](paper/GuardTel%20Draft5%20Supplement.pdf) reports all 18 registered configurations, auxiliary ablations, storage candidates and seed variability. Shared controls, checkpoints and sampling perturbations are not counted as independent experiments. Draft4 is preserved in `paper/archive/draft4_2026-12-06/`.

The fresh public-broad workload has 864 evaluation requests per archive, including 684 nonempty requests from 15 parent contexts on both UNSW and ToN. The same-model grid-first policy reduces ToN shown-answer risk from 53.62% to 3.05% while coverage falls from 72.63% to 37.43%; this measures the combined summary-and-selection policy, not the isolated effect of agreement. Stronger refined synopses reach 96.05%/94.30% nonempty coverage at 642.7/665.1KiB with zero observed serious errors under the declared tolerance. Model additions after the smaller histogram remain risky. A third-source synopsis-only check covers 339/774 nonempty requests with a 48.7KiB histogram, without a trained-model generalization claim.

Four compact vector figures, numeric claim pointers, source hashes and the [validation record](paper/results/draft5_validation.json) accompany the draft. The Overleaf ZIP includes `main.tex`, `supplement.tex`, the shared `authors.tex`, figure sources and aggregate evidence; it excludes raw records, weights, generated banks and scored question labels. The ordered authors are Yejun Lee, Sunghyun Choo, Bilol Meliboev and Jungu Kang; all share first authorship. The shared affiliation, updated December8 and centered once below the individual names/emails, is Department of Computer Science, Stony Brook University, NY, 11794, USA. The two perturbation banks for a checkpoint reuse four of five batch RNG seeds, so they cannot support independent sampling inference. Venue-specific limits remain open.

## Paper experiments and IEEE draft — December 5, 2026

The December5 layout is [Draft4 Compact PDF](paper/GuardTel%20Draft4%20Compact.pdf) and [Compact Overleaf ZIP](paper/GuardTel%20Draft4%20Compact%20Overleaf.zip). Figure heights are reduced by 25–32% with unchanged font sizes and scientific data; repeated axis labels and excess internal/caption spacing are removed. The canonical Draft4 files also contain this layout.

The December5 manuscript is the six-page [GuardTel Draft4.pdf](paper/GuardTel%20Draft4.pdf), with [editable Overleaf sources](paper/GuardTel%20Draft4%20Overleaf.zip). It integrates the conditional histogram comparison, strict error-budget results, completed paired regularizer study, and independently remeasured serving costs. Three vector figures show offline/online boundaries, coverage together with serious errors, and residual model-answer risk. Figure text/node/arrow checks and an isolated source compilation are recorded in [Draft4 validation](paper/results/draft4_validation.json). PDFs, editable SVGs, a standalone figure builder and CSV plot data are bundled. Earlier drafts are preserved in `paper/archive/`. Author names and affiliations still need team confirmation.

[Published aggregate evidence](docs/results/paper_2026-12-05/current_summary.json) and its [SHA256 manifest](docs/results/paper_2026-12-05/manifest.json) cover the benchmark, independent generators, fixed-input ablations, conditional queries, synopsis certificates, and calibration-size study. The implementation is an eight-field, non-private adaptation; it does not reproduce the full PrvTel benchmark or its privacy guarantee. Original archives, weights, generated banks and per-query labels remain separate dependencies.

On the earlier frozen 576-query workload per dataset, nonempty-query coverage/risk was 58.93%/0% for UNSW synopsis certificates and 44.44%/0% for ToN-IoT. TVAE-primary fallback increased coverage to 70.36% and 54.13%, but model-only additional-answer risk was 12.24% and 9.84%. Five training seeds are paired repeats, not independent datasets. A separate 7,776-query calibration-size diagnostic enabled additional answers with more calibration data, but the full ToN arm had 2 errors among 18 model additions despite its empirical 5% calibration target. Zero serious errors refers to the declared tolerance, not exact numerical equality.

The registered three-seed correlation-coefficient comparison through `rtx2080` has completed. This SSH alias actually points to TITAN RTX. Coefficient10 and coefficient0 controls use the same remote PyTorch2.1.2 environment and exact encoded inputs, separately from the older local PyTorch2.5.1 controls. Removing the penalty improved development risk in two of three seeds; it was not universally better and no demo model was promoted.

The December5 submission CPU extension and independent audit are complete. Its new grouped workload has 6,120 calibration and 1,656 evaluation questions per dataset. On nonempty evaluation subsets, the clipped grid answers 52.22% (UNSW) and 66.67% (ToN-IoT), while the conditional target-value histogram comparator answers 71.11% and 93.89%, with zero observed serious errors under the registered tolerance. Complete serialized retained artifacts use 51,775 and 55,825 bytes. All four tested upper budgets (64/128/256KiB and 1MiB) select this same histogram because it already fits the smallest cap; this is not evidence of optimal budget allocation. Under the separately registered stricter 10% relative tolerance and smaller absolute floors, re-certification gives 57.78% and 82.78% nonempty coverage, again with zero observed serious errors. Five repeats are pooled measurements, not independent questions or networks.

Property checks cover 11,520 outer intervals, 5,625 numerical certificates and 5,000 exact feasibility cases. Corrupt/wrong-archive artifacts are rejected; 512 serving answers replay exactly from a 133,419-byte source/summary ZIP extracted into a clean directory with isolated Python. This uses installed NumPy and is not full training reproduction. [Submission aggregates](docs/results/paper_submission_2026-12-05/manifest.json) and the [portable serving replay](docs/results/paper_submission_2026-12-05/GuardTel_portable_serving_replay.zip) are generated by `scripts/submission_publish.py`; Draft4 includes these new CPU results. Its serving-cost table uses the independent GNU-time remeasurement in `runs/paper_draft4_2026-12-05/resource_v2`, avoiding inherited Python-parent peak-RSS records.

Both submission GPU queues have completed their 31 full training runs, five profiles, bank generation and CPU evaluation. They cover additional seeds, separate correlation terms and intermediate coefficients, capacity, diagonal VAE, a fixed400-epoch checkpoint trajectory, and CTGAN with UniformEncoder ports. Their code, registered protocols and [completed aggregate evidence](docs/results/paper_submission_2026-12-05/manifest.json) are versioned; checkpoints and generated banks remain separate dependencies. Local and remote controls use their respective framework environments. No result automatically changes the demo model. The latest GPU portfolio is not yet incorporated into Draft4.

## CPU follow-up — December 6, 2026

The registered [15-stage CPU queue](configs/paper_cpu_extension_2026-12-06_v1/protocol.json) evaluates 18 generator configurations under aligned conditional policies, compares model additions against the stronger histogram synopsis, diagnoses calibration failures, and evaluates 2,754 new public-literal stress questions. Later stages cover paired OFF/ON comparisons, matched-count diagnostics, context/seed stability, auxiliary-model ablations, error attribution, sampling repeats on fixed weights, richer query-independent summaries, upstream fidelity metrics, loss/checkpoint diagnostics, and third-source synopsis validation on NF-CSE-CIC-IDS2018-v2. It starts no GPU training. Fresh calibration and evaluation parent contexts are disjoint; the archives have been explored previously, and this is not an unseen-network or formal risk-guarantee claim.

Run `CUDA_VISIBLE_DEVICES='' python -B scripts/paper_cpu_extension_queue.py` in the project environment to resume the serial queue with the required local inputs. Completed work is reused, failed stages receive one retry, and dependent failures are recorded. Live local progress is in `runs/paper_cpu_extension_2026-12-06_v1/state.json`. The [published status](docs/results/paper_cpu_extension_2026-12-06_v1/status.json) and [aggregate manifest](docs/results/paper_cpu_extension_2026-12-06_v1/manifest.json) are snapshots of completed stages, not a live feed. Refresh them with `python -B scripts/paper_cpu_extension_publish.py`. Raw archives, weights, generated banks, per-question labels and smoke artifacts are excluded. These follow-up results are not yet incorporated into Draft4.

## Optional witness engine — integrated December 2, 2026

Sunghyun's `sunghyun/final` (`c011dcb`) is merged. **Hybrid remains the default**. Choose **GuardTel · witness** or type `/mode witness`; return with `/mode hybrid`. Launch: `python -B -m app.chat.server --port 8890 --no-llm`. Jungu can choose the demo engine at the team meeting.

Witness compares saved outputs from the 20k model and 100k seeds42/43/44 without original records, truth or summaries. Frozen K9 requires at least three defined estimates, agreement within tolerance, then median zero for a zero answer. This does not require four exact zeros or verify the original zero. Non-zero unconfirmed values are withheld behind the collapsed raw-value control; grouped queries explicitly abstain in witness mode.

Historical **9.7% = 16/165** includes **13 unconfirmed warnings**. Research coverage is **165/255 (64.7%)** evaluated questions or **165/280 (58.9%)** generated questions. Current chat withholds those warnings. Historical errors are estimate-relative, unlike the team's truth-relative contract. Displaying20k COUNT/SUM verdicts at100k scale (×5) is not a new100k/chat benchmark. [Verification](docs/results/witness_integration_2026-12-01/verification.json), [HTTP/browser checks](docs/results/witness_integration_2026-12-01/smoke_check.json), and [research details](sunghyun_lab/nlq2/README.md) record the scope. 229 tests passed, eight skipped; numerical AST and193 protected files match. No final inference, GPU training or Gemini calls were made.

## Final presentation draft and merged chat demo — December 1, 2026

The revised editable [PowerPoint v2](docs/final_presentation_2026-12-01/GuardTel_Final_Presentation_v2.pptx), [PDF](docs/final_presentation_2026-12-01/GuardTel_Final_Presentation_v2.pdf), and [slide overview](docs/final_presentation_2026-12-01/GuardTel_Final_v2_Overview.png) follow the team's clarified speaker order. English slides include English/Korean speaker notes, per-slide owners, timing, and source references. Text, charts, tables and diagrams are editable PowerPoint shapes. Edit the PPTX directly; the generator refuses to overwrite it unless explicitly requested. The [original draft](docs/final_presentation_2026-11-30/GuardTel_Final_Team_Draft.pptx) is preserved.

| Slides | Speaker | Content |
|---|---|---|
| 1–2 | Bilol | Brief topic and implementation introduction |
| 3–5 | Bilol | Actual MODEL/SUMMARY/ABSTAIN examples, baseline coverage/error rates and separate fine-summary results |
| 6–9 | Yejun | Progress since midpoint: scale, multiple seeds, byte/Gate improvements and the demo |
| 10–12 | Sunghyun | User-to-response architecture, GuardTel routing and an end-to-end query example |
| 13 | Jungu | **Live Demo — 여기서부터 데모 시연** |
| 14 | Bilol | **Conclusion** |

The draft budgets **14 minutes including a four-minute demo**, leaving one minute within the 15-minute limit. The final slide is Conclusion. Actual unscored chat examples, the historical frozen hybrid final144 and the separate fine-summary final576 are labeled separately. [Validation](docs/final_presentation_2026-12-01/deck_validation.json) checks all slide text in the actual LibreOffice PPTX-to-PDF export and verifies the slide order and bilingual notes. The 25 evidence references pass `python -B scripts/v6_claims_check.py --claims docs/final_presentation_2026-12-01/claims.json`.

The architecture follows the current implementation: user question → optional Gemini/rule parsing → validated structured query → saved PrvTel table execution → GuardTel evidence checks → templated text/cards → user. PrvTel generation occurs offline. The output formatter does not make a second Gemini request. Six illustrative public queries were checked without original truth or Gemini calls; they are not an accuracy benchmark.

Jungu's chat branch (`a626cfa`) is merged as `54d5db8`; it includes the ported Sunghyun `nlq2` parser. Sunghyun's latest branch was also fetched into a separate review worktree. The paused `jungu/v2-eval` draft remains separate. Post-merge tests: 212 passed, eight skipped, zero failed. Actual HTTP and English/Korean browser smoke checks passed with no Gemini requests; the demo screenshot in the PPTX is a real capture. Optional Gemini routing still needs a separate live-provider check. To run the chat with deterministic fallbacks:

```bash
conda activate cse310
python -B -m app.chat.server --port 8890 --no-llm
```

Open `http://127.0.0.1:8890/?lang=en` or `?lang=ko`; stop with Ctrl+C. The chat's configurable zero-support override is separate from the historically evaluated hybrid policy. Fine-summary and Bilol-transfer backends remain explicit experimental options, not an unannounced replacement of the chat engine.

## Selected Bilol backend integration — November 30, 2026

An opt-in backend now runs selected Bilol source code against our current retained PrvTel banks. This is a selective integration, not a merge of both branches or a change to neural weights. [Pinned source provenance](app/bilol_vendor/UPSTREAM.json) records the exact commits and hashes. The calibration branch contributes sampling-variation features, its fixed `.02` relative-standard-error Gate, saved-zero support consensus, and coarse retained evidence with veto/fallback. The query-workload branch contributes its structural coverage checker; its categorical CIDDS workloads, clipped targets, Private-PGM experiments and privacy claims are not transferred.

```bash
conda activate cse310
python -B scripts/bilol_backend.py --policy bilol_fine --text 'count where PROTOCOL = 6'
```

Without `--text`, this accepts JSON lines containing exactly `{"text":"count where PROTOCOL = 6"}` or `{"query":{...}}`. The website/demo team receives `guardtel-response-v1` records with source, decision, uncertainty, versions and `scored:false`. Policy is chosen at startup: `legacy`, `fine`, `bilol_variance`, `bilol_consensus`, `bilol_coarse` or `bilol_fine`. The last policy uses the fine synopsis first, then the original consensus rule plus an interval veto. Model answers carry no summary correctness certificate. The inherited auxiliary slots `43/44` map to actual other-seed tables in `versions.actual_peer_roles`. Serving uses the published retained bundles and Python/NumPy, with no raw records, neural weights or GPU. Its application audit hooks are not an OS sandbox. The existing website/demo is unchanged.

The [matched exploratory CPU comparison](docs/results/bilol_integration_2026-11-30/report.json) evaluated native/backoff banks × three seeds on the same previously examined 810 tuning and 1,024 mixed-validation queries. Decisions were sealed before offline labels were opened. Under the unchanged relative 50% error limit and COUNT 10 / SUM 49,368.737 absolute floors, mixed-validation backoff results were:

| Policy | Seed42 answered / serious errors | Seed43 | Seed44 |
|---|---:|---:|---:|
| Fine synopsis | 978 / 0 | 978 / 0 | 978 / 0 |
| Fine + transferred Bilol Gate | 1,007 / 8 | 1,001 / 12 | 1,001 / 5 |

The transferred Gate adds answers and errors; **it is not promoted to the default policy**. Its original 20k calibration and five 4,096-row batches do not establish reliability for our 100k archive and twenty 20,000-row pools. Zero serious errors refers to the stated tolerance, not exact answers. These are exploratory results on one shared archive, not a new final test or six independent datasets. No new final was scored and no GPU training ran.

[Independent verification](docs/results/bilol_integration_2026-11-30/independent_verification.json) checked 66,024 decisions, 22,008 bounds and 193 protected files. Source parity against both upstream commits and retained-only CLI checks are in `tests/test_bilol_integration.py`. All 203 tests completed: 195 passed and eight skipped. Verify the scoped numerical claims with:

```bash
python -B scripts/v6_claims_check.py --claims docs/reports/claims_bilol_integration_2026-11-30.json
```

Full prediction files stay in local `runs/bilol_integration_2026-11-30/`; aggregate evidence is published above. Rerunning requires the manifest-identified local banks and exploratory labels; `scripts/run_bilol_comparison.py` preserves existing attempts. Only the offline `scripts/build_bilol_bundle.py` reads the archive to prepare coarse evidence. The published coarse binary is 139,410 bytes and non-private.

## Conditional Gate diagnostics and checked demo — November 28, 2026

The sequential CPU/GPU followups and four additional diagnostics are complete. These are **exploratory development/calibration/validation results**, with no new final-test execution or automatic model promotion. The [CPU/GPU evidence](docs/results/guard_automation_2026-11-27/completion_analysis_2026-11-28.json) and [four diagnostic reports](docs/results/guard_followup_2026-11-28/report.json) preserve positive and negative findings.

The new workload contains 3,400 questions in 1,700 predicate groups. Conditional tuning, calibration and validation each have 256 fine-summary abstention cases per aggregate. None of the 18 current model/score/aggregate groups passed the frozen cutoff screen. Hindsight selection shows that acceptable model candidates exist in the abstention region, but that label-aware ceiling is not an online Gate or a safety guarantee.

With the same absolute floors, the fine synopsis was actually rerun under 10%, 25% and 50% relative error requirements. On the 1,024-question mixed validation workload it answered 906, 952 and 978 questions respectively, with zero serious errors under each corresponding requirement. This changes the summary's answer/abstain decisions; it is separate from rescoring fixed 50%-policy answers. [Full policy results](docs/results/guard_followup_2026-11-28/stage2/report.json) include the targeted conditional workload and other synopses.

Matched byte-loss and joint-output GPU pilots, followed by the joint method's seeds 43/44 repetitions, trained eight output heads for 30 epochs each with the original backbone frozen. The joint method's mean mixed-validation normalized SUM error was 0.253282 versus 0.097849 for the existing byte-backoff baseline, so it was not adopted. Its comparison against the new independent-output control was inconsistent across seeds. [Tail/context diagnostics](docs/results/guard_followup_2026-11-28/stage3/report.json) locate concentrated byte mass in the problematic seed; this is attribution evidence, not causal identification or a validated clipping repair.

A versioned demo runner fixes stale answers after invalid queries and marks worker failures unavailable. Using the existing NumPy/pandas environment:

```bash
python -B scripts/serve_checked_demo.py --port 8881
```

Open `http://127.0.0.1:8881/?lang=ko` or use `?lang=en`. Stop this foreground runner with Ctrl+C. It keeps the existing published hybrid service and its historical results view; it does not integrate the newer fine-summary service into that UI or replace the 8880 launcher. Actual Chromium checks covered English/Korean, all three decisions, invalid inputs, worker loss, server restart and mobile/desktop layout, with 23 baseline checks and five error-recovery regression checks. [Browser evidence](docs/results/guard_followup_2026-11-28/stage4/report.json), [fix evidence](docs/results/guard_followup_2026-11-28/stage4/error_fix/report.json), and [screenshots](docs/results/guard_followup_2026-11-28/stage4/) are included.

All 194 tests completed: 186 passed and eight skipped in the restricted environment. Independent checks covered the saved GPU metrics and the additional ranking/tolerance/tail diagnostics. The publication includes aggregate reports and public query definitions; raw archives, generated banks, neural checkpoints, browser installations and local environments remain outside Git. Full experiment reruns require the hash-identified local inputs. Verify the shared evidence snapshots using Python's standard library:

```bash
python -B scripts/publish_guard_evidence.py --verify
python -B scripts/v6_claims_check.py --claims docs/reports/claims_guard_followup_2026-11-28.json
```

## Interval refinement and fresh validation — November 27, 2026

Four CPU studies are complete: interval projection/veto, COUNT/SUM-specific risk screening, storage-matched adaptive summaries, and a new one-shot final test. [Bilingual results and figures](docs/results/guard_refinement_2026-11-27/overview.html) and [full numerical evidence](docs/results/guard_refinement_2026-11-27/evidence.json) include unsuccessful candidates.

On the fresh 576-query test with three fixed backoff models, projecting answers into the medium synopsis bounds kept pooled coverage at **87.27%** and reduced serious-error rate among answers from **6.03% to 4.38%**. Vetoing provably unacceptable points preserved all acceptable answers while reducing coverage. These are preregistered comparisons; no model policy was promoted after testing.

None of the 72 model/synopsis/aggregate calibration groups passed both the empirical5% target and the multiplicity-adjusted10% binomial screening bound. The small fine-summary fallback region had only61 COUNT and52 SUM calibration groups, below the91 zero-error groups needed by this screen. This is limited evidence under a conservative diagnostic, not proof that every model prediction is wrong or a deployment guarantee. Adaptive boxes fitted the budget at9,014B but had lower coverage than the original public-grid summaries.

The **fine public synopsis**, selected on development before the new final test, answered **288/288 public-grid** and **257/288 midpoint** queries with zero serious errors under the unchanged tolerance. Some midpoint answers remain approximate. Its retained components are17,337B with common DEFLATE6 accounting; the [source/data ZIP](artifacts/research/guard_refinement_v1.zip) is32,281B. It passed six public replays in an isolated source tree using existing Python/NumPy, with no raw records, weights or GPU. No fresh dependency installation was tested.

```bash
python -B scripts/refined_backend.py --text 'count where PROTOCOL = 6'
python -B artifacts/research/guard_refinement_v1/run.py --self-check
```

The new worker exports `guardtel-refinement-v1` JSON; the existing demo and `scripts/backend_worker.py` retain their previous interface. All178 tests completed:171 passed, seven skipped. Independent checks covered768 metric records,576,000 decisions and115,200 synopsis intervals without final reexecution. Validate the92 new scoped metrics with `python -B scripts/v6_claims_check.py --id-prefix refine2026.`. The new final576 queries are consumed; do not rerun `scripts/run_guard_refinement.py` against these outputs.

## Shared backend interface — November 27, 2026

These additions are maintained on `yejun/team-integration-2026-11-21`. After cloning, run `git fetch origin` and `git switch yejun/team-integration-2026-11-21` to use this integration. Raw archives and local training runs are not included; the retained serving and summary bundles are included.

A clean source snapshot with the pinned upstream source, no raw archive and no local experiment runs passed all 168 tests (seven skipped), all 90 current scoped claims and a retained-only backend replay. This used the existing Python environment; a fresh dependency installation was not tested.

Demo and website integrations can use the same retained-only JSON backend:

```bash
conda activate cse310
python -B scripts/backend_worker.py --mode summary --text 'count where PROTOCOL = 6'
python -B scripts/backend_worker.py --mode hybrid --text 'sum IN_BYTES where L4_DST_PORT = 443'
```

Omit `--text` to keep the worker open and send one JSON request per line, such as `{"text":"count where PROTOCOL = 6"}` or `{"query":{"id":"example","aggregate":{"function":"count","column":null},"predicates":[]}}`. Each line returns an `ok` result; successful results contain `record` and `scored: false`. Malformed requests return an error and the worker accepts the next line. This is a subprocess interface; the website supplies its own HTTP transport.

Modes are `summary` (the development-selected medium synopsis), `hybrid` (the existing demo's retained generated samples and legacy summary), and `summary_then_g2` (an explicitly experimental comparison). `--runtime` and `--synopsis` select other verified retained inputs. The existing demo is unchanged.

The `guardtel-response-v1` record contains `decision`, `estimate`, `source`, a stable `reason` code, `versions` with artifact hashes, `tolerance`, and `uncertainty`. `uncertainty.exact` distinguishes an exact synopsis answer from an approximate answer within tolerance. Model answers have no certified interval; an available synopsis interval appears separately in `evidence` and is never presented as a certificate for a model fallback. All modes support COUNT and SUM(IN_BYTES) with nonnegative int64 conditions. The text parser supports up to three conditions. These are non-private results, not a PrvTel paper reproduction.

The worker installs a Python audit-hook boundary against raw archives, answer keys, final artifacts and offline imports. This is an application boundary, not an OS sandbox. Use the existing project environment; no GPU is required. The adapter is also importable as `app.backend_api.UnifiedBackend`; integrations needing the read boundary should keep it in the supplied worker process.

The completed CPU backoff study compares five methods across three seeds on development, calibration and stress-development, with 6,480 case/query executions and no final queries or new training. Preserving known-context bytes and applying the existing unconditional head only to unknown contexts reduced development mean normalized SUM error from 0.410920 to 0.113223 versus the previous conditional correction. The improvement is dominated by seed42. Mean hybrid coverage/risk changed from 80.56%/11.87% to 80.79%/10.25%; stress-development risk remains 35.59%. Model answers added beyond the medium synopsis still have pooled serious-error rates of 17.19% on development and 28.79% on stress-development. The fine synopsis already answers every development question. These are development observations, and the existing candidate is preserved. [Results and verification](docs/results/team_strengthening_2026-11-27.json) record all methods. All 168 tests completed: 161 passed, seven skipped. Validate the 50 new scoped metrics with `python -B scripts/v6_claims_check.py --id-prefix strength2026.`.

## Research extension completed — November 26, 2026

The stronger-control experiment changes the interpretation of the generator's role: a small, non-private joint-grid synopsis is effective on this public threshold workload. We completed simple-rule controls, four generated-bank sizes, general-query summaries, teammate evidence reconciliation, two new one-shot test suites, and a portable candidate export. [Bilingual results and figures](docs/results/team_research_2026-11-26/overview.html) and [machine-readable evidence](docs/results/team_research_2026-11-26/evidence.json) record the conditions and limits.

| Method | New in-grid144: coverage / serious-error rate | New off-grid144: coverage / serious-error rate |
| --- | ---: | ---: |
| Original hybrid, mean of three seeds | 74.3% / 16.5% | 73.6% / 35.2% |
| Medium synopsis, selected on development | 84.0% / 0% | 63.9% / 0% |
| Fine synopsis, predeclared comparison | 100.0% / 0% | 86.1% / 0% |

Serious-error rates use answered queries as the denominator. Zero serious errors means answers stayed within the fixed tolerance; some answers are approximate. Medium was selected before the new tests by coverage, risk and storage criteria. Fine remains a predeclared comparison, not a replacement selected after testing. The queries share a structured public threshold family; these results do not establish performance on arbitrary traffic or privacy guarantees.

With the same ZIP DEFLATE6 accounting, the original hybrid's retained components average **2,416,995 B** per seed, versus **10,433 B** for medium and **17,337 B** for fine; shared runtime packages are excluded. The medium [source/data export](artifacts/research/general_summary_v1.zip) is **19,053 B** and passed six public replay checks after unpacking into an isolated source tree with the existing Python/NumPy installation. It contains no raw archive or model weights. A fresh dependency installation was not tested.

All **161 tests** finished: 154 passed, seven skipped, no failures. The 20 new research claims pass `python -B scripts/v6_claims_check.py --id-prefix research2026.`; the original 20 presentation claims remain separately checkable. Existing final results and the live demo are preserved. The two new final suites are now consumed and must not be rerun. No new GPU training was needed.

## Integrated live demo — November 26, 2026

The presentation demo connects the final-evaluated **100k Gate + summary** service to one English/Korean interface. Public examples exercise **ANSWER / SUMMARY / ABSTAIN**, with editable COUNT and SUM(IN_BYTES) queries and decision evidence. The retained bundle is **13.3 MiB**; no original archive, model weights or GPU is needed for serving. A separate worker denies raw records, answer keys and evaluation reports through Python audit hooks. This is an application boundary, not an OS sandbox.

Using the existing project environment:

```bash
conda activate cse310
python -B scripts/start_final_demo.py --no-open
```

Open **http://127.0.0.1:8880/**. The launcher persists after the calling terminal finishes, reuses an existing owned instance, and supports `--restart` and `--stop`. Use `?lang=ko` for Korean or `?view=results` for results. The live example uses the original seed42 candidate; the results view reports the three-seed average separately. MEAN is outside this integrated demo. Serving uses NumPy and pandas from the existing environment and computes from retained tables per question.

When the demo runs on a remote SSH server, first run `ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8880:127.0.0.1:8880 YOUR_NORMAL_SSH_TARGET` in a terminal on the computer where your browser runs. Keep that terminal open, then visit the same localhost URL. Use your existing SSH alias/options for campus-network or jump-host access. The launcher detects an SSH session and prints a concrete forwarding command; it does not open a browser on the remote server.

After entering the SSH password, `ssh -N` normally stays silent with no shell prompt. Leave it running and open the URL in a browser on that same computer. To check the tunnel, open `http://127.0.0.1:8880/api/status`; a working connection returns JSON with `available: true`.

Final144 was scored once: across seeds42/43/44, Gate-only answered **72.0%** with **29.2%** serious errors among answers; the hybrid answered **80.8%** with **18.3%** serious errors. Summary-only answered 50.0% with 16.7% errors. These are fixed-policy tradeoffs on the declared benchmark, not an error guarantee. Improvement came from summary-supported questions. This final set is now closed.

All scheduled followups completed: three more training seeds, a disjoint 100k sample from the same dataset, and a log-standard preprocessing intervention, each with three 200-epoch runs and CPU evaluation. Six-seed development coverage/risk was 81.4%/11.8%; the new archive gave 81.3%/11.7%. Log-standard reached 90.0%/24.9% and was not adopted. These are development results and do not replace the final evaluation. [Aggregate presentation evidence](docs/results/final_demo_2026-11-26.json) keeps the scopes separate.

Validate the 20 current presentation metrics with `python -B scripts/v6_claims_check.py --id-prefix team2026.`. The default all-history check remains strict: some original P2/V3 reports are absent in this checkout, so 14 preserved historical claims cannot currently be revalidated. The separate portable demo and current presentation evidence do not depend on those missing reports.

Remote fetch and `git pull --ff-only origin main` completed on November26; main was already current and teammate refs had no new commits at that check. Jungu's readiness base and Sunghyun's 28-file addition are included in this integration. Bilol's research branch remains in the local `team_workspaces/bilol-calibration`; its restartable launcher was adapted for this demo. The shared integration branch is `yejun/team-integration-2026-11-21`. See [current project status](docs/PROJECT_STATUS.md).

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

The default `main` clone includes this model handoff.
See [MODEL_INFERENCE.md](docs/MODEL_INFERENCE.md) for the serving API and
[validation](docs/INFERENCE_VALIDATION.md) for tested scope.

## Clone and run your first experiments

The default `main` checkout includes the original CPU examples below. The newer team integration above is on `yejun/team-integration-2026-11-21`.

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

This October 31 snapshot predates the teammate Gate implementations and Bilol's completed final evaluation. See the November 21 status above for current evaluation history.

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

Push your branch and open a PR into `main`. Use development queries for implementation and calibration; keep final oracle answers uncomputed until the model/gate/evaluation settings are frozen. Bilol owns query semantics and offline evaluation, Sunghyun owns serving, and Yejun owns generator/privacy/gate integration. [TEAM_HANDOFF.md](docs/TEAM_HANDOFF.md) defines the first deliverables.

## Documentation

- [GuardTel paper writing guide](docs/reports/GUARDTEL_PAPER_WRITING_GUIDE.md)
- [Team handoff and immediate next tasks](docs/TEAM_HANDOFF.md)
- [Python/GPU environment](docs/ENVIRONMENT.md)
- [Pinned official PrvTel source](docs/UPSTREAM.md)
- [PrivBayes compatibility repair](docs/PRIVBAYES_COMPATIBILITY.md)
- [Privacy audit](docs/PRIVACY_AUDIT_2026-10-30.md)
- [Evaluation protocol](docs/EVALUATION_PROTOCOL.md)
- [Reference queue and conditional prerequisites](docs/NATIVE_REFERENCE_QUEUE_2026-10-31.md)
- [First meeting plan](docs/team_meeting_plan_2026-10-28.html) — dated October 28; its experiment status is historical.

Final presentation/demo: **December 7, 2026**, per the proposal.
