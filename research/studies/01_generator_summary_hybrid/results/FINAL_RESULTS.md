# Frozen final evaluation — November 4, 2026

Completed all 1,088 retention final aggregate queries, using the frozen plan
3546b58de8852a9b4985ae8ca278c62fbdbba1b6cfb993babfbc1040a97b555c.
30 bundles ×3 serving draws produced90 prediction passes. The separate offline
scorer then computed final truths. No configuration, model, routing, bin or
threshold was changed. GuardTel's separate Answer/Abstain final suite was not
accessed. This retention final set has now been scored and must not be reused
as an untouched test for further tuning.

## Main result
The hybrid has no demonstrated advantage over a simpler retained representation.
At32KiB the width16 hybrids lack three-field summaries and answer ALL final
queries through the generator, producing exactly generator-only predictions.
At64KiB their summaries cover ALL final queries and produce exactly summary-only
answers. The generator adds retained bytes without changing those answers.

Summary-only improves counts and the predeclared combined final objective, but
worsens average byte sums. This reverses the validation objective ordering.
The validation-selected configuration remains generator-only at both caps;
it is NOT replaced after observing final results. Report both the selection
outcome and this generalization failure.

## Full-coverage final results
Errors average over544 queries per aggregate and all3 model seeds ×3 draws.
Repeated draws are not independent trained models. MB is decimal million bytes.
The objective equally weights mean stabilized-relative COUNT and SUM errors,
with denominator floors1 flow/1,048,576 bytes. It is a ratio, not accuracy percent.

| Cap / method | COUNT MAE | SUM MAE | Combined objective |
|---|---:|---:|---:|
|32KiB generator-only (selected in validation)|497.54|0.998MB|58.70|
|32KiB uniform hybrid|497.54|0.998MB|58.70|
|32KiB discrepancy hybrid|497.54|0.998MB|58.70|
|32KiB discrepancy summary-only|224.27|2.965MB|44.56|
|64KiB generator-only (selected in validation)|497.54|0.998MB|58.70|
|64KiB both hybrids and both summary-only policies|224.27|2.965MB|44.56|

32KiB uniform summary-only has94.12% aggregate coverage across seeds/draws,
so its full-workload objective is undefined. Its own supported-subset errors
must not be compared directly with full-workload averages.

On the explicit common-supported set across ALL32KiB methods/seeds/draws,
generator-only/hybrids have COUNT MAE522.99 and SUM MAE1.015MB; uniform and
discrepancy summary-only both have COUNT MAE239.70 and SUM MAE2.713MB. The exact
common-supported IDs are recorded in evaluation.json. Coverage failure is not
silently assigned zero error or removed from denominators.

## Support strata and sampling
The1,088 aggregate queries comprise752 zero,170 rare (1..50 source flows),166
common (>50). These counts duplicate the544 predicate instances across COUNT
and SUM; approximately69% of predicate instances are empty. Query-family and
support composition help explain why validation and final rankings differ;
this single set does not establish an optimal policy for other workloads.

For generator-only, zero-group count MAE164.84 and sum MAE0.060MB; rare count
MAE142.61; common count MAE2368.18. Summary-only gives zero-group count MAE119.14
but sum MAE3.278MB; rare count MAE104.07; common count MAE823.63. Thus lower
counts do not imply reliable sums, especially in empty groups.

Mean per-query sample SD across3 fresh draws is6.81–9.16 flows and4,315–6,862
bytes across generator seeds. These are sampling diagnostics, not confidence
bounds for privacy/model bias. Summary-only is deterministic across draws;
its large bias is not reflected by zero sampling variation.

## Accounting and limits
At32KiB the selected generator is <=29,857 bytes; discrepancy summary-only
<=32,741. At64KiB hybrids are <=61,762 bytes and summary-only <=33,273. Every
bundle includes decoding/bin/label/routing metadata and all retained weights/
summary arrays. Full encoder+decoder is conservatively included. No raw table,
private input table, synthetic cache or oracle belongs to a serving bundle.

These are feasible equal-cap comparisons, not exhaustive equal-used-size
optimization. The generator construction uses the prior experimental release;
ideal privacy accounting and seeded implementation limits remain as documented.
No end-to-end DP certification, original PrvTel numerical reproduction or new
algorithmic novelty is established. Evidence is limited to one50k CIDDS window,
grouped categories, public clipping,3 model/release seeds and this query split.

## Integrity and artifacts
All frozen code/workload/source and serving artifact hashes passed. The final
prediction file has90 records with1,088 answers/routes each. The final evaluation
preserves the validation-selected configuration IDs. Final-query predicates
were filtered before oracle computation; no other held-out suite was scored.
The41 frozen-stage regression tests previously passed; this execution adds
post-run checks of hashes, lengths, configuration identity and coverage.

Local ignored files under research/runs/final-v1:
- plan.json/plan.sha256: frozen protocol.
- predictions.json/predictions.sha256: retained-only estimates/routes.
- offline_oracle.json: raw-derived final truths and support labels; offline only.
- evaluation.json: all method metrics, strata, common-supported sets and sampling.

Prediction SHA-256:
ac7635a437e23cf8b25bd2f30d3e1e0aa9d5a1955cbfb36a97253c9848d329cb

Evaluation SHA-256:
1f104cf43bd8ec39aff26d186e6a66d0182611a0bbe05e1efc4e5f5ea6248cf7

## Research conclusion and next work
The tested static discrepancy-per-byte heuristic does not establish a benefit
for the proposed generator-plus-summary archive. Privacy-stage representation
and workload coverage drive the results. A compact summary-only archive is a
strong comparator; generator flexibility only helps when summaries do not cover
predicates, and the current hybrids do not exploit that flexibility to improve
the final objective over the simpler alternatives.

The next deliverable should consolidate this negative/mixed result into an
accuracy–storage/support report with reproducible configs and seed-level results.
Further method tuning requires a clearly versioned new development/validation
plan and a fresh held-out evaluation, preferably additional archive windows.
Do not optimize against this scored final set and describe the rerun as pristine.
