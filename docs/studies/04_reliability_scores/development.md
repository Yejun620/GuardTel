# Reliability-score experiment: outcome and verification

Historical study-completion record; its statements describe that study’s completion.
Use the [study index](../README.md) for the current topic layout.

The separately frozen development experiment completed once on the personal
branch. [Full result](../../RELIABILITY_SCORE_RESULTS.md),
[fixed protocol](../../RELIABILITY_SCORE_PROTOCOL.md),
[aggregate results and parameters](../../results/reliability_score_v1/summary.json), and
[verification record](../../results/reliability_score_v1/verification.json).

## What improved

At exactly99/180 validation answers, including45 COUNT,46 SUM and8 MEAN answers,
the aggregate-specific reliability score has25 serious errors versus28 for
the fixed consensus. That is25.3% versus28.3%, with74 versus71 within-tolerance
answers. The comparison has the same overall coverage and aggregate composition;
every point estimate is unchanged.

COUNT serious errors fall12→11, SUM12→10, and MEAN remains4. COUNT MAE falls
310.30→215.51 flows and SUM MAE9.31million→6.40million bytes. MEAN MAE worsens
170,737→514,700ms. This is a useful ranking improvement with a material limitation,
not uniformly better numerical accuracy. The pooled ablation also has25 serious
errors overall; this does not establish an advantage from fitting separate models.

## What has not been established

The primary comparison is a batch quota diagnostic. The deployable-style
aggregate-specific thresholds, frozen from calibration alone, answer92/180
validation queries with25 serious errors (27.2%), compared with consensus's
99/180 and28 (28.3%). They yield67 within-tolerance answers versus71. Their
different coverages prevent interpreting that operating point as a clear win.

Both catalogues were already inspected, and calibration results are in-sample.
There is no new final, significance claim, calibrated probability, formal risk
bound or privacy guarantee. No serving integration or default-policy promotion
was performed. No new synthetic samples or generator training were required.

## Cutoff ties: post hoc audit, without changing decisions

The aggregate-specific COUNT cutoff includes6 of7 equal-score queries;3 of those
7 are serious errors. Keeping all strictly better scores and choosing any6 of
this boundary group gives10–11 COUNT errors and24–25 total errors. The declared
canonical ordering gives25 total. Thus the observed advantage over28 consensus
errors survives reordering this exact boundary group. This is a combinatorial
description of existing scores and labels, not a confidence interval or a new
selection rule. The original decisions are unchanged. Pooled cutoff ties give
25 total under any order within those groups.

## Verification and next decision

All134 software tests ran:133 passed and one opt-in test was skipped. The12 new
tests use invented data, including a complete180/180 fit/seal/evaluate lifecycle
with a real child process that denies truth reads. Existing outputs/attempts
are refused before fitting; source/input bindings and result seals passed.
All5,433 pre-existing protected files retain their hashes, including the final
results, serving bundle and submission archive. Other branch refs are unchanged.
Nothing was pushed. The recorded experiment used Python3.13.1 with site packages
disabled; the full software suite also passed in the Python3.12.16 environment.

Keep this candidate as development evidence. Before a deployment decision,
freeze an operating rule and test it on unused development families, checking
both coverage and native error separately for each aggregate. Do not tune the
current result, update the completed final, or overwrite the verified submission.
Any new final evaluation requires a separate freeze and authorization.
