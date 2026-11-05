# Workload allocation and hybrid retention: primary-source review

Reviewed November 4, 2026. Papers below were searched and their original
publisher/author-hosted pages or PDFs actually opened. This is a focused
positioning review, not an exhaustive systematic review. No new oracle or
held-out experiment was evaluated for this document.

## Executive assessment
Our public workload-frequency and workload×cell allocations are elementary
heuristic controls, not implementations of AIM, optimized matrix mechanisms or
Private-PGM. Their negative result cannot show that workload-aware privacy
allocation is ineffective. Similarly, retaining a model alongside selected
statistics is insufficient by itself for a novelty claim. The defensible current
output is a reproducible telemetry case study: locate representation distortion,
compare complete retained sizes and document when a simple corrected synopsis
outperforms the tested generator/hybrid. Algorithmic novelty remains unestablished.

## 1. AIM: adaptive workload measurements, not a fixed public epsilon split

**Ryan McKenna, Brett Mullins, Daniel Sheldon, Gerome Miklau.** “AIM: An Adaptive
and Iterative Mechanism for Differentially Private Synthetic Data.” *PVLDB*
15(11):2599–2612, 2022. DOI:10.14778/3551793.3551817.
[Original paper](https://www.vldb.org/pvldb/vol15/p2599-mckenna.pdf).

AIM privately chooses measurements iteratively, estimates a distribution with
Private-PGM, and adapts rounds/budgets. Its score considers model discrepancy,
expected measurement noise and relevance to the public workload. The analysis
uses Gaussian/exponential mechanisms and zCDP accounting, with conversion to
(epsilon,delta). It studies weighted marginal workloads over finite discrete
domains and explicitly identifies discretization/mixed types as a limitation
(§§2,4,7).

**Implication for our study:** the static square-root frequency and cube-root
frequency×cells rules lack private data-adaptive selection, uncertainty-aware
measurement choice and global model inference. Label them public-allocation
heuristics. To compare a real AIM implementation, align adjacency, domains,
discretization, target workload, epsilon/delta and complete artifacts; equal
printed epsilon alone does not align privacy models. Do not claim AIM supports
our clipped numeric byte-sum estimand without a specified adaptation.

## 2. Private-PGM: reconcile evidence instead of choosing one marginal

**Ryan McKenna, Daniel Sheldon, Gerome Miklau.** “Graphical-model based estimation
and inference for differential privacy.” *ICML*, PMLR97:4435–4444, 2019.
[Publisher record](https://proceedings.mlr.press/v97/mckenna19a.html),
[original PDF](https://proceedings.mlr.press/v97/mckenna19a/mckenna19a.pdf),
[arXiv:1901.09136](https://arxiv.org/abs/1901.09136).

The method estimates a distribution from noisy measurements, especially
low-dimensional marginals. A graphical model avoids materializing the full
contingency table when its structure is tractable. Inference combines related
measurements and accounts for their noise in one model; it is postprocessing
when it reads only private measurements. The paper connects graphical
representation to a maximum-entropy choice among estimation-loss minimizers
(§§1–3).

**Implication:** our independently corrected triple marginals may disagree on
shared subsets, and minimum-cell routing discards evidence from other tables.
That is not Private-PGM inference. A meaningful stronger baseline would feed
the same measured marginals and noise scales to a supported inference package.
Count-only categorical inference is the first defensible comparison; additional
bounded byte-sum measurements require a clearly documented extension rather
than being silently called a published-method reproduction.

## 3. Matrix mechanism: strategy design precedes reconstruction

**Chao Li, Michael Hay, Vibhor Rastogi, Gerome Miklau, Andrew McGregor.**
“Optimizing Linear Counting Queries Under Differential Privacy.” *PODS2010*,
123–134. DOI:10.1145/1807085.1807104.
[Author-hosted original paper](https://people.cs.umass.edu/~miklau/assets/pubs/dp/li2010optimizing.pdf),
[conference record](https://sigmod.org/pods/opentoc/pods2010.html).

The matrix mechanism privately measures a strategy of linear queries, then
reconstructs workload answers from those noisy measurements. It analyzes error
and strategy optimization rather than prescribing a fixed epsilon share per
marginal. Histograms/marginals can be represented as linear counting workloads
(§§1–3).

**Implication:** the public workload is already sufficient to justify a
literature-grounded measurement-strategy comparator. A hierarchy/Haar strategy
with specified sensitivity and least-squares reconstruction is a credible
adapted baseline. It is not an optimized matrix mechanism merely because it
uses matrices. Report the exact strategy and distinguish published count-only
logic from our multidimensional ordering, fixed-N constraints and byte-sum
extensions. Negative results for our two heuristic splits are not negative
results for strategy optimization generally.

## 4. ShadowAQP: prior art against a generic hybrid novelty claim

**Rong Gu, Han Li, Haipeng Dai, Wenjie Huang, Jie Xue, Meng Li, Jiaqi Zheng,
Haoran Cai, Yihua Huang, Guihai Chen.** “ShadowAQP: Efficient Approximate Group-by
and Join Query via Attribute-oriented Sample Size Allocation and Data
Generation.” *PVLDB*16(13):4216–4229, 2023. DOI:10.14778/3625054.3625059.
[Original paper](https://www.vldb.org/pvldb/vol16/p4216-gu.pdf),
[paper-linked artifact](https://github.com/nju-lands/ShadowAQP).

ShadowAQP couples attribute-oriented sample allocation with a conditional VAE.
It addresses groups, joins, model bias and outliers. Its outlier-aware extension
separates and stores selected original tuples and inserts them into generated
samples with weights (§§3–5, especially5.2).

**Implication:** learned generation plus targeted auxiliary retained information
already has substantial prior art. The paper is not an automatic DP-matched
baseline for our mechanism. Importing its raw-outlier retention into a private
serving archive would require new privacy analysis/accounting. Its richer group-
by/join scope also exceeds our current filtered COUNT/SUM experiment. We should
cite it as conceptual hybrid prior art, not claim an exact direct comparison or
reproduced result without implementing those workload/privacy differences.

## 5. PrvTel: learned telemetry retention is the starting point

**Yajie Zhou, Fuheng Zhao, Eric Wang, Ayse K. Coskun, Divyakant Agrawal,
Amr El Abbadi, Zaoxing Liu.** “PrvTel: Lightweight Models for Private and Accurate
Telemetry Data Retention.” *NSDI2026*, 1827–1843.
[Official publisher page](https://www.usenix.org/conference/nsdi26/presentation/zhou-yajie).

The official description combines telemetry-specific VAE encoding,
correlation-aware modeling and structure-aware noise before training. Its
reported paper results are not our reproduced measurements.

**Implication:** our reduced CIDDS/fixed-public-bin CPU adaptation and later
explicit histogram mechanisms must remain labeled separately. The current
research can analyze a retention-design failure mode without claiming the
original PrvTel method generally fails or that its published DP theorem is
refuted by our audit of one pinned/default implementation path.

## Scope/novelty matrix

| Our component | Established area | Current defensible claim |
|---|---|---|
| Public query-weight epsilon shares | Workload-aware query answering | Tested heuristics, not a new optimizer |
| Private-input/generator discrepancy ranking | Adaptive measurement/model disagreement ideas | A tested storage heuristic; no superiority established |
| Combining a generator and retained statistics | Hybrid/learned approximate query processing | Engineering comparison, not generic novelty |
| Inference enforcing feasible statistics | Constrained statistical inference | Telemetry-specific adaptation/ablation evidence |
| Complete serving-artifact accounting | Retention systems evaluation | Reproducible accounting convention and measured tradeoffs |
| Separating representation/model/sampling loss | Experimental diagnosis | A case-study result on the tested archives |

The last two may form a useful student-project empirical contribution. They
are not established as publishable novelty by this focused search.

## Strong baseline acceptance checklist

A baseline is credible only if its implemented behavior matches the cited
mechanism closely enough for its label. Minimum checks for the planned
literature-grounded strategy baseline:

1. Specify public domain ordering and measurement strategy, including padding.
2. Derive sensitivity under fixed-N replacement, rather than borrowing an
   add/remove formula unchanged.
3. Match total privacy budget and state delta explicitly. Extra direct byte-sum
   measurements consume budget; they are not free count postprocessing.
4. Separate noisy measurement from reconstruction; report any added simplex,
   public-total or cell-bound constraint as our adaptation.
5. Verify the algebra on small noiseless domains and check independent
   least-squares solutions; do not validate only by output shape.
6. Count strategy/decoding state and metadata if serving needs it. Distinguish
   retained leaf estimates from a retained measurement tree/cache.
7. Freeze strategy/parameters before fresh oracle scoring; do not optimize on
   already-scored test blocks and call them untouched.
8. Report one benchmark result as evidence for that strategy, not evidence that
   all AIM/PGM/matrix-mechanism methods were beaten.

## Priority-2 completion boundary
The primary literature review and a precise novelty boundary can be completed
now. An added tractable published-family baseline strengthens the experiment,
but it does not make AIM or Private-PGM reproduction complete. If the parent
adds a hierarchical adaptation, name it accordingly. A broad “state of the art”
claim still requires a real tuned workload-aware mechanism and more datasets.

## Suggested wording for the consolidated report

> We present a reproducible telemetry-retention case study, rather than a new
> general-purpose DP mechanism. The tested static storage/allocation heuristics
> do not establish an advantage over corrected summary baselines. Existing
> work already addresses workload-aware private measurements, consistent
> inference and learned AQP with auxiliary retention. Our strongest evidence
> concerns conditional error attribution, complete retained-state accounting,
> and the effect of simple public feasibility constraints under a fixed,
> explicitly limited experimental protocol.
