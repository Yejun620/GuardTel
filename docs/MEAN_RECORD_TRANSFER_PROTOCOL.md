# Fixed MEAN policy: source-row-disjoint transfer v1

This is a separately frozen development diagnostic. Keep the latest combined
score model, cutoff 0.34026770985999927, all 180 cutoff-test query definitions,
synthetic estimates, scores and answer decisions fixed. Reuse their existing
feature-only seal chain; do not rerun inference or open earlier per-query truths.
The completed final, historical studies, API defaults and submission stay closed.

## Question and estimand

Does the already selected policy transfer to another 20,000-row sample of the
same NF-UNSW-NB15-v2 source, excluding its training rows? The generator represents
its original archive. This diagnostic changes the reference population; it does
not correct estimates of that original archive. MEAN(duration) remains in
milliseconds without archive-size scaling. COUNT and SUM are outside scope.

The 180 query definitions and earlier outcomes are already known. The entire
source was profiled at acquisition and historical experiments may have sampled
other rows. Claim only known-query, fixed-policy, source-row-disjoint transfer
development. Do not claim an untouched dataset, independent records/trials,
unseen query families, chronological holdout, new final or end-to-end privacy.

## Source and reservation before values

Use the exact 2,390,275-row source and eight integer fields recorded in
[the metadata-only data audit](MEAN_RECORD_TRANSFER_DATA_AUDIT.md). Bind the full
CSV SHA-256 and exact ordered schema. The original 20,000 training row IDs are
zero-based CSV data-row positions in `pilot_source_rows.npy`. Pin its checksum;
reject malformed, duplicate, unordered, out-of-range or wrong-count IDs.

Reserve 20,000 different IDs using `random.Random(2026111101).randrange(N)` with
rejection of training IDs and previously selected IDs until the count is met;
sort the resulting IDs into source order. This is uniform sampling without
replacement from the complement. Bind Python/runtime and the compact-JSON
reserved-list checksum before reading cohort values. No support, feature,
duration, label or query outcome selects a row. Do not drop, replace or resample
rows because they are duplicates, empty for a query, or numerically inconvenient.

After the decision seal, scan the pinned CSV once. Parse numerical values only
for reserved and original training rows, with the existing exact eight-field,
nonnegative integer and public port/protocol limits. Verify schema, full source
row count and source hash before/after the scan. Reconstruct the original ordered
training projection as canonical LF CSV and require its checksum to match the
original selected training CSV. This proves the ID-to-training-data binding;
failure stops this attempt without opening a replacement cohort.

Verify zero training/reserved source-ID overlap. Report projected eight-field
tuple overlap and full-source-row content overlap as diagnostics, without
filtering. Source-row disjointness does not establish content deduplication,
distinct users/hosts or statistical independence. No validated absolute event
timestamp is available.

## Decisions, oracle and reporting

Verify the old model/cutoff/decision seal chain and source bindings without
parsing old per-query truths. Bind new protocol, code, config, schema, source,
training IDs, reserved IDs and all cached prediction inputs. Commit the study
before execution. Write a permanent exclusive attempt marker, then a private
plan, ID reservation, exact cached predictions and parameters. Seal all four
before parsing the reserved reference. The accepted sets remain 54 new-cutoff,
17 old-cutoff, 20 consensus and 79 answer-all-defined estimates. Check exact
sets through the existing frozen feature validator, not counts alone.

Compute one new oracle batch for all 180 questions after the seal. Publish each
fixed policy's answers/overall coverage, defined-estimate coverage, serious
errors/rate, within-tolerance count, answered undefined truth and MEAN MAE. Use
the existing error definition: abs(error)/max(abs(truth),1) > 0.5, or an answered
undefined truth. Keep all questions in the denominator. MAE uses defined truths
within each unchanged answered set; undefined truths still count as failures.

The new-cutoff policy is the primary operating point; old cutoff is its fixed
comparison, and consensus/answer-all are context. No label, new query support,
coverage or error may change any cutoff or accepted set. Since decisions are
cached, coverage is unchanged: only transfer accuracy and useful-answer counts
can change. Report negative/mixed findings in full. There is no predeclared risk
guarantee, significance claim or automatic API promotion.

## Lifecycle and stopping

Use new paths `runs/guardtel_calibration/mean_record_transfer_v1`, adjacent
`.attempt.json`, `docs/results/mean_record_transfer_v1` and
`docs/MEAN_RECORD_TRANSFER_RESULTS.md`. Refuse any existing attempt/output before
prediction or raw-record reads. Private directories are 0700 and files 0600;
publish only aggregate metrics and provenance hashes. Source IDs, projected
rows and per-query truths remain private and ignored.

Use invented data to test sampling/exclusion, training projection proof, schema
and source drift, private writes/seals, undefined truth and repeat refusal
before the one real diagnostic. Preserve all old file identities. An interrupted
or invalid scientific attempt remains closed and reported; do not fix and retry
it as if untouched. No generator training/inference, fitted parameter changes,
resource benchmark, scored-final execution or archive replacement is authorized
by this diagnostic. Keep all scientific evidence after completion.
