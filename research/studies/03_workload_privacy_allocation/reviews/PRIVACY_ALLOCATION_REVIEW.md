# Independent workload-aware allocation review — November 4, 2026

Reviewed the public allocation design and emerging implementation before
held-out query scoring. No essential error found for the fixed four-triple
catalog and already-clipped finite input schema.

## Confirmed
- Weights depend only on public query definitions, routing and public cell
  dimensions, not original rows, true errors or privately selected predicates.
- For marginal j, count and sum each receive epsilon_total*w_j/2. Positive
  normalized weights imply total allocation epsilon_total across both vectors.
- Replace-one sensitivities2 and2*byte_cap are conservative valid bounds for
  fixed-size selected archives and fixed public supports.
- Counts are projected to the public-N simplex. Per-byte-bin bounds apply when
  bytes is a dimension; otherwise only the public global byte cap is available.
  This is deterministic postprocessing; it adds no new raw measurement.
- Catalog order and per-marginal RNG streams are stable across policy alternatives,
  so noise coordinates are paired while their scales change with allocation.
- Queries use one fully covering minimum-cell table with lexical ties. This
  prevents double-counting, but is not oracle-optimal routing.

Independent artificial-data checks passed for uniform/frequency/cell-weighted
policies: total budget2 within1e-12, count totals equal public N, zero cell sum
bound violations and supported COUNT/SUM answers. These checks do not prove DP.

## Numerical request
Requested strict rtol=0 in the normalized-weight sum test so NumPy's default
relative tolerance cannot admit avoidable budget drift. The intended weights
already sum to one numerically; this affects malformed external inputs.

## Interpretation limits
The square-root routed-frequency and cube-root frequency×cell-size allocations
are explicit heuristics, not AIM, exact minimum-variance solutions, workload
optimization guarantees or novelty claims. Counts and sums have different
noise scales, and arbitrary predicates aggregate different numbers of cells;
these simple formulas do not solve the full query-error objective.

Marginals are independently measured and corrected. All share public total N,
but overlapping conditional counts and byte sums can disagree. Do not carry
over the earlier one-joint-table claim of global marginal consistency.
The full4D corrected baseline and triple-marginal alternatives each have the
same ideal total epsilon but different measurements and dimensions. The
experiment evaluates that tradeoff, not postprocessing of one common release.

Seeded offline NumPy releases, repeated policy alternatives and five seed
replications are not jointly publishable as epsilon2. Secure randomness,
finite-precision behavior and independent privacy certification remain open.
Reuse of common random numbers across archives makes noise effects correlated;
do not treat archive runs as independent noise repetitions.

Fresh second50k blocks should be disjoint in record position from earlier
first50k experiments. If timestamps overlap because data are not perfectly
ordered, avoid claiming temporal independence. Archive replication with reused
public query templates is not unseen-template generalization. Selection must
be fixed on validation before test scoring and never reselected on test truth.

Coverage, complete retained bytes, each policy's exact epsilon ledger, public
weights, feasibility diagnostics and per-seed errors should accompany results.
Missing latency benchmarks should be disclosed rather than inferred from
construction timing.
