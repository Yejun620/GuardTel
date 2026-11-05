# Telemetry retention research

Browse the [five studies](studies/README.md) by research question. Each study
README explains what was tested, which files to read, the main finding and the
associated code/frozen records. [FILE_STRUCTURE.md](FILE_STRUCTURE.md) gives the
full tree and move table; [HANDOFF.md](HANDOFF.md) records continuation state.

## Study groups

| Topic | What was tested | Folder |
| --- | --- | --- |
| 01 · Generator + summaries | Whether a generator/summary hybrid improves conditional COUNT/SUM utility | [01_generator_summary_hybrid](studies/01_generator_summary_hybrid/README.md) |
| 02 · Consistency | Whether public mass and sum constraints improve noisy releases | [02_consistency_postprocessing](studies/02_consistency_postprocessing/README.md) |
| 03 · Privacy allocation | Whether public-workload budget heuristics beat corrected full-grid | [03_workload_privacy_allocation](studies/03_workload_privacy_allocation/README.md) |
| 04 · Hierarchy | Whether the adapted hierarchy improves the size/utility tradeoff | [04_hierarchical_baseline](studies/04_hierarchical_baseline/README.md) |
| 05 · ToN-IoT / Private-PGM | Actual marginal PGM, flat and generator comparison on another dataset | [05_ton_iot_private_pgm](studies/05_ton_iot_private_pgm/README.md) |

Within each study, related method notes, protocols, results and reviews live
together. Study05 also contains its dataset/loader notes. Frozen code/configs,
reports and metadata retain their canonical paths; each study links them.

## Current and cross-study results

- [Executive summary](report/EXECUTIVE_SUMMARY.md) — findings and limitations.
- [Completed ToN-IoT final](COUNT_RECOVERY_RESULTS.md) —220 terminal final outcomes:200 successful,20 cap-infeasible. Explicit recovery reused158 outputs and executed only62 absent jobs; no tuning or reselection.
- [CIDDS consolidated report](report/REPORT.md) — studies01–04, with different archive blocks kept separate.

## Shared resources

| Location | Contents |
| --- | --- |
| [docs/background/](docs/background/) | Original context and project proposal |
| [docs/reproducibility/](docs/reproducibility/) | Environment, packaging, migration and organization audits |
| [docs/history/](docs/history/) | Earlier progress and purpose-first directory guides |
| [literature/](literature/) | Prior-art/novelty reviews shared across studies |
| [tools/](tools/) | Verification, synthetic checks and safe Git packaging |
| [report/](report/) | Consolidated reports, bound exporters, figures and provenance |
| [protocols/](protocols/) and [frozen/](frozen/) | Immutable historical plan/digest/amendment metadata |
| [workloads/](workloads/) | Public query definitions and compiled membership sets |
| `runs/` | Ignored local data, models, answers and sealed run artifacts; excluded from Git |

All scored final sets remain closed. No real-data evaluation was rerun for this
organization. The team GuardTel gate and its files remain separate.

## Verification and packaging

From GuardTel root using the documented research environment:

```bash
python -m research.tools.smoke --runtime-imports
python -m research.tools.package_candidates --out /tmp/NEW_REVIEW_DIRECTORY
```

See [reproducibility](docs/reproducibility/REPRODUCIBILITY.md) and the
[topic-organization audit](docs/reproducibility/TOPIC_ORGANIZATION.md).
Legacy utility module names remain supported. The research is saved in ten local
commits on `codex/bilol-query-workload`; see [commit history](docs/reproducibility/GIT_COMMITS.md).
Raw run artifacts stay local/ignored. No remote push or PR was performed.
