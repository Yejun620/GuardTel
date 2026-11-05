# Studies: browse by research question

Each numbered folder contains the documents for one experiment family. Start
with its README for the question, conclusion, reading order and links to the
associated code, tests, configs and frozen records. Within a study, documents
are grouped by purpose (`methods/`, `protocols/`, `results/`, `reviews/`, `data/`).

| Study | What was tested | Outcome | Start |
| --- | --- | --- | --- |
| 01 · Generator + summaries | Does hybrid retention improve conditional COUNT/SUM utility? | No demonstrated hybrid advantage | [Study guide](01_generator_summary_hybrid/README.md) |
| 02 · Consistency | Do public constraints improve a signed private release? | Sequential constraints strongly improved elementary clamping | [Study guide](02_consistency_postprocessing/README.md) |
| 03 · Privacy allocation | Do fixed public-workload heuristics beat full-grid allocation? | Tested heuristics did not beat corrected flat | [Study guide](03_workload_privacy_allocation/README.md) |
| 04 · Hierarchy | Is the adapted hierarchy a better size/utility tradeoff? | Smaller, less accurate than corrected flat | [Study guide](04_hierarchical_baseline/README.md) |
| 05 · ToN-IoT / Private-PGM | How do actual marginal PGM, flat and generators compare? | Fixed flat/PGM choices evaluated on completed amended final | [Study guide](05_ton_iot_private_pgm/README.md) |

## Keep the comparison boundaries

Studies01–04 concern CIDDS. Studies02–04 use different record blocks; do not
combine their errors into one controlled leaderboard. Study05 is count-only
NF-ToN-IoT with a different workload/domain and a disclosed recovery amendment.
The team’s GuardTel Answer/Abstain gate remains separate. All described final
sets are spent; these guides do not authorize rerunning or retuning them.

Shared background, prior art, tools and reproducibility remain outside these
folders. Frozen source/config/report/plan paths and raw local run artifacts are
preserved, and study guides link to them without duplicates or symlinks.

[Executive summary](../report/EXECUTIVE_SUMMARY.md) · [Research index](../README.md)
· [Directory and move guide](../FILE_STRUCTURE.md)
