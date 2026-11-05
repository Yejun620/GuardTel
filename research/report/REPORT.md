# Conditional telemetry retention: what the experiments establish

**Consolidated research report · November 4, 2026**

November5 update: the separate count-only NF-ToN-IoT study completed under an
explicitly authorized [recovery amendment](../COUNT_RECOVERY_PROTOCOL.md).
The [final report](../COUNT_RECOVERY_RESULTS.md) covers all220 terminal final
jobs (200 successful,20 cap-infeasible);158 earlier terminal outputs were reused
unchanged and only62 absent jobs executed. Fixed-choice final MAE is8.8901 /4.7849
for flat and7.1845 /3.8332 for marginal PGM at epsilon1 /2. No generator/hybrid
beat flat on the frozen grid. The original interruption, later amendment and
missing original parent timings are disclosed. All44 comparators, selected
seeds, strata and timings are reported without reselection. This report below
preserves the earlier CIDDS COUNT/SUM scope and numbers rather than pooling
incomparable studies; prior interruption/closeout documents remain history.

## Executive assessment
The original question was whether a compact generator plus selected private
conditional summaries preserves historical telemetry answers better under a
fixed complete storage cap. The tested hybrid did **not** establish that benefit.
Its final behavior collapsed to generator-only at32KiB and summary-only at64KiB.
Counts and byte sums also favored different representations, and validation
ordering reversed on the first final workload.

The stronger follow-up result is that public statistical constraints improve a
private synopsis. On a fresh archive block, fixed-total count projection and
byte-bin sum bounds reduced count MAE from313.76 to19.36 and SUM MAE from84.88MB
to0.627MB relative to elementary clamping. This is an established constrained-
inference idea applied and tested here, **not demonstrated algorithm novelty**.

Subsequent public-workload allocation heuristics failed to beat the corrected
flat synopsis. A newly implemented hierarchical-histogram baseline grounded in
prior literature was smaller but less accurate on another unused record block.
A compressed exact reduced table supplies an explicitly non-private reference.

The defensible output is a reproducible telemetry-retention case study: diagnose
where conditional error arises, count all retained state, compare alternatives,
and report mixed/negative findings. The present evidence does not support a new
DP theorem, state-of-the-art algorithm, or broad production-accuracy claim.

## 1. Scope and data contract
All experiments use public CIDDS-001 external-server flow CSVs. The initial
hybrid used week1's first50k records. Follow-ups use record-index-disjoint50k
blocks of weeks2/3/4, with fixed development/validation/test archive roles.
The files are not strictly time-sorted; disjoint row blocks do not imply disjoint
timestamp ranges or independent traffic. CIDDS is partly emulated and all tested
blocks concern one external-server dataset.

The reduced schema contains public protocol categories, public destination-port
groups, bytes and packets. Bytes are clipped to1,048,576 and packets to65,536.
OTHER is a grouped port category, not one raw port. Counts use explicitly public
N=50,000; sampled COUNT/SUM answers scale by N/M. Predicates and oracle sums use
the same clipping and units. Exact individual flow recovery, timestamps, joins
and intrusion classification are outside this study.

The retention experiments are separate from GuardTel's Answer/Abstain gate.
They do not evaluate or complete the team's gate final suite.

## 2. Experimental progression and evaluation boundaries

| Study | Data and held-out unit | Main result |
|---|---|---|
| Reduced PrvTel-family reproduction and loss attribution |week1 first50k; development controls|Substantial byte distortion precedes neural training|
| Uniform/log bins and direct summaries |same source; development-only|Log bins help; compact summaries are strong on narrow groups|
| Original retention hybrid |week1; query-family splits|No hybrid advantage; validation/final rank reversal|
| Consistency-aware synopsis |weeks2/3/4 rows0:50k; archive split|Sequential constraints greatly improve clamping baseline|
| Public-workload privacy allocation |weeks2/3/4 rows50k:100k; new archive blocks|Public heuristics lose to corrected full-grid baseline|
| Literature-grounded hierarchy |weeks2/3/4 rows100k:150k; new archive blocks|Fixed hierarchy is smaller but less accurate than corrected flat synopsis|

The original query split has92 development,276 validation and1,088 final aggregate
queries. Later replications reuse all1,456 public definitions on each new archive;
they are not new unseen-template tests. All reported test blocks are now scored.
They must not be reused for tuning while described as untouched.

Plans freeze code/config/workload/source hashes before new oracle scoring.
Selection uses only validation results and all predetermined seeds; test results
never reselect the method. The combined objective equally averages stabilized
relative COUNT and SUM MAE, with floors1 flow and1,048,576 bytes. It is a ratio,
not accuracy percent. Unsupported queries are null, with explicit coverage and
common-supported comparisons. They are not zero errors or silent exclusions.

## 3. Error attribution and the original hypothesis
The reduced CPU pipeline uses pinned official PrvTel commit
`87750339670b63a9568036fdc607df623b47bf71`, repository PrivBayes modules and VAE_corr,
with documented schema/encoding/device changes. It is not reproduction of the
paper's identical datasets, GMM/embedding settings or numerical headlines.

Exact finite-state Bayesian-network expectations distinguished private-stage
loss from sampling variation. For TCP/port80, source byte total414,520 becomes
19,917,701 under uniform bin reconstruction, then102,427,776 in the noisy network;
a100k draw estimates101,413,208. For this query, sampling is much smaller than
pre-training distortion. Errors can cancel; absolute components are not additive.

![Pre-training distortion](figures/stage_distortion.png)

The original hybrid reused a fixed private intermediate release and compared
smaller generators, uniform summaries and private-discrepancy-per-byte summaries.
Each summary supports reusable predicates. Serving selects one covering table
or falls back to the generator; overlapping summaries are never double-counted.
Complete serialized sizes include models, bins, transforms/decoding metadata,
label maps and retained summaries; no synthetic cache is hidden outside the cap.

| Initial final full-coverage method |COUNT MAE|SUM MAE|Combined objective|
|---|---:|---:|---:|
|Generator-only|497.54|0.998MB|58.70|
|32KiB hybrids|497.54|0.998MB|58.70|
|32KiB discrepancy summary-only|224.27|2.965MB|44.56|
|64KiB hybrids/summary-only|224.27|2.965MB|44.56|

At32KiB hybrids cannot cover final triple-field templates and fall back entirely;
at64KiB they use summaries entirely. The extra model buys no answer improvement
in those configurations. Summary-only wins the final combined objective but
loses SUM accuracy. Generator-only remains the validation-selected method.

![Accuracy versus complete retained size](figures/accuracy_storage.png)

Points average three model-seed means after averaging three serving draws;
whiskers span those three means, not confidence intervals. These plots concern
the initial query-held-out study, not the later archive replications.

## 4. Consistency and public-workload allocation follow-ups
The consistency experiment releases signed noisy counts and clipped byte sums
on public4D cells. Under the ideal replace-one model, epsilon1 goes to each
vector, using L1 sensitivities2 and2×byte_cap. Public N and byte-bin bounds are
then used for deterministic postprocessing. The sequential variant projects
counts onto the nonnegative N-simplex and clamps sums to lo×count through
(upper-1)×count. Joint weighted L2 projection is also implemented and tested.
Overlapping summaries are derived from one corrected joint table.

| Consistency test method |COUNT MAE|SUM MAE|
|---|---:|---:|
|Elementary global-cap clamping|313.76|84.877MB|
|Count simplex, global SUM bounds|19.36|5.847MB|
|Count simplex, byte-bin bounds — validation selected|19.36|0.627MB|
|Joint weighted projection|19.48|0.904MB|

![Fresh-archive consistency results](consistency_figures/test_errors.png)

Five seed means are shown with log axes. Count/sum feasibility does not imply
small error for every rare group. Joint measurement-space L2 optimality is not
Laplace maximum likelihood and does not guarantee superior query utility.

The next experiment allocates total epsilon2 across four independently measured
triple marginals: uniform, square-root public query frequency and cube-root
frequency×cell count. These are public heuristics; they are not AIM or optimized
matrix mechanisms. Marginals have per-table public-N/bin constraints but can
still disagree on overlapping subsets. Deterministic minimum-cell routing does
not perform joint graphical inference.

| Allocation test method |COUNT MAE|SUM MAE|Combined objective|
|---|---:|---:|---:|
|Uniform|24.17|2.923MB|4.916|
|Public frequency|24.35|2.924MB|5.013|
|Frequency×cells|25.05|3.581MB|5.056|
|Corrected full-grid — validation selected|19.40|0.687MB|3.441|

The negative result concerns these heuristics/catalogs, not workload-aware
privacy allocation in general. Splitting the budget across overlapping tables
incurs a cost that the corrected full-grid measurement avoids here.

## 5. Prior art and the novelty boundary
Consistency-based accuracy improvements are established. Hay et al. use noisy
hierarchical measurements and least-squares consistency inference; Duchi et al.
give the simplex projection primitive used in our count correction.
[Hay et al.,2010](https://people.cs.umass.edu/~miklau/assets/pubs/social/hay2010boosting.pdf),
[Duchi et al.,2008](https://icml.cc/Conferences/2008/papers/361.pdf).

Private-PGM estimates coherent distributions from noisy measurements; our
independent marginal clamping/routing is not that algorithm. AIM privately
adapts workload measurements and inference; public fixed epsilon shares omit
its adaptive selection and accounting. The matrix mechanism optimizes a
measurement strategy rather than merely applying a frequency heuristic.
[Private-PGM,2019](https://proceedings.mlr.press/v97/mckenna19a.html),
[AIM,2022](https://www.vldb.org/pvldb/vol15/p2599-mckenna.pdf),
[Matrix mechanism,2010](https://people.cs.umass.edu/~miklau/assets/pubs/dp/li2010optimizing.pdf).

Hybrid learned AQP also has prior art. ShadowAQP combines conditional generation,
allocation and auxiliary retained information. Its retained raw outliers cannot
simply be imported into a privacy-matched serving archive. Neither generic
hybrid retention nor model-discrepancy ranking establishes novelty by itself.
[ShadowAQP,2023](https://www.vldb.org/pvldb/vol16/p4216-gu.pdf).

| Claim | Current assessment |
|---|---|
|A new consistency algorithm or simplex solver|Not established; core ideas predate this project|
|A new general-purpose workload optimizer|Not established; tested public rules are heuristics|
|A superior generator-plus-summary archive|Not supported by frozen final results|
|A useful telemetry feasibility adaptation|Implemented, numerically checked and empirically tested|
|A reproducible diagnosis/negative-result case study|Supported within stated data/protocol limits|
|Publishable research novelty or state-of-the-art utility|Not established by this focused review/benchmark|

The focused review opened primary papers/publisher pages, not secondary summaries.
It is not an exhaustive systematic novelty search. Detailed source-supported
notes are in [consistency prior art](../literature/CONSISTENCY_PRIOR_ART.md) and
[workload/hybrid prior art](../literature/WORKLOAD_PRIOR_ART.md).

## 6. Added literature-grounded baseline and exact reference
To move beyond our own heuristics, a Hay-inspired hierarchy now supplies a
published-family comparator. It is explicitly an ADAPTATION: quaternary tree
on public lexicographic4D cells, exact public root N, padding to16,384 leaves,
seven noisy nonroot levels, weighted least-squares reconciliation, real-leaf
simplex correction and a separately budgeted bounded-SUM release. Count
sensitivity is2L=14 under replacement, with count epsilon1 and SUM epsilon1.
The original paper's unbiasedness/BLUE results do not transfer automatically
to our nonlinear fixed-N/nonnegative/SUM extensions.

Parameters were frozen before evaluating new rows100k:150k in weeks2/3/4.
The exact table retains the reduced clipped/grouped rows and answers directly;
it has no privacy guarantee and is excluded from private method selection.

| New-block test representation |COUNT MAE|SUM MAE|Retained bytes|
|---|---:|---:|---:|
|Corrected flat private synopsis — validation selected|18.11|0.483MB|7,352–7,935|
|Hierarchical private adaptation|76.09|1.270MB|5,469–6,093|
|Compressed exact reduced table — NONPRIVATE|0|0|86,787|

Both private methods fit16KiB; their used sizes differ. The hierarchy's smaller
file and larger error are a storage tradeoff, not blanket domination at every
budget. Lexicographic4D predicates need not align well with a1D range hierarchy.
This result does not show that all hierarchical strategies, AIM, Private-PGM or
optimized matrix mechanisms are worse. No full external AIM/PGM reproduction
has been completed. The exact reference is not BtrBlocks or an optimized
lossless-compression benchmark.

## 7. Privacy, reproducibility and evidence limits
The theoretical per-mechanism budgets assume valid public supports, explicitly
public fixed N, replacement adjacency and ideal Laplace randomness/arithmetic.
Postprocessing cannot repair a mechanism that violated those assumptions.
Fixed experimental seeds, common random numbers across alternatives/windows,
floating-point behavior and published offline oracles mean these experiments
are not deployable jointly private releases. Alternative measurements/seeds
cannot all be published at a single epsilon2 cost. No user/IP-level privacy,
sampling amplification or independent privacy certification is supplied.

Fresh blocks are record-index disjoint but reuse one partly emulated dataset,
related traffic and public templates. Trials use three model seeds or five
release seeds, not many independent source archives. Sampling variation is not
model/privacy bias. All final blocks are now used; further method tuning needs
honest reuse labeling and a new evaluation protocol.

The guarded phased runners freeze inputs and separate predictions from offline
truth scoring. This is a procedural boundary, not an OS sandbox. Retained-only
reloads establish serving dependencies. Complete-size accounting excludes
common runtime code consistently but includes artifact state and metadata.
Historical environments/frozen scripts remain unchanged. Research oracles and
model/release trees stay Git-ignored.

## 8. Deliverables, decisions and remaining scope
Priority1 is consolidated here: one narrative distinguishes hybrid failure,
consistency gains, allocation failure and the new published-family comparison.
Priority2 now has a primary-source review, a defensible novelty assessment and
an implemented/evaluated literature-grounded baseline, with an exact non-private
storage reference. It does not claim a full state-of-the-art benchmark suite.

Recommended project framing: **an empirical study of conditional telemetry
retention under private-representation and complete-storage constraints**.
Do not frame standard projection as the new algorithm or retroactively claim
the unsuccessful hybrid was validated by follow-up synopsis gains.

The project still needs a clean-checkout environment/reproduction audit, a
focused privacy review, branch cleanup/commit/PR, and presentation packaging.
If pursuing a research-publication claim, add a real supported AIM/Private-PGM
implementation, aligned privacy/estimands and another dataset under a new
protocol; literature positioning alone cannot establish publishable novelty.

## Reproduction map
- [Original proposal](../docs/background/02_RETENTION_RESEARCH_PROPOSAL.md), [environment/migration](../docs/reproducibility/MIGRATION.md).
- [Error attribution](../studies/01_generator_summary_hybrid/results/ATTRIBUTION.md), [representations](../studies/01_generator_summary_hybrid/results/REPRESENTATION_RESULTS.md), [four-field runs](../studies/01_generator_summary_hybrid/results/FOUR_FIELD_RESULTS.md).
- [Hybrid results](../studies/01_generator_summary_hybrid/results/HYBRID_V2_RESULTS.md), [validation](../studies/01_generator_summary_hybrid/results/VALIDATION_RESULTS.md), [final](../studies/01_generator_summary_hybrid/results/FINAL_RESULTS.md).
- [Consistency protocol/results](../studies/02_consistency_postprocessing/results/CONSISTENCY_RESULTS.md), [allocation results](../studies/03_workload_privacy_allocation/results/PRIVACY_ALLOCATION_RESULTS.md).
- [Hierarchical method](../studies/04_hierarchical_baseline/methods/HIERARCHICAL_METHOD.md), [baseline results/reproduction](../studies/04_hierarchical_baseline/results/HIERARCHICAL_RESULTS.md).
- [Detailed consistency review](../literature/CONSISTENCY_PRIOR_ART.md), [workload/hybrid review](../literature/WORKLOAD_PRIOR_ART.md).
- `figure_manifest.json` and `consistency_figures/source_manifest.json` pin plotted input hashes.
- Local ignored runs contain full per-seed/query records and oracles. Plan/hash
  copies under `research/protocols/` are version-control candidates.

All implementations and experiments are on `codex/bilol-query-workload`. Work
remains local and uncommitted; no publication, push or PR is implied by this report.
