# Learned reliability scores and family transfer

Read [the initial learned-score comparison](development.md), then the
[frozen rule on unused families](family_transfer.md). The second check freezes
the existing model and per-query thresholds rather than refitting them.

| Purpose | Stable files |
| --- | --- |
| First methods/results | [protocol](../../RELIABILITY_SCORE_PROTOCOL.md), [report](../../RELIABILITY_SCORE_RESULTS.md) |
| Family-transfer methods/results | [protocol](../../RELIABILITY_UNSEEN_PROTOCOL.md), [report](../../RELIABILITY_UNSEEN_RESULTS.md) |
| Pure score/offline fit | [reliability_score.py](../../../src/guardtel/reliability_score.py), [reliability_fit.py](../../../src/guardtel/reliability_fit.py) |
| Public configurations | [score settings](../../../configs/evaluation/reliability_score_v1.json), [transfer settings](../../../configs/evaluation/reliability_unseen_v1/study.json) |
| Public evidence | [initial summary](../../results/reliability_score_v1/summary.json), [transfer summary](../../results/reliability_unseen_v1/summary.json) |
| Checks | [score tests](../../../tests/test_reliability_score.py), [transfer tests](../../../tests/test_unseen_development.py) |

The initial matched validation comparison has25 versus28 serious errors at99
answers. The subsequent family check produces94 within-tolerance answers versus82
for consensus, with22 serious errors each. These improvements are workload-specific:
the later [value-feature study](../05_value_features/README.md) records a fresh mix
where consensus has the better overall operating point. Preserve all outcomes.
