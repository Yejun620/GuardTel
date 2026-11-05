# Consistency-aware private summaries: fresh archive protocol

Prepared November 4, 2026, before scoring new archive query truths. This is a
new experiment following the completed retention-hybrid study. That earlier
week1 final set has already been scored and is only a historical regression
reference; it is not the untouched final evaluation for this experiment.

## Question and fixed methods
Does enforcing public count and byte-bin constraints improve the utility of
one noisy four-dimensional count/bounded-byte-sum synopsis? Test four methods
on exactly the same signed noisy measurements for every archive and seed:

1. `baseline_clamp`: nonnegative noisy counts; nonnegative noisy cell sums,
   bounded by global byte_cap times the noisy count. No public-N constraint.
2. `simplex_global`: Euclidean projection of signed noisy counts to the
   nonnegative simplex with total public N; sums clamped to [0,byte_cap*count].
3. `sequential`: the same fixed-N count simplex, then cell sums clamped to
   [lower_byte_bin*count,upper_integer_byte_bin*count].
4. `joint`: noise-scale-weighted Euclidean projection of signed noisy count
   and sum measurements onto nonnegative counts, total N and both cell-specific
   byte-sum bounds. Numeric solver details and tolerances must be captured in
   the code freeze before new oracle scoring, not tuned from true errors.

These are postprocessing variants of the same private measurements, not
independent mechanisms. They receive the signed measurements directly, so
joint projection can use the information removed by preliminary clipping.
Do not feed the already-clipped baseline into the joint solver and present
that as projection of the same original measurements.

All overlapping query summaries are deterministic marginals of ONE coherent
joint table. Marginal/shared-total consistency then follows algebraically;
this experiment does not spend new budgets to measure overlapping tables
independently or claim to solve the separate reconciliation problem for them.
Fractional projected counts/sums are allowed; no integer-rounding step may
silently violate the count or bin constraints.

## New archives and role separation
Read the first 50,000 CSV rows, in file order, from each specified ZIP member.
Archive roles are fixed in `consistency_config.json`:

| Role | CIDDS external-server member | First-50k timestamp range inspected |
|---|---|---|
| Development | CIDDS-001-external-week2.csv | March22–24,2017 |
| Validation | CIDDS-001-external-week3.csv | April5–8,2017 |
| Test | CIDDS-001-external-week4.csv | April12–14,2017 |

All three members exist in the locally downloaded official CIDDS ZIP and have
at least50,000 rows. Only ZIP names/headers and the timestamp column were read
to check availability and nonoverlap; no new query truths were computed for
protocol design. These are contiguous archive windows, not random samples or
independent real-world networks. CIDDS is partly emulated. Protection and
results concern the selected fixed-size archive, not every original record in
the complete dataset. No sampling amplification is claimed.

The same public protocol/port-group/bytes/packets schema is retained. Public
protocol categories are TCP,UDP,ICMP,OTHER; destination-port categories are
0,22,53,80,443,OTHER. Bytes clip to [0,1,048,576]; packets to [0,65,536]. Parsing,
units and invalid-value behavior must be fixed and recorded before scoring.
Predicates and sums always use the same clipped values in oracle and synopsis.
Fail on unexpected schema/unit errors rather than silently dropping records.

## Query definitions and public bins
Reuse all1,456 public query definitions in `research/workloads/v1/queries.json`
on EACH archive, with equal weights within each aggregate:728 COUNT queries
and728 bounded SUM(bytes) queries per archive. The previous development/
validation/final labels describe the old template experiment only; this new
experiment splits by ARCHIVE. It makes no unseen-query-identity or unseen-
template claim. Reusing known thresholds/templates on fresh windows is a
replication/generalization test across archives, not a new external benchmark.

Use the existing public log layout with16 base bins,4 near-zero unit bins,
augmented only with original development-query endpoints. Edges must be chosen
without new data or new oracle answers. Check that all query ranges align to
the retained public grids; unsupported queries remain null with a reason,
never zero. No partial-bin interpolation or oracle-informed bin refinement.
The current public thresholds are reused across query labels, so this grid is
expected to cover all1,456 queries; verify schema coverage before raw scoring.

## Privacy mechanism and pairing
For each archive and release seed7,17,27,37,47, construct one fixed-support
4D histogram with counts and bounded byte sums. Under replacement of one
selected flow, count-vector L1 sensitivity is at most2 and byte-sum-vector L1
sensitivity at most2*byte_cap. Independent signed Laplace noises have scales
2/eps_count=2 and2*byte_cap/eps_sum=2,097,152, with eps_count=eps_sum=1.
The ideal composed mechanism has epsilon2,delta0 for one selected archive.

All methods reuse this release. Enforcing public constraints or deriving
marginals does not make additional raw measurements. Seeded NumPy randomness,
floating-point implementation and research oracle outputs mean this experiment
is NOT a deployable private-release system or a certified DP result. If five
separately randomized releases from the same private archive were published,
the budgets would compose; do not describe all five as one epsilon2 release.
Do not silently borrow privacy assurances from the upstream PrivBayes code.

Public N is fixed at50,000. Its assumption is essential: the simplex total
must not expose a private exact archive length. Public bin bounds are integer
half-open intervals; each byte cell is bounded by lo and hi-1, not hi.

## Objective, selection and final evaluation
The predeclared primary objective is:

0.5*mean(|COUNT_est-COUNT_truth|/max(|COUNT_truth|,1))
+0.5*mean(|SUM_est-SUM_truth|/max(|SUM_truth|,1,048,576)).

First inspect development diagnostics using the fixed candidate methods. Any
method/parameter change needs a new versioned freeze before validation/test
truths are read. Select ONE method using mean validation objective across all
five predetermined release seeds. Eligibility requires full query coverage,
finite outputs and the method's specified feasibility diagnostics in every
seed; the baseline is permitted its explicitly weaker constraints. Tie-break
by objective, maximum complete retained bytes, then lexical method name.
Do not select a fortunate seed or quietly discard convergence failures.

Freeze and hash the validation-selected method before computing the test
oracle. On the test archive, report that chosen method plus ALL four predefined
comparators across every seed. Do not reselect a test winner or change the
objective after seeing test results. Retain genuine regressions or no-gain
findings. The test archive becomes used once its truths are scored.

## Measurements and acceptance checks
Report by archive/method/seed: count and sum absolute MAE/median/p95; stabilized
relative metrics separately; the combined objective; supported/total query IDs;
zero/rare/common source-support strata (0,1..50,>50); complete serialized bytes;
construction/projection runtime; retained-only query latency; and solver
iterations/convergence/feasibility residuals. Report cross-seed means and ranges,
not independence-based confidence claims. There is no VAE sampling budget in
this direct-synopsis experiment; serving is deterministic given an artifact.

Storage includes all count/sum arrays, edges, schema/label maps, public N,
clipping and method/decoding metadata. Report feasibility at16/32/64/128/256KiB;
this is a consistency comparison, not equal-size optimization. Persisted caches
and required extra state must be counted. Raw/noisy construction inputs,
original records and oracle answers stay outside serving bundles. Their
separate storage is an offline research dependency, not a private archive.

Diagnostics: nonnegative counts/sums; total-count residual; per-bin lower/upper
sum residuals; unchanged feasible-input behavior; determinism; agreement of
overlapping marginals/shared totals derived from the joint; numerical finite
values; no dependence on raw data inside projection; paired-input identity
across methods; and exact aggregate answers after retained-only reload. Tests
cannot establish a DP proof or prove an accuracy improvement.

## Freeze/provenance
The runner must record this config/protocol and source-code hashes before new
oracle scoring, ZIP/source-member hashes and parsed schema, workload hash,
paired release identifiers, artifact hashes, all candidate results, validation
selection digest and test evaluation digest. Do not overwrite an existing run.
Code/configs/reports may be versioned; raw tables, signed measurements and
oracle answers belong in the ignored research/runs tree. This is a local
engineering freeze, not external preregistration or container attestation.
