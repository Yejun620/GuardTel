# 11 — P1–P3 implementation plan

> **2026-11-08:** P1–P3 are done. The plan from the release freeze (P3-7) to the 12-07 demo, plus the verification gates (V3–V7), now lives in `12_MASTER_PLAN.md` (for people) and `12_AGENT_RUNBOOK.md` (for Claude).

- Date: 2026-11-08. Author: Jungu (with Claude Code). Depends on `10_EVAL_CONTRACT.md` (v0.9 draft).
- Scope: P1 (evaluation contract), P2 (baselines and signal study), P3 (combined gate and release
  freeze). P4 (serving and dashboard) is planned only after the P2 result.
- Rule for every phase: implement only what the contract defines. If code needs a rule the contract
  lacks, amend the contract first (§13 there), then write the code.

## 한국어 요약

| 단계 | 날짜 | 끝나는 조건 |
|---|---|---|
| P1 평가 계약 | 11-09 – 11-11 | 보정 세트 해시 기록, 누출 감사 위반 0, 실행기 일치 0 불일치 → 계약 v1.0 동결 |
| P2 베이스라인·신호 연구 | 11-11 – 11-15 | `20_SIGNAL_STUDY.md`, GO/전환 판정 |
| P3 게이트·릴리스 | 11-16 – 11-21 | `release_v1.json` 동결, P5가 명령 한 줄로 실행되는 상태 |
| P5 최종 평가 | 11-22 | 한 번만 실행 |

핵심 순서는 다음과 같아요.

1. 계약 상수를 JSON으로 고정해요.
2. 데이터를 보지 않고 보정 쿼리를 생성해요.
3. 최종 세트를 실행하지 않고 파싱만 해서 누출을 감사해요.
4. 원본으로 보정 정답을 계산해요(오프라인).
5. 풀 20개를 만들고, 허용된 신호만으로 특징을 계산해요.
6. 단일 신호를 평가해요(P2 체크포인트).
7. G1/G2를 템플릿 단위 교차검증으로 골라요.
8. 릴리스 매니페스트에 해시를 묶어 동결해요.

새 GPU 학습은 필요 없어요. 모든 단계가 CPU에서 몇 분 안에 끝나요.

## 1. Code layout

New code goes in `src/guardtel/`. It reuses `team_demo.execute_query` (the reference semantics),
the numpy reference executor and audit hook from `scripts/readiness/readiness.py`,
`generator.PrvTelGenerator`, and the checksum patterns in `saved_evaluation.py`.

| Module | Purpose | May touch raw data? |
|---|---|---|
| `contract.py` | Load `configs/evaluation/contract_v1.json`; verify its hash | no |
| `query.py` | Validate, canonicalize (`le`→`lt`+1, `gt`→`ge`+1), complement, template key | no |
| `executor.py` | Numpy columnar executor over a dict of int arrays | no |
| `oracle.py` | Truth and true support on the archive (checks the archive SHA) | **yes — offline only** |
| `pools.py` | Build and load K pools; load reference CSVs with SHA checks | no |
| `estimate.py` | Pooled ê, per-pool estimates, Ŝ, Ŝⱼ, answerability | no |
| `features.py` | The 10 whitelisted features (contract §8) | no |
| `baselines.py` | Policy scores (contract §7) | no |
| `metrics.py` | Serious label; selective risk with fractional ties; curves; AURC; AUROC; bootstrap | no (receives truths as arguments) |
| `gate.py` | G1/G2 `fit` (offline) and `apply` (serving: features + params only) | no |
| `final_guard.py` | `load_final_suite(release_manifest)`; refuses without matching hashes | no |

Scripts: `scripts/p1_make_calibration.py`, `p1_leak_audit.py`, `p1_oracle.py`, `p2_build_pools.py`,
`p2_signal_study.py`, `p3_select_gate.py`, `p3_release_freeze.py`, `p5_final_eval.py`.

Configs (committed): `configs/evaluation/contract_v1.json`, `configs/evaluation/calibration_v1/{queries,manifest}.json`,
`configs/release/{gate_v1,release_v1}.json`.

Outputs (ignored `runs/`): `runs/oracle/`, `runs/pools/`, `runs/p1/`, `runs/p2/`, `runs/p3/`.

Tests: `tests/test_query.py`, `test_calibration.py`, `test_leak_audit.py`, `test_executor_parity.py`,
`test_metrics.py`, `test_baselines.py`, `test_serving_boundary.py`, `test_gate.py`, `test_final_guard.py`.
Fast tests run in CI (`.github/workflows/team-check.yml`). Tests that need `data/` or the model bundle
skip cleanly when those are absent, following the existing team pattern.

## 2. P1 — evaluation contract (11-09 → 11-11)

**P1-0 Review (Jungu).** Confirm or change these contract choices before any code:
1. τ_rel = 0.5;
2. the floors (10 flows, 49,369 B, 10 ms);
3. 70% coverage;
4. 384 calibration queries;
5. Rules A–D and the value grids;
6. families G1/G2;
7. the primary-comparator rule;
8. the pivot rule.

Edits go straight into `10_EVAL_CONTRACT.md`.

**P1-1 Contract constants.** Write `contract_v1.json` with every number in contract §3–§11 (τ, floors,
N, coverage, K, n, pool seeds, grids, families, CV seed, bootstrap B and seed, strata, bins, thresholds
for the checkpoint and H2). `contract.py` loads it and exposes typed constants.
- Tests: the loader rejects a modified file (hash mismatch); a table test asserts that every
  constant equals the value stated in the document.

**P1-2 Query algebra.** `query.py` provides `validate(q)`, `canonical(q)`, `complement(atom)`,
`template_key(q)` and `column_set(q)`.
- Tests: `le 7` ≡ `lt 8`; `gt 7` ≡ `ge 8`; complement round-trips; canonical form equals
  `freeze_query_split_v1.canonical` for queries that already use `eq`/`ge`/`lt`; template keys follow
  contract §8 (complexity 1: column + operator; 2–3: column set).

**P1-3 Calibration generator** (`p1_make_calibration.py`; data-blind, seed 20261108):
1. Load the schema, grids, free column sets (copied into `contract_v1.json` so that R6 output under
   `runs/` is not a runtime dependency), and the parsed development and final canonical sets.
2. For each complexity, aggregate and quota (64/32/32):
   - complexity 1: shuffle the 72 atoms and take them without replacement;
   - complexity 2–3: visit the free column sets round-robin, with one pointer that continues across
     aggregates, and draw operators and values with the stated probabilities.

   A parse-only feasibility prototype (2026-11-08, three seeds) filled every quota under Rules A–D,
   with per-set totals of 11–12 (complexity 2) and 3–4 (complexity 3). It was a scratch check, not
   the official generator.
3. Accept a candidate only if its canonical form is new (Rule D) and it has no complement sibling
   among already accepted queries (Rule C). Rules A and B hold by construction and are asserted.
4. Write `queries.json` (ids `cal_c{1,2,3}_{count,sum,mean}_{NNN}`) and `manifest.json` (hashes,
   counts, per-template counts, inputs statement). Refuse to overwrite.
- Tests: a rerun into a temporary directory is byte-identical; the counts are 128/128/128 and
  64/32/32 per complexity; every atom is in its grid; complexity 2–3 sets ⊂ the free sets; no PROTOCOL
  at complexity 1; complexity 1 uses only `lt`/`ne`.

**P1-4 Leak audit** (`p1_leak_audit.py`). Parse the final suite only (no executor import) and check:
- A: no calibration atom uses a final value or a threshold within a factor of 2;
- B: no PROTOCOL at complexity 1;
- C: no complement siblings;
- D: no canonical overlap with development or final;
- no final column set at complexity 2–3;
- no `eq`/`ge` at complexity 1.

It writes `runs/p1/leak_audit.json` and exits non-zero on any violation.
- Tests: hand-built violating queries (a complement sibling, a final-value atom, a used column set, a
  near-threshold) are each detected; the real calibration set yields 0.

**P1-5 Columnar executor and parity.** Port `_reference` from the readiness script into `executor.py`
(precomputed column arrays, boolean masks, int64 sums).
- Parity run: all 384 calibration + 8 development queries, on the raw archive and on one 20k synthetic
  pool, compared with `execute_query`. COUNT and SUM must be exactly equal, MEAN within
  |Δ| ≤ 1e-9·|y|, and undefined in the same cases. The requirement is 0 mismatches.
- Record the per-query time of both executors (R1 expected about 50× faster).

**P1-6 Oracle** (`oracle.py`, `p1_oracle.py`). Verify the archive SHA (`f88246d6…`), compute truth
and true support for the 384 calibration queries, and write `runs/oracle/calibration_v1_truth.json`.
Record its hash in the contract.
- Sanity: the 8 development truths reproduce `development_truth.json` exactly (R4 did 5/5).
- Allowed summary: support-bin histogram by complexity and aggregate, and the number of undefined
  MEAN truths. **No estimates are computed in P1.** If the histogram meets the revision trigger in
  contract §3.5, revise the grids once, regenerate, and re-audit.

**P1-7 Freeze.** Fill in contract §3.6, bump the contract to v1.0 and add a changelog line. Link it
from `docs/EVALUATION_PROTOCOL.md`. Commit and push only when Jungu asks.

**P1 exit criteria:** all new tests pass; leak audit 0; parity 0 mismatches; development truths
reproduced; contract v1.0 hashes recorded.

## 3. P2 — baselines and signal study (11-11 → 11-15)

**P2-1 Pools** (`p2_build_pools.py`). Generate 20 pools × 20,000 rows from the seed-42 bundle with
seeds 1000–1019 and store them in `runs/pools/s42_k20_n20000.npz` (int32, 8 columns, 400k rows,
≈12.8 MB). The manifest records the model manifest SHA, seeds, file SHA, build seconds and peak RSS.
- Determinism check: rebuilding pool 0 gives the same SHA (R2 method).

**P2-2 References and estimates.** Load the five reference CSVs through
`examples/development_evaluation/manifest.json` with SHA checks. `estimate.py` returns per-pool
estimates, pooled ê, Ŝ, per-atom Ŝⱼ, answerability and reference estimates, all per contract §4.
- Tests: hand-built tiny pools with known answers, including all-empty MEAN, a single non-empty
  pool, and a zero count.

**P2-3 Features.** `features.py` computes the 10 whitelisted features. Port and protocol vocabularies
come from the bundle's `*_idx_map.json`.
- `test_serving_boundary.py` computes features and baseline scores for all calibration queries under
  an audit hook that blocks `data/`, `runs/oracle/`, `development_truth.json` and `final_queries.json`.
  The requirement is 0 blocked opens. A static check asserts that `guardtel.oracle` is not imported by
  `features`, `baselines`, `estimate`, `pools`, `gate` or `executor`.

**P2-4 Metrics** (`metrics.py`). Provide:
- the serious label (contract §5, every special case);
- `selective_risk(scores, labels, answerable, coverage)` with fractional tie inclusion;
- the risk–coverage curve; normalized AURC; AUROC (ties count 0.5);
- a stratified paired bootstrap; a cluster bootstrap.

Tests use hand-computed toys:
- a tie group split by the cutoff;
- forced abstentions;
- all-serious and no-serious suites;
- coverage that cannot be reached (answerable < target);
- a bootstrap that is reproducible with its seed.

**P2-5 Baselines.** `baselines.py` scores answer-all, support-only, variance-only, disagreement-seed
and disagreement-all, plus the analytic random and oracle references.
- Tests: scores are monotone in the expected direction on constructed cases; +∞ handling.

**P2-6 Signal study** (`p2_signal_study.py`, calibration only). Outputs in `runs/p2/`:
- the answer-all serious rate, overall and by complexity, aggregate and support bin;
- AUROC per single signal with template-cluster bootstrap 95% CIs;
- risk–coverage curves (PNG) for every baseline plus random and oracle;
- SR@70 per baseline, and therefore the **primary comparator**;
- the shared-bias count (serious with d_seed ≤ 0.25);
- error distributions by stratum;
- a development sanity check: the estimates for the five primary development queries land near
  R3/R2 values (dev score ≈ 0.332).

The combined gate is **not** fitted in P2.

**P2-7 Report.** `docs/reports/20_SIGNAL_STUDY.md` (English body, Korean summary) applies contract
§11 and states GO or PIVOT with the numbers.

**P2 exit criteria:** pools and estimates reproducible; boundary test 0 blocked; metrics tests pass;
report written with the checkpoint decision.

## 4. P3 — combined gate and release freeze (11-16 → 11-21)

**P3-1 Gate.** `gate.py`:
- `fit_g1` uses scikit-learn 1.5.2 `LogisticRegression` (L2, lbfgs, `class_weight=None`) with a
  standardizer whose means and sds are stored as parameters.
- `fit_g2` does a grid search over (d, λ).
- `apply` maps a feature vector and a params JSON to a score and decision. It imports neither
  scikit-learn nor the oracle, so the serving side stays minimal.
- Tests: the scores from `apply` match the fitted sklearn model to 1e-12; a params round-trip
  through JSON is exact.

**P3-2 Selection** (`p3_select_gate.py`). Run 5-fold `GroupKFold` by template (fold seed 310 via
shuffled group order) over every G1 C and every G2 (d, λ). Compute mean out-of-fold SR@70 and its
standard error, then apply the one-standard-error rule (prefer G2, then smaller C or λ). Write
`runs/p3/cv_report.json` with every configuration's fold scores, so the choice can be audited.

**P3-3 Refit and threshold.** Refit the chosen configuration on all 384 queries. Set t\* to the
quantile that gives 70% calibration coverage, with forced abstentions counted. Write
`configs/release/gate_v1.json` (family, feature order, standardizer, coefficients or (d, λ), t\*,
calibration hash, contract hash).

**P3-4 Transfer diagnostics (report only; the gate does not change).** Out-of-fold realized coverage
at t\* and SR at that coverage per fold give the expected drift range for P5's deployment-faithful
metric. Also report a complexity-held-out check: train on two complexities and test on the third.

**P3-5 Final-suite guard.** `final_guard.load_final_suite(release_manifest)` verifies the release
manifest hashes (contract, calibration, final suite, pools, references, gate params, code) against
the current files before returning the final queries.
- Tests: it refuses with no manifest, a tampered file or a dirty hash, and accepts a valid fixture.

**P3-6 One-command P5** (`p5_final_eval.py --suite {calibration,final} --release <manifest>`). The
pipeline loads the suite (final only through the guard), computes estimates, features and every
policy's scores, then runs the offline oracle and labels. It produces every metric from contract
§9–§10, the bootstrap CIs, strata, τ sensitivity and latency, and writes
`runs/p5/<suite>/report.json` plus figures.
- **Dry-run on calibration** to prove the whole path works. A test asserts that `--suite final`
  refuses without a valid release manifest.

**P3-7 Release freeze** (`p3_release_freeze.py`). It requires a clean git tree and writes
`configs/release/release_v1.json` with:
- the git commit;
- the SHA-256 of `contract_v1.json`, `10_EVAL_CONTRACT.md`, the calibration queries and truth, the
  final suite, the pool cache, the five reference CSVs, `gate_v1.json`, every `src/guardtel/*.py` and
  the P5 script;
- the primary comparator, t\* and a UTC timestamp.

Then write `docs/reports/30_GATE_RELEASE.md`. Commit and tag (`guardtel-release-v1`) only when Jungu asks.

**P3 exit criteria (by 11-21):** release manifest written from a clean tree; dry-run report produced;
all tests green; no file in the manifest changes afterwards (P5 verifies this).

## 5. Risks and responses

| Risk | Early signal | Response (already allowed by the contract) |
|---|---|---|
| Calibration is dominated by zero-support queries | P1-6 histogram | One grid revision before v1.0 (§3.5) |
| Serious base rate near 0% or 100% | P2-6 | PIVOT rule (§11); τ stays fixed |
| Disagreement reflects mostly sampling noise of the 20k references at low support | P2-6: d vs Ŝ correlation | Report; the gate can still prefer support (G2 with λ = 0) |
| The operator shift at complexity 1 breaks threshold transfer | P3-4 drift | Report the deployment-faithful result; no retuning on final |
| The pool cache or model changes after freeze | P5 hash check | P5 refuses; rebuild only via a contract amendment before P5 |
| Time overrun | P1 not frozen by 11-11 | Cut the seed rotation (§12) and the reliability plot first; never cut the leak audit, guard or boundary test |

## 6. Out of scope for P1–P3

The P4 serving container and dashboard (to be planned after P2); the private-summary route; new
model training (GPU/R8); DP accounting; time-window queries; seed rotation (P6, optional).
