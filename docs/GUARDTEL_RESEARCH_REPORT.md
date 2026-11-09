# Filtering telemetry-query errors with synthetic-output agreement

**CSE310 branch-local empirical study — November 9, 2026**

## Abstract

We studied whether an Answer/Abstain gate can reduce serious conditional-query
errors from a retained PrvTel-derived telemetry generator while answering at
least half of a fixed workload. Synthetic sampling uncertainty alone accepted
incorrect zeros: every sample could omit the same real group. Rejecting all
zero-support answers removed many errors but also many correct zeros, collapsing
calibration coverage to18.9%. A fixed alternative retained a primary-zero answer
only when two other trained models' saved synthetic outputs also had no matches.

The unchanged candidate answered51/96 reserved final queries (53.1%), with20/51
serious errors (39.2%). The original gate answered54/96, with23/54 serious errors
(42.6%). Consensus filtered three serious COUNT errors and retained all31
within-tolerance answers, meeting both predeclared descriptive criteria. The
effect is modest: error remains high, native error metrics do not uniformly
improve, and ten serious zero answers survive model agreement. The contribution
is a reproducible empirical failure analysis and isolated serving implementation,
not a new certified reliability or differential-privacy algorithm.

## 1. Question, data and retained configuration

The task is conditional analytics over a retained network-telemetry archive
without raw-record access in serving. QuerySpec supports COUNT(*), SUM(IN_BYTES)
and MEAN(FLOW_DURATION_MILLISECONDS) with up to three numeric predicates. We ask
whether a lightweight synthetic-only gate can reduce serious answered-query
errors while maintaining >=50% coverage.

The reference is exactly20,000 selected records from NF-UNSW-NB15-v2, represented
by eight numeric fields. Its SHA256 is
`f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30`.
The same archive trained the model and supplies offline reference answers.
Held-out units are query identities, not unseen records, timestamps or datasets.
Dataset provenance and its official DOI are recorded in
[the dataset note](datasets/NF_UNSW_NB15_V2.md).

The primary retained artifact is the existing nonprivate,200epoch seed42
integration model, not a model chosen from final results. Its source is pinned
to PrvTel revision `87750339670b63a9568036fdc607df623b47bf71`.
Two full saved20k synthetic outputs from nonprivate200epoch seeds43 and44 provide
the auxiliary signal. Compatible43/44 weights are unavailable locally; these
files are not fresh checkpoint inference or estimates of independent model
variability. The models share training data and model family.

This project is an eight-field NF-UNSW adaptation. It does not reproduce the
PrvTel paper's identical dataset/schema or full published benchmark. Earlier
budgeted-retention experiments are a separate study and are not combined with
this gate's results.

## 2. Features and fixed decision rule

The primary model produces five4096-record batches. Point answers pool20,480
synthetic records. COUNT and SUM scale to public archive N=20,000; MEAN averages
qualifying rows without archive scaling and is undefined for an empty match.
Relative standard error is sample SD of the five batch answers divided by
sqrt(5) and max(abs(pooled answer),1). An undefined batch mean makes uncertainty
unavailable. Sampling dispersion is a heuristic feature, not a model-bias bound.

The original v1 combined policy selected minimum batch support0 and maximum
relative SE0.02 from calibration. It therefore matched variance-only for this
calibration target. An undefined point or unavailable required uncertainty
causes abstention. Exact raw truth and raw support are forbidden gate inputs.

The chosen consensus rule preserves every v1 abstention and every accepted
positive-primary-support estimate. A v1 accepted primary-zero answer is retained
only if both auxiliary outputs have zero matching synthetic records; otherwise
it abstains. Retained estimates never change. No averaging, truth lookup,
per-query exception or final threshold fitting is used.

The serving API reuses the original `decide_consensus` implementation. A separate
offline evaluator alone has access to reference records/labels. The isolated
serving bundle excludes raw data, offline evaluation labels and final definitions.
Its HTTP interface admits only360 approved development queries. A dedicated
authorized offline worker performed the numerical final; the HTTP allowlist was
not widened.

## 3. Development and evaluation design

The added development catalogue has180 calibration and180 validation queries,
balanced across three aggregates and three arities. Predicate-field families
are disjoint between those development roles. Exact identities exclude the
original eight development and96 reserved final queries. The final suite has
48 COUNT,24 SUM and24 MEAN queries, with32 queries at each arity. Final identities
can share predicates/families with earlier queries; disjoint identities do not
establish statistical independence. The split was created after initial work,
so this is not a preregistered external benchmark.

Calibration labels informed the initial gate and subsequent failure analysis.
Validation had already been inspected before the fixed consensus comparison;
its results remain adaptive development evidence. Before the final, we committed
the precise model/gate, source/config/runtime identities, archive/query hashes,
baselines, sampling seeds and metrics. Final sampling used the original five
calibration seeds plus2,000,000, disjoint from the existing calibration/validation
sampling seeds. All answer sets and quota rankings were sealed before reference
labels were computed. The96 exact truths were computed once. A persistent
attempt marker and tracked completion record reject reruns, including in a
clean source export without private run files.

Coverage is answered/all queries. Serious error means
`abs(estimate-truth)/max(abs(truth),1) > 0.5`; an answered undefined truth is also
serious. This is a declared convention in each aggregate's units, not a universal
severity definition. Ordinary relative error is undefined at truth0. No-answer
risk is undefined. Native absolute errors are reported separately by aggregate.
Offline support bins are0,1–9,10–99,100+. Raw support never ranks or admits queries.

We retained answer-all, every originally saved feasible/infeasible calibration
policy and the zero-support-v2 diagnostic. Feature-only support/variance/combined
rankings also produce fixed matched batch quotas, with deterministic query-ID
ties and explicitly capped coverage. These curves are offline comparisons, not
new deployable rules or a newly tuned consensus policy. The final evaluates
one primary training seed; a full multi-primary-training-seed benchmark remains
unfulfilled. Five inference seeds are not five independently trained models.

## 4. Findings

| Phase and policy | Answered /all | Coverage | Serious /answered | Serious-error rate |
| --- | ---: | ---: | ---: | ---: |
| Calibration, original v1 | 104/180 | 57.8% | 28/104 | 26.9% |
| Calibration, reject all primary zeros | 34/180 | 18.9% | 6/34 | 17.6% |
| Calibration, consensus | 94/180 | 52.2% | 20/94 | 21.3% |
| Development-validation, original v1 | 107/180 | 59.4% | 34/107 | 31.8% |
| Development-validation, consensus | 99/180 | 55.0% | 28/99 | 28.3% |
| Final, original v1 | 54/96 | 56.25% | 23/54 | 42.6% |
| Final, consensus | 51/96 | 53.1% | 20/51 | 39.2% |

In calibration,22 of28 accepted serious errors were COUNT/SUM answers that missed
nonzero groups in every primary batch. Their observed dispersion was zero.
Rejecting all primary-zero answers removed those22 errors but also48 exact
correct zeros. This failed the coverage requirement. Auxiliary disagreement
later removed eight serious errors and two correct zeros on calibration, and
six serious errors and two correct zeros on development-validation.

On final, disagreement removed three serious COUNT errors and no correct zeros.
Both fixed descriptive criteria passed: coverage >=50% and answered serious-error
rate strictly below frozen v1. Both v1 and consensus retained31 within-tolerance
answers, so the result is filtering errors rather than adding correct answers.
The final primary-zero pool still contains ten serious answers accepted by all
three model outputs. Shared absence does not prove a true zero.

Other outcomes limit the conclusion. COUNT MAE among answered queries increased
from1604.94 to1638.44 flows, and mean relative error on nonzero truth increased
from1.79571 to1.86391. SUM retained nine serious answers out of14; MEAN answered
only one of24 queries. The lower pooled serious-error rate is not uniform
aggregate reliability or dominance across utility metrics. Answer-all produced
79 defined answers,46 serious errors and33 within-tolerance answers; its different
coverage also prevents a direct equal-coverage conclusion from the fixed points.

![Final coverage/error comparison](results/guardtel_final_v1/coverage_error.png)

Full native errors, undefined counts, support/arity strata, original thresholds
and matched-coverage curves are in [the sealed final report](GUARDTEL_FINAL_RESULTS.md).
No confidence intervals or significance claim are made for correlated query
outcomes and this single retained primary model.

## 5. Serving resources

A separate post-final audit used only development queries and performed no
oracle or accuracy scoring. Three fresh local processes each measured startup,
the first calibration query, nine-category warmup,45 warm requests and the first
validation-role query. All135 timed warm requests were retained. The CPU server
ran from empty working directories with original-workspace and oracle Python
reads denied, using the unchanged verified bundle.

| Resource observation | Result on this machine |
| --- | ---: |
| Complete serving bundle | 44,395,977 bytes |
| Retained model files within bundle | 42,858,364 bytes |
| Additional two synthetic CSVs | 1,170,534 bytes |
| Startup to health, median of3 | 0.204 s |
| First query including model/cache, median of3 | 6.022 s |
| Warm request median,135 observations | 91.12 ms |
| Warm request nearest-rank p95 | 94.11 ms |
| First request in second role, median of3 | 3.132 s |
| Sampled peak main-process RSS | 580.48–584.59 MiB |
| Environment regular-path logical bytes | 1,156,884,874 bytes |

The environment prefix also had1,135 unfollowed symlinks. It includes development
dependencies; hardlinks may be shared with conda caches, and external symlink
targets/OS libraries are not counted. Its footprint is separate from the retained
bundle and is not exclusively owned deployment storage.

RSS was observed at20ms intervals using psutil6.1.0. It is neither an exact kernel
high-water mark nor private/unique physical memory; process-tree sums can double
count shared pages. New processes do not reset OS caches, and CPU affinity,
power/thermal state and host workload were uncontrolled. Warm requests reuse
synthetic sample caches but recompute features and auxiliary support. No baseline
server, concurrent load, throughput SLO or production-tail claim is measured.
See [the resource audit](RESOURCE_AUDIT_RESULTS.md) for individual process totals,
all nine query categories, definitions and provenance.

![Serving cost measurements](results/resource_audit_v1/costs.png)

## 6. Software evidence and reproducibility

The implementation validates numeric QuerySpec/schema, checksum-bound model and
CSV identities, sampling budgets, model/policy versions, missing means, unknown
uncertainty and null abstentions. HTTP handling rejects malformed/duplicate JSON,
unapproved queries and final-query ID spoofing before inference. Real isolated
CPU checks exercised an accepted answer, sampling-uncertainty abstention,
consensus-specific abstention and repeatability. The fixed bundle was rebuilt
with raw/run/research reads blocked and produced identical hashes.

Scientific outputs are append-only and sealed. Private reference records,
new calibration/validation/final labels and per-query outputs remain ignored.
Public records contain aggregates, protocols, exact query definitions and
provenance hashes. Source/software verification can run without those private
records; the final cannot be regenerated as an untouched test. The submission
includes a committed source snapshot, approved serving payload and standalone
checksum verifier. See [the reproduction/submission guide](SUBMISSION_GUIDE.md).

The source snapshot retains the five old public development truths already
present in the original regression fixture, separate from the serving payload.
It contains no new private oracle labels. This separation is an engineering
boundary, not a differential-privacy proof.

## 7. Interpretation and remaining scope

The evidence supports a modest filtering tradeoff for one frozen configuration.
It does not establish a generally reliable gate: final serious-error risk remains
39.2% among answers, many shared omissions remain, and aggregate coverage/error
tradeoffs differ substantially. Consensus needs extra synthetic artifacts and
query work, with no matched-storage/latency causal comparison to v1.

All models and saved outputs here are nonprivate. Exact-label calibration is also
outside any private-system claim. Native-DP preprocessing/accounting remains
unresolved. No end-to-end DP, calibrated confidence bound, external generalization,
new general algorithm, state-of-the-art result or full PrvTel reproduction is
claimed. The completed final is closed. Any further tuned method needs a new
protocol and suitable untouched evaluation material; these96 answers cannot be
reused as an untouched final.

## Source and evidence references

- PrvTel implementation, pinned revision:
  [Froot-NetSys/PrvTel](https://github.com/Froot-NetSys/PrvTel/tree/87750339670b63a9568036fdc607df623b47bf71).
  The submission records and includes the specific required upstream source files.
- NF-UNSW-NB15-v2 source identity:
  [dataset provenance](datasets/NF_UNSW_NB15_V2.md) and
  [official dataset DOI](https://doi.org/10.48610/ffbb0c1).
- Memory measurement contract:
  [psutil6.1.0 source](https://raw.githubusercontent.com/giampaolo/psutil/release-6.1.0/psutil/__init__.py).
- Frozen methods/results: [calibration protocol](GATE_CALIBRATION_PROTOCOL.md),
  [consensus calibration](SAVED_ZERO_CONSENSUS_RESULTS.md),
  [consensus validation](SAVED_CONSENSUS_VALIDATION_RESULTS.md),
  [final protocol](GUARDTEL_FINAL_PROTOCOL.md),
  [final completion](results/guardtel_final_v1/completion.json), and
  [resource protocol](RESOURCE_AUDIT_PROTOCOL.md).
