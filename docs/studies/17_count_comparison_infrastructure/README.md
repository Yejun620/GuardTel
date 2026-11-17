# COUNT comparison infrastructure

November 17, 2026, `codex/bilol-guardtel-calibration`.
**Implementation and invented-target smoke completed.** The fixed
[ToN cohort](../16_ton_v2_source_ingest/README.md) was not consumed by this smoke.
The subsequent [construction-only step](../18_ton_count_candidates/README.md)
built its unscored candidates once; scientific query/criteria freeze and scoring
remain pending.

## Implemented

- A public fixed-star generator with seven protocol/child count tables, full
  public support and public numeric-bin midpoints. No raw MI topology, observed
  support dictionary or fitted within-bin mean is retained.
- Noisy count summaries with exact rational point projection, integer confidence
  intervals and exact rational all-truth acceptance.
- Four arms: generator alone, summary alone, simple plus summary, and learned
  plus summary. The learned arm uses the unchanged historical NF-UNSW public
  rule and two public synthetic outputs, with no target calibration.
- Shared hybrid measurements and identical post-sanitization generator samples
  for the simple/learned comparison. Separate fresh-process workers read only
  their allowlisted retained inputs, public queries and reviewed source files.
- Durable measurement charges before invocation, failure preservation, common
  resource caps, artifact/source binding and all-decisions-before-labels seals.

The actual OpenDP 0.16.0-backed smoke used **invented target rows**, eight software
COUNT queries and the historical public synthetic prior. It did not call an
oracle or publish accuracy/coverage results. Identity/no-noise backends occur
only in invented-data unit tests, never as a CLI option for private data.

## COUNT-only budget revision

The earlier draft reserved budget for SUM/MEAN vectors. This **unfrozen** revision
uses the entire epsilon=2 candidate budget for the COUNT mechanisms actually
constructed; it changes no previous scored experiment.

| Arm | Generator epsilon | Summary epsilon | Total candidate epsilon |
| --- | ---: | ---: | ---: |
| Generator alone | 2 | 0 | 2 |
| Summary alone | 0 | 2 | 2 |
| Simple plus summary | 1 | 1 | 2 |
| Learned plus summary | 1 | 1 | 2 |

Seven-table vector sensitivity is 14, with 34,560 coordinates. Summary vector
sensitivity is 2 over 4,352 coordinates. The tested geometric scales were
7 / 1 / 14 / 2 for full-generator / full-summary / hybrid-generator /
hybrid-summary. Summary confidence uses beta=1/20 and conservative integer
radii 18 / 36. This is different from the earlier three-vector reservation;
its old synthetic results are not silently reused as evidence for this path.

The two hybrid policies reuse the same release. Independently publishing the
full-generator, full-summary and hybrid releases composes to nominal epsilon=6,
not jointly epsilon=2. The additional diagnostic below reuses the hybrid
summary and adds no raw-data measurement. These are conditional component
allocations; `contrib`, integration and historical-public-output limits remain.

## Important design finding: a stronger summary baseline

The same-state **adaptive interval summary** diagnostic chooses an answer
directly from the all-truth acceptance interval. If any generator prediction
could pass that certificate for a given summary interval, this model-free
diagnostic can also produce a passing answer. It therefore contains the hybrid
certificate coverage on identical summary state. The implementation checks this
invariant, along with identical summary identities and hybrid sample hashes.

This is an algebraic implication of the chosen certificate, **not a measured
result on ToN**. It does not imply lower absolute error, dominance across
independent privacy allocations/noise draws, or validity outside the confidence
event. It does mean that a claim of generator necessity cannot rely on comparing
against a weaker summary point rule. The future protocol must keep this
diagnostic and justify any generator contribution honestly.

## Resource controls and actual smoke accounting

| Role | Retained inputs + conservative source closure | Known staged disk, including measured runtime/constructor packages |
| --- | ---: | ---: |
| Generator alone | 359,364 bytes | 267,865,312 bytes |
| Summary alone | 117,699 bytes | 267,623,647 bytes |
| Simple plus summary | 394,373 bytes | 267,900,321 bytes |
| Learned plus summary | 1,568,819 bytes | 269,074,767 bytes |
| Adaptive hybrid-summary diagnostic | 117,710 bytes | 267,623,658 bytes |

All fit the common **2 MiB retained-file cap**, **300 MiB known staged disk cap**
and **256 MiB serving-worker peak RSS cap**. These are equal constraints, not
equal byte counts. Public learned-prior files cost 1,174,167 bytes and are charged
only where used. Its historical training compute is **unknown**, not zero.
Target calibration is absent. Constructor packages occupy about 237 MB locally;
the interpreter/stdlib are separately inventoried and charged to every role.
The combined constructor peak is reported separately from serving workers.

This is not an attested deployment image or a complete lifecycle efficiency
comparison: system libraries and historical prior-training compute remain open.
Timings/RSS are invented-workload engineering measurements, not production
benchmarks. The full eight-field generator also spends budget on numeric tables
unused by this COUNT catalogue; the future freeze must justify that scope or
add a COUNT-specialized generator control before making superiority claims.

## Read next

- [Method, worker boundaries and scientific limits](METHOD.md)
- [Unfrozen implementation plan](../../../configs/evaluation/count_comparison_v1/plan.json)
- [Actual library-backed infrastructure record](results/infrastructure.json)
- [Core generator/summary/policies](../../../src/guardtel/count_comparison.py)
- [Fresh worker](../../../src/guardtel/count_comparison_worker.py),
  [invented-only controller](../../../scripts/run_count_comparison_smoke.py),
  [tests](../../../tests/test_count_comparison.py)
- [Verification and next gates](verification.md)

Next freeze an honest scientific comparison: include the stronger summary
diagnostic, settle generator scope and cost/accuracy criteria, bind the preserved
ToN cohort, and reserve fresh queries excluding all 2,264 prior definitions.
Real measurement construction and scoring must use their separate reviewed
protocol and controller. This CLI deliberately has no real-data input option.
