# Claim boundaries for the team report

December 8, 2026. Applies to pinned `34e1f7e` and the public audit in this folder.

| Claim | Audit assessment | Safe interpretation |
|---|---|---|
| Grid-first verification reduces ToN risk from 53.62% to 3.05% | Published counts, ledger and main table agree | Same primary weights/samples, complete summary-plus-selection policy; coverage also falls from 72.63% to 37.43%. |
| A strong summary beats the generator on this benchmark | Descriptively supported for the stated cohorts/metrics; budgets differ | Report both coverage/risk and actual retained bytes. No universal or equal-budget superiority claim. |
| Model agreement makes additional answers reliable | Not supported by reference residual results | Histogram additions have 45.90% / 32.29% observed unsafe risk. Agreement is not a certificate. |
| The calibrated rule meets a 5% held-out guarantee | Unsupported | It targets observed calibration risk without finite-sample confidence correction. Reference histogram-calibrated rules add no answers. |
| All cross-seed gates fail because they answer nothing | Incorrect generalization | Only three-seed configurations are ineligible by construction. Feasible five-seed references answer 69.56% / 40.88%, with about 48% risk. |
| Zero errors means exact answers | Unsupported | Zero observed serious errors under a stated relative/absolute tolerance; approximate answers may remain. |
| The 18 configurations are 18 independent experiments | Unsupported | Shared controls, repeated checkpoints, related queries and sampling repeats are explicitly included. |
| 3,420 query-seed pairs are 3,420 independent questions | Unsupported | There are 684 unique nonempty requests and five repeats; positive context counts and dependence matter. |
| Generated tables and summaries have matched storage | Unsupported | Row counts are aligned, bytes and information differ. Cost tables exclude common code/configuration and optional weights. |
| The paper's smaller-memory result is a full deployment footprint | Unsupported | It is the declared retained-data footprint; include exclusions and separate runtime/RSS. |
| The latest CIC results independently confirm blind-dataset generalization | Unsupported | Exploratory third-source extension on previously inspected blocks/archive/synopsis results. |
| The official PrvTel paper or DP guarantee was reproduced | Unsupported | Eight-field non-private adaptation and scoped upstream fidelity functions; no end-to-end DP claim. |
| Our independent audit proves every answer correct | Unsupported | Public hashes/arithmetic/table pointers pass. Saved per-query outputs and labels were unavailable. |
| The latest results show the practical Gemini demo works | Unsupported | These are structured-query backend evaluations. The separate live-language study remains unstarted. |

The pinned Draft5 already includes most of these caveats. They are preserved
here as a review checklist, not presented as newly discovered omissions.

The numerical ledger's 658 values and 84 plot data values were checked against
evidence pointers; this is not a new visual inspection of the PDFs or a check
that every possible prose inference is supported. The main performance table
and both complete supplement configuration tables were also checked in their
actual TeX row/column positions.
