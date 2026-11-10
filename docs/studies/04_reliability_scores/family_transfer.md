# Frozen per-query rule: unused-family outcome

Historical study-completion record; its statements describe that study’s completion.
Use the [study index](../README.md) for the current topic layout.

The unchanged reliability-score model and calibration-derived thresholds were
tested once on180 new public development queries. All three predicate-field
families are absent from the earlier development and final catalogues. New
features and decisions were sealed before opening the reference or computing
new truth. No score fitting or threshold adjustment occurred.

[Full results](../../RELIABILITY_UNSEEN_RESULTS.md),
[protocol](../../RELIABILITY_UNSEEN_PROTOCOL.md),
[aggregate evidence](../../results/reliability_unseen_v1/summary.json), and [verification](../../results/reliability_unseen_v1/verification.json).

## Result in simple terms

| Fixed per-query rule | Answers | Serious errors | Within tolerance | Error rate |
| --- | ---: | ---: | ---: | ---: |
| Existing consensus | 104/180 | 22 | 82 | 21.2% |
| Frozen reliability score | 116/180 | 22 | 94 | 19.0% |

The candidate supplies12 more answers within tolerance while keeping the same
total number of serious errors. Coverage rises57.8%→64.4%. It passes the
prespecified descriptive criterion: at least50% coverage, at least consensus
coverage, and lower answered serious-error rate. These are aggregate totals;
the candidate also removes/replaces earlier answers, so the finding does not
mean that every newly answered query is correct.

At exactly matched coverage and aggregate composition, a separate score-ranking
diagnostic gives21 serious errors versus22, both at104 answers. This modest
ranking improvement is distinct from the116-answer per-query operating point.
No partial cutoff ties affect that matched comparison.

## Where the improvement and tradeoffs occur

COUNT serious errors fall11→7, with answers58→54. SUM serious errors fall10→8,
with answers45→44. Their answered-set MAEs fall1,188.52→956.16 flows and
8.47million→6.36million bytes respectively. These are different answered sets,
so the reductions are not fixed-query estimator corrections.

MEAN answers rise1→18, with serious errors1→7. That yields11 within-tolerance
MEAN answers versus0, but7/18 candidate MEAN answers are still serious errors.
The single consensus MEAN answer has undefined truth, so its MAE is unavailable;
there is no comparable baseline MEAN MAE. Candidate MEAN MAE is171,512ms among
answered queries with defined truth.

The IN_PKTS+PROTOCOL family has more serious errors,5→8, as answers rise35→42.
The two other families have fewer serious errors. Improvement is not uniform
across families or aggregates; report these tradeoffs alongside the overall result.

## Evidence and limits

These are the only three previously unused field combinations remaining under
the existing up-to-three-predicate interface. The workload contains one arity2
family and two arity3 families, with no arity1 queries. Twenty conjunctions per
family are shared across COUNT/SUM/MEAN. The new identities were selected from
public constants only, not record values or outcomes. Correlated queries and
this restricted mix do not establish statistical significance or broad transfer.

The same20k pilot records were used for model training and this offline oracle;
this is family transfer on the same data/model, not an independent-record test
or a new final. Five new sampling seeds provide fresh samples from one primary
checkpoint; auxiliary outputs remain saved seed43/44 CSVs. There is no privacy,
calibrated-probability or formal risk guarantee.

All142 software tests ran:141 passed and one opt-in test was skipped. The8 new
tests use invented records/parameters and check public construction, scope/hash
guards, exact per-query decisions, matched quotas, raw-read ordering and attempt
refusal. All5,454 pre-existing protected files retain their hashes. New source,
decision and result seals passed; private run files are0600 under a0700 directory.
The standalone submission verifier also passes unchanged.

## Current decision

Keep this frozen rule as a promising development candidate. The current API,
completed final, original research report and verified submission archive remain
unchanged. Nothing was pushed or promoted. Preserve this completed check without
retuning or repeating it. A useful next engineering step is an opt-in API wrapper
for this exact rule and a new resource comparison, using synthetic-only request
features and preserving the original API as the default. That integration would
not add final accuracy evidence or authorize another final evaluation.
