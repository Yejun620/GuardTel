# GuardTel paper writing guide

Use this guide to draft the team's paper or research report. It starts with an operator's question and follows that question through data collection, retention, estimation, validation, and evaluation. The framing and examples are suggestions for the writing team. Choose the main claim after checking which evidence supports it.

**Suggested title** — *GuardTel: Using Retained Summaries and Generative Models for Historical Network Queries*

**Research question** — When a query service has no access to original flow records, which historical questions can retained summaries answer, and when do generative estimates add enough useful coverage to justify their cost and error risk?

## 1. Open with an operator's question

Start with a concrete example. A network operator comes back after an incident and asks, “How many TCP flows started during that hour?” A follow-up might ask which five-minute interval had the most UDP flows or how many TCP flows in that hour carried at least two packets. These questions help reconstruct the timing and shape of activity in a monitored network. The answers can guide a follow-up investigation. Identifying a person, application, or cause requires separate evidence.

Then introduce the data. A **packet** is an individual unit of network traffic. A **flow** groups packets observed by a collector that share chosen attributes, such as addresses, ports, and transport protocol, within the collector's observation and timeout rules. A **flow record** summarizes that group. Depending on the exporter it may store the start/end time, packet and byte counters, protocol, and ports. **Telemetry** is the collection of these and other measurements for monitoring and analysis. Spell out which columns the chosen dataset actually exports. [IPFIX specification, RFC 7011](https://datatracker.ietf.org/doc/html/rfc7011#section-2)

This invented record can introduce the units before the paper moves to tables and formulas.

```text
flow_start_utc         protocol    destination_port    packets    bytes
2018-12-21 14:56:10    TCP        443                 3          1,820
```

The example contributes **one flow** and **three packets** to different aggregates. It contributes to the 14:55–15:00 window if the query counts flows by start time. A port can be used as a filter. An application label requires its own observation or labeling method. Use “recorded flows in the capture” throughout to keep the population clear.

## 2. Explain the retention decision and how our direction evolved

Introduce the operational constraint after the reader understands the question. At ingestion, the system can compute a set of summaries and train a model from eligible records. At query time, the service works from retained artifacts. This creates a choice between two ways to keep information.

| Retained information | How it answers | Where the evidence runs out |
|---|---|---|
| Counters and histograms | Add saved counts or derive a lower and upper bound for a predicate that intersects a saved bucket. | An unseen field, time range, or combination of attributes may have no aggregate support or a range too wide to use. |
| Generative model or its saved outputs | Use generated rows or predicted bucket counts to estimate an aggregate under conditions supported by the representation. | Rare flows can be omitted, timestamps can cluster incorrectly, and multiple models can share the same error. |

PrvTel provides the upstream idea of retaining a domain-specialized generative model for future telemetry queries. Our experiments use non-private research artifacts. The team's LLM-assisted chat, where enabled, translates a question into a structured request. The numerical answer comes from applying an aggregate or a model estimate to that request. Flow aggregation and selective prediction also have established prior work. Frame the contribution around how the two sources of evidence behave for retained historical telemetry. [PrvTel, NSDI 2026](https://www.usenix.org/conference/nsdi26/presentation/zhou-yajie) · [IPFIX flow aggregation, RFC 7015](https://www.rfc-editor.org/info/rfc7015/) · [Selective classification and the risk–coverage framing](https://proceedings.neurips.cc/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html)

Tell the story in the order the evidence changed the question. The earlier GuardTel work examined whether rule checks and model agreement could screen estimates. The temporal work then asked whether time and protocol could be retained well enough for historical counts and peaks. The local protection studies compared releasing model estimates with checking them against retained bounds, and included a summary-only baseline. Those results made the next question more specific. If summaries already answer many questions, where does a model provide useful additional answers?

### Describe the contributions with their provenance

| Work | What the paper can describe | Where to verify it |
|---|---|---|
| Team GuardTel base | Query-level answer, summary, or abstain decisions, a separated serving/evaluation setup, and threshold-workload studies with retained synopses. | [Evaluation contract](10_EVAL_CONTRACT.md) · [Team results and protocol](../../README.md#research-extension-completed--november-26-2026) |
| Sunghyun's GuardTel v2 research | Rule-card criteria, same-family failure analysis, diverse witnesses, and separate time-query experiments. D-FAM counts distinct generator pipelines for eligible nonzero estimates. | [Research README](../../sunghyun_lab/research_1206/README.md#3-주요-결과-숫자는-보고서와-같아요) · [D-FAM implementation](../../sunghyun_lab/research_1206/guardtel_v2.py#L61) |
| Local temporal and protection experiments | Time-conditioned PrvTel decoder, historical queries, retained bounds, protection OFF/ON, and tests involving ports, multiple flow fields, and surge candidates. | [Local study and artifact map](TEMPORAL_GUARD_INTEGRATION.md#기존-연구와-실제-연결-범위) |
| Integrated prototype | An opt-in `/time` route for historical counts and peaks, with retained-summary, unconfirmed-model, and abstained outcomes. | [Temporal decision code](../../app/temporal_guard.py) · [Retained bundle exporter](../../scripts/v8_export_temporal_bundle.py) · [Chat route](../../app/chat/router.py) |

Keep the port, surge, and collector-rule explorations available for an appendix. Bring them into the main argument when they explain a specific weakness, such as treating a port hint as an application label or applying an MTU rule without knowing the collector's byte-counter semantics. Confirm final attribution with the team before submitting the manuscript.

If the paper uses the rule-card study, give one concrete test and the reason it could flag unreliable evidence. For counters measured over the same packets, positive bytes with zero packets can indicate an inconsistency. The v2 study considered the source of each threshold, how often hard rules were violated on real rows, whether flagged development answers had an above-average error rate, and whether applying the rule meant withholding the answer. The paper can then compare row validity with answer validity. A plausible synthetic row supports one check, while a set of plausible rows can still miss a protocol or distort a date. [GuardTel v2 card definitions](../../sunghyun_lab/research_1206/README.md#2-최종-기준-guardtel-v2-검사-24개)

## 3. Follow one query through the system

Carry the question “How many TCP flows with at least two packets started in this hour?” through both stages. Define a **profile** as a predeclared filter combination for which the bundle holds counts, bounds, or model estimates. Specify UTC, the five-minute resolution used in the IoT-23 example, and the half-open range `[start, end)`. The prototype expects time-aligned endpoints and a supported profile.

```text
At ingestion or during offline preparation
  Flow records → UTC time bins and protocol / packet-count groups
      ├─ Retain aggregate counters and bounds
      └─ Fit or run a generator → retain matching per-bin estimates

At query time
  Operator question → profile and time range → GuardTel
      ├─ Retained evidence supports an answer → ANSWER with source or range
      ├─ Eligible model families agree         → UNCONFIRMED estimate
      └─ Insufficient or conflicting evidence  → ABSTAIN with reason
```

1. **Build retained evidence.** The local adapter imports previously retained marginals and, when available, coarse packet histograms. It binds those inputs and any estimate series to one capture and grid. A bucket wholly inside the filter contributes to both bounds. A bucket only partly inside contributes uncertainty. For example, if 10 flows are in a bucket covering 1–3 packets and only the bucket total is known, between 0 and 10 of those flows satisfy “at least two packets.” A retained packet total can tighten that interval. Add per-bin lower and upper bounds over the requested hour.
2. **Choose a supported answer.** A count can be exact when the endpoints match. Otherwise the prototype can choose a representative integer if it falls within the prescribed tolerance for every possible true count in the interval and the lower bound is positive. Its count tolerance is `max(10 flows, 0.5 × true count)`. A zero answer requires the retained upper bound for the entire range to be zero. Explain that a missing bin leaves coverage unknown. For a peak, a positive lower bound at the chosen bin must meet or exceed the upper bounds of all other bins. Such a bin can be a true maximum even if the maximum is tied.
3. **Evaluate model estimates when the summary is insufficient.** The local time-conditioned decoder maps a time-bin and protocol embedding to a distribution over packet and byte categories. It scales the predicted proportions using retained time-bin/protocol totals. Some historical model arms therefore already use marginal counts, and protection OFF means the release check is off. The prototype can import model estimate series and requires at least three available estimates from at least two pipeline families. Three PrvTel training seeds represent three witnesses from one family. The count gate compares estimates with their median and applicable retained evidence. A model-only zero is withheld. For peaks, it compares the peak bin and the set of high-mass bins that together contain at least 80% of the estimate. Those bins can be nonadjacent. The temporal implementation uses selected ideas from the v2 studies. The evaluated v2 rule engine and GuardTel-T remain separately versioned.
4. **Explain the result that the operator sees.** A summary-supported answer shows its evidence source and may carry a range. This range encodes the possibilities allowed by retained counts. An unconfirmed result is labeled as model agreement. A withheld answer records a reason such as `one_family`, `unsupported_question`, or `outside_archive_or_unaligned_time`. In the research setup, an isolated evaluator can later compare these outputs with a reference computed from the archive. That reference stays outside query serving. [Temporal decision code](../../app/temporal_guard.py) · [Code and execution details](TEMPORAL_GUARD_INTEGRATION.md#새-서비스의-동작) · [Frozen evaluation contract](10_EVAL_CONTRACT.md#6-information-allowed-in-serving)

## 4. Write Methods and Results around the evidence

For each study, state the archive and observation period, sampling or inclusion rules, available fields, bucket width, query families, and number of queries. Report which queries were used for development, which were separately held out, and when the policies were fixed. Identify what each arm retained. Report the serious-error definition beside each results table, because the local count study, the v2 time study, and the integrated prototype use different rules for some outcomes.

### Lead with the local comparison on the same questions

The existing multi-field study ran 13,146 fixed count questions. A count was scored as seriously wrong when its absolute error exceeded the greater of two flows or 5% of the reference count, up to floating-point tolerance. Protection OFF/ON are the names of the earlier experiment arms. The integrated `/time` method is a separate artifact with its own default tolerance.

| Method | Answers / 13,146 | Serious errors among answers | Answered queries with positive reference / 2,156 |
|---|---:|---:|---:|
| PrvTel estimate, protection OFF | 11,622 | 3,703 | 2,121 |
| PrvTel estimate, protection ON | 7,888 | 0 | 335 |
| Retained evidence only | 12,248 | 0 | 1,998 |

Discuss both effects. Protection withheld many answers, including questions whose real count was positive. The summary-only arm answered more questions overall and among the positive cases than protected PrvTel in this study. The aggregate counts do not establish which individual questions were answered only by the model. Determining that overlap requires paired decisions. Provenance is `results/guardtel_multifield_v1/summary.json`, keys `all.prvtel_off`, `all.prvtel_on`, and `all.evidence_only`. The scoring function is `metrics` in `scripts/guardtel_multifield.py` in the local research workspace.

### Use other studies to explain why the result matters

- **Local archive transfer study.** Across five archives and 7,896 questions, OFF released 7,831 answers with 47 errors, ON released 6,541 with zero observed errors, and summary-only released 6,645. One IoT-23 archive contributed 5,952 questions. Show per-archive results when making a transfer argument. This study used query-specific allowances, including a separate peak rule. Provenance is `results/guardtel_archive_transfer_v3/summary.json`, top-level `prvtel_*`, `summary_only_answers`, and `archive_results`.
- **GuardTel v2 failure analysis.** The v2 README reports five ICMP-related errors among nine errors in the deployed model set. The four-family Round 11 mixes reported 39% coverage and 0.8–2.4% error among displayed answers. Use the false-zero case to motivate an independent absence rule. Use the low coverage to show the cost of strict consensus. The separate GuardTel-T study also reported 16 errors among 23 displayed PrvTel-T witness answers in the relevant time comparison. [GuardTel v2 results](../../sunghyun_lab/research_1206/README.md#3-주요-결과-숫자는-보고서와-같아요)
- **Independent team comparison.** The fine synopsis answered 144/144 in-grid and 124/144 off-grid questions with zero observed serious errors under the team contract. The separate Bilol integration exploration offers a useful counterpoint. On one archive's 1,024 mixed-validation questions, the fine synopsis answered 978 with zero errors. Fine plus the transferred gate answered 1,001–1,007 across three seeds, with 5–12 serious errors. Present this as additional coverage with observed risk in a separate workload. [Team synopsis evidence](../results/team_research_2026-11-26/evidence.json) · [Transferred-gate exploration](../../README.md#selected-bilol-backend-integration--november-30-2026)
- **Integration demonstration.** On one hour of IoT-23 capture `iot23_34_1`, the service showed 778 TCP flows, a UDP peak window starting at 14:55 UTC, and a representative count of 639 for TCP flows with at least two packets with retained bounds of `[517, 761]`. The three restored PrvTel seeds did not qualify as diverse witnesses for a profile with no imported summary. Use these as worked examples of the query path and decision labels. [Prototype verification](TEMPORAL_GUARD_INTEGRATION.md#로컬-실행)

The local result filenames above refer to the CSE310 research workspace under `prvtel_cuts`. The repository contains the prototype, the integration record, and the linked team evidence. Request the aggregate-only local reports from the experiment owner if you need to validate the figures on a team checkout. Keep raw or synthetic row exports and per-query reference answers in their approved research locations.

## 5. Discuss when the model earns its place

The strongest baseline is a summary given the same opportunity to spend bytes. Ask whether a model would have helped more than spending its storage budget on finer time bins or more joint counters. A model-only or summary-only result also tells you what the layer contributed. If the paper includes a next evaluation, use the same archives, query templates, and error rules for every arm and compare the following configurations.

| Configuration | Question it answers |
|---|---|
| Available model estimates with protection OFF | What is the starting coverage and error before a gate withholds estimates? |
| Strong summary only | What can the stored population evidence support at the same byte budget? |
| Diverse-model agreement only | How much error can agreement screen without the retained query bounds? |
| Summary first, then diverse-model agreement | Which additional queries get an estimate, and what risk comes with those estimates? |

Freeze query profiles, archive splits, model families, scoring, and budgets before seeing new reference answers. Keep earlier one-shot rounds as reported evidence and use a fresh held-out suite for the integrated comparison. Include aligned time counts and peaks first. Add rare and positive-reference cases, profile gaps, and boundary cases explicitly. Compare several training seeds within a family and several distinct families. Use capture-level results to show what transfers beyond the largest archive.

Report **coverage** as released responses divided by eligible questions and **serious-error rate** as serious errors divided by the responses being examined. Give the counts with the percentages. Show summary-supported and unconfirmed-model coverage separately, then state which statuses are included in each curve. Break out correct extra responses, erroneous extra responses, and false zeros on queries with positive reference counts. Compare at matched coverage or show a risk–coverage curve so a restrictive gate does not look better solely because it withholds more. If reporting storage, count every retained input used at serving, including counters, generated banks, model weights when needed, and metadata. State the compression and runtime accounting boundary. Treat several seeds on one archive as repeated trials on that archive.

For discussion, let the result determine the headline. If the model contributes additional low-error answers beyond a cost-matched summary, identify the query families and report the incremental cost. If it contributes little coverage or adds too much error, state where summaries were sufficient and what that means for deployment. Both outcomes address the research question.

## 6. Close with limitations and a defensible conclusion

- **Scope of questions.** The integrated prototype handles aligned historical counts and peaks for named profiles. Arbitrary filters, missed capture windows, and unrestricted incident reconstruction remain outside the demonstrated scope.
- **Quality of retained evidence.** Certification depends on sound bounds for the same archive and the claimed population. Short traffic bursts can be lost at coarse resolution. A peak identifies a time bin of high recorded activity. Evidence about incident type or cause comes from additional labels or operator records.
- **Model coverage and generalization.** A shared training source can still introduce correlated errors across different architectures. Full integrated accuracy and incremental benefit across several generator families on a matched temporal benchmark remain unmeasured.
- **Privacy and external validity.** The experiments use non-private models and summaries. The raw-free serving boundary describes file access at inference. Privacy properties, production deployment, and results outside the tested archives require their own evidence.

Write the abstract after deciding which result leads. Use four moves in order. Give one operator question and the retention constraint, describe the two evidence sources and the gate, give the strongest supported comparison with its denominator, then state the scope of the conclusion. A system figure can trace the same question from collection to the returned label. A result figure can show coverage and serious errors side by side, with a separate panel for positive-reference queries or for questions added by the model. Every caption should identify the workload and policy version.

**Possible conclusion for a report today**

> We implemented a historical query path that uses retained summaries when they support an answer and reports model-based estimates with their uncertainty made explicit. In our prior multi-field workload, the summary-only arm answered more questions than protected PrvTel, with zero observed serious errors under that experiment's tolerance. The prototype demonstrates how to combine the two sources in one service. Measuring the additional coverage and error from diverse models under a matched storage budget remains the next empirical question.

**Draft check before handoff** — For each quantitative claim, record the artifact and key, archive, question population, scope, denominator, tolerance, and policy version. Keep measured results, prototype examples, and proposed evaluations distinguishable in the abstract, tables, and figure captions. The writing team can choose a focused course report from the available evidence or an expanded manuscript after the matched temporal evaluation.
