# The completed frozen96-query final

The final completed once after its committed freeze. Consensus answers51/96
queries with20 serious errors, compared with frozen v1's54 answers/23 errors.
It filters three serious COUNT errors without losing a within-tolerance answer,
but numerical accuracy does not improve uniformly and residual risk remains high.

Read the [frozen protocol](../../GUARDTEL_FINAL_PROTOCOL.md),
[final report](../../GUARDTEL_FINAL_RESULTS.md), and
[completion ledger](../../results/guardtel_final_v1/completion.json).

| Purpose | Stable files |
| --- | --- |
| Freeze and aggregate evidence | [freeze](../../results/guardtel_final_v1/freeze.json), [summary](../../results/guardtel_final_v1/summary.json) |
| Exact declared settings | [guardtel_final_v1.json](../../../configs/evaluation/guardtel_final_v1.json) |
| Protection/controller | [run_guardtel_final.py](../../../scripts/run_guardtel_final.py) |
| Invented-data lifecycle checks | [test_guardtel_final.py](../../../tests/test_guardtel_final.py) |
| Consolidated original study write-up | [research report](../../GUARDTEL_RESEARCH_REPORT.md) |

**The final is spent and closed.** The creation-time catalogue annotation remains
immutable; the completion ledger is authoritative. Do not run the controller to
regenerate or tune results. Subsequent studies use separate development queries
and preserve all final files, hashes and guards.
