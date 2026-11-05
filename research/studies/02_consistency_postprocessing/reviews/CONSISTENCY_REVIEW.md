# Independent consistency-method review

November 4, 2026. This review concerns the retention study, not GuardTel's
Answer/Abstain gate. It changes no frozen old experiment and computes no
held-out query answers.

## Public constraints are justified

The previous full-grid code clamps a cell's sum into [0, cap*count]. For an
integer byte bin [lo, hi), stronger constraints are already public:

```
count >= 0
lo * count <= byte_sum <= (hi - 1) * count
sum(all counts) = public N
```

The final bin's edge is cap+1, so the same rule covers the clipped maximum.
A zero-count cell must have zero sum. The fixed total is justified only under
the explicitly public fixed-size archive/replace-one model. It must not expose
a confidential raw count under add/remove adjacency. Fractional projected
counts give a feasible convex relaxation, not an exact integer reconstructed
table. No original rows are recoverable from these constraints.

## Pairing and controls

Use one SIGNED noisy count vector and one signed noisy sum vector per archive
and release seed, then apply all postprocessors to exactly those vectors.
Previous saved clipped artifacts discarded negative/oversized measurements;
postprocessing them cannot recover that discarded information. A fresh paired
release is required to test signed-input correction fairly.

The recommended fixed controls are: previous global-cap clamp; public-N count
simplex plus global-cap sum clamp; count simplex plus bin-bound sum clamp; and
joint weighted count/sum projection. Renormalizing positive counts is different
from Euclidean simplex projection and should not silently substitute for it.
Keep source data, supports, cap, budget and query coverage identical.

All overlapping query marginals should be derived from ONE corrected joint
count/sum table. Their shared totals then agree by construction, within floating-
point tolerance. Independently projecting separately measured marginals would
require additional consistency constraints and separately composed privacy
accounting; this implementation does not solve that different problem.

## Numerical algorithm review

I independently inspected consistency.py and its tests. The joint objective is
one half the sum of squared count/sum discrepancies divided by their mechanism
noise scales. This is a convex inverse-variance L2 projection, not the Laplace
maximum-likelihood estimator (which would use L1). Scales must be fixed from the
public mechanism, never chosen using held-out truths.

Normalizing counts/sums by their noise scales makes each cell a 2D wedge. The
implementation projects a shifted measurement onto the lower ray, upper ray,
or interior. For a multiplier on total count, projected count mass is monotone;
bracketing and bisection enforce public N. This is appropriate for the declared
objective and avoids a large ill-conditioned generic optimization problem.
N=0 and one-byte bins are handled explicitly. Last-bit rescaling of counts and
sums together preserves their cone, followed by a boundary clamp for roundoff.

I found no substantive algorithmic error under the intended finite mechanism
scales. Independent stress verification ran 100 random 48-cell cases, with
signed measurements, singleton and high-byte bins, and varying public totals.
Every result was nonnegative, within per-bin bounds, approximately idempotent,
and no worse than sequential correction in its OWN weighted objective. Maximum
count-total residual was 1.82e-12; largest joint-minus-sequential objective gap
was negative (about -2.91e-11). These are numerical checks, not an accuracy proof.
The agent's independent dense two-cell search and exact feasible-identity tests
provide complementary checks.

The code is not hardened against arbitrary near-overflow floating-point input.
Very large finite values can overflow intermediate squares/brackets; real run
inputs should be finite and use the stated scales, and diagnostics/failures
must be retained rather than hidden. Solver feasibility does not guarantee a
query-accuracy improvement. Joint projection can shift counts to match a noisy
sum, potentially harming counts while improving its own objective.

## Privacy interpretation

Under replace-one flow adjacency with fixed public support, count-vector L1
sensitivity is at most 2 and clipped-sum-vector sensitivity at most 2*cap.
Independent ideal Laplace vectors with epsilon1 each compose to epsilon2 for
one release. Their true statistics are related, while injected noise can still
be independent. Public deterministic correction of one valid release adds no
privacy loss in the ideal model.

This does not repair an earlier unsafe release, make raw-derived domains public,
erase other release costs, or certify fixed seeded NumPy randomness. Finite
precision, secret secure entropy, side channels and end-to-end access isolation
remain unaudited. Publishing multiple experimental raw-derived releases composes
their costs; it is not a free public comparison at epsilon2. No user/IP-level
privacy or sampling amplification is established.

## Fresh-window evaluation requirements

The old final set is already scored; improvement there is regression/development
evidence. Select fresh archive members/windows using public filenames and time
boundaries before computing query truths, and record hashes. Reusing public
queries on fresh windows is archive replication, not new unseen-query-identity
holdout. Windows of the same dataset are not arbitrary-network generalization.

Freeze algorithms, noise scales, public bins, solver tolerances, metric floors,
seeds and any method-selection rule before held-out oracle access. Choose or tune
weights only on designated development data. Never use held-out truth to choose
bin edges, tolerance, privacy budget or convenient support distributions.
Report COUNT and SUM separately as well as any declared combined metric; include
zero/rare/common groups and coverage. Structural coherence does not imply all
filtered groups are accurate.

## Required integration checks

- Same signed-release hash and paired seed for every method.
- Finite outputs, nonnegative counts, public-N mass, bin-bound sum residuals.
- Zero-count sums vanish; noisy-input residuals and correction distances saved.
- All overlapping marginals agree with the common corrected joint totals.
- Serialization/reload reproduces answers without source or signed measurements.
- Full serving bytes include counts/sums, bins, label maps, public N and metadata.
- Report solver iterations, failures, runtime and complete sizes separately from
  utility. Never suppress nonconvergence or oversized configurations.
- Preserve all seed-level results, including negative findings; repeated noisy
  seeds on one source window do not constitute independent archive replications.

## Review conclusion

The direction is justified as a controlled experiment because these additional
constraints are public, mathematically necessary and previously unenforced.
The implementation is suitable for the declared research-scale numerical test.
It remains a utility hypothesis, not a novelty result, deployment-ready privacy
mechanism, or guarantee that query errors decrease.

## Integrated runner review before oracle scoring

I inspected consistency_experiment.py and consistency_config.json after their
freeze and before receiving any new oracle results. No essential selection or
oracle-separation bug was found. The runner uses the same signed input per
archive/seed across all methods, verifies the source archive at construction,
serializes/reloads before predictions, checks required constraints and coverage,
and chooses a method on validation before reading test truths. Parsed-source
hashes/provenance are compared when the evaluator later reloads each archive.

The runner deliberately reuses all1,456 public templates on each fresh archive;
old split labels are not treated as fresh template holdout. Its three-field
marginal checks derive answers from the same joint table and compare against
full-cell answers. It does not independently measure extra noisy marginals.

Reporting gaps are nonblocking but should be disclosed or filled from the
frozen predictions/oracles: the protocol requests median and separate
stabilized-relative components, storage-cap feasibility and retained-only query
latency, whereas the main evaluator records MAE/p95, combined objective, bytes
and projection runtime. A supplementary analysis can compute missing metrics
without changing algorithms or selections. Query latency must be measured or
labeled absent, never inferred from projection runtime.

The plan hashes config/code/workload/ZIP, but does not hash this review or the
protocol Markdown itself. The embedded frozen plan/config is therefore the
controlling executable specification; do not imply every later prose edit is
covered by its digest.

The same RNG seed on each archive gives common random numbers across archive
roles (same supports/dimensions). This is useful pairing but makes noise effects
across windows correlated. Do not treat the three archive windows as independent
noise replicates. It is also not a jointly publishable private system: reused
noise across datasets can expose differences, in addition to the already
acknowledged fixed-seed limitation. No production or composed-publication DP
claim is justified by this research runner.
