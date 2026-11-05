# Private-PGM comparison: frozen real-data protocol

November 5, 2026. **Step6 complete under an explicit interrupted-final recovery amendment.**
The binding real plan is `research/runs/ton-count-real-v1/plan.json`, with public
copies under `research/frozen/ton-count-real-v1/`. See `COUNT_FREEZE.md` for
exact digests and `COUNT_FREEZE_REVIEW.md` for accepted decisions/limitations.
Development and validation each sealed200 successes and20 cap failures.
The initial final stopped after158 terminal jobs. Following the user's explicit
“restart it - finish it as needed,” a separately frozen recovery reused those
158 outcomes and executed only62 absent jobs. Its combined final is complete
and separately sealed:200 successes,20 cap failures, all220 terminal outcomes.
See `COUNT_RECOVERY_PROTOCOL.md` and `COUNT_RECOVERY_RESULTS.md`. Original frozen
files, attempt, claim, choices and artifacts remain unchanged; original parent
timings are unavailable. This is a disclosed amendment to the single-attempt
rule, not a new untouched final. Earlier interruption/reporting-only reports
remain history. The remaining design text records the state at freeze.
All earlier CIDDS final queries/blocks and the team's GuardTel final suite stay
closed. This document is not a replacement for any frozen plan.

## Question and scope

When does count-only graphical inference from private marginals preserve
conditional telemetry queries more efficiently than a dense synopsis or a
compact generator, counting complete retained state?

This is a stronger empirical comparison, not a new DP algorithm claim. The
current flat/hierarchy/hybrid CIDDS results cannot answer it: our marginal
routing does not perform Private-PGM inference, and no real AIM implementation
has been benchmarked. MBI 2.0 is a modern implementation in the authors'
Private-PGM lineage, not a bit-for-bit reproduction of the 2019 experiments.

## Proposed data, with no answers inspected

- Primary candidate: **NF-ToN-IoT V1**, not NF-UNSW-NB15 or the merged NF-UQ-NIDS
  collection. The latter includes UNSW data and is inappropriate for assuming
  separation from the team project. Select the individual ToN-IoT release.
- Official catalog: https://www.cyber.uq.edu.au/project/machine-learning-based-nids-datasets
  (academic-research use and attribution are described there). It identifies
  eight basic V1 NetFlow features. Acquisition found a discrepancy: the actual
  archive has 12 features plus two labels. Header, publisher checksums and file
  hashes are verified in `NF_TON_IOT_DATA.md`; no traffic rows were profiled.
- Acquire into an ignored location, record URL/release, license/attribution,
  whole-file checksum and row-order semantics. Verify availability of protocol,
  ports and traffic-volume fields before freezing the representation. Do not
  assume its column names or byte semantics match CIDDS.
- Frozen fixed public blocks: development rows `[0,50000)`, validation
  `[50000,100000)`, final `[100000,150000)` in one checksum-bound input order.
  These are record-index splits, not independent chronological traffic. The
  step5 plan fixes this split; do not silently amend it after inspecting scores.
  The acquired header contains no timestamps, so no chronological claim is made.
- Controlled synthetic fixtures: a positive binary Markov chain, a parity/XOR
  case with uninformative pair marginals, and a public heavy-tail/cardinality
  family. Generate fresh development/validation/final realizations with frozen
  seeds before comparisons. They explain inference assumptions, not real-traffic
  generalization or privacy certification.

## Representation and queries

Start with a shared, public four-field categorical domain. Protocol/port grouping
and byte/packet bin edges must be specified from schema/public semantics before
examining final records. Missing/unknown handling and clipping are explicit.
Raw IDs/IPs and attack labels are excluded from the initial mechanism.
The frozen config specifies protocol/destination-port groups, total IN+OUT
bytes/packets and public power-of-two bins. The bounded development loader now
validates all 50,000 development rows with zero drops/replacements; no later
record block was parsed. See `DEVELOPMENT_LOADER.md`. The step5 plan freezes
this choice; final-set-driven encoding changes are not permitted.

Primary estimand is conditional COUNT, after public encoding. No numeric byte
SUM claim: reconstructing sums from category midpoints is a different estimand,
and extra private sums require sensitivity/composition analysis.

The public `ton-count-v1` manifest now records 1,200 exact COUNT definitions and
compiled category conditions: 201 development, 135 validation, 864 final.
Whole constrained-field families are disjoint; all four-field queries are final
only. `TON_WORKLOAD.md` specifies the exact split/catalogs/compiler semantics
and hashes. Definitions are recorded, not scored; the broader experiment is
now frozen by the step5 plan. Report arity mixtures, eventual common/rare/zero support diagnostics
and unsupported answers explicitly; no raw support information chose the split.
Only development query answers may guide mechanism design; validation chooses
one prespecified configuration; final is scored once after freezing everything.
The old workload may inform design but is not an untouched evaluation.

## Comparison arms and fairness

1. Corrected full-grid count synopsis, with public-N simplex correction.
2. Fixed noisy low-dimensional marginals plus the **actual pinned MBI estimator**.
3. Generator trained solely on a valid common private input representation,
   with explicit differences from published PrvTel. Reuse architecture ideas,
   not old CIDDS models or old scored selection decisions as new evidence.
4. Existing hybrid allocation design, adapted without presuming it will improve.
5. Optional AIM arm after a separate integration/accounting review. AIM selects
   measurements; Private-PGM estimates a model from them. They are distinct.

First isolate inference: compare independent marginal correction/routing and
MBI using exactly the same private noisy marginal vectors and noise scales.
Report the information/supported queries each can answer. Then perform the
end-to-end arm comparison under matched privacy and retention constraints.
The step3 shared-release compression control uses one full-grid Laplace input
for flat, categorical generator, hybrid and optional full-grid PGM. It is
distinct from the low-dimensional measurement-strategy comparison. See
`GENERATOR_ADAPTERS.md` for exact accounting, API and adaptation boundaries.
The implemented neural arm reuses pinned upstream encoder/categorical decoder
architecture with CE+KL on four categorical fields; it is NOT the original
continuous/correlation PrvTel method. Keep its label explicit before freeze.

Proposed retention caps: 16, 32, 64 and 128 KiB. Serialize model/potentials,
decoding schema, domain dictionaries, public N, bin edges, routing metadata and
any required calibration state. No private input table, generated cache, raw
records or offline answers may be serving dependencies. Over-cap configurations
are ineligible; do not trim them after looking at final accuracy.

MBI's built-in checkpoint is version-bound and contains a pickle tree descriptor.
The new prototype adapters instead write explicit numeric NPZ factors and JSON
metadata, with a fresh-process load-only test. They retain both PGM potentials
and marginal caches and count both complete files. See `COUNT_ADAPTERS.md` for
format restrictions and remaining benchmark requirements. Do not equate JAX
model-size limits with actual archive bytes.

## Privacy alignment

For the initial fixed-marginal comparison, propose pure ideal epsilon 1 and 2,
replacement adjacency for one selected record, public fixed N. For k marginals,
each count histogram has replacement L1 sensitivity 2; positive public weights
w sum to 1; epsilon_i = epsilon_total*w_i; Laplace scale_i = 2/epsilon_i.
Pass actual standard deviations sqrt(2)*scale_i to MBI's weighted loss.
The estimator is postprocessing of those vectors and public metadata.

Publish each arm's complete ledger and distinguish statistical postprocessing
from additional raw measurements. Paired seeded alternatives are experimental
comparisons, not a jointly publishable epsilon-total release. No entity privacy,
sampling amplification, full-source protection or deployable DP claim follows.

AIM uses different mechanisms/accounting. Before including it, audit its pinned
adjacency, total-count handling, epsilon/delta conversion, private selection,
domain preprocessing and public-N adaptation. Do not compare mechanisms merely
because their printed epsilon values match. Do not relabel a reduced debug run
as the default published algorithm.

## Selection, metrics and stop rules

- Proposed seeds: 7, 17, 27, 37, 47, all reported; no best-seed selection.
- Primary validation score: mean absolute count error normalized by public N,
  over the fixed full query workload and all seeds. Eligibility requires complete
  finite answers and the cap; unsupported is not zero. Tie-break complete maximum
  retained bytes, then fixed configuration ID. Select once per cap.
- Report absolute count MAE, median/p95 absolute error, stabilized-relative error
  abs(error)/max(true_count,1), coverage, support strata and query arity. Keep
  seed-level variability separate from query variability; no unjustified CIs.
- Build time includes measured initialization/compilation; report steady query
  latency separately and use direct model marginal inference before synthesis.
- Fixed iteration/tolerance candidates must be chosen using synthetic/development
  checks before final. Do not stop/tune based on final scores.
- If graphical inference exceeds a cap or runtime limit, report infeasibility.
  If hybrid or model-free arms lose, retain the negative outcome.

These rules are now executable in `count_runner.py` with the frozen
grid in `count_runner_config.json`. `COUNT_RUNNER.md` records 44 candidates,
220 seeded jobs per role, actual-byte/coverage eligibility, subprocess/phase
wall limits and per-run plus cross-run final-block guards. All six arms passed
a synthetic-only state-machine smoke; no real plan was frozen in step4.
Primary eligibility uses full PUBLIC query-schema coverage (no final truths);
the triple-only route is consequently diagnostic rather than primary-eligible.
The step5 review accepted this rule, the explicitly labeled pooled comparison
and the resource-limited grid; it made no grid/encoding/selection changes.

## Required before freeze / real-data execution

1. Dataset obtained, attributed, checksum-bound; schema/row-order/split checked.
2. Public encoding, exact workload/family split, supported estimands fixed.
3. All arm adapters, valid input-release mechanism and ledgers reviewed.
4. Stable serving serialization, load-only checks, complete byte accounting done.
5. Bounded parameter/runtime grid and selection rule made executable.
6. Config/code/dependency/input/query hashes recorded in a **new** frozen plan.
7. Development/validation completed, selected configuration sealed; then one
   final scoring pass. New tuning after that needs a new honest protocol.

## Primary sources

- Authors' pinned source: https://github.com/ryan112358/mbi/tree/501b613142644e68eb2f80193dc034ea2d84045c
- Private-PGM paper: https://proceedings.mlr.press/v97/mckenna19a.html
- AIM paper: https://www.vldb.org/pvldb/vol15/p2599-mckenna.pdf
- Pinned AIM implementation: https://github.com/ryan112358/mbi/blob/501b613142644e68eb2f80193dc034ea2d84045c/mechanisms/aim.py

The pinned AIM source warns that defaults can take hours, assumes preprocessed
bounded-cardinality data, and imports pandas in addition to the MBI runtime.
The separate combined count-comparison environment now supports both neural
and MBI tests; no AIM execution is claimed.
