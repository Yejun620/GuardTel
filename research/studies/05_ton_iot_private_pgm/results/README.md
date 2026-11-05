# NF-ToN-IoT count-study records

Read [the completed recovered-final report](../../../COUNT_RECOVERY_RESULTS.md) first.
All220 final jobs are terminal (200 successful,20 cap-infeasible). The fixed
validation choices were preserved, and no originally started job reran.

| Record | Purpose |
| --- | --- |
| [COUNT_RECOVERY_RESULTS.md](../../../COUNT_RECOVERY_RESULTS.md) | Current final results, all44 comparators, selected seeds/strata/timing and figures |
| [COUNT_RECOVERY_PROTOCOL.md](../../../COUNT_RECOVERY_PROTOCOL.md) | Explicit recovery amendment; its bytes and original path are sealed |
| [COUNT_RESULTS.md](../../../COUNT_RESULTS.md) | Original interrupted-final inventory; historical |
| [COUNT_CLOSEOUT.md](../../../COUNT_CLOSEOUT.md) | Earlier reporting-only validation closeout; historical |
| [COUNT_FREEZE_REVIEW.md](../../../COUNT_FREEZE_REVIEW.md) | Immutable pre-execution review |
| [COUNT_FREEZE.md](../protocols/COUNT_FREEZE.md) | Original freeze-stage description; historical |
| [COUNT_RUNNER.md](../protocols/COUNT_RUNNER.md) | Runner state machine and documented recovery exception |
| [PGM_NEXT_PROTOCOL.md](../protocols/PGM_NEXT_PROTOCOL.md) | Original real-data comparison design, with current status |
| [TON_WORKLOAD.md](../protocols/TON_WORKLOAD.md) | Public workload construction and family splits |

The first five records stay at their original package-root locations because
existing seals/manifests bind their exact paths and bytes. This index gives
them a common browsing location without duplicate or rewritten results.

Figures remain in [ton_count_recovery_figures/](../../../report/ton_count_recovery_figures)
(current final) and [ton_count_figures/](../../../report/ton_count_figures) (historical
validation/interruption). The bound figure builders and manifests retain their
original locations. [Directory guide](../../../FILE_STRUCTURE.md).
