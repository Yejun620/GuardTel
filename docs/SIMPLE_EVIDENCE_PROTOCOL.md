# Simple gate plus retained evidence v1

This follow-up tests the missing simple-variance/evidence combination identified
by the completed generator challenge. Do not compute that new arm on the spent
challenge queries. Keep every previous source, result, final, API and archive.

## Fixed model, evidence and policies

Use the exact Chow–Liu tree and exact nonprivate evidence binary produced by
`generator_challenge_v1`, with their existing model-seal chain and pinned file
hashes. Copy them byte-for-byte to a new private run. Do not refit the tree,
rebuild evidence, retune thresholds or train another generator. The learned
control copies its exact original parameters and uses the same saved PrvTel
seed43/44 auxiliary outputs. This is a tree-only comparison of gating/evidence
composition; no new PrvTel inference or claim of a new generator comparison.

The primary candidate accepts an exact defined summary answer when available;
otherwise it accepts the original synthetic estimate only if relative-SE<=0.02
and retained bounds do not demonstrate more than50% error or undefined truth.
The primary control has the same fallback/veto behavior but uses frozen learned
GuardTel in place of relative-SE. No test labels or quantiles choose either rule.

Report eight fixed policies: answer-all-defined, simple variance, simple plus
evidence veto, simple plus evidence fallback, standalone summary, frozen learned
GuardTel, learned plus veto, and learned plus fallback. Exact summary answers
are archival aggregate answers, not synthetic estimates. Summary-only is a
mandatory comparator and must not be charged for an unused model or gate.

The evidence is valid for the original20k-row retained archive only. It does not
certify another cohort or future traffic. Model, auxiliary tables, exact evidence
and historically calibrated parameters are nonprivate. There is no DP or new
population-risk guarantee. A private version would require different mechanisms
and noisy-bound semantics, not merely declaring these exact aggregates private.

## New reservation before outcomes

Reserve360 new public questions, excluding all1,904 previous canonical
definitions, including the full generator-challenge catalogue. Use the same
public construction routine with seed2026111602 and new `simple_evidence_` IDs.
There are120 COUNT,120 SUM(IN_BYTES) and120 MEAN(duration) questions. Within
each aggregate,40 questions are aligned with summary cells,40 cut the OTHER
port cell, and40 use an unretained predicate field. Each query has two predicates.
Public final definitions may be read for exclusion, never their outcomes.

This intentionally structured workload favors the evidence's supported fields;
powers-of-two numeric thresholds favor the tree's log bins. No raw value,
synthetic support or oracle outcome filters questions. Families, archive and
older results have been inspected, so new identities are not unseen-family,
independent-record or unseen-dataset evidence. Do not pool old/new test rates.

Generate five fresh4096-row ancestral batches per process with fixed seeds
12104729,12130363,12155921,12181081,12206369. Independent simple/learned workers
must produce identical batch hashes and exact primary feature equality. Seeds
are shared controls, not independent training replications. COUNT/SUM scale to
publicN20,000 and MEAN does not scale. Auxiliary data remains saved outputs.

## Isolation, stopping and labels-last order

Commit protocol, reserved questions, code, interpreter identity and all input
hashes before collecting any new features. Pin the prior tree, evidence and
learned-parameter files through the original model seal. No prior oracle or
per-query result file is a new worker input. Raw records are not needed before
the new decision seal because all retained artifacts already exist.

Use one exclusive permanent attempt marker and fresh paths under
`runs/guardtel_calibration/simple_evidence_v1`, plus public aggregate results
under `docs/results/simple_evidence_v1`. Both workers run with `-B -S` using the
same pinned standard-library interpreter. The simple worker must not read any
auxiliary CSV, learned parameters, learned predictions or raw/oracle/old/final
results, or import learned policy modules. The learned worker may additionally
read only its exact parameter file and two declared auxiliary CSVs. Python read
guards are development safeguards, not an OS sandbox or a privacy proof.

Seal plan/tree/evidence before either process. Recompute every worker decision
from its permitted inputs, verify hashes/runtime, compare batch hashes/features,
then seal all decisions and learned parameters before opening the original
reference. Compute one360-question oracle batch afterward. Preserve negative,
mixed, interrupted or invalid attempts without rerunning scientific stages,
changing settings or silently dropping either worker. Existing output/attempt
paths refuse before inference or raw access. Private directory0700/files0600.

## Metrics and costs

For every fixed policy report coverage, serious errors/rate, within-tolerance
answers, answered undefined truths and native COUNT/SUM/MEAN MAE. Retain the
original serious-error definition abs(error)/max(abs(truth),1)>0.5; answered
undefined truth is serious. Report aggregate, aligned/partial/unsupported,
zero/nonzero/undefined-truth and reference-support strata. Zero answers do not
meet an error target, and within tolerance is not necessarily exact correctness.

Primary comparison is simple fallback versus learned fallback. The descriptive
5% answered-error target is fixed beforehand, not a calibrated guarantee. If
both meet it, compare useful-answer counts, residual errors, per-aggregate
tradeoffs and storage; if neither meets it, report that outcome without retuning.
Do not claim significance, universal superiority or noninferiority from a
single correlated query set. Report useful-answer/error tradeoffs against
standalone evidence as well as the learned control.

Charge exact model/evidence/parameter/auxiliary bytes plus explicit transitive
serving-source inventories for each pipeline. The simple inventory contains no
learned code requirement, parameters or auxiliary outputs; the learned inventory
adds its dependency closure. All arms use a48MiB cap. These are declared
functional component inventories, not ready-to-deploy HTTP bundles. Unlike the
previous all-source conservative ledger, these inventories are policy-specific;
cross-study byte differences must not be described as model compression.

One independent process per role records primary-generation/features time,
whole reported-policy-batch time and peak RSS. The simple process reports
five arms and the learned process three; the learned control reuses the prior
six-arm freezer internally before extracting its three reported arms. Timings are local workload
observations, not isolated single-policy latency, repeated benchmarks or an SLO.
Shared interpreter/runtime is recorded separately. Existing training and
historical calibration are sunk dependencies with unavailable timings, not
zero cost. The learned rule's180-query labeled calibration and360-query
score-only cutoff stage remain declared, with no new calibration in this study.

The current API/defaults, original submission and all completed finals remain
unchanged. No further scientific stage or deployment follows automatically.
