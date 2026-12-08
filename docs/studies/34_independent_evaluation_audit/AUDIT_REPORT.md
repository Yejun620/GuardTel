# Independent audit report — public evidence

December 8, 2026. Bilol. Branch: `codex/bilol-evaluation-audit`.
Target: `34e1f7eed5288f85a579a7f32fcf623724812696`.

## Verdict

**The available published evidence is internally consistent under the checks
performed.** The headline coverage/error tradeoffs, paper claim ledger, selected
numerical tables and saved resource summaries agree with their public sources.
The strongest supported conclusion is that retained statistical summaries are
effective comparators and that complete verification policies can reduce shown-
answer risk by answering fewer questions. This is not a matched-budget SOTA
result, DP certification or independently reproduced per-query ground truth.

The protocol and fairness review are complete at the **published-evidence
level**. Verification against existing sealed predictions and independent
per-query labels remains pending because those exact artifacts are not present
in this checkout or the published result manifests.

## Independently checked

* All **349 files** listed across the December 5 paper/submission and December 6
  CPU-extension manifests match their SHA256 values.
* Complete recognized modern/legacy aggregate records have consistent count
  bounds and schema-specific coverage/risk calculations. The scan encountered
  24,008 modern and 9,384 legacy records, including repeated copies and nested
  diagnostics. These are **not unique questions or independent experiments**.
* All **72 registered cohort × workload × representation result files** are
  present for 18 configurations, two workloads and two summary bases. Reported
  seed membership, primary-generator identity, query counts and pooled seed
  denominators agree with the registrations.
* Aligned/fresh workloads have respectively 6,120/1,890 calibration and
  1,656/864 evaluation requests. Query IDs, parent blocks/groups and exact
  predicate signatures pass the declared split checks. This does not make
  overlapping subsets of traffic statistically independent.
* All **658 Draft5 ledger entries** resolve to the recorded evidence values and
  render correctly; all **84 plot-data values** match their evidence pointers.
  The main 11-method performance table and both 18-configuration supplement
  tables match the exported metric rows in their numerical positions.
* **161/171** paper source hashes can be matched to exact public content; ten
  remain unresolved after the renamed resource source was found. The paper's direct source/generation hashes checked here
  agree. A matching hash does not establish historical freeze timing.
* Three-repeat resource summaries reproduce from the saved measurements:
  initialization medians, median within-run p95, external peak-RSS medians and
  retained bytes. Timing itself was not repeated.
* Local/remote registered job IDs match published completion lists: **31 full
  training jobs and five profiles**. Encoded-input tensor hashes match across
  the two environments for seeds 42/43/44. This checks recorded provenance,
  not the actual execution of every fit or hardware measurement.

The expanded verifier performed 225,069 scoped checks with zero remaining
failures after a seed-order normalization correction. This is an engineering
work count, not scientific sample size. Fifteen audit/resource unit checks
passed (six new portfolio checks, five initial audit checks and four existing
resource-helper checks). No teammate training or evaluation suite was rerun.

## Headline numerical findings

Fresh public-broad workload: 684 nonempty questions per archive, five repeats
each, giving 3,420 query-seed pairs. Coverage means shown numbers divided by
those pairs; risk means serious numerical errors divided by shown numbers.
These results use the registered 50% relative tolerance and family-specific
absolute floors. Zero serious errors does not mean exact numerical equality.

| Method | UNSW coverage | UNSW shown-answer risk | ToN coverage | ToN shown-answer risk |
|---|---:|---:|---:|---:|
| PrvTel only | 94.74% | 56.48% | 72.63% | 53.62% |
| Cross-seed gate, five models | 69.56% | 48.05% | 40.88% | 48.50% |
| Grid + both auxiliary checks | 44.12% | 4.71% | 37.43% | 3.05% |
| Small histogram alone | 51.32% | 0 observed | 45.61% | 0 observed |
| Histogram + both checks | 54.88% | 2.98% | 48.42% | 1.87% |
| Histogram + calibrated rule | 51.32% | 0 observed | 45.61% | 0 observed |

Counts and rates above agree with the exported results and main manuscript.
They establish descriptive risk/coverage tradeoffs, not matched-coverage
dominance or necessity of a generator.

## Findings that materially affect interpretation

### 1. Low total risk can hide risky model additions

Beyond the small histogram, the both-check rule adds only 122 answers on UNSW,
56 unsafe (**45.90% residual risk**), and 96 on ToN, 31 unsafe (**32.29%**).
The much smaller total risks include many safe summary answers. The calibrated
histogram rule adds zero answers on both reference archives. A claim that the
learned/empirical component provides reliable extra coverage is not supported
by those reference results. The manuscript explicitly reports this limitation.

### 2. A feasibility limitation affects three-seed cross-seed baselines

Four of the 18 configurations have five seeds and can satisfy the minimum of
three *other* peers; fourteen have only three seeds and cannot. The separate
CIC study also has only three. Preserve these frozen results, but do not use
their structurally forced zero coverage as evidence against a feasible peer
gate. Five-seed reference comparisons already exist and remain substantially
error-prone. The supplement discloses the three-seed limitation.

### 3. Budgets and retained information are not matched

Reference PrvTel and TVAE have different recipes and 200/300-epoch budgets;
some trajectory fits run 400 epochs and CTGAN uses its own encoding/training.
Auxiliary checks add retained tables and information. These compare complete
systems and recipes, not an isolated architecture, agreement rule or equal-
compute competitor. Local/remote framework versions use their own controls.

The resource table measures reference retained-data footprints, not complete
deployment footprints. For UNSW it lists a 51,775-byte histogram versus a
3,495,458-byte grid-plus-checks service; ToN lists 55,825 versus 2,655,077 bytes.
Shared code, query/provenance manifests, rules/configuration and optional
weights are excluded. RSS includes libraries. New refined summaries and newer
GPU variants were not independently timed in that table. The manuscript states
these exclusions; they must remain attached to any cost claim.

### 4. Workload and dependence limit generalization

Aligned questions were explored previously. The fresh question workload was
frozen on already explored archives. The reported aligned nonempty contexts
are only two on UNSW and six on ToN; the fresh workload has 15 each. Repeated
seeds and related predicates are not independent networks. The original 18
sampling-perturbation banks overlap four of five batch RNG seeds per pair.
Later disjoint RNG batches address that overlap but remain samples from fixed
checkpoints, not independent training or networks. The manuscript and closeout
records distinguish these cases.

### 5. Source availability is not full independent reproducibility

Full frozen calibration logs and their identity links, original decision seals, per-query
outputs/labels and some selection records are not available here. Published
statements that SQLite checks or isolation probes passed were not independently
replayed by this audit. Public hashes and consistent aggregate arithmetic do
not establish absence of leakage or correct individual answers.

### 6. Different snapshots must stay separate

Draft5's evidence snapshot is December 6 and includes third-source synopsis-only
validation. The December 8 branch adds trained CIC results; they are not folded
into that manuscript. README documentation says so. Treat this as explicit
versioned evidence, not a contradiction or a license to mix cohort numbers.
Likewise the unchanged chat demo has not been validated by these structured-
query measurements.

## Audit corrections and notices

The first portfolio pass preserved eight flags in `portfolio_audit.json`:
remote coefficient0/10 results list seeds 48/49 before 42/43/44, whereas the
registration lists them numerically. Membership is identical and there are no
duplicate/missing runs. Pooled metrics do not depend on order. The verifier now
compares unique seed membership and records eight order notices separately;
`portfolio_audit_v2.json` resolves those seed-order flags. Per-seed analysis must
still join by seed label rather than position. The teammate's results were not
changed to obtain this pass.

A later [branch/package availability check](ARTIFACT_PROVISION_CHECK.md) found
one audit error: a renamed public resource JSON had not yet been read when the
source-hash index was built. The corrected `portfolio_audit_v3.json` indexes
all pinned JSON first, finding the exact match and increasing resolved source
hashes from 160 to 161. It supersedes v2 for source availability; coverage/error
metrics and the scoped-check verdict are unchanged. Public calibration
diagnostics and selected cutoffs exist, but the original full rule files are
not included in the verification packet.

## Recommended team wording

“An independent audit found the published hashes, aggregate calculations and
manuscript metric references internally consistent. Retained summaries provide
strong reliable-answer coverage under the declared tolerance. Adding model
answers improves coverage modestly but can introduce substantial residual
errors. The comparisons are exploratory, use unequal compute/storage budgets,
and do not establish DP, SOTA or a deployment error guarantee. Independent
per-query verification awaits the original sealed artifacts.”

## Evidence and next action

* [Corrected machine-readable audit](results/portfolio_audit_v3.json).
* [Scope and checks](PORTFOLIO_PROTOCOL.md).
* [Claims review](CLAIMS_REVIEW.md).
* [Exact remaining artifact requirements](ARTIFACT_REQUIREMENTS.md).

The next independent step is to read existing sealed predictions and matching
saved labels and recompute their masks/counts/errors without calling the model
or rerunning a final. [Availability checks](results/artifact_availability.json)
found none of the eight reference prediction files, eight seals or eight
calibration/all-label files at their registered local paths.
