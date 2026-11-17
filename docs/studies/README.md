# Research studies by topic

Updated November 17, 2026. This index describes the personal branch
`codex/bilol-guardtel-calibration` in [GuardTel](https://github.com/Yejun620/GuardTel).
The folders provide a reading order, with stable links to methods, code, configs
and public evidence. A negative result remains part of its study.

| Folder | Question and reading guide |
| --- | --- |
| [01_gate_calibration](01_gate_calibration/README.md) | Can synthetic support and sampling variation identify unreliable answers? |
| [02_zero_support_consensus](02_zero_support_consensus/README.md) | Can saved-output agreement help distinguish missing groups from true zeros? |
| [03_frozen_final](03_frozen_final/README.md) | What happened on the one closed96-query final? |
| [04_reliability_scores](04_reliability_scores/README.md) | Do learned scores improve selection, and do they transfer across query families? |
| [05_value_features](05_value_features/README.md) | Do numerical disagreement and contribution concentration improve SUM/MEAN reliability? |
| [06_mean_calibration](06_mean_calibration/README.md) | Can MEAN selection reject examples instead of accepting every defined answer? |
| [07_mean_cutoff_transfer](07_mean_cutoff_transfer/README.md) | Does a separate cutoff-calibration cohort improve useful per-query coverage? |
| [08_serving_and_resources](08_serving_and_resources/README.md) | How are the fixed policies served, and what do they cost locally? |
| [09_reproducibility_submission](09_reproducibility_submission/README.md) | What is packaged, verified and deliberately excluded? |
| [10_record_transfer](10_record_transfer/README.md) | Do the fixed MEAN predictions and decisions transfer to source rows outside training? |
| [11_generator_and_evidence](11_generator_and_evidence/README.md) | Does another generator make the learned gate unnecessary, and does small retained evidence help? |
| [12_simple_gate_and_evidence](12_simple_gate_and_evidence/README.md) | Can a simple gate plus the fixed summary match the learned combination with less retained state? |
| [13_private_transfer_feasibility](13_private_transfer_feasibility/README.md) | Can the retained pipeline be privatized fairly, and is a second source compatible? Audit/draft only. |
| [14_synthetic_count_prototype](14_synthetic_count_prototype/README.md) | Do noisy COUNT intervals support useful certified answers on invented archives? Synthetic engineering only. |
| [15_count_mechanism_review](15_count_mechanism_review/README.md) | Which sampler, encoding and retained-state conditions are required? Review complete; private-release gate open. |
| [16_ton_v2_source_ingest](16_ton_v2_source_ingest/README.md) | Does the full second source pass integrity/schema checks, and is its fixed local cohort prepared? Source admission only. |
| [17_count_comparison_infrastructure](17_count_comparison_infrastructure/README.md) | Are four arms/budgets/boundaries implemented, and can an adaptive summary make the generator unnecessary? Invented-target implementation checks only. |
| [18_ton_count_candidates](18_ton_count_candidates/README.md) | Were the fixed ToN cohort's generator/summary candidates constructed once without inference or scoring? Construction-only receipt; later scoring in19. |
| [19_ton_count_evaluation](19_ton_count_evaluation/README.md) | Does either hybrid beat stronger summary controls on 180 fresh COUNT queries? Completed once; neither improvement criterion passes. |
| [20_sum_mean_feasibility](20_sum_mean_feasibility/README.md) | Are clipped SUM/MEAN, joint budgets and definedness specified before a new prototype? Specification and public arithmetic only; no samples or scoring. |
| [21_sum_mean_prototype](21_sum_mean_prototype/README.md) | Can noisy summaries certify useful SUM/MEAN answers on invented archives? Full budget passes; split SUM fails; adaptive coverage has a large native-error cost. Completed and closed. |
| [22_summary_point_selection](22_summary_point_selection/README.md) | Can a point rule preserve certified midpoint answers and adaptive acceptance? Rule proved and checked; no new records, draws or query scores. |
| [23_point_comparison](23_point_comparison/README.md) | Does projected midpoint improve native error on fresh invented archives? Practical criterion passes 5/5 for both targets; same adaptive coverage, no real-data claim. |
| [24_weighted_sum_review](24_weighted_sum_review/README.md) | Does the pinned native weighted API match grouped sensitivities and scales? Six checks pass; proof/vetting/host/accounting findings keep the release gate open. |
| [25_integer_noise_utility](25_integer_noise_utility/README.md) | Do point-rule gains survive actual integer noise? Frozen criteria pass 5/5 for SUM and MEAN; same adaptive coverage, lower error on invented data. Completed and closed; release gates open. |
| [26_mechanism_reconciliation](26_mechanism_reconciliation/README.md) | Are the sign discrepancy and known-issue scope resolved? Positive normalization reconciled; rounding fix verified in pinned source. Component vetting remains incomplete; no new sampling/scoring. |
| [27_deployment_accounting](27_deployment_accounting/README.md) | What crosses the trusted boundary, and what does the whole path cost? Specification and static inventory complete; missing native bytes added, image/full-memory and release gates unresolved. No new sampling/scoring. |
| [28_ton_sum_mean_design](28_ton_sum_mean_design/README.md) | How will real SUM/MEAN precision be compared against stronger summaries? Disjoint source-position reservation, 360 fresh queries, exact consistency control and criteria frozen. No record extraction or real execution. |

The [real-data SUM/MEAN design](28_ton_sum_mean_design/README.md) fixes a new
source-row-disjoint reservation, 180 predicate patterns paired across targets,
and a constrained weighted-least-squares control alongside midpoint/adaptive
and projected points. Candidate precision must beat both adaptive and consistency
controls under the same noisy release. The source was already globally profiled;
this is not independent-network or unprofiled-data transfer. No trial has run.
Next implement/validate the lifecycle and bind its image in a separate execution
freeze without changing this prospective cohort/workload/method/criteria design.

The [deployment/accounting audit](27_deployment_accounting/README.md) defines
ingest/serving roles, release allowlists, resource scopes and privacy composition.
It adds 16 native dependency files totaling 13,083,488 bytes to the known runtime
inventory and identifies missing full-lifetime memory measurements. The full
image, OS boundary, build/vetting and output channels still need verification.
Next validate a separated lifecycle with full resource instrumentation on manual
invented fixtures; all scored studies remain closed.

The [mechanism reconciliation](26_mechanism_reconciliation/README.md) checks the
pinned proof/source chain and current issue metadata. It derives the positive
normalization and standard Delta/s argument, identifies a third sign-error
location, and verifies the rounding fix's ancestry. The review does not complete
component vetting or attest the wheel build. Study27 records the subsequent
trusted-boundary and dependency/release accounting audit.

The new [integer-noise utility experiment](25_integer_noise_utility/README.md)
completed its 1,230 scheduled native-vector invocations on 41 shared invented
states. All draws and predictions were sealed before one reference batch.
Projected midpoint keeps 28 adaptive answers per target while reducing matched
SUM MAE by 98.3–98.6% and MEAN MAE by 81.4–83.6%. Both targets pass the frozen
criteria in all five unseeded replicates, with zero observed serious errors.
This is a bounded point-rule result on structured invented cases, not real-data
accuracy, a new generator or private-release approval. Earlier studies stay closed.

The subsequent [weighted-sum review](24_weighted_sum_review/README.md) completes
source/binary inspection and six invented-input API checks. Native maps/types
pass, but a proof normalization-sign discrepancy, incomplete vetting and full
deployment/accounting conditions remain unresolved. No real data or private
release was approved; actual discrete-noise utility is not measured by this smoke.

The latest [fresh point comparison](23_point_comparison/README.md) preserves
26 adaptive answers per target while reducing full-summary matched SUM MAE by
97.9–98.3% and MEAN MAE by 75.0–77.6%, across five new simulation seeds. Every
midpoint answer stays unchanged; both additional cases also improve. This is a
structured invented-data result, not independent traffic, a new algorithm or a
private release. The earlier failed split-SUM experiment remains unchanged.

The preceding [point-selection rule](22_summary_point_selection/README.md) projects
the truth-interval midpoint onto certified answers. It preserves midpoint
answers and adaptive acceptance and minimizes worst absolute error over the
supplied outer interval. Exact checks passed; no empirical accuracy gain or
individual-truth dominance is claimed. The subsequent comparison is in study23.

The latest [invented SUM/MEAN prototype](21_sum_mean_prototype/README.md) answers
18/84 SUM and18/72 defined MEAN cases for full adaptive summary in all five
replicates, with zero observed serious errors. Split adaptive answers16/84 and
16/72, failing the SUM hurdle. Adaptive points have much higher matched-query
errors than midpoint controls. No generator, real source or private mechanism
was evaluated. Next test summary point selection under a fresh invented-data
freeze, retaining this completed prototype unchanged.

The preceding [SUM/MEAN feasibility specification](20_sum_mean_feasibility/README.md)
fixes native-unit count/sum accounting, denominator/certificate rules and strong
summary controls. Low hypothetical normalized means have demanding conservative
support bounds. Study21 records the subsequent prototype; no real source, model,
noise draw or new accuracy evaluation was used in the specification stage itself.

The latest [ToN COUNT comparison](19_ton_count_evaluation/README.md) answers
39/180 with zero observed serious errors for either hybrid, versus 47/180 with
zero for the adaptive summary. Learned and simple acceptance/answer fields match;
both improvement criteria fail. Generator-alone makes 86 serious errors among
180 answers. All six methods were sealed before one reference batch. The study
is closed; native-error tradeoffs, sparse-count abstention and privacy limits
are retained. The subsequent SUM/MEAN specification is in study20.

The preceding [ToN COUNT construction](18_ton_count_candidates/README.md) creates
the preserved cohort's full-budget generator/summary and shared hybrid pair once.
No query catalogue, predictions or labels were opened. Internal candidates are
ignored and unapproved for private release; study19 records the later freeze/scoring.

The [COUNT comparison infrastructure](17_count_comparison_infrastructure/README.md)
builds a fixed-star generator, count summary, four policies and a stronger
same-state interval diagnostic. Candidate budgets each use epsilon=2; hybrid
policies share measurements. Retained, known staged-disk and worker RSS caps are
enforced. The adaptive summary can answer whenever any point could pass the
same interval certificate; this is an algebraic design limit, not a ToN accuracy
result. Study17 performed no real model construction, fresh query freeze or scoring;
the construction-only real-cohort step is separately recorded in study18.

The preceding [ToN V2 source admission](16_ton_v2_source_ingest/README.md) verifies
the full official archive, all 16,940,496 CSV records and eight numeric query
fields, then prepares a fixed 20,000-row cohort in ignored storage. Protocol/port
COUNT semantics are preserved; fixed engineering caps change some other numeric
values. There is no new model, private release or query accuracy result.

The preceding [COUNT mechanism review](15_count_mechanism_review/README.md) adds
total recordwise encoding and exact integer COUNT contracts, tests a pinned
OpenDP candidate on invented input, and inventories the full planned pipeline.
No new accuracy result is claimed. Component vetting, process isolation and full
privacy/storage accounting remain open before a protected-data release.

The preceding [synthetic COUNT prototype](14_synthetic_count_prototype/README.md)
implements full-grid noisy counts, raw-measurement uncertainty and all-truth
acceptance. It answers 488/1,760 non-public-domain query instances at count
epsilon=1 and 480/1,760 at epsilon=0.5 with no observed serious errors, while
declining all tested unretained-source-port predicates. These are paired
invented-data diagnostics, not a private release or real-traffic model comparison.

The preceding [privacy/second-source audit](13_private_transfer_feasibility/README.md)
identifies the raw-dependent assets that require replacement, verifies the
official NF-ToN-IoT-v2 header/dictionary, and calculates conservative public noise
scenarios. The next draft starts with a synthetic COUNT prototype. No target
records, training, private measurements or new query scores were used.

The preceding mixed-aggregate [simple/evidence comparison](12_simple_gate_and_evidence/README.md)
answers219/360 with4 serious errors versus220/3 for learned fallback on identical
fresh samples. The simple version uses234,613 declared component bytes versus
1,458,909, excluding the shared interpreter. Both meet the descriptive5% error
target, but different SUM/MEAN coverage prevents an unqualified replacement or
equivalence claim. This is structured same-archive development, not a new final.

The earlier [generator/evidence study](11_generator_and_evidence/README.md)
found that a simple variance gate on a classical tree answers141/360 with5
serious errors, versus137/7 for frozen learned GuardTel on the same tree.
The tested tree/GuardTel/evidence fallback answers202 with2 serious errors;
standalone evidence answers132 with0. This is a deliberately structured new
workload, not a general model ranking or proof learned gating is needed. The
then-missing simple-gate/evidence arm is addressed in study12; old results stay fixed.

The latest separate-cutoff test answered54 of180 MEAN questions with no observed
serious errors, compared with17 for the old cutoff using identical model scores.
This is development evidence on a newly declared public query mix, with shared
training/reference records. It is not a guarantee, new final, independent-record
holdout or automatic API promotion. See study07 for all limits and calibration
versus test coverage. The subsequent [record-transfer diagnostic](10_record_transfer/README.md)
kept those same predictions and decisions fixed and found54 answers with no
observed serious errors on a reserved20k-row cohort outside training. This is
known-query, same-source transfer:363 cohort rows share modeled eight-field
values with training, despite zero source-ID or full-row-text overlap. It adds
transfer evidence rather than a further coverage increase or independence claim.

The frozen final remains51/96 answers with20 serious errors; later studies do not
rewrite it. Model fitting, numerical errors, coverage and query mixes differ
between studies, so these rows do not form a pooled performance leaderboard.

The earlier retention/compression project is separate on
[`codex/bilol-query-workload`](https://github.com/Yejun620/GuardTel/tree/codex/bilol-query-workload/research/studies).
Its completed evaluations and branch are unchanged.

Read [FILE_STRUCTURE.md](../FILE_STRUCTURE.md) for the full tree, exact guide
moves, stable-path exceptions and local-only artifact folders. Completion guides
contain historical verification/publishing statements from their own dates;
this topic organization does not revise their experimental evidence.
