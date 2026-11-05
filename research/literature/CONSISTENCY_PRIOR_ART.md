# Consistency postprocessing: primary-source prior-art review

Reviewed November 4, 2026 for the retention study. This note is literature
positioning, not a claim that an external implementation was reproduced. Only
primary paper/publisher/author sources below support literature claims.

## Decision on novelty
Our large gains against nonnegative clamping do **not** establish a new
consistency algorithm. The current contribution is an empirical diagnosis and
engineering adaptation for conditional telemetry counts and bounded byte sums.
A defensible research claim needs stronger comparisons and a narrowly stated
new element, or should be presented as a reproducibility/negative-results study.

| Our component | Established connection | Consequence for claims |
|---|---|---|
| Count projection onto nonnegative fixed-N simplex | Duchi et al., §3, gives the Euclidean simplex problem and threshold form | Standard optimization primitive, not a new algorithm |
| Accuracy improvement through constrained inference | Hay et al. applies consistency inference to noisy histograms | Consistency improves utility is not a new hypothesis |
| Consistent marginals inferred from private measurements | McKenna et al. 2019 estimates a coherent distribution from marginal measurements | Need compare with inference across overlapping marginals; independent table correction is weaker |
| Per-bin lower/upper bounds for bounded SUM | Our particular telemetry feasibility constraints | Plausible application detail; this review has not established that the constraint combination or solver is novel |
| No extra privacy cost for postprocessing | Explicit in McKenna et al. 2019 §2 | No new privacy theorem is supplied by our implementation |

## Primary sources actually opened

### Hay, Rastogi, Miklau and Suciu — PVLDB 2010

[Author-hosted full paper: Boosting the Accuracy of Differentially Private
Histograms Through Consistency](https://people.cs.umass.edu/~miklau/assets/pubs/social/hay2010boosting.pdf)
([author's arXiv version](https://arxiv.org/abs/0904.0942)).

Section 4 constructs hierarchical interval measurements and uses least-squares
inference to enforce parent/child consistency, with a two-pass solution. The
paper also evaluates nonnegativity/integrality treatment and sparse-region
error. These results directly predate our general consistency motivation.

### Duchi, Shalev-Shwartz, Singer and Chandra — ICML 2008

[Official conference full paper: Efficient Projections onto the l1-Ball for
Learning in High Dimensions](https://icml.cc/Conferences/2008/papers/361.pdf).

Section 3 explicitly minimizes squared Euclidean distance under nonnegativity
and a fixed coordinate sum. Its solution has a common threshold, followed by
clamping at zero. Our sorted simplex implementation uses this established
structure; its numerical tests validate an implementation rather than establish
a novel projection method.

### McKenna, Sheldon and Miklau — ICML 2019

[Publisher full paper: Graphical-model based estimation and inference for
differential privacy](https://proceedings.mlr.press/v97/mckenna19a/mckenna19a.pdf)
([bibliographic page](https://proceedings.mlr.press/v97/mckenna19a.html)).

This work treats estimation from noisy low-dimensional marginal measurements,
using graphical models to make inference efficient. It motivates inference
both for accuracy and coherent answers. Section 2 explicitly states replacement
adjacency, measurement sensitivity, composition and postprocessing. Its scope
is much closer to a strong multi-marginal comparator than independently
projecting each measured table and routing queries to only one of them.

### McKenna, Pradhan, Sheldon and Miklau — 2021 preprint

[Author-submitted abstract: Relaxed Marginal Consistency for Differentially
Private Query Answering](https://arxiv.org/abs/2109.06153).

The abstract describes a relaxation of globally consistent marginal estimation
for improved scalability. This matters when interpreting our omitted
cross-marginal reconciliation; this review did not validate or reproduce that
paper's algorithm from its full text, so it is background, not an implemented
baseline or detailed technical comparison.

## A tractable literature-grounded baseline

Implement a clearly labeled hierarchical-count adaptation: publicly order the
joint cells, measure tree counts with sensitivity adjusted for tree levels,
perform hierarchical least-squares consistency, and compare the resulting leaf
counts with our flat-count projection. Hay et al. §4 is the source for the
measurement/inference strategy, not for our SUM extension or four-dimensional
ordering.

For our experiment, declare the public cell order/tree branching, replace-one
sensitivity, public-N handling, count/SUM budget split, bin-bound correction,
full retained state and every source-code deviation **before** scoring. If sums
are measured directly at leaves, label that as a hybrid baseline adaptation.
If hierarchical sums are added, their own sensitivity/accounting must be derived.
Do not call either exact published numerical reproduction.

This baseline is an implementation recommendation, not an assertion of expected
improvement: flattening four dimensions changes range locality, and more
measurements consume sensitivity. Its value is testing whether our gains survive
an established measurement-and-inference approach rather than a weak clamp-only
comparator. A future Private-PGM comparison is still desirable for overlapping
marginal policies; a hierarchical baseline does not replace it.

## Safe report language

“Using established constrained-inference ideas, we evaluated public-total and
bounded-byte feasibility corrections in a reduced telemetry-retention pipeline.
The corrections substantially improved the tested clamp-only synopsis on
additional CIDDS record windows. We do not claim a new consistency algorithm.
The retained generator/summary hybrid and public allocation heuristics did not
establish an advantage over the stronger tested alternatives.”

Avoid “novel consistency-aware private summaries,” “first use of consistency,”
“optimal private allocation,” “Laplace maximum-likelihood joint projection” or
“certified end-to-end DP.” The joint solver minimizes weighted L2; Laplace
likelihood corresponds to an L1 measurement loss. Counts remain fractional,
fixed N must be public, and seeded/floating-point experiments are not deployment
privacy guarantees.

## Remaining evidence gaps

A complete novelty search for the exact joint count/bounded-SUM constraint set
has not been performed. No claim of absence in the literature is justified.
We have not reproduced Private-PGM, relaxed marginal inference, an optimized
matrix mechanism, or a literature-standard workload-selection algorithm. Our
workload weighting formulas alone are not a substitute for those comparisons.
A new empirical contribution could still be conditional-query failure
attribution, full artifact accounting, or a robust telemetry-specific tradeoff,
but it needs primary-source positioning and broader comparative evidence.
