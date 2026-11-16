# Synthetic COUNT uncertainty prototype

Completed November 16, 2026 on `codex/bilol-guardtel-calibration`.
**Invented-data engineering diagnostic, not a real-data experiment, private
release or certified implementation.** This completes the synthetic COUNT
prototype proposed by [the feasibility audit](../13_private_transfer_feasibility/README.md).

## What changed

The new prototype retains a noisy count for every one of the 4,352 public
protocol/destination-port cells, including empty cells. It builds conservative
query intervals from the original noisy counts, uses the public total to tighten
them, and accepts a point only when **every feasible truth** is within the
existing 50% stabilized relative-error tolerance. Inconsistent confidence
regions cause abstention, except for answers known from public domains alone.

Point estimates use standard simplex projection and a public uniform-within-cell
assumption for unresolved predicates. They are diagnostic summary estimates,
not predictions from a newly trained generator. Intervals do not inherit that
uniformity assumption. No prior model, policy, source or scored result changed.

## Fixed public diagnostic

Four invented 20,000-row archives cover concentrated traffic, diffuse traffic,
rare groups and collisions inside OTHER. Fourteen public COUNT queries cover
aligned cells, partial OTHER cells, unretained source ports, and public-domain
tautologies/impossibilities. Forty declared seeds produce paired noise across
the two allocation axes and fixtures: **320 simulated synopses and 4,480 query
decisions**, not 320 independent noise replications. All decisions were written
and hashed before computing the 56 invented-record query truths once.

Only COUNT noise is simulated. Count epsilon=1 or 0.5 follows the COUNT portion
of the future standalone/hybrid ledgers. Generator and SUM allocations remain
unimplemented reservations. This is not a full epsilon=2 experiment or a matched
storage comparison. Count confidence beta=0.05/3 preserves the proposed
three-vector confidence reservation; beta is distinct from DP delta.

## Observed results

The main table excludes the three queries answered from public domains alone.
Denominators are **query/seed/fixture instances**, not independent real queries.

| Simulated COUNT allocation | Ungated answers / serious errors | Compatibility-only veto answers / serious errors | All-truth certificate answers / serious errors |
| --- | ---: | ---: | ---: |
| Future evidence-only count epsilon=1 | 1,760 / 523 | 1,760 / 523 | **488 / 0** (27.7% coverage) |
| Future hybrid count epsilon=0.5 | 1,760 / 544 | 1,760 / 544 | **480 / 0** (27.3% coverage) |

The compatibility-only arm is a **veto-only diagnostic**, not the historical
full simple/learned policy. Points built from these same measurements generally
remain compatible with some feasible truth, so that weaker test rejects none.
The stricter certificate filters many erroneous points but loses coverage.

| Slice | Count epsilon=1 certified answers | Count epsilon=0.5 certified answers |
| --- | ---: | ---: |
| Aligned | 408 / 960 | 400 / 960 |
| Partial OTHER | 80 / 480 | 80 / 480 |
| Unretained source-port predicates | 0 / 320 | 0 / 320 |
| Public-domain queries, shown separately | 480 / 480 | 480 / 480 |

No nontrivial zero-count question was certified. The 320 zero answers per axis
in the public-domain slice are logical impossibilities, not recovered rare or
missing traffic groups. This is an important remaining limitation.

All 320 simulated synopses satisfied the prescribed coordinate-noise envelope;
there were **zero truth-interval misses, infeasible regions or certified serious
errors** in this run. That observation does not prove privacy, a future error
rate, or coverage on real traffic. The ideal conditional guarantee applies to
the bounded-noise event; ordinary seeded floating-point noise here is not a
vetted DP sampler.

## Artifacts and next action

- [Public parameters and success checks](../../../configs/evaluation/synthetic_count_prototype_v1/plan.json)
- [Complete aggregate results, slices, zero/nonzero counts and source hashes](results/summary.json)
- [Method, uncertainty derivation and implementation limits](METHOD.md)
- [Code](../../../src/guardtel/synthetic_count.py),
  [runner](../../../scripts/run_synthetic_count.py),
  [invented-data tests](../../../tests/test_synthetic_count.py)
- [Verification and continuation](verification.md)

Next: **review a vetted noise implementation and the full retained-state privacy
boundary**. The real second-source comparison still requires full acquisition
and validation, model/summary construction, matched budget/storage controls,
predeclared success criteria and a separate frozen query catalogue. SUM/MEAN
remain deferred. This prototype does not satisfy those later steps.
