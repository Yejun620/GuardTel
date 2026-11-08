# 10 — GuardTel evaluation contract (Phase 1)

- Status: **v1.0, FROZEN 2026-11-08.** Jungu approved §3–§11 unchanged; `calibration_v1` was
  generated and audited (0 violations); hashes are in §3.6. Changes follow §13 only.
- Date: 2026-11-08. Author: Jungu (with Claude Code). Base: branch `jungu/readiness` @ fed9061.
- Inputs: `docs/reports/00_READINESS.md`, `docs/EVALUATION_PROTOCOL.md`,
  `configs/evaluation/query_split_v1/`, GuardTel research proposal (2026-10-26),
  CSE310 proposal slides (2026-10-26), direction proposal (2026-10-31), team research brief (2026-10-31).
- Machine-readable copy: `configs/evaluation/contract_v1.json`, pinned by
  `contract_v1.json.sha256`; the loader refuses a modified file. Code reads constants only from it.
  If the two disagree, this document wins and the disagreement is fixed by an amendment (§13).

## 한국어 요약

이 문서는 **게이트를 만들기 전에** GuardTel을 어떻게 채점할지 고정해요. 게이트 자체는 P3 릴리스(11-21)에서 고정해요.

- **심각한 오류**: `|추정 − 정답| > max(0.5 × |정답|, 하한)`. 하한은 COUNT 10 flows, SUM(IN_BYTES) 49,369 B(평균 flow 10개분), MEAN(duration) 10 ms예요.
  쉽게 말해 "정답의 절반 넘게 틀렸고, flow 10개분보다 크게 틀린 답"이에요.
- **주 지표**: 응답률 70%(최종 96개 중 67개 응답)에서 응답한 쿼리 중 심각한 오류 비율(SR@70)이에요. 비교 대상은 보정 세트에서 가장 강했던 단순 게이트예요.
  "지지됨" 판정 조건은 차이의 95% CI가 0 아래이고 상대 감소가 30% 이상인 경우예요.
- **보정 워크로드**: 384개(복잡도별 128개, COUNT/SUM/MEAN = 50/25/25%)예요. 복잡도 1은 연산자 `lt`/`ne`만, 복잡도 2–3은 최종이 쓰지 않은 44개 컬럼 조합만 써요.
- **새로 발견한 누출 구멍**: 연산자만 나누면 `COUNT(X lt v) = N − COUNT(X ge v)`처럼 최종 쿼리의 정확한 거울상이 생겨요. 오류 크기도 똑같아요.
  그래서 규칙 A–D를 추가했어요: 최종에 나온 값 금지(숫자 임계값은 2배 이상 떨어뜨림), PROTOCOL은 복잡도 2–3에서만, 보수(complement) 쌍 금지, 정체성 중복 금지.
- **추정 방식**: seed42 번들에서 20k행 풀 20개(샘플 seed 1000–1019)를 만들어 평균해요. 불일치 신호에는 저장된 다른 모델 출력 5개를 써요.
- **P2 체크포인트**: 단일 신호 중 하나라도 보정 세트 AUROC의 95% CI가 0.5를 넘으면 GO예요. 아니면 진단 연구로 전환해요. 기준값(τ)은 이때 바꾸지 않아요.
- **상태**: 2026-11-08 위 숫자 그대로 승인·동결(v1.0)했어요. 보정 세트 384개를 생성했고 누출 감사 위반은 0이에요.
  실행기 일치 불일치 0, 개발 정답 재현 일치예요. 해시는 §3.6에 있어요.

## 1. What this contract fixes

It fixes how GuardTel is judged before any gate exists: the serious-error label, the calibration
workload, the information the gate may use, the baselines, metrics, coverage target, hypotheses,
decision rules and the P2 go/pivot rule. It does **not** fix the gate. The gate is frozen at
release (P3, no later than 2026-11-21) using development and calibration data only (§8).

- **Unit of evaluation:** one aggregate query against one fixed archive.
- **Archive:** `data/processed/nf_unsw_nb15_v2/pilot_selected.csv`, N = 20,000 rows, 8 fields,
  SHA-256 `f88246d6…`. This file is byte-identical to the deployed model's training source (R4).
- **What is held out:** query identities and templates, not rows or time (`EVALUATION_PROTOCOL.md`).
- **Privacy:** every model is non-private. `privacy_guarantee_claimed: false` everywhere. No DP statement is made.

## 2. Query suites

| Suite | File | Size | Role | Truth computed |
|---|---|---|---|---|
| Development | `configs/evaluation/query_split_v1/development.json` | 8 | Sanity checks, executor parity, demo. Too small to fit anything. | Already inspected |
| Calibration | `configs/evaluation/calibration_v1/queries.json` | 384 | P2 signal study; gate fitting and selection; threshold; choosing the primary comparator | P1-6 |
| Final | `configs/evaluation/query_split_v1/final_queries.json` | 96 | One-shot test (P5, 2026-11-22) | Only after the release freeze |

Before the release manifest exists, final queries are not executed, no answers are computed and no
features are computed for them. Parsing their definitions for the leak audit is allowed, as in R6.

## 3. Calibration workload v1

### 3.1 Composition

384 queries: 128 at each predicate complexity (1, 2, 3). Within each complexity there are
64 `COUNT(*)`, 32 `SUM(IN_BYTES)` and 32 `MEAN(FLOW_DURATION_MILLISECONDS)`. This is the same
aggregate mix as the final suite (50/25/25) at four times its size.

### 3.2 Templates kept apart from the final suite

- **Complexity 1:** operator `lt` on numeric columns and `ne` on the two port columns. The final
  suite uses only `eq`/`ge` at complexity 1 (R6). PROTOCOL is not used at complexity 1 (Rule B).
  Each aggregate draws its quota without replacement from the 72 complexity-1 atoms (§3.5). There is
  no per-column quota, because the small grids (IN_PKTS, OUT_PKTS) could not supply an equal share.
- **Complexity 2–3:** column sets come only from the 44 sets that no final query uses
  (11 at complexity 2, 33 at complexity 3; `runs/readiness/20261108T071742Z/R6_calibration_template_space.json`).
  Sets are filled round-robin, with one pointer that continues across aggregates, so the per-set
  totals differ by at most 1 (expected: 11–12 per set at complexity 2, 3–4 at complexity 3).
- **Complexity 2–3 operators:** numeric atoms use `ge` or `lt` (probability 0.5 each). Port and
  PROTOCOL atoms use `eq` (0.8) or `ne` (0.2). Operators are therefore not confounded with complexity.
- Each column appears at most once per query.

### 3.3 Leak rules

An operator split alone is not enough. All columns are integers, so a calibration query
`COUNT(X lt v)` equals `N − COUNT(X ge v)`. Its pooled estimate is likewise `N − ĉ`, so its
absolute error equals the final query's absolute error exactly. Similarly,
`SUM(IN_BYTES | PROTOCOL ne 6)` equals the development total `sum_in_bytes` minus
`SUM(IN_BYTES | PROTOCOL eq 6)`. Calibration labels could then mirror final labels. The rules:

- **A — calibration-only values.** For every column except PROTOCOL, a calibration atom never uses
  a value that column has in the final pool. A numeric threshold `t` must also be at least a factor
  of 2 from every final threshold `f` of the same column: `max(t, f) / min(t, f) ≥ 2`. This removes
  exact complements and near-duplicates.
- **B — PROTOCOL.** PROTOCOL atoms (values 1, 6, 17) appear only at complexity 2–3, so they always
  come with at least one Rule-A atom. Protocol totals are already exposed by the development queries
  (`all_flows`, `tcp`, `udp`).
- **C — no complement siblings.** No two calibration queries, of any aggregate, may have predicate
  sets that differ only by complementing one atom at the same value (after §3.4 canonicalization).
  This blocks rebuilding a query by summing a two-way partition. It applies across aggregates because
  COUNT and SUM partitions together also recover a MEAN.
- **D — identity.** No calibration query's canonical form may equal any development or final query's.

**Consequence.** Every calibration query contains an atom whose value never occurs in the final
pool, and no exact one-column partition can remove that atom. So no final answer can be derived
exactly from calibration and development answers. Approximate information (a nearby threshold
on the same column) remains; the factor-2 rule bounds it, and §14 lists it as a limitation.

**Leak audit** (`scripts/p1_leak_audit.py`): parses the final suite without executing it and
checks A–D, column-set disjointness at complexity 2–3, operators at complexity 1, and that complexity 1
has no PROTOCOL atom. v1.0 requires zero violations.

### 3.4 Canonicalization

Before uniqueness and complement checks, rewrite `le v` → `lt v+1` and `gt v` → `ge v+1`
(all columns are integers). Complements are `lt v ↔ ge v` and `eq v ↔ ne v`. Predicates are sorted by
(column, operator, value). The canonical JSON otherwise matches `freeze_query_split_v1.canonical`.

### 3.5 Value grids (chosen without reading data)

The grids were derived from the final pool's thresholds (to satisfy Rule A) and from IANA
well-known service ports. No data rows, oracle answers or synthetic outputs were read to choose them.

| Column | Final pool (excluded) | Calibration grid |
|---|---|---|
| IN_PKTS | ge 2, 8, 32 | 1, 4, 16, 64, 128, 256 |
| OUT_PKTS | ge 1, 4, 16 | 2, 8, 32, 64, 128, 256 |
| IN_BYTES | ge 64, 512, 4096, 65536 | 32, 128, 256, 1024, 2048, 8192, 16384, 32768, 131072, 1048576 |
| OUT_BYTES | ge 64, 512, 4096 | 32, 128, 256, 1024, 2048, 8192, 32768, 131072, 1048576 |
| FLOW_DURATION_MILLISECONDS | ge 10, 1000, 60000 | 1, 5, 20, 50, 100, 200, 500, 2000, 5000, 10000, 30000, 120000, 600000 |
| L4_DST_PORT | eq 21, 22, 25, 53, 80, 110, 123, 443, 445, 3389 | 0, 23, 69, 111, 135, 137, 139, 143, 161, 179, 389, 993, 995, 1433, 1900, 3306, 5060, 5353, 8080, 8443 |
| L4_SRC_PORT | eq 0, 53, 443 | 20, 67, 80, 123, 137, 1900, 5353, 8080 |
| PROTOCOL | eq 1, 6, 17 | 1, 6, 17 (complexity 2–3 only) |

Complexity-1 atom supply: 44 numeric `lt` atoms + 28 port `ne` atoms = 72, enough for the 64 distinct
COUNT queries required.

**One allowed revision before v1.0.** After P1-6, if more than 60% of calibration queries have true
support 0, or fewer than 15% have support ≥ 100, the grids may be revised once. The revision must be
documented in the changelog and must still pass the leak audit. No final-suite information is used.
No other data-dependent change to the calibration set is allowed.

### 3.6 Generation record

`scripts/p1_make_calibration.py`, seed 20261108. Inputs are the schema, the grids above and the free
column sets. It refuses to overwrite existing files and writes `queries.json` and `manifest.json`
(hashes, counts by complexity, aggregate and template, and rule-check results).

| Item | Value |
|---|---|
| `calibration_v1/queries.json` SHA-256 | `0d23e24f478ffa3307e913e2ded37d0b7e27e4c32e89bf37aaf86d181ca19b38` |
| `calibration_v1/manifest.json` SHA-256 | `13b3ba90b52470c2ad56f32be2657c84b786d7a9f25cf80a7385ed661260095b` |
| Leak audit result | passed: 384 checked, 0 violations, 0 final queries executed (`runs/p1/leak_audit.json`) |
| Calibration truth file SHA-256 (offline, `runs/oracle/calibration_v1_truth.json`) | `2f52acdcd7703e6b64d7a9b7448883258e98fbebac6df0b55fd268c3b6afb225` |
| `contract_v1.json` SHA-256 | `39f2109b908164ef398664be70d447dedf8e66f91ccbaff66e4c1783a7923d9c` |

P1 checks recorded in `runs/p1/oracle_report.json`:
- Executor parity: 0 mismatches on 392 queries (calibration + development), on both the raw archive
  and the saved seed-42 synthetic output (numpy ≈0.2 ms vs ≈5.6 ms per query).
- The development truths reproduce `development_truth.json` exactly.
- Calibration true support: 29.4% are 0 and 55.5% are ≥ 100, so the §3.5 revision trigger was **not**
  met and the grids are unchanged. 26 MEAN truths are undefined (true support 0).

## 4. Estimation protocol (the same for every policy)

- **Deployed generator:** `native_nonprivate_seed42_v1`. It is the only available bundle, it was
  chosen before any calibration or final result existed, and it is the middle of the three seeds
  on development (0.336 vs 0.297 and 0.354). Its manifest hash is in `configs/inference/team_model.json`.
- **Pools:** K = 20 pools of n = 20,000 rows each, sample seeds 1000–1019. These are distinct from
  the training seeds 42–44. Pools are generated once on CPU (R1: about 1.3 min) and cached. The cache
  hash goes into the release manifest.
- **Estimate ê:**
  - COUNT and SUM: the mean of the per-pool estimates (scale N/n = 1).
  - MEAN: the pooled ratio Σₖ sumₖ / Σₖ supportₖ.
- **Synthetic support Ŝ:** the mean number of qualifying rows per pool. Ŝⱼ is the same for atom j alone.
- **Answerability:** a MEAN query is unanswerable when Σₖ supportₖ = 0. That is a **forced abstention
  for every policy**. COUNT and SUM are always answerable; 0 is a valid answer.
- **Reference outputs (used for disagreement only, never as the answer):** the five other saved
  outputs in `examples/development_evaluation/`: non-private seeds 43 and 44, and noise-variant v2
  seeds 42, 43 and 44. Each has 20,000 rows and is SHA-verified against that directory's manifest.
  The saved non-private seed-42 CSV is excluded because it comes from the deployed model.
- **Executor:** a numpy columnar implementation. It must match `team_demo.execute_query` on every
  calibration and development query (P1-5); `execute_query` defines the semantics.

All policies use the same ê. They differ only in which queries they answer.

## 5. Serious-error label (offline only)

For a query with oracle truth y (computed on the archive) and estimate ê:

```
serious = |ê − y| > max(τ_rel · |y|, τ_abs[aggregate])
τ_rel = 0.5
τ_abs[COUNT] = 10 flows            (0.05% of N; the 1–9 / 10–99 support boundary)
τ_abs[SUM(IN_BYTES)] = 49,369 bytes (10 × mean IN_BYTES per flow = 10 × 98,737,474 / 20,000,
                                     from the inspected development answer sum_in_bytes)
τ_abs[MEAN(FLOW_DURATION_MILLISECONDS)] = 10 ms (smallest duration threshold in the frozen workload)
```

In words: an answer is seriously wrong when it misses by more than half the true value **and** by more
than the equivalent of ten flows. This keeps the paper's relative-error convention while stopping tiny
denominators from dominating (proposal Q07).

| Case | Label |
|---|---|
| COUNT/SUM with y = 0 | serious iff ê > τ_abs |
| MEAN, y defined, ê undefined | forced abstention (no label needed; still counts in the coverage denominator) |
| MEAN, y undefined (true support 0), ê defined | serious (reports a mean for an empty set) |
| MEAN, both undefined | forced abstention |

Also logged per query: absolute error; relative error where y ≠ 0; |ê − y| / N for COUNT; and
existence errors (y = 0 with ê ≥ τ_abs, or y ≥ 10 with ê = 0).

**Sensitivity (secondary only):** τ_rel ∈ {0.25, 1.0} with the same floors. The primary claim uses τ_rel = 0.5 only.

## 6. Information allowed in serving

**Allowed gate inputs:**
- the query specification;
- the deployed model's cached pools and bundle metadata, including its port and protocol vocabularies;
- the five reference outputs;
- the public schema and the archive row count N;
- constants from `contract_v1.json`;
- gate parameters fitted offline.

**Forbidden:**
- raw archive rows, or any statistic computed from them other than N and τ_abs[SUM];
- the true answer or true support of any query in any suite;
- anything about the final suite before release;
- `development_truth.json`.

**Raw-derived items that reach serving** (recorded in the privacy ledger): N; τ_abs[SUM] (one scalar
derived from a development answer); and the gate parameters (fitted on calibration labels). Under a
DP deployment these would need budget. No DP claim is made here.

**Enforcement:** (i) a static test that no serving module imports `guardtel.oracle`; (ii) an
audit-hook test (the R7 method) that blocks `data/`, `runs/oracle/`, `development_truth.json` and
`final_queries.json` while features and decisions are computed for all calibration queries.

## 7. Policies compared

Convention: a higher score means riskier. A policy at coverage c answers the round(c·n) lowest-score
answerable queries. Forced abstentions always come last.

| Policy | Score | Role |
|---|---|---|
| Answer-all | — | coverage = answerable fraction; risk = base rate |
| Always-abstain | — | sanity reference; coverage 0 |
| Random | expected value | chance reference |
| Support-only | −Ŝ | simple baseline (proposal: mandatory) |
| Variance-only | s_var = sdₖ(êₖ) / max(τ_rel·\|ê\|, τ_abs) | simple baseline (mandatory). MEAN with < 2 defined pools → +∞ |
| Disagreement-seed | d_seed = maxₘ \|êₘ − ê\| / max(τ_rel·\|ê\|, τ_abs), m ∈ {non-private 43, 44} | simple baseline |
| Disagreement-all | the same over all five reference outputs | simple baseline |
| Oracle | the serious label itself | upper bound; offline only |
| GuardTel combined gate | §8 | the method under test |

- Scaling variance and disagreement by the serious-error tolerance expresses them in
  "tolerance units": d > 1 means another model's answer would itself count as a serious error
  relative to ours. If a reference's MEAN is undefined while ê is defined, that reference contributes +∞.
- **Primary comparator:** whichever of {support-only, variance-only, disagreement-seed,
  disagreement-all} has the lowest **calibration** SR@70. It is recorded in the release manifest before P5.
  **Tie rule (amendment 2026-11-09):** if several baselines share the lowest calibration SR@70, the
  one with the lower calibration AURC is chosen; if they still tie, the earlier one in the order
  support, variance, disagreement-seed, disagreement-all wins. Applied in P2: variance-only and
  disagreement-seed tied at 0.15985, and disagreement-seed won on AURC (0.0944 vs 0.0964).
  Variance-only is still reported in full alongside it.

- **Ties:** when the cutoff splits a group of equal scores, use the expected value under uniform
  random tie-breaking (fractional inclusion of the tied group). This is exact and needs no seed.

## 8. Combined gate: fixed now vs fixed at release

**Fixed now:**

- **Feature whitelist** (all permitted by §6):
  1. complexity (1–3);
  2. aggregate type (one-hot);
  3. log10(1 + Ŝ);
  4. minⱼ log10(1 + Ŝⱼ), the smallest single-atom support;
  5. dependence ratio log((Ŝ + 1) / (N · Πⱼ(Ŝⱼ / N) + 1)), joint support vs the independence prediction;
  6. log1p(s_var);
  7. log1p(d_seed);
  8. log1p(d_all);
  9. out-of-vocabulary flag: a queried port or protocol value that is absent from the model vocabulary,
     so the generator can never emit it;
  10. top-1% share: the share of the pooled aggregate contributed by the top 1% of qualifying synthetic
      rows (SUM/MEAN; 0 for COUNT).

  Infinite values are capped at 10³ before log1p.
- **Candidate families (no others):**
  - **G1:** L2 logistic regression on standardized features 1–10, C ∈ {0.01, 0.1, 1, 10}.
  - **G2:** a two-signal blend, score = −log10(1 + Ŝ) + λ · log1p(d), with d ∈ {d_seed, d_all} and
    λ ∈ {0, 0.25, 0.5, 1, 2, 4}. λ = 0 is support-only.
- **Selection:** 5-fold cross-validation on calibration, grouped by template (complexity 1: column +
  operator; complexity 2–3: column set), fold seed 310. The criterion is mean out-of-fold SR@70. A
  one-standard-error rule prefers G2, then smaller C or λ. The chosen configuration is refit on all
  of calibration.
- **Deployment threshold t\*:** the calibration score quantile that gives 70% calibration coverage,
  counting forced abstentions.

**Fixed at release (≤ 2026-11-21):** the chosen family and hyperparameters, fitted parameters, t\*,
code hashes, and the primary comparator. All are recorded in `configs/release/release_v1.json`.

## 9. Metrics

**Primary — SR@70:** the serious-error rate among answered queries at 70% coverage, computed by rank
as in §7. On the final suite that means 67 of 96 queries answered.
Coverage = answered / all queries in the suite; forced abstentions count as not answered.

**Secondary:**
- the full risk–coverage curve, and AURC normalized over [0, c_max];
- risk AUROC among answerable queries;
- false-reassurance rate at 70%: answered serious / all serious;
- **deployment-faithful result:** with t\* fixed from calibration, the realized final coverage and
  serious-error rate, for the gate and for each baseline (each with its own calibration t\*);
- error among answered queries: median absolute error, median relative error (y ≠ 0), normalized count error;
- reliability of G1 probabilities (5 equal-count bins), if G1 is chosen;
- cost: retained bytes per artifact; decision latency p50/p95 on CPU with a warm cache; pool build
  time; peak RSS; GPU hours (none new; training times of the existing models are cited from their manifests).

**Strata:** complexity (1/2/3); aggregate (count/sum/mean); true support bin (0, 1–9, 10–99, 100+;
an offline label only). A stratum with fewer than 10 queries reports counts, not rates.

## 10. Hypotheses and decision rules (evaluated once, on the final suite)

- **H1 (RQ1, detection):** the combined gate's risk AUROC exceeds variance-only's.
  Supported if the 95% CI of the AUROC difference lies above 0.
- **H2 (RQ2, primary):** SR@70(gate) < SR@70(primary comparator).
  - **SUPPORTED:** the 95% CI of Δ = SR_gate − SR_comp lies below 0, **and** the relative reduction
    1 − SR_gate / SR_comp ≥ 30% (the proposal's planning target).
  - **PARTIAL:** Δ < 0, but not SUPPORTED.
  - **NOT SUPPORTED:** Δ ≥ 0. Reported as a negative result with failure analysis (proposal Q30).

  Held-out generalization is built in: every complexity-2/3 final template is absent from calibration,
  and complexity-1 templates differ by operator.
- **H3 (RQ3, cost):** descriptive. Planning limits are a decision p95 ≤ 1 s on CPU with cached pools,
  and added retained state (pools, references and gate) ≤ the deployed bundle (41 MB uncompressed).
  Exceeding either is reported, not hidden.
- **Statistics:** paired bootstrap over queries, B = 10,000, seed 310, stratified by complexity. Each
  resample recomputes the 70% cutoff. CIs are percentile 95%. Sensitivity: a cluster bootstrap by
  column set. There is one primary test, and no other p-value drives a claim.

## 11. P2 checkpoint (calibration only, by 2026-11-15)

- **GO** to P3 if at least one single signal (support, variance, d_seed, d_all) has a calibration
  AUROC whose template-cluster bootstrap 95% CI lies above 0.5.
- **PIVOT** if none does, or if the answer-all serious rate on calibration is below 5% or above 95%
  (nothing to filter, or nothing worth answering).
- **The pivot** is a diagnostic study of where and why errors occur (complexity, support, aggregate,
  shared model bias). §4–§9 still apply, and the final suite is still run once with support-only as the
  frozen gate, so the negative result is measured rather than assumed.
- τ values are **not** adjusted at the checkpoint.

## 12. Secondary analyses (predeclared; reported whatever the direction)

- τ sensitivity (§5).
- **Seed rotation** (only if time allows in P6): each saved non-private output (42, 43, 44) takes a
  turn as the deployed model. The answer comes from its saved 20k rows, variance from 20 row-bootstrap
  resamples (an approximation, labeled as such), and disagreement from the other two. The same gate
  family is refit on calibration. If run, all three are reported.
- **Shared-bias cases:** final serious errors with d_seed ≤ 0.25, i.e. the models agree and are still wrong.

## 13. Freeze and amendments

- **v1.0 freeze:** when §3.6 is filled in and Jungu approves. Commit this document together with `contract_v1.json`.
- **Before P5:** amendments need a dated changelog entry, a reason, and a statement that no final-suite
  information was used. After the P2 checkpoint, §5, the primary metric in §9 and the decision rules
  in §10 can no longer change.
- **Final-suite guard:** the only code path that loads `final_queries.json` requires a release manifest
  whose hashes match the current files. It refuses otherwise.
- **P5 runs once.** A bug found after P5 is fixed, and both the original and corrected numbers are
  reported as a deviation.

## 14. Known limitations

- One archive (a uniform 20k-row sample), non-private models, no DP claim, no time-window queries.
- Query identities and templates are held out; rows are not. Suites share correlated predicates
  (split manifest limitation).
- Calibration templates differ from final templates by design, so the threshold may not transfer.
  The deployment-faithful metric reports any drift.
- Approximate information can still flow between nearby thresholds on the same column; Rule A only bounds it.
- 96 final queries give wide CIs, and some strata are small.
- The references are saved 20k-row outputs, so low-support disagreement includes their own sampling noise.
- Only one deployed bundle exists; the seed rotation is approximate.

## Changelog

- 2026-11-08 — v0.9 draft.
- 2026-11-08 — v1.0 frozen. Approved without numeric changes. Clarified §3.2 sampling (complexity 1:
  without replacement from 72 atoms; complexity 2–3: one round-robin pointer). Recorded §3.6 hashes.
  No final-suite information was used beyond parsing definitions for the leak audit.
- 2026-11-09 — amendment found in the V3-6 review: §7 had no tie rule for choosing the primary
  comparator. The rule already applied in P2 (lower calibration AURC, then list order) is now written
  into §7. It uses calibration data only; no final-suite information was used. Also, the P5 report now
  records whether the 70% coverage point was feasible.
