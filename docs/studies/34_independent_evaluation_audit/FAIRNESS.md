# Initial comparison fairness review

Target: `34e1f7eed5288f85a579a7f32fcf623724812696`. December 8, 2026.
This is a bounded review of the latest CIC and CPU-closeout publications, not a
sign-off on every historical experiment or on the whole manuscript.

| Item | Evidence in pinned source | Interpretation / remaining check |
|---|---|---|
| Matched query definitions | CIC protocol and single `queries.json`; bank-feature extraction uses the same questions | Audit ID/split/group consistency. Per-query execution identity still needs sealed rows. |
| Matched archive and generated-table row count | CIC configuration checks archive hashes and 100,000 generated rows for each native/TVAE bank; feature extraction checks the eight-column shape | Source checks support intent. Actual private banks have not been opened or independently verified. |
| Training compute | Registered PrvTel budget is 200 epochs; TVAE is 300, with different preprocessing/model recipes | These are credible alternative generators, not compute-matched implementations. Report actual costs; do not claim the architecture alone causes a win. |
| Copula repeats | Protocol explicitly says one deterministic fit and three generation repeats | Three Copula samples are not three independent training fits. |
| Cross-seed gate | Three total native seeds; current seed excluded from peers; rule requires at least three defined other peers | At most two peers exist: this registered baseline is structurally ineligible. Its zero coverage does not establish that cross-seed verification is ineffective under a feasible setting. Preserve the frozen result and label it; any feasible variant requires a separately designed future study. |
| Added information | Grid-first + auxiliary policies use a summary and additional generated tables | Versus generator alone, this is a combined-information/selection effect, not an isolated learned-gate effect. Charge for auxiliaries and summaries. |
| Strong summary baseline | Small histogram alone and richer histogram candidates are reported | Keep this baseline prominent. Larger summaries cost more storage and were examined post-hoc; report each size instead of selecting a winner and calling it an unseen test. |
| Residual answers | Publication includes `model_added_answers`, `model_added_unsafe` and their risk | Inspect the extra answers separately. Pooled summary answers can dilute residual-model risk. |
| Statistical units | 774 nonempty questions × three seeds = 2,322 query-seed pairs | Neither seeds nor related questions are independent networks. Do not present 2,322 as unique questions. Context-based uncertainty is conditional on the explored archive. |
| Undefined questions | Quantiles/frequencies can be undefined on empty subsets, unlike COUNT/SUM | Report invalid numbers and unsafe service risk as well as serious error among defined numbers. A missing value is not a numeric zero. |
| Transfer status | Protocol says archive, public blocks and earlier synopsis results were already inspected | This is exploratory third-source transfer, not blind independent confirmation. |
| Temporal integrity | Published protocols, code hashes and completion timestamps exist | Current Git hash agreement cannot prove that all choices preceded unseen outcomes. Original seals/logs are needed. |
| Privacy / SOTA | Non-private eight-field adaptation, no formal finite-sample risk guarantee, no full PrvTel benchmark reproduction | Do not promote descriptive improvements into DP, deployment reliability or an overall SOTA claim. |
| Live demo | Existing chat/serving paths are unchanged from `8f275c3` | Backend structured-query results do not establish Gemini interpretation accuracy on practical questions. |

Source pointers: `configs/paper_cic_gpu_2026-12-07_v2/protocol.json`,
`scripts/paper_cic_gpu_evaluate.py`, `scripts/paper_cpu_extension_worker.py`
(`scores`, `select_arrays`, `summarize`),
`scripts/paper_cpu_extension_common.py` (`evaluate_metric`),
the CIC result manifest, and the CPU-closeout manifest. The independent audit
reads these as Git blobs; it does not import or run their evaluation code.

## Cross-branch follow-up

The [peer search](peer_search/README.md) checked all 11 published branch heads.
No fourth compatible CIC native peer was found. Five-model UNSW and ToN
comparisons already exist; their copied aggregate files passed 752 independent
consistency checks. Their cross-seed coverage is nonzero (69.56% / 40.88%),
with substantial shown-answer serious-error rates (48.05% / 48.50%). Thus the
structural zero-coverage limitation above applies specifically to the CIC
three-seed configuration, not every cross-seed experiment in the project.
Different-dataset peers cannot be substituted into the closed CIC evaluation.

## Published-portfolio review

The [expanded audit](AUDIT_REPORT.md) covers all 18 registered CPU configurations
and the local/remote submission job lists. Four configurations have five seeds;
fourteen have three, so the latter cannot satisfy the unchanged three-other-peer
rule. All 72 cohort/workload/summary result files are present, and the 31 full
training jobs plus five profiles match the published completion lists. This
checks registrations and published metadata, not actual model execution.

Manuscript metric rows and their published sources agree. Reference costs are
explicit retained-data costs, excluding code/configuration and optional weights;
newer representations were not timed in that historical table. Five-seed
reference histogram-plus-both additions remain high-risk (56/122 UNSW and
31/96 ToN), despite low total service risks. The final claim boundaries and
remaining private-artifact requirements are recorded in the expanded report.
