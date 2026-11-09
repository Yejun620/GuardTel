# MEAN calibration redesign v1

This separate development study fixes a denominator and selection limitation.
Preserve every previous protocol, source freeze, result, final, API and submission.
The existing30 defined MEAN calibration examples remain a small training set;
this change makes their rejection rankings testable and does not create new data.

## Fixed design

Use the sealed value-reliability calibration features and original calibration
labels only. Reuse the three previously recorded family-grouped OOF score sets;
they were fitted without held-out-fold labels. Add a baseline ten-feature OOF
control using the same five sorted-family folds and fixed optimizer (L2 .1,
2,000 steps, learning rate .2). No scored fresh-test outputs select this design.
All these are adaptive calibration analyses, not independent test evidence.

Select a MEAN feature basis at exactly ceil(50% of defined calibration MEANs):
15 of30, rather than30 of60 total questions. Compare baseline, disagreement,
concentration and combined in that order. Fewest OOF serious errors wins; ties
prefer the simpler earlier basis. Rank ties use canonical public definitions and
their sizes are reported. Undefined estimates always abstain and remain in the
all-question coverage denominator. Report both conditional coverage among defined
estimates and ordinary coverage among all questions. No all-question50% target
is claimed;15 of30 defined estimates is15 of60 questions (25% overall).

Fit only the selected MEAN component on all calibration, or reuse the original
full-calibration component if baseline wins. Preserve COUNT and SUM decisions
exactly by delegating them to the original frozen score and thresholds.

For a per-query cutoff, sort defined calibration scores, set the boundary to the
first score beyond the requested accepted quota and accept scores strictly below
it. Boundary ties abstain. This accepts at most15 of30 defined calibration
answers; if all scores tie, accept none and report the ranking as uninformative.
Never accept all examples to fill a nominal coverage requirement. The rule
requires at least two defined examples and an interior quota. Report tie-induced
underfill instead of hiding it or using truth to break ties.

Include a coverage-only control: unchanged original MEAN scores with the same
new strict defined-answer cutoff. This separates changing the rejection target
from changing feature information. The legacy original threshold and unchanged
consensus are contextual operating points only.

## Fresh MEAN query check

Reserve180 new public MEAN(duration) definitions before selection:60 at each
arity1/2/3, seed2026110912. Exclude all824 canonical identities from six previous
catalogues, including public final definitions for exclusion only. To enlarge
the depleted single-field pool, add public `ne` complements of existing protocol/
port equality atoms. No record values, synthetic output or truth select queries.
These are new identities on inspected field families, with a changed public
predicate mix; they are not semantically independent or an unseen-family test.

Commit the reserved files, protocol and implementation before corrected selection.
Use the same trusted nonprivate seed42 model and20k reference, five4096-row fresh
batches with seeds5104729,5130363,5155921,5181081,5206369, and unchanged saved
seed43/44 outputs. These are sampling seeds, not new training replications.
Freeze the selected candidate, cutoff and coverage-control cutoff before fresh
inference. A separate worker blocks raw, truth, old runs/results and final reads.
Seal all features/scores/answer sets before raw-reference access. Compute labels
for the new definitions once after validating every seal and source identity.

Primary ranking comparison: candidate versus coverage-only control at exactly
ceil(50% of fresh defined estimates), using only synthetic definedness/scores to
set quotas and canonical definitions for ties. If fewer than two estimates are
defined, report that the ranking comparison is uninformative. Report serious
errors and MEAN MAE at identical answer counts, plus cutoff ties. Fewer serious
errors indicates a descriptive ranking improvement, not statistical significance.

Separately report all fixed per-query rules, overall/defined coverage and native
MAE. Lower risk obtained by answering fewer questions is a coverage tradeoff.
Report if cutoff underfill gives no answers; its risk is undefined. Do not choose
an alternative basis or threshold after this test. The same20k training/reference
records and one model are reused; this is development, not an independent-record
holdout or a new final. No privacy or calibrated-probability guarantee is made.

## Completion and stopping

One permanent attempt marker and tracked outputs prevent repeat execution before
fitting, inference or truth. Bind all old calibration input hashes and seals,
new source/config/catalogue identities, trusted bundle and runtime. Keep per-query
files ignored and0600 inside a0700 directory. Tests use invented data only.
Publish the design repair separately from any empirical accuracy result, including
negative or mixed results. Preserve prior file hashes and branch refs.

No API promotion, resource benchmark, submission replacement or remote action is
part of this focused calibration redesign. The completed final remains closed.
