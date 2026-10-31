# PrvTel privacy audit and the internal smoke variant — October 30, 2026

The native noise path is **not approved for an end-to-end DP claim**. Dependency
compatibility passed earlier; that did not validate privacy. This review leaves
the pinned upstream source unchanged and defines an explicit project variant
for a 2,048-row, two-epoch internal pipeline check.

## Findings in the pinned code

| Finding | Evidence | Consequence |
|---|---|---|
| Fixed mechanism seed | `DataDescriber.py:73,84,142,174,179`; original entry does not override seed 0 | Noise is deterministic for a fixed input; do not claim finite-epsilon DP from this default execution. |
| Observed domains and bounds | `AbstractAttribute.py:39-51,95-103`; entry supplies neither public domains nor ranges | Exact minima, maxima and categories enter description JSON; noise on probabilities does not protect them. |
| Observed metadata | `DataDescriber.py:225-268`; `AbstractAttribute.py:26` | Row counts, key detection, missing rates and type/category choices can be data dependent. |
| Multiple budgets | `DataDescriber.py:167-182` | Marginals receive epsilon, network epsilon/2, conditionals epsilon/2: nominal allocations sum to 2*epsilon. This is not a valid system bound while the other findings remain. |
| Unspecified adjacency and sensitivity | installed `lib/PrivBayes.py:calculate_sensitivity,get_noisy_distribution_of_attributes` | Do not mix record replacement with add/remove formulas without a derivation. Observed binary flags and maximum bin IDs also affect the native mechanism. |
| Raw-derived artifacts | original preprocessing CSV and the compatibility wrapper's input/processed copies | An experiment folder is not a private serving bundle. |
| Prior non-private state | embeddings, ANN dictionaries, transforms and checkpoints from old runs | It cannot become DP by adding noise to later generated records. |

These are findings about this pinned/default execution, not a claim that every
possible configuration of PrvTel or PrivBayes has the same behavior. No upstream
package upgrade was made. The currently published DataSynthesizer source also
explicitly warns that fixed seeds disable its privacy guarantee; it differs from
our pinned package and is not silently substituted.

## Explicit variant admitted for the internal experiment

Mechanism identifier: `public_schema_privbayes_replace_one_v1`.
Configuration: `configs/nf_unsw_nb15_v2/public_schema_privbayes_smoke_v1.json`.

- Protect one **selected flow record** under replacement in a fixed-size table
  of 2,048 rows. This is not user/IP-level privacy, and no sampling amplification
  or protection claim for the entire original archive is made.
- Eight public field names, integer types, no candidate keys. Recordwise public
  binning/clipping maps invalid/missing/negative values to fixed values. Ports
  use public intervals including singleton 53 and 443; protocol covers 0–255;
  five numeric fields use log2 bins over [0, 2^32-1]. These are fixed engineering
  policies, not empirically inferred bounds or claimed field-standard maxima.
- All category lists, bin ranges and table dimensions are public. Full public
  Cartesian support is used even if a category never occurs in the raw sample.
- The native bundled describer, degree-one greedy BN selection and generator
  are reused through the audited dependency adapter. Source is not modified.
  The changed public-domain handling, allocations, MI bound and joint-count
  noise are explicit project adaptations, not exact paper reproduction.
- Marginal noise and network selection use fresh entropy via `seed=None`.
  Joint-count noise uses a separate `default_rng()` with fresh entropy. Mechanism
  seeds are not persisted. Seed42 is used only after sanitization, for sampling,
  Word2Vec, VAE training and generation; those stages do not read raw data.

## Analytical accounting, with explicit assumptions

The intended single-mechanism allocation is **epsilon 2.0, delta 0** in the
ideal randomized mechanism. This is a derivation for this variant, **not an
independent certification of the implemented floating-point system**.

1. **Marginals: epsilon 0.5.** Replacing a row changes a full normalized marginal
   histogram by at most 2/n in L1. Allocate 0.5/8 per column. Each probability
   cell therefore gets Laplace scale `2*8/(2048*0.5) = 0.015625`. All values are
   present after recordwise sanitization, so the denominator is the fixed n.
2. **BN selections: epsilon 0.5.** For empirical discrete MI in natural-log
   units, `0 <= MI <= ln(n)`. Hence `ln(2048)` is a loose, data-independent global
   sensitivity upper bound under replacement. The native exponential mechanism
   is given this bound, replacing its observed-binary sensitivity branch. Its
   seven sequential selections each consume at most `0.5/7`. Root choice is
   independent of records. This deliberately conservative bound may reduce utility.
3. **Conditionals: epsilon 1.0.** A degree-one network requires seven joint
   tables, including the first root/child table reused for the root distribution.
   Each full count vector has replace-one L1 sensitivity <=2. Allocate 1/7 per
   table and use Laplace scale `2*7/1 = 14`. Conditional normalization and
   clipping negative noisy counts are postprocessing.
4. Composition gives `0.5 + 0.5 + 1.0 = 2.0` for one run under the stated model.
   The conditional tables may depend on the preceding private BN structure;
   the bound is uniform for every possible structure, so adaptive composition
   applies. Sampling and VAE/embedding/normalization on only that output add
   no privacy loss by postprocessing. **No DP-SGD claim is made.**

The derivation assumes ideal random sampling/arithmetic. Finite precision,
implementation side channels, a hardened privacy RNG, and independent review
remain open. Testing cannot prove DP. Machine-readable results therefore retain
`privacy_guarantee_claimed=false`, alongside the conditional analytical budget.
Repeated independent preprocessing of the same protected data would compose;
do not report each fresh run as if the other releases had not happened. CPU unit
tests use fabricated records and are not releases of the research dataset.

## File and evaluation boundary

Raw sample, raw bin encodings, original-row indices, original-input hashes and
offline exact-query metrics stay in `private/`. Training accepts only the
hashed `preprocess/synthetic.csv` and its completed mechanism manifest.
A process-local Python audit hook rejects opens under project `data/`, run
`private/`, and unapproved preprocessing siblings. This is an executable access
check plus code review, not an OS sandbox for hostile native extensions.

All embeddings, transforms and ANN vocabularies are fitted anew using only the
sanitized input. The existing non-private checkpoints are not reused. A minimal
retained-artifact candidate excludes raw data, reference CSV, training parquet,
raw oracle metrics and logs. It is an internal candidate, not an external release.
Development queries may be compared by the isolated offline evaluator. The 96
frozen final queries are not read or evaluated.

Ten CPU regression tests passed before admitting the GPU stage: public support,
recordwise clipping and singleton ports, replace-one histogram sensitivity,
unsupported adjacency/budget rejection, fresh-noise metadata checks, raw-read
denial, and existing dependency/import/IP/output-protection checks.

## Sources

- Local source is pinned by `configs/prvtel_privbayes_compat.json`; the audit JSON
  also hashes the variant, schema, boundary and experiment code before launch.
- [Dwork and Roth, The Algorithmic Foundations of Differential Privacy (2014)](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf), Proposition 2.1 and Sections 3.3–3.5: postprocessing, Laplace/exponential mechanisms and composition. The application and sensitivity bounds above are our derivation.
- [DataSynthesizer current DataDescriber source](https://github.com/DataResponsibly/DataSynthesizer/blob/master/DataSynthesizer/DataDescriber.py): fixed-seed warning; viewed October 30, 2026, not used as a package replacement.
