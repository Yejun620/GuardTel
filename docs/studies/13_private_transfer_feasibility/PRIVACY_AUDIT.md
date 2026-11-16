# Retained-pipeline privacy audit — November 16, 2026

**Decision:** current artifacts are not private and cannot be relabeled as a
private PrvTel improvement. A new ingest mechanism is required. The new work in
this folder is an audit and public analytical planning, not a private release,
accuracy experiment, certification or execution freeze.

## Retained assets and dependencies

| Asset in the current method | Raw-data dependency | Required change for a private mechanism |
| --- | --- | --- |
| Tree topology | Pairwise empirical MI selects edges in `tree_generator.fit` | Public fixed topology, or selection based solely on already-private measurements |
| Marginal and conditional tables | Exact counts and observed-only keys disclose mass and support | Full public support plus a budgeted count mechanism; sparsification only after sanitization |
| Numeric decoder bin means | Exact raw within-bin sums/counts | Public bin midpoints or separately budgeted private moments; never retain old raw means |
| Exact evidence count/byte/duration sums | Exact group statistics | Budgeted count/normalized bounded-sum vectors |
| Evidence maximum duration | Raw observed maximum | Replace with a public engineering cap, or design/account a separate private bound mechanism |
| Primary PrvTel checkpoint and preprocessors | Existing nonprivate training, vocabularies and fitted transforms | Cannot reuse as private; rebuild solely from a reviewed private input/release |
| Learned gate weights, cutoff and auxiliaries | Historical exact-label calibration and nonprivate outputs | Fixed independent public-development priors, or separately private training/calibration; record provenance |
| Simple threshold 0.02 | Inherited earlier development choice | Freeze as a public prior before a new protected archive; do not fit against its exact labels |
| N, domains and bin/cap choices | Safe only when declared public in the privacy model | Fix independently of protected values; total recordwise mapping, no raw-dependent row dropping |
| Dataset hashes, row IDs, logs and exact utility scores | Can reveal private input identity or accuracy labels | Research-private channels; release only public-code/schema metadata and private-output hashes |

Code evidence: [tree fitting](../../../src/guardtel/tree_generator.py),
[exact evidence](../../../src/guardtel/retained_evidence.py),
[current policy composition](../../../src/guardtel/simple_evidence.py),
[original pinned-path audit](../../PRIVACY_AUDIT_2026-10-30.md).
These findings concern our current artifacts and pinned/default execution,
not a refutation of the PrvTel paper's theorem or every configuration upstream.

## Privacy scope and budget fairness

The draft protects one selected flow under replacement in a fixed public-size
N=20,000 archive. It does not protect a user/IP, all flows from a device, or the
entire source corpus. No sampling amplification is assumed. Public deterministic
clipping preserves the neighboring-record relation but changes query estimands.
Publish original-versus-clipped utility separately on a public benchmark; a
certificate for clipped statistics is not a certificate for the original sums.

Count histograms have replace-one L1 sensitivity 2. With public nonnegative byte
and duration caps, each normalized weighted-sum vector also has sensitivity 2.
The concatenated count/byte/duration vector has sensitivity at most 6. A fixed
public star with seven joint-count tables has combined sensitivity at most 14.
These are our applications of the Laplace/composition principles, under the
stated model—not an implemented guarantee or a novel privacy theorem.

Two axes must be distinguished:

- **Operational fixed-total-budget comparison:** generator-only receives the
  entire epsilon=2, evidence-only receives the entire epsilon=2, and a hybrid
  splits epsilon=2 across its generator and evidence measurements. Comparing
  generator epsilon=2 plus evidence epsilon=2 against generator epsilon=2 would
  be unfair: the hybrid consumed 4.
- **Shared-release diagnostic:** all policies postprocess the same epsilon=2
  release. A shared count vector is charged once. This isolates retained
  information loss but is not an independently optimized standalone allocation;
  generator/evidence errors are correlated, not independent noise replications.

The public scenarios specify both axes in [plan.json](../../../configs/evaluation/private_transfer_feasibility_v1/plan.json).
Repeated raw-data mechanisms compose. Multiple models or samples from one
sanitized release are postprocessing, not independent private releases.

Postprocessing protects outputs only when every protected-data dependency has
already been privatized. It cannot sanitize a raw-trained model retroactively.
Projection/nonnegative consistency may improve private counts, but confidence
intervals must remain valid for the actual retained noisy/preprocessed values;
do not silently recenter an unchanged noise radius on a projected estimate.

## Veto is weaker than certification

The current `contradicts` rule rejects a prediction only if no truth in a
feasible interval could be within tolerance. Passing that rule means that at
least one feasible truth is compatible. It does not establish correctness for
all feasible truths. For example, estimate 50 passes the veto for interval [0,100]
but is a serious error if the true answer is 0.

A confidence-aware certificate must require both definedness and correctness
for every feasible truth. For tolerance tau in (0,1), an estimate x is certified
against nonnegative interval[L,U] only if

`U - tau*max(U,1) <= x <= L + tau*max(L,1)`.

For MEAN, a positive lower count is also required. Noise can remove the ability
to distinguish empty from rare groups, so current exact-zero/undefined-answer
handling cannot simply be reused. A private fallback is an approximate noisy
answer with uncertainty, never an exact-summary answer.

## Public analytical feasibility result

The calculation reads no archive. It uses public 4,352-cell dimensions,
epsilon=2, N=20,000, hypothetical normalized means/supports, and a simultaneous
measurement-noise failure probability beta=0.05. For the hybrid's independent
generator/evidence split, counts use epsilon=0.5 and each normalized sum 0.25.
Ideal Laplace count scale is 4 and sum scale 8. A union bound across three vectors
gives approximately 49.89 count units and 99.78 normalized-sum units per cell.

For a single-cell noisy sum/count ratio, on the bounded-noise event,

`absolute normalized error <= (r_sum + theta*r_count)/(n-r_count)`,

where theta and n here are public hypothetical true mean/support scenarios,
not available serving features. The following conservative sufficient supports
would make this bound at most 50% relative error:

| Hypothetical mean / public duration cap | Evidence alone, full budget | Hybrid, split budget | Shared-release diagnostic |
| --- | ---: | ---: | ---: |
| 0.001 | 99,857 | 199,714 | 99,932 |
| 0.01 | 10,054 | 20,107 | 10,128 |
| 0.1 | 1,073 | 2,146 | 1,148 |
| 0.5 | 275 | 549 | 350 |

Many rows exceed the entire 20k archive or are far above rare-group support.
Unions of cells can have still wider bounds. These conservative sufficient
conditions are **not impossibility lower bounds**, predictions of actual test
accuracy, or evidence that every private estimator fails. Tighter mechanisms,
different public caps/workloads and better uncertainty calculations may help.
Clipping changes must not be selected from a scored test or hidden as accuracy
improvements on a different estimand.

Three distinct quantities must remain separate: ideal DP delta=0, measurement
confidence failure beta=0.05, and the earlier descriptive 5% answered serious-error
target. None is interchangeable with another. Public numerical/fabricated-data
checks validate code and arithmetic, not privacy by testing.

## Implementation and release gates

Do not add ordinary floating-point Laplace draws and claim certification. Use
a vetted implementation, explicit randomness/finite-precision assumptions and
independent mechanism review before real protected-data release. Mechanism
seeds must not be fixed or published; generation seeds after sanitization may
be fixed for reproducibility. Maximums, vocabularies and calibration are part
of the same audit as model weights.

Exact oracle labels, exact evaluation scores and raw-dependent method selection
are separate release channels. On a public benchmark they may support an
empirical paper, but that complete research output is not an epsilon=2 private
release. For private production evaluation, use independent public evaluation
data or account separately for private validation outputs/selection. This
proposal does not retroactively privatize earlier public/nonprivate experiments.

**Next bounded action:** a synthetic-only COUNT mechanism and confidence-interval
prototype under the draft ledger. Hold real private MEAN/SUM experiments and
claims until weighted-sum uncertainty, clipping and all release channels are
resolved. The separate dataset audit is a compatibility gate, not authorization
to skip this design work.

## Primary sources

- [Dwork and Roth, 2014](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf),
  Proposition 2.1, Theorems 3.6/3.8 and composition: postprocessing, Laplace noise,
  simultaneous error bounds and budgets. Sensitivity/ratio applications above
  are our derivations.
- [Mironov, 2012](https://www.microsoft.com/en-us/research/wp-content/uploads/2012/10/lsbs.pdf):
  finite-precision noise implementations need more care than the ideal formula.
- [PrvTel, NSDI 2026](https://www.usenix.org/conference/nsdi26/presentation/zhou-yajie):
  the original system's private-retention objective is the comparison context.
