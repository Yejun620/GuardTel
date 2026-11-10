# Separate MEAN cutoff calibration v1

This development study isolates cutoff transfer. Keep the exact combined feature
model selected in mean_design_v1 fixed: no fitting, feature changes or new
generator training. Preserve old results, final evaluations, APIs and submission.

## Reservation and public mix

Before any new features, reserve360 cutoff-calibration questions and180 untouched
test questions. All are MEAN(duration). Each role has identical proportions in
six cells: arity1/2/3 × categorical equality/complement regime. For each cell,
generate90 unique public questions from seed2026111001, shuffle the common pool,
then allocate60 to calibration and30 to test. No synthetic support, output or
truth filters the pools. Exclude all1,004 earlier canonical identities, including
public final definitions for exclusion only; never read final outcomes.

Public atoms cover protocol0..255, declared common ports plus a1024-step port
grid, and log-spaced powers-of-two numeric thresholds (bytes through2^30,
packets through2^16, duration through2^32, plus0). Equality/complement refers
to categorical fields; numeric fields use lt/ge in both regimes. Wider public
grids avoid exhausting the single-field pool. This is a newly declared mix,
not an assertion that it represents all telemetry queries or the old test mix.
Canonical uniqueness does not imply semantic independence: query ranges overlap
and all field families have been inspected. No record values select definitions.

Commit both catalogues, exact fixed model/old cutoff, protocol and code before
generation. The manifest binds all files and original source-candidate identity.

## Two stages, one frozen model

Use the same trusted nonprivate seed42 model, public N20,000 and unchanged full
saved seed43/44 outputs. Each stage draws five4096-row primary batches. Fixed
sampling seeds are6104729,6130363,6155921,6181081,6206369 for calibration and
7104729,7130363,7155921,7181081,7206369 for test. These are fresh samples from
one checkpoint, not new training replications or independent training records.

A raw/truth/final-denying worker collects calibration scores. Require more defined
calibration estimates than the old cutoff's30; otherwise preserve an insufficient-
data outcome without changing seeds, filtering cases or opening the test. Choose
the cutoff targeting half of those defined calibration estimates, rounded up,
using the already frozen strict-less boundary rule. Cutoff ties abstain; report
underfill. Undefined estimates always abstain. No label is used to choose this
quantile, and its calibration coverage is not a fresh-coverage guarantee.

Freeze the new cutoff, exact model equality and all calibration decisions before
collecting any test features. Both old and new policies use precisely the same
combined coefficients/scaling/features and point estimates. The only difference
is their cutoff value and its calibration metadata. Generate test features in a
separate guarded process and seal all test scores/decisions before raw access.

Only after those seals pass, open the checksum-matched20k reference once and
compute labels for calibration and test once each. Calibration observed error is
reported after the cutoff is fixed, not used to relax/tighten it. No test labels,
test score quantiles or test answer counts may alter the new per-query cutoff.

## Comparisons and interpretation

Primary operating-point comparison on the untouched test: old cutoff versus new
cutoff. Report answered/defined/total counts, conditional and overall coverage,
serious errors/rate, within-tolerance answers, answered undefined truth, and MEAN
MAE on each answered subset. More accepted answers can also mean more errors;
report that tradeoff explicitly. No error budget, risk bound, statistical
significance or automatic promotion is claimed. Serious error remains absolute
error/max(abs(truth),1)>0.5; answered undefined truth is serious.

Both policies' score rankings at identical quotas must be exactly identical.
This is an invariant confirming the model was fixed, not a ranking improvement
claim. Consensus and answer-all are contextual operating points only, with their
different coverage and answered sets disclosed. Report calibration metrics and
fresh-test metrics separately. Do not pool results across old and new workloads.

The same20k reference was used to train the primary generator. This is a separate
query calibration/test check on shared records and model family, not an independent-
record holdout, unseen-family test, new final or privacy guarantee.

## Lifecycle and stopping

Use one permanent attempt marker. Bind source, reserved files, fixed coefficients,
model/bundle and runtime before calibration generation. Verify a model seal,
cutoff seal before test inference, and full decision seal before raw access.
Refuse prior attempts/outputs before inference or labels. Preserve interruptions
and negative/mixed outcomes without retrying scientific stages or retuning.
Keep private files ignored and0600 in a0700 directory. Publish aggregate results
and hashes, and recheck all old file/branch identities. Tests use invented data.

COUNT/SUM and both API defaults remain unchanged. No resource benchmark, API
promotion, archive replacement or remote action follows from this experiment.
The completed final remains closed.
