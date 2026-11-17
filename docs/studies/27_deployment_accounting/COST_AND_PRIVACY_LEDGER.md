# Cost and privacy expenditure ledger

November 17, 2026. [Measured/unknown costs](results/cost_inventory.json),
[runtime/load-command inventory](results/runtime_inventory.json),
[public bookkeeping checks](results/accounting_checks.json).

This accounts for the current summary-only path. It reads stored aggregate
receipts, public schedules and file metadata; it does not regenerate noise,
predictions or labels. Measurements from the closed invented experiment remain
historical observations. Future serving/ingest images have not been built.

## Retained state and storage scopes

| Item | Count/accounting treatment |
| --- | --- |
| Three 4,352-coordinate signed-i64 vectors | Binary values alone would occupy 104,448 bytes; this is a theoretical payload size, not an existing release bundle |
| Stored raw vectors and pre-call receipts per state/allocation/replica | 155,908–159,858 bytes for three vectors plus three receipts |
| Original per-candidate conservative component maximum | 610,133 bytes, including raw and serving copies, public queries, 153,201-byte source closure and 100,000-byte metadata allowance |
| Generator/model/checkpoint | None used by this candidate; an added model must be charged, including decoder/training dependencies |
| Learned gate/calibration/auxiliary state | None used; public fixed point rules only. Target calibration is not silently free |
| Serving-derived arrays/caches | Count their serialized copies and live memory; no materialized production bundle measured yet |
| Entire completed experiment | 164,330,030 bytes in 2,507 files; includes all replicas, batch copies, predictions and seals |
| Private ingest/source/audit state | Outside serving but still report operational disk, access, retention and privacy channels; no real-ingest deployment measured |

The old 610,133-byte figure is a conservative accounting formula, not the size
of an exported private bundle. It already includes multiple representations and
an allowance; do not add these constituents to it again. The entire experiment
is a separate 410-state/allocation/replica collection, not one candidate. Identical
release state shared by policies is charged once when stored once, while actual
copies in separate bundles/processes must be counted. Logical file bytes are not
compressed image size, APFS allocated blocks or RAM.

The machine inventory breaks the whole experiment into raw draws, pre-call
receipts, input/manifest/prediction/log files and top-level metadata/seals. These
categories sum exactly to the full stored total without parsing query decisions.
Historical source archives and nonprivate models are not hidden as free priors:
they are excluded from this candidate and forbidden as serving dependencies.

## Runtime and native dependencies

The pinned interpreter was run with `-B -S` to inspect metadata and sizes, without
importing OpenDP. Mach-O dependencies were read with `otool`; none of these
libraries, mechanisms or workers was invoked for a new experiment.

| Measured file scope | Bytes |
| --- | ---: |
| Python executable | 6,830,048 |
| Standard library excluding site-packages/bytecode | 22,880,377 |
| OpenDP 0.16.0 installed RECORD files | 236,964,419 |
| Deprecated 3.0.1 installed RECORD files | 144,500 |
| wrapt 2.5.2 installed RECORD files | 686,604 |
| Original unique runtime file subtotal | 267,505,948 |
| Additional 16 non-OS linked libraries | 13,083,488 |
| Expanded known runtime file subtotal | 280,589,436 |
| Expanded known runtime + old candidate maximum | 281,199,569 |

The added libraries are reached from the installed executable/extensions under
the declared load commands. The public inventory records 96 inspected native
files with hashes and edges. No unresolved non-OS load name remains in this
static traversal. Sixteen OS framework/library names are unsized, including
shared-cache libraries. Runtime `dlopen` choices, certificate/provider configuration, complete OS image/kernel,
toolchain/build attestation and all deployment support files remain outside this
known subtotal. OpenSSL embedded in a binary is included in that binary's bytes;
this does not identify or attest its exact build configuration.

The original 300 MiB cap applied to the earlier known subtotal, not a complete
deployable image. 281,199,569 bytes remains below that numerical cap, but this
does not establish that a full image fits. The old experiment's cap result is
unchanged within its original scope. Complete-image size and a prospective
complete-image cap remain explicitly unknown/unfrozen.

The complete installed review venv also contains pip, activation/configuration
files, metadata and bytecode beyond the selected package-record subtotal. Its
separate measured size and symlink bytes are retained in the machine inventory.
Those extra venv files/link entries add 11,132,512 bytes beyond package RECORDs.
Keeping that whole environment with the expanded base runtime and conservative
candidate subtotal gives 292,332,081 bytes. The three retained installation wheels
add a separate 43,346,119-byte cache; retaining that cache alongside this scope
would total 335,678,200 bytes. That cache is not part of the earlier runtime cap.
If shipping the whole environment, charge those files too; do not add the whole
venv to package subtotals that it already contains. Symlink targets require the
separate base runtime; copying just the venv is not a standalone image. Package
wheels/downloads/build caches belong to construction/archival cost if retained,
and a future build must inventory them under its declared scope.

Serving the noisy state requires no sampler call or OpenDP import. A future
separately packaged serving image can exclude constructor-only packages, but
no such image or reduced footprint is claimed here. All policy arms must use
the same runtime accounting rule and disclose shared versus per-arm costs.

## Memory and computation

The maximum stored worker high-watermark is 62,128,128 bytes. It includes its
interpreter and calculations through the point of `getrusage`, **before output
serialization**. The sum of the largest two observed snapshots is 123,551,744
bytes; at most two workers ran concurrently. This is a conservative sum through
those snapshots, not measured simultaneous unique memory or a full-process bound.

Constructor/controller peak memory, later output-serialization peak, complete
process-tree peak, real-ingest buffers, kernel/OS costs and a deployment API
process were not measured. They are `null`, never zero or silently covered by
the old 256 MiB worker cap. End-to-end memory admission cannot pass from these
receipts. Re-running the spent experiment to obtain missing measurements is
forbidden; measure them prospectively on a separate invented-fixture lifecycle.

Historical timers show 24.48 s construction, 2.84 s worker-collection wall time and
32.48s total experiment time. Recorded worker calculation timers sum to 4.35 s.
These have different boundaries, include concurrent work, and exclude some
startup/output work from worker timers. Do not add them as disjoint CPU time,
divide them into production per-query latency or infer a real-ingest benchmark.

A future comparison must freeze full-lifetime measurement before execution:
constructor/ingest and worker CPU plus wall time, output serialization and
supervision, and the full concurrent process-tree RSS/other chosen memory metric.
Sampling intervals, shared-page double counting and host baseline treatment must
be common to every arm. Stage/copy/archive costs and the complete image need
explicit limits. No new complete-job RAM cap is chosen using these closed scores.

## Privacy ledger and reuse

Under the reviewed distribution/sensitivity/host assumptions, the full synopsis
allocates epsilon 1+1/2+1/2=2. Split allocates 1/2+1/4+1/4=1; no generator consumed
the remaining hypothetical budget in study 25. Component DP delta is 0. The
confidence beta 1/20 and observed serious-error rate are accuracy quantities,
not privacy delta. [Composition adds privacy distances](https://docs.opendp.org/en/stable/api/user-guide/combinators/non-adaptive-composition.html).

| Hypothetical protected-data release scope | Conditional expenditure |
| --- | ---: |
| One full three-vector summary, all three policies/queries reuse it | epsilon2 |
| One independently measured split summary | epsilon1 |
| One full + split pair on the same archive | epsilon3 |
| All five independent pairs on the same archive | epsilon15 |
| All41 states if one protected unit can affect every state |sequential upper bound epsilon615 |
| A reviewed fixed record-disjoint partition |Use the maximum per-unit ledger only if the partition/adjacency conditions are established |

The 615 figure is an overlap bookkeeping scenario, not a privacy claim about the
invented experiment or project history. Publicly invented archives expose no
protected records, and this audit makes zero new private measurements. Actual
new privacy spend in this step is zero. The historical global project budget
remains unestablished because existing nonprivate artifacts and exact research
outputs cannot be retroactively charged as a bounded epsilon release.

Do not multiply expenditure by the number of point rules, queries or copies of
the same sanitized artifact. Do charge each fresh measurement, replica, target
refit/calibration and independently measured comparator across the appropriate
overlap scope. If a future generator consumes split epsilon1, a split hybrid's
joint allocation becomes 2; it is not free on top of the summary's 1. Full-model,
full-summary and hybrid releases on one cohort compose, even if each individually
meets a per-candidate budget. Shared comparison branches require explicit release
IDs and provenance, not an assumption that all methods are separate experiments.

The future trusted controller must reserve budget and durably spend before each
call. Failed calls and lost/withheld outputs remain conservatively charged; no
automatic retry/refund. Multiple consumers refer to the same immutable release
identity. A fresh draw must never reuse that identity. Source overlap and all
earlier releases must be declared before any parallel-composition claim.

Exact labels, target-derived workload choices, raw-dependent diagnostics,
calibration/model selection and exact utility scores are separate channels.
They are not postprocessing of a noisy synopsis merely because they are stored
beside it. Publishing protected-data scores needs its own privacy analysis or an
explicit public-benchmark/nonprivate research scope. No such publication or
future real-data comparison is approved by this accounting step.
