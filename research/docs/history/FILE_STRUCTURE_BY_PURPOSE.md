> Historical purpose-first layout. For the current topic-first layout, see [FILE_STRUCTURE.md](../../FILE_STRUCTURE.md).

# Research file structure

Updated November5,2026. Paths below are relative to the GuardTel repository.
This layout organizes Bilol's retention research; the team's `src/guardtel`,
`configs`, `docs` and `artifacts` are separate and were not reorganized.

## Start here

1. [research/README.md](../../README.md) — short navigation index.
2. [research/report/EXECUTIVE_SUMMARY.md](../../report/EXECUTIVE_SUMMARY.md) — findings and limitations.
3. [research/COUNT_RECOVERY_RESULTS.md](../../COUNT_RECOVERY_RESULTS.md) — completed ToN-IoT final results.
4. [research/HANDOFF.md](../../HANDOFF.md) — continuation state and closed-evaluation boundaries.

## Directory tree

```text
GuardTel/
├── research/
│   ├── README.md                 # Main index
│   ├── FILE_STRUCTURE.md         # This guide
│   ├── HANDOFF.md                # Continuation instructions
│   ├── docs/
│   │   ├── background/           # Original context and proposal
│   │   ├── data/                 # Data provenance and bounded loader notes
│   │   ├── methods/              # Adapters, models and method explanations
│   │   ├── protocols/            # Protocol/workload/freeze descriptions
│   │   ├── reviews/              # Historical reviews
│   │   ├── reproducibility/      # Setup, packaging, migration and move audit
│   │   └── history/              # Previous long progress index
│   ├── report/
│   │   ├── EXECUTIVE_SUMMARY.md   # Current decision-level summary
│   │   ├── REPORT.md             # Consolidated CIDDS report + ToN-IoT pointer
│   │   ├── cidds/                # Individual historical CIDDS results
│   │   ├── ton_count/            # Index of ToN-IoT's bound report records
│   │   ├── figures/              # Original report PNG/SVG files
│   │   ├── consistency_figures/  # Consistency-study figures and provenance
│   │   ├── ton_count_figures/    # Historical validation/interruption figures
│   │   ├── ton_count_recovery_figures/ # Completed recovered-final figures
│   │   ├── build_*.py            # Bound report exporters; original paths retained
│   │   └── consistency_analysis.py # Supplementary historical analysis utility
│   ├── tools/                    # Synthetic checks and packaging utilities
│   ├── literature/               # Prior-art/novelty reviews
│   ├── protocols/                # Historical public frozen plan/hash copies
│   ├── frozen/                   # ToN-IoT freeze and recovery metadata
│   ├── workloads/                # Public query definitions and membership sets
│   ├── runs/                     # Ignored local data, models, answers and seals
│   ├── *.py                      # Frozen experiment/library modules
│   ├── *_config.json             # Original runtime/default config contracts
│   ├── requirements-*.txt        # Separate pinned research environments
│   └── COUNT_*.md                # Five bound ToN-IoT records kept at original paths
├── tests/                        # Existing regression/synthetic tests
├── external/PrvTel/              # Pinned upstream submodule
├── src/guardtel/                 # Separate team project
├── configs/                     # Team project configs
├── docs/                        # Team project docs
└── artifacts/                   # Pre-existing team artifacts
```

## What belongs where

| Folder | Put these files here | Key examples |
| --- | --- | --- |
| `research/docs/background/` | Motivation, proposals, original context | `01_PRVTEL_CONTEXT.md`, `02_RETENTION_RESEARCH_PROPOSAL.md` |
| `research/docs/data/` | Provenance, schema, encoding and parsing notes | `NF_TON_IOT_DATA.md`, `DEVELOPMENT_LOADER.md` |
| `research/docs/methods/` | Method implementation explanations | `COUNT_ADAPTERS.md`, `GENERATOR_ADAPTERS.md`, `HIERARCHICAL_METHOD.md` |
| `research/docs/protocols/` | Human-readable experiment/workload/freeze descriptions | `PGM_NEXT_PROTOCOL.md`, `COUNT_RUNNER.md`, `TON_WORKLOAD.md` |
| `research/docs/reviews/` | Method, privacy and audit reviews | `CONSISTENCY_REVIEW.md`, `PRIVACY_ALLOCATION_REVIEW.md`, `AUDIT.md` |
| `research/docs/reproducibility/` | Environment setup, packaging and organization audits | `REPRODUCIBILITY.md`, `PACKAGING.md`, `FILE_REORGANIZATION.md` |
| `research/docs/history/` | Dated progress notes superseded by the main index | `RESEARCH_PROGRESS.md` |
| `research/report/cidds/` | Individual completed CIDDS result reports | `FINAL_RESULTS.md`, `CONSISTENCY_RESULTS.md`, `HIERARCHICAL_RESULTS.md` |
| `research/report/ton_count/` | Entry point to the ToN-IoT result history | `README.md` links current and historical bound records |
| `research/tools/` | Safe packaging, synthetic smoke and integration utilities | `package_candidates.py`, `smoke.py`, `pgm_smoke.py` |
| `research/report/` | Report exporters and aggregate figures | `build_count_recovery_results.py`, `consistency_analysis.py` |
| `research/literature/` | Research citations and prior-art analysis | `CONSISTENCY_PRIOR_ART.md`, `WORKLOAD_PRIOR_ART.md` |
| `research/protocols/`, `research/frozen/` | Immutable public metadata and digests | `plan.json`, `freeze.json`, recovery amendment/seals |
| `research/workloads/` | Versioned public query definitions | `v1/`, `ton-count-v1/` |
| `research/runs/` | Local raw source, releases, model states, answers and run artifacts | Ignored by Git; never force-add |

`research/docs/protocols/` contains readable descriptions. The existing
`research/protocols/` directory contains checksum-bound machine-readable plans.
They have different roles and are deliberately separate.

## Why some files remain in research's root

Completed experiments bind original source/config/report paths and exact bytes.
Moving those files or replacing them with import wrappers would invalidate the
recorded verification. Their original locations remain canonical; they are not
new versions, duplicates or placeholders.

| Stable path group | Purpose |
| --- | --- |
| `count_runner.py`, `count_recovery.py`, `count_adapters.py`, `generator_adapters.py`, `nf_ton_iot.py`, `ton_workload.py` | Frozen ToN-IoT execution/serving/workload implementation |
| Other root experiment/library `.py` files | Frozen CIDDS implementations and their dependencies |
| Root `*_config.json` and `requirements-*.txt` | Existing defaults, embedded paths and pinned environment contracts |
| [COUNT_RECOVERY_RESULTS.md](../../COUNT_RECOVERY_RESULTS.md) | Current final result; report manifest binds path and content |
| [COUNT_RESULTS.md](../../COUNT_RESULTS.md), [COUNT_CLOSEOUT.md](../../COUNT_CLOSEOUT.md) | Historical sealed-export records; paths/content preserved |
| [COUNT_FREEZE_REVIEW.md](../../COUNT_FREEZE_REVIEW.md) | Pre-execution review bound by the public bundle |
| [COUNT_RECOVERY_PROTOCOL.md](../../COUNT_RECOVERY_PROTOCOL.md) | Recovery protocol bound by the amendment |

The [ToN-IoT report index](../../studies/05_ton_iot_private_pgm/results/README.md) groups these bound records
for browsing. Figure folders/exporters, public workload/plan metadata, tests and
ignored runs also retain their original paths and bytes.

## Tool commands and compatibility

Preferred module paths for relocated tools:

```bash
python -m research.tools.smoke --runtime-imports
python -m research.tools.package_candidates --out /tmp/NEW_REVIEW_DIRECTORY
python -m research.tools.package_candidates --verify /tmp/NEW_REVIEW_DIRECTORY/manifest.json
```

The separate research environment must already contain the documented pins.
The original `python -m research.smoke` and `research.package_candidates` names,
as well as old utility imports, still work through `research/__init__.py`'s
explicit package search paths. Frozen experiment modules were not edited.
The moved tools compute GuardTel's root from their new location. The PGM smoke
config now lives beside its utility in `research/tools/`.

These are software/synthetic checks, not instructions to reopen scored real
phases. The completed final/recovery must not be relaunched or retuned.
Supplementary analysis/report scripts are historical utilities; organization
validation does not run them against scored evaluations.

## Exact moves

All other existing paths are retained. Mutable Markdown links and tool path
resolution were updated; frozen records and all run artifacts were preserved.
The previous long README is archived at
[docs/history/RESEARCH_PROGRESS.md](RESEARCH_PROGRESS.md).

| Previous path | Current path |
| --- | --- |
| `research/01_PRVTEL_CONTEXT.md` | [research/docs/background/01_PRVTEL_CONTEXT.md](../background/01_PRVTEL_CONTEXT.md) |
| `research/02_RETENTION_RESEARCH_PROPOSAL.md` | [research/docs/background/02_RETENTION_RESEARCH_PROPOSAL.md](../background/02_RETENTION_RESEARCH_PROPOSAL.md) |
| `research/ATTRIBUTION.md` | [research/report/cidds/ATTRIBUTION.md](../../studies/01_generator_summary_hybrid/results/ATTRIBUTION.md) |
| `research/AUDIT.md` | [research/docs/reviews/AUDIT.md](../../studies/01_generator_summary_hybrid/reviews/AUDIT.md) |
| `research/CONSISTENCY_PROTOCOL.md` | [research/docs/protocols/CONSISTENCY_PROTOCOL.md](../../studies/02_consistency_postprocessing/protocols/CONSISTENCY_PROTOCOL.md) |
| `research/CONSISTENCY_RESULTS.md` | [research/report/cidds/CONSISTENCY_RESULTS.md](../../studies/02_consistency_postprocessing/results/CONSISTENCY_RESULTS.md) |
| `research/CONSISTENCY_REVIEW.md` | [research/docs/reviews/CONSISTENCY_REVIEW.md](../../studies/02_consistency_postprocessing/reviews/CONSISTENCY_REVIEW.md) |
| `research/COUNT_ADAPTERS.md` | [research/docs/methods/COUNT_ADAPTERS.md](../../studies/05_ton_iot_private_pgm/methods/COUNT_ADAPTERS.md) |
| `research/COUNT_FREEZE.md` | [research/docs/protocols/COUNT_FREEZE.md](../../studies/05_ton_iot_private_pgm/protocols/COUNT_FREEZE.md) |
| `research/COUNT_RUNNER.md` | [research/docs/protocols/COUNT_RUNNER.md](../../studies/05_ton_iot_private_pgm/protocols/COUNT_RUNNER.md) |
| `research/DEVELOPMENT_LOADER.md` | [research/docs/data/DEVELOPMENT_LOADER.md](../../studies/05_ton_iot_private_pgm/data/DEVELOPMENT_LOADER.md) |
| `research/FINAL_FREEZE.md` | [research/docs/protocols/FINAL_FREEZE.md](../../studies/01_generator_summary_hybrid/protocols/FINAL_FREEZE.md) |
| `research/FINAL_RESULTS.md` | [research/report/cidds/FINAL_RESULTS.md](../../studies/01_generator_summary_hybrid/results/FINAL_RESULTS.md) |
| `research/FOUR_FIELD_RESULTS.md` | [research/report/cidds/FOUR_FIELD_RESULTS.md](../../studies/01_generator_summary_hybrid/results/FOUR_FIELD_RESULTS.md) |
| `research/GENERATOR_ADAPTERS.md` | [research/docs/methods/GENERATOR_ADAPTERS.md](../../studies/05_ton_iot_private_pgm/methods/GENERATOR_ADAPTERS.md) |
| `research/HIERARCHICAL_METHOD.md` | [research/docs/methods/HIERARCHICAL_METHOD.md](../../studies/04_hierarchical_baseline/methods/HIERARCHICAL_METHOD.md) |
| `research/HIERARCHICAL_RESULTS.md` | [research/report/cidds/HIERARCHICAL_RESULTS.md](../../studies/04_hierarchical_baseline/results/HIERARCHICAL_RESULTS.md) |
| `research/HYBRID_RESULTS.md` | [research/report/cidds/HYBRID_RESULTS.md](../../studies/01_generator_summary_hybrid/results/HYBRID_RESULTS.md) |
| `research/HYBRID_V2_RESULTS.md` | [research/report/cidds/HYBRID_V2_RESULTS.md](../../studies/01_generator_summary_hybrid/results/HYBRID_V2_RESULTS.md) |
| `research/MARGINAL_RESULTS.md` | [research/report/cidds/MARGINAL_RESULTS.md](../../studies/01_generator_summary_hybrid/results/MARGINAL_RESULTS.md) |
| `research/MIGRATION.md` | [research/docs/reproducibility/MIGRATION.md](../reproducibility/MIGRATION.md) |
| `research/NF_TON_IOT_DATA.md` | [research/docs/data/NF_TON_IOT_DATA.md](../../studies/05_ton_iot_private_pgm/data/NF_TON_IOT_DATA.md) |
| `research/PACKAGING.md` | [research/docs/reproducibility/PACKAGING.md](../reproducibility/PACKAGING.md) |
| `research/PGM_FEASIBILITY.md` | [research/docs/methods/PGM_FEASIBILITY.md](../../studies/05_ton_iot_private_pgm/methods/PGM_FEASIBILITY.md) |
| `research/PGM_NEXT_PROTOCOL.md` | [research/docs/protocols/PGM_NEXT_PROTOCOL.md](../../studies/05_ton_iot_private_pgm/protocols/PGM_NEXT_PROTOCOL.md) |
| `research/PILOT_RESULTS.md` | [research/report/cidds/PILOT_RESULTS.md](../../studies/01_generator_summary_hybrid/results/PILOT_RESULTS.md) |
| `research/PRIVACY_ALLOCATION_PROTOCOL.md` | [research/docs/protocols/PRIVACY_ALLOCATION_PROTOCOL.md](../../studies/03_workload_privacy_allocation/protocols/PRIVACY_ALLOCATION_PROTOCOL.md) |
| `research/PRIVACY_ALLOCATION_RESULTS.md` | [research/report/cidds/PRIVACY_ALLOCATION_RESULTS.md](../../studies/03_workload_privacy_allocation/results/PRIVACY_ALLOCATION_RESULTS.md) |
| `research/PRIVACY_ALLOCATION_REVIEW.md` | [research/docs/reviews/PRIVACY_ALLOCATION_REVIEW.md](../../studies/03_workload_privacy_allocation/reviews/PRIVACY_ALLOCATION_REVIEW.md) |
| `research/REPRESENTATION_RESULTS.md` | [research/report/cidds/REPRESENTATION_RESULTS.md](../../studies/01_generator_summary_hybrid/results/REPRESENTATION_RESULTS.md) |
| `research/REPRODUCIBILITY.md` | [research/docs/reproducibility/REPRODUCIBILITY.md](../reproducibility/REPRODUCIBILITY.md) |
| `research/REPRODUCTION.md` | [research/docs/methods/REPRODUCTION.md](../../studies/01_generator_summary_hybrid/methods/REPRODUCTION.md) |
| `research/TON_WORKLOAD.md` | [research/docs/protocols/TON_WORKLOAD.md](../../studies/05_ton_iot_private_pgm/protocols/TON_WORKLOAD.md) |
| `research/VALIDATION_RESULTS.md` | [research/report/cidds/VALIDATION_RESULTS.md](../../studies/01_generator_summary_hybrid/results/VALIDATION_RESULTS.md) |
| `research/WORKLOAD.md` | [research/docs/protocols/WORKLOAD.md](../../studies/01_generator_summary_hybrid/protocols/WORKLOAD.md) |
| `research/consistency_analysis.py` | [research/report/consistency_analysis.py](../../report/consistency_analysis.py) |
| `research/count_runner_smoke.py` | [research/tools/count_runner_smoke.py](../../tools/count_runner_smoke.py) |
| `research/generator_smoke.py` | [research/tools/generator_smoke.py](../../tools/generator_smoke.py) |
| `research/package_candidates.py` | [research/tools/package_candidates.py](../../tools/package_candidates.py) |
| `research/pgm_feasibility_config.json` | [research/tools/pgm_feasibility_config.json](../../tools/pgm_feasibility_config.json) |
| `research/pgm_smoke.py` | [research/tools/pgm_smoke.py](../../tools/pgm_smoke.py) |
| `research/smoke.py` | [research/tools/smoke.py](../../tools/smoke.py) |

## Verification and Git status

[Reorganization audit](../reproducibility/FILE_REORGANIZATION.md) records the
preservation, link/import and synthetic checks. No real query was rescored,
no model retrained and no experiment reselected. The team project, upstream
submodule, Git HEAD and index remain unchanged. No staging/commit/push occurs
as part of this organization. Old review archives are historical snapshots;
use the regenerated package identified in the audit and packaging guide.
