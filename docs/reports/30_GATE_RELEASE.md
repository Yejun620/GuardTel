# 30 — Combined gate selection and release (Phase 3)

- Date: 2026-11-08. Author: Jungu (with Claude Code). Contract: `10_EVAL_CONTRACT.md` v1.0. Base: commit `cca3f70` (P2).
- Code: `src/guardtel/gate.py`, `offline.py` and `final_guard.py`; `scripts/p3_select_gate.py`,
  `p5_final_eval.py` and `p3_release_freeze.py`; `tests/test_gate.py`.
- Outputs:
  - `configs/release/gate_v1.json` (frozen gate);
  - `runs/p3/cv_report.json`;
  - `runs/p5/calibration/` (dry run);
  - `configs/release/release_v1.json`, written by the freeze step below.
- Scope: calibration suite only. **The final suite has not been read or executed.** No DP claim is made.

## 한국어 요약

- **선택된 게이트: G2 = −log10(1+지지도) + 4 × log1p(seed 간 불일치)**, 임계값 t\* = 0.277이에요.
  교차검증에서 G1(C=10)이 평균 0.114로 가장 좋았지만, G2(0.117)와의 차이가 표준오차 1개(0.033) 안이에요. 그래서 계약의 one-SE 규칙에 따라 더 단순한 G2가 선택됐어요.
- **교차검증 SR@70**: G2 0.117 vs seed 간 불일치 0.149(약 21% 감소). 변동은 0.137이에요.
  30% 기준에는 못 미치니, 최종 결과는 "부분 지지(PARTIAL)"가 나올 가능성이 커요. 이것은 예측일 뿐 결과가 아니에요.
- **dry-run(보정 세트 안에서 측정, 증거 아님)**: SR@70 0.123 vs 0.160, Δ의 95% CI [−0.059, −0.004]예요. 상대 감소 23%로 판정은 PARTIAL이에요.
  컬럼 조합 단위 클러스터 CI는 0을 포함해요. H1(변동보다 AUROC가 높음)은 지지되지 않아요.
- **비용**: 결정 지연 p50 6 ms, p95 26 ms예요. 추가 보관 용량은 15.7 MB로 모델(42.9 MB)보다 작아요. 계획 기준을 충족해요.
- **주의할 점**: λ=4와 C=10이 탐색 격자의 끝값이에요(격자는 동결돼 있어 바꾸지 않아요). 폴드별 임계값 이전 시 응답률이 59–77%로 흔들려요.
  지지도 게이트는 지지도 0 동점 묶음 때문에 임계값 방식으로는 70%를 맞출 수 없어요(90% 응답).
- **남은 단계**: 커밋 → `p3_release_freeze.py` 실행 → `release_v1.json` 커밋 → 11-22에 P5 한 번 실행이에요.

## 1. Selection (contract §8)

The selection used 5-fold CV grouped by template (51 templates; fold sizes 75/82/64/66/97; seed 310).
Each fold was fitted on its training folds and scored by SR@70 on the held-out templates.

| Configuration | mean OOF SR@70 | SE |
|---|---|---|
| G1, C = 10 | **0.1137** | 0.0326 |
| **G2, d_seed, λ = 4 (chosen)** | 0.1170 | 0.0355 |
| G1, C = 1 | 0.1218 | 0.0366 |
| G1, C = 0.1 | 0.1225 | 0.0327 |
| G1, C = 0.01 | 0.1400 | 0.0401 |
| G2, d_all, λ = 4 | 0.1725 | 0.0384 |
| G2, λ ≤ 2 (all) | 0.21–0.28 | ~0.03 |
| *Simple baselines in the same folds:* variance-only | 0.1370 | 0.0319 |
| disagreement-seed | 0.1486 | 0.0217 |
| disagreement-all | 0.1943 | 0.0314 |
| support-only (= G2, λ = 0) | 0.2761 | 0.0340 |

**One-SE rule:** the best mean is G1 C=10 (0.1137 + 0.0326 = 0.1463). The candidates within that bound
are G1 C ∈ {10, 1, 0.1, 0.01} and G2 d_seed λ = 4. The rule prefers G2, so **G2 (d_seed, λ = 4)** is chosen.

**Edge of the grid.** Both λ = 4 and C = 10 are the largest values in their frozen grids. The trend
says more weight on disagreement (less on support) would help on calibration. The grid is part of the
v1.0 contract and is **not** extended; this is reported as a limitation.

**Interpretation.** G2 with λ = 4 is essentially disagreement-seed with support as a small tie-breaker:
when the models disagree equally, prefer the query with more synthetic support. This fits P2:
disagreement carries the signal, and support helps only inside ties.

## 2. Frozen gate (`configs/release/gate_v1.json`)

- `params`: `{"family": "G2", "disagreement": "d_seed", "lambda": 4}` over the 12-column feature vector.
- `threshold` t\* = **0.27696**, the score of the 269th lowest answerable calibration query.
  The rule is ANSWER iff answerable and score ≤ t\*.
- Calibration (in-sample): coverage 70.05%, serious rate 0.1227.
- Primary comparator: **disagreement_seed** (P2 §4). Its own deployment threshold is 1.6045.
- Baseline thresholds for the deployment-faithful metric: variance 0.0805; d_all 1.9764;
  support −0.0 (see §4).
- Pinned hashes: contract `39f2109b…`, calibration `0d23e24f…`, pools `8f03a9b0…`.

## 3. Transfer diagnostics (report only; the gate does not change)

- **Out-of-fold threshold transfer** (t\* from the training folds, applied to the held-out templates):

  | Fold | 1 | 2 | 3 | 4 | 5 |
  |---|---|---|---|---|---|
  | Coverage | 0.68 | 0.77 | 0.75 | 0.77 | 0.59 |
  | Risk | 0.12 | 0.08 | 0.08 | 0.27 | 0.09 |

  Expect the realized final coverage to land somewhat off 70%.
- **Complexity held out** (train on the other two, test on the held-out complexity):

  | Held out | SR@70 | Coverage at the training t\* | Risk at that t\* |
  |---|---|---|---|
  | complexity 1 | 0.089 | 0.98 | 0.15 |
  | complexity 2 | 0.178 | 0.56 | 0.11 |
  | complexity 3 | 0.256 | 0.56 | 0.08 |

  The ranking transfers across complexity, but the threshold does not: an unseen query mix shifts
  coverage strongly. The final suite has the same 32/32/32 complexity mix as calibration, which limits
  this shift, while its templates are all unseen.

## 4. Dry run of the P5 evaluator on calibration (in-sample, NOT evidence)

`scripts/p5_final_eval.py --suite calibration` ran end to end in 12 s, along the same code path P5
will use. Because the gate was fitted on these queries, these numbers only prove that the pipeline
works.

| Policy | SR@70 | Deployment coverage | Deployment risk |
|---|---|---|---|
| GuardTel (G2) | 0.123 | 0.701 | 0.123 |
| disagreement-seed | 0.160 | 0.703 | 0.163 |
| variance-only | 0.160 | 0.701 | 0.160 |
| disagreement-all | 0.193 | 0.706 | 0.192 |
| support-only | 0.321 | **0.904** | 0.265 |
| random / oracle | 0.265 / 0.052 | — | — |

- **H2:** Δ = −0.037; relative reduction 23%; 95% CI (complexity-stratified) [−0.059, −0.004];
  column-set cluster CI [−0.067, +0.008]. In-sample verdict: PARTIAL.
- **H1:** the AUROC difference against variance is −0.032, CI [−0.098, +0.032]. Not supported.
  GuardTel's AUROC is 0.827 against variance's 0.859. The gate wins at the 70% operating point, not
  across the whole ranking.
- **H3:** decision latency p50 6 ms and p95 26 ms (planning limit 1 s). Added retained state is 15.7 MB
  (pools 12.8 MB, references 2.9 MB, gate 1.4 kB), below the 42.9 MB bundle. Within the planning limits.
  No new GPU hours.
- False reassurance at 70% is 0.36 (36% of serious errors are still answered). Shared bias is 9
  (serious errors with d_seed ≤ 0.25).
- **Support-only cannot reach 70% by threshold.** About 100 answerable queries have zero synthetic
  support and therefore share the highest support score, so "score ≤ t\*" answers the whole tied group
  (90% coverage). The rank-based SR@70 handles this exactly with fractional ties, as the contract specifies.

## 5. Release freeze and P5 procedure

1. Commit the P3 changes (code, `gate_v1.json`, this report). The tree must be clean.
2. `python3 scripts/p3_release_freeze.py` writes `configs/release/release_v1.json` with `frozen: true`
   and the commit and SHA-256 of 47 files:
   - the contract, its pin and the contract document;
   - the development, calibration and final suites, and the calibration truth;
   - the pool cache and its manifest; the five reference outputs and their manifest;
   - the model bundle; `gate_v1.json`; every `src/guardtel/*.py`; the P5 and P3 scripts.
3. Commit `release_v1.json`.
4. On 2026-11-22, run this once:
   `.conda-inference/bin/python scripts/p5_final_eval.py --suite final --release configs/release/release_v1.json`.
   The guard refuses if any pinned file has changed, and the output directory `runs/p5/final/` is write-once.

Checks: `tests/test_gate.py` confirms that the guard refuses a missing manifest, an unfrozen one, a
tampered pinned file or a release without the final pin, and that `--suite final` without `--release`
fails. The full suite has 73 tests, all passing (1 skipped).

## 6. Limits

- The chosen λ and the best C sit at the edge of the frozen grids.
- The threshold transfer is noisy (59–77% out-of-fold coverage), and the final templates are all unseen.
- The calibration CV suggests about a 21% reduction against the comparator, below the 30% planning
  target. A PARTIAL or NOT SUPPORTED final verdict is plausible and will be reported as is.
- One deployed model; non-private; one archive; no seed rotation yet.
