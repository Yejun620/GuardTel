# Earlier proposal: Budgeted Retention for Conditional Network Analytics

Prepared: 2026-10-28. Companion: `01_PRVTEL_CONTEXT.md`.

**Scope:** this is the earlier literature-grounded retention-allocation proposal. The answer/abstain-only GuardTel gate in the team's later presentation is a different project. Do not silently substitute that gate or a dashboard for this research task. No experimental improvement is established by this handoff.

## Question and intended contribution

Under fixed complete retained size and a stated privacy budget, what should a telemetry archive retain to preserve useful historical answers? First locate the loss, then test a targeted remedy under measured compute costs.

PrvTel is a candidate backbone and comparator, not an assumed winner. The intended contribution is a reproducible explanation of conditional-query failures plus a tested allocation rule. A generator-plus-summary combination alone is not a novelty claim.

## Diagnose before changing the system

For the **same archived window**, compare query answers from:

1. Original records, accessible only to an offline evaluator.
2. The private intermediate representation/table before VAE fitting.
3. The fitted generator with large synthetic draws.
4. The finite draw used for actual serving; repeat draws to measure variation.

These comparisons distinguish private-representation distortion, additional model approximation and sampling variation. Their errors can cancel; do not claim they add neatly. If privacy-stage loss dominates, extra summaries of the same private input cannot restore it. Evaluate a stronger private representation or report that bottleneck.

## Mechanism to test

Keep a generator **and selected private conditional histograms** within one total byte cap:

1. Produce one private intermediate release per archive, privacy setting and seed; reuse it across representation and storage-allocation comparisons.
2. Define public candidate field combinations and bins. Histograms hold counts and bounded byte sums, not original rows.
3. Try several storage splits, including generator-only. Fit a smaller generator when summaries consume more bytes.
4. Rank candidate histograms by importance-weighted discrepancy between private-input and generator answers on development queries, normalized by public scales and divided by serialized cost. Uniform query weights are a reasonable initial control. This is a proposed heuristic, not a validated algorithm.
5. For a fully covered query, combine disjoint cells of one suitable histogram. Otherwise use the generator. Do not double-count overlapping summaries or interpolate unsupported predicates without evaluating the error.

Selection uses only private outputs and public query definitions, never final-test true answers. Recompute discrepancies for the generator used in each allocation. Histograms should support multiple queries, not merely cache final-test answers.

## Minimal experiment

- **Data:** start with 50k–100k flow records and a small field subset. Audit accessible PrvTel-supported flow datasets; CIDDS-001 is an alternative requiring adaptation and is partly emulated. Verify timestamps before promising time-window experiments. Dataset and hardware remain choices to confirm.
- **Queries:** `COUNT` and bounded `SUM(bytes)` with 1–3 filters over protocol, ports, numeric ranges and time where available. Include common, rare and zero-result groups. No joins, exact flow tracing or intrusion-classification objective initially.
- **Splits:** separate development, allocation-validation and final-test queries. Hold out predicate combinations/templates, not just nearly identical constants. Fit the archive representation to its source window; later windows are separate archive replications, not the truth for the original window.
- **Counts:** declare the archive-size assumption. For N represented rows and m matches among M synthetic rows, estimate count as `N*m/M`. N must be public or appropriately privatized. Keep identical clipping/units in reference and approximate queries.

## Fair baselines and measurements

Mandatory comparisons: generator-only using the available budget; direct private graphical representation; compressed private intermediate table; summary-only where supported; uniform-summary hybrid; selected-summary hybrid. Mark oversized or unsupported configurations explicitly. Add AIM-style workload allocation if feasible. A compressed exact table is a labeled non-private reference, not a privacy-matched competitor.

For each budget, count decoder/model state, any latent state, transforms, embeddings, bins, dictionaries, summaries, row-count information and required metadata. Common runtime code can be excluded only consistently. Count any persisted synthetic cache. Compare complete sizes, not weights plus uncounted extras.

Report absolute and stabilized relative query errors, median/p95 and rare/zero-group results, query latency, construction time, CPU/GPU use and peak RAM. Declare denominator floors before testing. Compare accuracy–storage curves with the same privacy settings, source data and serving sampling budget; repeat feasible configurations across seeds.

## Privacy and serving boundary

Specify adjacency, epsilon, delta if applicable, public domains and clipping. Post-processing one valid private release adds no privacy loss by itself; fresh releases from raw data require composition accounting. Raw-dependent selection, preprocessing or tuning needs its own treatment. A ledger is not a privacy proof.

Trusted preprocessing reads raw records during archive construction. After construction, serving reads only retained artifacts; research originals and final-test oracle answers remain isolated offline. Demonstrating access isolation does not prove deletion of every copy. A non-private debugging run must be labeled separately.

## First tasks for Codex

1. Read both files, inspect the existing repository and instructions, and preserve existing work. Record hardware, dataset access, implementation gaps and actual reproduction status.
2. Complete one small PrvTel-family/private-synopsis pilot and a consistent count/sum evaluator. If changing the original method, document the deviation.
3. Implement stage attribution, complete artifact-size accounting and the simplest baselines. Establish where losses occur before adding the hybrid.
4. Implement uniform then discrepancy-selected histograms. Freeze selection/evaluation choices before final-test scoring. Run appropriate correctness checks, including count scaling and histogram coverage/double-counting.
5. Deliver configurations, query definitions, machine-readable results and a short analysis. Report negative findings. Avoid a large dashboard, ensemble or new model architecture until the core comparison works.

Target from the team presentation: December 7, 2026. Runtime, reproduction success, novelty and accuracy gains must be verified, not assumed. Hardware availability may differ from earlier CPU-first planning.

## Prior art and source context

- [Earlier problem-centered synthesis](https://chatgpt.com/library?file_id=libfile_3f8de64e6e148191ba40819a1553363f&account_id=personal), pp. 11–13: this proposal's basis.
- [PrvTel](https://www.usenix.org/system/files/nsdi26-zhou-yajie.pdf): learned private retention.
- [AIM](https://www.vldb.org/pvldb/vol15/p2599-mckenna.pdf): private workload measurements and supported-query uncertainty bounds.
- [ShadowAQP](https://www.vldb.org/pvldb/vol16/p4216-gu.pdf): conditional generation, allocation and retained outliers; important hybrid prior art.
- [OmniSketch](https://arxiv.org/abs/2309.06051): multidimensional predicates; sketches are not limited to one fixed query.
- [BtrBlocks](https://www.cs.cit.tum.de/fileadmin/w00cfj/dis/papers/btrblocks.pdf): strong compression reference.
- [CIDDS official dataset source](https://www.hs-coburg.de/forschen/cidds-coburg-intrusion-detection-data-sets/).

