# Research files: topic-first structure

Updated November5,2026. Paths are relative to GuardTel. The primary grouping is
**research question/study**, with file purpose as a second level. Start with
[the study index](studies/README.md) or [the research index](README.md).

## Directory tree

```text
research/
├── README.md
├── FILE_STRUCTURE.md
├── HANDOFF.md
├── studies/
│   ├── README.md
│   ├── 01_generator_summary_hybrid/
│   │   ├── README.md             # Question, reading order, findings, code links
│   │   ├── methods/              # Reduced reproduction
│   │   ├── protocols/            # Workload and final freeze
│   │   ├── reviews/              # Initial reproduction audit
│   │   └── results/              # Pilot → attribution → hybrid → final
│   ├── 02_consistency_postprocessing/
│   │   ├── README.md
│   │   ├── protocols/
│   │   ├── reviews/
│   │   └── results/
│   ├── 03_workload_privacy_allocation/
│   │   ├── README.md
│   │   ├── protocols/
│   │   ├── reviews/
│   │   └── results/
│   ├── 04_hierarchical_baseline/
│   │   ├── README.md
│   │   ├── methods/
│   │   └── results/
│   └── 05_ton_iot_private_pgm/
│       ├── README.md
│       ├── data/                 # Source/schema and bounded loader
│       ├── methods/              # MBI, count and generator adapters
│       ├── protocols/            # Workload, runner and freeze descriptions
│       └── results/README.md     # Links to bound final/interruption records
├── docs/
│   ├── background/               # Original context and proposal
│   ├── reproducibility/          # Setup, packaging, migration and move audits
│   └── history/                  # Previous progress and layout guides
├── literature/                   # Shared prior art
├── tools/                        # Synthetic checks and packaging
├── report/
│   ├── EXECUTIVE_SUMMARY.md
│   ├── REPORT.md                 # CIDDS consolidation + ToN-IoT pointer
│   ├── figures/
│   ├── consistency_figures/
│   ├── ton_count_figures/
│   ├── ton_count_recovery_figures/
│   └── *.py                      # Bound figure builders and analysis utilities
├── protocols/                    # Public frozen CIDDS plans and hashes
├── frozen/                       # ToN-IoT freeze/amendment metadata
├── workloads/                    # Versioned public query definitions
├── runs/                         # Ignored local raw/model/oracle/run artifacts
├── *.py                          # Frozen experiment and library modules
├── *_config.json                 # Original runtime/default-path contracts
├── requirements-*.txt            # Separate pinned research environments
└── COUNT_*.md                    # Five bound ToN-IoT documents at stable paths
```

The team's `src/guardtel/`, root `configs/`, `docs/`, `artifacts/`, `tests/`
and `external/PrvTel/` were not reorganized. Shared prior art, tools and setup
stay outside the study folders; study-specific data documentation belongs with
its study. Public plans/figure payloads retain their existing paths and bytes.

## Which study to open

| Study | Read first | Main question |
| --- | --- | --- |
| 01 · Generator + summaries | [Guide](studies/01_generator_summary_hybrid/README.md) | Does hybrid retention improve COUNT/SUM answers? |
| 02 · Consistency | [Guide](studies/02_consistency_postprocessing/README.md) | Do public constraints improve existing noisy releases? |
| 03 · Privacy allocation | [Guide](studies/03_workload_privacy_allocation/README.md) | Do public-workload weighting heuristics beat full-grid? |
| 04 · Hierarchy | [Guide](studies/04_hierarchical_baseline/README.md) | Is a hierarchy a better size/utility tradeoff? |
| 05 · ToN-IoT / Private-PGM | [Guide](studies/05_ton_iot_private_pgm/README.md) | How do actual PGM, flat, generator and hybrids compare? |

Each guide gives an ordered reading list, the finding and limits, plus links to
code, tests, configs and frozen metadata. Study01 groups the earlier reproduction
and development controls that led to its hybrid experiment. Study05 includes
the original interruption, reporting-only closeout and explicit final recovery.
Studies01–04 use CIDDS; study05 uses count-only NF-ToN-IoT. Different record
blocks/estimands must not be pooled into one controlled leaderboard. Team GuardTel
is separate. All described final evaluations remain spent and closed.

## Stable-path exceptions

Frozen source/config/lock/report paths and exact bytes are bound by completed
experiments. Their files remain canonical at the original locations; topic
READMEs link them without copies, symlinks, modified wrappers or changed seals.

| Stable records | Topic |
| --- | --- |
| [COUNT_RECOVERY_RESULTS.md](COUNT_RECOVERY_RESULTS.md) | Study05 completed amended final |
| [COUNT_RECOVERY_PROTOCOL.md](COUNT_RECOVERY_PROTOCOL.md) | Study05 bound recovery amendment |
| [COUNT_RESULTS.md](COUNT_RESULTS.md), [COUNT_CLOSEOUT.md](COUNT_CLOSEOUT.md) | Study05 interruption/reporting-only history |
| [COUNT_FREEZE_REVIEW.md](COUNT_FREEZE_REVIEW.md) | Study05 immutable pre-execution review |
| Root experiment `.py`, `*_config.json`, `requirements-*.txt` | Relevant code/config/lock links appear in each study guide |
| `report/` exporters/figures/manifests, `protocols/`, `frozen/`, `workloads/` | Existing provenance-bound paths; linked from each study |
| `runs/` | Existing ignored artifacts; never force-add or silently rerun |

## Exact moves in this topic grouping

The32 documents below were moved from the previous purpose-first layout. Links
were rebased; only mutable Markdown navigation was edited. Original findings,
frozen records and runtime code remain unchanged.

| Previous path | Current path |
| --- | --- |
| `research/docs/data/DEVELOPMENT_LOADER.md` | [research/studies/05_ton_iot_private_pgm/data/DEVELOPMENT_LOADER.md](studies/05_ton_iot_private_pgm/data/DEVELOPMENT_LOADER.md) |
| `research/docs/data/NF_TON_IOT_DATA.md` | [research/studies/05_ton_iot_private_pgm/data/NF_TON_IOT_DATA.md](studies/05_ton_iot_private_pgm/data/NF_TON_IOT_DATA.md) |
| `research/docs/methods/COUNT_ADAPTERS.md` | [research/studies/05_ton_iot_private_pgm/methods/COUNT_ADAPTERS.md](studies/05_ton_iot_private_pgm/methods/COUNT_ADAPTERS.md) |
| `research/docs/methods/GENERATOR_ADAPTERS.md` | [research/studies/05_ton_iot_private_pgm/methods/GENERATOR_ADAPTERS.md](studies/05_ton_iot_private_pgm/methods/GENERATOR_ADAPTERS.md) |
| `research/docs/methods/HIERARCHICAL_METHOD.md` | [research/studies/04_hierarchical_baseline/methods/HIERARCHICAL_METHOD.md](studies/04_hierarchical_baseline/methods/HIERARCHICAL_METHOD.md) |
| `research/docs/methods/PGM_FEASIBILITY.md` | [research/studies/05_ton_iot_private_pgm/methods/PGM_FEASIBILITY.md](studies/05_ton_iot_private_pgm/methods/PGM_FEASIBILITY.md) |
| `research/docs/methods/REPRODUCTION.md` | [research/studies/01_generator_summary_hybrid/methods/REPRODUCTION.md](studies/01_generator_summary_hybrid/methods/REPRODUCTION.md) |
| `research/docs/protocols/CONSISTENCY_PROTOCOL.md` | [research/studies/02_consistency_postprocessing/protocols/CONSISTENCY_PROTOCOL.md](studies/02_consistency_postprocessing/protocols/CONSISTENCY_PROTOCOL.md) |
| `research/docs/protocols/COUNT_FREEZE.md` | [research/studies/05_ton_iot_private_pgm/protocols/COUNT_FREEZE.md](studies/05_ton_iot_private_pgm/protocols/COUNT_FREEZE.md) |
| `research/docs/protocols/COUNT_RUNNER.md` | [research/studies/05_ton_iot_private_pgm/protocols/COUNT_RUNNER.md](studies/05_ton_iot_private_pgm/protocols/COUNT_RUNNER.md) |
| `research/docs/protocols/FINAL_FREEZE.md` | [research/studies/01_generator_summary_hybrid/protocols/FINAL_FREEZE.md](studies/01_generator_summary_hybrid/protocols/FINAL_FREEZE.md) |
| `research/docs/protocols/PGM_NEXT_PROTOCOL.md` | [research/studies/05_ton_iot_private_pgm/protocols/PGM_NEXT_PROTOCOL.md](studies/05_ton_iot_private_pgm/protocols/PGM_NEXT_PROTOCOL.md) |
| `research/docs/protocols/PRIVACY_ALLOCATION_PROTOCOL.md` | [research/studies/03_workload_privacy_allocation/protocols/PRIVACY_ALLOCATION_PROTOCOL.md](studies/03_workload_privacy_allocation/protocols/PRIVACY_ALLOCATION_PROTOCOL.md) |
| `research/docs/protocols/TON_WORKLOAD.md` | [research/studies/05_ton_iot_private_pgm/protocols/TON_WORKLOAD.md](studies/05_ton_iot_private_pgm/protocols/TON_WORKLOAD.md) |
| `research/docs/protocols/WORKLOAD.md` | [research/studies/01_generator_summary_hybrid/protocols/WORKLOAD.md](studies/01_generator_summary_hybrid/protocols/WORKLOAD.md) |
| `research/docs/reviews/AUDIT.md` | [research/studies/01_generator_summary_hybrid/reviews/AUDIT.md](studies/01_generator_summary_hybrid/reviews/AUDIT.md) |
| `research/docs/reviews/CONSISTENCY_REVIEW.md` | [research/studies/02_consistency_postprocessing/reviews/CONSISTENCY_REVIEW.md](studies/02_consistency_postprocessing/reviews/CONSISTENCY_REVIEW.md) |
| `research/docs/reviews/PRIVACY_ALLOCATION_REVIEW.md` | [research/studies/03_workload_privacy_allocation/reviews/PRIVACY_ALLOCATION_REVIEW.md](studies/03_workload_privacy_allocation/reviews/PRIVACY_ALLOCATION_REVIEW.md) |
| `research/report/HYBRID_REPORT_2026-11-04.md` | [research/studies/01_generator_summary_hybrid/results/HYBRID_REPORT_2026-11-04.md](studies/01_generator_summary_hybrid/results/HYBRID_REPORT_2026-11-04.md) |
| `research/report/cidds/ATTRIBUTION.md` | [research/studies/01_generator_summary_hybrid/results/ATTRIBUTION.md](studies/01_generator_summary_hybrid/results/ATTRIBUTION.md) |
| `research/report/cidds/CONSISTENCY_RESULTS.md` | [research/studies/02_consistency_postprocessing/results/CONSISTENCY_RESULTS.md](studies/02_consistency_postprocessing/results/CONSISTENCY_RESULTS.md) |
| `research/report/cidds/FINAL_RESULTS.md` | [research/studies/01_generator_summary_hybrid/results/FINAL_RESULTS.md](studies/01_generator_summary_hybrid/results/FINAL_RESULTS.md) |
| `research/report/cidds/FOUR_FIELD_RESULTS.md` | [research/studies/01_generator_summary_hybrid/results/FOUR_FIELD_RESULTS.md](studies/01_generator_summary_hybrid/results/FOUR_FIELD_RESULTS.md) |
| `research/report/cidds/HIERARCHICAL_RESULTS.md` | [research/studies/04_hierarchical_baseline/results/HIERARCHICAL_RESULTS.md](studies/04_hierarchical_baseline/results/HIERARCHICAL_RESULTS.md) |
| `research/report/cidds/HYBRID_RESULTS.md` | [research/studies/01_generator_summary_hybrid/results/HYBRID_RESULTS.md](studies/01_generator_summary_hybrid/results/HYBRID_RESULTS.md) |
| `research/report/cidds/HYBRID_V2_RESULTS.md` | [research/studies/01_generator_summary_hybrid/results/HYBRID_V2_RESULTS.md](studies/01_generator_summary_hybrid/results/HYBRID_V2_RESULTS.md) |
| `research/report/cidds/MARGINAL_RESULTS.md` | [research/studies/01_generator_summary_hybrid/results/MARGINAL_RESULTS.md](studies/01_generator_summary_hybrid/results/MARGINAL_RESULTS.md) |
| `research/report/cidds/PILOT_RESULTS.md` | [research/studies/01_generator_summary_hybrid/results/PILOT_RESULTS.md](studies/01_generator_summary_hybrid/results/PILOT_RESULTS.md) |
| `research/report/cidds/PRIVACY_ALLOCATION_RESULTS.md` | [research/studies/03_workload_privacy_allocation/results/PRIVACY_ALLOCATION_RESULTS.md](studies/03_workload_privacy_allocation/results/PRIVACY_ALLOCATION_RESULTS.md) |
| `research/report/cidds/REPRESENTATION_RESULTS.md` | [research/studies/01_generator_summary_hybrid/results/REPRESENTATION_RESULTS.md](studies/01_generator_summary_hybrid/results/REPRESENTATION_RESULTS.md) |
| `research/report/cidds/VALIDATION_RESULTS.md` | [research/studies/01_generator_summary_hybrid/results/VALIDATION_RESULTS.md](studies/01_generator_summary_hybrid/results/VALIDATION_RESULTS.md) |
| `research/report/ton_count/README.md` | [research/studies/05_ton_iot_private_pgm/results/README.md](studies/05_ton_iot_private_pgm/results/README.md) |

## Tools, history and verification

Preferred utility commands are unchanged:

```bash
python -m research.tools.smoke --runtime-imports
python -m research.tools.package_candidates --out /tmp/NEW_REVIEW_DIRECTORY
```

Older utility names remain supported. Use the documented separate research
environment; these are software checks, not permission to reopen scored real
experiments. [Topic-organization audit](docs/reproducibility/TOPIC_ORGANIZATION.md)
records preservation and checks. [Packaging](docs/reproducibility/PACKAGING.md)
identifies the current review export. No staging/commit/push is part of this task.

The previous [purpose-first directory guide](docs/history/FILE_STRUCTURE_BY_PURPOSE.md)
and [first move audit](docs/reproducibility/FILE_REORGANIZATION.md) are retained
as history; their dated paths are superseded by the mapping above.
