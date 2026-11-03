# V2 preprocessing review and sequential GPU plan — October 31, 2026

This is an internal PrvTel-based research variant, not unchanged paper
reproduction or a certified DP release. The v1 implementation and its results
are preserved. The native pinned submodule and installed packages are unchanged.

## 1. Public domain and range changes

Eight CPU cases were fixed before reading their results: the v1 wide-domain
control and three v2 policies, each at 2,048 and 20,000 rows. Input positions
are fixed independently of values; the full existing 20k development archive
is reused at n=20,000.

- Protocol is publicly grouped into TCP(6), UDP(17), and OTHER. OTHER is decoded
  by resampling over the remaining public protocol IDs, never creating TCP/UDP.
  Individual rare-protocol fidelity is therefore explicitly sacrificed.
- Port intervals cover the full 0–65535 range, while retaining singleton DNS53
  and HTTPS443 and fewer public groups overall. This is a coarsened workload.
- Numeric log bins use predeclared engineering caps. Two byte policies cover
  [0,2^24-1] or [0,2^20-1]; packets [0,2^16-1], duration [0,2^24-1]. These are
  public experiment policies, not observed quantiles or field-standard limits.
- Original byte sums remain the utility reference. Clipping bias is recorded
  separately; evaluating only clipped truth would hide loss.
- A sparse threshold is applied only to already-noisy marginals. Its public
  alpha=0.01 is a utility parameter, not a DP delta or a formal false-positive
  guarantee after native normalization. Root sampling uses the same sanitized
  marginal. No raw-support filtering is allowed.
- Noisy joint matrices are reconciled to those sanitized marginals by iterative
  proportional fitting, with an independent-marginal fallback if convergence
  fails. Thresholding, reconciliation and fallback are postprocessing and never
  consult raw records. Fresh Laplace noise is still used on full public support.

## 2. Sensitivity derivation and budget accounting

The protected object remains one replacement in a fixed public-size record
table, not a user/IP or an entire original archive. The prior ln(n) MI bound was
valid but extremely loose. For counts c summing to fixed n,

`H = ln(n) - sum(c*ln(c))/n`, with `0*ln(0)=0`.

Replacing one observation moves one count between two bins. The increments of
`f(c)=c*ln(c)` lie between 0 and `a_n=n*ln(n)-(n-1)*ln(n-1)`; their difference
has magnitude at most a_n. Thus `Delta H <= a_n/n`. Applying the triangle
inequality to `I(X;Y)=H(X)+H(Y)-H(X,Y)` gives the data-independent bound

`Delta MI <= min(ln(n), 3*a_n/n)`.

The implementation uses `log1p` to calculate the bound. It does not branch on
observed binary categories. At n=20,000 the bound is below 0.002 instead of
ln(20,000) ~9.90. Exhaustive small 2x2 contingency-table replacement checks are
sanity tests for the implementation, not a proof by testing; the derivation
above is the justification under the stated adjacency.

Two epsilon allocations are predeclared, both totaling 2:

| Policy | Marginals | Network | Joint tables |
|---|---:|---:|---:|
| grouped_16m / grouped_1m | 0.5 | 0.5 | 1.0 |
| grouped_16m_marginal | 0.9 | 0.2 | 0.9 |

The network allocation is split over seven adaptive selections. Marginal
replace-one normalized-histogram sensitivity is 2/n. Each of seven joint count
tables has sensitivity 2; no extra privacy budget is spent reconciling their
noisy values with previously sanitized marginals. All mechanism RNG is fresh
and unrecorded. Training/embedding seeds 42/43/44 reuse ONE sanitized 20k table.

The eight new preprocessing mechanisms have conditional ideal allocations
totaling 16. Including the prior v1 run gives 18 for these recorded variants.
**This is not a certified system privacy budget.** In particular, selecting
the candidate with raw offline development errors is outside DP-only
postprocessing, and earlier native/default experiments were not validated DP
releases. No global finite-epsilon claim is made. Floating-point, RNG and
independent implementation review remain open. These public-benchmark trials
must not be represented as a private production release.

General composition and postprocessing principles follow
[Dwork and Roth, Sections 3.3–3.5 and Proposition 2.1](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf).
The fixed-n MI calculation and this experimental application are our derivation.

## 3. CPU selection and admission gates

The existing five development queries remain TCP count, UDP count, UDP+dst53
count, UDP+IN_BYTES<1024 count and IN_BYTES sum. No final query is evaluated.
Among v2 20k cases, choose the lowest mean absolute relative error only when:

- Mean of the five common errors <0.75.
- Every common count relative error <0.50.
- IN_BYTES-sum relative error <1.0.
- Preprocessing output is finite and schema-correct.

These are internal utility admission gates, not publication-quality performance
targets. If no candidate passes, GPU work is held and the plan records failure.
Only the admitted policy is used for the GPU stages; all CPU outcomes remain.

## 4–6. Detached GPU execution

Session: `cse310-prvtel-v2-plan`.
Frozen plan: `configs/nf_unsw_nb15_v2/privacy_v2_plan_v1/plan.json`.
Output: `runs/nf_unsw_nb15_v2/privacy_v2_plan_2026-10-31/`.

1. **4:** selected policy's 2,048-row input, two-epoch native VAE smoke.
2. **5:** selected sanitized 20k input, 100 epochs, seed42.
3. **6:** exact same sanitized 20k input, 100 epochs, seed43.
4. **6:** exact same sanitized 20k input, 100 epochs, seed44.

Each job waits for >=2,048 MiB free GPU memory and uses a 1 GiB PyTorch allocator
cap plus CUDA overhead. Previous small-pilot per-process memory was 268 MiB;
that is an observation, not a hard process-memory promise. CPU/BLAS workers are
limited. Existing research training is left running. There is one CSE310 GPU
job at a time, with status, progress, process-memory samples and GPU Monitor
queue entries. Errors stop the queue; completed outputs are not overwritten.

The model child may read only its approved sanitized input. Project data and
private experiment directories are denied by the process-local Python access
check. The separate parent computes raw development diagnostics and stores
them under the plan's private directory. The final query archive hash is checked
for integrity; its answers are not computed.

After all jobs, `comparison.json` and `report.md` record all three 100-epoch
seeds, their mean and sample SD. The repetitions vary embeddings and ordinary
model preprocessing as well as training, while keeping privacy preprocessing
fixed. No accuracy gain or certified privacy guarantee is assumed from launch.
