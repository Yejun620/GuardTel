# GuardTel file structure

Updated November 18, 2026. Paths below are inside the GuardTel checkout, not the
parent PrvTel workspace. The main reading route is topic-first; source, configs,
test contracts and sealed evidence retain their reproducible paths.

```text
GuardTel/
├── README.md                       # Current overview and starting links
├── docs/
│   ├── README.md                   # Documentation entry point
│   ├── FILE_STRUCTURE.md           # This map
│   ├── report/                    # Complete offline HTML results report + build sources
│   ├── studies/
│   │   ├── README.md               # Topic index and study status
│   │   ├── 01_gate_calibration/
│   │   ├── 02_zero_support_consensus/
│   │   ├── 03_frozen_final/
│   │   ├── 04_reliability_scores/   # Development + family-transfer guides
│   │   ├── 05_value_features/      # Negative feature result and diagnosis
│   │   ├── 06_mean_calibration/    # Defined-answer denominator repair
│   │   ├── 07_mean_cutoff_transfer/# Separate calibration and test cohorts
│   │   ├── 08_serving_and_resources/
│   │   ├── 09_reproducibility_submission/
│   │   ├── 10_record_transfer/     # Fixed predictions on nontraining source rows
│   │   ├── 11_generator_and_evidence/ # Alternative model + standalone evidence
│   │   ├── 12_simple_gate_and_evidence/ # Missing control on fresh queries
│   │   ├── 13_private_transfer_feasibility/ # Public audit + draft, no new scoring
│   │   ├── 14_synthetic_count_prototype/ # Invented-data uncertainty checks
│   │   ├── 15_count_mechanism_review/ # Encoding, sampler and retained-state review
│   │   ├── 16_ton_v2_source_ingest/ # Full source admission; no training/scoring
│   │   ├── 17_count_comparison_infrastructure/ # Four arms + stronger diagnostic
│   │   ├── 18_ton_count_candidates/ # Construction-only stage; preserved receipt
│   │   ├── 19_ton_count_evaluation/ # Frozen COUNT comparison; scored and closed
│   │   ├── 20_sum_mean_feasibility/ # Specification + deterministic public arithmetic
│   │   ├── 21_sum_mean_prototype/  # Closed invented SUM/MEAN diagnostic
│   │   ├── 22_summary_point_selection/ # Point-rule proof + exact geometry checks
│   │   ├── 23_point_comparison/    # Closed fresh invented point-quality comparison
│   │   ├── 24_weighted_sum_review/# Pinned API/source review; release gate open
│   │   ├── 25_integer_noise_utility/ # Closed actual-noise invented utility + audit
│   │   ├── 26_mechanism_reconciliation/ # Sign/fix review; exact public algebra checks
│   │   ├── 27_deployment_accounting/ # Trusted boundary + runtime/resource/privacy ledger
│   │   └── 28_ton_sum_mean_design/ # Frozen real-comparison design; execution not admitted
│   ├── results/<study>/            # Stable aggregate JSON/figures/seals
│   ├── datasets/                   # Public provenance, schema and profiles
│   └── *.md                       # Stable frozen reports/protocols/runbooks
├── configs/
│   ├── evaluation/<study>/         # Versioned public workloads and choices
│   ├── serving/                   # Original serving policy contract
│   ├── inference/                 # Trusted model release identity
│   └── nf_unsw_nb15_v2/            # Earlier model/privacy/native plans
├── src/guardtel/                   # Stable import paths, no labels in serving
├── scripts/                        # Stable CLI paths and lifecycle guards
├── tests/                          # Software checks, primarily invented data
├── artifacts/models/               # Existing tracked integration model archive
├── examples/                       # Existing public synthetic/regression fixtures
├── external/PrvTel/                # Pinned upstream submodule
├── .github/workflows/              # Clone-ready dependency-free CI
└── runs/                           # Ignored local artifacts; not pushed
    ├── guardtel_calibration/<study>/# Private features, labels and decisions
    ├── guardtel_final/             # Closed final and permanent guards
    ├── serving/                   # Original + explicit opt-in serving bundles
    ├── resource_audit/<study>/     # Private timing and memory records
    ├── nf_ton_iot_v2_ingest_v1/    # Local ZIP, fixed cohort and private diagnostics
    ├── count_comparison_infrastructure_v*/ # Invented-target development runs
    ├── ton_count_artifacts_v1/     # Preserved ignored ToN candidate states
    ├── ton_count_evaluation_v1/    # Closed predictions, labels, seals and metrics
    ├── ton_count_evaluation_v1.attempt.json # Permanent spent evaluation marker
    ├── sum_mean_prototype_v1/      # Closed invented states, decisions and seals
    ├── sum_mean_prototype_v1.attempt.json # Permanent spent simulation marker
    ├── point_comparison_v1/        # Closed fresh inputs, three-rule decisions and seals
    ├── point_comparison_v1.attempt.json # Permanent spent fresh-comparison marker
    ├── weighted_sum_review_v1/    # Closed invented API receipts and pre-call markers
    ├── weighted_sum_review_v1.attempt.json # Permanent spent API-review marker
    ├── integer_utility_v1/        # Closed actual draws, charges, predictions and labels
    ├── integer_utility_v1.attempt.json # Permanent spent actual-utility marker
    ├── ton_sum_mean_v1_design/    # Private reserved positions + commitment salt; no rows
    └── submission/                # Preserved local package/archive/checksum
```

## Exact reading-guide moves

The following editable completion guides now live beside related study guides.
Each original README path is a small regular Markdown pointer. Relative links
were rebased; frozen protocols, reports, data, code and provenance were not moved.

| Previous location | Canonical topic guide |
| --- | --- |
| `docs/results/reliability_score_v1/README.md` | [04/development.md](studies/04_reliability_scores/development.md) |
| `docs/results/reliability_unseen_v1/README.md` | [04/family_transfer.md](studies/04_reliability_scores/family_transfer.md) |
| `docs/results/value_reliability_v1/README.md` | [05/README.md](studies/05_value_features/README.md) |
| `docs/results/mean_design_v1/README.md` | [06/README.md](studies/06_mean_calibration/README.md) |
| `docs/results/mean_cutoff_v1/README.md` | [07/README.md](studies/07_mean_cutoff_transfer/README.md) |
| `docs/results/optin_api_v1/README.md` | [08/README.md](studies/08_serving_and_resources/README.md) |
| `docs/results/submission_v1/README.md` | [09/README.md](studies/09_reproducibility_submission/README.md) |

## Why some paths remain flat

Completed plans bind exact source/config/report paths and bytes; launchers also
derive their checkout root from stable script/module locations. Moving those
files would invalidate source seals or runtime contracts. They remain canonical
where the completed studies expect them, with topic guides providing navigation.
There are no duplicate copies, symlink overlays, modified experiment wrappers or
rewritten seals. A file's location at the documentation root does not make its
dated status statement current; consult the completion ledger and topic index.

`docs/results/<study>` holds historical public evidence; topics 13 through 28 keep
their public metadata, analytical scenarios, synthetic results and review evidence
in their topic folders.
`runs/...` holds private/local artifacts. Raw records, newly computed oracle labels, serving builds, environments
and submission payloads remain ignored. The few pre-existing public regression
truths in `examples/` are historical offline fixtures, never serving inputs.

Earlier retention research belongs to the separate
[`codex/bilol-query-workload` branch](https://github.com/Yejun620/GuardTel/tree/codex/bilol-query-workload/research/studies).
This organization does not merge it or change its completed evaluations.

The [organization audit](reproducibility/ORGANIZATION_2026-11-10.md) records the
exact preservation scope, clean-source checks and personal-branch push preparation.
