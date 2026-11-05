# Pre-training loss attribution — 2026-10-28

Completed on the same 50,000 CIDDS external-server flows as the reduced
PrivBayes/correlation VAE reproduction. These are offline research controls,
not private releases or held-out accuracy claims. Noise is disabled by the
library's epsilon=0 convention in the no-noise controls.

## Method
1. Original clipped records supply the offline oracle.
2. Keep the empirical joint distribution exactly; replace each byte value with
   the expectation of the upstream uniform-within-bin, rounded-integer sampler.
   This isolates the reconstruction consequence of the 100 uniform byte bins.
3. Fit a no-noise k=1 BN using the same schema, public domains and bounds.
4. Re-estimate no-noise conditional tables on the *existing noisy BN structure*.
   This separates table perturbation from changes to learned structure.
5. Enumerate all 240,000 states of each four-field BN to compute exact expected
   COUNT and SUM(bytes), including fallback marginal behavior for absent parent
   configurations and shorter conditional supports. No Monte Carlo is used in
   these expectations. Validate nonnegative finite probabilities and unit mass.
6. Compare exact noisy expectations against the previously saved 100k and 50k
   sample answers, and retain VAE answers for context.

All 24 protocol/port-group queries are the existing development workload.
Numeric range predicates, other windows, multiple privacy seeds and workloads
with more filters are not covered by this result.

## Concrete example: TCP, destination port 80

| Stage | Expected/observed count | Byte sum |
|---|---:|---:|
| Original records | 3,791 | 414,520 |
| Empirical joint, within-bin reconstruction expectation | 3,791 | 19,917,701 |
| No-noise BN, exact expectation | 3,791 | 19,917,701 |
| Noisy BN, exact expectation | 3,889.35 | 102,427,776 |
| Noisy BN, actual 100k sample estimate | 3,866.5 | 101,413,208 |
| Intermediate 50k sample | 3,988 | 110,513,974 |
| VAE 100k sample estimate | 3,536.5 | 16,146,689 |

For this query, binning increases the expected sum by about 19.50 MB. Keeping
the noisy structure fixed and turning on the noisy tables changes it by a
further 82.51 MB. The 100k sample differs from the exact noisy expectation by
about -1.01 MB. These are signed contrasts along specified controls; absolute
errors must not be added or interpreted as universal percentages of error.
The smaller VAE sum error can be cancellation, not recovery of lost information.

The no-noise and noisy learned networks have the same edges:
bytes→port, port→protocol, bytes→packets. Their serialization/traversal order
differs. Thus there is no edge-selection difference in this seed. Fixed-noisy-
structure and newly learned no-noise query expectations agree to numerical
precision. This does not mean structure noise is harmless in general.

## Across the workload
13 queries have zero original results; 11 are nonzero, including 5 with at
most 50 records. Pooled medians can therefore hide the distortion.

Among 11 nonzero groups, mean absolute byte-sum error is:
- Empirical bin reconstruction: 18.61 MB.
- No-noise BN: 18.61 MB (individual groups can differ despite equal mean error).
- Noisy BN exact expectation: 59.24 MB.
- Noisy BN 100k sample: 59.55 MB.

Among 13 zero groups, noisy BN exact expectations average 4.37 false flows and
1.53 MB per query. No-noise controls produce zero for these queries.

For all 24 groups, the p95 absolute sum change from bin reconstruction is
30.55 MB; from no-noise BN approximation with fixed structure, 0.735 MB; from
noisy tables relative to those fixed-structure tables, 80.40 MB; from sampling
100k rows relative to exact noisy expectations, 3.22 MB. These are contrasts,
not additive error components. The tables' internal support/privacy issues
identified in REPRODUCTION.md remain relevant.

## Interpretation and next decision
For this workload/seed, byte reconstruction and noisy tables are substantial
pre-training bottlenecks. The BN dependency approximation is comparatively
small. A generator-plus-summary method derived from the same distorted private
input should not be expected to restore original byte sums.

Next test public log-spaced/finer near-zero byte bins and an explicitly bounded
sum representation against these uniform-bin controls, with full privacy and
storage accounting. Freeze candidate encodings using development queries;
reserve new predicate templates for final testing. Before a privacy-matched
claim, repair/audit DataSynthesizer's support dependence and budget composition.
Retain generator baselines, but defer selected-histogram implementation until
this representation issue is addressed. Repeat across seeds to test stability.

## Artifacts and reproduction
Machine-readable stages, signed contrasts, query order and both network
structures: research/runs/attribution-7/attribution.json. No-noise descriptions
are alongside it and are evaluation-only. Source artifacts are reused, not
rebuilt or overwritten. Control construction plus enumeration took 4.07 s
inside the script, excluding imports.

```
.venv/bin/python -m research.attribute_loss --run research/runs/privbayes-corr-7 --out research/runs/attribution-new
.venv/bin/python -m unittest discover -s tests -v
```

Seven unit tests pass, including integer-rounding expectation, conditional and
fallback enumeration, probability-mass validation, resource cap and existing
count/sum evaluator checks. Exact enumeration is intentionally capped at one
million states; it is an offline diagnostic for this reduced schema, not a
scalable serving algorithm.

## Follow-up completed
Public log-bin and bounded-sum alternatives have now been tested across five
paired seeds; see REPRESENTATION_RESULTS.md. Log bins reduce reconstruction
distortion, while summary-only is a strong baseline on the narrow workload.
