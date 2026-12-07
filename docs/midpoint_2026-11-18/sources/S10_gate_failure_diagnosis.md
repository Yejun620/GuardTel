# Gate development diagnosis and one bounded candidate

This analysis reads only published `retention_repair_2026-11-16/seed*/cpu/{model_table,table_only}_gate_offline_records.json` and matching frozen policies. It neither opens nor scores FINAL files, changes frozen code, changes old runs, or tunes on heldout results. Existing assessment results were already exposed, so subsequent comparisons are iterative DEVELOPMENT, not a fresh final test.

The reproduction script is `/tmp/guardtel-conservation-stage/scripts/analyze_gate_failures.py`; machine-readable results are `gate_failure_diagnosis.json` and `cross_seed_summary.json`. Each diagnostic input and serving module is hashed. Run with the project Python, `--repo /home/yjlee/CSE310-yejun --run /home/yjlee/CSE310-yejun/runs/retention_repair_2026-11-16 --out <new-json-path>`. Outputs are never overwritten.

## Existing model plus table Gate

| Seed | Heldout requests | Gate accepted / unsafe | Offline ORACLE: any defined safe candidate | Offline ORACLE: positive-support safe candidate | Unsafe source chosen when alternate safe |
|---|---:|---:|---:|---:|---:|
| 42 | 48 | 0 / 0 | 33 | 20 | 2 of 5 opportunities |
| 43 | 48 | 0 / 0 | 29 | 11 | 0 of 1 opportunities |
| 44 | 48 | 4 / 2 | 30 | 17 | 0 of 2 opportunities |

The ORACLE columns are **OFFLINE ONLY upper bounds** using unsafe labels. They cannot be implemented as a serving policy. The defined-candidate bound includes safe zero estimates from zero-support generated samples. The positive-support bound enforces the current Gate support rule and better represents the evidence available to that Gate. For example, seed44 offers 30 label-safe defined candidates but only17 label-safe positive-support candidates. Zero observed support does not establish true absence.

Across the three seed replays (the same48 queries, not144 independent queries), model plus table has48 safe positive-support opportunities:44 cutoff-abstained safe candidates,2 safe answers, and2 cases where ranking preferred an unsafe source and then abstained. Another52 query-seed cases have positive-support candidates but all such candidates unsafe;44 have no positive-support candidate. This separates source quality/availability from ranking and cutoff losses. Two positive-support candidates are both unsafe on15,16,16 heldout queries for seeds42,43,44 respectively. Additional all-unsafe cases have only one positive-support source.

Fixed source baselines answer48/48, with unsafe counts19/21/21 for model and17/19/18 for table (seeds42/43/44). Calibrating each existing source risk score independently on CAL with unchanged10%/minimum8 does not repair the problem: seeds42/43 admit no answers; seed44 model accepts4 with2 unsafe, table accepts2 with1 unsafe. These source-specific baseline cutoffs are diagnostic controls, not the new candidate policy. Summary-only answers zero of these fallback requests. Thus abstention is honest but provides no useful coverage here, and the unfiltered fixed-source alternatives carry substantial risk.

## Seed44 calibration to assessment shift

The original Gate accepts22/144 CAL requests with2 unsafe (9.1%), then4/48 historical heldout requests with2 unsafe (50%). CAL acceptance spans5 families, whereas every heldout accepted query lies in1 of the6 heldout families. The accepted heldout family has TCP, destination ports1024–8191, and IN_BYTES bands;4 answers split evenly between COUNT and SUM, each with1 unsafe answer. The original representation ignores predicate literal values, though those values define the port and byte regions whose behavior changes across families.

The CAL aggregate split is also informative: COUNT accepts12 with2 unsafe (16.7%), while SUM accepts10 with0 unsafe. Its10% empirical target was pooled, so it never asserted a separate COUNT10% target. Heldout COUNT and SUM each accept2 with1 unsafe. The small number and concentration of answers do not support a risk guarantee. Current development labels alone cannot establish how a fresh final set will behave.

## Bounded candidate frozen before corrected assessment

`candidate_freeze.json` records exactly one candidate: separate source-by-aggregate regularized logistic models, fixed L2=.05,1600 steps, learning rate=.08; DEV96 for fitting, CAL144 for one pooled chosen-source cutoff at10% empirical risk and minimum8. There is no hyperparameter grid or cutoff relaxation. Assessment labels cannot alter model weights, feature scaling, structural domain, source costs, or calibration.

The new serving module is `src/guardtel/retention_pilot/guarded_correction.py` in the staging tree, with fitter `scripts/fit_guard_v2.py`. It retains the original evidence features and adds public-domain normalized predicate bounds/widths/literals, retained context rarity/support budget, model-table disagreement, weighted support, and effective sample size. A pre-evaluation amendment at2026-11-16T09:27:14Z also retains the raw context COUNT/SUM and protocol COUNT residuals as three fixed features, defaulting to the corresponding original evidence fields for legacy controls. Balancing can make corrected retained-marginal residuals zero while higher-order errors remain; preserving raw mismatch avoids concealing that diagnostic. The prior freeze is preserved and hashed. Literal normalization uses fixed native integer domains rather than reference statistics. Explicit correction infeasibility or zero effective sample size excludes a candidate. Missing correction flags permit the paired legacy representation control. Source selection sees only public queries and retained evidence; the single CAL cutoff applies after selection.

Five targeted tests pass: literal changes within one grammar change features; offline truth/split/family annotations cannot change features or source choice; infeasible correction/zero ESS candidates are excluded; raw marginal mismatch survives corrected-zero residuals; replacing all48 assessment query/evidence/error records leaves the entire fitted policy unchanged. The old diagnosis also poisons offline query annotations across all288 records in each of6 source/seed combinations and verifies identical serving decisions.

No corrected candidate assessment has been performed by this task. Root integration can fit paired legacy/corrected policies and compare the48 historical development requests after the representation/code/profile choice is frozen. A new sealed final set remains outside this work.
