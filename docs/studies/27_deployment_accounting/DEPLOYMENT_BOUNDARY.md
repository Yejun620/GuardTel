# Trusted ingest, release and serving boundary

November 17, 2026. This specifies a future summary-only deployment; it does not
implement or approve one. The [machine contract](data/deployment_contract.json)
records the roles, allowlist and unresolved admission requirements. No existing
API, worker, constructor, model or experiment is changed.

## Protected unit and trusted computing assumptions

The proposed unit is one selected logical flow position in a public fixed-size
20,000-position archive under replacement adjacency. It is not a person, IP,
device or all of that entity's flows. The 4,352-cell protocol/destination grid,
byte cap 1,048,575 and duration cap 16,777,215 ms remain public constants. Replacement
sensitivities are 2, 2B, 2D; public fixed N is not an exact count inferred for free
from a protected source.

Raw-data owners, ingest administrators, the host OS/kernel, runtime, crypto/RNG
implementation and constructor code would be trusted. An adversary receives
only the sanitized release and serving outputs, without access to ingest RAM,
cache/timing observations, raw mounts, process dumps or private logs. OpenDP
explicitly documents incomplete vetting and lack of side-channel hardening in
its [limitations](https://docs.opendp.org/en/stable/api/user-guide/limitations.html).
This threat model excludes a compromised or malicious trusted host. It is an
assumption to enforce and review, not a measured security property.

## Roles and permitted transfers

| Role | Inputs and private state | Permitted output |
| --- | --- | --- |
| Trusted admission/ingest | Fixed source binding and selection; raw records; total encoding; exact three-vector accumulators; private diagnostics | No direct client output; only transfer to the funded constructor |
| Trusted constructor/release controller | Exact vectors, pinned mechanism/runtime, private durable pre-call spend ledger and provenance | One reviewed three-vector noisy release with public metadata |
| Retained-only serving | Noisy release, public query, caps/schema/policy, declared Python runtime | Public answer/abstain and intervals derived only from those inputs |
| Offline reference/scoring | Separately authorized source/labels and frozen predictions | Research evidence under a separate publication/accounting decision; never a serving dependency |

The constructor's raw mounts, credentials, home directory, private receipts,
exact vector buffers and entropy state must not be available to serving. Use a
separate OS identity or reviewed container/VM boundary, with a separately staged
read-only serving volume, no raw filesystem mount and no inherited secrets.
Constructor networking to clients is disabled; raw outputs/logs are private.
Serving must not create new noise measurements, import the constructor package
or refresh a model using source data. This is an acceptance contract, not a claim
that a container or OS-isolated worker has already been built.

The existing Python audit hook is a trusted-code guard. It restricts selected
project reads and subprocesses, but does not deny arbitrary reads outside the
checkout, establish mount/credential separation or provide a network/host/native
code security sandbox. Some imports/manifest reads also precede the hook. Running
with `-B -S` prevents bytecode writes/site-package loading; it is not OS isolation.
The current invented worker cannot establish this deployment boundary.

## Admission and total encoding

Fix selection semantics and record framing before touching a protected archive.
The trusted adapter must expose exactly the public number of logical positions.
One replaced logical record must affect only its encoded position; malformed CSV
quoting or framing must not shift an unbounded suffix of other records. Existing
field-level mapping is insufficient evidence for the full source adapter.

Within a valid fixed framing, each position maps to one bounded tuple; invalid
fields follow the fixed zero/floor/clip policy, with no value-dependent row drop.
Define missing-position and structural-failure handling prospectively. A missing
or short archive cannot silently change N. Keep admission decisions and diagnostics
private unless a reviewed mechanism accounts for their disclosure. Do not choose
a favorable cohort, cap, topology or threshold using target outcomes.

Raw archive hashes, selected positions and source paths stay in a private audit
binding. A public checksum is permitted only when independently public/fixed
under the declared adjacency, not merely because it looks like metadata. A
digest of the already-sanitized release is postprocessing; a raw-input digest is
not automatically private. No source/cohort is newly selected in this step.

## Serving release contents

The future allowlist includes an opaque release ID, public encoding/grid/N/caps,
mechanism and policy versions, epsilon allocations, confidence parameters/radii,
the three full signed noisy vectors and their sanitized artifact digest.
The contract lists the exact conceptual fields. The serialized format and final
image are not yet built or frozen.

Exclude records, raw accumulators, observed zero masks/maxima, fitted schema/bin
edges, source hashes/paths/positions, raw-dependent counters, seeds/RNG state,
labels, exact error reports, calibration data and unfunded learned/auxiliary
models. A field allowlist cannot prove that an integer vector was privatized;
the trusted constructor, immutable spend record and release binding must do so.

Projected/adaptive/midpoint policies may share one sanitized summary. Any caches,
decoded arrays or explanations must depend only on that summary and public
inputs, and their storage/memory still count. Adding a generator or learned gate
later requires a new dependency and privacy inventory; these are currently absent.

## Failures, logs and publication

| Channel | Required treatment |
| --- | --- |
| Mechanism error/lost output/crash | Spend before invocation and keep the charge; no automatic retry or replacement draw |
| Raw-dependent parse/error/status | Internal only until independence from protected values or a funded release rule is established |
| Ingest timing/progress/cache/dumps | Excluded from client access by the trusted-host boundary; timing/error exposure needs review |
| Serving logs/cache/timing | Derived only from sanitized state/public query; no ingest provenance or secrets |
| Exact scores, clipping rates or calibration | Separate research channel; cannot be included under the synopsis epsilon without analysis |
| Multiple methods/replicas/archives | Durable ledger across the common privacy scope, with explicit overlap assumptions |

Generic error text alone is insufficient if error occurrence, timing or the
presence of a release depends on protected data. Publication/abort behavior needs
its own review; this specification does not waive it. Historical local outputs
remain preserved privately for audit, and cannot be retroactively privatized.

## Admission evidence still required

The source adapter/contribution proof, independent component vetting, exact wheel
build/dependency provenance, OS identity/mount/network separation, failure/timing
review, complete image inventory, process-tree memory accounting and real release
ledger are not established. A new scientific protocol must separately freeze
cohort/query selection, comparator choices, success criteria and complete costs.

Proceed next with implementation/verification on manual invented fixtures. Do
not reuse any spent runner or re-score old finals to fill these gaps. This audit
does not authorize real-data construction, a private release or API promotion.
