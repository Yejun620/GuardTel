# 20 — Single-signal study on the calibration suite (Phase 2)

- Date: 2026-11-08. Author: Jungu (with Claude Code). Contract: `10_EVAL_CONTRACT.md` v1.0 (contract sha `39f2109b…`).
- Code: base commit `156eaab` plus the P2 modules `pools`, `estimate`, `features`, `metrics`,
  `baselines` and `serving`, and the scripts `scripts/p2_build_pools.py` and `scripts/p2_signal_study.py`.
- Re-run: `.conda-inference/bin/python scripts/p2_build_pools.py` (once, 133 s), then
  `.conda-inference/bin/python scripts/p2_signal_study.py` (8 s).
- Outputs: `runs/p2/signal_study.json`, `runs/p2/calibration_per_query.json`, `figures/20_risk_coverage_calibration.png`.
- Scope: calibration suite only. **The final suite was not read.** The combined gate was not fitted.
  No DP claim is made.

## 한국어 요약

**판정: GO.** 단일 신호 3개(변동, seed 간 불일치, 전체 불일치)의 AUROC 신뢰구간이 모두 0.5를 넘었어요. 심각한 오류 기본 비율도 26.5%로 허용 범위(5–95%) 안이에요.

- **예상과 반대인 결과**: 지지도(support)만 쓰는 게이트는 약해요(AUROC 0.57, 신뢰구간에 0.5 포함). SR@70은 0.32로 무작위(0.27)보다도 나빠요.
  이유는 실제 지지도 0인 쿼리가 오히려 안전하다는 데 있어요(심각 9%). 모델도 0 근처를 답해서 오차가 하한보다 작아요. 위험한 구간은 지지도 1–99예요(40–69%).
  그래서 지지도와 위험의 관계가 단조롭지 않고, 복잡도 3에서는 지지도 신호가 거꾸로 작동해요(AUROC 0.16).
- **변동 신호는 강해요(AUROC 0.86)**: 준비 점검 발견 2("변동은 약할 것")는 지지도가 큰 개발 쿼리에서만 맞았어요. 오차 허용폭으로 나눈 변동은 중간 지지도 구간을 잘 잡아요.
- **주 비교 대상: seed 간 불일치(disagreement_seed)**. 변동과 SR@70이 0.160으로 같아서, 계약의 동점 규칙(AURC가 더 작은 쪽)에 따라 정했어요.
  P3 게이트가 "지지됨" 판정을 받으려면 최종 세트에서 이 값보다 30% 이상 낮아야 해요. 보정 세트 기준으로 0.112 이하예요. 오라클 하한은 0.052예요.
- **남는 약점**: 심각한 오류 92개 중 9개는 모델들이 서로 일치하는데도 틀렸어요(shared bias).

## 1. Setup (as frozen in the contract)

- **Pools:** 20 × 20,000 rows from `native_nonprivate_seed42_v1`, sample seeds 1000–1019.
  - File: `runs/pools/native_nonprivate_seed42_v1_k20_n20000.npz`, SHA-256 `8f03a9b0…`, 12.8 MB.
  - Build: 133 s on CPU, peak RSS 639 MiB.
  - Regenerating pool 0 gave identical bytes.
- **References:** five saved 20k-row outputs (non-private 43 and 44; noise-variant v2 42, 43 and 44), SHA-verified.
- **Labels:** contract §5 (τ_rel = 0.5; floors of 10 flows, 49,369 B and 10 ms). Truths come from
  `runs/oracle/calibration_v1_truth.json`, whose SHA was checked against the contract.
- **Development sanity:** the pooled estimate's primary development score is **0.332**, matching R3
  (0.332) and the saved seed-42 result (0.336).
- **Serving boundary** (`tests/test_serving_boundary.py`): all 384 calibration queries were described
  while `data/`, `runs/oracle/`, `development_truth.json` and `final_queries.json` were blocked.
  There were 0 blocked opens, and `guardtel.oracle` was never imported.

## 2. Base rates (answer-all)

37 of 384 queries are forced abstentions (MEAN with zero pooled synthetic support), leaving 347
answerable, of which 92 are serious. **Base rate: 26.5%.**

| Stratum | n | answerable | serious rate | median relative error |
|---|---|---|---|---|
| complexity 1 | 128 | 127 | 15.0% | 0.13 |
| complexity 2 | 128 | 112 | 30.4% | 0.82 |
| complexity 3 | 128 | 108 | 36.1% | 0.96 |
| COUNT | 192 | 192 | 22.9% | 0.16 |
| SUM(IN_BYTES) | 96 | 96 | 32.3% | 0.71 |
| MEAN(duration) | 96 | 59 | 28.8% | 0.32 |
| true support 0 | 113 | 88 | **9.1%** | — |
| true support 1–9 | 40 | 30 | **40.0%** | 1.00 |
| true support 10–99 | 18 | 16 | **68.8%** | 1.00 |
| true support 100+ | 213 | 213 | 28.6% | 0.31 |

τ sensitivity (base rate): τ_rel = 0.25 → 38.6%; 0.5 → 26.5%; 1.0 → 14.4%.

**Reading.** Risk is not monotone in rarity. When the true support is 0, the model usually also
answers about 0, so the miss stays below the 10-flow floor. The dangerous region is small but non-zero
support (1–99), where the model's count is off by a large factor. Large-support queries still fail
28.6% of the time, mainly SUM and multi-predicate queries (biased but stable estimates).

## 3. Single signals

| Signal | AUROC | 95% CI (template cluster) | SR@70 | AURC |
|---|---|---|---|---|
| Support-only | 0.568 | [0.380, 0.709] | 0.321 | 0.166 |
| Variance-only | **0.859** | [0.809, 0.907] | **0.160** | 0.096 |
| Disagreement-seed | 0.846 | [0.792, 0.901] | **0.160** | **0.094** |
| Disagreement-all | 0.804 | [0.743, 0.871] | 0.193 | 0.105 |
| Random | 0.5 | — | 0.265 | — |
| Oracle | — | — | 0.052 | — |

All SR@70 values are at 269 of 384 answered (coverage 70.05%). B = 10,000, seed 310.

AUROC by complexity:

| | support | variance | d_seed | d_all |
|---|---|---|---|---|
| complexity 1 | 0.955 | 0.785 | 0.702 | 0.620 |
| complexity 2 | 0.406 | 0.862 | 0.854 | 0.837 |
| complexity 3 | **0.164** | 0.920 | 0.944 | 0.926 |

![Risk–coverage on calibration](figures/20_risk_coverage_calibration.png)

**Reading.**
- Support-only ranks well within complexity 1, but at complexity 2–3 it answers the low-support,
  high-risk queries first, while its most confident answers (high support) are fine. Pooled across
  complexities it is worse than random at 70% coverage.
- Variance in tolerance units (contract §7: sd / max(0.5·|ê|, floor)) measures how close the Monte
  Carlo spread is to the serious-error boundary. That is why it separates the risky 1–99 region well.
- R3/finding 2 ("variance will be weak") holds only for the large-support development queries: there
  the spread is tiny compared with the tolerance, and that is still true here.

## 4. Checkpoint (contract §11)

| Condition | Result |
|---|---|
| ≥ 1 single signal with AUROC CI above 0.5 | yes: variance, d_seed, d_all |
| Answer-all base rate within [5%, 95%] | yes: 26.5% |
| **Decision** | **GO to P3** |

**Primary comparator (contract §7):** variance-only and disagreement-seed tie on SR@70 (0.15985, i.e.
43.0 expected serious of 269). The tie-break on AURC selects **disagreement-seed** (0.0944 vs 0.0964).
This choice is recorded again in the release manifest.

## 5. What this means for P3

- To be SUPPORTED, the combined gate must beat disagreement-seed by ≥ 30% relative on the final suite.
  On calibration that would mean SR@70 ≤ 0.112, against an oracle floor of 0.052. This is a demanding
  bar, set before seeing any final result.
- **Remaining failure mode — stable but wrong.** 9 of 92 serious errors have d_seed ≤ 0.25 (the
  models agree and are still wrong), and 50 have s_var < 0.1. They are concentrated in large-support
  COUNT/SUM queries. No sampling- or agreement-based signal can catch these; the report must say so.
- The family choice (G1 logistic vs G2 support + λ·disagreement) is left to grouped CV, as frozen.
  The non-monotone support effect suggests G1 (which can lean on variance and disagreement) or G2 with
  a large λ, but no choice is made here.
- **Out-of-vocabulary flag:** 35 calibration queries ask for a port the model cannot emit. None of
  them is serious (28 answered correctly near 0; 7 are forced abstentions). The feature is implemented
  for `eq` atoms only, because a `ne` atom on an unemittable value is always true and carries no extra
  risk. This is how the contract's stated rationale ("the generator can never emit it") applies; no
  number changed.

## 6. Limits

- Calibration templates differ from final templates by design, so these numbers do not predict final
  values one-to-one.
- The CIs resample templates (51 clusters). Queries sharing predicates remain correlated.
- One deployed model; non-private; one archive.
