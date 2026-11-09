# Reliability-score development results v1

**Adaptive development experiment. The completed96-query final was not accessed or rerun.**

Three fixed regularized logistic scores were fitted on calibration labels only. A pooled score was a prespecified ablation. All validation scores, quotas and answer sets were sealed before validation label values were parsed. No new synthetic samples or generator training were needed; all point estimates remain unchanged.

At the primary matched-coverage validation comparison, the aggregate-specific score makes **25 serious errors versus 28** for frozen consensus, at exactly **99/180 answers** and the same COUNT/SUM/MEAN composition. Difference (candidate minus consensus): **-3** serious errors. This is a descriptive result on previously inspected development queries, not new final evidence.

## Primary matched coverage

| Role | Ranking / rule | Answered /180 | Serious | Serious-error rate | Within tolerance |
| --- | --- | ---: | ---: | ---: | ---: |
| calibration | per_aggregate | 94/180 | 18 | 19.1% | 76 |
| calibration | pooled | 94/180 | 19 | 20.2% | 75 |
| calibration | support_only | 94/180 | 42 | 44.7% | 52 |
| calibration | variance_only | 94/180 | 23 | 24.5% | 71 |
| calibration | consensus_priority | 94/180 | 20 | 21.3% | 74 |
| calibration | exact_consensus | 94/180 | 20 | 21.3% | 74 |
| validation | per_aggregate | 99/180 | 25 | 25.3% | 74 |
| validation | pooled | 99/180 | 25 | 25.3% | 74 |
| validation | support_only | 99/180 | 39 | 39.4% | 60 |
| validation | variance_only | 99/180 | 30 | 30.3% | 69 |
| validation | consensus_priority | 99/180 | 28 | 28.3% | 71 |
| validation | exact_consensus | 99/180 | 28 | 28.3% | 71 |

Calibration is in-sample. Learned scores may replace consensus-abstained answers. Quotas are determined using synthetic features only. Support/variance and consensus-priority ranks are comparator diagnostics; the exact-consensus row is the original fixed decision set.

## Validation by aggregate at identical quotas

| Aggregate | Answers each | Consensus serious | Score serious | Consensus MAE | Score MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| count | 45 | 12 | 11 | 310.2994791666667 | 215.50538194444445 |
| sum | 46 | 12 | 10 | 9307685.179008152 | 6403476.316066576 |
| mean | 8 | 4 | 4 | 170737.40149181322 | 514700.38664087007 |

COUNT MAE is in flows, SUM in bytes and MEAN in milliseconds; they are not pooled. The original serious-error definition is stabilized relative error>0.5 with floor1, including answered undefined truths. Undefined estimates remain in coverage denominators and always abstain.

## Prespecified secondary coverage points

| Requested per-aggregate coverage | Actual answers | Quota limited | Method | Serious | Rate |
| --- | ---: | --- | --- | ---: | ---: |
| 25.0% | 45 | False | per_aggregate | 10 | 22.2% |
| 25.0% | 45 | False | pooled | 9 | 20.0% |
| 25.0% | 45 | False | support_only | 20 | 44.4% |
| 25.0% | 45 | False | variance_only | 15 | 33.3% |
| 25.0% | 45 | False | consensus_priority | 14 | 31.1% |
| 50.0% | 81 | True | per_aggregate | 22 | 27.2% |
| 50.0% | 81 | True | pooled | 24 | 29.6% |
| 50.0% | 81 | True | support_only | 41 | 50.6% |
| 50.0% | 81 | True | variance_only | 27 | 33.3% |
| 50.0% | 81 | True | consensus_priority | 24 | 29.6% |
| 75.0% | 111 | True | per_aggregate | 34 | 30.6% |
| 75.0% | 111 | True | pooled | 35 | 31.5% |
| 75.0% | 111 | True | support_only | 50 | 45.0% |
| 75.0% | 111 | True | variance_only | 39 | 35.1% |
| 75.0% | 111 | True | consensus_priority | 36 | 32.4% |

## Frozen single-query thresholds

Thresholds target50% calibration coverage separately per aggregate; all cutoff ties are included. They do not impose validation quotas, so achieved validation coverage can differ. This separate operating point must not be presented as the matched-coverage result.

| Role | Model | Answers /180 | Serious | Rate |
| --- | --- | ---: | ---: | ---: |
| calibration | per_aggregate | 98/180 | 22 | 22.4% |
| calibration | pooled | 90/180 | 16 | 17.8% |
| validation | per_aggregate | 92/180 | 25 | 27.2% |
| validation | pooled | 84/180 | 24 | 28.6% |

## Fit and tie diagnostics

| Model | Component | Defined calibration queries | Serious labels | Final gradient L2 |
| --- | --- | ---: | ---: | ---: |
| per_aggregate | count | 60 | 23 | 3.78425e-16 |
| per_aggregate | sum | 60 | 28 | 4.12819e-16 |
| per_aggregate | mean | 30 | 9 | 6.45255e-16 |
| pooled | pooled | 150 | 60 | 3.39026e-16 |

Boundary tie-group sizes for the primary validation comparison:

```json
{
  "per_aggregate": {
    "count": 7,
    "sum": 1,
    "mean": 1
  },
  "pooled": {
    "count": 7,
    "sum": 1,
    "mean": 1
  },
  "support_only": {
    "count": 40,
    "sum": 37,
    "mean": 1
  },
  "variance_only": {
    "count": 1,
    "sum": 1,
    "mean": 1
  },
  "consensus_priority": {
    "count": 1,
    "sum": 1,
    "mean": 1
  }
}
```

Equal feature scores are ordered by canonical public query definition, never by labels. Large tied groups, especially shared zeros, make exact-quota findings dependent on this arbitrary declared ordering. Query IDs are not predictive inputs. Fitted coefficient tables, scaling values, thresholds, native errors and every reported comparison are in [summary.json](results/reliability_score_v1/summary.json).

## Interpretation and limits

Both workloads were already inspected before this new experiment. Fitting used only calibration labels, but the broader feature/design choices are adaptive. Shared records, model family and correlated queries prevent treating query counts as independent replications. No confidence interval, probability calibration, risk guarantee, privacy guarantee or improvement on a new final is claimed.
There are only60 calibration queries per aggregate, with fewer defined MEAN estimates. Separate models can overfit; pooled and simple-feature comparators are reported without selecting a winner after validation. These scores cannot distinguish queries with identical input features, nor create information about a group absent from all synthetic outputs. Formal risk calibration would require additional design and assumptions.
This implementation is an offline development candidate with a synthetic-only score/decision function. It has not been added to the HTTP API, promoted, resource-benchmarked or included in the completed submission archive. The current API, final results, research report and archive remain unchanged. No final-specific metric was used by this runner.

## Provenance and stopping

Frozen source revision: `7d7a0afae96ec2fca456e5bdb8b36667b54c9dd1`. Decision seal SHA256: `d5a15dee9621242908c74fbfb7e49ed5a1a8740905c4f17d545d71324ff2cd71`. The new plan binds source and sealed development input identities; a truth/raw/final-denying worker creates decisions before scoring. Public exports contain aggregate evidence and learned parameters only; per-query scores/labels remain ignored.

Run once after committing the fixed protocol and implementation:

```bash
python3 -B -S scripts/run_reliability_experiment.py
```

The permanent attempt marker and existing outputs now forbid repeating this run. Read the aggregate record to inspect the completed comparison. Preserve a negative outcome without retuning. Any subsequent experiment needs a separate development protocol; the completed final stays closed.

Methods: [protocol](RELIABILITY_SCORE_PROTOCOL.md).
