# Whole retained-state and output-channel review

The review covers the planned generator/summary/gate pipeline as well as the
COUNT-only candidate. Adding a library noise call does not repair unfunded raw
dependencies. Current complete GuardTel artifacts remain nonprivate.

## Dependency and release inventory

| State or channel | Required provenance / handling | Current status |
| --- | --- | --- |
| Full source archive and original records | Research-private ignored storage; absent from serving workers | No new acquisition this step |
| Selected positions, IDs, input hashes | Private source binding; fixed selection independent of values | Future acquisition/ingest controller |
| CSV structural failures, missingness and diagnostics | Fixed mapping or private failure handling; no raw-dependent public counters | Recordwise mapping implemented; full parser/controller pending |
| Schema, caps, domains, topology and public N | Fixed public contract before protected data; version every change | Eight-field contract and fixed N drafted; no execution freeze |
| Raw histogram / encoded rows | Temporary trusted ingest memory only; never a serving artifact | Invented input only; no real ingest exists |
| COUNT synopsis | Full public 4,352-cell signed vector measured once with funded mechanism | Candidate schema + public library smoke; not release approved |
| Byte/duration sums and maxima | Separately funded bounded measurements; replace observed maximum with public cap | Not implemented; SUM/MEAN deferred |
| Generator structure and counts | Public fixed star, all public support; private seven-table release with joint L1 sensitivity 14 | Not implemented; no raw-MI tree may be reused as private |
| Numeric decoder | Public bin midpoints or separately budgeted moments | Future implementation; existing raw bin means excluded |
| PrvTel checkpoint, embeddings, ANN dictionaries and fitted transforms | Train solely on reviewed private outputs, or a fixed public prior with explicit scope | Existing nonprivate model excluded from new private bundle |
| Learned score weights, cutoff, auxiliary models | Fixed public prior under target adjacency, or explicitly private training/calibration | Historical NF-UNSW prior only proposed; no target refit or retroactive source-privacy claim |
| Simple threshold | Public fixed prior before target outcomes | Historical threshold stays fixed; no target tuning |
| Query catalogue and budget allocation | Public and frozen before inference/scoring | Fresh 180-query catalogue and success criteria not yet frozen |
| Projection, intervals and decisions | Functions of sanitized retained state + public query only | Exact integer interval/acceptance contracts implemented; full worker integration pending |
| Runtime derived arrays / query caches | Derived only from sanitized counts/public definitions; count full memory and code costs | Contract scope only; no storage-matched full bundle |
| Calibration labels, exact utility scores, clipping diagnostics | Offline public-benchmark evidence clearly separated; otherwise private-budget channels | No new real labels computed; exact metrics do not belong to an epsilon=2 serving claim |
| RNG state, noise seed, entropy diagnostics, process dumps | Never retained/published; trusted host and no raw side-channel exposure | No seed interface in the public smoke; OS isolation not implemented |
| Logs, timing, file paths and private source hashes | Keep ingest-specific metadata researcher-private; public code/output hashes only | Candidate metadata allowlist excludes raw provenance; full controller pending |
| Method/seed selection and repeat attempts | No choosing by scored labels or rerolling noise; raw releases compose | Only public API smoke performed; no real release ledger/controller |

Historical nonprivate artifacts and public outputs cannot be privatized
retroactively. A fixed public prior can be held constant under target archive
replacement; this does not establish a global privacy bound for the project's
history or permit target-label adaptation without accounting.

## COUNT-only allowlist

`candidate_manifest` allows exactly status, encoding identifier, schema version,
public N, pinned sampler identifier, count epsilon/beta, integer radius, and the
full signed-i64 noisy count vector. Unknown fields—including raw source hashes,
selected IDs, exact-zero masks, observed maxima, old model paths and noise
seeds—are rejected. The fixed status is `review_candidate_not_release_approved`.

This is a structural safeguard. A vector of exact counts has the same shape as
a noisy vector, so validation alone cannot establish privatization. A future
trusted constructor, input/output binding, budget ledger and isolated worker
must establish provenance. An arbitrary manifest cannot certify itself.

## Composition and matched comparisons

COUNT epsilon=1 and 0.5 are only the future standalone/hybrid COUNT allocations.
No generator or weighted sums were measured here. The earlier full epsilon=2
ledgers are reservations for later candidates, not a claim that this smoke is
the full private pipeline. Releasing multiple independently measured candidates
composes, even when each candidate individually has epsilon=2. Reusing a single
sanitized vector for several gates is postprocessing and is charged once.

For the planned seven-table generator, L1 sensitivity 14 applies to the joint
vector of all seven histograms; do not mistakenly charge it as a single-table
sensitivity-2 vector. Fixed support and decoder metadata are part of this audit.
Keep standalone full-budget, hybrid split-budget and shared-release diagnostic
axes distinct. Target-dependent calibration, method selection and validation
need their own reviewed accounting or independent public data.

No matched storage cap or complete cost comparison has been implemented. Later
accounting must include model and summary payloads, preprocessing/decoding,
gate/auxiliary/calibration state, executable dependencies, working memory and
compute. The new optional review environment is not a hidden runtime dependency
of the old API or dependency-free CI. Its wheel and library sizes cannot be
omitted from a future deployment comparison if that deployment needs them.

## Gate outcome and next work

**Review completed; protected-data release not admitted.** Remaining gates:

1. Resolve component vetting/known-issue applicability, binary/toolchain and
   randomness assumptions for the selected release; document a trusted-host
   threat model or implement the required stronger isolation.
2. Bind full source validation, fixed selection and total parsing/encoding;
   keep source-dependent metadata outside serving artifacts.
3. Build the archive's own sanitized generator/summary and gate dependencies;
   enforce composition, artifact provenance and matched costs.
4. Freeze catalogue, success criteria and a decisions-before-labels one-attempt
   controller before the real comparison. Score once and preserve all outcomes.

The next bounded data task can acquire/validate the **public** NF-ToN-IoT-v2
archive without making a private release or training a model. Acquisition is
not evidence that these deployment/scientific gates have passed. No earlier
source cohort, final, workload or result should be reopened.
