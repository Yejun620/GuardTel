# Start here: research handoff

Updated November 5,2026. This file is the compact continuation state for a NEW
Codex chat. Read this first, then only the documents relevant to the next task.

## File organization update

The current layout is topic-first: read `research/studies/README.md` and
`research/FILE_STRUCTURE.md`. Five numbered study folders group the hybrid,
consistency, workload-allocation, hierarchy and ToN-IoT/Private-PGM experiments.
Each README gives the question, reading order, findings and canonical code/test/
config/record links. Thirty-two documents moved from the previous purpose-first
layout; within topics they use methods/protocols/results/reviews/data folders.
Shared background, literature, tools and reproducibility stay outside studies.
Frozen source/config/lock/report/metadata paths, tests and ignored runs are
unchanged. No experiments were rerun. Previous layout guides are in docs/history.
Current audit: `research/docs/reproducibility/TOPIC_ORGANIZATION.md`.
Pre-commit review snapshot: `/tmp/guardtel-topic-organization-audit/review-package/`.
The later user request saved the work as ten local commits; read
`research/docs/reproducibility/GIT_COMMITS.md`. Older package/uncommitted-state
entries below are historical. Current committed content is represented by Git.

## Active checkout and Git state
- Work in `/Users/meliboevbilol/Desktop/prvtel/GuardTel`.
- Branch: `codex/bilol-query-workload`.
- Original base before the ten research commits: `5e360e649dc3e1ce2d9ad10d96dd292f20428e57`.
- Current local research history: `git log --oneline -10`; details in
  `research/docs/reproducibility/GIT_COMMITS.md`.
- Research code/reports/tests and the research ignore rules are saved in ten
  focused local commits, explicitly requested by the user. No push or PR occurred.
- Ignored data, models and local run artifacts remain local. Preserve any later
  uncommitted work; do not reset/clean/switch away assuming it is saved.
- The parent `/Users/meliboevbilol/Desktop/prvtel` is the earlier upstream
  workspace/historical copy. New research work belongs in GuardTel.
- GuardTel's pinned `external/PrvTel` submodule is initialized at
  `87750339670b63a9568036fdc607df623b47bf71`, with no local modifications.

## Two projects: keep their scope separate
1. This chat's work: earlier **Budgeted Retention for Conditional Network
   Analytics** proposal. Study what generator/statistics to retain under complete
   storage and privacy constraints. Code/docs/configs live in `research/`.
2. Team GuardTel project: Answer/Abstain gate for a retained generator, using
   NF-UNSW data and its own query protocol under `src/guardtel`, `configs/`,
   `docs/`. Our CIDDS studies do NOT implement or score that gate/final suite.

Original handoffs: `research/docs/background/01_PRVTEL_CONTEXT.md` and
`research/docs/background/02_RETENTION_RESEARCH_PROPOSAL.md`. The team deadline is December7,2026.

## What is complete
- Reduced CPU PrvTel-family/PrivBayes/correlation-VAE reproduction with explicit
  deviations; error attribution using exact small Bayesian-network expectations.
- Public log-bin, bounded-sum, low-dimensional and full4D summary experiments.
- Uniform and discrepancy-per-byte hybrid selection, generator fallback,
  smaller-model allocations and complete serialized artifact accounting.
- Frozen development/validation/final query protocols and completed scoring.
- Agent-implemented consistency corrections: public-N count simplex + byte-bin
  sum bounds; joint noise-scale-weighted L2 projection; independent review.
- Public-workload privacy allocation heuristics with explicit total-budget ledger.
- Primary-source literature/novelty review and Hay-inspired hierarchical baseline.
- Compressed exact reduced-table NONPRIVATE reference.
- Consolidated report, executive summary, figures and hashed provenance.

Most recent verification: **61 selected research/team tests passed in a clean
source export with a freshly installed isolated research environment**, not a
claim that every GPU/inference test in GuardTel was run. Artifact reloads,
constrained numerical checks, source/code hashes and report links passed.
See `research/docs/reproducibility/REPRODUCIBILITY.md` for the audit's exact scope and limitations.

## Main findings: preserve these distinctions
- Original hybrid: NO demonstrated advantage. Final count MAE497.54 and SUM
  MAE0.998MB for generator-only; summary-only224.27 and2.965MB. At32KiB hybrids
  equal generator-only; at64KiB equal summary-only. Final combined ranking
  reversed validation, but selected configuration was never changed from test.
- Consistency follow-up: on fresh week4 first50k, count MAE313.76→19.36 and SUM
  MAE84.877MB→0.627MB versus elementary clamping. Sequential selected on week3,
  then evaluated on week4. Joint L2 was worse than sequential on query utility.
- Workload allocation: public-frequency/cell heuristics did NOT beat corrected
  full-grid. On second50k week4, full-grid19.40 /0.687MB versus uniform triple
  marginals24.17 /2.923MB, with the same ideal total epsilon2 per mechanism.
- Literature baseline: on third50k week4, corrected flat18.11 /0.483MB versus
  hierarchy76.09 /1.270MB. Hierarchy is smaller (5,469–6,093B versus7,352–7,935B).
  Exact reduced table86,787B, zero errors, explicitly NONPRIVATE.
- These comparisons use DIFFERENT source blocks; do not combine their numbers
  into one direct controlled leaderboard.

## Claims and evaluation boundaries
- Novelty NOT established: simplex/constrained inference and hybrid/workload
  concepts have substantial prior art. Position as a reproducible empirical
  telemetry case study, not a new general DP algorithm or state-of-the-art result.
- Hay baseline is explicitly a fixed-root,4D-order,nonnegative,SUM ADAPTATION;
  original paper numerical reproduction/BLUE claims do not transfer wholesale.
- The earlier CIDDS study did not reproduce real AIM/Private-PGM. The new
  NF-ToN-IoT study uses pinned MBI and completed its final under the explicit
  recovery amendment. AIM remains unexecuted; no SOTA claim follows.
- NO certified end-to-end DP. Fixed seeded offline noise, shared random numbers,
  floating-point implementation and raw/oracle research outputs are not a
  jointly publishable epsilon2 mechanism. Alternative seeds/policies require
  composition and appropriate independent randomness in a real deployment.
- Fixed N50k is explicitly public; adjacency is replacement of one selected
  flow. No user/IP privacy, sampling amplification or full-source protection.
- Source is partly emulated CIDDS external-server telemetry, grouped protocol/
  ports, clipped bytes1,048,576 and packets65,536. Predicates apply after clipping.
- Public query definitions:92 development,276 validation,1,088 final (1,456 total).
  Initial hybrid held out query families on one archive; follow-ups reuse ALL
  definitions on new record blocks: archive replication, not unseen templates.
- ALL described test sets/blocks are now scored. No further tuning while calling
  them untouched. New tuning needs honest reuse labels and a new protocol/data.
- Weeks2/3/4 roles development/validation/test: consistency rows[0,50000),
  allocation[50000,100000),hierarchy[100000,150000). These are disjoint row
  indices, NOT necessarily disjoint timestamps or independent traffic.
- Keep raw source, offline truths and final-oracle labels OUT of serving/selection.

## Read next, in this order
1. `research/report/EXECUTIVE_SUMMARY.md` — one-page decision-level state.
2. `research/report/REPORT.md` — integrated report across ALL studies.
3. `research/literature/CONSISTENCY_PRIOR_ART.md` and
   `research/literature/WORKLOAD_PRIOR_ART.md` — primary sources/novelty boundary.
4. Task-specific CIDDS reports: `FINAL_RESULTS.md`, `CONSISTENCY_RESULTS.md`,
   `PRIVACY_ALLOCATION_RESULTS.md`, `HIERARCHICAL_RESULTS.md` under `research/report/cidds/`.
5. `research/README.md` indexes detailed historical reports and code.

## Local data/runtime and reproducibility
Run commands from GuardTel root.
- Existing interpreter: `../.venv/bin/python` (parent env, macOS arm64 Python3.13.9).
- Official CIDDS ZIP: `../data/raw/CIDDS-001.zip` (384MB), outside GuardTel checkout.
- All local releases/models/source copies/predictions/oracles: `research/runs/`.
  This is ignored by Git. Do NOT force-add it. A fresh clone will not include it.
- `research/requirements-lock.txt` is a separate research environment lock, not
  GuardTel's Linux/Python3.12 team inference requirements. Do not merge environments.
- `research/docs/reproducibility/REPRODUCIBILITY.md` has the audited setup and synthetic smoke.
  All 34 pins installed in a new venv on this host; clean source plus pinned
  upstream passed 61 tests/runtime imports without data/runs/parent packages.
  Another physical machine/platform and full result regeneration remain untested.
- `research/docs/reproducibility/PACKAGING.md` and `research/tools/package_candidates.py` provide a strict
  research-delta allowlist, per-file/archive hashes and an explicit staging list.
  Local review evidence/package: `/tmp/guardtel-repro-audit/review-final/`.
  Nothing has been staged, committed, pushed or opened as a PR.
  A disposable clone passed the same 61 tests and a 114-file staging rehearsal;
  existing SVG/historical-note whitespace warnings are documented, not rewritten.

Frozen runs: `research/runs/final-v1`, `consistency-v1`,
`privacy-allocation-v2`, `hierarchical-v1`. Tracked-candidate plan/hash copies
are under `research/protocols/`. Allocation-v1 is a superseded partial run:
strict float integer check was fixed before oracle scoring and v2 refrozen.
Do NOT overwrite frozen runs, edit hashed implementation files silently, or
claim a new untouched evaluation after reading existing truths.

Selected regression suite (61 tests after reproducibility audit):

```bash
../.venv/bin/python - <<'PY'
import unittest
patterns=['test_retention*.py','test_bn_expectation.py','test_representations.py',
          'test_four_field.py','test_workload.py','test_team_demo.py',
          'test_saved_evaluation.py','test_model_install.py']
s=unittest.TestSuite(unittest.defaultTestLoader.discover('tests',pattern=p)
                        for p in patterns)
r=unittest.TextTestRunner(verbosity=1).run(s)
raise SystemExit(not r.wasSuccessful())
PY
```

## What remains / suggested next task

CURRENT: STEP6 COMPLETE UNDER EXPLICIT RECOVERY AMENDMENT (November5).
The user reversed reporting-only closure with “restart it - finish it as
needed.” Read `COUNT_RECOVERY_RESULTS.md` and `COUNT_RECOVERY_PROTOCOL.md`.
The separately frozen `research/runs/ton-count-final-recovery-v1` reused158
original terminal jobs and executed only62 previously absent jobs (52 success,
10 cap-infeasible) in337.85 seconds. The combined final is sealed and verified:
220 terminal outcomes,200 successful and20 cap-infeasible, matching each earlier
phase's200/20 counts. ALL660 declared jobs across three roles are terminal;
600 successful and60 cap-infeasible. No completed or failed original job reran.
Six recovery tests (including a synthetic no-replay lifecycle) and three package
tests pass. Original frozen15 files,43-package runtime, source block, grid,
validation choices, original attempt/claim and all4,438 prior run files remain
unchanged. Recovery controller has finished; DO NOT relaunch any phase/recovery.
`python -m research.count_recovery verify --out research/runs/ton-count-final-recovery-v1`
checks the amended combined seal. Original continuous elapsed/parent process
timings remain unavailable; report the disclosed post-interruption amendment.
Selected flat at16/32/64KiB: final MAE8.8901 (epsilon1),4.7849 (epsilon2).
Selected marginalPGM at128KiB:7.1845 /3.8332; all eight choices remain eligible.
Full-grid PGM9.0727 /4.9587. No tested generator/hybrid beats flat on this final
grid; categorical-adaptation/small-architecture/privacy/novelty limits remain.
Figures/aggregate provenance: `report/ton_count_recovery_figures/`.
Public amendment/seal copies: `frozen/ton-count-final-recovery-v1/`.
Latest safe package: `/tmp/guardtel-step6-recovery-audit/review-package/`.
The execution-stage notes originally preceded staging. The later explicit user
request saved the research in ten local commits; no push. Next is presentation
and review of the completed case study, not tuning on these scored finals.
Older reporting-only/interruption entries below are history superseded by the
explicit request and amendment; their original reports remain byte-identical.

Step6 REPORTING CLOSED (November 5), per the user's explicit choice:
“Finish reporting the interrupted run only.” No replacement final or further
evaluation is authorized by that choice. Read `COUNT_CLOSEOUT.md` for the
complete 44-configuration validation comparison, selected seeds, support/arity
strata, timing, limitations and execution disposition. Final evaluation itself
remains interrupted and incomplete; reporting completion is not a final seal.
The earlier interruption report and its figure/manifest are preserved unchanged.
Real run
`research/runs/ton-count-real-v1` completed sealed development: 220 jobs,
200 successes and20 cap-infeasible width16/16KiB hybrid failures,653.98 seconds.
Validation completed sealed:220 jobs,200 successes,20 cap-infeasible failures,
680.94 seconds. Selection is sealed with SHA256
6384501894366a2c76e49f9cc0e07b35b46dcb985bff251ecae6c877863a830c:
flat at16/32/64KiB and marginalPGM at128KiB for both epsilons. On continuation,
controller PID21129 no longer existed; final has158 terminal job folders:
148 result files and10 cap-infeasible logs, with62 jobs not started. No final
report/seal exists; the stop's cause is unconfirmed. FINAL BLOCK IS SPENT.
DO NOT relaunch/retry, clear the claim, or construct a completed final seal.
Read `COUNT_RESULTS.md`: sealed validation findings and an explicitly unsealed
final file inventory, without final error aggregation. Validation-only figure
and hashed evidence are under `report/ton_count_figures/`. Exporter
`report/build_count_interruption.py` verifies sealed phases, selection, dead
controller and claim; it never reads final error metrics or source records.
`report/build_count_results.py` remains strict for genuinely completed runs.
Frozen implementation/environment/public copies and all earlier run files
remain unchanged. No phase was restarted; no tuning or final reselection.
Latest research-only review package:
`/tmp/guardtel-step6-audit/reporting-closeout-package/`.
No staging/commit/push. Step6 cannot claim a completed final comparison.
Present the validation evidence plus interruption. Do not launch another study
or reopen the final. A future experiment would need a new explicit request and
protocol. The executive summary and consolidated report link this closeout
separately from the historical CIDDS results.
The dated step1–5 entries below describe their earlier states, not current status.

Latest step5 COMPLETE (November 5): read `COUNT_FREEZE.md` and
`COUNT_FREEZE_REVIEW.md`. Real run `research/runs/ton-count-real-v1` is prepared
and frozen; public exact copies/bundle under `research/frozen/ton-count-real-v1/`.
Run ID34692e042ec44dd1b1733c0f757416a5, plan digest
8651e02c9c24f0d6e39f850c114c11627615f62a96c1e04edab58347f24a2ce9,
freeze digest a288046321c7c643cd4d28499bb19e8066deca35e66d5eb68b637a04efc681be.
15 source/config/workload/lock bindings; 43 exact installed distributions;
unchanged 44 configurations/220 jobs per role. Review accepted the resource
abort budget, diagnostic-only triple route, separate labeled axes/pooling and
categorical VAE adaptation. No certified end-to-end DP: raw validation-error
selection, seeded releases and offline oracles remain outside such a claim.
All worker roles reject before phase intent/selection; only three metadata
files exist in the real run. NO development/validation/final attempts, models,
scores, selection or real final claim. Existing 101-test synthetic acceptance
still matches the code/runtime hashes; package tests pass. No commit/push.
NEXT step6: development first via the exact command in COUNT_FREEZE.md, inspect
completion, then validation -> select -> one final. No concurrent phases or
editing/installing into the frozen implementation/environment. Preserve/amend
the freeze explicitly if a defect requires change. Old CIDDS/team finals closed.

Latest step4 complete: read `COUNT_RUNNER.md`, `count_runner.py` and
`count_runner_config.json`. prepare/freeze/development/validation/select/final
state machine binds code, whole installed environment, upstream/data/workload
identity; subprocess and phase limits; complete archive caps/coverage/all seeds;
single validation selection; no final reselection. Real final block claims are
keyed across run directories by source checksum and row range; none created.
The default DRAFT grid has 44 configurations/220 jobs per phase. All 101 selected
tests, original runtime imports and 47 frozen hashes pass. Six-arm acceptance
at `/tmp/guardtel-runner-audit/six-arm-acceptance/` completed all 18 SYNTHETIC jobs
through one sealed toy final. The debug fixture was reused for software checks,
not a fresh research evaluation. No real run prepared/frozen/executed, no raw
records loaded/scored in step4. All source/run artifacts and index preserved.
Next is step5: review/freeze the new REAL protocol, then step6 execute/report.
Review full-public-schema eligibility (triple route is diagnostic), pooled
comparison axes, categorical-generator adaptation label and runtime grid before
freezing. Old CIDDS and team final evaluations stay closed; AIM unexecuted.

Latest step3 (November 5) complete: `GENERATOR_ADAPTERS.md` documents the new
`generator_adapters.py` and `generator_smoke.py`. Categorical VAE reuses pinned
upstream Encoder/Decoder architecture with explicit CE+KL, not full published
PrvTel preprocessing/correlation loss. Flat/gen/hybrid/optional full-grid PGM
control bind to one identical noisy measurement plus corrected private input;
model/summaries add zero measurements/epsilon. The low-dimensional PGM strategy
axis remains separate. Serving is JSON+numeric NPZ; gen/hybrid loads without
Torch/PrvTel/encoder/input release. Hybrid selects only development families and
checks full serialized caps. Combined environment lock includes both old locks
unchanged (43 installed packages). All 91 selected tests and original imports/
47 frozen hashes pass. Full-domain synthetic smoke passes; no real records
loaded, training, query scoring or final selection. Original sources/runs/index
preserved. Next is step4 runner, then step5 full protocol freeze; overall plan
remains DRAFT. AIM still unexecuted. All original final evaluations stay closed.

Latest step 2 (November 5) is complete: see `research/studies/05_ton_iot_private_pgm/protocols/TON_WORKLOAD.md` and
`research/ton_workload.py`. New `research/workloads/ton-count-v1/` has 1,200
public COUNT definitions (201 development,135 validation,864 final), compiled
membership sets and hashed manifest. Field families never cross splits; all
four-field queries are final-only. Compiler rejects partial-bin predicates and
individual raw ports hidden inside OTHER. Eight new tests include independent
invented-record checks of all definitions; all 83 selected tests pass in the
MBI environment. Old runtime imports and 47 frozen hashes pass separately.
No real records parsed/encoded/queried in step 2; original run/source/old-workload
files remain unchanged. The overall experiment is still DRAFT, not frozen.
Next: step 3 generator/hybrid adapters and common private input/accounting.

Latest step 1 (November 5): `load_development()` in `research/nf_ton_iot.py`
now verifies source identity and strictly parses/encodes only `[0,50000)`.
The real development block validated with 50,000 records and zero drops or
replacements. No validation/final records parsed, no queries scored or models
fit. See `research/studies/05_ton_iot_private_pgm/data/DEVELOPMENT_LOADER.md` for provenance and eight new fixture
tests. All 75 selected tests passed in the MBI environment; old runtime imports
and 47 frozen dependency hashes passed separately. Source config/encoding is
unchanged; corrected only the earlier documentation arithmetic: 17 packet bins,
8,568 total cells. Original run/source files and index are preserved.
Next authorized step would be step 2: exact workload manifest/semantic compiler;
it has NOT been implemented or scored as part of the step-1 request.

Earlier November 5 acquisition: acquired the individual NF-ToN-IoT archive under
ignored `research/runs/nf-ton-iot-v1-source/`; source/member hashes and publisher
checksums verified. See `NF_TON_IOT_DATA.md`. Actual schema has 12 features plus
two labels (catalog summary says eight); no timestamp column. No real record
encoding/profiling/fitting/query scoring was performed. Draft public encoding
and three count-only adapters (flat, marginal routing, actual MBI inference)
are in `nf_ton_iot.py`, `count_adapters.py` and the source config. Explicit
JSON/numeric-NPZ PGM reload passes in a fresh subprocess without pickle.
See `COUNT_ADAPTERS.md`: all 67 selected tests passed in the MBI environment;
original environment passed 66 with one MBI-only skip plus original runtime and
47 frozen dependency checks. All original 1,632 run files remain unchanged.
Next: implement bounded development loading and exact workload manifest/query
compiler, then generator/hybrid adapters, cap/selection runner and new freeze.
No current real-data evaluation is frozen or ready for final scoring.

November 5 authorized follow-up: today's Private-PGM feasibility/protocol work
is complete. Read `research/studies/05_ton_iot_private_pgm/methods/PGM_FEASIBILITY.md`, then
`research/studies/05_ton_iot_private_pgm/protocols/PGM_NEXT_PROTOCOL.md` (DRAFT, NOT FROZEN). Authors' MBI 2.0.0 revision
`501b613142644e68eb2f80193dc034ea2d84045c` installed in two isolated temporary
environments, including installation from the new separate 14-package lock.
Synthetic count-only analytical/noisy-consistency/fresh-process reload checks
passed with matching numeric states. Existing 61-test suite still passes.
No real dataset was downloaded/scored; AIM source inspection is not execution.
NF-ToN-IoT V1 is the proposed new dataset, deliberately separate from the team
NF-UNSW project. Next implementation work: acquire/checksum/schema-check it,
fix public encoding and new query-family splits, implement valid mechanism
adapters/stable serving serialization, and seal a new plan before final scoring.
All old CIDDS and team final evaluations stay closed. New documents/code make
the old 114-file review manifest historical; regenerate packaging before staging.

User requested priorities1(report consolidation) and2(literature + at least one
credible baseline); those deliverables are complete within the documented scope.
Next recommended: **clean-checkout reproducibility audit and safe Git packaging**.
That preparation is now complete within the documented limits:
1. Preserved the branch/index, all frozen code/config/query/plan hashes and all
   local run files; only continuation/setup docs were updated among old files.
2. Verified a fresh 34-package environment and clean-source synthetic smoke;
   documented the missing-data pipeline dependencies and portability limits.
3. Audited 114 candidates; produced a local research-only review archive and
   manifest. Runs/data/models/oracles stay ignored and out of that archive.
4. Commit/push/PR still require user authorization; none happened here.
5. Next: focused privacy review and December7 presentation packaging, or review
   and commit the prepared research delta when authorized. Do not rerun finals.

If pursuing stronger research novelty: real AIM/Private-PGM integration and a
second dataset under a new evaluation plan remain open. Do not start endless
variants on already scored blocks or rewrite negative results as successes.

The prior user explicitly requested parallel agents on implementation/review
and literature tasks; agent work is complete. New chat should state its next
concrete objective rather than assume any old agents are running.
