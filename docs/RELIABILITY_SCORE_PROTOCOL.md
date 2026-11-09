# Reliability-score development experiment v1

This new experiment is authorized on the personal calibration branch. It leaves
the completed final, existing development results, API and submission unchanged.
The earlier instruction against further threshold searching is superseded only
for this separately versioned development experiment. No final evaluation,
promotion, new sampling, generator training or remote action is authorized here.

## Question and fixed design

Can a small supervised score rank unreliable estimates better than the fixed
saved-output consensus at the same number of answers, including the same number
of COUNT, SUM and MEAN answers?

Use the existing 180 calibration and 180 validation identities and their sealed
primary features and saved seed43/44 support counts. Both sets have previously
been inspected; this is adaptive development, not an untouched test. Parse no
final definitions, labels or per-query final outputs. No raw records are needed.

The primary candidate is three separate L2-regularized logistic scores, one for
each aggregate. A pooled score is a prespecified ablation. There is no search
over features, hyperparameters, thresholds or candidate seeds after scoring.
The JSON config fixes penalty0.1, 2,000 full-batch gradient steps and learning
rate0.2. Fit only primary-defined calibration estimates. The target is serious
error: absolute error/max(abs(truth),1)>0.5, or an answered undefined truth.
Raw truth and support are available only to the offline fitter/evaluator.

## Synthetic serving features

The strict primary and auxiliary schemas remain unchanged. The score uses:

1. log1p(primary total support);
2. log1p(primary minimum batch support);
3. log1p(relative sampling SE), with missing imputed to0;
4. sampling-SE-missing indicator;
5. primary-zero-support indicator;
6. log1p(minimum auxiliary support);
7. log1p(maximum auxiliary support);
8. range of log1p support across three outputs after normalizing primary support
   from20,480 to20,000 sampled rows;
9. primary-zero/any-auxiliary-positive indicator;
10. number of predicates.

Each model uses its own calibration means and population SDs (constant columns
use scale1), an intercept, unweighted mean logistic loss and L2 penalty on slopes
only. Parameters start at0. No query ID, field name, predicate value, estimate
magnitude, raw support or label is a predictive feature. IDs only join records;
canonical public query definitions break ranking ties, without labels.
Scores are empirical rankings, not calibrated error probabilities or bounds.

## Decisions sealed before validation labels

Fit on calibration labels, freeze the parameters, then run a separate guarded
scoring process that cannot open any `*_truth.json`, raw records, final paths,
or existing metric reports. That process loads only approved public development
definitions, synthetic features, the new config and frozen parameters. It
computes all comparison sets before validation label values are parsed.

Primary comparison: on each role, take the fixed consensus's actual accepted
counts separately for COUNT/SUM/MEAN as quotas. Rank all primary-defined estimates
using each learned score; answer exactly those quotas. Compare against the exact
consensus set, support-only and variance-only quota rankings. This holds overall
coverage and aggregate composition equal. It allows replacing consensus-abstained
answers, and is a batch ranking diagnostic, not a deployable single-query gate.
The main result is per-aggregate score versus consensus on validation at these
quotas, irrespective of which candidate looks best.

Secondary curves: take ceil(target*60) per aggregate at25%,50%,75%, capped by the
number of defined estimates. Compare learned, support, variance and consensus-
priority rankings. Consensus priority sorts accepted first, then lower relative
SE, then greater minimum support, then canonical definition. Report all points
and any quota limitation. Native-unit MAEs remain separate by aggregate.

A separate deployable-style operating point sets each learned model's per-
aggregate threshold to its kth calibration score at50% requested coverage,
capped by defined estimates. Include all boundary ties and report the achieved
coverage on both roles; do not claim exact matched coverage for these thresholds.
Thresholds use calibration scores only, never validation labels or quotas.
Undefined estimates always abstain. Do not change any point estimate.

## Reporting, preservation and stopping

Freeze protocol/config/code in a local commit before the actual run. Hash-bind
source and input identities in its plan. Refuse existing outputs/attempt marker.
Seal parameters, config, all scores, decisions and quotas before validation label
access. Keep per-query artifacts and labels ignored; publish aggregate results,
hashes, fitted coefficient tables and limitations. Verify old baseline metrics
and all old protected file hashes. Software tests use invented records only.

Report wins, losses, fixed-threshold coverage, per-aggregate errors, tied score
groups, sample counts and optimizer residuals. Training results are in-sample.
Validation families differ from calibration but share data/model and have already
been inspected. No independence, significance, formal risk, DP or generalization
claim follows. These features may be identical for true zeros and shared model
omissions; a supervised score cannot recover absent information.

Run this fixed comparison once. Preserve a negative result without retuning.
The completed96-query final remains closed, and the verified submission and
current serving bundle stay unchanged. New final evidence would need separately
frozen unused queries and explicit authorization.

Software checks (invented inputs only):

```bash
python3 -B -S -m unittest discover -s tests -p test_reliability_score.py -v
```

This includes a complete invented180/180 catalogue lifecycle with a real guarded
child worker, matched-quota assertions and validation-label access checked after
the decision seal. It never substitutes actual final definitions or records.
